import pytest

from libsipy.base import (
    arithmeticMean,
    geometricMean,
    harmonicMean,
    standardDeviation,
    standardError,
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
