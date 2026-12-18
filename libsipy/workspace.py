'''!
libsipy (Workspace): Functions to Save and Load Workspace

Date created: 16th September 2025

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
import base64
import binascii
import configparser
import datetime
import io
import json
import math
import os
import re
import tempfile
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import numpy as np
import pandas as pd

version = "SiPy-Workspace-1.0"

_JSON_FORMAT_ID = "SiPy-Workspace-2.0"
_JSON_FORMAT_VERSION = "2.0"
_LEGACY_JSON_VERSION = "SiPy-Workspace-1.0"
_JSON_V2_SECTIONS = ("environment", "history", "data", "result", "timestamp")
_TYPED_MARKER = "__sipy_type__"


def _validate_numpy_dtype(dtype, kind):
    try:
        dtype = np.dtype(dtype)
    except (TypeError, ValueError) as exc:
        raise ValueError("Malformed %s NumPy dtype representation" % kind) from exc
    if dtype.fields is not None or dtype.subdtype is not None:
        raise ValueError("Malformed %s NumPy dtype: structured and subarray dtypes are not supported" % kind)
    if dtype.hasobject or dtype.kind == "V":
        raise ValueError("Malformed %s NumPy dtype: object and void dtypes are not supported" % kind)
    return dtype


def _encode_numpy_scalar(value):
    dtype = np.dtype(value.dtype)
    if dtype.fields is not None or dtype.subdtype is not None:
        raise TypeError("Unsupported structured or subarray NumPy scalar dtype")
    if dtype.hasobject or dtype.kind == "V":
        raise TypeError("Unsupported NumPy scalar dtype: %s" % dtype)
    raw = np.asarray(value, dtype=dtype).tobytes(order="C")
    return {
        _TYPED_MARKER: "numpy_scalar",
        "dtype": dtype.str,
        "data": base64.b64encode(raw).decode("ascii"),
    }


def _decode_numpy_scalar(encoded):
    try:
        dtype_text = encoded["dtype"]
        data_text = encoded["data"]
    except KeyError as exc:
        raise ValueError("Malformed NumPy scalar representation") from exc
    if not isinstance(dtype_text, str) or not isinstance(data_text, str):
        raise ValueError("Malformed NumPy scalar representation")
    dtype = _validate_numpy_dtype(dtype_text, "scalar")
    try:
        raw = base64.b64decode(data_text, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ValueError("Malformed NumPy scalar base64 payload") from exc
    if len(raw) != dtype.itemsize:
        raise ValueError(
            "Malformed NumPy scalar payload: expected %d bytes, received %d" % (dtype.itemsize, len(raw))
        )
    try:
        return np.frombuffer(raw, dtype=dtype, count=1)[0]
    except (TypeError, ValueError) as exc:
        raise ValueError("Malformed NumPy scalar representation") from exc


def _encode_numpy_array(value):
    if np.ma.isMaskedArray(value):
        raise TypeError("Unsupported masked NumPy array")
    if not isinstance(value, np.ndarray):
        raise TypeError("Unsupported NumPy array type: %s" % type(value).__name__)
    dtype = value.dtype
    if dtype.fields is not None or dtype.subdtype is not None:
        raise TypeError("Unsupported structured or subarray NumPy dtype")
    if dtype.hasobject or dtype.kind == "V":
        raise TypeError("Unsupported NumPy array dtype: %s" % dtype)
    array = np.ascontiguousarray(value)
    return {
        _TYPED_MARKER: "numpy_array",
        "dtype": array.dtype.str,
        "shape": list(array.shape),
        "data": base64.b64encode(array.tobytes(order="C")).decode("ascii"),
    }


def _decode_numpy_array(encoded):
    try:
        dtype_text = encoded["dtype"]
        shape = encoded["shape"]
        data_text = encoded["data"]
    except KeyError as exc:
        raise ValueError("Malformed NumPy array representation") from exc
    if not isinstance(dtype_text, str) or not isinstance(data_text, str):
        raise ValueError("Malformed NumPy array representation")
    if not isinstance(shape, (list, tuple)):
        raise ValueError("Malformed NumPy array shape representation")

    validated_shape = []
    for dimension in shape:
        if isinstance(dimension, bool) or not isinstance(dimension, int):
            raise ValueError("Malformed NumPy array dimension")
        if dimension < 0:
            raise ValueError("Malformed NumPy array shape: negative dimensions are not supported")
        validated_shape.append(dimension)
    shape = tuple(validated_shape)

    dtype = _validate_numpy_dtype(dtype_text, "array")
    try:
        raw = base64.b64decode(data_text, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ValueError("Malformed NumPy array base64 payload") from exc

    element_count = math.prod(shape)
    expected_length = element_count * dtype.itemsize
    if len(raw) != expected_length:
        raise ValueError(
            "Malformed NumPy array payload: expected %d bytes, received %d" % (expected_length, len(raw))
        )
    try:
        return np.frombuffer(raw, dtype=dtype).reshape(shape).copy()
    except (TypeError, ValueError) as exc:
        raise ValueError("Malformed NumPy array representation") from exc


def _encode_typed(value):
    """Encode supported Python, NumPy and Pandas objects into typed JSON-safe structures."""
    if value is None:
        return {_TYPED_MARKER: "none"}
    if value is pd.NA:
        return {_TYPED_MARKER: "pandas_na"}
    if value is pd.NaT:
        return {_TYPED_MARKER: "pandas_nat"}

    if isinstance(value, pd.MultiIndex):
        codes = np.asarray(value.codes, dtype=np.int64)
        return {
            _TYPED_MARKER: "pandas_multiindex",
            "levels": [_encode_typed(level) for level in value.levels],
            "codes": [_encode_typed(codes[row]) for row in range(codes.shape[0])],
            "names": [_encode_typed(name) for name in value.names],
        }

    if isinstance(value, pd.DatetimeIndex):
        dtype_text = str(value.dtype)
        unit, _ = _parse_datetime_dtype(dtype_text, error_cls=TypeError)
        return {
            _TYPED_MARKER: "pandas_datetimeindex",
            "dtype": dtype_text,
            "resolution": unit,
            "timezone": _encode_timezone(value.tz),
            "name": _encode_typed(value.name),
            "values": [_encode_typed(item) for item in value.tolist()],
        }

    if isinstance(value, pd.Index):
        return {
            _TYPED_MARKER: "pandas_index",
            "dtype": str(value.dtype),
            "name": _encode_typed(value.name),
            "values": [_encode_typed(item) for item in value.tolist()],
        }

    if isinstance(value, pd.Series):
        encoded_series = _encode_series_or_column(value)
        encoded_series[_TYPED_MARKER] = "pandas_series"
        encoded_series["index"] = _encode_typed(value.index)
        encoded_series["name"] = _encode_typed(value.name)
        return encoded_series

    if isinstance(value, pd.DataFrame):
        columns = [
            _encode_series_or_column(value.iloc[:, position])
            for position in range(value.shape[1])
        ]
        return {
            _TYPED_MARKER: "pandas_dataframe",
            "index": _encode_typed(value.index),
            "columns": _encode_typed(value.columns),
            "data": columns,
        }

    if isinstance(value, pd.Timestamp):
        tz = value.tzinfo
        wall_value = value.tz_localize(None) if tz is not None else value
        offset = value.utcoffset() if tz is not None else None
        return {
            _TYPED_MARKER: "pandas_timestamp",
            "value": wall_value.isoformat(),
            "unit": value.unit,
            "timezone": _encode_timezone(tz),
            "fold": int(getattr(value, "fold", 0)),
            "offset_seconds": int(offset.total_seconds()) if offset is not None else None,
        }

    if isinstance(value, datetime.datetime):
        tz = value.tzinfo
        wall_value = value.replace(tzinfo=None)
        offset = value.utcoffset() if tz is not None else None
        return {
            _TYPED_MARKER: "datetime",
            "value": wall_value.isoformat(),
            "timezone": _encode_timezone(tz),
            "fold": int(getattr(value, "fold", 0)),
            "offset_seconds": int(offset.total_seconds()) if offset is not None else None,
        }

    if isinstance(value, datetime.date):
        return {_TYPED_MARKER: "date", "value": value.isoformat()}

    if isinstance(value, datetime.timedelta):
        return {
            _TYPED_MARKER: "timedelta",
            "days": value.days,
            "seconds": value.seconds,
            "microseconds": value.microseconds,
        }

    if isinstance(value, np.ndarray):
        return _encode_numpy_array(value)

    if isinstance(value, (np.bool_, np.integer, np.floating)):
        return _encode_numpy_scalar(value)

    if isinstance(value, bool):
        return {_TYPED_MARKER: "bool", "value": value}

    if isinstance(value, int):
        return {_TYPED_MARKER: "int", "value": str(value)}

    if isinstance(value, float):
        if math.isnan(value):
            text = "nan"
        elif math.isinf(value):
            text = "-inf" if value < 0 else "inf"
        else:
            text = value.hex()
        return {_TYPED_MARKER: "float", "value": text}

    if isinstance(value, str):
        return {_TYPED_MARKER: "str", "value": value}

    if isinstance(value, list):
        return {_TYPED_MARKER: "list", "items": [_encode_typed(item) for item in value]}

    if isinstance(value, tuple):
        return {_TYPED_MARKER: "tuple", "items": [_encode_typed(item) for item in value]}

    if isinstance(value, dict):
        encoded_items = []
        for key, item in value.items():
            _validate_dictionary_key(key)
            encoded_items.append({"key": _encode_typed(key), "value": _encode_typed(item)})
        return {_TYPED_MARKER: "dict", "items": encoded_items}

    raise TypeError("Unsupported workspace value type: %s" % type(value).__name__)


def _decode_typed(encoded):
    """Decode a shared typed representation into a supported Python, NumPy or Pandas object."""
    if not isinstance(encoded, dict) or _TYPED_MARKER not in encoded:
        raise ValueError("Malformed typed representation: missing type identifier")

    type_name = encoded[_TYPED_MARKER]

    if type_name == "none":
        return None
    if type_name == "pandas_na":
        return pd.NA
    if type_name == "pandas_nat":
        return pd.NaT

    if type_name == "bool":
        value = encoded.get("value")
        if not isinstance(value, bool):
            raise ValueError("Malformed boolean typed representation")
        return value

    if type_name == "int":
        try:
            return int(encoded["value"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("Malformed integer typed representation") from exc

    if type_name == "float":
        try:
            text = encoded["value"]
        except KeyError as exc:
            raise ValueError("Malformed float typed representation") from exc
        if text == "nan":
            return float("nan")
        if text == "inf":
            return float("inf")
        if text == "-inf":
            return float("-inf")
        try:
            return float.fromhex(text)
        except (TypeError, ValueError) as exc:
            raise ValueError("Malformed float typed representation") from exc

    if type_name == "str":
        if not isinstance(encoded.get("value"), str):
            raise ValueError("Malformed string typed representation")
        return encoded["value"]

    if type_name == "list":
        items = encoded.get("items")
        if not isinstance(items, list):
            raise ValueError("Malformed list typed representation")
        return [_decode_typed(item) for item in items]

    if type_name == "tuple":
        items = encoded.get("items")
        if not isinstance(items, list):
            raise ValueError("Malformed tuple typed representation")
        return tuple(_decode_typed(item) for item in items)

    if type_name == "dict":
        items = encoded.get("items")
        if not isinstance(items, list):
            raise ValueError("Malformed dictionary typed representation")
        decoded = {}
        for item in items:
            if not isinstance(item, dict) or "key" not in item or "value" not in item:
                raise ValueError("Malformed dictionary item typed representation")
            key = _decode_dictionary_key(item["key"])
            decoded[key] = _decode_typed(item["value"])
        return decoded

    if type_name == "numpy_scalar":
        return _decode_numpy_scalar(encoded)

    if type_name == "numpy_array":
        return _decode_numpy_array(encoded)

    if type_name == "datetime":
        try:
            value_text = encoded["value"]
            if not isinstance(value_text, str):
                raise ValueError("Malformed datetime value")
            wall_value = datetime.datetime.fromisoformat(value_text)
            if wall_value.tzinfo is not None:
                raise ValueError("Malformed datetime wall value")
            fold = _validate_fold(encoded.get("fold", 0), "datetime")
            offset_seconds = _validate_offset_seconds(encoded.get("offset_seconds"), "datetime")
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("Malformed datetime typed representation") from exc
        try:
            tz = _decode_timezone(encoded.get("timezone", {"kind": "none"}))
        except ValueError as exc:
            raise ValueError("Invalid timezone typed representation") from exc
        if tz is None:
            if offset_seconds is not None:
                raise ValueError("Naive datetime cannot specify UTC offset")
            return wall_value
        return _localize_datetime(wall_value, tz, fold=fold, offset_seconds=offset_seconds)

    if type_name == "date":
        try:
            return datetime.date.fromisoformat(encoded["value"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("Malformed date typed representation") from exc

    if type_name == "timedelta":
        try:
            return datetime.timedelta(
                days=encoded["days"],
                seconds=encoded["seconds"],
                microseconds=encoded["microseconds"],
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("Malformed timedelta typed representation") from exc

    if type_name == "pandas_timestamp":
        try:
            value_text = encoded["value"]
            if not isinstance(value_text, str):
                raise ValueError("Malformed Pandas Timestamp value")
            wall_value = pd.Timestamp(value_text)
            if wall_value is pd.NaT or wall_value.tzinfo is not None:
                raise ValueError("Malformed Pandas Timestamp wall value")
            unit = encoded.get("unit")
            if unit is not None:
                if not isinstance(unit, str) or unit not in ("s", "ms", "us", "ns"):
                    raise ValueError("Malformed Pandas Timestamp unit")
                wall_value = wall_value.as_unit(unit)
            tz = _decode_timezone(encoded.get("timezone", {"kind": "none"}))
            fold = _validate_fold(encoded.get("fold", 0), "Pandas Timestamp")
            offset_seconds = _validate_offset_seconds(encoded.get("offset_seconds"), "Pandas Timestamp")
        except (KeyError, TypeError, ValueError, OverflowError) as exc:
            raise ValueError("Malformed Pandas Timestamp typed representation") from exc
        if tz is None:
            if offset_seconds is not None:
                raise ValueError("Naive Pandas Timestamp cannot specify UTC offset")
            return wall_value
        return _localize_pandas_timestamp(wall_value, tz, fold=fold, offset_seconds=offset_seconds)

    if type_name == "pandas_datetimeindex":
        try:
            dtype = encoded["dtype"]
            resolution = encoded.get("resolution")
            name = _decode_typed(encoded["name"])
            tz = _decode_timezone(encoded.get("timezone", {"kind": "none"}))
            raw_values = encoded["values"]
            if not isinstance(raw_values, list):
                raise ValueError("Malformed Pandas DatetimeIndex values list")
            values = [_decode_typed(item) for item in raw_values]
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("Malformed Pandas DatetimeIndex typed representation") from exc
        target_dtype = _resolve_datetime_dtype(dtype, tz, expected_unit=resolution)
        try:
            if tz is None:
                reconstructed_values = _coerce_naive_datetime_values(values)
                return pd.DatetimeIndex(reconstructed_values, dtype=target_dtype, name=name)
            timezone_values = _coerce_tz_datetime_values(values, tz)
            return pd.DatetimeIndex(timezone_values, dtype=target_dtype, name=name)
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError("Malformed Pandas DatetimeIndex values") from exc

    if type_name == "pandas_index":
        try:
            dtype = encoded["dtype"]
            name = _decode_typed(encoded["name"])
            values = [_decode_typed(item) for item in encoded["values"]]
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("Malformed Pandas Index typed representation") from exc
        try:
            if dtype == "datetime64[ns]" or dtype.startswith("datetime64"):
                return pd.DatetimeIndex(values, name=name)
            return pd.Index(values, dtype=dtype, name=name)
        except (TypeError, ValueError) as exc:
            raise ValueError("Malformed Pandas Index values") from exc

    if type_name == "pandas_multiindex":
        try:
            levels = [_decode_typed(level) for level in encoded["levels"]]
            codes = [_decode_typed(code) for code in encoded["codes"]]
            names = [_decode_typed(name) for name in encoded["names"]]
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("Malformed Pandas MultiIndex typed representation") from exc
        try:
            code_array = np.asarray(codes, dtype=np.int64)
            if code_array.ndim == 1:
                code_array = code_array.reshape(len(names), -1)
            return pd.MultiIndex(levels=levels, codes=code_array, names=names)
        except (TypeError, ValueError) as exc:
            raise ValueError("Malformed Pandas MultiIndex values") from exc

    if type_name == "pandas_series":
        try:
            index = _decode_typed(encoded["index"])
            name = _decode_typed(encoded["name"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("Malformed Pandas Series typed representation") from exc
        try:
            values, target_dtype = _decode_series_or_column(encoded)
            return pd.Series(values, index=index, name=name, dtype=target_dtype)
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("Malformed Pandas Series values") from exc

    if type_name == "pandas_dataframe":
        try:
            index = _decode_typed(encoded["index"])
            columns = _decode_typed(encoded["columns"])
            column_representations = encoded["data"]
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("Malformed Pandas DataFrame typed representation") from exc
        if not isinstance(column_representations, list) or len(column_representations) != len(columns):
            raise ValueError("Malformed Pandas DataFrame column count")

        frame = pd.DataFrame(index=index)
        for position, column_repr in enumerate(column_representations):
            try:
                if not isinstance(column_repr, dict):
                    raise ValueError("Malformed Pandas DataFrame column")
                values, target_dtype = _decode_series_or_column(column_repr)
                column_array = values if isinstance(values, pd.Categorical) else pd.Series(values, dtype=target_dtype).array
                frame.insert(position, columns[position], column_array, allow_duplicates=True)
            except (KeyError, TypeError, ValueError) as exc:
                raise ValueError("Malformed Pandas DataFrame column representation") from exc
        frame.index = index
        frame.columns = columns
        return frame

    raise ValueError("Unsupported typed representation identifier: %s" % type_name)

# -----------------------------
# Internal Helpers
# -----------------------------
def _deserialize_data_json(data_dict):
    """Reconstruct Pandas objects from legacy JSON v1.0 serialized form."""
    if not isinstance(data_dict, dict):
        raise ValueError("Malformed legacy workspace data section")
    deserialized = {}
    for name, obj in data_dict.items():
        if not isinstance(obj, dict) or "__type__" not in obj or "value" not in obj:
            raise ValueError(f"Malformed legacy data entry for {name}")
        if obj["__type__"] == "DataFrame":
            deserialized[name] = pd.read_json(io.StringIO(obj["value"]), orient="split")
        elif obj["__type__"] == "Series":
            deserialized[name] = pd.read_json(io.StringIO(obj["value"]), orient="split", typ="series")
        else:
            raise ValueError(f"Unsupported type {obj['__type__']} for {name}")
    return deserialized


def _encode_workspace_section(section, section_name):
    if not isinstance(section, dict):
        raise TypeError(f"Workspace section '{section_name}' must be a dictionary")
    encoded = {}
    for key, value in section.items():
        if not isinstance(key, str):
            raise TypeError(f"Workspace section '{section_name}' keys must be strings, got {type(key).__name__}")
        encoded[key] = _encode_typed(value)
    return encoded


def _decode_workspace_section(section, section_name):
    if not isinstance(section, dict):
        raise ValueError(f"Malformed workspace section '{section_name}': expected dictionary")
    decoded = {}
    for key, encoded_value in section.items():
        if not isinstance(key, str):
            raise ValueError(f"Malformed workspace section '{section_name}': keys must be strings")
        decoded[key] = _decode_typed(encoded_value)
    return decoded


def _validate_workspace_count(count):
    if isinstance(count, bool) or not isinstance(count, int):
        raise TypeError("Workspace 'count' must be an integer")
    return count


def _atomic_write_text(filepath, text):
    abs_path = os.path.abspath(filepath)
    if os.path.isdir(abs_path):
        raise IsADirectoryError(f"Workspace destination is a directory: {filepath}")
    dest_dir = os.path.dirname(abs_path)
    if not os.path.isdir(dest_dir):
        raise FileNotFoundError(f"Workspace destination directory not found: {dest_dir}")

    fd, temp_path = tempfile.mkstemp(prefix=".sipy_workspace_", suffix=".tmp", dir=dest_dir)
    fd_owned = False
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            fd_owned = True
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp_path, abs_path)
    except BaseException:
        if not fd_owned:
            try:
                os.close(fd)
            except OSError:
                pass
        if os.path.exists(temp_path):
            try:
                os.remove(temp_path)
            except OSError:
                pass
        raise


def _load_workspace_json_v1(raw):
    count = raw.get("count", 0)
    if isinstance(count, bool) or not isinstance(count, int):
        raise ValueError("Malformed legacy workspace count")
    raw_environment = raw.get("environment", {})
    if not isinstance(raw_environment, dict):
        raise ValueError("Malformed legacy workspace environment section")
    environment = dict(raw_environment)
    for k in environment:
        if environment[k] == "True":
            environment[k] = True
        if environment[k] == "False":
            environment[k] = False

    history = raw.get("history", {})
    result = raw.get("result", {})
    timestamp = raw.get("timestamp", {})
    if not isinstance(history, dict) or not isinstance(result, dict) or not isinstance(timestamp, dict):
        raise ValueError("Malformed legacy workspace metadata sections")

    return {
        "count": count,
        "environment": environment,
        "history": dict(history),
        "data": _deserialize_data_json(raw.get("data", {})),
        "result": dict(result),
        "timestamp": dict(timestamp),
    }


def _load_workspace_json_v2(raw):
    required_fields = ("format", "version", "metadata") + _JSON_V2_SECTIONS
    missing = [field for field in required_fields if field not in raw]
    if missing:
        raise ValueError("Malformed workspace JSON: missing required fields: %s" % ", ".join(missing))

    metadata = raw["metadata"]
    if not isinstance(metadata, dict) or "count" not in metadata:
        raise ValueError("Malformed workspace JSON: missing metadata count")
    count = metadata["count"]
    if isinstance(count, bool) or not isinstance(count, int):
        raise ValueError("Malformed workspace JSON: metadata count must be an integer")

    workspace = {"count": count}
    for section_name in _JSON_V2_SECTIONS:
        workspace[section_name] = _decode_workspace_section(raw[section_name], section_name)
    return workspace


# -----------------------------
# JSON Save / Load
# -----------------------------
def save_workspace_json(filepath, workspace_dict):
    """Save workspace to JSON v2.0 file using atomic replacement."""
    if not isinstance(workspace_dict, dict):
        raise TypeError("Workspace payload must be a dictionary")

    path_str = os.fspath(filepath)
    if not path_str:
        raise ValueError("Workspace file path must not be empty")
    count = _validate_workspace_count(workspace_dict.get("count", 0))

    to_store = {
        "format": _JSON_FORMAT_ID,
        "version": _JSON_FORMAT_VERSION,
        "metadata": {"count": count},
    }
    for section_name in _JSON_V2_SECTIONS:
        to_store[section_name] = _encode_workspace_section(
            workspace_dict.get(section_name, {}),
            section_name,
        )

    payload_text = json.dumps(to_store, indent=2, allow_nan=False)
    _atomic_write_text(path_str, payload_text)


def load_workspace_json(filepath):
    """Load workspace from JSON file (supports v2.0 and legacy v1.0)."""
    path_str = os.fspath(filepath)
    if not path_str:
        raise ValueError("Workspace file path must not be empty")
    if not os.path.exists(path_str):
        raise FileNotFoundError(f"Workspace file not found: {path_str}")

    with open(path_str, "r", encoding="utf-8") as f:
        raw = json.load(f)

    if not isinstance(raw, dict):
        raise ValueError("Malformed workspace JSON: top-level value must be an object")

    if "format" in raw:
        format_id = raw["format"]
        if not isinstance(format_id, str):
            raise ValueError("Invalid workspace format identifier")
        if format_id == _JSON_FORMAT_ID:
            if "version" not in raw:
                raise ValueError("Malformed workspace JSON: missing required fields: version")
            doc_version = raw["version"]
            if doc_version != _JSON_FORMAT_VERSION:
                raise ValueError("Unsupported workspace format version: %r" % (doc_version,))
            return _load_workspace_json_v2(raw)
        if format_id.startswith("SiPy-Workspace-"):
            raise ValueError("Unsupported workspace format version: %s" % format_id)
        raise ValueError("Invalid workspace format identifier: %s" % format_id)

    if "version" not in raw:
        raise ValueError("Malformed workspace JSON: missing format and version identifiers")

    legacy_version = raw["version"]
    if legacy_version == _LEGACY_JSON_VERSION:
        return _load_workspace_json_v1(raw)
    raise ValueError("Unsupported workspace version: %r" % (legacy_version,))

# -----------------------------
# INI Save / Load
# -----------------------------
def _new_ini_parser():
    parser = configparser.ConfigParser(interpolation=None, strict=True)
    parser.optionxform = str
    return parser


def _load_workspace_ini_v1(parser):
    required_sections = ("meta",) + _JSON_V2_SECTIONS
    missing = [section for section in required_sections if section not in parser]
    if missing:
        raise ValueError("Malformed legacy workspace INI: missing sections: %s" % ", ".join(missing))

    count_text = parser["meta"].get("count", "0")
    if not re.fullmatch(r"[+-]?\d+", count_text):
        raise ValueError("Malformed legacy workspace INI count")
    count = int(count_text)

    data = {}
    for k, v in parser["data"].items():
        try:
            payload = json.loads(v)
            t = payload.get("__type__")
            if t == "series":
                data[k] = pd.Series(payload["data"])
            elif t == "dataframe":
                data[k] = pd.DataFrame(**payload["data"])
            else:
                data[k] = payload.get("data", v)
        except Exception:
            data[k] = v  # fallback: keep raw string

    environment = dict(parser["environment"])
    for k in environment:
        if environment[k] == "True":
            environment[k] = True
        if environment[k] == "False":
            environment[k] = False

    return {
        "count": count,
        "environment": environment,
        "history": dict(parser["history"]),
        "result": dict(parser["result"]),
        "timestamp": dict(parser["timestamp"]),
        "data": data,
    }


def _load_workspace_ini_v2(parser):
    missing_sections = [section for section in _JSON_V2_SECTIONS if section not in parser]
    if missing_sections:
        raise ValueError("Malformed workspace INI: missing sections: %s" % ", ".join(missing_sections))

    meta = parser["meta"]
    if "count" not in meta:
        raise ValueError("Malformed workspace INI: missing metadata count")
    count_text = meta["count"]
    if not re.fullmatch(r"[+-]?\d+", count_text):
        raise ValueError("Malformed workspace INI: metadata count must be an integer")
    count = int(count_text)

    workspace = {"count": count}
    for section_name in _JSON_V2_SECTIONS:
        section = parser[section_name]
        if "payload" not in section:
            raise ValueError("Malformed workspace INI: missing payload in [%s]" % section_name)
        payload_obj = json.loads(section["payload"])
        workspace[section_name] = _decode_workspace_section(payload_obj, section_name)
    return workspace


def save_workspace_ini(filepath, workspace_dict):
    """Save workspace to INI v2.0 file using atomic replacement."""
    if not isinstance(workspace_dict, dict):
        raise TypeError("Workspace payload must be a dictionary")

    path_str = os.fspath(filepath)
    if not path_str:
        raise ValueError("Workspace file path must not be empty")
    count = _validate_workspace_count(workspace_dict.get("count", 0))

    config = _new_ini_parser()
    config["meta"] = {
        "format": _JSON_FORMAT_ID,
        "version": _JSON_FORMAT_VERSION,
        "count": str(count),
    }

    for section_name in _JSON_V2_SECTIONS:
        encoded_section = _encode_workspace_section(
            workspace_dict.get(section_name, {}),
            section_name,
        )
        config[section_name] = {
            "payload": json.dumps(encoded_section, allow_nan=False),
        }

    buffer = io.StringIO()
    config.write(buffer)
    _atomic_write_text(path_str, buffer.getvalue())


def load_workspace_ini(filepath):
    """Load workspace from INI file (supports v2.0 and legacy v1.0)."""
    path_str = os.fspath(filepath)
    if not path_str:
        raise ValueError("Workspace file path must not be empty")
    if not os.path.exists(path_str):
        raise FileNotFoundError(f"Workspace file not found: {path_str}")

    parser = _new_ini_parser()
    try:
        with open(path_str, "r", encoding="utf-8") as f:
            parser.read_file(f, source=path_str)
    except configparser.Error as exc:
        raise ValueError(f"Malformed workspace INI: {exc}") from exc

    if "meta" not in parser:
        raise ValueError("Malformed workspace INI: missing [meta] section")

    meta = parser["meta"]
    if "format" in meta:
        format_id = meta["format"]
        if format_id == _JSON_FORMAT_ID:
            if "version" not in meta:
                raise ValueError("Malformed workspace INI: missing version in [meta]")
            doc_version = meta["version"]
            if doc_version != _JSON_FORMAT_VERSION:
                raise ValueError("Unsupported workspace format version: %r" % (doc_version,))
            return _load_workspace_ini_v2(parser)
        if format_id.startswith("SiPy-Workspace-"):
            raise ValueError("Unsupported workspace format version: %s" % format_id)
        raise ValueError("Invalid workspace format identifier: %s" % format_id)

    if "version" not in meta:
        raise ValueError("Malformed workspace INI: missing format and version in [meta]")

    legacy_version = meta["version"]
    if legacy_version == _LEGACY_JSON_VERSION:
        return _load_workspace_ini_v1(parser)
    raise ValueError("Unsupported workspace version: %r" % (legacy_version,))

def _encode_timezone(tz):
    if tz is None:
        return {"kind": "none"}

    timezone_key = getattr(tz, "key", None)
    if timezone_key:
        return {"kind": "zoneinfo", "key": str(timezone_key)}

    timezone_zone = getattr(tz, "zone", None)
    if timezone_zone:
        return {"kind": "pytz", "key": str(timezone_zone)}

    try:
        offset = tz.utcoffset(None)
    except (TypeError, ValueError, AttributeError) as exc:
        raise TypeError("Unsupported timezone representation") from exc
    if offset is None:
        raise TypeError("Unsupported timezone representation")

    name = None
    try:
        name = tz.tzname(None)
    except (TypeError, AttributeError, ValueError):
        pass
    return {
        "kind": "fixed",
        "offset_seconds": int(offset.total_seconds()),
        "name": str(name) if name else None,
    }


def _decode_timezone(encoded):
    if not isinstance(encoded, dict):
        raise ValueError("Malformed timezone representation")
    kind = encoded.get("kind")
    if kind == "none":
        return None

    if kind in ("zone", "zoneinfo"):
        key = encoded.get("key")
        if not isinstance(key, str) or not key:
            raise ValueError("Malformed timezone zone key")
        try:
            return ZoneInfo(key)
        except (ZoneInfoNotFoundError, ValueError, TypeError) as exc:
            raise ValueError("Invalid timezone zone key: %s" % key) from exc

    if kind == "pytz":
        key = encoded.get("key")
        if not isinstance(key, str) or not key:
            raise ValueError("Malformed pytz timezone key")
        try:
            import pytz
            return pytz.timezone(key)
        except ImportError as exc:
            raise ValueError("pytz timezone is unavailable: %s" % key) from exc
        except Exception as exc:
            raise ValueError("Invalid pytz timezone key: %s" % key) from exc

    if kind == "fixed":
        offset_seconds = encoded.get("offset_seconds")
        name = encoded.get("name")
        if isinstance(offset_seconds, bool) or not isinstance(offset_seconds, int):
            raise ValueError("Malformed fixed timezone offset")
        if name is not None and not isinstance(name, str):
            raise ValueError("Malformed fixed timezone name")
        try:
            timezone = datetime.timezone(datetime.timedelta(seconds=offset_seconds))
            if name:
                timezone = datetime.timezone(timezone.utcoffset(None), name=name)
            return timezone
        except (OverflowError, ValueError) as exc:
            raise ValueError("Invalid fixed timezone offset") from exc
    raise ValueError("Unsupported timezone representation kind: %s" % kind)


def _is_pytz_timezone(tz):
    return hasattr(tz, "localize") and hasattr(tz, "zone")


def _validate_fold(fold, label):
    if isinstance(fold, bool) or not isinstance(fold, int) or fold not in (0, 1):
        raise ValueError("Malformed %s fold value" % label)
    return fold


def _validate_offset_seconds(offset_seconds, label):
    if offset_seconds is None:
        return None
    if isinstance(offset_seconds, bool) or not isinstance(offset_seconds, int):
        raise ValueError("Malformed %s UTC offset value" % label)
    return offset_seconds


def _parse_datetime_dtype(dtype_text, error_cls=ValueError):
    if not isinstance(dtype_text, str):
        raise error_cls("Invalid datetime dtype representation")
    match = re.match(r"^datetime64\[(s|ms|us|ns)(?:,(.+))?\]$", dtype_text)
    if not match:
        raise error_cls("Invalid or unsupported datetime dtype resolution: %s" % dtype_text)
    unit = match.group(1)
    tz_spec = match.group(2)
    if tz_spec is not None:
        tz_spec = tz_spec.strip()
        if not tz_spec:
            raise error_cls("Invalid datetime timezone specification in dtype: %s" % dtype_text)
    return unit, tz_spec


def _resolve_datetime_dtype(dtype_text, tz, expected_unit=None):
    unit, tz_spec = _parse_datetime_dtype(dtype_text, error_cls=ValueError)
    if expected_unit is not None and expected_unit != unit:
        raise ValueError("Datetime resolution does not match dtype representation")
    if tz_spec is None:
        if tz is not None:
            raise ValueError("Datetime dtype is timezone-naive but timezone is specified")
        return dtype_text
    if tz is None:
        raise ValueError("Datetime dtype specifies a timezone but timezone is none")
    try:
        canonical_dtype = pd.DatetimeTZDtype(unit=unit, tz=tz)
    except (TypeError, ValueError) as exc:
        raise ValueError("Invalid datetime timezone dtype") from exc
    if tz_spec != str(canonical_dtype.tz):
        raise ValueError("Datetime timezone does not match dtype representation")
    return canonical_dtype


def _coerce_naive_datetime_values(values):
    reconstructed = []
    for item in values:
        if item is pd.NaT:
            reconstructed.append(pd.NaT)
        elif isinstance(item, pd.Timestamp):
            if item.tzinfo is not None:
                raise ValueError("Timezone-naive datetime container cannot contain timezone-aware values")
            reconstructed.append(item)
        elif isinstance(item, datetime.datetime):
            if item.tzinfo is not None:
                raise ValueError("Timezone-naive datetime container cannot contain timezone-aware values")
            reconstructed.append(pd.Timestamp(item))
        elif isinstance(item, (datetime.date, str)):
            parsed = pd.Timestamp(item)
            if parsed is not pd.NaT and parsed.tzinfo is not None:
                raise ValueError("Timezone-naive datetime container cannot contain timezone-aware values")
            reconstructed.append(parsed)
        else:
            raise ValueError("Unsupported datetime value type: %s" % type(item).__name__)
    return reconstructed


def _coerce_tz_datetime_values(values, tz):
    timezone_values = []
    for item in values:
        if item is pd.NaT:
            timezone_values.append(pd.NaT)
        elif isinstance(item, pd.Timestamp):
            if item.tzinfo is not None:
                timezone_values.append(item.tz_convert(tz))
            else:
                timezone_values.append(_localize_pandas_timestamp(item, tz))
        elif isinstance(item, datetime.datetime):
            if item.tzinfo is not None:
                timezone_values.append(pd.Timestamp(item).tz_convert(tz))
            else:
                timezone_values.append(_localize_pandas_timestamp(pd.Timestamp(item), tz))
        elif isinstance(item, (datetime.date, str)):
            parsed = pd.Timestamp(item)
            if parsed is pd.NaT:
                timezone_values.append(pd.NaT)
            elif parsed.tzinfo is not None:
                timezone_values.append(parsed.tz_convert(tz))
            else:
                timezone_values.append(_localize_pandas_timestamp(parsed, tz))
        else:
            raise ValueError("Unsupported timezone-aware datetime value type: %s" % type(item).__name__)
    return timezone_values


def _encode_series_or_column(series):
    if isinstance(series.dtype, pd.CategoricalDtype):
        return {
            "dtype": "category",
            "categories": _encode_typed(series.cat.categories),
            "ordered": bool(series.cat.ordered),
            "codes": _encode_typed(series.cat.codes.to_numpy(dtype=np.int64)),
        }
    if isinstance(series.dtype, pd.DatetimeTZDtype):
        return {
            "dtype": str(series.dtype),
            "unit": series.dtype.unit,
            "timezone": _encode_timezone(series.dtype.tz),
            "values": [_encode_typed(item) for item in series.tolist()],
        }
    return {
        "dtype": str(series.dtype),
        "values": [_encode_typed(item) for item in series.tolist()],
    }


def _decode_series_or_column(representation):
    dtype = representation["dtype"]
    if dtype == "category":
        categories = _decode_typed(representation["categories"])
        codes = _decode_typed(representation["codes"])
        categorical_dtype = pd.CategoricalDtype(categories=categories, ordered=bool(representation["ordered"]))
        return pd.Categorical.from_codes(codes, dtype=categorical_dtype), "category"
    if not isinstance(dtype, str):
        raise ValueError("Invalid Series/column dtype representation")
    raw_values = representation["values"]
    if not isinstance(raw_values, list):
        raise ValueError("Malformed Series/column values list")
    values = [_decode_typed(item) for item in raw_values]
    if dtype.startswith("datetime64["):
        tz = _decode_timezone(representation.get("timezone", {"kind": "none"}))
        target_dtype = _resolve_datetime_dtype(dtype, tz, expected_unit=representation.get("unit"))
        if tz is None:
            return _coerce_naive_datetime_values(values), target_dtype
        return _coerce_tz_datetime_values(values, tz), target_dtype
    if "timezone" in representation:
        raise ValueError("Non-datetime dtype cannot specify timezone")
    return values, dtype


def _localize_datetime(wall_value, tz, fold=0, offset_seconds=None):
    wall_naive = wall_value.replace(tzinfo=None)
    if _is_pytz_timezone(tz):
        try:
            localized = tz.localize(wall_naive, is_dst=None)
        except Exception as exc:
            if exc.__class__.__name__ != "AmbiguousTimeError":
                raise ValueError("Unable to localize datetime with pytz timezone") from exc
            try:
                first = tz.localize(wall_naive, is_dst=True)
                second = tz.localize(wall_naive, is_dst=False)
            except Exception as inner_exc:
                raise ValueError("Unable to localize datetime with pytz timezone") from inner_exc
            if offset_seconds is not None:
                for candidate in (first, second):
                    offset = candidate.utcoffset()
                    if offset is not None and int(offset.total_seconds()) == offset_seconds:
                        return candidate
                raise ValueError("Datetime UTC offset does not match pytz timezone")
            return first if fold == 0 else second
        if offset_seconds is not None:
            offset = localized.utcoffset()
            if offset is None or int(offset.total_seconds()) != offset_seconds:
                raise ValueError("Datetime UTC offset does not match pytz timezone")
        return localized

    localized = wall_naive.replace(tzinfo=tz, fold=fold)
    if offset_seconds is not None:
        offset = localized.utcoffset()
        if offset is None or int(offset.total_seconds()) != offset_seconds:
            raise ValueError("Datetime UTC offset does not match timezone")
    return localized


def _localize_pandas_timestamp(wall_value, tz, fold=0, offset_seconds=None):
    try:
        localized = wall_value.tz_localize(tz, ambiguous="raise")
    except Exception as exc:
        try:
            first = wall_value.tz_localize(tz, ambiguous=True)
            second = wall_value.tz_localize(tz, ambiguous=False)
        except Exception:
            raise ValueError("Malformed Pandas Timestamp timezone") from exc

        # Confirm ambiguity by checking that both candidates map back to the
        # original wall time and have different UTC offsets. This handles
        # Pandas versions that report ambiguous times as ValueError while
        # keeping nonexistent times and other failures on the error path.
        try:
            first_wall = first.tz_convert("UTC").tz_convert(tz).tz_localize(None)
            second_wall = second.tz_convert("UTC").tz_convert(tz).tz_localize(None)
            first_offset = first.utcoffset()
            second_offset = second.utcoffset()
        except Exception:
            raise ValueError("Malformed Pandas Timestamp timezone") from exc
        if (
            first_wall != wall_value
            or second_wall != wall_value
            or first_offset is None
            or second_offset is None
            or first_offset == second_offset
        ):
            raise ValueError("Malformed Pandas Timestamp timezone") from exc

        if offset_seconds is not None:
            for candidate in (first, second):
                offset = candidate.utcoffset()
                if offset is not None and int(offset.total_seconds()) == offset_seconds:
                    return candidate
            raise ValueError("Pandas Timestamp UTC offset does not match timezone")
        return first if fold == 0 else second
    if offset_seconds is not None:
        offset = localized.utcoffset()
        if offset is None or int(offset.total_seconds()) != offset_seconds:
            raise ValueError("Pandas Timestamp UTC offset does not match timezone")
    return localized


def _validate_dictionary_key(key):
    if key is None or isinstance(key, (bool, int, float, str)):
        return
    if isinstance(key, tuple):
        for element in key:
            _validate_dictionary_key(element)
        return
    raise TypeError("Unsupported dictionary key type: %s" % type(key).__name__)


def _decode_dictionary_key(encoded):
    key = _decode_typed(encoded)
    if isinstance(key, tuple):
        for element in key:
            if not isinstance(element, (type(None), bool, int, float, str, tuple)):
                raise ValueError("Unsupported dictionary tuple key element type")
        try:
            hash(key)
        except TypeError as exc:
            raise ValueError("Dictionary tuple key is not hashable") from exc
        return key
    if not isinstance(key, (type(None), bool, int, float, str)):
        raise ValueError("Unsupported dictionary key type in typed representation")
    try:
        hash(key)
    except TypeError as exc:
        raise ValueError("Dictionary key is not hashable") from exc
    return key
