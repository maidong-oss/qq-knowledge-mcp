"""Frozen executable dispatch, also usable from source for development."""

from __future__ import annotations

import os
import sys
import sysconfig
from pathlib import Path


def runtime_asset(relative: str) -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys._MEIPASS) / "assets" / relative
    return Path(__file__).resolve().parent / "assets" / relative


def server_executable() -> Path:
    if getattr(sys, "frozen", False):
        candidate = Path(sys.executable).with_name("qqk.exe")
    else:
        # Python installations put launchers in their configured scripts directory.
        # On Windows this is often <prefix>/Scripts, not python.exe's directory.
        # Never use PATH/which: a same-named program there may be unrelated.
        candidate = Path(sysconfig.get_path("scripts")) / ("qqk.exe" if os.name == "nt" else "qqk")
    if not candidate.is_file() or candidate.is_symlink():
        raise FileNotFoundError("Install the runtime package first")
    return candidate.absolute()


def main():
    if "--version" in sys.argv:
        from . import __version__

        print(__version__)
        return 0
    if os.name == "nt" and getattr(sys, "frozen", False):
        # Tcl 8.6 normalizes some Windows known-folder paths incorrectly before
        # init.tcl is loaded. Extended absolute paths preserve the actual path.
        for key, directory in (("TCL_LIBRARY", "_tcl_data"), ("TK_LIBRARY", "_tk_data")):
            os.environ[key] = "//?/" + (Path(sys._MEIPASS) / directory).as_posix()
    if "--install-action" in sys.argv:
        from .install_cli import main as install_main

        return install_main(sys.argv[sys.argv.index("--install-action") + 1 :])
    if "--installer-ui" in sys.argv:
        from .install_ui import main as installer_ui

        offset = sys.argv.index("--installer-ui") + 1
        return installer_ui(sys.argv[offset] if len(sys.argv) > offset else "install")
    if "--self-test-installer" in sys.argv:
        from .install_ui import main as installer_ui

        return installer_ui(self_test=True)
    if "--self-test-gui" in sys.argv:
        import tkinter as tk

        from .wizard import Wizard

        root = tk.Tk()
        root.withdraw()
        try:
            Wizard(root)
            root.update()
        finally:
            root.destroy()
        return 0
    if "--extract-worker" in sys.argv:
        from .extract_worker import main as worker

        sys.argv = [sys.argv[0], *sys.argv[2:]]
        worker()
        return 0
    if "--uninstall-integration" in sys.argv:
        from .integration import remove
        from .profile import data_directory
        from .storage import check_private

        folder = data_directory()
        profile = folder / "profile.json"
        try:
            remove(profile)
            if "--delete-data" in sys.argv and folder.exists():
                check_private(folder, directory=True)
                for name in (
                    "index.sqlite3",
                    "index.sqlite3-wal",
                    "index.sqlite3-shm",
                    "index.sqlite3-journal",
                    "profile.json",
                    "integration.json",
                    "codex-backup.toml",
                    "last-sync.json",
                ):
                    path = folder / name
                    if path.exists() or path.is_symlink():
                        check_private(path)
                        path.unlink()
            return 0
        except Exception:
            return 2
    if "--gui" in sys.argv or len(sys.argv) == 1:
        if getattr(sys, "frozen", False) and Path(sys.executable).parent.parent.name != "versions":
            from .install_ui import main as installer_ui

            return installer_ui()
        from .wizard import main as wizard

        wizard()
        return 0
    from .cli import main as cli

    return cli()


if __name__ == "__main__":
    raise SystemExit(main())
