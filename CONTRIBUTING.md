# Contributing

Thanks for improving QQ Knowledge MCP. This project is a **read-only** connector for explicitly authorized QQ groups. It must never become a chatbot or group-management tool.

## Before opening a pull request

1. Use Python 3.11+ and install development dependencies:
   `python -m pip install -r requirements-dev.txt -e ./plugins/qq-knowledge`
2. Run:
   - `python -m pytest -q`
   - `python -m ruff check .`
   - `python -m ruff format --check .`
   - `python scripts/privacy_scan.py`
   - `python -m build plugins/qq-knowledge --no-isolation`
   - `python scripts/check_distribution.py`
3. Keep changes small and add tests for new behavior.
4. Do not weaken authorization, URL/download, parser, file-size, ACL, DPAPI or redaction boundaries.

## Privacy rules

Never submit real QQ messages, group IDs, file names, attachments, databases, tokens, cookies, Codex configuration backups or private paths. Use synthetic identifiers such as `10001` and the existing demo data.

Security vulnerabilities should follow [SECURITY.md](SECURITY.md), not a public issue with live secrets.
