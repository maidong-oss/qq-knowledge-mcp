"""Synthetic payloads: ownership, versioning, consent, transactions and deletion."""

import json
import os
from pathlib import Path

import pytest
import tomlkit
from qq_knowledge import install, integration
from qq_knowledge.bundle import MANIFEST, BundleError, verify_bundle, write_manifest
from qq_knowledge.desktop import runtime_asset
from qq_knowledge.profile import private_write
from qq_knowledge.storage import secure_directory


def bundle(folder, version="0.2.0rc3", skill="public synthetic skill"):
    folder.mkdir(parents=True)
    for name in ("qqk.exe", "QQKnowledge.exe", "_internal/assets/qq-research/SKILL.md"):
        p = folder / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(skill if name.endswith(".md") else "synthetic executable")
    (folder / "_internal/assets/demo.jsonl").write_bytes(runtime_asset("demo.jsonl").read_bytes())
    write_manifest(folder, version)
    return folder


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setattr(integration, "discover_codex", lambda: None)
    home = tmp_path / "自定义 Codex"
    monkeypatch.setenv("CODEX_HOME", str(home))
    private_write(home / "config.toml", b'# Keep this comment\nmodel = "synthetic"\n')
    return dict(
        root=tmp_path / "程序",
        profile=tmp_path / "private/profile.json",
        skills_home=tmp_path / "skills",
        confirmed=True,
        health_check=lambda *args: {"mcp_ok": True},
    )


def config():
    return integration.resolve_codex_home() / "config.toml"


def test_consent_and_integrity_before_install(tmp_path, env):
    source = bundle(tmp_path / "source")
    with pytest.raises(install.InstallError, match="confirmation_required"):
        install.install_bundle(source, **{**env, "confirmed": False}, demo=True)
    assert not env["root"].exists()

    (source / "qqk.exe").write_text("changed")
    with pytest.raises(BundleError):
        install.install_bundle(source, **env, demo=True)
    assert not env["root"].exists()


def test_program_and_data_cannot_overlap(tmp_path, env):
    with pytest.raises(install.InstallError, match="directories_must_be_separate"):
        install.install_bundle(
            bundle(tmp_path / "source"),
            **{**env, "profile": env["root"] / "private/profile.json"},
            demo=True,
        )
    assert not env["root"].exists()


@pytest.mark.parametrize(
    "relation",
    ["equal", "target_inside_source", "source_inside_target", "dot_target", "dot_source"],
)
def test_normalized_source_install_overlap_rejected_before_mutation(
    tmp_path, env, monkeypatch, relation
):
    source = bundle(tmp_path / "source")
    target = env["root"]
    if relation == "equal":
        target = source
    elif relation == "target_inside_source":
        target = source / "new-install"
    elif relation == "source_inside_target":
        target = tmp_path
    elif relation == "dot_target":
        target = source / ".." / "source" / "new-install"
    elif relation == "dot_source":
        source = source / ".." / "source"
        target = tmp_path / "source" / "new-install"
    before = {p.relative_to(tmp_path): p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}

    def forbidden(*args, **kwargs):
        raise AssertionError("Overlapping install must not copy or mutate private state")

    monkeypatch.setattr(install.shutil, "copytree", forbidden)
    monkeypatch.setattr(install, "secure_directory", forbidden)
    with pytest.raises(install.InstallError, match="source_install_directories_overlap") as exc:
        install.install_bundle(source, **{**env, "root": target}, demo=True)
    assert exc.value.exit_code == 4
    assert before == {
        p.relative_to(tmp_path): p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()
    }
    assert not env["profile"].parent.exists()


@pytest.mark.skipif(os.name != "nt", reason="Windows case-insensitive paths")
def test_windows_case_alias_cannot_hide_source_overlap(tmp_path, env):
    source = bundle(tmp_path / "source")
    with pytest.raises(install.InstallError, match="source_install_directories_overlap"):
        install.install_bundle(
            source, **{**env, "root": Path(str(source).upper()) / "new-install"}, demo=True
        )
    assert not (source / "new-install").exists()


def test_program_only_preserves_configuration_required_state(tmp_path, env):
    source = bundle(tmp_path / "source")
    before = config().read_bytes()
    result = install.install_bundle(source, **env, program_only=True)
    assert result["status"] == "configuration_required"
    assert not result["registered"] and result["mcp_ok"]
    assert config().read_bytes() == before
    assert not env["profile"].exists()
    assert not env["skills_home"].exists()


def test_idempotent_upgrade_and_uninstall_preserves_data(tmp_path, env):
    v2 = bundle(tmp_path / "v2", "0.2.0rc2", "synthetic v2")
    v3 = bundle(tmp_path / "v3", skill="synthetic v3")
    first = install.install_bundle(v2, **env, demo=True)
    original_data = env["profile"].read_bytes()
    first_config = config().read_bytes()
    second = install.install_bundle(v2, **env, demo=True)
    assert second["executable"] == first["executable"]
    assert config().read_bytes() == first_config
    upgraded = install.install_bundle(v3, **env)
    assert upgraded["previous_version"] == "0.2.0rc2"
    assert env["profile"].read_bytes() == original_data
    skill = env["skills_home"] / "qq-research/SKILL.md"
    assert skill.read_text() == "synthetic v3"
    assert Path(first["executable"]).exists()  # No in-place replacement.
    with pytest.raises(install.InstallError, match="downgrade_refused"):
        install.install_bundle(v2, **env)
    result = install.uninstall(root=env["root"], confirmed=True)
    assert result["status"] == "uninstalled"
    assert not skill.exists()
    assert env["profile"].exists()
    assert (env["profile"].parent / "index.sqlite3").exists()
    assert "qqKnowledge" not in tomlkit.parse(config().read_text()).get("mcp_servers", {})
    assert "# Keep this comment" in config().read_text()
    assert install.uninstall(root=env["root"], confirmed=True)["status"] == "uninstalled"


def test_health_failure_does_not_change_registration(tmp_path, env):
    v2 = bundle(tmp_path / "v2", "0.2.0rc2")
    v3 = bundle(tmp_path / "v3")
    install.install_bundle(v2, **env, demo=True)
    before = config().read_bytes()
    with pytest.raises(install.InstallError, match="mcp_health_failed"):
        install.install_bundle(v3, **{**env, "health_check": lambda *a: {"mcp_ok": False}})
    assert config().read_bytes() == before
    assert not (env["root"] / "management/transaction.json").exists()


def test_state_failure_rolls_back_config_skill_and_ownership(tmp_path, env, monkeypatch):
    v2 = bundle(tmp_path / "v2", "0.2.0rc2", "synthetic v2")
    v3 = bundle(tmp_path / "v3", skill="synthetic v3")
    install.install_bundle(v2, **env, demo=True)
    paths = [
        config(),
        env["skills_home"] / "qq-research/SKILL.md",
        env["profile"].parent / "integration.json",
        env["root"] / "management/install-state.json",
    ]
    before = {p: p.read_bytes() for p in paths}
    original = install.private_write

    def fail_state(path, data):
        if path.name == "install-state.json":
            raise OSError("synthetic failure")
        original(path, data)

    monkeypatch.setattr(install, "private_write", fail_state)
    with pytest.raises(OSError):
        install.install_bundle(v3, **env)
    assert all(p.read_bytes() == content for p, content in before.items())
    assert not (env["root"] / "management/transaction.json").exists()


def test_modified_skill_and_program_require_explicit_confirmation(tmp_path, env):
    source = bundle(tmp_path / "source")
    first = install.install_bundle(source, **env, demo=True)
    skill = env["skills_home"] / "qq-research/SKILL.md"
    skill.write_text("user customized")
    with pytest.raises(integration.IntegrationError, match="existing_skill_conflict"):
        install.install_bundle(source, **env)
    assert skill.read_text() == "user customized"
    install.install_bundle(source, **env, replace_modified_skill=True)
    program = Path(first["executable"])
    program.write_text("modified program")
    with pytest.raises(install.InstallError, match="installed_files_modified"):
        install.install_bundle(source, **env)
    repaired = install.install_bundle(source, **env, repair=True)
    assert repaired["executable"] != str(program)
    result = install.uninstall(root=env["root"], confirmed=True)
    assert result["modified_files_retained"] == 1
    assert program.read_text() == "modified program"


def test_delete_data_needs_separate_consent(tmp_path, env):
    install.install_bundle(bundle(tmp_path / "source"), **env, demo=True)
    with pytest.raises(install.InstallError, match="data_deletion_confirmation"):
        install.uninstall(root=env["root"], confirmed=True, delete_data=True)
    assert env["profile"].exists()
    result = install.uninstall(
        root=env["root"], confirmed=True, delete_data=True, confirm_delete_data=True
    )
    assert not result["retained_data"]
    assert not env["profile"].exists()
    assert not (env["profile"].parent / "index.sqlite3").exists()


def test_lock_and_crash_journal_fail_closed(tmp_path, env):
    source = bundle(tmp_path / "source")
    with install.installation_lock(env["root"]):
        with pytest.raises(install.InstallError, match="installation_busy"):
            install.install_bundle(source, **env, demo=True)
    private_write(env["root"] / "management/transaction.json", b'{"schema":1,"files":[]}')
    with pytest.raises(install.InstallError, match="recovery_required"):
        install.install_bundle(source, **env, demo=True)
    assert not env["profile"].exists()


@pytest.mark.parametrize("name", ["../escape", "/absolute", "C:/escape", "bad\\path", "trailing."])
def test_manifest_paths_rejected(tmp_path, name):
    source = bundle(tmp_path / "source")
    path = source / MANIFEST
    manifest = json.loads(path.read_text())
    manifest["files"][name] = "0" * 64
    path.write_text(json.dumps(manifest))
    with pytest.raises(BundleError):
        verify_bundle(source)


def test_extra_files_and_rollback_concurrent_change(tmp_path):
    source = bundle(tmp_path / "source")
    (source / "extra.txt").write_text("extra")
    with pytest.raises(BundleError):
        verify_bundle(source)
    management = tmp_path / "private"
    secure_directory(management)
    transaction = install.Transaction(management)
    target = management / "sample.txt"
    transaction.plan(target, None, b"installer")
    target.write_bytes(b"user concurrent edit")
    with pytest.raises(install.InstallError, match="manual_review"):
        transaction.rollback()
    assert target.read_bytes() == b"user concurrent edit"
    assert transaction.path.exists()


def test_installer_demo_marker_is_transactional_and_preserved_on_update(tmp_path, env):
    from qq_knowledge.onboarding import home_status

    source = bundle(tmp_path / "source")
    install.install_bundle(source, **env, demo=True)
    state = home_status(env["profile"])
    assert state["is_demo"] and state["messages"] == 3
    receipt = env["profile"].parent / "last-sync.json"
    original = receipt.read_bytes()
    install.install_bundle(source, **env)
    assert receipt.read_bytes() == original
    install.uninstall(root=env["root"], confirmed=True)
    assert receipt.read_bytes() == original  # Default removal retains knowledge and its provenance.


@pytest.mark.parametrize("previous", [None, b'{"groups":{}}'])
def test_failed_demo_install_restores_previous_activity(tmp_path, env, previous):
    receipt = env["profile"].parent / "last-sync.json"
    if previous is not None:
        private_write(receipt, previous)
    with pytest.raises(install.InstallError, match="mcp_health_failed"):
        install.install_bundle(
            bundle(tmp_path / "source"),
            **{**env, "health_check": lambda *args: {"mcp_ok": False}},
            demo=True,
        )
    assert not env["profile"].exists()
    if previous is None:
        assert not receipt.exists()
    else:
        assert receipt.read_bytes() == previous
