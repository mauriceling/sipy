from unittest.mock import Mock

import pytest

from sipy import SiPy_Shell


@pytest.fixture
def shell():
    """Create a minimal shell without invoking runtime discovery or GUI setup."""
    instance = SiPy_Shell.__new__(SiPy_Shell)
    instance.count = 1
    instance.environment = {"timing": False}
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


def test_unknown_command_behavior_is_recorded_and_returns_none(shell):
    shell.command_processor = SiPy_Shell.command_processor.__get__(shell, SiPy_Shell)

    ret = shell.interpret("UnknownOperation argument")

    assert ret is None
    assert shell.history == {"1": "UnknownOperation argument"}
    assert shell.result == {"1": None}
    assert shell.count == 2


def test_empty_statement_enters_exception_handler_without_progressing_state(shell, capsys):
    ret = shell.interpret("")

    assert ret is None
    assert shell.history == {"1": ""}
    assert shell.result == {}
    assert shell.timestamp == {}
    assert shell.count == 1
    output = capsys.readouterr().out
    assert "sipy.py" in output
    assert "statement[0]" in output


def test_whitespace_only_statement_enters_exception_handler_without_progressing_state(shell, capsys):
    ret = shell.interpret("   \t   ")

    assert ret is None
    assert shell.history == {"1": "   \t   "}
    assert shell.result == {}
    assert shell.timestamp == {}
    assert shell.count == 1
    output = capsys.readouterr().out
    assert "sipy.py" in output
    assert "statement[0]" in output


def test_exact_exit_returns_exit_and_does_not_progress_state(shell):
    ret = shell.interpret("exit")

    assert ret == "exit"
    assert shell.history == {"1": "exit"}
    assert shell.result == {}
    assert shell.timestamp == {}
    assert shell.count == 1


def test_exact_quit_returns_exit(shell):
    ret = shell.interpret("quit")

    assert ret == "exit"
    assert shell.history == {"1": "quit"}
    assert shell.count == 1


def test_exit_semicolon_is_not_treated_as_the_exit_shortcut(shell):
    ret = shell.interpret("exit;")

    assert ret is None
    assert shell.history == {"1": "exit;"}
    assert shell.result == {"1": None}
    assert shell.count == 2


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


def test_command_processor_exception_is_swallowed_and_state_does_not_progress(shell, capsys):
    shell.command_processor = Mock(side_effect=ValueError("boom"))

    ret = shell.interpret("demo argument")

    assert ret is None
    assert shell.history == {"1": "demo argument"}
    assert shell.result == {}
    assert shell.timestamp == {}
    assert shell.count == 1

    output = capsys.readouterr().out
    assert "sipy.py" in output
    assert "self.command_processor" in output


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
def test_unmatched_quotes_report_error_without_dispatch_and_shell_recovers(shell, capsys, statement):
    assert shell.interpret(statement) is None
    shell.command_processor.assert_not_called()
    assert shell.count == 1
    assert "Parsing error: Unmatched" in capsys.readouterr().out

    assert shell.interpret("demo recovered") == "command-result"
    shell.command_processor.assert_called_once_with("demo", ["recovered"], {})
