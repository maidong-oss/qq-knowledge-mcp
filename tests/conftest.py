import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "plugins" / "qq-knowledge"))

import os

import pytest


@pytest.fixture(autouse=True)
def private_test_directory(tmp_path):
    if os.name == "nt":
        import win32security
        from qq_knowledge.storage import _windows_security

        _, attributes = _windows_security()
        win32security.SetFileSecurity(
            str(tmp_path),
            win32security.DACL_SECURITY_INFORMATION
            | win32security.OWNER_SECURITY_INFORMATION
            | win32security.PROTECTED_DACL_SECURITY_INFORMATION,
            attributes.SECURITY_DESCRIPTOR,
        )
    else:
        tmp_path.chmod(0o700)
