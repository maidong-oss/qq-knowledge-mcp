"""Release source must reject executable artifacts and personal home paths."""

import importlib.util
import shutil
import subprocess
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location(
    "privacy_scan", Path(__file__).resolve().parents[1] / "scripts/privacy_scan.py"
)
privacy = importlib.util.module_from_spec(spec)
spec.loader.exec_module(privacy)


@pytest.mark.parametrize("name", ["installer.exe", "runtime.dll", "package.whl", "package.tar.gz"])
def test_release_binaries_are_not_source_files(tmp_path, name):
    (tmp_path / name).write_bytes(b"synthetic binary")
    findings = privacy.scan(tmp_path)["findings"]
    assert any(row["rule"] == "release_binary_not_for_git" for row in findings)


@pytest.mark.parametrize(
    "content",
    [
        b"C:/Users/" + b"alice/Documents/private.txt",
        b"C:\\Users\\" + b"alice\\notes",
        b"/home/" + b"alice/private",
        b"/Users/" + b"alice/private",
        b"C:/Users/" + "合成用户/private".encode("utf-8"),
    ],
)
def test_personal_user_paths_are_rejected_without_echoing_path(content):
    result = privacy.reasons("doc.md", content, {})
    assert "possible_private_user_path" in result
    assert content.decode() not in repr(result)


def test_example_user_path_is_allowed():
    assert "possible_private_user_path" not in privacy.reasons(
        "doc.md", b"C:/Users/USER/example", {}
    )


def test_force_tracked_binary_is_detected_even_after_working_file_disappears(tmp_path):
    git = shutil.which("git")
    if not git:
        pytest.skip("Git unavailable")
    subprocess.run([git, "init", "-q", str(tmp_path)], check=True, capture_output=True)  # noqa: S603
    (tmp_path / ".gitignore").write_text("*.exe\n", encoding="utf-8")
    artifact = tmp_path / "synthetic.exe"
    artifact.write_bytes(b"synthetic binary")
    subprocess.run(  # noqa: S603 -- fixed Git executable and synthetic test repository
        [git, "-C", str(tmp_path), "add", "-f", artifact.name], check=True, capture_output=True
    )
    artifact.unlink()
    result = privacy.scan(tmp_path, require_git=True)
    assert result["git_index_checked"]
    assert any(
        row["origin"] == "git-index" and row["rule"] == "release_binary_not_for_git"
        for row in result["findings"]
    )
