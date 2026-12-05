"""Local-only configuration and explicit group authorization."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path


def _ids(raw: str) -> tuple[str, ...]:
    ids = tuple(dict.fromkeys(part.strip() for part in raw.split(",") if part.strip()))
    if not all(re.fullmatch(r"[1-9][0-9]{0,19}", part) for part in ids):
        raise ValueError("QQK_GROUP_IDS must be a comma-separated list of numeric QQ group IDs")
    return ids


@dataclass(frozen=True)
class Settings:
    db_path: Path
    group_ids: tuple[str, ...]
    napcat_url: str
    napcat_token: str = field(repr=False)
    allowed_download_hosts: tuple[str, ...]
    max_file_bytes: int = 10 * 1024 * 1024

    @classmethod
    def from_env(cls) -> "Settings":
        if os.environ.get("QQK_PROFILE"):
            from .profile import profile_settings

            return profile_settings(Path(os.environ["QQK_PROFILE"]).absolute())
        path = Path(os.environ.get("QQK_DB_PATH", "~/.qq-knowledge/index.sqlite3")).expanduser()
        raw_hosts = os.environ.get("QQK_ALLOWED_DOWNLOAD_HOSTS", "")
        hosts = tuple(h.lower().strip() for h in raw_hosts.split(",") if h.strip())
        for host in hosts:
            if any(c in host for c in "/:@? #") or host.startswith(".") or host.endswith("."):
                raise ValueError("Invalid QQK_ALLOWED_DOWNLOAD_HOSTS entry")
        return cls(
            db_path=path,
            group_ids=_ids(os.environ.get("QQK_GROUP_IDS", "")),
            napcat_url=os.environ.get("QQK_NAPCAT_URL", "http://127.0.0.1:3000"),
            napcat_token=os.environ.get("QQK_NAPCAT_TOKEN", ""),
            allowed_download_hosts=hosts,
            max_file_bytes=int(os.environ.get("QQK_MAX_FILE_BYTES", str(10 * 1024 * 1024))),
        )

    def check_group(self, group_id: object) -> str:
        if not self.group_ids:
            raise PermissionError("Set QQK_GROUP_IDS to the groups you are authorized to index")
        gid = str(group_id)
        if gid not in self.group_ids:
            raise PermissionError("Group is not in QQK_GROUP_IDS")
        return gid

    def require_groups(self) -> None:
        if not self.group_ids:
            raise PermissionError("QQK_GROUP_IDS is empty; no QQ groups have been authorized")
        if _ids(",".join(self.group_ids)) != self.group_ids:
            raise ValueError("Invalid or duplicate authorized group IDs")
        if not 1 <= self.max_file_bytes <= 100 * 1024 * 1024:
            raise ValueError("QQK_MAX_FILE_BYTES must be between 1 and 104857600")
