import pytest

from libsipy import julia_wrap
from libsipy.utils import find_julia_executable


JULIA = find_julia_executable()


@pytest.mark.skipif(JULIA is None, reason="Julia is not installed")
def test_real_julia_executes_minimal_script(tmp_path):
    script = tmp_path / "minimal.jl"
    script.write_text('println("sipy-julia-ok")\n', encoding="utf-8")

    assert julia_wrap.execute(str(script), {}, JULIA) == ["sipy-julia-ok"]
