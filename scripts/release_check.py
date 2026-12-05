"""One-command review gate: no uploads, releases or real QQ access."""

import argparse
import subprocess
import sys
import tempfile
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--require-git", action="store_true")
    parser.add_argument("--audit", action="store_true")
    parser.add_argument("--schema-dir", type=Path)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    temporary = Path(tempfile.mkdtemp(prefix="qqk-release-check-"))
    distribution = temporary / "dist"
    steps = [
        ["scripts/privacy_scan.py"] + (["--require-git"] if args.require_git else []),
        ["-m", "pytest", "-q", "-p", "no:cacheprovider", "--basetemp=" + str(temporary / "pytest")],
        ["-m", "ruff", "check", "."],
        ["-m", "ruff", "format", "--check", "."],
        ["-m", "build", "plugins/qq-knowledge", "--no-isolation", "--outdir", str(distribution)],
        ["scripts/check_distribution.py", "--dist", str(distribution)],
        ["scripts/verify_manifests.py"]
        + (["--schema-dir", str(args.schema_dir.absolute())] if args.schema_dir else []),
    ]
    if args.audit:
        steps.append(["-m", "pip_audit", "-r", "requirements.lock", "--no-deps", "--disable-pip"])
    for step in steps:
        print("CHECK: " + " ".join(step), flush=True)
        result = subprocess.run([sys.executable, *step], cwd=root, check=False)
        if result.returncode:
            raise SystemExit(result.returncode)
    print("Local gate passed; live QQ, clean OS and signing acceptance remain separate.")


if __name__ == "__main__":
    main()
