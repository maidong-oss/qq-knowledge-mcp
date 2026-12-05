"""Actual Windows files plus token-policy regressions; all content is synthetic."""

import os
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(os.name != "nt", reason="Actual Windows security APIs")


def test_sqlite_default_owner_and_reopen(tmp_path):
    import win32security as security
    from qq_knowledge.config import Settings
    from qq_knowledge.db import KnowledgeBase
    from qq_knowledge.storage import _windows_identity, check_private

    cfg = Settings(tmp_path / "fresh" / "index.sqlite3", ("10001",), "", "", ())
    user, owners = _windows_identity()
    for _ in range(2):
        with KnowledgeBase(cfg):
            for suffix in ("", "-wal", "-shm"):
                path = Path(str(cfg.db_path) + suffix)
                assert path.is_file()
                check_private(path)
                sd = security.GetFileSecurity(str(path), security.OWNER_SECURITY_INFORMATION)
                trusted_owner = str(sd.GetSecurityDescriptorOwner()) in owners
                assert trusted_owner, "unexpected owner role"
                if not suffix:
                    user_owned = str(sd.GetSecurityDescriptorOwner()) == str(user)
                    assert user_owned, "explicit creation did not use TokenUser"


@pytest.mark.parametrize("suffix", ["", "-wal", "-shm", "-journal"])
def test_existing_unsafe_file_not_repaired(tmp_path, suffix):
    import win32security as security
    from qq_knowledge.storage import (
        DatabaseGuard,
        StorageSecurityError,
        _windows_security,
        secure_directory,
    )

    directory = secure_directory(tmp_path / "private")
    path = directory / "index.sqlite3"
    target = Path(str(path) + suffix)
    target.write_bytes(b"synthetic")
    _, attributes = _windows_security()
    acl = attributes.SECURITY_DESCRIPTOR.GetSecurityDescriptorDacl()
    acl.AddAccessAllowedAce(
        security.ACL_REVISION, 1, security.CreateWellKnownSid(security.WinWorldSid)
    )
    security.SetNamedSecurityInfo(
        str(target),
        security.SE_FILE_OBJECT,
        security.DACL_SECURITY_INFORMATION,
        None,
        None,
        acl,
        None,
    )
    before = target.read_bytes()
    with pytest.raises(StorageSecurityError):
        DatabaseGuard(path)
    assert target.read_bytes() == before
    actual = security.GetFileSecurity(str(target), security.DACL_SECURITY_INFORMATION)
    assert any(
        str(actual.GetSecurityDescriptorDacl().GetAce(i)[-1])
        == str(security.CreateWellKnownSid(security.WinWorldSid))
        for i in range(actual.GetSecurityDescriptorDacl().GetAceCount())
    )


@pytest.mark.parametrize(
    "elevated,member,owner_kind,accepted",
    [
        (True, True, "admin", True),
        (False, True, "admin", False),
        (True, False, "admin", False),
        (True, True, "world", False),
    ],
)
def test_default_owner_requires_elevated_enabled_admin(
    monkeypatch, elevated, member, owner_kind, accepted
):
    import win32security as security
    from qq_knowledge.storage import _windows_identity

    real = security.GetTokenInformation
    owner = security.CreateWellKnownSid(
        security.WinBuiltinAdministratorsSid if owner_kind == "admin" else security.WinWorldSid
    )

    def info(token, kind):
        if kind == security.TokenOwner:
            return owner
        if kind == security.TokenElevation:
            return int(elevated)
        return real(token, kind)

    monkeypatch.setattr(security, "GetTokenInformation", info)
    monkeypatch.setattr(security, "CheckTokenMembership", lambda *args: member)
    _, owners = _windows_identity()
    owner_accepted = str(owner) in owners
    assert owner_accepted == accepted


def test_wrong_owner_and_security_query_denied(tmp_path, monkeypatch):
    import win32security as security
    from qq_knowledge.storage import StorageSecurityError, _windows_security, check_private

    path = tmp_path / "synthetic.txt"
    path.write_text("synthetic")
    _, attributes = _windows_security()
    sd = attributes.SECURITY_DESCRIPTOR
    sd.SetSecurityDescriptorOwner(security.CreateWellKnownSid(security.WinWorldSid), False)
    monkeypatch.setattr(security, "GetFileSecurity", lambda *args: sd)
    with pytest.raises(StorageSecurityError):
        check_private(path)

    def denied(*args):
        raise PermissionError("synthetic denied")

    monkeypatch.setattr(security, "GetFileSecurity", denied)
    with pytest.raises(PermissionError):
        check_private(path)


def test_actual_file_read_denial_is_not_ignored(tmp_path):
    import win32file
    import win32security as security
    from qq_knowledge.storage import _windows_security, create_private_file

    path = tmp_path / "denied.txt"
    path.write_text("synthetic")
    sid, attributes = _windows_security()
    original = attributes.SECURITY_DESCRIPTOR
    denied = security.ACL()
    denied.AddAccessDeniedAce(security.ACL_REVISION, win32file.GENERIC_READ, sid)
    denied.AddAccessAllowedAce(security.ACL_REVISION, win32file.FILE_ALL_ACCESS, sid)
    sd = security.SECURITY_DESCRIPTOR()
    sd.SetSecurityDescriptorDacl(True, denied, False)
    flags = security.DACL_SECURITY_INFORMATION | security.PROTECTED_DACL_SECURITY_INFORMATION
    security.SetFileSecurity(str(path), flags, sd)
    try:
        with pytest.raises(Exception) as caught:
            create_private_file(path)
        assert getattr(caught.value, "winerror", None) == 5
    finally:
        security.SetFileSecurity(str(path), flags, original)
