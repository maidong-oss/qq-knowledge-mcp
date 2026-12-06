# QQ Knowledge MCP

[![MCP source preview 0.2.0-rc.3-onboarding2](https://img.shields.io/badge/MCP_source-v0.2.0--rc.3--onboarding2-blue)](https://github.com/maidong-oss/qq-knowledge-mcp/releases/tag/source-v0.2.0-rc.3-onboarding2)

[Download source ZIP](https://github.com/maidong-oss/qq-knowledge-mcp/releases/download/source-v0.2.0-rc.3-onboarding2/QQKnowledge-0.2.0-rc.3-onboarding2-source.zip) · [SHA256 checksums](https://github.com/maidong-oss/qq-knowledge-mcp/releases/download/source-v0.2.0-rc.3-onboarding2/SHA256SUMS.txt) · [Source-only pre-release](https://github.com/maidong-oss/qq-knowledge-mcp/releases/tag/source-v0.2.0-rc.3-onboarding2) · [Companion QQ Research Skill rc.2](https://github.com/maidong-oss/qq-research-skill/releases/tag/v0.1.0-rc.2)

**Source-only pre-release.** Start with a synthetic offline trial to see how search results cite original QQ group messages and later corrections. Windows x64 installers are on hold.

Search technical discussions and group files from explicitly authorized QQ groups, inspect later corrections, and provide Codex with traceable citations. The index stays local.

**This is a read-only knowledge connector, not a QQ chatbot.** It never sends or forwards messages, replies automatically, or manages groups or members.

[Synthetic offline trial](docs/SOURCE_TRIAL.md) · [中文](README.md) · [Codex integration](docs/INTEGRATION.md) · [FAQ](docs/FAQ.md) · [Security](SECURITY.md) · [Feedback](https://github.com/maidong-oss/qq-knowledge-mcp/issues/new/choose)

> **Pre-release candidate 0.2.0-rc.3-onboarding2**, based on onboarding2. The installer is unsigned. Clean Windows, normal-user DPAPI, live QQ/NapCat, and autonomous model retrieval are not yet verified; start with the synthetic demo.

## Quick trial

Install from source, import nine fictional messages, and run two searches to see the original recommendation, its later correction, and their `qqk://` citations. The trial uses Python 3.11+ and bundled data. It runs without a QQ login, NapCat, or a model session. [Commands and expected results](docs/SOURCE_TRIAL.md)

## Install on Windows after pre-release approval

Once approved, download the Windows x64 installer and its `SHA256SUMS.txt` from the same [release](../../releases). Verify the source and SHA256, then double-click the installer. Python, pip and Git are not needed for the bundled Windows program. SHA256 verifies integrity only. For the current source-only preview, follow the source trial guide.

Choose program-only installation and open the wizard. Its three steps select a source, confirm authorization/import, and connect Codex. Restart Codex after successful connection.

## Agent-assisted installation

Fully extract the x64 Agent ZIP listed in the approved release. It contains the complete runtime and Chinese install, update, uninstall and verification CMD scripts. Ask Codex to read the included instructions, verify package integrity and origin, preserve existing data and settings, and install the synthetic demo with your explicit consent. The [Windows guide](docs/WINDOWS.md) documents commands and exit codes.

The wizard offers QQ groups, local files, or a synthetic demo. Only UTF-8 JSONL chat exports are supported. Text PDFs, DOCX, supported ZIP members, text and code files can also be indexed. Source selection, metadata discovery and content authorization are separate; no groups are selected by default.

**NapCat upstream marks the project as Ending.** Its original repository had no releases or tags as of 2026-11-30, so there is no fresh download from that repository. Start with **local file import** or the **synthetic demo**. An existing trusted local NapCat service can still be tried, subject to group authorization. Live compatibility remains unverified. [NapCat repository](https://github.com/NapNeko/NapCatQQ) · [Upstream release status](https://github.com/NapNeko/NapCatQQ/releases)

Test the demo by searching `连接池` and checking the later correction and `qqk://` citations. Local MCP/Codex protocol tests passed, but actual autonomous model behavior still requires separate acceptance.

## Update, uninstall and data

Use a newer EXE or the ZIP update CMD. Uninstall through the EXE manager or ZIP uninstall CMD. Personal data and group authorization are retained by default; data deletion requires separate confirmation. Revoking a group hides it from subsequent retrieval but does not physically erase old SQLite data, backups or prior model context. See [security](SECURITY.md) and the [Windows guide](docs/WINDOWS.md).

If NapCat is absent, use offline import or the demo. For import failures, check format, authorization and failure counts. If Codex conflicts with an existing configuration or modified Skill, inspect it before retrying. Empty search results do not prove that the original discussion does not exist.

Developer installation, CLI use and builds: [Development guide](docs/DEVELOPMENT.md). Licensed under [MIT](LICENSE). Do not publish real group identifiers, messages, attachments, databases, tokens or private paths.

## Known limitations of this test build

- The Windows installer is unsigned; SHA256 verifies integrity, not publisher identity.
- Clean-Windows ordinary-user installation has not been accepted in a VM; real OS DPI switching and normal-user DPAPI still need separate verification.
- Live QQ, NapCat and CDN downloads remain unverified; history coverage depends on client version and cache.
- The Windows source install on Python 3.11 recorded 3 failed SQLite opens in 1,600 attempts in a synthetic concurrency test. Storage checks continued to fail closed.
- MCP protocol and local Codex client tool calls were tested, but autonomous model retrieval and correct citations are not guaranteed.
- Scanned PDFs have no OCR; legacy DOC, RAR/7z and nested ZIP are unsupported; retrieval is text-based, not vector search.
- Revoking group authorization does not physically erase old indexes, backups or prior model context.

See [release notes](docs/RELEASE_NOTES.md), [validation summary](docs/RELEASE_VALIDATION.md) and [FAQ](docs/FAQ.md) for details.

## Architecture and community testing

Local NapCat or offline import → group authorization → local SQLite index → read-only MCP over stdio → Codex. Retrieved excerpts can enter the configured model service's context. Use only content you are allowed to provide to that service. The six tools enforce local authorization and use fixed read-only actions. Neither NapCat nor SnowLuma is bundled.

This source preview is based on `c37a95e3637280b7602edc87df1dffd0cdd262b6`, with community documents and synthetic test materials. The Python distribution version is `0.2.0rc3`. The separate Windows pre-release records the installer build provenance, runtime, and acceptance status.

[Join community testing](docs/COMMUNITY_TESTING.md) · [Send ordinary feedback](../../issues/new/choose) · [Report a vulnerability privately](SECURITY.md) · [Build validation](docs/RELEASE_VALIDATION.md)
