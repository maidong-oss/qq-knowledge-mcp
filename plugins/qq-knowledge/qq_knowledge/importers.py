"""Import approved JSONL messages and locally downloaded group attachments."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

from .config import Settings
from .db import Entry, KnowledgeBase
from .extract import extract_file


def render_segments(message: object) -> tuple[str, str | None]:
    if isinstance(message, str):

        def unescape(value: str) -> str:
            return (
                value.replace("&#91;", "[")
                .replace("&#93;", "]")
                .replace("&#44;", ",")
                .replace("&amp;", "&")
            )

        segments = []
        offset = 0
        for match in re.finditer(r"\[CQ:([a-zA-Z_]+)((?:,[^\]]*)?)\]", message):
            segments.append(
                {"type": "text", "data": {"text": unescape(message[offset : match.start()])}}
            )
            values = {}
            for field in match.group(2).lstrip(",").split(","):
                key, sep, value = field.partition("=")
                if sep:
                    values[key] = unescape(value)
            segments.append({"type": match.group(1), "data": values})
            offset = match.end()
        segments.append({"type": "text", "data": {"text": unescape(message[offset:])}})
        return render_segments(segments)
    if not isinstance(message, list):
        return str(message or ""), None
    parts: list[str] = []
    reply_to = None
    for seg in message:
        if not isinstance(seg, dict):
            continue
        typ = str(seg.get("type", ""))
        data = seg.get("data") or {}
        if not isinstance(data, dict):
            data = {}
        if typ == "text":
            parts.append(str(data.get("text", "")))
        elif typ == "reply":
            reply_to = str(data.get("id", ""))[:128] or None
            parts.append(f"[回复消息 {reply_to}] ")
        elif typ == "at":
            parts.append(f"@{data.get('qq', '成员')} ")
        elif typ in {"file", "image", "video", "record"}:
            name = data.get("name") or data.get("file_name") or typ
            parts.append(f"[{typ}: {name}] ")
        elif typ in {"forward", "json", "xml", "markdown"}:
            parts.append(f"[{typ}] ")
    return "".join(parts), reply_to


def message_entry(raw: dict[str, Any], settings: Settings, group_name: str = "") -> Entry:
    gid = settings.check_group(raw.get("group_id"))
    raw_id = raw.get("message_id", raw.get("id"))
    if raw_id is None:
        raise ValueError("Message needs message_id or id")
    message_id = str(raw_id)
    if not message_id or len(message_id) > 128 or any(ord(c) < 32 for c in message_id):
        raise ValueError("Invalid message ID")
    sender = raw.get("sender", "")
    if isinstance(sender, dict):
        sender = sender.get("card") or sender.get("nickname") or sender.get("user_id") or ""
    sender = str(sender or raw.get("user_id") or "")
    if "message" not in raw and "text" in raw:
        if not isinstance(raw["text"], str):
            raise ValueError("Export text must be a string")
        message, reply_to = raw["text"], None
    else:
        message, reply_to = render_segments(raw.get("message", raw.get("raw_message", "")))
    if not message and isinstance(raw.get("raw_message"), str):
        message = raw["raw_message"]
    stamp = int(raw.get("time", raw.get("timestamp", 0)) or 0)
    if not 0 <= stamp <= 2**63 - 1:
        raise ValueError("Invalid message timestamp")
    seq = str(raw.get("message_seq") or "")
    if not re.fullmatch(r"[0-9]{1,20}", seq):
        seq = ""
    return Entry(
        uid=f"msg:{gid}:{message_id}",
        group_id=gid,
        group_name=str(raw.get("group_name") or group_name or gid),
        kind="message",
        timestamp=stamp,
        sender=sender,
        title=f"群消息 {message_id}",
        content=message,
        source_id=message_id,
        metadata={"reply_to": reply_to, "message_seq": seq},
    )


MAX_JSONL_LINE_BYTES = 1_048_576


def import_jsonl(path: Path, settings: Settings) -> dict[str, int]:
    """Strict UTF-8 per physical line; I/O/storage failures remain fatal (CLI code 2)."""
    counts = {
        "imported": 0,
        "unauthorized_skipped": 0,
        "malformed": 0,
        "encoding_errors": 0,
        "json_errors": 0,
        "record_errors": 0,
        "oversized_lines": 0,
    }
    with KnowledgeBase(settings) as db, path.open("rb") as handle:
        first = True
        while line := handle.readline(MAX_JSONL_LINE_BYTES + 1):
            if len(line) > MAX_JSONL_LINE_BYTES:
                while not line.endswith(b"\n"):
                    line = handle.readline(MAX_JSONL_LINE_BYTES + 1)
                    if not line:
                        break
                counts["oversized_lines"] += 1
                counts["malformed"] += 1
                first = False
                continue
            try:
                decoded = line.decode("utf-8-sig" if first else "utf-8", errors="strict")
            except UnicodeDecodeError:
                counts["encoding_errors"] += 1
                counts["malformed"] += 1
                first = False
                continue
            first = False
            if not decoded.strip():
                continue
            try:
                raw = json.loads(decoded)
            except (ValueError, RecursionError):
                counts["json_errors"] += 1
                counts["malformed"] += 1
                continue
            try:
                if not isinstance(raw, dict):
                    raise ValueError("JSONL row must be an object")
                entry = message_entry(raw, settings)
            except PermissionError:
                counts["unauthorized_skipped"] += 1
                continue
            except (ValueError, TypeError, OverflowError):
                counts["record_errors"] += 1
                counts["malformed"] += 1
                continue
            # Do not mistake storage permission errors for group authorization skips.
            try:
                db.upsert(entry)
            except (ValueError, TypeError, OverflowError):
                counts["record_errors"] += 1
                counts["malformed"] += 1
                continue
            counts["imported"] += 1
    return counts


def import_local_files(folder: Path, group_id: str, settings: Settings) -> dict[str, int]:
    gid = settings.check_group(group_id)
    folder = folder.expanduser().resolve(strict=True)
    if not folder.is_dir():
        raise ValueError("Expected directory")
    imported, skipped, incomplete = 0, 0, 0
    with KnowledgeBase(settings) as db:
        for path in sorted(folder.rglob("*")):
            if not path.is_file() or path.is_symlink() or not path.resolve().is_relative_to(folder):
                continue
            rel = path.relative_to(folder).as_posix()
            if path.name.startswith(".") or any(x.startswith(".") for x in Path(rel).parts):
                skipped += 1
                continue
            content, status = extract_file(path, settings.max_file_bytes)
            incomplete += status != "ok"
            # Even unsupported files are searchable by name and provenance.
            fid = hashlib.sha256((gid + "\0" + str(path)).encode()).hexdigest()[:24]
            db.upsert(
                Entry(
                    uid=f"file:{gid}:local:{fid}",
                    group_id=gid,
                    group_name=gid,
                    kind="file",
                    timestamp=int(path.stat().st_mtime),
                    sender="",
                    title=rel,
                    content=content,
                    source_id=f"local:{fid}",
                    metadata={
                        "source": "local-import",
                        "relative_path": rel,
                        "extract_status": status,
                        "byte_size": path.stat().st_size,
                    },
                )
            )
            imported += 1
    return {"indexed": imported, "skipped_hidden": skipped, "extraction_incomplete": incomplete}
