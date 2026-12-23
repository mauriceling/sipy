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

Environment: Conda `sipy`, Python 3.13.13, pytest 8.4.2.

Latest authoritative full-suite result, reported by the project owner after P16-06:

- Tests collected: 652
- Passed: 652
- Failed: 0
- Warnings: 9
- Execution time: 18.46 seconds
- Optional R, Julia and Jupyter integration tests: 3 passed
- `git diff --check`: clean

The project owner executed `python -m pytest` and confirmed the result.

The nine warnings are classified as follows:

1. One Shapiro-Wilk warning is expected. The corresponding test verifies that a sample shorter than the minimum supported size raises the expected SciPy validation warning.
2. Two Pandas4 deprecation warnings originate inside Pingouin's repeated-measures ANOVA implementation. They concern its use of the deprecated `inplace` argument in `DataFrame.dropna()`.
3. Four numerical divide-by-zero warnings originate inside Pingouin's linear regression implementation during regression tests. They are non-blocking, but should remain visible in test reports.
4. One skipped-correlation warning originates inside Pingouin. It documents the known difference between its Python Minimum Covariance Determinant implementation and the original Matlab implementation.
5. One Matplotlib deprecation warning originates inside Seaborn's boxplot implementation. It concerns Seaborn's use of the deprecated `vert` argument.

The first eight warnings are unchanged from the Phase 1.5 baseline. The ninth is a non-blocking Seaborn/Matplotlib deprecation warning. No dependency upgrade was undertaken merely to remove it.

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

### Phase 1.6: Optional Integration Reliability and Test Coverage. COMPLETE (recommended by P16-06 assessment, awaiting project-owner formal closure).

### Phase 1.6: Optional Integration Reliability and Test Coverage. COMPLETE and formally closed.

All six assignments, P16-01 through P16-06, have been implemented, validated, independently reviewed, and accepted. The final authoritative full-suite result was 652 passed, 9 warnings, in 18.46 seconds using Python 3.13.13 and pytest 8.4.2. The core profile passed 649 tests, and all three optional integration tests passed. `git diff --check` was clean.

Phase 1.6 completion assessment: ACCEPTED.
Phase 1.6 disposition: COMPLETE.

### Phase 1.7: Feature Roadmap Assessment

**Status: COMPLETE and ACCEPTED.**

**Objective**

Assess SiPy's existing capabilities and identify a coherent, evidence-based feature roadmap aligned with its long-term product vision.

**Accepted product vision**

SiPy is a personal computational research environment integrating:

- Python-based statistical analysis and computation.
- Data manipulation and management.
- R and Julia integration.
- Scientific visualisation.
- Jupyter workflows.
- Reproducible research.

Future development should prioritise coherent scientific workflows rather than accumulating features or turning SiPy into a general-purpose IDE.

**Assessment basis**

The assessment was conducted against the pushed `main` branch following Phase 1.6 closure. It inspected the application entry point, core libraries, workspace and execution logging, statistical functions, Data Wrangler, plotting, R and Julia wrappers, Jupyter kernel, plugin manager, dependency declarations, tests, and project documentation.

No source code or tests were changed as part of the assessment.

**Five capability pillars**

1. **Statistical computing:** A substantial foundation already exists. Future improvements should focus on analytical workflows, diagnostics, result organisation, and reporting rather than adding statistical methods merely to increase the function count.

2. **Data management:** A significant development opportunity. Data Wrangler provides core transformation operations, but configurable import/export, dataset profiling, schema and type inspection, missingness summaries, and clearer raw/processed data organisation would improve research workflows.

3. **Multi-language scientific computing:** Python, R, and Julia execution are supported, but cross-language exchange remains primarily file-based and text-oriented. Structured result and data exchange is a priority. The languages need not provide identical statistical functionality.

4. **Scientific visualisation:** The five existing plotting functions and Jupyter integration provide a useful foundation. Future improvements should address figure management, export, styling, and integration with analytical results.

5. **Reproducible research:** The largest strategic opportunity. Existing workspaces, scripts, execution history, and environment information should eventually be connected through a lightweight research-project structure and provenance model.

**Recommended feature roadmap**

The following work packages were identified and prioritised. They are recommendations from the assessment, not implementation authorisations.

| Assignment | Proposed scope | Priority |
|---|---|---|
| P17-01: Research Project Management and Provenance | Lightweight research-project structure, metadata, and relationships between data, scripts, workspaces, results, and execution records. | P1 |
| P17-02: Data Import, Export and Profiling | Configurable data import/export, schema inspection, missingness, uniqueness, duplicates, and descriptive profiling. | P1 |
| P17-03: Structured Cross-Language Results | Consistent structured data and result exchange between Python, R, and Julia. | P1 |
| P17-04: Research Reporting and Analytical Artefacts | Reproducible analytical tables, figures, summaries, and reports. | P2 |
| P17-05: Scientific Visualisation Enhancement | Improved figure export, styling, management, and integration with analytical workflows. | P2 |
| P17-06: Usability and Documentation | Improve discoverability, workflow guidance, and documentation for the integrated research environment. | P2 |

**Recommended sequence**

P17-01 should establish the research-project foundation before P17-02 through P17-05 are implemented. This provides a coherent structure for datasets, analysis scripts, workspaces, results, and provenance.

P17-06 can be scheduled alongside or after the relevant feature work.

**Technical housekeeping findings**

The assessment also identified matters that should receive separate disposition:

- `installation.py` remains a legacy environment manager with historical environment assumptions.
- `sipy.py` globally calls `warnings.filterwarnings("ignore")`. This should be reviewed because suppressing scientific, numerical, and deprecation warnings can hide useful diagnostics.
- `docs/dependency-management.md` records an outstanding R formula parsing failure in the complete portable functional script. This requires investigation before a future portable release; passing the Phase 1.6 pytest suite does not establish that the issue is resolved.
- `docs/dependency-management.md` refers to `sipy313` as the development environment, while the current development environment is Conda `sipy`. The documentation should be reconciled.

These findings are not silently treated as resolved by closing Phase 1.7. They require separate scoped work if the project owner decides to address them.

**Architectural boundaries**

Future feature development should preserve the following constraints:

- SiPy remains a trusted, single-user desktop research environment.
- Python remains mandatory; R and Julia remain optional integrations.
- Preserve existing `.sipy` script and workspace compatibility.
- Prefer mature libraries and incremental integration over reimplementation.
- Do not introduce a multi-user server, distributed architecture, or database server without explicit approval.
- Do not turn SiPy into a general-purpose IDE or attempt to replace JupyterLab, RStudio, or dedicated Julia environments.
- Do not introduce a workflow engine before the research-project model is established.
- Do not undertake a wholesale architectural rewrite or broad GUI redesign.
- Do not introduce AI features before the underlying data and results interfaces are structured.

**Phase 1.7 completion assessment**

All five capability pillars have been assessed. The principal gaps and opportunities have been identified, six proposals have been prioritised, and a recommended implementation sequence has been established.

The assessment is accepted by the project owner.

Phase 1.7 completion assessment: ACCEPTED.

Phase 1.7 disposition: READY FOR FEATURE DEVELOPMENT.

Phase 1.7 status: COMPLETE and formally closed.

**Governance**

Closing Phase 1.7 does not authorise implementation of any P17 assignment. The project owner must separately select and assign each implementation task. Do not begin P17-01 or another feature assignment merely because it appears in this roadmap.


## General Expectations

Prioritise correctness, reliability, maintainability, numerical accuracy, data integrity and backward compatibility.

Challenge incorrect assumptions respectfully.

Distinguish confirmed defects from speculative concerns.

Do not make unauthorised changes.