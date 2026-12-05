"""Only synthetic profiles and disposable Codex homes; never user's configuration."""

import asyncio
import os
import sys
from pathlib import Path

import pytest
import tomlkit
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from qq_knowledge import integration
from qq_knowledge.db import KnowledgeBase
from qq_knowledge.desktop import runtime_asset, server_executable
from qq_knowledge.diagnostics import check_mcp
from qq_knowledge.importers import import_jsonl
from qq_knowledge.messages import friendly_error
from qq_knowledge.profile import (
    CredentialStorageError,
    profile_settings,
    read_profile,
    save_profile,
)


def profile_at(tmp_path):
    path = tmp_path / "private" / "profile.json"
    save_profile(path, mode="offline", groups="10001,10002", authorized=True)
    return path


def test_consent_required_and_profile_preserved(tmp_path):
    path = profile_at(tmp_path)
    before = path.read_bytes()
    with pytest.raises(PermissionError):
        save_profile(path, mode="offline", groups="10003")
    with pytest.raises(ValueError):
        save_profile(
            path, mode="offline", groups="10003", url="http://example.com", authorized=True
        )
    assert path.read_bytes() == before
    assert profile_settings(path).group_ids == ("10001", "10002")


@pytest.mark.skipif(os.name != "nt", reason="Windows user-scope DPAPI")
def test_dpapi_no_plaintext_and_upgrade_keeps_token(tmp_path):
    path = profile_at(tmp_path)
    marker = "synthetic-" + "credential-for-test"
    try:
        save_profile(path, mode="napcat", groups="10001", token=marker, authorized=True)
    except CredentialStorageError:
        pytest.skip(
            "Real user DPAPI unavailable in this Windows execution account; release acceptance pending"
        )
    assert marker.encode() not in path.read_bytes()
    assert profile_settings(path).napcat_token == marker
    assert marker not in repr(profile_settings(path))
    save_profile(path, mode="napcat", groups="10001,10002", authorized=True)
    assert profile_settings(path).napcat_token == marker
    save_profile(path, mode="offline", groups="10001", authorized=True)
    assert read_profile(path)["token_dpapi"] == ""


@pytest.mark.skipif(os.name != "nt", reason="Windows DPAPI API")
def test_dpapi_failure_never_saves_plaintext(tmp_path, monkeypatch):
    import win32crypt

    path = profile_at(tmp_path)
    before = path.read_bytes()

    def unavailable(*args):
        raise OSError("synthetic credential store failure")

    monkeypatch.setattr(win32crypt, "CryptProtectData", unavailable)
    with pytest.raises(CredentialStorageError):
        save_profile(path, mode="napcat", groups="10001", token="synthetic", authorized=True)
    assert path.read_bytes() == before


def test_registration_upgrade_remove_preserve_other_config(tmp_path):
    profile = profile_at(tmp_path)
    home = tmp_path / "codex"
    home.mkdir()
    target = home / "config.toml"
    original = '# existing comment\nmodel = "example"\n[mcp_servers.other]\ncommand = "other.exe"\n'
    target.write_text(original, encoding="utf-8")
    skills = tmp_path / "skills"
    source = runtime_asset("qq-research/SKILL.md")
    params = dict(codex_home=home, skills_home=skills, skill_source=source)
    integration.register(profile, Path(sys.executable), **params)
    integration.register(profile, Path(sys.executable), **params)
    assert (profile.parent / "codex-backup.toml").read_text() == original
    doc = tomlkit.parse(target.read_text())
    assert set(doc["mcp_servers"]) == {"other", "qqKnowledge"}
    assert "# existing comment" in target.read_text()
    assert (skills / "qq-research/SKILL.md").exists()
    integration.remove(profile)
    assert set(tomlkit.parse(target.read_text())["mcp_servers"]) == {"other"}
    assert not (skills / "qq-research/SKILL.md").exists()
    assert profile.exists()
    assert not integration.remove(profile)["removed"]


def test_config_failure_rolls_back_skill_and_state(tmp_path, monkeypatch):
    profile = profile_at(tmp_path)
    home = tmp_path / "codex"
    home.mkdir()
    target = home / "config.toml"
    target.write_text('model = "existing"\n')
    before = target.read_bytes()

    def fail(*args):
        raise OSError("synthetic disk failure")

    monkeypatch.setattr(integration, "_atomic_config", fail)
    with pytest.raises(OSError):
        integration.register(
            profile,
            Path(sys.executable),
            codex_home=home,
            skills_home=tmp_path / "skills",
            skill_source=runtime_asset("qq-research/SKILL.md"),
        )
    assert target.read_bytes() == before
    assert not (tmp_path / "skills/qq-research/SKILL.md").exists()
    assert not (profile.parent / "integration.json").exists()


def test_foreign_configuration_and_changed_registration_not_overwritten(tmp_path):
    profile = profile_at(tmp_path)
    home = tmp_path / "codex"
    home.mkdir()
    target = home / "config.toml"
    original = '[mcp_servers.qqKnowledge]\ncommand="foreign"\n'
    target.write_text(original)
    with pytest.raises(integration.IntegrationError, match="same_name_conflict"):
        integration.register(profile, Path(sys.executable), codex_home=home)
    assert target.read_text() == original
    target.write_text("")
    integration.register(profile, Path(sys.executable), codex_home=home)
    target.write_text(original)
    with pytest.raises(integration.IntegrationError, match="configuration_changed_manual_review"):
        integration.remove(profile)
    assert target.read_text() == original


def test_profile_revocation_on_existing_stdio_session(tmp_path):
    profile = profile_at(tmp_path)
    assert import_jsonl(runtime_asset("demo.jsonl"), profile_settings(profile))["imported"] == 3

    async def run():
        with open(os.devnull, "w") as errors:
            async with stdio_client(
                StdioServerParameters(
                    command=sys.executable,
                    args=["-I", "-m", "qq_knowledge.cli", "--profile", str(profile), "serve"],
                ),
                errlog=errors,
            ) as (r, w):
                async with ClientSession(r, w) as client:
                    await client.initialize()
                    assert not (
                        await client.call_tool("qq_get_entry", {"uid": "msg:10002:201"})
                    ).isError
                    save_profile(profile, mode="offline", groups="10001", authorized=True)
                    denied = await client.call_tool("qq_get_entry", {"uid": "msg:10002:201"})
                    assert "Kubernetes" not in denied.model_dump_json()
                    search = await client.call_tool(
                        "qq_search", {"query": "Kubernetes", "group_id": "10002"}
                    )
                    assert search.isError
                    sources = await client.call_tool("qq_sources", {})
                    assert "10002" not in sources.model_dump_json()

    asyncio.run(asyncio.wait_for(run(), 40))
    # Revocation hides old data; it does not claim physical deletion.
    save_profile(profile, mode="offline", groups="10001,10002", authorized=True)
    with KnowledgeBase(profile_settings(profile)) as db:
        assert db.get("msg:10002:201")


def test_actual_stdio_diagnostics(tmp_path):
    profile = profile_at(tmp_path)
    import_jsonl(runtime_asset("demo.jsonl"), profile_settings(profile))
    status = check_mcp(server_executable(), profile)
    assert status == {
        "mcp_ok": True,
        "tool_count": 6,
        "authorized_groups": 2,
        "messages": 3,
        "files": 0,
    }


@pytest.mark.skipif(os.name != "nt", reason="Windows desktop and locally installed Codex")
def test_official_codex_registration_isolated_home(tmp_path):
    codex = integration.discover_codex()
    if not codex:
        pytest.skip("Codex CLI not installed")
    profile = profile_at(tmp_path)
    result = integration.register(
        profile, server_executable(), codex=codex, codex_home=tmp_path / "codex"
    )
    assert result["method"] == "official_cli"
    integration.remove(profile)


@pytest.mark.skipif(os.name != "nt", reason="Windows GUI")
def test_wizard_constructs_without_network_or_registration(tmp_path, monkeypatch):
    import tkinter as tk

    from qq_knowledge import wizard

    def forbidden(*args, **kwargs):
        raise AssertionError("Opening wizard must not access QQ or change Codex")

    monkeypatch.setattr(wizard, "NapCatClient", forbidden)
    monkeypatch.setattr(wizard, "register", forbidden)
    root = tk.Tk()
    root.withdraw()
    try:
        ui = wizard.Wizard(root, folder=tmp_path / "private")
        root.update()
        assert ui.mode.get() == "offline" and not ui.authorized.get()
        assert not ui.profile.exists()
    finally:
        root.destroy()


def test_user_errors_do_not_expose_exception_details():
    marker = "private synthetic text"
    for exc in (ValueError(marker), OSError(marker), RuntimeError(marker)):
        assert marker not in friendly_error(exc)


@pytest.mark.skipif(os.name != "nt", reason="Windows WriteFile failure injection")
def test_atomic_write_failure_cleans_private_temporary_files(tmp_path, monkeypatch):
    import win32file
    from qq_knowledge.profile import private_write

    profile = profile_at(tmp_path)
    original = profile.read_bytes()

    def fail(*args):
        raise OSError("synthetic write failure")

    monkeypatch.setattr(win32file, "WriteFile", fail)
    with pytest.raises(OSError):
        private_write(profile, b"synthetic")
    assert profile.read_bytes() == original
    assert not list(profile.parent.glob("*.tmp"))
    config = tmp_path / "config.toml"
    config.write_bytes(b"# unchanged")
    with pytest.raises(OSError):
        integration._atomic_config(config, b"# unchanged", b"# updated")
    assert config.read_bytes() == b"# unchanged"
    assert not list(tmp_path.glob("*.tmp"))


def test_existing_skill_conflict_preserves_user_files(tmp_path):
    profile = profile_at(tmp_path)
    home = tmp_path / "codex"
    home.mkdir()
    config = home / "config.toml"
    config.write_text('# user config\nmodel="existing"\n')
    before = config.read_bytes()
    skills = tmp_path / "skills"
    other = skills / "qq-research" / "SKILL.md"
    other.parent.mkdir(parents=True)
    other.write_text("User-owned skill")
    with pytest.raises(integration.IntegrationError, match="existing_skill_conflict"):
        integration.register(
            profile,
            Path(sys.executable),
            codex_home=home,
            skills_home=skills,
            skill_source=runtime_asset("qq-research/SKILL.md"),
        )
    assert config.read_bytes() == before
    assert other.read_text() == "User-owned skill"
    assert not integration.registration_status(profile)
