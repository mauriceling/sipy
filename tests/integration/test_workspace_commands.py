import os

import pandas as pd
import pytest

from sipy import SiPy_Shell


@pytest.fixture
def shell():
    instance = SiPy_Shell.__new__(SiPy_Shell)
    instance.count = 3
    instance.environment = {"timing": False, "separator": ",", "prompt": ">>>"}
    instance.history = {"1": "old command", "2": "another command"}
    instance.data = {
        "frame": pd.DataFrame({"value": [1, 2]}, index=[10, 20]),
        "series": pd.Series([7, 8], index=["a", "b"]),
    }
    instance.result = {"1": "old result", "2": "another result"}
    instance.timestamp = {"1": "old timestamp", "2": "another timestamp"}
    return instance


def test_save_workspace_json_command(tmp_path, shell):
    name = str(tmp_path / "saved-json")

    ret = shell.do_environment(["save"], {"name": name, "format": "json"})

    filepath = tmp_path / "saved-json.SEnvJ"
    assert filepath.exists()
    assert "saved as" in ret


def test_save_workspace_ini_command(tmp_path, shell):
    name = str(tmp_path / "saved-ini")

    ret = shell.do_environment(["save"], {"name": name, "format": "ini"})

    filepath = tmp_path / "saved-ini.SEnvI"
    assert filepath.exists()
    assert "saved as" in ret


def test_load_saved_json_workspace_replaces_existing_state(tmp_path, shell):
    save_name = str(tmp_path / "roundtrip-json")
    shell.do_environment(["save"], {"name": save_name, "format": "json"})

    shell.count = 999
    shell.environment = {"timing": True}
    shell.history = {"old": "must disappear"}
    shell.data = {"old": pd.Series([100])}
    shell.result = {"old": "must disappear"}
    shell.timestamp = {"old": "must disappear"}

    ret = shell.do_environment(
        ["load"],
        {"path": str(tmp_path / "roundtrip-json.SEnvJ"), "format": "json"},
    )

    assert "Environment loaded" in ret
    assert shell.count == 3
    assert shell.environment == {"timing": False, "separator": ",", "prompt": ">>>"}
    assert shell.history == {"1": "old command", "2": "another command"}
    assert set(shell.data) == {"frame", "series"}
    assert shell.result == {"1": "old result", "2": "another result"}
    assert shell.timestamp == {"1": "old timestamp", "2": "another timestamp"}


def test_load_saved_ini_workspace_replaces_existing_state(tmp_path, shell):
    save_name = str(tmp_path / "roundtrip-ini")
    shell.do_environment(["save"], {"name": save_name, "format": "ini"})

    shell.count = 999
    shell.environment = {"timing": True}
    shell.history = {"old": "must disappear"}
    shell.data = {"old": pd.Series([100])}
    shell.result = {"old": "must disappear"}
    shell.timestamp = {"old": "must disappear"}

    ret = shell.do_environment(
        ["load"],
        {"path": str(tmp_path / "roundtrip-ini.SEnvI"), "format": "ini"},
    )

    assert "Environment loaded" in ret
    assert shell.count == 3
    assert shell.environment == {"timing": False, "separator": ",", "prompt": ">>>"}
    assert shell.history == {"1": "old command", "2": "another command"}
    assert set(shell.data) == {"frame", "series"}
    assert shell.result == {"1": "old result", "2": "another result"}
    assert shell.timestamp == {"1": "old timestamp", "2": "another timestamp"}


def test_load_missing_json_workspace_does_not_partially_overwrite_state(tmp_path, shell):
    original = {
        "count": shell.count,
        "environment": shell.environment.copy(),
        "history": shell.history.copy(),
        "data": shell.data.copy(),
        "result": shell.result.copy(),
        "timestamp": shell.timestamp.copy(),
    }

    with pytest.raises(FileNotFoundError):
        shell.do_environment(
            ["load"],
            {"path": str(tmp_path / "missing.SEnvJ"), "format": "json"},
        )

    assert shell.count == original["count"]
    assert shell.environment == original["environment"]
    assert shell.history == original["history"]
    assert shell.data == original["data"]
    assert shell.result == original["result"]
    assert shell.timestamp == original["timestamp"]


def test_load_missing_ini_workspace_does_not_partially_overwrite_state(tmp_path, shell):
    original_count = shell.count
    original_environment = shell.environment.copy()

    with pytest.raises(FileNotFoundError):
        shell.do_environment(
            ["load"],
            {"path": str(tmp_path / "missing.SEnvI"), "format": "ini"},
        )

    assert shell.count == original_count
    assert shell.environment == original_environment


def test_load_malformed_json_workspace_does_not_partially_overwrite_state(tmp_path, shell):
    filepath = tmp_path / "malformed.SEnvJ"
    filepath.write_text("{not-json", encoding="utf-8")
    original_count = shell.count
    original_environment = shell.environment.copy()
    original_history = shell.history.copy()

    with pytest.raises(Exception):
        shell.do_environment(
            ["load"],
            {"path": str(filepath), "format": "json"},
        )

    assert shell.count == original_count
    assert shell.environment == original_environment
    assert shell.history == original_history


def test_json_save_load_restores_supported_data_values(tmp_path, shell):
    name = str(tmp_path / "data-roundtrip")
    shell.do_environment(["save"], {"name": name, "format": "json"})

    shell.data = {}
    shell.do_environment(
        ["load"],
        {"path": str(tmp_path / "data-roundtrip.SEnvJ"), "format": "json"},
    )

    pd.testing.assert_frame_equal(shell.data["frame"], pd.DataFrame({"value": [1, 2]}, index=[10, 20]))
    pd.testing.assert_series_equal(shell.data["series"], pd.Series([7, 8], index=["a", "b"]), check_names=False)
