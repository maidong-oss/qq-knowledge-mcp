"""Version identity and safe ordering for the onboarding2 release candidate."""

import json
import tomllib
from pathlib import Path

import pytest
from packaging.version import Version
from qq_knowledge import RELEASE_VERSION, __version__, install, integration
from qq_knowledge.bundle import BundleError, version_key, write_manifest
from qq_knowledge.desktop import runtime_asset
from qq_knowledge.profile import private_write


def make_bundle(folder, version):
    folder.mkdir(parents=True)
    for name in ("qqk.exe", "QQKnowledge.exe", "_internal/assets/qq-research/SKILL.md"):
        p = folder / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("Synthetic release test", encoding="utf-8")
    (folder / "_internal/assets/demo.jsonl").write_bytes(runtime_asset("demo.jsonl").read_bytes())
    write_manifest(folder, version)
    return folder


def test_version_identity():
    root = Path(__file__).resolve().parents[1]
    project = tomllib.loads(
        (root / "plugins/qq-knowledge/pyproject.toml").read_text(encoding="utf-8")
    )
    plugin = json.loads((root / "plugins/qq-knowledge/plugin.json").read_text(encoding="utf-8"))
    assert project["project"]["version"] == __version__ == "0.2.0rc3"
    assert plugin["version"] == "0.2.0-rc.3-onboarding2"
    assert RELEASE_VERSION == "0.2.0-rc.3-onboarding2"
    installer_text = (root / "packaging/windows/installer.iss").read_text(encoding="utf-8")
    assert "AppVersion={#ReleaseVersion}" in installer_text
    assert Version(__version__).is_prerelease
    agent_builder = (root / "scripts/prepare_agent_bundle.py").read_text(encoding="utf-8")
    assert "RELEASE_VERSION" in agent_builder and "{RELEASE_VERSION}" in agent_builder
    for relative in (
        "packaging/windows/installer.iss",
        "scripts/build_windows.ps1",
        "README.md",
        "README.en.md",
        "docs/RELEASE_NOTES.md",
    ):
        assert RELEASE_VERSION in (root / relative).read_text(encoding="utf-8")


def test_ordering_legacy_and_candidate_releases():
    ordered = [
        "0.2.0rc1",
        "0.2.0rc2",
        "0.2.0rc3",
        "0.2.0rc4",
        "0.2.0",
        "0.2.1rc1",
    ]
    assert sorted(ordered, key=version_key) == ordered


@pytest.mark.parametrize(
    "invalid",
    [
        "",
        "0.2.0rc3.post",
        "0.2.0rc3.post2/../../etc",
        "0.2.0rc3.post2+other",
        "0.2.0.post2",
        "0.2.0rc" + "9" * 100,
        "０.2.0rc3",
        "0.2.0rc3\n",
    ],
)
def test_rejects_unsafe_or_unrecognized_version(invalid):
    with pytest.raises(BundleError):
        version_key(invalid)


def test_old_version_upgrade_and_downgrade_rejection(tmp_path, monkeypatch):
    monkeypatch.setattr(integration, "discover_codex", lambda: None)
    codex = tmp_path / "codex"
    private_write(codex / "config.toml", b'model = "synthetic"\n')
    options = dict(
        root=tmp_path / "program",
        profile=tmp_path / "data/profile.json",
        skills_home=tmp_path / "skills",
        codex_home=codex,
        confirmed=True,
        health_check=lambda *args: {"mcp_ok": True},
    )
    previous = make_bundle(tmp_path / "previous", "0.2.0rc2")
    new = make_bundle(tmp_path / "new", "0.2.0rc3")
    install.install_bundle(previous, **options, demo=True)
    before_profile = options["profile"].read_bytes()
    updated = install.install_bundle(new, **options)
    assert updated["version"] == __version__ and updated["previous_version"] == "0.2.0rc2"
    assert options["profile"].read_bytes() == before_profile
    before_config = (codex / "config.toml").read_bytes()
    with pytest.raises(install.InstallError, match="downgrade_refused"):
        install.install_bundle(previous, **options)
    assert options["profile"].read_bytes() == before_profile
    assert (codex / "config.toml").read_bytes() == before_config
