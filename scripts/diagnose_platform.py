"""Synthetic-only compatibility probes; never emit paths, SIDs, contents or stderr."""

import io
import json
import os
import re
import sqlite3
import subprocess
import sys
import sysconfig
import tempfile
import zipfile
from pathlib import Path

from qq_knowledge.storage import close_handle, create_private_file, secure_directory


def windows_probe():
    import win32api
    import win32security as security

    token = security.OpenProcessToken(win32api.GetCurrentProcess(), security.TOKEN_QUERY)
    try:
        user = security.GetTokenInformation(token, security.TokenUser)[0]
        owner = security.GetTokenInformation(token, security.TokenOwner)
        elevated = bool(security.GetTokenInformation(token, security.TokenElevation))
    finally:
        token.Close()
    admin = security.CreateWellKnownSid(security.WinBuiltinAdministratorsSid)
    system = security.CreateWellKnownSid(security.WinLocalSystemSid)

    def describe(path):
        sd = security.GetFileSecurity(
            str(path), security.OWNER_SECURITY_INFORMATION | security.DACL_SECURITY_INFORMATION
        )
        actual = sd.GetSecurityDescriptorOwner()
        acl = sd.GetSecurityDescriptorDacl()
        outsiders = acl is None or any(
            acl.GetAce(i)[0][0] == security.ACCESS_ALLOWED_ACE_TYPE
            and acl.GetAce(i)[1]
            and acl.GetAce(i)[-1] not in (user, system, admin)
            for i in range(acl.GetAceCount() if acl else 0)
        )
        return {
            "owner_is_user": actual == user,
            "owner_is_token_owner": actual == owner,
            "owner_is_admin": actual == admin,
            "protected_dacl": bool(
                sd.GetSecurityDescriptorControl()[0] & security.SE_DACL_PROTECTED
            ),
            "outsider_allow_ace": bool(outsiders),
        }

    result = {
        "token_owner_is_user": owner == user,
        "token_owner_is_admin": owner == admin,
        "elevated": elevated,
        "files": {},
    }
    with tempfile.TemporaryDirectory(prefix="qqk-synthetic-owner-") as scratch:
        folder = secure_directory(Path(scratch) / "private")
        ordinary = folder / "synthetic.txt"
        ordinary.write_bytes(b"synthetic")
        database = folder / "synthetic.sqlite3"
        handle = create_private_file(database)
        try:
            with sqlite3.connect(database) as connection:
                connection.execute("PRAGMA journal_mode=WAL")
                connection.execute("CREATE TABLE synthetic(value TEXT)")
                connection.execute("INSERT INTO synthetic VALUES ('synthetic')")
                for label, path in (
                    ("directory", folder),
                    ("ordinary_file", ordinary),
                    ("database", database),
                    ("wal", Path(str(database) + "-wal")),
                    ("shm", Path(str(database) + "-shm")),
                ):
                    if path.exists():
                        result["files"][label] = describe(path)
            connection.close()
        finally:
            close_handle(handle)
    scripts = Path(sysconfig.get_path("scripts"))
    result["entry_layout"] = {
        "adjacent_entry": Path(sys.executable).with_name("qqk.exe").is_file(),
        "scripts_entry": (scripts / "qqk.exe").is_file(),
        "scripts_is_python_parent": scripts == Path(sys.executable).parent,
    }
    return result


def parser_probe():
    result = {}
    if os.name == "posix":
        for name in ("RLIMIT_AS", "RLIMIT_CPU", "RLIMIT_DATA", "RLIMIT_RSS"):
            # Each probe has its own process; no limit changes affect the test runner.
            code = (
                "import resource,json\n"
                f"kind=resource.{name}\n"
                "old=resource.getrlimit(kind)\n"
                f"value={12 if name == 'RLIMIT_CPU' else 768 * 1024 * 1024}\n"
                "try:\n resource.setrlimit(kind,(value,value)); out={'set':True}\n"
                "except (ValueError,OSError) as e:\n out={'set':False,'error_type':type(e).__name__}\n"
                "out['initial_unlimited']=old==(-1,-1)\nprint(json.dumps(out))"
            )
            probe = subprocess.run(  # noqa: S603 -- fixed synthetic resource probe
                [sys.executable, "-I", "-c", code], capture_output=True, timeout=10, check=False
            )
            result[name] = (
                json.loads(probe.stdout) if probe.returncode == 0 else {"exit": probe.returncode}
            )
    payload = io.BytesIO()
    with zipfile.ZipFile(payload, "w") as archive:
        archive.writestr("synthetic.txt", "synthetic parser data")
    with tempfile.TemporaryDirectory(prefix="qqk-synthetic-worker-") as scratch:
        env = {k: v for k, v in os.environ.items() if k.upper() in {"SYSTEMROOT", "WINDIR"}}
        env.update(TEMP=scratch, TMP=scratch, TMPDIR=scratch)
        worker = subprocess.run(  # noqa: S603 -- fixed worker, synthetic input only
            [sys.executable, "-I", "-m", "qq_knowledge.extract_worker", ".zip", "0"],
            input=payload.getvalue(),
            capture_output=True,
            cwd=scratch,
            env=env,
            timeout=20,
            check=False,
        )
    errors = sorted(
        set(
            re.findall(
                rb"\b(ValueError|MemoryError|ImportError|OSError|PermissionError):", worker.stderr
            )
        )
    )
    result["worker"] = {
        "exit": worker.returncode,
        "error_types": [x.decode("ascii") for x in errors],
        "stdout_bytes": len(worker.stdout),
        "stderr_bytes": len(worker.stderr),
    }
    return result


if __name__ == "__main__":
    report = {"platform": sys.platform, "parser": parser_probe()}
    if os.name == "nt":
        report["windows"] = windows_probe()
    print(json.dumps(report, indent=2))
