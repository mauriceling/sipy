# SiPy Development Instructions

## Project Role

You are the implementation and software engineering agent for SiPy.

The project owner retains final authority over architecture, requirements and implementation decisions.

Your responsibilities include source inspection, implementation, debugging, testing and technical documentation.

## Project Architecture

SiPy is a modular monolithic statistical computing environment.

Its intended deployment is a trusted, single-user Windows desktop environment.

Architectural constraints:

1. Python is mandatory.
2. R and Julia are optional integrations.
3. Preserve existing `.sipy` script compatibility.
4. JSON and INI workspace formats must remain functionally equivalent.
5. Plugins are trusted local Python extensions.
6. Jupyter supports trusted local execution.
7. No multi-user server or distributed architecture.
8. Avoid unnecessary dependencies.
9. Prefer incremental improvements over wholesale rewrites.

Current architecture decisions:

- Keep the application as a modular monolith for a trusted, single-user desktop.
- Use Python as the required implementation language; R and Julia remain optional integrations.
- Preserve `.sipy` script compatibility and equivalent JSON and INI workspace behaviour.
- Keep plugins as trusted local Python extensions and Jupyter execution as trusted local execution.
- Do not introduce a multi-user server or distributed architecture.

## Development Rules

1. Inspect existing implementation before modifying code.
2. Never assume an API or function's behaviour.
3. Preserve existing functionality unless explicitly authorised otherwise.
4. Keep modifications minimal and focused.
5. Avoid unrelated refactoring.
6. Add regression tests for corrections.
7. Do not use pickle for workspace serialization.
8. Do not modify public APIs without approval.
9. Never commit, push, merge or rebase without explicit permission.
10. Do not begin a later phase or separate work package unless the project owner assigns it.

## Governance Documentation

Every coding agent and technical architect, including Colin, must update `AGENTS.md` whenever an approved change materially affects project architecture, development workflow, repository conventions, testing requirements, project status, or other standing development instructions.

Whenever an approved change creates, removes, or materially changes the responsibility of a maintained file or directory covered by `file_listing.md`, the responsible agent must update `file_listing.md` in the same change.

Keep task-specific instructions out of this project-wide document unless they establish a standing rule.

## Development Workflow

For substantial tasks:

1. Inspect relevant source files and tests.
2. Analyse requirements.
3. Present the implementation plan.
4. Identify affected files and potential risks.
5. Wait for the project owner's approval before implementation.
6. Implement approved changes.
7. Run focused tests.
8. Run the complete pytest suite.
9. Inspect the Git diff.
10. Report actual results and limitations.

For small, explicitly authorised fixes, proceed after inspection.

Do not request approval again for work already authorised in the current assignment.

## Testing

The full regression command is:

```powershell
python -m pytest --disable-warnings --basetemp .pytest-temp
```

Supported interpreter for the current development cycle: Python 3.13.13.

- Conda `sipy` is the current development environment.
- Bundled `portable_python` is the deployment reference.
- Python 3.14 is not a supported development target for this cycle.
- Evaluate future Python versions during future release preparation.

Authoritative direct dependency declarations are `requirements-runtime.txt`, `requirements-dev.txt`, `requirements-gui.txt`, `requirements-jupyter.txt`, and `requirements-optional.txt`.

Generated exact-version locks are maintained in `requirements-dev.lock` and `requirements-portable.lock`; the portable feature input is `requirements-portable.in`.

See `docs/dependency-management.md` for lock generation and validation details.

Always report actual test results. Never claim tests passed unless they were executed.

### Latest Development Regression

Environment: Conda `sipy`, Python 3.13.13.

Latest authoritative full-suite result:

- Tests collected: 497
- Passed: 497
- Failed: 0
- Warnings: 8
- Execution time: 7.28 seconds

The project owner executed `python -m pytest` and confirmed the result. `git diff --check` returned clean, and `git status --short` returned no changes.

Warning classification:

1. One Shapiro-Wilk warning is expected. The corresponding test verifies that a sample shorter than the minimum supported size raises the expected SciPy validation warning.
2. Two Pandas4 deprecation warnings originate inside Pingouin's repeated-measures ANOVA implementation. They concern its use of the deprecated `inplace` argument in `DataFrame.dropna()`.
3. Four numerical divide-by-zero warnings originate inside Pingouin's linear regression implementation during regression tests. They are non-blocking, but should remain visible in test reports.
4. One skipped-correlation warning originates inside Pingouin. It documents the known difference between its Python Minimum Covariance Determinant implementation and the original Matlab implementation.

These warnings are documented as non-blocking observations. They are not test failures and do not currently prevent phase closure. Do not suppress or misattribute third-party warnings.

### Portable Runtime

Reproducible Windows x86-64 CPython 3.13.13 dependency locks are maintained in `requirements-dev.lock` and `requirements-portable.lock`. They are generated with pip-tools 7.7.0; keep pip-tools in a separate tooling environment.

The bundled `portable_python` does not include pytest. Do not add development test tooling to it as part of runtime alignment.

The portable runtime has previously passed the `compute_effsize.sipy` and `correlate.sipy` compatibility checks. Complete functional script-suite validation remains a separate deployment verification concern. Do not claim complete portable functional validation without a corresponding test result.

See `docs/dependency-management.md` for dependency and validation details.

## Current Project Status

Phase 0: Pytest foundation. COMPLETE.

Phase 1.1: Workspace persistence. COMPLETE.

Phase 1.2: Interpreter reliability. COMPLETE.

Phase 1.3: Script execution reliability. COMPLETE.

MUSE-04: Nested execution history and command ID allocation. COMPLETE.

MUSE-05: Script error propagation and recovery. COMPLETE.

MUSE-06: Script return-value semantics. COMPLETE.

MUSE-07: File encoding and argument validation. COMPLETE.

### Phase 1.3 Verification

- Python 3.13.13 development environment.
- Script integration tests: 70 passed.
- Full regression suite at phase closure: 435 passed, 10 warnings.
- Phase 1.3 completion assessment: ACCEPTED.

Phase 1.4: Data Wrangler correctness and API consistency. COMPLETE.

Assignment 1.4.1: Data Wrangler correctness and API consistency. COMPLETE.

Changes include:

- `df_extract()` supports list and DataFrame return modes with explicit argument validation.
- `df_pivot()` supports multiple pivot and value columns while preserving sequential occurrence behaviour and the existing single-column output structure.
- Cross joins use Pandas native cross-join support, preserving existing `_cross_key` columns.
- Data Wrangler mutation and copying contracts are documented and regression-tested.
- Merge specifications accept pipe-delimited strings and list/tuple inputs.
- Relevant API documentation and regression tests have been updated.
- Phase 1.4 closure cleanup removes the deprecated `inplace=False` argument from `df_remove()` and documents comma-separated multi-column merge and pivot arguments in `sipy.py`.

Files changed:

- `libsipy/data_wrangler.py`
- `tests/unit/test_data_wrangler.py`
- `AGENTS.md`
- `sipy.py` (Phase 1.4 closure documentation cleanup only)

### Assignment 1.4.1 Verification

Environment: Conda `sipy`, Python 3.13.13.

- Full regression suite: 477 passed.
- Failures: 0.
- Warnings: 12.
- Execution time: 6.76 seconds.

Assignment 1.4.1 has been committed and pushed.

Implementation commit:

`a8a6ddbb16f9bbe36f86209e44b694e5a61d6307`

Phase 1.4 completion assessment: ACCEPTED.

Phase 1.4 disposition: COMPLETE WITH NON-BLOCKING NOTES.

The two additional warnings relative to the 435-test baseline were attributed to additional test occurrences of the pre-existing Pandas deprecation for `DataFrame.drop(..., inplace=False)` in `df_remove()`. The deprecated argument was removed in the Phase 1.4 closure cleanup, and `sipy.py` now documents comma-separated multi-column merge and pivot arguments. The project owner subsequently reported Phase 1.4 complete with a 477 passed, 9 warnings baseline.

Phase 1.5: Statistical Function Validation. COMPLETE.

Assignment 1.5.0: Statistical Function Validation Assessment. COMPLETE.

Assignment 1.5.0 assessed the statistical functions in `libsipy/base.py` and reported READY FOR IMPLEMENTATION. The project owner authorised implementation on 2026-12-23.

Phase 1.5 changes include:

- `correlateDistance()` now calculates distance correlation, returns a one-row DataFrame indexed `distance`, and uses reproducible bootstrap seed 42 by default.
- Student and Welch independent-samples t-tests now always implement their named variance assumptions.
- Paired tests reject unequal sample lengths instead of silently becoming independent-samples tests.
- Kruskal-Wallis uses the supplied groups and is exposed as `anova kruskal`.
- Logistic regression uses statsmodels, now declared in `requirements-runtime.txt`; binary outcome, rank, constant-predictor, and separation checks are explicit.
- Effect-size `none` returns `None`; `r` is the independent-groups correlation effect size; point-biserial r and eta-square are direct; AUC/CLES are empirical pairwise probabilities; odds ratio requires binary 0/1 samples.
- TOST accepts an explicit equivalence `bound`, paired design, and Welch correction. Omitting `bound` retains the compatibility default of 1 raw unit with a warning.
- Bartlett accepts integer groups; Levene centre is selectable; repeated-measures ANOVA can exclude a subject-ID column.
- Descriptive skewness/kurtosis retain biased population-moment definitions and now document them; sample variance, SD, and SE remain sample statistics.
- Normality, robust-correlation, circular-correlation, regression, group-test, missing-value, dimensionality, and degenerate-input contracts are validated and documented.
- `DistributionFit()` no longer requires undeclared `fitter`; it fits a supported SciPy candidate set and returns an AIC-ranked DataFrame.
- Regression tests cover discriminating Student/Welch cases, distance correlation, effect-size estimands, TOST, Kruskal-Wallis, variance tests, repeated-measures subject exclusion, regression, circular correlations, distribution fitting, and command-label mapping.

Files changed during Phase 1.5 implementation:

- `libsipy/base.py`
- `sipy.py`
- `tests/unit/test_descriptive_statistics.py`
- `requirements-runtime.txt`
- `AGENTS.md`

### Phase 1.5 Review Corrections

Two targeted review findings were addressed and accepted.

**P15-R01: DistributionFit AIC/BIC parameter counting**

SciPy distribution fitting returns fixed parameters in the returned parameter tuple. These parameters must not be counted as freely estimated parameters when calculating AIC and BIC.

The correction calculates the free parameter count by subtracting the number of fixed fitting arguments from the returned parameter count:

```python
parameter_count = len(parameters) - len(fit_kwargs)
```

This is correct for the current candidate definitions, where `fit_kwargs` contains only fixed parameter arguments such as `floc` and `fscale`.

Regression coverage independently calculates expected AIC and BIC values for representative unconstrained and constrained distributions.

P15-R01 review status: ACCEPTED.

Commit:

`55f75efd456784d2af97e6eb470439776e40912d`

**P15-R02: Linear regression intercept default consistency**

The positional and keyword forms of the linear regression command previously had inconsistent defaults.

The keyword form now defaults to including an intercept, matching the positional form and the underlying `regressionLinear()` API. Explicit `intercept=true` and `intercept=false` remain supported.

Users who require a regression without an intercept must explicitly specify `intercept=false`.

Regression coverage verifies both command forms, their defaults, explicit options, and equivalent coefficients.

P15-R02 review status: ACCEPTED.

Commit:

`4353b5082ea1dae803584b49cb609282d93e02fd`

### Phase 1.5 Verification

Environment: Conda `sipy`, Python 3.13.13.

Final authoritative full regression suite:

- Tests collected: 497.
- Passed: 497.
- Failed: 0.
- Warnings: 8.
- Execution time: 7.28 seconds.

The project owner executed the unfiltered `python -m pytest` command. All tests passed.

`git diff --check` returned clean.

`git status --short` returned no changes.

Warning sources and their classification are documented under Latest Development Regression.

### Phase 1.5 Completion Assessment

Phase 1.5 completion assessment: ACCEPTED.

Phase 1.5 disposition: COMPLETE WITH NON-BLOCKING NOTES.

The implementation and two targeted review corrections have been accepted. The authoritative Python 3.13.13 regression suite passes in full.

The review identified and corrected the AIC/BIC free-parameter counting defect and the inconsistent linear regression intercept default.

The review was targeted and risk-based. It does not constitute exhaustive mathematical certification of every statistical method or every possible input combination. The regression suite provides evidence of correctness for the tested contracts and cases, not a guarantee of universal statistical correctness.

The eight warnings are classified as expected test behaviour or non-blocking third-party library behaviour. No outstanding blocking findings remain from the Phase 1.5 review.

Do not infer authorization for unfinished phases from this status. Wait for the project owner to provide the relevant assignment.

### Phase 1.6: Optional Integration Reliability and Test Coverage. COMPLETE and formally closed.

**Objective**

Establish reliable, documented and regression-tested behaviour across SiPy's optional integrations without making external runtimes mandatory for core Python operation.

**Approved scope and assignment sequence**

1. **P16-01: Plugin lifecycle correctness and testing.**
   - Validate plugin discovery, loading, duplicate loading, unloading and missing-plugin behaviour.
   - Validate execution lifecycle ordering and exception handling.
   - Correct confirmed defects and add focused regression tests.

2. **P16-02: R integration reliability and testing.**
   - Validate executable discovery, subprocess execution, argument and data transfer, encoding, error reporting and cleanup.
   - Add tests that do not require a live R installation, supplemented by optional integration tests.

3. **P16-03: Julia integration reliability and testing.**
   - Validate executable discovery, subprocess execution, argument and data transfer, encoding, error reporting and cleanup.
   - Add tests that do not require a live Julia installation, supplemented by optional integration tests.

4. **P16-04: Jupyter kernel reliability and testing.**
   - Validate cell execution, output and error handling, timeouts, termination, session configuration and kernel lifecycle.
   - Review the command-filtering mechanism and document its limitations. Do not represent it as a security sandbox.
   - Add mocked tests and optional real-kernel integration tests.

5. **P16-05: Plotting and display integration.**
   - Validate plotting inputs, figure lifecycle, backend behaviour, non-interactive rendering and Jupyter figure transmission.
   - Preserve existing plotting command behaviour.

6. **P16-06: Optional integration test profiles and final assessment.**
   - Establish clearly separated optional integration test profiles.
   - Ensure core pytest remains independent of optional external runtimes.
   - Verify optional tests skip clearly when required external runtimes are unavailable.
   - Conduct a final phase assessment and document outstanding non-blocking limitations.

**Completion criteria**

- Critical integration contracts are documented.
- Confirmed defects are corrected with regression coverage.
- Optional integrations have appropriate automated test coverage.
- Core Python tests remain independent of external runtimes.
- Existing `.sipy` script compatibility is preserved.
- Test results, warnings and limitations are accurately documented.
- The final Phase 1.6 completion assessment is accepted by the project owner.

**Architectural boundaries**

- Python remains mandatory; R and Julia remain optional.
- Plugins remain trusted local Python extensions.
- Jupyter remains trusted local execution.
- SiPy remains a modular monolithic, single-user desktop application.
- No multi-user server, distributed architecture, general-purpose execution sandbox, wholesale rewrite or unrelated GUI redesign is authorised by this phase.

Phase 1.6 status: COMPLETE and formally closed by the project owner.

No implementation assignment is authorised merely by establishing this phase. Each assignment requires its own scoped implementation instruction from the project owner.

#### P16-01: Plugin lifecycle correctness and testing

Status: COMPLETE and accepted by the project owner.

Lifecycle and error-handling contract:

- Existing `PluginManager` signatures, plugin architecture, synchronous execution model, and `.sipy` plugin command syntax are preserved.
- Executing a missing plugin, or requesting its purpose or usage, raises `KeyError` after reporting that it failed to load or does not exist.
- Lifecycle and execution failures propagate as their original exceptions. Successful execution returning `None` therefore remains distinguishable from failure.
- After successful initialization, finalization is attempted when pre-execution, execution, or post-execution fails. Post-execution is attempted after execution failure, preserving the established lifecycle order.
- Finalization or post-execution cleanup failures are reported but do not mask an earlier failure. If no earlier failure occurred, the cleanup failure propagates.
- Partial initialization attempts cleanup and resets initialized state without masking the setup failure. Finalization resets initialized state even when cleanup raises.
- Plugin command dispatch and the plugin system test unload the plugin in a `finally` block after execution or information retrieval.
- `plugin_runner_sample.py` uses the current environment-based `PluginManager` constructor and dictionary-based execution interface.

Tests added:

- `tests/unit/test_plugin_manager.py` covers discovery/loading, duplicate loading, invalid modules, constructor failure, unloading, missing-plugin operations, normal and `None` results, failures at every lifecycle stage, cleanup-failure preservation, partial initialization, initialized-state reset, information methods, and reliable command-path unloading.

Supporting validation:

- Isolated Python 3.12.3 checks ran the 26 plugin-manager tests successfully, using minimal stubs only for unrelated `sipy.py` imports in the command-dispatch tests.
- The updated sample runner was executed successfully against the sample plugin in the isolated copy.
- Authoritative validation and independent review were completed and the project owner accepted P16-01 as complete (recorded in P16-06 housekeeping).

Known limitations:

- Plugins remain trusted local Python code; this work does not add sandboxing or isolation.
- Plugin loading still reports invalid modules and constructor failures by printing and leaving the plugin unloaded, preserving the existing loading contract.
- A plugin that overrides `initialize()` without using `BasePlugin` remains responsible for its own partial-initialization cleanup, although the manager attempts finalization after initialization failure.

#### P16-02: R integration reliability and testing

Status: COMPLETE and accepted by the project owner, including the P16-R01 review correction.

Subprocess and temporary-file contract:

- Existing public signatures, supported R method names, `.sipy` command syntax, list-of-output-lines results, and optional R status are preserved.
- R discovery preserves portable Windows R, PATH, R-derived, and conventional installation priority, while skipping missing, non-file, or inaccessible candidates and selecting the numerically latest conventional Windows R version.
- All R execution paths use an argument list with `shell=False`, preserve `--vanilla`, pass executable/script/keyword values as distinct arguments, decode output as UTF-8 with replacement for invalid bytes, and propagate launch failures and non-zero exits with stdout/stderr preserved.
- DataFrame CSV and generated R script files are created in a unique temporary directory, written as UTF-8, read by R with `fileEncoding="UTF-8"` and `check.names=FALSE`, and cleaned up best-effort after success or failure without masking the original failure.
- Generated R paths are quoted as string literals. Non-syntactic DataFrame column names are backtick-quoted in generated R code.
- Optional `covariates`, `plots`, `posthoc_tests`, and `predictors` arguments have explicit `None` handling. Invalid methods, empty DataFrames, duplicate columns, and missing required columns fail before subprocess execution.
- Diagnostic and survival PDF outputs remain in the current working directory as before; only temporary CSV/script files are removed.

Tests added:

- `tests/unit/test_r_integration.py` uses mocks and temporary executable fixtures; it does not require R. It covers discovery priority/fallback, missing/invalid candidates, spaces in paths, argument construction, `shell=False`, stdout/stderr/non-zero/launch failures, temporary-file cleanup, cleanup-failure preservation, Unicode CSV transfer, generated-script quoting, optional arguments, invalid methods/columns, and generic, regression, ANOVA, and survival paths.
- `tests/optional/test_r_integration_optional.py` executes a minimal real R script only when Rscript is discoverable and otherwise skips clearly.

Supporting validation:

- Isolated Python 3.12.3 checks passed 22 mocked R integration tests; the optional real-R test skipped because Rscript was unavailable in that environment.
- Authoritative validation and independent review were completed and the project owner accepted P16-02 (including P16-R01) as complete (recorded in P16-06 housekeeping).

Known limitations:

- R remains optional and trusted local code; generated R package installation behaviour in existing analysis templates was not redesigned.
- Statistical correctness of individual R methods was outside this assignment.
- Cleanup is best-effort: a temporary-directory removal failure is reported as a warning rather than masking the analysis result or original failure.

#### P16-03: Julia integration reliability and testing

Status: COMPLETE and accepted by the project owner.

Discovery, subprocess, and temporary-file contract:

- Existing public signatures, `.sipy` Julia command syntax, list-of-output-lines results, and optional Julia status are preserved.
- Julia discovery preserves portable Windows Julia, PATH, conventional Windows installation, Julia-derived, and conventional Unix/macOS priority, while skipping missing, non-file, or inaccessible candidates and selecting the numerically latest conventional Windows Julia version.
- `execute()` and `regression()` use an argument list with `shell=False`, preserve `--startup-file=no`, pass executable/script/keyword values as distinct arguments, decode output as UTF-8 with replacement for invalid bytes, and propagate launch failures and non-zero exits with stdout/stderr preserved.
- Regression CSV and generated Julia script files are created in a unique temporary directory, written as UTF-8, and cleaned up best-effort after success or failure without masking the original failure.
- Generated Julia string literals safely quote temporary paths, response names, and predictor names, including spaces, quotation marks, backslashes, dollar signs, and Unicode. CSV import explicitly uses `normalizenames=false` to preserve column names.
- Empty DataFrames, duplicate columns, missing response/predictor columns, and invalid predictor specifications fail before temporary-file creation or subprocess execution. `predictors=None` selects the remaining columns.
- Supported regression model names are `lm`, legacy alias `ols` (the default), and legacy `lasso`. The `lasso` calculation remains the existing OLS demonstration and is explicitly not genuine Lasso. `ridge` remains unsupported.
- Existing generated-code behaviour that attempts to install CSV/DataFrames when unavailable is preserved, with clearer package-availability errors. Julia package management was not redesigned.

Tests added:

- `tests/unit/test_julia_integration.py` uses mocks and temporary executable fixtures; it does not require Julia. It covers discovery priority/fallback/version ordering, invalid candidates, spaces in paths, argument construction, `shell=False`, stdout/stderr/non-zero/launch failures, temporary-file cleanup, cleanup-failure preservation, DataFrame validation, default predictors, Unicode/non-syntactic names, safe Julia string generation, model aliases, unsupported models, and generated regression source.
- `tests/optional/test_julia_integration_optional.py` executes a minimal real Julia script only when Julia is discoverable and otherwise skips clearly. It does not require network access or third-party Julia packages.

Supporting validation:

- Isolated Python 3.12.3 checks passed 20 mocked Julia integration tests; the optional real-Julia test skipped because Julia was unavailable in that environment.
- Authoritative validation and independent review were completed and the project owner accepted P16-03 as complete (recorded in P16-R04 housekeeping).

Known limitations:

- Julia remains optional trusted local code.
- The legacy `lasso` label does not implement genuine Lasso; it reports OLS coefficients as a demonstration for backward compatibility.
- Generated regression code may attempt Julia package installation for CSV/DataFrames, preserving existing behaviour; this can require network access and modify the user's Julia environment.
- Cleanup is best-effort: a temporary-directory removal failure is reported as a warning rather than masking the analysis result or original failure.

#### P16-R02: Optional runtime startup compatibility

Status: COMPLETE and accepted by the project owner. (Renamed from P16-R01 in P16-R04 housekeeping to resolve the duplicate identifier; the R integration review correction retains P16-R01.)

Startup contract:

- Missing optional Julia or R executables no longer abort `SiPy_Shell` initialization.
- When discovery returns `None`, the existing `julia_exe` or `rscript_exe` environment value remains `None` and the corresponding `julia_mode` or `rscript_mode` is `"unavailable"`.
- When an executable is available, existing `"embedded"` and `"external"` classifications are preserved.
- Julia/R discovery, subprocess execution, wrappers, statistical behaviour, environment keys, and downstream command syntax were not changed.

Tests added:

- `tests/unit/test_optional_runtime_startup.py` constructs `SiPy_Shell` with mocked discovery results covering Julia unavailable, R unavailable, both unavailable, both embedded, and both external, without requiring actual Julia/R installations.

Supporting validation and outstanding acceptance:

- Syntax compilation passed, and five stubbed-dependency `SiPy_Shell` initialization cases passed in the isolated supporting environment. The focused pytest file was not executed there because the full SiPy dependency environment was unavailable; no authoritative test pass is claimed.
- Authoritative validation and independent review were completed and the project owner accepted P16-R02 as complete (recorded in P16-R04 housekeeping).

#### P16-04: Jupyter kernel reliability and testing

Status: COMPLETE and accepted by the project owner.

Kernel contracts and corrections:

- Initialization records clear `sipy_shell = None` / `sipy_ready = False` state before any failure point. `SIPY_PY` must name a file; otherwise the existing cwd-ancestor and `~/.sipy` fallbacks are searched. Import failure, shell-construction failure, or a shell without callable `interpret()` leaves the kernel not ready with a useful error. Package version checks tolerate pre-release version strings.
- Malformed or non-positive `SIPY_MAX_OUTPUT_SIZE` and `SIPY_EXEC_TIMEOUT` values fall back to their defaults (1048576, 30) instead of aborting initialization. `session.set_timeout` likewise rejects non-positive or malformed values without changing the current timeout.
- Single-execution policy (clarified by P16-R03): at most one SiPy worker may execute at a time, because workers share one `SiPy_Shell` instance and `redirect_stdout`/`redirect_stderr` are process-wide. A cell submitted while a previous worker remains alive is rejected with `SiPyExecutionBusy`; once that worker finishes, another cell may execute. `SIPY_MAX_THREADS` is still accepted and validated for compatibility, but no value enables concurrent SiPy execution: values other than 1 are ignored with a startup warning, and there is no concurrency-limit setting. P16-R03 is COMPLETE and accepted by the project owner.
- Comment-only and empty cells execute successfully without invoking the shell. Multi-command cells skip blank/comment lines and stop at termination. Worker exceptions return Jupyter error replies including captured stdout/stderr; output truncation is reported in characters; silent cells send no output and close any figures instead of accumulating them. Figures are closed after sending, rendering failure, or send failure.
- Thread-timeout policy: Python worker threads cannot be safely forcibly terminated, so a timeout does not cancel execution. A timed-out worker remains in active-thread tracking (guarded by a lock, pruned when dead, removed by the worker itself on completion), the timeout reply states the command may still be running, and subsequent cells are rejected with `SiPyExecutionBusy` until it finishes, because workers share one SiPy shell and `redirect_stdout`/`redirect_stderr` are process-wide. Shutdown scheduling failures on one event loop do not prevent scheduling on the other or break the execute reply.
- The `_is_safe_command` substring blacklist is an optional keyword filter only: it has false positives, can be bypassed, is not a security sandbox, and does not prevent arbitrary code execution. SiPy remains a trusted, single-user desktop environment. Existing enable/disable configuration and blocking behaviour are preserved; messages now state the limitation.
- `language_info` and `do_kernel_info()` are consistent (`sipy`, `text/x-sipy`, `.sipy`); completion covers SiPy commands, workspace variables, and session commands with deduplicated sorted matches.

Tests added:

- `tests/unit/test_jupyter_kernel.py` covers initialization success/failure and configuration validation, empty/comment-only/multi-command cells, output/error capture, silent execution, truncation, HTML cells, keyword-filter false positives and disable behaviour, session configuration, timeout/busy thread policy, Matplotlib transmission and cleanup, completion, kernel metadata, and shutdown scheduling. It requires no live Jupyter server, GUI, or network.
- `tests/unit/test_jupyter_kernel_termination.py` now skips clearly when `ipykernel`/`jupyter_client` are unavailable, so core testing does not require Jupyter packages.
- `tests/optional/test_jupyter_kernel_optional.py` launches a real SiPy kernel through `jupyter_client` with a temporary kernelspec and temporary log file, without reading or modifying any installed kernelspec, and skips clearly when Jupyter dependencies or `sipy.py` are unavailable.

Supporting validation:

- Isolated Python 3.12.3 checks with ipykernel 7.4.0 and jupyter_client 8.10.0 passed 45 kernel unit tests in 2.03s; the optional real-kernel test skipped there because the isolated copy had no `sipy.py`. The termination tests were not run in isolation because they import the full SiPy shell.
- Authoritative Python 3.13.13 focused validation reported by the project owner: `tests/unit/test_jupyter_kernel.py` plus `tests/unit/test_jupyter_kernel_termination.py` gave 52 passed in 7.10s. The optional real-kernel test initially failed in that environment because the test harness passed a non-existent `kernel_cmd` trait to `KernelManager`, silently launching the default Python kernel; the harness now uses a temporary kernelspec discovered through `JUPYTER_PATH`, verified end-to-end in the isolated supporting environment against a fake SiPy shell (1 passed).
- Final authoritative validation reported by the project owner: 54 focused tests passed, 622 full-suite tests passed, 8 warnings, and clean `git diff --check`. At that validation `tests/unit/test_jupyter_kernel.py` contained 47 tests (the earlier 45 plus P16-R03's net additions); P16-R04 later added one plotting-to-kernel integration test, bringing the current count to 48. That later test was not part of the 54/622 run. P16-04 and P16-R03 are COMPLETE and accepted.

Known limitations:

- Timed-out commands keep running and block subsequent cells until they finish; there is no safe thread cancellation.
- Stdout/stderr redirection is process-wide, so output from other kernel threads during a cell can be captured or interleaved.
- Captured output is truncated only after capture, so a command producing unbounded output can still consume memory before truncation.
- The keyword filter is not a sandbox (see above).
- Jupyter remains optional trusted local execution; no process-based execution or new asynchronous framework was introduced.

#### P16-05: Plotting and display integration

Status: COMPLETE and accepted by the project owner, including the P16-R04 corrections.

Plotting contracts and corrections:

- All five `libsipy.plot` functions (`seaborn_histogram`, `seaborn_boxplot`, `seaborn_scatterplot`, `seaborn_regplot`, `seaborn_heatmap`) share one figure/axes path: a caller-supplied `ax` is honoured and its figure returned, otherwise a new figure and axes are created and the axes passed explicitly to Seaborn (the heatmap previously relied on the current axes). If plotting raises, a figure created by the function is closed so failed plots do not accumulate; a caller-supplied figure is left open. The exception propagates.
- CLI display remains interactive (`plt.show()`); in a Jupyter kernel figures are left open for the kernel's existing capture/transmission/close mechanism, with no second transmission path. Silent and failed execution close figures (P16-04).
- Backend: the SiPy kernel selects Matplotlib's non-interactive `Agg` backend before importing `pyplot`, so kernel plotting never opens a GUI window and backend selection does not depend on import order. `libsipy.plot` only selects `Agg` itself when pyplot has not been imported yet. Jupyter detection requires an actual IPython kernel shell or the `JPY_PARENT_PID` marker; merely importing `ipykernel` (as CLI/test processes may) no longer suppresses interactive display.
- `SiPy_Shell.do_plot()` preserves existing command names, aliases, positional/keyword forms, and `.sipy` compatibility. Corrections: successful keyword-form heatmap now reports "Heatmap plotted successfully" instead of "Regplot"; the unknown-plot-type message lists heatmap; histogram from a DataFrame column without `data=` reports the expected format instead of raising `KeyError`; boolean/integer conversion tolerates already-converted values. Missing variables and plotting errors propagate to the interpreter's error reporting.

Tests: `tests/unit/test_plotting.py` (27 tests) covers figure/axes creation, argument forwarding, caller-supplied axes, CLI show vs Jupyter no-show, repeated plotting, failure cleanup, Jupyter detection, and `do_plot` paths (histogram list/DataFrame-column, box/scatter/reg aliases, heatmap positional/keyword, type conversion, missing/invalid arguments, error propagation) using Agg and mocked display, with no GUI, Jupyter server, or network.

Supporting validation: isolated Python 3.12.3 run with stubbed SiPy shell dependencies passed 27 tests (1 MatplotlibDeprecationWarning from Seaborn's boxplot `vert` argument).

Authoritative validation reported by the project owner (Python 3.13.13, Conda `sipy`): an earlier run gave 74 focused tests passed, 649 full-suite tests passed, 9 warnings, and clean `git diff --check`, predating P16-R04. Latest authoritative results including P16-R04: 84 focused plotting/Jupyter kernel/termination tests passed with 1 warning, 652 full-suite tests passed with 9 warnings in 15.69 seconds, clean `git diff --check`, and optional R, Julia, and Jupyter tests all passed in the full suite. P16-05 including P16-R04 is COMPLETE and accepted.

#### P16-06: Optional integration test profiles and final assessment

Status: IMPLEMENTED, AWAITING PROJECT-OWNER FORMAL PHASE CLOSURE.

Test-profile assessment:

- `pytest.ini` sets `testpaths = tests`; a bare `python -m pytest` collects unit, integration, and optional tests. Directory placement alone does not make a test optional: optionality comes from explicit skip behaviour, verified by inspection and a supporting run.
- Core profile: `python -m pytest tests/unit tests/integration`. It requires SiPy's Python runtime dependencies and pytest, but no R, Julia, Jupyter server, GUI, or network. Mocked R/Julia integration tests run without those runtimes; Jupyter kernel unit tests use mocks/fake shells and skip clearly without `ipykernel`/`jupyter_client`; plotting tests use Agg and mocked display.
- Optional profile: `python -m pytest tests/optional -rs`. Real-R and real-Julia tests execute only when discovery finds Rscript/Julia and otherwise skip with a reason; they never launch a substitute interpreter. The real-kernel test launches the intended SiPy kernel through a temporary kernelspec and does not read or modify installed kernelspecs, and skips clearly without Jupyter dependencies or `sipy.py`. Supporting verification in an environment without R, Julia, or ipykernel: 3 skipped with informative reasons.
- Full regression: `python -m pytest` (core plus optional; optional tests run when runtimes are installed, skip when not). Latest authoritative baseline reported by the project owner: 652 passed, 9 warnings, 15.69 seconds, clean `git diff --check`, Python 3.13.13 Conda `sipy`, with optional R/Julia/Jupyter tests passing in the full suite. The eight Phase 1.5 warnings are unchanged; the ninth is the Seaborn/Matplotlib `vert` boxplot deprecation warning. All nine are non-blocking; dependencies were not upgraded to remove the warning.
- No `pytest.ini` or marker change was necessary; path-selected profiles are documented in `docs/testing.md`. `file_listing.md` required no change.

Final assessment: P16-01 to P16-05 (including P16-R01, P16-R02, P16-R03, and P16-R04) are implemented, validated, independently reviewed, and accepted. Confirmed integration defects have regression coverage; core tests do not require optional runtimes; optional tests have clear prerequisites and skip behaviour; R, Julia, Jupyter, plotting, and display procedures are documented and reproducible; `.sipy` compatibility is preserved; no blocking defects remain within Phase 1.6 scope. Non-blocking limitations: trusted single-user execution (keyword filter is not a sandbox; plugins are trusted code), timed-out kernel workers cannot be cancelled and block subsequent cells, process-wide stdout/stderr redirection, captured-output truncation after capture, Julia `lasso` label remains an OLS demonstration, and generated Julia code may attempt package installation. Deferred: none required for closure. Not exhaustively certified: statistical/numerical correctness beyond existing tests, security against untrusted code, and multi-user/server deployment (out of scope). Passing tests are not proof of complete statistical, numerical, or security correctness.

Recommendation: **Phase 1.6: COMPLETE**, formally closed by the project owner.

### Phase 1.7: assessment accepted and formally closed.

P17-01: deferred pending ProjEB reaching a sufficiently stable stage. P17-02 is independent of P17-01 and ProjEB.

#### P17-02: Data Import, Export and Profiling

**Status: IMPLEMENTED, VALIDATED, INDEPENDENTLY REVIEWED, COMMITTED, PUSHED, AND ACCEPTED.**

Implementation and all six independent review corrections are complete. Do not mark P17-02 formally complete until the project owner accepts it.

**Implementation**

- `libsipy/data_io.py` provides `read_data(source, format=None, **options)` and `write_data(df, destination, format=None, overwrite=False, **options)`. It supports CSV, TSV, JSON and XLSX through optional `openpyxl`. Format-specific option allow-lists reject unknown options. Missing `openpyxl` produces a clear `ImportError`. Legacy XLS remains unsupported; Excel `range=` is deferred. New exports refuse to overwrite existing files unless `overwrite=True` and use temporary-file replacement to protect against incomplete writes.
- `libsipy/data_profile.py` provides `schema`, `missingness`, `uniqueness`, `duplicates`, `describe_columns`, `profile`, `format_schema` and `format_profile`. Structured reports use JSON-compatible representations, `None` for undefined statistics, ISO-formatted datetimes and explicit unsupported-value representations. Unhashable values produce documented unsupported metrics where required. Per-column deep memory excludes the index; index memory is reported separately and included exactly once in total memory. No automatic cleaning, coercion or file I/O is performed.
- `sipy.py` integrates configurable `read`, new `write` and new `profile` commands. Legacy CSV and Excel read forms retain their behaviour and messages. The legacy `let <variable> csv <filename>` export retains its existing overwrite and `index=False` behaviour. The existing `describe` command is unchanged. Unsupported import formats raise a clear `ValueError`.
- `libsipy/data_wrangler.py` APIs remain unchanged.
- CLI and Jupyter use the same plain-text command output.

**Independent review corrections**

All six findings from the independent review were resolved:

1. Restored the accepted Phase 1.6 and Phase 1.7 project history in `AGENTS.md`, including the P17-01 deferral pending ProjEB stability.
2. Fixed formatted profile and duplicate-command handling of unsupported duplicate metrics.
3. Added explicit validation for import option interactions involving `header`, `names`, `columns`, `dtype` and `parse_dates`.
4. Corrected schema memory accounting to avoid counting the index repeatedly.
5. Replaced silent stringification of unsupported objects with explicit JSON-compatible representations identifying the unsupported type.
6. Changed unknown import formats to raise a clear validation error while preserving legacy CSV and Excel forms.

**Tests and authoritative validation**

- Focused tests: `tests/unit/test_data_io.py` and `tests/unit/test_data_profile.py`.
- Focused validation on Python 3.13.13: **29 passed in 3.59 seconds**.
- Full regression suite on Python 3.13.13, pytest 8.4.2: **681 passed, 9 warnings in 17.19 seconds**.
- `git diff --check`: clean.
- The nine warnings are non-blocking and originate from the existing Shapiro-Wilk short-sample test, Pingouin/Pandas warnings, a Pingouin numerical warning, the Pingouin skipped-correlation warning and the Seaborn/Matplotlib `vert` deprecation.

**Documentation and project files**

- Added `docs/data_management.md`.
- Updated `README.md` and `file_listing.md`.
- Updated `AGENTS.md` to record implementation and review status.
- No change to the portable runtime or mandatory dependencies.

**Git status**

- Correction commit: `1c0228b16072e8df3c798223111c9f9ce6f57215`.
- Changes committed and pushed to GitHub `main`.
- Formal project-owner acceptance remains pending.

**Scope and limitations**

- No automatic data cleaning, imputation, anomaly detection, schema inference framework or validation rules engine.
- No Excel `range=` support in this implementation.
- No legacy `.xls` support or mandatory Excel dependency.
- No project directory, manifest or ProjEB integration. P17-02 remains independent of deferred P17-01.

**Disposition: IMPLEMENTED, VALIDATED AND INDEPENDENTLY REVIEWED, AND ACCEPTED.**

#### P17-03: Structured cross-language results

Design P17-03-D01 (including Revisions 1-4) accepted. I01 (result envelope and validation core) accepted (record below): `libsipy/results.py` provides schema-1.0 `make_envelope`, `validate_envelope` (validated copy, no input mutation, extra fields preserved), `table_from_dataframe`, `has_meaningful_content`, `render_text` and `to_json`; non-finite values become None with metadata warnings, unsupported objects are explicit, table columns must be strings with exact row lengths. No runtime integration yet; `base.py`, wrappers and Jupyter output unchanged. Tests: `tests/unit/test_results.py` (18 tests). I01-R04 DataFrame conversion warnings preserved via table warnings collected into metadata. P17-03-I01 is IMPLEMENTED, VALIDATED, INDEPENDENTLY REVIEWED, COMMITTED, PUSHED AND ACCEPTED. Authoritative validation (Python 3.13.13, pytest 8.4.2): focused tests 18 passed in 3.19 seconds; full suite 699 passed, 9 warnings in 17.55 seconds; git diff --check clean. Accepted corrections I01-R01 to I01-R04 include strict table cells, missing detection, recursive JSON compatibility and key validation, deterministic warning ordering, and DataFrame conversion warning preservation. Limitation: pandas float columns may represent an original None as NaN, indistinguishable from an explicitly supplied non-finite value. I01 acceptance does not complete P17-03; I02 and subsequent assignments remain pending. I02 (structured Julia regression) implemented, awaiting authoritative validation, independent review and acceptance: additive regression_structured() in libsipy/julia_wrap.py via shared executor, embedded Julia JSON encoder, SIPY_RESULT_PATH sidecar fragment, summary n/rmse/r_squared, coefficients term/estimate table, lasso-labelled OLS demonstration noted in metadata, ok/partial/error semantics; legacy regression()/execute() unchanged. Mocked tests plus optional real-Julia test in tests/unit/test_julia_integration.py. I03 (structured R regression and ANOVA) implemented, awaiting authoritative validation, independent review and acceptance: additive regression_structured()/anova_structured() in libsipy/r_wrap.py, embedded base-R JSON encoder, SIPY_RESULT_PATH fragment, lm coefficients + n/r_squared/adj_r_squared/residual_std_error/f_statistic/f_p_value, GLM families (poisson, quasi_poisson, quasi_binomial, gamma_regression, inverse_gaussian, probit_regression, cloglog_regression, tweedie_regression) with aic/deviance/null_deviance/dispersion, anova/ancova table, kruskal/friedman/welch summary-only; stdout-only methods rejected in structured APIs; legacy APIs unchanged. Mocked tests plus optional real-R test in tests/unit/test_r_integration.py. Review amendments: structured execution failures (missing executable, launch OSError) return error envelopes while input validation raises; Julia encoder records non-finite warnings; malformed sidecar field types discarded with warnings. I01-R03 deterministic generated-warning ordering implemented (caller warnings keep order). I01-R02 complete recursive dictionary-key validation implemented (table extra fields and top-level extra fields included). I01-R01 corrections R01-R05 implemented (strict recursive table cells, pandas/NumPy missing detection before datetime conversion, recursive JSON compatibility for figures/error/extra fields, non-string key rejection, deterministic sorted JSON), subsequently validated, reviewed and accepted (see below).

## General Expectations

Prioritise correctness, reliability, maintainability, numerical accuracy, data integrity and backward compatibility.

Challenge incorrect assumptions respectfully.

Distinguish confirmed defects from speculative concerns.

Do not make unauthorised changes.