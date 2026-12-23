"""Structured analytical result envelope (P17-03, schema 1.0).

Common contract for Python, R and Julia results. Envelopes are
JSON-compatible dicts; the Python wrapper owns identity fields.
Non-finite numbers become None with a metadata warning; unsupported
objects are represented explicitly, never silently stringified.
Validation returns a copy and never mutates its input.
"""
import copy
import json
import math

import pandas as pd

SCHEMA_VERSION = "1.0"
LANGUAGES = ("python", "r", "julia")
STATUSES = ("ok", "error", "partial")


def _is_missing(value):
    """Scalar missing check; containers are never ambiguous here."""
    if isinstance(value, (list, tuple, dict)):
        return False
    try:
        result = pd.isna(value)
    except Exception:
        return False
    # pd.isna may return numpy.bool_; only scalar results count.
    return isinstance(result, bool) and result or (
        type(result).__name__ == "bool_" and bool(result))


def _convert(value, warnings, path):
    """Convert a value to JSON-compatible primitives (new objects).

    Missing values are detected before datetime conversion.
    Dictionary keys must already be strings.
    """
    if value is None or isinstance(value, (str, bool)):
        return value
    if isinstance(value, float):
        pass  # handled below, with warning
    elif _is_missing(value):
        return None
    if isinstance(value, int):
        return int(value)
    if isinstance(value, float):
        if math.isfinite(value):
            return float(value)
        warnings.append("%s: non-finite value converted to null" % path)
        return None
    if isinstance(value, dict):
        converted = {}
        for key, item in value.items():
            if not isinstance(key, str):
                raise ValueError(
                    "%s: dictionary keys must be strings, got %s"
                    % (path, type(key).__name__))
            converted[key] = _convert(
                item, warnings, "%s.%s" % (path, key))
        return converted
    if isinstance(value, (list, tuple)):
        return [_convert(item, warnings, "%s[%d]" % (path, index))
                for index, item in enumerate(value)]
    if hasattr(value, "isoformat"):
        try:
            return value.isoformat()
        except Exception:
            pass
    item = getattr(value, "item", None)
    if callable(item):
        try:
            return _convert(item(), warnings, path)
        except Exception:
            pass
    return {"unsupported": True, "type": type(value).__name__}


def _convert_cell(value, warnings, path):
    """Strict recursive table-cell conversion (R01)."""
    if value is None or isinstance(value, (str, bool)):
        return value
    if isinstance(value, float):
        pass  # handled below, with warning
    elif _is_missing(value):
        return None
    if isinstance(value, int):
        return int(value)
    if isinstance(value, float):
        if math.isfinite(value):
            return float(value)
        warnings.append("%s: non-finite value converted to null" % path)
        return None
    if isinstance(value, (list, tuple)):
        return [_convert_cell(item, warnings, "%s[%d]" % (path, index))
                for index, item in enumerate(value)]
    if hasattr(value, "isoformat"):
        try:
            return value.isoformat()
        except Exception:
            pass
    item = getattr(value, "item", None)
    if callable(item):
        try:
            return _convert_cell(item(), warnings, path)
        except Exception:
            pass
    raise ValueError(
        "%s must be a JSON primitive (got %s)"
        % (path, type(value).__name__))


def _validate_table(table, index, warnings):
    path = "tables[%d]" % index
    if not isinstance(table, dict):
        raise ValueError("%s must be a dictionary" % path)
    name = table.get("name")
    if not isinstance(name, str) or not name:
        raise ValueError("%s.name must be a non-empty string" % path)
    columns = table.get("columns")
    if not isinstance(columns, list) or not all(
            isinstance(column, str) for column in columns):
        raise ValueError("%s.columns must be a list of strings" % path)
    rows = table.get("rows")
    if not isinstance(rows, list):
        raise ValueError("%s.rows must be a list" % path)
    converted_rows = []
    for row_index, row in enumerate(rows):
        if not isinstance(row, (list, tuple)) or len(row) != len(columns):
            raise ValueError(
                "%s.rows[%d] must have exactly %d elements"
                % (path, row_index, len(columns)))
        converted = []
        for cell_index, cell in enumerate(row):
            converted.append(_convert_cell(
                cell, warnings,
                "%s (%s).rows[%d].%s" % (
                    path, name, row_index, columns[cell_index])))
        converted_rows.append(converted)
    result = {"name": name, "columns": list(columns),
              "rows": converted_rows}
    for key, value in table.items():
        if not isinstance(key, str):
            raise ValueError(
                "%s: dictionary keys must be strings, got %s"
                % (path, type(key).__name__))
        if key == "warnings":
            if not isinstance(value, list) or not all(
                    isinstance(item, str) for item in value):
                raise ValueError(
                    "%s.warnings must be a list of strings" % path)
            warnings.extend(value)
        elif key not in result:
            result[key] = _convert(value, warnings, "%s.%s" % (path, key))
    return result


def _validate_figure(figure, index, warnings):
    path = "figures[%d]" % index
    if not isinstance(figure, dict):
        raise ValueError("%s must be a dictionary" % path)
    for field in ("name", "path", "format"):
        if not isinstance(figure.get(field), str) or not figure[field]:
            raise ValueError(
                "%s.%s must be a non-empty string" % (path, field))
    return _convert(figure, warnings, path)


def validate_envelope(envelope):
    """Validate an envelope and return a validated copy.

    Unknown extra fields are preserved when JSON-compatible.
    Raises ValueError with a field-specific message. The input is
    never mutated.
    """
    if not isinstance(envelope, dict):
        raise ValueError("envelope must be a dictionary")
    warnings = []
    if envelope.get("schema_version") != SCHEMA_VERSION:
        raise ValueError(
            "schema_version must be %r" % SCHEMA_VERSION)
    if envelope.get("language") not in LANGUAGES:
        raise ValueError("language must be one of: %s"
                         % ", ".join(LANGUAGES))
    operation = envelope.get("operation")
    if not isinstance(operation, str) or not operation:
        raise ValueError("operation must be a non-empty string")
    if envelope.get("status") not in STATUSES:
        raise ValueError("status must be one of: %s"
                         % ", ".join(STATUSES))
    summary = envelope.get("summary", {})
    if not isinstance(summary, dict):
        raise ValueError("summary must be a dictionary")
    tables = envelope.get("tables", [])
    if not isinstance(tables, list):
        raise ValueError("tables must be a list")
    figures = envelope.get("figures", [])
    if not isinstance(figures, list):
        raise ValueError("figures must be a list")
    stdout = envelope.get("stdout", "")
    stderr = envelope.get("stderr", "")
    if not isinstance(stdout, str):
        raise ValueError("stdout must be a string")
    if not isinstance(stderr, str):
        raise ValueError("stderr must be a string")
    error = envelope.get("error")
    if error is not None:
        if not isinstance(error, dict):
            raise ValueError("error must be a dictionary or None")
        for field in ("type", "message"):
            if not isinstance(error.get(field), str):
                raise ValueError("error.%s must be a string" % field)
        returncode = error.get("returncode")
        if returncode is not None and (
                isinstance(returncode, bool)
                or not isinstance(returncode, int)):
            raise ValueError("error.returncode must be an integer or None")
    metadata = envelope.get("metadata", {})
    if not isinstance(metadata, dict):
        raise ValueError("metadata must be a dictionary")

    result = {
        "schema_version": SCHEMA_VERSION,
        "language": envelope["language"],
        "operation": operation,
        "status": envelope["status"],
        "summary": _convert(summary, warnings, "summary"),
        "tables": [_validate_table(table, index, warnings)
                   for index, table in enumerate(tables)],
        "figures": [_validate_figure(figure, index, warnings)
                    for index, figure in enumerate(figures)],
        "stdout": stdout,
        "stderr": stderr,
        "error": (_convert(error, warnings, "error")
                  if error is not None else None),
        "metadata": _convert(metadata, warnings, "metadata"),
    }
    for key, value in envelope.items():
        if not isinstance(key, str):
            raise ValueError(
                "envelope: dictionary keys must be strings, got %s"
                % type(key).__name__)
        if key not in result:
            result[key] = _convert(value, warnings, key)
    if warnings:
        existing = result["metadata"].get("warnings")
        if not isinstance(existing, list):
            existing = []
        result["metadata"]["warnings"] = existing + sorted(warnings)
    return result


def make_envelope(language, operation, summary=None, tables=None,
                  figures=None, stdout="", stderr="", status="ok",
                  error=None, metadata=None):
    """Create a validated schema-1.0 result envelope.

    The result holds no mutable references to caller-owned nested
    structures.
    """
    return validate_envelope({
        "schema_version": SCHEMA_VERSION,
        "language": language,
        "operation": operation,
        "status": status,
        "summary": {} if summary is None else summary,
        "tables": [] if tables is None else tables,
        "figures": [] if figures is None else figures,
        "stdout": stdout,
        "stderr": stderr,
        "error": error,
        "metadata": {} if metadata is None else metadata,
    })


def table_from_dataframe(name, df):
    """Convert a DataFrame to an envelope table, preserving order.

    Column names must be strings. Missing and non-finite cell values
    are converted to None, with warnings generated for non-finite
    values; list cells such as Pingouin confidence intervals are kept
    as primitive lists. Unsupported table-cell objects raise
    ValueError.
    """
    if not isinstance(name, str) or not name:
        raise ValueError("table name must be a non-empty string")
    if not isinstance(df, pd.DataFrame):
        raise TypeError("Expected a pandas DataFrame, got %s"
                        % type(df).__name__)
    columns = list(df.columns)
    if not all(isinstance(column, str) for column in columns):
        raise ValueError("DataFrame column names must be strings")
    warnings = []
    rows = [[_convert_cell(value, warnings, "%s.%s" % (name, column))
             for column, value in zip(columns, row)]
            for row in df.itertuples(index=False, name=None)]
    table = {"name": name, "columns": columns, "rows": rows}
    validated = _validate_table(table, 0, warnings)
    if warnings:
        validated["warnings"] = sorted(warnings)
    return validated


def has_meaningful_content(envelope):
    """Whether an envelope/fragment carries analytical content.

    Meaningful means a non-empty summary, at least one valid table,
    or at least one figure reference; metadata alone never counts
    (P17-03 R08).
    """
    if not isinstance(envelope, dict):
        return False
    return bool(envelope.get("summary") or envelope.get("tables")
                or envelope.get("figures"))


def render_text(envelope):
    """Render an envelope as human-readable text.

    Captured stdout is returned verbatim when present; otherwise
    summary and tables are formatted. Rendering never modifies the
    envelope.
    """
    validated = validate_envelope(envelope)
    if validated["stdout"]:
        return validated["stdout"]
    lines = []
    for key, value in validated["summary"].items():
        lines.append("%s: %s" % (key, value))
    for table in validated["tables"]:
        lines.append(table["name"])
        lines.append(", ".join(table["columns"]))
        for row in table["rows"]:
            lines.append(", ".join("" if value is None else str(value)
                                   for value in row))
    if validated["error"]:
        lines.append("Error (%s): %s" % (
            validated["error"]["type"], validated["error"]["message"]))
    return "\n".join(lines)


def to_json(envelope):
    """Serialise a validated envelope to a JSON string."""
    return json.dumps(validate_envelope(envelope),
                      ensure_ascii=False, allow_nan=False,
                      sort_keys=True)
