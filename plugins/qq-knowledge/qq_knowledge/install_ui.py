"""Small installer front end shared by Inno bootstrap and ZIP double-click."""

import os
import queue
import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk

from . import RELEASE_VERSION
from .install import install_bundle, install_directory, uninstall
from .install_cli import MESSAGES
from .integration import discover_codex, resolve_codex_home
from .profile import data_directory


def main(action="install", source: Path | None = None, *, self_test=False):
    source = source or Path(sys.executable).parent
    root = tk.Tk()
    root.title(f"QQ Knowledge v{RELEASE_VERSION} · 安装管理")
    root.geometry("740x660")
    frame = ttk.Frame(root, padding=24)
    frame.pack(fill="both", expand=True)
    ttk.Label(
        frame, text="QQ Knowledge · 安装与更新", font=("Microsoft YaHei UI", 20, "bold")
    ).pack(anchor="w", pady=10)
    ttk.Label(frame, text="完全只读。程序与个人知识库分开保存；不会登录 QQ。", wraplength=680).pack(
        anchor="w"
    )
    operation = tk.StringVar(value=action)
    ttk.Radiobutton(frame, text="安装 / 更新 / 修复", variable=operation, value="install").pack(
        anchor="w"
    )
    ttk.Radiobutton(frame, text="卸载", variable=operation, value="uninstall").pack(anchor="w")
    target = tk.StringVar(value=str(install_directory()))
    ttk.Label(frame, text="长期安装目录").pack(anchor="w", pady=(14, 2))
    ttk.Entry(frame, textvariable=target).pack(fill="x")
    ttk.Label(
        frame,
        text=f"Codex 配置：{resolve_codex_home()}\n"
        + (
            "已发现 Codex"
            if discover_codex()
            else "未发现 Codex CLI；可合并配置，仍需自行安装 Codex"
        ),
        wraplength=680,
    ).pack(anchor="w", pady=12)
    mode = tk.StringVar(
        value="existing" if (data_directory() / "profile.json").exists() else "configure"
    )
    for value, label in [
        ("configure", "先安装程序，再打开配置向导授权"),
        ("demo", "授权虚构演示群并接入 Codex（不连接 QQ）"),
        ("existing", "保留已有授权与索引并接入/更新 Codex"),
    ]:
        ttk.Radiobutton(frame, text=label, value=value, variable=mode).pack(anchor="w", pady=3)
    consent = tk.BooleanVar()
    replace = tk.BooleanVar()
    repair = tk.BooleanVar()
    delete = tk.BooleanVar()
    ttk.Checkbutton(
        frame, text="我确认本次安装/更新及所选 Codex 与 Skill 变更，或卸载操作", variable=consent
    ).pack(anchor="w", pady=8)
    ttk.Checkbutton(
        frame, text="我已核对：允许备份并替换用户修改过的 Skill", variable=replace
    ).pack(anchor="w")
    ttk.Checkbutton(frame, text="修复已修改的程序：创建新副本，保留原文件", variable=repair).pack(
        anchor="w"
    )
    ttk.Checkbutton(frame, text="卸载时删除本地知识库和授权配置（默认保留）", variable=delete).pack(
        anchor="w"
    )
    status = tk.StringVar(value="请确认选项后继续。")
    ttk.Label(frame, textvariable=status, wraplength=680).pack(anchor="w", pady=16)
    events = queue.Queue()
    busy = False
    exit_status = 3

    def execute():
        nonlocal busy
        if busy:
            return
        if not consent.get():
            status.set("请先明确确认本次操作。")
            return
        values = (
            Path(target.get()),
            mode.get(),
            replace.get(),
            repair.get(),
            delete.get(),
            operation.get(),
        )
        if (
            values[5] == "uninstall"
            and values[4]
            and not messagebox.askyesno(
                "确认删除",
                "删除知识库不能撤销；磁盘与外部备份残留不会自动擦除。继续？",
                parent=root,
            )
        ):
            return
        busy = True
        status.set("正在校验、备份并执行操作，请稍候…")

        def worker():
            try:
                if values[5] == "uninstall":
                    result = uninstall(
                        root=values[0],
                        confirmed=True,
                        delete_data=values[4],
                        confirm_delete_data=values[4],
                    )
                else:
                    result = install_bundle(
                        source,
                        root=values[0],
                        profile=data_directory() / "profile.json",
                        confirmed=True,
                        program_only=values[1] == "configure",
                        demo=values[1] == "demo",
                        replace_modified_skill=values[2],
                        repair=values[3],
                    )
                events.put((True, result))
            except Exception as exc:
                events.put(
                    (
                        False,
                        MESSAGES.get(
                            str(exc),
                            "操作未完成。请核对完整安装包、权限和恢复说明；原配置不会被强制覆盖。",
                        ),
                    )
                )

        threading.Thread(target=worker, daemon=True).start()

    def poll():
        nonlocal busy, exit_status
        try:
            ok, result = events.get_nowait()
            busy = False
            if not ok:
                exit_status = 2
                status.set(result)
            elif result["status"] in ("uninstalled", "not_installed", "cleanup_pending"):
                exit_status = 5 if result.get("pending_files") else 0
                status.set(
                    "接入已移除，数据按所选设置保留/删除。"
                    if not result.get("pending_files")
                    else "接入已移除，部分程序仍被占用。关闭 Codex 后从外部 ZIP 再运行卸载脚本。"
                )
            else:
                needs_configuration = result[
                    "status"
                ] == "configuration_required" or not result.get("registered")
                exit_status = 3 if needs_configuration else 0
                status.set(
                    "程序已安装，Codex 接入尚未完成。请打开配置向导完成授权与接入。"
                    if needs_configuration
                    else "程序安装与 MCP 自检通过，Codex 接入已完成。重启 Codex 后使用。"
                )
                title = "程序已安装，仍需配置" if needs_configuration else "安装与接入完成"
                prompt = (
                    "目前仅完成程序安装。是否打开配置向导完成授权与 Codex 接入？"
                    if needs_configuration
                    else "是否打开长期目录中的配置向导？"
                )
                if messagebox.askyesno(title, prompt, parent=root):
                    subprocess.Popen(
                        [result["executable"], "--gui"],
                        creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
                    )
        except queue.Empty:
            pass
        root.after(100, poll)

    ttk.Button(frame, text="执行所选操作", command=execute).pack(anchor="w")
    root.protocol(
        "WM_DELETE_WINDOW",
        lambda: status.set("正在执行事务，请等待完成后关闭。") if busy else root.destroy(),
    )
    root.after(100, poll)
    if self_test:
        root.update()
        root.destroy()
        return 0
    root.mainloop()
    return exit_status
