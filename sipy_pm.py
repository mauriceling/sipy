'''!
Plugin Manager for SiPy

Date created: 15th November 2023

License: GNU General Public License version 3 for academic or 
not-for-profit use only

SiPy package is free software: you can redistribute it and/or 
modify it under the terms of the GNU General Public License as 
published by the Free Software Foundation, either version 3 of the 
License, or (at your option) any later version.

This program is distributed in the hope that it will be useful,
but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
GNU General Public License for more details.

You should have received a copy of the GNU General Public License
along with this program. If not, see <http://www.gnu.org/licenses/>.
'''

import importlib
import inspect
import os

from sipy_plugins.base_plugin import BasePlugin

class PluginManager:
    def __init__(self, environment):
        self.plugins = {}
        self.suppress = environment["plugin_suppress"]
        self.sipy_directory = environment["sipy_directory"]
        self.rscript_exe = environment["rscript_exe"]

    def load_plugin(self, plugin_dir, plugin_name):
        if plugin_name in self.plugins:
            if not self.suppress: print(f"Plugin '{plugin_name}' is already loaded.")
            return
        try:
            plugin_module = importlib.import_module(f'{plugin_dir}.{plugin_name}')
            plugin_class = self.find_plugin_class(plugin_module)
            if plugin_class:
                self.plugins[plugin_name] = plugin_class()
                if not self.suppress: print(f"Plugin '{plugin_name}' loaded.")
            else:
                print(f"No valid plugin class found in '{plugin_name}'.")
        except (ImportError, Exception) as e:
            print(f"Error loading plugin '{plugin_name}': {e}")

    def find_plugin_class(self, module):
        for name, obj in inspect.getmembers(module):
            if inspect.isclass(obj) and issubclass(obj, BasePlugin) and obj != BasePlugin:
                return obj
        return None

    def unload_plugin(self, plugin_name):
        if plugin_name in self.plugins:
            del self.plugins[plugin_name]
            if not self.suppress: print(f"Plugin '{plugin_name}' unloaded.")
        else:
            print(f"Plugin '{plugin_name}' not found.")

    def execute_plugin(self, plugin_name, kwargs):
        """Execute a loaded plugin through its lifecycle.

        A missing plugin raises ``KeyError``.  Lifecycle and execution
        failures propagate as their original exceptions, so a successful
        execution returning ``None`` remains distinguishable from failure.
        After successful initialization, finalization is attempted even if
        pre-execution, execution, or post-execution fails.  A finalization
        failure does not mask an earlier failure.
        """
        plugin = self.plugins.get(plugin_name)
        if plugin is None:
            message = f"Plugin '{plugin_name}' failed to load or does not exist."
            print(message)
            raise KeyError(message)

        try:
            plugin.initialize()
        except BaseException:
            # Clean up any partially initialized state without replacing
            # the initialization failure with a cleanup failure.
            try:
                plugin.finalize()
            except BaseException as cleanup_error:
                print(
                    f"Error finalizing plugin '{plugin_name}' after "
                    f"initialization failure: {cleanup_error}"
                )
            raise

        result = None
        primary_error = None
        try:
            plugin.pre_execute()
            kwargs["sipy_directory"] = self.sipy_directory
            kwargs["rscript_exe"] = self.rscript_exe
            try:
                result = self.execute_safely(plugin_name, plugin, kwargs)
            except BaseException as execution_error:
                primary_error = execution_error
            # Preserve the established lifecycle order: post-execution is
            # attempted after execution, including after execution failure.
            try:
                plugin.post_execute()
            except BaseException as post_error:
                if primary_error is None:
                    primary_error = post_error
                else:
                    print(
                        f"Error in post-execution for plugin "
                        f"'{plugin_name}': {post_error}"
                    )
        except BaseException as lifecycle_error:
            if primary_error is None:
                primary_error = lifecycle_error

        try:
            plugin.finalize()
        except BaseException as finalize_error:
            if primary_error is None:
                primary_error = finalize_error
            else:
                print(
                    f"Error finalizing plugin '{plugin_name}': "
                    f"{finalize_error}"
                )

        if primary_error is not None:
            raise primary_error
        return result

    def execute_safely(self, plugin_name, plugin, kwargs):
        """Execute ``plugin`` and propagate failures after reporting them.

        The historical name and signature are retained, but failures are
        no longer converted to ``None`` because ``None`` is a legitimate
        successful plugin result.
        """
        try:
            return plugin.execute(kwargs)
        except BaseException as e:
            print(f"Error executing plugin '{plugin_name}': {e}")
            raise

    def load_plugins_from_directory(self, plugin_dir):
        if not os.path.isdir(plugin_dir):
            print(f"Error: '{plugin_dir}' is not a valid directory.")
            return
        plugin_files = [file[:-3] for file in os.listdir(plugin_dir) if file.endswith('.py') and file != '__init__.py']
        for plugin_name in plugin_files:
            self.load_plugin(plugin_dir, plugin_name)

    def _get_loaded_plugin(self, plugin_name):
        plugin = self.plugins.get(plugin_name)
        if plugin is None:
            message = f"Plugin '{plugin_name}' failed to load or does not exist."
            print(message)
            raise KeyError(message)
        return plugin

    def get_purpose(self, plugin_name):
        """Return a loaded plugin's purpose; missing plugins raise KeyError."""
        return self._get_loaded_plugin(plugin_name).purpose()

    def get_usage(self, plugin_name):
        """Return a loaded plugin's usage; missing plugins raise KeyError."""
        return self._get_loaded_plugin(plugin_name).usage()
