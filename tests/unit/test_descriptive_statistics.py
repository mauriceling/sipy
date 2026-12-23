import math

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


# Phase 1.5 statistical validation regression tests.  These use cases that
# distinguish the named method from plausible incorrect alternatives.

from libsipy.base import (
    BartlettTest,
    DistributionFit,
    FlignerTest,
    LeveneTest,
    TOST,
    anovaRM_wide,
    anovakruskal,
    compute_effsize_AUC,
    compute_effsize_CLES,
    compute_effsize_etasquare,
    compute_effsize_hedges,
    compute_effsize_none,
    compute_effsize_oddsratio,
    compute_effsize_pointbiserialr,
    compute_effsize_r,
    correlate1cv,
    correlate2cv,
    correlateBicor,
    correlateDistance,
    correlatePercbend,
    correlateShepherd,
    correlateSkipped,
    kurtosisNormalityTest,
    mannWhitneyU,
    regressionLinear,
    regressionLogistic,
    skewNormalityTest,
    wilcoxon,
)


def test_descriptive_definitions_and_domain_contracts():
    values = [1, 2, 3, 4, 10]

    # Biased population-moment definitions, deliberately distinct from
    # adjusted sample skewness/kurtosis.
    assert skew(values) == pytest.approx(1.1384199576606167)
    assert kurtosis(values) == pytest.approx(-0.212)
    assert np.isnan(skew([5, 5, 5]))
    assert np.isnan(kurtosis([5, 5, 5]))
    assert np.isnan(arithmeticMean([1, np.nan, 3]))

    with pytest.raises(ValueError, match="negative"):
        geometricMean([-1, 2, 3])
    with pytest.raises(ValueError, match="negative"):
        harmonicMean([-1, 2, 3])
    with pytest.raises(ValueError, match="one-dimensional"):
        arithmeticMean([[1, 2], [3, 4]])
    with pytest.raises(TypeError, match="numeric"):
        arithmeticMean(["1", "2"])


def test_normality_small_sample_and_dataframe_contracts():
    with pytest.warns(UserWarning, match="at least 8"):
        statistic, p_value = skewNormalityTest([1, 2, 3, 4, 5])
    assert np.isnan(statistic)
    assert np.isnan(p_value)

    with pytest.warns(UserWarning, match="at least 5"):
        statistic, p_value = kurtosisNormalityTest([1, 2, 3, 4])
    assert np.isnan(statistic)
    assert np.isnan(p_value)

    frame = pd.DataFrame({"a": [1, 2, 3], "b": [4, 5, 6]})
    pooled = [1, 4, 2, 5, 3, 6]
    assert jarqueBeraNormalityTest(frame) == pytest.approx(
        jarqueBeraNormalityTest(pooled)
    )
    assert shapiroWilkNormalityTest(frame) == pytest.approx(
        shapiroWilkNormalityTest(pooled)
    )


def test_distance_correlation_is_not_pearson_correlation():
    result = correlateDistance([-2, -1, 0, 1, 2], [4, 1, 0, 1, 4])

    assert result.index.tolist() == ["distance"]
    assert result.loc["distance", "n"] == 5
    assert result.loc["distance", "r"] == pytest.approx(0.5159234568589328)
    assert result.loc["distance", "p-val"] == pytest.approx(0.756)
    assert result.loc["distance", "seed"] == 42

    reversed_result = correlateDistance([1, 2, 3, 4, 5], [5, 4, 3, 2, 1])
    assert reversed_result.loc["distance", "r"] == pytest.approx(1.0)


def test_student_and_welch_tests_are_distinguished():
    equal_n = tTest2SampleEqual(
        [0, 1, 2, 3, 4], [10, 11, 12, 13, 100]
    )
    unequal_n = tTest2SampleUnequal(
        [0, 1, 2, 3, 4], [10, 11, 12, 13, 100]
    )
    assert _ttest_row(equal_n)["dof"] == pytest.approx(8)
    assert _ttest_p_value(equal_n) == pytest.approx(0.16335886891515972)
    assert _ttest_row(unequal_n)["dof"] == pytest.approx(4.012757510454311)
    assert _ttest_p_value(unequal_n) == pytest.approx(0.19938091164431418)

    equal_unequal_n = tTest2SampleEqual(
        [0, 1, 2], [10, 11, 12, 13, 100]
    )
    welch_unequal_n = tTest2SampleUnequal(
        [0, 1, 2], [10, 11, 12, 13, 100]
    )
    assert _ttest_row(equal_unequal_n)["dof"] == pytest.approx(6)
    assert _ttest_p_value(equal_unequal_n) == pytest.approx(0.27744758678033127)
    assert _ttest_row(welch_unequal_n)["dof"] == pytest.approx(4.0085004884134685)
    assert _ttest_p_value(welch_unequal_n) == pytest.approx(0.186507)


def test_paired_design_is_not_silently_changed():
    with pytest.raises(ValueError, match="same length"):
        tTest2SamplePaired([1, 2, 3], [4, 5])
    with pytest.raises(ValueError, match="same length"):
        wilcoxon([1, 2, 3], [4, 5])


def test_tost_bound_is_explicit_and_validated():
    result = TOST([1, 2, 3], [1.1, 2.1, 3.1], bound=1)
    assert result.iloc[0]["bound"] == pytest.approx(1)
    assert result.iloc[0]["pval"] == pytest.approx(0.16610262129985195)

    with pytest.warns(UserWarning, match="bound was not specified"):
        compatibility_result = TOST([1, 2, 3], [1.1, 2.1, 3.1])
    assert compatibility_result.iloc[0]["bound"] == pytest.approx(1)

    with pytest.raises(ValueError, match="greater than zero"):
        TOST([1, 2, 3], [1, 2, 3], bound=0)


def test_effect_size_estimands_are_direct_and_order_invariant():
    assert compute_effsize_none([1, 2, 3], [4, 5, 6]) is None
    assert compute_effsize_hedges([1, 2, 3], [4, 5, 6]) == pytest.approx(-2.4)
    assert compute_effsize_r([1, 2, 3, 4], [1, 2, 3, 4]) == pytest.approx(0.0)
    assert compute_effsize_r([1, 2, 3], [4, 5, 6]) == pytest.approx(
        -0.8783100656536799
    )
    assert compute_effsize_r([3, 1, 2], [6, 4, 5]) == pytest.approx(
        compute_effsize_r([1, 2, 3], [4, 5, 6])
    )
    assert compute_effsize_pointbiserialr([1, 2, 3], [4, 5, 6]) == pytest.approx(
        -0.8783100656536799
    )
    assert compute_effsize_etasquare([1, 2, 3], [4, 5, 6]) == pytest.approx(
        13.5 / 17.5
    )
    assert compute_effsize_AUC([1, 2, 3], [4, 5, 6]) == pytest.approx(0.0)
    assert compute_effsize_CLES([1, 2, 3], [4, 5, 6]) == pytest.approx(0.0)
    assert compute_effsize_AUC([1, 2, 3], [2, 3, 4]) == pytest.approx(2 / 9)
    assert compute_effsize_oddsratio([0, 1, 1], [0, 0, 1]) == pytest.approx(4.0)

    with pytest.raises(ValueError, match="binary"):
        compute_effsize_oddsratio([1, 2, 3], [4, 5, 6])


def test_kruskal_and_variance_tests_use_supplied_groups():
    result = anovakruskal([[1, 2, 3], [4, 5, 6], [7, 8, 9]])
    assert result.statistic == pytest.approx(7.2)
    assert result.pvalue == pytest.approx(0.02732372244729252)

    # Integer input is valid and must not leak SciPy's integer-dtype failure.
    bartlett = BartlettTest([[1, 2, 3], [4, 5, 6]])
    assert bartlett.statistic == pytest.approx(0.0)
    assert bartlett.pvalue == pytest.approx(1.0)

    fligner = FlignerTest([[1, 2, 3], [4, 5, 6]])
    assert fligner.statistic == pytest.approx(0.0)
    assert fligner.pvalue == pytest.approx(1.0)

    groups = [[1, 2, 100], [4, 5, 6]]
    mean_centred = LeveneTest(groups, center="mean")
    median_centred = LeveneTest(groups, center="median")
    assert mean_centred.pvalue != pytest.approx(median_centred.pvalue)
    with pytest.raises(ValueError, match="center"):
        LeveneTest(groups, center="mode")


def test_repeated_measures_subject_column_is_excluded():
    frame = pd.DataFrame(
        {
            "id": [101, 102, 103, 104],
            "A": [1, 2, 3, 4],
            "B": [2, 3, 5, 6],
        }
    )
    result = anovaRM_wide(frame, subject="id")
    assert result.iloc[0]["ddof1"] == 1
    assert result.iloc[0]["ddof2"] == 3
    assert result.iloc[0]["F"] == pytest.approx(27.0)

    with pytest.raises(ValueError, match="Subject column"):
        anovaRM_wide(frame, subject="missing")


def test_linear_regression_validation_and_known_values():
    result = regressionLinear([1, 2, 3, 4], [3, 5, 7, 9])
    assert result.loc[result["names"] == "Intercept", "coef"].iloc[0] == pytest.approx(1.0)
    assert result.loc[result["names"] == "x1", "coef"].iloc[0] == pytest.approx(2.0)

    with pytest.raises(TypeError, match="add_intercept"):
        regressionLinear([1, 2, 3, 4], [3, 5, 7, 9], add_intercept="False")
    with pytest.raises(ValueError, match="Constant predictors"):
        regressionLinear([1, 1, 1, 1], [3, 5, 7, 9])
    with pytest.raises(ValueError, match="rank deficient"):
        regressionLinear(
            [[1, 2], [2, 4], [3, 6], [4, 8]], [1, 2, 3, 4]
        )


def test_logistic_regression_known_values_and_separation():
    result = regressionLogistic(
        [1, 2, 3, 4, 5, 6, 7, 8], [0, 0, 0, 1, 0, 1, 1, 1]
    )
    assert result["names"].tolist() == ["Intercept", "x1"]
    assert result.loc[result["names"] == "Intercept", "coef"].iloc[0] == pytest.approx(
        -5.770320352291221
    )
    assert result.loc[result["names"] == "x1", "coef"].iloc[0] == pytest.approx(
        1.2822934116202713
    )

    with pytest.raises(ValueError, match="binary"):
        regressionLogistic([1, 2, 3, 4], [0, 1, 2, 1])
    with pytest.raises(ValueError, match="separat|converge"):
        regressionLogistic([1, 2, 3, 4], [0, 0, 1, 1])


def test_nonparametric_and_robust_correlation_contracts():
    wilcoxon_result = wilcoxon([1, 2, 3, 4], [2, 3, 4, 6])
    assert len(wilcoxon_result) == 1

    mwu_result = mannWhitneyU([1, 2, 3], [4, 5, 6, 7])
    assert len(mwu_result) == 1

    x = [0.305, -1.040, 0.750, 0.941, -1.951, -1.302,
         0.128, -0.316, -0.017, -0.853, 0.879, 0.778]
    y = [0.338, -0.476, 0.984, 0.511, -1.767, -1.782,
         0.567, -0.341, -0.109, -1.194, 1.491, 0.701]
    for function in (
        correlateBicor,
        correlatePercbend,
        correlateShepherd,
        correlateSkipped,
    ):
        result = function(x, y)
        assert result.iloc[0]["n"] == 12
        assert -1 <= result.iloc[0]["r"] <= 1

    with pytest.raises(ValueError, match="at least 8 complete pairs"):
        correlateShepherd([1, 2, 3], [1, 2, 3])
    with pytest.raises(ValueError, match="constant"):
        correlatePearson([1, 1, 1], [1, 2, 3])


def test_circular_correlation_units_and_known_values():
    statistic, p_value = correlate2cv([0, 1, 2, 3], [0, 1, 2, 3])
    assert statistic == pytest.approx(1.0)
    assert p_value == pytest.approx(0.08984165572748881)

    statistic, p_value = correlate1cv([0, 1, 2, 3], [1, 2, 3, 4])
    assert statistic == pytest.approx(0.9920371530211225)
    assert p_value == pytest.approx(0.1396975673930484)

    with pytest.raises(ValueError, match="radians"):
        correlate2cv([0, 90, 180, 270], [0, 90, 180, 270])
    with pytest.raises(ValueError, match="radians"):
        correlate1cv([0, 90, 180, 270], [1, 2, 3, 4])


def test_distribution_fit_uses_declared_scipy_dependency():
    result = DistributionFit(
        [1, 2, 3, 4, 5, 6], distributions=["norm", "gamma"]
    )
    assert result["distribution"].tolist() == ["norm", "gamma"]
    assert result.iloc[0]["parameters"] == pytest.approx((3.5, 1.707825127659933))
    assert result.iloc[0]["aic"] < result.iloc[1]["aic"]

    with pytest.raises(ValueError, match="Unknown SciPy distribution"):
        DistributionFit([1, 2, 3, 4], distributions=["not-a-distribution"])
    with pytest.raises(ValueError, match="constant"):
        DistributionFit([1, 1, 1, 1])


@pytest.mark.parametrize(
    ("values", "distribution", "returned_parameter_count", "free_parameter_count"),
    [
        # norm estimates location and scale: both returned parameters are free.
        ([1, 2, 3, 4, 5, 6], "norm", 2, 2),
        # gamma returns shape, fixed location, and scale.
        ([1, 2, 3, 4, 5, 6], "gamma", 3, 2),
        # expon returns fixed location and estimated scale.
        ([1, 2, 3, 4, 5, 6], "expon", 2, 1),
        # beta returns two shapes plus fixed location and scale.
        ([0.1, 0.25, 0.4, 0.55, 0.7, 0.9], "beta", 4, 2),
    ],
)
def test_distribution_fit_aic_bic_count_only_free_parameters(
    values, distribution, returned_parameter_count, free_parameter_count
):
    result = DistributionFit(values, distributions=[distribution])
    row = result.iloc[0]

    assert result.columns.tolist() == [
        "distribution",
        "parameters",
        "log_likelihood",
        "aic",
        "bic",
        "ks_statistic",
        "ks_pvalue",
    ]
    assert row["distribution"] == distribution
    assert len(row["parameters"]) == returned_parameter_count
    assert row["aic"] == pytest.approx(
        2 * free_parameter_count - 2 * row["log_likelihood"]
    )
    assert row["bic"] == pytest.approx(
        free_parameter_count * math.log(len(values))
        - 2 * row["log_likelihood"]
    )


def _statistical_shell():
    from sipy import SiPy_Shell

    shell = SiPy_Shell.__new__(SiPy_Shell)
    shell.data = {
        "x": pd.Series([1.0, 2.0, 3.0]),
        "y": pd.Series([4.0, 5.0, 6.0]),
        "z": pd.Series([7.0, 8.0, 9.0]),
        "binary_x": pd.Series([0.0, 1.0, 1.0]),
        "binary_y": pd.Series([0.0, 0.0, 1.0]),
        "frame": pd.DataFrame(
            {
                "id": [101, 102, 103, 104],
                "A": [1.0, 2.0, 3.0, 4.0],
                "B": [2.0, 3.0, 5.0, 6.0],
            }
        ),
        "predictor": pd.Series([1.0, 2.0, 3.0, 4.0]),
        "outcome": pd.Series([2.0, 4.0, 6.0, 8.0]),
    }
    shell.environment = {"separator": ","}
    return shell


def test_statistical_command_labels_map_to_corrected_methods(capsys):
    shell = _statistical_shell()

    kruskal = shell.do_anova(["kruskal", "list", "x", "y", "z"], {})
    assert kruskal.startswith("H = 7.200")

    repeated = shell.do_anova(
        ["rm", "dataframe", "wide", "frame"], {"subject": "id"}
    )
    assert repeated.iloc[0]["ddof1"] == 1

    assert shell.do_compute_effsize(["none", "list", "x", "y"], {}) is None
    point_biserial = shell.do_compute_effsize(
        ["pointbiserialr", "list", "x", "y"], {}
    )
    assert point_biserial == pytest.approx(-0.8783100656536799)
    odds_ratio = shell.do_compute_effsize(
        ["odds-ratio", "list", "binary_x", "binary_y"], {}
    )
    assert odds_ratio == pytest.approx(4.0)

    distance = shell.do_correlate(
        ["distance", "list", "x", "y"], {"seed": "42", "n_boot": "100"}
    )
    assert distance.index.tolist() == ["distance"]

    tost = shell.do_ttest(["tost", "list", "x", "y"], {"bound": "2.5"})
    assert tost.iloc[0]["bound"] == pytest.approx(2.5)

    regression = shell.do_regression(
        ["linear"],
        {"y": "outcome", "x": "predictor", "intercept": "false"},
    )
    assert regression["names"].tolist() == ["x1"]
    assert regression.iloc[0]["coef"] == pytest.approx(2.0)

    levene = shell.do_variance(
        ["levene", "list", "x", "y"], {"center": "median"}
    )
    assert levene.startswith("Statistic =")

    capsys.readouterr()


def test_linear_regression_command_intercept_defaults_are_consistent(capsys):
    shell = _statistical_shell()

    positional = shell.do_regression(
        ["linear", "outcome", "predictor"], {}
    )
    keyword_default = shell.do_regression(
        ["linear"], {"y": "outcome", "x": "predictor"}
    )
    keyword_true = shell.do_regression(
        ["linear"],
        {"y": "outcome", "x": "predictor", "intercept": "true"},
    )
    keyword_false = shell.do_regression(
        ["linear"],
        {"y": "outcome", "x": "predictor", "intercept": "false"},
    )

    for result in (positional, keyword_default, keyword_true):
        assert result["names"].tolist() == ["Intercept", "x1"]
    assert keyword_false["names"].tolist() == ["x1"]
    assert positional["coef"].tolist() == pytest.approx(
        keyword_default["coef"].tolist()
    )
    assert positional["coef"].tolist() == pytest.approx([0.0, 2.0])

    capsys.readouterr()
