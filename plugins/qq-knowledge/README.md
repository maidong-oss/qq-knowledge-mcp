# QQ Knowledge MCP 0.2.0rc3

Read-only local retrieval for explicitly authorized QQ groups. Six MCP tools preserve citations, bounded context and coverage warnings. No messages, replies, forwarding or group/member management.

Python 3.11+: install this package and run `qqk --help`. Set QQK_GROUP_IDS and a private QQK_DB_PATH before `qqk serve`. NapCat access additionally requires a local loopback service and QQK_NAPCAT_TOKEN. Offline JSONL/file imports do not need NapCat. `qqk-desktop` opens the Chinese Windows wizard; the separately built Windows installer bundles Python.

POSIX storage must be user-owned 0700/0600; Windows uses protected per-user ACLs. Tokens saved by the Windows wizard use user-scope DPAPI; unavailable encryption fails closed. No full OS sandbox or encrypted SQLite is claimed. Revoking authorization hides records, but does not physically erase old data or model context.

This is a review candidate. Consult the source repository validation and security documents before deployment. Real QQ and clean-system installation acceptance remain separate from synthetic tests.
