import sys
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

import sipy as sipy_module
from libsipy.interpreter import (
    CommandExecutionError,
    CommandParseError,
    SiPyInterpreterError,
    TerminationRequest,
    UnknownCommandError,
    is_termination_command,
)
from sipy import SiPy_Shell


@pytest.fixture
def shell():
    """Create a minimal shell without invoking runtime discovery or GUI setup."""
    instance = SiPy_Shell.__new__(SiPy_Shell)
    instance.count = 1
    instance.environment = {"timing": False, "prompt": ">>>"}
    instance.history = {}
    instance.result = {}
    instance.timestamp = {}
    instance.command_processor = Mock(return_value="command-result")
    return instance


def test_basic_positional_and_keyword_parsing(shell):
    ret = shell.interpret("DeMo alpha beta first=one second=two")

    assert ret == "command-result"
    shell.command_processor.assert_called_once_with(
        "demo",
        ["alpha", "beta"],
        {"first": "one", "second": "two"},
    )
    assert shell.history == {"1": "DeMo alpha beta first=one second=two"}
    assert shell.result == {"1": "command-result"}
    assert "1" in shell.timestamp
    assert shell.count == 2


def test_command_without_arguments(shell):
    assert shell.interpret("demo") == "command-result"
    shell.command_processor.assert_called_once_with("demo", [], {})


def test_leading_trailing_and_repeated_whitespace(shell):
    ret = shell.interpret("   TEST   alpha    beta   key=value   ")

    assert ret == "command-result"
    shell.command_processor.assert_called_once_with(
        "test",
        ["alpha", "beta"],
        {"key": "value"},
    )
    assert shell.history == {"1": "   TEST   alpha    beta   key=value   "}


def test_quoted_arguments_are_unwrapped(shell):
    shell.interpret('demo "two words" \'three words\' formula="x y"')

    shell.command_processor.assert_called_once_with(
        "demo",
        ["two words", "three words"],
        {"formula": "x y"},
    )


def test_single_and_double_quoted_unspaced_arguments(shell):
    shell.interpret('demo \'single\' "double"')

    shell.command_processor.assert_called_once_with(
        "demo",
        ["single", "double"],
        {},
    )


def test_mixed_positional_and_keyword_arguments(shell):
    shell.interpret("demo left middle=first right")

    shell.command_processor.assert_called_once_with(
        "demo",
        ["left", "right"],
        {"middle": "first"},
    )


def test_multiple_keyword_arguments(shell):
    shell.interpret("demo a=1 b=two c=three")

    shell.command_processor.assert_called_once_with(
        "demo",
        [],
        {"a": "1", "b": "two", "c": "three"},
    )


def test_keyword_value_preserves_additional_equals(shell):
    shell.interpret("demo formula=a=b=c")

    shell.command_processor.assert_called_once_with(
        "demo",
        [],
        {"formula": "a=b=c"},
    )


@pytest.mark.parametrize(
    "statement, positional, keywords",
    [
        ('demo "a=b"', ["a=b"], {}),
        ("demo 'a=b'", ["a=b"], {}),
        ('demo "a=b" \'c=d\'', ["a=b", "c=d"], {}),
        ('demo "a=b" key="x=y"', ["a=b"], {"key": "x=y"}),
        ("demo key=a=b", [], {"key": "a=b"}),
        ('demo key="a=b"', [], {"key": "a=b"}),
    ],
)
def test_equals_in_quoted_positional_and_keyword_arguments(shell, statement, positional, keywords):
    shell.interpret(statement)

    shell.command_processor.assert_called_once_with("demo", positional, keywords)


def test_operator_is_normalized_to_lowercase(shell):
    shell.interpret("MIXEDCASE operand")

    shell.command_processor.assert_called_once_with(
        "mixedcase",
        ["operand"],
        {},
    )


def test_unknown_command_raises_and_is_bookkept_without_result(shell):
    shell.command_processor = SiPy_Shell.command_processor.__get__(shell, SiPy_Shell)

    with pytest.raises(UnknownCommandError, match="unknownoperation"):
        shell.interpret("UnknownOperation argument")

    assert shell.history == {"1": "UnknownOperation argument"}
    assert shell.result == {}
    assert "1" in shell.timestamp
    assert shell.count == 2


def test_empty_statement_is_a_no_op(shell, capsys):
    ret = shell.interpret("")

    assert ret is None
    assert shell.history == {}
    assert shell.result == {}
    assert shell.timestamp == {}
    assert shell.count == 1
    assert capsys.readouterr().out == ""


def test_whitespace_only_statement_is_a_no_op(shell, capsys):
    ret = shell.interpret("   \t   ")

    assert ret is None
    assert shell.history == {}
    assert shell.result == {}
    assert shell.timestamp == {}
    assert shell.count == 1
    assert capsys.readouterr().out == ""


@pytest.mark.parametrize(
    "statement",
    [
        "exit",
        "quit",
        "exit()",
        "quit()",
        "  EXIT  ",
        "\tQuit()\t",
        "exit;",
        " quit() ; ",
    ],
)
def test_termination_commands_raise_distinguishable_signal(shell, statement):
    with pytest.raises(TerminationRequest):
        shell.interpret(statement)

    shell.command_processor.assert_not_called()
    assert shell.history == {"1": statement}
    assert shell.result == {}
    assert "1" in shell.timestamp
    assert shell.count == 2


@pytest.mark.parametrize(
    "statement",
    ["exit now", "exit;;", "exit ()", "quit(argument)", "exiting"],
)
def test_non_termination_statements_are_not_recognised(statement):
    assert not is_termination_command(statement)


def test_termination_signal_is_not_an_interpreter_error():
    assert not issubclass(TerminationRequest, SiPyInterpreterError)


def test_citation_dispatches_through_intercept_processor_and_records_result(shell, capsys):
    shell.do_citation = Mock(return_value="citation-text")

    ret = shell.interpret("citation")

    assert ret == "citation-text"
    assert shell.result == {"1": "citation-text"}
    assert shell.count == 2


def test_dot_prefixed_shell_command_dispatches_execute_shell(shell):
    ret = shell.interpret(".dir /p | findstr sipy")

    assert ret == "command-result"
    shell.command_processor.assert_called_once_with(
        "execute",
        ["shell"],
        {"command": "dir /p | findstr sipy"},
    )
    assert shell.history == {"1": ".dir /p | findstr sipy"}
    assert shell.result == {"1": "command-result"}
    assert shell.count == 2


def test_dot_prefixed_command_preserves_repeated_spaces(shell):
    shell.interpret(".echo  one   two")

    shell.command_processor.assert_called_once_with(
        "execute",
        ["shell"],
        {"command": "echo  one   two"},
    )


def test_command_execution_error_preserves_cause_and_bookkeeping(shell, capsys):
    original_error = ValueError("boom")
    shell.result = {"1": "previous result"}
    shell.command_processor = Mock(side_effect=original_error)

    with pytest.raises(CommandExecutionError, match="demo") as error:
        shell.interpret("demo argument")

    assert error.value.__cause__ is original_error
    assert shell.history == {"1": "demo argument"}
    assert shell.result == {"1": "previous result"}
    assert "1" in shell.timestamp
    assert shell.count == 2
    assert capsys.readouterr().out == ""


def test_format_exception_info_reports_exception_class_arguments_and_traceback():
    shell = SiPy_Shell.__new__(SiPy_Shell)

    try:
        raise ValueError("boom")
    except ValueError:
        exception_name, arguments, traceback_lines = shell.formatExceptionInfo()

    assert exception_name == "ValueError"
    assert arguments == "<no args>"
    assert traceback_lines


def test_history_result_and_counter_progress_across_successful_commands(shell):
    shell.command_processor = Mock(side_effect=["first-result", "second-result"])

    assert shell.interpret("first") == "first-result"
    assert shell.interpret("second") == "second-result"

    assert shell.history == {"1": "first", "2": "second"}
    assert shell.result == {"1": "first-result", "2": "second-result"}
    assert set(shell.timestamp) == {"1", "2"}
    assert shell.count == 3


def test_nested_interpreted_commands_receive_unique_identifiers(shell):
    def process(operator, operand, kwargs):
        if operator == "outer":
            assert shell.interpret("inner-one") == "inner-one-result"
            assert shell.interpret("inner-two") == "inner-two-result"
            return "outer-result"
        return "%s-result" % operator

    shell.command_processor = Mock(side_effect=process)

    assert shell.interpret("outer") == "outer-result"
    assert shell.history == {
        "1": "outer",
        "2": "inner-one",
        "3": "inner-two",
    }
    assert shell.result == {
        "1": "outer-result",
        "2": "inner-one-result",
        "3": "inner-two-result",
    }
    assert set(shell.timestamp) == {"1", "2", "3"}
    assert shell.count == 4


def test_interpret_uses_public_parser(monkeypatch, shell):
    parser = Mock(return_value=("demo", ["one"], {"key": "two"}))
    monkeypatch.setattr(sipy_module, "parse_command", parser)

    assert shell.interpret("original statement") == "command-result"

    parser.assert_called_once_with("original statement")
    shell.command_processor.assert_called_once_with("demo", ["one"], {"key": "two"})


def test_parser_exceptions_are_in_interpreter_hierarchy():
    assert issubclass(CommandParseError, SiPyInterpreterError)
    assert issubclass(CommandParseError, ValueError)
    assert issubclass(UnknownCommandError, SiPyInterpreterError)
    assert issubclass(CommandExecutionError, SiPyInterpreterError)


@pytest.mark.parametrize("statement", ["demo key=one key=two", 'demo key="unfinished'])
def test_parser_errors_propagate_and_are_bookkept_once(shell, statement):
    with pytest.raises(CommandParseError):
        shell.interpret(statement)

    shell.command_processor.assert_not_called()
    assert shell.history == {"1": statement}
    assert shell.result == {}
    assert set(shell.timestamp) == {"1"}
    assert shell.count == 2


def test_successful_none_result_is_preserved(shell):
    shell.command_processor = SiPy_Shell.command_processor.__get__(shell, SiPy_Shell)

    assert shell.interpret("try show") is None

    assert shell.history == {"1": "try show"}
    assert shell.result == {"1": None}
    assert "1" in shell.timestamp
    assert shell.count == 2


def test_intercepted_commands_are_case_insensitive(shell):
    shell.do_citation = Mock(return_value="citation-text")

    assert shell.interpret("  CiTaTiOn  ") == "citation-text"

    shell.do_citation.assert_called_once_with()
    assert shell.history == {"1": "  CiTaTiOn  "}
    assert shell.result == {"1": "citation-text"}
    assert "1" in shell.timestamp
    assert shell.count == 2


def test_intercepted_handler_error_is_wrapped(shell):
    original_error = OSError("license unavailable")
    shell.do_citation = Mock(side_effect=original_error)

    with pytest.raises(CommandExecutionError, match="citation") as error:
        shell.interpret("citation")

    assert error.value.__cause__ is original_error
    assert shell.history == {"1": "citation"}
    assert shell.result == {}
    assert "1" in shell.timestamp
    assert shell.count == 2


def test_windows_backslashes_are_preserved(shell):
    shell.interpret(r'demo path=C:\Users\analyst\file.csv')

    shell.command_processor.assert_called_once_with(
        "demo",
        [],
        {"path": r"C:\Users\analyst\file.csv"},
    )


@pytest.mark.parametrize("quote", ['"', "'"])
def test_quoted_keyword_value_with_spaces_and_equals(shell, quote):
    shell.interpret("demo formula=%sx = y%s" % (quote, quote))
    shell.command_processor.assert_called_once_with("demo", [], {"formula": "x = y"})


def test_empty_quoted_arguments_are_empty_strings(shell):
    shell.interpret('demo "" empty=\'\'')
    shell.command_processor.assert_called_once_with("demo", [""], {"empty": ""})


@pytest.mark.parametrize("statement", ['demo value="unfinished', "demo value='unfinished"])
def test_unmatched_quotes_raise_without_dispatch_and_shell_recovers(shell, statement):
    with pytest.raises(CommandParseError, match="Unmatched"):
        shell.interpret(statement)

    shell.command_processor.assert_not_called()
    assert shell.history == {"1": statement}
    assert shell.result == {}
    assert "1" in shell.timestamp
    assert shell.count == 2

    shell.command_processor.reset_mock()
    assert shell.interpret("demo recovered") == "command-result"
    shell.command_processor.assert_called_once_with("demo", ["recovered"], {})


def test_command_line_loop_reports_typed_errors_and_continues(shell, monkeypatch, capsys):
    shell.header = Mock()
    shell.interpret = Mock(
        side_effect=[
            UnknownCommandError("Unknown command: bad"),
            "done",
            TerminationRequest(),
        ]
    )
    statements = iter(["bad", "demo", "exit", "demo-after-exit"])
    monkeypatch.setattr("builtins.input", lambda _prompt: next(statements))

    assert shell.cmdLoop() == 0

    assert [call.args[0] for call in shell.interpret.call_args_list] == [
        "bad",
        "demo",
        "exit",
    ]
    output = capsys.readouterr().out
    assert "Error: Unknown command: bad" in output
    assert "Traceback" not in output


@pytest.mark.parametrize("statement", ["exit", "quit", "exit()", "quit()"])
def test_command_line_loop_terminates_through_interpreter(
    shell, monkeypatch, statement
):
    shell.header = Mock()
    shell.interpret = Mock(side_effect=TerminationRequest())
    statements = iter([statement, "demo-after-termination"])
    monkeypatch.setattr("builtins.input", lambda _prompt: next(statements))

    assert shell.cmdLoop() == 0

    shell.interpret.assert_called_once_with(statement)


def install_fake_gui(monkeypatch, events):
    class FakeWindow:
        def __init__(self):
            self.events = iter(events)
            self.closed = False

        def read(self):
            return next(self.events)

        def close(self):
            self.closed = True

    window = FakeWindow()
    fake_gui = SimpleNamespace(
        WIN_CLOSED="WIN_CLOSED",
        YELLOWS=["yellow"],
        BLUES=["blue"],
        GREENS=["green"],
        theme=Mock(),
        Text=Mock(return_value="text"),
        Multiline=Mock(return_value="multiline"),
        Button=Mock(return_value="button"),
        Window=Mock(return_value=window),
    )
    monkeypatch.setitem(sys.modules, "FreeSimpleGUI", fake_gui)
    return window


def test_gui_reports_typed_errors_and_continues(shell, monkeypatch, capsys):
    window = install_fake_gui(
        monkeypatch,
        [
            ("SEND", {"statement": "bad"}),
            ("SEND", {"statement": "demo"}),
            ("EXIT", {}),
        ],
    )
    shell.interpret = Mock(
        side_effect=[UnknownCommandError("Unknown command: bad"), "done"]
    )

    shell.basic_gui()

    assert [call.args[0] for call in shell.interpret.call_args_list] == ["bad", "demo"]
    assert window.closed
    output = capsys.readouterr().out
    assert "Error: Unknown command: bad" in output
    assert "Traceback" not in output


@pytest.mark.parametrize("statement", ["exit", "quit", "exit()", "quit()"])
def test_gui_terminates_through_interpreter(shell, monkeypatch, statement):
    window = install_fake_gui(
        monkeypatch,
        [
            ("SEND", {"statement": statement}),
            ("SEND", {"statement": "demo-after-termination"}),
        ],
    )
    shell.interpret = Mock(side_effect=TerminationRequest())

    shell.basic_gui()

    shell.interpret.assert_called_once_with(statement)
    assert window.closed
