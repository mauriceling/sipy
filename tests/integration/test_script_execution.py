import os
from unittest.mock import Mock

import pytest

from libsipy.interpreter import (
    CommandExecutionError,
    CommandParseError,
    TerminationRequest,
)
from sipy import SiPy_Shell


@pytest.fixture
def shell():
    instance = SiPy_Shell.__new__(SiPy_Shell)
    instance.count = 1
    instance.environment = {"timing": False}
    instance.history = {}
    instance.result = {}
    instance.timestamp = {}
    instance.interpret = None
    return instance


def test_cmd_script_executes_in_order_without_whitespace(shell):
    shell.interpret = Mock(return_value=None)

    result = shell.cmdScript(["  first  ", " second ", "third"])

    assert result is None
    assert [call.args[0] for call in shell.interpret.call_args_list] == [
        "first",
        "second",
        "third",
    ]


def test_cmd_script_stops_at_termination_signal(shell, capsys):
    shell.interpret = Mock(side_effect=[None, TerminationRequest()])

    result = shell.cmdScript(["first", " exit ", "second"])

    assert result == 0
    assert [call.args[0] for call in shell.interpret.call_args_list] == [
        "first",
        "exit",
    ]
    assert "Command #1: first" in capsys.readouterr().out


@pytest.mark.parametrize(
    "statement",
    ["exit", "quit", "exit()", "quit()", "  QUIT() ;  "],
)
def test_script_termination_forms_stop_subsequent_commands(shell, statement):
    shell.interpret = SiPy_Shell.interpret.__get__(shell, SiPy_Shell)
    shell.command_processor = Mock(return_value="done")

    result = shell.cmdScript(["demo", statement, "demo-after-termination"])

    assert result == 0
    shell.command_processor.assert_called_once_with("demo", [], {})
    assert shell.history == {"1": "demo", "2": statement.strip()}
    assert shell.result == {"1": "done"}
    assert set(shell.timestamp) == {"1", "2"}
    assert shell.count == 3


def test_script_failure_is_fail_fast_bookkept_and_recoverable(shell):
    original_error = ValueError("script boom")
    executed = []

    def process(operator, operand, kwargs):
        executed.append(operator)
        if operator == "demo-fail":
            raise original_error
        return "%s-result" % operator

    shell.interpret = SiPy_Shell.interpret.__get__(shell, SiPy_Shell)
    shell.command_processor = Mock(side_effect=process)

    with pytest.raises(CommandExecutionError, match="demo-fail") as error:
        shell.cmdScript(["demo-before", "demo-fail", "demo-after"])

    assert error.value.__cause__ is original_error
    assert executed == ["demo-before", "demo-fail"]
    assert shell.history == {"1": "demo-before", "2": "demo-fail"}
    assert shell.result == {"1": "demo-before-result"}
    assert set(shell.timestamp) == {"1", "2"}
    assert shell.count == 3
    assert shell._script_execution_depth == 0
    assert shell._active_command_id is None

    assert shell.interpret("demo-recovery") == "demo-recovery-result"
    assert executed == ["demo-before", "demo-fail", "demo-recovery"]
    assert shell.history["3"] == "demo-recovery"
    assert shell.result["3"] == "demo-recovery-result"
    assert set(shell.timestamp) == {"1", "2", "3"}
    assert shell.count == 4
    assert shell._script_execution_depth == 0
    assert shell._active_command_id is None


def test_cmd_script_none_return_does_not_stop_execution(shell):
    shell.interpret = Mock(return_value=None)

    shell.cmdScript(["unknown", "next"])

    assert [call.args[0] for call in shell.interpret.call_args_list] == ["unknown", "next"]


def test_run_script_execute_reads_blanks_comments_and_passes_flattened_commands(tmp_path, shell):
    script = tmp_path / "main.sipy"
    script.write_text("  first  \n\n# comment\n second arg=1 \n", encoding="utf-8")
    shell.cmdScript = Mock()

    result = shell.runScript(str(script), "script_execute")

    assert result == ["first", "second arg=1"]
    shell.cmdScript.assert_called_once_with(["first", "second arg=1"])


def test_run_script_execute_missing_file_raises(tmp_path, shell):
    missing = tmp_path / "missing.sipy"

    with pytest.raises(FileNotFoundError):
        shell.runScript(str(missing), "script_execute")


def test_run_script_read_preserves_blank_lines_and_strips_whitespace(tmp_path, shell):
    script = tmp_path / "read.sipy"
    script.write_text("  first  \n\n# comment  \n third \n", encoding="utf-8")

    result = shell.runScript(str(script), "script_read")

    assert result == ["first", "", "# comment", "third"]


def test_run_script_read_does_not_execute_commands(tmp_path, shell):
    script = tmp_path / "read.sipy"
    script.write_text("first\nsecond\n", encoding="utf-8")
    shell.cmdScript = Mock()

    shell.runScript(str(script), "script_read")

    shell.cmdScript.assert_not_called()


def test_run_script_merge_returns_markers_comments_and_blank_behavior(tmp_path, shell):
    script = tmp_path / "main.sipy"
    script.write_text("first\n\n# comment\nsecond\n", encoding="utf-8")

    result = shell.runScript(str(script), "script_merge")

    assert result[0].startswith("# Start script file:")
    assert result[-1].startswith("# End script file:")
    assert "# comment" in result
    assert "" in result
    assert result.count("first") == 1
    assert result.count("second") == 1


def test_run_script_merge_does_not_execute_commands(tmp_path, shell):
    script = tmp_path / "main.sipy"
    script.write_text("first\nsecond\n", encoding="utf-8")
    shell.cmdScript = Mock()

    shell.runScript(str(script), "script_merge")

    shell.cmdScript.assert_not_called()


def test_run_script_merge_missing_file_raises(tmp_path, shell):
    missing = tmp_path / "missing.sipy"

    with pytest.raises(FileNotFoundError):
        shell.runScript(str(missing), "script_merge")


def test_same_directory_include_expands_in_order(tmp_path, shell):
    included = tmp_path / "included.sipy"
    included.write_text("included-first\n included-second \n", encoding="utf-8")
    main = tmp_path / "main.sipy"
    main.write_text("before\n@include included.sipy\nafter\n", encoding="utf-8")
    shell.cmdScript = Mock()

    result = shell.runScript(str(main), "script_execute")

    assert result == ["before", "included-first", "included-second", "after"]
    shell.cmdScript.assert_called_once_with(result)


def test_multiple_includes_expand_in_order(tmp_path, shell):
    one = tmp_path / "one.sipy"
    one.write_text("one-a\none-b\n", encoding="utf-8")
    two = tmp_path / "two.sipy"
    two.write_text("two-a\ntwo-b\n", encoding="utf-8")
    main = tmp_path / "main.sipy"
    main.write_text("start\n@include one.sipy\nmiddle\n@include two.sipy\nend\n", encoding="utf-8")
    shell.cmdScript = Mock()

    result = shell.runScript(str(main), "script_execute")

    assert result == ["start", "one-a", "one-b", "middle", "two-a", "two-b", "end"]
    shell.cmdScript.assert_called_once_with(result)


def test_nested_include_resolves_relative_to_including_script(tmp_path, shell):
    subdir = tmp_path / "subdir"
    subdir.mkdir()
    leaf = subdir / "leaf.sipy"
    leaf.write_text("leaf-command\n", encoding="utf-8")
    nested = subdir / "nested.sipy"
    nested.write_text("nested-command\n@include leaf.sipy\n", encoding="utf-8")
    main = tmp_path / "main.sipy"
    main.write_text("@include subdir/nested.sipy\n", encoding="utf-8")
    shell.cmdScript = Mock()

    result = shell.runScript(str(main), "script_execute")

    assert result == ["nested-command", "leaf-command"]


def test_nested_include_falls_back_to_top_level_directory(tmp_path, shell):
    subdir = tmp_path / "subdir"
    subdir.mkdir()
    nested = subdir / "nested.sipy"
    nested.write_text("@include shared.sipy\n", encoding="utf-8")
    shared = tmp_path / "shared.sipy"
    shared.write_text("shared-command\n", encoding="utf-8")
    main = tmp_path / "main.sipy"
    main.write_text("@include subdir/nested.sipy\n", encoding="utf-8")
    shell.cmdScript = Mock()

    result = shell.runScript(str(main), "script_execute")

    assert result == ["shared-command"]


def test_nested_include_prefers_including_script_directory_when_both_exist(tmp_path, shell):
    subdir = tmp_path / "subdir"
    subdir.mkdir()
    (subdir / "shared.sipy").write_text("local-command\n", encoding="utf-8")
    (tmp_path / "shared.sipy").write_text("root-command\n", encoding="utf-8")
    nested = subdir / "nested.sipy"
    nested.write_text("@include shared.sipy\n", encoding="utf-8")
    main = tmp_path / "main.sipy"
    main.write_text("@include subdir/nested.sipy\n", encoding="utf-8")
    shell.cmdScript = Mock()

    result = shell.runScript(str(main), "script_execute")

    assert result == ["local-command"]


def test_missing_include_raises_file_not_found(tmp_path, shell):
    main = tmp_path / "main.sipy"
    main.write_text("@include missing.sipy\n", encoding="utf-8")

    with pytest.raises(FileNotFoundError):
        shell.runScript(str(main), "script_execute")


def test_run_script_execute_calls_cmd_script_once(tmp_path, shell):
    script = tmp_path / "main.sipy"
    script.write_text("one\ntwo\n", encoding="utf-8")
    shell.cmdScript = Mock()

    result = shell.runScript(str(script), "script_execute")

    assert result == ["one", "two"]
    shell.cmdScript.assert_called_once_with(["one", "two"])


def test_run_script_merge_missing_include_raises(tmp_path, shell):
    main = tmp_path / "main.sipy"
    main.write_text("@include missing.sipy\n", encoding="utf-8")

    with pytest.raises(FileNotFoundError):
        shell.runScript(str(main), "script_merge")


@pytest.mark.parametrize(
    "directive", ["@include", "@include \"unfinished"]
)
def test_malformed_include_raises_before_executing_commands(tmp_path, shell, directive):
    main = tmp_path / "main.sipy"
    main.write_text("before\n%s\nafter\n" % directive, encoding="utf-8")
    shell.cmdScript = Mock()

    with pytest.raises(ValueError, match="@include"):
        shell.runScript(str(main), "script_execute")

    shell.cmdScript.assert_not_called()


def test_self_include_raises_before_executing_commands(tmp_path, shell):
    main = tmp_path / "main.sipy"
    main.write_text("before\n@include main.sipy\nafter\n", encoding="utf-8")
    shell.cmdScript = Mock()

    with pytest.raises(ValueError, match="Circular @include"):
        shell.runScript(str(main), "script_execute")

    shell.cmdScript.assert_not_called()


def test_circular_includes_raise_before_executing_commands(tmp_path, shell):
    first = tmp_path / "first.sipy"
    second = tmp_path / "second.sipy"
    first.write_text("before\n@include second.sipy\nafter\n", encoding="utf-8")
    second.write_text("@include first.sipy\n", encoding="utf-8")
    shell.cmdScript = Mock()

    with pytest.raises(ValueError, match="Circular @include"):
        shell.runScript(str(first), "script_execute")

    shell.cmdScript.assert_not_called()


def test_repeated_include_without_cycle_expands_each_time(tmp_path, shell):
    included = tmp_path / "included.sipy"
    included.write_text("included\n", encoding="utf-8")
    main = tmp_path / "main.sipy"
    main.write_text("@include included.sipy\n@include included.sipy\n", encoding="utf-8")
    shell.cmdScript = Mock()

    result = shell.runScript(str(main), "script_execute")

    assert result == ["included", "included"]


def test_unsupported_script_operation_raises_clear_error(tmp_path, shell):
    script = tmp_path / "main.sipy"
    script.write_text("command\n", encoding="utf-8")

    with pytest.raises(ValueError, match="Unsupported script operation"):
        shell.runScript(str(script), "script_unknown")


def test_actual_interpreter_executes_expanded_commands_in_order(tmp_path, shell):
    nested = tmp_path / "nested.sipy"
    nested.write_text("copyright\n", encoding="utf-8")
    main = tmp_path / "main.sipy"
    main.write_text("citation\n@include nested.sipy\ncitation\n", encoding="utf-8")
    executed = []
    shell.interpret = SiPy_Shell.interpret.__get__(shell, SiPy_Shell)
    shell.command_processor = SiPy_Shell.command_processor.__get__(shell, SiPy_Shell)
    shell.do_citation = lambda: executed.append("citation")
    shell.do_copyright = lambda: executed.append("copyright")

    shell.interpret('script execute file="%s"' % main)

    assert executed == ["citation", "copyright", "citation"]


def test_termination_in_included_script_stops_calling_script(tmp_path, shell):
    included = tmp_path / "included.sipy"
    included.write_text("demo-included\nquit()\ndemo-included-after\n", encoding="utf-8")
    main = tmp_path / "main.sipy"
    main.write_text(
        "demo-before\n@include included.sipy\ndemo-after\n", encoding="utf-8"
    )
    shell.interpret = SiPy_Shell.interpret.__get__(shell, SiPy_Shell)
    shell.command_processor = Mock(return_value="done")

    result = shell.runScript(str(main), "script_execute")

    assert result == 0

    assert [call.args[0] for call in shell.command_processor.call_args_list] == [
        "demo-before",
        "demo-included",
    ]
    assert shell.history == {
        "1": "demo-before",
        "2": "demo-included",
        "3": "quit()",
    }
    assert shell.result == {"1": "done", "2": "done"}
    assert set(shell.timestamp) == {"1", "2", "3"}
    assert shell.count == 4


def test_termination_in_nested_script_invocation_stops_calling_script(tmp_path, shell):
    inner = tmp_path / "inner.sipy"
    inner.write_text("demo-inner\nexit\ndemo-inner-after\n", encoding="utf-8")
    outer = tmp_path / "outer.sipy"
    outer.write_text(
        'script execute file="%s"\ndemo-outer-after\n' % inner,
        encoding="utf-8",
    )
    shell.interpret = SiPy_Shell.interpret.__get__(shell, SiPy_Shell)
    shell.command_processor = SiPy_Shell.command_processor.__get__(shell, SiPy_Shell)
    shell.do_script = SiPy_Shell.do_script.__get__(shell, SiPy_Shell)
    shell.runScript = SiPy_Shell.runScript.__get__(shell, SiPy_Shell)
    shell.cmdScript = SiPy_Shell.cmdScript.__get__(shell, SiPy_Shell)
    executed = []
    original_command_processor = shell.command_processor

    def recording_command_processor(operator, operand, kwargs):
        if operator != "script":
            executed.append(operator)
            return "done"
        return original_command_processor(operator, operand, kwargs)

    shell.command_processor = recording_command_processor

    shell.runScript(str(outer), "script_execute")

    assert executed == ["demo-inner"]
    assert shell.history == {
        "1": 'script execute file="%s"' % inner,
        "2": "demo-inner",
        "3": "exit",
    }
    assert shell.result == {"2": "done"}
    assert set(shell.timestamp) == {"1", "2", "3"}
    assert shell.count == 4


def test_multiple_nested_script_commands_receive_unique_identifiers(tmp_path, shell):
    inner = tmp_path / "inner.sipy"
    inner.write_text("demo-one\ndemo-two\n", encoding="utf-8")
    outer = tmp_path / "outer.sipy"
    outer.write_text(
        'script execute file="%s"\ndemo-outer-after\n' % inner,
        encoding="utf-8",
    )
    shell.interpret = SiPy_Shell.interpret.__get__(shell, SiPy_Shell)
    shell.command_processor = SiPy_Shell.command_processor.__get__(shell, SiPy_Shell)
    shell.do_script = SiPy_Shell.do_script.__get__(shell, SiPy_Shell)
    shell.runScript = SiPy_Shell.runScript.__get__(shell, SiPy_Shell)
    shell.cmdScript = SiPy_Shell.cmdScript.__get__(shell, SiPy_Shell)
    executed = []
    original_command_processor = shell.command_processor

    def recording_command_processor(operator, operand, kwargs):
        if operator != "script":
            executed.append(operator)
            return "%s-result" % operator
        return original_command_processor(operator, operand, kwargs)

    shell.command_processor = recording_command_processor

    shell.runScript(str(outer), "script_execute")

    assert executed == ["demo-one", "demo-two", "demo-outer-after"]
    assert shell.history == {
        "1": 'script execute file="%s"' % inner,
        "2": "demo-one",
        "3": "demo-two",
        "4": "demo-outer-after",
    }
    assert shell.result == {
        "1": ["demo-one", "demo-two"],
        "2": "demo-one-result",
        "3": "demo-two-result",
        "4": "demo-outer-after-result",
    }
    assert set(shell.timestamp) == {"1", "2", "3", "4"}
    assert shell.count == 5


def test_nested_script_failure_propagates_and_interpreter_recovers(tmp_path, shell):
    inner = tmp_path / "inner.sipy"
    inner.write_text("demo-inner\ndemo-fail\ndemo-inner-after\n", encoding="utf-8")
    outer = tmp_path / "outer.sipy"
    outer.write_text(
        'script execute file="%s"\ndemo-outer-after\n' % inner,
        encoding="utf-8",
    )
    recovery = tmp_path / "recovery.sipy"
    recovery.write_text("demo-recovery\n", encoding="utf-8")
    shell.interpret = SiPy_Shell.interpret.__get__(shell, SiPy_Shell)
    shell.command_processor = SiPy_Shell.command_processor.__get__(shell, SiPy_Shell)
    shell.do_script = SiPy_Shell.do_script.__get__(shell, SiPy_Shell)
    shell.runScript = SiPy_Shell.runScript.__get__(shell, SiPy_Shell)
    shell.cmdScript = SiPy_Shell.cmdScript.__get__(shell, SiPy_Shell)
    original_error = ValueError("nested boom")
    executed = []
    original_command_processor = shell.command_processor

    def recording_command_processor(operator, operand, kwargs):
        if operator != "script":
            executed.append(operator)
            if operator == "demo-fail":
                raise original_error
            return "%s-result" % operator
        return original_command_processor(operator, operand, kwargs)

    shell.command_processor = recording_command_processor

    with pytest.raises(CommandExecutionError, match="demo-fail") as error:
        shell.runScript(str(outer), "script_execute")

    assert error.value.__cause__ is original_error
    assert executed == ["demo-inner", "demo-fail"]
    assert shell.history == {
        "1": 'script execute file="%s"' % inner,
        "2": "demo-inner",
        "3": "demo-fail",
    }
    assert shell.result == {"2": "demo-inner-result"}
    assert set(shell.timestamp) == {"1", "2", "3"}
    assert shell.count == 4
    assert shell._script_execution_depth == 0
    assert shell._active_command_id is None

    shell.runScript(str(recovery), "script_execute")

    assert executed == ["demo-inner", "demo-fail", "demo-recovery"]
    assert shell.history["4"] == "demo-recovery"
    assert shell.result["4"] == "demo-recovery-result"
    assert set(shell.timestamp) == {"1", "2", "3", "4"}
    assert shell.count == 5
    assert shell._script_execution_depth == 0
    assert shell._active_command_id is None


def test_script_merge_expands_same_directory_include(tmp_path, shell):
    included = tmp_path / "included.sipy"
    included.write_text("included-first\nincluded-second\n", encoding="utf-8")
    parent = tmp_path / "parent.sipy"
    parent.write_text("parent-before\n@include included.sipy\nparent-after\n", encoding="utf-8")
    shell.cmdScript = Mock()
    shell.interpret = Mock()

    result = shell.runScript(str(parent), "script_merge")

    assert result == [
        f"# Start script file: {parent}",
        "parent-before",
        f"# Start script file: {included}",
        "included-first",
        "included-second",
        f"# End script file: {included}",
        "parent-after",
        f"# End script file: {parent}",
    ]
    assert result.index(f"# Start script file: {included}") < result.index("included-first")
    assert result.index("included-second") < result.index(f"# End script file: {included}")
    assert result.index(f"# Start script file: {parent}") == 0
    assert result[-1] == f"# End script file: {parent}"
    shell.cmdScript.assert_not_called()
    shell.interpret.assert_not_called()


def test_execute_utf8_script_with_non_ascii_characters(tmp_path, shell):
    script = tmp_path / "utf8.sipy"
    script.write_text("demo-π\ndemo-中文\n", encoding="utf-8")
    shell.cmdScript = Mock(return_value=None)

    result = shell.runScript(str(script), "script_execute")

    assert result == ["demo-π", "demo-中文"]
    shell.cmdScript.assert_called_once_with(["demo-π", "demo-中文"])


def test_execute_utf8_script_with_bom(tmp_path, shell):
    script = tmp_path / "bom.sipy"
    script.write_bytes("\ufeffdemo-π\ndemo-after\n".encode("utf-8"))
    shell.cmdScript = Mock(return_value=None)

    result = shell.runScript(str(script), "script_execute")

    assert result == ["demo-π", "demo-after"]
    shell.cmdScript.assert_called_once_with(["demo-π", "demo-after"])


def test_execute_included_utf8_script_with_bom(tmp_path, shell):
    included = tmp_path / "included.sipy"
    included.write_bytes("\ufeffdemo-included-中文\n".encode("utf-8"))
    main = tmp_path / "main.sipy"
    main.write_text("demo-before\n@include included.sipy\ndemo-after\n", encoding="utf-8")
    shell.cmdScript = Mock(return_value=None)

    result = shell.runScript(str(main), "script_execute")

    assert result == ["demo-before", "demo-included-中文", "demo-after"]
    shell.cmdScript.assert_called_once_with(result)


def test_script_read_utf8_script_with_bom(tmp_path, shell):
    script = tmp_path / "read.sipy"
    script.write_bytes("\ufeffdemo-π\n demo-中文 \n".encode("utf-8"))
    shell.do_script = SiPy_Shell.do_script.__get__(shell, SiPy_Shell)
    shell.runScript = SiPy_Shell.runScript.__get__(shell, SiPy_Shell)

    result = shell.do_script(["read"], {"file": str(script)})

    assert result == ["demo-π", "demo-中文"]


def test_script_merge_utf8_output_has_no_bom(tmp_path, shell):
    included = tmp_path / "included.sipy"
    included.write_bytes("\ufeffdemo-included-中文\n".encode("utf-8"))
    main = tmp_path / "main.sipy"
    main.write_bytes("\ufeffdemo-main-π\n@include included.sipy\n".encode("utf-8"))
    output = tmp_path / "merged.sipy"
    shell.do_script = SiPy_Shell.do_script.__get__(shell, SiPy_Shell)
    shell.runScript = SiPy_Shell.runScript.__get__(shell, SiPy_Shell)

    result = shell.do_script(
        ["merge"], {"file": str(main), "output": str(output)}
    )

    output_bytes = output.read_bytes()
    assert not output_bytes.startswith("\ufeff".encode("utf-8"))
    assert output_bytes.decode("utf-8").splitlines() == result
    assert "demo-main-π" in result
    assert "demo-included-中文" in result
    assert not any("\ufeff" in line for line in result)


@pytest.mark.parametrize(
    "operand,kwargs",
    [
        ([], {}),
        (["execute"], {}),
        (["read"], {}),
        (["merge"], {}),
        (["merge", "input.sipy"], {}),
        (["merge"], {"file": "input.sipy"}),
        (["merge"], {"output": "output.sipy"}),
        (["execute", "input.sipy", "extra"], {}),
        (["read", "input.sipy", "extra"], {}),
        (["merge", "input.sipy", "output.sipy", "extra"], {}),
        (["execute"], {"file": "input.sipy", "output": "output.sipy"}),
        (["read"], {"filename": "input.sipy"}),
        (["merge"], {"file": "input.sipy", "output": "output.sipy", "extra": "x"}),
        (["execute", "input.sipy"], {"file": "other.sipy"}),
        (["read", "input.sipy"], {"file": "other.sipy"}),
        (
            ["merge", "input.sipy", "output.sipy"],
            {"file": "input.sipy", "output": "output.sipy"},
        ),
        (["execute", ""], {}),
        (["read", "   "], {}),
        (["execute"], {"file": ""}),
        (["merge", "", "output.sipy"], {}),
        (["merge", "input.sipy", ""], {}),
        (["merge"], {"file": "", "output": "output.sipy"}),
        (["merge"], {"file": "input.sipy", "output": "   "}),
    ],
)
def test_do_script_rejects_invalid_arguments(shell, operand, kwargs):
    shell.do_script = SiPy_Shell.do_script.__get__(shell, SiPy_Shell)
    shell.runScript = Mock()

    with pytest.raises(CommandParseError):
        shell.do_script(operand, kwargs)

    shell.runScript.assert_not_called()


@pytest.mark.parametrize(
    "operand,kwargs,operation",
    [
        (["execute", "input.sipy"], {}, "script_execute"),
        (["execute"], {"file": "input.sipy"}, "script_execute"),
        (["read", "input.sipy"], {}, "script_read"),
        (["read"], {"file": "input.sipy"}, "script_read"),
    ],
)
def test_do_script_valid_execute_and_read_forms(
    shell, operand, kwargs, operation
):
    shell.do_script = SiPy_Shell.do_script.__get__(shell, SiPy_Shell)
    shell.runScript = Mock(return_value="script-result")

    result = shell.do_script(operand, kwargs)

    assert result == "script-result"
    shell.runScript.assert_called_once_with(os.path.abspath("input.sipy"), operation)


@pytest.mark.parametrize("use_keywords", [False, True])
def test_do_script_valid_merge_forms(tmp_path, shell, use_keywords):
    script = tmp_path / "input.sipy"
    output = tmp_path / "output.sipy"
    shell.do_script = SiPy_Shell.do_script.__get__(shell, SiPy_Shell)
    shell.runScript = Mock(return_value=["merged-π"])

    if use_keywords:
        result = shell.do_script(
            ["merge"], {"file": str(script), "output": str(output)}
        )
    else:
        result = shell.do_script(["merge", str(script), str(output)], {})

    assert result == ["merged-π"]
    shell.runScript.assert_called_once_with(str(script), "script_merge")
    output_bytes = output.read_bytes()
    assert not output_bytes.startswith("\ufeff".encode("utf-8"))
    assert output_bytes.decode("utf-8").splitlines() == ["merged-π"]
