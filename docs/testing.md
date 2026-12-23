# SiPy Testing

## Purpose

The pytest suite provides deterministic, automated tests for SiPy Python code. It complements the existing `.sipy` functional scripts without replacing them.

pytest is a development and testing dependency. It is not required to run SiPy as a desktop application and is not part of `pip_sipy_environment.txt` or `conda_sipy_environment.txt`.

## Development Python

Use Python 3.13 or a compatible development environment for test work. The bundled portable runtime is CPython 3.13.13.

## Development dependencies

Create a separate development environment. Do not install pytest into the bundled portable Python distribution.

For example, in an activated virtual or Conda environment:

```powershell
python -m pip install -r requirements-dev.txt
```

The development environment must also contain SiPy's existing runtime dependencies.

## Test profiles

`pytest.ini` sets `testpaths = tests`, so a bare `python -m pytest`
collects unit, integration, and optional tests together. The profiles
below are selected by path; no markers or extra framework are needed.

**Core tests** — no R, Julia, Jupyter server, GUI, or network required.
Mocked R/Julia/Jupyter integration unit tests live here and run without
those runtimes; Jupyter kernel unit tests skip clearly if
`ipykernel`/`jupyter_client` are not installed:

```powershell
python -m pytest tests/unit tests/integration
```

**Optional real-runtime tests** — execute only when the corresponding
runtime is available, otherwise skip with an informative reason
(`-rs` shows the reasons). They never launch a substitute interpreter
and never modify installed Jupyter kernelspecs:

```powershell
python -m pytest tests/optional -rs
```

**Full regression** — core plus optional; optional tests run when their
runtimes are installed and skip clearly when they are not:

```powershell
python -m pytest
```

Run one test file:

```powershell
python -m pytest tests/unit/test_descriptive_statistics.py
```

Core tests still require SiPy's Python runtime dependencies
(`requirements-runtime.txt`, including Matplotlib/Seaborn for plotting
tests) and pytest (`requirements-dev.txt`). R, Julia, and Jupyter are
not core requirements.

## Interpreting results

- A green summary indicates that collected tests passed.
- `FAILED` entries include the test name and assertion details.
- `ERROR` entries indicate collection, fixture or import failures.
- `SKIPPED` entries indicate tests omitted because an optional runtime or dependency is unavailable; run with `-rs` to see the reasons.
- A warning summary does not represent a test failure by itself, unless a test or CI policy elevates warnings later.

## Optional integrations

R, Julia and Jupyter tests must not be required for core Python unit-test execution. Optional profiles should skip clearly when an integration runtime or network resource is unavailable rather than treating absence as a core test failure.

Mocked R integration tests run with the core unit suite:

```powershell
python -m pytest tests/unit/test_r_integration.py
```

The real-R profile is separate and skips when Rscript is unavailable:

```powershell
python -m pytest tests/optional/test_r_integration_optional.py -rs
```

Mocked Julia integration tests also run with the core unit suite and do not require Julia:

```powershell
python -m pytest tests/unit/test_julia_integration.py
```

The real-Julia profile is separate and skips when Julia is unavailable:

```powershell
python -m pytest tests/optional/test_julia_integration_optional.py -rs
```

Jupyter kernel unit tests use mocks and fake shells; they do not require a live Jupyter server, GUI, or network, and skip clearly when `ipykernel`/`jupyter_client` are unavailable:

```powershell
python -m pytest tests/unit/test_jupyter_kernel.py tests/unit/test_jupyter_kernel_termination.py -q
```

The optional real-kernel profile launches an actual SiPy kernel process through `jupyter_client` with a temporary kernelspec, without modifying any installed kernelspec or requiring JupyterLab. It skips clearly when the Jupyter dependencies or `sipy.py` are unavailable:

```powershell
python -m pytest tests/optional/test_jupyter_kernel_optional.py -rs
```

Core Python testing does not require a live Jupyter process.

Plotting tests use Matplotlib's non-interactive Agg backend and mocked display calls, so they require no GUI:

```powershell
python -m pytest tests/unit/test_plotting.py -q
```

They cover the five `libsipy.plot` functions (figure lifecycle, CLI show versus Jupyter capture, failure cleanup) and the `SiPy_Shell.do_plot()` command paths. The SiPy kernel selects Agg before importing pyplot, so notebook plotting never opens a GUI window; figures are transmitted as notebook images and closed by the kernel.

The kernel enforces a single-execution policy: at most one SiPy worker executes at a time, a cell submitted while a previous (for example timed-out) worker remains alive is rejected with `SiPyExecutionBusy`, and execution resumes once that worker finishes. `SIPY_MAX_THREADS` is accepted for compatibility only and does not enable concurrent SiPy execution; the kernel unit tests cover this policy.

## Test isolation

Initial tests use deterministic in-memory inputs and do not access files, external runtimes or network resources. Future tests should use temporary directories for file operations and must not overwrite repository data or execution logs.
