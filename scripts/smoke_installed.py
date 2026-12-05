"""Run from a clean environment after installing the built wheel (synthetic data only)."""

import asyncio
import io
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path


def main():
    import qq_knowledge
    from docx import Document
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client
    from qq_knowledge.extract import extract_bytes

    if "site-packages" not in Path(qq_knowledge.__file__).parts:
        raise SystemExit("Smoke test must run against an installed wheel, not editable source")
    # Keep all data private and temporary. This test performs no NapCat/network calls.
    with tempfile.TemporaryDirectory(prefix="qqk-synthetic-") as directory:
        # macOS tempfile uses the OS /var -> /private/var alias. Canonicalize
        # this newly created synthetic directory, not arbitrary user storage.
        temp = Path(directory).resolve(strict=True)
        env = {k: v for k, v in os.environ.items() if not k.startswith("QQK_")}
        env.update(
            QQK_GROUP_IDS="10001",
            QQK_DB_PATH=str(temp / "private" / "index.sqlite3"),
            PYTHONUTF8="1",
        )
        log = temp / "synthetic.jsonl"
        log.write_text(
            json.dumps(
                {
                    "group_id": "10001",
                    "message_id": 1,
                    "text": "synthetic connection timeout",
                    "time": 1,
                }
            ),
            encoding="utf-8",
        )

        def cli(*args):
            result = subprocess.run(
                [sys.executable, "-I", "-m", "qq_knowledge.cli", *args],
                cwd=temp,
                env=env,
                capture_output=True,
                timeout=20,
                check=False,
            )
            if result.returncode:
                match = re.search(rb"(?:^|\n)qqk: ([A-Za-z]+Error);", result.stderr)
                kind = match[1].decode("ascii") if match else "CommandFailure"
                raise RuntimeError(f"Installed CLI failed: exit={result.returncode}; kind={kind}")
            return json.loads(result.stdout)

        assert cli("import-jsonl", str(log))["imported"] == 1
        assert cli("search", "timeout")[0]["citation"] == "qqk://group/10001/message/1"
        doc = Document()
        doc.add_paragraph("Synthetic document timeout")
        stream = io.BytesIO()
        doc.save(stream)
        text, status = extract_bytes("synthetic.docx", stream.getvalue())
        assert status == "ok" and "document timeout" in text

        async def protocol():
            params = StdioServerParameters(
                command=sys.executable,
                args=["-I", "-m", "qq_knowledge.cli", "serve"],
                cwd=str(temp),
                env=env,
            )
            with (temp / "stderr.txt").open("w") as errors:
                async with stdio_client(params, errlog=errors) as (read, write):
                    async with ClientSession(read, write) as client:
                        await client.initialize()
                        assert len((await client.list_tools()).tools) == 6
                        result = await client.call_tool("qq_search", {"query": "timeout"})
                        assert (
                            not result.isError
                            and "synthetic connection timeout" in result.model_dump_json()
                        )

        asyncio.run(asyncio.wait_for(protocol(), timeout=30))
    print("Installed wheel: CLI import/search, DOCX worker and stdio MCP passed")


if __name__ == "__main__":
    main()
