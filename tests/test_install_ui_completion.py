"""Exercise the actual Tk completion event, labels, prompt and process result."""

import os
import subprocess
import sys
from pathlib import Path

import pytest


def _exercise_completion(tmp_path, monkeypatch, status, registered, expected_exit, expected_text):
    import tkinter as tk
    from tkinter import ttk

    from qq_knowledge import install_ui

    # Match the frozen launcher's extended paths on this Windows Tcl runtime.
    library = Path(tk.Tcl().eval("info library")).parent / "tk8.6"
    if library.exists():
        monkeypatch.setenv("TK_LIBRARY", "//?/" + library.as_posix())
    actual_tk = tk.Tk
    captured = {}

    def descendants(widget):
        for child in widget.winfo_children():
            yield child
            yield from descendants(child)

    def make_root():
        root = actual_tk()
        root.withdraw()
        captured["root"] = root

        def click_install():
            widgets = list(descendants(root))
            if registered:
                next(
                    w
                    for w in widgets
                    if isinstance(w, ttk.Radiobutton) and w.cget("value") == "existing"
                ).invoke()
            # This is the first confirmation checkbox; no replacement/deletion is selected.
            next(w for w in widgets if isinstance(w, ttk.Checkbutton)).invoke()
            next(w for w in widgets if isinstance(w, ttk.Button)).invoke()

        root.after(0, click_install)
        root.after(5000, root.destroy)  # Bound a broken completion loop.
        return root

    def fake_install(*args, **kwargs):
        captured["program_only"] = kwargs["program_only"]
        return {
            "status": status,
            "registered": registered,
            "mcp_ok": True,
            "executable": str(tmp_path / "QQKnowledge.exe"),
        }

    def completion_prompt(title, prompt, *, parent):
        captured["title"], captured["prompt"] = title, prompt
        captured["labels"] = " ".join(
            str(w.cget("text")) for w in descendants(parent) if isinstance(w, ttk.Label)
        )
        parent.after_idle(parent.destroy)
        return False

    monkeypatch.setattr(tk, "Tk", make_root)
    monkeypatch.setattr(install_ui, "install_bundle", fake_install)
    monkeypatch.setattr(install_ui, "data_directory", lambda: tmp_path / "private")
    monkeypatch.setattr(install_ui, "install_directory", lambda: tmp_path / "program")
    monkeypatch.setattr(install_ui, "resolve_codex_home", lambda: tmp_path / "codex")
    monkeypatch.setattr(install_ui, "discover_codex", lambda: None)
    monkeypatch.setattr(install_ui.messagebox, "askyesno", completion_prompt)
    assert install_ui.main(source=tmp_path / "bundle") == expected_exit
    assert captured["program_only"] is (not registered)
    assert expected_text in captured["labels"]
    assert ("仍需配置" in captured["title"]) == (expected_exit == 3)


@pytest.mark.skipif(os.name != "nt", reason="Windows installer GUI")
@pytest.mark.parametrize(
    "status,registered,expected_exit,expected_text",
    [
        ("configuration_required", False, 3, "Codex 接入尚未完成"),
        ("installed", True, 0, "Codex 接入已完成"),
        ("installed", False, 3, "Codex 接入尚未完成"),
    ],
)
def test_installer_completion_matches_actual_registration(
    tmp_path, status, registered, expected_exit, expected_text
):
    # Each GUI launch owns one Tcl interpreter, as the actual installer does.
    proc = subprocess.run(
        [
            sys.executable,
            "-I",
            str(Path(__file__).absolute()),
            str(tmp_path),
            status,
            str(int(registered)),
            str(expected_exit),
            expected_text,
        ],
        capture_output=True,
        timeout=20,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr.decode("utf-8", errors="replace")


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "plugins/qq-knowledge"))
    with pytest.MonkeyPatch.context() as patch:
        _exercise_completion(
            Path(sys.argv[1]),
            patch,
            sys.argv[2],
            bool(int(sys.argv[3])),
            int(sys.argv[4]),
            sys.argv[5],
        )
