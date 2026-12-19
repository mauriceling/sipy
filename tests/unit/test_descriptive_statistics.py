import numpy as np
import pandas as pd
import pytest

from libsipy.base import (
    anova1way,
    arithmeticMean,
    compute_effsize_cohen,
    correlateKendall,
    correlatePearson,
    correlateSpearman,
    geometricMean,
    harmonicMean,
    jarqueBeraNormalityTest,
    kurtosis,
    shapiroWilkNormalityTest,
    skew,
    standardDeviation,
    standardError,
    tTest1Sample,
    tTest2SampleEqual,
    tTest2SamplePaired,
    tTest2SampleUnequal,
    variance,
)


@pytest.mark.parametrize(
    ("values", "expected"),
    [
        ([1, 2, 3, 4, 5], 3.0),
        ([2, 4, 6, 8], 5.0),
        ([10], 10.0),
    ],
)
def test_arithmetic_mean(values, expected):
    assert arithmeticMean(values) == pytest.approx(expected)


@pytest.mark.parametrize(
    ("values", "expected"),
    [
        ([1, 4, 9], 3.3019272488946263),
        ([2, 8], 4.0),
        ([1, 1, 1], 1.0),
    ],
)
def test_geometric_mean(values, expected):
    assert geometricMean(values) == pytest.approx(expected)


@pytest.mark.parametrize(
    ("values", "expected"),
    [
        ([1, 2, 4], 12 / 7),
        ([2, 4], 8 / 3),
        ([5, 5, 5], 5.0),
    ],
)
def test_harmonic_mean(values, expected):
    assert harmonicMean(values) == pytest.approx(expected)


def test_sample_variance_and_standard_deviation():
    values = [1, 2, 3, 4, 5]

    assert variance(values) == pytest.approx(2.5)
    assert standardDeviation(values) == pytest.approx(1.5811388300841898)


def test_standard_error_for_known_sample():
    values = [1, 2, 3, 4, 5]

    assert standardError(values) == pytest.approx(0.7071067811865476)


def test_constant_observations_have_zero_dispersion():
    values = [5, 5, 5, 5]

    assert variance(values) == pytest.approx(0.0)
    assert standardDeviation(values) == pytest.approx(0.0)
    assert standardError(values) == pytest.approx(0.0)


def test_single_observation_dispersion_is_nan():
    values = [5]

    assert np.isnan(variance(values))
    assert np.isnan(standardDeviation(values))
    assert np.isnan(standardError(values))


def test_kurtosis_and_skew_are_independently_known():
    values = [1, 2, 3, 4, 5]

    assert kurtosis(values) == pytest.approx(-1.3)
    assert skew(values) == pytest.approx(0.0)


def test_shapiro_wilk_known_nonconstant_sample():
    statistic, p_value = shapiroWilkNormalityTest([1, 2, 3, 4, 5])

    assert statistic == pytest.approx(0.986762155211559, rel=1e-6)
    assert p_value == pytest.approx(0.9671739349728582, rel=1e-6)


@pytest.mark.parametrize(
    "values",
    [[5, 5, 5, 5, 5], [-5, -5, -5, -5, -5], [0, 0, 0, 0, 0]],
)
def test_shapiro_wilk_constant_samples_return_nan_pair(values):
    statistic, p_value = shapiroWilkNormalityTest(values)

    assert np.isnan(statistic)
    assert np.isnan(p_value)


def test_shapiro_wilk_nan_input_preserves_scipy_result():
    statistic, p_value = shapiroWilkNormalityTest([1, 2, np.nan, 4])

    assert np.isnan(statistic)
    assert np.isnan(p_value)


@pytest.mark.parametrize("values", [[], [5], [5, 5]])
def test_shapiro_wilk_insufficient_samples_preserve_scipy_result(values):
    with pytest.warns(Warning):
        statistic, p_value = shapiroWilkNormalityTest(values)

    assert np.isnan(statistic)
    assert np.isnan(p_value)


def test_shapiro_wilk_propagates_scipy_exception_for_short_sample(monkeypatch):
    def raise_insufficient_sample(values):
        raise ValueError("insufficient observations")

    monkeypatch.setattr("libsipy.base.stats.shapiro", raise_insufficient_sample)

    with pytest.raises(ValueError, match="insufficient observations"):
        shapiroWilkNormalityTest([5, 5])


def test_jarque_bera_known_case():
    statistic, p_value = jarqueBeraNormalityTest([1, 2, 3, 4, 5])

    assert statistic == pytest.approx(0.35208333333333336)
    assert p_value == pytest.approx(0.8385830416490585)


@pytest.mark.parametrize(
    ("correlation_function", "index_name"),
    [
        (correlatePearson, "pearson"),
        (correlateSpearman, "spearman"),
        (correlateKendall, "kendall"),
    ],
)
def test_positive_rank_and_linear_correlations(correlation_function, index_name):
    x = [1, 2, 3, 4, 5]
    y = [2, 4, 6, 8, 10]

    result = correlation_function(x, y)

    assert isinstance(result, pd.DataFrame)
    assert list(result.columns)
    assert result.index.tolist() == [index_name]
    assert result.loc[index_name, "n"] == 5
    assert result.loc[index_name, "r"] == pytest.approx(1.0)


def test_one_sample_t_test_is_zero_for_the_sample_mean():
    result = tTest1Sample([1, 2, 3, 4, 5], mu=3)
    row = _ttest_row(result)

    assert row["T"] == pytest.approx(0.0)
    assert row["dof"] == 4
    assert _ttest_p_value(result) == pytest.approx(1.0)


def test_two_sample_t_tests_have_independent_reference_values():
    x = [1, 2, 3]
    y = [4, 5, 6]

    equal = tTest2SampleEqual(x, y)
    unequal = tTest2SampleUnequal(x, y)

    for result in (equal, unequal):
        row = _ttest_row(result)
        assert row["T"] == pytest.approx(-3.6742346141747673)
        assert row["dof"] == 4
        assert _ttest_p_value(result) == pytest.approx(0.021311640659106326)


def test_paired_t_test_known_values():
    result = tTest2SamplePaired([1, 2, 3], [2, 2, 4])
    row = _ttest_row(result)

    assert row["T"] == pytest.approx(-2.0)
    assert row["dof"] == 2
    assert _ttest_p_value(result) == pytest.approx(0.18350341907227402)


def test_one_way_anova_known_values():
    result = anova1way([[1, 2, 3], [4, 5, 6], [7, 8, 9]])

    assert result.statistic == pytest.approx(27.0)
    assert result.pvalue == pytest.approx(0.0010000000000000002)


def test_cohen_effect_size_known_value():
    assert compute_effsize_cohen([1, 2, 3], [4, 5, 6]) == pytest.approx(-3.0)


def _ttest_row(result):
    """Return the unique t-test result row across Pingouin column-name variants."""
    assert len(result) == 1
    return result.iloc[0]


def _ttest_p_value(result):
    row = _ttest_row(result)
    for column_name in ("p-val", "p_val"):
        if column_name in result.columns:
            return row[column_name]
    raise AssertionError("T-test result does not contain a recognized p-value column")
