"""Shared EXE/ZIP installer: immutable versions, explicit consent and compare-before-rollback."""

from __future__ import annotations

import base64
import json
import os
import shutil
import tempfile
import uuid
from contextlib import contextmanager
from pathlib import Path

from . import integration
from .bundle import MANIFEST, digest, verify_bundle, version_key
from .diagnostics import check_mcp
from .importers import import_jsonl
from .profile import private_write, profile_settings, save_profile
from .storage import _plain, check_private, close_handle, create_private_file, secure_directory


class InstallError(RuntimeError):
    def __init__(self, code: str, exit_code: int = 2):
        super().__init__(code)
        self.code = code
        self.exit_code = exit_code


def install_directory() -> Path:
    path = Path(
        os.environ.get("QQK_INSTALL_DIR")
        or Path(os.environ["LOCALAPPDATA"]) / "Programs" / "QQKnowledge"
    )
    if not path.is_absolute():
        raise InstallError("absolute_install_path_required")
    return path


def _reject_copy_overlap(source: Path, target: Path):
    # Resolve dot segments, existing aliases and Windows case before comparison.
    # Keep original paths for the existing link/reparse-point checks on access.
    normalized_source = source.resolve()
    normalized_target = target.resolve()
    if normalized_target.is_relative_to(normalized_source) or normalized_source.is_relative_to(
        normalized_target
    ):
        raise InstallError("source_install_directories_overlap", 4)


def _program_root(root: Path):
    if not root.is_absolute():
        raise InstallError("absolute_install_path_required")
    if not root.exists():
        secure_directory(root)
    for p in reversed((root, *root.parents)):
        _plain(p, True)
    if os.name == "nt":
        import win32security

        from .storage import _windows_security

        sid, _ = _windows_security()
        allowed = {
            str(sid),
            str(win32security.CreateWellKnownSid(win32security.WinLocalSystemSid)),
            str(win32security.CreateWellKnownSid(win32security.WinBuiltinAdministratorsSid)),
        }
        acl = win32security.GetFileSecurity(
            str(root), win32security.DACL_SECURITY_INFORMATION
        ).GetSecurityDescriptorDacl()
        if acl is None:
            raise InstallError("unsafe_program_permissions")
        for i in range(acl.GetAceCount()):
            ace = acl.GetAce(i)
            if (
                ace[0][0] == win32security.ACCESS_ALLOWED_ACE_TYPE
                and str(ace[-1]) not in allowed
                and ace[1] & 0x500D0156
            ):
                raise InstallError("unsafe_program_permissions")
    else:
        st = root.stat()
        if st.st_uid != os.getuid() or st.st_mode & 0o022:
            raise InstallError("unsafe_program_permissions")


@contextmanager
def installation_lock(root: Path):
    _program_root(root)
    management = secure_directory(root / "management")
    lock = management / "install.lock"
    handle = create_private_file(lock)
    close_handle(handle)
    fd = os.open(lock, os.O_RDWR)
    try:
        if os.fstat(fd).st_size == 0:
            os.write(fd, b"0")
        os.lseek(fd, 0, 0)
        try:
            if os.name == "nt":
                import msvcrt

                msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise InstallError("installation_busy", 4) from None
        yield management
    finally:
        os.close(fd)  # OS lock is also released after a process crash.


def _read_state(management: Path) -> dict:
    path = management / "install-state.json"
    if not path.exists():
        return {}
    check_private(path)
    if path.stat().st_size > 4 * 1024 * 1024:
        raise InstallError("invalid_install_state")
    state = json.loads(path.read_text(encoding="utf-8"))
    if state.get("schema") != 1:
        raise InstallError("unsupported_install_state")
    return state


def _version_path(root: Path, relative: str) -> Path:
    if not relative.startswith("versions/") or len(Path(relative).parts) != 2:
        raise InstallError("invalid_install_state")
    path = root / relative
    if not path.resolve().is_relative_to(root.resolve()):
        raise InstallError("invalid_install_state")
    _plain(path, True)
    return path


def _read_optional(path: Path) -> bytes | None:
    if not path.exists():
        return None
    return integration._config_bytes(path)


class Transaction:
    """Journal exact before/after bytes. Never restore over concurrent user edits."""

    def __init__(self, management: Path):
        self.path = management / "transaction.json"
        if self.path.exists():
            raise InstallError("recovery_required", 4)
        self.rows = []
        self._save()

    def record(self, path: Path, before: bytes | None):
        self.plan(path, before, _read_optional(path))

    def plan(self, path: Path, before: bytes | None, after: bytes | None):
        self.rows.append({"path": str(path.absolute()), "before": before, "after": after})
        self._save()

    def _save(self):
        encoded = [
            {
                k: (base64.b64encode(v).decode() if isinstance(v, bytes) else v)
                for k, v in row.items()
            }
            for row in self.rows
        ]
        private_write(self.path, json.dumps({"schema": 1, "files": encoded}).encode())

    def rollback(self):
        errors = []
        for row in reversed(self.rows):
            path = Path(row["path"])
            current = _read_optional(path)
            if current == row["before"]:
                continue
            if current != row["after"]:
                errors.append("concurrent_change")
                continue
            try:
                if row["before"] is None:
                    if path.exists():
                        path.unlink()
                else:
                    integration._atomic_config(path, current or b"", row["before"])
            except Exception:
                errors.append("restore_failed")
        if errors:
            raise InstallError("rollback_requires_manual_review", 4)
        self.finish()

    def finish(self):
        if self.path.exists():
            self.path.unlink()


def _health(executable: Path, profile: Path, management: Path):
    if profile.exists():
        return check_mcp(executable, profile)
    # Public synthetic diagnostics only; never infer authorization to real groups.
    with tempfile.TemporaryDirectory(prefix="health-", dir=management) as temp:
        test = Path(temp) / "private/profile.json"
        save_profile(test, mode="offline", groups="10001", authorized=True)
        return check_mcp(executable, test)


def install_bundle(
    source: Path,
    *,
    root: Path,
    profile: Path,
    confirmed: bool = False,
    program_only: bool = False,
    demo: bool = False,
    groups: str | None = None,
    codex_home: Path | None = None,
    skills_home: Path | None = None,
    replace_modified_skill: bool = False,
    repair: bool = False,
    health_check=None,
) -> dict:
    if not confirmed:
        raise InstallError("confirmation_required", 3)
    source = source.absolute()
    root = root.absolute()
    profile = profile.absolute()
    _reject_copy_overlap(source, root)  # Before creating directories or management files.
    normalized_data, normalized_root = profile.parent.resolve(), root.resolve()
    if normalized_data.is_relative_to(normalized_root) or normalized_root.is_relative_to(
        normalized_data
    ):
        raise InstallError("program_data_directories_must_be_separate", 4)
    manifest = verify_bundle(source)  # Before any mutation or launch of supplied code.
    if not profile.exists() and not (program_only or demo or groups):
        raise InstallError("group_authorization_required", 3)
    if profile.exists() and (demo or groups):
        current = profile_settings(profile)
        from .config import _ids

        requested = {"10001", "10002"} if demo else set(_ids(groups))
        if set(current.group_ids) != requested:
            raise InstallError("existing_authorization_preserved_use_wizard", 3)
    secure_directory(profile.parent)
    home = integration.resolve_codex_home(codex_home)
    skills = skills_home or Path.home() / ".agents/skills"
    with installation_lock(root) as management:
        old = _read_state(management)
        if old and Path(old["profile"]) != profile:
            raise InstallError("different_profile_requires_manual_review", 4)
        legacy_version = None
        if not old and (root / "qqk.exe").exists():
            from .desktop import runtime_asset

            known = json.loads(runtime_asset("legacy-versions.json").read_text())
            legacy_version = known.get(digest(root / "qqk.exe"))
            if legacy_version is None and not repair:
                raise InstallError("unknown_legacy_installation_confirm_repair", 4)
        if old.get("active"):
            if version_key(manifest["version"]) < version_key(old["version"]):
                raise InstallError("downgrade_refused", 4)
            active = _version_path(root, old["active"])
            try:
                verify_bundle(active)
            except (ValueError, OSError):
                if not repair:
                    raise InstallError("installed_files_modified_confirm_repair", 4) from None
        if program_only and (profile.parent / "integration.json").exists():
            previous_integration = json.loads((profile.parent / "integration.json").read_text())
            if previous_integration.get("active"):
                raise InstallError("existing_integration_requires_full_update", 4)
        if (management / "transaction.json").exists():
            raise InstallError("recovery_required", 4)
        version_directory = manifest["version"] + "-" + digest(source / MANIFEST)[:12]
        relative = "versions/" + version_directory
        destination = root / relative
        if destination.exists():
            try:
                verify_bundle(destination)
            except (ValueError, OSError):
                if not repair:
                    raise InstallError("installed_files_modified_confirm_repair", 4) from None
                relative += "-repair-" + uuid.uuid4().hex[:8]
                destination = root / relative
        if not destination.exists():
            _reject_copy_overlap(source, destination)  # Recheck the actual copy destination.
            secure_directory(destination)
            shutil.copytree(source, destination, dirs_exist_ok=True)
            verify_bundle(destination)
        receipt = management / "receipts" / (destination.name + ".json")
        private_write(receipt, (source / MANIFEST).read_bytes())
        created_profile = not profile.exists()
        existing_data = {p.name for p in profile.parent.glob("index.sqlite3*")}
        if demo and existing_data and created_profile:
            raise InstallError("existing_index_requires_configuration", 3)
        transaction = Transaction(management)
        try:
            if not program_only and created_profile:
                save_profile(
                    profile,
                    mode="offline",
                    groups="10001,10002" if demo else groups,
                    authorized=True,
                )
                transaction.record(profile, None)
                if demo:
                    result = import_jsonl(
                        destination / "_internal/assets/demo.jsonl", profile_settings(profile)
                    )
                    # The UI must distinguish an explicitly created synthetic demo from user data.
                    from .onboarding import record_activity

                    record_activity(
                        profile, "demo", {"kind": "messages", **result}, transaction=transaction
                    )
            health = (health_check or _health)(destination / "qqk.exe", profile, management)
            if not health.get("mcp_ok"):
                raise InstallError("mcp_health_failed")
            integrated = False
            if not program_only:
                integration.register(
                    profile,
                    destination / "qqk.exe",
                    codex_home=home,
                    skills_home=skills,
                    codex=integration.discover_codex(),
                    skill_source=destination / "_internal/assets/qq-research/SKILL.md",
                    replace_modified_skill=replace_modified_skill,
                    transaction=transaction,
                )
                integrated = True
            state_path = management / "install-state.json"
            before_state = _read_optional(state_path)
            state = {
                "schema": 1,
                "version": manifest["version"],
                "active": relative,
                "profile": str(profile),
                "codex_home": str(home),
                "skills_home": str(skills),
                "versions": list(dict.fromkeys([*old.get("versions", []), relative])),
                "registered": integrated,
            }
            payload = json.dumps(state, indent=2).encode()
            transaction.plan(state_path, before_state, payload)
            private_write(state_path, payload)
            transaction.finish()
        except BaseException:
            transaction.rollback()
            # Old knowledge is never overwritten or deleted by upgrade rollback.
            if created_profile and not profile.exists():
                for name in (
                    "index.sqlite3",
                    "index.sqlite3-wal",
                    "index.sqlite3-shm",
                    "index.sqlite3-journal",
                ):
                    path = profile.parent / name
                    if path.exists() and name not in existing_data:
                        check_private(path)
                        path.unlink()
            raise
        return {
            "status": "installed" if integrated else "configuration_required",
            "version": manifest["version"],
            "executable": str(destination / "QQKnowledge.exe"),
            "mcp_ok": True,
            "registered": integrated,
            "codex_detected": integration.discover_codex() is not None,
            "previous_version": old.get("version") or legacy_version,
        }


def uninstall(
    *,
    root: Path,
    confirmed: bool = False,
    delete_data: bool = False,
    confirm_delete_data: bool = False,
) -> dict:
    if not confirmed:
        raise InstallError("confirmation_required", 3)
    if delete_data and not confirm_delete_data:
        raise InstallError("data_deletion_confirmation_required", 3)
    if not root.exists():
        return {"status": "not_installed", "retained_data": True}
    with installation_lock(root) as management:
        state = _read_state(management)
        if not state:
            return {"status": "not_installed", "retained_data": True}
        if (management / "transaction.json").exists():
            raise InstallError("recovery_required", 4)
        profile = Path(state["profile"])
        # remove() verifies ownership even after CODEX_HOME has changed.
        integration.remove(profile)
        pending = []
        modified = []
        for relative in state.get("versions", []):
            folder = _version_path(root, relative)
            path = management / "receipts" / (folder.name + ".json")
            if not path.exists():
                continue
            _plain(path, False)
            manifest = json.loads(path.read_text(encoding="utf-8"))
            from .bundle import safe_name

            for name, expected in manifest["files"].items():
                if not safe_name(name):
                    raise InstallError("invalid_install_state")
                item = folder / name
                if not item.exists():
                    continue
                for parent in item.parents:
                    _plain(parent, True)
                    if parent == folder:
                        break
                _plain(item, False)
                if digest(item) != expected:
                    modified.append(relative + "/" + name)
                    continue
                try:
                    item.unlink()
                except OSError:
                    pending.append(relative + "/" + name)
            # Keep receipts and user-edited files. Never recursively delete an install root.
        if delete_data and profile.parent.exists():
            check_private(profile.parent, directory=True)
            for name in (
                "profile.json",
                "index.sqlite3",
                "index.sqlite3-wal",
                "index.sqlite3-shm",
                "index.sqlite3-journal",
                "integration.json",
                "codex-backup.toml",
                "last-sync.json",
            ):
                item = profile.parent / name
                if item.exists():
                    check_private(item)
                    item.unlink()
        state["active"] = None
        state["registered"] = False
        state["pending_cleanup"] = pending
        state["modified_files_retained"] = modified
        private_write(management / "install-state.json", json.dumps(state, indent=2).encode())
        return {
            "status": "cleanup_pending" if pending else "uninstalled",
            "retained_data": not delete_data,
            "pending_files": len(pending),
            "modified_files_retained": len(modified),
        }
