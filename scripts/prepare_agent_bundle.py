"""Add no-Python entry scripts and generate the per-file integrity manifest."""

import argparse
from pathlib import Path

from qq_knowledge import RELEASE_VERSION, __version__
from qq_knowledge.bundle import write_manifest


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    helper = (root / "packaging/windows/agent-helper.cmd").read_text(encoding="utf-8")
    (args.folder / "安装助手.cmd").write_text(helper, encoding="utf-8", newline="\r\n")
    for name, action in [
        ("安装QQ知识库.cmd", "install"),
        ("更新QQ知识库.cmd", "update"),
        ("卸载QQ知识库.cmd", "uninstall"),
        ("校验QQ知识库.cmd", "verify"),
    ]:
        script = f'@echo off\nchcp 65001 >nul\nsetlocal DisableDelayedExpansion\ncall "%~dp0安装助手.cmd" {action} %*\nexit /b %errorlevel%\n'
        (args.folder / name).write_text(script, encoding="utf-8", newline="\r\n")
    instructions = f"""QQ Knowledge MCP {RELEASE_VERSION}：只读、显式授权，不是 QQ 聊天机器人。
本包包含完整运行环境，无需 Python、pip 或 Git。
完整解压后双击 安装QQ知识库.cmd；也可按 README 将自然语言指令交给 Codex。
校验：双击 校验QQ知识库.cmd。
仅合成演示的非交互安装：安装QQ知识库.cmd --non-interactive --confirm --demo
保留已有授权的更新：更新QQ知识库.cmd --non-interactive --confirm
卸载但默认保留数据：卸载QQ知识库.cmd --non-interactive --confirm
明确删除数据：另加 --delete-data --confirm-delete-data
自定义路径：--install-dir、--data-dir、--codex-home 或 CODEX_HOME、--skills-home。
授权真实群必须由用户明确同意；脚本不会登录 QQ。
仅安装程序返回 3 表示仍需完成 Codex 配置。
退出码：0 完成；2 完整性或运行失败；3 需确认或配置；4 冲突或恢复需人工核对；5 程序仍被占用。
用户修改过的 Skill 默认不覆盖；明确确认后 --replace-skill-confirmed 会先备份。
修复 --repair-confirmed 创建新副本并保留旧文件。
SHA256 仅校验完整性，不能证明发布者身份；不要绕过 Windows 安全策略。
干净 Windows、正常用户 DPAPI、真实 QQ 和远程 CI 的状态见源码仓库 docs/RELEASE_VALIDATION.md。
"""
    (args.folder / "使用说明.txt").write_text(instructions, encoding="utf-8-sig", newline="\r\n")
    (args.folder / "LICENSE.txt").write_text(
        (root / "LICENSE").read_text(encoding="utf-8"), encoding="utf-8", newline="\r\n"
    )
    write_manifest(args.folder, __version__)
    print("Agent scripts and complete integrity manifest generated")


if __name__ == "__main__":
    main()
