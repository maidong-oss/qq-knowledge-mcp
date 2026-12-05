"""Actual junction/symlink aliases must not hide a recursive copy relationship."""

import os
import subprocess
from pathlib import Path

import pytest
from qq_knowledge import install


@pytest.mark.parametrize("direction", ["target_inside_source", "source_inside_target"])
def test_real_directory_alias_overlap_is_rejected(tmp_path, direction):
    parent = tmp_path / "parent"
    source = parent / "source"
    source.mkdir(parents=True)
    marker = source / "synthetic.txt"
    marker.write_bytes(b"synthetic unchanged data")
    alias = tmp_path / "alias"
    link_target = source if direction == "target_inside_source" else parent
    if os.name == "nt":
        cmd = Path(os.environ["SYSTEMROOT"]) / "System32/cmd.exe"
        proc = subprocess.run(
            [str(cmd), "/d", "/c", "mklink", "/J", str(alias), str(link_target)],
            capture_output=True,
            check=False,
            timeout=10,
        )
        assert proc.returncode == 0, "Could not create synthetic directory junction"
    else:
        alias.symlink_to(link_target, target_is_directory=True)
    target = alias / "new-program" if direction == "target_inside_source" else alias
    try:
        with pytest.raises(install.InstallError, match="source_install_directories_overlap"):
            install.install_bundle(
                source,
                root=target,
                profile=tmp_path / "private/profile.json",
                confirmed=True,
                program_only=True,
            )
        assert marker.read_bytes() == b"synthetic unchanged data"
        assert not (source / "new-program").exists()
        assert not (parent / "management").exists()
        assert not (tmp_path / "private").exists()
    finally:
        if os.name == "nt":
            alias.rmdir()  # Remove only the junction, never recurse into its target.
        else:
            alias.unlink()
