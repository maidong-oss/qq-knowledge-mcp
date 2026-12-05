"""Real CMD/standalone lifecycle with isolated synthetic data and no Python/Git on PATH."""

import argparse
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

import tomlkit
from qq_knowledge.diagnostics import check_mcp
from qq_knowledge.storage import secure_directory


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--setup", type=Path)
    parser.add_argument("--legacy-bundle", type=Path)
    parser.add_argument("--previous-bundle", type=Path, help="Managed rc.3 bundle before this fix")
    args = parser.parse_args()
    root = Path(tempfile.mkdtemp(prefix="qqk-agent-acceptance-")) / "private-test"
    secure_directory(root)
    bundle = root / "下载 中文"
    shutil.copytree(args.bundle, bundle)
    app, data, home, skills = (root / n for n in ("program", "private", "custom-codex", "skills"))
    env = {
        k: v
        for k, v in os.environ.items()
        if k.upper()
        in {"SYSTEMROOT", "WINDIR", "TEMP", "TMP", "USERPROFILE", "LOCALAPPDATA", "APPDATA"}
    }
    system32 = Path(os.environ["SYSTEMROOT"]) / "System32"
    env["PATH"] = str(system32) + ";" + str(system32 / "WindowsPowerShell/v1.0")
    env["CODEX_HOME"] = str(home)
    env["QQK_INSTALL_DIR"] = str(app)
    env["QQK_DATA_DIR"] = str(data)
    # Explicit test-only skills path; the real user's files are never passed to the installer.
    flags = ["--non-interactive", "--skills-home", str(skills)]
    results = {}

    def run(script, *extra, expected=0, source_bundle=None):
        proc = subprocess.run(
            [
                str(system32 / "cmd.exe"),
                "/d",
                "/c",
                "call",
                str((source_bundle or bundle) / script),
                *flags,
                *extra,
            ],
            env=env,
            capture_output=True,
            timeout=150,
            check=False,
        )
        # Diagnostics contain only status, never raw output that could expose private data.
        assert proc.returncode == expected, (
            f"{script}: expected {expected}, got {proc.returncode}; "
            + proc.stdout.decode("utf-8", errors="replace")[-1500:]
        )
        return proc

    run("安装QQ知识库.cmd", expected=3)
    assert not app.exists()
    results["consent_required"] = True
    for overlapping in (bundle, bundle / "nested-program", bundle.parent):
        run(
            "安装QQ知识库.cmd", "--confirm", "--demo", "--install-dir", str(overlapping), expected=4
        )
    assert not (bundle / "nested-program").exists()
    assert not (bundle / "management").exists()
    assert not data.exists()
    results["source_target_overlap_rejected"] = True
    run("安装QQ知识库.cmd", "--confirm", "--program-only", expected=3)
    assert not (home / "config.toml").exists()
    assert not (data / "profile.json").exists()
    assert not (skills / "qq-research/SKILL.md").exists()
    assert not json.loads((app / "management/install-state.json").read_text())["registered"]
    results["program_only_requires_configuration"] = True
    run("安装QQ知识库.cmd", "--confirm", "--demo")
    config = home / "config.toml"
    first = config.read_bytes()
    profile = data / "profile.json"
    saved_profile = profile.read_bytes()
    run("安装QQ知识库.cmd", "--confirm", "--demo")
    assert config.read_bytes() == first and profile.read_bytes() == saved_profile
    results["cmd_install_repeat_custom_home"] = True
    doc = tomlkit.parse(config.read_text(encoding="utf-8"))
    exe = Path(doc["mcp_servers"]["qqKnowledge"]["command"])
    status = check_mcp(exe, profile)
    assert status["mcp_ok"] and status["messages"] == 3 and status["tool_count"] == 6
    search = subprocess.run(
        [str(exe), "--profile", str(profile), "search", "连接池"],
        env=env,
        capture_output=True,
        timeout=30,
        check=True,
    )
    assert "qqk://group/10001/message/" in search.stdout.decode("utf-8")
    results["chinese_search_and_six_stdio_tools"] = True
    for option in ("--self-test-gui", "--self-test-installer"):
        subprocess.run(
            [str(exe.with_name("QQKnowledge.exe")), option],
            env=env,
            capture_output=True,
            timeout=30,
            check=True,
        )
    results["both_gui_construction"] = True
    skill = skills / "qq-research/SKILL.md"
    skill.write_text("synthetic user edits", encoding="utf-8")
    run("更新QQ知识库.cmd", "--confirm", expected=4)
    assert skill.read_text() == "synthetic user edits"
    assert config.read_bytes() == first
    run("更新QQ知识库.cmd", "--confirm", "--replace-skill-confirmed")
    assert any(
        p.read_text(encoding="utf-8") == "synthetic user edits"
        for p in data.glob("skill-backup-*.md")
    )
    results["modified_skill_preserved_and_confirmed_replacement"] = True
    original_temp = env["TEMP"]
    blocked_temp = root / "synthetic-not-a-directory"
    blocked_temp.write_bytes(b"synthetic temporary-directory failure")
    env["TEMP"] = str(blocked_temp)
    before_failed_uninstall = config.read_bytes()
    try:
        failed_copy = run("卸载QQ知识库.cmd", "--confirm", expected=2)
        assert "无法准备卸载临时程序" in failed_copy.stdout.decode("utf-8", errors="replace")
    finally:
        env["TEMP"] = original_temp
    assert config.read_bytes() == before_failed_uninstall and profile.exists()
    results["uninstall_stage_failure_preserves_integration"] = True
    # Add an unrelated server after installation; ownership cleanup must retain it.
    config.write_text(config.read_text() + '\n[mcp_servers.syntheticOther]\ncommand="other"\n')
    run("卸载QQ知识库.cmd", "--confirm")
    assert profile.exists() and (data / "index.sqlite3").exists()
    assert set(tomlkit.parse(config.read_text())["mcp_servers"]) == {"syntheticOther"}
    assert not skill.exists()
    run("卸载QQ知识库.cmd", "--confirm")
    results["uninstall_repeat_preserves_data_and_other_server"] = True
    # Tamper with an executable; the CMD gate must refuse before launching it.
    original = (bundle / "qqk.exe").read_bytes()
    (bundle / "qqk.exe").write_bytes(b"synthetic corruption")
    run("安装QQ知识库.cmd", "--confirm", expected=2)
    (bundle / "qqk.exe").write_bytes(original)
    results["checksum_failure_stops_install"] = True

    # A real frozen transaction must roll back newly imported demo data when
    # integration hits an existing user-edited Skill. No injection into runtime.
    rollback_app, rollback_data, rollback_home, rollback_skills = (
        root / n for n in ("rollback-app", "rollback-data", "rollback-home", "rollback-skills")
    )
    secure_directory(rollback_home)
    secure_directory(rollback_skills / "qq-research")
    rollback_config = rollback_home / "config.toml"
    rollback_skill = rollback_skills / "qq-research/SKILL.md"
    rollback_config.write_text('[mcp_servers.syntheticOther]\ncommand="other"\n')
    rollback_skill.write_text("synthetic existing user skill")
    config_before, skill_before = rollback_config.read_bytes(), rollback_skill.read_bytes()
    run(
        "安装QQ知识库.cmd",
        "--confirm",
        "--demo",
        "--install-dir",
        str(rollback_app),
        "--data-dir",
        str(rollback_data),
        "--codex-home",
        str(rollback_home),
        "--skills-home",
        str(rollback_skills),
        expected=4,
    )
    assert rollback_config.read_bytes() == config_before
    assert rollback_skill.read_bytes() == skill_before
    assert not (rollback_data / "profile.json").exists()
    assert not list(rollback_data.glob("index.sqlite3*"))
    assert not (rollback_app / "management/transaction.json").exists()
    assert not (rollback_app / "management/install-state.json").exists()
    results["frozen_failed_install_rolls_back_demo_and_preserves_config_skill"] = True

    if args.previous_bundle:
        previous_source = root / "previous-extracted"
        shutil.copytree(args.previous_bundle, previous_source)
        previous_app, previous_data, previous_home, previous_skills = (
            root / n for n in ("previous-app", "previous-data", "previous-codex", "previous-skills")
        )
        options = [
            "--install-dir",
            str(previous_app),
            "--data-dir",
            str(previous_data),
            "--codex-home",
            str(previous_home),
            "--skills-home",
            str(previous_skills),
        ]
        run(
            "安装QQ知识库.cmd",
            "--confirm",
            "--demo",
            *options,
            source_bundle=previous_source,
        )
        previous_config = previous_home / "config.toml"
        old_command = tomlkit.parse(previous_config.read_text())["mcp_servers"]["qqKnowledge"][
            "command"
        ]
        old_profile = (previous_data / "profile.json").read_bytes()
        run("更新QQ知识库.cmd", "--confirm", *options)
        new_command = tomlkit.parse(previous_config.read_text())["mcp_servers"]["qqKnowledge"][
            "command"
        ]
        assert new_command != old_command and Path(old_command).exists()
        assert (previous_data / "profile.json").read_bytes() == old_profile
        assert check_mcp(Path(new_command), previous_data / "profile.json")["messages"] == 3
        run("卸载QQ知识库.cmd", "--confirm", *options)
        assert (previous_data / "index.sqlite3").exists()
        results["actual_previous_payload_upgrade"] = True

    if args.legacy_bundle:
        from qq_knowledge.desktop import runtime_asset
        from qq_knowledge.importers import import_jsonl
        from qq_knowledge.integration import register
        from qq_knowledge.profile import profile_settings, save_profile

        legacy = root / "legacy-program"
        secure_directory(legacy)
        shutil.copytree(args.legacy_bundle, legacy, dirs_exist_ok=True)
        legacy_profile = root / "legacy-private/profile.json"
        save_profile(legacy_profile, mode="offline", groups="10001,10002", authorized=True)
        import_jsonl(runtime_asset("demo.jsonl"), profile_settings(legacy_profile))
        register(
            legacy_profile,
            legacy / "qqk.exe",
            codex_home=home,
            skills_home=skills,
            skill_source=legacy / "_internal/assets/qq-research/SKILL.md",
        )
        env["QQK_INSTALL_DIR"] = str(legacy)
        env["QQK_DATA_DIR"] = str(legacy_profile.parent)
        run("更新QQ知识库.cmd", "--confirm")
        current = tomlkit.parse(config.read_text())["mcp_servers"]["qqKnowledge"]["command"]
        assert "versions" in Path(current).parts
        assert (legacy / "qqk.exe").exists()  # Original rc.2 remains untouched.
        assert check_mcp(Path(current), legacy_profile)["messages"] == 3
        run("卸载QQ知识库.cmd", "--confirm", "--delete-data", "--confirm-delete-data")
        assert not legacy_profile.exists()
        results["actual_rc2_payload_upgrade_and_explicit_data_removal"] = True

    if args.setup:
        exe_home, exe_app, exe_data, exe_skills = (
            root / n for n in ("exe-codex", "exe-program", "exe-data", "exe-skills")
        )

        def run_setup(app_path, data_path, codex_path, skills_path, mode):
            return subprocess.run(
                [
                    str(args.setup.absolute()),
                    "/VERYSILENT",
                    "/SUPPRESSMSGBOXES",
                    "/NORESTART",
                    "/QQKCONFIRM",
                    mode,
                    f"/QQKROOT={app_path}",
                    f"/QQKDATA={data_path}",
                    f"/QQKCODEXHOME={codex_path}",
                    f"/QQKSKILLSHOME={skills_path}",
                    f"/LOG={root / 'inno.log'}",
                ],
                env=env,
                capture_output=True,
                timeout=180,
                check=False,
            )

        pending = run_setup(exe_app, exe_data, exe_home, exe_skills, "/QQKPROGRAMONLY")
        results["inno_program_only_exit_code"] = pending.returncode
        assert pending.returncode == 3, "EXE program-only status did not match CLI"
        if pending.returncode == 3:
            assert not (exe_home / "config.toml").exists()
            assert not (exe_data / "profile.json").exists()
        proc = run_setup(exe_app, exe_data, exe_home, exe_skills, "/QQKDEMO")
        results["inno_exit_code"] = proc.returncode
        assert proc.returncode == 0, "EXE installation did not complete; inspect private Inno log"
        if proc.returncode == 0:
            current = tomlkit.parse((exe_home / "config.toml").read_text())["mcp_servers"][
                "qqKnowledge"
            ]["command"]
            assert check_mcp(Path(current), exe_data / "profile.json")["messages"] == 3
            env["QQK_INSTALL_DIR"] = str(exe_app)
            env["QQK_DATA_DIR"] = str(exe_data)
            before_profile = (exe_data / "profile.json").read_bytes()
            before_config = (exe_home / "config.toml").read_bytes()
            run(
                "更新QQ知识库.cmd",
                "--confirm",
                "--codex-home",
                str(exe_home),
                "--skills-home",
                str(exe_skills),
            )
            assert (exe_data / "profile.json").read_bytes() == before_profile
            assert (exe_home / "config.toml").read_bytes() == before_config
            results["exe_install_zip_update"] = True
            run("卸载QQ知识库.cmd", "--confirm")
            results["exe_install_zip_uninstall"] = True
            # Independent ZIP-first installation; the EXE must preserve its registration/data.
            zip_app, zip_data, zip_home, zip_skills = (
                root / n
                for n in ("zip-first-app", "zip-first-data", "zip-first-codex", "zip-first-skills")
            )
            env["QQK_INSTALL_DIR"], env["QQK_DATA_DIR"] = str(zip_app), str(zip_data)
            run(
                "安装QQ知识库.cmd",
                "--confirm",
                "--demo",
                "--codex-home",
                str(zip_home),
                "--skills-home",
                str(zip_skills),
            )
            before_profile = (zip_data / "profile.json").read_bytes()
            before_config = (zip_home / "config.toml").read_bytes()
            updated = run_setup(zip_app, zip_data, zip_home, zip_skills, "/QQKDEMO")
            assert updated.returncode == 0, "EXE update of ZIP install did not complete"
            assert (zip_data / "profile.json").read_bytes() == before_profile
            assert (zip_home / "config.toml").read_bytes() == before_config
            run("卸载QQ知识库.cmd", "--confirm")
            assert (zip_data / "profile.json").exists()
            results["zip_install_exe_update_zip_uninstall"] = True
        else:
            results["exe_install_zip_uninstall"] = "blocked; inspect private local Inno log"
    print(json.dumps(results, indent=2))
    print(
        "Synthetic files retained privately for local review. Clean Windows VM and real QQ remain separate."
    )


if __name__ == "__main__":
    main()
