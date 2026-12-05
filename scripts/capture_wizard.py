"""Capture only the application's own Windows surface, with synthetic content."""

import argparse
import ctypes
import os
import struct
import tempfile
import time
import tkinter as tk
import zlib
from pathlib import Path
from unittest.mock import patch

import win32gui
import win32ui
from qq_knowledge import wizard


def capture(root, path):
    root.update()
    hwnd = win32gui.GetParent(root.winfo_id())
    left, top, right, bottom = win32gui.GetWindowRect(hwnd)
    width, height = right - left, bottom - top
    dc = win32gui.GetWindowDC(hwnd)
    source = win32ui.CreateDCFromHandle(dc)
    target = source.CreateCompatibleDC()
    bitmap = win32ui.CreateBitmap()
    bitmap.CreateCompatibleBitmap(source, width, height)
    target.SelectObject(bitmap)
    user = ctypes.WinDLL("user32")
    user.PrintWindow.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint]
    if not user.PrintWindow(hwnd, target.GetSafeHdc(), 2):
        raise RuntimeError("Window capture failed")
    raw = bitmap.GetBitmapBits(True)
    # GetBitmapBits returns top-down BGRX on this capture surface. Encode a standalone PNG without Pillow.
    rows = []
    for y in range(height):
        row = raw[y * width * 4 : (y + 1) * width * 4]
        rgb = bytearray(width * 3)
        rgb[0::3], rgb[1::3], rgb[2::3] = row[2::4], row[1::4], row[0::4]
        rows.append(b"\0" + rgb)

    def chunk(kind, data):
        return (
            struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
        )

    path.write_bytes(
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(b"".join(rows)))
        + chunk(b"IEND", b"")
    )
    win32gui.DeleteObject(bitmap.GetHandle())
    target.DeleteDC()
    source.DeleteDC()
    win32gui.ReleaseDC(hwnd, dc)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument(
        "--scale",
        choices=("100", "125", "150"),
        default="100",
        help="Tk font scaling simulation; does not change Windows display settings",
    )
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    library = Path(tk.Tcl().eval("info library")).parent / "tk8.6"
    if library.exists():
        os.environ["TK_LIBRARY"] = "//?/" + library.as_posix()
    with tempfile.TemporaryDirectory(prefix="qqk-synthetic-ui-") as temp:
        os.environ["CODEX_HOME"] = str(Path(temp) / "codex")
        root = tk.Tk()
        root.tk.call("tk", "scaling", int(args.scale) / 100 * 96 / 72)
        ui = wizard.Wizard(root, folder=Path(temp) / "private")

        def shot(name):
            for _ in range(5):
                root.update()
                time.sleep(0.04)
            capture(root, args.output / (name + ".png"))

        try:
            if args.scale != "100":
                shot("10-source-125" if args.scale == "125" else "11-source-150")
                return
            shot("01-source")
            ui.source_cards["offline"].select()
            shot("09-source-selected")
            ui.source.set("offline")
            ui.choose_source()
            shot("02-import")
            ui.source.set("napcat")
            ui.show_qq(False)  # Deliberate UI fixture; never probe an actual QQ service.
            shot("03-service-missing")
            ui.show_groups({"groups": {"10001": "合成技术讨论群", "10002": "合成配置交流"}})
            ui.status.set("截图使用虚构群；尚未授权或连接任何 QQ 服务。")
            shot("04-group-consent")
            ui.source.set("demo")
            ui.choose_source()
            ui.demo()
            deadline = time.monotonic() + 15
            while ui.busy and time.monotonic() < deadline:
                root.update()
                time.sleep(0.02)
            if ui.busy:
                raise RuntimeError("Synthetic import timeout")
            shot("05-codex")
            ui.show_home()
            while ui.busy and time.monotonic() < deadline:
                root.update()
                time.sleep(0.02)
            shot("06-home")
            ui.show_search()
            ui.search()
            while ui.busy and time.monotonic() < deadline:
                root.update()
                time.sleep(0.02)
            shot("07-search")
            wizard.flow.record_activity(ui.profile, "import", {"kind": "messages", "imported": 3})
            ui.show_home()
            while ui.busy and time.monotonic() < deadline:
                root.update()
                time.sleep(0.02)
            shot("12-home-offline")
            state = wizard.flow.home_status(ui.profile)
            with patch.object(
                wizard.flow, "home_status", lambda *args, **kwargs: {**state, "mode": "napcat"}
            ):
                ui.show_home()
                while ui.busy and time.monotonic() < deadline:
                    root.update()
                    time.sleep(0.02)
                shot("13-home-qq")
            ui.show_source()
            root.geometry("640x520")
            shot("08-small-window")
        finally:
            root.destroy()
    print("Captured application windows with synthetic data only; no QQ connection.")


if __name__ == "__main__":
    main()
