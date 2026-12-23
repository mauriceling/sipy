import importlib.metadata
import logging
import os
import sys
import threading
import time
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

pytest.importorskip("ipykernel")
pytest.importorskip("jupyter_client")

from sipy_kernel.kernel import kernel as kernel_module
from sipy_kernel.kernel.kernel import SiPyKernel, SiPySecurityError


class FakeShell:
    def __init__(self):
        self.data = {"alpha": 1, "alpine": 2, "beta": 3}
        self.calls = []

    def interpret(self, line):
        self.calls.append(line)
        print(f"ran {line}")
        return "done"


def make_kernel(shell=None):
    instance = SiPyKernel.__new__(SiPyKernel)
    instance.sipy_shell = shell or FakeShell()
    instance.sipy_ready = True
    instance._log = logging.getLogger("sipy.kernel.test")
    instance.send_response = Mock()
    instance.iopub_socket = object()
    instance.execution_count = 1
    instance._active_threads = []
    instance._active_threads_lock = threading.Lock()
    instance._max_output_size = 1048576
    instance._security_enabled = True
    instance._exec_timeout = 5
    instance.control_stream = None
    instance.shell_stream = None
    return instance


@pytest.fixture
def kernel():
    return make_kernel()


def sent_texts(kernel):
    texts = []
    for call in kernel.send_response.call_args_list:
        content = call.args[2]
        if "text" in content:
            texts.append(content["text"])
        elif "data" in content:
            texts.extend(str(v) for v in content["data"].values())
    return texts


# --- cell execution -------------------------------------------------------

@pytest.mark.parametrize("code", ["", "   ", "\n\n", "# only a comment",
                                  "# one\n# two\n"])
def test_empty_and_comment_only_cells(kernel, code):
    reply = kernel.do_execute(code, silent=False)
    assert reply["status"] == "ok"
    assert reply["payload"] == []
    assert kernel.sipy_shell.calls == []
    assert kernel._active_threads == []


def test_single_and_multi_command_cells(kernel):
    reply = kernel.do_execute("first\n\n# note\nsecond", silent=False)
    assert reply["status"] == "ok"
    assert kernel.sipy_shell.calls == ["first", "second"]
    assert any("ran first" in text for text in sent_texts(kernel))
    assert kernel._active_threads == []


def test_silent_execution_sends_no_output(kernel):
    reply = kernel.do_execute("demo", silent=True)
    assert reply["status"] == "ok"
    kernel.send_response.assert_not_called()


def test_not_ready_kernel_reports_error(kernel):
    kernel.sipy_ready = False
    reply = kernel.do_execute("demo", silent=False)
    assert reply["status"] == "error"
    assert reply["ename"] == "SiPyInitError"


def test_worker_exception_is_error_with_captured_output(kernel):
    def boom(line):
        print("before failure")
        print("warning text", file=sys.stderr)
        raise ValueError("kaboom")

    kernel.sipy_shell.interpret = boom
    reply = kernel.do_execute("demo", silent=False)
    assert reply["status"] == "error"
    assert "kaboom" in "\n".join(reply["traceback"])
    assert "before failure" in "\n".join(reply["traceback"])
    assert kernel._active_threads == []


def test_output_truncation(kernel):
    kernel._max_output_size = 10
    kernel.sipy_shell.interpret = lambda line: print("x" * 100)
    reply = kernel.do_execute("demo", silent=False)
    assert reply["status"] == "ok"
    assert any("truncated" in text for text in sent_texts(kernel))


def test_send_failure_does_not_change_reply(kernel):
    kernel.send_response = Mock(side_effect=RuntimeError("socket gone"))
    reply = kernel.do_execute("demo", silent=False)
    assert reply["status"] == "ok"


def test_html_cell(kernel):
    reply = kernel.do_execute("%%html\n<b>hi</b>", silent=False)
    assert reply["status"] == "ok"
    content = kernel.send_response.call_args.args[2]
    assert content["data"]["text/html"] == "<b>hi</b>"
    assert kernel.sipy_shell.calls == []


# --- keyword filter (not a sandbox) ---------------------------------------

def test_keyword_filter_false_positive_and_disable(kernel):
    # Harmless text containing a blacklisted substring is blocked: this
    # documents that the filter is not a security boundary.
    reply = kernel.do_execute("describe import_data", silent=False)
    assert reply["status"] == "error"
    assert reply["ename"] == "SiPySecurityError"
    assert "not a security sandbox" in "\n".join(reply["traceback"])

    kernel._security_enabled = False
    reply = kernel.do_execute("describe import_data", silent=False)
    assert reply["status"] == "ok"


def test_is_safe_command_contract(kernel):
    safe, triggered = kernel._is_safe_command("mean alpha")
    assert safe and triggered == []
    safe, triggered = kernel._is_safe_command("import os")
    assert not safe and "import" in triggered
    error = SiPySecurityError("import os", triggered)
    assert "sandbox" in SiPySecurityError.__doc__


# --- session configuration -------------------------------------------------

def test_session_timeout_validation(kernel):
    reply = kernel.do_execute("session.set_timeout=0", silent=False)
    assert reply["status"] == "ok"
    assert kernel._exec_timeout == 5  # unchanged
    kernel.do_execute("session.set_timeout=-3", silent=False)
    assert kernel._exec_timeout == 5
    kernel.do_execute("session.set_timeout=abc", silent=False)
    assert kernel._exec_timeout == 5
    kernel.do_execute("session.set_timeout=9", silent=False)
    assert kernel._exec_timeout == 9


def test_session_get_timeout_with_malformed_env(kernel, monkeypatch):
    kernel._exec_timeout = None
    monkeypatch.setenv("SIPY_EXEC_TIMEOUT", "not-a-number")
    reply = kernel.do_execute("session.get_timeout", silent=False)
    assert reply["status"] == "ok"
    assert any("30 seconds" in text for text in sent_texts(kernel))


def test_unknown_session_command_reports_error(kernel):
    reply = kernel.do_execute("session.bogus", silent=False)
    assert reply["status"] == "ok"
    assert any("Unknown session command" in text
               for text in sent_texts(kernel))


# --- threads, timeout, busy policy -----------------------------------------

def test_timeout_keeps_worker_tracked_and_blocks_next_cell(kernel):
    release = threading.Event()

    def slow(line):
        release.wait(5)
        return "done"

    kernel.sipy_shell.interpret = slow
    kernel._exec_timeout = 1
    # Use a shorter join by monkeypatching timeout to the minimum positive
    # value the validation allows is 1s; that is acceptable here.
    reply = kernel.do_execute("slow", silent=False)
    assert reply["status"] == "error"
    assert reply["ename"] == "SiPyExecutionTimeout"
    assert "not been cancelled" in reply["evalue"]
    assert len(kernel._active_threads) == 1
    assert kernel._active_threads[0].is_alive()

    reply = kernel.do_execute("next", silent=False)
    assert reply["status"] == "error"
    assert reply["ename"] == "SiPyExecutionBusy"
    assert kernel.sipy_shell.calls == []

    release.set()
    deadline = time.time() + 5
    while kernel._active_threads and time.time() < deadline:
        time.sleep(0.01)
    assert kernel._active_threads == []

    kernel.sipy_shell.interpret = FakeShell().interpret
    reply = kernel.do_execute("after", silent=False)
    assert reply["status"] == "ok"


def test_dead_threads_are_pruned(kernel):
    dead = threading.Thread(target=lambda: None)
    dead.start()
    dead.join()
    kernel._active_threads = [dead]
    reply = kernel.do_execute("demo", silent=False)
    assert reply["status"] == "ok"
    assert kernel._active_threads == []


# --- matplotlib -------------------------------------------------------------

class FakeFigure:
    def __init__(self, fail=False):
        self.fail = fail

    def savefig(self, buffer, **kwargs):
        if self.fail:
            raise RuntimeError("render failed")
        buffer.write(b"png-bytes")


class FakePlt:
    def __init__(self, figures):
        self.figures = dict(figures)
        self.closed = []

    def get_fignums(self):
        return list(self.figures)

    def figure(self, num):
        return self.figures[num]

    def close(self, fig):
        num = fig if isinstance(fig, int) else None
        if num is None:
            for key, value in self.figures.items():
                if value is fig:
                    num = key
        self.closed.append(num)
        self.figures.pop(num, None)


def test_matplotlib_figures_sent_and_closed(kernel, monkeypatch):
    fake_plt = FakePlt({1: FakeFigure(), 2: FakeFigure()})
    monkeypatch.setattr(kernel_module, "plt", fake_plt)
    monkeypatch.setattr(kernel_module, "HAS_MATPLOTLIB", True)
    kernel._send_matplotlib_figures()
    assert kernel.send_response.call_count == 2
    content = kernel.send_response.call_args.args[2]
    assert "image/png" in content["data"]
    assert fake_plt.figures == {}


def test_matplotlib_render_failure_still_closes(kernel, monkeypatch):
    fake_plt = FakePlt({1: FakeFigure(fail=True)})
    monkeypatch.setattr(kernel_module, "plt", fake_plt)
    monkeypatch.setattr(kernel_module, "HAS_MATPLOTLIB", True)
    kernel._send_matplotlib_figures()
    assert fake_plt.figures == {}


def test_matplotlib_send_failure_still_closes(kernel, monkeypatch):
    fake_plt = FakePlt({1: FakeFigure()})
    monkeypatch.setattr(kernel_module, "plt", fake_plt)
    monkeypatch.setattr(kernel_module, "HAS_MATPLOTLIB", True)
    kernel.send_response = Mock(side_effect=RuntimeError("gone"))
    kernel._send_matplotlib_figures()
    assert fake_plt.figures == {}


def test_matplotlib_unavailable_is_noop(kernel, monkeypatch):
    monkeypatch.setattr(kernel_module, "HAS_MATPLOTLIB", False)
    kernel._send_matplotlib_figures()
    kernel._close_matplotlib_figures()
    kernel.send_response.assert_not_called()


def test_silent_cell_closes_figures(kernel, monkeypatch):
    fake_plt = FakePlt({1: FakeFigure()})
    monkeypatch.setattr(kernel_module, "plt", fake_plt)
    monkeypatch.setattr(kernel_module, "HAS_MATPLOTLIB", True)
    reply = kernel.do_execute("demo", silent=True)
    assert reply["status"] == "ok"
    assert fake_plt.figures == {}
    kernel.send_response.assert_not_called()


# --- completion and metadata -------------------------------------------------

def test_completion_ready_and_not_ready(kernel):
    reply = kernel.do_complete("alp", 3)
    assert reply["status"] == "ok"
    assert reply["matches"] == ["alpha", "alpine"]
    assert reply["cursor_start"] == 0
    assert reply["cursor_end"] == 3

    reply = kernel.do_complete("session.get_", 12)
    assert "session.get_timeout" in reply["matches"]

    kernel.sipy_ready = False
    reply = kernel.do_complete("alp", 3)
    assert reply["status"] == "error"
    assert reply["matches"] == []


def test_completion_deduplicates_and_sorts(kernel):
    kernel.sipy_shell.data = {"mean": 1, "median": 2}
    reply = kernel.do_complete("me", 2)
    assert reply["matches"] == ["mean", "median"]


def test_kernel_info_consistent_with_language_info(kernel):
    info = kernel.do_kernel_info()
    assert info["status"] == "ok"
    assert info["language_info"]["name"] == SiPyKernel.language_info["name"]
    assert info["language_info"]["mimetype"] == \
        SiPyKernel.language_info["mimetype"]
    assert info["language_info"]["file_extension"] == ".sipy"
    assert info["implementation"] == "SiPy"


# --- shutdown scheduling ------------------------------------------------------

def test_shutdown_missing_and_identical_loops():
    SiPyKernel._request_kernel_shutdown(
        SimpleNamespace(control_stream=None, shell_stream=None,
                        _log=logging.getLogger("t")))
    loop = Mock()
    SiPyKernel._request_kernel_shutdown(
        SimpleNamespace(control_stream=SimpleNamespace(io_loop=loop),
                        shell_stream=SimpleNamespace(io_loop=loop),
                        _log=logging.getLogger("t")))
    loop.call_later.assert_called_once_with(0.1, loop.stop)


def test_shutdown_scheduling_failure_is_contained():
    bad_loop = Mock()
    bad_loop.call_later.side_effect = RuntimeError("loop closed")
    good_loop = Mock()
    fake = SimpleNamespace(
        control_stream=SimpleNamespace(io_loop=bad_loop),
        shell_stream=SimpleNamespace(io_loop=good_loop),
        _log=logging.getLogger("t"))
    # _logger is an instance method; bind a minimal stand-in.
    fake._logger = lambda: fake._log
    SiPyKernel._request_kernel_shutdown(fake)
    good_loop.call_later.assert_called_once_with(0.1, good_loop.stop)


# --- initialization -----------------------------------------------------------

FAKE_SIPY = '''
class SiPy_Shell:
    def interpret(self, line):
        return "ok"
'''


@pytest.fixture
def fake_sipy_dir(tmp_path, monkeypatch):
    (tmp_path / "sipy.py").write_text(FAKE_SIPY, encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("SIPY_PY", str(tmp_path / "sipy.py"))
    monkeypatch.setenv("SIPY_KERNEL_LOG_FILE", str(tmp_path / "kernel.log"))
    monkeypatch.setattr(
        kernel_module.Kernel, "__init__",
        lambda self, *a, **k: setattr(self, "iopub_socket", object()))
    yield tmp_path
    # Remove file handlers pointing into the temporary directory.
    logger = logging.getLogger("sipy.kernel")
    for handler in list(logger.handlers):
        if isinstance(handler, logging.FileHandler):
            logger.removeHandler(handler)
            handler.close()


def test_init_with_valid_sipy_py(fake_sipy_dir):
    instance = SiPyKernel()
    assert instance.sipy_ready is True
    assert instance.sipy_shell is not None
    assert callable(instance.sipy_shell.interpret)
    assert instance._active_threads == []


def test_init_discovers_sipy_py_from_cwd(fake_sipy_dir, monkeypatch):
    monkeypatch.delenv("SIPY_PY", raising=False)
    instance = SiPyKernel()
    assert instance.sipy_ready is True


def test_init_missing_sipy_py(fake_sipy_dir, monkeypatch, tmp_path):
    (tmp_path / "sipy.py").unlink()
    monkeypatch.setenv("SIPY_PY", str(tmp_path / "missing.py"))
    monkeypatch.setattr(kernel_module.Path, "home",
                        staticmethod(lambda: tmp_path))
    instance = SiPyKernel()
    assert instance.sipy_ready is False
    assert instance.sipy_shell is None


def test_init_import_failure(fake_sipy_dir, tmp_path):
    (tmp_path / "sipy.py").write_text("raise RuntimeError('boom')\n",
                                      encoding="utf-8")
    instance = SiPyKernel()
    assert instance.sipy_ready is False
    assert instance.sipy_shell is None


def test_single_execution_policy_ignores_max_threads_env(
        fake_sipy_dir, monkeypatch, caplog):
    # SIPY_MAX_THREADS is accepted for compatibility, but no value
    # enables concurrent SiPy execution.
    monkeypatch.setenv("SIPY_MAX_THREADS", "8")
    with caplog.at_level(logging.WARNING, logger="sipy.kernel"):
        instance = SiPyKernel()
    assert instance.sipy_ready is True
    assert not hasattr(instance, "_max_concurrent_threads")
    assert any("SIPY_MAX_THREADS" in record.message
               and "one" in record.message
               for record in caplog.records)


@pytest.mark.parametrize("value", ["abc", "0", "-2", "1"])
def test_max_threads_env_accepted_without_enabling_concurrency(
        fake_sipy_dir, monkeypatch, value):
    monkeypatch.setenv("SIPY_MAX_THREADS", value)
    instance = SiPyKernel()
    assert instance.sipy_ready is True
    assert not hasattr(instance, "_max_concurrent_threads")


def test_second_cell_rejected_while_worker_alive_then_succeeds(kernel):
    release = threading.Event()
    entered = threading.Event()

    def slow(line):
        entered.set()
        release.wait(5)
        return "done"

    kernel.sipy_shell.interpret = slow
    kernel._exec_timeout = 1
    reply = kernel.do_execute("slow", silent=False)
    assert entered.is_set()
    assert reply["ename"] == "SiPyExecutionTimeout"
    assert len(kernel._active_threads) == 1

    reply = kernel.do_execute("second", silent=False)
    assert reply["status"] == "error"
    assert reply["ename"] == "SiPyExecutionBusy"
    assert len(kernel._active_threads) == 1

    release.set()
    deadline = time.time() + 5
    while kernel._active_threads and time.time() < deadline:
        time.sleep(0.01)
    assert kernel._active_threads == []

    kernel.sipy_shell.interpret = FakeShell().interpret
    reply = kernel.do_execute("after", silent=False)
    assert reply["status"] == "ok"


def test_init_shell_without_interpret(fake_sipy_dir, tmp_path):
    (tmp_path / "sipy.py").write_text(
        "class SiPy_Shell:\n    pass\n", encoding="utf-8")
    instance = SiPyKernel()
    assert instance.sipy_ready is False
    assert instance.sipy_shell is None


@pytest.mark.parametrize("name,value,attr,expected", [
    ("SIPY_MAX_OUTPUT_SIZE", "xyz", "_max_output_size", 1048576),
    ("SIPY_MAX_OUTPUT_SIZE", "0", "_max_output_size", 1048576),
    ("SIPY_EXEC_TIMEOUT", "xyz", "_exec_timeout", 30),
    ("SIPY_EXEC_TIMEOUT", "-1", "_exec_timeout", 30),
    ("SIPY_EXEC_TIMEOUT", "7", "_exec_timeout", 7),
])
def test_init_invalid_config_falls_back(fake_sipy_dir, monkeypatch,
                                        name, value, attr, expected):
    monkeypatch.setenv(name, value)
    instance = SiPyKernel()
    assert instance.sipy_ready is True
    assert getattr(instance, attr) == expected


def test_init_security_and_log_level_env(fake_sipy_dir, monkeypatch):
    monkeypatch.setenv("SIPY_SECURITY_ENABLED", "false")
    monkeypatch.setenv("SIPY_KERNEL_LOG_LEVEL", "DEBUG")
    instance = SiPyKernel()
    assert instance._security_enabled is False
    console = [h for h in instance._log.handlers
               if isinstance(h, logging.StreamHandler)
               and not isinstance(h, logging.FileHandler)]
    assert console and console[0].level == logging.DEBUG


def test_init_old_ipykernel_rejected(fake_sipy_dir, monkeypatch):
    real_version = importlib.metadata.version

    def fake_version(name):
        return "5.0.0" if name == "ipykernel" else real_version(name)

    monkeypatch.setattr(kernel_module.importlib.metadata, "version",
                        fake_version)
    with pytest.raises(RuntimeError, match="too old"):
        SiPyKernel()


def test_real_plot_figure_transmitted_and_closed_by_kernel(
        kernel, monkeypatch):
    """P16-R04: libsipy.plot figure -> kernel display_data image/png."""
    pytest.importorskip("seaborn")
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from libsipy import plot as plot_module

    plt.close("all")
    shown = []
    monkeypatch.setattr(
        plot_module, "_is_jupyter_kernel", lambda: True)
    monkeypatch.setattr(
        plot_module.plt, "show", lambda: shown.append(True))

    fig = plot_module.seaborn_histogram([1, 2, 2, 3, 3, 3], bins=3)
    assert shown == []
    assert fig.number in plt.get_fignums()

    kernel._send_matplotlib_figures()

    display = [call for call in kernel.send_response.call_args_list
               if call.args[1] == "display_data"]
    assert len(display) == 1
    content = display[0].args[2]
    assert content["data"]["image/png"]
    assert plt.get_fignums() == []
