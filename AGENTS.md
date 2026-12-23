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

Latest full-suite result:

- Tests collected: 477
- Passed: 477
- Failed: 0
- Warnings: 9

The project owner reported this 477 passed, 9 warnings baseline after the Phase 1.4 closure cleanup. The earlier Assignment 1.4.1 result was 477 passed, 12 warnings in 6.76 seconds; the three-warning reduction followed removal of deprecated `DataFrame.drop(..., inplace=False)` occurrences from `df_remove()`.

The latest verified implementation commit before Phase 1.5 is:

`a8a6ddbb16f9bbe36f86209e44b694e5a61d6307`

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

Phase 1.5: Statistical Function Validation. IMPLEMENTED, AWAITING AUTHORITATIVE VALIDATION AND REVIEW.

Assignment 1.5.0 assessed all 47 functions in `libsipy/base.py` and reported READY FOR IMPLEMENTATION. The project owner authorised implementation on 2026-12-23.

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

Files changed:

- `libsipy/base.py`
- `sipy.py`
- `tests/unit/test_descriptive_statistics.py`
- `requirements-runtime.txt`
- `AGENTS.md`

Authoritative Python 3.13.13 validation, Colin's review, commit, and push remain outstanding. Do not mark Phase 1.5 complete until the project owner accepts the validated implementation.

Do not infer authorization for unfinished phases from this status. Wait for the project owner to provide the relevant assignment.

## General Expectations

Prioritise correctness, reliability, maintainability, numerical accuracy, data integrity and backward compatibility.

Challenge incorrect assumptions respectfully.

Distinguish confirmed defects from speculative concerns.

Do not make unauthorised changes.
