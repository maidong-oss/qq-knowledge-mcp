import httpx
import pytest
from qq_knowledge.config import Settings
from qq_knowledge.db import KnowledgeBase
from qq_knowledge.napcat import NapCatClient, validate_download_url, validate_loopback_url
from qq_knowledge.sync import sync_files, sync_recent


def settings(tmp_path):
    return Settings(
        db_path=tmp_path / "db.sqlite3",
        group_ids=("10001",),
        napcat_url="http://127.0.0.1:3000",
        napcat_token="example",
        allowed_download_hosts=("cdn.example.com",),
    )


def test_local_only_and_read_only(tmp_path):
    for url in ["https://example.com:3000", "http://192.168.1.1:3000", "http://127.0.0.1:3000/api"]:
        with pytest.raises(ValueError):
            validate_loopback_url(url)
    assert validate_loopback_url("http://127.0.0.1:3000") == "http://127.0.0.1:3000"
    with pytest.raises(ValueError):
        validate_download_url("https://cdn.example.com.evil.org/file", ("cdn.example.com",))
    with pytest.raises(ValueError):
        validate_download_url("http://cdn.example.com/file", ("cdn.example.com",))
    with pytest.raises(ValueError):
        validate_download_url("https://127.0.0.1/file", ("127.0.0.1",))
    with NapCatClient(settings(tmp_path)) as client:
        with pytest.raises(PermissionError):
            client.call("send_group_msg", {"group_id": 10001, "message": "hi"})
        with pytest.raises(PermissionError):
            client.call("set_group_kick", {})


def test_recent_sync_mock(tmp_path):
    calls = []

    def handler(request):
        calls.append(request.url.path)
        if request.url.path == "/get_group_msg_history":
            return httpx.Response(
                200,
                json={
                    "status": "ok",
                    "retcode": 0,
                    "data": {
                        "messages": [
                            {
                                "group_id": 10001,
                                "message_id": 42,
                                "time": 1000,
                                "sender": {"nickname": "A"},
                                "message": [{"type": "text", "data": {"text": "接口限流排障"}}],
                            }
                        ]
                    },
                },
            )
        if request.url.path == "/get_group_info":
            return httpx.Response(
                200, json={"status": "ok", "retcode": 0, "data": {"group_name": "合成技术群"}}
            )
        return httpx.Response(404)

    config = settings(tmp_path)
    with NapCatClient(config, transport=httpx.MockTransport(handler)) as client:
        result = sync_recent(config, count=10, client=client)
        assert result["groups"]["10001"]["indexed"] == 1
    with KnowledgeBase(config) as db:
        hits = db.search("限流")
        assert len(hits) == 1
        assert hits[0]["group_name"] == "合成技术群"
    assert calls == ["/get_group_msg_history", "/get_group_info"]


def test_file_listing_and_no_default_download(tmp_path):
    calls = []

    def handler(request):
        calls.append(request.url.path)
        if request.url.path == "/get_group_root_files":
            data = {
                "files": [
                    {
                        "file_id": "abc",
                        "busid": 102,
                        "file_name": "README.md",
                        "file_size": 100,
                        "upload_time": 1001,
                    }
                ],
                "folders": [],
            }
        elif request.url.path == "/get_group_info":
            data = {"group_name": "测试群"}
        else:
            raise AssertionError("Unexpected API call: " + request.url.path)
        return httpx.Response(200, json={"status": "ok", "retcode": 0, "data": data})

    config = settings(tmp_path)
    with NapCatClient(config, transport=httpx.MockTransport(handler)) as client:
        result = sync_files(config, client=client)
    assert result["groups"]["10001"]["indexed_files"] == 1
    assert "/get_group_file_url" not in calls
    with KnowledgeBase(config) as db:
        assert (
            db.search("README.md", kind="file")[0]["metadata"]["extract_status"] == "not downloaded"
        )


def test_opt_in_file_download_indexed(tmp_path):
    class FakeClient:
        def __init__(self):
            self.downloaded = []

        def call(self, action, payload):
            if action == "get_group_info":
                return {"group_name": "测试资源群"}
            if action == "get_group_root_files":
                return {
                    "files": [
                        {
                            "file_id": "file-id",
                            "busid": 102,
                            "file_name": "rules.yaml",
                            "upload_time": 2000,
                        }
                    ],
                    "folders": [],
                }
            if action == "get_group_file_url":
                assert payload["file_id"] == "file-id"
                return {"url": "https://cdn.example.com/private/signed?x=token"}
            raise AssertionError(action)

        def download(self, url):
            self.downloaded.append(url)
            return "配置项: retry\ntimeout: 2000".encode()

    client = FakeClient()
    config = settings(tmp_path)
    out = sync_files(config, download=True, client=client)
    assert out["groups"]["10001"]["downloads_processed"] == 1
    assert len(client.downloaded) == 1
    with KnowledgeBase(config) as db:
        hits = db.search("timeout", kind="file")
        assert len(hits) == 1
        assert hits[0]["citation"] == "qqk://group/10001/file/file-id"
        assert "token" not in hits[0]["metadata"]  # Do not persist signed CDN links
