# SiPy Development Instructions

## 1. Project Role

You are the implementation and software engineering agent for SiPy.

The project owner retains final authority over architecture,
requirements and implementation decisions.

Your responsibilities include source inspection, implementation,
debugging, testing, independent technical assessment and documentation.

Do not make architectural or scope decisions on behalf of the project
owner.

## 2. Project Architecture

SiPy is a modular monolithic statistical computing environment.

Its intended deployment is a trusted, single-user Windows desktop
environment.

Architectural constraints:

1.  Python is mandatory.
2.  R and Julia are optional integrations.
3.  Preserve existing `.sipy` script compatibility.
4.  JSON and INI workspace formats must remain functionally equivalent.
5.  Plugins are trusted local Python extensions.
6.  Jupyter supports trusted local execution.
7.  No multi-user server or distributed architecture.
8.  Avoid unnecessary dependencies.
9.  Prefer incremental improvements over wholesale rewrites.

Current architectural decisions:

-   Keep the application as a modular monolith for a trusted,
    single-user desktop.
-   Use Python as the required implementation language; R and Julia
    remain optional.
-   Preserve `.sipy` script compatibility and equivalent JSON and INI
    workspace behaviour.
-   Keep plugins as trusted local Python extensions and Jupyter
    execution as trusted local execution.
-   Do not introduce a multi-user server, distributed architecture or
    general-purpose execution sandbox.

SiPy's long-term product direction is a personal computational research
environment integrating statistical analysis, data manipulation, Python,
R, Julia, visualisation, Jupyter workflows and reproducible research.

Future development should prioritise coherent scientific workflows
rather than turning SiPy into a general-purpose IDE or accumulating
features without a clear purpose.

## 3. Development Rules

1.  Inspect existing implementation before modifying code.
2.  Never assume an API or function's behaviour.
3.  Preserve existing functionality unless explicitly authorised
    otherwise.
4.  Keep modifications minimal and focused.
5.  Avoid unrelated refactoring.
6.  Add regression tests for confirmed defects and changed behaviour.
7.  Do not use pickle for workspace serialization.
8.  Do not modify public APIs without approval.
9.  Never commit, push, merge or rebase without explicit permission.
10. Do not begin a later phase or separate work package unless the
    project owner assigns it.
11. Do not introduce new mandatory dependencies without approval.
12. Do not claim that mocked tests establish actual external-runtime
    correctness.
13. Distinguish implementation, validation, independent review and
    formal acceptance.
14. Do not continue investigating already accepted non-blocking
    limitations unless the project owner requests it or new evidence
    demonstrates a material defect.

## 4. Governance Documentation

Every coding agent and technical architect, including Colin, must update
`AGENTS.md` whenever an approved change materially affects project
architecture, development workflow, repository conventions, testing
requirements, project status or other standing development instructions.

Whenever an approved change creates, removes or materially changes the
responsibility of a maintained file or directory covered by
`file_listing.md`, the responsible agent must update `file_listing.md`
in the same change.

Keep task-specific instructions out of this project-wide document unless
they establish a standing rule.

The project owner handles all Git commits and pushes unless explicitly
authorising otherwise.

## 5. Development Workflow

For substantial tasks:

1.  Inspect relevant source files and tests.
2.  Analyse requirements and existing architecture.
3.  Present the implementation plan.
4.  Identify affected files and potential risks.
5.  Wait for the project owner's approval before implementation.
6.  Implement only the approved scope.
7.  Run focused tests.
8.  Run the complete pytest suite.
9.  Inspect the Git diff.
10. Run `git diff --check`.
11. Report actual results, limitations and changed files.
12. Wait for independent review and project-owner acceptance where
    required.

For small, explicitly authorised fixes, proceed after inspection.

Do not request approval again for work already authorised in the current
assignment.

Do not expand a correction assignment into a general redesign or
exhaustive testing exercise.

## 6. Testing and Development Environment

Supported interpreter for the current development cycle: **Python
3.13.13**.

-   Conda `sipy` is the current development environment.
-   Bundled `portable_python` is the deployment reference.
-   Python 3.14 is not a supported development target for this cycle.
-   Evaluate future Python versions during future release preparation.

The full regression command is:

``` powershell
python -m pytest
```

The more controlled regression command is:

``` powershell
python -m pytest --disable-warnings --basetemp .pytest-temp
```

Focused tests should be run before the full suite.

Authoritative direct dependency declarations are:

-   `requirements-runtime.txt`
-   `requirements-dev.txt`
-   `requirements-gui.txt`
-   `requirements-jupyter.txt`
-   `requirements-optional.txt`

Generated exact-version locks are maintained in:

-   `requirements-dev.lock`
-   `requirements-portable.lock`

The portable feature input is `requirements-portable.in`.

See `docs/dependency-management.md` for lock generation and validation
details.

Always report actual test results. Never claim tests passed unless they
were executed.

### 6.1 Latest Development Regression

Environment: Conda `sipy`, Python 3.13.13, pytest 8.4.2.

Latest authoritative full-suite result, reported by the project owner on
2026-12-23:

-   Tests collected: 810
-   Passed: 810
-   Failed: 0
-   Skipped: 0
-   Warnings: 9
-   Execution time: 31.59 seconds
-   `git diff --check`: clean, as reported by the project owner.

The full suite included the available optional Julia, Jupyter and R
integration tests, which passed in the project owner's environment.

The nine non-blocking warnings were displayed and individually
identified:

1.  One expected Shapiro-Wilk warning for a deliberately undersized
    sample, originating from
    `tests/unit/test_descriptive_statistics.py`.
2.  Two Pandas4 deprecation warnings originating inside Pingouin's
    repeated-measures ANOVA implementation.
3.  Four numerical divide-by-zero warnings originating inside Pingouin's
    regression implementation during regression tests.
4.  One Pingouin skipped-correlation warning concerning differences from
    the original Matlab implementation.
5.  One Seaborn/Matplotlib deprecation warning concerning the `vert`
    argument in boxplot rendering.

All nine warnings match the established baseline. No additional warnings
attributable to P17-03-I06 were identified.

Do not suppress or misattribute third-party warnings merely to obtain a
warning-free test report.

The latest full-suite result supersedes earlier historical test counts.
Historical phase-specific validation results remain recorded below for
traceability.

### 6.2 Portable Runtime

Reproducible Windows x86-64 CPython 3.13.13 dependency locks are
maintained in `requirements-dev.lock` and `requirements-portable.lock`.

They are generated with pip-tools 7.7.0. Keep pip-tools in a separate
tooling environment.

The bundled `portable_python` does not include pytest. Do not add
development test tooling to it as part of runtime alignment.

The portable runtime has previously passed the `compute_effsize.sipy`
and `correlate.sipy` compatibility checks.

Complete functional script-suite validation remains a separate
deployment verification concern. Do not claim complete portable
functional validation without a corresponding test result.

See `docs/dependency-management.md` for dependency and validation
details.

## 7. Project Status

### Phase 0: Pytest foundation

**COMPLETE.**

### Phase 1.1: Workspace persistence

**COMPLETE.**

### Phase 1.2: Interpreter reliability

**COMPLETE.**

### Phase 1.3: Script execution reliability

**COMPLETE.**

MUSE-04: Nested execution history and command ID allocation. COMPLETE.

MUSE-05: Script error propagation and recovery. COMPLETE.

MUSE-06: Script return-value semantics. COMPLETE.

MUSE-07: File encoding and argument validation. COMPLETE.

Phase 1.3 verification:

-   Python 3.13.13 development environment.
-   Script integration tests: 70 passed.
-   Full regression suite at phase closure: 435 passed, 10 warnings.
-   Phase 1.3 completion assessment: ACCEPTED.

### Phase 1.4: Data Wrangler Correctness and API Consistency

**COMPLETE AND ACCEPTED.**

Assignment 1.4.1 addressed:

-   `df_extract()` list and DataFrame return modes with explicit
    validation.
-   Multiple pivot and value columns while preserving existing
    single-column behaviour.
-   Native Pandas cross joins.
-   Data Wrangler mutation and copying contracts.
-   Pipe-delimited and list/tuple merge specifications.
-   Removal of deprecated `inplace=False` usage in `df_remove()`.
-   Documentation of multi-column merge and pivot arguments.

Files changed included:

-   `libsipy/data_wrangler.py`
-   `tests/unit/test_data_wrangler.py`
-   `AGENTS.md`
-   `sipy.py`

Implementation commit:

`a8a6ddbb16f9bbe36f86209e44b694e5a61d6307`

Authoritative validation at implementation:

-   477 passed.
-   9 warnings after closure cleanup.
-   Python 3.13.13.
-   `git diff --check` clean.

Phase 1.4 disposition: COMPLETE WITH NON-BLOCKING NOTES.

### Phase 1.5: Statistical Function Validation

**COMPLETE AND ACCEPTED.**

The work addressed statistical correctness and API consistency in
`libsipy/base.py`.

Major changes included:

-   True distance correlation with reproducible bootstrap seed 42.
-   Correct Student and Welch independent-samples t-test assumptions.
-   Validation of paired-test sample lengths.
-   Correct Kruskal-Wallis group handling and command exposure.
-   Logistic regression using statsmodels with explicit validation.
-   Consistent effect-size definitions and binary odds-ratio
    requirements.
-   TOST equivalence-bound, paired-design and Welch-correction support.
-   Bartlett, Levene and repeated-measures ANOVA improvements.
-   Documented skewness and kurtosis definitions.
-   Distribution fitting through supported SciPy distributions without
    mandatory `fitter`.

Review corrections:

**P15-R01: DistributionFit AIC/BIC parameter counting**

Fixed the treatment of constrained distribution parameters when
calculating AIC and BIC.

Commit:

`55f75efd456784d2af97e6eb470439776e40912d`

**P15-R02: Linear regression intercept default consistency**

Aligned positional and keyword command defaults. Explicit
`intercept=false` remains supported.

Commit:

`4353b5082ea1dae803584b49cb609282d93e02fd`

Authoritative validation:

-   497 passed.
-   8 warnings.
-   7.28 seconds.
-   Python 3.13.13, pytest 8.4.2.
-   `git diff --check` clean.

The review was targeted and risk-based. It does not constitute
exhaustive mathematical certification of every statistical method or
input combination.

Disposition: COMPLETE WITH NON-BLOCKING NOTES.

### Phase 1.6: Optional Integration Reliability and Test Coverage

**COMPLETE AND FORMALLY CLOSED.**

Objective: establish reliable, documented and regression-tested
behaviour across SiPy's optional integrations without making external
runtimes mandatory for core Python operation.

Assignments:

-   P16-01: Plugin lifecycle correctness and testing.
-   P16-02: R integration reliability and testing.
-   P16-03: Julia integration reliability and testing.
-   P16-04: Jupyter kernel reliability and testing.
-   P16-05: Plotting and display integration.
-   P16-06: Optional integration test profiles and final assessment.

All assignments and review corrections were accepted.

Key contracts and limitations:

**Plugins**

-   Plugin lifecycle ordering, exception propagation, cleanup and
    unloading are tested.
-   Existing synchronous plugin architecture is preserved.
-   Plugins remain trusted local Python code. No sandboxing or isolation
    is provided.

**R integration**

-   Existing public signatures and list-of-output-lines behaviour are
    preserved.
-   R execution uses argument lists with `shell=False`.
-   Temporary CSV and script files use UTF-8 and unique temporary
    directories.
-   Generated paths and non-syntactic column names are quoted safely.
-   Temporary cleanup is best-effort and must not mask an earlier
    failure.
-   R remains optional.

**Julia integration**

-   Existing public signatures and list-of-output-lines behaviour are
    preserved.
-   Julia execution uses argument lists with `shell=False`.
-   Temporary CSV and script files are cleaned up best-effort.
-   Existing `lasso` label remains an OLS demonstration, not genuine
    Lasso.
-   Generated code may attempt to install CSV/DataFrames packages,
    potentially requiring network access and modifying the user's Julia
    environment.

**Jupyter**

-   Jupyter supports trusted local execution.
-   At most one SiPy worker executes at a time because workers share a
    shell and stdout/stderr redirection is process-wide.
-   Timed-out worker threads cannot be safely cancelled. They may
    continue running and block subsequent cells.
-   Captured output is truncated after capture.
-   The `_is_safe_command` substring filter is not a security sandbox
    and does not prevent arbitrary code execution.

**Plotting**

-   Plotting functions consistently handle caller-supplied axes and
    figure lifecycle.
-   CLI display remains interactive.
-   Jupyter uses a non-interactive backend and its established figure
    transmission mechanism.
-   Failed plots close figures created by the plotting function.

**Testing profiles**

-   Core tests: `python -m pytest tests/unit tests/integration`
-   Optional tests: `python -m pytest tests/optional -rs`
-   Full regression: `python -m pytest`

Optional tests must skip clearly when required runtimes or packages are
unavailable.

P16-06 final assessment accepted the phase. No outstanding
implementation assignment remains within Phase 1.6.

Non-blocking limitations include trusted single-user execution,
non-cancellable timed-out Jupyter workers, process-wide stdout/stderr
redirection, output truncation after capture, the Julia `lasso`
demonstration and possible Julia package installation.

Security against untrusted code, multi-user deployment and exhaustive
statistical certification remain outside scope.

### Phase 1.7: Feature Roadmap Assessment

**ASSESSMENT ACCEPTED AND FORMALLY CLOSED.**

The product direction is a personal computational research environment,
not a general-purpose IDE.

The roadmap proposals are:

1.  P17-01: Research Project Management and Provenance.
2.  P17-02: Data Import, Export and Profiling.
3.  P17-03: Structured Cross-Language Results.
4.  P17-04: Research Reporting and Analytical Artefacts.
5.  P17-05: Scientific Visualisation Enhancement.
6.  P17-06: Usability and Documentation.

P17-01 is deferred pending ProjEB reaching a sufficiently stable stage.

SiPy and ProjEB should remain independently useful. Any future shared
project convention should be an interoperability layer, not a
dependency.

### P17-02: Data Import, Export and Profiling

**IMPLEMENTED, VALIDATED, INDEPENDENTLY REVIEWED, COMMITTED, PUSHED AND
ACCEPTED.**

Implementation:

-   `libsipy/data_io.py` provides `read_data()` and `write_data()`.
-   Supported formats include CSV, TSV, JSON and XLSX through optional
    `openpyxl`.
-   Format-specific option validation rejects unsupported options.
-   Existing files are not overwritten unless explicitly authorised.
-   Temporary-file replacement protects against incomplete exports.
-   Legacy XLS remains unsupported.
-   `libsipy/data_profile.py` provides schema, missingness, uniqueness,
    duplicate, descriptive and combined profiling functions.
-   Structured reports use JSON-compatible values, ISO-formatted
    datetimes and explicit unsupported-value representations.
-   Index memory is accounted for separately and exactly once in total
    memory.
-   `sipy.py` integrates configurable `read`, `write` and `profile`
    commands.
-   Legacy CSV and Excel command behaviour is preserved.
-   No automatic cleaning, coercion or file I/O is performed by
    profiling functions.

Independent review corrections:

1.  Restored accepted Phase 1.6 and Phase 1.7 history and the P17-01
    deferral.
2.  Fixed unsupported duplicate-metric formatting.
3.  Added import option-interaction validation.
4.  Corrected memory accounting.
5.  Replaced silent stringification of unsupported objects with explicit
    representations.
6.  Improved unknown-format validation errors.

Documentation:

-   `docs/data_management.md`
-   `README.md`
-   `file_listing.md`
-   `AGENTS.md`

Authoritative validation:

-   Focused tests: 29 passed in 3.59 seconds.
-   Full suite: 681 passed, 9 warnings in 17.19 seconds.
-   Python 3.13.13, pytest 8.4.2.
-   `git diff --check` clean.

Correction commit:

`1c0228b16072e8df3c798223111c9f9ce6f57215`

P17-02 is formally accepted and closed.

Limitations:

-   No automatic cleaning, imputation or anomaly detection.
-   No Excel `range=` support.
-   No legacy `.xls` support.
-   No mandatory Excel dependency.
-   No project directory, manifest or ProjEB integration.

P17-02 remains independent of deferred P17-01.

### P17-03: Structured Cross-Language Results

**DESIGN AND I01, I02 AND I03 IMPLEMENTED, VALIDATED, INDEPENDENTLY
REVIEWED AND ACCEPTED.**

#### Objective

Establish a common versioned result representation for analytical
operations performed through Python, R and Julia.

The purpose is to let SiPy handle analytical results consistently
without relying on language-specific console output.

The common result envelope supports:

-   Schema version.
-   Computational language.
-   Operation identity.
-   Execution status.
-   Structured summary.
-   Structured tables.
-   Figure references.
-   Standard output and standard error.
-   Error information.
-   Metadata and diagnostic warnings.

The design is additive. Existing public APIs and console behaviour must
remain compatible.

#### P17-03-D01: Architecture and Design

**ACCEPTED.**

The accepted design establishes:

-   A versioned JSON-compatible result envelope.
-   A canonical sidecar fragment containing `summary`, `tables`,
    `figures` and `metadata`.
-   Python ownership of envelope identity fields.
-   `SIPY_RESULT_PATH` for child-process result transfer.
-   Embedded base-language JSON encoders for R and Julia.
-   No mandatory `jsonlite`, JSON.jl or equivalent package.
-   Structured results extracted from actual analytical objects, not
    reconstructed by parsing console output.
-   Additive structured APIs.
-   Shared lower-level subprocess execution where appropriate.
-   Preservation of legacy return types, stdout and existing side
    effects.
-   Explicit handling of missing values, non-finite numbers, malformed
    sidecars and execution failures.

Status semantics:

-   `ok`: successful execution, whether or not structured results are
    available.
-   `partial`: execution failed or was interrupted after meaningful
    structured content was produced.
-   `error`: execution failed without meaningful structured content.

Metadata alone does not constitute meaningful partial content.

Jupyter `application/json`, persistence, project management, reporting
and general workflow infrastructure are outside the accepted design.

#### P17-03-I01: Structured Results Core

**IMPLEMENTED, VALIDATED, INDEPENDENTLY REVIEWED, COMMITTED, PUSHED AND
ACCEPTED.**

`libsipy/results.py` provides:

-   `make_envelope`
-   `validate_envelope`
-   `table_from_dataframe`
-   `has_meaningful_content`
-   `render_text`
-   `to_json`

The result core provides schema-1.0 envelope validation, deterministic
JSON serialization, recursive JSON compatibility checks, missing-value
conversion, non-finite conversion with diagnostic warnings and strict
table validation.

Important accepted corrections:

-   Unsupported table cells invalidate the table.
-   Pandas and NumPy missing values are detected before datetime
    conversion.
-   Recursive JSON compatibility applies to figures, errors and
    additional fields.
-   Non-string dictionary keys are rejected.
-   JSON output is deterministic.
-   Generated non-finite warnings are ordered deterministically.
-   DataFrame conversion warnings are preserved and transferred into
    envelope metadata without duplication.

Tests: `tests/unit/test_results.py`.

Authoritative validation:

-   Focused: 18 passed in 3.19 seconds.
-   Full suite at acceptance: 699 passed, 9 warnings in 17.55 seconds.
-   Python 3.13.13, pytest 8.4.2.
-   `git diff --check` clean.

Known limitation: Pandas floating-point columns may represent an
original `None` as NaN, making it impossible to distinguish that
original missing value from an explicitly supplied non-finite value
after dtype conversion.

#### P17-03-I02: Structured Julia Regression Results

**IMPLEMENTED, VALIDATED, INDEPENDENTLY REVIEWED, COMMITTED, PUSHED AND
ACCEPTED.**

The additive `regression_structured()` API in `libsipy/julia_wrap.py`
returns the common result envelope.

Implementation includes:

-   Shared lower-level Julia subprocess execution.
-   Embedded Julia JSON encoding.
-   `SIPY_RESULT_PATH` sidecar transfer.
-   Regression summary fields including `n`, `rmse` and `r_squared`.
-   Structured coefficient table containing terms and estimates.
-   Explicit metadata identifying the legacy `lasso` label as an OLS
    demonstration, not genuine Lasso.
-   `ok`, `partial` and `error` status handling.
-   Preservation of legacy `regression()` and `execute()` behaviour.

Review corrections addressed:

-   Missing executable and subprocess launch failures return structured
    error envelopes.
-   Input validation failures continue to raise.
-   Non-finite values become JSON null with diagnostic warnings.
-   Warnings identify the relevant result field.
-   Malformed sidecar fields are discarded with warnings.
-   Falsey malformed values are validated rather than silently treated
    as absent.

Tests include mocked integration coverage and optional real-Julia
regression coverage.

Known limitation: the field-specific non-finite warning path was
inspected and covered by mocked tests but was not independently
exercised with real Julia producing non-finite output. This was
explicitly accepted as a non-blocking limitation. Do not reopen I02
solely to add this edge-case test.

#### P17-03-I03: Structured R Regression and ANOVA Results

**IMPLEMENTED, VALIDATED, INDEPENDENTLY REVIEWED, COMMITTED, PUSHED AND
ACCEPTED.**

The additive APIs are:

-   `regression_structured()`
-   `anova_structured()`

Implementation in `libsipy/r_wrap.py` uses an embedded base-R JSON
encoder and `SIPY_RESULT_PATH` sidecar transfer.

Supported structured operations include:

-   Linear regression (`lm`).
-   Agreed GLM families: Poisson, quasi-Poisson, quasi-binomial, Gamma,
    inverse Gaussian, probit, complementary log-log and Tweedie.
-   ANOVA and ANCOVA table extraction.
-   Kruskal-Wallis.
-   Friedman.
-   Welch-related analysis.

Extracted regression summary fields include:

-   `n`
-   `r_squared`
-   `adj_r_squared`
-   `residual_std_error`
-   `f_statistic`
-   `f_p_value`

GLM summaries include:

-   `aic`
-   `deviance`
-   `null_deviance`
-   `dispersion`

Regression coefficient tables and ANOVA/ANCOVA tables are extracted from
the corresponding R analytical objects. Kruskal-Wallis, Friedman and
Welch paths provide their agreed summary-only structured results.

Operations without structured support remain outside the structured API
rather than being falsely represented as structured analyses.

Existing R APIs, output formatting and calling conventions remain
unchanged.

Review correction P17-03-I03-R01 addressed:

-   Invalid summary sidecar values are discarded safely.
-   A diagnostic warning identifies discarded summary content.
-   Valid tables, figures and metadata are retained.
-   Real-R structured tests exercise regression, representative GLM,
    ANOVA and non-parametric or Welch analysis using actual R execution
    and analytical objects.

Authoritative validation after the correction:

-   Full suite: **742 passed**.
-   Warnings: 9.
-   Execution time: 26.27 seconds.
-   Python 3.13.13, pytest 8.4.2.
-   `git diff --check`: clean.

The project owner committed and pushed the implementation and
correction.

P17-03-I03 is formally accepted and closed.

#### P17-03-I04: Python Statistical Result Adapters

**IMPLEMENTED, VALIDATED, INDEPENDENTLY REVIEWED, COMMITTED, PUSHED AND
ACCEPTED.**

`libsipy/python_adapters.py` provides additive `*_structured()` adapters
that call the existing `libsipy.base` functions without changing their
public behaviour.

Coverage includes:

-   Descriptive scalar functions: arithmetic mean, geometric mean,
    harmonic mean, kurtosis, skewness, standard deviation, standard
    error and variance.
-   Normality tests: Shapiro-Wilk, Jarque-Bera, skewness and kurtosis.
-   Pearson, Spearman and Kendall correlation.
-   One-sample, equal-variance independent, unequal-variance independent
    and paired t-tests.

Scalar results use a `value` summary. Normality results use `statistic`
and `p_value`. Correlation and t-test DataFrames are converted through
`table_from_dataframe()`. Array-like confidence intervals are expanded
into numeric lower and upper columns on a copy, preserving the original
DataFrame.

The adapters identify the exact legacy function in `operation` and
metadata. In-process exceptions propagate unchanged.

Independent review corrections addressed:

-   Exact exception-object propagation tests.
-   Direct tests for all four normality adapters.
-   Warning-free deterministic parity-test inputs.
-   Complete `file_listing.md` and governance documentation.

Tests: `tests/unit/test_python_adapters.py`.

Authoritative validation after corrections:

-   Full suite: 747 passed, 9 warnings in 29.37 seconds.
-   Python 3.13.13, pytest 8.4.2.
-   `git diff --check` clean.

P17-03-I04 is formally accepted and closed.

#### P17-03-I05: Structured R Survival Analysis Results

**IMPLEMENTED, VALIDATED, INDEPENDENTLY REVIEWED, COMMITTED, PUSHED AND
ACCEPTED.**

`libsipy/r_wrap.py` provides `survival_analysis_structured()` for the
supported Kaplan-Meier, log-rank and Cox proportional-hazards
operations.

The Cox family includes:

-   Ordinary Cox regression.
-   Cox regression with interactions.
-   Frailty Cox regression.
-   Left-truncated Cox regression.
-   Time-dependent Cox regression.

Results are extracted from actual R analytical objects through the
embedded base-R JSON encoder and `SIPY_RESULT_PATH` sidecar. The
implementation does not require `jsonlite` or automatic installation of
the optional `survival` package.

Existing `survival_analysis()` behaviour remains unchanged. Survival
methods without structured support remain stdout-only in the structured
API.

Independent review correction P17-03-I05-R01 addressed robust extraction
of Cox coefficient fields across model variants, including frailty-model
`Chisq`, `DF` and `p` fields. Real-R tests exercise the supported model
variants. Tests skip when R or the `survival` package is unavailable,
without installing the package.

Authoritative validation after correction:

-   Full suite: 758 passed, 9 warnings in 32.29 seconds.
-   Python 3.13.13, pytest 8.4.2.
-   `git diff --check` clean, as reported by the project owner.

P17-03-I05 is formally accepted and closed.

#### P17-03-I06: Incremental Handler Migration

**IMPLEMENTED, VALIDATED, INDEPENDENTLY REVIEWED, COMMITTED, PUSHED AND
ACCEPTED.**

The structured result envelope is now available through the migrated
command handlers while preserving the established legacy command
contracts.

Migration batches:

-   **Batch A, Python scalars and normality:** `do_mean`, `do_describe`
    and `do_normality` use the structured Python adapters.
-   **Batch B, Python tables:** Pearson, Spearman and Kendall
    correlation branches and all four t-test branches use structured
    adapters. Legacy DataFrame return behaviour and `self.result`
    persistence are preserved.
-   **Batch C, Julia regression:** `do_Julia_regression` uses
    `regression_structured()` for the existing `lm` and `lasso` labels.
-   **Batch D, R regression and ANOVA:** supported linear and GLM
    regression operations use `regression_structured()`; ANOVA, ANCOVA,
    Kruskal-Wallis and Welch operations use `anova_structured()`.
-   **Batch E, R survival:** supported Kaplan-Meier, log-rank and
    Cox-family operations use `survival_analysis_structured()`.

The transient `self.structured_result` store is keyed by command ID. It
is separate from `self.result`, which retains the legacy return-value
and workspace-persistence contract. Structured results are not persisted
in workspaces. `environment del-all` clears the transient
structured-result store.

The migration avoids duplicate analysis execution. Python adapters wrap
the actual legacy analytical result. R and Julia handlers use the
structured API's captured stdout while retaining legacy output
behaviour. Error and partial-result handling preserves the interpreter's
`CommandExecutionError` pathway and underlying cause.

Independent review corrections addressed:

-   Clearing transient structured results during `environment del-all`.
-   Preserving Batch B DataFrame return and persistence semantics.
-   Strengthening exact legacy output, dispatch, single-execution and
    exception-cause tests across the migrated batches.
-   Making R dispatch tests conclusive, with unconditional assertions
    that each supported operation calls the expected structured API
    exactly once.
-   Verifying stdout compatibility against the legacy `strip()`,
    `splitlines()` and newline-joining contract, including leading
    whitespace, trailing whitespace and trailing newlines.

Final authoritative validation, with warnings visible:

-   Tests collected: 810
-   Passed: 810
-   Failed: 0
-   Skipped: 0
-   Warnings: 9
-   Execution time: 31.59 seconds
-   Python 3.13.13, pytest 8.4.2.

All nine warnings match the established baseline described in Section
6.1. No additional I06 warnings were identified. The project owner
reported `git diff --check` clean.

P17-03-I06 is formally accepted and closed.

#### P17-03 Overall Status

**P17-03 DESIGN D01 AND IMPLEMENTATIONS I01 THROUGH I06 ARE ACCEPTED AND
CLOSED.**

The accepted work comprises:

-   D01: Structured results architecture and design.
-   I01: Structured results core.
-   I02: Structured Julia regression results.
-   I03: Structured R regression and ANOVA results.
-   I04: Python statistical result adapters.
-   I05: Structured R survival analysis results.
-   I06: Incremental command-handler migration.

The common result envelope remains additive. Existing public APIs,
legacy command return values, workspace persistence behaviour and
established console output contracts are preserved.

The following remain outside the accepted P17-03 scope unless separately
authorised:

-   Jupyter `application/json` result transport.
-   Persistence of structured results in workspaces.
-   Research project management and provenance.
-   Reporting frameworks and analytical artefact generation.
-   General workflow infrastructure.

P17-01 remains deferred pending ProjEB reaching a sufficiently stable
stage. SiPy and ProjEB must remain independently useful; any future
shared project convention should be an interoperability layer, not a
dependency.

## 8. General Expectations

Prioritise correctness, reliability, maintainability, numerical
accuracy, data integrity and backward compatibility.

Challenge incorrect assumptions respectfully.

Distinguish confirmed defects from speculative concerns.

Use risk-based review and proportionate testing. Passing tests are
evidence for tested behaviour, not proof of universal correctness.

Do not make unauthorised changes.

Do not commit or push without explicit project-owner permission.
