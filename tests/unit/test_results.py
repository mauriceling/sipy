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
