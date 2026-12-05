"""Bounded release inventory checks. Hash integrity is not publisher authentication."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path, PurePosixPath

from .storage import _plain

MANIFEST = "BUNDLE-MANIFEST.json"
MAX_TOTAL = 512 * 1024 * 1024


class BundleError(ValueError):
    pass


def digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        while chunk := stream.read(1024 * 1024):
            h.update(chunk)
    return h.hexdigest()


def safe_name(name: str) -> bool:
    p = PurePosixPath(name)
    return (
        isinstance(name, str)
        and bool(name)
        and not p.is_absolute()
        and p.as_posix() == name
        and ".." not in p.parts
        and not any(c in name for c in "\\:\r\n\x00")
        and all(not part.endswith((".", " ")) for part in p.parts)
    )


def inventory(folder: Path) -> dict[str, str]:
    result = {}
    total = 0
    folded = set()
    for ancestor in reversed(folder.absolute().parents):
        _plain(ancestor, True)
    _plain(folder, True)
    for path in folder.rglob("*"):
        _plain(path, path.is_dir())
        if path.is_dir():
            continue
        name = path.relative_to(folder).as_posix()
        if name == MANIFEST:
            continue
        if not safe_name(name) or name.casefold() in folded:
            raise BundleError("unsafe_bundle_path")
        folded.add(name.casefold())
        total += path.stat().st_size
        if total > MAX_TOTAL or len(result) >= 8000:
            raise BundleError("bundle_size_limit")
        result[name] = digest(path)
    return result


def version_key(value: str) -> tuple[int, int, int, int, int]:
    """Parse bounded legacy/stable and rc post-release versions for safe upgrades."""
    match = re.fullmatch(
        r"([0-9]{1,9})\.([0-9]{1,9})\.([0-9]{1,9})(?:rc([0-9]{1,9})(?:\.post([0-9]{1,9}))?)?",
        value,
    )
    if not match:
        raise BundleError("unsupported_bundle_version")
    major, minor, patch, candidate, post = match.groups()
    return (
        int(major),
        int(minor),
        int(patch),
        int(candidate) if candidate is not None else 1_000_000_000,
        int(post or 0),
    )


def write_manifest(folder: Path, version: str) -> dict:
    data = {"schema": 1, "version": version, "files": inventory(folder)}
    (folder / MANIFEST).write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    return data


def verify_bundle(folder: Path) -> dict:
    path = folder / MANIFEST
    _plain(path, False)
    if path.stat().st_size > 4 * 1024 * 1024:
        raise BundleError("manifest_size_limit")
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("schema") != 1:
        raise BundleError("unsupported_bundle_version")
    version_key(str(data.get("version", "")))
    files = data.get("files")
    if not isinstance(files, dict) or not 1 <= len(files) <= 8000:
        raise BundleError("invalid_manifest")
    if any(not safe_name(k) or not re.fullmatch(r"[0-9a-f]{64}", str(v)) for k, v in files.items()):
        raise BundleError("invalid_manifest")
    if not {"qqk.exe", "QQKnowledge.exe", "_internal/assets/qq-research/SKILL.md"}.issubset(files):
        raise BundleError("incomplete_bundle")
    if inventory(folder) != files:
        raise BundleError("checksum_mismatch")
    return data
