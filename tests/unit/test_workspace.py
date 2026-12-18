import base64
import configparser
import datetime
import json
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


def test_json_unsupported_object_data_type_raises(tmp_path):
    filepath = tmp_path / "unsupported.SEnvJ"

    with pytest.raises(TypeError, match="Unsupported workspace value type"):
        save_workspace_json(str(filepath), {"data": {"unsupported": object()}})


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

    pd.testing.assert_index_equal(decoded, index, exact=True)
    assert str(decoded.dtype) == str(index.dtype)
    assert decoded.dtype.unit == index.dtype.unit
    assert decoded.tz == index.tz
    assert str(decoded.tz) == "Asia/Singapore"
    assert decoded.name == index.name


@pytest.mark.parametrize(
    ("resolution", "sample"),
    [
        ("s", "2026-01-02T03:04:05"),
        ("ms", "2026-01-02T03:04:05.123000"),
        ("us", "2026-01-02T03:04:05.123456"),
        ("ns", "2026-01-02T03:04:05.123456789"),
    ],
)
def test_datetime_index_subday_precision_naive_round_trip(resolution, sample):
    index = pd.DatetimeIndex(
        np.array([sample, "NaT"], dtype="datetime64[%s]" % resolution),
        name="precise_naive",
    )

    decoded = _decode_typed(_encode_typed(index))

    pd.testing.assert_index_equal(decoded, index, exact=True)
    assert decoded.dtype == index.dtype
    assert str(decoded.dtype) == "datetime64[%s]" % resolution
    assert decoded.unit == resolution
    assert decoded.tz is None
    assert decoded.name == "precise_naive"


@pytest.mark.parametrize(
    ("resolution", "sample"),
    [
        ("s", "2026-01-02T03:04:05"),
        ("ms", "2026-01-02T03:04:05.123000"),
        ("us", "2026-01-02T03:04:05.123456"),
        ("ns", "2026-01-02T03:04:05.123456789"),
    ],
)
def test_datetime_index_subday_precision_tz_aware_round_trip(resolution, sample):
    singapore = ZoneInfo("Asia/Singapore")
    target_dtype = pd.DatetimeTZDtype(unit=resolution, tz=singapore)
    ts = pd.Timestamp(sample, tz=singapore).as_unit(resolution)
    index = pd.DatetimeIndex([ts, pd.NaT], dtype=target_dtype, name="precise_tz")

    decoded = _decode_typed(_encode_typed(index))

    pd.testing.assert_index_equal(decoded, index, exact=True)
    assert decoded.dtype == index.dtype
    assert decoded.dtype.unit == resolution
    assert decoded.tz == singapore
    assert decoded.name == "precise_tz"


@pytest.mark.parametrize("resolution", ["ns", "us", "ms", "s"])
def test_empty_and_all_nat_naive_datetime_index_round_trip(resolution):
    empty_index = pd.DatetimeIndex([], dtype="datetime64[%s]" % resolution, name="empty_naive")
    nat_index = pd.DatetimeIndex([pd.NaT, pd.NaT], dtype="datetime64[%s]" % resolution, name="nat_naive")

    decoded_empty = _decode_typed(_encode_typed(empty_index))
    decoded_nat = _decode_typed(_encode_typed(nat_index))

    pd.testing.assert_index_equal(decoded_empty, empty_index, exact=True)
    pd.testing.assert_index_equal(decoded_nat, nat_index, exact=True)
    assert decoded_empty.tz is None
    assert decoded_nat.tz is None


@pytest.mark.parametrize("resolution", ["ns", "us", "ms", "s"])
def test_empty_and_all_nat_tz_aware_datetime_index_round_trip(resolution):
    singapore = ZoneInfo("Asia/Singapore")
    target_dtype = pd.DatetimeTZDtype(unit=resolution, tz=singapore)
    empty_index = pd.DatetimeIndex([], dtype=target_dtype, name="empty_tz")
    nat_index = pd.DatetimeIndex([pd.NaT, pd.NaT], dtype=target_dtype, name="nat_tz")

    decoded_empty = _decode_typed(_encode_typed(empty_index))
    decoded_nat = _decode_typed(_encode_typed(nat_index))

    pd.testing.assert_index_equal(decoded_empty, empty_index, exact=True)
    pd.testing.assert_index_equal(decoded_nat, nat_index, exact=True)
    assert decoded_empty.tz == singapore
    assert decoded_nat.tz == singapore


def test_fixed_offset_datetime_index_round_trip():
    fixed = datetime.timezone(datetime.timedelta(hours=8), name="SGT")
    target_dtype = pd.DatetimeTZDtype(unit="ms", tz=fixed)
    ts = pd.Timestamp("2026-01-02 03:04:05.123", tz=fixed).as_unit("ms")
    index = pd.DatetimeIndex([ts, pd.NaT], dtype=target_dtype, name="fixed_idx")

    decoded = _decode_typed(_encode_typed(index))

    pd.testing.assert_index_equal(decoded, index, exact=True)
    assert decoded.tz == fixed


def test_pandas_timestamp_nanosecond_precision_round_trip():
    naive_ts = pd.Timestamp("2026-01-02 03:04:05.123456789")
    zi_ts = pd.Timestamp("2026-01-02 03:04:05.123456789", tz=ZoneInfo("Asia/Singapore"))
    fixed = datetime.timezone(datetime.timedelta(hours=8), name="SGT")
    fixed_ts = pd.Timestamp("2026-01-02 03:04:05.123456789", tz=fixed)

    for ts in (naive_ts, zi_ts, fixed_ts):
        decoded = _decode_typed(_encode_typed(ts))
        assert decoded == ts
        assert decoded.value == ts.value
        assert decoded.nanosecond == 789
        assert decoded.microsecond == 123456
        assert decoded.tzinfo == ts.tzinfo


def test_pytz_ambiguous_datetime_preserves_both_occurrences_when_available():
    try:
        import pytz
    except ImportError:
        pytest.skip("pytz is not installed")

    eastern = pytz.timezone("America/New_York")
    wall = datetime.datetime(2026, 11, 1, 1, 30, 0)
    first = eastern.localize(wall, is_dst=True)
    second = eastern.localize(wall, is_dst=False)

    decoded_first = _decode_typed(_encode_typed(first))
    decoded_second = _decode_typed(_encode_typed(second))

    assert decoded_first.replace(tzinfo=None) == wall
    assert decoded_second.replace(tzinfo=None) == wall
    assert getattr(decoded_first.tzinfo, "zone", None) == "America/New_York"
    assert getattr(decoded_second.tzinfo, "zone", None) == "America/New_York"
    assert decoded_first.utcoffset() == datetime.timedelta(hours=-4)
    assert decoded_second.utcoffset() == datetime.timedelta(hours=-5)
    assert decoded_first.timestamp() == first.timestamp()
    assert decoded_second.timestamp() == second.timestamp()
    assert decoded_first.timestamp() != decoded_second.timestamp()


def test_pytz_ambiguous_pandas_timestamp_nanoseconds_when_available():
    try:
        import pytz
    except ImportError:
        pytest.skip("pytz is not installed")

    eastern = pytz.timezone("America/New_York")
    wall = pd.Timestamp("2026-11-01 01:30:00.123456789")
    first = wall.tz_localize(eastern, ambiguous=True)
    second = wall.tz_localize(eastern, ambiguous=False)

    decoded_first = _decode_typed(_encode_typed(first))
    decoded_second = _decode_typed(_encode_typed(second))

    assert decoded_first.tz_localize(None) == wall
    assert decoded_second.tz_localize(None) == wall
    assert getattr(decoded_first.tz, "zone", None) == "America/New_York"
    assert getattr(decoded_second.tz, "zone", None) == "America/New_York"
    assert decoded_first.utcoffset() == datetime.timedelta(hours=-4)
    assert decoded_second.utcoffset() == datetime.timedelta(hours=-5)
    assert decoded_first.nanosecond == 789
    assert decoded_second.nanosecond == 789
    assert decoded_first.value == first.value
    assert decoded_second.value == second.value
    assert decoded_first.timestamp() == first.timestamp()
    assert decoded_second.timestamp() == second.timestamp()


def test_zoneinfo_ambiguous_datetime_and_timestamp_round_trip():
    eastern = ZoneInfo("America/New_York")
    dt_first = datetime.datetime(2026, 11, 1, 1, 30, 0, tzinfo=eastern, fold=0)
    dt_second = datetime.datetime(2026, 11, 1, 1, 30, 0, tzinfo=eastern, fold=1)
    ts_first = pd.Timestamp("2026-11-01 01:30:00.123456789").tz_localize(eastern, ambiguous=True)
    ts_second = pd.Timestamp("2026-11-01 01:30:00.123456789").tz_localize(eastern, ambiguous=False)

    for original in (dt_first, dt_second):
        decoded = _decode_typed(_encode_typed(original))
        assert decoded.utcoffset() == original.utcoffset()
        assert decoded.timestamp() == original.timestamp()
        assert decoded.fold == original.fold

    for original in (ts_first, ts_second):
        decoded = _decode_typed(_encode_typed(original))
        assert decoded.utcoffset() == original.utcoffset()
        assert decoded.value == original.value
        assert decoded.nanosecond == 789


def test_zoneinfo_nonexistent_pandas_timestamp_is_rejected():
    encoded = {
        "__sipy_type__": "pandas_timestamp",
        "value": "2026-03-08T02:30:00.123456789",
        "unit": "ns",
        "timezone": {"kind": "zoneinfo", "key": "America/New_York"},
        "fold": 0,
        "offset_seconds": None,
    }

    with pytest.raises(ValueError, match="Malformed Pandas Timestamp"):
        _decode_typed(encoded)


def test_datetime_series_naive_and_tz_aware_round_trip():
    singapore = ZoneInfo("Asia/Singapore")
    fixed = datetime.timezone(datetime.timedelta(hours=8), name="SGT")
    naive_series = pd.Series(
        [pd.Timestamp("2026-01-02 03:04:05.123").as_unit("ms"), pd.NaT],
        index=pd.Index(["a", "b"], name="row"),
        dtype="datetime64[ms]",
        name="naive_ms",
    )
    zi_series = pd.Series(
        [pd.Timestamp("2026-01-02 03:04:05.123456789", tz=singapore), pd.NaT],
        index=pd.Index([1, 2], name="idx"),
        dtype=pd.DatetimeTZDtype(unit="ns", tz=singapore),
        name="zi_ns",
    )
    fixed_series = pd.Series(
        [pd.Timestamp("2026-01-02 03:04:05.123456", tz=fixed).as_unit("us"), pd.NaT],
        dtype=pd.DatetimeTZDtype(unit="us", tz=fixed),
        name="fixed_us",
    )

    for series in (naive_series, zi_series, fixed_series):
        decoded = _decode_typed(_encode_typed(series))
        pd.testing.assert_series_equal(decoded, series)
        assert decoded.dtype == series.dtype


def test_datetime_dataframe_columns_naive_and_tz_aware_round_trip():
    singapore = ZoneInfo("Asia/Singapore")
    fixed = datetime.timezone(datetime.timedelta(hours=8), name="SGT")
    frame = pd.DataFrame(
        {
            "naive_ns": pd.Series(
                [pd.Timestamp("2026-01-02 03:04:05.123456789"), pd.NaT],
                dtype="datetime64[ns]",
            ),
            "naive_s": pd.Series(
                [pd.Timestamp("2026-01-02 03:04:05").as_unit("s"), pd.NaT],
                dtype="datetime64[s]",
            ),
            "zi_ns": pd.Series(
                [pd.Timestamp("2026-01-02 03:04:05.123456789", tz=singapore), pd.NaT],
                dtype=pd.DatetimeTZDtype(unit="ns", tz=singapore),
            ),
            "fixed_us": pd.Series(
                [pd.Timestamp("2026-01-02 03:04:05.123456", tz=fixed).as_unit("us"), pd.NaT],
                dtype=pd.DatetimeTZDtype(unit="us", tz=fixed),
            ),
        },
        index=pd.Index(["r1", "r2"], name="row"),
    )
    frame.columns.name = "field"

    decoded = _decode_typed(_encode_typed(frame))

    pd.testing.assert_frame_equal(decoded, frame)
    assert list(decoded.columns) == ["naive_ns", "naive_s", "zi_ns", "fixed_us"]
    assert isinstance(decoded["zi_ns"].dtype.tz, ZoneInfo)
    assert decoded["fixed_us"].dtype.tz == fixed


def test_pytz_datetime_series_and_dataframe_round_trip_when_available():
    try:
        import pytz
    except ImportError:
        pytest.skip("pytz is not installed")

    eastern = pytz.timezone("America/New_York")
    t1 = pd.Timestamp("2026-11-01 01:30:00.123456789").tz_localize(eastern, ambiguous=True)
    t2 = pd.Timestamp("2026-11-01 01:30:00.123456789").tz_localize(eastern, ambiguous=False)
    series = pd.Series([t1, t2, pd.NaT], dtype=pd.DatetimeTZDtype(unit="ns", tz=eastern), name="events")
    frame = pd.DataFrame({"events": series}, index=pd.Index([10, 20, 30], name="id"))

    decoded_series = _decode_typed(_encode_typed(series))
    decoded_frame = _decode_typed(_encode_typed(frame))

    pd.testing.assert_series_equal(decoded_series, series)
    pd.testing.assert_frame_equal(decoded_frame, frame)
    assert getattr(decoded_series.dtype.tz, "zone", None) == "America/New_York"


@pytest.mark.parametrize(
    "encoded",
    [
        {
            "__sipy_type__": "pandas_datetimeindex",
            "dtype": "datetime64[ns]",
            "resolution": "ns",
            "timezone": {"kind": "zoneinfo", "key": "Asia/Singapore"},
            "name": {"__sipy_type__": "none"},
            "values": [],
        },
        {
            "__sipy_type__": "pandas_datetimeindex",
            "dtype": "datetime64[ns, Asia/Singapore]",
            "resolution": "ns",
            "timezone": {"kind": "none"},
            "name": {"__sipy_type__": "none"},
            "values": [],
        },
        {
            "__sipy_type__": "pandas_datetimeindex",
            "dtype": "datetime64[ns, America/New_York]",
            "resolution": "ns",
            "timezone": {"kind": "zoneinfo", "key": "Asia/Singapore"},
            "name": {"__sipy_type__": "none"},
            "values": [],
        },
        {
            "__sipy_type__": "pandas_datetimeindex",
            "dtype": "datetime64[us, Asia/Singapore]",
            "resolution": "ns",
            "timezone": {"kind": "zoneinfo", "key": "Asia/Singapore"},
            "name": {"__sipy_type__": "none"},
            "values": [],
        },
        {
            "__sipy_type__": "pandas_datetimeindex",
            "dtype": "datetime64[ns]",
            "resolution": "ns",
            "timezone": {"kind": "none"},
            "name": {"__sipy_type__": "none"},
            "values": [{"__sipy_type__": "int", "value": "1"}],
        },
    ],
)
def test_malformed_datetime_index_combinations_are_rejected(encoded):
    with pytest.raises(ValueError):
        _decode_typed(encoded)


@pytest.mark.parametrize(
    "encoded",
    [
        {
            "__sipy_type__": "datetime",
            "value": "2026-01-02T03:04:05",
            "timezone": {"kind": "zone", "key": "Invalid/Timezone"},
            "fold": 0,
        },
        {
            "__sipy_type__": "datetime",
            "value": "2026-01-02T03:04:05",
            "timezone": {"kind": "zoneinfo", "key": "Invalid/Timezone"},
            "fold": 0,
        },
        {
            "__sipy_type__": "datetime",
            "value": "2026-01-02T03:04:05",
            "timezone": {"kind": "fixed", "offset_seconds": "28800", "name": "SGT"},
            "fold": 0,
        },
        {
            "__sipy_type__": "datetime",
            "value": "2026-01-02T03:04:05",
            "timezone": {"kind": "unknown_kind", "key": "UTC"},
            "fold": 0,
        },
        {
            "__sipy_type__": "datetime",
            "value": "2026-01-02T03:04:05",
            "timezone": {"kind": "zoneinfo", "key": "Asia/Singapore"},
            "fold": 0,
            "offset_seconds": 0,
        },
        {
            "__sipy_type__": "pandas_timestamp",
            "value": "2026-03-08T02:30:00",
            "timezone": {"kind": "zoneinfo", "key": "America/New_York"},
            "fold": 0,
        },
    ],
)
def test_invalid_timezone_representation_is_rejected(encoded):
    with pytest.raises(ValueError):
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


def test_json_v2_schema_header_and_complete_workspace_round_trip(tmp_path):
    filepath = tmp_path / "v2_complete.SEnvJ"
    payload = {
        "count": 12,
        "environment": {"timing": True, "verbosity": 2, "separator": ",", "prompt": ">>>"},
        "history": {"1": "let x be float 3.14", "2": "let meta be dict a:1"},
        "data": {
            "empty": None,
            "flag": False,
            "count_val": 42,
            "pi": 3.14,
            "label": "SiPy",
            "nested": [1, ("inner", {7: "seven", ("k", 2): [True, None]})],
            "mapping": {"alpha": [1, 2], 5: ("tuple", 2.5)},
        },
        "result": {"1": 3.14, "2": ["ok", {"count": 1}]},
        "timestamp": {"1": "100.5;2026-12-18 18:00:00"},
    }

    save_workspace_json(str(filepath), payload)
    raw = json.loads(filepath.read_text(encoding="utf-8"))

    assert raw["format"] == "SiPy-Workspace-2.0"
    assert raw["version"] == "2.0"
    assert raw["metadata"] == {"count": 12}
    assert set(raw) == {
        "format",
        "version",
        "metadata",
        "environment",
        "history",
        "data",
        "result",
        "timestamp",
    }

    loaded = load_workspace_json(str(filepath))
    assert loaded == payload
    assert isinstance(loaded["data"]["nested"][1], tuple)
    assert isinstance(loaded["data"]["mapping"][5], tuple)


def test_json_v2_numpy_scalars_and_arrays_round_trip(tmp_path):
    filepath = tmp_path / "v2_numpy.SEnvJ"
    payload = {
        "count": 4,
        "environment": {},
        "history": {},
        "data": {
            "i16": np.int16(-17),
            "i64": np.int64(9001),
            "f32": np.float32(1.25),
            "f64": np.float64(-3.5),
            "b": np.bool_(True),
            "vec": np.array([10, 20, 30], dtype=np.int32),
            "mat": np.array([[True, False], [False, True]], dtype=np.bool_),
            "cube": np.zeros((2, 2, 2), dtype=np.float32),
            "empty": np.empty((0, 3), dtype=np.float64),
        },
        "result": {},
        "timestamp": {},
    }

    save_workspace_json(str(filepath), payload)
    loaded = load_workspace_json(str(filepath))

    for key in ("i16", "i64", "f32", "f64", "b"):
        assert type(loaded["data"][key]) is type(payload["data"][key])
        assert loaded["data"][key].dtype == payload["data"][key].dtype
        assert loaded["data"][key] == payload["data"][key]

    for key in ("vec", "mat", "cube", "empty"):
        np.testing.assert_array_equal(loaded["data"][key], payload["data"][key])
        assert loaded["data"][key].dtype == payload["data"][key].dtype
        assert loaded["data"][key].shape == payload["data"][key].shape


def test_json_v2_pandas_objects_datetimes_and_timezones_round_trip(tmp_path):
    filepath = tmp_path / "v2_pandas.SEnvJ"
    singapore = ZoneInfo("Asia/Singapore")
    fixed = datetime.timezone(datetime.timedelta(hours=8), name="SGT")
    named_index = pd.Index([10, 20, 30], name="sample_id")
    multi_index = pd.MultiIndex.from_arrays([["A", "A", None], [1, None, 3]], names=["grp", "step"])
    series = pd.Series(
        [pd.Timestamp("2026-01-02 03:04:05.123456789", tz=singapore), pd.NaT],
        index=pd.Index(["first", "second"], name="obs"),
        dtype=pd.DatetimeTZDtype(unit="ns", tz=singapore),
        name="observed_at",
    )
    frame = pd.DataFrame(
        {
            "nullable_int": pd.Series([1, pd.NA], dtype="Int64"),
            "nullable_bool": pd.Series([True, pd.NA], dtype="boolean"),
            "category": pd.Series(pd.Categorical(["low", "high"], categories=["low", "high"], ordered=True)),
            "naive_ms": pd.Series([pd.Timestamp("2026-01-02 03:04:05.123").as_unit("ms"), pd.NaT], dtype="datetime64[ms]"),
            "tz_fixed": pd.Series(
                [pd.Timestamp("2026-01-02 03:04:05.123456", tz=fixed).as_unit("us"), pd.NaT],
                dtype=pd.DatetimeTZDtype(unit="us", tz=fixed),
            ),
        },
        index=pd.Index(["r1", "r2"], name="row"),
    )
    frame.columns.name = "field"
    dt_index = pd.DatetimeIndex(
        [pd.Timestamp("2026-01-02 03:04:05.123456789", tz=singapore), pd.NaT],
        dtype=pd.DatetimeTZDtype(unit="ns", tz=singapore),
        name="events",
    )

    payload = {
        "count": 6,
        "environment": {"timing": False},
        "history": {"1": "load"},
        "data": {
            "named_index": named_index,
            "multi_index": multi_index,
            "dt_index": dt_index,
            "series": series,
            "frame": frame,
        },
        "result": {"1": series},
        "timestamp": {"1": "1;2026-12-18"},
    }

    save_workspace_json(str(filepath), payload)
    loaded = load_workspace_json(str(filepath))

    pd.testing.assert_index_equal(loaded["data"]["named_index"], named_index, exact=True)
    pd.testing.assert_index_equal(loaded["data"]["multi_index"], multi_index, exact=True)
    pd.testing.assert_index_equal(loaded["data"]["dt_index"], dt_index, exact=True)
    pd.testing.assert_series_equal(loaded["data"]["series"], series)
    pd.testing.assert_series_equal(loaded["result"]["1"], series)
    pd.testing.assert_frame_equal(loaded["data"]["frame"], frame)
    assert list(loaded["data"]["frame"].columns) == ["nullable_int", "nullable_bool", "category", "naive_ms", "tz_fixed"]


def test_json_v2_special_values_use_strict_json(tmp_path):
    filepath = tmp_path / "v2_special.SEnvJ"
    payload = {
        "count": 1,
        "environment": {},
        "history": {},
        "data": {
            "none_val": None,
            "nan_val": float("nan"),
            "pos_inf": float("inf"),
            "neg_inf": float("-inf"),
            "pd_na": pd.NA,
            "pd_nat": pd.NaT,
        },
        "result": {"1": [float("nan"), None, pd.NA]},
        "timestamp": {},
    }

    save_workspace_json(str(filepath), payload)

    def reject_constant(token):
        raise ValueError(f"Non-standard JSON constant found: {token}")

    json.loads(filepath.read_text(encoding="utf-8"), parse_constant=reject_constant)

    loaded = load_workspace_json(str(filepath))
    assert loaded["data"]["none_val"] is None
    assert math.isnan(loaded["data"]["nan_val"])
    assert loaded["data"]["pos_inf"] == float("inf")
    assert loaded["data"]["neg_inf"] == float("-inf")
    assert loaded["data"]["pd_na"] is pd.NA
    assert loaded["data"]["pd_nat"] is pd.NaT
    assert math.isnan(loaded["result"]["1"][0])
    assert loaded["result"]["1"][1] is None
    assert loaded["result"]["1"][2] is pd.NA


def test_json_legacy_v1_load_and_resave_as_v2(tmp_path):
    legacy_path = tmp_path / "legacy_v1.SEnvJ"
    upgraded_path = tmp_path / "upgraded_v2.SEnvJ"
    frame = pd.DataFrame({"x": [1.5, 2.5], "y": ["a", "b"]}, index=[0, 1])
    series = pd.Series([10, 20], index=["p", "q"])
    legacy_doc = {
        "version": "SiPy-Workspace-1.0",
        "count": 5,
        "environment": {"timing": "True", "separator": ",", "plugin_suppress": "False"},
        "history": {"1": "let x be list 1,2"},
        "data": {
            "frame": {"__type__": "DataFrame", "value": frame.to_json(orient="split")},
            "series": {"__type__": "Series", "value": series.to_json(orient="split")},
        },
        "result": {"1": "done"},
        "timestamp": {"1": "123;2026-01-01"},
    }
    legacy_text = json.dumps(legacy_doc, indent=2)
    legacy_path.write_text(legacy_text, encoding="utf-8")

    loaded = load_workspace_json(str(legacy_path))

    assert legacy_path.read_text(encoding="utf-8") == legacy_text
    assert loaded["count"] == 5
    assert loaded["environment"] == {"timing": True, "separator": ",", "plugin_suppress": False}
    assert loaded["history"] == {"1": "let x be list 1,2"}
    assert loaded["result"] == {"1": "done"}
    assert loaded["timestamp"] == {"1": "123;2026-01-01"}
    pd.testing.assert_frame_equal(loaded["data"]["frame"], frame)
    pd.testing.assert_series_equal(loaded["data"]["series"], series, check_names=False)

    save_workspace_json(str(upgraded_path), loaded)
    upgraded_raw = json.loads(upgraded_path.read_text(encoding="utf-8"))
    assert upgraded_raw["format"] == "SiPy-Workspace-2.0"
    assert upgraded_raw["version"] == "2.0"

    reloaded = load_workspace_json(str(upgraded_path))
    assert reloaded["count"] == 5
    assert reloaded["environment"] == loaded["environment"]
    pd.testing.assert_frame_equal(reloaded["data"]["frame"], loaded["data"]["frame"])
    pd.testing.assert_series_equal(reloaded["data"]["series"], loaded["data"]["series"])


def test_json_legacy_v1_unknown_data_type_raises(tmp_path):
    legacy_path = tmp_path / "legacy_unknown_type.SEnvJ"
    legacy_doc = {
        "version": "SiPy-Workspace-1.0",
        "count": 1,
        "environment": {},
        "history": {},
        "data": {
            "bad": {"__type__": "CustomMatrix", "value": "[]"},
        },
        "result": {},
        "timestamp": {},
    }
    legacy_path.write_text(json.dumps(legacy_doc), encoding="utf-8")

    with pytest.raises(ValueError, match="Unsupported type CustomMatrix for bad"):
        load_workspace_json(str(legacy_path))


@pytest.mark.parametrize(
    ("document", "match"),
    [
        ([], "top-level"),
        ({}, "missing format and version"),
        ({"format": "Other-App-1.0", "version": "1.0"}, "Invalid workspace format"),
        ({"format": 123, "version": "2.0"}, "Invalid workspace format"),
        ({"format": "SiPy-Workspace-3.0", "version": "3.0"}, "Unsupported workspace format version"),
        ({"format": "SiPy-Workspace-2.0", "version": "3.0"}, "Unsupported workspace format version"),
        ({"format": "SiPy-Workspace-2.0"}, "missing required fields: version"),
        ({"version": "SiPy-Workspace-3.0", "count": 0}, "Unsupported workspace version"),
        ({"format": "SiPy-Workspace-2.0", "version": "2.0", "metadata": {"count": 0}}, "missing required fields"),
        (
            {
                "format": "SiPy-Workspace-2.0",
                "version": "2.0",
                "metadata": {},
                "environment": {},
                "history": {},
                "data": {},
                "result": {},
                "timestamp": {},
            },
            "missing metadata count",
        ),
        (
            {
                "format": "SiPy-Workspace-2.0",
                "version": "2.0",
                "metadata": {"count": 0},
                "environment": {},
                "history": {},
                "data": {"bad": {"__sipy_type__": "unknown_tag"}},
                "result": {},
                "timestamp": {},
            },
            "Unsupported typed representation",
        ),
        (
            {
                "format": "SiPy-Workspace-2.0",
                "version": "2.0",
                "metadata": {"count": 0},
                "environment": {},
                "history": {},
                "data": {
                    "bad_arr": {
                        "__sipy_type__": "numpy_array",
                        "dtype": "<i4",
                        "shape": [-1],
                        "data": "",
                    }
                },
                "result": {},
                "timestamp": {},
            },
            "negative",
        ),
    ],
)
def test_json_load_rejects_malformed_and_unsupported_documents(tmp_path, document, match):
    filepath = tmp_path / "invalid.SEnvJ"
    filepath.write_text(json.dumps(document), encoding="utf-8")

    with pytest.raises(ValueError, match=match):
        load_workspace_json(str(filepath))


def test_json_load_rejects_invalid_json_syntax(tmp_path):
    filepath = tmp_path / "corrupt.SEnvJ"
    filepath.write_text("{not valid json", encoding="utf-8")

    with pytest.raises(json.JSONDecodeError):
        load_workspace_json(str(filepath))


def test_json_failed_save_preserves_existing_file_and_cleans_temp_files(tmp_path, workspace_payload, monkeypatch):
    filepath = tmp_path / "workspace.SEnvJ"
    save_workspace_json(str(filepath), workspace_payload)
    original_bytes = filepath.read_bytes()

    with pytest.raises(TypeError, match="Unsupported workspace value type"):
        save_workspace_json(str(filepath), {"count": 99, "data": {"bad": object()}})

    assert filepath.read_bytes() == original_bytes
    assert list(tmp_path.iterdir()) == [filepath]

    def fail_replace(src, dst):
        raise PermissionError("Simulated permission error")

    monkeypatch.setattr("libsipy.workspace.os.replace", fail_replace)
    with pytest.raises(PermissionError, match="Simulated permission error"):
        save_workspace_json(str(filepath), {"count": 99, "data": {"x": 1}})

    assert filepath.read_bytes() == original_bytes
    assert list(tmp_path.iterdir()) == [filepath]


def test_json_save_rejects_missing_directory_and_directory_target(tmp_path, workspace_payload):
    missing_dir_target = tmp_path / "nonexistent_dir" / "workspace.SEnvJ"
    with pytest.raises(FileNotFoundError):
        save_workspace_json(str(missing_dir_target), workspace_payload)

    with pytest.raises(IsADirectoryError):
        save_workspace_json(str(tmp_path), workspace_payload)


def test_json_save_does_not_mutate_nested_workspace_objects(tmp_path):
    filepath = tmp_path / "immutability.SEnvJ"
    nested_list = [1, 2]
    nested_dict = {"inner": nested_list}
    array = np.array([1, 2, 3], dtype=np.int64)
    payload = {
        "count": 2,
        "environment": {"timing": False},
        "history": {"1": "cmd"},
        "data": {"arr": array, "nested": nested_dict},
        "result": {"1": "ok"},
        "timestamp": {"1": "1;2026"},
    }

    save_workspace_json(str(filepath), payload)

    assert payload["count"] == 2
    assert payload["environment"] == {"timing": False}
    assert payload["data"]["nested"] == {"inner": [1, 2]}
    np.testing.assert_array_equal(payload["data"]["arr"], np.array([1, 2, 3], dtype=np.int64))


def _build_representative_v2_workspace():
    singapore = ZoneInfo("Asia/Singapore")
    fixed = datetime.timezone(datetime.timedelta(hours=8), name="SGT")
    named_index = pd.Index([10, 20, 30], name="sample_id")
    multi_index = pd.MultiIndex.from_arrays([["A", "A", None], [1, None, 3]], names=["grp", "step"])
    dt_index_ns = pd.DatetimeIndex(
        [pd.Timestamp("2026-01-02 03:04:05.123456789", tz=singapore), pd.NaT],
        dtype=pd.DatetimeTZDtype(unit="ns", tz=singapore),
        name="events_ns",
    )
    dt_index_ms = pd.DatetimeIndex(
        np.array(["2026-01-02T03:04:05.123000", "NaT"], dtype="datetime64[ms]"),
        name="events_ms",
    )
    series = pd.Series(
        [pd.Timestamp("2026-01-02 03:04:05.123456789", tz=singapore), pd.NaT],
        index=pd.Index(["first", "second"], name="obs"),
        dtype=pd.DatetimeTZDtype(unit="ns", tz=singapore),
        name="observed_at",
    )
    nullable_series = pd.Series([10, pd.NA, 30], index=pd.Index(["a", "b", "c"], name="k"), dtype="Int64", name="ints")
    frame = pd.DataFrame(
        {
            "nullable_int": pd.Series([1, pd.NA], dtype="Int64"),
            "nullable_bool": pd.Series([True, pd.NA], dtype="boolean"),
            "category": pd.Series(pd.Categorical(["low", "high"], categories=["low", "high"], ordered=True)),
            "naive_s": pd.Series([pd.Timestamp("2026-01-02 03:04:05").as_unit("s"), pd.NaT], dtype="datetime64[s]"),
            "naive_ms": pd.Series([pd.Timestamp("2026-01-02 03:04:05.123").as_unit("ms"), pd.NaT], dtype="datetime64[ms]"),
            "tz_zi_ns": pd.Series(
                [pd.Timestamp("2026-01-02 03:04:05.123456789", tz=singapore), pd.NaT],
                dtype=pd.DatetimeTZDtype(unit="ns", tz=singapore),
            ),
            "tz_fixed_us": pd.Series(
                [pd.Timestamp("2026-01-02 03:04:05.123456", tz=fixed).as_unit("us"), pd.NaT],
                dtype=pd.DatetimeTZDtype(unit="us", tz=fixed),
            ),
        },
        index=pd.Index(["r1", "r2"], name="row"),
    )
    frame.columns.name = "field"

    return {
        "count": 14,
        "environment": {"timing": True, "verbosity": 2, "separator": ",", "MixedKey": "100% ok\nline2"},
        "history": {"1": "let x be float 3.14", "2": "summary data=frame"},
        "data": {
            "none_val": None,
            "bool_val": False,
            "int_val": -42,
            "float_val": 3.14,
            "str_val": "hello\n50%",
            "list_val": [1, "two", [3, None]],
            "tuple_val": ("alpha", 2, True),
            "nested_dict": {
                "a": [1, ("inner", {7: "seven"})],
                10: "int_key",
                2.5: "float_key",
                ("pair", 1): "tuple_key",
            },
            "nan_val": float("nan"),
            "pos_inf": float("inf"),
            "neg_inf": float("-inf"),
            "pd_na": pd.NA,
            "pd_nat": pd.NaT,
            "np_i16": np.int16(-17),
            "np_i64": np.int64(9001),
            "np_f32": np.float32(1.25),
            "np_f64": np.float64(-3.5),
            "np_bool": np.bool_(True),
            "np_vec": np.array([10, 20, 30], dtype=np.int32),
            "np_mat": np.array([[True, False], [False, True]], dtype=np.bool_),
            "np_cube": np.zeros((2, 2, 2), dtype=np.float32),
            "np_empty": np.empty((0, 3), dtype=np.float64),
            "named_index": named_index,
            "multi_index": multi_index,
            "dt_index_ns": dt_index_ns,
            "dt_index_ms": dt_index_ms,
            "series": series,
            "nullable_series": nullable_series,
            "frame": frame,
        },
        "result": {"1": [float("nan"), None, pd.NA, pd.NaT, ("r", 1)], "2": series},
        "timestamp": {"1": "100.5;2026-12-18 20:00:00"},
    }


def _assert_representative_v2_workspace_equal(actual, expected):
    assert actual["count"] == expected["count"]
    assert actual["environment"] == expected["environment"]
    assert actual["history"] == expected["history"]
    assert actual["timestamp"] == expected["timestamp"]

    assert math.isnan(actual["result"]["1"][0])
    assert actual["result"]["1"][1] is None
    assert actual["result"]["1"][2] is pd.NA
    assert actual["result"]["1"][3] is pd.NaT
    assert actual["result"]["1"][4] == ("r", 1)
    pd.testing.assert_series_equal(actual["result"]["2"], expected["result"]["2"])

    actual_data = actual["data"]
    expected_data = expected["data"]
    assert set(actual_data) == set(expected_data)

    for key in ("none_val", "bool_val", "int_val", "float_val", "str_val", "list_val", "tuple_val", "nested_dict"):
        assert actual_data[key] == expected_data[key]
        assert type(actual_data[key]) is type(expected_data[key])
    assert isinstance(actual_data["nested_dict"]["a"][1], tuple)
    assert set(type(k) for k in actual_data["nested_dict"]) >= {str, int, float, tuple}

    assert math.isnan(actual_data["nan_val"])
    assert actual_data["pos_inf"] == float("inf")
    assert actual_data["neg_inf"] == float("-inf")
    assert actual_data["pd_na"] is pd.NA
    assert actual_data["pd_nat"] is pd.NaT

    for key in ("np_i16", "np_i64", "np_f32", "np_f64", "np_bool"):
        assert type(actual_data[key]) is type(expected_data[key])
        assert actual_data[key].dtype == expected_data[key].dtype
        assert actual_data[key] == expected_data[key]

    for key in ("np_vec", "np_mat", "np_cube", "np_empty"):
        np.testing.assert_array_equal(actual_data[key], expected_data[key])
        assert actual_data[key].dtype == expected_data[key].dtype
        assert actual_data[key].shape == expected_data[key].shape

    for key in ("named_index", "multi_index", "dt_index_ns", "dt_index_ms"):
        pd.testing.assert_index_equal(actual_data[key], expected_data[key], exact=True)

    for key in ("series", "nullable_series"):
        pd.testing.assert_series_equal(actual_data[key], expected_data[key])

    pd.testing.assert_frame_equal(actual_data["frame"], expected_data["frame"])
    assert list(actual_data["frame"].columns) == list(expected_data["frame"].columns)


def test_conversion_json_v2_to_json_v2_preserves_workspace(tmp_path):
    first_path = tmp_path / "first.SEnvJ"
    second_path = tmp_path / "second.SEnvJ"
    original = _build_representative_v2_workspace()

    save_workspace_json(str(first_path), original)
    loaded_once = load_workspace_json(str(first_path))
    save_workspace_json(str(second_path), loaded_once)
    loaded_twice = load_workspace_json(str(second_path))

    _assert_representative_v2_workspace_equal(loaded_twice, original)


def test_conversion_ini_v2_to_ini_v2_preserves_workspace(tmp_path):
    first_path = tmp_path / "first.SEnvI"
    second_path = tmp_path / "second.SEnvI"
    original = _build_representative_v2_workspace()

    save_workspace_ini(str(first_path), original)
    loaded_once = load_workspace_ini(str(first_path))
    save_workspace_ini(str(second_path), loaded_once)
    loaded_twice = load_workspace_ini(str(second_path))

    _assert_representative_v2_workspace_equal(loaded_twice, original)


def test_conversion_json_v2_to_ini_v2_and_repeated_cycles(tmp_path):
    json1 = tmp_path / "step1.SEnvJ"
    ini1 = tmp_path / "step2.SEnvI"
    json2 = tmp_path / "step3.SEnvJ"
    ini2 = tmp_path / "step4.SEnvI"
    original = _build_representative_v2_workspace()

    save_workspace_json(str(json1), original)
    from_json1 = load_workspace_json(str(json1))
    save_workspace_ini(str(ini1), from_json1)
    from_ini1 = load_workspace_ini(str(ini1))
    _assert_representative_v2_workspace_equal(from_ini1, original)

    save_workspace_json(str(json2), from_ini1)
    from_json2 = load_workspace_json(str(json2))
    save_workspace_ini(str(ini2), from_json2)
    from_ini2 = load_workspace_ini(str(ini2))
    _assert_representative_v2_workspace_equal(from_ini2, original)


def test_conversion_ini_v2_to_json_v2_and_repeated_cycles(tmp_path):
    ini1 = tmp_path / "step1.SEnvI"
    json1 = tmp_path / "step2.SEnvJ"
    ini2 = tmp_path / "step3.SEnvI"
    json2 = tmp_path / "step4.SEnvJ"
    original = _build_representative_v2_workspace()

    save_workspace_ini(str(ini1), original)
    from_ini1 = load_workspace_ini(str(ini1))
    save_workspace_json(str(json1), from_ini1)
    from_json1 = load_workspace_json(str(json1))
    _assert_representative_v2_workspace_equal(from_json1, original)

    save_workspace_ini(str(ini2), from_json1)
    from_ini2 = load_workspace_ini(str(ini2))
    save_workspace_json(str(json2), from_ini2)
    from_json2 = load_workspace_json(str(json2))
    _assert_representative_v2_workspace_equal(from_json2, original)


def test_cross_format_pytz_ambiguous_datetimes_when_available(tmp_path):
    try:
        import pytz
    except ImportError:
        pytest.skip("pytz is not installed")

    eastern = pytz.timezone("America/New_York")
    t1 = pd.Timestamp("2026-11-01 01:30:00.123456789").tz_localize(eastern, ambiguous=True)
    t2 = pd.Timestamp("2026-11-01 01:30:00.123456789").tz_localize(eastern, ambiguous=False)
    dt1 = eastern.localize(datetime.datetime(2026, 11, 1, 1, 30, 0), is_dst=True)
    dt2 = eastern.localize(datetime.datetime(2026, 11, 1, 1, 30, 0), is_dst=False)
    series = pd.Series([t1, t2, pd.NaT], dtype=pd.DatetimeTZDtype(unit="ns", tz=eastern), name="events")
    frame = pd.DataFrame({"events": series}, index=pd.DatetimeIndex([t1, t2, pd.NaT], name="ts"))

    original = {
        "count": 3,
        "environment": {},
        "history": {},
        "data": {"dt1": dt1, "dt2": dt2, "t1": t1, "t2": t2, "series": series, "frame": frame},
        "result": {},
        "timestamp": {},
    }

    json_path = tmp_path / "pytz.SEnvJ"
    ini_path = tmp_path / "pytz.SEnvI"
    save_workspace_json(str(json_path), original)
    save_workspace_ini(str(ini_path), load_workspace_json(str(json_path)))
    loaded = load_workspace_ini(str(ini_path))

    assert loaded["data"]["dt1"].timestamp() == dt1.timestamp()
    assert loaded["data"]["dt2"].timestamp() == dt2.timestamp()
    assert loaded["data"]["dt1"].utcoffset() != loaded["data"]["dt2"].utcoffset()
    assert loaded["data"]["t1"].value == t1.value
    assert loaded["data"]["t2"].value == t2.value
    assert loaded["data"]["t1"].nanosecond == 789
    pd.testing.assert_series_equal(loaded["data"]["series"], series)
    pd.testing.assert_frame_equal(loaded["data"]["frame"], frame)


def test_legacy_json_v1_migration_to_json_v2_and_ini_v2(tmp_path):
    legacy_path = tmp_path / "legacy_v1.SEnvJ"
    json_v2_path = tmp_path / "migrated.SEnvJ"
    ini_v2_path = tmp_path / "migrated.SEnvI"

    frame = pd.DataFrame({"x": [1.5, 2.5], "label": ["A", "B"]}, index=[10, 20])
    series = pd.Series([7.25, 8.5], index=["p", "q"])
    legacy_doc = {
        "version": "SiPy-Workspace-1.0",
        "count": 8,
        "environment": {"timing": "True", "plugin_suppress": "False", "separator": ",", "prompt": ">>>"},
        "history": {"1": "let frame be dataframe ...", "2": "mean x"},
        "data": {
            "frame": {"__type__": "DataFrame", "value": frame.to_json(orient="split")},
            "series": {"__type__": "Series", "value": series.to_json(orient="split")},
        },
        "result": {"1": "frame created", "2": "2.0"},
        "timestamp": {"1": "100;2026-01-01 00:00:00", "2": "101;2026-01-01 00:00:01"},
    }
    legacy_path.write_text(json.dumps(legacy_doc, indent=2), encoding="utf-8")
    original_bytes = legacy_path.read_bytes()

    loaded_v1 = load_workspace_json(str(legacy_path))
    assert legacy_path.read_bytes() == original_bytes

    save_workspace_json(str(json_v2_path), loaded_v1)
    save_workspace_ini(str(ini_v2_path), loaded_v1)
    assert legacy_path.read_bytes() == original_bytes

    json_v2_raw = json.loads(json_v2_path.read_text(encoding="utf-8"))
    assert json_v2_raw["format"] == "SiPy-Workspace-2.0"
    assert json_v2_raw["version"] == "2.0"

    ini_parser = configparser.ConfigParser(interpolation=None, strict=True)
    ini_parser.optionxform = str
    ini_parser.read(str(ini_v2_path), encoding="utf-8")
    assert ini_parser["meta"]["format"] == "SiPy-Workspace-2.0"
    assert ini_parser["meta"]["version"] == "2.0"

    for loaded in (load_workspace_json(str(json_v2_path)), load_workspace_ini(str(ini_v2_path))):
        assert loaded["count"] == 8
        assert loaded["environment"] == {"timing": True, "plugin_suppress": False, "separator": ",", "prompt": ">>>"}
        assert loaded["history"] == legacy_doc["history"]
        assert loaded["result"] == legacy_doc["result"]
        assert loaded["timestamp"] == legacy_doc["timestamp"]
        pd.testing.assert_frame_equal(loaded["data"]["frame"], frame)
        pd.testing.assert_series_equal(loaded["data"]["series"], series, check_names=False)


def test_legacy_ini_v1_migration_to_ini_v2_and_json_v2(tmp_path):
    legacy_path = tmp_path / "legacy_v1.SEnvI"
    ini_v2_path = tmp_path / "migrated.SEnvI"
    json_v2_path = tmp_path / "migrated.SEnvJ"

    frame = pd.DataFrame({"x": [1.5, 2.5], "label": ["A", "B"]}, index=[10, 20])
    series = pd.Series([7.25, 8.5], index=["p", "q"])

    legacy_config = configparser.ConfigParser()
    legacy_config["meta"] = {"version": "SiPy-Workspace-1.0", "count": "9"}
    legacy_config["environment"] = {"timing": "True", "plugin_suppress": "False", "separator": ","}
    legacy_config["history"] = {"1": "let raw_list be list 1,2,3"}
    legacy_config["result"] = {"1": "ok"}
    legacy_config["timestamp"] = {"1": "200;2026-01-02"}
    legacy_config["data"] = {
        "frame": json.dumps({"__type__": "dataframe", "data": frame.to_dict(orient="split")}),
        "series": json.dumps({"__type__": "series", "data": series.to_dict()}),
        "raw_int": json.dumps({"__type__": "raw", "data": 42}),
        "raw_float": json.dumps({"__type__": "raw", "data": 2.5}),
        "raw_str": json.dumps({"__type__": "raw", "data": "hello"}),
        "raw_list": json.dumps({"__type__": "raw", "data": [1, 2, 3]}),
        "raw_dict": json.dumps({"__type__": "raw", "data": {"k": "v"}}),
    }
    with open(legacy_path, "w", encoding="utf-8") as f:
        legacy_config.write(f)
    original_bytes = legacy_path.read_bytes()

    loaded_v1 = load_workspace_ini(str(legacy_path))
    assert legacy_path.read_bytes() == original_bytes

    save_workspace_ini(str(ini_v2_path), loaded_v1)
    save_workspace_json(str(json_v2_path), loaded_v1)
    assert legacy_path.read_bytes() == original_bytes

    ini_parser = configparser.ConfigParser(interpolation=None, strict=True)
    ini_parser.optionxform = str
    ini_parser.read(str(ini_v2_path), encoding="utf-8")
    assert ini_parser["meta"]["format"] == "SiPy-Workspace-2.0"
    assert ini_parser["meta"]["version"] == "2.0"

    json_v2_raw = json.loads(json_v2_path.read_text(encoding="utf-8"))
    assert json_v2_raw["format"] == "SiPy-Workspace-2.0"
    assert json_v2_raw["version"] == "2.0"

    for loaded in (load_workspace_ini(str(ini_v2_path)), load_workspace_json(str(json_v2_path))):
        assert loaded["count"] == 9
        assert loaded["environment"] == {"timing": True, "plugin_suppress": False, "separator": ","}
        assert loaded["history"] == {"1": "let raw_list be list 1,2,3"}
        assert loaded["result"] == {"1": "ok"}
        assert loaded["timestamp"] == {"1": "200;2026-01-02"}
        pd.testing.assert_frame_equal(loaded["data"]["frame"], frame)
        pd.testing.assert_series_equal(loaded["data"]["series"], series, check_names=False)
        assert loaded["data"]["raw_int"] == 42
        assert loaded["data"]["raw_float"] == 2.5
        assert loaded["data"]["raw_str"] == "hello"
        assert loaded["data"]["raw_list"] == [1, 2, 3]
        assert loaded["data"]["raw_dict"] == {"k": "v"}


@pytest.mark.parametrize(
    "source_content",
    [
        "{not valid json",
        json.dumps({"format": "SiPy-Workspace-3.0", "version": "3.0"}),
        json.dumps({
            "format": "SiPy-Workspace-2.0",
            "version": "2.0",
            "metadata": {"count": 0},
            "environment": {},
            "history": {},
            "data": {"bad": {"__sipy_type__": "unknown_tag"}},
            "result": {},
            "timestamp": {},
        }),
        json.dumps({
            "format": "SiPy-Workspace-2.0",
            "version": "2.0",
            "metadata": {"count": 0},
            "environment": {},
            "history": {},
            "data": {"arr": {"__sipy_type__": "numpy_array", "dtype": "<i4", "shape": [2], "data": "AA=="}},
            "result": {},
            "timestamp": {},
        }),
        json.dumps({
            "format": "SiPy-Workspace-2.0",
            "version": "2.0",
            "metadata": {"count": 0},
            "environment": {},
            "history": {},
            "data": {
                "dti": {
                    "__sipy_type__": "pandas_datetimeindex",
                    "dtype": "datetime64[ns]",
                    "resolution": "ns",
                    "timezone": {"kind": "zoneinfo", "key": "Asia/Singapore"},
                    "name": {"__sipy_type__": "none"},
                    "values": [],
                }
            },
            "result": {},
            "timestamp": {},
        }),
        json.dumps({
            "version": "SiPy-Workspace-1.0",
            "count": 1,
            "environment": {},
            "history": {},
            "data": {"bad": {"__type__": "UnsupportedLegacyType", "value": "{}"}},
            "result": {},
            "timestamp": {},
        }),
    ],
)
def test_conversion_json_to_ini_failure_preserves_source_and_destination(tmp_path, workspace_payload, source_content):
    src_path = tmp_path / "bad_source.SEnvJ"
    new_dst = tmp_path / "new_target.SEnvI"
    existing_dst = tmp_path / "existing_target.SEnvI"

    src_path.write_text(source_content, encoding="utf-8")
    src_bytes = src_path.read_bytes()
    save_workspace_ini(str(existing_dst), workspace_payload)
    existing_bytes = existing_dst.read_bytes()

    with pytest.raises(ValueError):
        loaded = load_workspace_json(str(src_path))
        save_workspace_ini(str(new_dst), loaded)

    assert not new_dst.exists()
    assert src_path.read_bytes() == src_bytes
    assert existing_dst.read_bytes() == existing_bytes
    assert set(tmp_path.iterdir()) == {src_path, existing_dst}


@pytest.mark.parametrize(
    "source_content",
    [
        "not-an-ini-header\n",
        "[meta]\nformat = SiPy-Workspace-3.0\nversion = 3.0\ncount = 0\n",
        (
            "[meta]\nformat = SiPy-Workspace-2.0\nversion = 2.0\ncount = 0\n\n"
            "[environment]\npayload = {}\n[history]\npayload = {}\n"
            '[data]\npayload = {"bad": {"__sipy_type__": "unknown_tag"}}\n'
            "[result]\npayload = {}\n[timestamp]\npayload = {}\n"
        ),
        (
            "[meta]\nformat = SiPy-Workspace-2.0\nversion = 2.0\ncount = 0\n\n"
            "[environment]\npayload = {}\n[history]\npayload = {}\n"
            '[data]\npayload = {"arr": {"__sipy_type__": "numpy_array", "dtype": "<i4", "shape": [2], "data": "AA=="}}\n'
            "[result]\npayload = {}\n[timestamp]\npayload = {}\n"
        ),
        (
            "[meta]\nformat = SiPy-Workspace-2.0\nversion = 2.0\ncount = 0\n\n"
            "[environment]\npayload = {}\n[history]\npayload = {}\n"
            '[data]\npayload = {"s": {"__sipy_type__": "pandas_series", "dtype": "datetime64[ns, Asia/Singapore]", '
            '"index": {"__sipy_type__": "pandas_index", "dtype": "int64", "name": {"__sipy_type__": "none"}, "values": []}, '
            '"name": {"__sipy_type__": "none"}, "values": []}}\n'
            "[result]\npayload = {}\n[timestamp]\npayload = {}\n"
        ),
        "[meta]\nversion = SiPy-Workspace-1.0\ncount = 0\n\n[environment]\n[history]\n",
    ],
)
def test_conversion_ini_to_json_failure_preserves_source_and_destination(tmp_path, workspace_payload, source_content):
    src_path = tmp_path / "bad_source.SEnvI"
    new_dst = tmp_path / "new_target.SEnvJ"
    existing_dst = tmp_path / "existing_target.SEnvJ"

    src_path.write_text(source_content, encoding="utf-8")
    src_bytes = src_path.read_bytes()
    save_workspace_json(str(existing_dst), workspace_payload)
    existing_bytes = existing_dst.read_bytes()

    with pytest.raises(ValueError):
        loaded = load_workspace_ini(str(src_path))
        save_workspace_json(str(new_dst), loaded)

    assert not new_dst.exists()
    assert src_path.read_bytes() == src_bytes
    assert existing_dst.read_bytes() == existing_bytes
    assert set(tmp_path.iterdir()) == {src_path, existing_dst}


def test_conversion_save_failure_preserves_existing_destination_and_source(tmp_path, workspace_payload, monkeypatch):
    src_json = tmp_path / "source.SEnvJ"
    dst_ini = tmp_path / "dest.SEnvI"
    save_workspace_json(str(src_json), workspace_payload)
    save_workspace_ini(str(dst_ini), {"count": 1, "environment": {}, "history": {}, "data": {}, "result": {}, "timestamp": {}})
    src_bytes = src_json.read_bytes()
    dst_bytes = dst_ini.read_bytes()

    def fail_replace(src, dst):
        raise PermissionError("Simulated conversion write failure")

    monkeypatch.setattr("libsipy.workspace.os.replace", fail_replace)
    loaded = load_workspace_json(str(src_json))
    with pytest.raises(PermissionError, match="Simulated conversion write failure"):
        save_workspace_ini(str(dst_ini), loaded)

    assert src_json.read_bytes() == src_bytes
    assert dst_ini.read_bytes() == dst_bytes
    assert set(tmp_path.iterdir()) == {src_json, dst_ini}


def test_ini_v2_schema_header_and_complete_workspace_round_trip(tmp_path):
    filepath = tmp_path / "v2_complete.SEnvI"
    payload = {
        "count": 12,
        "environment": {"timing": True, "MixedCase": "100% literal", "prompt": ">>>"},
        "history": {"1": "let x be float 3.14", "2": "line1\nline2"},
        "data": {
            "none_val": None,
            "bool_val": True,
            "int_val": -42,
            "float_val": 3.14,
            "str_val": "50% complete\nnext line",
            "list_val": [1, "two", [3, 4]],
            "tuple_val": ("a", 2, False),
            "dict_val": {"nested": [1, 2], 7: "int_key", 2.5: "float_key", ("k", 1): "tuple_key"},
        },
        "result": {"1": 3.14, "2": ["ok", {"count": 1}]},
        "timestamp": {"1": "100.5;2026-12-18 19:00:00"},
    }

    save_workspace_ini(str(filepath), payload)

    parser = configparser.ConfigParser(interpolation=None, strict=True)
    parser.optionxform = str
    parser.read(str(filepath), encoding="utf-8")

    assert list(parser.sections()) == ["meta", "environment", "history", "data", "result", "timestamp"]
    assert parser["meta"]["format"] == "SiPy-Workspace-2.0"
    assert parser["meta"]["version"] == "2.0"
    assert parser["meta"]["count"] == "12"
    for section_name in ("environment", "history", "data", "result", "timestamp"):
        assert "payload" in parser[section_name]
        assert isinstance(json.loads(parser[section_name]["payload"]), dict)

    loaded = load_workspace_ini(str(filepath))
    assert loaded == payload
    assert isinstance(loaded["data"]["tuple_val"], tuple)
    assert set(type(key) for key in loaded["data"]["dict_val"]) >= {str, int, float, tuple}


def test_ini_v2_numpy_scalars_and_arrays_round_trip(tmp_path):
    filepath = tmp_path / "v2_numpy.SEnvI"
    payload = {
        "count": 5,
        "environment": {},
        "history": {},
        "data": {
            "i16": np.int16(-17),
            "i64": np.int64(9001),
            "f32": np.float32(1.25),
            "f64": np.float64(-3.5),
            "b": np.bool_(True),
            "vec": np.array([10, 20, 30], dtype=np.int32),
            "mat": np.array([[True, False], [False, True]], dtype=np.bool_),
            "cube": np.zeros((2, 2, 2), dtype=np.float32),
            "empty": np.empty((0, 3), dtype=np.float64),
        },
        "result": {},
        "timestamp": {},
    }

    save_workspace_ini(str(filepath), payload)
    loaded = load_workspace_ini(str(filepath))

    for key in ("i16", "i64", "f32", "f64", "b"):
        assert type(loaded["data"][key]) is type(payload["data"][key])
        assert loaded["data"][key].dtype == payload["data"][key].dtype
        assert loaded["data"][key] == payload["data"][key]

    for key in ("vec", "mat", "cube", "empty"):
        np.testing.assert_array_equal(loaded["data"][key], payload["data"][key])
        assert loaded["data"][key].dtype == payload["data"][key].dtype
        assert loaded["data"][key].shape == payload["data"][key].shape


def test_ini_v2_pandas_objects_datetimes_and_timezones_round_trip(tmp_path):
    filepath = tmp_path / "v2_pandas.SEnvI"
    singapore = ZoneInfo("Asia/Singapore")
    fixed = datetime.timezone(datetime.timedelta(hours=8), name="SGT")
    named_index = pd.Index([10, 20, 30], name="sample_id")
    multi_index = pd.MultiIndex.from_arrays([["A", "A", None], [1, None, 3]], names=["grp", "step"])
    dt_index = pd.DatetimeIndex(
        [pd.Timestamp("2026-01-02 03:04:05.123456789", tz=singapore), pd.NaT],
        dtype=pd.DatetimeTZDtype(unit="ns", tz=singapore),
        name="events",
    )
    series = pd.Series(
        [pd.Timestamp("2026-01-02 03:04:05.123456789", tz=singapore), pd.NaT],
        index=pd.Index(["first", "second"], name="obs"),
        dtype=pd.DatetimeTZDtype(unit="ns", tz=singapore),
        name="observed_at",
    )
    frame = pd.DataFrame(
        {
            "nullable_int": pd.Series([1, pd.NA], dtype="Int64"),
            "nullable_bool": pd.Series([True, pd.NA], dtype="boolean"),
            "category": pd.Series(pd.Categorical(["low", "high"], categories=["low", "high"], ordered=True)),
            "naive_ms": pd.Series([pd.Timestamp("2026-01-02 03:04:05.123").as_unit("ms"), pd.NaT], dtype="datetime64[ms]"),
            "tz_fixed": pd.Series(
                [pd.Timestamp("2026-01-02 03:04:05.123456", tz=fixed).as_unit("us"), pd.NaT],
                dtype=pd.DatetimeTZDtype(unit="us", tz=fixed),
            ),
        },
        index=pd.Index(["r1", "r2"], name="row"),
    )
    frame.columns.name = "field"

    payload = {
        "count": 6,
        "environment": {"timing": False},
        "history": {"1": "load"},
        "data": {
            "named_index": named_index,
            "multi_index": multi_index,
            "dt_index": dt_index,
            "series": series,
            "frame": frame,
        },
        "result": {"1": series},
        "timestamp": {"1": "1;2026-12-18"},
    }

    save_workspace_ini(str(filepath), payload)
    loaded = load_workspace_ini(str(filepath))

    pd.testing.assert_index_equal(loaded["data"]["named_index"], named_index, exact=True)
    pd.testing.assert_index_equal(loaded["data"]["multi_index"], multi_index, exact=True)
    pd.testing.assert_index_equal(loaded["data"]["dt_index"], dt_index, exact=True)
    pd.testing.assert_series_equal(loaded["data"]["series"], series)
    pd.testing.assert_series_equal(loaded["result"]["1"], series)
    pd.testing.assert_frame_equal(loaded["data"]["frame"], frame)
    assert list(loaded["data"]["frame"].columns) == ["nullable_int", "nullable_bool", "category", "naive_ms", "tz_fixed"]


def test_ini_v2_special_values_use_strict_json(tmp_path):
    filepath = tmp_path / "v2_special.SEnvI"
    payload = {
        "count": 1,
        "environment": {},
        "history": {},
        "data": {
            "none_val": None,
            "nan_val": float("nan"),
            "pos_inf": float("inf"),
            "neg_inf": float("-inf"),
            "pd_na": pd.NA,
            "pd_nat": pd.NaT,
        },
        "result": {"1": [float("nan"), None, pd.NA]},
        "timestamp": {},
    }

    save_workspace_ini(str(filepath), payload)

    parser = configparser.ConfigParser(interpolation=None, strict=True)
    parser.optionxform = str
    parser.read(str(filepath), encoding="utf-8")

    def reject_constant(token):
        raise ValueError(f"Non-standard JSON constant found: {token}")

    for section_name in ("environment", "history", "data", "result", "timestamp"):
        json.loads(parser[section_name]["payload"], parse_constant=reject_constant)

    loaded = load_workspace_ini(str(filepath))
    assert loaded["data"]["none_val"] is None
    assert math.isnan(loaded["data"]["nan_val"])
    assert loaded["data"]["pos_inf"] == float("inf")
    assert loaded["data"]["neg_inf"] == float("-inf")
    assert loaded["data"]["pd_na"] is pd.NA
    assert loaded["data"]["pd_nat"] is pd.NaT
    assert math.isnan(loaded["result"]["1"][0])
    assert loaded["result"]["1"][1] is None
    assert loaded["result"]["1"][2] is pd.NA


def test_ini_legacy_v1_load_and_resave_as_v2(tmp_path):
    legacy_path = tmp_path / "legacy_v1.SEnvI"
    upgraded_path = tmp_path / "upgraded_v2.SEnvI"
    frame = pd.DataFrame({"x": [1.5, 2.5], "y": ["a", "b"]}, index=[0, 1])
    series = pd.Series([10, 20], index=["p", "q"])

    legacy_config = configparser.ConfigParser()
    legacy_config["meta"] = {"version": "SiPy-Workspace-1.0", "count": "5"}
    legacy_config["environment"] = {"timing": "True", "separator": ",", "plugin_suppress": "False"}
    legacy_config["history"] = {"1": "let x be list 1,2"}
    legacy_config["result"] = {"1": "done"}
    legacy_config["timestamp"] = {"1": "123;2026-01-01"}
    legacy_config["data"] = {
        "frame": json.dumps({"__type__": "dataframe", "data": frame.to_dict(orient="split")}),
        "series": json.dumps({"__type__": "series", "data": series.to_dict()}),
        "raw_list": json.dumps({"__type__": "raw", "data": [1, 2, 3]}),
    }
    with open(legacy_path, "w", encoding="utf-8") as f:
        legacy_config.write(f)
    legacy_text = legacy_path.read_text(encoding="utf-8")

    loaded = load_workspace_ini(str(legacy_path))

    assert legacy_path.read_text(encoding="utf-8") == legacy_text
    assert loaded["count"] == 5
    assert loaded["environment"] == {"timing": True, "separator": ",", "plugin_suppress": False}
    assert loaded["history"] == {"1": "let x be list 1,2"}
    assert loaded["result"] == {"1": "done"}
    assert loaded["timestamp"] == {"1": "123;2026-01-01"}
    pd.testing.assert_frame_equal(loaded["data"]["frame"], frame)
    pd.testing.assert_series_equal(loaded["data"]["series"], series, check_names=False)
    assert loaded["data"]["raw_list"] == [1, 2, 3]

    save_workspace_ini(str(upgraded_path), loaded)

    upgraded_parser = configparser.ConfigParser(interpolation=None, strict=True)
    upgraded_parser.optionxform = str
    upgraded_parser.read(str(upgraded_path), encoding="utf-8")
    assert upgraded_parser["meta"]["format"] == "SiPy-Workspace-2.0"
    assert upgraded_parser["meta"]["version"] == "2.0"

    reloaded = load_workspace_ini(str(upgraded_path))
    assert reloaded["count"] == 5
    assert reloaded["environment"] == loaded["environment"]
    pd.testing.assert_frame_equal(reloaded["data"]["frame"], loaded["data"]["frame"])
    pd.testing.assert_series_equal(reloaded["data"]["series"], loaded["data"]["series"])
    assert reloaded["data"]["raw_list"] == [1, 2, 3]


@pytest.mark.parametrize(
    ("content", "match"),
    [
        ("not-an-ini-header\n", "Malformed workspace INI"),
        ("[environment]\npayload = {}\n", "missing \\[meta\\] section"),
        ("[meta]\ncount = 0\n", "missing format and version"),
        ("[meta]\nformat = Other-Format-1.0\nversion = 1.0\ncount = 0\n", "Invalid workspace format"),
        ("[meta]\nformat = SiPy-Workspace-3.0\nversion = 3.0\ncount = 0\n", "Unsupported workspace format version"),
        ("[meta]\nformat = SiPy-Workspace-2.0\ncount = 0\n", "missing version"),
        ("[meta]\nformat = SiPy-Workspace-2.0\nversion = 3.0\ncount = 0\n", "Unsupported workspace format version"),
        ("[meta]\nversion = SiPy-Workspace-3.0\ncount = 0\n", "Unsupported workspace version"),
        (
            "[meta]\nformat = SiPy-Workspace-2.0\nversion = 2.0\ncount = 0\n\n[environment]\npayload = {}\n",
            "missing sections",
        ),
        (
            "[meta]\nformat = SiPy-Workspace-2.0\nversion = 2.0\n\n"
            "[environment]\npayload = {}\n[history]\npayload = {}\n[data]\npayload = {}\n"
            "[result]\npayload = {}\n[timestamp]\npayload = {}\n",
            "missing metadata count",
        ),
        (
            "[meta]\nformat = SiPy-Workspace-2.0\nversion = 2.0\ncount = True\n\n"
            "[environment]\npayload = {}\n[history]\npayload = {}\n[data]\npayload = {}\n"
            "[result]\npayload = {}\n[timestamp]\npayload = {}\n",
            "must be an integer",
        ),
        (
            "[meta]\nformat = SiPy-Workspace-2.0\nversion = 2.0\ncount = 0\n\n"
            "[environment]\npayload = {}\n[history]\npayload = {}\n[data]\nother = {}\n"
            "[result]\npayload = {}\n[timestamp]\npayload = {}\n",
            "missing payload",
        ),
        (
            "[meta]\nformat = SiPy-Workspace-2.0\nversion = 2.0\ncount = 0\n\n"
            "[environment]\npayload = {}\n[history]\npayload = {}\n[data]\npayload = {not-json\n"
            "[result]\npayload = {}\n[timestamp]\npayload = {}\n",
            None,
        ),
        (
            "[meta]\nformat = SiPy-Workspace-2.0\nversion = 2.0\ncount = 0\n\n"
            "[environment]\npayload = {}\n[history]\npayload = {}\n"
            '[data]\npayload = {"bad": {"__sipy_type__": "unknown_tag"}}\n'
            "[result]\npayload = {}\n[timestamp]\npayload = {}\n",
            "Unsupported typed representation",
        ),
        (
            "[meta]\nformat = SiPy-Workspace-2.0\nversion = 2.0\ncount = 0\n\n"
            "[environment]\npayload = {}\n[history]\npayload = {}\n"
            '[data]\npayload = {"arr": {"__sipy_type__": "numpy_array", "dtype": "<i4", "shape": [-1], "data": ""}}\n'
            "[result]\npayload = {}\n[timestamp]\npayload = {}\n",
            "negative",
        ),
    ],
)
def test_ini_load_rejects_malformed_and_unsupported_documents(tmp_path, content, match):
    filepath = tmp_path / "invalid.SEnvI"
    filepath.write_text(content, encoding="utf-8")

    with pytest.raises(ValueError, match=match):
        load_workspace_ini(str(filepath))


def test_ini_save_rejects_unsupported_object_and_preserves_existing_file(tmp_path, workspace_payload, monkeypatch):
    filepath = tmp_path / "workspace.SEnvI"
    save_workspace_ini(str(filepath), workspace_payload)
    original_bytes = filepath.read_bytes()

    with pytest.raises(TypeError, match="Unsupported workspace value type"):
        save_workspace_ini(str(filepath), {"count": 99, "data": {"bad": object()}})

    assert filepath.read_bytes() == original_bytes
    assert list(tmp_path.iterdir()) == [filepath]

    def fail_replace(src, dst):
        raise PermissionError("Simulated permission error")

    monkeypatch.setattr("libsipy.workspace.os.replace", fail_replace)
    with pytest.raises(PermissionError, match="Simulated permission error"):
        save_workspace_ini(str(filepath), {"count": 99, "data": {"x": 1}})

    assert filepath.read_bytes() == original_bytes
    assert list(tmp_path.iterdir()) == [filepath]


def test_ini_save_rejects_missing_directory_and_directory_target(tmp_path, workspace_payload):
    missing_dir_target = tmp_path / "nonexistent_dir" / "workspace.SEnvI"
    with pytest.raises(FileNotFoundError):
        save_workspace_ini(str(missing_dir_target), workspace_payload)

    with pytest.raises(IsADirectoryError):
        save_workspace_ini(str(tmp_path), workspace_payload)


def test_ini_save_does_not_mutate_nested_workspace_objects(tmp_path):
    filepath = tmp_path / "immutability.SEnvI"
    nested_list = [1, 2]
    nested_dict = {"inner": nested_list}
    array = np.array([1, 2, 3], dtype=np.int64)
    payload = {
        "count": 2,
        "environment": {"timing": False},
        "history": {"1": "cmd"},
        "data": {"arr": array, "nested": nested_dict},
        "result": {"1": "ok"},
        "timestamp": {"1": "1;2026"},
    }

    save_workspace_ini(str(filepath), payload)

    assert payload["count"] == 2
    assert payload["environment"] == {"timing": False}
    assert payload["data"]["nested"] == {"inner": [1, 2]}
    np.testing.assert_array_equal(payload["data"]["arr"], np.array([1, 2, 3], dtype=np.int64))


def _build_representative_v2_workspace():
    singapore = ZoneInfo("Asia/Singapore")
    fixed = datetime.timezone(datetime.timedelta(hours=8), name="SGT")
    named_index = pd.Index([10, 20, 30], name="sample_id")
    multi_index = pd.MultiIndex.from_arrays([["A", "A", None], [1, None, 3]], names=["grp", "step"])
    dt_index_ns = pd.DatetimeIndex(
        [pd.Timestamp("2026-01-02 03:04:05.123456789", tz=singapore), pd.NaT],
        dtype=pd.DatetimeTZDtype(unit="ns", tz=singapore),
        name="events_ns",
    )
    dt_index_ms = pd.DatetimeIndex(
        np.array(["2026-01-02T03:04:05.123000", "NaT"], dtype="datetime64[ms]"),
        name="events_ms",
    )
    series = pd.Series(
        [pd.Timestamp("2026-01-02 03:04:05.123456789", tz=singapore), pd.NaT],
        index=pd.Index(["first", "second"], name="obs"),
        dtype=pd.DatetimeTZDtype(unit="ns", tz=singapore),
        name="observed_at",
    )
    nullable_series = pd.Series([10, pd.NA, 30], index=pd.Index(["a", "b", "c"], name="k"), dtype="Int64", name="ints")
    frame = pd.DataFrame(
        {
            "nullable_int": pd.Series([1, pd.NA], dtype="Int64"),
            "nullable_bool": pd.Series([True, pd.NA], dtype="boolean"),
            "category": pd.Series(pd.Categorical(["low", "high"], categories=["low", "high"], ordered=True)),
            "naive_s": pd.Series([pd.Timestamp("2026-01-02 03:04:05").as_unit("s"), pd.NaT], dtype="datetime64[s]"),
            "naive_ms": pd.Series([pd.Timestamp("2026-01-02 03:04:05.123").as_unit("ms"), pd.NaT], dtype="datetime64[ms]"),
            "tz_zi_ns": pd.Series(
                [pd.Timestamp("2026-01-02 03:04:05.123456789", tz=singapore), pd.NaT],
                dtype=pd.DatetimeTZDtype(unit="ns", tz=singapore),
            ),
            "tz_fixed_us": pd.Series(
                [pd.Timestamp("2026-01-02 03:04:05.123456", tz=fixed).as_unit("us"), pd.NaT],
                dtype=pd.DatetimeTZDtype(unit="us", tz=fixed),
            ),
        },
        index=pd.Index(["r1", "r2"], name="row"),
    )
    frame.columns.name = "field"

    return {
        "count": 14,
        "environment": {"timing": True, "verbosity": 2, "separator": ",", "MixedKey": "100% ok\nline2"},
        "history": {"1": "let x be float 3.14", "2": "summary data=frame"},
        "data": {
            "none_val": None,
            "bool_val": False,
            "int_val": -42,
            "float_val": 3.14,
            "str_val": "hello\n50%",
            "list_val": [1, "two", [3, None]],
            "tuple_val": ("alpha", 2, True),
            "nested_dict": {
                "a": [1, ("inner", {7: "seven"})],
                10: "int_key",
                2.5: "float_key",
                ("pair", 1): "tuple_key",
            },
            "nan_val": float("nan"),
            "pos_inf": float("inf"),
            "neg_inf": float("-inf"),
            "pd_na": pd.NA,
            "pd_nat": pd.NaT,
            "np_i16": np.int16(-17),
            "np_i64": np.int64(9001),
            "np_f32": np.float32(1.25),
            "np_f64": np.float64(-3.5),
            "np_bool": np.bool_(True),
            "np_vec": np.array([10, 20, 30], dtype=np.int32),
            "np_mat": np.array([[True, False], [False, True]], dtype=np.bool_),
            "np_cube": np.zeros((2, 2, 2), dtype=np.float32),
            "np_empty": np.empty((0, 3), dtype=np.float64),
            "named_index": named_index,
            "multi_index": multi_index,
            "dt_index_ns": dt_index_ns,
            "dt_index_ms": dt_index_ms,
            "series": series,
            "nullable_series": nullable_series,
            "frame": frame,
        },
        "result": {"1": [float("nan"), None, pd.NA, pd.NaT, ("r", 1)], "2": series},
        "timestamp": {"1": "100.5;2026-12-18 20:00:00"},
    }


def _assert_representative_v2_workspace_equal(actual, expected):
    assert actual["count"] == expected["count"]
    assert actual["environment"] == expected["environment"]
    assert actual["history"] == expected["history"]
    assert actual["timestamp"] == expected["timestamp"]

    assert math.isnan(actual["result"]["1"][0])
    assert actual["result"]["1"][1] is None
    assert actual["result"]["1"][2] is pd.NA
    assert actual["result"]["1"][3] is pd.NaT
    assert actual["result"]["1"][4] == ("r", 1)
    pd.testing.assert_series_equal(actual["result"]["2"], expected["result"]["2"])

    actual_data = actual["data"]
    expected_data = expected["data"]
    assert set(actual_data) == set(expected_data)

    for key in ("none_val", "bool_val", "int_val", "float_val", "str_val", "list_val", "tuple_val", "nested_dict"):
        assert actual_data[key] == expected_data[key]
        assert type(actual_data[key]) is type(expected_data[key])
    assert isinstance(actual_data["nested_dict"]["a"][1], tuple)
    assert set(type(k) for k in actual_data["nested_dict"]) >= {str, int, float, tuple}

    assert math.isnan(actual_data["nan_val"])
    assert actual_data["pos_inf"] == float("inf")
    assert actual_data["neg_inf"] == float("-inf")
    assert actual_data["pd_na"] is pd.NA
    assert actual_data["pd_nat"] is pd.NaT

    for key in ("np_i16", "np_i64", "np_f32", "np_f64", "np_bool"):
        assert type(actual_data[key]) is type(expected_data[key])
        assert actual_data[key].dtype == expected_data[key].dtype
        assert actual_data[key] == expected_data[key]

    for key in ("np_vec", "np_mat", "np_cube", "np_empty"):
        np.testing.assert_array_equal(actual_data[key], expected_data[key])
        assert actual_data[key].dtype == expected_data[key].dtype
        assert actual_data[key].shape == expected_data[key].shape

    for key in ("named_index", "multi_index", "dt_index_ns", "dt_index_ms"):
        pd.testing.assert_index_equal(actual_data[key], expected_data[key], exact=True)

    for key in ("series", "nullable_series"):
        pd.testing.assert_series_equal(actual_data[key], expected_data[key])

    pd.testing.assert_frame_equal(actual_data["frame"], expected_data["frame"])
    assert list(actual_data["frame"].columns) == list(expected_data["frame"].columns)


def test_conversion_json_v2_to_json_v2_preserves_workspace(tmp_path):
    first_path = tmp_path / "first.SEnvJ"
    second_path = tmp_path / "second.SEnvJ"
    original = _build_representative_v2_workspace()

    save_workspace_json(str(first_path), original)
    loaded_once = load_workspace_json(str(first_path))
    save_workspace_json(str(second_path), loaded_once)
    loaded_twice = load_workspace_json(str(second_path))

    _assert_representative_v2_workspace_equal(loaded_twice, original)


def test_conversion_ini_v2_to_ini_v2_preserves_workspace(tmp_path):
    first_path = tmp_path / "first.SEnvI"
    second_path = tmp_path / "second.SEnvI"
    original = _build_representative_v2_workspace()

    save_workspace_ini(str(first_path), original)
    loaded_once = load_workspace_ini(str(first_path))
    save_workspace_ini(str(second_path), loaded_once)
    loaded_twice = load_workspace_ini(str(second_path))

    _assert_representative_v2_workspace_equal(loaded_twice, original)


def test_conversion_json_v2_to_ini_v2_and_repeated_cycles(tmp_path):
    json1 = tmp_path / "step1.SEnvJ"
    ini1 = tmp_path / "step2.SEnvI"
    json2 = tmp_path / "step3.SEnvJ"
    ini2 = tmp_path / "step4.SEnvI"
    original = _build_representative_v2_workspace()

    save_workspace_json(str(json1), original)
    from_json1 = load_workspace_json(str(json1))
    save_workspace_ini(str(ini1), from_json1)
    from_ini1 = load_workspace_ini(str(ini1))
    _assert_representative_v2_workspace_equal(from_ini1, original)

    save_workspace_json(str(json2), from_ini1)
    from_json2 = load_workspace_json(str(json2))
    save_workspace_ini(str(ini2), from_json2)
    from_ini2 = load_workspace_ini(str(ini2))
    _assert_representative_v2_workspace_equal(from_ini2, original)


def test_conversion_ini_v2_to_json_v2_and_repeated_cycles(tmp_path):
    ini1 = tmp_path / "step1.SEnvI"
    json1 = tmp_path / "step2.SEnvJ"
    ini2 = tmp_path / "step3.SEnvI"
    json2 = tmp_path / "step4.SEnvJ"
    original = _build_representative_v2_workspace()

    save_workspace_ini(str(ini1), original)
    from_ini1 = load_workspace_ini(str(ini1))
    save_workspace_json(str(json1), from_ini1)
    from_json1 = load_workspace_json(str(json1))
    _assert_representative_v2_workspace_equal(from_json1, original)

    save_workspace_ini(str(ini2), from_json1)
    from_ini2 = load_workspace_ini(str(ini2))
    save_workspace_json(str(json2), from_ini2)
    from_json2 = load_workspace_json(str(json2))
    _assert_representative_v2_workspace_equal(from_json2, original)


def test_cross_format_pytz_ambiguous_datetimes_when_available(tmp_path):
    try:
        import pytz
    except ImportError:
        pytest.skip("pytz is not installed")

    eastern = pytz.timezone("America/New_York")
    t1 = pd.Timestamp("2026-11-01 01:30:00.123456789").tz_localize(eastern, ambiguous=True)
    t2 = pd.Timestamp("2026-11-01 01:30:00.123456789").tz_localize(eastern, ambiguous=False)
    dt1 = eastern.localize(datetime.datetime(2026, 11, 1, 1, 30, 0), is_dst=True)
    dt2 = eastern.localize(datetime.datetime(2026, 11, 1, 1, 30, 0), is_dst=False)
    series = pd.Series([t1, t2, pd.NaT], dtype=pd.DatetimeTZDtype(unit="ns", tz=eastern), name="events")
    frame = pd.DataFrame({"events": series}, index=pd.DatetimeIndex([t1, t2, pd.NaT], name="ts"))

    original = {
        "count": 3,
        "environment": {},
        "history": {},
        "data": {"dt1": dt1, "dt2": dt2, "t1": t1, "t2": t2, "series": series, "frame": frame},
        "result": {},
        "timestamp": {},
    }

    json_path = tmp_path / "pytz.SEnvJ"
    ini_path = tmp_path / "pytz.SEnvI"
    save_workspace_json(str(json_path), original)
    save_workspace_ini(str(ini_path), load_workspace_json(str(json_path)))
    loaded = load_workspace_ini(str(ini_path))

    assert loaded["data"]["dt1"].timestamp() == dt1.timestamp()
    assert loaded["data"]["dt2"].timestamp() == dt2.timestamp()
    assert loaded["data"]["dt1"].utcoffset() != loaded["data"]["dt2"].utcoffset()
    assert loaded["data"]["t1"].value == t1.value
    assert loaded["data"]["t2"].value == t2.value
    assert loaded["data"]["t1"].nanosecond == 789
    pd.testing.assert_series_equal(loaded["data"]["series"], series)
    pd.testing.assert_frame_equal(loaded["data"]["frame"], frame)


def test_legacy_json_v1_migration_to_json_v2_and_ini_v2(tmp_path):
    legacy_path = tmp_path / "legacy_v1.SEnvJ"
    json_v2_path = tmp_path / "migrated.SEnvJ"
    ini_v2_path = tmp_path / "migrated.SEnvI"

    frame = pd.DataFrame({"x": [1.5, 2.5], "label": ["A", "B"]}, index=[10, 20])
    series = pd.Series([7.25, 8.5], index=["p", "q"])
    legacy_doc = {
        "version": "SiPy-Workspace-1.0",
        "count": 8,
        "environment": {"timing": "True", "plugin_suppress": "False", "separator": ",", "prompt": ">>>"},
        "history": {"1": "let frame be dataframe ...", "2": "mean x"},
        "data": {
            "frame": {"__type__": "DataFrame", "value": frame.to_json(orient="split")},
            "series": {"__type__": "Series", "value": series.to_json(orient="split")},
        },
        "result": {"1": "frame created", "2": "2.0"},
        "timestamp": {"1": "100;2026-01-01 00:00:00", "2": "101;2026-01-01 00:00:01"},
    }
    legacy_path.write_text(json.dumps(legacy_doc, indent=2), encoding="utf-8")
    original_bytes = legacy_path.read_bytes()

    loaded_v1 = load_workspace_json(str(legacy_path))
    assert legacy_path.read_bytes() == original_bytes

    save_workspace_json(str(json_v2_path), loaded_v1)
    save_workspace_ini(str(ini_v2_path), loaded_v1)
    assert legacy_path.read_bytes() == original_bytes

    json_v2_raw = json.loads(json_v2_path.read_text(encoding="utf-8"))
    assert json_v2_raw["format"] == "SiPy-Workspace-2.0"
    assert json_v2_raw["version"] == "2.0"

    ini_parser = configparser.ConfigParser(interpolation=None, strict=True)
    ini_parser.optionxform = str
    ini_parser.read(str(ini_v2_path), encoding="utf-8")
    assert ini_parser["meta"]["format"] == "SiPy-Workspace-2.0"
    assert ini_parser["meta"]["version"] == "2.0"

    for loaded in (load_workspace_json(str(json_v2_path)), load_workspace_ini(str(ini_v2_path))):
        assert loaded["count"] == 8
        assert loaded["environment"] == {"timing": True, "plugin_suppress": False, "separator": ",", "prompt": ">>>"}
        assert loaded["history"] == legacy_doc["history"]
        assert loaded["result"] == legacy_doc["result"]
        assert loaded["timestamp"] == legacy_doc["timestamp"]
        pd.testing.assert_frame_equal(loaded["data"]["frame"], frame)
        pd.testing.assert_series_equal(loaded["data"]["series"], series, check_names=False)


def test_legacy_ini_v1_migration_to_ini_v2_and_json_v2(tmp_path):
    legacy_path = tmp_path / "legacy_v1.SEnvI"
    ini_v2_path = tmp_path / "migrated.SEnvI"
    json_v2_path = tmp_path / "migrated.SEnvJ"

    frame = pd.DataFrame({"x": [1.5, 2.5], "label": ["A", "B"]}, index=[10, 20])
    series = pd.Series([7.25, 8.5], index=["p", "q"])

    legacy_config = configparser.ConfigParser()
    legacy_config["meta"] = {"version": "SiPy-Workspace-1.0", "count": "9"}
    legacy_config["environment"] = {"timing": "True", "plugin_suppress": "False", "separator": ","}
    legacy_config["history"] = {"1": "let raw_list be list 1,2,3"}
    legacy_config["result"] = {"1": "ok"}
    legacy_config["timestamp"] = {"1": "200;2026-01-02"}
    legacy_config["data"] = {
        "frame": json.dumps({"__type__": "dataframe", "data": frame.to_dict(orient="split")}),
        "series": json.dumps({"__type__": "series", "data": series.to_dict()}),
        "raw_int": json.dumps({"__type__": "raw", "data": 42}),
        "raw_float": json.dumps({"__type__": "raw", "data": 2.5}),
        "raw_str": json.dumps({"__type__": "raw", "data": "hello"}),
        "raw_list": json.dumps({"__type__": "raw", "data": [1, 2, 3]}),
        "raw_dict": json.dumps({"__type__": "raw", "data": {"k": "v"}}),
    }
    with open(legacy_path, "w", encoding="utf-8") as f:
        legacy_config.write(f)
    original_bytes = legacy_path.read_bytes()

    loaded_v1 = load_workspace_ini(str(legacy_path))
    assert legacy_path.read_bytes() == original_bytes

    save_workspace_ini(str(ini_v2_path), loaded_v1)
    save_workspace_json(str(json_v2_path), loaded_v1)
    assert legacy_path.read_bytes() == original_bytes

    ini_parser = configparser.ConfigParser(interpolation=None, strict=True)
    ini_parser.optionxform = str
    ini_parser.read(str(ini_v2_path), encoding="utf-8")
    assert ini_parser["meta"]["format"] == "SiPy-Workspace-2.0"
    assert ini_parser["meta"]["version"] == "2.0"

    json_v2_raw = json.loads(json_v2_path.read_text(encoding="utf-8"))
    assert json_v2_raw["format"] == "SiPy-Workspace-2.0"
    assert json_v2_raw["version"] == "2.0"

    for loaded in (load_workspace_ini(str(ini_v2_path)), load_workspace_json(str(json_v2_path))):
        assert loaded["count"] == 9
        assert loaded["environment"] == {"timing": True, "plugin_suppress": False, "separator": ","}
        assert loaded["history"] == {"1": "let raw_list be list 1,2,3"}
        assert loaded["result"] == {"1": "ok"}
        assert loaded["timestamp"] == {"1": "200;2026-01-02"}
        pd.testing.assert_frame_equal(loaded["data"]["frame"], frame)
        pd.testing.assert_series_equal(loaded["data"]["series"], series, check_names=False)
        assert loaded["data"]["raw_int"] == 42
        assert loaded["data"]["raw_float"] == 2.5
        assert loaded["data"]["raw_str"] == "hello"
        assert loaded["data"]["raw_list"] == [1, 2, 3]
        assert loaded["data"]["raw_dict"] == {"k": "v"}


@pytest.mark.parametrize(
    "source_content",
    [
        "{not valid json",
        json.dumps({"format": "SiPy-Workspace-3.0", "version": "3.0"}),
        json.dumps({
            "format": "SiPy-Workspace-2.0",
            "version": "2.0",
            "metadata": {"count": 0},
            "environment": {},
            "history": {},
            "data": {"bad": {"__sipy_type__": "unknown_tag"}},
            "result": {},
            "timestamp": {},
        }),
        json.dumps({
            "format": "SiPy-Workspace-2.0",
            "version": "2.0",
            "metadata": {"count": 0},
            "environment": {},
            "history": {},
            "data": {"arr": {"__sipy_type__": "numpy_array", "dtype": "<i4", "shape": [2], "data": "AA=="}},
            "result": {},
            "timestamp": {},
        }),
        json.dumps({
            "format": "SiPy-Workspace-2.0",
            "version": "2.0",
            "metadata": {"count": 0},
            "environment": {},
            "history": {},
            "data": {
                "dti": {
                    "__sipy_type__": "pandas_datetimeindex",
                    "dtype": "datetime64[ns]",
                    "resolution": "ns",
                    "timezone": {"kind": "zoneinfo", "key": "Asia/Singapore"},
                    "name": {"__sipy_type__": "none"},
                    "values": [],
                }
            },
            "result": {},
            "timestamp": {},
        }),
        json.dumps({
            "version": "SiPy-Workspace-1.0",
            "count": 1,
            "environment": {},
            "history": {},
            "data": {"bad": {"__type__": "UnsupportedLegacyType", "value": "{}"}},
            "result": {},
            "timestamp": {},
        }),
    ],
)
def test_conversion_json_to_ini_failure_preserves_source_and_destination(tmp_path, workspace_payload, source_content):
    src_path = tmp_path / "bad_source.SEnvJ"
    new_dst = tmp_path / "new_target.SEnvI"
    existing_dst = tmp_path / "existing_target.SEnvI"

    src_path.write_text(source_content, encoding="utf-8")
    src_bytes = src_path.read_bytes()
    save_workspace_ini(str(existing_dst), workspace_payload)
    existing_bytes = existing_dst.read_bytes()

    with pytest.raises(ValueError):
        loaded = load_workspace_json(str(src_path))
        save_workspace_ini(str(new_dst), loaded)

    assert not new_dst.exists()
    assert src_path.read_bytes() == src_bytes
    assert existing_dst.read_bytes() == existing_bytes
    assert set(tmp_path.iterdir()) == {src_path, existing_dst}


@pytest.mark.parametrize(
    "source_content",
    [
        "not-an-ini-header\n",
        "[meta]\nformat = SiPy-Workspace-3.0\nversion = 3.0\ncount = 0\n",
        (
            "[meta]\nformat = SiPy-Workspace-2.0\nversion = 2.0\ncount = 0\n\n"
            "[environment]\npayload = {}\n[history]\npayload = {}\n"
            '[data]\npayload = {"bad": {"__sipy_type__": "unknown_tag"}}\n'
            "[result]\npayload = {}\n[timestamp]\npayload = {}\n"
        ),
        (
            "[meta]\nformat = SiPy-Workspace-2.0\nversion = 2.0\ncount = 0\n\n"
            "[environment]\npayload = {}\n[history]\npayload = {}\n"
            '[data]\npayload = {"arr": {"__sipy_type__": "numpy_array", "dtype": "<i4", "shape": [2], "data": "AA=="}}\n'
            "[result]\npayload = {}\n[timestamp]\npayload = {}\n"
        ),
        (
            "[meta]\nformat = SiPy-Workspace-2.0\nversion = 2.0\ncount = 0\n\n"
            "[environment]\npayload = {}\n[history]\npayload = {}\n"
            '[data]\npayload = {"s": {"__sipy_type__": "pandas_series", "dtype": "datetime64[ns, Asia/Singapore]", '
            '"index": {"__sipy_type__": "pandas_index", "dtype": "int64", "name": {"__sipy_type__": "none"}, "values": []}, '
            '"name": {"__sipy_type__": "none"}, "values": []}}\n'
            "[result]\npayload = {}\n[timestamp]\npayload = {}\n"
        ),
        "[meta]\nversion = SiPy-Workspace-1.0\ncount = 0\n\n[environment]\n[history]\n",
    ],
)
def test_conversion_ini_to_json_failure_preserves_source_and_destination(tmp_path, workspace_payload, source_content):
    src_path = tmp_path / "bad_source.SEnvI"
    new_dst = tmp_path / "new_target.SEnvJ"
    existing_dst = tmp_path / "existing_target.SEnvJ"

    src_path.write_text(source_content, encoding="utf-8")
    src_bytes = src_path.read_bytes()
    save_workspace_json(str(existing_dst), workspace_payload)
    existing_bytes = existing_dst.read_bytes()

    with pytest.raises(ValueError):
        loaded = load_workspace_ini(str(src_path))
        save_workspace_json(str(new_dst), loaded)

    assert not new_dst.exists()
    assert src_path.read_bytes() == src_bytes
    assert existing_dst.read_bytes() == existing_bytes
    assert set(tmp_path.iterdir()) == {src_path, existing_dst}


def test_conversion_save_failure_preserves_existing_destination_and_source(tmp_path, workspace_payload, monkeypatch):
    src_json = tmp_path / "source.SEnvJ"
    dst_ini = tmp_path / "dest.SEnvI"
    save_workspace_json(str(src_json), workspace_payload)
    save_workspace_ini(str(dst_ini), {"count": 1, "environment": {}, "history": {}, "data": {}, "result": {}, "timestamp": {}})
    src_bytes = src_json.read_bytes()
    dst_bytes = dst_ini.read_bytes()

    def fail_replace(src, dst):
        raise PermissionError("Simulated conversion write failure")

    monkeypatch.setattr("libsipy.workspace.os.replace", fail_replace)
    loaded = load_workspace_json(str(src_json))
    with pytest.raises(PermissionError, match="Simulated conversion write failure"):
        save_workspace_ini(str(dst_ini), loaded)

    assert src_json.read_bytes() == src_bytes
    assert dst_ini.read_bytes() == dst_bytes
    assert set(tmp_path.iterdir()) == {src_json, dst_ini}
