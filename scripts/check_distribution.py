"""Inspect wheel and sdist members, with exact public sample hash allowance."""

import argparse
import hashlib
import json
import tarfile
import zipfile
from pathlib import Path, PurePosixPath

from privacy_scan import MAX_SCAN_BYTES, reasons


def inspect(name, data, expected):
    path = PurePosixPath(name)
    if path.is_absolute() or ".." in path.parts or chr(92) in name:
        raise SystemExit("Unsafe artifact path")
    canonical = name[name.index("qq_knowledge/") :] if "qq_knowledge/" in name else name
    allow = {canonical: expected} if canonical == "qq_knowledge/assets/demo.jsonl" else {}
    findings = reasons(canonical, data, allow)
    if findings:
        print(
            json.dumps(
                {"file_ref": hashlib.sha256(name.encode()).hexdigest()[:12], "rules": findings}
            )
        )
        raise SystemExit("Artifact privacy check failed")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dist", type=Path, default=Path("plugins/qq-knowledge/dist"))
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    expected = json.loads((root / "release-allowlist.json").read_text())["examples/demo.jsonl"]
    wheels = list(args.dist.glob("*.whl"))
    sdists = list(args.dist.glob("*.tar.gz"))
    if len(wheels) != 1 or len(sdists) != 1:
        raise SystemExit("Expected one wheel and one sdist")
    checked = 0
    with zipfile.ZipFile(wheels[0]) as archive:
        names = archive.namelist()
        for required in (
            "cli.py",
            "mcp_server.py",
            "storage.py",
            "extract_worker.py",
            "profile.py",
            "wizard.py",
        ):
            if "qq_knowledge/" + required not in names:
                raise SystemExit("Missing runtime module")
        if not any(n.endswith("/LICENSE") for n in names):
            raise SystemExit("Missing license")
        for info in archive.infolist():
            if info.is_dir():
                continue
            if info.file_size > MAX_SCAN_BYTES:
                raise SystemExit("Oversized artifact member")
            inspect(info.filename, archive.read(info), expected)
            checked += 1
    with tarfile.open(sdists[0], "r:gz") as archive:
        if not any(m.name.endswith("/README.md") for m in archive):
            raise SystemExit("Missing README")
        for member in archive:
            if member.isdir():
                continue
            if not member.isfile() or member.size > MAX_SCAN_BYTES:
                raise SystemExit("Unsafe sdist member")
            inspect(member.name, archive.extractfile(member).read(), expected)
            checked += 1
    print(f"Wheel and sdist privacy/completeness checks passed: {checked} members")


if __name__ == "__main__":
    main()
