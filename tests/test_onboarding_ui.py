"""Real Tk interaction tests, each in a fresh interpreter; all data are synthetic."""

import os
import subprocess
import sys
from pathlib import Path

import pytest


def exercise(folder, scenario):
    import time
    import tkinter as tk
    from tkinter import ttk

    from qq_knowledge import onboarding as flow
    from qq_knowledge import wizard
    from qq_knowledge.profile import save_profile

    library = Path(tk.Tcl().eval("info library")).parent / "tk8.6"
    if library.exists():
        os.environ["TK_LIBRARY"] = "//?/" + library.as_posix()
    root = tk.Tk()
    root.withdraw()
    if scenario in ("scale125", "scale150"):
        root.tk.call("tk", "scaling", (1.25 if scenario == "scale125" else 1.5) * 96 / 72)
    errors = []
    original = folder / "private" / "profile.json"
    if scenario == "existing":
        save_profile(original, mode="offline", groups="10001", authorized=True)
        before = original.read_bytes()
    with pytest.MonkeyPatch.context() as patch:
        unexpected = []

        def forbidden(*args, **kwargs):
            unexpected.append(True)
            raise AssertionError("Unexpected QQ access or real integration")

        patch.setattr(flow, "probe_service", forbidden)
        patch.setattr(flow, "group_catalog", forbidden)
        patch.setattr(flow, "NapCatClient", forbidden)
        patch.setattr(flow, "discover_codex", lambda: None)
        patch.setattr(flow, "registration_status", lambda p: False)
        ui = wizard.Wizard(root, folder=original.parent)
        root.report_callback_exception = lambda *args: errors.append(args)

        def settle():
            end = time.monotonic() + 8
            while ui.busy and time.monotonic() < end:
                root.update()
                time.sleep(0.02)
            root.update()
            assert not ui.busy, "UI did not finish"
            assert not errors, "Tk callback failed"

        try:
            settle()
            if scenario == "first":
                assert ui.page == "source"
                assert not ui.authorized.get() and not ui.source.get()
                assert not original.exists()
                assert not any(isinstance(w, ttk.Entry) for w in ui.body.winfo_children())
                root.deiconify()
                for size in ("640x520", "1200x900"):
                    root.geometry(size)
                    root.update()
                    assert ui.primary.winfo_y() >= 0
                    assert (
                        ui.primary.winfo_rooty() + ui.primary.winfo_height()
                        <= root.winfo_rooty() + root.winfo_height()
                    )
                ui.source.set("offline")
                ui.primary.focus_force()
                root.event_generate("<Return>")
                root.update()
                assert ui.page == "import"
                ui.back.invoke()
                assert ui.page == "source"
            elif scenario == "missing":
                calls = []
                patch.setattr(
                    flow, "probe_service", lambda url, *, selected: calls.append(selected) or False
                )
                ui.source.set("napcat")
                ui.primary.invoke()
                settle()
                assert calls == [True] and ui.page == "qq"
                assert ui.primary.cget("text") == "重新检测连接"
                assert not original.exists()
            elif scenario in ("groups", "authorize"):
                ui.source.set("napcat")
                ui.show_qq(True)
                ui.primary.invoke()
                assert "先同意" in ui.status.get()
                patch.setattr(flow, "connection_token", lambda *args: "synthetic")
                patch.setattr(
                    flow,
                    "group_catalog",
                    lambda *args, **kwargs: {"groups": {"10001": "合成讨论", "10002": "合成配置"}},
                )
                ui.token.set("synthetic")
                ui.metadata_consent.set(True)
                ui.primary.invoke()
                settle()
                assert ui.page == "groups"
                assert all(not x.get() for x in ui.choices.values())
                ui.primary.invoke()
                assert not original.exists()
                ui.choices["10001"].set(True)
                ui.authorized.set(True)
                if scenario == "groups":
                    ui.url.set("http://127.0.0.1:3001")
                    ui.primary.invoke()
                    assert "连接设置已改变" in ui.status.get() and not original.exists()
                else:
                    from qq_knowledge import profile

                    seen = []
                    patch.setattr(
                        flow,
                        "verify_selected_groups",
                        lambda settings: seen.append(settings.group_ids),
                    )
                    patch.setattr(profile, "protect_token", lambda value: "SYNTHETIC_CIPHERTEXT")
                    ui.primary.invoke()
                    settle()
                    assert seen == [("10001",)]
                    assert profile.read_profile(original)["group_ids"] == ["10001"]
                    assert ui.page == "codex" and not (original.parent / "index.sqlite3").exists()
            elif scenario in ("demo", "existing"):
                ui.show_source()
                ui.source.set("demo")
                ui.primary.invoke()
                assert ui.page == "demo"
                ui.primary.invoke()
                settle()
                assert ui.page == "codex"
                assert flow.home_status(ui.profile)["messages"] == 3
                if scenario == "existing":
                    assert original.read_bytes() == before and ui.profile != original
                if scenario == "existing":
                    ui.connect()
                    assert "不替换原接入" in ui.status.get()
                    ui.primary.invoke()
                    settle()
                else:
                    ui.primary.invoke()
                    settle()
                    assert "先确认" in ui.status.get()
                    ui.codex_consent.set(True)
                    ui.primary.invoke()
                    settle()
                    assert "没有找到 Codex" in ui.status.get()
                    patch.setattr(
                        flow,
                        "connect_codex",
                        lambda *args, **kwargs: {
                            "messages": 3,
                            "registered": True,
                            "mcp_ok": True,
                            "tool_count": 6,
                        },
                    )
                    ui.primary.invoke()
                    settle()
                assert ui.page == "home" and ui.metrics["codex"].get() == "未连接"
                ui.show_search()
                ui.primary.invoke()
                settle()
                assert "qqk://group/10001/message/" in ui.results.get("1.0", "end")
                if scenario == "existing":
                    assert original.read_bytes() == before
            elif scenario == "import":
                path = folder / "synthetic.jsonl"
                path.write_bytes(
                    b'\xff\n{"group_id":"10001","message_id":"a","raw_message":"synthetic"}\n'
                )
                ui.source.set("offline")
                ui.primary.invoke()
                ui.accept_files([path])
                settle()
                assert not original.exists()
                assert not ui.choices["10001"].get()
                ui.choices["10001"].set(True)
                ui.authorized.set(True)
                ui.primary.invoke()
                settle()
                assert ui.page == "import-result"
                assert "失败 1" in ui.status.get()
                assert flow.home_status(ui.profile)["messages"] == 1
            elif scenario in ("cards", "scale125", "scale150", "scroll"):
                root.deiconify()
                root.update()
                assert ui.primary.instate(["disabled"])
                ui.primary.invoke()
                assert ui.page == "source" and not ui.profile.exists()
                for value, card in ui.source_cards.items():
                    for surface in (card, card.title, card.description, card.indicator):
                        surface.event_generate("<Button-1>", x=5, y=5)
                        root.update()
                        assert ui.source.get() == value
                        assert card.cget("background") == "#eef4ff"
                        assert not ui.primary.instate(["disabled"])
                    assert (
                        card.title.winfo_rooty() + card.title.winfo_height()
                        <= card.description.winfo_rooty()
                    )
                    assert (
                        card.description.winfo_rootx() + card.description.winfo_width()
                        <= card.winfo_rootx() + card.winfo_width()
                    )
                assert all(
                    card.cget("background") == "white"
                    for value, card in ui.source_cards.items()
                    if value != ui.source.get()
                )
                ui.source_cards["napcat"].focus_force()
                root.update()
                ui.source_cards["napcat"].event_generate("<Down>")
                root.update()
                assert (
                    ui.source.get() == "offline" and root.focus_get() is ui.source_cards["offline"]
                )
                ui.source_cards["offline"].event_generate("<Return>")
                root.update()
                assert ui.page == "source"
                if scenario == "scroll":
                    root.geometry("1200x900")
                    root.update()
                    assert not ui.scrollbar.winfo_manager()
                    ui.show_groups({"groups": {str(10000 + i): "合成群" for i in range(80)}})
                    root.update()
                    assert ui.scrollbar.winfo_manager() == "pack"
                    assert all(not value.get() for value in ui.choices.values())
                    ui.show_source()
                    root.update()
                    assert not ui.scrollbar.winfo_manager()
                    root.geometry("640x520")
                    root.update()
                    assert ui.scrollbar.winfo_manager() == "pack"
                else:
                    assert (
                        ui.primary.winfo_rooty() + ui.primary.winfo_height()
                        <= root.winfo_rooty() + root.winfo_height()
                    )
                    bounds = ui.canvas.bbox("all")
                    assert bool(ui.scrollbar.winfo_manager()) == (
                        bounds[3] > ui.canvas.winfo_height() + 2
                    )
                if scenario in ("scale125", "scale150"):
                    root.geometry("640x520")
                    root.update()
                    ui.show_import()
                    root.update()
                    for label in ui.body.winfo_children():
                        if isinstance(label, ttk.Label):
                            assert label.winfo_reqwidth() <= ui.canvas.winfo_width()
                    save_profile(original, mode="offline", groups="10001", authorized=True)
                    flow.record_activity(
                        original,
                        "import",
                        {"kind": "messages", "imported": 1, "malformed": 1, "encoding_errors": 1},
                    )
                    ui.show_home()
                    settle()
                    for title, value in ui.metric_widgets:
                        assert int(value.cget("wraplength")) <= max(
                            140, ui.canvas.winfo_width() - title.winfo_reqwidth() - 55
                        )
            elif scenario == "external":
                opened, probes = [], []
                patch.setattr(wizard.webbrowser, "open", lambda url: opened.append(url))
                patch.setattr(
                    flow, "probe_service", lambda url, *, selected: probes.append(selected) or False
                )
                root.update()
                assert not opened and not probes
                ui.source_cards["napcat"].select()
                assert not probes
                ui.primary.invoke()
                settle()
                assert probes == [True] and not opened
                labels = [
                    str(w.cget("text"))
                    for w in ui.body.winfo_children()
                    if isinstance(w, ttk.Label)
                ]
                assert any("尚未连接 QQ 同步服务" in text for text in labels)
                buttons = {
                    w.cget("text"): w for w in ui.body.winfo_children() if isinstance(w, ttk.Button)
                }
                assert "打开 NapCat 项目仓库" in buttons and "改用离线导入" in buttons
                buttons["打开 NapCat 项目仓库"].invoke()
                assert opened == ["https://github.com/NapNeko/NapCatQQ"]
                ui.primary.invoke()
                settle()
                assert probes == [True, True] and len(opened) == 1
                buttons = {
                    w.cget("text"): w for w in ui.body.winfo_children() if isinstance(w, ttk.Button)
                }
                buttons["改用离线导入"].invoke()
                assert ui.page == "import" and len(opened) == 1 and len(probes) == 2
            elif scenario == "formats":
                assert "JSONL" in ui.source_cards["offline"].description.cget("text")
                ui.source_cards["offline"].select()
                ui.primary.invoke()
                labels = " ".join(
                    str(w.cget("text"))
                    for w in ui.body.winfo_children()
                    if isinstance(w, ttk.Label)
                )
                assert "目前仅支持 JSONL" in labels and "旧 DOC、RAR/7z" in labels
                unsupported = folder / "synthetic.dat"
                unsupported.write_bytes(b"synthetic")
                ui._guard(lambda: ui.accept_files([unsupported]))()
                assert "暂不支持" in ui.status.get() and not original.exists()
                supported = folder / "synthetic.jsonl"
                supported.write_bytes(
                    b'{"group_id":"10001","message_id":"a","raw_message":"synthetic"}\n'
                )
                ui.accept_files([supported])
                settle()
                assert ui.page == "import-groups" and not original.exists()
                assert not (original.parent / "index.sqlite3").exists()
            elif scenario in ("home-offline", "home-qq", "home-unauthorized", "upgrade"):
                import json

                from qq_knowledge.profile import private_write

                save_profile(original, mode="offline", groups="10001", authorized=True)
                if scenario == "home-qq":
                    saved = json.loads(original.read_text(encoding="utf-8"))
                    saved.update(mode="napcat", token_dpapi="SYNTHETIC_CIPHERTEXT")
                    private_write(original, json.dumps(saved).encode())
                elif scenario == "home-unauthorized":
                    saved = json.loads(original.read_text(encoding="utf-8"))
                    saved["group_ids"] = []
                    private_write(original, json.dumps(saved).encode())
                elif scenario == "upgrade":
                    flow.import_selection([wizard.runtime_asset("demo.jsonl")], original)
                before = original.read_bytes()
                ui.show_home()
                settle()
                assert ui.metrics["codex"].get() == "未连接"
                if scenario == "home-qq":
                    assert ui.primary.cget("text") == "立即同步"
                    assert "未连接" in ui.metrics["source"].get()
                    ui.qq_connected = True
                    ui.show_home()
                    settle()
                    assert "尚未同步内容" in ui.metrics["source"].get()
                elif scenario == "home-unauthorized":
                    assert ui.primary.cget("text") == "选择知识来源"
                    assert "未授权" in ui.metrics["source"].get()
                else:
                    assert ui.primary.cget("text") == "添加文件"
                    assert ("已导入" if scenario == "upgrade" else "未导入") in ui.metrics[
                        "source"
                    ].get()
                    assert ui.metrics["messages"].get() == ("2" if scenario == "upgrade" else "0")
                assert original.read_bytes() == before
            elif scenario == "home-demo":
                ui.source_cards["demo"].select()
                ui.primary.invoke()
                ui.primary.invoke()
                settle()
                ui.show_home()
                settle()
                assert ui.primary.cget("text") == "测试检索"
                assert (
                    "演示" in ui.home_title.cget("text")
                    and "合成数据" in ui.metrics["source"].get()
                )
                assert "已导入 3" in ui.metrics["sync"].get()
                assert flow.home_status(ui.profile)["is_demo"]
            elif scenario == "drop":
                # Exercise actual WM_DROPFILES handling without Explorer/private files.
                import ctypes
                from ctypes import wintypes

                assert ui.drop is not None
                path = folder / "synthetic.jsonl"
                path.write_bytes(b'{"group_id":"10001"}\n')
                ui.source.set("offline")
                ui.primary.invoke()

                class DropFiles(ctypes.Structure):
                    _fields_ = [
                        ("offset", wintypes.DWORD),
                        ("point", wintypes.POINT),
                        ("client", wintypes.BOOL),
                        ("wide", wintypes.BOOL),
                    ]

                header = DropFiles(ctypes.sizeof(DropFiles), wintypes.POINT(0, 0), False, True)
                payload = bytes(header) + (str(path) + "\0\0").encode("utf-16-le")
                kernel = ctypes.WinDLL("kernel32")
                kernel.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
                kernel.GlobalAlloc.restype = wintypes.HGLOBAL
                kernel.GlobalLock.argtypes = [wintypes.HGLOBAL]
                kernel.GlobalLock.restype = ctypes.c_void_p
                kernel.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
                handle = kernel.GlobalAlloc(0x42, len(payload))
                pointer = kernel.GlobalLock(handle)
                ctypes.memmove(pointer, payload, len(payload))
                kernel.GlobalUnlock(handle)
                user = ctypes.WinDLL("user32")
                user.SendMessageW.argtypes = [
                    wintypes.HWND,
                    wintypes.UINT,
                    wintypes.WPARAM,
                    wintypes.LPARAM,
                ]
                user.SendMessageW(ui.drop.hwnd, 0x233, handle, 0)
                root.update()
                settle()
                assert ui.page == "import-groups" and set(ui.choices) == {"10001"}
            assert not unexpected, "Unrequested QQ access"
        finally:
            root.destroy()


@pytest.mark.skipif(os.name != "nt", reason="Windows Tk UI")
@pytest.mark.parametrize(
    "scenario",
    [
        "first",
        "missing",
        "groups",
        "authorize",
        "demo",
        "existing",
        "import",
        "drop",
        "cards",
        "scale125",
        "scale150",
        "scroll",
        "external",
        "formats",
        "home-offline",
        "home-qq",
        "home-unauthorized",
        "home-demo",
        "upgrade",
    ],
)
def test_first_use_ui(tmp_path, scenario):
    proc = subprocess.run(  # noqa: S603 -- own test script, fixed scenario
        [sys.executable, "-I", str(Path(__file__).absolute()), str(tmp_path), scenario],
        capture_output=True,
        timeout=35,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr.decode("utf-8", errors="replace")


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "plugins/qq-knowledge"))
    exercise(Path(sys.argv[1]), sys.argv[2])
