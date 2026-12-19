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
requirements. The optional declarations cover:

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

Exact package versions and reproducible environment locks will be established
in subsequent assignments after the direct declarations are reviewed. No
runtime compatibility claim or lock is implied by these unpinned declarations.

`installation.py` has not yet been redesigned to consume these declarations or
to target the development and deployment interpreters explicitly. Do not treat
it as an implementation of the dependency workflow described here.
