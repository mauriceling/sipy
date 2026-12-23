'''!
libsipy (Julia-Wrap): Collection of Julia-Based Functions for SiPy

Date created: 15th December 2025

License: GNU General Public License version 3 for academic or
not-for-profit use only

SiPy package is free software: you can redistribute it and/or
modify it under the terms of the GNU General Public License as
published by the Free Software Foundation, either version 3 of the
License, or (at your option) any later version.

This program is distributed in the hope that it will be useful,
but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
GNU General Public License for more details.

You should have received a copy of the GNU General Public License
along with this program. If not, see <http://www.gnu.org/licenses/>.
'''

import contextlib
import json
import os
import shutil
import subprocess
import sys
import tempfile

import pandas as pd

from libsipy import results as _results


def _julia_string(value):
    """Return a safely quoted Julia string literal."""
    return json.dumps(str(value), ensure_ascii=False).replace("$", "\\$")


def _validate_executable(julia_exe_path):
    if not julia_exe_path:
        raise FileNotFoundError("Julia executable was not provided or found")
    path = os.path.abspath(os.fspath(julia_exe_path))
    if not os.path.isfile(path):
        raise FileNotFoundError(f"Julia executable not found at {path}")
    if not os.access(path, os.X_OK):
        raise PermissionError(f"Julia executable is not accessible: {path}")
    return path


def _run_julia_process(julia_exe_path, jl_script_path, extra_args=(),
                       env=None):
    """Shared lower-level executor; raises the original exception."""
    executable = _validate_executable(julia_exe_path)
    script = os.path.abspath(os.fspath(jl_script_path))
    if not os.path.isfile(script):
        raise FileNotFoundError(f"Julia script not found at {script}")
    command = [executable, "--startup-file=no", script]
    command.extend(str(argument) for argument in extra_args)
    return subprocess.run(
        command,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=True,
        shell=False,
        env=env,
    )


def _run_julia(julia_exe_path, jl_script_path, extra_args=()):
    """Run Julia with an argument list and return stdout as lines."""
    try:
        result = _run_julia_process(
            julia_exe_path, jl_script_path, extra_args)
    except subprocess.CalledProcessError as error:
        print(
            f"Error running Julia script (exit code {error.returncode}):",
            file=sys.stderr,
        )
        if error.stdout:
            print(f"STDOUT:\n{error.stdout}", file=sys.stderr)
        if error.stderr:
            print(f"STDERR:\n{error.stderr}", file=sys.stderr)
        raise
    if result.stderr:
        print(
            result.stderr,
            file=sys.stderr,
            end="" if result.stderr.endswith("\n") else "\n",
        )
    return result.stdout.strip().splitlines()


@contextlib.contextmanager
def _temporary_julia_files():
    """Yield unique CSV/script paths in a temporary directory."""
    directory = tempfile.mkdtemp(prefix="sipy-julia-")
    csv_path = os.path.join(directory, "data.csv")
    jl_script_path = os.path.join(directory, "regression_script.jl")
    try:
        yield csv_path, jl_script_path, os.path.join(
            directory, "result.json")
    finally:
        try:
            shutil.rmtree(directory)
        except OSError as error:
            print(
                "Warning: could not remove temporary Julia files in "
                f"{directory}: {error}",
                file=sys.stderr,
            )


_JULIA_JSON_ENCODER = r"""
function sipy_json_escape(s)
    out = IOBuffer()
    for c in s
        if c == '"'
            print(out, "\\\"")
        elseif c == '\\'
            print(out, "\\\\")
        elseif c == '\n'
            print(out, "\\n")
        elseif c == '\r'
            print(out, "\\r")
        elseif c == '\t'
            print(out, "\\t")
        elseif c < ' '
            print(out, "\\u", lpad(string(UInt32(c), base=16), 4, '0'))
        else
            print(out, c)
        end
    end
    return String(take!(out))
end
sipy_warnings = String[]
function sipy_json_value(v, field="value")
    if v === missing || v === nothing
        return "null"
    elseif v isa Bool
        return v ? "true" : "false"
    elseif v isa Number
        if isfinite(v)
            return string(v)
        else
            push!(sipy_warnings,
                  field * ": non-finite value converted to null")
            return "null"
        end
    elseif v isa AbstractString
        return "\"" * sipy_json_escape(String(v)) * "\""
    elseif v isa AbstractVector
        return "[" * join((sipy_json_value(x) for x in v), ",") * "]"
    else
        return "\"" * sipy_json_escape(string(v)) * "\""
    end
end
"""


_JULIA_EXTRACT = r"""
    if haskey(ENV, "SIPY_RESULT_PATH")
        terms = vcat(["Intercept"], __PREDICTORS__)
        rows = join(("[" * sipy_json_value(terms[i]) * "," *
                     sipy_json_value(beta[i], "coefficients." * terms[i]) * "]"
                     for i in eachindex(beta)), ",")
        fragment = "{\"summary\":{\"n\":" * sipy_json_value(size(X, 1), "summary.n") *
            ",\"rmse\":" * sipy_json_value(rmse, "summary.rmse") *
            ",\"r_squared\":" * sipy_json_value(r_squared, "summary.r_squared") *
            "},\"tables\":[{\"name\":\"coefficients\"," *
            "\"columns\":[\"term\",\"estimate\"],\"rows\":[" * rows *
            "]}],\"figures\":[],\"metadata\":{\"model\":" *
            sipy_json_value(__MODEL__) * ",\"warnings\":" *
            sipy_json_value(sipy_warnings) * "}}"
        write(ENV["SIPY_RESULT_PATH"], fragment)
    end
"""


def _read_fragment(path):
    """Read canonical sidecar fragment; return (fragment, warnings)."""
    warnings = []
    if not os.path.isfile(path):
        return None, warnings
    try:
        with open(path, encoding="utf-8") as handle:
            fragment = json.load(handle)
    except (OSError, ValueError) as error:
        return None, [f"structured sidecar discarded: {error}"]
    if not isinstance(fragment, dict):
        return None, ["structured sidecar discarded: not an object"]
    for key in list(fragment):
        if key not in ("summary", "tables", "figures", "metadata"):
            warnings.append(f"unknown sidecar key ignored: {key}")
            del fragment[key]
    summary = fragment.get("summary", {})
    metadata = fragment.get("metadata", {})
    if not isinstance(summary, dict):
        warnings.append("sidecar summary discarded: not an object")
        summary = {}
    if not isinstance(metadata, dict):
        warnings.append("sidecar metadata discarded: not an object")
        metadata = {}
    raw_tables = fragment.get("tables", [])
    if not isinstance(raw_tables, list):
        warnings.append("sidecar tables discarded: not a list")
        raw_tables = []
    tables = []
    for table in raw_tables:
        try:
            _results.make_envelope("julia", "regression", tables=[table])
        except (ValueError, TypeError):
            name = table.get("name") if isinstance(table, dict) else "?"
            warnings.append(f"invalid sidecar table discarded: {name}")
        else:
            tables.append(table)
    raw_figures = fragment.get("figures", [])
    if not isinstance(raw_figures, list):
        warnings.append("sidecar figures discarded: not a list")
        raw_figures = []
    figures = []
    for figure in raw_figures:
        try:
            _results.make_envelope("julia", "regression", figures=[figure])
        except (ValueError, TypeError):
            warnings.append("invalid sidecar figure discarded")
        else:
            figures.append(figure)
    return {"summary": summary, "tables": tables,
            "figures": figures, "metadata": metadata}, warnings



def _regression_impl(
    df,
    response,
    predictors=None,
    model_type="ols",
    julia_exe_path="..\\portable_julia\\bin\\julia.exe",
    structured=False,
):
    """
    Run the existing Julia OLS regression implementation.

    Supported model names are ``lm`` and its legacy alias ``ols``. The
    legacy ``lasso`` label is preserved for ``.sipy`` compatibility, but
    its existing calculation is an OLS demonstration, not a genuine
    Lasso implementation. ``ridge`` is not supported.

    Parameters
    ----------
    df : pd.DataFrame
        Input data.
    response : str
        Response variable.
    predictors : list, optional
        Predictor variables. If None, uses all other columns.
    model_type : str, optional
        ``lm``, ``ols`` (alias), or legacy ``lasso`` demonstration.
    julia_exe_path : str, optional
        Path to the Julia executable.

    Returns
    -------
    list of str
        Output from Julia as a list of strings.
    """
    model_type = str(model_type).lower()
    model_aliases = {"lm": "lm", "ols": "lm", "lasso": "lasso"}
    if model_type not in model_aliases:
        raise ValueError(
            f"Invalid model_type: {model_type}. "
            "Supported models: lm, ols (alias for lm), "
            "lasso (legacy OLS demonstration)"
        )
    canonical_model = model_aliases[model_type]

    if not isinstance(df, pd.DataFrame):
        raise TypeError("df must be a pandas DataFrame")
    if df.empty or len(df.columns) == 0:
        raise ValueError("df must not be empty")
    if df.columns.duplicated().any():
        raise ValueError("df must not contain duplicate column names")
    if not isinstance(response, str) or not response:
        raise ValueError("response must be a non-empty string")
    if predictors is None:
        predictors = [column for column in df.columns if column != response]
    elif isinstance(predictors, str):
        predictors = [predictors]
    else:
        try:
            predictors = list(predictors)
        except TypeError as error:
            raise TypeError(
                "predictors must be a string or iterable of strings"
            ) from error
    if not predictors or any(
        not isinstance(predictor, str) or not predictor
        for predictor in predictors
    ):
        raise ValueError("predictors must contain non-empty strings")
    missing = [
        column
        for column in [response] + predictors
        if column not in df.columns
    ]
    if missing:
        raise ValueError(f"Missing DataFrame column(s): {missing}")

    julia_exe_path = _validate_executable(julia_exe_path)
    response_jl = _julia_string(response)
    predictors_jl = "[" + ", ".join(
        _julia_string(predictor) for predictor in predictors
    ) + "]"

    model_calls = {
        "lm": f"""
    # Ordinary Least Squares (OLS)
    y = data[:, {response_jl}]
    X = Matrix(data[:, {predictors_jl}])
    X = hcat(ones(size(X, 1)), X)  # add intercept

    beta = X \\ y
    yhat = X * beta
    residuals = y - yhat

    ss_total = sum((y .- mean(y)).^2)
    ss_residual = sum(residuals.^2)
    r_squared = 1 - ss_residual / ss_total
    rmse = sqrt(mean(residuals.^2))

    println("OLS Regression Results:")
    println("Coefficients:")
    println(beta)
    println("\\nRMSE: $(rmse)")
    println("R-squared: $(r_squared)")
    """,
        "lasso": f"""
    # Legacy lasso-labelled demonstration. This is not genuine Lasso:
    # it reports the OLS solution with a nominal lambda value.
    y = data[:, {response_jl}]
    X = Matrix(data[:, {predictors_jl}])
    X = hcat(ones(size(X, 1)), X)  # add intercept

    lambda = 0.01  # nominal legacy value; no Lasso penalty is applied
    beta = X \\ y
    yhat = X * beta
    residuals = y - yhat

    ss_total = sum((y .- mean(y)).^2)
    ss_residual = sum(residuals.^2)
    r_squared = 1 - ss_residual / ss_total
    rmse = sqrt(mean(residuals.^2))

    println("Legacy lasso-labelled demonstration (OLS coefficients; not genuine Lasso, lambda=$(lambda)):")
    println("Coefficients:")
    println(beta)
    println("\\nRMSE: $(rmse)")
    println("R-squared: $(r_squared)")
    """,
    }


    extract_code = ""
    if structured:
        extract_code = _JULIA_EXTRACT.replace(
            "__PREDICTORS__", predictors_jl).replace(
            "__MODEL__", _julia_string(canonical_model))
    with _temporary_julia_files() as (csv_path, jl_script_path, result_path):
        df.to_csv(csv_path, index=False, encoding="utf-8")
        encoder = _JULIA_JSON_ENCODER if structured else ""
        jl_script = encoder + f"""
    import Pkg

    for pkg in ["CSV", "DataFrames"]
        try
            eval(Meta.parse("using " * pkg))
        catch
            try
                Pkg.add(pkg)
                eval(Meta.parse("using " * pkg))
            catch err
                error("Required Julia package " * pkg *
                      " is unavailable and could not be installed: " *
                      sprint(showerror, err))
            end
        end
    end

    using LinearAlgebra
    using Statistics
    using CSV
    using DataFrames

    data = CSV.read({_julia_string(csv_path)}, DataFrame; normalizenames=false)

    {model_calls[canonical_model]}
    {extract_code}
    """
        with open(jl_script_path, "w", encoding="utf-8", newline="\n") as script:
            script.write(jl_script)
        if not structured:
            return _run_julia(julia_exe_path, jl_script_path)
        env = dict(os.environ)
        env["SIPY_RESULT_PATH"] = result_path
        error = None
        stdout = stderr = ""
        try:
            completed = _run_julia_process(
                julia_exe_path, jl_script_path, env=env)
            stdout, stderr = completed.stdout, completed.stderr
        except subprocess.CalledProcessError as exc:
            error = exc
            stdout, stderr = exc.stdout or "", exc.stderr or ""
        except OSError as exc:
            error = exc
        fragment, warnings = _read_fragment(result_path)
        fragment = fragment or {"summary": {}, "tables": [],
                                "figures": [], "metadata": {}}
        metadata = dict(fragment["metadata"])
        metadata["model"] = canonical_model
        metadata["requested_model"] = model_type
        if canonical_model == "lasso":
            metadata["note"] = ("Legacy lasso-labelled OLS demonstration; "
                                "not genuine Lasso.")
        existing_warnings = metadata.get("warnings", [])
        if not isinstance(existing_warnings, list) or not all(
                isinstance(item, str) for item in existing_warnings):
            warnings = warnings + [
                "sidecar metadata.warnings discarded: not a list of strings"]
            existing_warnings = []
        if warnings:
            metadata["warnings"] = list(existing_warnings) + warnings
        meaningful = _results.has_meaningful_content(fragment)
        if error is None:
            status, error_dict = "ok", None
        else:
            status = "partial" if meaningful else "error"
            error_dict = {"type": type(error).__name__,
                          "message": str(error),
                          "returncode": getattr(error, "returncode", None)}
        return _results.make_envelope(
            "julia", "regression", summary=fragment["summary"],
            tables=fragment["tables"], figures=fragment["figures"],
            stdout=stdout, stderr=stderr, status=status,
            error=error_dict, metadata=metadata)


def regression(df, response, predictors=None, model_type="ols",
               julia_exe_path="..\\portable_julia\\bin\\julia.exe"):
    """Legacy Julia regression returning a list of output lines."""
    return _regression_impl(df, response, predictors, model_type,
                            julia_exe_path, structured=False)


def regression_structured(df, response, predictors=None, model_type="ols",
                          julia_exe_path="..\\portable_julia\\bin\\julia.exe"):
    """Structured Julia regression returning a schema-1.0 envelope.

    Summary: n, rmse, r_squared. Table ``coefficients``: term, estimate.
    The ``lasso`` label is an OLS demonstration, noted in metadata.
    Execution failures return partial/error envelopes.
    """
    try:
        return _regression_impl(df, response, predictors, model_type,
                                julia_exe_path, structured=True)
    except OSError as error:
        return _results.make_envelope(
            "julia", "regression", status="error",
            error={"type": type(error).__name__,
                   "message": str(error), "returncode": None},
            metadata={"model": str(model_type).lower()})


def execute(
    jl_script_path,
    kwargs,
    julia_exe_path="..\\portable_julia\\bin\\julia.exe",
):
    """Execute a Julia script with keyword arguments as distinct argv values."""
    if kwargs is None:
        kwargs = {}
    if not hasattr(kwargs, "items"):
        raise TypeError("kwargs must be a mapping or None")
    extra_args = []
    for key, value in kwargs.items():
        extra_args.extend([f"--{key}", str(value)])
    return _run_julia(julia_exe_path, jl_script_path, extra_args)
