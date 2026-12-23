"""P16-05: plotting functions and SiPy plot command integration.

Uses the non-interactive Agg backend and mocks display calls, so no
GUI, Jupyter server, or network is required.
"""
import matplotlib
matplotlib.use("Agg")

import matplotlib.pyplot as plt
import pandas as pd
import pytest

pytest.importorskip("seaborn")

from libsipy import plot as plot_module


@pytest.fixture(autouse=True)
def close_figures():
    yield
    plt.close("all")


@pytest.fixture
def df():
    return pd.DataFrame({
        "x": ["A", "A", "B", "B"],
        "y": [1.0, 2.0, 3.0, 4.0],
        "z": [2.0, 3.0, 5.0, 7.0],
    })


@pytest.fixture
def cli(monkeypatch):
    """Simulate CLI execution: display is interactive."""
    monkeypatch.setattr(plot_module, "_is_jupyter_kernel", lambda: False)
    shown = []
    monkeypatch.setattr(plot_module.plt, "show", lambda: shown.append(True))
    return shown


@pytest.fixture
def jupyter(monkeypatch):
    """Simulate Jupyter execution: kernel captures figures."""
    monkeypatch.setattr(plot_module, "_is_jupyter_kernel", lambda: True)
    shown = []
    monkeypatch.setattr(plot_module.plt, "show", lambda: shown.append(True))
    return shown


# --- plotting functions ----------------------------------------------------

def test_histogram_cli_shows_and_returns_figure(cli):
    fig = plot_module.seaborn_histogram([1, 2, 2, 3, 3, 3], bins=3, kde=False)
    assert fig is not None
    assert len(fig.axes) == 1
    assert cli == [True]


def test_histogram_jupyter_leaves_figure_open_without_show(jupyter):
    fig = plot_module.seaborn_histogram([1, 2, 2, 3], bins=2)
    assert jupyter == []
    assert fig.number in plt.get_fignums()


@pytest.mark.parametrize("function,kwargs", [
    ("seaborn_boxplot", {"x": "x", "y": "y"}),
    ("seaborn_scatterplot", {"x": "y", "y": "z"}),
    ("seaborn_regplot", {"x": "y", "y": "z"}),
])
def test_dataframe_plots_return_figure_with_axes(cli, df, function, kwargs):
    fig = getattr(plot_module, function)(df, **kwargs)
    assert len(fig.axes) == 1
    assert cli == [True]


def test_heatmap_plots_into_created_axes(cli, df, monkeypatch):
    captured = {}
    real_heatmap = plot_module.sns.heatmap

    def spy(data=None, ax=None, **kwargs):
        captured["ax"] = ax
        return real_heatmap(data=data, ax=ax, **kwargs)

    monkeypatch.setattr(plot_module.sns, "heatmap", spy)
    fig = plot_module.seaborn_heatmap(df[["y", "z"]].corr(), annot=True)
    assert captured["ax"] is fig.axes[0]


def test_caller_supplied_axes_is_honoured(cli, df):
    fig, ax = plt.subplots()
    returned = plot_module.seaborn_scatterplot(df, x="y", y="z", ax=ax)
    assert returned is fig
    assert len(plt.get_fignums()) == 1


def test_repeated_plotting_creates_distinct_figures(jupyter):
    first = plot_module.seaborn_histogram([1, 2, 3])
    second = plot_module.seaborn_histogram([3, 2, 1])
    assert first is not second
    assert len(plt.get_fignums()) == 2


def test_invalid_argument_raises_and_leaves_no_figure(cli):
    with pytest.raises((TypeError, ValueError, AttributeError)):
        plot_module.seaborn_histogram([1, 2, 3], not_a_real_kwarg=True)
    assert plt.get_fignums() == []
    assert cli == []


def test_failed_plot_does_not_close_caller_figure(cli, df):
    fig, ax = plt.subplots()
    with pytest.raises((TypeError, ValueError, AttributeError)):
        plot_module.seaborn_boxplot(
            df, x="missing_column", y="y", ax=ax)
    assert fig.number in plt.get_fignums()


def test_show_failure_closes_created_figure(cli, monkeypatch):
    def boom():
        raise RuntimeError("display failed")

    monkeypatch.setattr(plot_module.plt, "show", boom)
    with pytest.raises(RuntimeError, match="display failed"):
        plot_module.seaborn_histogram([1, 2, 3])
    assert plt.get_fignums() == []


def test_show_failure_preserves_caller_figure(cli, df, monkeypatch):
    def boom():
        raise RuntimeError("display failed")

    monkeypatch.setattr(plot_module.plt, "show", boom)
    fig, ax = plt.subplots()
    with pytest.raises(RuntimeError, match="display failed"):
        plot_module.seaborn_scatterplot(df, x="y", y="z", ax=ax)
    assert fig.number in plt.get_fignums()


def test_jupyter_detection_requires_kernel_shell(monkeypatch):
    monkeypatch.delenv("JPY_PARENT_PID", raising=False)
    # Importing ipykernel alone must not mark this process as a kernel.
    pytest.importorskip("ipykernel")
    assert plot_module._is_jupyter_kernel() is False
    monkeypatch.setenv("JPY_PARENT_PID", "12345")
    assert plot_module._is_jupyter_kernel() is True


# --- SiPy command integration ----------------------------------------------

@pytest.fixture
def shell(df, monkeypatch):
    sipy = pytest.importorskip("sipy")
    instance = sipy.SiPy_Shell.__new__(sipy.SiPy_Shell)
    instance.data = {"values": [1, 2, 2, 3, 3, 3], "frame": df}
    calls = {}

    def recorder(name):
        def fake(data, **kwargs):
            calls[name] = (data, kwargs)
            return object()
        return fake

    for name in ("seaborn_histogram", "seaborn_boxplot",
                 "seaborn_scatterplot", "seaborn_regplot",
                 "seaborn_heatmap"):
        monkeypatch.setattr(
            sipy.libsipy.plot, name, recorder(name))
    instance.plot_calls = calls
    return instance


def test_do_plot_histogram_list_positional(shell):
    result = shell.do_plot(["histplot", "list", "values"], {})
    assert "Histogram plotted successfully" in result
    assert shell.plot_calls["seaborn_histogram"][0] == [1, 2, 2, 3, 3, 3]


def test_do_plot_histogram_keyword_converts_types(shell):
    result = shell.do_plot(
        ["histogram", "vector"],
        {"data": "values", "bins": "5", "kde": "true"})
    assert "Histogram plotted successfully" in result
    _, kwargs = shell.plot_calls["seaborn_histogram"]
    assert kwargs == {"bins": 5, "kde": True}


def test_do_plot_histogram_dataframe_column(shell):
    result = shell.do_plot(
        ["hist", "df"], {"data": "frame.y", "bins": "2"})
    assert "column 'y' in dataframe 'frame'" in result
    data, kwargs = shell.plot_calls["seaborn_histogram"]
    assert list(data) == [1.0, 2.0, 3.0, 4.0]
    assert kwargs == {"bins": 2}


def test_do_plot_histogram_dataframe_missing_data(shell):
    result = shell.do_plot(["histplot", "dataframe"], {})
    assert result.startswith("Error: Expected format data=")


@pytest.mark.parametrize("plot_type,function", [
    ("boxplot", "seaborn_boxplot"),
    ("box", "seaborn_boxplot"),
    ("scatterplot", "seaborn_scatterplot"),
    ("scatter", "seaborn_scatterplot"),
    ("regplot", "seaborn_regplot"),
    ("regression", "seaborn_regplot"),
])
def test_do_plot_dataframe_aliases(shell, plot_type, function):
    result = shell.do_plot(
        [plot_type, "table", "frame"], {"x": "y", "y": "z"})
    assert "plotted successfully" in result
    assert function in shell.plot_calls


def test_do_plot_regplot_keyword_converts_order_and_bool(shell):
    shell.do_plot(
        ["regplot", "dataframe"],
        {"data": "frame", "x": "y", "y": "z",
         "order": "2", "scatter": "false"})
    _, kwargs = shell.plot_calls["seaborn_regplot"]
    assert kwargs["order"] == 2
    assert kwargs["scatter"] is False


def test_do_plot_heatmap_keyword_reports_heatmap(shell):
    result = shell.do_plot(
        ["heatmap", "dataframe"], {"data": "frame", "annot": "true"})
    assert result == "Heatmap plotted successfully for dataframe 'frame'"
    data, kwargs = shell.plot_calls["seaborn_heatmap"]
    assert list(data.columns) == ["y", "z"]
    assert kwargs == {"annot": True}


def test_do_plot_heatmap_positional(shell):
    result = shell.do_plot(["correlation", "df", "frame"], {})
    assert result == "Heatmap plotted successfully for dataframe 'frame'"


def test_do_plot_missing_variable_and_arguments(shell):
    assert "Variable name required" in shell.do_plot(
        ["boxplot", "dataframe"], {"x": "y", "y": "z"})
    assert "Both 'x' and 'y'" in shell.do_plot(
        ["scatterplot", "dataframe", "frame"], {"x": "y"})
    with pytest.raises(KeyError):
        shell.do_plot(["boxplot", "dataframe", "missing"],
                      {"x": "y", "y": "z"})


def test_do_plot_invalid_types(shell):
    assert "Unsupported data type" in shell.do_plot(
        ["boxplot", "list", "values"], {"x": "y", "y": "z"})
    result = shell.do_plot(["violinplot", "dataframe", "frame"], {})
    assert "Unknown plot type: violinplot" in result
    assert "heatmap" in result


def test_do_plot_propagates_plotting_errors(shell, monkeypatch):
    sipy = pytest.importorskip("sipy")

    def boom(data, **kwargs):
        raise ValueError("plot failed")

    monkeypatch.setattr(sipy.libsipy.plot, "seaborn_boxplot", boom)
    with pytest.raises(ValueError, match="plot failed"):
        shell.do_plot(["boxplot", "dataframe", "frame"],
                      {"x": "y", "y": "z"})
