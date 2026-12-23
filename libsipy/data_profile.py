"""Schema inspection and descriptive profiling for SiPy DataFrames.

Structured results use plain Python primitives (dict/list/str/int/
float/bool/None) and are JSON-serialisable. Missing means Pandas
``isna`` semantics. No type coercion is performed and no file I/O
happens in this module.
"""
import math

import pandas as pd
from pandas.api import types as ptypes


def _validate(df):
    if not isinstance(df, pd.DataFrame):
        raise TypeError("Expected a pandas DataFrame, got %s"
                        % type(df).__name__)
    return df


def _kind(series):
    if ptypes.is_bool_dtype(series):
        return "categorical"
    if ptypes.is_numeric_dtype(series):
        return "numeric"
    if ptypes.is_datetime64_any_dtype(series):
        return "datetime"
    if isinstance(series.dtype, pd.CategoricalDtype):
        return "categorical"
    if ptypes.is_string_dtype(series) or series.dtype == object:
        return "text"
    return "other"


def _label(column):
    return column if isinstance(column, str) else str(column)


def _pct(part, whole):
    return 100.0 * part / whole if whole else 0.0


def _finite(value):
    value = float(value)
    return value if math.isfinite(value) else None


def schema(df):
    """Return row/column counts and per-column schema information."""
    _validate(df)
    rows = len(df)
    columns = []
    for name in df.columns:
        series = df[name]
        if isinstance(series, pd.DataFrame):  # duplicate column labels
            series = series.iloc[:, 0]
        missing = int(series.isna().sum())
        columns.append({
            "name": _label(name),
            "dtype": str(series.dtype),
            "kind": _kind(series),
            "non_null": int(rows - missing),
            "missing": missing,
            "missing_pct": _pct(missing, rows),
            "memory_bytes": int(series.memory_usage(deep=True, index=False)),
        })
    index_bytes = int(df.index.memory_usage(deep=True))
    return {
        "rows": int(rows),
        "columns": int(len(df.columns)),
        "column_details": columns,
        "index_memory_bytes": index_bytes,
        "total_memory_bytes": int(df.memory_usage(deep=True).sum()),
    }


def missingness(df):
    """Return per-column and overall missing-value measurements."""
    _validate(df)
    rows = len(df)
    per_column = []
    total_missing = 0
    for name in df.columns:
        series = df[name]
        if isinstance(series, pd.DataFrame):
            series = series.iloc[:, 0]
        missing = int(series.isna().sum())
        total_missing += missing
        per_column.append({
            "name": _label(name),
            "missing": missing,
            "missing_pct": _pct(missing, rows),
        })
    total_cells = int(rows * len(df.columns))
    return {
        "columns": per_column,
        "missing_cells": int(total_missing),
        "total_cells": total_cells,
        "missing_pct": _pct(total_missing, total_cells),
    }


def _value_counts(series):
    """Exact counts of non-null values, or None if unhashable."""
    counts = {}
    for value in series[series.notna()]:
        try:
            hash(value)
        except TypeError:
            return None
        counts[value] = counts.get(value, 0) + 1
    return counts


def uniqueness(df):
    """Return distinct/singleton counts per column (non-null values)."""
    _validate(df)
    per_column = []
    for name in df.columns:
        series = df[name]
        if isinstance(series, pd.DataFrame):
            series = series.iloc[:, 0]
        non_null = int(series.notna().sum())
        counts = _value_counts(series)
        if counts is None:
            per_column.append({
                "name": _label(name),
                "non_null": non_null,
                "distinct": None,
                "singletons": None,
                "distinct_ratio": None,
                "unsupported": "unhashable values",
            })
            continue
        distinct = len(counts)
        per_column.append({
            "name": _label(name),
            "non_null": non_null,
            "distinct": int(distinct),
            "singletons": int(sum(1 for c in counts.values() if c == 1)),
            "distinct_ratio": (distinct / non_null) if non_null else None,
        })
    return {"columns": per_column}


def duplicates(df, subset=None, keep="first"):
    """Return duplicated-row counts under an explicit keep policy.

    ``duplicated_rows`` counts rows marked duplicated under ``keep``
    (first: later occurrences; last: earlier occurrences; none: every
    row in a duplicate group). ``rows_in_duplicate_groups`` is
    independent of ``keep``. Missing values compare equal, matching
    Pandas semantics.
    """
    _validate(df)
    if keep not in ("first", "last", "none"):
        raise ValueError("keep must be 'first', 'last' or 'none', got %r"
                         % (keep,))
    if subset is None:
        subset = list(df.columns)
    else:
        subset = list(subset)
        unknown = [c for c in subset if c not in df.columns]
        if unknown:
            raise ValueError("Unknown subset column(s): %s"
                             % ", ".join(str(c) for c in unknown))
    if not subset or len(df) == 0:
        return {
            "subset": [_label(c) for c in subset],
            "keep": keep,
            "duplicated_rows": 0,
            "rows_in_duplicate_groups": 0,
        }
    pandas_keep = False if keep == "none" else keep
    try:
        duplicated = int(
            df.duplicated(subset=subset, keep=pandas_keep).sum())
        in_groups = int(df.duplicated(subset=subset, keep=False).sum())
    except TypeError:
        return {
            "subset": [_label(c) for c in subset],
            "keep": keep,
            "duplicated_rows": None,
            "rows_in_duplicate_groups": None,
            "unsupported": "unhashable values",
        }
    return {
        "subset": [_label(c) for c in subset],
        "keep": keep,
        "duplicated_rows": duplicated,
        "rows_in_duplicate_groups": in_groups,
    }


def _primitive(value):
    if value is None or value is pd.NA:
        return None
    if isinstance(value, bool):
        return value
    if isinstance(value, int):
        return int(value)
    if isinstance(value, float):
        return _finite(value)
    if hasattr(value, "isoformat") and not isinstance(value, str):
        try:
            return value.isoformat()
        except Exception:
            return {"unsupported": True, "type": type(value).__name__}
    if isinstance(value, str):
        return value
    # numpy scalars and similar
    item = getattr(value, "item", None)
    if callable(item):
        try:
            return _primitive(item())
        except Exception:
            pass
    return {"unsupported": True, "type": type(value).__name__}


def describe_columns(df, top_n=5):
    """Return type-appropriate descriptive summaries per column."""
    _validate(df)
    if not isinstance(top_n, int) or isinstance(top_n, bool) or top_n < 0:
        raise ValueError("top_n must be a non-negative integer")
    per_column = []
    for name in df.columns:
        series = df[name]
        if isinstance(series, pd.DataFrame):
            series = series.iloc[:, 0]
        kind = _kind(series)
        non_null_series = series[series.notna()]
        count = int(len(non_null_series))
        entry = {"name": _label(name), "kind": kind, "count": count}
        if kind == "numeric":
            if count == 0:
                entry.update({key: None for key in (
                    "mean", "std", "min", "q1", "median", "q3", "max")})
            else:
                values = non_null_series.astype(float)
                entry.update({
                    "mean": _finite(values.mean()),
                    "std": _finite(values.std(ddof=1)) if count >= 2 else None,
                    "min": _finite(values.min()),
                    "q1": _finite(values.quantile(0.25)),
                    "median": _finite(values.median()),
                    "q3": _finite(values.quantile(0.75)),
                    "max": _finite(values.max()),
                })
        elif kind == "datetime":
            entry["missing"] = int(len(series) - count)
            entry["min"] = (_primitive(non_null_series.min())
                            if count else None)
            entry["max"] = (_primitive(non_null_series.max())
                            if count else None)
        else:
            counts = _value_counts(series)
            if counts is None:
                entry.update({
                    "distinct": None,
                    "top": None,
                    "unsupported": "unhashable values",
                })
            else:
                ordered = sorted(
                    counts.items(),
                    key=lambda item: (-item[1], str(item[0])))
                entry["distinct"] = int(len(counts))
                entry["top"] = [
                    {"value": _primitive(value), "frequency": int(freq)}
                    for value, freq in ordered[:top_n]
                ]
        per_column.append(entry)
    return {"columns": per_column, "top_n": int(top_n)}


def profile(df, subset=None, top_n=5):
    """Return the combined schema/quality/descriptive report."""
    _validate(df)
    return {
        "schema": schema(df),
        "missingness": missingness(df),
        "uniqueness": uniqueness(df),
        "duplicates": duplicates(df, subset=subset),
        "describe": describe_columns(df, top_n=top_n),
    }


def format_schema(report):
    """Render a schema() report as plain text."""
    lines = ["%d rows x %d columns (memory %d bytes)" % (
        report["rows"], report["columns"], report["total_memory_bytes"])]
    for column in report["column_details"]:
        lines.append(
            "%s: dtype=%s kind=%s non-null=%d missing=%d (%.1f%%) "
            "memory=%d bytes" % (
                column["name"], column["dtype"], column["kind"],
                column["non_null"], column["missing"],
                column["missing_pct"], column["memory_bytes"]))
    return "\n".join(lines)


def format_profile(report):
    """Render a profile() report as plain text."""
    lines = [format_schema(report["schema"])]
    miss = report["missingness"]
    lines.append("Missing cells: %d of %d (%.1f%%)" % (
        miss["missing_cells"], miss["total_cells"], miss["missing_pct"]))
    dup = report["duplicates"]
    if dup.get("unsupported"):
        lines.append(
            "Duplicated rows (keep=%s, subset=%s): unsupported (%s)" % (
                dup["keep"], ",".join(dup["subset"]) or "(none)",
                dup["unsupported"]))
    else:
        lines.append(
            "Duplicated rows (keep=%s, subset=%s): %d; "
            "rows in duplicate groups: %d" % (
                dup["keep"], ",".join(dup["subset"]) or "(none)",
                dup["duplicated_rows"], dup["rows_in_duplicate_groups"]))
    for column in report["uniqueness"]["columns"]:
        if column.get("unsupported"):
            lines.append("%s: uniqueness unsupported (%s)" % (
                column["name"], column["unsupported"]))
        else:
            lines.append("%s: distinct=%d singletons=%d" % (
                column["name"], column["distinct"], column["singletons"]))
    for column in report["describe"]["columns"]:
        if column["kind"] == "numeric":
            lines.append(
                "%s (numeric): count=%d mean=%s std=%s min=%s q1=%s "
                "median=%s q3=%s max=%s" % (
                    column["name"], column["count"], column["mean"],
                    column["std"], column["min"], column["q1"],
                    column["median"], column["q3"], column["max"]))
        elif column["kind"] == "datetime":
            lines.append("%s (datetime): count=%d missing=%d min=%s max=%s"
                         % (column["name"], column["count"],
                            column["missing"], column["min"], column["max"]))
        elif column.get("unsupported"):
            lines.append("%s (%s): count=%d, top values unsupported (%s)"
                         % (column["name"], column["kind"], column["count"],
                            column["unsupported"]))
        else:
            top = ", ".join("%s (%d)" % (item["value"], item["frequency"])
                            for item in column["top"])
            lines.append("%s (%s): count=%d distinct=%d top: %s" % (
                column["name"], column["kind"], column["count"],
                column["distinct"], top))
    return "\n".join(lines)
