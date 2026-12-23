import importlib
import sys
import uuid
from unittest.mock import Mock

import pytest

from sipy_plugins.base_plugin import BasePlugin
from sipy_pm import PluginManager


@pytest.fixture
def manager():
    return PluginManager(
        {
            "plugin_suppress": True,
            "sipy_directory": "sipy-home",
            "rscript_exe": "Rscript",
        }
    )


@pytest.fixture
def plugin_package(tmp_path, monkeypatch):
    package_name = f"test_plugins_{uuid.uuid4().hex}"
    package_dir = tmp_path / package_name
    package_dir.mkdir()
    (package_dir / "__init__.py").write_text("", encoding="utf-8")
    monkeypatch.syspath_prepend(str(tmp_path))
    importlib.invalidate_caches()

    def write_plugin(module_name, source):
        (package_dir / f"{module_name}.py").write_text(source, encoding="utf-8")
        importlib.invalidate_caches()
        return module_name

    yield package_name, package_dir, write_plugin

    for module_name in list(sys.modules):
        if module_name == package_name or module_name.startswith(package_name + "."):
            del sys.modules[module_name]


class RecordingPlugin(BasePlugin):
    def __init__(self, failures=None, result="result"):
        super().__init__(name="Recording Plugin")
        self.failures = failures or {}
        self.result = result
        self.events = []
        self.received_kwargs = None

    def _record(self, event):
        self.events.append(event)
        failure = self.failures.get(event)
        if failure is not None:
            raise failure

    def initialize(self):
        self._record("initialize")
        self.is_initialized = True

    def pre_execute(self):
        self._record("pre_execute")

    def execute(self, kwargs):
        self.received_kwargs = dict(kwargs)
        self._record("execute")
        return self.result

    def post_execute(self):
        self._record("post_execute")

    def finalize(self):
        self._record("finalize")
        self.is_initialized = False

    def purpose(self):
        return "recording purpose"

    def usage(self):
        return "recording usage"


def test_successful_plugin_discovery_and_loading(manager, plugin_package, monkeypatch):
    package_name, package_dir, write_plugin = plugin_package
    write_plugin(
        "good",
        """
from sipy_plugins.base_plugin import BasePlugin

class GoodPlugin(BasePlugin):
    def execute(self, kwargs):
        return "good"
""",
    )
    monkeypatch.chdir(package_dir.parent)

    manager.load_plugins_from_directory(package_name)

    assert set(manager.plugins) == {"good"}
    assert manager.execute_plugin("good", {}) == "good"


def test_duplicate_plugin_loading_keeps_existing_instance(manager, plugin_package):
    package_name, _, write_plugin = plugin_package
    write_plugin(
        "good",
        """
from sipy_plugins.base_plugin import BasePlugin

class GoodPlugin(BasePlugin):
    pass
""",
    )

    manager.load_plugin(package_name, "good")
    first = manager.plugins["good"]
    manager.load_plugin(package_name, "good")

    assert manager.plugins["good"] is first


def test_invalid_plugin_module_is_not_loaded(manager, plugin_package, capsys):
    package_name, _, write_plugin = plugin_package
    write_plugin("invalid", "VALUE = 1\n")

    manager.load_plugin(package_name, "invalid")

    assert "invalid" not in manager.plugins
    assert "No valid plugin class" in capsys.readouterr().out


def test_plugin_constructor_failure_is_not_loaded(manager, plugin_package, capsys):
    package_name, _, write_plugin = plugin_package
    write_plugin(
        "broken",
        """
from sipy_plugins.base_plugin import BasePlugin

class BrokenPlugin(BasePlugin):
    def __init__(self):
        raise RuntimeError("constructor failed")
""",
    )

    manager.load_plugin(package_name, "broken")

    assert "broken" not in manager.plugins
    assert "constructor failed" in capsys.readouterr().out


def test_unload_existing_and_nonexistent_plugins(manager, capsys):
    plugin = RecordingPlugin()
    manager.plugins["recording"] = plugin

    manager.unload_plugin("recording")
    manager.unload_plugin("missing")

    assert manager.plugins == {}
    assert "Plugin 'missing' not found" in capsys.readouterr().out


def test_executing_nonexistent_plugin_raises_key_error(manager):
    with pytest.raises(KeyError, match="does not exist"):
        manager.execute_plugin("missing", {})


def test_successful_execution_returns_value_and_runs_lifecycle(manager):
    plugin = RecordingPlugin(result={"answer": 42})
    manager.plugins["recording"] = plugin

    result = manager.execute_plugin("recording", {"value": 1})

    assert result == {"answer": 42}
    assert plugin.events == [
        "initialize",
        "pre_execute",
        "execute",
        "post_execute",
        "finalize",
    ]
    assert plugin.received_kwargs == {
        "value": 1,
        "sipy_directory": "sipy-home",
        "rscript_exe": "Rscript",
    }
    assert plugin.is_initialized is False


def test_successful_execution_can_return_none(manager):
    plugin = RecordingPlugin(result=None)
    manager.plugins["recording"] = plugin

    assert manager.execute_plugin("recording", {}) is None
    assert plugin.events[-1] == "finalize"


@pytest.mark.parametrize(
    ("stage", "expected_events"),
    [
        ("initialize", ["initialize", "finalize"]),
        ("pre_execute", ["initialize", "pre_execute", "finalize"]),
        (
            "execute",
            ["initialize", "pre_execute", "execute", "post_execute", "finalize"],
        ),
        (
            "post_execute",
            ["initialize", "pre_execute", "execute", "post_execute", "finalize"],
        ),
        (
            "finalize",
            ["initialize", "pre_execute", "execute", "post_execute", "finalize"],
        ),
    ],
)
def test_lifecycle_failures_propagate_and_finalize(manager, stage, expected_events):
    failure = RuntimeError(f"{stage} failed")
    plugin = RecordingPlugin(failures={stage: failure})
    manager.plugins["recording"] = plugin

    with pytest.raises(RuntimeError, match=f"{stage} failed"):
        manager.execute_plugin("recording", {})

    assert plugin.events == expected_events


@pytest.mark.parametrize("stage", ["initialize", "pre_execute", "execute", "post_execute"])
def test_finalize_failure_does_not_mask_original_failure(manager, stage):
    original = RuntimeError(f"{stage} failed")
    plugin = RecordingPlugin(
        failures={stage: original, "finalize": ValueError("finalize failed")}
    )
    manager.plugins["recording"] = plugin

    with pytest.raises(RuntimeError, match=f"{stage} failed"):
        manager.execute_plugin("recording", {})

    assert plugin.events[-1] == "finalize"


def test_post_execute_failure_does_not_mask_execution_failure(manager):
    plugin = RecordingPlugin(
        failures={
            "execute": RuntimeError("execute failed"),
            "post_execute": ValueError("post failed"),
        }
    )
    manager.plugins["recording"] = plugin

    with pytest.raises(RuntimeError, match="execute failed"):
        manager.execute_plugin("recording", {})

    assert plugin.events[-2:] == ["post_execute", "finalize"]


def test_base_plugin_partial_initialization_cleans_up_and_resets_state():
    class PartialPlugin(BasePlugin):
        def __init__(self):
            super().__init__()
            self.cleaned = False

        def setup(self):
            raise RuntimeError("setup failed")

        def cleanup(self):
            self.cleaned = True

    plugin = PartialPlugin()

    with pytest.raises(RuntimeError, match="setup failed"):
        plugin.initialize()

    assert plugin.cleaned is True
    assert plugin.is_initialized is False


def test_base_plugin_finalize_resets_state_when_cleanup_fails():
    class FailingCleanupPlugin(BasePlugin):
        def cleanup(self):
            raise RuntimeError("cleanup failed")

    plugin = FailingCleanupPlugin()
    plugin.initialize()

    with pytest.raises(RuntimeError, match="cleanup failed"):
        plugin.finalize()

    assert plugin.is_initialized is False


@pytest.mark.parametrize("method_name", ["get_purpose", "get_usage"])
def test_missing_plugin_information_methods_raise_key_error(manager, method_name):
    with pytest.raises(KeyError, match="does not exist"):
        getattr(manager, method_name)("missing")


def test_plugin_information_methods_return_loaded_plugin_text(manager):
    manager.plugins["recording"] = RecordingPlugin()

    assert manager.get_purpose("recording") == "recording purpose"
    assert manager.get_usage("recording") == "recording usage"


@pytest.mark.parametrize(
    ("operand", "manager_method"),
    [
        (["recording"], "execute_plugin"),
        (["recording", "purpose"], "get_purpose"),
        (["recording", "usage"], "get_usage"),
    ],
)
def test_plugin_command_unloads_after_unexpected_exception(
    operand, manager_method
):
    from sipy import SiPy_Shell

    shell = SiPy_Shell.__new__(SiPy_Shell)
    shell.environment = {"plugin_directory": "sipy_plugins"}
    shell.sipy_pm = Mock()
    getattr(shell.sipy_pm, manager_method).side_effect = RuntimeError("boom")

    with pytest.raises(RuntimeError, match="boom"):
        shell.do_plugin(operand, {})

    shell.sipy_pm.load_plugin.assert_called_once_with(
        "sipy_plugins", "recording"
    )
    shell.sipy_pm.unload_plugin.assert_called_once_with("recording")
