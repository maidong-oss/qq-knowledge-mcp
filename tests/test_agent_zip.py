"""Agent ZIP container must remain portable across Explorer, PowerShell and Python."""

import importlib.util
import zipfile
from pathlib import Path

import pytest


def _loader():
    path = Path(__file__).resolve().parents[1] / "scripts/build_agent_zip.py"
    spec = importlib.util.spec_from_file_location("build_agent_zip", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_agent_zip_sets_utf8_flag_and_posix_paths(tmp_path):
    builder = _loader()
    payload = tmp_path / "payload"
    nested = payload / "_internal" / "子目录"
    nested.mkdir(parents=True)
    (payload / "安装QQ知识库.cmd").write_text("synthetic", encoding="utf-8")
    (nested / "使用说明.txt").write_text("synthetic", encoding="utf-8")
    output = tmp_path / "release" / "agent.zip"
    builder.create_agent_zip(payload, output)

    with zipfile.ZipFile(output) as archive:
        assert archive.testzip() is None
        names = set(archive.namelist())
        assert names == {"安装QQ知识库.cmd", "_internal/子目录/使用说明.txt"}
        for info in archive.infolist():
            assert "\\" not in info.filename
            if any(ord(character) > 127 for character in info.filename):
                assert info.flag_bits & 0x800

    extracted = tmp_path / "python-extracted"
    with zipfile.ZipFile(output) as archive:
        archive.extractall(extracted)
    assert (extracted / "安装QQ知识库.cmd").is_file()
    assert (extracted / "_internal" / "子目录" / "使用说明.txt").is_file()


def test_agent_zip_rejects_output_inside_payload(tmp_path):
    builder = _loader()
    payload = tmp_path / "payload"
    payload.mkdir()
    (payload / "file.txt").write_text("synthetic", encoding="utf-8")
    with pytest.raises(ValueError):
        builder.create_agent_zip(payload, payload / "bundle.zip")
