"""Real macOS memory accounting/termination, plus bounded worker failure states."""

import os
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest
from qq_knowledge import extract, parser_process


@pytest.mark.skipif(sys.platform != "darwin", reason="macOS system temporary-path aliases")
def test_canonical_system_temporary_storage():
    from qq_knowledge.config import Settings
    from qq_knowledge.db import KnowledgeBase

    with tempfile.TemporaryDirectory(prefix="qqk-synthetic-storage-") as temporary:
        root = Path(temporary).resolve(strict=True)
        settings = Settings(root / "private/index.sqlite3", ("10001",), "", "", ())
        with KnowledgeBase(settings) as db:
            assert db.sources() == []


def test_resource_failures_have_accurate_status(monkeypatch):
    for error, expected in [
        (parser_process.MemoryLimitError("synthetic"), "extraction memory limit"),
        (subprocess.TimeoutExpired("synthetic", 1), "extraction timeout"),
        (OSError("synthetic private detail"), "extraction worker failed"),
    ]:

        def fail(*args, **kwargs):
            raise error

        monkeypatch.setattr(extract, "run_worker", fail)
        assert extract.extract_bytes("synthetic.zip", b"synthetic") == ("", expected)


@pytest.mark.skipif(sys.platform != "darwin", reason="Real Darwin libproc and child process")
@pytest.mark.parametrize(
    "scenario", ["memory", "timeout", "accounting_failure", "success", "large_input"]
)
def test_darwin_worker_limits_and_cleanup(monkeypatch, scenario):
    processes = []
    real = subprocess.Popen

    def spawn(*args, **kwargs):
        child = real(*args, **kwargs)
        processes.append(child)
        return child

    monkeypatch.setattr(subprocess, "Popen", spawn)
    monkeypatch.setattr(parser_process, "MEMORY_LIMIT", 64 * 1024 * 1024)
    if scenario == "accounting_failure":

        def unavailable(pid):
            raise OSError("synthetic")

        monkeypatch.setattr(parser_process, "_darwin_memory", unavailable)
    code = "import time; time.sleep(10)"
    expected = subprocess.TimeoutExpired
    if scenario == "memory":
        code = "import time; data=bytearray(128*1024*1024); time.sleep(10)"
        expected = parser_process.MemoryLimitError
    elif scenario == "accounting_failure":
        expected = OSError
    elif scenario == "success":
        code = "import sys,time; time.sleep(.15); print(sys.stdin.buffer.read().decode())"
    elif scenario == "large_input":
        code = "import sys,time; time.sleep(.2); print(len(sys.stdin.buffer.read()))"
    kwargs = dict(
        input=b"x" * (1024 * 1024) if scenario == "large_input" else b"synthetic",
        timeout=0.4 if scenario == "timeout" else 5,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        env={},
    )
    command = [sys.executable, "-I", "-c", code]
    if scenario in {"success", "large_input"}:
        result = parser_process.run_worker(command, **kwargs)
        expected_output = b"1048576" if scenario == "large_input" else b"synthetic"
        assert result.returncode == 0 and result.stdout.strip() == expected_output
    else:
        with pytest.raises(expected):
            parser_process.run_worker(command, **kwargs)
    assert len(processes) == 1 and processes[0].poll() is not None
    with pytest.raises(ProcessLookupError):
        os.kill(processes[0].pid, 0)
