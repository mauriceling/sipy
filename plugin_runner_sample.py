import os

from sipy_pm import PluginManager


def main():
    environment = {
        "plugin_suppress": False,
        "sipy_directory": os.getcwd(),
        "rscript_exe": "",
    }
    manager = PluginManager(environment)
    plugin_directory = "sipy_plugins"  # Directory where plugins are stored

    manager.load_plugin(plugin_directory, "sample_plugin")
    try:
        result = manager.execute_plugin(
            "sample_plugin",
            {"operation": "print", "name": "Alice", "age": 30},
        )
        print(result)
    finally:
        manager.unload_plugin("sample_plugin")


if __name__ == "__main__":
    main()
