"""Per-user desktop profile. Token bytes are protected by Windows user-scope DPAPI."""

from __future__ import annotations

import base64
import json
import os
import uuid
from pathlib import Path

from .config import Settings, _ids
from .napcat import validate_loopback_url
from .storage import check_private, close_handle, create_private_file, secure_directory


class CredentialStorageError(RuntimeError):
    """DPAPI unavailable: never fall back to plaintext or machine-scope encryption."""


def data_directory() -> Path:
    if os.environ.get("QQK_DATA_DIR"):
        return Path(os.environ["QQK_DATA_DIR"]).absolute()
    if os.name == "nt":
        return Path(os.environ["LOCALAPPDATA"]) / "QQKnowledge"
    return Path.home() / ".qq-knowledge"


def private_write(path: Path, data: bytes) -> None:
    secure_directory(path.parent)
    if path.exists() or path.is_symlink():
        check_private(path)
    temp = path.with_name("." + path.name + "." + uuid.uuid4().hex + ".tmp")
    handle = create_private_file(temp)
    try:
        try:
            if os.name == "nt":
                import win32file

                win32file.WriteFile(handle, data)
                win32file.FlushFileBuffers(handle)
            else:
                view = memoryview(data)
                while view:
                    view = view[os.write(handle, view) :]
                os.fsync(handle)
        finally:
            close_handle(handle)
        os.replace(temp, path)
        check_private(path)
    finally:
        if temp.exists():
            temp.unlink()


def protect_token(token: str) -> str:
    if not token:
        return ""
    if os.name != "nt":
        raise ValueError("Desktop token storage requires Windows DPAPI; use environment for CLI")
    import win32crypt

    try:
        return base64.b64encode(
            win32crypt.CryptProtectData(token.encode("utf-8"), None, None, None, None, 1)
        ).decode("ascii")
    except Exception:
        raise CredentialStorageError("Windows user credential store unavailable") from None


def unprotect_token(value: str) -> str:
    if not value:
        return ""
    if os.name != "nt":
        raise ValueError("DPAPI token cannot be opened on this system")
    import win32crypt

    try:
        return win32crypt.CryptUnprotectData(
            base64.b64decode(value, validate=True), None, None, None, 1
        )[1].decode("utf-8")
    except Exception:
        raise ValueError("Saved token cannot be decrypted; enter it again in the wizard") from None


def read_profile(path: Path) -> dict:
    secure_directory(path.parent)
    check_private(path)
    if path.stat().st_size > 65536:
        raise ValueError("Profile size limit")
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("version") != 1:
        raise ValueError("Unsupported profile version")
    if data.get("mode") not in ("offline", "napcat"):
        raise ValueError("Unsupported profile mode")
    return data


def save_profile(
    path: Path,
    *,
    mode: str,
    groups: str,
    url: str = "http://127.0.0.1:3000",
    token: str | None = None,
    hosts: str = "",
    count: int = 50,
    max_files: int = 100,
    download: bool = False,
    authorized: bool = False,
) -> dict:
    if not authorized:
        raise PermissionError("Explicit group authorization is required")
    ids = _ids(groups)
    if not ids:
        raise ValueError("At least one authorized group is required")
    if mode not in ("offline", "napcat"):
        raise ValueError("Unsupported profile mode")
    url = validate_loopback_url(url)
    approved = tuple(h.strip().lower() for h in hosts.split(",") if h.strip())
    if any(not h or any(c in h for c in "/:@? #*") or "." not in h for h in approved):
        raise ValueError("Exact HTTPS download hostnames required")
    if download and not approved:
        raise ValueError("Approve download hosts before enabling download")
    previous = read_profile(path) if path.exists() else {}
    encrypted = previous.get("token_dpapi", "") if token is None else protect_token(token)
    if mode == "offline":
        encrypted = ""
    if mode == "napcat" and not encrypted:
        raise ValueError("NapCat mode requires a token")
    data = {
        "version": 1,
        "mode": mode,
        "group_ids": list(ids),
        "napcat_url": url,
        "token_dpapi": encrypted,
        "allowed_download_hosts": list(approved),
        "count": max(1, min(100, int(count))),
        "max_files": max(1, min(1000, int(max_files))),
        "download": bool(download),
    }
    private_write(path, json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8"))
    return data


def profile_settings(path: Path) -> Settings:
    data = read_profile(path)
    ids = _ids(",".join(data["group_ids"]))
    settings = Settings(
        path.parent / "index.sqlite3",
        ids,
        validate_loopback_url(data["napcat_url"]),
        unprotect_token(data.get("token_dpapi", "")) if data["mode"] == "napcat" else "",
        tuple(data.get("allowed_download_hosts", [])),
    )
    settings.require_groups()
    return settings
