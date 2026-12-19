import configparser
import json

import numpy as np
import pandas as pd
import pytest

from sipy import SiPy_Shell
from libsipy.workspace import load_workspace_ini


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


def _snapshot_workspace_state(shell):
    return {
        "count": shell.count,
        "environment": shell.environment.copy(),
        "history": shell.history.copy(),
        "data": shell.data.copy(),
        "result": shell.result.copy(),
        "timestamp": shell.timestamp.copy(),
    }


def _assert_workspace_state_unchanged(shell, original):
    assert shell.count == original["count"]
    assert shell.environment == original["environment"]
    assert shell.history == original["history"]
    assert shell.result == original["result"]
    assert shell.timestamp == original["timestamp"]
    assert shell.data.keys() == original["data"].keys()
    for key, value in original["data"].items():
        current = shell.data[key]
        if isinstance(value, pd.DataFrame):
            pd.testing.assert_frame_equal(current, value)
        elif isinstance(value, pd.Series):
            pd.testing.assert_series_equal(current, value)
        elif isinstance(value, np.ndarray):
            np.testing.assert_array_equal(current, value)
        else:
            assert current == value


def test_save_workspace_json_command(tmp_path, shell):
    name = str(tmp_path / "saved-json")

    ret = shell.do_environment(["save"], {"name": name, "format": "json"})

    filepath = tmp_path / "saved-json.SEnvJ"
    assert filepath.exists()
    assert "saved as" in ret
    raw = json.loads(filepath.read_text(encoding="utf-8"))
    assert raw["format"] == "SiPy-Workspace-2.0"
    assert raw["version"] == "2.0"
    assert raw["metadata"]["count"] == shell.count


def test_save_workspace_ini_command(tmp_path, shell):
    name = str(tmp_path / "saved-ini")

    ret = shell.do_environment(["save"], {"name": name, "format": "ini"})

    filepath = tmp_path / "saved-ini.SEnvI"
    assert filepath.exists()
    assert "saved as" in ret
    parser = configparser.ConfigParser(interpolation=None)
    parser.optionxform = str
    parser.read(filepath, encoding="utf-8")
    assert parser["meta"]["format"] == "SiPy-Workspace-2.0"
    assert parser["meta"]["version"] == "2.0"
    assert parser["meta"]["count"] == str(shell.count)


def test_save_without_format_defaults_to_ini_through_interpreter(tmp_path, shell):
    name = str(tmp_path / "default-workspace")

    ret = shell.interpret("environment save name=%s" % name)

    filepath = tmp_path / "default-workspace.SEnvI"
    assert filepath.exists()
    assert "Format = ini" in ret
    parser = configparser.ConfigParser(interpolation=None)
    parser.read(filepath, encoding="utf-8")
    assert parser["meta"]["format"] == "SiPy-Workspace-2.0"
    assert parser["meta"]["version"] == "2.0"
    assert parser["meta"]["count"] == "3"


@pytest.mark.parametrize("workspace_format, extension", [("json", ".SEnvJ"), ("ini", ".SEnvI")])
def test_explicit_workspace_formats_work_through_interpreter(tmp_path, shell, workspace_format, extension):
    name = str(tmp_path / ("command-" + workspace_format))

    ret = shell.interpret("environment save name=%s format=%s" % (name, workspace_format))

    filepath = tmp_path / ("command-" + workspace_format + extension)
    assert filepath.exists()
    assert "Format = %s" % workspace_format in ret


@pytest.mark.parametrize("workspace_format, extension, quote", [
    ("ini", ".SEnvI", '"'),
    ("json", ".SEnvJ", "'"),
])
def test_workspace_save_and_load_paths_with_spaces_through_interpreter(
    tmp_path, shell, workspace_format, extension, quote
):
    folder = tmp_path / "workspace folder"
    folder.mkdir()
    name = folder / "analysis results"
    original = shell.data["frame"].copy()

    ret = shell.interpret(
        "environment save name=%s%s%s format=%s"
        % (quote, name, quote, workspace_format)
    )
    filepath = folder / ("analysis results" + extension)
    assert filepath.exists()
    assert "saved as" in ret

    shell.data = {"changed": pd.Series([99])}
    ret = shell.interpret(
        "environment load path=%s%s%s format=%s"
        % (quote, filepath, quote, workspace_format)
    )
    assert "Environment loaded" in ret
    pd.testing.assert_frame_equal(shell.data["frame"], original)
    pd.testing.assert_series_equal(
        shell.data["series"], pd.Series([7, 8], index=["a", "b"])
    )


def test_workspace_load_command_is_parsed_and_restores_data(tmp_path, monkeypatch, shell):
    monkeypatch.chdir(tmp_path)
    shell.interpret("environment save name=parsed format=json")
    shell.data = {"changed": pd.Series([99])}

    ret = shell.interpret("environment load path=parsed.SEnvJ format=json")

    assert "Environment loaded" in ret
    assert set(shell.data) == {"frame", "series"}
    pd.testing.assert_frame_equal(shell.data["frame"], pd.DataFrame({"value": [1, 2]}, index=[10, 20]))
    pd.testing.assert_series_equal(shell.data["series"], pd.Series([7, 8], index=["a", "b"]))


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


def test_load_defaults_to_ini_and_restores_complete_state(tmp_path, shell):
    filepath = tmp_path / "default-load.SEnvI"
    shell.do_environment(["save"], {"name": str(tmp_path / "default-load"), "format": "ini"})
    shell.count = 99
    shell.environment = {"changed": True}
    shell.history = {}
    shell.data = {}
    shell.result = {}
    shell.timestamp = {}

    ret = shell.do_environment(["load"], {"path": str(filepath)})

    assert "Format = ini" in ret
    assert shell.count == 3
    assert shell.environment == {"timing": False, "separator": ",", "prompt": ">>>"}
    assert shell.history == {"1": "old command", "2": "another command"}
    assert shell.result == {"1": "old result", "2": "another result"}
    assert shell.timestamp == {"1": "old timestamp", "2": "another timestamp"}
    pd.testing.assert_frame_equal(shell.data["frame"], pd.DataFrame({"value": [1, 2]}, index=[10, 20]))
    pd.testing.assert_series_equal(shell.data["series"], pd.Series([7, 8], index=["a", "b"]))


@pytest.mark.parametrize("workspace_format", ["json", "ini"])
def test_legacy_workspace_loads_through_command_interface(tmp_path, monkeypatch, shell, workspace_format):
    monkeypatch.chdir(tmp_path)
    frame = pd.DataFrame({"value": [1.5, 2.5]}, index=[10, 20])
    series = pd.Series([7, 8], index=["a", "b"])
    filepath = tmp_path / ("legacy.SEnvJ" if workspace_format == "json" else "legacy.SEnvI")

    if workspace_format == "json":
        legacy = {
            "version": "SiPy-Workspace-1.0",
            "count": 12,
            "environment": {"timing": "True", "separator": ","},
            "history": {"11": "old command"},
            "data": {
                "frame": {"__type__": "DataFrame", "value": frame.to_json(orient="split")},
                "series": {"__type__": "Series", "value": series.to_json(orient="split")},
            },
            "result": {"11": "old result"},
            "timestamp": {"11": "old timestamp"},
        }
        filepath.write_text(json.dumps(legacy), encoding="utf-8")
    else:
        parser = configparser.ConfigParser(interpolation=None)
        parser.optionxform = str
        parser["meta"] = {"version": "SiPy-Workspace-1.0", "count": "12"}
        parser["environment"] = {"timing": "True", "separator": ","}
        parser["history"] = {"11": "old command"}
        parser["data"] = {
            "frame": json.dumps({
                "__type__": "dataframe",
                "data": {"data": [[1.5], [2.5]], "columns": ["value"], "index": [10, 20]},
            }),
            "series": json.dumps({"__type__": "series", "data": series.to_dict()}),
        }
        parser["result"] = {"11": "old result"}
        parser["timestamp"] = {"11": "old timestamp"}
        with filepath.open("w", encoding="utf-8") as handle:
            parser.write(handle)

    ret = shell.interpret("environment load path=%s format=%s" % (filepath.name, workspace_format))

    assert "Environment loaded" in ret
    assert shell.count == 13
    assert shell.environment == {"timing": True, "separator": ","}
    assert shell.history == {"11": "old command"}
    assert shell.result["11"] == "old result"
    assert shell.result["12"] == ret
    assert shell.timestamp["11"] == "old timestamp"
    assert "12" in shell.timestamp
    pd.testing.assert_frame_equal(shell.data["frame"], frame)
    pd.testing.assert_series_equal(shell.data["series"], series, check_names=False)

    converted_format = "ini" if workspace_format == "json" else "json"
    converted_extension = ".SEnvI" if converted_format == "ini" else ".SEnvJ"
    converted_name = tmp_path / ("migrated-" + converted_format)
    shell.do_environment(["save"], {"name": str(converted_name), "format": converted_format})
    if converted_format == "json":
        migrated = json.loads((tmp_path / (converted_name.name + converted_extension)).read_text(encoding="utf-8"))
        assert migrated["format"] == "SiPy-Workspace-2.0"
        assert migrated["version"] == "2.0"
    else:
        migrated = configparser.ConfigParser(interpolation=None)
        migrated.read(tmp_path / (converted_name.name + converted_extension), encoding="utf-8")
        assert migrated["meta"]["format"] == "SiPy-Workspace-2.0"
        assert migrated["meta"]["version"] == "2.0"


def test_cross_format_conversion_through_commands_preserves_typed_values(tmp_path, monkeypatch, shell):
    monkeypatch.chdir(tmp_path)
    array = np.array([[1, 2], [3, 4]], dtype=np.int16)
    shell.data["array"] = array
    shell.data["nullable"] = pd.Series([1, pd.NA, 3], dtype="Int64", name="nullable")

    assert "Format = ini" in shell.interpret("environment save name=source format=ini")
    shell.data = {}
    assert "Environment loaded" in shell.interpret("environment load path=source.SEnvI format=ini")
    assert "Format = json" in shell.interpret("environment save name=converted format=json")

    converted_json = json.loads((tmp_path / "converted.SEnvJ").read_text(encoding="utf-8"))
    assert converted_json["format"] == "SiPy-Workspace-2.0"
    assert converted_json["version"] == "2.0"
    assert "Format = json" in shell.interpret("environment save name=roundtrip format=json")
    shell.data = {}
    shell.interpret("environment load path=roundtrip.SEnvJ format=json")
    assert "Format = ini" in shell.interpret("environment save name=converted-back format=ini")

    converted_ini = configparser.ConfigParser(interpolation=None)
    converted_ini.read(tmp_path / "converted-back.SEnvI", encoding="utf-8")
    assert converted_ini["meta"]["format"] == "SiPy-Workspace-2.0"
    assert converted_ini["meta"]["version"] == "2.0"
    workspace = load_workspace_ini(str(tmp_path / "converted-back.SEnvI"))
    np.testing.assert_array_equal(workspace["data"]["array"], array)
    pd.testing.assert_series_equal(workspace["data"]["nullable"], pd.Series([1, pd.NA, 3], dtype="Int64", name="nullable"))


def test_load_missing_json_workspace_does_not_partially_overwrite_state(tmp_path, shell):
    original = _snapshot_workspace_state(shell)

    ret = shell.do_environment(
        ["load"],
        {"path": str(tmp_path / "missing.SEnvJ"), "format": "json"},
    )

    assert "Unable to load workspace" in ret
    assert "not found" in ret.lower()
    _assert_workspace_state_unchanged(shell, original)


def test_load_missing_ini_workspace_does_not_partially_overwrite_state(tmp_path, shell):
    original = _snapshot_workspace_state(shell)

    ret = shell.do_environment(
        ["load"],
        {"path": str(tmp_path / "missing.SEnvI"), "format": "ini"},
    )

    assert "Unable to load workspace" in ret
    assert "not found" in ret.lower()
    _assert_workspace_state_unchanged(shell, original)


def test_load_malformed_json_workspace_does_not_partially_overwrite_state(tmp_path, shell):
    filepath = tmp_path / "malformed.SEnvJ"
    filepath.write_text("{not-json", encoding="utf-8")
    original = _snapshot_workspace_state(shell)

    ret = shell.do_environment(
        ["load"],
        {"path": str(filepath), "format": "json"},
    )

    assert "Unable to load workspace" in ret
    _assert_workspace_state_unchanged(shell, original)


@pytest.mark.parametrize(
    "workspace_format, content",
    [
        ("ini", "[not-an-ini-header\n"),
        ("json", '{"format":"SiPy-Workspace-3.0","version":"3.0"}'),
        ("ini", "[meta]\nformat = SiPy-Workspace-3.0\nversion = 3.0\ncount = 1\n"),
        (
            "json",
            '{"format":"SiPy-Workspace-2.0","version":"2.0","metadata":{"count":1},'
            '"environment":{},"history":{},"data":{},"result":{}}',
        ),
        (
            "ini",
            "[meta]\nformat = SiPy-Workspace-2.0\nversion = 2.0\ncount = 1\n\n"
            "[environment]\npayload = {}\n[history]\npayload = {}\n[data]\npayload = {}\n",
        ),
    ],
)
def test_failed_workspace_loads_report_error_and_preserve_all_state(
    tmp_path, shell, workspace_format, content
):
    extension = ".SEnvJ" if workspace_format == "json" else ".SEnvI"
    filepath = tmp_path / ("invalid" + extension)
    filepath.write_text(content, encoding="utf-8")
    original = _snapshot_workspace_state(shell)

    ret = shell.do_environment(
        ["load"],
        {"path": str(filepath), "format": workspace_format},
    )

    assert "Unable to load workspace" in ret
    _assert_workspace_state_unchanged(shell, original)


@pytest.mark.parametrize("operation", ["load", "save"])
def test_unsupported_workspace_format_is_clear_and_does_not_change_state(tmp_path, shell, operation):
    original = _snapshot_workspace_state(shell)
    kwargs = {"format": "yaml"}
    if operation == "load":
        kwargs["path"] = str(tmp_path / "unused")
    else:
        kwargs["name"] = str(tmp_path / "unused")

    ret = shell.do_environment([operation], kwargs)

    assert "Unsupported workspace format 'yaml'" in ret
    _assert_workspace_state_unchanged(shell, original)
    assert not (tmp_path / "unused.SEnvI").exists()
    assert not (tmp_path / "unused.SEnvJ").exists()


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
