import pytest

import sipy as sipy_module
from sipy import SiPy_Shell


def create_shell(tmp_path, monkeypatch, julia_exe, rscript_exe):
    (tmp_path / "sipy_plugins").mkdir()
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        sipy_module.libsipy.utils,
        "find_julia_executable",
        lambda: julia_exe,
    )
    monkeypatch.setattr(
        sipy_module.libsipy.utils,
        "find_R_executable",
        lambda: rscript_exe,
    )
    return SiPy_Shell()


@pytest.mark.parametrize(
    ("julia_location", "rscript_location", "julia_mode", "rscript_mode"),
    [
        (None, "external", "unavailable", "external"),
        ("external", None, "external", "unavailable"),
        (None, None, "unavailable", "unavailable"),
        ("embedded", "embedded", "embedded", "embedded"),
        ("external", "external", "external", "external"),
    ],
)
def test_optional_runtime_startup_modes(
    tmp_path,
    monkeypatch,
    julia_location,
    rscript_location,
    julia_mode,
    rscript_mode,
):
    def executable(location, name):
        if location is None:
            return None
        if location == "embedded":
            return str(tmp_path / "portable" / "bin" / name)
        return str(tmp_path.parent / "external-runtimes" / name)

    julia_exe = executable(julia_location, "julia.exe")
    rscript_exe = executable(rscript_location, "Rscript.exe")

    shell = create_shell(tmp_path, monkeypatch, julia_exe, rscript_exe)

    assert shell.environment["julia_exe"] == julia_exe
    assert shell.environment["julia_mode"] == julia_mode
    assert shell.environment["rscript_exe"] == rscript_exe
    assert shell.environment["rscript_mode"] == rscript_mode
