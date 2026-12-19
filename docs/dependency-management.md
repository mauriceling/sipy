# SiPy Dependency Management

## Python policy and environment roles

Python 3.13.13 is the sole supported interpreter for the current development
cycle. The Conda environment `sipy313` is the development reference during
migration. The bundled `portable_python` distribution is the deployment
reference. Python 3.14 is not a supported target for this cycle; future Python
versions will be evaluated during release preparation.

The development and deployment environments are intended to use the same SiPy
runtime dependency set. The development environment adds test tooling, while
GUI, Jupyter, and other optional features add their own dependencies.

## Requirements declarations

These files declare direct dependencies and feature groups. They are not
environment snapshots or exact-version locks. Core runtime dependencies are
declared once in `requirements-runtime.txt`; the other feature files include
that declaration with `-r requirements-runtime.txt`.

| File | Intended use |
| --- | --- |
| `requirements-runtime.txt` | Core SiPy runtime dependencies required by the current eager-import architecture. |
| `requirements-dev.txt` | Core runtime plus pytest for development and testing. |
| `requirements-gui.txt` | Core runtime plus FreeSimpleGUI for the desktop GUI. |
| `requirements-jupyter.txt` | Core runtime plus IPython, ipykernel, jupyter_client, and JupyterLab for the complete Jupyter integration. |
| `requirements-optional.txt` | Core runtime plus Openpyxl, Fitter, Requests, and Pytz for optional features and legacy workspace compatibility. |

The `sipy_kernel/pyproject.toml` metadata describes the independently
installable kernel package and declares its direct requirements, `ipykernel`
and `jupyter_client`. The root `requirements-jupyter.txt` describes SiPy's
complete Jupyter integration, including the runtime and JupyterLab launcher.
The overlap is intentional and has no version pins that could conflict.

## Direct and transitive dependencies

A direct dependency is imported by SiPy production code or is explicitly
required by one of the declared optional features. A transitive dependency is
installed to satisfy another package's metadata and should not be listed as a
direct SiPy dependency unless SiPy itself independently imports or requires
it. For example, Scikit-learn and Statsmodels are not direct SiPy imports;
Pingouin's requirements can bring them in.

The current architecture eagerly imports statistics and plotting modules, so
NumPy, Pandas, SciPy, Pingouin, Matplotlib, and Seaborn are core runtime
requirements. `mpmath` is also a direct runtime requirement for SiPy's
one-sided correlation command: the `correlate distance` path calls
`pingouin.corr(..., alternative="greater")`, which reaches Pingouin's
one-sided Bayesian Pearson calculation. That calculation requires mpmath.
SiPy does not import mpmath itself, and bare Pingouin does not declare it as a
normal dependency. Pingouin 0.5.5 lists mpmath only in its `test` extra; the
installed 0.6.1 release lists it in an `extras` extra. Those extras are not
selected by the current direct declaration, so SiPy declares mpmath directly
to make this supported command available without pulling test tooling.

The optional declarations cover:

- GUI: FreeSimpleGUI.
- Jupyter: IPython, ipykernel, jupyter_client, and JupyterLab.
- Spreadsheet reads and writes: Openpyxl.
- Distribution fitting: Fitter.
- Quote and joke plugins: Requests.
- Restoration of legacy pytz timezone data: Pytz.

## Declarations, snapshots, and locks

The requirements files in this directory express maintained dependency intent.
The existing `conda_sipy_environment.txt` and `pip_sipy_environment.txt` are
environment snapshots; they include resolved packages and are not authoritative
direct dependency declarations. The untracked `requirements-sipy.txt` and
`requirements-sipy313.txt` files, when present, are also pip inventory snapshots
and do not replace the declarations above.

## Reproducible locks

`requirements-dev.lock` and `requirements-portable.lock` are generated,
hash-checked locks for Windows x86-64 with CPython 3.13.13. Both lock files
pin the same six core runtime packages to the same versions. The development
lock adds pytest and its dependencies. The portable lock adds the GUI, full
Jupyter, and optional feature groups, and does not include pytest.
`requirements-portable.in` combines those three feature declarations. The
locks enumerate transitive dependencies as well as direct requirements and
must be installed with pip's `--require-hashes` option.

The locks were generated with pip-tools 7.7.0 from a tooling environment using
CPython 3.13.13. The bundled portable runtime and the `sipy313` Conda
environment both use CPython 3.13.13 on Windows x86-64. Keep pip-tools in the
separate tooling environment; it is not a SiPy runtime or portable dependency.

Pingouin is pinned to 0.5.5 in these locks because SiPy currently calls
`pingouin.compute_effsize(..., eftype="eta-square")`. The newer installed
versions 0.6.1 and 0.7.0 reject that spelling, while 0.5.5 accepts it. This is
a compatibility constraint in the generated locks; the direct dependency
declaration remains unpinned. Revisit the pin if SiPy's call or the supported
Pingouin API changes.

From the repository root, with pip-tools 7.7.0 available in the tooling
environment running CPython 3.13.13, regenerate the locks with:

```powershell
pip-compile --resolver=backtracking --generate-hashes --strip-extras --upgrade-package "pingouin==0.5.5" --output-file=requirements-dev.lock requirements-dev.txt
pip-compile --resolver=backtracking --generate-hashes --strip-extras --upgrade-package "pingouin==0.5.5" --constraint requirements-dev.lock --output-file=requirements-portable.lock requirements-portable.in
```

The development lock is compiled first so the portable lock can use it as a
constraint: shared packages therefore stay version-aligned, while the
portable lock resolves only packages required by its feature groups. These
commands preserve existing locked versions and resolve newly declared
requirements; they do not request a blanket upgrade. The generated lock
headers show pip-tools' normalized command and may omit resolver and
`--upgrade-package` options from the invocation above. Both commands were
rerun with output directed to temporary files; their dependency sections
matched the committed lock files exactly before the `mpmath` addition. No
package selection changed except the addition of `mpmath==1.4.1` and its
hashes. Review the diff and verify both lock files with
`python -m pip install --dry-run --require-hashes -r <lock-file>` using the
corresponding target interpreter. Run `python -m pip check` in both target
environments and run the test suite in the development environment after
regeneration. To inspect parity for the six shared runtime packages from
PowerShell, run:

```powershell
Select-String -Path requirements-dev.lock,requirements-portable.lock -Pattern '^(numpy|pandas|scipy|pingouin|matplotlib|seaborn)=='
```

Confirm that each package has the same pinned version in both files.
Regenerate both locks whenever a direct declaration changes or the supported
Python/platform target or compatibility constraints change.

## Portable validation findings

The portable lock was hash-installed into a disposable Windows CPython
3.13.13 environment; the existing bundled runtime was not modified. Pingouin
0.5.5 was installed, and its `eta-square` operation succeeded. With the
previous lock, the complete functional script stopped at `correlate distance`
because mpmath was absent. The updated lock includes mpmath, resolving that
dependency failure.

The complete functional script still does not pass. In the disposable
environment using the updated lock, execution advanced past the correlation
commands but failed at command 167 while invoking
`example_scripts/r_lm.R`; the R subprocess returned exit status 1 with an R
formula parsing error (`invalid formula "yN": not a call`). The parsed command
passed the formula as `yN ~ x1 + ...`, which the current script invocation
split into separate arguments. No application source or R integration changes
were made. Dependency installation and `pip check` are therefore verified,
but the portable application is not fully validated until that functional
script failure is investigated separately.

## `sipy313` lock alignment status

An isolated Conda clone, `sipy313-lockcheck`, was created from `sipy313` with:

```powershell
conda create --name sipy313-lockcheck --clone sipy313 --yes
```

The clone retained the original development packages. The portable and
development locks were installed in sequence with hash verification:

```powershell
python -m pip install --require-hashes -r requirements-portable.lock
python -m pip install --require-hashes -r requirements-dev.lock
```

The clone used Windows x86-64 CPython 3.13.13. All packages from both locks
were present at their pinned versions, and `pip check` found no broken
requirements. The full pytest suite did not pass: **352 passed, 1 failed, 11
warnings**. `test_shapiro_wilk_known_and_constant_cases` failed because the locked
SciPy 1.18.1 returns `(NaN, NaN)` for constant input `[5, 5, 5, 5, 5]`, while
the test expects `(1.0, 1.0)`. A direct comparison confirmed that the current
`sipy313` SciPy 1.16.3 returns `(1.0, 1.0)` for the same input. SiPy's
`shapiroWilkNormalityTest` forwards the input directly to `scipy.stats.shapiro`.

Because clone validation failed, no lock installation was applied to the
original `sipy313`. Its package inventory remained unchanged: it still has
SciPy 1.16.3 and Pingouin 0.7.0, and it lacks nine packages from the portable
lock, including mpmath. Therefore `sipy313` does not currently match the
portable dependency set. Do not align the original environment until the
SciPy constant-input behavior is resolved through an explicitly authorized
change. The R integration failure described above also remains outstanding.

The locks are exact generated artifacts, not editable dependency declarations.
The existing `conda_sipy_environment.txt` and `pip_sipy_environment.txt` are
historical environment snapshots; the untracked `requirements-sipy.txt` and
`requirements-sipy313.txt`, when present, are also inventory snapshots. None
of these replaces the declarations or generated locks above.

`installation.py` has not yet been redesigned to consume these declarations or
to target the development and deployment interpreters explicitly. Do not treat
it as an implementation of the dependency workflow described here.
