import json
import os
import subprocess
import sys
from pathlib import Path

from qq_knowledge.cli import main
from qq_knowledge.config import Settings
from qq_knowledge.db import Entry, KnowledgeBase
from qq_knowledge.importers import import_jsonl


def test_jsonl_oversized_line_recovers_and_zero_id_supported(tmp_path):
    cfg = Settings(tmp_path / "db.sqlite3", ("10001",), "", "", ())
    path = tmp_path / "synthetic.jsonl"
    path.write_text(
        "x" * 1_048_580
        + "\n"
        + json.dumps({"group_id": "10001", "message_id": 0, "text": "synthetic"}),
        encoding="utf-8",
    )
    assert import_jsonl(path, cfg) == {
        "imported": 1,
        "unauthorized_skipped": 0,
        "malformed": 1,
        "encoding_errors": 0,
        "json_errors": 0,
        "record_errors": 0,
        "oversized_lines": 1,
    }
    with KnowledgeBase(cfg) as db:
        assert db.get("msg:10001:0")["content"] == "synthetic"


def test_search_literals_and_fts_fallback(tmp_path):
    cfg = Settings(tmp_path / "db.sqlite3", ("10001",), "", "", ())
    with KnowledgeBase(cfg) as db:
        db.upsert(
            Entry(
                "msg:10001:1", "10001", "", "message", 1, "", "", "100% literal_ 中文 C:\\file", "1"
            )
        )
        for fts in [db.has_fts, False]:
            db.has_fts = fts
            assert len(db.search("100%")) == 1
            assert db.search("' OR 1=1 --") == []
            assert len(db.search("中文")) == 1
            assert db.search("%missing") == []


def test_cli_partial_sync_is_nonzero_without_private_errors(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("QQK_GROUP_IDS", "10001")
    monkeypatch.setenv("QQK_DB_PATH", str(tmp_path / "db.sqlite3"))
    monkeypatch.setattr(
        "qq_knowledge.cli.sync_recent",
        lambda *a, **kw: {"groups": {"10001": {"indexed": 1, "skipped": 1}}},
    )
    assert main(["sync-recent"]) == 1
    assert "skipped" in capsys.readouterr().out


def test_module_startup_denies_empty_authorization(tmp_path):
    env = {**os.environ, "QQK_GROUP_IDS": "", "QQK_DB_PATH": str(tmp_path / "unused.sqlite3")}
    result = subprocess.run(
        [sys.executable, "-m", "qq_knowledge.mcp_server"],
        env=env,
        capture_output=True,
        timeout=20,
        check=False,
    )
    assert result.returncode == 2
    assert not result.stdout and b"Traceback" not in result.stderr
    assert not Path(env["QQK_DB_PATH"]).exists()


def test_local_parser_failure_has_nonzero_exit_and_metadata(tmp_path, monkeypatch, capsys):
    folder = tmp_path / "files"
    folder.mkdir()
    (folder / "broken.pdf").write_bytes(b"synthetic invalid PDF")
    monkeypatch.setenv("QQK_GROUP_IDS", "10001")
    monkeypatch.setenv("QQK_DB_PATH", str(tmp_path / "db.sqlite3"))
    assert main(["import-files", str(folder), "--group-id", "10001"]) == 1
    assert json.loads(capsys.readouterr().out)["extraction_incomplete"] == 1


def test_cli_json_always_utf8_even_with_non_utf8_stdio(tmp_path):
    cfg = Settings(tmp_path / "db.sqlite3", ("10001",), "", "", ())
    with KnowledgeBase(cfg) as db:
        db.upsert(
            Entry(
                "msg:10001:1",
                "10001",
                "合成群",
                "message",
                1,
                "测试",
                "合成标题",
                "timeout 修正",
                "1",
            )
        )
    env = {
        **os.environ,
        "QQK_GROUP_IDS": "10001",
        "QQK_DB_PATH": str(cfg.db_path),
        "PYTHONIOENCODING": "ascii",
        "PYTHONUTF8": "0",
    }
    result = subprocess.run(
        [sys.executable, "-m", "qq_knowledge.cli", "search", "timeout"],
        env=env,
        capture_output=True,
        timeout=20,
        check=True,
    )
    assert json.loads(result.stdout.decode("utf-8"))[0]["group_name"] == "合成群"
