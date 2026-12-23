# SiPy Repository File Guide

This guide points to maintained files and directories that define SiPy's
application, development workflow, tests, and project resources. It is a
navigational guide, not a complete filesystem inventory.

## Application entry points and utilities

- `sipy.py` is the main application entry point. `SiPy_Shell` coordinates the
  command interface, command dispatch, workspace state, CLI, GUI, and launch of
  JupyterLab.
- `sipy_info.py` holds release metadata and the application banner, copyright,
  credits, and citation text used by the shell.
- `sipy_pm.py` implements dynamic discovery, loading, execution, and unloading
  of trusted local plugins that follow the plugin base class.
- `installation.py` provides legacy Conda and pip environment creation,
  snapshot, and update commands; it has not yet been redesigned around the
  authoritative requirements declarations.
- `get-pip.py` is a vendored upstream bootstrap script that can install pip in
  an environment where it is missing; SiPy does not invoke it during normal
  application startup.
- `plugin_runner_sample.py` is a standalone example of the current
  environment-based `PluginManager` construction, dictionary-based plugin
  execution, and reliable unloading lifecycle.
- `sipy_CLI.bat` starts the application with the bundled Python runtime.
- `sipy_jupyter.bat` launches SiPy's JupyterLab mode with the bundled Python
  runtime.

## Core library

- `libsipy/__init__.py` imports the library modules and exposes them through the
  `libsipy` package.
- `libsipy/base.py` contains core descriptive and inferential statistical
  functions, including tests, correlations, effect sizes, and distribution
  fitting.
- `libsipy/data_io.py` provides validated CSV/TSV, JSON and XLSX
  import/export with per-format option allow-lists and overwrite
  protection.
- `libsipy/data_profile.py` provides schema inspection, missingness,
  uniqueness, duplicate and descriptive profiling with structured
  results and plain-text rendering.
- `libsipy/results.py` defines the schema-1.0 structured result
  envelope, validation, DataFrame table conversion, rendering and
  JSON serialisation for cross-language results.
- `libsipy/data_wrangler.py` implements table and sequence operations such as
  column extraction, reshape, and merge.
- `libsipy/execution_log.py` saves and reads execution logs and compares logged
  system and package information.
- `libsipy/interpreter.py` tokenizes command text, parses positional and
  keyword arguments, and defines typed interpreter errors. `sipy.py` uses it
  to prepare commands for dispatch.
- `libsipy/julia_wrap.py` runs Julia analysis through an external Julia
  process and converts results for SiPy.
- `libsipy/python_adapters.py` provides additive structured-result
  adapters for Python descriptive, normality, correlation and t-test
  functions, converting actual legacy returns into result envelopes.
- `libsipy/plot.py` provides the Matplotlib and Seaborn plotting functions used
  by SiPy commands.
- `libsipy/r_wrap.py` runs statistical procedures through an external R
  process and converts data between SiPy and R.
- `libsipy/utils.py` locates external executables and provides Python and shell
  process helpers.
- `libsipy/workspace.py` saves and loads typed workspace data in JSON and INI
  formats, including supported legacy formats.

## Plugins

- `sipy_plugins/base_plugin.py` defines the lifecycle and interface for
  built-in and user-created plugins.
- `sipy_plugins/__init__.py` marks the built-in plugin package.
- `sipy_plugins/joke.py` provides a network-backed plugin for retrieving a
  random joke.
- `sipy_plugins/pingouin.py` exposes selected Pingouin statistical functions
  through the plugin interface.
- `sipy_plugins/quote.py` provides a network-backed plugin for retrieving an
  inspirational quote.
- `sipy_plugins/sample_plugin.py` is a minimal example plugin for exercising
  the plugin framework.

## Jupyter integration

- `sipy_kernel/pyproject.toml` declares the independently installable kernel
  package, its `ipykernel` and `jupyter_client` dependencies, and its install
  entry point.
- `sipy_kernel/kernel/__main__.py` starts the kernel through
  `IPKernelApp` using SiPy's kernel class.
- `sipy_kernel/kernel/kernel.py` implements the Jupyter kernel, connects cell
  execution to a SiPy shell, and handles kernel-side execution and display
  behavior.

## Tests

### Unit tests

- `tests/unit/test_data_io.py` covers validated import/export options,
  round trips, overwrite/atomicity and read/write command integration.
- `tests/unit/test_data_profile.py` covers schema, missingness,
  uniqueness, duplicates, descriptive profiling and profile commands.
- `tests/unit/test_python_adapters.py` covers structured Python
  descriptive, normality, correlation and t-test adapters.
- `tests/unit/test_results.py` covers the structured result
  envelope contract, validation and conversion rules.
- `tests/unit/test_data_wrangler.py` checks the table and sequence operations
  in the data wrangler.
- `tests/unit/test_descriptive_statistics.py` checks statistical functions
  against known values and reference cases.
- `tests/unit/test_execution_log.py` covers execution-log serialization,
  history extraction, and system comparison.
- `tests/unit/test_interpreter.py` covers shell dispatch, errors, command
  bookkeeping, and interactive error handling.
- `tests/unit/test_interpreter_parser.py` checks command tokenization and
  parsing, including quoted and keyword arguments.
- `tests/unit/test_jupyter_kernel.py` covers Jupyter kernel initialization,
  cell execution, thread-timeout policy, figures, completion, metadata,
  and the keyword-filter limitation without a live Jupyter server.
- `tests/unit/test_jupyter_kernel_termination.py` covers termination
  commands requesting kernel shutdown without stopping the notebook server.
- `tests/unit/test_julia_integration.py` covers mocked Julia discovery,
  subprocess execution, temporary-file cleanup, data transfer, model
  aliases, and validation without requiring an installed Julia runtime.
- `tests/unit/test_optional_runtime_startup.py` covers shell startup when
  optional Julia/R runtimes are unavailable, embedded, or external.
- `tests/unit/test_plotting.py` covers the Seaborn plotting functions,
  figure lifecycle, CLI/Jupyter display behaviour, and `do_plot` command
  integration using the Agg backend and mocked display.
- `tests/unit/test_plugin_manager.py` covers plugin discovery, loading,
  lifecycle ordering, failure cleanup, missing-plugin behaviour, and
  command-path unloading.
- `tests/unit/test_r_integration.py` covers mocked R discovery, subprocess
  execution, temporary-file cleanup, data transfer, and validation without
  requiring an installed R runtime.
- `tests/unit/test_workspace.py` covers JSON and INI workspace serialization,
  supported typed values, legacy loading, and failure handling.

### Integration tests

- `tests/integration/test_script_execution.py` exercises script operations,
  includes, ordering, and execution through the shell.
- `tests/integration/test_workspace_commands.py` exercises workspace save and
  load through the actual interpreter command interface.

### Optional tests

- `tests/optional/test_r_integration_optional.py` executes a minimal real
  R script when Rscript is discoverable and skips clearly otherwise.
- `tests/optional/test_jupyter_kernel_optional.py` launches a real SiPy
  kernel through `jupyter_client` when Jupyter dependencies are available
  and skips clearly otherwise.
- `tests/optional/test_julia_integration_optional.py` executes a minimal
  real Julia script when Julia is discoverable and skips clearly otherwise.

## SiPy scripts and examples

- `test_scripts/` contains maintained `.sipy` command scripts for exercising
  SiPy features. `test_scripts/all-test.sipy` includes the feature scripts to
  run the combined functional suite.
- `example_scripts/` contains representative SiPy, Python, R, and Julia usage
  examples and supporting example data. `example_scripts/merged_script.sipy`
  demonstrates script composition, while `example_scripts/python_lm.py`,
  `example_scripts/r_lm.R`, and `example_scripts/julia_lm.jl` show
  language-specific regression examples.

## Configuration and dependency management

- `AGENTS.md` contains standing development, testing, governance, and project
  status instructions for coding agents and technical architects.
- `.github/copilot-instructions.md` provides repository guidance for GitHub
  Copilot, including architecture, conventions, and workflow notes.
- `.gitignore` excludes generated files, caches, local environment artifacts,
  and other paths that should not be tracked.
- `pytest.ini` configures test discovery and warning behavior for pytest.
- `conda_sipy_environment.txt` and `pip_sipy_environment.txt` are historical
  environment snapshots; they are not the authoritative direct dependency
  declarations.
- `requirements-runtime.txt` declares SiPy's direct core runtime dependencies.
- `requirements-dev.txt` includes the core runtime requirements and pytest for
  development and testing.
- `requirements-gui.txt` includes the core runtime requirements and
  FreeSimpleGUI for GUI support.
- `requirements-jupyter.txt` includes the core runtime requirements and the
  complete Jupyter integration dependencies.
- `requirements-optional.txt` includes the core runtime requirements and
  dependencies for spreadsheet I/O, distribution fitting, selected plugins,
  and legacy timezone compatibility.
- `requirements-dev.lock` pins and hashes the complete development/test
  dependency graph for Windows x86-64 CPython 3.13.13.
- `requirements-portable.in` combines the GUI, Jupyter, and optional feature
  declarations for the portable deployment target.
- `requirements-portable.lock` pins and hashes the complete portable feature
  dependency graph for Windows x86-64 CPython 3.13.13.

See `docs/dependency-management.md` for the dependency declarations, runtime
roles, generated locks, and the distinction between declarations and
environment snapshots.

## Documentation and project resources

- `README.md` introduces SiPy and documents user-facing script and workspace
  behavior.
- `docs/testing.md` describes the pytest workflow and test organization.
- `docs/dependency-management.md` explains dependency declarations and the
  current development and deployment interpreter policy.
- `docs/ideas.md` is the exploratory register for unapproved project ideas
  and possibilities; entries are not approved features or roadmap
  commitments.
- `CITATION.cff` provides software citation metadata and preferred
  publications.
- `LICENSE` contains the project's GNU General Public License terms.
- `data/` holds example and test datasets, dataset provenance notes, and a
  dataset-generation utility.
- `manuscript/` contains SiPy publications, research figures, and presentation
  materials.
- `notebooks/` contains example and exploratory Jupyter notebooks.
- `prototyping_station/` contains experimental Python, R, and Julia prototypes
  that are separate from the maintained application modules.
- `test_reports/` stores reports produced by the `.sipy` functional scripts.
- `portable_python/` is the bundled Python runtime used as SiPy's deployment
  reference.
- `portable_R/` is the bundled R runtime used by the optional R integration.
- `portable_julia/` is the bundled Julia runtime used by the optional Julia
  integration.
