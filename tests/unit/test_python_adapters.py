import math

import pandas as pd
import pytest

from libsipy import base, python_adapters as adapters, results


def test_descriptive_scalar_envelopes():
    envelope = adapters.arithmeticMean_structured([1, 2, 3, 4, 5])
    assert envelope["language"] == "python"
    assert envelope["operation"] == "arithmeticMean"
    assert envelope["summary"] == {"value": 3.0}
    assert envelope["metadata"] == {"function": "arithmeticMean"}
    assert adapters.variance_structured([1, 2, 3, 4, 5])[
        "summary"]["value"] == pytest.approx(2.5)
    assert adapters.standardDeviation_structured([1, 2, 3, 4, 5])[
        "summary"]["value"] == pytest.approx(math.sqrt(2.5))
    for name in ("geometricMean", "harmonicMean", "kurtosis", "skew",
                 "standardError"):
        env = getattr(adapters, name + "_structured")([1, 2, 3, 4, 5])
        assert env["operation"] == name
        assert isinstance(env["summary"]["value"], float)
        results.to_json(env)


def test_normality_mapping_and_degenerate():
    envelope = adapters.shapiroWilkNormalityTest_structured(
        [1, 2, 3, 4, 5])
    statistic, p_value = base.shapiroWilkNormalityTest([1, 2, 3, 4, 5])
    assert envelope["summary"]["statistic"] == pytest.approx(statistic)
    assert envelope["summary"]["p_value"] == pytest.approx(p_value)
    values = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10]
    for name in ("jarqueBeraNormalityTest", "skewNormalityTest",
                 "kurtosisNormalityTest"):
        env = getattr(adapters, name + "_structured")(values)
        statistic, p_value = getattr(base, name)(values)
        assert env["operation"] == name
        assert env["metadata"] == {"function": name}
        assert env["summary"]["statistic"] == pytest.approx(statistic)
        assert env["summary"]["p_value"] == pytest.approx(p_value)
        results.to_json(env)
    degenerate = adapters.shapiroWilkNormalityTest_structured([5, 5, 5])
    assert degenerate["summary"] == {"statistic": None, "p_value": None}
    assert degenerate["metadata"]["warnings"]
    results.to_json(degenerate)


def test_correlation_table_ci_expansion_and_summary():
    x, y = [1, 2, 3, 4, 5], [2, 4, 5, 4, 5]
    original = base.correlatePearson(x, y)
    snapshot = original.copy(deep=True)
    envelope = adapters.correlatePearson_structured(x, y)
    assert envelope["operation"] == "correlatePearson"
    assert envelope["summary"]["n"] == 5
    assert envelope["summary"]["r"] == pytest.approx(
        float(original.iloc[0]["r"]))
    columns = envelope["tables"][0]["columns"]
    assert "CI95%" not in columns and "CI95" not in columns
    lower_col = next(c for c in columns if c.endswith("_lower"))
    upper_col = lower_col.replace("_lower", "_upper")
    assert upper_col in columns
    assert columns.index(upper_col) == columns.index(lower_col) + 1
    row = envelope["tables"][0]["rows"][0]
    lower = row[columns.index(lower_col)]
    upper = row[columns.index(upper_col)]
    assert isinstance(lower, float) and isinstance(upper, float)
    assert lower < upper
    pd.testing.assert_frame_equal(original, snapshot)
    results.to_json(envelope)
    for name in ("correlateSpearman", "correlateKendall"):
        env = getattr(adapters, name + "_structured")(x, y)
        assert env["tables"][0]["name"] == "correlation"
        results.to_json(env)


def test_ttest_tables_preserve_fields():
    envelope = adapters.tTest2SampleEqual_structured(
        [1, 2, 3, 4, 5], [2, 3, 4, 5, 6])
    columns = envelope["tables"][0]["columns"]
    for field in ("T", "dof"):
        assert field in columns
    assert "p-val" in columns or "p_val" in columns
    assert "CI95%" not in columns and "CI95" not in columns
    assert any(c.endswith("_lower") for c in columns)
    results.to_json(envelope)
    for name, args in (
            ("tTest1Sample", ([1, 2, 3, 4, 5], 0)),
            ("tTest2SampleUnequal", ([1, 2, 3, 4, 5], [2, 3, 4, 5, 6])),
            ("tTest2SamplePaired", ([1, 2, 3, 4, 5], [2, 3, 4, 5, 7]))):
        env = getattr(adapters, name + "_structured")(*args)
        assert env["operation"] == name
        assert env["tables"][0]["name"] == "ttest"
        results.to_json(env)


def test_legacy_parity_and_exception_propagation(monkeypatch):
    assert isinstance(base.arithmeticMean([1, 2, 3]), float)
    assert isinstance(
        base.correlatePearson([1, 2, 3, 4, 5], [1, 2, 4, 4, 5]),
        pd.DataFrame)
    sentinel = ValueError("controlled legacy failure")

    def fail(values):
        raise sentinel

    monkeypatch.setattr(adapters.base, "arithmeticMean", fail)
    with pytest.raises(ValueError) as caught:
        adapters.arithmeticMean_structured([1, 2, 3])
    assert caught.value is sentinel
