import pytest

import sipy
from libsipy import base


@pytest.fixture
def shell(monkeypatch):
    instance = sipy.SiPy_Shell.__new__(sipy.SiPy_Shell)
    instance.count = 0
    instance.history = {}
    instance.result = {}
    instance.structured_result = {}
    instance.timestamp = {}
    instance.environment = {"timing": False}
    instance.data = {"x": [2, 3, 4, 5, 6, 7, 8, 9]}
    return instance


CASES = [
    ("mean arithmetic x", "arithmeticMean"),
    ("mean geometric x", "geometricMean"),
    ("mean harmonic x", "harmonicMean"),
    ("describe kurtosis x", "kurtosis"),
    ("describe skew x", "skew"),
    ("describe stdev x", "standardDeviation"),
    ("describe se x", "standardError"),
    ("describe var x", "variance"),
    ("normality kurtosis x", "kurtosisNormalityTest"),
    ("normality jarquebera x", "jarqueBeraNormalityTest"),
    ("normality shapirowilk x", "shapiroWilkNormalityTest"),
    ("normality skewtest x", "skewNormalityTest"),
]


@pytest.mark.parametrize("command,function", CASES)
def test_migrated_handlers_single_execution(shell, monkeypatch, capsys,
                                            command, function):
    calls = []
    original = getattr(base, function)

    def counting(values):
        calls.append(values)
        return original(values)

    monkeypatch.setattr(base, function, counting)
    result = shell.interpret(command)
    assert len(calls) == 1
    assert isinstance(result, str)
    assert shell.result["0"] == result
    envelope = shell.structured_result["0"]
    assert envelope["operation"] == function
    assert envelope["language"] == "python"
    assert capsys.readouterr().out.strip() == result


def test_alias_and_data_kwarg(shell):
    result = shell.interpret("mean avg data=x")
    assert result.startswith("Arimethic mean = ")
    assert shell.structured_result["0"]["operation"] == "arithmeticMean"


def test_failure_stores_no_structured_result(shell):
    shell.data["x"] = ["not-a-number"]
    with pytest.raises(Exception):
        shell.interpret("mean arithmetic x")
    assert shell.structured_result == {}
