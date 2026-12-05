"""Standalone synthetic acceptance with Python/Git absent from child PATH."""

import argparse
import asyncio
import io
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path

from docx import Document
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from qq_knowledge.desktop import runtime_asset
from qq_knowledge.diagnostics import TOOLS, check_mcp
from qq_knowledge.profile import save_profile
from qq_knowledge.storage import StorageSecurityError


class SmokeFailure(RuntimeError):
    """A safe diagnostic for synthetic acceptance; no raw stdout/stderr or paths."""


async def six_tools(executable, profile, env):
    params = StdioServerParameters(
        command=str(executable), args=["--profile", str(profile), "serve"], env=env
    )
    with open(os.devnull, "w") as errors:
        async with stdio_client(params, errlog=errors) as (read, write):
            async with ClientSession(read, write) as client:
                await client.initialize()
                assert {tool.name for tool in (await client.list_tools()).tools} == TOOLS
                for name, arguments in (
                    ("qq_search", {"query": "连接池"}),
                    ("qq_sources", {}),
                    ("qq_get_entry", {"uid": "msg:10001:101"}),
                    ("qq_get_context", {"uid": "msg:10001:101", "window": 2}),
                ):
                    result = await client.call_tool(name, arguments)
                    assert not result.isError
                    if name == "qq_get_context":
                        assert "修正" in result.model_dump_json()
                # Synthetic offline profile: both refresh tools must refuse
                # before network access because there is no endpoint or token.
                for name in ("qq_refresh_recent", "qq_refresh_file_index"):
                    assert (await client.call_tool(name, {})).isError
                denied = await client.call_tool("qq_search", {"query": "test", "group_id": "99999"})
                assert denied.isError


def checked_process(stage, command, *, env, data=None, timeout=40):
    detail = {"stage": stage}
    try:
        result = subprocess.run(
            command, env=env, input=data, capture_output=True, timeout=timeout, check=False
        )
    except subprocess.TimeoutExpired:
        detail.update(kind="timeout", error_type="TimeoutExpired", exit_code=None)
    except OSError as exc:
        detail.update(kind="launch", error_type=type(exc).__name__, exit_code=None)
    else:
        if result.returncode == 0:
            return result
        match = re.search(
            rb"(?:^|\n)qqk: (StorageSecurityError|PermissionError|ValueError|OSError|RuntimeError|OperationalError);",
            result.stderr,
        )
        error_type = match[1].decode("ascii") if match else "CommandFailure"
        detail.update(
            kind="storage"
            if error_type in {"StorageSecurityError", "PermissionError"}
            else "command",
            error_type=error_type,
            exit_code=result.returncode,
        )
    raise SmokeFailure(json.dumps(detail, ensure_ascii=True)) from None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--executable", type=Path, required=True)
    args = parser.parse_args()
    exe = args.executable.absolute()
    with tempfile.TemporaryDirectory(prefix="qqk-bundle-test-") as directory:
        folder = Path(directory) / "private"
        profile = folder / "profile.json"
        save_profile(profile, mode="offline", groups="10001,10002", authorized=True)
        env = {
            k: v
            for k, v in os.environ.items()
            if k.upper()
            in {"SYSTEMROOT", "WINDIR", "TEMP", "TMP", "USERPROFILE", "LOCALAPPDATA", "APPDATA"}
        }
        env["PATH"] = str(Path(os.environ["SYSTEMROOT"]) / "System32")
        env["QQK_DATA_DIR"] = str(folder)

        def run(stage, *params, data=None):
            result = checked_process(stage, [str(exe), *params], env=env, data=data)
            try:
                return json.loads(result.stdout)
            except ValueError:
                raise SmokeFailure(
                    json.dumps({"stage": stage, "kind": "invalid_json", "exit_code": 0})
                ) from None

        result = run(
            "import", "--profile", str(profile), "import-jsonl", str(runtime_asset("demo.jsonl"))
        )
        assert result["imported"] == 3
        assert "qqk://group/10001/message/" in json.dumps(
            run("search", "--profile", str(profile), "search", "连接池")
        )
        status = check_mcp(exe, profile)
        assert status["mcp_ok"] and status["messages"] == 3 and status["tool_count"] == 6
        asyncio.run(asyncio.wait_for(six_tools(exe, profile, env), timeout=40))
        doc = Document()
        doc.add_paragraph("Synthetic standalone parser")
        data = io.BytesIO()
        doc.save(data)
        text, state = run("parser", "--extract-worker", ".docx", "0", data=data.getvalue())
        assert state == "ok" and "standalone" in text
        checked_process(
            "gui",
            [str(exe.with_name("QQKnowledge.exe")), "--self-test-gui"],
            env=env,
            timeout=30,
        )
    print("Frozen import/search/stdio/DOCX/GUI passed; this is not a clean-OS installation test.")


if __name__ == "__main__":
    try:
        main()
    except SmokeFailure as exc:
        print(str(exc))
        raise SystemExit(1) from None
    except (StorageSecurityError, OSError) as exc:
        print(json.dumps({"stage": "prepare", "error_type": type(exc).__name__}))
        raise SystemExit(1) from None
