"""Transactional, reversible Codex integration. No other project instructions are edited."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import uuid
from pathlib import Path

import tomlkit

from .profile import private_write, read_profile
from .storage import _plain, check_private, close_handle, create_private_file, secure_directory

NAME = "qqKnowledge"


def resolve_codex_home(explicit: Path | None = None) -> Path:
    value = explicit or os.environ.get("CODEX_HOME") or Path.home() / ".codex"
    path = Path(value).expanduser()
    if not path.is_absolute():
        raise IntegrationError("codex_home_must_be_absolute")
    return path


class IntegrationError(RuntimeError):
    pass


def discover_codex() -> Path | None:
    found = shutil.which("codex")
    if found:
        return Path(found).absolute()
    local = Path(os.environ.get("LOCALAPPDATA", str(Path.home())))
    candidates = list((local / "OpenAI" / "Codex" / "bin").glob("*/codex.exe"))
    return max(candidates, key=lambda p: p.stat().st_mtime) if candidates else None


def _fingerprint(value) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def _config_bytes(path: Path) -> bytes:
    # Existing Codex directories may inherit their user's ACL. Never change them here.
    for parent in reversed(path.parent.absolute().parents):
        if parent.exists():
            _plain(parent, True)
    if path.parent.exists():
        _plain(path.parent, True)
    if path.exists() or path.is_symlink():
        _plain(path, False)
        if path.stat().st_size > 2 * 1024 * 1024:
            raise IntegrationError("config_too_large")
        return path.read_bytes()
    return b""


def _atomic_config(path: Path, expected: bytes, updated: bytes) -> None:
    if not path.parent.exists():
        secure_directory(path.parent)
    if _config_bytes(path) != expected:
        raise IntegrationError("configuration_changed_retry")
    temp = path.with_name(".qqk-" + uuid.uuid4().hex + ".tmp")
    handle = create_private_file(temp)
    try:
        try:
            if os.name == "nt":
                import win32file

                win32file.WriteFile(handle, updated)
                win32file.FlushFileBuffers(handle)
            else:
                view = memoryview(updated)
                while view:
                    view = view[os.write(handle, view) :]
                os.fsync(handle)
        finally:
            close_handle(handle)
        if _config_bytes(path) != expected:
            raise IntegrationError("configuration_changed_retry")
        os.replace(temp, path)
    finally:
        if temp.exists():
            temp.unlink()


def _server_definition(executable: Path, profile: Path, codex: Path | None) -> tuple[dict, str]:
    args = ["--profile", str(profile.absolute()), "serve"]
    if codex:
        # Official registration is rendered in a disposable Codex home, then only
        # our entry is merged. The live user configuration is never given to CLI.
        with tempfile.TemporaryDirectory(prefix="codex-stage-", dir=profile.parent) as stage:
            env = {k: v for k, v in os.environ.items() if not k.startswith("QQK_")}
            env["CODEX_HOME"] = stage
            proc = subprocess.run(
                [str(codex), "mcp", "add", NAME, "--", str(executable), *args],
                env=env,
                capture_output=True,
                timeout=20,
                check=False,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
            )
            if proc.returncode != 0:
                raise IntegrationError("codex_registration_failed")
            doc = tomlkit.parse((Path(stage) / "config.toml").read_text(encoding="utf-8"))
            entry = doc["mcp_servers"][NAME].unwrap()
            if entry.get("command") != str(executable) or entry.get("args") != args:
                raise IntegrationError("unexpected_codex_definition")
            return entry, "official_cli"
    return {
        "command": str(executable),
        "args": args,
        "startup_timeout_sec": 20,
        "tool_timeout_sec": 120,
    }, "toml_merge"


def register(
    profile: Path,
    executable: Path,
    *,
    codex_home: Path | None = None,
    skills_home: Path | None = None,
    codex: Path | None = None,
    skill_source: Path | None = None,
    replace_modified_skill: bool = False,
    transaction=None,
) -> dict:
    read_profile(profile)
    executable = executable.absolute()
    if not executable.is_file():
        raise IntegrationError("server_executable_missing")
    home = resolve_codex_home(codex_home)
    target = home / "config.toml"
    before = _config_bytes(target)
    doc = tomlkit.parse(before.decode("utf-8"))
    entry, method = _server_definition(executable, profile, codex)
    state_path = profile.parent / "integration.json"
    if state_path.exists():
        check_private(state_path)
    state = json.loads(state_path.read_text(encoding="utf-8")) if state_path.exists() else {}
    if state.get("active") and Path(state["config_path"]) != target.absolute():
        raise IntegrationError("codex_home_changed_remove_previous_integration_first")
    existing = doc.get("mcp_servers", {}).get(NAME)
    if existing is not None:
        if not state.get("active") or _fingerprint(existing) != state.get("entry_hash"):
            raise IntegrationError("same_name_conflict")
    backup = profile.parent / "codex-backup.toml"
    if not state.get("active"):
        private_write(backup, before)
    old_state = state_path.read_bytes() if state_path.exists() else None
    previous = dict(state)
    state = {
        "active": True,
        "config_path": str(target.absolute()),
        "entry_hash": _fingerprint(entry),
        "method": method,
        "backup_path": str(backup),
        "skill_path": None,
        "skill_hash": None,
    }
    if "mcp_servers" not in doc:
        doc["mcp_servers"] = tomlkit.table()
    doc["mcp_servers"][NAME] = entry
    updated = tomlkit.dumps(doc).encode("utf-8")
    skill_path = None
    created = False
    skill_changed = False
    skill_before = None
    try:
        if skill_source is not None:
            skill_dir = (skills_home or Path.home() / ".agents" / "skills") / "qq-research"
            skill_path = skill_dir / "SKILL.md"
            if previous.get("active") and previous.get("skill_path") not in (
                None,
                str(skill_path.absolute()),
            ):
                raise IntegrationError("skills_home_changed_remove_previous_integration_first")
            payload = skill_source.read_bytes()
            skill_before = _config_bytes(skill_path) if skill_path.exists() else None
            owned = (
                previous.get("skill_path") == str(skill_path.absolute())
                and skill_before is not None
                and hashlib.sha256(skill_before).hexdigest() == previous.get("skill_hash")
            )
            if (
                skill_before is not None
                and skill_before != payload
                and not owned
                and not replace_modified_skill
            ):
                raise IntegrationError("existing_skill_conflict")
            created = not skill_path.exists()
            if created or skill_before != payload:
                if created:
                    secure_directory(skill_dir)
                else:
                    private_write(
                        profile.parent / ("skill-backup-" + uuid.uuid4().hex + ".md"), skill_before
                    )
                if transaction:
                    transaction.plan(skill_path, skill_before, payload)
                _atomic_config(skill_path, skill_before or b"", payload)
                skill_changed = True
                state["skill_path"] = str(skill_path.absolute())
                state["skill_hash"] = hashlib.sha256(payload).hexdigest()
            elif owned:
                state["skill_path"] = previous.get("skill_path")
                state["skill_hash"] = previous.get("skill_hash")
        # Write rollback metadata before registration, so an interrupted install
        # can still remove exactly our own entry on its next run.
        state_bytes = json.dumps(state, indent=2).encode()
        if transaction:
            transaction.plan(state_path, old_state, state_bytes)
            transaction.plan(target, before if target.exists() else None, updated)
        private_write(state_path, state_bytes)
        _atomic_config(target, before, updated)
    except BaseException:
        if before != updated and _config_bytes(target) == updated:
            _atomic_config(target, updated, before)
        if (
            skill_changed
            and state.get("skill_path")
            and skill_path
            and skill_path.exists()
            and hashlib.sha256(skill_path.read_bytes()).hexdigest() == state["skill_hash"]
        ):
            if created:
                skill_path.unlink()
            else:
                _atomic_config(skill_path, payload, skill_before)
        if old_state is not None:
            private_write(state_path, old_state)
        elif state_path.exists():
            state_path.unlink()
        raise
    return {"registered": True, "method": method, "restart_required": True}


def remove(profile: Path) -> dict:
    state_path = profile.parent / "integration.json"
    if not state_path.exists():
        return {"removed": False, "reason": "not_registered"}
    check_private(state_path)
    state = json.loads(state_path.read_text(encoding="utf-8"))
    if not state.get("active"):
        return {"removed": False, "reason": "already_removed"}
    target = Path(state["config_path"])
    before = _config_bytes(target)
    doc = tomlkit.parse(before.decode("utf-8"))
    existing = doc.get("mcp_servers", {}).get(NAME)
    if existing is not None:
        if _fingerprint(existing) != state["entry_hash"]:
            raise IntegrationError("configuration_changed_manual_review")
        del doc["mcp_servers"][NAME]
        _atomic_config(target, before, tomlkit.dumps(doc).encode("utf-8"))
    if state.get("skill_path"):
        path = Path(state["skill_path"])
        if (
            path.exists()
            and not path.is_symlink()
            and hashlib.sha256(_config_bytes(path)).hexdigest() == state["skill_hash"]
        ):
            path.unlink()
    state["active"] = False
    private_write(state_path, json.dumps(state, indent=2).encode())
    return {"removed": True}


def registration_status(profile: Path) -> bool:
    state_path = profile.parent / "integration.json"
    if not state_path.exists():
        return False
    check_private(state_path)
    state = json.loads(state_path.read_text(encoding="utf-8"))
    if not state.get("active"):
        return False
    doc = tomlkit.parse(_config_bytes(Path(state["config_path"])).decode("utf-8"))
    entry = doc.get("mcp_servers", {}).get(NAME)
    return entry is not None and _fingerprint(entry) == state.get("entry_hash")
