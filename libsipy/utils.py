'''!
libsipy (Utils): Utility Functions

Date created: 16th December 2025

License: GNU General Public License version 3 for academic or 
not-for-profit use only

SiPy package is free software: you can redistribute it and/or 
modify it under the terms of the GNU General Public License as 
published by the Free Software Foundation, either version 3 of the 
License, or (at your option) any later version.

This program is distributed in the hope that it will be useful,
but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
GNU General Public License for more details.

You should have received a copy of the GNU General Public License
along with this program. If not, see <http://www.gnu.org/licenses/>.
'''
import platform
import os
import shutil
import subprocess
import sys

def _is_executable_file(path):
    """Return True only for an existing, accessible executable file."""
    return bool(path) and os.path.isfile(path) and os.access(path, os.X_OK)


def find_executable(name):
    """Find an executable on PATH, returning None when unavailable."""
    try:
        candidate = shutil.which(name)
    except Exception:
        return None
    if _is_executable_file(candidate):
        return candidate
    return None


def _version_key(name):
    """Sort R installation directory names by numeric version components."""
    version = name[2:] if name.startswith("R-") else name
    parts = []
    for part in version.replace("-", ".").split("."):
        digits = "".join(character for character in part if character.isdigit())
        parts.append(int(digits) if digits else 0)
    return tuple(parts)


def find_R_executable():
    """Locate Rscript without making R mandatory.

    Discovery priority is preserved: bundled portable R on Windows, PATH,
    derivation from an R executable on PATH, then conventional installation
    locations.  Invalid or inaccessible candidates are skipped.
    """
    system = platform.system()
    if system == "Windows":
        portable_candidates = [
            os.path.abspath(os.path.join("portable_R", "bin", "Rscript.exe")),
            os.path.abspath(
                os.path.join(
                    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                    "portable_R",
                    "bin",
                    "Rscript.exe",
                )
            ),
        ]
        for candidate in portable_candidates:
            if _is_executable_file(candidate):
                return candidate

        candidate = find_executable("Rscript.exe")
        if candidate:
            return candidate

        r_cmd = shutil.which("R") or shutil.which("R.exe")
        if r_cmd:
            r_dir = os.path.dirname(os.path.dirname(r_cmd))
            candidate = os.path.join(r_dir, "bin", "Rscript.exe")
            if _is_executable_file(candidate):
                return candidate

        win_bases = [
            os.path.join(os.environ.get("ProgramFiles", ""), "R")
            if os.environ.get("ProgramFiles")
            else "",
            os.path.join(os.environ.get("ProgramFiles(x86)", ""), "R")
            if os.environ.get("ProgramFiles(x86)")
            else "",
            os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "R")
            if os.environ.get("LOCALAPPDATA")
            else "",
        ]
        for base in win_bases:
            if not base or not os.path.isdir(base):
                continue
            try:
                versions = [
                    entry
                    for entry in os.listdir(base)
                    if entry.startswith("R-")
                    and os.path.isdir(os.path.join(base, entry))
                ]
            except OSError:
                continue
            for version in sorted(versions, key=_version_key, reverse=True):
                candidate = os.path.join(base, version, "bin", "Rscript.exe")
                if _is_executable_file(candidate):
                    return candidate
        return None

    candidate = find_executable("Rscript")
    if candidate:
        return candidate

    r_cmd = shutil.which("R")
    if r_cmd:
        try:
            result = subprocess.run(
                [
                    r_cmd,
                    "--slave",
                    "-e",
                    'cat(file.path(R.home("bin"), "Rscript"))',
                ],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                shell=False,
            )
            if result.returncode == 0:
                candidate = result.stdout.strip().splitlines()
                if candidate and _is_executable_file(candidate[0].strip()):
                    return candidate[0].strip()
        except Exception:
            pass

    unix_paths = [
        "/usr/bin/Rscript",
        "/usr/local/bin/Rscript",
        "/opt/local/bin/Rscript",
        "/usr/lib/R/bin/Rscript",
        os.path.expanduser("~/Library/R/bin/Rscript"),
        "/Library/Frameworks/R.framework/Resources/bin/Rscript",
    ]
    for candidate in unix_paths:
        if _is_executable_file(candidate):
            return candidate
    return None


def find_julia_executable():
    """
    Attempts to locate the Julia executable across platforms.
    Returns the absolute path to julia, or None if not found.
    """
    system = platform.system()
    if system == "Windows":
        portable_candidates = [
            os.path.abspath(os.path.join("portable_julia", "bin", "julia.exe")),
            os.path.abspath(
                os.path.join(
                    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                    "portable_julia",
                    "bin",
                    "julia.exe",
                )
            ),
        ]
        for candidate in portable_candidates:
            if _is_executable_file(candidate):
                return candidate

        candidate = find_executable("julia.exe")
        if candidate:
            return candidate

        win_bases = [
            os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "Julia")
            if os.environ.get("LOCALAPPDATA")
            else "",
            os.path.join(os.environ.get("ProgramFiles", ""), "Julia")
            if os.environ.get("ProgramFiles")
            else "",
            os.path.join(os.environ.get("ProgramFiles(x86)", ""), "Julia")
            if os.environ.get("ProgramFiles(x86)")
            else "",
        ]
        for base in win_bases:
            if not base or not os.path.isdir(base):
                continue
            try:
                versions = [
                    entry
                    for entry in os.listdir(base)
                    if entry.lower().startswith("julia")
                    and os.path.isdir(os.path.join(base, entry))
                ]
            except OSError:
                continue
            for version in sorted(versions, key=_version_key, reverse=True):
                candidate = os.path.join(base, version, "bin", "julia.exe")
                if _is_executable_file(candidate):
                    return candidate
        return None

    candidate = find_executable("julia")
    if candidate:
        return candidate

    try:
        result = subprocess.run(
            ["julia", "--startup-file=no", "-e", "print(Sys.BINDIR)"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            shell=False,
        )
        if result.returncode == 0:
            bindir = result.stdout.strip().splitlines()
            if bindir:
                candidate = os.path.join(bindir[0].strip(), "julia")
                if _is_executable_file(candidate):
                    return candidate
    except Exception:
        pass

    unix_paths = [
        "/usr/bin/julia",
        "/usr/local/bin/julia",
        "/opt/julia/bin/julia",
        "/opt/local/bin/julia",
        "/Applications/Julia.app/Contents/Resources/julia/bin/julia",
        os.path.expanduser("~/bin/julia"),
    ]
    for candidate in unix_paths:
        if _is_executable_file(candidate):
            return candidate
    return None


def execute_python(script_path, kwargs=None, python_exe_path=sys.executable):
    """
    Execute an external Python script using subprocess.

    Parameters
    ----------
    script_path : str
        Path to the Python script to execute.
    kwargs : dict, optional
        Command-line arguments passed as --key value.
    python_exe_path : str, optional
        Path to Python executable. Defaults to current interpreter.

    Returns
    -------
    list
        Standard output split into lines.
    """
    python_exe_path = os.path.abspath(python_exe_path)
    script_path = os.path.abspath(script_path)
    if not os.path.exists(python_exe_path):
        raise FileNotFoundError(f"Python executable not found: {python_exe_path}")
    if not os.path.exists(script_path):
        raise FileNotFoundError(f"Python script not found: {script_path}")
    command = [python_exe_path, script_path]
    if kwargs:
        for key, value in kwargs.items():
            command.append(f"--{key}")
            command.append(str(value))
    try:
        print(f"Command to run: {' '.join(command)}")
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            check=True
        )
    except subprocess.CalledProcessError as e:
        print(f"Error running Python script:")
        if e.stdout:
            print(f"STDOUT:\n{e.stdout}")
        if e.stderr:
            print(f"STDERR:\n{e.stderr}")
        print(f"Return code: {e.returncode}")
        raise
    return result.stdout.strip().split("\n")

def execute_shell(command):
    """
    Execute a shell command as a single string.

    Parameters
    ----------
    command : str
        Shell command to execute (pipes, redirection, globbing allowed).
        Example: dir /p | findstr "sipy*"

    Returns
    -------
    list
        Standard output split into lines.
    """
    try:
        print(f"Command to run: {command}")
        result = subprocess.run(
            command,
            shell=True,
            capture_output=True,
            check=True,
            cwd=None,
            env=None,
            text=True
        )
    except subprocess.CalledProcessError as e:
        print(f"Error running command:")
        if e.stdout:
            print(f"STDOUT:\n{e.stdout}")
        if e.stderr:
            print(f"STDERR:\n{e.stderr}")
        print(f"Return code: {e.returncode}")
        raise
    return result.stdout.strip().split("\n")
