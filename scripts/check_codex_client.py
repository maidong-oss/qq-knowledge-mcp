"""Actual local Codex client acceptance, isolated profile and synthetic data only.

Requires a Codex CLI exposing experimental app-server MCP tool calls. It does not
send a model turn, use saved account auth, or read/modify the real Codex config.
Temporary synthetic data is retained privately for local troubleshooting.
"""

import asyncio
import json
import os
import tempfile
from pathlib import Path

from qq_knowledge.desktop import runtime_asset, server_executable
from qq_knowledge.importers import import_jsonl
from qq_knowledge.integration import discover_codex, register, remove
from qq_knowledge.profile import profile_settings, save_profile
from qq_knowledge.storage import secure_directory


async def main():
    folder = Path(tempfile.mkdtemp(prefix="qqk-codex-acceptance-")) / "private"
    secure_directory(folder)
    profile = folder / "profile.json"
    save_profile(profile, mode="offline", groups="10001,10002", authorized=True)
    import_jsonl(runtime_asset("demo.jsonl"), profile_settings(profile))
    codex = discover_codex()
    home = folder / "codex"
    register(profile, server_executable(), codex=codex, codex_home=home)
    env = dict(os.environ)
    env["CODEX_HOME"] = str(home)
    proc = await asyncio.create_subprocess_exec(
        str(codex),
        "app-server",
        env=env,
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL,
    )
    seq = 0

    async def request(method, params):
        nonlocal seq
        seq += 1
        rid = seq
        proc.stdin.write(
            (
                json.dumps({"jsonrpc": "2.0", "id": rid, "method": method, "params": params}) + "\n"
            ).encode()
        )
        await proc.stdin.drain()
        while True:
            line = await asyncio.wait_for(proc.stdout.readline(), 50)
            if not line:
                raise RuntimeError("appserver exited")
            value = json.loads(line)
            if value.get("id") == rid:
                if "error" in value:
                    raise RuntimeError(
                        "request error: " + method + " " + str(value["error"].get("code"))
                    )
                return value["result"]

    try:
        await request(
            "initialize",
            {
                "clientInfo": {
                    "name": "qqk_synthetic_acceptance",
                    "version": "0.2.0-rc.3-onboarding2",
                },
                "capabilities": {"experimentalApi": True},
            },
        )
        proc.stdin.write(b'{"jsonrpc":"2.0","method":"initialized"}\n')
        await proc.stdin.drain()
        inventory = await request("mcpServerStatus/list", {"serverName": "qqKnowledge"})
        assert len(inventory.get("data", [])) == 1
        assert len(inventory["data"][0]["tools"]) == 6
        print(
            "APP_SERVER_INITIALIZED; tools=6; servers=", len(inventory.get("data", [])), flush=True
        )
        thread = await request(
            "thread/start",
            {
                "cwd": str(folder),
                "approvalPolicy": "never",
                "sandbox": "read-only",
                "ephemeral": True,
            },
        )
        tid = thread["thread"]["id"]
        result = await request(
            "mcpServer/tool/call",
            {
                "threadId": tid,
                "server": "qqKnowledge",
                "tool": "qq_search",
                "arguments": {"query": "连接池"},
            },
        )
        serialized = json.dumps(result, ensure_ascii=False)
        assert "qqk://group/10001/message/" in serialized and "连接池" in serialized
        context = await request(
            "mcpServer/tool/call",
            {
                "threadId": tid,
                "server": "qqKnowledge",
                "tool": "qq_get_context",
                "arguments": {"uid": "msg:10001:101"},
            },
        )
        assert "修正" in json.dumps(context, ensure_ascii=False)
        print("CODEX_CLIENT_SEARCH_AND_CONTEXT_PASSED", flush=True)
    finally:
        proc.terminate()
        await proc.wait()
        remove(profile)


if __name__ == "__main__":
    asyncio.run(main())
