"""Synthetic integration ownership and upgrade regressions."""

import json
import sys
from pathlib import Path

import pytest
import tomlkit
from qq_knowledge import integration
from qq_knowledge.profile import save_profile


def setup(tmp_path):
    profile = tmp_path / "private/profile.json"
    save_profile(profile, mode="offline", groups="10001", authorized=True)
    source = tmp_path / "SKILL.md"
    source.write_text("Synthetic version 1")
    return (
        profile,
        source,
        dict(
            codex_home=tmp_path / "custom-codex",
            skills_home=tmp_path / "skills",
            skill_source=source,
        ),
    )


def test_custom_codex_home(tmp_path, monkeypatch):
    profile, source, kwargs = setup(tmp_path)
    home = kwargs.pop("codex_home")
    monkeypatch.setenv("CODEX_HOME", str(home))
    integration.register(profile, Path(sys.executable), **kwargs)
    assert "qqKnowledge" in tomlkit.parse((home / "config.toml").read_text())["mcp_servers"]
    monkeypatch.setenv("CODEX_HOME", str(tmp_path / "other-codex"))
    with pytest.raises(integration.IntegrationError, match="codex_home_changed"):
        integration.register(profile, Path(sys.executable), **kwargs)
    integration.remove(profile)
    assert "qqKnowledge" not in tomlkit.parse((home / "config.toml").read_text()).get(
        "mcp_servers", {}
    )


def test_owned_skill_upgrade_and_modified_conflict(tmp_path):
    profile, source, kwargs = setup(tmp_path)
    integration.register(profile, Path(sys.executable), **kwargs)
    target = kwargs["skills_home"] / "qq-research/SKILL.md"
    source.write_text("Synthetic version 2")
    integration.register(profile, Path(sys.executable), **kwargs)
    assert target.read_text() == "Synthetic version 2"
    assert any(
        p.read_text() == "Synthetic version 1" for p in profile.parent.glob("skill-backup-*.md")
    )
    target.write_text("Synthetic user edits")
    source.write_text("Synthetic version 3")
    before = (kwargs["codex_home"] / "config.toml").read_bytes()
    with pytest.raises(integration.IntegrationError, match="existing_skill_conflict"):
        integration.register(profile, Path(sys.executable), **kwargs)
    assert target.read_text() == "Synthetic user edits"
    assert (kwargs["codex_home"] / "config.toml").read_bytes() == before
    integration.register(profile, Path(sys.executable), replace_modified_skill=True, **kwargs)
    assert target.read_text() == "Synthetic version 3"
    assert any(
        p.read_text() == "Synthetic user edits" for p in profile.parent.glob("skill-backup-*.md")
    )
    integration.remove(profile)
    assert not target.exists()


def test_skill_upgrade_rollback_restores_previous_version(tmp_path, monkeypatch):
    profile, source, kwargs = setup(tmp_path)
    integration.register(profile, Path(sys.executable), **kwargs)
    target = kwargs["skills_home"] / "qq-research/SKILL.md"
    source.write_text("Synthetic version 2")
    original = integration._atomic_config

    def fail_config(path, *args):
        if path.name == "config.toml":
            raise OSError("synthetic failure")
        return original(path, *args)

    monkeypatch.setattr(integration, "_atomic_config", fail_config)
    with pytest.raises(OSError):
        integration.register(profile, Path(sys.executable), **kwargs)
    assert target.read_text() == "Synthetic version 1"
    state = json.loads((profile.parent / "integration.json").read_text())
    assert state["active"]


def test_relative_codex_home_rejected(monkeypatch):
    monkeypatch.setenv("CODEX_HOME", "relative")
    with pytest.raises(integration.IntegrationError):
        integration.resolve_codex_home()
