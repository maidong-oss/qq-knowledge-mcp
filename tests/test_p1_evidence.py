"""Synthetic conflicting discussions with corrections through actual MCP stdio."""

import asyncio
import json
import os
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from qq_knowledge.config import Settings
from qq_knowledge.db import KnowledgeBase
from qq_knowledge.importers import import_jsonl


def test_delayed_correction_and_two_groups_over_stdio(tmp_path):
    settings = Settings(tmp_path / "private" / "index.sqlite3", ("10001", "10002"), "", "", ())
    rows = [
        {
            "group_id": "10001",
            "message_id": 1,
            "time": 1,
            "text": "合成案例：连接池超时，错误方案是无限增加连接数",
        }
    ]
    rows += [
        {"group_id": "10001", "message_id": i, "time": i, "text": "合成无关讨论"}
        for i in range(2, 30)
    ]
    rows += [
        {
            "group_id": "10001",
            "message_id": 30,
            "time": 30,
            "message": [
                {"type": "reply", "data": {"id": "1"}},
                {
                    "type": "text",
                    "data": {"text": "纠正：限制并发并修复连接泄漏，不能无限增加连接数"},
                },
            ],
        },
        {
            "group_id": "10002",
            "message_id": 1,
            "time": 40,
            "text": "另一个合成项目的连接池超时应调整 socket timeout",
        },
    ]
    log = tmp_path / "synthetic.jsonl"
    log.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows), encoding="utf-8")
    assert import_jsonl(log, settings)["imported"] == 31
    with KnowledgeBase(settings) as db:
        assert {x["group_id"] for x in db.search("连接池超时")} == {"10001", "10002"}
        context = db.context("msg:10001:1", window=0)
        assert [x["source_id"] for x in context["nearby"]] == ["1", "30"]
        assert not context["context_complete"]
    env = {k: v for k, v in os.environ.items() if not k.startswith("QQK_")}
    env.update(
        QQK_GROUP_IDS="10001",
        QQK_DB_PATH=str(settings.db_path),
        QQK_NAPCAT_TOKEN="SYNTHETIC_PRIVATE_MARKER",
        PYTHONUTF8="0",
    )

    async def run():
        with (tmp_path / "stderr.txt").open("w", encoding="utf-8") as errors:
            async with stdio_client(
                StdioServerParameters(
                    command=sys.executable, args=["-I", "-m", "qq_knowledge.cli", "serve"], env=env
                ),
                errlog=errors,
            ) as (read, write):
                async with ClientSession(read, write) as client:
                    await client.initialize()
                    assert len((await client.list_tools()).tools) == 6
                    search = await client.call_tool("qq_search", {"query": "连接池超时"})
                    assert not search.isError and "群消息" in search.model_dump_json()
                    assert "socket timeout" not in search.model_dump_json()
                    context = await client.call_tool(
                        "qq_get_context", {"uid": "msg:10001:1", "window": 0}
                    )
                    assert not context.isError
                    serialized = context.model_dump_json()
                    assert "错误方案" in serialized and "纠正" in serialized
                    assert "qqk://group/10001/message/30" in serialized
                    assert "SYNTHETIC_PRIVATE_MARKER" not in serialized
                    denied = await client.call_tool(
                        "qq_search", {"query": "超时", "group_id": "10002"}
                    )
                    assert denied.isError
                    invalid = await client.call_tool(
                        "qq_get_context",
                        {"uid": "msg:10001:1", "window": {"bad": "SYNTHETIC_PRIVATE_MARKER"}},
                    )
                    assert invalid.isError
        assert "SYNTHETIC_PRIVATE_MARKER" not in (tmp_path / "stderr.txt").read_text(
            encoding="utf-8"
        )

    asyncio.run(asyncio.wait_for(run(), 40))
