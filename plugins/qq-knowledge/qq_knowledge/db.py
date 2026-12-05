"""SQLite knowledge store with source IDs and optional FTS5 trigram indexing."""

from __future__ import annotations

import json
import sqlite3
import time
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import quote

from .config import Settings
from .storage import DatabaseGuard


@dataclass
class Entry:
    uid: str
    group_id: str
    group_name: str
    kind: str  # message | file
    timestamp: int
    sender: str
    title: str
    content: str
    source_id: str
    metadata: dict[str, Any] = field(default_factory=dict)


def citation(row: dict[str, Any]) -> str:
    gid = quote(str(row["group_id"]), safe="")
    kind = "message" if row["kind"] == "message" else "file"
    return f"qqk://group/{gid}/{kind}/{quote(str(row['source_id']), safe='')}"


def _row(row: sqlite3.Row) -> dict[str, Any]:
    entry = dict(row)
    entry["metadata"] = json.loads(entry.pop("metadata_json") or "{}")
    entry["citation"] = citation(entry)
    return entry


class KnowledgeBase:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.settings.require_groups()
        self._guard = DatabaseGuard(settings.db_path)
        try:
            self.conn = sqlite3.connect(self._guard.path, timeout=15)
        except BaseException:
            self._guard.close()
            raise
        try:
            self._initialize()
            self._guard.check()
        except BaseException:
            self.close()
            raise

    def _initialize(self) -> None:
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA busy_timeout=15000")
        for attempt in range(40):
            try:
                self.conn.execute("PRAGMA journal_mode=WAL")
                break
            except sqlite3.OperationalError as exc:
                if (
                    getattr(exc, "sqlite_errorcode", None)
                    not in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED)
                    or attempt == 39
                ):
                    raise
                time.sleep(0.05)

        self.conn.executescript("""
            CREATE TABLE IF NOT EXISTS entries (
                uid TEXT PRIMARY KEY,
                group_id TEXT NOT NULL,
                group_name TEXT NOT NULL,
                kind TEXT NOT NULL CHECK(kind IN ('message','file')),
                timestamp INTEGER NOT NULL,
                sender TEXT NOT NULL,
                title TEXT NOT NULL,
                content TEXT NOT NULL,
                source_id TEXT NOT NULL,
                metadata_json TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS entries_group_time
                ON entries(group_id, timestamp);
            CREATE INDEX IF NOT EXISTS entries_group_kind
                ON entries(group_id, kind);
        """)
        try:
            self.conn.executescript("""
                CREATE VIRTUAL TABLE IF NOT EXISTS entries_fts
                    USING fts5(title, content, content='entries', content_rowid='rowid', tokenize='trigram');
                CREATE TRIGGER IF NOT EXISTS entries_ai AFTER INSERT ON entries BEGIN
                    INSERT INTO entries_fts(rowid, title, content)
                    VALUES (new.rowid, new.title, new.content);
                END;
                CREATE TRIGGER IF NOT EXISTS entries_ad AFTER DELETE ON entries BEGIN
                    INSERT INTO entries_fts(entries_fts, rowid, title, content)
                    VALUES('delete', old.rowid, old.title, old.content);
                END;
                CREATE TRIGGER IF NOT EXISTS entries_au AFTER UPDATE ON entries BEGIN
                    INSERT INTO entries_fts(entries_fts, rowid, title, content)
                    VALUES('delete', old.rowid, old.title, old.content);
                    INSERT INTO entries_fts(rowid, title, content)
                    VALUES (new.rowid, new.title, new.content);
                END;
            """)
            self.has_fts = True
        except sqlite3.OperationalError:
            self.has_fts = False

    def close(self) -> None:
        try:
            self.conn.close()
        finally:
            self._guard.close()

    def __enter__(self) -> "KnowledgeBase":
        return self

    def __exit__(self, *args: object) -> None:
        self.close()

    def upsert(self, entry: Entry) -> None:
        self._guard.check()
        self.settings.check_group(entry.group_id)
        if entry.kind not in ("message", "file"):
            raise ValueError("Unsupported entry kind")
        prefix = "msg" if entry.kind == "message" else "file"
        if not entry.source_id or entry.uid != f"{prefix}:{entry.group_id}:{entry.source_id}":
            raise ValueError("Entry identity does not match provenance")
        for value in (entry.uid, entry.title, entry.group_name, entry.sender):
            if len(value) > 2048:
                raise ValueError("Entry metadata exceeds size limit")
        # Keep extracted content bounded before storage/serving.
        entry.content = entry.content[:200_000]
        self.conn.execute(
            """
            INSERT INTO entries (
                uid, group_id, group_name, kind, timestamp, sender,
                title, content, source_id, metadata_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(uid) DO UPDATE SET
                group_name=excluded.group_name, timestamp=excluded.timestamp,
                sender=excluded.sender, title=excluded.title,
                content=excluded.content,
                metadata_json=excluded.metadata_json
        """,
            (
                entry.uid,
                entry.group_id,
                entry.group_name,
                entry.kind,
                entry.timestamp,
                entry.sender,
                entry.title,
                entry.content,
                entry.source_id,
                json.dumps(entry.metadata, ensure_ascii=False),
            ),
        )
        self.conn.commit()
        self._guard.check()

    def get(self, uid: str) -> dict[str, Any] | None:
        self._guard.check()
        row = self.conn.execute("SELECT * FROM entries WHERE uid=?", (uid,)).fetchone()
        if not row or row["group_id"] not in self.settings.group_ids:
            return None
        return _row(row)

    def search(
        self, query: str, group_id: str | None = None, kind: str | None = None, limit: int = 10
    ) -> list[dict[str, Any]]:
        self._guard.check()
        query = query.strip()
        if not query or len(query) > 400:
            raise ValueError("Query must be 1-400 characters")
        if kind is not None and kind not in ("message", "file"):
            raise ValueError("kind must be message or file")
        groups = (self.settings.check_group(group_id),) if group_id else self.settings.group_ids
        limit = max(1, min(50, int(limit)))
        escaped = query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        pattern = f"%{escaped}%"
        # FTS5 'trigram' accelerates LIKE for >=3 Unicode chars, including Chinese.
        # Standard LIKE fallback supports short Chinese queries and older SQLite.
        use_fts = self.has_fts and len(query) >= 3
        source = "entries e JOIN entries_fts f ON e.rowid=f.rowid" if use_fts else "entries e"
        field = "f" if use_fts else "e"
        placeholders = ",".join("?" for _ in groups)
        sql = (
            f"SELECT e.* FROM {source} WHERE e.group_id IN ({placeholders}) "  # noqa: S608 -- fixed SQL identifiers; values bound below
            f"AND ({field}.title LIKE ? ESCAPE '\\' OR {field}.content LIKE ? ESCAPE '\\')"
        )
        params: list[Any] = [*groups, pattern, pattern]
        if kind:
            sql += " AND e.kind=?"
            params.append(kind)
        sql += " ORDER BY e.timestamp DESC LIMIT ?"
        params.append(limit)
        return [_row(row) for row in self.conn.execute(sql, params)]

    def context(self, uid: str, window: int = 3) -> dict[str, Any] | None:
        self._guard.check()
        entry = self.get(uid)
        if entry is None:
            return None
        if entry["kind"] != "message":
            return {"entry": entry, "nearby": []}
        n = max(0, min(20, int(window)))
        before = self.conn.execute(
            """
            SELECT * FROM entries WHERE group_id=? AND kind='message'
            AND (timestamp < ? OR (timestamp=? AND uid<?))
            ORDER BY timestamp DESC, uid DESC LIMIT ?
        """,
            (entry["group_id"], entry["timestamp"], entry["timestamp"], uid, n),
        ).fetchall()
        after = self.conn.execute(
            """
            SELECT * FROM entries WHERE group_id=? AND kind='message'
            AND (timestamp > ? OR (timestamp=? AND uid>?))
            ORDER BY timestamp ASC, uid ASC LIMIT ?
        """,
            (entry["group_id"], entry["timestamp"], entry["timestamp"], uid, n),
        ).fetchall()
        nearby = [_row(r) for r in reversed(before)] + [entry] + [_row(r) for r in after]
        reply_id = entry["metadata"].get("reply_to")
        if reply_id:
            parent = self.get(f"msg:{entry['group_id']}:{reply_id}")
            if parent and all(item["uid"] != parent["uid"] for item in nearby):
                nearby.insert(0, parent)
        replies = self.conn.execute(
            "SELECT * FROM entries WHERE group_id=? AND kind='message' "
            "AND json_extract(metadata_json, '$.reply_to')=? "
            "ORDER BY timestamp ASC, uid ASC LIMIT 21",
            (entry["group_id"], entry["source_id"]),
        ).fetchall()
        known = {item["uid"] for item in nearby}
        nearby.extend(_row(row) for row in replies[:20] if row["uid"] not in known)
        nearby.sort(key=lambda item: (item["timestamp"], item["uid"]))
        return {
            "entry": entry,
            "nearby": nearby,
            "context_complete": False,
            "direct_replies_truncated": len(replies) > 20,
            "scope": "bounded neighbors plus indexed reply parent and direct replies",
        }

    def sources(self) -> list[dict[str, Any]]:
        self._guard.check()
        placeholders = ",".join("?" for _ in self.settings.group_ids)
        rows = self.conn.execute(
            f"""
            SELECT group_id, MAX(group_name) AS group_name,
                SUM(CASE WHEN kind='message' THEN 1 ELSE 0 END) AS messages,
                SUM(CASE WHEN kind='file' THEN 1 ELSE 0 END) AS files,
                MAX(timestamp) AS latest_time
            FROM entries WHERE group_id IN ({placeholders}) GROUP BY group_id
            ORDER BY latest_time DESC
        """,
            self.settings.group_ids,
        ).fetchall()
        return [dict(row) for row in rows]
