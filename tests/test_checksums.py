"""Release hash verification must reject corruption and unsafe paths."""

import importlib.util
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location(
    "checksums", Path(__file__).resolve().parents[1] / "scripts/checksums.py"
)
checksums = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checksums)


def test_generate_verify_and_corruption(tmp_path):
    artifact = tmp_path / "synthetic-package.zip"
    artifact.write_bytes(b"public synthetic artifact")
    checksums.generate(tmp_path)
    checksums.verify(tmp_path)
    artifact.write_bytes(b"changed")
    with pytest.raises(ValueError, match="checksum_mismatch"):
        checksums.verify(tmp_path)


@pytest.mark.parametrize("name", ["../secret", "C:/secret", "file.", "folder\\file"])
def test_checksum_path_rejection(tmp_path, name):
    (tmp_path / "SHA256SUMS.txt").write_text("0" * 64 + "  " + name + "\n")
    with pytest.raises(ValueError):
        checksums.verify(tmp_path)
