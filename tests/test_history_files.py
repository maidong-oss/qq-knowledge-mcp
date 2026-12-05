import json
from dataclasses import replace

import httpx
import pytest
from qq_knowledge.config import Settings
from qq_knowledge.db import KnowledgeBase
from qq_knowledge.importers import render_segments
from qq_knowledge.napcat import NapCatClient
from qq_knowledge.sync import sync_files, sync_recent


@pytest.fixture
def settings(tmp_path):
    return Settings(
        tmp_path / "db.sqlite3",
        ("10001", "10002"),
        "http://127.0.0.1:3000",
        "synthetic",
        ("cdn.example.com",),
    )


def msg(mid, stamp, gid="10001"):
    return {
        "message_id": mid,
        "message_seq": stamp + 5000,
        "group_id": gid,
        "time": stamp,
        "text": f"synthetic timeout {mid}",
    }


def test_history_inclusive_id_cursor_dedup_and_repeat_stop(settings):
    pages = [
        [msg(-30, 30), msg(-20, 20)],
        [msg(-20, 20), msg(-10, 10)],
        [msg(-20, 20), msg(-10, 10)],
    ]
    payloads = []

    def handler(request):
        payload = json.loads(request.content)
        if request.url.path == "/get_group_info":
            data = {"group_name": "synthetic"}
        else:
            payloads.append(payload)
            assert payload["reverse_order"] is True and payload["reverseOrder"] is True
            assert payload["disable_get_url"] is True and payload["parse_mult_msg"] is False
            data = {"messages": pages.pop(0)}
        return httpx.Response(200, json={"status": "ok", "retcode": 0, "data": data})

    with NapCatClient(settings, transport=httpx.MockTransport(handler)) as client:
        out = sync_recent(settings, count=2, max_pages=20, group_id="10001", client=client)
    stats = out["groups"]["10001"]
    assert stats["indexed"] == 3
    assert stats["duplicates"] == 3
    assert stats["pages"] == 3 and stats["stop_reason"] == "no_progress"
    assert [p.get("message_seq") for p in payloads] == [None, "-20", "-10"]
    assert out["history_complete"] is False
    with KnowledgeBase(settings) as db:
        assert len(db.search("timeout")) == 3


def test_history_cross_group_and_malformed_records_are_skipped(settings):
    class Client:
        def call(self, action, payload):
            if action == "get_group_info":
                return {}
            return {
                "messages": [
                    msg(1, 1),
                    msg(2, 2, "10002"),
                    None,
                    {"group_id": "10001"},
                    {**msg(3, 3), "message_type": "private"},
                ]
            }

    out = sync_recent(settings, group_id="10001", count=5, client=Client())
    assert out["groups"]["10001"]["indexed"] == 1
    assert out["groups"]["10001"]["skipped"] == 4
    with KnowledgeBase(settings) as db:
        assert db.get("msg:10002:2") is None


@pytest.mark.parametrize("data", [None, {}, {"messages": None}, {"messages": {}}])
def test_history_bad_shape_is_error_not_empty_success(settings, data):
    class Client:
        def call(self, action, payload):
            return data

    out = sync_recent(settings, client=Client())
    assert all(s["stop_reason"] == "error" for s in out["groups"].values())


def test_history_group_failure_isolated_and_redacted(settings):
    class Client:
        def call(self, action, payload):
            if payload["group_id"] == "10001":
                raise RuntimeError("SECRET_TOKEN=https://private.example/file")
            return {"messages": []}

    out = sync_recent(settings, client=Client())
    assert "SECRET_TOKEN" not in json.dumps(out)
    assert out["groups"]["10001"]["error"] == "RuntimeError"
    assert out["groups"]["10002"]["stop_reason"] == "empty_page"


def test_file_recursion_cycles_dedup_and_modern_missing_busid(settings):
    calls = []
    file = {"file_id": "synthetic-file", "file_name": "sample.md", "file_size": 8}

    class Client:
        def call(self, action, payload):
            calls.append((action, payload))
            if action == "get_group_info":
                return {}
            if action == "get_group_file_url":
                assert "busid" not in payload
                return {"url": "https://cdn.example.com/file?synthetic-signature"}
            assert payload["file_count"] == 101
            if action == "get_group_root_files":
                return {"files": [], "folders": [{"folder_id": "a", "folder_name": "docs"}]}
            return {"files": [file, file], "folders": [{"folder_id": "a"}]}

        def download(self, url):
            return b"timeout"

    cfg = replace(settings, group_ids=("10001",))
    out = sync_files(cfg, download=True, client=Client())["groups"]["10001"]
    assert out["indexed_files"] == out["downloads_processed"] == 1
    assert out["coverage"]["folders_checked"] == 2
    with KnowledgeBase(cfg) as db:
        hit = db.search("timeout")[0]
        assert hit["title"] == "docs/sample.md"
        assert "synthetic-signature" not in json.dumps(hit)


def test_file_refresh_preserves_only_unchanged_content(settings):
    file = {"file_id": "f", "file_name": "a.md", "upload_time": 1, "file_size": 7}

    class Client:
        def call(self, action, payload):
            if action == "get_group_info":
                return {}
            if action == "get_group_file_url":
                return {"url": "https://cdn.example.com/f"}
            return {"files": [file], "folders": []}

        def download(self, url):
            return b"timeout"

    cfg = replace(settings, group_ids=("10001",))
    sync_files(cfg, download=True, client=Client())
    sync_files(cfg, client=Client())
    with KnowledgeBase(cfg) as db:
        assert len(db.search("timeout")) == 1
    file["upload_time"] = 2
    sync_files(cfg, client=Client())
    with KnowledgeBase(cfg) as db:
        assert db.search("timeout") == []


def test_file_listing_limit_is_visible(settings):
    class Client:
        def call(self, action, payload):
            if action == "get_group_info":
                return {}
            return {"files": [{"file_id": str(i)} for i in range(3)], "folders": []}

    out = sync_files(settings, max_files=2, client=Client())["groups"]["10001"]
    assert out["indexed_files"] == 2
    assert out["coverage"]["truncated"] is True
    assert out["coverage"]["complete"] is False


def test_cq_reply_and_media_url_not_persisted():
    text, reply = render_segments(
        "[CQ:reply,id=-42]fix &#91;test&#93;[CQ:image,url=https://cdn/secret]"
    )
    assert reply == "-42" and "[test]" in text
    assert "https://" not in text
