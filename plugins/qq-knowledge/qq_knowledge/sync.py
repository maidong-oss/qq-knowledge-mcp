"""Bounded, explicitly authorized reads into the local knowledge index."""

from __future__ import annotations

from collections import deque
from typing import Any

from .config import Settings
from .db import Entry, KnowledgeBase
from .extract import extract_bytes
from .importers import message_entry
from .napcat import NapCatClient


def _group_name(client: NapCatClient, gid: str) -> str:
    try:
        info = client.call("get_group_info", {"group_id": gid})
        if isinstance(info, dict):
            return str(info.get("group_name") or gid)[:2048]
    except Exception:
        pass  # Optional label only; never suppress a failed history/file request.
    return gid


def sync_recent(
    settings: Settings,
    count: int = 50,
    *,
    max_pages: int = 1,
    group_id: str | None = None,
    before: str | None = None,
    client: NapCatClient | None = None,
) -> dict[str, Any]:
    settings.require_groups()
    groups = (settings.check_group(group_id),) if group_id is not None else settings.group_ids
    if before is not None and (group_id is None or not before or len(before) > 128):
        raise ValueError("A history cursor requires one authorized group and a bounded message ID")
    count = max(1, min(100, int(count)))
    max_pages = max(1, min(20, int(max_pages)))
    if max_pages > 1:
        count = max(2, count)  # Inclusive cursor needs room for at least one older record.
    owned = client is None
    client = client or NapCatClient(settings)
    result: dict[str, Any] = {
        "mode": "recent-only" if max_pages == 1 and before is None else "bounded-history",
        "history_complete": False,
        "groups": {},
    }
    try:
        with KnowledgeBase(settings) as db:
            for gid in groups:
                stats: dict[str, Any] = {
                    "indexed": 0,
                    "skipped": 0,
                    "duplicates": 0,
                    "pages": 0,
                    "stop_reason": "page_limit",
                    "next_cursor": before,
                }
                result["groups"][gid] = stats
                seen: set[str] = set()
                cursor = before
                name = gid
                try:
                    for _ in range(max_pages):
                        payload: dict[str, Any] = {
                            "group_id": gid,
                            "count": count,
                            "reverseOrder": True,
                            "reverse_order": True,
                            "disable_get_url": True,
                            "parse_mult_msg": False,
                        }
                        if cursor is not None:
                            payload["message_seq"] = cursor
                        info = client.call("get_group_msg_history", payload)
                        if not isinstance(info, dict) or not isinstance(info.get("messages"), list):
                            raise ValueError("Invalid history response")
                        messages = info["messages"]
                        if len(messages) > count:
                            raise ValueError("History response exceeds requested page size")
                        stats["pages"] += 1
                        if not messages:
                            stats["stop_reason"] = "empty_page"
                            break
                        if stats["pages"] == 1:
                            name = _group_name(client, gid)
                            stats["group_name"] = name
                        entries = []
                        for raw in messages:
                            try:
                                if not isinstance(raw, dict):
                                    raise ValueError("Invalid message")
                                if str(raw.get("group_id", gid)) != gid:
                                    raise PermissionError("Cross-group response")
                                if raw.get("message_type", "group") != "group":
                                    raise PermissionError("Not a group message")
                                entry = message_entry(
                                    {**raw, "group_id": gid}, settings, group_name=name
                                )
                                if entry.uid in seen:
                                    stats["duplicates"] += 1
                                    continue
                                db.upsert(entry)
                                seen.add(entry.uid)
                                entries.append(entry)
                                stats["indexed"] += 1
                            except (ValueError, TypeError, PermissionError, OverflowError):
                                stats["skipped"] += 1
                        if not entries:
                            stats["stop_reason"] = "no_progress"
                            break
                        oldest = min(
                            entries,
                            key=lambda e: (e.timestamp, int(e.metadata.get("message_seq") or 0)),
                        )
                        # NapCat resolves this argument as a short message_id, NOT
                        # an arithmetic sequence. Never decrement it (IDs may be negative).
                        next_cursor = oldest.source_id
                        stats["next_cursor"] = next_cursor
                        if next_cursor == cursor:
                            stats["stop_reason"] = "no_progress"
                            break
                        cursor = next_cursor
                        if len(messages) < count:
                            stats["stop_reason"] = "short_page"
                            break
                except Exception as exc:
                    stats["error"] = type(exc).__name__
                    stats["stop_reason"] = "error"
    finally:
        if owned:
            client.close()
    return result


def _collect_files(client: NapCatClient, gid: str, max_files: int) -> tuple[list, dict]:
    queue = deque([(None, "", 0)])
    queued: set[str] = set()
    seen_files: set[str] = set()
    found: list[tuple[dict, str]] = []
    coverage = {
        "folders_checked": 0,
        "truncated": False,
        "complete": False,
        "scope": "bounded listing; backend availability may be incomplete",
    }
    request_count = min(1000, max_files + 1)
    while queue and len(found) < max_files and coverage["folders_checked"] < 50:
        folder_id, prefix, depth = queue.popleft()
        payload = {"group_id": gid, "file_count": request_count}
        if folder_id is None:
            info = client.call("get_group_root_files", payload)
        else:
            info = client.call("get_group_files_by_folder", {**payload, "folder_id": folder_id})
        coverage["folders_checked"] += 1
        if (
            not isinstance(info, dict)
            or not isinstance(info.get("files"), list)
            or not isinstance(info.get("folders"), list)
        ):
            raise ValueError("Invalid file listing response")
        files, folders = info["files"], info["folders"]
        if len(files) + len(folders) >= request_count:
            coverage["truncated"] = True
        for item in files:
            if not isinstance(item, dict):
                raise ValueError("Invalid file row")
            if str(item.get("group_id", gid)) != gid:
                raise PermissionError("Cross-group file response")
            fid = str(item.get("file_id") or item.get("id") or "")
            if not fid or fid in seen_files:
                continue
            if len(found) == max_files:
                coverage["truncated"] = True
                break
            seen_files.add(fid)
            found.append((item, prefix))
        if depth >= 3:
            coverage["truncated"] |= bool(folders)
            continue
        for folder in folders:
            if not isinstance(folder, dict):
                raise ValueError("Invalid folder row")
            if str(folder.get("group_id", gid)) != gid:
                raise PermissionError("Cross-group folder response")
            child_id = str(folder.get("folder_id") or folder.get("id") or "")
            if child_id and child_id not in queued:
                if len(queued) >= 300:
                    coverage["truncated"] = True
                    break
                queued.add(child_id)
                name = str(folder.get("folder_name") or folder.get("name") or child_id)[:256]
                queue.append((child_id, prefix + name + "/", depth + 1))
    coverage["truncated"] |= bool(queue)
    return found, coverage


def sync_files(
    settings: Settings,
    *,
    download: bool = False,
    max_files: int = 100,
    client: NapCatClient | None = None,
) -> dict[str, Any]:
    settings.require_groups()
    max_files = max(1, min(1000, int(max_files)))
    if download and not settings.allowed_download_hosts:
        raise ValueError("Set QQK_ALLOWED_DOWNLOAD_HOSTS before enabling downloads")
    owned = client is None
    client = client or NapCatClient(settings)
    result: dict[str, Any] = {"download_requested": download, "groups": {}}
    try:
        with KnowledgeBase(settings) as db:
            for gid in settings.group_ids:
                stats = {
                    "indexed_files": 0,
                    "downloads_attempted": 0,
                    "downloads_processed": 0,
                    "downloads_failed": 0,
                    "extraction_incomplete": 0,
                    "invalid_files": 0,
                }
                result["groups"][gid] = stats
                try:
                    file_rows, coverage = _collect_files(client, gid, max_files)
                    stats["coverage"] = coverage
                    name = _group_name(client, gid)
                    for file, prefix in file_rows:
                        try:
                            fid = str(file.get("file_id") or file.get("id"))
                            busid = file.get("busid")
                            title = prefix + str(file.get("file_name") or file.get("name") or fid)
                            stamp = int(file.get("upload_time", 0) or 0)
                            size = int(file.get("file_size", 0) or 0)
                            if len(fid) > 1024 or len(title) > 2048 or size < 0:
                                raise ValueError("Invalid file metadata")
                            uid = f"file:{gid}:{fid}"
                            stored = db.get(uid)
                            unchanged = (
                                stored
                                and stored["timestamp"] == stamp
                                and stored["metadata"].get("size") == size
                            )
                            content = stored["content"] if unchanged else ""
                            status = (
                                stored["metadata"].get("extract_status", "not downloaded")
                                if unchanged
                                else "not downloaded"
                            )
                            if download:
                                stats["downloads_attempted"] += 1
                                try:
                                    if size > settings.max_file_bytes:
                                        raise ValueError("File exceeds configured limit")
                                    payload = {"group_id": gid, "file_id": fid}
                                    if (
                                        busid is not None
                                    ):  # Older adapters require it; newer NapCat does not.
                                        payload["busid"] = int(busid)
                                    data = client.call("get_group_file_url", payload)
                                    if not isinstance(data, dict) or not isinstance(
                                        data.get("url"), str
                                    ):
                                        raise ValueError("Missing file URL")
                                    blob = client.download(data["url"])
                                    if len(blob) > settings.max_file_bytes:
                                        raise ValueError("File exceeds configured limit")
                                    content, status = extract_bytes(title, blob)
                                    stats["downloads_processed"] += 1
                                    if status != "ok":
                                        stats["extraction_incomplete"] += 1
                                except Exception as exc:
                                    status = "download failed: " + type(exc).__name__
                                    stats["downloads_failed"] += 1
                            db.upsert(
                                Entry(
                                    uid=uid,
                                    group_id=gid,
                                    group_name=name,
                                    kind="file",
                                    timestamp=stamp,
                                    sender=str(
                                        file.get("uploader_name") or file.get("uploader") or ""
                                    )[:2048],
                                    title=title,
                                    content=content,
                                    source_id=fid,
                                    metadata={
                                        "source": "napcat",
                                        "busid": busid,
                                        "size": size,
                                        "extract_status": status,
                                        "downloaded_content": bool(content),
                                    },
                                )
                            )
                            stats["indexed_files"] += 1
                        except (ValueError, TypeError, OverflowError):
                            stats["invalid_files"] += 1
                except Exception as exc:
                    stats["error"] = type(exc).__name__
    finally:
        if owned:
            client.close()
    return result
