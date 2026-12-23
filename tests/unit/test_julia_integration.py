import os
import subprocess
from pathlib import Path
from unittest.mock import Mock

import pandas as pd
import pytest

from libsipy import julia_wrap, utils


@pytest.fixture
def fake_julia(tmp_path):
    directory = tmp_path / "Julia bin"
    directory.mkdir()
    executable = directory / ("julia.exe" if os.name == "nt" else "julia")
    executable.write_text("fake", encoding="utf-8")
    executable.chmod(0o755)
    return executable


@pytest.fixture
def dataframe():
    return pd.DataFrame(
        {
            'y "value"': [1.0, 2.0, 3.0],
            "x one": [1, 2, 3],
            "α score": [2, 3, 4],
        }
    )


def completed(stdout="line 1\nline 2\n", stderr="", returncode=0):
    return subprocess.CompletedProcess(
        args=[], returncode=returncode, stdout=stdout, stderr=stderr
    )


def capture_run(monkeypatch, result=None, side_effect=None):
    calls = []

    def fake_run(command, **kwargs):
        script_path = Path(command[2])
        script = script_path.read_text(encoding="utf-8") if script_path.exists() else ""
        csv_path = None
        marker = 'CSV.read("'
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

    monkeypatch.setattr(julia_wrap.subprocess, "run", fake_run)
    return calls


def test_windows_portable_julia_has_priority(tmp_path, monkeypatch):
    portable = tmp_path / "portable_julia" / "bin" / "julia.exe"
    portable.parent.mkdir(parents=True)
    portable.write_text("fake", encoding="utf-8")
    portable.chmod(0o755)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(utils.platform, "system", lambda: "Windows")
    monkeypatch.setattr(utils.shutil, "which", lambda name: "/path/julia.exe")

    assert Path(utils.find_julia_executable()) == portable


def test_windows_conventional_fallback_selects_latest_version(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        utils, "__file__", str(tmp_path / "libsipy" / "utils.py")
    )
    monkeypatch.setattr(utils.platform, "system", lambda: "Windows")
    monkeypatch.setattr(utils.shutil, "which", lambda name: None)
    local_app_data = tmp_path / "Local AppData"
    older = (
        local_app_data / "Programs" / "Julia" / "julia-1.9.0" / "bin" / "julia.exe"
    )
    newer = (
        local_app_data / "Programs" / "Julia" / "julia-1.10.0" / "bin" / "julia.exe"
    )
    for executable in (older, newer):
        executable.parent.mkdir(parents=True)
        executable.write_text("fake", encoding="utf-8")
        executable.chmod(0o755)
    monkeypatch.setenv("LOCALAPPDATA", str(local_app_data))
    monkeypatch.delenv("ProgramFiles", raising=False)
    monkeypatch.delenv("ProgramFiles(x86)", raising=False)

    assert Path(utils.find_julia_executable()) == newer


def test_unix_path_discovery_and_missing_julia(monkeypatch):
    monkeypatch.setattr(utils.platform, "system", lambda: "Linux")
    monkeypatch.setattr(utils.shutil, "which", lambda name: "/usr/bin/julia")
    monkeypatch.setattr(utils.os.path, "isfile", lambda path: path == "/usr/bin/julia")
    monkeypatch.setattr(utils.os, "access", lambda path, mode: True)
    assert utils.find_julia_executable() == "/usr/bin/julia"

    monkeypatch.setattr(utils.shutil, "which", lambda name: None)
    monkeypatch.setattr(utils.os.path, "isfile", lambda path: False)
    monkeypatch.setattr(
        utils.subprocess,
        "run",
        Mock(side_effect=OSError("julia unavailable")),
    )
    assert utils.find_julia_executable() is None


def test_invalid_discovery_candidates_are_skipped(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        utils, "__file__", str(tmp_path / "libsipy" / "utils.py")
    )
    monkeypatch.setattr(utils.platform, "system", lambda: "Windows")
    monkeypatch.setattr(
        utils.shutil, "which", lambda name: str(tmp_path / "missing.exe")
    )
    monkeypatch.delenv("LOCALAPPDATA", raising=False)
    monkeypatch.delenv("ProgramFiles", raising=False)
    monkeypatch.delenv("ProgramFiles(x86)", raising=False)

    assert utils.find_julia_executable() is None


def test_execute_uses_argument_list_shell_false_and_spaces(
    tmp_path, fake_julia, monkeypatch
):
    script = tmp_path / "script with spaces.jl"
    script.write_text('println("ok")', encoding="utf-8")
    calls = capture_run(monkeypatch)

    result = julia_wrap.execute(
        str(script),
        {"predictors": "x1,x2", "count": 3},
        str(fake_julia),
    )

    assert result == ["line 1", "line 2"]
    assert calls[0]["command"] == [
        str(fake_julia),
        "--startup-file=no",
        str(script),
        "--predictors",
        "x1,x2",
        "--count",
        "3",
    ]
    assert calls[0]["kwargs"]["shell"] is False
    assert calls[0]["kwargs"]["encoding"] == "utf-8"
    assert calls[0]["kwargs"]["errors"] == "replace"


def test_execute_missing_executable_and_script(tmp_path, fake_julia):
    script = tmp_path / "script.jl"
    script.write_text("", encoding="utf-8")
    with pytest.raises(FileNotFoundError, match="Julia executable"):
        julia_wrap.execute(str(script), {}, str(tmp_path / "missing"))
    with pytest.raises(FileNotFoundError, match="Julia script"):
        julia_wrap.execute(str(tmp_path / "missing.jl"), {}, str(fake_julia))


def test_nonzero_exit_preserves_stdout_and_stderr(tmp_path, fake_julia, monkeypatch):
    script = tmp_path / "script.jl"
    script.write_text("", encoding="utf-8")
    error = subprocess.CalledProcessError(
        2, ["julia"], output="partial output", stderr="Julia failed"
    )
    capture_run(monkeypatch, side_effect=error)

    with pytest.raises(subprocess.CalledProcessError) as raised:
        julia_wrap.execute(str(script), {}, str(fake_julia))

    assert raised.value.stdout == "partial output"
    assert raised.value.stderr == "Julia failed"


def test_launch_exception_propagates(tmp_path, fake_julia, monkeypatch):
    script = tmp_path / "script.jl"
    script.write_text("", encoding="utf-8")
    capture_run(monkeypatch, side_effect=OSError("cannot launch"))

    with pytest.raises(OSError, match="cannot launch"):
        julia_wrap.execute(str(script), {}, str(fake_julia))


@pytest.mark.parametrize("model_type", ["ols", "lm", "lasso"])
def test_regression_models_use_temp_files_and_quote_names(
    dataframe, fake_julia, monkeypatch, tmp_path, model_type
):
    monkeypatch.chdir(tmp_path)
    calls = capture_run(monkeypatch)

    result = julia_wrap.regression(
        dataframe,
        'y "value"',
        predictors=None,
        model_type=model_type,
        julia_exe_path=str(fake_julia),
    )

    assert result == ["line 1", "line 2"]
    assert calls[0]["command"][0] == str(fake_julia)
    assert calls[0]["command"][1] == "--startup-file=no"
    assert calls[0]["kwargs"]["shell"] is False
    assert 'data[:, "y \\"value\\""]' in calls[0]["script"]
    assert '["x one", "α score"]' in calls[0]["script"]
    assert "normalizenames=false" in calls[0]["script"]
    assert "α score" in calls[0]["csv"]
    assert not calls[0]["script_path"].exists()
    assert not calls[0]["csv_path"].exists()
    assert list(tmp_path.glob("data_*.csv")) == []
    if model_type == "lasso":
        assert "not genuine Lasso" in calls[0]["script"]
    else:
        assert "OLS Regression Results" in calls[0]["script"]


def test_default_regression_model_works(dataframe, fake_julia, monkeypatch):
    calls = capture_run(monkeypatch)

    julia_wrap.regression(
        dataframe,
        'y "value"',
        ["x one"],
        julia_exe_path=str(fake_julia),
    )

    assert "OLS Regression Results" in calls[0]["script"]


def test_temp_files_cleaned_after_subprocess_failure(
    dataframe, fake_julia, monkeypatch
):
    error = subprocess.CalledProcessError(1, ["julia"], stderr="failed")
    calls = capture_run(monkeypatch, side_effect=error)

    with pytest.raises(subprocess.CalledProcessError):
        julia_wrap.regression(
            dataframe,
            'y "value"',
            ["x one"],
            julia_exe_path=str(fake_julia),
        )

    assert not calls[0]["script_path"].exists()
    assert not calls[0]["csv_path"].exists()


def test_cleanup_failure_does_not_mask_execution_failure(
    dataframe, fake_julia, monkeypatch, capsys
):
    error = subprocess.CalledProcessError(1, ["julia"], stderr="failed")
    capture_run(monkeypatch, side_effect=error)
    monkeypatch.setattr(
        julia_wrap.shutil,
        "rmtree",
        Mock(side_effect=OSError("cleanup failed")),
    )

    with pytest.raises(subprocess.CalledProcessError):
        julia_wrap.regression(
            dataframe,
            'y "value"',
            ["x one"],
            julia_exe_path=str(fake_julia),
        )

    assert "could not remove temporary Julia files" in capsys.readouterr().err


@pytest.mark.parametrize(
    "call",
    [
        lambda df, exe: julia_wrap.regression(
            df, "missing", ["x one"], julia_exe_path=str(exe)
        ),
        lambda df, exe: julia_wrap.regression(
            df, 'y "value"', ["missing"], julia_exe_path=str(exe)
        ),
        lambda df, exe: julia_wrap.regression(
            df,
            'y "value"',
            ["x one"],
            model_type="ridge",
            julia_exe_path=str(exe),
        ),
        lambda df, exe: julia_wrap.regression(
            df,
            'y "value"',
            [],
            julia_exe_path=str(exe),
        ),
    ],
)
def test_invalid_regression_inputs_fail_before_subprocess(
    dataframe, fake_julia, monkeypatch, call
):
    run = Mock(side_effect=AssertionError("subprocess should not run"))
    monkeypatch.setattr(julia_wrap.subprocess, "run", run)

    with pytest.raises(ValueError):
        call(dataframe, fake_julia)

    run.assert_not_called()


def test_empty_and_duplicate_dataframe_rejected(fake_julia):
    with pytest.raises(ValueError, match="must not be empty"):
        julia_wrap.regression(
            pd.DataFrame({"y": [], "x": []}),
            "y",
            ["x"],
            julia_exe_path=str(fake_julia),
        )
    duplicate = pd.DataFrame([[1, 2]], columns=["y", "y"])
    with pytest.raises(ValueError, match="duplicate"):
        julia_wrap.regression(
            duplicate,
            "y",
            ["y"],
            julia_exe_path=str(fake_julia),
        )


def test_julia_string_escapes_quotes_backslashes_and_dollar():
    value = 'C:\\Temp "quoted"\\$data.csv'
    assert julia_wrap._julia_string(value) == (
        '"C:\\\\Temp \\"quoted\\"\\\\\\$data.csv"'
    )


def _structured_run(monkeypatch, fragment=None, raw=None, error=None,
                    stdout="OLS Regression Results:\n"):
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
        return completed(stdout=stdout)

    monkeypatch.setattr(julia_wrap.subprocess, "run", fake_run)
    return calls


_FRAGMENT = {
    "summary": {"n": 3, "rmse": 0.0, "r_squared": 1.0},
    "tables": [{"name": "coefficients", "columns": ["term", "estimate"],
                "rows": [["Intercept", 0.0], ["α score", 1.0]]}],
    "figures": [], "metadata": {"model": "lm"},
}


@pytest.mark.parametrize("model", ["lm", "ols"])
def test_regression_structured_envelope(dataframe, fake_julia, monkeypatch,
                                        model):
    calls = _structured_run(monkeypatch, fragment=_FRAGMENT)
    envelope = julia_wrap.regression_structured(
        dataframe, 'y "value"', ["α score"], model_type=model,
        julia_exe_path=str(fake_julia))
    assert envelope["schema_version"] == "1.0"
    assert envelope["language"] == "julia"
    assert envelope["operation"] == "regression"
    assert envelope["status"] == "ok"
    assert envelope["summary"] == {"n": 3, "rmse": 0.0, "r_squared": 1.0}
    assert envelope["tables"][0]["rows"][1] == ["α score", 1.0]
    assert envelope["metadata"]["model"] == "lm"
    assert "SIPY_RESULT_PATH" in calls[0]["script"]
    assert "sipy_json_value" in calls[0]["script"]
    from libsipy import results
    assert "α score" in results.to_json(envelope)


def test_regression_structured_lasso_note(dataframe, fake_julia, monkeypatch):
    fragment = dict(_FRAGMENT, metadata={"model": "lasso"})
    _structured_run(monkeypatch, fragment=fragment)
    envelope = julia_wrap.regression_structured(
        dataframe, 'y "value"', ["x one"], model_type="lasso",
        julia_exe_path=str(fake_julia))
    assert "not genuine Lasso" in envelope["metadata"]["note"]


def test_regression_structured_missing_and_malformed_sidecar(
        dataframe, fake_julia, monkeypatch):
    _structured_run(monkeypatch, fragment=None)
    envelope = julia_wrap.regression_structured(
        dataframe, 'y "value"', ["x one"], julia_exe_path=str(fake_julia))
    assert envelope["status"] == "ok" and envelope["summary"] == {}
    _structured_run(monkeypatch, raw="{not json")
    envelope = julia_wrap.regression_structured(
        dataframe, 'y "value"', ["x one"], julia_exe_path=str(fake_julia))
    assert envelope["status"] == "ok"
    assert any("sidecar discarded" in w
               for w in envelope["metadata"]["warnings"])


def test_regression_structured_invalid_table_discarded(
        dataframe, fake_julia, monkeypatch):
    fragment = {"summary": {"n": 3},
                "tables": [{"name": "bad", "columns": ["a"],
                            "rows": [[1, 2]]}],
                "figures": [], "metadata": {}, "bogus": 1}
    _structured_run(monkeypatch, fragment=fragment)
    envelope = julia_wrap.regression_structured(
        dataframe, 'y "value"', ["x one"], julia_exe_path=str(fake_julia))
    assert envelope["tables"] == [] and envelope["summary"] == {"n": 3}
    warnings = envelope["metadata"]["warnings"]
    assert any("bad" in w for w in warnings)
    assert any("bogus" in w for w in warnings)


def test_regression_structured_failure_statuses(
        dataframe, fake_julia, monkeypatch):
    error = subprocess.CalledProcessError(
        1, ["julia"], output="out\n", stderr="boom\n")
    _structured_run(monkeypatch, fragment=_FRAGMENT, error=error)
    envelope = julia_wrap.regression_structured(
        dataframe, 'y "value"', ["x one"], julia_exe_path=str(fake_julia))
    assert envelope["status"] == "partial"
    assert envelope["error"]["returncode"] == 1
    assert envelope["stdout"] == "out\n"
    _structured_run(monkeypatch, fragment={"summary": {}, "tables": [],
                                           "figures": [],
                                           "metadata": {"x": 1}},
                    error=error)
    envelope = julia_wrap.regression_structured(
        dataframe, 'y "value"', ["x one"], julia_exe_path=str(fake_julia))
    assert envelope["status"] == "error"


def test_legacy_regression_parity_and_exception(
        dataframe, fake_julia, monkeypatch):
    calls = capture_run(monkeypatch)
    assert julia_wrap.regression(
        dataframe, 'y "value"', ["x one"],
        julia_exe_path=str(fake_julia)) == ["line 1", "line 2"]
    assert "SIPY_RESULT_PATH" not in calls[0]["script"]
    error = subprocess.CalledProcessError(
        2, ["julia"], output="o\n", stderr="e\n")
    capture_run(monkeypatch, side_effect=error)
    with pytest.raises(subprocess.CalledProcessError) as caught:
        julia_wrap.regression(
            dataframe, 'y "value"', ["x one"],
            julia_exe_path=str(fake_julia))
    assert caught.value.returncode == 2
    assert caught.value.stdout == "o\n"


@pytest.mark.skipif(utils.find_julia_executable() is None,
                    reason="Julia not available")
def test_regression_structured_real_julia():
    df = pd.DataFrame({"y": [1.0, 3.0, 5.0, 7.0],
                       "x": [0.0, 1.0, 2.0, 3.0]})
    envelope = julia_wrap.regression_structured(
        df, "y", ["x"],
        julia_exe_path=utils.find_julia_executable())
    assert envelope["status"] == "ok"
    assert envelope["summary"]["n"] == 4
    rows = envelope["tables"][0]["rows"]
    assert rows[0][0] == "Intercept"
    assert abs(rows[0][1] - 1.0) < 1e-8
    assert abs(rows[1][1] - 2.0) < 1e-8


def test_structured_missing_executable_returns_error_envelope(
        dataframe, tmp_path):
    envelope = julia_wrap.regression_structured(
        dataframe, 'y "value"', ["x one"],
        julia_exe_path=str(tmp_path / "no-julia"))
    assert envelope["status"] == "error"
    assert envelope["error"]["type"] == "FileNotFoundError"
    with pytest.raises(ValueError):
        julia_wrap.regression_structured(
            dataframe, 'y "value"', ["x one"], model_type="ridge",
            julia_exe_path=str(tmp_path / "no-julia"))


def test_structured_launch_oserror_returns_error_envelope(
        dataframe, fake_julia, monkeypatch):
    def boom(command, **kwargs):
        raise OSError("cannot launch")
    monkeypatch.setattr(julia_wrap.subprocess, "run", boom)
    envelope = julia_wrap.regression_structured(
        dataframe, 'y "value"', ["x one"],
        julia_exe_path=str(fake_julia))
    assert envelope["status"] == "error"
    assert envelope["error"]["message"] == "cannot launch"


def test_structured_malformed_sidecar_field_types(
        dataframe, fake_julia, monkeypatch):
    _structured_run(monkeypatch, fragment={
        "summary": {"n": 3}, "tables": 5, "figures": "x",
        "metadata": {"warnings": 7}})
    envelope = julia_wrap.regression_structured(
        dataframe, 'y "value"', ["x one"],
        julia_exe_path=str(fake_julia))
    assert envelope["status"] == "ok"
    assert envelope["tables"] == [] and envelope["figures"] == []
    warnings = envelope["metadata"]["warnings"]
    assert any("tables discarded" in w for w in warnings)
    assert any("metadata.warnings discarded" in w for w in warnings)


def test_encoder_records_nonfinite_warnings(dataframe, fake_julia,
                                            monkeypatch):
    calls = _structured_run(monkeypatch, fragment=dict(
        _FRAGMENT, summary={"n": 3, "rmse": 0.0, "r_squared": None},
        metadata={"model": "lm",
                  "warnings": ["summary.r_squared: non-finite value converted to null"]}))
    envelope = julia_wrap.regression_structured(
        dataframe, 'y "value"', ["x one"],
        julia_exe_path=str(fake_julia))
    assert envelope["summary"]["r_squared"] is None
    assert "summary.r_squared: non-finite value converted to null" in \
        envelope["metadata"]["warnings"]
    assert "sipy_warnings" in calls[0]["script"]


@pytest.mark.parametrize("bad", [0, "", False, None])
def test_structured_falsey_malformed_sidecar_fields(
        dataframe, fake_julia, monkeypatch, bad):
    _structured_run(monkeypatch, fragment={
        "summary": {"n": 3}, "tables": bad, "figures": bad,
        "metadata": {"warnings": bad}})
    envelope = julia_wrap.regression_structured(
        dataframe, 'y "value"', ["x one"],
        julia_exe_path=str(fake_julia))
    assert envelope["status"] == "ok"
    warnings = envelope["metadata"]["warnings"]
    assert any("tables discarded" in w for w in warnings)
    assert any("figures discarded" in w for w in warnings)
    assert any("metadata.warnings discarded" in w for w in warnings)


def test_encoder_warning_identifies_field(dataframe, fake_julia,
                                         monkeypatch):
    calls = _structured_run(monkeypatch, fragment=_FRAGMENT)
    julia_wrap.regression_structured(
        dataframe, 'y "value"', ["x one"],
        julia_exe_path=str(fake_julia))
    script = calls[0]["script"]
    assert '"summary.r_squared"' in script
    assert '"summary.rmse"' in script
    assert '"coefficients." * terms[i]' in script
