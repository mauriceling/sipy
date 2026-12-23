"""Structured-result adapters for Python statistical functions (P17-03 I04).

Each adapter calls the existing legacy function in ``libsipy.base``,
captures its actual analytical return value, and converts it into the
common schema-1.0 envelope from ``libsipy.results``.  Legacy functions
are unchanged.  Exceptions from legacy functions propagate unchanged;
they are not converted into structured error envelopes, because these
adapters execute in-process (unlike the R/Julia subprocess wrappers).
"""

import pandas as pd

from libsipy import base, results


def _scalar_envelope(name, value):
    return results.make_envelope(
        "python", name, summary={"value": value},
        metadata={"function": name})


def _normality_envelope(name, pair):
    statistic, p_value = pair
    return results.make_envelope(
        "python", name,
        summary={"statistic": statistic, "p_value": p_value},
        metadata={"function": name})


def _expand_ci(df):
    """Return a copy with array-like CI95% expanded to lower/upper."""
    prepared = df.copy()
    ci_column = next((name for name in ("CI95%", "CI95")
                      if name in prepared.columns), None)
    if ci_column is None:
        return prepared
    values = list(prepared[ci_column])
    if not values or not all(
            hasattr(value, "__len__") and not isinstance(value, str)
            and len(value) == 2 for value in values):
        return prepared
    position = list(prepared.columns).index(ci_column)
    lower = [value[0] for value in values]
    upper = [value[1] for value in values]
    prepared = prepared.drop(columns=[ci_column])
    prepared.insert(position, ci_column + "_upper", upper)
    prepared.insert(position, ci_column + "_lower", lower)
    return prepared


def _table_envelope(name, table_name, df, summary=None):
    table = results.table_from_dataframe(table_name, _expand_ci(df))
    return results.make_envelope(
        "python", name, summary=summary or {}, tables=[table],
        stdout=df.to_string(), metadata={"function": name})


def _correlation_envelope(name, df):
    summary = {}
    if len(df):
        row = df.iloc[0]
        for candidates, field in ((("n",), "n"), (("r",), "r"),
                                  (("p-val", "p_val"), "p_value")):
            for column in candidates:
                if column in df.columns:
                    summary[field] = row[column]
                    break
    return _table_envelope(name, "correlation", df, summary)


# Descriptive statistics -------------------------------------------------

def arithmeticMean_structured(values=(1, 2, 3, 4, 5)):
    return _scalar_envelope(
        "arithmeticMean", base.arithmeticMean(values))


def geometricMean_structured(values=(1, 2, 3, 4, 5)):
    return _scalar_envelope(
        "geometricMean", base.geometricMean(values))


def harmonicMean_structured(values=(1, 2, 3, 4, 5)):
    return _scalar_envelope(
        "harmonicMean", base.harmonicMean(values))


def kurtosis_structured(values=(1, 2, 3, 4, 5)):
    return _scalar_envelope("kurtosis", base.kurtosis(values))


def skew_structured(values=(1, 2, 3, 4, 5)):
    return _scalar_envelope("skew", base.skew(values))


def standardDeviation_structured(values=(1, 2, 3, 4, 5)):
    return _scalar_envelope(
        "standardDeviation", base.standardDeviation(values))


def standardError_structured(values=(1, 2, 3, 4, 5)):
    return _scalar_envelope(
        "standardError", base.standardError(values))


def variance_structured(values=(1, 2, 3, 4, 5)):
    return _scalar_envelope("variance", base.variance(values))


# Normality tests --------------------------------------------------------

def shapiroWilkNormalityTest_structured(values=(1, 2, 3, 4, 5)):
    return _normality_envelope(
        "shapiroWilkNormalityTest",
        base.shapiroWilkNormalityTest(values))


def jarqueBeraNormalityTest_structured(values=(1, 2, 3, 4, 5)):
    return _normality_envelope(
        "jarqueBeraNormalityTest",
        base.jarqueBeraNormalityTest(values))


def skewNormalityTest_structured(values=(1, 2, 3, 4, 5)):
    return _normality_envelope(
        "skewNormalityTest", base.skewNormalityTest(values))


def kurtosisNormalityTest_structured(values=(1, 2, 3, 4, 5)):
    return _normality_envelope(
        "kurtosisNormalityTest",
        base.kurtosisNormalityTest(values))


# Correlations -----------------------------------------------------------

def correlatePearson_structured(x=(1, 2, 3, 4, 5), y=(1, 2, 3, 4, 6)):
    return _correlation_envelope(
        "correlatePearson", base.correlatePearson(x, y))


def correlateSpearman_structured(x=(1, 2, 3, 4, 5), y=(1, 2, 3, 4, 6)):
    return _correlation_envelope(
        "correlateSpearman", base.correlateSpearman(x, y))


def correlateKendall_structured(x=(1, 2, 3, 4, 5), y=(1, 2, 3, 4, 6)):
    return _correlation_envelope(
        "correlateKendall", base.correlateKendall(x, y))


# T-tests ----------------------------------------------------------------

def tTest1Sample_structured(values=(1, 2, 3, 4, 5), mu=0):
    return _table_envelope(
        "tTest1Sample", "ttest", base.tTest1Sample(values, mu))


def tTest2SampleEqual_structured(x=(1, 2, 3, 4, 5), y=(1, 2, 3, 4, 6)):
    return _table_envelope(
        "tTest2SampleEqual", "ttest", base.tTest2SampleEqual(x, y))


def tTest2SampleUnequal_structured(x=(1, 2, 3, 4, 5),
                                   y=(1, 2, 3, 4, 6)):
    return _table_envelope(
        "tTest2SampleUnequal", "ttest",
        base.tTest2SampleUnequal(x, y))


def tTest2SamplePaired_structured(x=(1, 2, 3, 4, 5), y=(1, 2, 3, 4, 6)):
    return _table_envelope(
        "tTest2SamplePaired", "ttest", base.tTest2SamplePaired(x, y))
