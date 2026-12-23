"""Validated data import and export for SiPy.

Formats: CSV/delimited text and JSON via Pandas (core), XLSX via
openpyxl (optional). Legacy XLS is not supported. Options are an
explicit per-format allow-list; arbitrary Pandas keyword arguments
are not exposed.
"""
import os
import tempfile
from pathlib import Path

import pandas as pd

_FORMAT_ALIASES = {
    "csv": "csv", "tsv": "tsv", "txt": "csv", "text": "csv",
    "excel": "xlsx", "xlsx": "xlsx", "json": "json",
}
_EXTENSION_FORMATS = {
    ".csv": "csv", ".tsv": "tsv", ".txt": "csv",
    ".xlsx": "xlsx", ".json": "json",
}
_DTYPE_ALIASES = {
    "int": "int64", "float": "float64", "str": "object",
    "bool": "bool", "category": "category",
}
_READ_OPTIONS = {
    "csv": {"delimiter", "encoding", "header", "names", "na_values",
            "dtype", "parse_dates", "columns", "skip_rows", "nrows"},
    "tsv": {"delimiter", "encoding", "header", "names", "na_values",
            "dtype", "parse_dates", "columns", "skip_rows", "nrows"},
    "xlsx": {"sheet", "header", "names", "na_values", "dtype",
             "parse_dates", "columns", "skip_rows", "nrows"},
    "json": {"orient", "encoding", "columns", "parse_dates"},
}
_WRITE_OPTIONS = {
    "csv": {"index", "encoding", "na_rep", "delimiter"},
    "tsv": {"index", "encoding", "na_rep", "delimiter"},
    "xlsx": {"sheet", "index"},
    "json": {"orient", "encoding", "indent"},
}
_ORIENTS = ("records", "columns", "index", "values")


def _resolve_format(path_or_url, format, direction):
    if format is not None:
        key = str(format).strip().lower()
        if key == "xls":
            raise ValueError(
                "Legacy XLS format is not supported; convert to XLSX")
        if key not in _FORMAT_ALIASES:
            raise ValueError("Unsupported %s format: %r" % (direction, format))
        return _FORMAT_ALIASES[key]
    suffix = Path(str(path_or_url).split("?")[0]).suffix.lower()
    if suffix == ".xls":
        raise ValueError(
            "Legacy XLS format is not supported; convert to XLSX")
    if suffix not in _EXTENSION_FORMATS:
        raise ValueError(
            "Cannot infer %s format from %r; specify format explicitly"
            % (direction, str(path_or_url)))
    return _EXTENSION_FORMATS[suffix]


def _check_options(options, allowed, format, direction):
    unknown = sorted(set(options) - allowed)
    if unknown:
        raise ValueError(
            "Unsupported %s option(s) for format %s: %s"
            % (direction, format, ", ".join(unknown)))


def _as_list(value, option):
    if isinstance(value, str):
        items = [item.strip() for item in value.split(",")]
        return [item for item in items if item != ""]
    if isinstance(value, (list, tuple)):
        return list(value)
    raise ValueError("Option %s must be a comma-separated string or list"
                     % option)


def _delimiter(value):
    if value == "tab":
        return "\t"
    if not isinstance(value, str) or len(value) != 1:
        raise ValueError(
            "Option delimiter must be a single character or 'tab'")
    return value


def _header(value):
    if isinstance(value, str):
        if value.lower() == "none":
            return None
        try:
            value = int(value)
        except ValueError:
            raise ValueError(
                "Option header must be an integer row index or 'none'")
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(
            "Option header must be a non-negative integer or 'none'")
    return value


def _non_negative_int(value, option, positive=False):
    if isinstance(value, str):
        try:
            value = int(value)
        except ValueError:
            raise ValueError("Option %s must be an integer" % option)
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError("Option %s must be an integer" % option)
    if positive and value <= 0:
        raise ValueError("Option %s must be a positive integer" % option)
    if not positive and value < 0:
        raise ValueError(
            "Option %s must be a non-negative integer" % option)
    return value


def _bool(value, option):
    if isinstance(value, bool):
        return value
    if isinstance(value, str) and value.lower() in ("true", "false"):
        return value.lower() == "true"
    raise ValueError("Option %s must be true or false" % option)


def _dtype(value):
    if isinstance(value, dict):
        pairs = list(value.items())
    elif isinstance(value, str):
        pairs = []
        for item in _as_list(value, "dtype"):
            if ":" not in item:
                raise ValueError(
                    "Option dtype entries must be column:type, got %r"
                    % item)
            column, _, type_name = item.partition(":")
            pairs.append((column.strip(), type_name.strip()))
    else:
        raise ValueError(
            "Option dtype must be comma-separated column:type pairs")
    result = {}
    for column, type_name in pairs:
        key = str(type_name).strip().lower()
        if key not in _DTYPE_ALIASES:
            raise ValueError(
                "Unsupported dtype %r for column %r; supported: %s"
                % (type_name, column, ", ".join(sorted(_DTYPE_ALIASES))))
        result[column] = _DTYPE_ALIASES[key]
    return result


def _orient(value):
    if value not in _ORIENTS:
        raise ValueError("Option orient must be one of: %s"
                         % ", ".join(_ORIENTS))
    return value


def _require_openpyxl(format):
    try:
        import openpyxl  # noqa: F401
    except ImportError:
        raise ImportError(
            "Format %s requires the optional dependency openpyxl"
            % format)


def _validate_import_interactions(options):
    """Validate approved option interactions before reading.

    - header=none with names=: valid headerless import.
    - header=<int> with names=: rejected; names would silently
      replace the file header row.
    - columns= with names=: every selected column must be in names.
    - dtype=/parse_dates= columns are checked against names/columns
      here when known, and against the loaded frame afterwards.
    """
    names = (_as_list(options["names"], "names")
             if "names" in options else None)
    if names is not None and "header" in options:
        if _header(options["header"]) is not None:
            raise ValueError(
                "Options header=<row> and names= cannot be combined; "
                "use header=none with names= for headerless files")
    columns = (_as_list(options["columns"], "columns")
               if "columns" in options else None)
    if names is not None and columns is not None:
        unknown = [c for c in columns if c not in names]
        if unknown:
            raise ValueError(
                "Option columns refers to name(s) not in names=: %s"
                % ", ".join(unknown))
    known = columns if columns is not None else names
    if known is not None:
        if "dtype" in options:
            unknown = [c for c in _dtype(options["dtype"])
                       if c not in known]
            if unknown:
                raise ValueError(
                    "Option dtype refers to unknown column(s): %s"
                    % ", ".join(unknown))
        if "parse_dates" in options:
            unknown = [c for c in _as_list(
                options["parse_dates"], "parse_dates") if c not in known]
            if unknown:
                raise ValueError(
                    "Option parse_dates refers to unknown column(s): %s"
                    % ", ".join(unknown))


def _check_referenced_columns(df, options, source):
    if "dtype" in options:
        unknown = [c for c in _dtype(options["dtype"])
                   if c not in df.columns]
        if unknown:
            raise ValueError(
                "Option dtype refers to unknown column(s) in %s: %s"
                % (source, ", ".join(unknown)))
    if "parse_dates" in options:
        unknown = [c for c in _as_list(
            options["parse_dates"], "parse_dates") if c not in df.columns]
        if unknown:
            raise ValueError(
                "Option parse_dates refers to unknown column(s) in %s: %s"
                % (source, ", ".join(unknown)))


def _read_kwargs(format, options):
    kwargs = {}
    if "delimiter" in options:
        kwargs["sep"] = _delimiter(options["delimiter"])
    elif format == "tsv":
        kwargs["sep"] = "\t"
    if "encoding" in options:
        kwargs["encoding"] = options["encoding"]
    if "header" in options:
        kwargs["header"] = _header(options["header"])
    if "names" in options:
        kwargs["names"] = _as_list(options["names"], "names")
    if "na_values" in options:
        kwargs["na_values"] = _as_list(options["na_values"], "na_values")
    if "dtype" in options:
        kwargs["dtype"] = _dtype(options["dtype"])
    if "parse_dates" in options:
        kwargs["parse_dates"] = _as_list(
            options["parse_dates"], "parse_dates")
    if "skip_rows" in options:
        kwargs["skiprows"] = _non_negative_int(
            options["skip_rows"], "skip_rows")
    if "nrows" in options:
        kwargs["nrows"] = _non_negative_int(
            options["nrows"], "nrows", positive=True)
    return kwargs


def _select_columns(df, options, source):
    if "columns" not in options:
        return df
    columns = _as_list(options["columns"], "columns")
    unknown = [c for c in columns if c not in df.columns]
    if unknown:
        raise ValueError("Unknown column(s) in %s: %s"
                         % (source, ", ".join(str(c) for c in unknown)))
    return df[columns]


def read_data(source, format=None, **options):
    """Read a DataFrame from a file (or CSV URL) with validated options."""
    fmt = _resolve_format(source, format, "import")
    _check_options(options, _READ_OPTIONS[fmt], fmt, "import")
    _validate_import_interactions(options)
    is_url = isinstance(source, str) and "://" in source
    if not is_url and not Path(source).is_file():
        raise FileNotFoundError("Import file not found: %s" % source)
    if fmt in ("csv", "tsv"):
        try:
            df = pd.read_csv(source, **_read_kwargs(fmt, options))
        except ValueError as exc:
            if "parse_dates" in str(exc):
                raise ValueError(
                    "Option parse_dates refers to unknown column(s) "
                    "in %s" % source) from exc
            raise
    elif fmt == "xlsx":
        _require_openpyxl(fmt)
        kwargs = _read_kwargs(fmt, options)
        sheet = options.get("sheet", 0)
        if isinstance(sheet, str) and sheet.isdigit():
            sheet = int(sheet)
        try:
            df = pd.read_excel(source, sheet_name=sheet, **kwargs)
        except ValueError as exc:
            if "sheet" in str(exc).lower() or "worksheet" in str(exc).lower():
                raise ValueError(
                    "Invalid sheet %r in %s" % (sheet, source)) from exc
            raise
    else:  # json
        kwargs = {"orient": _orient(options.get("orient", "records"))}
        if "encoding" in options:
            kwargs["encoding"] = options["encoding"]
        df = pd.read_json(source, **kwargs)
        if "parse_dates" in options:
            for column in _as_list(options["parse_dates"], "parse_dates"):
                if column not in df.columns:
                    raise ValueError(
                        "Unknown parse_dates column %r in %s"
                        % (column, source))
                df[column] = pd.to_datetime(df[column])
    _check_referenced_columns(df, options, source)
    return _select_columns(df, options, source)


def write_data(df, destination, format=None, overwrite=False, **options):
    """Write a DataFrame to a file with validated options.

    Refuses to overwrite an existing destination unless
    ``overwrite=True``. Writes via a temporary file in the destination
    directory followed by atomic replacement, so a failed export does
    not corrupt an existing destination. Returns the destination Path.
    """
    if not isinstance(df, pd.DataFrame):
        raise TypeError("Expected a pandas DataFrame, got %s"
                        % type(df).__name__)
    fmt = _resolve_format(destination, format, "export")
    _check_options(options, _WRITE_OPTIONS[fmt], fmt, "export")
    overwrite = _bool(overwrite, "overwrite")
    destination = Path(destination)
    if destination.exists() and not overwrite:
        raise FileExistsError(
            "Destination already exists (use overwrite=true to replace): "
            "%s" % destination)
    if not destination.parent.is_dir():
        raise FileNotFoundError(
            "Destination directory does not exist: %s" % destination.parent)

    def write_to(path):
        if fmt in ("csv", "tsv"):
            kwargs = {
                "index": _bool(options.get("index", False), "index"),
                "encoding": options.get("encoding", "utf-8"),
            }
            if "na_rep" in options:
                kwargs["na_rep"] = options["na_rep"]
            if "delimiter" in options:
                kwargs["sep"] = _delimiter(options["delimiter"])
            elif fmt == "tsv":
                kwargs["sep"] = "\t"
            df.to_csv(path, **kwargs)
        elif fmt == "xlsx":
            _require_openpyxl(fmt)
            df.to_excel(
                path,
                sheet_name=str(options.get("sheet", "Sheet1")),
                index=_bool(options.get("index", False), "index"))
        else:
            indent = options.get("indent")
            if isinstance(indent, str) and indent.lower() == "none":
                indent = None
            elif indent is not None:
                indent = _non_negative_int(indent, "indent")
            text = df.to_json(
                orient=_orient(options.get("orient", "records")),
                indent=indent)
            Path(path).write_text(
                text, encoding=options.get("encoding", "utf-8"))

    # Validate option values before touching the filesystem further.
    if fmt in ("csv", "tsv") and "delimiter" in options:
        _delimiter(options["delimiter"])
    if fmt == "json":
        _orient(options.get("orient", "records"))

    suffix = destination.suffix or ("." + fmt)
    handle, temp_name = tempfile.mkstemp(
        dir=str(destination.parent), prefix=destination.stem + ".",
        suffix=suffix)
    os.close(handle)
    try:
        write_to(temp_name)
        os.replace(temp_name, destination)
    except BaseException:
        try:
            os.unlink(temp_name)
        except OSError:
            pass
        raise
    return destination
