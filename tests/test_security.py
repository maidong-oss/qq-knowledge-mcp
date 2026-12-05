"""Synthetic security regressions. Never use account data or live network."""

import socket
from dataclasses import replace

import httpx
import pytest
from qq_knowledge.config import Settings, _ids
from qq_knowledge.db import Entry, KnowledgeBase
from qq_knowledge.napcat import READ_ACTIONS, NapCatClient, NapCatError, public_addresses


@pytest.fixture
def settings(tmp_path):
    return Settings(
        tmp_path / "index.sqlite3",
        ("10001",),
        "http://localhost:3000",
        "SYNTHETIC_SECRET",
        ("cdn.example.com",),
        100,
    )


@pytest.mark.parametrize("action", sorted(READ_ACTIONS))
@pytest.mark.parametrize("gid", [None, "99999"])
def test_all_api_reads_enforce_group_before_network(settings, action, gid):
    def handler(request):
        pytest.fail("Unauthorized network request")

    with NapCatClient(settings, transport=httpx.MockTransport(handler)) as client:
        with pytest.raises(PermissionError):
            client.call(action, {"group_id": gid})


@pytest.mark.parametrize(
    "action",
    [
        "send_group_msg",
        "send_msg",
        "send_forward_msg",
        "set_group_name",
        "set_group_kick",
        "get_group_list",
        "get_msg",
        "download_file",
    ],
)
def test_non_read_actions_never_reach_transport(settings, action):
    with NapCatClient(settings, transport=httpx.MockTransport(lambda r: pytest.fail())) as client:
        with pytest.raises(PermissionError):
            client.call(action, {"group_id": "10001"})


@pytest.mark.parametrize(
    "body",
    [
        None,
        [],
        {},
        {"data": {}},
        {"status": "failed", "retcode": 1, "message": "SYNTHETIC_SECRET"},
        {"status": "ok", "retcode": False, "data": {}},
        {"status": "ok", "retcode": 0, "data": None},
    ],
)
def test_bad_envelopes_fail_closed(settings, body):
    with NapCatClient(
        settings, transport=httpx.MockTransport(lambda r: httpx.Response(200, json=body))
    ) as client:
        with pytest.raises(NapCatError) as exc:
            client.call("get_group_info", {"group_id": "10001"})
        assert "SYNTHETIC_SECRET" not in str(exc.value)


@pytest.mark.parametrize(
    "address",
    [
        "127.0.0.1",
        "10.0.0.1",
        "169.254.169.254",
        "::1",
        "fc00::1",
        "224.0.0.1",
        "::ffff:127.0.0.1",
        "0.0.0.0",
    ],
)
def test_private_dns_and_mixed_answers_rejected(monkeypatch, address):
    monkeypatch.setattr(
        socket,
        "getaddrinfo",
        lambda *a, **k: [(2, 1, 6, "", ("8.8.8.8", 443)), (2, 1, 6, "", (address, 443))],
    )
    with pytest.raises(ValueError):
        public_addresses("cdn.example.com")


def test_download_pins_ip_preserves_tls_and_never_sends_napcat_token(settings, monkeypatch):
    calls = []

    def resolver(*args, **kwargs):
        calls.append(args[0])
        return [(2, 1, 6, "", ("8.8.8.8", 443))]

    monkeypatch.setattr(socket, "getaddrinfo", resolver)

    def handler(request):
        assert request.url.host == "8.8.8.8"
        assert request.headers["host"] == "cdn.example.com"
        assert request.extensions["sni_hostname"] == "cdn.example.com"
        assert "authorization" not in request.headers
        return httpx.Response(200, content=b"synthetic text")

    with NapCatClient(settings, download_transport=httpx.MockTransport(handler)) as client:
        assert client.download("https://cdn.example.com/file?signature=secret") == b"synthetic text"
    assert calls == ["cdn.example.com"]


@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(302, headers={"location": "http://127.0.0.1/private"}),
        httpx.Response(200, content=b"x" * 101),
        httpx.Response(200, headers={"content-length": "101"}),
        httpx.Response(200, headers={"content-length": "-1"}),
        httpx.Response(200, headers={"content-length": "invalid"}),
        httpx.Response(500, text="SYNTHETIC_SECRET"),
    ],
)
def test_download_rejects_redirect_overflow_and_redacts(settings, monkeypatch, response):
    monkeypatch.setattr("qq_knowledge.napcat.public_addresses", lambda h: ["8.8.8.8"])
    with NapCatClient(
        settings, download_transport=httpx.MockTransport(lambda r: response)
    ) as client:
        with pytest.raises(NapCatError) as exc:
            client.download("https://cdn.example.com/file?secret=SYNTHETIC_SECRET")
        assert "SYNTHETIC_SECRET" not in str(exc.value)


def test_revoking_group_applies_to_all_queries(settings):
    both = replace(settings, group_ids=("10001", "10002"))
    with KnowledgeBase(both) as db:
        for gid in both.group_ids:
            db.upsert(
                Entry(
                    f"msg:{gid}:1",
                    gid,
                    "synthetic",
                    "message",
                    1,
                    "synthetic",
                    "sample",
                    "timeout",
                    "1",
                )
            )
    with KnowledgeBase(settings) as db:
        assert len(db.search("timeout")) == 1
        assert db.get("msg:10002:1") is None
        assert db.context("msg:10002:1") is None
        assert len(db.sources()) == 1
        with pytest.raises(PermissionError):
            db.search("timeout", group_id="10002")
        with pytest.raises(ValueError):
            db.upsert(Entry("msg:10002:1", "10001", "", "message", 0, "", "", "bad", "1"))


def test_empty_update_removes_stale_text(settings):
    with KnowledgeBase(settings) as db:
        entry = Entry("msg:10001:1", "10001", "", "message", 1, "", "", "old", "1")
        db.upsert(entry)
        entry.content = ""
        db.upsert(entry)
        assert db.search("old") == []


@pytest.mark.parametrize("raw", ["１２３", "0", "-1", "1.0", "01", "1,abc"])
def test_group_ids_are_canonical_ascii(raw):
    with pytest.raises(ValueError):
        _ids(raw)


def test_read_action_set_is_exact():
    assert READ_ACTIONS == {
        "get_group_info",
        "get_group_msg_history",
        "get_group_root_files",
        "get_group_files_by_folder",
        "get_group_file_url",
    }


def test_api_parameter_injection_denied(settings):
    with NapCatClient(settings, transport=httpx.MockTransport(lambda r: pytest.fail())) as client:
        with pytest.raises(ValueError):
            client.call("get_group_info", {"group_id": "10001", "message": "not allowed"})


def test_streaming_deadline_checks_each_small_chunk(monkeypatch):
    from qq_knowledge.napcat import _read_bounded

    tick = [0]

    class Stream(httpx.SyncByteStream):
        def __iter__(self):
            for _ in range(10):
                tick[0] += 1
                yield b"x"

    monkeypatch.setattr("qq_knowledge.napcat.time.monotonic", lambda: tick[0])
    response = httpx.Response(200, stream=Stream())
    with pytest.raises(NapCatError):
        _read_bounded(response, 100, 2)
    assert tick[0] == 3


def test_compressed_http_response_refused():
    from qq_knowledge.napcat import _read_bounded

    class Stream(httpx.SyncByteStream):
        def __iter__(self):
            pytest.fail("Compressed body must not be read")
            yield b""

    response = httpx.Response(200, headers={"content-encoding": "gzip"}, stream=Stream())
    with pytest.raises(NapCatError):
        _read_bounded(response, 100, 99999999)
