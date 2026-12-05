"""Desktop diagnostics using the actual stdio protocol, never direct MCP function calls."""

import asyncio
import json
import os
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

TOOLS = {
    "qq_search",
    "qq_get_entry",
    "qq_get_context",
    "qq_sources",
    "qq_refresh_recent",
    "qq_refresh_file_index",
}


def check_mcp(executable: Path, profile: Path) -> dict:
    async def run():
        env = {
            k: v
            for k, v in os.environ.items()
            if k.upper()
            in {
                "PATH",
                "SYSTEMROOT",
                "WINDIR",
                "USERPROFILE",
                "LOCALAPPDATA",
                "APPDATA",
                "TEMP",
                "TMP",
            }
        }
        params = StdioServerParameters(
            command=str(executable), args=["--profile", str(profile), "serve"], env=env
        )
        with open(os.devnull, "w") as errors:
            async with stdio_client(params, errlog=errors) as (read, write):
                async with ClientSession(read, write) as client:
                    await client.initialize()
                    names = {t.name for t in (await client.list_tools()).tools}
                    if names != TOOLS:
                        raise RuntimeError("unexpected_tool_set")
                    result = await client.call_tool("qq_sources", {})
                    if result.isError:
                        raise RuntimeError("sources_failed")
                    data = result.structuredContent or json.loads(result.content[0].text)
                    search = await client.call_tool(
                        "qq_search", {"query": "__qqk_diagnostic_no_match__"}
                    )
                    if search.isError:
                        raise RuntimeError("search_failed")
                    return {
                        "mcp_ok": True,
                        "tool_count": len(names),
                        "authorized_groups": len(data["authorized_groups"]),
                        "messages": sum(x["messages"] for x in data["indexed"]),
                        "files": sum(x["files"] for x in data["indexed"]),
                    }

    return asyncio.run(asyncio.wait_for(run(), timeout=40))
