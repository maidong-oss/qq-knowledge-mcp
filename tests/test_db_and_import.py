import json

import pytest
from qq_knowledge.config import Settings
from qq_knowledge.db import KnowledgeBase
from qq_knowledge.importers import import_jsonl, import_local_files


def config(tmp_path, group_ids=("10001",)):
    return Settings(
        db_path=tmp_path / "index.sqlite3",
        group_ids=group_ids,
        napcat_url="http://127.0.0.1:3000",
        napcat_token="",
        allowed_download_hosts=(),
    )


def test_default_denies_all(tmp_path):
    with pytest.raises(PermissionError):
        KnowledgeBase(config(tmp_path, ()))


def test_import_search_chinese_and_reply_context(tmp_path):
    settings = config(tmp_path)
    log = tmp_path / "messages.jsonl"
    rows = [
        dict(group_id="10001", message_id=1, time=1000, text="数据库连接池溢出", sender="A"),
        dict(
            group_id="10001",
            message_id=2,
            time=1001,
            sender="B",
            message=[
                {"type": "reply", "data": {"id": "1"}},
                {"type": "text", "data": {"text": "修正：先调 socket timeout 再检查池大小"}},
            ],
        ),
        dict(group_id="99999", message_id=3, time=1002, text="不允许索引"),
    ]
    log.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in rows), encoding="utf-8")
    result = import_jsonl(log, settings)
    assert result == {
        "imported": 2,
        "unauthorized_skipped": 1,
        "malformed": 0,
        "encoding_errors": 0,
        "json_errors": 0,
        "record_errors": 0,
        "oversized_lines": 0,
    }
    assert import_jsonl(log, settings)["imported"] == 2  # idempotent
    with KnowledgeBase(settings) as db:
        assert len(db.search("数据库")) == 1
        hits = db.search("socket timeout")
        assert len(hits) == 1
        assert hits[0]["citation"] == "qqk://group/10001/message/2"
        assert db.search("不允许索引") == []
        context = db.context("msg:10001:2", window=0)
        assert context["nearby"][0]["uid"] == "msg:10001:1"
        assert len(db.sources()) == 1
        assert db.search("连接", kind="file") == []
        assert db.get("msg:99999:3") is None


def test_local_file_import_and_authorization(tmp_path):
    settings = config(tmp_path)
    files = tmp_path / "files"
    files.mkdir()
    (files / "config.yaml").write_text("timeout: 1000\n说明: 配置", encoding="utf-8")
    (files / "binary.bin").write_bytes(b"\x00\x01")
    result = import_local_files(files, "10001", settings)
    assert result["indexed"] == 2
    with KnowledgeBase(settings) as db:
        assert len(db.search("timeout", kind="file")) == 1
        assert len(db.search("binary.bin", kind="file")) == 1
    with pytest.raises(PermissionError):
        import_local_files(files, "99999", settings)
