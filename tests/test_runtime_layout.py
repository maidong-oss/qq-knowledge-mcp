"""Resolve only the current Python environment or frozen installation, never PATH."""

import os

import pytest
from qq_knowledge import desktop


@pytest.mark.parametrize("virtual_environment", [False, True])
def test_installed_scripts_layout(tmp_path, monkeypatch, virtual_environment):
    prefix = tmp_path / ("venv" if virtual_environment else "python")
    scripts = prefix / "Scripts"
    scripts.mkdir(parents=True)
    interpreter = (scripts if virtual_environment else prefix) / "python.exe"
    entry = scripts / ("qqk.exe" if os.name == "nt" else "qqk")
    entry.write_bytes(b"synthetic launcher; never executed")
    monkeypatch.setattr(desktop.sys, "executable", str(interpreter))
    monkeypatch.setattr(desktop.sys, "frozen", False, raising=False)
    monkeypatch.setattr(desktop.sysconfig, "get_path", lambda key: str(scripts))
    assert desktop.server_executable() == entry


def test_frozen_layout_does_not_use_python_scripts(tmp_path, monkeypatch):
    app = tmp_path / "installed"
    app.mkdir()
    entry = app / "qqk.exe"
    entry.write_bytes(b"synthetic launcher; never executed")
    monkeypatch.setattr(desktop.sys, "executable", str(app / "QQKnowledge.exe"))
    monkeypatch.setattr(desktop.sys, "frozen", True, raising=False)
    monkeypatch.setattr(
        desktop.sysconfig, "get_path", lambda key: pytest.fail("frozen used Python")
    )
    assert desktop.server_executable() == entry


def test_untrusted_path_and_adjacent_program_are_not_fallbacks(tmp_path, monkeypatch):
    scripts = tmp_path / "trusted" / "Scripts"
    scripts.mkdir(parents=True)
    untrusted = tmp_path / "untrusted"
    untrusted.mkdir()
    name = "qqk.exe" if os.name == "nt" else "qqk"
    (untrusted / name).write_bytes(b"synthetic untrusted launcher")
    (scripts.parent / name).write_bytes(b"wrong adjacent launcher")
    monkeypatch.setattr(desktop.sys, "executable", str(scripts.parent / "python.exe"))
    monkeypatch.setattr(desktop.sys, "frozen", False, raising=False)
    monkeypatch.setattr(desktop.sysconfig, "get_path", lambda key: str(scripts))
    monkeypatch.setenv("PATH", str(untrusted))
    with pytest.raises(FileNotFoundError, match="Install the runtime"):
        desktop.server_executable()
    (scripts / name).mkdir()
    with pytest.raises(FileNotFoundError):
        desktop.server_executable()
