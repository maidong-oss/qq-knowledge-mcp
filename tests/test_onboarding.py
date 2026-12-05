"""Synthetic-only regression tests for first-use service boundaries."""

import json

import httpx
import pytest
from qq_knowledge import onboarding as flow
from qq_knowledge.config import Settings
from qq_knowledge.db import KnowledgeBase
from qq_knowledge.napcat import NapCatClient
from qq_knowledge.profile import read_profile, save_profile


def profile_at(tmp_path):
    profile = tmp_path / "private" / "profile.json"
    save_profile(profile, mode="offline", groups="10001", authorized=True)
    return profile


def test_no_discovery_without_separate_consent(monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("Network access before consent")

    monkeypatch.setattr(flow.socket, "create_connection", forbidden)
    monkeypatch.setattr(flow.httpx, "Client", forbidden)
    with pytest.raises(PermissionError):
        flow.probe_service("http://127.0.0.1:3000")
    with pytest.raises(flow.SetupError, match="metadata_consent"):
        flow.group_catalog("http://127.0.0.1:3000", "synthetic")
    with pytest.raises(ValueError):
        flow.probe_service("https://example.com", selected=True)


def test_catalog_fixed_endpoint_minimal_metadata_and_no_content_authorization(tmp_path):
    seen = []

    def handler(request):
        seen.append(request)
        return httpx.Response(
            200,
            json={
                "status": "ok",
                "retcode": 0,
                "data": [
                    {
                        "group_id": 10001,
                        "group_name": "合成讨论",
                        "member_count": 8,
                        "extra": "discard",
                    }
                ],
            },
        )

    result = flow.group_catalog(
        "http://127.0.0.1:3000", "synthetic", consented=True, transport=httpx.MockTransport(handler)
    )
    assert result == {"groups": {"10001": "合成讨论"}, "truncated": False}
    assert seen[0].url.path == "/get_group_list" and seen[0].method == "POST"
    assert json.loads(seen[0].content) == {}
    settings = Settings(
        tmp_path / "index.sqlite3", ("10001",), "http://127.0.0.1:3000", "synthetic", ()
    )
    with NapCatClient(settings) as client:
        with pytest.raises(PermissionError):
            client.call("get_group_list", {})


@pytest.mark.parametrize(
    "status,body",
    [
        (302, {}),
        (401, {}),
        (200, {"status": "ok", "retcode": False, "data": []}),
        (200, {"status": "ok", "retcode": 0, "data": [{"group_id": "1,2"}]}),
        (200, {"status": "ok", "retcode": 0, "data": "invalid"}),
        (200, {"status": "ok", "retcode": 0, "data": []}),
    ],
)
def test_catalog_rejects_invalid_response(status, body):
    with pytest.raises((flow.SetupError, flow.NapCatError)):
        flow.group_catalog(
            "http://127.0.0.1:3000",
            "synthetic",
            consented=True,
            transport=httpx.MockTransport(lambda req: httpx.Response(status, json=body)),
        )


def test_catalog_bounded_and_error_redacted():
    with pytest.raises(flow.NapCatError):
        flow.group_catalog(
            "http://127.0.0.1:3000",
            "synthetic",
            consented=True,
            transport=httpx.MockTransport(
                lambda req: httpx.Response(200, content=b"x" * (1024 * 1024 + 1))
            ),
        )
    for exc in (
        OSError("PRIVATE_MARKER"),
        flow.NapCatError("PRIVATE_MARKER"),
        flow.SetupError("PRIVATE_MARKER"),
    ):
        assert "PRIVATE_MARKER" not in flow.setup_error(exc)


def test_jsonl_preview_and_import_preserve_authorization(tmp_path):
    profile = profile_at(tmp_path)
    path = tmp_path / "synthetic.jsonl"
    records = [
        {"group_id": "10001", "message_id": "a", "time": 1, "raw_message": "合成连接池讨论"},
        {"group_id": "10002", "message_id": "b", "time": 2, "raw_message": "未授权的合成文本"},
    ]
    path.write_bytes(
        b"\xff\n" + b"\n".join(json.dumps(x, ensure_ascii=False).encode() for x in records)
    )
    preview = flow.preview_messages([path])
    assert preview["invalid"] == 1 and set(preview["groups"]) == {"10001", "10002"}
    assert not (profile.parent / "index.sqlite3").exists()
    result = flow.import_selection([path], profile)
    assert result["imported"] == 1 and result["encoding_errors"] == 1
    assert result["unauthorized_skipped"] == 1
    assert "编码错误 1" in flow.import_summary(result)
    with KnowledgeBase(flow.local_settings(profile)) as db:
        assert db.search("连接池")
        assert not db.search("未授权")
    assert read_profile(profile)["group_ids"] == ["10001"]


def test_preview_limits_and_unsupported_files(tmp_path, monkeypatch):
    path = tmp_path / "synthetic.jsonl"
    path.write_bytes(b'{"group_id":"10001"}\n' * 3)
    monkeypatch.setattr(flow, "MAX_PREVIEW_LINES", 1)
    assert flow.preview_messages([path])["truncated"]
    unsupported = tmp_path / "export.dat"
    unsupported.write_bytes(b"synthetic")
    with pytest.raises(flow.SetupError, match="unsupported_format"):
        flow.selected_files([unsupported])
    text = tmp_path / "code.py"
    text.write_text("print('synthetic')", encoding="utf-8")
    with pytest.raises(flow.SetupError, match="mixed_formats"):
        flow.selected_files([path, text])


def test_document_failure_is_not_success(tmp_path, monkeypatch):
    profile = profile_at(tmp_path)
    path = tmp_path / "broken.pdf"
    path.write_bytes(b"synthetic malformed PDF")
    monkeypatch.setattr(flow, "extract_file", lambda *args: ("", "parse_error"))
    result = flow.import_selection([path], profile, document_group="10001")
    assert result["complete"] == 0 and result["failed"] == 1
    assert "正文失败或不完整" in flow.import_summary(result)
    with pytest.raises(PermissionError):
        flow.import_selection([path], profile, document_group="10002")


def test_codex_consent_health_and_registration_failure(tmp_path, monkeypatch):
    profile = profile_at(tmp_path)
    monkeypatch.setattr(flow, "discover_codex", lambda: None)
    with pytest.raises(flow.SetupError, match="connection_consent"):
        flow.connect_codex(profile)
    with pytest.raises(flow.SetupError, match="codex_missing"):
        flow.connect_codex(profile, consented=True)
    executable = tmp_path / "synthetic.exe"
    executable.write_bytes(b"synthetic")
    monkeypatch.setattr(flow, "check_mcp", lambda *args: {"mcp_ok": False})

    def forbidden(*args, **kwargs):
        pytest.fail("Unhealthy service must not register")

    monkeypatch.setattr(flow, "register", forbidden)
    with pytest.raises(flow.SetupError, match="health_failed"):
        flow.connect_codex(profile, consented=True, codex=executable)
    monkeypatch.setattr(flow, "check_mcp", lambda *args: {"mcp_ok": True, "tool_count": 6})
    monkeypatch.setattr(flow, "register", lambda *args, **kwargs: {"registered": True})
    assert flow.connect_codex(profile, consented=True, codex=executable)["registered"]


def test_selected_group_identity_is_checked(tmp_path, monkeypatch):
    class Client:
        def __init__(self, settings):
            self.settings = settings

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def call(self, action, params):
            assert action == "get_group_info" and params == {"group_id": "10001"}
            return {"group_id": "10002"}

    monkeypatch.setattr(flow, "NapCatClient", Client)
    with pytest.raises(flow.NapCatError):
        flow.verify_selected_groups(
            Settings(tmp_path / "db", ("10001",), "http://127.0.0.1:3000", "synthetic", ())
        )


def test_installed_gui_uses_shared_custom_paths(tmp_path):
    from qq_knowledge.profile import private_write

    executable = tmp_path / "program/versions/build/QQKnowledge.exe"
    receipt = tmp_path / "program/management/install-state.json"
    state = {
        "schema": 1,
        "active": "versions/build",
        "profile": str(tmp_path / "custom-data/profile.json"),
        "codex_home": str(tmp_path / "custom-codex"),
        "skills_home": str(tmp_path / "custom-skills"),
    }
    private_write(receipt, json.dumps(state).encode())
    result = flow.managed_context(executable)
    assert result["folder"] == tmp_path / "custom-data"
    assert result["codex_home"] == tmp_path / "custom-codex"
    assert result["skills_home"] == tmp_path / "custom-skills"
    state["active"] = "versions/newer"
    private_write(receipt, json.dumps(state).encode())
    with pytest.raises(ValueError):
        flow.managed_context(executable)


def test_onboarding_integration_failure_preserves_existing_files(tmp_path, monkeypatch):
    from qq_knowledge import integration

    profile = profile_at(tmp_path)
    home, skills = tmp_path / "codex", tmp_path / "skills"
    home.mkdir()
    config = home / "config.toml"
    before = b'# keep user configuration\nmodel = "synthetic"\n'
    config.write_bytes(before)
    skill = skills / "qq-research/SKILL.md"
    skill.parent.mkdir(parents=True)
    skill.write_text("synthetic user modification", encoding="utf-8")
    exe = tmp_path / "codex.exe"
    exe.write_bytes(b"not executed")
    monkeypatch.setattr(flow, "check_mcp", lambda *args: {"mcp_ok": True, "tool_count": 6})
    monkeypatch.setattr(
        integration,
        "_server_definition",
        lambda executable, profile, codex: (
            {"command": str(executable), "args": ["serve"]},
            "test",
        ),
    )
    with pytest.raises(integration.IntegrationError, match="existing_skill_conflict"):
        flow.connect_codex(profile, consented=True, codex=exe, codex_home=home, skills_home=skills)
    assert config.read_bytes() == before
    assert skill.read_text(encoding="utf-8") == "synthetic user modification"
    assert not integration.registration_status(profile)


def test_home_activity_persists_counts_and_demo_without_private_content(tmp_path):
    profile = profile_at(tmp_path)
    result = {
        "kind": "messages",
        "imported": 3,
        "malformed": 1,
        "encoding_errors": 1,
        "raw_message": "PRIVATE_SYNTHETIC_MARKER",
        "unrecognized": "not retained",
    }
    original = profile.read_bytes()
    flow.record_activity(profile, "demo", result)
    state = flow.home_status(profile)
    assert state["is_demo"] and "失败 1" in state["last_sync"]
    assert "PRIVATE_SYNTHETIC_MARKER" not in (profile.parent / "last-sync.json").read_text(
        encoding="utf-8"
    )
    assert profile.read_bytes() == original
    flow.record_activity(profile, "import")
    state = flow.home_status(profile)
    assert not state["is_demo"] and "未完成" in state["last_sync"]
    flow.record_activity(profile, "import", result)
    assert "编码错误 1" in flow.home_status(profile)["last_sync"]


def test_empty_and_existing_home_states_are_not_success(tmp_path):
    from qq_knowledge.profile import private_write

    missing = tmp_path / "absent/profile.json"
    assert flow.home_status(missing)["authorized_groups"] == 0
    assert not missing.parent.exists()
    profile = profile_at(tmp_path)
    before = profile.read_bytes()
    assert flow.home_status(profile)["last_sync"] == "尚未导入"
    assert profile.read_bytes() == before
    data = read_profile(profile)
    data["group_ids"] = []
    private_write(profile, json.dumps(data).encode())
    state = flow.home_status(profile, verify_connection=True)
    assert state["last_sync"] == "尚未授权" and state["authorized_groups"] == 0
    assert not state["registered"] and not (profile.parent / "index.sqlite3").exists()


def test_legacy_sync_receipt_and_demo_not_inferred_from_group_numbers(tmp_path):
    from qq_knowledge.profile import private_write

    profile = profile_at(tmp_path)
    assert not flow.home_status(profile)["is_demo"]
    private_write(
        profile.parent / "last-sync.json",
        json.dumps({"groups": {"10001": {"error": "synthetic"}}}).encode(),
    )
    state = flow.home_status(profile)
    assert "1 个群失败" in state["last_sync"]
    assert not state["is_demo"]
