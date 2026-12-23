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
3. Preserve existing .sipy script compatibility.
4. JSON and INI workspace formats must remain functionally equivalent.
5. Plugins are trusted local Python extensions.
6. Jupyter supports trusted local execution.
7. No multi-user server or distributed architecture.
8. Avoid unnecessary dependencies.
9. Prefer incremental improvements over wholesale rewrites.

Current architecture decisions:

- Keep the application as a modular monolith for a trusted, single-user desktop.
- Use Python as the required implementation language; R and Julia remain optional integrations.
- Preserve `.sipy` script compatibility and equivalent JSON and INI workspace behavior.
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

Every coding agent and technical architect, including Colin, must update
`AGENTS.md` whenever an approved change materially affects project architecture,
development workflow, repository conventions, testing requirements, project
status, or other standing development instructions. This applies to all agents
working on SiPy, not only Codex. Include required `AGENTS.md` updates in the
relevant assignment or implementation completion process. Keep task-specific
instructions out of this project-wide document unless they establish a
standing rule.

Whenever an approved change creates, removes, or materially changes the
responsibility of a maintained file or directory covered by `file_listing.md`,
the responsible coding agent or technical architect must update
`file_listing.md` in the same change. This applies to Codex, Colin, and all
other agents working on SiPy.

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
10. Report results and limitations.

For small, explicitly authorised fixes, proceed after inspection.

For approved changes, update this document when the change materially affects
any standing guidance listed under Governance Documentation. Do not request
approval again for work already authorized in the current assignment.

## Testing

The full regression command is:

python -m pytest --disable-warnings --basetemp .pytest-temp

Supported interpreter for the current development cycle: Python 3.13.13.

- Conda `sipy313` is the development reference during migration.
- Bundled `portable_python` is the deployment reference.
- Python 3.14 is no longer a supported target for this cycle.
- Evaluate future Python versions during future release preparation.

Authoritative direct dependency declarations are `requirements-runtime.txt`,
`requirements-dev.txt`, `requirements-gui.txt`, `requirements-jupyter.txt`, and
`requirements-optional.txt`. Existing Conda and pip environment snapshots are
not authoritative dependency declarations. Generated exact-version locks are
maintained in `requirements-dev.lock` and `requirements-portable.lock`; the
portable feature input is `requirements-portable.in`. The runtime declaration
includes `mpmath` for Pingouin's one-sided correlation path. See
`docs/dependency-management.md` for lock generation and validation details.

Always report actual test results.

Never claim tests passed unless they were executed.

Last verified full development regression: 361 passed in each of `sipy313` and
`sipy313-lockcheck` (Python 3.13.13), with 10 warnings in each. The bundled
`portable_python` deployment environment does not include pytest; do not add
development test tooling to it as part of runtime alignment.

Reproducible Windows x86-64 CPython 3.13.13 dependency locks are maintained in
`requirements-dev.lock` and `requirements-portable.lock`. They are generated
with pip-tools 7.7.0; keep pip-tools in a separate tooling environment. The
bundled `portable_python` matches all 126 packages in `requirements-portable.lock`
and passes the `compute_effsize.sipy` and `correlate.sipy` checks. It does not
include pytest. The complete functional script suite remains unverified and
has a known R integration failure in the lock-aligned disposable environment;
do not claim full portable functional validation. See
`docs/dependency-management.md` for dependency and validation details.

## Current Project Status

Phase 0: Pytest foundation. COMPLETE.

Phase 1.1: Workspace persistence. COMPLETE.

Phase 1.2: Interpreter reliability. PARTIALLY COMPLETE.

Phase 1.3: Script execution reliability. COMPLETE.

MUSE-04: Nested execution history and command ID allocation. COMPLETE.
MUSE-05: Script error propagation and recovery. COMPLETE.
MUSE-06: Script return-value semantics. COMPLETE.
MUSE-07: File encoding and argument validation. COMPLETE.

Verification:
- Python 3.13.13 development environment.
- Script integration tests: 70 passed.
- Full regression suite: 435 passed, 10 warnings.
- Latest verified implementation commit:
  8d48e1258366a9cf760f1176f364d77094cbcc68

Phase 1.3 completion assessment: ACCEPTED.

Phase 1.4: Data Wrangler correctness and API consistency. PARTIALLY COMPLETE.

Assignment 1.4.1 is implemented: `df_extract()` supports list and DataFrame
return modes with explicit argument validation; `df_pivot()` supports
multiple pivot and value columns while preserving sequential occurrence
behaviour and the single-column output structure; cross joins use Pandas'
native cross join so existing `_cross_key` columns are preserved; and the
mutation/copying contracts and error behaviour of the Data Wrangler functions
are documented and regression-tested. Authoritative focused and full-suite
validation in the Python 3.13.13 development environment remains pending.

Phase 1.5: NOT STARTED.

Current repository baseline for this status: `5a2eb9f`.

Do not infer authorization for unfinished phases from this status. Wait for the
project owner to provide the relevant assignment.

## General Expectations

Prioritise correctness, reliability, maintainability, numerical accuracy, data integrity and backward compatibility.

Challenge incorrect assumptions respectfully.

Distinguish confirmed defects from speculative concerns.

Do not make unauthorised changes.
