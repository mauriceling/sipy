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
import json
import math
import os
import re
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import numpy as np
import pandas as pd

version = "SiPy-Workspace-1.0"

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
        resolution_match = re.match(r"^datetime64\[(s|ms|us|ns)(?:,.+)?\]$", dtype_text)
        if not resolution_match:
            raise TypeError("Unsupported DatetimeIndex dtype resolution: %s" % dtype_text)
        return {
            _TYPED_MARKER: "pandas_datetimeindex",
            "dtype": dtype_text,
            "resolution": resolution_match.group(1),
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
        if isinstance(value.dtype, pd.CategoricalDtype):
            return {
                _TYPED_MARKER: "pandas_series",
                "dtype": "category",
                "categories": _encode_typed(value.cat.categories),
                "ordered": bool(value.cat.ordered),
                "codes": _encode_typed(value.cat.codes.to_numpy(dtype=np.int64)),
                "index": _encode_typed(value.index),
                "name": _encode_typed(value.name),
            }
        return {
            _TYPED_MARKER: "pandas_series",
            "dtype": str(value.dtype),
            "values": [_encode_typed(item) for item in value.tolist()],
            "index": _encode_typed(value.index),
            "name": _encode_typed(value.name),
        }

    if isinstance(value, pd.DataFrame):
        columns = []
        for position in range(value.shape[1]):
            column = value.iloc[:, position]
            if isinstance(column.dtype, pd.CategoricalDtype):
                columns.append({
                    "dtype": "category",
                    "categories": _encode_typed(column.cat.categories),
                    "ordered": bool(column.cat.ordered),
                    "codes": _encode_typed(column.cat.codes.to_numpy(dtype=np.int64)),
                })
            else:
                columns.append({
                    "dtype": str(column.dtype),
                    "values": [_encode_typed(item) for item in column.tolist()],
                })
        return {
            _TYPED_MARKER: "pandas_dataframe",
            "index": _encode_typed(value.index),
            "columns": _encode_typed(value.columns),
            "data": columns,
        }

    if isinstance(value, pd.Timestamp):
        tz = value.tzinfo
        wall_value = value.tz_localize(None) if tz is not None else value
        return {
            _TYPED_MARKER: "pandas_timestamp",
            "value": wall_value.isoformat(),
            "timezone": _encode_timezone(tz),
            "fold": int(getattr(value, "fold", 0)),
        }

    if isinstance(value, datetime.datetime):
        tz = value.tzinfo
        wall_value = value.replace(tzinfo=None)
        return {
            _TYPED_MARKER: "datetime",
            "value": wall_value.isoformat(),
            "timezone": _encode_timezone(tz),
            "fold": int(getattr(value, "fold", 0)),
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
            wall_value = datetime.datetime.fromisoformat(encoded["value"])
            fold = encoded.get("fold", 0)
            if isinstance(fold, bool) or not isinstance(fold, int) or fold not in (0, 1):
                raise ValueError("Malformed datetime fold value")
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("Malformed datetime typed representation") from exc
        try:
            tz = _decode_timezone(encoded.get("timezone", {"kind": "none"}))
        except ValueError as exc:
            raise ValueError("Invalid timezone typed representation") from exc
        if tz is not None:
            wall_value = _localize_datetime(wall_value, tz, fold)
        return wall_value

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
            wall_value = pd.Timestamp(encoded["value"])
            tz = _decode_timezone(encoded.get("timezone", {"kind": "none"}))
            fold = encoded.get("fold", 0)
            if isinstance(fold, bool) or not isinstance(fold, int) or fold not in (0, 1):
                raise ValueError("Malformed Pandas Timestamp fold value")
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("Malformed Pandas Timestamp typed representation") from exc
        if tz is None:
            return wall_value
        try:
            wall_datetime = wall_value.to_pydatetime(warn=False).replace(tzinfo=None, fold=fold)
            localized = _localize_datetime(wall_datetime, tz, fold)
            return pd.Timestamp(localized)
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError("Malformed Pandas Timestamp timezone") from exc

    if type_name == "pandas_datetimeindex":
        try:
            dtype = encoded["dtype"]
            resolution = encoded.get("resolution")
            name = _decode_typed(encoded["name"])
            tz = _decode_timezone(encoded.get("timezone", {"kind": "none"}))
            values = [_decode_typed(item) for item in encoded["values"]]
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("Malformed Pandas DatetimeIndex typed representation") from exc
        if not isinstance(dtype, str):
            raise ValueError("Invalid DatetimeIndex dtype representation")
        dtype_match = re.match(r"^datetime64\[(s|ms|us|ns)(?:,.+)?\]$", dtype)
        if not dtype_match:
            raise ValueError("Invalid or unsupported DatetimeIndex dtype resolution: %s" % dtype)
        if resolution is not None and resolution != dtype_match.group(1):
            raise ValueError("DatetimeIndex resolution does not match dtype representation")
        try:
            if tz is None:
                reconstructed_values = [pd.NaT if item is pd.NaT else pd.Timestamp(item) for item in values]
                return pd.DatetimeIndex(reconstructed_values, dtype=dtype, name=name)
            timezone_values = []
            for item in values:
                if item is pd.NaT:
                    timezone_values.append(pd.NaT)
                elif isinstance(item, pd.Timestamp):
                    timezone_values.append(item.tz_convert(tz) if item.tzinfo is not None else item.tz_localize(tz))
                else:
                    timezone_values.append(pd.Timestamp(item, tz=tz))
            canonical_dtype = pd.DatetimeTZDtype(unit=dtype_match.group(1), tz=tz)
            reconstructed = pd.DatetimeIndex(timezone_values, name=name)
            return reconstructed.as_unit(dtype_match.group(1))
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
            dtype = encoded["dtype"]
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("Malformed Pandas Series typed representation") from exc
        try:
            if dtype == "category":
                categories = _decode_typed(encoded["categories"])
                codes = _decode_typed(encoded["codes"])
                categorical_dtype = pd.CategoricalDtype(categories=categories, ordered=bool(encoded["ordered"]))
                values = pd.Categorical.from_codes(codes, dtype=categorical_dtype)
            else:
                values = [_decode_typed(item) for item in encoded["values"]]
            return pd.Series(values, index=index, name=name, dtype=dtype)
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
                dtype = column_repr["dtype"]
                if dtype == "category":
                    categories = _decode_typed(column_repr["categories"])
                    codes = _decode_typed(column_repr["codes"])
                    categorical_dtype = pd.CategoricalDtype(categories=categories, ordered=bool(column_repr["ordered"]))
                    values = pd.Categorical.from_codes(codes, dtype=categorical_dtype)
                else:
                    values = pd.Series(
                        [_decode_typed(item) for item in column_repr["values"]],
                        dtype=dtype,
                    ).array
                frame.insert(position, columns[position], values, allow_duplicates=True)
            except (KeyError, TypeError, ValueError) as exc:
                raise ValueError("Malformed Pandas DataFrame column representation") from exc
        frame.index = index
        frame.columns = columns
        return frame

    raise ValueError("Unsupported typed representation identifier: %s" % type_name)

# -----------------------------
# Internal Helpers
# -----------------------------
def _serialize_data_json(data_dict):
    """Convert Pandas objects into JSON-serializable form."""
    serialized = {}
    for name, obj in data_dict.items():
        if isinstance(obj, pd.DataFrame):
            serialized[name] = {
                "__type__": "DataFrame",
                "value": obj.to_json(orient="split")
            }
        elif isinstance(obj, pd.Series):
            serialized[name] = {
                "__type__": "Series",
                "value": obj.to_json(orient="split")
            }
        else:
            raise TypeError(f"Unsupported type {type(obj)} for {name}")
    return serialized

def _deserialize_data_json(data_dict):
    """Reconstruct Pandas objects from JSON-serialized form."""
    deserialized = {}
    for name, obj in data_dict.items():
        if obj["__type__"] == "DataFrame":
            deserialized[name] = pd.read_json(obj["value"], orient="split")
        elif obj["__type__"] == "Series":
            deserialized[name] = pd.read_json(obj["value"], orient="split", typ="series")
        else:
            raise ValueError(f"Unsupported type {obj['__type__']} for {name}")
    return deserialized


# -----------------------------
# JSON Save / Load
# -----------------------------
def save_workspace_json(filepath, workspace_dict):
    """Save workspace to JSON file (human-readable, cross-version safe)."""
    to_store = {
        "version": version,
        "count": workspace_dict.get("count", 0),
        "environment": workspace_dict.get("environment", {}),
        "history": workspace_dict.get("history", {}),
        "data": _serialize_data_json(workspace_dict.get("data", {})),
        "result": workspace_dict.get("result", {}),
        "timestamp": workspace_dict.get("timestamp", {})
    }

    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(to_store, f, indent=2)

def load_workspace_json(filepath):
    """Load workspace from JSON file."""
    if not os.path.exists(filepath):
        raise FileNotFoundError(f"Workspace file not found: {filepath}")

    with open(filepath, "r", encoding="utf-8") as f:
        raw = json.load(f)

    environment = raw.get("environment", {})
    for k in environment:
        if environment[k] == "True": environment[k] = True
        if environment[k] == "False": environment[k] = False

    workspace = {
        "count": raw.get("count", 0),
        "environment": environment,
        "history": raw.get("history", {}),
        "data": _deserialize_data_json(raw.get("data", {})),
        "result": raw.get("result", {}),
        "timestamp": raw.get("timestamp", {})
    }

    return workspace

# -----------------------------
# INI Save / Load
# -----------------------------
def save_workspace_ini(filepath, workspace_dict):
    config = configparser.ConfigParser()

    # Metadata
    config["meta"] = {
        "version": version,
        "count": str(workspace_dict.get("count", 0))
    }

    # Environment, history, result, timestamp — all strings
    config["environment"] = {k: str(v) for k, v in workspace_dict.get("environment", {}).items()}
    config["history"] = {k: str(v) for k, v in workspace_dict.get("history", {}).items()}
    config["result"] = {k: str(v) for k, v in workspace_dict.get("result", {}).items()}
    config["timestamp"] = {k: str(v) for k, v in workspace_dict.get("timestamp", {}).items()}

    # Data (Series + DataFrames → tagged JSON)
    config["data"] = {}
    for k, v in workspace_dict.get("data", {}).items():
        if isinstance(v, pd.Series):
            payload = {"__type__": "series", "data": v.to_dict()}
        elif isinstance(v, pd.DataFrame):
            payload = {"__type__": "dataframe", "data": v.to_dict(orient="split")}
        else:
            payload = {"__type__": "raw", "data": v}
        config["data"][k] = json.dumps(payload)

    # Write to disk
    with open(filepath, "w", encoding="utf-8") as f:
        config.write(f)


def load_workspace_ini(filepath):
    if not os.path.exists(filepath):
        raise FileNotFoundError(f"Workspace file not found: {filepath}")

    config = configparser.ConfigParser()
    config.read(filepath, encoding="utf-8")

    data = {}
    for k, v in config["data"].items():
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

    environment = dict(config["environment"])
    for k in environment:
        if environment[k] == "True": environment[k] = True
        if environment[k] == "False": environment[k] = False

    return {
        "count": int(config["meta"].get("count", 0)),
        "environment": environment,
        "history": dict(config["history"]),
        "result": dict(config["result"]),
        "timestamp": dict(config["timestamp"]),
        "data": data
    }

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


def _localize_datetime(wall_value, tz, fold=0):
    if _is_pytz_timezone(tz):
        try:
            return tz.localize(wall_value.replace(tzinfo=None), is_dst=None)
        except Exception:
            try:
                return tz.localize(wall_value.replace(tzinfo=None), is_dst=(fold == 1))
            except Exception as exc:
                raise ValueError("Unable to localize datetime with pytz timezone") from exc
    return wall_value.replace(tzinfo=tz, fold=fold)


def _validate_dictionary_key(key):
    if key is None or isinstance(key, (bool, int, float, str)):
        return
    if isinstance(key, tuple):
        for element in key:
            _validate_dictionary_key(element)
        return
    if isinstance(key, (datetime.datetime, datetime.date, datetime.timedelta, pd.Timestamp)):
        raise TypeError("Unsupported dictionary key type: %s" % type(key).__name__)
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
