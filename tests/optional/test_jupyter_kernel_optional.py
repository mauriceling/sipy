"""Optional real-kernel integration test.

Launches an actual SiPy kernel process through jupyter_client using an
temporary kernelspec (no installed kernelspec is read or modified)
and a temporary working directory. Skips clearly when the Jupyter
dependencies or sipy.py are unavailable. No network access and no
package installation are performed.
"""
import json
import os
import sys
from pathlib import Path

import pytest

pytest.importorskip("ipykernel", reason="ipykernel is not installed")
jupyter_client = pytest.importorskip(
    "jupyter_client", reason="jupyter_client is not installed")

REPO_ROOT = Path(__file__).resolve().parents[2]
SIPY_PY = REPO_ROOT / "sipy.py"
KERNEL_PACKAGE_DIR = REPO_ROOT / "sipy_kernel"

pytestmark = pytest.mark.skipif(
    not SIPY_PY.is_file() or not KERNEL_PACKAGE_DIR.is_dir(),
    reason="sipy.py or the sipy_kernel package is unavailable",
)


def _execute(client, code, timeout=60):
    msg_id = client.execute(code)
    outputs = []
    while True:
        msg = client.get_iopub_msg(timeout=timeout)
        if msg["parent_header"].get("msg_id") != msg_id:
            continue
        msg_type = msg["msg_type"]
        if msg_type == "stream":
            outputs.append(msg["content"].get("text", ""))
        elif msg_type == "display_data":
            outputs.extend(
                str(value)
                for value in msg["content"].get("data", {}).values())
        elif msg_type == "error":
            outputs.append(msg["content"].get("evalue", ""))
        elif msg_type == "status" and \
                msg["content"].get("execution_state") == "idle":
            break
    # Match the shell reply to this request: earlier replies (e.g. from
    # wait_for_ready) may still be queued on the shell channel, and
    # reading the first queued reply would report a previous status.
    while True:
        reply = client.get_shell_msg(timeout=timeout)
        if reply["parent_header"].get("msg_id") == msg_id:
            return reply["content"], "".join(outputs)


def test_real_sipy_kernel_end_to_end(tmp_path, monkeypatch):
    from jupyter_client import KernelManager

    env = os.environ.copy()
    env["SIPY_PY"] = str(SIPY_PY)
    env["SIPY_KERNEL_LOG_FILE"] = str(tmp_path / "sipy-kernel.log")
    # Pin the keyword filter on: the error-path assertion below must not
    # depend on SIPY_SECURITY_ENABLED in the ambient environment.
    env["SIPY_SECURITY_ENABLED"] = "true"
    pythonpath = [str(KERNEL_PACKAGE_DIR), str(REPO_ROOT)]
    if env.get("PYTHONPATH"):
        pythonpath.append(env["PYTHONPATH"])
    env["PYTHONPATH"] = os.pathsep.join(pythonpath)

    # KernelManager has no kernel_cmd trait; passing one is silently
    # ignored and launches the default Python kernel instead. Use a
    # temporary kernelspec discovered through JUPYTER_PATH so the SiPy
    # kernel is launched without touching any installed kernelspec.
    spec_dir = tmp_path / "kernels" / "sipy-p16-04-test"
    spec_dir.mkdir(parents=True)
    (spec_dir / "kernel.json").write_text(json.dumps({
        "argv": [sys.executable, "-m", "kernel",
                 "-f", "{connection_file}"],
        "display_name": "SiPy (P16-04 test)",
        "language": "sipy",
        "env": {
            "SIPY_PY": env["SIPY_PY"],
            "SIPY_KERNEL_LOG_FILE": env["SIPY_KERNEL_LOG_FILE"],
            "SIPY_SECURITY_ENABLED": env["SIPY_SECURITY_ENABLED"],
            "PYTHONPATH": env["PYTHONPATH"],
        },
    }), encoding="utf-8")
    monkeypatch.setenv("JUPYTER_PATH", str(tmp_path))

    manager = KernelManager(kernel_name="sipy-p16-04-test")
    manager.start_kernel(cwd=str(REPO_ROOT), env=env)
    client = manager.client()
    try:
        client.start_channels()
        client.wait_for_ready(timeout=60)

        reply, output = _execute(client, "session.get_timeout")
        assert reply["status"] == "ok"
        assert "timeout" in output.lower()

        # Enable the keyword filter explicitly in the kernel process so
        # the error path does not depend on how the kernel was launched
        # or which environment it inherited.
        reply, output = _execute(client, "session.set_security=true")
        assert reply["status"] == "ok"
        reply, output = _execute(client, "session.get_security")
        assert reply["status"] == "ok"
        assert "true" in output.lower(), output

        reply, output = _execute(client, "import os")
        assert reply["status"] == "error", output
        assert ("keyword filter" in output.lower()
                or "security" in output.lower()), output
    finally:
        try:
            client.stop_channels()
        finally:
            manager.shutdown_kernel(now=True)
    assert not manager.is_alive()
