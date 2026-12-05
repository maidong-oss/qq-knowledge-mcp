import json
from pathlib import Path


def test_portable_plugin_and_marketplace_layout():
    root = Path(__file__).resolve().parents[1]
    plugin = root / "plugins" / "qq-knowledge"
    manifest = json.loads((plugin / "plugin.json").read_text())
    mcp = json.loads((plugin / "mcp.json").read_text())
    market = json.loads((root / ".agents/plugins/marketplace.json").read_text())
    assert manifest["name"] == "qq-knowledge"
    assert mcp["mcpServers"]["qqKnowledge"]["type"] == "stdio"
    assert (plugin / "skills/qq-research/SKILL.md").exists()
    assert market["plugins"][0]["source"]["path"] == "./plugins/qq-knowledge"
