"""Run the acceptance entry point against synthetic inputs, never actual installers."""

import hashlib
import json
import os
import subprocess
from pathlib import Path

import pytest


@pytest.mark.skipif(os.name != "nt", reason="Windows PowerShell acceptance guard")
@pytest.mark.parametrize("scenario", ["bad_hash", "skip_hash", "existing_work_root"])
def test_acceptance_stops_before_install_or_delete(tmp_path, scenario):
    script = Path(__file__).resolve().parents[1] / "scripts/windows_acceptance.ps1"
    setup, agent = tmp_path / "synthetic-setup.exe", tmp_path / "synthetic-agent.zip"
    setup.write_bytes(b"synthetic input; must never execute")
    agent.write_bytes(b"synthetic input; must never extract")
    manifest = tmp_path / "SHA256SUMS.txt"
    manifest.write_text(
        "0" * 64
        + "  "
        + setup.name
        + "\n"
        + hashlib.sha256(agent.read_bytes()).hexdigest()
        + "  "
        + agent.name
        + "\n",
        encoding="utf-8",
    )
    work = tmp_path / "new-work"
    if scenario == "existing_work_root":
        work.mkdir()
        (work / "keep.txt").write_bytes(b"synthetic user data")
    args = [
        str(Path(os.environ["SYSTEMROOT"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"),
        "-NoProfile",
        "-ExecutionPolicy",
        "RemoteSigned",
        "-File",
        str(script),
        "-SetupExe",
        str(setup),
        "-AgentZip",
        str(agent),
        "-WorkRoot",
        str(work),
        "-KeepWorkingDirectory",
    ]
    if scenario == "skip_hash":
        args.append("-SkipSha256")
    completed = subprocess.run(args, capture_output=True, timeout=30, check=False)  # noqa: S603
    assert completed.returncode != 0
    assert b"WINDOWS ACCEPTANCE PASSED" not in completed.stdout
    assert not (work / "agent").exists()
    assert not (work / "program").exists()
    if scenario == "existing_work_root":
        assert (work / "keep.txt").read_bytes() == b"synthetic user data"
        assert not (work / "acceptance-results.json").exists()
    else:
        result = json.loads((work / "acceptance-results.json").read_text(encoding="utf-8-sig"))
        assert result["stopped_reason"] == "integrity_not_verified"
        assert result["failed"] == 1 and result["passed"] == 0
        if scenario == "bad_hash":
            assert "SHA256 不匹配" in result["results"][0]["Detail"]


@pytest.mark.skipif(os.name != "nt", reason="Windows PowerShell acceptance guard")
@pytest.mark.parametrize(
    "failure", ["return -1073741502", "return 124", "throw 'synthetic launch failure'"]
)
def test_exe_failure_cannot_report_dependent_cross_upgrade_success(tmp_path, failure):
    source = (Path(__file__).resolve().parents[1] / "scripts/windows_acceptance.ps1").read_text(
        encoding="utf-8-sig"
    )
    fragment = source[
        source.index("try {\n    $exeCode = Invoke-SetupProcess") : source.index("$beforeZip =")
    ]
    harness = tmp_path / "controlled-launch-failure.ps1"
    harness.write_text(
        "function Invoke-SetupProcess { " + failure + " }\n"
        "function Add-Result { }\n"
        "function Stop-Acceptance([string]$Reason) { Write-Output $Reason; exit 1 }\n"
        "$SetupExe='synthetic'; $setupArgs=@(); $profile='absent-synthetic-profile'; $beforeExe=''\n"
        + fragment
        + "\nWrite-Output 'DEPENDENT_PHASE_EXECUTED'\n",
        encoding="utf-8-sig",
    )
    completed = subprocess.run(  # noqa: S603 -- controlled failure fragment, no installer is executed
        [
            str(Path(os.environ["SYSTEMROOT"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"),
            "-NoProfile",
            "-ExecutionPolicy",
            "RemoteSigned",
            "-File",
            str(harness),
        ],
        capture_output=True,
        timeout=30,
        check=False,
    )
    assert completed.returncode == 1
    expected_reason = b"exe_launch_failed" if failure.startswith("throw") else b"exe_update_failed"
    assert expected_reason in completed.stdout
    assert b"DEPENDENT_PHASE_EXECUTED" not in completed.stdout


@pytest.mark.skipif(os.name != "nt", reason="Windows PowerShell acceptance guard")
@pytest.mark.parametrize("hang", [False, True])
def test_setup_process_has_real_timeout_and_preserves_exit_code(tmp_path, hang):
    """Exercise the actual helper using a synthetic child, never an installer."""
    source = (Path(__file__).resolve().parents[1] / "scripts/windows_acceptance.ps1").read_text(
        encoding="utf-8-sig"
    )
    function = source[
        source.index("function Invoke-SetupProcess(") : source.index("function Get-FileDigest(")
    ]
    powershell = Path(os.environ["SYSTEMROOT"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    child = tmp_path / "synthetic child.ps1"
    child.write_text(
        "$PID | Set-Content -LiteralPath $args[0]\n"
        + ("Start-Sleep -Seconds 30\n" if hang else "exit 7\n"),
        encoding="utf-8-sig",
    )
    harness = tmp_path / "timeout-harness.ps1"
    harness.write_text(
        "param([string]$Child, [string]$PidFile, [string]$ResultFile)\n"
        "$ErrorActionPreference='Stop'\n"
        + function
        + "\n$watch=[Diagnostics.Stopwatch]::StartNew()\n"
        "$code=Invoke-SetupProcess (Join-Path $env:SystemRoot 'System32/WindowsPowerShell/v1.0/powershell.exe') "
        "@('-NoProfile','-ExecutionPolicy','RemoteSigned','-File',$Child,$PidFile) 3\n"
        "$alive=$false\n"
        "if (Test-Path -LiteralPath $PidFile) {\n"
        "  $childId=[int](Get-Content -LiteralPath $PidFile)\n"
        "  $alive=$null -ne (Get-Process -Id $childId -ErrorAction SilentlyContinue)\n"
        "}\n"
        "@{code=$code; elapsed=$watch.Elapsed.TotalSeconds; child_alive=$alive} | ConvertTo-Json | "
        "Set-Content -LiteralPath $ResultFile -Encoding UTF8\n",
        encoding="utf-8-sig",
    )
    result = tmp_path / "result.json"
    completed = subprocess.run(  # noqa: S603 -- actual timeout helper, synthetic child only
        [
            str(powershell),
            "-NoProfile",
            "-ExecutionPolicy",
            "RemoteSigned",
            "-File",
            str(harness),
            str(child),
            str(tmp_path / "child.pid"),
            str(result),
        ],
        capture_output=True,
        timeout=25,
        check=False,
    )
    assert completed.returncode == 0, completed.stderr
    state = json.loads(result.read_text(encoding="utf-8-sig"))
    assert state["code"] == (124 if hang else 7)
    assert not state["child_alive"]
    assert state["elapsed"] < 20
    if hang:
        assert state["elapsed"] >= 3
