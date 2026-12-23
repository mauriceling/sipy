import pytest

from libsipy import r_wrap
from libsipy.utils import find_R_executable


RSCRIPT = find_R_executable()


@pytest.mark.skipif(RSCRIPT is None, reason="Rscript is not installed")
def test_real_rscript_executes_minimal_script(tmp_path):
    script = tmp_path / "minimal.R"
    script.write_text('cat("sipy-r-ok\\n")\n', encoding="utf-8")

    assert r_wrap.execute(str(script), {}, RSCRIPT) == ["sipy-r-ok"]
