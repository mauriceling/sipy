import os
import subprocess
from pathlib import Path
from unittest.mock import Mock

import pandas as pd
import pytest

from libsipy import r_wrap, utils


@pytest.fixture
def fake_rscript(tmp_path):
    directory = tmp_path / "R bin"
    directory.mkdir()
    executable = directory / ("Rscript.exe" if os.name == "nt" else "Rscript")
    executable.write_text("fake", encoding="utf-8")
    executable.chmod(0o755)
    return executable


@pytest.fixture
def dataframe():
    return pd.DataFrame(
        {
            "y value": [1.0, 2.0, None],
            "group name": ["α, one", 'β "two"', "γ"],
            "x": [1, 2, 3],
            "time": [1, 2, 3],
            "event": [1, 0, 1],
        }
    )


def completed(stdout="line 1\nline 2\n", stderr="", returncode=0):
    return subprocess.CompletedProcess(
        args=[], returncode=returncode, stdout=stdout, stderr=stderr
    )


def capture_run(monkeypatch, result=None, side_effect=None):
    calls = []

    def fake_run(command, **kwargs):
        csv_path = None
        script_path = Path(command[2])
        script = script_path.read_text(encoding="utf-8") if script_path.exists() else ""
        # The generated script contains the CSV path as an R string literal.
        marker = 'read.csv("'
        if marker in script:
            csv_text = script.split(marker, 1)[1].split('"', 1)[0]
            csv_path = Path(csv_text.replace("\\\\", "\\"))
        calls.append(
            {
                "command": command,
                "kwargs": kwargs,
                "script": script,
                "script_path": script_path,
                "csv_path": csv_path,
                "csv": csv_path.read_text(encoding="utf-8") if csv_path else None,
            }
        )
        if side_effect is not None:
            raise side_effect
        return result or completed()

    monkeypatch.setattr(r_wrap.subprocess, "run", fake_run)
    return calls


def test_windows_portable_r_has_priority(tmp_path, monkeypatch):
    portable = tmp_path / "portable_R" / "bin" / "Rscript.exe"
    portable.parent.mkdir(parents=True)
    portable.write_text("fake", encoding="utf-8")
    portable.chmod(0o755)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(utils.platform, "system", lambda: "Windows")
    monkeypatch.setattr(utils.shutil, "which", lambda name: "/path/Rscript.exe")

    assert Path(utils.find_R_executable()) == portable


def test_windows_path_and_conventional_installation_fallback(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        utils, "__file__", str(tmp_path / "libsipy" / "utils.py")
    )
    monkeypatch.setattr(utils.platform, "system", lambda: "Windows")
    monkeypatch.setattr(utils.shutil, "which", lambda name: None)
    program_files = tmp_path / "Program Files"
    older = program_files / "R" / "R-4.9.0" / "bin" / "Rscript.exe"
    newer = program_files / "R" / "R-4.10.0" / "bin" / "Rscript.exe"
    for executable in (older, newer):
        executable.parent.mkdir(parents=True)
        executable.write_text("fake", encoding="utf-8")
        executable.chmod(0o755)
    monkeypatch.setenv("ProgramFiles", str(program_files))
    monkeypatch.delenv("ProgramFiles(x86)", raising=False)
    monkeypatch.delenv("LOCALAPPDATA", raising=False)

    assert Path(utils.find_R_executable()) == newer


def test_unix_path_discovery_and_missing_executable(monkeypatch):
    monkeypatch.setattr(utils.platform, "system", lambda: "Linux")
    monkeypatch.setattr(utils.shutil, "which", lambda name: "/usr/bin/Rscript")
    monkeypatch.setattr(utils.os.path, "isfile", lambda path: path == "/usr/bin/Rscript")
    monkeypatch.setattr(utils.os, "access", lambda path, mode: True)
    assert utils.find_R_executable() == "/usr/bin/Rscript"

    monkeypatch.setattr(utils.shutil, "which", lambda name: None)
    monkeypatch.setattr(utils.os.path, "isfile", lambda path: False)
    assert utils.find_R_executable() is None


def test_invalid_discovery_candidates_are_skipped(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        utils, "__file__", str(tmp_path / "libsipy" / "utils.py")
    )
    monkeypatch.setattr(utils.platform, "system", lambda: "Windows")
    monkeypatch.setattr(utils.shutil, "which", lambda name: str(tmp_path / "missing.exe"))
    monkeypatch.delenv("ProgramFiles", raising=False)
    monkeypatch.delenv("ProgramFiles(x86)", raising=False)
    monkeypatch.delenv("LOCALAPPDATA", raising=False)

    assert utils.find_R_executable() is None


def test_execute_uses_argument_list_shell_false_and_spaces(
    tmp_path, fake_rscript, monkeypatch
):
    script = tmp_path / "script with spaces.R"
    script.write_text('cat("ok")', encoding="utf-8")
    calls = capture_run(monkeypatch)

    result = r_wrap.execute(
        str(script),
        {"formula": "y ~ x + z", "count": 3},
        str(fake_rscript),
    )

    assert result == ["line 1", "line 2"]
    assert calls[0]["command"] == [
        str(fake_rscript),
        "--vanilla",
        str(script),
        "--formula",
        "y ~ x + z",
        "--count",
        "3",
    ]
    assert calls[0]["kwargs"]["shell"] is False
    assert calls[0]["kwargs"]["encoding"] == "utf-8"


def test_execute_missing_executable_and_script(tmp_path, fake_rscript):
    script = tmp_path / "script.R"
    script.write_text("", encoding="utf-8")
    with pytest.raises(FileNotFoundError, match="Rscript executable"):
        r_wrap.execute(str(script), {}, str(tmp_path / "missing"))
    with pytest.raises(FileNotFoundError, match="R script"):
        r_wrap.execute(str(tmp_path / "missing.R"), {}, str(fake_rscript))


def test_nonzero_exit_preserves_stdout_and_stderr(tmp_path, fake_rscript, monkeypatch):
    script = tmp_path / "script.R"
    script.write_text("", encoding="utf-8")
    error = subprocess.CalledProcessError(
        2, ["Rscript"], output="partial output", stderr="R failed"
    )
    capture_run(monkeypatch, side_effect=error)

    with pytest.raises(subprocess.CalledProcessError) as raised:
        r_wrap.execute(str(script), {}, str(fake_rscript))

    assert raised.value.stdout == "partial output"
    assert raised.value.stderr == "R failed"


def test_launch_exception_propagates(tmp_path, fake_rscript, monkeypatch):
    script = tmp_path / "script.R"
    script.write_text("", encoding="utf-8")
    capture_run(monkeypatch, side_effect=OSError("cannot launch"))

    with pytest.raises(OSError, match="cannot launch"):
        r_wrap.execute(str(script), {}, str(fake_rscript))


@pytest.mark.parametrize(
    ("call", "expected_script_text"),
    [
        (
            lambda df, exe: r_wrap.anova(
                df, "y value", ["group name"], rscript_exe_path=str(exe)
            ),
            "`y value` ~ `group name`",
        ),
        (
            lambda df, exe: r_wrap.regression(
                df, "y value", ["x"], rscript_exe_path=str(exe)
            ),
            "`y value` ~ x",
        ),
        (
            lambda df, exe: r_wrap.survival_analysis(
                df,
                "time",
                "event",
                group="group name",
                rscript_exe_path=str(exe),
            ),
            "Surv(data$time, data$event)",
        ),
    ],
)
def test_analysis_paths_use_temp_files_and_clean_up(
    dataframe, fake_rscript, monkeypatch, tmp_path, call, expected_script_text
):
    monkeypatch.chdir(tmp_path)
    calls = capture_run(monkeypatch)

    assert call(dataframe, fake_rscript) == ["line 1", "line 2"]

    command = calls[0]["command"]
    assert command[0] == str(fake_rscript)
    assert command[1] == "--vanilla"
    assert calls[0]["kwargs"]["shell"] is False
    assert expected_script_text in calls[0]["script"]
    assert 'fileEncoding="UTF-8"' in calls[0]["script"]
    assert "check.names=FALSE" in calls[0]["script"]
    assert "α, one" in calls[0]["csv"]
    assert 'β ""two""' in calls[0]["csv"]
    assert not calls[0]["script_path"].exists()
    assert not calls[0]["csv_path"].exists()
    assert list(tmp_path.glob("data_*.csv")) == []


def test_temp_files_cleaned_after_subprocess_failure(
    dataframe, fake_rscript, monkeypatch
):
    error = subprocess.CalledProcessError(1, ["Rscript"], stderr="failed")
    calls = capture_run(monkeypatch, side_effect=error)

    with pytest.raises(subprocess.CalledProcessError):
        r_wrap.regression(dataframe, "y value", ["x"], rscript_exe_path=str(fake_rscript))

    assert not calls[0]["script_path"].exists()
    assert not calls[0]["csv_path"].exists()


def test_cleanup_failure_does_not_mask_execution_failure(
    dataframe, fake_rscript, monkeypatch, capsys
):
    error = subprocess.CalledProcessError(1, ["Rscript"], stderr="failed")
    capture_run(monkeypatch, side_effect=error)
    monkeypatch.setattr(
        r_wrap.shutil,
        "rmtree",
        Mock(side_effect=OSError("cleanup failed")),
    )

    with pytest.raises(subprocess.CalledProcessError):
        r_wrap.regression(dataframe, "y value", ["x"], rscript_exe_path=str(fake_rscript))

    assert "could not remove temporary R files" in capsys.readouterr().err


def test_optional_arguments_none_are_accepted(dataframe, fake_rscript, monkeypatch):
    calls = capture_run(monkeypatch)

    r_wrap.anova(
        dataframe,
        "y value",
        ["group name"],
        covariates=None,
        posthoc_tests=[],
        plots=None,
        rscript_exe_path=str(fake_rscript),
    )
    r_wrap.regression(
        dataframe, "y value", predictors=None, rscript_exe_path=str(fake_rscript)
    )
    r_wrap.survival_analysis(
        dataframe,
        "time",
        "event",
        covariates=None,
        plots=None,
        rscript_exe_path=str(fake_rscript),
    )

    assert len(calls) == 3
    assert "survfit(surv_obj ~ 1" in calls[2]["script"]


@pytest.mark.parametrize(
    "call",
    [
        lambda df, exe: r_wrap.anova(
            df, "missing", ["group name"], rscript_exe_path=str(exe)
        ),
        lambda df, exe: r_wrap.anova(
            df, "y value", ["group name"], method="invalid", rscript_exe_path=str(exe)
        ),
        lambda df, exe: r_wrap.regression(
            df, "y value", ["missing"], rscript_exe_path=str(exe)
        ),
        lambda df, exe: r_wrap.regression(
            df, "y value", ["x"], model_type="invalid", rscript_exe_path=str(exe)
        ),
        lambda df, exe: r_wrap.survival_analysis(
            df, "missing", "event", rscript_exe_path=str(exe)
        ),
        lambda df, exe: r_wrap.survival_analysis(
            df, "time", "event", method="invalid", rscript_exe_path=str(exe)
        ),
    ],
)
def test_invalid_methods_and_columns_fail_before_subprocess(
    dataframe, fake_rscript, monkeypatch, call
):
    run = Mock(side_effect=AssertionError("subprocess should not run"))
    monkeypatch.setattr(r_wrap.subprocess, "run", run)

    with pytest.raises(ValueError):
        call(dataframe, fake_rscript)

    run.assert_not_called()


def test_empty_dataframe_is_rejected(fake_rscript):
    with pytest.raises(ValueError, match="must not be empty"):
        r_wrap.regression(
            pd.DataFrame({"y": [], "x": []}),
            "y",
            ["x"],
            rscript_exe_path=str(fake_rscript),
        )


def test_generated_script_escapes_temp_path():
    path = r'C:\Users\Test User\Temp "quoted"\data.csv'
    code = r_wrap._read_csv_code(path)

    assert r'C:\\Users\\Test User\\Temp \"quoted\"\\data.csv' in code

@pytest.mark.parametrize(
    ("method", "expected_terms"),
    [
        (
            "cox-interaction",
            ['"`age group`"', '"`α score`"'],
        ),
        (
            "frailty-cox",
            ['frailty_term <- "`age group`"', 'fixed_effects <- c("`α score`")'],
        ),
    ],
)
def test_survival_dynamic_formulas_quote_covariate_identifiers(
    fake_rscript, monkeypatch, method, expected_terms
):
    dataframe = pd.DataFrame(
        {
            "time": [1, 2, 3],
            "event": [1, 0, 1],
            "age group": [20, 30, 40],
            "α score": [1.5, 2.5, 3.5],
        }
    )
    calls = capture_run(monkeypatch)

    r_wrap.survival_analysis(
        dataframe,
        "time",
        "event",
        method=method,
        covariates=["age group", "α score"],
        rscript_exe_path=str(fake_rscript),
    )

    script = calls[0]["script"]
    for expected_term in expected_terms:
        assert expected_term in script
    assert '"age group"' not in script
    assert '"α score"' not in script


def _structured_run(monkeypatch, fragment=None, raw=None, error=None):
    import json as _json
    calls = []

    def fake_run(command, **kwargs):
        calls.append({"command": command, "kwargs": kwargs,
                      "script": Path(command[2]).read_text(
                          encoding="utf-8")})
        path = kwargs["env"]["SIPY_RESULT_PATH"]
        if raw is not None:
            Path(path).write_text(raw, encoding="utf-8")
        elif fragment is not None:
            Path(path).write_text(_json.dumps(fragment), encoding="utf-8")
        if error is not None:
            raise error
        return completed(stdout="R output\n")

    monkeypatch.setattr(r_wrap.subprocess, "run", fake_run)
    return calls


_REG_FRAGMENT = {
    "summary": {"n": 2, "r_squared": 1.0, "adj_r_squared": 1.0,
                "residual_std_error": 0.0, "f_statistic": None,
                "f_p_value": None},
    "tables": [{"name": "coefficients",
                "columns": ["term", "estimate", "std_error",
                            "statistic", "p_value"],
                "rows": [["(Intercept)", 0.0, 0.0, None, None],
                         ["x", 1.0, 0.0, None, None]]}],
    "figures": [],
    "metadata": {"model": "lm",
                 "warnings": ["summary.f_statistic: non-finite value "
                              "converted to null"]},
}


def test_regression_structured_lm(dataframe, fake_rscript, monkeypatch):
    calls = _structured_run(monkeypatch, fragment=_REG_FRAGMENT)
    envelope = r_wrap.regression_structured(
        dataframe, "y value", ["x"], model_type="lm",
        rscript_exe_path=str(fake_rscript))
    assert envelope["language"] == "r"
    assert envelope["operation"] == "regression"
    assert envelope["status"] == "ok"
    assert envelope["summary"]["n"] == 2
    assert envelope["tables"][0]["rows"][1][0] == "x"
    assert any("summary.f_statistic" in w
               for w in envelope["metadata"]["warnings"])
    assert "sipy_json_value" in calls[0]["script"]
    assert "nobs(model)" in calls[0]["script"]
    from libsipy import results
    results.to_json(envelope)


@pytest.mark.parametrize("model", ["poisson", "quasi_poisson",
                                   "quasi_binomial", "gamma_regression",
                                   "inverse_gaussian",
                                   "probit_regression",
                                   "cloglog_regression",
                                   "tweedie_regression"])
def test_regression_structured_glm_families(dataframe, fake_rscript,
                                            monkeypatch, model):
    fragment = {"summary": {"n": 3, "aic": 10.0, "deviance": 1.0,
                            "null_deviance": 2.0, "dispersion": 1.0},
                "tables": _REG_FRAGMENT["tables"], "figures": [],
                "metadata": {"model": model}}
    calls = _structured_run(monkeypatch, fragment=fragment)
    envelope = r_wrap.regression_structured(
        dataframe, "x", ["time"], model_type=model,
        rscript_exe_path=str(fake_rscript))
    assert envelope["status"] == "ok"
    assert envelope["metadata"]["model"] == model
    assert "model$aic" in calls[0]["script"]


def test_regression_structured_stdout_only_rejected(
        dataframe, fake_rscript):
    with pytest.raises(ValueError, match="stdout-only"):
        r_wrap.regression_structured(
            dataframe, "x", ["time"], model_type="lasso",
            rscript_exe_path=str(fake_rscript))


@pytest.mark.parametrize("method,fragment,check", [
    ("anova", {"summary": {"n": 3},
               "tables": [{"name": "anova",
                           "columns": ["term", "df", "sum_sq",
                                       "mean_sq", "f_value", "p_value"],
                           "rows": [["group", 1, 2.0, 2.0, 4.0, 0.1],
                                    ["Residuals", 1, 0.5, 0.5,
                                     None, None]]}],
               "figures": [], "metadata": {"method": "anova"}}, "n"),
    ("kruskal", {"summary": {"statistic": 1.0, "df": 1, "p_value": 0.3,
                             "n": 2},
                 "tables": [], "figures": [],
                 "metadata": {"method": "kruskal"}}, "statistic"),
    ("welch", {"summary": {"f_statistic": 2.0, "df_num": 1,
                           "df_den": 1.5, "p_value": 0.2, "n": 3},
               "tables": [], "figures": [],
               "metadata": {"method": "welch"}}, "f_statistic"),
])
def test_anova_structured_methods(dataframe, fake_rscript, monkeypatch,
                                  method, fragment, check):
    calls = _structured_run(monkeypatch, fragment=fragment)
    envelope = r_wrap.anova_structured(
        dataframe, "y value", ["group name"], method=method,
        posthoc_tests=[], rscript_exe_path=str(fake_rscript))
    assert envelope["operation"] == "anova"
    assert envelope["status"] == "ok"
    assert check in envelope["summary"]
    assert "SIPY_RESULT_PATH" in calls[0]["script"]


def test_anova_structured_friedman(fake_rscript, monkeypatch):
    df = pd.DataFrame({"y": [1.0, 2.0, 3.0, 4.0],
                       "group": ["a", "b", "a", "b"],
                       "subject": [1, 1, 2, 2]})
    fragment = {"summary": {"statistic": 2.0, "df": 1, "p_value": 0.15,
                            "n_blocks": 2, "n_treatments": 2},
                "tables": [], "figures": [],
                "metadata": {"method": "friedman"}}
    _structured_run(monkeypatch, fragment=fragment)
    envelope = r_wrap.anova_structured(
        df, "y", ["group"], method="friedman", posthoc_tests=[],
        rscript_exe_path=str(fake_rscript))
    assert envelope["summary"]["n_blocks"] == 2


def test_structured_sidecar_and_failure_semantics(
        dataframe, fake_rscript, monkeypatch, tmp_path):
    _structured_run(monkeypatch, raw="{bad json")
    envelope = r_wrap.regression_structured(
        dataframe, "y value", ["x"], rscript_exe_path=str(fake_rscript))
    assert envelope["status"] == "ok"
    assert any("sidecar discarded" in w
               for w in envelope["metadata"]["warnings"])
    _structured_run(monkeypatch, fragment={
        "summary": {"n": 3}, "tables": 0, "figures": "",
        "metadata": {"warnings": False}})
    envelope = r_wrap.regression_structured(
        dataframe, "y value", ["x"], rscript_exe_path=str(fake_rscript))
    warnings = envelope["metadata"]["warnings"]
    assert any("tables discarded" in w for w in warnings)
    assert any("metadata.warnings discarded" in w for w in warnings)
    error = subprocess.CalledProcessError(
        1, ["Rscript"], output="out\n", stderr="boom\n")
    _structured_run(monkeypatch, fragment=_REG_FRAGMENT, error=error)
    envelope = r_wrap.regression_structured(
        dataframe, "y value", ["x"], rscript_exe_path=str(fake_rscript))
    assert envelope["status"] == "partial"
    assert envelope["error"]["returncode"] == 1
    envelope = r_wrap.regression_structured(
        dataframe, "y value", ["x"],
        rscript_exe_path=str(tmp_path / "no-rscript"))
    assert envelope["status"] == "error"
    assert envelope["error"]["type"] == "FileNotFoundError"


def test_legacy_r_parity(dataframe, fake_rscript, monkeypatch):
    calls = capture_run(monkeypatch)
    assert r_wrap.regression(
        dataframe, "y value", ["x"],
        rscript_exe_path=str(fake_rscript)) == ["line 1", "line 2"]
    assert "SIPY_RESULT_PATH" not in calls[0]["script"]
    error = subprocess.CalledProcessError(
        2, ["Rscript"], output="o\n", stderr="e\n")
    capture_run(monkeypatch, side_effect=error)
    with pytest.raises(subprocess.CalledProcessError) as caught:
        r_wrap.regression(dataframe, "y value", ["x"],
                          rscript_exe_path=str(fake_rscript))
    assert caught.value.returncode == 2


@pytest.mark.skipif(utils.find_R_executable() is None,
                    reason="R not available")
def test_regression_structured_real_r():
    df = pd.DataFrame({"y": [1.0, 3.0, 5.0, 7.0],
                       "x": [0.0, 1.0, 2.0, 3.0]})
    envelope = r_wrap.regression_structured(
        df, "y", ["x"], model_type="lm",
        rscript_exe_path=utils.find_R_executable())
    assert envelope["status"] == "ok"
    assert envelope["summary"].get("n") == 4, envelope
    rows = envelope["tables"][0]["rows"]
    assert abs(rows[0][1] - 1.0) < 1e-8
    assert abs(rows[1][1] - 2.0) < 1e-8


@pytest.mark.parametrize("bad", [[], None, 0, "", False])
def test_structured_malformed_summary_discarded(
        dataframe, fake_rscript, monkeypatch, bad):
    _structured_run(monkeypatch, fragment={
        "summary": bad, "tables": [], "figures": [],
        "metadata": {"model": "lm"}})
    envelope = r_wrap.regression_structured(
        dataframe, "y value", ["x"], rscript_exe_path=str(fake_rscript))
    assert envelope["status"] == "ok"
    assert envelope["summary"] == {}
    assert any("summary discarded" in w
               for w in envelope["metadata"]["warnings"])


@pytest.mark.skipif(utils.find_R_executable() is None,
                    reason="R not available")
def test_anova_structured_real_r():
    df = pd.DataFrame({"y": [1.0, 2.0, 3.0, 10.0, 11.0, 12.0],
                       "group": ["a", "a", "a", "b", "b", "b"]})
    envelope = r_wrap.anova_structured(
        df, "y", ["group"], method="anova", posthoc_tests=[],
        rscript_exe_path=utils.find_R_executable())
    assert envelope["status"] == "ok", envelope
    assert envelope["summary"]["n"] == 6
    rows = envelope["tables"][0]["rows"]
    assert rows[0][0] == "group"
    assert rows[0][1] == 1  # df


@pytest.mark.skipif(utils.find_R_executable() is None,
                    reason="R not available")
@pytest.mark.parametrize("method", ["kruskal", "welch"])
def test_anova_structured_real_r_summary_only(method):
    df = pd.DataFrame({"y": [1.0, 2.0, 3.0, 10.0, 11.0, 12.0],
                       "group": ["a", "a", "a", "b", "b", "b"]})
    envelope = r_wrap.anova_structured(
        df, "y", ["group"], method=method, posthoc_tests=[],
        rscript_exe_path=utils.find_R_executable())
    assert envelope["status"] == "ok", envelope
    assert envelope["summary"]["n"] == 6
    assert envelope["summary"]["p_value"] is not None


@pytest.mark.skipif(utils.find_R_executable() is None,
                    reason="R not available")
def test_regression_structured_real_r_poisson():
    df = pd.DataFrame({"y": [1, 2, 3, 4, 5, 6],
                       "x": [0.0, 1.0, 2.0, 3.0, 4.0, 5.0]})
    envelope = r_wrap.regression_structured(
        df, "y", ["x"], model_type="poisson",
        rscript_exe_path=utils.find_R_executable())
    assert envelope["status"] == "ok", envelope
    assert envelope["summary"]["n"] == 6
    assert envelope["summary"]["aic"] is not None
    assert envelope["tables"][0]["rows"][1][0] == "x"


def _survival_df():
    return pd.DataFrame({
        "time": [1, 2, 3, 4, 5, 6, 7, 8],
        "event": [1, 1, 0, 1, 1, 0, 1, 1],
        "group": ["a", "a", "a", "a", "b", "b", "b", "b"],
        "age": [20, 30, 40, 50, 25, 35, 45, 55]})


@pytest.mark.parametrize("method,fragment", [
    ("kaplan-meier", {"summary": {"n": 8, "n_events": 6},
                      "tables": [{"name": "survival",
                                  "columns": ["strata", "time"],
                                  "rows": [["group=a", 1]]}],
                      "figures": [], "metadata": {}}),
    ("log-rank", {"summary": {"chisq": 1.5, "df": 1, "p_value": 0.22,
                              "n": 8, "n_events": 6},
                  "tables": [], "figures": [], "metadata": {}}),
    ("cox", {"summary": {"n": 8, "n_events": 6, "concordance": 0.7},
             "tables": [{"name": "coefficients",
                         "columns": ["term", "coef"],
                         "rows": [["age", 0.1]]}],
             "figures": [], "metadata": {}}),
])
def test_survival_structured_mocked(monkeypatch, fake_rscript, method,
                                    fragment):
    import json as _json
    captured = {}

    def fake_run(command, **kwargs):
        script = Path(command[2]).read_text(encoding="utf-8")
        captured["script"] = script
        Path(kwargs["env"]["SIPY_RESULT_PATH"]).write_text(
            _json.dumps(fragment), encoding="utf-8")
        return subprocess.CompletedProcess(command, 0, "out\n", "")

    monkeypatch.setattr(r_wrap.subprocess, "run", fake_run)
    envelope = r_wrap.survival_analysis_structured(
        _survival_df(), "time", "event", method=method, group="group",
        covariates=["age"], rscript_exe_path=str(fake_rscript))
    assert envelope["status"] == "ok"
    assert envelope["language"] == "r"
    assert envelope["operation"] == "survival"
    assert envelope["metadata"]["method"] == method
    assert envelope["summary"] == fragment["summary"]
    assert "sipy_write_fragment" in captured["script"]
    from libsipy import results
    results.to_json(envelope)


def test_survival_structured_stdout_only_rejected(fake_rscript):
    with pytest.raises(ValueError, match="stdout-only"):
        r_wrap.survival_analysis_structured(
            _survival_df(), "time", "event", method="aft",
            rscript_exe_path=str(fake_rscript))


def test_survival_structured_missing_r_error_envelope(tmp_path):
    envelope = r_wrap.survival_analysis_structured(
        _survival_df(), "time", "event", method="cox",
        covariates=["age"],
        rscript_exe_path=str(tmp_path / "missing-Rscript"))
    assert envelope["status"] == "error"
    assert envelope["error"]["returncode"] is None


def _r_survival_available():
    exe = utils.find_R_executable()
    if exe is None:
        return False
    try:
        result = subprocess.run(
            [exe, "--vanilla", "-e",
             "quit(status = if (requireNamespace('survival', "
             "quietly=TRUE)) 0 else 1)"],
            capture_output=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return False
    return result.returncode == 0


@pytest.mark.skipif(not _r_survival_available(),
                    reason="R or survival package not available")
@pytest.mark.parametrize("method", ["kaplan-meier", "log-rank", "cox"])
def test_survival_structured_real_r(method):
    envelope = r_wrap.survival_analysis_structured(
        _survival_df(), "time", "event", method=method, group="group",
        covariates=["age"] if method == "cox" else None,
        rscript_exe_path=utils.find_R_executable())
    assert envelope["status"] == "ok", envelope
    assert envelope["summary"].get("n") == 8, envelope
    assert envelope["summary"]["n_events"] == 6
    if method == "kaplan-meier":
        table = envelope["tables"][0]
        assert table["name"] == "survival"
        assert table["rows"]
        assert 0 <= table["rows"][0][5] <= 1
    elif method == "log-rank":
        assert envelope["summary"]["df"] == 1
        assert envelope["summary"]["p_value"] is not None
    else:
        assert envelope["tables"][0]["rows"][0][0] == "age"


@pytest.mark.skipif(not _r_survival_available(),
                    reason="R or survival package not available")
@pytest.mark.parametrize("method,covariates", [
    ("frailty-cox", ["group", "age"]),
    ("left-truncated-cox", ["age"]),
    ("time-dependent-cox", None),
])
def test_survival_cox_variants_structured_real_r(method, covariates):
    df = _survival_df()
    df["entry"] = [0, 0, 1, 0, 0, 1, 0, 0]
    envelope = r_wrap.survival_analysis_structured(
        df, "time", "event", method=method, group="group",
        covariates=covariates,
        rscript_exe_path=utils.find_R_executable())
    assert envelope["status"] == "ok", envelope
    assert envelope["summary"].get("n") == 8, envelope
    table = envelope["tables"][0]
    assert table["name"] == "coefficients"
    assert table["columns"][:2] == ["term", "coef"]
    assert table["rows"], envelope
    assert isinstance(table["rows"][0][1], (int, float))
    if method == "frailty-cox":
        # Frailty summary uses Chisq/DF/p, not z/Pr(>|z|).
        assert table["rows"][0][8] is not None  # chisq
        assert table["rows"][0][5] is not None  # p_value
