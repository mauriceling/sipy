# SiPy Data Management

Configurable import/export, schema inspection, data-quality
measurements and descriptive profiling (P17-02). Python APIs live in
`libsipy/data_io.py` and `libsipy/data_profile.py`; `.sipy` commands
delegate to them.

## Formats and dependencies

| Format | Dependency | Notes |
|---|---|---|
| CSV / TSV / delimited text | Pandas (core) | CSV URL import preserved |
| JSON | Pandas/stdlib (core) | Default orient `records` |
| XLSX | openpyxl (optional) | Clear ImportError when absent |
| XLS (legacy) | — | Not supported; convert to XLSX |

Excel `range=` selection is deferred and not supported.

## Commands

```text
read csv <variable> from <file> [options]
read tsv <variable> from <file> [options]
read excel <variable> from <file> [<sheet>] [options]
read json <variable> from <file> [options]
write <variable> {csv|tsv|excel|json} <file> [options]
profile <variable>
profile {schema|missing|unique|describe} <variable> [top=<int>]
profile duplicates <variable> [columns=<a,b> keep={first|last|none}]
```

Legacy forms are unchanged: `read csv <variable> from <file>`,
`read excel <variable> from <file> <sheet>`, and
`let <variable> csv <filename>` (CSV, `index=False`, overwrites).

## Import options

CSV/TSV: `delimiter` (single character or `tab`), `encoding`,
`header` (row index or `none`), `names`, `na_values`, `dtype`
(`column:type` pairs; types int, float, str, bool, category),
`parse_dates`, `columns`, `skip_rows`, `nrows`. List-valued options
are comma-separated.

XLSX: `sheet` (name or index, default first sheet), `header`,
`names`, `na_values`, `dtype`, `parse_dates`, `columns`, `skip_rows`,
`nrows`.

JSON: `orient` (records, columns, index, values; default records),
`encoding`, `columns`, `parse_dates`.

Unknown options, invalid values, unknown columns, invalid sheets and
missing files raise errors naming the option, column, sheet or file.
Arbitrary Pandas keyword arguments are not exposed.

## Export options and overwrite behaviour

CSV/TSV: `index` (default false), `encoding` (default utf-8),
`na_rep`, `delimiter`. XLSX: `sheet` (default `Sheet1`), `index`.
JSON: `orient` (default records), `encoding`, `indent` (non-negative
integer or `none`).

`write` refuses to overwrite an existing file unless
`overwrite=true`. Exports write to a temporary file in the
destination directory and atomically replace the destination, so a
failed export does not corrupt an existing file. The legacy
`let <variable> csv <filename>` form keeps its historical overwrite
behaviour.

## Schema and profiling metrics

Missing means Pandas `isna` semantics. Structured API results use
plain Python primitives; undefined statistics are `None`, never NaN;
datetimes are ISO strings. No column type coercion is performed.

- Schema: rows, columns, per-column name/dtype/kind
  (numeric/datetime/categorical/text/other), non-null and missing
  counts, missing percentage (0.0 for empty frames), per-column deep
  memory, index memory, total deep memory.
- Missingness: per-column and overall missing counts/percentages.
- Uniqueness (non-null values): `distinct`, `singletons` (values
  occurring exactly once), `distinct_ratio` (None when no non-null
  values). Unhashable columns report the metric as unsupported with a
  reason instead of crashing or stringifying values.
- Duplicates: `duplicated_rows` under `keep=first|last|none`
  (default first) and `rows_in_duplicate_groups` independent of
  `keep`; optional column subset; missing values compare equal,
  matching Pandas semantics.
- Descriptive: numeric count/mean/sample std (ddof=1, None below two
  values)/min/quartiles/median/max with linear interpolation;
  categorical/text/Boolean count/distinct/top values sorted by
  frequency descending then string representation ascending;
  datetime count/missing/min/max.

CLI and Jupyter show the same plain-text rendering.

## Limitations

No automatic cleaning/imputation, anomaly detection, validation
rules engine, schema inference framework, or large-scale/distributed
profiling. Profiling is in-memory and O(rows). Legacy XLS is
unsupported and Excel range selection is deferred.

## Option interactions and unsupported values

- `header=none` with `names=` is the supported headerless import.
- `header=<row>` with `names=` is rejected, since the names would
  silently replace the file header row.
- `columns=` with `names=`: every selected column must appear in
  `names=`.
- `dtype=` and `parse_dates=` referring to nonexistent columns are
  rejected explicitly, naming the column.

Unsupported cell values in structured profiling results are
represented as `{"unsupported": true, "type": "<type name>"}` rather
than being stringified, so they can never collide with an ordinary
string value. Duplicate metrics for unhashable columns are `None`
with an `unsupported` reason, and formatted output states the
unsupported status explicitly.
