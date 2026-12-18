import pandas as pd
import pytest

from libsipy.workspace import (
    load_workspace_ini,
    load_workspace_json,
    save_workspace_ini,
    save_workspace_json,
)


@pytest.fixture
def workspace_payload():
    frame = pd.DataFrame(
        {"value": [1.5, 2.5], "label": ["A", "B"]},
        index=pd.Index([10, 20], name="row"),
    )
    series = pd.Series([7, 8, 9], index=pd.Index(["a", "b", "c"], name="item"))
    return {
        "count": 7,
        "environment": {"timing": False, "separator": ",", "prompt": ">>>"},
        "history": {"1": "let x be list 1,2,3"},
        "data": {"frame": frame, "series": series},
        "result": {"1": "x = [1.0, 2.0, 3.0]"},
        "timestamp": {"1": "1;2026-12-18"},
    }


def test_json_save_load_dataframe_and_series(tmp_path, workspace_payload):
    filepath = tmp_path / "workspace.SEnvJ"

    save_workspace_json(str(filepath), workspace_payload)
    loaded = load_workspace_json(str(filepath))

    pd.testing.assert_frame_equal(
        loaded["data"]["frame"],
        workspace_payload["data"]["frame"],
        check_names=False,
    )
    pd.testing.assert_series_equal(
        loaded["data"]["series"],
        workspace_payload["data"]["series"],
        check_names=False,
    )


def test_json_preserves_metadata(tmp_path, workspace_payload):
    filepath = tmp_path / "workspace.SEnvJ"

    save_workspace_json(str(filepath), workspace_payload)
    loaded = load_workspace_json(str(filepath))

    assert loaded["count"] == 7
    assert loaded["environment"] == workspace_payload["environment"]
    assert loaded["history"] == workspace_payload["history"]
    assert loaded["result"] == workspace_payload["result"]
    assert loaded["timestamp"] == workspace_payload["timestamp"]


def test_json_empty_workspace(tmp_path):
    filepath = tmp_path / "empty.SEnvJ"
    payload = {"count": 0, "environment": {}, "history": {}, "data": {}, "result": {}, "timestamp": {}}

    save_workspace_json(str(filepath), payload)
    loaded = load_workspace_json(str(filepath))

    assert loaded["count"] == 0
    assert loaded["data"] == {}
    assert loaded["environment"] == {}


def test_json_missing_file_raises(tmp_path):
    missing = tmp_path / "missing.SEnvJ"

    with pytest.raises(FileNotFoundError, match="Workspace file not found"):
        load_workspace_json(str(missing))


def test_json_unsupported_float_data_type_raises(tmp_path):
    filepath = tmp_path / "unsupported.SEnvJ"

    with pytest.raises(TypeError, match="Unsupported type"):
        save_workspace_json(str(filepath), {"data": {"numeric": 3.14}})


def test_json_save_does_not_modify_original_workspace(tmp_path, workspace_payload):
    filepath = tmp_path / "workspace.SEnvJ"
    original_frame = workspace_payload["data"]["frame"].copy(deep=True)
    original_series = workspace_payload["data"]["series"].copy(deep=True)

    save_workspace_json(str(filepath), workspace_payload)

    pd.testing.assert_frame_equal(workspace_payload["data"]["frame"], original_frame)
    pd.testing.assert_series_equal(workspace_payload["data"]["series"], original_series)


def test_ini_save_load_dataframe_and_series(tmp_path, workspace_payload):
    filepath = tmp_path / "workspace.SEnvI"

    save_workspace_ini(str(filepath), workspace_payload)
    loaded = load_workspace_ini(str(filepath))

    pd.testing.assert_frame_equal(
        loaded["data"]["frame"],
        workspace_payload["data"]["frame"],
        check_exact=False,
        check_names=False,
    )
    pd.testing.assert_series_equal(
        loaded["data"]["series"],
        workspace_payload["data"]["series"],
        check_exact=False,
        check_names=False,
    )


def test_ini_preserves_metadata_and_converts_environment_types(tmp_path, workspace_payload):
    filepath = tmp_path / "workspace.SEnvI"

    save_workspace_ini(str(filepath), workspace_payload)
    loaded = load_workspace_ini(str(filepath))

    assert loaded["count"] == 7
    assert loaded["environment"] == workspace_payload["environment"]
    assert loaded["history"] == workspace_payload["history"]
    assert loaded["result"] == workspace_payload["result"]
    assert loaded["timestamp"] == workspace_payload["timestamp"]


def test_ini_scalar_list_and_dict_values_are_supported(tmp_path):
    filepath = tmp_path / "raw.SEnvI"
    payload = {
        "count": 3,
        "environment": {},
        "history": {},
        "data": {
            "integer": 5,
            "floating": 2.5,
            "text": "hello",
            "list": [1, 2, 3],
            "dictionary": {"key": "value"},
        },
        "result": {},
        "timestamp": {},
    }

    save_workspace_ini(str(filepath), payload)
    loaded = load_workspace_ini(str(filepath))

    assert loaded["data"]["integer"] == 5
    assert loaded["data"]["floating"] == 2.5
    assert loaded["data"]["text"] == "hello"
    assert loaded["data"]["list"] == [1, 2, 3]
    assert loaded["data"]["dictionary"] == {"key": "value"}


def test_ini_empty_workspace(tmp_path):
    filepath = tmp_path / "empty.SEnvI"
    payload = {"count": 0, "environment": {}, "history": {}, "data": {}, "result": {}, "timestamp": {}}

    save_workspace_ini(str(filepath), payload)
    loaded = load_workspace_ini(str(filepath))

    assert loaded["count"] == 0
    assert loaded["data"] == {}


def test_ini_missing_file_raises(tmp_path):
    missing = tmp_path / "missing.SEnvI"

    with pytest.raises(FileNotFoundError, match="Workspace file not found"):
        load_workspace_ini(str(missing))


def test_ini_malformed_payload_falls_back_to_raw_string(tmp_path):
    filepath = tmp_path / "malformed.SEnvI"
    filepath.write_text(
        "[meta]\n"
        "version = SiPy-Workspace-1.0\n"
        "count = 1\n\n"
        "[environment]\n\n"
        "[history]\n\n"
        "[result]\n\n"
        "[timestamp]\n\n"
        "[data]\n"
        "broken = not-json\n",
        encoding="utf-8",
    )

    loaded = load_workspace_ini(str(filepath))

    assert loaded["data"] == {"broken": "not-json"}
