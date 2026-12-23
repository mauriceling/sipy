"""P17-03-I01: structured result envelope core."""
import copy
import json
import math

import pandas as pd
import pytest

from libsipy import results


def test_make_envelope_defaults_and_identity():
    envelope = results.make_envelope("python", "python.mean",
                                     summary={"value": 3.0})
    assert envelope["schema_version"] == "1.0"
    assert envelope["status"] == "ok"
    assert envelope["tables"] == [] and envelope["figures"] == []
    assert envelope["error"] is None and envelope["metadata"] == {}
    json.loads(results.to_json(envelope))


def test_no_mutable_references_or_input_mutation():
    summary = {"nested": {"a": 1}}
    envelope = results.make_envelope("r", "r.regression.lm",
                                     summary=summary)
    summary["nested"]["a"] = 99
    assert envelope["summary"]["nested"]["a"] == 1
    original = copy.deepcopy(envelope)
    validated = results.validate_envelope(envelope)
    validated["summary"]["nested"]["a"] = 5
    assert envelope == original


def test_validation_errors_are_field_specific():
    base = results.make_envelope("julia", "julia.regression.lm")
    for field, value in [("schema_version", "2.0"),
                         ("language", "fortran"),
                         ("status", "done"),
                         ("operation", ""),
                         ("summary", []),
                         ("stdout", 3)]:
        bad = dict(base, **{field: value})
        with pytest.raises(ValueError, match=field):
            results.validate_envelope(bad)


def test_table_validation():
    with pytest.raises(ValueError, match="columns"):
        results.make_envelope("python", "op", tables=[
            {"name": "t", "columns": [1], "rows": [[1]]}])
    with pytest.raises(ValueError, match="exactly 2"):
        results.make_envelope("python", "op", tables=[
            {"name": "t", "columns": ["a", "b"], "rows": [[1]]}])


def test_nonfinite_becomes_none_with_warning():
    envelope = results.make_envelope(
        "python", "op", summary={"p": math.nan, "z": 0.0})
    assert envelope["summary"] == {"p": None, "z": 0.0}
    assert any("non-finite" in w
               for w in envelope["metadata"]["warnings"])


def test_unsupported_object_not_stringified():
    class Token:
        def __str__(self):
            return "A"
    envelope = results.make_envelope(
        "python", "op", summary={"token": Token(), "plain": "A"})
    assert envelope["summary"]["token"] == {
        "unsupported": True, "type": "Token"}
    assert envelope["summary"]["plain"] == "A"
    json.loads(results.to_json(envelope))


def test_table_from_dataframe_preserves_order_and_ci():
    df = pd.DataFrame({
        "n": [5], "r": [0.9], "p-val": [0.01],
        "CI95%": [[0.5, 0.99]], "missing": [None]})
    table = results.table_from_dataframe("correlation", df)
    assert table["columns"] == ["n", "r", "p-val", "CI95%", "missing"]
    assert table["rows"][0][3] == [0.5, 0.99]
    assert table["rows"][0][4] is None
    with pytest.raises(ValueError, match="strings"):
        results.table_from_dataframe("t", pd.DataFrame({1: [1]}))


def test_figures_and_error_validation():
    envelope = results.make_envelope(
        "r", "r.survival", status="partial",
        figures=[{"name": "km", "path": "C:/out/km.pdf",
                  "format": "pdf"}],
        error={"type": "CalledProcessError", "message": "failed",
               "returncode": 1})
    assert envelope["figures"][0]["format"] == "pdf"
    with pytest.raises(ValueError, match="figures"):
        results.make_envelope("r", "op", figures=[{"name": "x"}])
    with pytest.raises(ValueError, match="error"):
        results.make_envelope("r", "op", error={"type": "E"})


def test_extra_fields_preserved_and_rendering():
    envelope = results.make_envelope(
        "python", "op", summary={"a": 1}, stdout="hello\n")
    envelope["future"] = {"x": [1, 2]}
    validated = results.validate_envelope(envelope)
    assert validated["future"] == {"x": [1, 2]}
    assert results.render_text(validated) == "hello\n"
    rendered = results.render_text(
        results.make_envelope("python", "op", summary={"a": 1}))
    assert rendered == "a: 1"


def test_meaningful_content_rule():
    assert not results.has_meaningful_content(
        {"summary": {}, "tables": [], "figures": [],
         "metadata": {"warnings": ["x"]}})
    assert results.has_meaningful_content({"summary": {"a": 1}})
    assert results.has_meaningful_content(
        {"tables": [{"name": "t", "columns": [], "rows": []}]})


def test_strict_table_cells():
    class Token:
        pass
    for rows in ([[Token()]], [[[Token()]]], [[{"a": 1}]], [[[{"a": 1}]]]):
        with pytest.raises(ValueError, match="JSON primitive"):
            results.make_envelope("python", "op", tables=[
                {"name": "t", "columns": ["a"], "rows": rows}])
    envelope = results.make_envelope("python", "op", tables=[
        {"name": "t", "columns": ["a"], "rows": [[[1, "x", None, True]]]}])
    assert envelope["tables"][0]["rows"] == [[[1, "x", None, True]]]
    with pytest.raises(ValueError, match="JSON primitive"):
        results.table_from_dataframe(
            "t", pd.DataFrame({"a": pd.Series([Token()], dtype=object)}))


def test_missing_and_datetime_conversion():
    import datetime
    import numpy as np
    envelope = results.make_envelope("python", "op", summary={
        "nat": pd.NaT, "na": pd.NA, "nan": np.nan,
        "np_nan": np.float64("nan"), "zero": 0, "false": False,
        "dt": datetime.datetime(2026, 1, 2, 3, 4, 5),
        "date": datetime.date(2026, 1, 2),
        "ts": pd.Timestamp("2026-01-02")})
    summary = envelope["summary"]
    assert summary["nat"] is None and summary["na"] is None
    assert summary["nan"] is None and summary["np_nan"] is None
    assert summary["zero"] == 0 and summary["false"] is False
    assert summary["dt"] == "2026-01-02T03:04:05"
    assert summary["date"] == "2026-01-02"
    assert summary["ts"].startswith("2026-01-02")


def test_recursive_json_compatibility_everywhere():
    class Token:
        pass
    envelope = results.make_envelope(
        "r", "op", status="error",
        figures=[{"name": "f", "path": "/tmp/f.pdf", "format": "pdf",
                  "meta": {"scale": math.inf, "token": Token()}}],
        error={"type": "E", "message": "m", "detail": {"x": math.nan},
               "token": Token()})
    envelope["extra"] = {"token": Token(), "nested": {"ok": [1, "é"]}}
    validated = results.validate_envelope(envelope)
    assert validated["figures"][0]["meta"]["scale"] is None
    assert validated["figures"][0]["meta"]["token"]["unsupported"]
    assert validated["error"]["detail"]["x"] is None
    assert validated["extra"]["token"]["unsupported"]
    json.dumps(validated, allow_nan=False)
    assert "é" in results.to_json(validated)


def test_non_string_keys_rejected_and_input_immutable():
    for summary in ({1: "x"}, {("a",): "x"}, {"a": {2: "x"}}):
        envelope = {"schema_version": "1.0", "language": "python",
                    "operation": "op", "status": "ok",
                    "summary": summary}
        original = copy.deepcopy(envelope)
        with pytest.raises(ValueError, match="keys must be strings"):
            results.validate_envelope(envelope)
        assert envelope == original
    envelope = results.make_envelope(
        "python", "op", summary={"a": {"b": [1, {"c": 2}]}})
    assert envelope["summary"]["a"]["b"][1] == {"c": 2}


def test_deterministic_json_ordering():
    first = results.make_envelope(
        "python", "op", summary={"b": 1, "a": 2},
        metadata={"y": 1, "x": 2})
    second = results.make_envelope(
        "python", "op", summary={"a": 2, "b": 1},
        metadata={"x": 2, "y": 1})
    assert results.to_json(first) == results.to_json(second)


def test_extra_field_keys_validated_recursively():
    base = {"schema_version": "1.0", "language": "python",
            "operation": "op", "status": "ok"}
    cases = [
        dict(base, tables=[{"name": "t", "columns": [], "rows": [],
                            1: "x"}]),
        dict(base, tables=[{"name": "t", "columns": [], "rows": [],
                            "note": {2: "x"}}]),
        {**base, 3: "x"},
        dict(base, extra={("a",): "x"}),
    ]
    for envelope in cases:
        original = copy.deepcopy(envelope)
        with pytest.raises(ValueError, match="keys must be strings"):
            results.validate_envelope(envelope)
        assert envelope == original
    envelope = dict(base, extra={"note": "kept"},
                    tables=[{"name": "t", "columns": [], "rows": [],
                             "note": {"inner": 1}}])
    validated = results.validate_envelope(envelope)
    assert validated["extra"] == {"note": "kept"}
    assert validated["tables"][0]["note"] == {"inner": 1}


def test_deterministic_warning_ordering():
    first = results.make_envelope(
        "python", "op",
        summary={"b": math.inf, "a": {"z": math.nan, "y": -math.inf}},
        metadata={"warnings": ["caller second", "caller first"]})
    second = results.make_envelope(
        "python", "op",
        summary={"a": {"y": -math.inf, "z": math.nan}, "b": math.inf},
        metadata={"warnings": ["caller second", "caller first"]})
    assert results.to_json(first) == results.to_json(second)
    warnings = first["metadata"]["warnings"]
    assert warnings[:2] == ["caller second", "caller first"]
    assert warnings[2:] == sorted(warnings[2:])
    assert first["summary"]["b"] is None
    assert first["summary"]["a"]["z"] is None


def test_dataframe_conversion_warnings_preserved():
    df = pd.DataFrame({"b": [math.inf], "a": [math.nan],
                       "c": [-math.inf], "d": [1.5], "e": [None]})
    table = results.table_from_dataframe("t", df)
    assert table["rows"] == [[None, None, None, 1.5, None]]
    assert table["warnings"] == sorted(table["warnings"])
    assert len(table["warnings"]) == 3
    envelope = results.make_envelope(
        "python", "op", tables=[table],
        metadata={"warnings": ["caller second", "caller first"]})
    warnings = envelope["metadata"]["warnings"]
    assert warnings[:2] == ["caller second", "caller first"]
    assert warnings[2:] == table["warnings"]
    assert "warnings" not in envelope["tables"][0]
    again = results.validate_envelope(envelope)
    assert again["metadata"]["warnings"] == warnings
    clean = results.table_from_dataframe(
        "t", pd.DataFrame({"a": pd.Series([1.0, None], dtype=object)}))
    assert "warnings" not in clean
    assert clean["rows"] == [[1.0], [None]]
