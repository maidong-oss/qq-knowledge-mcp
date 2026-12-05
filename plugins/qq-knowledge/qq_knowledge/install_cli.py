"""Noninteractive install interface. Missing consent is an explicit nonzero result."""

import argparse
import json
import sys
from pathlib import Path

from .bundle import BundleError, verify_bundle
from .install import InstallError, install_bundle, install_directory, uninstall
from .integration import IntegrationError
from .profile import data_directory

MESSAGES = {
    "source_install_directories_overlap": "安装包目录与程序安装目录不能相同或互相包含。请完整解压到独立目录，再选择另一个长期安装目录。",
    "program_data_directories_must_be_separate": "程序目录与知识库目录必须分开，不能相互包含。",
    "mcp_health_failed": "MCP 自检失败，本次未切换 Codex 接入。请检查安全软件、程序依赖和目录权限。",
    "skills_home_changed_remove_previous_integration_first": "Skill 位置与原接入不同。请先移除旧接入再更改位置。",
    "unknown_legacy_installation_confirm_repair": "旧安装内容不在已验证版本清单中。核对来源后，可明确指定 --repair-confirmed 安装新副本；原文件保留。",
    "confirmation_required": "需要确认安装或卸载。请取得用户授权后传入 --confirm。",
    "group_authorization_required": "尚未配置授权群。请打开向导，或明确选择 --demo / --authorize-groups。",
    "existing_authorization_preserved_use_wizard": "已有授权配置已保留；如需更改群，请在向导中确认。",
    "data_deletion_confirmation_required": "删除个人数据需要同时指定 --delete-data --confirm-delete-data。",
    "checksum_mismatch": "SHA256 校验失败，安装已停止。请从可信来源重新下载完整安装包。",
    "installed_files_modified_confirm_repair": "已安装程序发生变化。请先备份核对，再用 --repair-confirmed 创建新副本修复；旧副本保留。",
    "existing_skill_conflict": "已安装 Skill 有用户修改或来源不明。本次未覆盖；核对后可明确指定 --replace-skill-confirmed，旧内容会备份。",
    "same_name_conflict": "Codex 中已有非本程序管理的同名 MCP，本次未覆盖。",
    "codex_home_changed_remove_previous_integration_first": "CODEX_HOME 与旧注册位置不同。请先移除原接入，再重新安装。",
    "installation_busy": "另一个安装操作正在运行，请稍后重试。",
    "recovery_required": "上次操作留有恢复记录，请按恢复说明核对，不能覆盖未完成事务。",
    "rollback_requires_manual_review": "回滚遇到并发修改或权限问题，已保留恢复记录。请按恢复说明人工核对。",
    "downgrade_refused": "检测到较新版本，已拒绝自动降级。",
    "existing_integration_requires_full_update": "已有 Codex 接入，请执行完整更新以保留兼容注册。",
}


def main(argv=None):
    if sys.stdout is not None:
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="QQ Knowledge 安装管理（无 QQ 写操作）")
    parser.add_argument("action", choices=["install", "update", "uninstall", "verify", "status"])
    parser.add_argument("--source", type=Path)
    parser.add_argument("--install-dir", type=Path)
    parser.add_argument("--data-dir", type=Path)
    parser.add_argument("--codex-home", type=Path)
    parser.add_argument("--skills-home", type=Path)
    parser.add_argument("--confirm", action="store_true")
    parser.add_argument("--non-interactive", action="store_true")
    parser.add_argument("--program-only", action="store_true")
    parser.add_argument("--demo", action="store_true")
    parser.add_argument("--authorize-groups")
    parser.add_argument("--replace-skill-confirmed", action="store_true")
    parser.add_argument("--repair-confirmed", action="store_true")
    parser.add_argument("--delete-data", action="store_true")
    parser.add_argument("--confirm-delete-data", action="store_true")
    args = parser.parse_args(argv)
    try:
        root = (args.install_dir or install_directory()).absolute()
        if args.action == "verify":
            manifest = verify_bundle(args.source or Path(sys.executable).parent)
            result = {
                "status": "verified",
                "version": manifest["version"],
                "message": "文件校验通过；SHA256 不能证明发布者身份。",
            }
        elif args.action == "uninstall":
            result = uninstall(
                root=root,
                confirmed=args.confirm,
                delete_data=args.delete_data,
                confirm_delete_data=args.confirm_delete_data,
            )
            result["message"] = (
                "Codex 接入已移除；个人数据默认保留。"
                if result["retained_data"]
                else "已处理明确要求删除的本地数据。"
            )
        elif args.action == "status":
            from .install import _read_state

            result = _read_state(root / "management") if root.exists() else {}
            result = {
                "status": "installed" if result.get("active") else "not_installed",
                "version": result.get("version"),
            }
        else:
            result = install_bundle(
                args.source or Path(sys.executable).parent,
                root=root,
                profile=(args.data_dir or data_directory()) / "profile.json",
                confirmed=args.confirm,
                program_only=args.program_only,
                demo=args.demo,
                groups=args.authorize_groups,
                codex_home=args.codex_home,
                skills_home=args.skills_home,
                replace_modified_skill=args.replace_skill_confirmed,
                repair=args.repair_confirmed,
            )
            result["message"] = (
                "安装与 MCP 健康检查成功，请重启 Codex。"
                if result["registered"]
                else "程序已安装；请打开向导完成授权及 Codex 接入。"
            )
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return (
            5
            if result["status"] == "cleanup_pending"
            else 3
            if result["status"] == "configuration_required"
            else 0
        )
    except Exception as exc:
        code = getattr(
            exc,
            "code",
            str(exc) if isinstance(exc, (BundleError, IntegrationError)) else "operation_failed",
        )
        print(
            json.dumps(
                {
                    "status": "failed",
                    "code": code if code in MESSAGES else type(exc).__name__,
                    "message": MESSAGES.get(
                        code, "操作未完成。请检查权限、完整安装包及验证报告；不会显示私有异常内容。"
                    ),
                },
                ensure_ascii=False,
            )
        )
        return (
            exc.exit_code
            if isinstance(exc, InstallError)
            else 4
            if isinstance(exc, IntegrationError)
            else 2
        )
