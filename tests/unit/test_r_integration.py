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
