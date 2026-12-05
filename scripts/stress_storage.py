"""Bounded synthetic SQLite stress; diagnostics never include paths, SIDs or content."""

import argparse
import json
import stat
import tempfile
import threading
import traceback
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from qq_knowledge.config import Settings
from qq_knowledge.db import KnowledgeBase
from qq_knowledge.storage import secure_directory


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--rounds", type=int, default=200)
    args = parser.parse_args()
    if not 1 <= args.rounds <= 1000:
        parser.error("rounds must be 1..1000")
    root = secure_directory(Path(tempfile.mkdtemp()).resolve() / "private")
    original = Path.lstat
    events = Counter()
    failures = Counter()
    samples = []
    lock = threading.Lock()

    def observed(path, *a, **kw):
        value = original(path, *a, **kw)
        if path.name.endswith(("-wal", "-shm", "-journal")) and root in path.parents:
            regular = stat.S_ISREG(value.st_mode)
            reparse = bool(getattr(value, "st_file_attributes", 0) & 0x400)
            if not regular or value.st_nlink != 1 or reparse:
                row = {
                    "regular": regular,
                    "nlink": value.st_nlink,
                    "reparse": reparse,
                    "symlink": stat.S_ISLNK(value.st_mode),
                    "file_id_zero": value.st_ino == 0,
                    "exception": None,
                    "winerror": None,
                }
                try:
                    after = original(path)
                    row["next_nlink"] = after.st_nlink
                    row["next_regular"] = stat.S_ISREG(after.st_mode)
                    row["same_identity"] = (value.st_dev, value.st_ino) == (
                        after.st_dev,
                        after.st_ino,
                    )
                except OSError as exc:
                    row["exception"] = type(exc).__name__
                    row["winerror"] = getattr(exc, "winerror", None)
                with lock:
                    events[json.dumps(row, sort_keys=True)] += 1
                    if len(samples) < 30:
                        samples.append(row)
        return value

    def create(settings):
        try:
            with KnowledgeBase(settings) as db:
                if db.sources() != []:
                    raise RuntimeError("Synthetic empty database returned sources")
            return None
        except Exception as exc:
            frames = traceback.extract_tb(exc.__traceback__)
            return (
                type(exc).__name__,
                getattr(exc, "winerror", None),
                tuple((f.name, f.lineno) for f in frames[-4:]),
            )

    Path.lstat = observed
    try:
        with ThreadPoolExecutor(max_workers=4) as pool:
            for i in range(args.rounds):
                settings = Settings(root / str(i) / "index.sqlite3", ("10001",), "", "", ())
                for error in pool.map(create, [settings] * 8):
                    if error:
                        failures[str(error)] += 1
    finally:
        Path.lstat = original
    print(
        json.dumps(
            {
                "rounds": args.rounds,
                "attempts": args.rounds * 8,
                "failures": sum(failures.values()),
                "failure_types": dict(failures),
                "unsafe_stat_events": dict(events),
                "samples": samples,
            },
            indent=2,
        )
    )
    raise SystemExit(bool(failures))


if __name__ == "__main__":
    main()
