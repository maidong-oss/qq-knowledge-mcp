"""Release privacy gate: inspect working files AND staged Git blobs without echoing secrets."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path, PurePosixPath

EXCLUDED = {
    ".git",
    ".venv",
    "venv",
    "__pycache__",
    ".pytest_cache",
    ".ruff_cache",
    "build",
    "dist",
    "htmlcov",
}
RISK_SUFFIXES = {
    ".jsonl",
    ".sqlite",
    ".sqlite3",
    ".db",
    ".pdf",
    ".doc",
    ".docx",
    ".docm",
    ".zip",
    ".7z",
    ".rar",
    ".log",
    ".tmp",
    ".part",
    ".download",
    ".pem",
    ".key",
    ".p12",
    ".dmp",
}
PLACEHOLDERS = {
    "",
    "example",
    "synthetic",
    "synthetic-secret",
    "synthetic_secret",
    "synthetic_token",
    "replace_with_your_local_secret",
}
MAX_SCAN_BYTES = 8 * 1024 * 1024
RELEASE_BINARY_SUFFIXES = {".exe", ".msi", ".msix", ".dll", ".pyd", ".whl"}


def reasons(name: str, data: bytes, allowed: dict[str, str]) -> list[str]:
    p = PurePosixPath(name)
    if allowed.get(name) == hashlib.sha256(data).hexdigest():
        return []
    issues = []
    lower = p.name.lower()
    if (
        p.suffix.lower() in RISK_SUFFIXES
        or lower
        in {
            "profile.json",
            "integration.json",
            "codex-backup.toml",
            "last-sync.json",
            "transaction.json",
            "install-state.json",
        }
        or lower.startswith("skill-backup-")
        or lower.startswith(".env")
        or any(x in lower for x in (".sqlite-", ".sqlite3-", ".db-"))
        or lower.endswith(("-wal", "-shm", "-journal"))
    ):
        issues.append("private_file_type_not_allowlisted")
    if data.startswith((b"SQLite format 3\x00", b"%PDF-", b"PK\x03\x04")):
        issues.append("private_binary_signature")
    text = data.decode("utf-8", errors="replace")
    placeholders = {"user", "username", "example", "synthetic", "your-user", "yourname"}
    for match in re.finditer(
        r"""(?i)(?:[a-z]:[\\/]+users[\\/]+|/home/|/users/)([^\s\\/"'<>|(){}:;,\[\]]+)""", text
    ):
        if match.group(1).lower() not in placeholders and not match.group(1).startswith(("$", "{")):
            issues.append("possible_private_user_path")
            break
    # Only values, not variable declarations. Exact synthetic fixtures require a hash allowlist.
    for match in re.finditer(
        r"""(?im)(?:QQK_NAPCAT_TOKEN|napcat_token|access_token)["']?\s*[:=]\s*["']?([^\s"',}\r\n]+)""",
        text,
    ):
        value = match.group(1)
        if p.suffix == ".py" and value.startswith(("os.", "settings.", "profile.")):
            continue
        if (
            value.lower() not in PLACEHOLDERS
            and not value.startswith(("SYNTHETIC_", "${", "{"))
            and value not in ("str", "None")
            and len(value) >= 8
        ):
            issues.append("possible_credential")
    if re.search(r"(?i)Bearer\s+[A-Za-z0-9._-]{20,}", text):
        issues.append("possible_bearer_credential")
    if re.search(r'"group_id"\s*:\s*"?\d+"?', text) and re.search(
        r'"(?:message|text|raw_message)"\s*:', text
    ):
        # Code fixtures use generated objects; serialized message dumps must be allowlisted.
        if p.suffix.lower() in {".json", ".jsonl", ".txt", ".log"}:
            issues.append("serialized_group_record")
    return sorted(set(issues))


def scan(root: Path, *, require_git: bool = False) -> dict:
    root = root.resolve()
    allow_file = root / "release-allowlist.json"
    allowed = json.loads(allow_file.read_text(encoding="utf-8")) if allow_file.exists() else {}
    findings = []
    checked = 0

    def inspect(name, data, origin):
        nonlocal checked
        checked += 1
        issues = reasons(name, data, allowed)
        lower = name.lower()
        if Path(name).suffix.lower() in RELEASE_BINARY_SUFFIXES or lower.endswith(".tar.gz"):
            issues.append("release_binary_not_for_git")
        for rule in sorted(set(issues)):
            findings.append(
                {
                    "origin": origin,
                    "file_ref": hashlib.sha256(name.encode()).hexdigest()[:12],
                    "rule": rule,
                }
            )

    for path in sorted(root.rglob("*")):
        rel = path.relative_to(root)
        if any(x in EXCLUDED or x.endswith(".egg-info") for x in rel.parts):
            continue
        if path.is_symlink():
            findings.append(
                {
                    "origin": "working",
                    "file_ref": hashlib.sha256(str(rel).encode()).hexdigest()[:12],
                    "rule": "symlink",
                }
            )
        elif path.is_file():
            if path.stat().st_size > MAX_SCAN_BYTES:
                findings.append(
                    {
                        "origin": "working",
                        "file_ref": hashlib.sha256(str(rel).encode()).hexdigest()[:12],
                        "rule": "oversized_unreviewed_file",
                    }
                )
            else:
                inspect(rel.as_posix(), path.read_bytes(), "working")
    try:
        proc = subprocess.run(
            ["git", "-C", str(root), "ls-files", "--stage", "-z"], capture_output=True, check=False
        )
        git_checked = proc.returncode == 0
    except FileNotFoundError:
        git_checked = False
    if not git_checked and require_git:
        findings.append({"origin": "git", "file_ref": "-", "rule": "git_index_unavailable"})
    if git_checked:
        for record in proc.stdout.split(b"\0"):
            if not record:
                continue
            meta, name_bytes = record.split(b"\t", 1)
            mode, oid, stage = meta.split()
            name = name_bytes.decode("utf-8", errors="surrogateescape")
            if mode == b"120000" or stage != b"0":
                findings.append(
                    {
                        "origin": "git-index",
                        "file_ref": hashlib.sha256(name_bytes).hexdigest()[:12],
                        "rule": "symlink_or_unmerged_index",
                    }
                )
                continue
            size = subprocess.run(
                ["git", "-C", str(root), "cat-file", "-s", oid.decode("ascii")],
                capture_output=True,
                check=True,
            )
            if int(size.stdout) > MAX_SCAN_BYTES:
                findings.append(
                    {
                        "origin": "git-index",
                        "file_ref": hashlib.sha256(name_bytes).hexdigest()[:12],
                        "rule": "oversized_unreviewed_file",
                    }
                )
                continue
            data = subprocess.run(
                ["git", "-C", str(root), "cat-file", "blob", oid.decode("ascii")],
                capture_output=True,
                check=True,
            ).stdout
            inspect(name, data, "git-index")
    return {"checked": checked, "git_index_checked": git_checked, "findings": findings}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--require-git", action="store_true")
    args = parser.parse_args()
    report = scan(args.root, require_git=args.require_git)
    print(json.dumps(report, ensure_ascii=True, indent=2))
    raise SystemExit(1 if report["findings"] else 0)


if __name__ == "__main__":
    main()
