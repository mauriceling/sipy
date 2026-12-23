# Statistics in Python (SiPy): Python-Based Statistical Graphical User Interface for R/Python

[![SWH](https://archive.softwareheritage.org/badge/origin/https://github.com/mauriceling/sipy/)](https://archive.softwareheritage.org/browse/origin/directory/?origin_url=https://github.com/mauriceling/sipy/)

Back in 2012 when I was teaching a graduate course of Statistical Methods in the [Department of Mathematics & Statistics](https://www.sdstate.edu/mathematics-statistics) of [South Dakota State University (USA)](https://www.sdstate.edu/), I found the world of statistical tools / applications to be a problem. I remembered having a conversation with Runan during lunch one day that if I plotted the statistical tools that I knew on the heuristic axes of cost and difficulty, I would get something like this:

![common statistical tools](https://github.com/mauriceling/sipy/blob/main/manuscript/common_statistical_tools.jpg)

What students and researchers really need is something cheap (free will be the best) and easy to use but this is not available. This is expected as such a tool does not make business sense if it is to be a product. However, it makes educational sense. Hence, the only way that I can see forward is that such a tool comes from educators. This also means that such a tool cannot be "from scratch" but has to build largely on existing tools.

My first attempt was [TAPPS](https://github.com/mauriceling/tapps) but it did not turn out well as I tried too hard "from scratch".

Hence, this is my second and probably final attempt - Statistics in Python (SiPy): Python-Based Statistical Graphical User Interface for R/Python; built on the lessons learnt from [TAPPS](https://github.com/mauriceling/tapps). In SiPy, I attempt to build a click-and-use graphical user interface that is characteristic of "easy to use" tools; such as, Excel and Minitab; for the statistical tools already available within R, and Python / Pandas / SciPy. This was the conclusion of the very conversation with Runan a decade ago.

Hopefully, I get it right this time.

## Script includes

Use `@include path.sipy` to insert another script during execution or merge.
Relative include paths are resolved from the directory of the script containing
the directive. If the path is not found there, SiPy checks the directory of the
top-level script for compatibility with existing scripts. When both locations
contain a matching file, the including script's directory takes precedence.
Nested includes follow the same rule. Repeated includes are allowed, while
self-includes and circular include chains produce an error before any commands
from the script are executed.

`script execute` expands includes and executes commands in order. `script merge`
expands includes and keeps the script boundary markers without executing
commands. `script read` returns only the requested file's stripped lines and
does not expand includes.

## Workspace persistence

SiPy saves workspaces in JSON or INI version 2.0. Both formats preserve the
same workspace state, including the command count, environment settings,
history, results, timestamps, and supported data values. JSON stores the
workspace as a structured document. INI stores the same typed data in named
sections.

Save a workspace with `environment save`. This uses the default name
`workspace` and the default format `ini`, producing `workspace.SEnvI` in the
current working directory. Supply a base name and format to choose another
destination or JSON output:

```text
environment save name=analysis format=ini
environment save name=analysis format=json
```

Load a workspace by giving its path. Loading defaults to INI. Select JSON with
the `format` argument:

```text
environment load path=analysis.SEnvI
environment load path=analysis.SEnvJ format=json
```

Quote a path or name that contains spaces. Both single and double quotes are
accepted, and the surrounding quotes are removed before the value reaches the
command. Windows backslashes are preserved:

```text
environment save name="C:\My Documents\analysis" format=json
environment load path='C:\My Documents\analysis.SEnvJ' format=json
```

Keyword values are split at their first `=`; any later `=` characters remain
part of the value. Unquoted commands retain their existing syntax.

To convert formats, load the source workspace and save it in the target
format. Loading legacy version 1.0 JSON and INI workspaces is supported. Save
them after loading to write version 2.0 files.

Workspace values include common Python scalars, lists, tuples and dictionaries,
NumPy scalars and arrays, Pandas Series, DataFrames and indexes, and supported
date, time and timezone values. Arbitrary Python objects and specialised
NumPy object, structured, masked or subarray values are not supported.

## Data import, export and profiling

SiPy reads CSV/TSV, JSON and XLSX (openpyxl optional) with validated
options, writes CSV/TSV, JSON and XLSX with overwrite protection, and
profiles DataFrames (schema, missingness, uniqueness, duplicates,
descriptive summaries):

```text
read csv patients from data/patients.csv delimiter=; parse_dates=visit_date
write patients excel results.xlsx sheet=Results overwrite=true
profile patients
profile duplicates patients columns=id keep=first
```

See `docs/data_management.md` for options, metric definitions and
limitations (legacy XLS unsupported; Excel range selection deferred).
