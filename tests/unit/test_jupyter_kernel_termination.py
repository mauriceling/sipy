import logging
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

pytest.importorskip("ipykernel", reason="ipykernel is not installed")
pytest.importorskip("jupyter_client", reason="jupyter_client is not installed")

from sipy import SiPy_Shell
from sipy_kernel.kernel.kernel import SiPyKernel


@pytest.fixture
def kernel():
    shell = SiPy_Shell.__new__(SiPy_Shell)
    shell.count = 1
    shell.environment = {"timing": False}
    shell.history = {}
    shell.result = {}
    shell.timestamp = {}
    shell.command_processor = Mock(return_value="done")

    instance = SiPyKernel.__new__(SiPyKernel)
    instance.sipy_shell = shell
    instance.sipy_ready = True
    instance._log = logging.getLogger("sipy.kernel.test")
    instance.send_response = Mock()
    instance.iopub_socket = object()
    instance.execution_count = 1
    instance._active_threads = []
    instance._max_concurrent_threads = 10
    instance._max_output_size = 1048576
    instance._security_enabled = True
    instance._exec_timeout = 5
    instance.control_stream = None
    instance.shell_stream = None
    instance._request_kernel_shutdown = Mock()
    return instance


@pytest.mark.parametrize("statement", ["exit", "quit", "exit()", "quit()"])
def test_termination_requests_kernel_shutdown(kernel, statement):
    reply = kernel.do_execute(statement, silent=False)

    assert reply["status"] == "ok"
    assert reply["payload"] == [{"source": "ask_exit", "keepkernel": False}]
    kernel._request_kernel_shutdown.assert_called_once_with()
    kernel.sipy_shell.command_processor.assert_not_called()
    assert kernel.sipy_shell.history == {"1": statement}
    assert kernel.sipy_shell.result == {}


def test_termination_stops_subsequent_lines_in_cell(kernel):
    reply = kernel.do_execute("demo\nexit\ndemo-after-termination", silent=False)

    assert reply["status"] == "ok"
    assert reply["payload"] == [{"source": "ask_exit", "keepkernel": False}]
    kernel._request_kernel_shutdown.assert_called_once_with()
    kernel.sipy_shell.command_processor.assert_called_once_with("demo", [], {})


def test_ordinary_cells_continue_without_kernel_shutdown(kernel):
    first_reply = kernel.do_execute("demo", silent=False)
    second_reply = kernel.do_execute("demo-again", silent=False)

    assert first_reply["status"] == "ok"
    assert first_reply["payload"] == []
    assert second_reply["status"] == "ok"
    assert second_reply["payload"] == []
    assert kernel.sipy_shell.command_processor.call_count == 2
    kernel._request_kernel_shutdown.assert_not_called()


def test_request_kernel_shutdown_schedules_both_event_loops():
    control_loop = Mock()
    shell_loop = Mock()
    fake_kernel = SimpleNamespace(
        control_stream=SimpleNamespace(io_loop=control_loop),
        shell_stream=SimpleNamespace(io_loop=shell_loop),
    )

    SiPyKernel._request_kernel_shutdown(fake_kernel)

    control_loop.call_later.assert_called_once_with(0.1, control_loop.stop)
    shell_loop.call_later.assert_called_once_with(0.1, shell_loop.stop)
