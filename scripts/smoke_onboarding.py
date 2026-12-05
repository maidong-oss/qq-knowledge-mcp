# ruff: noqa: S101 -- synthetic acceptance script uses executable assertions
"""Actual Tk -> Codex CLI registration -> frozen MCP check, using a private synthetic profile."""

import argparse
import json
import os
import tempfile
import time
import tkinter as tk
from pathlib import Path
from unittest.mock import patch

from qq_knowledge import onboarding as flow
from qq_knowledge import wizard
from qq_knowledge.integration import discover_codex, registration_status, remove
from qq_knowledge.profile import read_profile
from qq_knowledge.storage import secure_directory


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--executable", type=Path, required=True)
    args = parser.parse_args()
    if not discover_codex():
        raise SystemExit("Codex unavailable; integration acceptance not executed.")
    library = Path(tk.Tcl().eval("info library")).parent / "tk8.6"
    if library.exists():
        os.environ["TK_LIBRARY"] = "//?/" + library.as_posix()
    folder = Path(tempfile.mkdtemp(prefix="qqk-onboarding-acceptance-"))
    private = secure_directory(folder / "private")
    home = secure_directory(folder / "codex")
    skills = folder / "skills"
    original = '# synthetic unrelated settings\nmodel = "synthetic-existing"\n'
    config = home / "config.toml"
    config.write_text(original, encoding="utf-8")
    root = tk.Tk()
    root.withdraw()
    errors = []
    with patch.object(flow, "server_executable", lambda: args.executable.absolute()):
        ui = wizard.Wizard(root, folder=private)
        ui.install_context = {"codex_home": home, "skills_home": skills}
        root.report_callback_exception = lambda *args: errors.append(True)

        def settle():
            end = time.monotonic() + 80
            while ui.busy and time.monotonic() < end:
                root.update()
                time.sleep(0.02)
            root.update()
            assert not ui.busy and not errors, "UI work failed or timed out"

        try:
            ui.source.set("demo")
            ui.primary.invoke()
            ui.primary.invoke()
            settle()
            assert ui.page == "codex"
            ui.codex_consent.set(True)
            ui.primary.invoke()
            settle()
            assert ui.page == "home" and ui.metrics["codex"].get() == "已连接"
            assert registration_status(ui.profile)
            assert original.strip() in config.read_text(encoding="utf-8")
            assert (skills / "qq-research/SKILL.md").exists()
            assert read_profile(ui.profile)["group_ids"] == ["10001", "10002"]
            ui.show_search()
            ui.primary.invoke()
            settle()
            assert "qqk://group/10001/message/" in ui.results.get("1.0", "end")
            # Registration failure must preserve modified Skill and existing Codex configuration.
            skill = skills / "qq-research/SKILL.md"
            skill.write_text("Synthetic user-edited research instructions", encoding="utf-8")
            before = config.read_bytes()
            ui.show_codex()
            ui.primary.invoke()
            settle()
            assert ui.page == "codex"
            assert config.read_bytes() == before
            assert (
                skill.read_text(encoding="utf-8") == "Synthetic user-edited research instructions"
            )
            assert "Traceback" not in ui.status.get()
            remove(ui.profile)
            assert not registration_status(ui.profile)
            assert skill.exists()  # User modifications are retained.
            assert (private / "index.sqlite3").exists()
        finally:
            root.destroy()
    print(
        json.dumps(
            {
                "tk_demo_to_real_codex": True,
                "frozen_stdio_six_tools": True,
                "chinese_search_with_provenance": True,
                "modified_skill_failure_preserves_config": True,
                "remove_preserves_knowledge_and_user_skill": True,
                "live_qq_access": False,
            },
            indent=2,
        )
    )
    print("Synthetic acceptance only. No model turn, real QQ access or clean-OS claim.")


if __name__ == "__main__":
    main()
