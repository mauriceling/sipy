import logging
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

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
    instance.control_stream = SimpleNamespace(io_loop=Mock())
    instance.shell_stream = SimpleNamespace(io_loop=Mock())
    return instance


@pytest.mark.parametrize("statement", ["exit", "quit", "exit()", "quit()"])
def test_termination_requests_kernel_shutdown(kernel, statement):
    reply = kernel.do_execute(statement, silent=False)

    assert reply["status"] == "ok"
    assert reply["payload"] == [{"source": "ask_exit", "keepkernel": False}]
    for stream in (kernel.control_stream, kernel.shell_stream):
        stream.io_loop.call_later.assert_called_once_with(0.1, stream.io_loop.stop)
    kernel.sipy_shell.command_processor.assert_not_called()
    assert kernel.sipy_shell.history == {"1": statement}
    assert kernel.sipy_shell.result == {}


def test_termination_stops_subsequent_lines_in_cell(kernel):
    reply = kernel.do_execute("demo\nexit\ndemo-after-termination", silent=False)

    assert reply["status"] == "ok"
    assert reply["payload"] == [{"source": "ask_exit", "keepkernel": False}]
    kernel.sipy_shell.command_processor.assert_called_once_with("demo", [], {})


def test_ordinary_cells_continue_without_kernel_shutdown(kernel):
    first_reply = kernel.do_execute("demo", silent=False)
    second_reply = kernel.do_execute("demo-again", silent=False)

    assert first_reply["status"] == "ok"
    assert first_reply["payload"] == []
    assert second_reply["status"] == "ok"
    assert second_reply["payload"] == []
    assert kernel.sipy_shell.command_processor.call_count == 2
    kernel.control_stream.io_loop.call_later.assert_not_called()
    kernel.shell_stream.io_loop.call_later.assert_not_called()
