'''!
libsipy (Base): Base Collection of Functions for SiPy

Date created: 9th September 2022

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
import math
import warnings

import numpy as np
import pandas as pd
import pingouin
from scipy import stats


def _as_1d_float(values, name="values", allow_dataframe=False):
    """Return *values* as a one-dimensional float array.

    Strings and other non-numeric objects are rejected rather than being
    silently coerced.  A DataFrame is accepted only where the public
    contract explicitly says that its values are pooled.
    """
    if isinstance(values, pd.DataFrame):
        if not allow_dataframe:
            raise TypeError(f"{name} must be one-dimensional, not a DataFrame")
        values = values.to_numpy()
        if values.ndim != 2:
            raise TypeError(f"{name} must be one-dimensional")
        values = values.ravel()
    elif isinstance(values, pd.Series):
        values = values.to_numpy()

    if isinstance(values, (str, bytes, dict)):
        raise TypeError(f"{name} must be a one-dimensional numeric sequence")

    array = np.asarray(values)
    if array.ndim != 1:
        raise ValueError(f"{name} must be one-dimensional")
    if array.dtype.kind in "USO" or array.dtype.kind == "c":
        raise TypeError(f"{name} must contain real numeric values")
    try:
        return array.astype(float, copy=False)
    except (TypeError, ValueError) as exc:
        raise TypeError(f"{name} must contain real numeric values") from exc


def _validate_finite(array, name):
    if np.isinf(array).any():
        raise ValueError(f"{name} must not contain infinite values")
    return array


def _clean_independent(x, y, minimum=2):
    """Remove missing values independently from two samples."""
    x_array = _validate_finite(_as_1d_float(x, "x"), "x")
    y_array = _validate_finite(_as_1d_float(y, "y"), "y")
    x_array = x_array[~np.isnan(x_array)]
    y_array = y_array[~np.isnan(y_array)]
    if x_array.size < minimum or y_array.size < minimum:
        raise ValueError(
            f"x and y must each contain at least {minimum} non-missing observations"
        )
    return x_array, y_array


def _clean_paired(x, y, minimum=2):
    """Remove incomplete pairs without changing the paired design."""
    x_array = _validate_finite(_as_1d_float(x, "x"), "x")
    y_array = _validate_finite(_as_1d_float(y, "y"), "y")
    if x_array.size != y_array.size:
        raise ValueError("Paired samples x and y must have the same length")
    complete = ~(np.isnan(x_array) | np.isnan(y_array))
    x_array = x_array[complete]
    y_array = y_array[complete]
    if x_array.size < minimum:
        raise ValueError(
            f"Paired samples must contain at least {minimum} complete pairs"
        )
    return x_array, y_array


def _clean_groups(values, minimum=1):
    """Validate an iterable of groups and remove missing values per group."""
    if isinstance(values, (str, bytes, dict, pd.DataFrame, pd.Series)):
        raise TypeError("values must be an iterable containing one sequence per group")
    try:
        raw_groups = list(values)
    except TypeError as exc:
        raise TypeError(
            "values must be an iterable containing one sequence per group"
        ) from exc
    if len(raw_groups) < 2:
        raise ValueError("At least two groups are required")

    groups = []
    for index, group in enumerate(raw_groups, start=1):
        array = _validate_finite(
            _as_1d_float(group, f"group {index}"), f"group {index}"
        )
        array = array[~np.isnan(array)]
        if array.size < minimum:
            raise ValueError(
                f"Each group must contain at least {minimum} non-missing observations"
            )
        groups.append(array)
    return groups


def _descriptive_values(values):
    array = _as_1d_float(values)
    if array.size == 0:
        raise ValueError("values must not be empty")
    return array


def arithmeticMean(values=(1, 2, 3, 4, 5)):
    """Arithmetic mean.  Missing values propagate as NaN."""
    array = _descriptive_values(values)
    if np.isnan(array).any():
        return float("nan")
    return float(np.mean(array))


def geometricMean(values=(1, 2, 3, 4, 5)):
    """Geometric mean for non-negative values.

    Negative values are outside the real geometric-mean domain and raise
    ``ValueError``.  A zero gives zero; missing values propagate as NaN.
    """
    array = _descriptive_values(values)
    if np.isnan(array).any():
        return float("nan")
    if np.any(array < 0):
        raise ValueError("Geometric mean is undefined for negative values")
    if np.any(array == 0):
        return 0.0
    return float(stats.gmean(array))


def harmonicMean(values=(1, 2, 3, 4, 5)):
    """Harmonic mean for non-negative values.

    Negative values raise ``ValueError``.  A zero gives zero; missing
    values propagate as NaN.
    """
    array = _descriptive_values(values)
    if np.isnan(array).any():
        return float("nan")
    if np.any(array < 0):
        raise ValueError("Harmonic mean is undefined for negative values")
    if np.any(array == 0):
        return 0.0
    return float(stats.hmean(array))


def kurtosis(values=(1, 2, 3, 4, 5)):
    """Biased Fisher excess kurtosis of the observed values.

    This is the population-moment definition used by
    ``scipy.stats.describe``; it is not the adjusted sample kurtosis
    returned by pandas.  Constant samples and samples with fewer than two
    observations return NaN.  Missing values propagate as NaN.
    """
    array = _descriptive_values(values)
    if array.size < 2 or np.isnan(array).any() or np.all(array == array[0]):
        return float("nan")
    return float(stats.kurtosis(array, fisher=True, bias=True))


def skew(values=(1, 2, 3, 4, 5)):
    """Biased Fisher-Pearson skewness of the observed values.

    This is the population-moment definition used by
    ``scipy.stats.describe``; it is not the adjusted sample skewness
    returned by pandas.  Constant samples and samples with fewer than two
    observations return NaN.  Missing values propagate as NaN.
    """
    array = _descriptive_values(values)
    if array.size < 2 or np.isnan(array).any() or np.all(array == array[0]):
        return float("nan")
    return float(stats.skew(array, bias=True))


def standardDeviation(values=(1, 2, 3, 4, 5)):
    """Sample standard deviation (denominator ``n - 1``).

    A single observation returns NaN; missing values propagate as NaN.
    """
    array = _descriptive_values(values)
    if array.size < 2 or np.isnan(array).any():
        return float("nan")
    return float(np.std(array, ddof=1))


def standardError(values=(1, 2, 3, 4, 5)):
    """Standard error of the mean, ``sample SD / sqrt(n)``.

    A single observation returns NaN; missing values propagate as NaN.
    """
    array = _descriptive_values(values)
    if array.size < 2 or np.isnan(array).any():
        return float("nan")
    return float(np.std(array, ddof=1) / math.sqrt(array.size))


def variance(values=(1, 2, 3, 4, 5)):
    """Sample variance (denominator ``n - 1``).

    A single observation returns NaN; missing values propagate as NaN.
    """
    array = _descriptive_values(values)
    if array.size < 2 or np.isnan(array).any():
        return float("nan")
    return float(np.var(array, ddof=1))


def _normality_values(values):
    array = _as_1d_float(values, allow_dataframe=True)
    if array.size == 0:
        raise ValueError("values must not be empty")
    _validate_finite(array, "values")
    return array


def jarqueBeraNormalityTest(values=(1, 2, 3, 4, 5)):
    """Jarque-Bera normality test.

    A DataFrame is pooled into one sample.  Missing values return
    ``(NaN, NaN)``.  The chi-square p-value is asymptotic, so samples
    with fewer than five observations emit a warning.
    """
    array = _normality_values(values)
    if np.isnan(array).any() or np.all(array == array[0]):
        return (float("nan"), float("nan"))
    if array.size < 5:
        warnings.warn(
            "Jarque-Bera p-values use an asymptotic approximation and are "
            "unreliable for fewer than 5 observations",
            UserWarning,
            stacklevel=2,
        )
    result = stats.jarque_bera(array)
    return (float(result.statistic), float(result.pvalue))


def kurtosisNormalityTest(values=(1, 2, 3, 4, 5)):
    """Anscombe-Glynn kurtosis normality test.

    A DataFrame is pooled into one sample.  At least five observations
    are required; smaller, constant, or missing-value samples return
    ``(NaN, NaN)``.
    """
    array = _normality_values(values)
    if array.size < 5:
        warnings.warn(
            "Kurtosis normality test requires at least 5 observations",
            UserWarning,
            stacklevel=2,
        )
        return (float("nan"), float("nan"))
    if np.isnan(array).any() or np.all(array == array[0]):
        return (float("nan"), float("nan"))
    result = stats.kurtosistest(array)
    return (float(result.statistic), float(result.pvalue))


def shapiroWilkNormalityTest(values=(1, 2, 3, 4, 5)):
    """Shapiro-Wilk normality test.

    A DataFrame is pooled into one sample.  Constant samples with at
    least three observations and samples containing missing values
    return ``(NaN, NaN)``.  SciPy warns that p-values may be inaccurate
    for more than 5,000 observations.
    """
    array = _as_1d_float(values, allow_dataframe=True)
    _validate_finite(array, "values")
    if array.size == 0:
        warnings.warn(
            "Shapiro-Wilk test requires at least 3 observations",
            UserWarning,
            stacklevel=2,
        )
        return (float("nan"), float("nan"))
    if array.size >= 3 and (
        np.isnan(array).any() or np.all(array == array[0])
    ):
        return (float("nan"), float("nan"))
    if array.size < 3:
        warnings.warn(
            "Shapiro-Wilk test requires at least 3 observations",
            UserWarning,
            stacklevel=2,
        )
    result = stats.shapiro(array)
    return (float(result.statistic), float(result.pvalue))


def skewNormalityTest(values=(1, 2, 3, 4, 5)):
    """D'Agostino skewness normality test.

    A DataFrame is pooled into one sample.  At least eight observations
    are required; smaller, constant, or missing-value samples return
    ``(NaN, NaN)``.
    """
    array = _normality_values(values)
    if array.size < 8:
        warnings.warn(
            "Skewness normality test requires at least 8 observations",
            UserWarning,
            stacklevel=2,
        )
        return (float("nan"), float("nan"))
    if np.isnan(array).any() or np.all(array == array[0]):
        return (float("nan"), float("nan"))
    result = stats.skewtest(array)
    return (float(result.statistic), float(result.pvalue))


def _regression_design(X, y):
    """Validate a regression design and return matrix, outcome, and names."""
    if isinstance(X, pd.DataFrame):
        names = [str(column) for column in X.columns]
        matrix = X.to_numpy()
    elif isinstance(X, pd.Series):
        names = [str(X.name) if X.name is not None else "x1"]
        matrix = X.to_numpy().reshape(-1, 1)
    else:
        matrix = np.asarray(X)
        if matrix.ndim == 1:
            matrix = matrix.reshape(-1, 1)
            names = ["x1"]
        elif matrix.ndim == 2:
            names = [f"x{index}" for index in range(1, matrix.shape[1] + 1)]
        else:
            raise ValueError("X must be one- or two-dimensional")

    if matrix.dtype.kind in "USO" or matrix.dtype.kind == "c":
        raise TypeError("X must contain real numeric values")
    try:
        matrix = matrix.astype(float, copy=False)
    except (TypeError, ValueError) as exc:
        raise TypeError("X must contain real numeric values") from exc

    outcome = _as_1d_float(y, "y")
    if matrix.shape[0] != outcome.size:
        raise ValueError("X and y must contain the same number of observations")
    if matrix.shape[1] == 0:
        raise ValueError("X must contain at least one predictor")
    if outcome.size < 3:
        raise ValueError("Regression requires at least 3 observations")
    if not np.isfinite(matrix).all() or not np.isfinite(outcome).all():
        raise ValueError("Regression inputs must not contain missing or infinite values")
    return matrix, outcome, names


def regressionLinear(X, y, add_intercept=True):
    """Ordinary least-squares linear regression.

    ``add_intercept`` must be a boolean.  Missing or infinite values,
    constant predictors when an intercept is fitted, and rank-deficient
    designs raise ``ValueError`` instead of being silently altered.
    """
    if not isinstance(add_intercept, (bool, np.bool_)):
        raise TypeError("add_intercept must be True or False")
    matrix, outcome, names = _regression_design(X, y)
    if add_intercept and np.any(np.ptp(matrix, axis=0) == 0):
        raise ValueError(
            "Constant predictors are collinear with the intercept; remove them "
            "or fit without an intercept"
        )
    design = (
        np.column_stack([np.ones(outcome.size), matrix])
        if add_intercept
        else matrix
    )
    if np.linalg.matrix_rank(design) < design.shape[1]:
        raise ValueError("Regression design is rank deficient; coefficients are not identifiable")
    if outcome.size <= design.shape[1]:
        raise ValueError("Regression requires more observations than fitted coefficients")

    predictor_frame = pd.DataFrame(matrix, columns=names)
    return pingouin.linear_regression(
        predictor_frame, outcome, add_intercept=bool(add_intercept)
    )


def regressionLogistic(X, y):
    """Binary logistic regression with an intercept.

    The outcome must be coded 0/1 and contain both classes.  Missing or
    infinite values, constant predictors, rank-deficient designs, and
    perfect separation raise ``ValueError``.  The returned DataFrame has
    ``names``, ``coef``, ``se``, ``z``, ``pval``, ``CI2.5``, and
    ``CI97.5`` columns.
    """
    matrix, outcome, names = _regression_design(X, y)
    if not np.all(np.isin(outcome, [0.0, 1.0])):
        raise ValueError("Logistic regression outcome y must be binary and coded 0/1")
    if np.unique(outcome).size != 2:
        raise ValueError("Logistic regression outcome y must contain both classes")
    if np.any(np.ptp(matrix, axis=0) == 0):
        raise ValueError("Constant predictors are collinear with the intercept; remove them")

    design = np.column_stack([np.ones(outcome.size), matrix])
    if np.linalg.matrix_rank(design) < design.shape[1]:
        raise ValueError("Regression design is rank deficient; coefficients are not identifiable")
    if outcome.size <= design.shape[1]:
        raise ValueError("Logistic regression requires more observations than fitted coefficients")

    try:
        import statsmodels.api as sm
        from statsmodels.tools.sm_exceptions import PerfectSeparationError
    except ImportError as exc:
        raise ImportError(
            "Logistic regression requires the statsmodels package"
        ) from exc

    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            fitted = sm.Logit(outcome, design).fit(disp=False)
    except PerfectSeparationError as exc:
        raise ValueError(
            "Logistic regression cannot be fitted because the outcome is perfectly separated"
        ) from exc
    except Warning as exc:
        raise ValueError(f"Logistic regression did not converge reliably: {exc}") from exc

    confidence_interval = np.asarray(fitted.conf_int(alpha=0.05), dtype=float)
    return pd.DataFrame(
        {
            "names": ["Intercept"] + names,
            "coef": np.asarray(fitted.params, dtype=float),
            "se": np.asarray(fitted.bse, dtype=float),
            "z": np.asarray(fitted.tvalues, dtype=float),
            "pval": np.asarray(fitted.pvalues, dtype=float),
            "CI2.5": confidence_interval[:, 0],
            "CI97.5": confidence_interval[:, 1],
        }
    )


def wilcoxon(x=(1, 2, 3, 4, 5), y=(1, 2, 3, 4, 6)):
    """Two-sided Wilcoxon signed-rank test for paired samples.

    Incomplete pairs are removed.  Unequal sample lengths raise
    ``ValueError`` rather than changing the design.
    """
    x_array, y_array = _clean_paired(x, y)
    return pingouin.wilcoxon(x_array, y_array, alternative="two-sided")


def mannWhitneyU(x=(1, 2, 3, 4, 5), y=(1, 2, 3, 4, 6)):
    """Two-sided Mann-Whitney U test for independent samples.

    Missing values are removed independently from each sample.
    """
    x_array, y_array = _clean_independent(x, y, minimum=1)
    return pingouin.mwu(x_array, y_array, alternative="two-sided")


def compute_effsize_none(x=(1, 2, 3, 4, 5), y=(1, 2, 3, 4, 5)):
    """Return ``None`` to indicate that no effect size was requested.

    Inputs are still validated.  Unlike Pingouin's internal ``none``
    conversion type, this does not return Cohen's d under a misleading
    label.
    """
    _clean_independent(x, y, minimum=1)
    return None


def compute_effsize_cohen(x=(1, 2, 3, 4, 5), y=(1, 2, 3, 4, 5)):
    """Cohen's d for independent samples, signed as mean(x) - mean(y)."""
    x_array, y_array = _clean_independent(x, y)
    return float(
        pingouin.compute_effsize(x_array, y_array, paired=False, eftype="cohen")
    )


def compute_effsize_hedges(x=(1, 2, 3, 4, 5), y=(1, 2, 3, 4, 5)):
    """Hedges' g for independent samples, signed as mean(x) - mean(y)."""
    x_array, y_array = _clean_independent(x, y)
    return float(
        pingouin.compute_effsize(x_array, y_array, paired=False, eftype="hedges")
    )


def compute_effsize_r(x=(1, 2, 3, 4, 5), y=(1, 2, 3, 4, 5)):
    """Correlation effect size for an independent-groups contrast.

    This is the signed value ``sqrt(t^2 / (t^2 + df))`` from Student's
    independent-samples t-test.  It is invariant to reordering either
    independent sample; it is not the Pearson correlation between
    arbitrarily paired observations.
    """
    x_array, y_array = _clean_independent(x, y)
    t_statistic = float(stats.ttest_ind(x_array, y_array, equal_var=True).statistic)
    degrees_freedom = x_array.size + y_array.size - 2
    if not np.isfinite(t_statistic):
        if np.isinf(t_statistic):
            return float(np.sign(t_statistic))
        return float("nan")
    return float(
        np.sign(t_statistic)
        * math.sqrt(t_statistic**2 / (t_statistic**2 + degrees_freedom))
    )


def compute_effsize_pointbiserialr(x=(1, 2, 3, 4, 5), y=(1, 2, 3, 4, 5)):
    """Point-biserial correlation between group membership and outcome.

    Group ``x`` is coded 1 and group ``y`` is coded 0, so the sign
    follows mean(x) - mean(y).
    """
    x_array, y_array = _clean_independent(x, y, minimum=1)
    outcome = np.concatenate([x_array, y_array])
    if np.all(outcome == outcome[0]):
        return float("nan")
    group = np.concatenate(
        [np.ones(x_array.size), np.zeros(y_array.size)]
    )
    return float(np.corrcoef(group, outcome)[0, 1])


def compute_effsize_etasquare(x=(1, 2, 3, 4, 5), y=(1, 2, 3, 4, 5)):
    """Eta-square, ``SS_between / SS_total``, for two independent groups."""
    x_array, y_array = _clean_independent(x, y, minimum=1)
    outcome = np.concatenate([x_array, y_array])
    grand_mean = np.mean(outcome)
    ss_total = np.sum((outcome - grand_mean) ** 2)
    if ss_total == 0:
        return float("nan")
    ss_between = (
        x_array.size * (np.mean(x_array) - grand_mean) ** 2
        + y_array.size * (np.mean(y_array) - grand_mean) ** 2
    )
    return float(ss_between / ss_total)


def compute_effsize_oddsratio(x=(0, 0, 1, 1), y=(0, 0, 0, 1)):
    """Odds ratio for binary samples, ``odds(x) / odds(y)``.

    Both samples must be coded 0/1.  No continuity correction is
    applied, so zero cells can produce zero, infinity, or NaN.
    """
    x_array, y_array = _clean_independent(x, y, minimum=1)
    if not (
        np.all(np.isin(x_array, [0.0, 1.0]))
        and np.all(np.isin(y_array, [0.0, 1.0]))
    ):
        raise ValueError("Odds ratio requires binary samples coded 0/1")
    x_events = np.sum(x_array == 1)
    x_non_events = np.sum(x_array == 0)
    y_events = np.sum(y_array == 1)
    y_non_events = np.sum(y_array == 0)
    numerator = x_events * y_non_events
    denominator = x_non_events * y_events
    if denominator == 0:
        return float("inf") if numerator > 0 else float("nan")
    return float(numerator / denominator)


def _pairwise_superiority(x_array, y_array):
    comparisons = x_array[:, None] - y_array[None, :]
    return float(
        (np.sum(comparisons > 0) + 0.5 * np.sum(comparisons == 0))
        / comparisons.size
    )


def compute_effsize_AUC(x=(1, 2, 3, 4, 5), y=(1, 2, 3, 4, 5)):
    """Empirical AUC, ``P(x > y) + 0.5 * P(x = y)``."""
    x_array, y_array = _clean_independent(x, y, minimum=1)
    return _pairwise_superiority(x_array, y_array)


def compute_effsize_CLES(x=(1, 2, 3, 4, 5), y=(1, 2, 3, 4, 5)):
    """Common-language effect size, ``P(x > y) + 0.5 * P(x = y)``."""
    x_array, y_array = _clean_independent(x, y, minimum=1)
    return _pairwise_superiority(x_array, y_array)


def _correlation(x, y, method, minimum=3):
    x_array, y_array = _clean_paired(x, y, minimum=minimum)
    if np.all(x_array == x_array[0]) or np.all(y_array == y_array[0]):
        raise ValueError("Correlation is undefined when either variable is constant")
    try:
        return pingouin.corr(
            x_array, y_array, alternative="two-sided", method=method
        )
    except (np.linalg.LinAlgError, IndexError) as exc:
        raise ValueError(
            f"{method} correlation could not be calculated for these data; "
            "the covariance structure may be singular or the sample may be too small"
        ) from exc


def correlatePearson(x=(1, 2, 3, 4, 5), y=(1, 2, 3, 4, 6)):
    """Two-sided Pearson correlation; incomplete pairs are removed."""
    return _correlation(x, y, "pearson")


def correlateSpearman(x=(1, 2, 3, 4, 5), y=(1, 2, 3, 4, 6)):
    """Two-sided Spearman rank correlation; incomplete pairs are removed."""
    return _correlation(x, y, "spearman")


def correlateKendall(x=(1, 2, 3, 4, 5), y=(1, 2, 3, 4, 6)):
    """Two-sided Kendall tau-b correlation; incomplete pairs are removed."""
    return _correlation(x, y, "kendall")


def correlateBicor(x=(1, 2, 3, 4, 5), y=(1, 2, 3, 4, 6)):
    """Two-sided biweight midcorrelation; at least five pairs are required."""
    return _correlation(x, y, "bicor", minimum=5)


def correlatePercbend(x=(1, 2, 3, 4, 5), y=(1, 2, 3, 4, 6)):
    """Two-sided percentage-bend correlation; at least five pairs are required."""
    return _correlation(x, y, "percbend", minimum=5)


def correlateShepherd(x=(1, 2, 3, 4, 5, 6, 7, 8), y=(1, 2, 3, 4, 6, 7, 8, 9)):
    """Two-sided Shepherd's pi correlation; at least eight pairs are required."""
    return _correlation(x, y, "shepherd", minimum=8)


def correlateSkipped(x=(1, 2, 3, 4, 5, 6, 7, 8), y=(1, 2, 3, 4, 6, 7, 8, 9)):
    """Two-sided skipped correlation; at least eight pairs are required."""
    return _correlation(x, y, "skipped", minimum=8)


def correlateDistance(
    x=(1, 2, 3, 4, 5),
    y=(1, 4, 9, 16, 25),
    alternative="greater",
    n_boot=1000,
    seed=42,
):
    """Distance correlation with a bootstrap p-value.

    Incomplete pairs are removed.  The result is a one-row DataFrame
    indexed ``distance`` with ``n``, ``r`` (distance correlation),
    ``p-val``, ``alternative``, ``n_boot``, and ``seed`` columns.  The
    default seed makes the bootstrap p-value reproducible.
    """
    if alternative not in ("greater", "less", "two-sided"):
        raise ValueError("alternative must be 'greater', 'less', or 'two-sided'")
    if isinstance(n_boot, bool) or not isinstance(n_boot, (int, np.integer)):
        raise TypeError("n_boot must be an integer")
    if n_boot < 0:
        raise ValueError("n_boot must not be negative")
    x_array, y_array = _clean_paired(x, y, minimum=3)
    dcor, p_value = pingouin.distance_corr(
        x_array,
        y_array,
        alternative=alternative,
        n_boot=int(n_boot),
        seed=seed,
    )
    return pd.DataFrame(
        {
            "n": [x_array.size],
            "r": [float(dcor)],
            "p-val": [float(p_value)],
            "alternative": [alternative],
            "n_boot": [int(n_boot)],
            "seed": [seed],
        },
        index=["distance"],
    )


def _validate_angles(array, name):
    if np.any((array < 0) | (array > 2 * np.pi)):
        raise ValueError(f"{name} angles must be in radians between 0 and 2*pi")
    return array


def correlate2cv(x=(0, 1, 2, 3), y=(0, 1, 2, 3), correction_uniform=False):
    """Circular-circular correlation for two angular variables in radians."""
    if not isinstance(correction_uniform, (bool, np.bool_)):
        raise TypeError("correction_uniform must be True or False")
    x_array, y_array = _clean_paired(x, y, minimum=3)
    _validate_angles(x_array, "x")
    _validate_angles(y_array, "y")
    result = pingouin.circ_corrcc(
        x_array, y_array, correction_uniform=bool(correction_uniform)
    )
    return (float(result[0]), float(result[1]))


def correlate1cv(x=(0, 1, 2, 3), y=(1, 2, 3, 4)):
    """Circular-linear correlation.

    ``x`` is the angular variable and must be in radians between 0 and
    ``2*pi``; ``y`` is the linear variable.
    """
    x_array, y_array = _clean_paired(x, y, minimum=3)
    _validate_angles(x_array, "x")
    result = pingouin.circ_corrcl(x_array, y_array)
    return (float(result[0]), float(result[1]))


def tTest1Sample(values=(1, 2, 3, 4, 5), mu=0):
    """Two-sided one-sample t-test against population mean ``mu``.

    Missing values are removed.  The Pingouin result uses a 95%
    confidence interval and Bayes-factor prior scale ``r=0.707``.
    """
    array = _validate_finite(_as_1d_float(values), "values")
    array = array[~np.isnan(array)]
    if array.size < 2:
        raise ValueError("One-sample t-test requires at least 2 non-missing observations")
    try:
        mu_value = float(mu)
    except (TypeError, ValueError) as exc:
        raise TypeError("mu must be numeric") from exc
    if not math.isfinite(mu_value):
        raise ValueError("mu must be finite")
    return pingouin.ttest(array, mu_value)


def tTest2SampleEqual(x=(1, 2, 3, 4, 5), y=(1, 2, 3, 4, 6)):
    """Two-sided Student independent-samples t-test.

    This always uses the pooled-variance test, regardless of whether
    the sample sizes are equal.  Missing values are removed from each
    sample independently.
    """
    x_array, y_array = _clean_independent(x, y)
    return pingouin.ttest(
        x_array,
        y_array,
        paired=False,
        alternative="two-sided",
        correction=False,
        r=0.707,
        confidence=0.95,
    )


def tTest2SampleUnequal(x=(1, 2, 3, 4, 5), y=(1, 2, 3, 4, 6)):
    """Two-sided Welch independent-samples t-test.

    This always uses Welch's separate-variance test, regardless of
    whether the sample sizes are equal.  Missing values are removed
    from each sample independently.
    """
    x_array, y_array = _clean_independent(x, y)
    return pingouin.ttest(
        x_array,
        y_array,
        paired=False,
        alternative="two-sided",
        correction=True,
        r=0.707,
        confidence=0.95,
    )


def tTest2SamplePaired(x=(1, 2, 3, 4, 5), y=(1, 2, 3, 4, 6)):
    """Two-sided paired-samples t-test.

    Sample lengths must match.  Incomplete pairs are removed; the test
    never silently becomes an independent-samples test.
    """
    x_array, y_array = _clean_paired(x, y)
    return pingouin.ttest(
        x_array,
        y_array,
        paired=True,
        alternative="two-sided",
        correction=False,
        r=0.707,
        confidence=0.95,
    )


def TOST(x=(1, 2, 3, 4, 5), y=(1, 2, 3, 4, 6), bound=None, paired=False, correction=False):
    """Two one-sided tests for equivalence of means.

    ``bound`` is the equivalence margin in the same units as ``x`` and
    ``y`` and should be specified from subject-matter considerations.
    For compatibility, omitting it uses ``bound=1`` and emits a warning.
    ``correction=True`` selects Welch's test for independent samples.
    """
    if bound is None:
        warnings.warn(
            "TOST bound was not specified; using the compatibility default "
            "bound=1 in the units of x and y",
            UserWarning,
            stacklevel=2,
        )
        bound = 1.0
    try:
        bound_value = float(bound)
    except (TypeError, ValueError) as exc:
        raise TypeError("bound must be numeric") from exc
    if not math.isfinite(bound_value) or bound_value <= 0:
        raise ValueError("bound must be finite and greater than zero")
    if not isinstance(paired, (bool, np.bool_)):
        raise TypeError("paired must be True or False")
    if not isinstance(correction, (bool, np.bool_)):
        raise TypeError("correction must be True or False")

    if paired:
        x_array, y_array = _clean_paired(x, y)
    else:
        x_array, y_array = _clean_independent(x, y)
    return pingouin.tost(
        x_array,
        y_array,
        bound=bound_value,
        paired=bool(paired),
        correction=bool(correction),
    )


def anova1way(values):
    """Classical one-way ANOVA for an iterable of groups.

    Missing values are removed within each group.  This test assumes
    equal population variances; use Kruskal-Wallis or another robust
    method when that assumption is not defensible.
    """
    groups = _clean_groups(values, minimum=1)
    if sum(group.size for group in groups) <= len(groups):
        raise ValueError("One-way ANOVA requires within-group degrees of freedom")
    return stats.f_oneway(*groups)


def anovaRM_wide(data, subject=None, conditions=None):
    """One-way repeated-measures ANOVA for wide-format data.

    Each selected condition column is one repeated measure and each row
    is one subject.  Use ``subject`` to name and exclude a subject-ID
    column, and ``conditions`` to select condition columns explicitly.
    Without ``conditions``, every remaining column must be numeric.
    Rows with missing condition values are removed listwise.
    """
    if not isinstance(data, pd.DataFrame):
        raise TypeError("data must be a pandas DataFrame in wide format")
    frame = data.copy()
    if subject is not None:
        if subject not in frame.columns:
            raise ValueError(f"Subject column {subject!r} is not in data")
        frame = frame.drop(columns=[subject])
    if conditions is not None:
        if isinstance(conditions, (str, bytes)):
            raise TypeError("conditions must be an iterable of column names")
        condition_list = list(conditions)
        missing = [column for column in condition_list if column not in frame.columns]
        if missing:
            raise ValueError(f"Condition columns not in data: {missing}")
        frame = frame.loc[:, condition_list]
    if frame.shape[1] < 2:
        raise ValueError("Repeated-measures ANOVA requires at least two condition columns")

    numeric = frame.apply(pd.to_numeric, errors="coerce")
    invalid_columns = [
        column
        for column in frame.columns
        if frame[column].notna().any() and numeric[column].isna().any()
    ]
    # A column that was entirely non-numeric is also invalid, even though
    # the check above cannot distinguish it from an all-missing column.
    invalid_columns.extend(
        column
        for column in frame.columns
        if not pd.api.types.is_numeric_dtype(frame[column])
        and column not in invalid_columns
    )
    if invalid_columns:
        raise TypeError(
            "Repeated-measures condition columns must be numeric; "
            f"check {invalid_columns} or exclude identifier columns with subject="
        )
    numeric = numeric.dropna(axis=0, how="any")
    if numeric.shape[0] < 3:
        raise ValueError(
            "Repeated-measures ANOVA requires at least three complete subjects"
        )
    if not np.isfinite(numeric.to_numpy(dtype=float)).all():
        raise ValueError("Repeated-measures data must not contain infinite values")
    return pingouin.rm_anova(numeric)


def anovakruskal(values):
    """Kruskal-Wallis H test for an iterable of groups.

    Missing values are removed within each group.  The null hypothesis
    is that the group distributions are identical; under a common-shape
    assumption this is interpreted as equal medians.
    """
    groups = _clean_groups(values, minimum=1)
    return stats.kruskal(*groups)


def BartlettTest(values):
    """Bartlett test for equal variances across groups.

    Integer groups are converted to float before calling SciPy.
    Missing values are removed within each group.
    """
    groups = _clean_groups(values, minimum=2)
    return stats.bartlett(*groups)


def FlignerTest(values):
    """Fligner-Killeen test for equal variances across groups.

    Missing values are removed within each group.
    """
    groups = _clean_groups(values, minimum=2)
    return stats.fligner(*groups)


def LeveneTest(values, center="mean"):
    """Levene test for equal variances across groups.

    ``center`` may be ``"mean"`` (the historical SiPy default),
    ``"median"`` (Brown-Forsythe), or ``"trimmed"``.  Missing values
    are removed within each group.
    """
    if center not in ("mean", "median", "trimmed"):
        raise ValueError("center must be 'mean', 'median', or 'trimmed'")
    groups = _clean_groups(values, minimum=2)
    return stats.levene(*groups, center=center)


_DISTRIBUTION_FIT_CANDIDATES = (
    "norm",
    "lognorm",
    "gamma",
    "expon",
    "weibull_min",
    "beta",
    "uniform",
    "logistic",
    "laplace",
    "t",
    "chi2",
)


def DistributionFit(values=(1, 2, 3, 4, 5), distributions="all"):
    """Fit candidate distributions by maximum likelihood using SciPy.

    ``distributions`` may be ``"all"`` for SiPy's supported candidate
    set, one SciPy distribution name, or an iterable of names.  The
    returned DataFrame is sorted by AIC and contains fitted parameters,
    log-likelihood, AIC, BIC, and Kolmogorov-Smirnov statistics.  The
    KS p-value is descriptive because parameters are estimated from the
    same data.  Missing and infinite values are rejected.
    """
    array = _validate_finite(_as_1d_float(values), "values")
    if np.isnan(array).any():
        raise ValueError("Distribution fitting does not accept missing values")
    if array.size < 3:
        raise ValueError("Distribution fitting requires at least 3 observations")
    if np.all(array == array[0]):
        raise ValueError("Distribution fitting is undefined for constant values")

    if isinstance(distributions, str):
        names = (
            list(_DISTRIBUTION_FIT_CANDIDATES)
            if distributions.lower() == "all"
            else [distributions]
        )
    else:
        try:
            names = list(distributions)
        except TypeError as exc:
            raise TypeError(
                "distributions must be 'all', a distribution name, or an iterable of names"
            ) from exc
    if not names or not all(isinstance(name, str) for name in names):
        raise ValueError("distributions must contain at least one distribution name")

    rows = []
    failures = []
    for name in names:
        distribution = getattr(stats, name, None)
        if distribution is None or not hasattr(distribution, "fit"):
            raise ValueError(f"Unknown SciPy distribution: {name}")
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                fit_kwargs = {}
                if name in {"lognorm", "gamma", "expon", "weibull_min", "chi2"}:
                    if np.any(array <= 0):
                        raise ValueError("distribution support requires positive values")
                    fit_kwargs["floc"] = 0
                elif name == "beta":
                    if np.any((array <= 0) | (array >= 1)):
                        raise ValueError("beta support requires values between 0 and 1")
                    fit_kwargs.update({"floc": 0, "fscale": 1})
                parameters = tuple(
                    float(value) for value in distribution.fit(array, **fit_kwargs)
                )
                log_likelihood = float(np.sum(distribution.logpdf(array, *parameters)))
                ks_result = stats.kstest(array, distribution.cdf, args=parameters)
            if not np.isfinite(log_likelihood):
                raise ValueError("non-finite log-likelihood")
        except Exception as exc:  # Candidate-specific fitting failures are reported together.
            failures.append(f"{name}: {exc}")
            continue
        # SciPy returns fixed parameters too; AIC/BIC penalise only the
        # parameters freely estimated under the fitting constraints.
        parameter_count = len(parameters) - len(fit_kwargs)
        rows.append(
            {
                "distribution": name,
                "parameters": parameters,
                "log_likelihood": log_likelihood,
                "aic": 2 * parameter_count - 2 * log_likelihood,
                "bic": parameter_count * math.log(array.size) - 2 * log_likelihood,
                "ks_statistic": float(ks_result.statistic),
                "ks_pvalue": float(ks_result.pvalue),
            }
        )

    if not rows:
        raise ValueError(
            "No candidate distribution could be fitted: " + "; ".join(failures)
        )
    result = pd.DataFrame(rows).sort_values("aic").reset_index(drop=True)
    result.attrs["failed_distributions"] = failures
    return result
