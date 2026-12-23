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


def _run_julia(julia_exe_path, jl_script_path, extra_args=()):
    """Run Julia with an argument list and return stdout as lines."""
    executable = _validate_executable(julia_exe_path)
    script = os.path.abspath(os.fspath(jl_script_path))
    if not os.path.isfile(script):
        raise FileNotFoundError(f"Julia script not found at {script}")
    command = [executable, "--startup-file=no", script]
    command.extend(str(argument) for argument in extra_args)
    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=True,
            shell=False,
        )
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
        yield csv_path, jl_script_path
    finally:
        try:
            shutil.rmtree(directory)
        except OSError as error:
            print(
                "Warning: could not remove temporary Julia files in "
                f"{directory}: {error}",
                file=sys.stderr,
            )


def regression(
    df,
    response,
    predictors=None,
    model_type="ols",
    julia_exe_path="..\\portable_julia\\bin\\julia.exe",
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
    julia_exe_path = _validate_executable(julia_exe_path)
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

    with _temporary_julia_files() as (csv_path, jl_script_path):
        df.to_csv(csv_path, index=False, encoding="utf-8")
        jl_script = f"""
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
    """
        with open(jl_script_path, "w", encoding="utf-8", newline="\n") as script:
            script.write(jl_script)
        return _run_julia(julia_exe_path, jl_script_path)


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
