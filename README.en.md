# QQ Knowledge MCP

[![MCP source preview 0.2.0-rc.3-onboarding2](https://img.shields.io/badge/MCP_source-v0.2.0--rc.3--onboarding2-blue)](https://github.com/maidong-oss/qq-knowledge-mcp/releases/tag/source-v0.2.0-rc.3-onboarding2)

**Source-only pre-release.** Start with a synthetic offline trial to see how search recovers original QQ group messages and later corrections. Windows x64 packages are on hold.

[Download source ZIP](https://github.com/maidong-oss/qq-knowledge-mcp/releases/download/source-v0.2.0-rc.3-onboarding2/QQKnowledge-0.2.0-rc.3-onboarding2-source.zip) · [Trial guide](https://github.com/maidong-oss/qq-knowledge-mcp/releases/download/source-v0.2.0-rc.3-onboarding2/SOURCE_TRIAL.md) · [SHA256 checksums](https://github.com/maidong-oss/qq-knowledge-mcp/releases/download/source-v0.2.0-rc.3-onboarding2/SHA256SUMS.txt) · [Source-only pre-release](https://github.com/maidong-oss/qq-knowledge-mcp/releases/tag/source-v0.2.0-rc.3-onboarding2)

[中文](README.md) · [Community testing](docs/COMMUNITY_TESTING.md) · [Codex integration](docs/INTEGRATION.md) · [FAQ](docs/FAQ.md) · [Security and privacy](SECURITY.md)

Search technical discussions, chat exports, and files from explicitly authorized QQ groups, then give Codex traceable citations. The index stays local and context is available for checking later corrections. The connector reads QQ data and never sends or forwards messages, replies automatically, or manages groups.

## Quick trial

Download and verify the source ZIP and trial guide above. Extract the ZIP and follow `SOURCE_TRIAL.md` to install with Python 3.11+ and retrieve the original recommendation and its correction from nine fictional messages. Once dependencies are installed, the trial runs offline without a QQ login, NapCat, or a model session. [Community testing guide](docs/COMMUNITY_TESTING.md)

The trial checks CLI import, search, and `qqk://` citations. Existing MCP protocol tests cover tool calls. The optional Skill rc.2 trial lets you observe whether native Codex searches and cites sources autonomously. That model acceptance remains pending. [Validation](docs/RELEASE_VALIDATION.md) · [Companion QQ Research Skill rc.2](https://github.com/maidong-oss/qq-research-skill/releases/tag/v0.1.0-rc.2)

## Architecture and authorization

Local import or trusted local NapCat → group authorization → local SQLite index → read-only MCP over stdio → Codex. The six tools deny access by default and use a fixed allowlist of read-only actions. Retrieved excerpts may enter the configured model service's context. Only provide content you are authorized to share. Revocation filters future results. Old indexes, backups, and context already sent to a model may persist. [Security and privacy](SECURITY.md)

Offline chat export import supports UTF-8 JSONL. Supported files include text PDFs, DOCX, supported ZIP members, text, and code. Scanned PDFs have no OCR. Legacy DOC, RAR/7z, and nested ZIP are unsupported. With incomplete index coverage, an empty result cannot establish that no discussion took place. [FAQ](docs/FAQ.md)

NapCat is a third-party project marked Ending upstream. Its original Releases page had no installer assets as of 2026-11-30. Start with the offline fixture. An existing trusted local service can still be tried in read-only mode. Live QQ/NapCat and CDN downloads remain unverified. [NapCat repository](https://github.com/NapNeko/NapCatQQ) · [Upstream Releases](https://github.com/NapNeko/NapCatQQ/releases)

The Windows source install on Python 3.11 recorded 3 failed SQLite opens in 1,600 attempts in a synthetic concurrency test. Storage checks continued to fail closed. [Validation summary](docs/RELEASE_VALIDATION.md)

## Future separate Windows pre-release

The current release ships source only. The following workflow applies to a future approved Windows x64 EXE or Agent ZIP. The wizard selects a source, confirms authorization or import, and connects Codex. Updates and uninstallation retain the local index and authorization by default. Data deletion requires separate confirmation. The candidate installer is unsigned and SHA256 checks integrity only. Clean Windows standard-user installation, OS DPI, and normal-user DPAPI remain pending. [Windows candidate reference](docs/WINDOWS.md) · [Update and uninstall reference](docs/UPDATE_UNINSTALL.md)

## Development and feedback

The Python distribution version is `0.2.0rc3`. See the development guide for developer installation, macOS/Linux CLI use, and builds. For public feedback, share synthetic reproductions and redacted results only. [Development guide](docs/DEVELOPMENT.md) · [MIT license](LICENSE) · [Community feedback](https://github.com/maidong-oss/qq-knowledge-mcp/issues/new/choose) · [Private security reports](SECURITY.md)

