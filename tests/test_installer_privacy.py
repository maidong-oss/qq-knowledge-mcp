import importlib.util
from pathlib import Path

import pytest


@pytest.mark.parametrize("name", ["transaction.json", "install-state.json", "skill-backup-test.md"])
def test_private_installer_records_are_never_public_samples(tmp_path, name):
    script = Path(__file__).resolve().parents[1] / "scripts/privacy_scan.py"
    spec = importlib.util.spec_from_file_location("privacy_scan", script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    (tmp_path / name).write_bytes(b"public synthetic test only")
    assert any(
        x["rule"] == "private_file_type_not_allowlisted" for x in module.scan(tmp_path)["findings"]
    )
