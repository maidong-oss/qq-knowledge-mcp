"""Synthetic frozen-app upgrade/removal smoke; does not claim Inno installation acceptance."""

import argparse
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

import tomlkit
from qq_knowledge.desktop import runtime_asset
from qq_knowledge.importers import import_jsonl
from qq_knowledge.integration import register
from qq_knowledge.profile import profile_settings, save_profile


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--bundle", type=Path, required=True)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="qqk-lifecycle-") as directory:
        root = Path(directory)
        app = root / "program"
        shutil.copytree(args.bundle, app)
        exe = app / "qqk.exe"
        profile = root / "private" / "profile.json"
        save_profile(profile, mode="offline", groups="10001,10002", authorized=True)
        import_jsonl(runtime_asset("demo.jsonl"), profile_settings(profile))
        home = root / "codex"
        home.mkdir()
        config = home / "config.toml"
        config.write_text('[mcp_servers.other]\ncommand="synthetic-other"\n')
        parameters = dict(
            codex_home=home,
            skills_home=root / "skills",
            skill_source=runtime_asset("qq-research/SKILL.md"),
        )
        register(profile, exe, **parameters)
        index = profile.parent / "index.sqlite3"
        before = (profile.read_bytes(), index.read_bytes())
        # Simulated program repair/upgrade, not an installed-version migration.
        (app / "QQKnowledge.exe").unlink()
        shutil.copytree(args.bundle, app, dirs_exist_ok=True)
        assert (profile.read_bytes(), index.read_bytes()) == before
        env = {k: v for k, v in os.environ.items() if not k.startswith("QQK_")}
        env["QQK_DATA_DIR"] = str(profile.parent)
        subprocess.run(
            [str(exe), "--uninstall-integration"],
            env=env,
            capture_output=True,
            timeout=20,
            check=True,
        )
        assert profile.exists() and index.exists()
        assert set(tomlkit.parse(config.read_text())["mcp_servers"]) == {"other"}
        assert not (root / "skills/qq-research/SKILL.md").exists()
        register(profile, exe, **parameters)
        subprocess.run(
            [str(exe), "--uninstall-integration", "--delete-data"],
            env=env,
            capture_output=True,
            timeout=20,
            check=True,
        )
        assert not profile.exists() and not index.exists()
        assert set(tomlkit.parse(config.read_text())["mcp_servers"]) == {"other"}
    print(
        json.dumps(
            {
                "frozen_cleanup": "passed",
                "simulated_upgrade": "passed",
                "inno_installation": "not_tested_by_this_script",
            }
        )
    )


if __name__ == "__main__":
    main()
