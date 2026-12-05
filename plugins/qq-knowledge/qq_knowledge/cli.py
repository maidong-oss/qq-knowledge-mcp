"""qqk command line entry point. Does not send messages or administer groups."""

from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
from pathlib import Path

from .config import Settings
from .db import KnowledgeBase
from .importers import import_jsonl, import_local_files
from .sync import sync_files, sync_recent


def main(argv: list[str] | None = None) -> int:
    # Machine-readable JSON must not inherit the Windows console code page.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(prog="qqk", description="Read-only QQ knowledge search")
    parser.add_argument(
        "--profile", type=Path, help="Private desktop profile; reloaded per MCP call"
    )
    subs = parser.add_subparsers(dest="command", required=True)
    subs.add_parser("init", help="Create empty local index (requires QQK_GROUP_IDS)")
    imp = subs.add_parser("import-jsonl", help="Import approved messages from JSONL")
    imp.add_argument("path", type=Path)
    files = subs.add_parser("import-files", help="Index locally downloaded group files")
    files.add_argument("path", type=Path)
    files.add_argument("--group-id", required=True)
    sync = subs.add_parser("sync-recent", help="Fetch recent messages through local NapCat")
    sync.add_argument("--count", type=int, default=50)
    history = subs.add_parser(
        "sync-history", help="Fetch bounded older pages; never guarantees full history"
    )
    history.add_argument("--count", type=int, default=50)
    history.add_argument("--max-pages", type=int, default=5)
    history.add_argument("--group-id")
    history.add_argument("--before", help="Resume from a returned next_cursor; requires --group-id")
    sf = subs.add_parser("sync-files", help="List group files via local NapCat")
    sf.add_argument("--download", action="store_true", help="Opt in to approved HTTPS file fetch")
    sf.add_argument("--max-files", type=int, default=100)
    search = subs.add_parser("search", help="Search local knowledge")
    search.add_argument("query")
    search.add_argument("--group-id")
    search.add_argument("--kind", choices=["message", "file"])
    search.add_argument("--limit", type=int, default=10)
    show = subs.add_parser("show", help="Show entry and neighboring messages")
    show.add_argument("uid")
    show.add_argument("--window", type=int, default=3)
    subs.add_parser("sources", help="List indexed authorized groups")
    subs.add_parser("serve", help="Run stdio MCP server")
    args = parser.parse_args(argv)
    if args.profile:
        os.environ["QQK_PROFILE"] = str(args.profile.absolute())
    try:
        settings = Settings.from_env()
        settings.require_groups()
        if args.command == "serve":
            from .mcp_server import main as serve

            serve()
            return 0
        if args.command == "import-jsonl":
            out = import_jsonl(args.path, settings)
        elif args.command == "import-files":
            out = import_local_files(args.path, args.group_id, settings)
        elif args.command == "sync-recent":
            out = sync_recent(settings, count=args.count)
        elif args.command == "sync-history":
            out = sync_recent(
                settings,
                count=args.count,
                max_pages=args.max_pages,
                group_id=args.group_id,
                before=args.before,
            )
        elif args.command == "sync-files":
            out = sync_files(settings, download=args.download, max_files=args.max_files)
        else:
            with KnowledgeBase(settings) as db:
                if args.command == "init":
                    out = {
                        "db_path": str(settings.db_path),
                        "authorized_groups": settings.group_ids,
                    }
                elif args.command == "search":
                    out = db.search(
                        args.query, group_id=args.group_id, kind=args.kind, limit=args.limit
                    )
                elif args.command == "show":
                    out = db.context(args.uid, window=args.window)
                elif args.command == "sources":
                    out = {"authorized_groups": list(settings.group_ids), "indexed": db.sources()}
        print(json.dumps(out, indent=2, ensure_ascii=False))
        if isinstance(out, dict):
            if (
                out.get("malformed")
                or out.get("extraction_incomplete")
                or any(
                    s.get("error")
                    or s.get("downloads_failed")
                    or s.get("invalid_files")
                    or s.get("skipped")
                    or s.get("extraction_incomplete")
                    for s in out.get("groups", {}).values()
                )
            ):
                return 1
        return 0
    except (ValueError, PermissionError, OSError, RuntimeError, sqlite3.Error) as exc:
        print(
            f"qqk: {type(exc).__name__}; check configuration, authorization and local service",
            file=sys.stderr,
        )
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
