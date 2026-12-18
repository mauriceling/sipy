import os
from unittest.mock import Mock

import pytest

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


def test_cmd_script_stops_at_exact_exit(shell, capsys):
    shell.interpret = Mock(return_value=None)

    result = shell.cmdScript(["first", " exit ", "second"])

    assert result == 0
    shell.interpret.assert_called_once_with("first")
    assert "Command #1: first" in capsys.readouterr().out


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


def test_nested_include_with_subdirectory_resolves_only_from_top_level_directory(tmp_path, shell):
    subdir = tmp_path / "subdir"
    subdir.mkdir()
    leaf = subdir / "leaf.sipy"
    leaf.write_text("leaf-command\n", encoding="utf-8")
    nested = subdir / "nested.sipy"
    nested.write_text("nested-command\n@include leaf.sipy\n", encoding="utf-8")
    main = tmp_path / "main.sipy"
    main.write_text("@include subdir/nested.sipy\n", encoding="utf-8")

    with pytest.raises(FileNotFoundError):
        shell.runScript(str(main), "script_execute")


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
