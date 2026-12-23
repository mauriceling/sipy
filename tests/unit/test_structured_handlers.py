import pytest

import sipy
from libsipy.interpreter import CommandExecutionError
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
    with pytest.raises(CommandExecutionError) as excinfo:
        shell.interpret("mean arithmetic x")
    assert excinfo.value.__cause__ is not None
    assert shell.structured_result == {}


@pytest.mark.parametrize("command,function", [
    ("correlate pearson list x y", "correlatePearson"),
    ("correlate spearman list x y", "correlateSpearman"),
    ("correlate kendall list x y", "correlateKendall"),
    ("ttest 1s list x 4", "tTest1Sample"),
    ("ttest 2se list x y", "tTest2SampleEqual"),
    ("ttest 2su list x y", "tTest2SampleUnequal"),
    ("ttest paired list x y", "tTest2SamplePaired"),
])
def test_batch_b_handlers(shell, monkeypatch, command, function):
    shell.data["y"] = [3, 5, 4, 7, 6, 9, 8, 11]
    shell.environment["separator"] = ","
    calls = []
    original = getattr(base, function)
    monkeypatch.setattr(base, function,
                        lambda *a: calls.append(a) or original(*a))
    result = shell.interpret(command)
    assert len(calls) == 1
    import pandas as pd
    assert isinstance(result, pd.DataFrame)  # legacy return type
    assert shell.result["0"] is result
    assert shell.structured_result["0"]["operation"] == function
    assert shell.structured_result["0"]["tables"]


def test_batch_c_julia_regression(shell, monkeypatch):
    import pandas as pd
    from libsipy import julia_wrap
    shell.data["df"] = pd.DataFrame({"y": [1.0, 2.0], "x": [1.0, 2.0]})
    shell.environment.update({"separator": ",", "julia_exe": "julia"})
    calls = []

    def fake(df, y, x, model, exe):
        calls.append(model)
        return {"status": "ok", "language": "julia",
                "operation": "regression", "stdout": "line1\nline2\n",
                "summary": {"n": 2}, "tables": [], "error": None}

    monkeypatch.setattr(julia_wrap, "regression_structured", fake)
    result = shell.interpret("jregress lm data=df y=y x=x")
    assert calls == ["lm"]
    assert result == "line1\nline2"
    assert shell.structured_result["0"]["language"] == "julia"


def test_batch_c_julia_error_raises(shell, monkeypatch):
    import pandas as pd
    from libsipy import julia_wrap
    shell.data["df"] = pd.DataFrame({"y": [1.0], "x": [1.0]})
    shell.environment.update({"separator": ",", "julia_exe": None})
    monkeypatch.setattr(
        julia_wrap, "regression_structured",
        lambda *a: {"status": "error", "stdout": "", "stderr": "",
                    "error": "Julia unavailable"})
    with pytest.raises(CommandExecutionError) as excinfo:
        shell.interpret("jregress lasso data=df y=y x=x")
    assert isinstance(excinfo.value.__cause__, RuntimeError)


def _r_shell(shell):
    import pandas as pd
    shell.data["df"] = pd.DataFrame(
        {"y": [1.0, 2.0, 3.0], "x": [1.0, 2.0, 3.0],
         "time": [1.0, 2.0, 3.0], "event": [1, 0, 1],
         "group": ["A", "A", "B"]})
    shell.environment.update({"separator": ",", "rscript_exe": "Rscript"})
    return shell


def _envelope(operation):
    return {"status": "ok", "language": "r", "operation": operation,
            "stdout": "r line\n", "summary": {}, "tables": [],
            "error": None}


@pytest.mark.parametrize("command,func,operation", [
    ("rregress lm data=df y=y x=x", "regression_structured", "regression"),
    ("ranova anova data=df y=y x=group", "anova_structured", "anova"),
    ("rsurvival km data=df time=time event=event group=group",
     "survival_analysis_structured", "survival"),
])
def test_batch_de_r_handlers(shell, monkeypatch, command, func, operation):
    from libsipy import r_wrap
    _r_shell(shell)
    calls = []
    monkeypatch.setattr(
        r_wrap, func,
        lambda *a, **k: calls.append((a, k)) or _envelope(operation))
    result = shell.interpret(command)
    assert len(calls) == 1
    assert result == "r line"
    assert shell.structured_result["0"]["operation"] == operation


def test_environment_del_all_clears_structured(shell):
    shell.interpret("mean arithmetic x")
    assert shell.structured_result
    shell.interpret("environment del-all")
    assert shell.structured_result == {}
    assert shell.history == {} or set(shell.history) == {"0"}
    assert shell.data == {}


# --- Consolidated review corrections: dispatch coverage -------------------

@pytest.mark.parametrize("model", ["lm", "lasso"])
def test_batch_c_both_models(shell, monkeypatch, model):
    import pandas as pd
    from libsipy import julia_wrap
    shell.data["df"] = pd.DataFrame({"y": [1.0], "x": [1.0]})
    shell.environment.update({"separator": ",", "julia_exe": "julia"})
    seen = []
    monkeypatch.setattr(julia_wrap, "regression_structured",
                        lambda *a: seen.append(a[3]) or {
                            "status": "ok", "stdout": " out \n",
                            "error": None})
    assert shell.interpret(f"jregress {model} data=df y=y x=x") == "out"
    assert seen == [model]


@pytest.mark.parametrize("op,model", [
    ("lm", "lm"), ("poisson", "poisson"),
    ("quasipoisson", "quasi_poisson"), ("quasibinom", "quasi_binomial"),
    ("gamma", "gamma_regression"), ("inversegaussian", "inverse_gaussian"),
    ("probit", "probit_regression"), ("cloglog", "cloglog_regression"),
    ("tweedie", "tweedie_regression")])
def test_batch_d_regression_dispatch(shell, monkeypatch, op, model):
    from libsipy import r_wrap
    _r_shell(shell)
    seen = []
    monkeypatch.setattr(r_wrap, "regression_structured",
                        lambda *a: seen.append(a[3]) or _envelope("regression"))
    result = shell.interpret(f"rregress {op} data=df y=y x=x")
    assert seen == [model]
    assert result == "r line"
    assert shell.structured_result["0"]["operation"] == "regression"


@pytest.mark.parametrize("method", ["anova", "ancova", "kruskal", "welch"])
def test_batch_d_anova_dispatch(shell, monkeypatch, method):
    from libsipy import r_wrap
    _r_shell(shell)
    seen = []
    monkeypatch.setattr(r_wrap, "anova_structured",
                        lambda *a, **k: seen.append(k["method"])
                        or _envelope("anova"))
    kwargs = " covariates=x" if method == "ancova" else ""
    result = shell.interpret(f"ranova {method} data=df y=y x=group{kwargs}")
    assert seen == [method] and result == "r line"


@pytest.mark.parametrize("op,method", [
    ("km", "kaplan-meier"), ("logrank", "log-rank"), ("cox", "cox"),
    ("cox-interaction", "cox-interaction"), ("frailtycox", "frailty-cox"),
    ("ltcox", "left-truncated-cox"), ("tdcox", "time-dependent-cox")])
def test_batch_e_survival_dispatch(shell, monkeypatch, op, method):
    from libsipy import r_wrap
    _r_shell(shell)
    shell.data["df"]["entry"] = [0.0, 0.0, 0.0]
    seen = []
    monkeypatch.setattr(r_wrap, "survival_analysis_structured",
                        lambda *a, **k: seen.append(k["method"])
                        or _envelope("survival"))
    result = shell.interpret(
        f"rsurvival {op} data=df time=time event=event group=group "
        "covariates=x entry=entry")
    assert seen == [method]
    assert result == "r line"
    assert shell.structured_result["0"]["operation"] == "survival"


def test_non_migrated_r_method_uses_legacy(shell, monkeypatch):
    from libsipy import r_wrap
    _r_shell(shell)
    monkeypatch.setattr(r_wrap, "anova", lambda *a, **k: ["legacy"])
    result = shell.interpret("ranova manova data=df y=y x=group")
    assert result == "legacy"
    assert shell.structured_result == {}


def test_batch_b_dataframe_input(shell):
    import pandas as pd
    shell.data["df"] = pd.DataFrame(
        {"a": [1, 2, 3, 4, 5], "b": [2, 3, 5, 4, 6]})
    shell.environment["separator"] = ","
    result = shell.interpret("correlate pearson dataframe wide df a b")
    assert isinstance(result, pd.DataFrame)
    assert shell.structured_result["0"]["operation"] == "correlatePearson"


def test_structured_lines_legacy_stdout(shell, monkeypatch, capsys):
    # Legacy wrappers returned stdout.strip().splitlines(), handlers
    # joined with "\n" and printed (adding one trailing newline).
    from libsipy import julia_wrap
    import pandas as pd
    shell.data["df"] = pd.DataFrame({"y": [1.0], "x": [1.0]})
    shell.environment.update({"separator": ",", "julia_exe": "julia"})
    monkeypatch.setattr(julia_wrap, "regression_structured",
                        lambda *a: {"status": "ok",
                                    "stdout": "  first  \n second \n\n",
                                    "error": None})
    result = shell.interpret("jregress lm data=df y=y x=x")
    assert result == "first  \n second"
    assert capsys.readouterr().out == "first  \n second\n"
