import base64
import datetime
import math
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import pytest

from libsipy.workspace import (
    _decode_typed,
    _encode_typed,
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


@pytest.mark.parametrize(
    "value",
    [
        None,
        True,
        False,
        42,
        -7,
        3.25,
        "text",
        [1, "two", None, [3, 4]],
        ("tuple", 5, False),
        {"nested": [1, {("tuple", 2): "value"}], "number": 3},
    ],
)
def test_typed_native_round_trip(value):
    encoded = _encode_typed(value)

    assert isinstance(encoded, dict)
    assert _decode_typed(encoded) == value


def test_typed_nested_dictionary_preserves_supported_non_string_keys():
    value = {
        7: "integer",
        2.5: "float",
        ("group", 1): ["tuple", "key"],
    }

    decoded = _decode_typed(_encode_typed(value))

    assert decoded == value
    assert set(type(key) for key in decoded) >= {int, float, tuple}


@pytest.mark.parametrize(
    ("value", "nan", "positive_infinity", "negative_infinity"),
    [
        (float("nan"), True, False, False),
        (float("inf"), False, True, False),
        (float("-inf"), False, False, True),
    ],
)
def test_typed_special_float_round_trip(value, nan, positive_infinity, negative_infinity):
    decoded = _decode_typed(_encode_typed(value))

    if nan:
        assert math.isnan(decoded)
    elif positive_infinity:
        assert decoded == float("inf")
    elif negative_infinity:
        assert decoded == float("-inf")


def test_typed_numpy_scalars_preserve_types_and_dtypes():
    values = [np.int16(-12), np.int64(42), np.float32(1.25), np.float64(-3.5), np.bool_(True)]

    for value in values:
        decoded = _decode_typed(_encode_typed(value))
        assert type(decoded) is type(value)
        assert decoded.dtype == value.dtype
        assert decoded == value


@pytest.mark.parametrize(
    "array",
    [
        np.array([1, 2, 3], dtype=np.int16),
        np.array([[True, False], [False, True]], dtype=np.bool_),
        np.zeros((2, 2, 2), dtype=np.float32),
        np.empty((0, 3), dtype=np.float64),
    ],
)
def test_typed_numpy_arrays_preserve_shape_dtype_and_values(array):
    decoded = _decode_typed(_encode_typed(array))

    np.testing.assert_array_equal(decoded, array)
    assert decoded.dtype == array.dtype
    assert decoded.shape == array.shape


def test_typed_series_preserves_values_dtype_index_name_and_series_name():
    series = pd.Series(
        [1, 2, pd.NA],
        index=pd.Index(["left", "middle", "right"], name="row"),
        name="nullable_int",
        dtype="Int64",
    )

    decoded = _decode_typed(_encode_typed(series))

    pd.testing.assert_series_equal(decoded, series)


def test_typed_series_preserves_datetime_and_missing_values():
    series = pd.Series(
        [pd.Timestamp("2026-01-02 03:04:05"), pd.NaT],
        index=pd.Index([10, 20], name="row"),
        name="observed_at",
    )

    decoded = _decode_typed(_encode_typed(series))

    pd.testing.assert_series_equal(decoded, series)


def test_typed_series_preserves_category_dtype():
    dtype = pd.CategoricalDtype(categories=["low", "high"], ordered=True)
    series = pd.Series(pd.Categorical(["low", "high", "low"], dtype=dtype), name="level")

    decoded = _decode_typed(_encode_typed(series))

    pd.testing.assert_series_equal(decoded, series)


def test_typed_dataframe_preserves_mixed_values_index_columns_and_dtypes():
    frame = pd.DataFrame(
        {
            "count": pd.Series([1, 2], dtype="int64"),
            "flag": pd.Series([True, False], dtype="bool"),
            "label": pd.Series(["A", "B"], dtype="object"),
            "observed": pd.to_datetime(["2026-01-01", "2026-01-02"]),
        },
        index=pd.Index([10, 20], name="row"),
    )
    frame.columns.name = "field"

    decoded = _decode_typed(_encode_typed(frame))

    pd.testing.assert_frame_equal(decoded, frame)


def test_typed_named_index_round_trip():
    index = pd.Index([1, 3, 5], name="sample")

    decoded = _decode_typed(_encode_typed(index))

    pd.testing.assert_index_equal(decoded, index)


def test_typed_datetime_index_round_trip():
    index = pd.DatetimeIndex(["2026-01-01", "2026-01-03"], name="date")

    decoded = _decode_typed(_encode_typed(index))

    pd.testing.assert_index_equal(decoded, index)


def test_typed_multiindex_round_trip():
    index = pd.MultiIndex.from_tuples(
        [("A", 1), ("A", 2), ("B", 1)],
        names=["group", "period"],
    )

    decoded = _decode_typed(_encode_typed(index))

    pd.testing.assert_index_equal(decoded, index)


def test_typed_missing_values_preserve_distinctions():
    values = [pd.NA, pd.NaT, float("nan"), float("inf"), float("-inf")]

    decoded = [_decode_typed(_encode_typed(value)) for value in values]

    assert decoded[0] is pd.NA
    assert decoded[1] is pd.NaT
    assert math.isnan(decoded[2])
    assert decoded[3] == float("inf")
    assert decoded[4] == float("-inf")


def test_typed_datetime_native_types_round_trip():
    values = [
        datetime.datetime(2026, 1, 2, 3, 4, 5),
        datetime.date(2026, 1, 2),
        datetime.timedelta(days=2, seconds=3, microseconds=4),
        pd.Timestamp("2026-01-02T03:04:05"),
    ]

    for value in values:
        assert _decode_typed(_encode_typed(value)) == value


def test_typed_unsupported_object_has_informative_error():
    with pytest.raises(TypeError, match="Unsupported workspace value type"):
        _encode_typed(object())


@pytest.mark.parametrize(
    "encoded",
    [
        {},
        {"__sipy_type__": "unknown"},
        {"__sipy_type__": "bool", "value": "yes"},
        {"__sipy_type__": "int", "value": "not-an-int"},
        {"__sipy_type__": "float", "value": "not-a-hex"},
        {"__sipy_type__": "list", "items": "not-a-list"},
        {"__sipy_type__": "numpy_array", "dtype": "object", "shape": [1], "data": ""},
    ],
)
def test_typed_malformed_representations_raise_value_error(encoded):
    with pytest.raises(ValueError):
        _decode_typed(encoded)


def test_structured_numpy_dtype_is_rejected_during_encoding():
    structured = np.array([(1, 2.5)], dtype=[("left", "i4"), ("right", "f4")])

    with pytest.raises(TypeError, match="structured"):
        _encode_typed(structured)


def test_masked_numpy_array_is_rejected_during_encoding():
    masked = np.ma.array([1, 2, 3], mask=[False, True, False])

    with pytest.raises(TypeError, match="masked"):
        _encode_typed(masked)


def test_numpy_array_payload_length_and_shape_are_validated():
    base = _encode_typed(np.array([1, 2, 3], dtype=np.int16))

    wrong_length = dict(base)
    wrong_length["data"] = base64.b64encode(b"\x01\x02").decode("ascii")
    with pytest.raises(ValueError, match="payload"):
        _decode_typed(wrong_length)

    negative_shape = dict(base)
    negative_shape["shape"] = [-1]
    with pytest.raises(ValueError, match="negative"):
        _decode_typed(negative_shape)

    invalid_shape = dict(base)
    invalid_shape["shape"] = [1.5]
    with pytest.raises(ValueError, match="dimension"):
        _decode_typed(invalid_shape)


def test_numpy_scalar_payload_length_is_validated():
    base = _encode_typed(np.int32(42))
    wrong_length = dict(base)
    wrong_length["data"] = base64.b64encode(b"\x01\x02").decode("ascii")

    with pytest.raises(ValueError, match="payload"):
        _decode_typed(wrong_length)


def test_invalid_numpy_dtype_representation_is_rejected():
    encoded = {
        "__sipy_type__": "numpy_array",
        "dtype": "not-a-dtype",
        "shape": [1],
        "data": base64.b64encode(b"\x00").decode("ascii"),
    }

    with pytest.raises(ValueError, match="dtype"):
        _decode_typed(encoded)


def test_fixed_offset_timezone_datetime_round_trip():
    fixed = datetime.timezone(datetime.timedelta(hours=8), name="SGT")
    value = datetime.datetime(2026, 1, 2, 3, 4, 5, tzinfo=fixed)

    decoded = _decode_typed(_encode_typed(value))

    assert decoded == value
    assert decoded.utcoffset() == datetime.timedelta(hours=8)


def test_pytz_timezone_round_trip_when_available():
    try:
        import pytz
    except ImportError:
        pytest.skip("pytz is not installed")

    singapore = pytz.timezone("Asia/Singapore")
    python_value = singapore.localize(datetime.datetime(2026, 1, 2, 3, 4, 5))
    pandas_value = pd.Timestamp(python_value)

    python_decoded = _decode_typed(_encode_typed(python_value))
    pandas_decoded = _decode_typed(_encode_typed(pandas_value))

    assert python_decoded == python_value
    assert getattr(python_decoded.tzinfo, "zone", None) == "Asia/Singapore"
    assert pandas_decoded == pandas_value
    assert getattr(pandas_decoded.tz, "zone", None) == "Asia/Singapore"


def test_named_timezone_datetime_and_timestamp_round_trip():
    singapore = ZoneInfo("Asia/Singapore")
    python_value = datetime.datetime(2026, 1, 2, 3, 4, 5, tzinfo=singapore)
    pandas_value = pd.Timestamp("2026-01-02 03:04:05", tz=singapore)

    python_decoded = _decode_typed(_encode_typed(python_value))
    pandas_decoded = _decode_typed(_encode_typed(pandas_value))

    assert python_decoded == python_value
    assert str(python_decoded.tzinfo) == "Asia/Singapore"
    assert pandas_decoded == pandas_value
    assert str(pandas_decoded.tz) == "Asia/Singapore"


def test_naive_datetime_remains_naive():
    value = datetime.datetime(2026, 1, 2, 3, 4, 5)

    decoded = _decode_typed(_encode_typed(value))

    assert decoded == value
    assert decoded.tzinfo is None


@pytest.mark.parametrize("resolution", ["ns", "us", "ms", "s"])
def test_datetime_index_resolution_round_trip(resolution):
    index = pd.DatetimeIndex(
        np.array(["2026-01-01", "2026-01-03", "NaT"], dtype="datetime64[%s]" % resolution),
        name="day",
    )

    decoded = _decode_typed(_encode_typed(index))

    pd.testing.assert_index_equal(decoded, index, exact=True)
    assert str(decoded.dtype) == str(index.dtype)


def test_timezone_aware_datetime_index_round_trip():
    singapore = ZoneInfo("Asia/Singapore")
    index = pd.DatetimeIndex(["2026-01-01", "2026-01-03", None], name="observed_at").tz_localize(singapore)

    decoded = _decode_typed(_encode_typed(index))

    pd.testing.assert_index_equal(decoded, index, exact=False)
    assert str(decoded.dtype) == str(index.dtype)
    assert decoded.dtype.unit == index.dtype.unit
    assert decoded.tz == index.tz
    assert str(decoded.tz) == "Asia/Singapore"
    assert decoded.name == index.name


def test_invalid_timezone_representation_is_rejected():
    encoded = {
        "__sipy_type__": "datetime",
        "value": "2026-01-02T03:04:05",
        "timezone": {"kind": "zone", "key": "Invalid/Timezone"},
        "fold": 0,
    }

    with pytest.raises(ValueError, match="timezone"):
        _decode_typed(encoded)


def test_dictionary_supported_key_types_round_trip():
    value = {
        "string": 1,
        7: 2,
        2.5: 3,
        True: 4,
        ("group", 1): 5,
    }

    decoded = _decode_typed(_encode_typed(value))

    assert decoded == value


def test_dictionary_datetime_keys_are_rejected_during_encoding():
    unsupported = (
        {datetime.datetime(2026, 1, 1): "value"},
        {pd.Timestamp("2026-01-01"): "value"},
        {("group", datetime.datetime(2026, 1, 1)): "value"},
    )

    for value in unsupported:
        with pytest.raises(TypeError, match="dictionary key"):
            _encode_typed(value)


def test_dictionary_invalid_key_representation_is_rejected():
    encoded = {
        "__sipy_type__": "dict",
        "items": [{"key": {"__sipy_type__": "list", "items": []}, "value": {"__sipy_type__": "int", "value": "1"}}],
    }

    with pytest.raises(ValueError, match="dictionary key"):
        _decode_typed(encoded)


def test_dataframe_nullable_boolean_categorical_and_integer_columns():
    frame = pd.DataFrame(
        {
            "nullable_int": pd.Series([1, pd.NA], dtype="Int64"),
            "nullable_bool": pd.Series([True, pd.NA], dtype="boolean"),
            "category": pd.Series(pd.Categorical(["low", "high"], categories=["low", "high"], ordered=True)),
        },
        index=pd.Index([10, 20], name="row"),
    )
    frame.columns.name = "field"

    decoded = _decode_typed(_encode_typed(frame))

    pd.testing.assert_frame_equal(decoded, frame)


def test_multiindex_with_missing_values_round_trip():
    index = pd.MultiIndex.from_arrays(
        [["A", "A", None], [1, None, 3]],
        names=["group", "period"],
    )

    decoded = _decode_typed(_encode_typed(index))

    pd.testing.assert_index_equal(decoded, index)
