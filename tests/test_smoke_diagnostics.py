import importlib.util
import json
import subprocess
from pathlib import Path

import pytest


def smoke_module():
    path = Path(__file__).resolve().parents[1] / "scripts/smoke_frozen.py"
    spec = importlib.util.spec_from_file_location("smoke_diagnostics", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize("failure", ["storage", "launch", "timeout", "command"])
def test_frozen_diagnostics_never_echo_captured_data(monkeypatch, failure):
    module = smoke_module()
    marker = b"SYNTHETIC_SENSITIVE_CONTENT"

    def run(command, **options):
        assert options["timeout"] == 7
        if failure == "launch":
            raise FileNotFoundError(marker.decode())
        if failure == "timeout":
            raise subprocess.TimeoutExpired(command, 7, output=marker, stderr=marker)
        stderr = b"qqk: StorageSecurityError; " + marker if failure == "storage" else marker
        return subprocess.CompletedProcess(command, 2, marker, stderr)

    monkeypatch.setattr(module.subprocess, "run", run)
    with pytest.raises(module.SmokeFailure) as caught:
        module.checked_process("import", [marker.decode()], env={}, timeout=7)
    detail = json.loads(str(caught.value))
    assert detail["kind"] == failure
    assert marker.decode() not in str(caught.value)
    if failure == "storage":
        assert detail["error_type"] == "StorageSecurityError" and detail["exit_code"] == 2
