import pytest

from libsipy.execution_log import (
    _normalize_for_comparison,
    extract_history,
    load_execution_log_ini,
    load_execution_log_json,
    save_execution_log_ini,
    save_execution_log_json,
)


@pytest.fixture
def execution_log_payload():
    return {
        "sipy_version": "0.12.0",
        "sipy_codename": "Test Tea",
        "sipy_release_date": "18 December 2026",
        "environment": {
            "plugin_system": True,
            "separator": ",",
            "verbosity": 0,
        },
        "log_generation_timestamp": {
            "UTC_epoch": "1",
            "Local_Time": "test-time",
        },
        "history": {
            "1": "let x be list 1,2,3",
            "2": "mean arithmetic x",
        },
        "result": {
            "1": "x = [1.0, 2.0, 3.0]",
            "2": "Arithmetic mean = 2.0",
        },
        "timestamp": {
            "1": "1;2026-12-18",
            "2": "2;2026-12-18",
        },
        "system_information": {
            "OS_System": "Windows",
        },
        "important_python_packages": {
            "numpy": "2.4.4",
        },
    }


def test_save_and_load_execution_log_json(tmp_path, execution_log_payload):
    filepath = tmp_path / "execution.SLogJ"

    save_execution_log_json(str(filepath), execution_log_payload)
    loaded = load_execution_log_json(str(filepath))

    assert loaded["sipy_version"] == "0.12.0"
    assert loaded["sipy_codename"] == "Test Tea"
    assert loaded["environment"] == {
        "plugin_system": True,
        "separator": ",",
        "verbosity": 0,
    }
    assert loaded["history"] == execution_log_payload["history"]
    assert loaded["result"] == execution_log_payload["result"]
    assert loaded["important_python_packages"] == {"numpy": "2.4.4"}


def test_save_and_load_execution_log_ini(tmp_path, execution_log_payload):
    filepath = tmp_path / "execution.SLogI"

    save_execution_log_ini(str(filepath), execution_log_payload)
    loaded = load_execution_log_ini(str(filepath))

    assert loaded["sipy_version"] == "0.12.0"
    assert loaded["environment"] == {
        "plugin_system": True,
        "separator": ",",
        "verbosity": "0",
    }
    assert loaded["history"] == execution_log_payload["history"]
    assert loaded["result"] == execution_log_payload["result"]


def test_extract_history_json(tmp_path, execution_log_payload):
    filepath = tmp_path / "execution.SLogJ"
    save_execution_log_json(str(filepath), execution_log_payload)

    entries = extract_history(str(filepath))

    assert entries == [
        {
            "index": 1,
            "command": "let x be list 1,2,3",
            "result": "x = [1.0, 2.0, 3.0]",
            "timestamp": "1;2026-12-18",
        },
        {
            "index": 2,
            "command": "mean arithmetic x",
            "result": "Arithmetic mean = 2.0",
            "timestamp": "2;2026-12-18",
        },
    ]


def test_extract_history_ini(tmp_path, execution_log_payload):
    filepath = tmp_path / "execution.SLogI"
    save_execution_log_ini(str(filepath), execution_log_payload)

    entries = extract_history(str(filepath))

    assert entries == [
        {
            "index": 1,
            "command": "let x be list 1,2,3",
            "result": "x = [1.0, 2.0, 3.0]",
            "timestamp": "1;2026-12-18",
        },
        {
            "index": 2,
            "command": "mean arithmetic x",
            "result": "Arithmetic mean = 2.0",
            "timestamp": "2;2026-12-18",
        },
    ]


@pytest.mark.parametrize(
    ("saver", "suffix"),
    [
        (save_execution_log_json, ".SLogJ"),
        (save_execution_log_ini, ".SLogI"),
    ],
)
def test_extract_history_missing_timestamp_is_none(
    tmp_path, execution_log_payload, saver, suffix
):
    del execution_log_payload["timestamp"]["2"]
    filepath = tmp_path / ("execution" + suffix)
    saver(str(filepath), execution_log_payload)

    entries = extract_history(str(filepath))

    assert entries[0]["timestamp"] == "1;2026-12-18"
    assert entries[1] == {
        "index": 2,
        "command": "mean arithmetic x",
        "result": "Arithmetic mean = 2.0",
        "timestamp": None,
    }


def test_extract_history_preserves_numeric_order_and_timestamp_association(
    tmp_path, execution_log_payload
):
    execution_log_payload["history"]["10"] = "variance x"
    execution_log_payload["result"]["10"] = "Variance = 1.0"
    execution_log_payload["timestamp"]["10"] = "10;2026-12-18"
    for section in ("history", "result", "timestamp"):
        execution_log_payload[section] = {
            key: execution_log_payload[section][key] for key in ("10", "2", "1")
        }
    filepath = tmp_path / "execution.SLogJ"
    save_execution_log_json(str(filepath), execution_log_payload)

    entries = extract_history(str(filepath))

    assert [entry["index"] for entry in entries] == [1, 2, 10]
    assert [entry["command"] for entry in entries] == [
        "let x be list 1,2,3",
        "mean arithmetic x",
        "variance x",
    ]
    assert [entry["result"] for entry in entries] == [
        "x = [1.0, 2.0, 3.0]",
        "Arithmetic mean = 2.0",
        "Variance = 1.0",
    ]
    assert [entry["timestamp"] for entry in entries] == [
        "1;2026-12-18",
        "2;2026-12-18",
        "10;2026-12-18",
    ]


@pytest.mark.parametrize(
    ("loader", "suffix"),
    [
        (load_execution_log_json, ".SLogJ"),
        (load_execution_log_ini, ".SLogI"),
    ],
)
def test_missing_execution_log_raises_file_not_found(tmp_path, loader, suffix):
    missing = tmp_path / ("missing" + suffix)

    with pytest.raises(FileNotFoundError):
        loader(str(missing))


def test_extract_history_missing_file_raises_file_not_found(tmp_path):
    missing = tmp_path / "missing.SLogJ"

    with pytest.raises(FileNotFoundError):
        extract_history(str(missing))


def test_normalize_for_comparison_converts_tuple_and_list_strings():
    assert _normalize_for_comparison((1, 2)) == [1, 2]
    assert _normalize_for_comparison("[1, 2]") == [1, 2]
    assert _normalize_for_comparison("(1, 2)") == [1, 2]
    assert _normalize_for_comparison("not a collection") == "not a collection"
