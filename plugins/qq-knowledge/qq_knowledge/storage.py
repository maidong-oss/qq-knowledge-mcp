"""Fail-closed private storage checks. Administrators/the same user remain trusted."""

from __future__ import annotations

import os
import stat
import time
from pathlib import Path


class StorageSecurityError(PermissionError):
    """Data directory/file is not private, owned, regular, or stable."""


def _plain(path: Path, directory: bool) -> os.stat_result:
    st = path.lstat()
    if (
        stat.S_ISLNK(st.st_mode)
        or getattr(st, "st_file_attributes", 0) & 0x400
        or (directory and not stat.S_ISDIR(st.st_mode))
        or (not directory and (not stat.S_ISREG(st.st_mode) or st.st_nlink != 1))
    ):
        raise StorageSecurityError("Unsafe storage link or file type")
    return st


def _windows_identity():
    import win32api
    import win32security

    token = win32security.OpenProcessToken(win32api.GetCurrentProcess(), win32security.TOKEN_QUERY)
    try:
        sid = win32security.GetTokenInformation(token, win32security.TokenUser)[0]
        owner = win32security.GetTokenInformation(token, win32security.TokenOwner)
        elevated = bool(win32security.GetTokenInformation(token, win32security.TokenElevation))
    finally:
        token.Close()
    admin = win32security.CreateWellKnownSid(win32security.WinBuiltinAdministratorsSid)
    owners = {str(sid)}
    # SQLite uses the token's default owner. An elevated administrator can have
    # Administrators as TokenOwner even when TokenUser is an individual account.
    # Trust ONLY this elevated, enabled, well-known default owner; never arbitrary
    # group owners or administrator-owned files for an unelevated user. The same
    # restrictive DACL checks still apply to every existing file and sidecar.
    if elevated and str(owner) == str(admin) and win32security.CheckTokenMembership(None, admin):
        owners.add(str(owner))
    return sid, owners


def _windows_security():
    import pywintypes
    import win32file
    import win32security

    sid, _ = _windows_identity()
    acl = win32security.ACL()
    for principal in (sid, win32security.CreateWellKnownSid(win32security.WinLocalSystemSid)):
        acl.AddAccessAllowedAceEx(
            win32security.ACL_REVISION, 3, win32file.FILE_ALL_ACCESS, principal
        )
    sd = win32security.SECURITY_DESCRIPTOR()
    sd.SetSecurityDescriptorOwner(sid, False)
    sd.SetSecurityDescriptorDacl(True, acl, False)
    sd.SetSecurityDescriptorControl(
        win32security.SE_DACL_PROTECTED, win32security.SE_DACL_PROTECTED
    )
    sa = pywintypes.SECURITY_ATTRIBUTES()
    sa.SECURITY_DESCRIPTOR = sd
    return sid, sa


def _check_windows_file_handle(handle):
    import win32file

    info = win32file.GetFileInformationByHandle(handle)
    if (
        win32file.GetFileType(handle) != win32file.FILE_TYPE_DISK
        or info[0] & (0x400 | 0x10)  # reparse point or directory
        or info[7] != 1
    ):
        raise StorageSecurityError("Unsafe storage link or file type")


def _check_windows_acl(sd, *, directory: bool) -> None:
    import win32security

    sid, owners = _windows_identity()
    allowed = {
        str(sid),
        str(win32security.CreateWellKnownSid(win32security.WinLocalSystemSid)),
        str(win32security.CreateWellKnownSid(win32security.WinBuiltinAdministratorsSid)),
    }
    if str(sd.GetSecurityDescriptorOwner()) not in owners:
        raise StorageSecurityError("Storage owner is not trusted by the current Windows token")
    acl = sd.GetSecurityDescriptorDacl()
    if directory and not sd.GetSecurityDescriptorControl()[0] & win32security.SE_DACL_PROTECTED:
        raise StorageSecurityError("Private directory requires a protected Windows DACL")
    if acl is None:
        raise StorageSecurityError("Unrestricted Windows DACL")
    owner_access = False
    for i in range(acl.GetAceCount()):
        ace = acl.GetAce(i)
        typ, flags = ace[0]
        if flags & 8 and not directory:  # Directory inheritance must also protect children.
            continue
        if typ == win32security.ACCESS_ALLOWED_ACE_TYPE:
            if str(ace[-1]) not in allowed and ace[1]:
                raise StorageSecurityError("Windows DACL grants access to other principals")
            owner_access |= str(ace[-1]) == str(sid) and bool(ace[1] & 1)
        elif typ != win32security.ACCESS_DENIED_ACE_TYPE:
            raise StorageSecurityError("Unsupported Windows ACL entry")
    if not owner_access:
        raise StorageSecurityError("Windows DACL lacks explicit owner access")


def check_private(path: Path, *, directory: bool = False) -> None:
    st = _plain(path, directory)
    if os.name == "posix":
        if st.st_uid != os.getuid() or stat.S_IMODE(st.st_mode) != (0o700 if directory else 0o600):
            raise StorageSecurityError("Storage must be user-owned with directory 0700 / file 0600")
    elif os.name == "nt":
        import win32security

        sd = win32security.GetFileSecurity(
            str(path),
            win32security.OWNER_SECURITY_INFORMATION | win32security.DACL_SECURITY_INFORMATION,
        )
        _check_windows_acl(sd, directory=directory)
    else:
        raise StorageSecurityError("Unsupported operating system security model")


def secure_directory(path: Path) -> Path:
    path = Path(os.path.abspath(path.expanduser()))
    current = Path(path.anchor)
    for part in path.parts[1:]:
        current /= part
        try:
            _plain(current, True)
        except FileNotFoundError:
            try:
                if os.name == "nt":
                    import win32file

                    _, sa = _windows_security()
                    try:
                        win32file.CreateDirectory(str(current), sa)
                    except Exception as exc:
                        # pywintypes.error is not FileExistsError. Only tolerate
                        # concurrent creation; the path and ACL are checked below.
                        if getattr(exc, "winerror", None) != 183:
                            raise
                else:
                    current.mkdir(mode=0o700)
            except FileExistsError:
                pass
            except OSError as exc:
                if getattr(exc, "winerror", None) != 183:
                    raise
            _plain(current, True)
        if os.name == "posix":
            st = current.lstat()
            # Sticky /tmp is acceptable; a non-sticky writable ancestor is not.
            if st.st_uid not in (0, os.getuid()) or (
                st.st_mode & 0o022 and not st.st_mode & stat.S_ISVTX
            ):
                raise StorageSecurityError("Untrusted writable storage ancestor")
    check_private(path, directory=True)
    return path


def create_private_file(path: Path):
    """Create with private permissions atomically; return an open handle pinning identity."""
    if os.name == "nt":
        import win32file

        _, sa = _windows_security()
        handle = win32file.CreateFile(
            str(path),
            win32file.GENERIC_READ | win32file.GENERIC_WRITE,
            win32file.FILE_SHARE_READ | win32file.FILE_SHARE_WRITE,
            sa,
            win32file.OPEN_ALWAYS,
            win32file.FILE_FLAG_OPEN_REPARSE_POINT,
            None,
        )
        try:
            check_private(path)
        except BaseException:
            handle.Close()
            raise
        return handle
    fd = os.open(path, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    try:
        st = os.fstat(fd)
        if st.st_uid != os.getuid() or stat.S_IMODE(st.st_mode) != 0o600 or st.st_nlink != 1:
            raise StorageSecurityError("Unsafe database permissions or hard link")
        check_private(path)
        if (st.st_dev, st.st_ino) != (path.stat().st_dev, path.stat().st_ino):
            raise StorageSecurityError("Storage replaced during open")
    except BaseException:
        os.close(fd)
        raise
    return fd


def close_handle(handle):
    if os.name == "nt":
        handle.Close()
    else:
        os.close(handle)


def _check_sidecar(path: Path) -> None:
    if os.name != "nt":
        check_private(path)
        return
    import pywintypes
    import win32file
    import win32security

    for attempt in range(6):
        try:
            handle = win32file.CreateFile(
                str(path),
                win32file.GENERIC_READ,  # Pin sharing semantics; no content is read.
                win32file.FILE_SHARE_READ | win32file.FILE_SHARE_WRITE,
                None,
                win32file.OPEN_EXISTING,
                win32file.FILE_FLAG_OPEN_REPARSE_POINT,
                None,
            )
            break
        except pywintypes.error as exc:
            if exc.winerror == 2:  # ERROR_FILE_NOT_FOUND, never path/access errors.
                raise FileNotFoundError("SQLite auxiliary file disappeared") from None
            # A competing SQLite close can still own DELETE access momentarily.
            # Wait at most 62 ms, then either fully validate the opened object or
            # propagate the error. Never accept sharing or permission denial.
            if exc.winerror != 32 or attempt == 5:  # ERROR_SHARING_VIOLATION
                raise
            time.sleep(0.002 * 2**attempt)
    try:
        # No SHARE_DELETE: keep the checked identity at this path throughout
        # metadata and ACL checks. Do not trust lstat's deletion-time snapshot.
        _check_windows_file_handle(handle)
        sd = win32security.GetSecurityInfo(
            handle,
            win32security.SE_FILE_OBJECT,
            win32security.OWNER_SECURITY_INFORMATION | win32security.DACL_SECURITY_INFORMATION,
        )
        _check_windows_acl(sd, directory=False)
        _check_windows_file_handle(handle)
    finally:
        handle.Close()


class DatabaseGuard:
    def __init__(self, path: Path):
        self.path = Path(os.path.abspath(path.expanduser()))
        self.directory = secure_directory(self.path.parent)
        self.dir_handle = None
        self.file_handle = None
        try:
            if os.name == "nt":
                import win32file

                self.dir_handle = win32file.CreateFile(
                    str(self.directory),
                    0x80,
                    win32file.FILE_SHARE_READ | win32file.FILE_SHARE_WRITE,
                    None,
                    win32file.OPEN_EXISTING,
                    win32file.FILE_FLAG_BACKUP_SEMANTICS | win32file.FILE_FLAG_OPEN_REPARSE_POINT,
                    None,
                )
            else:
                self.dir_handle = os.open(
                    self.directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
                )
            self.file_handle = create_private_file(self.path)
            self.identity = (
                self.directory.stat().st_dev,
                self.directory.stat().st_ino,
                self.path.stat().st_dev,
                self.path.stat().st_ino,
            )
            self.check()
        except BaseException:
            self.close()
            raise

    def check(self):
        secure_directory(self.directory)
        check_private(self.path)
        identity = (
            self.directory.stat().st_dev,
            self.directory.stat().st_ino,
            self.path.stat().st_dev,
            self.path.stat().st_ino,
        )
        if identity != self.identity:
            raise StorageSecurityError("Database path replaced")
        for suffix in ("-wal", "-shm", "-journal"):
            sidecar = Path(str(self.path) + suffix)
            try:
                st = sidecar.lstat()
            except FileNotFoundError:
                continue
            # Windows may see an unlinked disk file with zero links just as
            # SQLite is removing it. Only the pinned open below may validate it.
            if (
                not stat.S_ISREG(st.st_mode)
                or getattr(st, "st_file_attributes", 0) & 0x400
                or st.st_nlink > 1
            ):
                raise StorageSecurityError("Unsafe storage link or file type")
            try:
                _check_sidecar(sidecar)
            except FileNotFoundError:
                # Only tolerate an entry that is still absent. A replacement
                # or an error reading its attributes must fail closed.
                try:
                    sidecar.lstat()
                except FileNotFoundError:
                    pass
                else:
                    raise

    def close(self):
        for name in ("file_handle", "dir_handle"):
            handle = getattr(self, name, None)
            if handle is not None:
                close_handle(handle)
                setattr(self, name, None)
