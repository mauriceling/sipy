'''!
libsipy (R-Wrap): Collection of R-Based Functions for SiPy

Date created: 16th March 2025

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
import re
import shutil
import subprocess
import sys
import tempfile
import time as pytime

import pandas as pd

from libsipy import results as _results


_R_SYNTACTIC_NAME = re.compile(r"^[A-Za-z.][A-Za-z0-9._]*$")


def _r_string(value):
    """Return a safely quoted R string literal."""
    return json.dumps(str(value), ensure_ascii=False)


def _r_identifier(name):
    """Return an R identifier, backtick-quoting non-syntactic names."""
    name = str(name)
    if (
        _R_SYNTACTIC_NAME.match(name)
        and not re.match(r"^\.[0-9]", name)
        and name not in {
            "if", "else", "repeat", "while", "function", "for", "in", "next",
            "break", "TRUE", "FALSE", "NULL", "Inf", "NaN", "NA",
            "NA_integer_", "NA_real_", "NA_complex_", "NA_character_",
        }
    ):
        return name
    return "`" + name.replace("\\", "\\\\").replace("`", "\\`") + "`"


def _validate_executable(rscript_exe_path):
    if not rscript_exe_path:
        raise FileNotFoundError("Rscript executable was not provided or found")
    path = os.path.abspath(os.fspath(rscript_exe_path))
    if not os.path.isfile(path):
        raise FileNotFoundError(f"Rscript executable not found at {path}")
    if not os.access(path, os.X_OK):
        raise PermissionError(f"Rscript executable is not accessible: {path}")
    return path


def _run_rscript_process(rscript_exe_path, r_script_path, extra_args=(),
                         env=None):
    """Shared lower-level executor; raises the original exception."""
    executable = _validate_executable(rscript_exe_path)
    script = os.path.abspath(os.fspath(r_script_path))
    if not os.path.isfile(script):
        raise FileNotFoundError(f"R script not found at {script}")
    command = [executable, "--vanilla", script]
    command.extend(str(argument) for argument in extra_args)
    return subprocess.run(
        command, capture_output=True, text=True, encoding="utf-8",
        errors="replace", check=True, shell=False, env=env)


def _run_rscript(rscript_exe_path, r_script_path, extra_args=()):
    """Run Rscript with an argument list and return stdout as lines.

    Non-zero exits raise ``subprocess.CalledProcessError`` with stdout and
    stderr preserved.  Launch failures propagate as their original OSError.
    """
    try:
        result = _run_rscript_process(
            rscript_exe_path, r_script_path, extra_args)
    except subprocess.CalledProcessError as error:
        print(f"Error running R script (exit code {error.returncode}):", file=sys.stderr)
        if error.stdout:
            print(f"STDOUT:\n{error.stdout}", file=sys.stderr)
        if error.stderr:
            print(f"STDERR:\n{error.stderr}", file=sys.stderr)
        raise
    if result.stderr:
        print(result.stderr, file=sys.stderr, end="" if result.stderr.endswith("\n") else "\n")
    return result.stdout.strip().splitlines()


@contextlib.contextmanager
def _temporary_r_files(prefix):
    """Yield unique CSV/script paths in a temporary directory.

    Cleanup is best-effort and reported as a warning; it never masks an
    earlier execution or validation failure.
    """
    directory = tempfile.mkdtemp(prefix="sipy-r-")
    csv_path = os.path.join(directory, "data.csv")
    r_script_path = os.path.join(directory, f"{prefix}_script.R")
    try:
        yield csv_path, r_script_path, os.path.join(directory, "result.json")
    finally:
        try:
            shutil.rmtree(directory)
        except OSError as error:
            print(
                f"Warning: could not remove temporary R files in {directory}: {error}",
                file=sys.stderr,
            )


def _validate_dataframe(df, required_columns=()):
    if not isinstance(df, pd.DataFrame):
        raise TypeError("df must be a pandas DataFrame")
    if df.empty or len(df.columns) == 0:
        raise ValueError("df must not be empty")
    if df.columns.duplicated().any():
        raise ValueError("df must not contain duplicate column names")
    missing = [column for column in required_columns if column not in df.columns]
    if missing:
        raise ValueError(f"Missing DataFrame column(s): {missing}")


def _normalise_names(value, argument, *, required=False):
    if value is None:
        names = []
    elif isinstance(value, str):
        names = [value]
    else:
        try:
            names = list(value)
        except TypeError as error:
            raise TypeError(f"{argument} must be a string or iterable of strings") from error
    if any(not isinstance(name, str) or not name for name in names):
        raise ValueError(f"{argument} must contain non-empty strings")
    if required and not names:
        raise ValueError(f"{argument} must not be empty")
    return names


def _write_dataframe_csv(df, csv_path):
    df.to_csv(csv_path, index=False, encoding="utf-8")


def _read_csv_code(csv_path):
    return (
        f"read.csv({_r_string(csv_path)}, fileEncoding=\"UTF-8\", "
        "check.names=FALSE)"
    )


def _write_r_script(r_script_path, r_script):
    with open(r_script_path, "w", encoding="utf-8", newline="\n") as script_file:
        script_file.write(r_script)

def ensure_r_package(package_name):
    return f"""
    if (!requireNamespace("{package_name}", quietly = TRUE)) {{
        install.packages("{package_name}", repos="https://cloud.r-project.org")
    }}
    """

_R_JSON_ENCODER = r"""
sipy_warnings <- character(0)
sipy_json_escape <- function(s) {
  s <- gsub("\\", "\\\\", s, fixed=TRUE)
  s <- gsub('"', '\\"', s, fixed=TRUE)
  s <- gsub("\n", "\\n", s, fixed=TRUE)
  s <- gsub("\r", "\\r", s, fixed=TRUE)
  s <- gsub("\t", "\\t", s, fixed=TRUE)
  s
}
sipy_json_value <- function(v, field="value") {
  if (length(v) == 0 || (length(v) == 1 && is.na(v) && !is.nan(v))) {
    "null"
  } else if (is.logical(v)) {
    ifelse(v, "true", "false")
  } else if (is.numeric(v)) {
    if (is.finite(v)) format(v, digits=15, scientific=FALSE, trim=TRUE)
    else {
      sipy_warnings <<- c(sipy_warnings,
        paste0(field, ": non-finite value converted to null"))
      "null"
    }
  } else if (is.factor(v)) {
    paste0('"', sipy_json_escape(as.character(v)), '"')
  } else if (inherits(v, c("Date", "POSIXct", "POSIXlt"))) {
    paste0('"', format(v, "%Y-%m-%dT%H:%M:%S"), '"')
  } else {
    paste0('"', sipy_json_escape(as.character(v)), '"')
  }
}
sipy_write_fragment <- function(summary_json, tables_json, metadata_json) {
  path <- Sys.getenv("SIPY_RESULT_PATH")
  if (nzchar(path)) {
    warnings_json <- paste0("[", paste(vapply(sipy_warnings,
      function(w) sipy_json_value(w), character(1)), collapse=","), "]")
    metadata_json <- sub('}$', '', metadata_json)
    sep <- if (metadata_json == '{') '' else ','
    fragment <- paste0('{"summary":', summary_json,
      ',"tables":', tables_json, ',"figures":[],"metadata":',
      metadata_json, sep, '"warnings":', warnings_json, '}}')
    writeLines(fragment, path, useBytes=TRUE)
  }
}
"""


def _read_fragment(path):
    """Read canonical sidecar fragment; return (fragment, warnings)."""
    warnings = []
    if not os.path.isfile(path):
        return None, ["structured sidecar missing: no fragment written"]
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
            _results.make_envelope("r", "regression", tables=[table])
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
            _results.make_envelope("r", "regression", figures=[figure])
        except (ValueError, TypeError):
            warnings.append("invalid sidecar figure discarded")
        else:
            figures.append(figure)
    return {"summary": summary, "tables": tables,
            "figures": figures, "metadata": metadata}, warnings


def _structured_run(rscript_exe_path, r_script_path, result_path,
                    operation, metadata_extra):
    env = dict(os.environ)
    env["SIPY_RESULT_PATH"] = result_path
    error = None
    stdout = stderr = ""
    try:
        completed = _run_rscript_process(
            rscript_exe_path, r_script_path, env=env)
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
    metadata.update(metadata_extra)
    existing = metadata.get("warnings", [])
    if not isinstance(existing, list) or not all(
            isinstance(item, str) for item in existing):
        warnings = warnings + [
            "sidecar metadata.warnings discarded: not a list of strings"]
        existing = []
    if warnings:
        metadata["warnings"] = list(existing) + warnings
    meaningful = _results.has_meaningful_content(fragment)
    if error is None:
        status, error_dict = "ok", None
    else:
        status = "partial" if meaningful else "error"
        error_dict = {"type": type(error).__name__,
                      "message": str(error),
                      "returncode": getattr(error, "returncode", None)}
    return _results.make_envelope(
        "r", operation, summary=fragment["summary"],
        tables=fragment["tables"], figures=fragment["figures"],
        stdout=stdout, stderr=stderr, status=status,
        error=error_dict, metadata=metadata)


def _error_envelope(operation, error, metadata):
    return _results.make_envelope(
        "r", operation, status="error",
        error={"type": type(error).__name__, "message": str(error),
               "returncode": None}, metadata=metadata)



def _anova_extract(method, response_code, factors_code, covariates_code):
    if method in {"anova", "ancova"}:
        return r"""
        sipy_tab <- summary(model)[[1]]
        sipy_rows <- vapply(seq_len(nrow(sipy_tab)), function(i) {
          paste0("[", sipy_json_value(trimws(rownames(sipy_tab)[i])), ",",
            sipy_json_value(sipy_tab[i, "Df"], "anova.df"), ",",
            sipy_json_value(sipy_tab[i, "Sum Sq"], "anova.sum_sq"), ",",
            sipy_json_value(sipy_tab[i, "Mean Sq"], "anova.mean_sq"), ",",
            sipy_json_value(sipy_tab[i, "F value"], "anova.f_value"), ",",
            sipy_json_value(sipy_tab[i, "Pr(>F)"], "anova.p_value"), "]")
        }, character(1))
        sipy_write_fragment(
          paste0('{"n":', sipy_json_value(nobs(model), "summary.n"), "}"),
          paste0('[{"name":"anova","columns":["term","df","sum_sq",',
                 '"mean_sq","f_value","p_value"],"rows":[',
                 paste(sipy_rows, collapse=","), "]}]"),
          paste0('{"method":', sipy_json_value(METHOD), "}"))
        """.replace("METHOD", _r_string(method))
    if method == "kruskal":
        cols = ", ".join(_r_string(c) for c in
                         [response_code] + factors_code)
        # response/factor codes may be backticked; use data columns by position via model frame alternative:
        return r"""
        sipy_n <- sum(complete.cases(data[, c(COLS), drop=FALSE]))
        sipy_write_fragment(
          paste0('{"statistic":',
            sipy_json_value(unname(model$statistic), "summary.statistic"),
            ',"df":', sipy_json_value(unname(model$parameter), "summary.df"),
            ',"p_value":', sipy_json_value(model$p.value, "summary.p_value"),
            ',"n":', sipy_json_value(sipy_n, "summary.n"), "}"),
          "[]",
          paste0('{"method":"kruskal","test":',
                 sipy_json_value(model$method), "}"))
        """.replace("COLS", cols)
    if method == "friedman":
        return r"""
        sipy_write_fragment(
          paste0('{"statistic":',
            sipy_json_value(unname(model$statistic), "summary.statistic"),
            ',"df":', sipy_json_value(unname(model$parameter), "summary.df"),
            ',"p_value":', sipy_json_value(model$p.value, "summary.p_value"),
            ',"n_blocks":', sipy_json_value(nrow(response_matrix), "summary.n_blocks"),
            ',"n_treatments":', sipy_json_value(ncol(response_matrix), "summary.n_treatments"),
            "}"),
          "[]", '{"method":"friedman"}')
        """
    # welch
    cols = ", ".join(_r_string(c) for c in [response_code, factors_code[0]])
    return r"""
    sipy_n <- sum(complete.cases(data[, c(COLS), drop=FALSE]))
    sipy_write_fragment(
      paste0('{"f_statistic":',
        sipy_json_value(unname(model$statistic), "summary.f_statistic"),
        ',"df_num":', sipy_json_value(unname(model$parameter[1]), "summary.df_num"),
        ',"df_den":', sipy_json_value(unname(model$parameter[2]), "summary.df_den"),
        ',"p_value":', sipy_json_value(model$p.value, "summary.p_value"),
        ',"n":', sipy_json_value(sipy_n, "summary.n"), "}"),
      "[]", '{"method":"welch"}')
    """.replace("COLS", cols)


_REGRESSION_EXTRACT_LM = r"""
sipy_coef <- summary(model)$coefficients
sipy_rows <- vapply(seq_len(nrow(sipy_coef)), function(i) {
  paste0("[", sipy_json_value(trimws(rownames(sipy_coef)[i])), ",",
    sipy_json_value(sipy_coef[i, 1], paste0("coefficients.", rownames(sipy_coef)[i])),
    ",", sipy_json_value(sipy_coef[i, 2], "coefficients.std_error"), ",",
    sipy_json_value(sipy_coef[i, 3], "coefficients.statistic"), ",",
    sipy_json_value(sipy_coef[i, 4], "coefficients.p_value"), "]")
}, character(1))
sipy_f <- summary(model)$fstatistic
sipy_f_p <- if (is.null(sipy_f)) NA else
  pf(sipy_f[1], sipy_f[2], sipy_f[3], lower.tail=FALSE)
sipy_write_fragment(
  paste0('{"n":', sipy_json_value(nobs(model), "summary.n"),
    ',"r_squared":', sipy_json_value(summary(model)$r.squared, "summary.r_squared"),
    ',"adj_r_squared":', sipy_json_value(summary(model)$adj.r.squared, "summary.adj_r_squared"),
    ',"residual_std_error":', sipy_json_value(summary(model)$sigma, "summary.residual_std_error"),
    ',"f_statistic":', sipy_json_value(if (is.null(sipy_f)) NA else unname(sipy_f[1]), "summary.f_statistic"),
    ',"f_p_value":', sipy_json_value(sipy_f_p, "summary.f_p_value"), "}"),
  paste0('[{"name":"coefficients","columns":["term","estimate",',
         '"std_error","statistic","p_value"],"rows":[',
         paste(sipy_rows, collapse=","), "]}]"),
  paste0('{"model":', sipy_json_value(MODEL), "}"))
"""

_REGRESSION_EXTRACT_GLM = r"""
sipy_coef <- summary(model)$coefficients
sipy_rows <- vapply(seq_len(nrow(sipy_coef)), function(i) {
  paste0("[", sipy_json_value(trimws(rownames(sipy_coef)[i])), ",",
    sipy_json_value(sipy_coef[i, 1], paste0("coefficients.", rownames(sipy_coef)[i])),
    ",", sipy_json_value(sipy_coef[i, 2], "coefficients.std_error"), ",",
    sipy_json_value(sipy_coef[i, 3], "coefficients.statistic"), ",",
    sipy_json_value(sipy_coef[i, 4], "coefficients.p_value"), "]")
}, character(1))
sipy_disp <- summary(model)$dispersion
sipy_write_fragment(
  paste0('{"n":', sipy_json_value(nobs(model), "summary.n"),
    ',"aic":', sipy_json_value(model$aic, "summary.aic"),
    ',"deviance":', sipy_json_value(model$deviance, "summary.deviance"),
    ',"null_deviance":', sipy_json_value(model$null.deviance, "summary.null_deviance"),
    ',"dispersion":', sipy_json_value(sipy_disp, "summary.dispersion"), "}"),
  paste0('[{"name":"coefficients","columns":["term","estimate",',
         '"std_error","statistic","p_value"],"rows":[',
         paste(sipy_rows, collapse=","), "]}]"),
  paste0('{"model":', sipy_json_value(MODEL), "}"))
"""


def _anova_impl(df, response, factors, method="anova", covariates=None, posthoc_tests=None, plots=None, rscript_exe_path="..\\portable_R\\bin\\Rscript.exe", structured=False):
    method = str(method).lower()
    valid_methods = {
        "ancova", "anova", "friedman", "kruskal", "mancova", "manova",
        "mixed", "permutation", "repeated", "welch",
    }
    if method not in valid_methods:
        raise ValueError(f"Invalid method specified: {method}")
    factors = _normalise_names(factors, "factors", required=True)
    covariates = _normalise_names(covariates, "covariates")
    plots = _normalise_names(plots, "plots")
    if method in {"ancova", "mancova"} and not covariates:
        raise ValueError(f"covariates are required for method '{method}'")
    if method in {"mancova", "manova"}:
        response_names = _normalise_names(response, "response", required=True)
    else:
        if not isinstance(response, str) or not response:
            raise ValueError("response must be a non-empty string")
        response_names = [response]
    required_columns = response_names + factors + covariates
    if method in {"friedman", "mixed", "repeated"}:
        required_columns.append("subject")
    _validate_dataframe(df, required_columns)
    if structured and method not in {"anova", "ancova", "kruskal",
                                     "friedman", "welch"}:
        raise ValueError(
            f"method '{method}' is stdout-only in structured results")
    rscript_exe_path = _validate_executable(rscript_exe_path)

    response_code = _r_identifier(response_names[0])
    response_codes = [_r_identifier(name) for name in response_names]
    factors_code = [_r_identifier(name) for name in factors]
    covariates_code = [_r_identifier(name) for name in covariates]
    epoch = str(int(pytime.time()))

    with _temporary_r_files("anova") as (csv_path, r_script_path, result_path):
        _write_dataframe_csv(df, csv_path)

        factors_formula = " + ".join(factors_code)
        interaction_formula = " * ".join(factors_code)
        response_formula = f"{response_code} ~ {interaction_formula}" if len(factors_code) > 1 else f"{response_code} ~ {factors_formula}"
        covariates_formula = " + ".join(covariates_code)

        if (posthoc_tests is None) or posthoc_tests == "all":
            posthoc_tests = ["dunn", "games-howell", "lsd", "mixed-posthoc", "pairwise", "perm", "scheffe", "tukey", "wilcoxon"]

        posthoc_code = ""
        if posthoc_tests and factors:
            posthoc_code += f"""
            if (length(unique(data${factors_code[0]})) > 2) {{
            """
            if "dunn" in posthoc_tests and method == "kruskal":
                posthoc_code += f"""
                {ensure_r_package('dunn.test')}
                library(dunn.test)
                print("Dunn's posthoc test:")
                dunn.test::dunn.test(data${response_code}, data${factors_code[0]}, method = "bonferroni")
                """
            if "games-howell" in posthoc_tests and method == "welch":
                posthoc_code += f"""
                {ensure_r_package('PMCMRplus')}
                library(PMCMRplus)
                print("Games-Howell posthoc test:")
                print(gamesHowellTest({response_code} ~ {factors_code[0]}, data=data))
                """
            if "lsd" in posthoc_tests and method in ["anova", "ancova"]:
                posthoc_code += f"""
                if (!requireNamespace("agricolae", quietly = TRUE)) install.packages("agricolae", repos="https://cloud.r-project.org")
                library(agricolae)
                print("LSD posthoc test:")
                lsd_model <- aov({response_code} ~ {factors_code[0]}, data=data)
                print(LSD.test(lsd_model, {_r_string(factors[0])}, p.adj="none"))
                """
            if "mixed-posthoc" in posthoc_tests and method == "mixed":
                posthoc_code += f"""
                {ensure_r_package('emmeans')}
                {ensure_r_package('multcomp')}
                library(emmeans)
                library(multcomp)

                print("Estimated Marginal Means and Pairwise Comparisons (Bonferroni-adjusted):")
                emms <- emmeans(model, pairwise ~ {factors_code[0]}, adjust = "bonferroni")
                print(emms)
                """
            if "pairwise" in posthoc_tests:
                posthoc_code += f"""
                print("Pairwise t-test posthoc (Bonferroni):")
                print(pairwise.t.test(data${response_code}, data${factors_code[0]}, p.adjust.method = "bonferroni"))
                """
            if "perm" in posthoc_tests and method == "permutation":
                posthoc_code += f"""
                {ensure_r_package('RVAideMemoire')}
                library(RVAideMemoire)
                print("Pairwise Permutation t-tests posthoc (Bonferroni):")
                print(pairwise.perm.t.test(data${response_code}, data${factors_code[0]}))
                """
            if "scheffe" in posthoc_tests and method in ["anova", "ancova"]:
                posthoc_code += f"""
                {ensure_r_package('agricolae')}
                library(agricolae)
                print("Scheffe posthoc test:")
                scheffe_model <- aov({response_code} ~ {factors_code[0]}, data=data)
                print(scheffe.test(scheffe_model, {_r_string(factors[0])}))
                """
            if "tukey" in posthoc_tests and method in ["anova", "ancova"]:
                posthoc_code += f"""
                print("Tukey HSD posthoc:")
                tukey_model <- aov({response_code} ~ {factors_code[0]}, data=data)
                print(TukeyHSD(tukey_model))
                """
            if "wilcoxon" in posthoc_tests:
                posthoc_code += f"""
                print("Pairwise Wilcoxon Tests (Bonferroni):")
                print(pairwise.wilcox.test(data${response_code}, data${factors_code[0]}, p.adjust.method='bonferroni'))
                """
            posthoc_code += "}"

        models = {
            "ancova": f"""
                model <- aov({response_code} ~ {interaction_formula} + {covariates_formula}, data=data)
                print(summary(model))
                {posthoc_code}
            """,
            "anova": f"""
                model <- aov({response_formula}, data=data)
                print(summary(model))
                {posthoc_code}
            """,
            # friedman not working
            "friedman": f"""
                {ensure_r_package('tidyr')}
                {ensure_r_package('dplyr')}
                library(tidyr)
                library(dplyr)

                data <- {_read_csv_code(csv_path)}
                data${factors_code[0]} <- as.factor(data${factors_code[0]})

                wide_data <- data %>%
                    select(subject, {factors_code[0]}, {response_code}) %>%
                    pivot_wider(names_from = {factors_code[0]}, values_from = {response_code})

                wide_data <- na.omit(wide_data)
                if (nrow(wide_data) == 0) {{
                    stop("No complete blocks found for Friedman test.")
                }}

                response_matrix <- as.matrix(wide_data[, -1])
                model <- friedman.test(response_matrix)
                print(model)
            """,
            "kruskal": f"""
                model <- kruskal.test({response_formula}, data=data)
                print(model)
                {posthoc_code}
            """,
            "mancova": f"""
                model <- manova(cbind({', '.join(response_codes)}) ~ {interaction_formula} + {covariates_formula}, data=data)
                print(summary(model))
                {posthoc_code}
            """,
            "manova": f"""
                model <- manova(cbind({', '.join(response_codes)}) ~ {interaction_formula}, data=data)
                print(summary(model))
                {posthoc_code}
            """,
            # mixed not working
            "mixed": f"""
                {ensure_r_package('lme4')}
                library(lme4)
                data <- {_read_csv_code(csv_path)}
                data${factors_code[0]} <- as.factor(data${factors_code[0]})

                model <- lmer({response_code} ~ {factors_formula} + (1|subject), data=data)
                print(summary(model))
                {posthoc_code}
                """,
            "permutation": f"""
                {ensure_r_package('lmPerm')}
                library(lmPerm)

                data <- {_read_csv_code(csv_path)}
                data${factors_code[0]} <- as.factor(data${factors_code[0]})

                model <- aovp({response_formula}, data=data)
                print(summary(model))
                {posthoc_code}
            """,
            # repeated not working
            "repeated": f"""
                data <- {_read_csv_code(csv_path)}
                data${factors_code[0]} <- as.factor(data${factors_code[0]})

                model <- aov({response_code} ~ {factors_code[0]} + Error(subject/{factors_code[0]}), data=data)
                print(summary(model))
                {posthoc_code}
            """,
            "welch": f"""
                model <- oneway.test({response_code} ~ {factors_code[0]}, data=data)
                print(model)
                {posthoc_code}
            """,
        }

        conversion_code = ""
        for f in factors_code:
            conversion_code = conversion_code + """
                data$%s <- as.factor(data$%s)""" % (f, f)
        for c in covariates_code:
            conversion_code = conversion_code + """
                data$%s <- as.numeric(data$%s)""" % (c, c)

        extract_code = _anova_extract(method, response, factors, covariates) if structured else ""
        encoder = (_R_JSON_ENCODER + "\nSys.setenv(SIPY_RESULT_PATH = " + _r_string(result_path) + ")\n") if structured else ""
        r_script = encoder + f"""
        data <- {_read_csv_code(csv_path)}

        {conversion_code}

        {models[method]}
        {extract_code}
        """

        if "diagnostic" in plots and method in ["ancova", "anova", "mixed", "permutation", "repeated"]:
            r_script = r_script + f"""
                residuals <- residuals(model)
                fitted <- fitted.values(model)

                if (!is.null(residuals) && all(!is.na(residuals))) {{
                    pdf("e{epoch}-diagnostic_plot-{method}.pdf")
                    diagnostics_anova <- function(residuals, fitted, label) {{
                        par(mfrow=c(1, 2))

                        qqnorm(residuals, main=paste("QQ-Plot:", label))
                        qqline(residuals, col="red")

                        plot(fitted, residuals,
                             main=paste("Residuals vs Fitted:", label),
                             xlab="Fitted values", ylab="Residuals", pch=19, col="darkblue")
                        abline(h=0, col="red", lty=2)

                        par(mfrow=c(1,1))
                    }}
                    diagnostics_anova(residuals, fitted, "{method}")
                    dev.off()
                }} else {{
                    cat("Residuals are missing or invalid. Skipping diagnostic plots.\\n")
                }}
                """

        _write_r_script(r_script_path, r_script)
        if structured:
            return _structured_run(
                rscript_exe_path, r_script_path, result_path,
                "anova", {"method": method})
        return _run_rscript(rscript_exe_path, r_script_path)


def anova(df, response, factors, method="anova", covariates=None,
          posthoc_tests=None, plots=None,
          rscript_exe_path="..\\portable_R\\bin\\Rscript.exe"):
    """Legacy R ANOVA returning a list of output lines."""
    return _anova_impl(df, response, factors, method, covariates,
                       posthoc_tests, plots, rscript_exe_path,
                       structured=False)


def anova_structured(df, response, factors, method="anova",
                     covariates=None, posthoc_tests=None, plots=None,
                     rscript_exe_path="..\\portable_R\\bin\\Rscript.exe"):
    """Structured R ANOVA envelope (anova/ancova/kruskal/friedman/welch)."""
    try:
        return _anova_impl(df, response, factors, method, covariates,
                           posthoc_tests, plots, rscript_exe_path,
                           structured=True)
    except OSError as error:
        return _error_envelope("anova", error,
                               {"method": str(method).lower()})


def _regression_impl(df, response, predictors=None, model_type="lm", rscript_exe_path="/usr/local/bin/Rscript", structured=False):
    """"
    Runs a regression in R using subprocess with a specific R executable.
    Supports lm, glm, poisson, negbinom, multinom, polr, hurdle, zeroinfl,
    randomForest, svm, lasso, ridge, svr, decision tree, gradient boosting, ElasticNet.

    Parameters:
    df (pd.DataFrame): The DataFrame containing the data.
    response (str): The response variable.
    predictors (list, optional): List of predictor variables. If None, uses all other columns.
    model_type (str, optional): The regression model type. Default is "lm".
    rscript_exe_path (str, optional): Path to Rscript.exe (Windows) or Rscript (Linux/Mac). Defaults to "..\\portable_R\\bin\\Rscript.exe".

    Returns:
    list: Output from R as a list of strings.
    """

    model_type = str(model_type).lower()
    valid_model_types = {
        "lm", "poisson", "negbinom", "multinom", "polr", "hurdle",
        "zeroinfl", "randomforest", "svm", "lasso", "ridge", "svr",
        "decision_tree", "gradient_boosting", "elasticnet",
        "probit_regression", "cloglog_regression", "gamma_regression",
        "inverse_gaussian", "quasi_poisson", "quasi_binomial",
        "tweedie_regression",
    }
    if model_type not in valid_model_types:
        raise ValueError(f"Invalid model_type: {model_type}")
    if not isinstance(response, str) or not response:
        raise ValueError("response must be a non-empty string")
    _validate_dataframe(df, [response])
    if predictors is None:
        predictors = [col for col in df.columns if col != response]
    predictors = _normalise_names(predictors, "predictors", required=True)
    _validate_dataframe(df, predictors)
    structured_models = {"lm", "poisson", "quasi_poisson",
                         "quasi_binomial", "gamma_regression",
                         "inverse_gaussian", "probit_regression",
                         "cloglog_regression", "tweedie_regression"}
    if structured and model_type not in structured_models:
        raise ValueError(
            f"model_type '{model_type}' is stdout-only in structured results")
    rscript_exe_path = _validate_executable(rscript_exe_path)
    response_code = _r_identifier(response)
    predictors_code = [_r_identifier(name) for name in predictors]
    formula = f"{response_code} ~ {' + '.join(predictors_code)}"

    with _temporary_r_files("regression") as (csv_path, r_script_path, result_path):
        _write_dataframe_csv(df, csv_path)

        # Handling small datasets for GBM
        gbm_adjustment = """
        if (nrow(data) < 10) {
            n_minobsinnode <- 1
            bag_fraction <- 0.5
        } else {
            n_minobsinnode <- min(10, floor(nrow(data) / 3))
            bag_fraction <- 0.75
        }
        """

        model_calls = {
            "lm": f"model <- lm({formula}, data=data)",
            "poisson": f"model <- glm({formula}, data=data, family=poisson())",
            "negbinom": f"{ensure_r_package('MASS')} model <- MASS::glm.nb({formula}, data=data)",
            "multinom": f"{ensure_r_package('nnet')} model <- nnet::multinom({formula}, data=data)",
            "polr": f"""
                {ensure_r_package('MASS')}
                data${response_code} <- as.factor(data${response_code})  # Convert to factor
                if (length(unique(data${response_code})) >= 3) {{
                    model <- MASS::polr({formula}, data=data)
                }} else {{
                    stop("Error: polr() requires the response to have at least 3 levels.")
                }}
            """,
            "hurdle": f"{ensure_r_package('pscl')} model <- pscl::hurdle({formula}, data=data)",
            "zeroinfl": f"{ensure_r_package('pscl')} model <- pscl::zeroinfl({formula}, data=data)",
            "randomforest": f"{ensure_r_package('randomForest')} model <- randomForest::randomForest({formula}, data=data)",
            "svm": f"{ensure_r_package('e1071')} model <- e1071::svm({formula}, data=data)",
            "lasso": f"""
                {ensure_r_package('glmnet')}
                X <- model.matrix({formula}, data)[,-1]
                Y <- data${response_code}
                model <- glmnet::cv.glmnet(X, Y, alpha=1)
            """,
            "ridge": f"""
                {ensure_r_package('glmnet')}
                X <- model.matrix({formula}, data)[,-1]
                Y <- data${response_code}
                model <- glmnet::cv.glmnet(X, Y, alpha=0)
            """,
            "svr": f"""
                {ensure_r_package('e1071')}
                model <- e1071::svm({formula}, data=data)
            """,
            "decision_tree": f"""
                {ensure_r_package('rpart')}
                model <- rpart::rpart({formula}, data=data)
            """,
            "gradient_boosting": f"""
                {ensure_r_package('gbm')}
                {gbm_adjustment}
                model <- gbm::gbm({formula}, data=data, n.trees=100, interaction.depth=3, shrinkage=0.01, n.minobsinnode=n_minobsinnode, bag.fraction=bag_fraction)
            """,
            "elasticnet": f"""
                {ensure_r_package('glmnet')}
                X <- model.matrix({formula}, data)[,-1]
                Y <- data${response_code}
                model <- glmnet::cv.glmnet(X, Y, alpha=0.5)
            """,
            "probit_regression": f"""
                model <- glm({formula}, data=data, family=binomial(link="probit"))
            """,
            "cloglog_regression": f"model <- glm({formula}, data=data, family=binomial(link='cloglog'))",
            "gamma_regression": f"model <- glm({formula}, data=data, family=Gamma(link='log'))",
            "inverse_gaussian": f"model <- glm({formula}, data=data, family=inverse.gaussian(link='log'))",
            "quasi_poisson": f"model <- glm({formula}, data=data, family=quasipoisson())",
            "quasi_binomial": f"model <- glm({formula}, data=data, family=quasibinomial())",
            "tweedie_regression": f"""
                {ensure_r_package('statmod')}
                library(statmod)
                model <- glm({formula}, data=data, family=statmod::tweedie(var.power=1.5, link.power=0))
            """,
        }

        extract_code = ""
        encoder = ""
        if structured:
            encoder = (_R_JSON_ENCODER
                       + "\nSys.setenv(SIPY_RESULT_PATH = "
                       + _r_string(result_path) + ")\n")
            template = (_REGRESSION_EXTRACT_LM if model_type == "lm"
                        else _REGRESSION_EXTRACT_GLM)
            extract_code = template.replace("MODEL", _r_string(model_type))
        r_script = encoder + f"""
        data <- {_read_csv_code(csv_path)}
        {model_calls[model_type]}
        summary(model)
        {extract_code}
        """

        _write_r_script(r_script_path, r_script)
        if structured:
            return _structured_run(
                rscript_exe_path, r_script_path, result_path,
                "regression", {"model": model_type})
        return _run_rscript(rscript_exe_path, r_script_path)


def regression(df, response, predictors=None, model_type="lm",
               rscript_exe_path="/usr/local/bin/Rscript"):
    """Legacy R regression returning a list of output lines."""
    return _regression_impl(df, response, predictors, model_type,
                            rscript_exe_path, structured=False)


def regression_structured(df, response, predictors=None, model_type="lm",
                          rscript_exe_path="/usr/local/bin/Rscript"):
    """Structured R regression envelope for lm and agreed GLM families."""
    try:
        return _regression_impl(df, response, predictors, model_type,
                                rscript_exe_path, structured=True)
    except OSError as error:
        return _error_envelope("regression", error,
                               {"model": str(model_type).lower()})

_SURVIVAL_MODELS = {
    "kaplan-meier": "fit", "log-rank": "logrank", "cox": "cox_model",
    "cox-interaction": "interaction_model", "frailty-cox": "frailty_model",
    "left-truncated-cox": "cox_lt_model",
    "time-dependent-cox": "cox_td_model",
}


def _survival_extract(method):
    model = _SURVIVAL_MODELS[method]
    if method == "kaplan-meier":
        return r"""
        sipy_sf <- summary(fit)
        sipy_strata <- if (is.null(sipy_sf$strata)) rep("all", length(sipy_sf$time))
          else as.character(sipy_sf$strata)
        sipy_rows <- vapply(seq_along(sipy_sf$time), function(i) {
          paste0("[", sipy_json_value(sipy_strata[i]), ",",
            sipy_json_value(sipy_sf$time[i], "survival.time"), ",",
            sipy_json_value(sipy_sf$n.risk[i], "survival.n_risk"), ",",
            sipy_json_value(sipy_sf$n.event[i], "survival.n_event"), ",",
            sipy_json_value(sipy_sf$n.censor[i], "survival.n_censor"), ",",
            sipy_json_value(sipy_sf$surv[i], "survival.survival"), ",",
            sipy_json_value(sipy_sf$std.err[i], "survival.std_error"), ",",
            sipy_json_value(sipy_sf$lower[i], "survival.lower"), ",",
            sipy_json_value(sipy_sf$upper[i], "survival.upper"), "]")
        }, character(1))
        sipy_tables <- paste0('[{"name":"survival","columns":',
          '["strata","time","n_risk","n_event","n_censor",',
          '"survival","std_error","lower","upper"],"rows":[',
          paste(sipy_rows, collapse=","), "]}]")
        sipy_summary <- paste0('{"n":', sipy_json_value(sum(fit$n), "summary.n"),
          ',"n_events":', sipy_json_value(sum(sipy_sf$n.event), "summary.n_events"), '}')
        sipy_write_fragment(sipy_summary, sipy_tables, '{}')
        """
    if method == "log-rank":
        return r"""
        sipy_df <- length(logrank$n) - 1
        sipy_groups <- names(logrank$n)
        if (is.null(sipy_groups)) sipy_groups <- as.character(seq_along(logrank$n))
        sipy_obs <- as.numeric(logrank$obs); sipy_exp <- as.numeric(logrank$exp)
        sipy_rows <- vapply(seq_along(sipy_obs), function(i) {
          paste0("[", sipy_json_value(sipy_groups[i]), ",",
            sipy_json_value(sipy_obs[i], "observed_expected.observed"), ",",
            sipy_json_value(sipy_exp[i], "observed_expected.expected"), "]")
        }, character(1))
        sipy_tables <- paste0('[{"name":"observed_expected","columns":',
          '["group","observed","expected"],"rows":[',
          paste(sipy_rows, collapse=","), "]}]")
        sipy_summary <- paste0('{"chisq":',
          sipy_json_value(unname(logrank$chisq), "summary.chisq"),
          ',"df":', sipy_json_value(sipy_df, "summary.df"),
          ',"p_value":', sipy_json_value(
            pchisq(logrank$chisq, sipy_df, lower.tail=FALSE), "summary.p_value"),
          ',"n":', sipy_json_value(sum(logrank$n), "summary.n"),
          ',"n_events":', sipy_json_value(sum(sipy_obs), "summary.n_events"), '}')
        sipy_write_fragment(sipy_summary, sipy_tables, '{}')
        """
    return r"""
        sipy_fit <- MODEL_PLACEHOLDER
        sipy_s <- summary(sipy_fit)
        sipy_coef <- sipy_s$coefficients
        sipy_ci <- sipy_s$conf.int
        sipy_col <- function(mat, names) {
          for (nm in names) if (!is.null(mat) && nm %in% colnames(mat))
            return(as.numeric(mat[, nm]))
          rep(NA_real_, if (is.null(mat)) 0 else nrow(mat))
        }
        sipy_terms <- if (is.null(sipy_coef)) character(0)
          else trimws(rownames(sipy_coef))
        sipy_vals <- list(
          coef=sipy_col(sipy_coef, "coef"),
          exp_coef=sipy_col(sipy_coef, "exp(coef)"),
          std_error=sipy_col(sipy_coef, c("se(coef)", "se2")),
          z=sipy_col(sipy_coef, "z"),
          p_value=sipy_col(sipy_coef, c("Pr(>|z|)", "p")),
          chisq=sipy_col(sipy_coef, "Chisq"),
          df=sipy_col(sipy_coef, "DF"),
          lower=sipy_col(sipy_ci, "lower .95"),
          upper=sipy_col(sipy_ci, "upper .95"))
        sipy_rows <- vapply(seq_along(sipy_terms), function(i) {
          paste0("[", sipy_json_value(sipy_terms[i]), ",",
            sipy_json_value(sipy_vals$coef[i], "coefficients.coef"), ",",
            sipy_json_value(sipy_vals$exp_coef[i], "coefficients.exp_coef"), ",",
            sipy_json_value(sipy_vals$std_error[i], "coefficients.std_error"), ",",
            sipy_json_value(sipy_vals$z[i], "coefficients.z"), ",",
            sipy_json_value(sipy_vals$p_value[i], "coefficients.p_value"), ",",
            sipy_json_value(sipy_vals$lower[i], "coefficients.lower"), ",",
            sipy_json_value(sipy_vals$upper[i], "coefficients.upper"), ",",
            sipy_json_value(sipy_vals$chisq[i], "coefficients.chisq"), ",",
            sipy_json_value(sipy_vals$df[i], "coefficients.df"), "]")
        }, character(1))
        sipy_tables <- paste0('[{\"name\":\"coefficients\",\"columns\":',
          '[\"term\",\"coef\",\"exp_coef\",\"std_error\",\"z\",\"p_value\",',
          '\"lower\",\"upper\",\"chisq\",\"df\"],\"rows\":[',
          paste(sipy_rows, collapse=","), "]}]")
        sipy_num <- function(x, field) tryCatch(
          if (is.null(x) || length(x) == 0) "null"
          else sipy_json_value(unname(as.numeric(x[1])), field),
          error=function(e) "null")
        sipy_summary <- paste0('{"n":', sipy_num(sipy_fit$n, "summary.n"),
          ',"n_events":', sipy_num(sipy_fit$nevent, "summary.n_events"),
          ',"concordance":', sipy_num(sipy_s$concordance[1], "summary.concordance"),
          ',"loglik":', sipy_num(sipy_fit$loglik[length(sipy_fit$loglik)], "summary.loglik"),
          ',"wald_statistic":', sipy_num(sipy_s$waldtest[1], "summary.wald_statistic"),
          ',"wald_p_value":', sipy_num(sipy_s$waldtest[3], "summary.wald_p_value"),
          ',"lr_statistic":', sipy_num(sipy_s$logtest[1], "summary.lr_statistic"),
          ',"lr_p_value":', sipy_num(sipy_s$logtest[3], "summary.lr_p_value"),
          ',"score_statistic":', sipy_num(sipy_s$sctest[1], "summary.score_statistic"),
          ',"score_p_value":', sipy_num(sipy_s$sctest[3], "summary.score_p_value"),
          ',"frailty_variance":', sipy_num(
            if (is.null(sipy_fit$history)) NULL else
              sipy_fit$history[[1]]$theta, "summary.frailty_variance"), '}')
        sipy_write_fragment(sipy_summary, sipy_tables, '{}')
        """.replace("MODEL_PLACEHOLDER", model)



def _survival_analysis_impl(df, time, event, time2=None, method="kaplan-meier", group=None, covariates=None, plots=None, rscript_exe_path="/usr/local/bin/Rscript", cause=None, dist=None, structured=False):
    """
    Run survival analysis in R via subprocess from Python.

    Parameters
    ----------
    df : pandas.DataFrame
        Input dataset containing survival times, event indicators, and optional grouping/covariate columns.

    time : str
        Name of the column in `df` representing the survival time (or follow-up time).

    event : str
        Name of the column in `df` representing the event indicator.
        Typically coded as 1 = event occurred, 0 = censored.

    method : str, default="kaplan-meier"
        Survival analysis method to apply. Options include:
        - "kaplan-meier"         : Non-parametric Kaplan-Meier estimator
        - "log-rank"             : Log-rank test for group differences
        - "cox"                  : Cox proportional hazards model
        - "cox-interaction"      : Cox PH model with interaction (e.g., group * age)
        - "time-dependent-cox"   : Cox model with time-dependent covariates
        - "frailty-cox"          : Cox PH model with frailty term
        - "left-truncated-cox"   : Cox PH with left-truncated data
        - "aft"                  : Parametric accelerated failure time model (Weibull)
        - "exponential-aft"      : AFT with exponential distribution
        - "competing-risks"      : Fine-Gray competing risks regression
        - Interval-censored models (require `time1`/`time2` columns):
            * "interval-aft"     : Parametric AFT model (log-logistic dist.)
            * "interval-censored": Parametric survival model for intervals
            * "interval-np"      : Nonparametric interval-censored model (NPMLE)
            * "interval-par"     : Parametric interval-censored model (Weibull)
            * "interval-sp"      : Semiparametric interval-censored model

    group : str, optional
        Name of a categorical column in `df` to use as a grouping variable
        or covariate. If provided:
        - Kaplan-Meier → produces separate survival curves by group.
        - Log-rank → tests group differences.
        - Cox/AFT models → treats group as a covariate.
        If None, analyses are performed without stratification (overall survival only).

    plots : list of str, optional
        If provided, generates plots as PDF files. Available options:
        - "survival" : Survival curve (supported for Kaplan-Meier, Cox, Stratified Cox, Left-truncated Cox)

    rscript_exe_path : str, default="..\\portable_R\\bin\\Rscript.exe"
        Path to the Rscript executable.

    Returns
    -------
    list of str
        Console output from the R analysis, split line by line.

    Notes
    -----
    - Requires R and the relevant R packages installed.
    - For interval-censored methods, `df` must include `time1` and `time2` columns.
    - Event column must be binary (1 = event, 0 = censored).
    - Group column should be categorical if specified.

    Examples
    --------
    >>> survival_analysis(df, time="time", event="event", method="kaplan-meier", group="treatment")
    Runs a Kaplan-Meier survival analysis comparing groups in `treatment`.

    >>> survival_analysis(df, time="time", event="event", method="cox", group="sex", plots=["survival"])
    Fits a Cox proportional hazards model by sex and saves survival curves.
    """
    if not structured:
        rscript_exe_path = _validate_executable(rscript_exe_path)
    method = str(method).lower()
    valid_methods = {
        "aft", "competing-risks", "cox", "cox-interaction",
        "exponential-aft", "frailty-cox", "interval-aft",
        "interval-censored", "interval-np", "interval-par", "interval-sp",
        "kaplan-meier", "left-truncated-cox", "log-rank",
        "time-dependent-cox",
    }
    if method not in valid_methods:
        raise ValueError(f"Invalid method: {method}")
    if structured and method not in {
            "kaplan-meier", "log-rank", "cox", "cox-interaction",
            "frailty-cox", "left-truncated-cox", "time-dependent-cox"}:
        raise ValueError(
            f"method '{method}' is stdout-only; no structured result")
    for argument, value in (("time", time), ("event", event)):
        if not isinstance(value, str) or not value:
            raise ValueError(f"{argument} must be a non-empty string")
    if group is not None and (not isinstance(group, str) or not group):
        raise ValueError("group must be a non-empty string or None")
    plots = _normalise_names(plots, "plots")
    if covariates is None:
        covariates = [group] if group else []
    covariates = _normalise_names(covariates, "covariates")
    required_columns = [time, event] + covariates
    if group:
        required_columns.append(group)
    if method.startswith("interval-"):
        if not isinstance(time2, str) or not time2:
            raise ValueError(f"time2 is required for method '{method}'")
        required_columns.append(time2)
    if method == "competing-risks":
        if not group:
            raise ValueError("group is required for competing-risks")
        if not isinstance(cause, str) or not cause:
            raise ValueError("cause is required for competing-risks")
        required_columns.append(cause)
    if method == "time-dependent-cox" and not group:
        raise ValueError("group is required for time-dependent-cox")
    if method == "frailty-cox" and not covariates:
        raise ValueError("covariates are required for frailty-cox")
    if method == "left-truncated-cox":
        required_columns.append("entry")
    if "survival" in plots and method in {
        "kaplan-meier", "cox", "left-truncated-cox"
    } and not group:
        raise ValueError("group is required for survival plots")
    _validate_dataframe(df, required_columns)

    time_code = _r_identifier(time)
    event_code = _r_identifier(event)
    time2_code = _r_identifier(time2) if time2 else None
    group_code = _r_identifier(group) if group else None
    cause_code = _r_identifier(cause) if cause else None
    covariates_code = [_r_identifier(name) for name in covariates]
    epoch = str(int(pytime.time()))

    with _temporary_r_files("survival") as (csv_path, r_script_path, result_path):
        _write_dataframe_csv(df, csv_path)
        formula = " + ".join(covariates_code) if covariates_code else "1"
        factor_conversion = "\n".join([
            f"if (!is.numeric(data${var})) data${var} <- as.factor(data${var})"
            for var in covariates_code
        ])

        models = {
            "aft": f"""
                surv_obj <- Surv(data${time_code}, data${event_code})
                aft_model <- survreg(surv_obj ~ {formula}, data = data, dist = "weibull")
                print(summary(aft_model))

                cat("\\nScale parameter:\\n")
                print(aft_model$scale)

                cat("\\nLinear predictors (first 10):\\n")
                print(head(predict(aft_model, type = "lp"), 10))
            """,
            "competing-risks": f"""
                {ensure_r_package('cmprsk')}
                library(cmprsk)

                # Convert group to numeric (if it's not already)
                data$group_numeric <- as.numeric(as.factor(data${group_code}))
                fg_model <- crr(ftime = data${time_code}, fstatus = data${cause_code}, cov1 = data.frame(group = data$group_numeric))
                print(summary(fg_model))
            """,
            "cox": f"""
                surv_obj <- Surv(data${time_code}, data${event_code})
                cox_model <- coxph(surv_obj ~ {formula}, data = data)
                print(summary(cox_model))

                cat("\\nTesting proportional hazards assumption:\\n")
                zph_test <- cox.zph(cox_model)
                print(zph_test)

                cat("\\nMartingale residuals (first 10):\\n")
                martingale_resid <- residuals(cox_model, type = "martingale")
                print(head(martingale_resid, 10))

                cat("\\nDeviance residuals (first 10):\\n")
                deviance_resid <- residuals(cox_model, type = "deviance")
                print(head(deviance_resid, 10))
            """,
            "cox-interaction": f"""
                surv_obj <- Surv(data${time_code}, data${event_code})
                # Build formula with 2-way interactions
                rhs <- paste("(", paste(c({', '.join(_r_string(v) for v in covariates_code)}), collapse=" + "), ")", sep="")
                formula_str <- as.formula(paste("surv_obj ~", rhs, "^2"))

                interaction_model <- coxph(formula_str, data = data)
                print(summary(interaction_model))

                cat("\\nTesting proportional hazards assumption:\\n")
                suppressWarnings(print(cox.zph(interaction_model)))
            """,
            "exponential-aft": f"""
                surv_obj <- Surv(data${time_code}, data${event_code})
                exp_model <- survreg(surv_obj ~ {formula}, data = data, dist = "exponential")
                print(summary(exp_model))

                cat("\\nLinear predictors (first 10):\\n")
                print(head(predict(exp_model, type = "lp"), 10))
            """,
            "frailty-cox": f"""
                surv_obj <- Surv(data${time_code}, data${event_code})
                frailty_term <- {_r_string(covariates_code[0]) if covariates_code else _r_string("")}
                fixed_effects <- c({', '.join(_r_string(v) for v in covariates_code[1:])})
                if (length(fixed_effects) > 0) {{
                    rhs <- paste(c(fixed_effects, paste0("frailty(", frailty_term, ")")), collapse = " + ")
                }} else {{
                    rhs <- paste0("frailty(", frailty_term, ")")
                }}
                formula_str <- as.formula(paste("surv_obj ~", rhs))
                frailty_model <- coxph(formula_str, data = data)
                print(summary(frailty_model))
            """,
            "interval-aft": f"""
                {ensure_r_package('icenReg')}
                library(icenReg)

                # AFT-style model for interval-censored data using loglogistic distribution
                aft_fit <- ic_par(Surv({time_code}, {time2_code}, type = "interval2") ~ {formula}, data = data, dist = "loglogistic")
                print(summary(aft_fit))

                cat("\\nBaseline survival estimates:\\n")
                print(getFitEsts(aft_fit))
            """,
            "interval-censored": f"""
                {ensure_r_package('icenReg')}
                library(icenReg)

                # icenReg requires left and right times as vectors
                fit <- ic_par(Surv({time_code}, {time2_code}, type = "interval2") ~ {formula}, data = data, dist = "loglogistic")
                print(summary(fit))

                cat("\\nFit estimates:\\n")
                print(getFitEsts(fit))
            """,
            "interval-np": f"""
                {ensure_r_package('icenReg')}
                library(icenReg)

                to_df_from_sc <- function(sc) {{
                  intervals <- as.data.frame(sc$Tbull_ints)
                  if (ncol(intervals) == 1) {{
                    colnames(intervals) <- c("Start")
                    intervals$End <- intervals$Start
                  }} else {{
                    colnames(intervals) <- c("Start", "End")
                  }}
                  surv_probs <- unlist(sc$S_curves)
                  n_intervals <- nrow(intervals)
                  surv_probs <- surv_probs[seq_len(min(length(surv_probs), n_intervals))]
                  df0 <- cbind(intervals, Survival = surv_probs)
                  return(df0)
                }}

                # Decide fit mode: use group if available, else pooled
                if ({_r_string(group) if group else _r_string("")} %in% colnames(data)) {{
                  if (!is.factor(data${group_code})) {{
                    data${group_code} <- as.factor(data${group_code})
                  }}
                  groups <- levels(data${group_code})
                  fits <- lapply(groups, function(g) {{
                    sub <- subset(data, data${group_code} == g)
                    ic_np(Surv({time_code}, {time2_code}, type = "interval2") ~ 0, data = sub)
                  }})
                  names(fits) <- groups
                  all_curves <- do.call(rbind, lapply(seq_along(fits), function(i) {{
                    sc <- getSCurves(fits[[i]])
                    df0 <- to_df_from_sc(sc)
                    df0$Group <- names(fits)[i]
                    return(df0)
                  }}))
                  print(all_curves)
                }} else {{
                  np_fit <- ic_np(Surv({time_code}, {time2_code}, type = "interval2") ~ 0, data = data)
                  sc <- getSCurves(np_fit)
                  df0 <- to_df_from_sc(sc)
                  df0$Group <- "pooled"
                  print(df0)
                }}
            """,
            "interval-par": f"""
                {ensure_r_package('icenReg')}
                library(icenReg)

                # Fit parametric model (default: Weibull) for interval-censored data
                par_fit <- ic_par(Surv({time_code}, {time2_code}, type = "interval2") ~ {formula}, data = data, dist = "weibull")

                cat("Parametric model coefficients (Weibull):\\n")
                print(coef(par_fit))  # Correct way to extract coefficients

                cat("\\nBaseline survival estimates:\\n")
                fit_ests <- getFitEsts(par_fit)
                print(fit_ests)
            """,
            "interval-sp": f"""
                {ensure_r_package('icenReg')}
                library(icenReg)

                sp_fit <- ic_sp(Surv({time_code}, {time2_code}, type = "interval2") ~ {formula}, data = data)
                print(summary(sp_fit))

                cat("\\nSmoothed survival estimates:\\n")
                print(getSCurves(sp_fit))
            """,
            "kaplan-meier": f"""
                surv_obj <- Surv(data${time_code}, data${event_code})
                fit <- survfit(surv_obj ~ {formula}, data = data)
                print(summary(fit))

                cat("\\nMedian survival times:\\n")
                print(summary(fit)$table[,"median"])
            """,
            "left-truncated-cox": f"""
                surv_obj <- Surv(data$entry, data${time_code}, data${event_code})
                cox_lt_model <- coxph(surv_obj ~ {formula}, data = data)
                print(summary(cox_lt_model))

                cat("\\nPH assumption test:\\n")
                print(cox.zph(cox_lt_model))
            """,
            "log-rank": f"""
                surv_obj <- Surv(data${time_code}, data${event_code})
                logrank <- survdiff(surv_obj ~ {formula}, data = data)
                print(logrank)
            """,
            "time-dependent-cox": f"""
                surv_obj <- Surv(data${time_code}, data${event_code})
                # Convert group (or whichever variable) into numeric
                data$group_numeric <- as.numeric(as.factor(data${group_code}))

                # Fit time-dependent Cox model (log-time interaction with group_numeric)
                cox_td_model <- coxph(surv_obj ~ tt(group_numeric), data = data,
                                      tt = function(x, t, ...) x * log(t))
                print(summary(cox_td_model))
            """,
        }

        survival_curve = {
            "kaplan-meier": f"""
                surv_obj <- Surv(data${time_code}, data${event_code})
                fit <- survfit(surv_obj ~ data${group_code}, data = data)
                plot(fit, col = 1:length(levels(data${group_code})), lty = 1,
                     main = "Kaplan-Meier Survival Curve",
                     xlab = "Time", ylab = "Survival Probability")
                legend("topright", legend = levels(data${group_code}),
                       col = 1:length(levels(data${group_code})), lty = 1)
            """,
            "cox": f"""
                surv_obj <- Surv(data${time_code}, data${event_code})
                cox_model <- coxph(surv_obj ~ data${group_code}, data = data)
                fit <- survfit(cox_model)
                plot(fit, col = 1:length(levels(data${group_code})), lty = 1,
                     main = "Cox Model Survival Curve",
                     xlab = "Time", ylab = "Survival Probability")
            """,
            "left-truncated-cox": f"""
                surv_obj <- Surv(data$entry, data${time_code}, data${event_code})
                cox_lt_model <- coxph(surv_obj ~ data${group_code}, data = data)
                fit <- survfit(cox_lt_model)
                plot(fit, col = 1:length(levels(data${group_code})), lty = 1,
                     main = "Left-Truncated Cox Model Survival Curve",
                     xlab = "Time", ylab = "Survival Probability")
            """
        }

        encoder = (_R_JSON_ENCODER + "\nSys.setenv(SIPY_RESULT_PATH = " + _r_string(result_path) + ")\n") if structured else ""
        r_script = encoder + f"""
        {ensure_r_package('survival')}
        library(survival)

        data <- {_read_csv_code(csv_path)}
        data${event_code} <- as.numeric(data${event_code})
        {f'data${group_code} <- as.factor(data${group_code})' if group else ''}

        {factor_conversion}
        {models[method]}
        """

        if plots == None: pass
        elif "survival" in plots and method in survival_curve:
            r_script = r_script + f"""
            pdf("e{epoch}-survival_plot-{method}.pdf")
            {survival_curve[method]}
            dev.off()
            """

        if structured:
            r_script = r_script + (
                "\ntryCatch({" + _survival_extract(method) + "}, "
                "error=function(e) sipy_write_fragment('{}', '[]', "
                "paste0('{\"extraction_error\":', "
                "sipy_json_value(conditionMessage(e)), '}')))\n")
        _write_r_script(r_script_path, r_script)
        if structured:
            return _structured_run(rscript_exe_path, r_script_path,
                                   result_path, "survival",
                                   {"method": method})
        return _run_rscript(rscript_exe_path, r_script_path)


def survival_analysis(df, time, event, time2=None, method="kaplan-meier",
                      group=None, covariates=None, plots=None,
                      rscript_exe_path="/usr/local/bin/Rscript",
                      cause=None, dist=None):
    """Legacy survival analysis; returns list of stdout lines."""
    return _survival_analysis_impl(
        df, time, event, time2=time2, method=method, group=group,
        covariates=covariates, plots=plots,
        rscript_exe_path=rscript_exe_path, cause=cause, dist=dist)


def survival_analysis_structured(df, time, event, time2=None,
                                 method="kaplan-meier", group=None,
                                 covariates=None, plots=None,
                                 rscript_exe_path="/usr/local/bin/Rscript",
                                 cause=None, dist=None):
    """Structured survival result envelope (P17-03-I05).

    Kaplan-Meier, log-rank and the Cox family return structured
    summaries/tables from actual R objects; other methods raise
    ValueError. Input validation raises; execution failures return
    error/partial envelopes.
    """
    return _survival_analysis_impl(
        df, time, event, time2=time2, method=method, group=group,
        covariates=covariates, plots=plots,
        rscript_exe_path=rscript_exe_path, cause=cause, dist=dist,
        structured=True)


def execute(r_script_path, kwargs, rscript_exe_path="/usr/local/bin/Rscript"):
    """Execute an R script with keyword arguments as distinct argv values."""
    if kwargs is None:
        kwargs = {}
    if not hasattr(kwargs, "items"):
        raise TypeError("kwargs must be a mapping or None")
    extra_args = []
    for key, value in kwargs.items():
        extra_args.extend([f"--{key}", str(value)])
    return _run_rscript(rscript_exe_path, r_script_path, extra_args)
