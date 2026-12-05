"""Generate/verify release hashes. Integrity alone does not authenticate the publisher."""

import argparse
import hashlib
import re
from pathlib import Path


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def generate(folder):
    paths = sorted(p for p in folder.iterdir() if p.is_file() and p.name != "SHA256SUMS.txt")
    if not paths:
        raise ValueError("empty_release")
    for path in paths:
        if path.is_symlink() or any(c in path.name for c in "\r\n\\"):
            raise ValueError("unsafe_release_path")
    text = "".join(f"{digest(p)}  {p.name}\n" for p in paths)
    (folder / "SHA256SUMS.txt").write_text(text, encoding="utf-8", newline="\n")


def verify(folder):
    manifest = folder / "SHA256SUMS.txt"
    if manifest.stat().st_size > 1024 * 1024:
        raise ValueError("manifest_too_large")
    seen = set()
    for line in manifest.read_text(encoding="utf-8").splitlines():
        match = re.fullmatch(r"([0-9a-f]{64})  ([^/\\:\r\n]+)", line)
        if not match:
            raise ValueError("invalid_hash_line")
        expected, name = match.groups()
        if name in (".", "..") or name.endswith((".", " ")) or name.casefold() in seen:
            raise ValueError("unsafe_release_path")
        seen.add(name.casefold())
        path = folder / name
        if path.is_symlink() or not path.is_file() or digest(path) != expected:
            raise ValueError("checksum_mismatch")
    if not seen:
        raise ValueError("empty_manifest")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["generate", "verify"])
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    try:
        (generate if args.action == "generate" else verify)(args.folder)
    except (OSError, ValueError):
        raise SystemExit("Release checksum operation failed; do not install.") from None
    print("SHA256 passed. This does not authenticate the publisher.")


if __name__ == "__main__":
    main()
