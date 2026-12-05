"""Real synthetic Windows sidecars: pinning, malicious links and fail-closed errors."""

import os

import pytest
from qq_knowledge import storage

pytestmark = pytest.mark.skipif(os.name != "nt", reason="Windows sidecar handles")


@pytest.mark.parametrize("suffix", ["-shm", "-wal", "-journal"])
def test_real_hardlink_sidecar_rejected(tmp_path, suffix):
    directory = storage.secure_directory(tmp_path / "private")
    original = directory / "original"
    original.write_bytes(b"synthetic")
    sidecar = directory / ("db" + suffix)
    os.link(original, sidecar)
    with pytest.raises(storage.StorageSecurityError):
        storage._check_sidecar(sidecar)
    sidecar.unlink()  # rejected check released its handle


def test_sidecar_cannot_be_replaced_during_acl_check(tmp_path, monkeypatch):
    import win32security

    directory = storage.secure_directory(tmp_path / "private")
    sidecar = directory / "db-shm"
    sidecar.write_bytes(b"synthetic")
    replacement = directory / "replacement"
    replacement.write_bytes(b"other synthetic")
    real = win32security.GetSecurityInfo
    blocked = []

    def checked(handle, object_type, flags):
        with pytest.raises(PermissionError):
            os.replace(replacement, sidecar)
        blocked.append(True)
        return real(handle, object_type, flags)

    monkeypatch.setattr(win32security, "GetSecurityInfo", checked)
    storage._check_sidecar(sidecar)
    assert blocked == [True]
    assert sidecar.read_bytes() == b"synthetic"
    sidecar.unlink()


def test_link_added_during_check_is_rejected(tmp_path, monkeypatch):
    import win32security

    directory = storage.secure_directory(tmp_path / "private")
    sidecar = directory / "db-shm"
    sidecar.write_bytes(b"synthetic")
    real = win32security.GetSecurityInfo

    def checked(handle, object_type, flags):
        result = real(handle, object_type, flags)
        os.link(sidecar, directory / "malicious-link")
        return result

    monkeypatch.setattr(win32security, "GetSecurityInfo", checked)
    with pytest.raises(storage.StorageSecurityError):
        storage._check_sidecar(sidecar)


@pytest.mark.parametrize("code", [3, 5, 32, 303])
def test_nonabsence_errors_never_become_missing(tmp_path, monkeypatch, code):
    import pywintypes
    import win32file

    calls = []

    def denied(*args):
        calls.append(True)
        raise pywintypes.error(code, "CreateFile", "synthetic")

    monkeypatch.setattr(win32file, "CreateFile", denied)
    with pytest.raises(pywintypes.error) as caught:
        storage._check_sidecar(tmp_path / "absent-shm")
    assert caught.value.winerror == code
    assert len(calls) == (6 if code == 32 else 1)


def test_actual_missing_sidecar_is_absence(tmp_path):
    with pytest.raises(FileNotFoundError):
        storage._check_sidecar(tmp_path / "absent-shm")


def test_acl_denial_remains_denial_and_releases_pin(tmp_path, monkeypatch):
    import pywintypes
    import win32security

    directory = storage.secure_directory(tmp_path / "private")
    sidecar = directory / "db-shm"
    sidecar.write_bytes(b"synthetic")

    def denied(*args):
        raise pywintypes.error(5, "GetSecurityInfo", "synthetic")

    monkeypatch.setattr(win32security, "GetSecurityInfo", denied)
    with pytest.raises(pywintypes.error):
        storage._check_sidecar(sidecar)
    sidecar.unlink()


@pytest.mark.parametrize("unsafe_replacement", [False, True])
def test_sharing_conflict_requires_full_security_check(tmp_path, monkeypatch, unsafe_replacement):
    import pywintypes
    import win32file

    directory = storage.secure_directory(tmp_path / "private")
    sidecar = directory / "db-shm"
    sidecar.write_bytes(b"synthetic")
    original = win32file.CreateFile
    attempts = []

    def open_site(*args):
        attempts.append(True)
        if len(attempts) == 1:
            raise pywintypes.error(32, "CreateFile", "synthetic")
        return original(*args)

    monkeypatch.setattr(win32file, "CreateFile", open_site)
    if unsafe_replacement:

        def reject_acl(*args, **kwargs):
            raise storage.StorageSecurityError("synthetic unsafe ACL")

        monkeypatch.setattr(storage, "_check_windows_acl", reject_acl)
        with pytest.raises(storage.StorageSecurityError):
            storage._check_sidecar(sidecar)
    else:
        storage._check_sidecar(sidecar)
    assert len(attempts) == 2
