"""Verify bundled file inventory, synthetic asset and known dependency resources."""

import argparse
import hashlib
import json
import zipfile
from pathlib import Path

import certifi
import docx
from privacy_scan import RISK_SUFFIXES, reasons


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    parser.add_argument("--manifest", type=Path)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]

    def digest(data):
        return hashlib.sha256(data).hexdigest()

    known = {
        "_internal/assets/demo.jsonl": json.loads((root / "release-allowlist.json").read_text())[
            "examples/demo.jsonl"
        ],
        "_internal/certifi/cacert.pem": digest(Path(certifi.where()).read_bytes()),
        "_internal/docx/templates/default.docx": digest(
            (Path(docx.__file__).parent / "templates/default.docx").read_bytes()
        ),
    }
    manifest = {}
    for path in args.folder.rglob("*"):
        if path.is_symlink() or getattr(path.lstat(), "st_file_attributes", 0) & 0x400:
            raise SystemExit("Unsafe bundle link")
        if not path.is_file():
            continue
        name = path.relative_to(args.folder).as_posix()
        data = path.read_bytes()
        manifest[name] = digest(data)
        if name in known:
            if manifest[name] != known[name]:
                raise SystemExit("Bundled public resource hash mismatch")
            continue
        if name == "_internal/base_library.zip":
            with zipfile.ZipFile(path) as archive:
                if any(not n.endswith(".pyc") or ".." in Path(n).parts for n in archive.namelist()):
                    raise SystemExit("Unexpected base library member")
            continue
        if path.suffix.lower() in RISK_SUFFIXES:
            raise SystemExit("Unexpected sensitive file type in bundle")
        if path.suffix.lower() in {".json", ".txt", ".toml", ".env"} and reasons(name, data, {}):
            raise SystemExit("Sensitive text candidate in bundle")
    if not {"qqk.exe", "QQKnowledge.exe", *known}.issubset(manifest):
        raise SystemExit("Incomplete Windows bundle")
    if args.manifest:
        args.manifest.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"Frozen inventory passed: {len(manifest)} files; source privacy scan remains mandatory.")


if __name__ == "__main__":
    main()
