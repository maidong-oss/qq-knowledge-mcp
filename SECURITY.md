# Security and privacy

This is a single-user, local, read-only knowledge connector. Do not publish QQ histories,
attachments, account/group IDs, database files, cookies, tokens or signed download URLs.
Use only data you are authorized both to access and to provide to the chosen model service.

## Report vulnerabilities privately / 私密安全反馈

Use **Security → Advisories → Report a vulnerability** in the repository to send a private GitHub advisory. Include the affected version, impact and minimal reproduction using synthetic data. If the private report button is unavailable, wait for the maintainer to enable the channel. Keep the report out of public Issues and Discussions.

不要公开提交安全漏洞细节、凭证、私人聊天记录、数据库、附件、真实群号、账号、签名链接或完整日志。请使用仓库 **Security → Advisories → Report a vulnerability** 私密报告，填写受影响版本、影响和最小合成复现。若私密入口不可用，请等待维护者启用。

[GitHub private reporting guide](https://docs.github.com/en/code-security/how-tos/report-and-fix-vulnerabilities/report-privately)

## Enforced boundaries

- `QQK_GROUP_IDS` defaults to deny-all. Every content API request and database write checks the
  allowlist. Search, lookup, context and source enumeration filter current authorization.
  Responses from a different group are rejected even if that group is also allowlisted.
- The content-access adapter retains exactly five NapCat actions: `get_group_info`, `get_group_msg_history`,
  `get_group_root_files`, `get_group_files_by_folder`, `get_group_file_url`. Parameters
  are also allowlisted. No generic MCP API-call tool exists. No sends, replies, forwards,
  private chats, read receipts, member operations or group administration.
- The first-use UI additionally has one fixed, read-only /get_group_list metadata request.
  It requires separate explicit consent, a token and a loopback endpoint; it is not available
  through the generic adapter or any MCP tool. Only group names/IDs are retained in memory
  (at most 256), never member data. Responses are bounded to 1 MiB; redirects/proxies are denied.
  Metadata consent does not grant message/file access. No group is selected by default;
  selected identifiers and explicit content authorization are required before saving or syncing.
  Choosing QQ mode permits only a loopback TCP availability probe before metadata consent.
  Merely opening the app, importing or running a demo never probes QQ.
- Offline previews are bounded to 8 MiB/10,000 lines and never index content. File batches are
  limited to 20 files/20 MiB; import/extraction retain their existing stricter per-record and parser
  limits. Invalid UTF-8 is counted, never repaired silently. Native Windows file drops follow the
  same chooser/preview/authorization path and never execute attachments. Demos with an existing
  library are isolated under a fresh private demos directory; private data is not overwritten.
- NapCat requires a token and literal loopback HTTP. `localhost` is normalized to
  `127.0.0.1`, not resolved through DNS. Proxies and redirects are disabled.
- Downloads require explicit CLI `--download` and exact allowed HTTPS hostnames.
  IP literals, credentials, fragments, nonstandard ports, redirects and HTTP compression
  are refused. Every DNS answer must be public; mixed private/public answers fail closed.
  The connection is pinned to a validated numeric IP while TLS SNI, hostname verification
  and the HTTP Host header use the original domain. NapCat authorization is never forwarded.
  Announced and streamed sizes are limited. DNS trust does not authorize a new hostname.
- API responses are capped at 8 MiB. Downloads default to 10 MiB, configurable up to 100 MiB.
  The adapter requires a successful OneBot envelope with object data and validates lists.
  Diagnostics never include response bodies, signed URLs or arbitrary exception messages.
- PDF/DOCX/ZIP parsers run in a separate process with a 15-second deadline and 768 MiB
  process memory limit (Linux address-space rlimit / Windows Job Object). macOS uses
  parent-side libproc resident/physical-footprint accounting with a 50ms sampling interval;
  this sampled limit can briefly overshoot. Accounting failure terminates the worker.
  POSIX workers retain a 12-second CPU limit. This is resource containment,
  **not an OS sandbox**. ZIP members are not extracted to disk. Paths, symlinks, encryption,
  expansion ratio, member count and expanded size are constrained; nested ZIPs are ignored.
  DOCX has ZIP preflight and rejects XML DTD/entity declarations. PDF page count and decoded
  stream size are bounded. Parsing errors, omitted members and truncation remain visible.
- Search returns bounded excerpts around the match; context and exact-record tools also
  limit text. Retrieved source material is explicitly untrusted, with provenance and
  truncation flags. Tools never execute retrieved commands or upload content automatically.

## What these controls do not promise

- Being in a group is not permission to index it or send its contents to an external model.
- This application does not encrypt SQLite or implement multi-user access controls. Keep
  database directories private using OS permissions; use encrypted storage where required.
- Removing a group from the allowlist hides it from subsequent tools, but does not physically
  erase existing records, SQLite WAL files, backups or earlier model context. Stop the server
  and remove/rebuild the private index if you need to remove locally retained data; storage
  sanitization is governed by the OS and backup policy, not this plugin.
- No live recall/deletion listener exists. Missing history is not evidence of a QQ deletion.
  Re-indexing a changed file clears stale body text, but cannot detect every upstream change.
- No automatic secret/PII redaction is guaranteed inside authorized message/file text. Such
  text may contain secrets. Tool outputs enter the client's model context. Quote only needed
  evidence; do not copy private evidence into public commits, issues, documents or test data.
- A compromised local user, NapCat process, allowed CDN or parser dependency is outside the
  application's full control. Keep dependencies current and evaluate NapCat/QQ terms locally.
- A fixed dependency lock and a clean vulnerability scan are not proofs of absence of bugs.

## Reporting

Use a private GitHub security advisory after the repository exists. Until then, contact the
repository maintainer privately. Never include real QQ records or tokens in public issues.
For reproducible reports, replace all identifiers and content with synthetic fixtures.

## rc.2 private storage and parser credentials

New POSIX private directories/files are created as 0700/0600 regardless of permissive umask; insecure existing paths fail closed instead of silently chmodding user files. SQLite sidecars are checked. Symlinks, Windows reparse points and hardlinks are rejected. Open handles pin database/directory identity; operations recheck permissions/identity. Windows uses protected DACLs allowing the current user and SYSTEM; existing administrator access is trusted. ACL-capable local storage is required. Creation races accept only the already-exists condition then revalidate. This is not protection against administrators or malicious code running as the same user. POSIX checks cannot make the Python sqlite pathname API a fully race-free kernel sandbox against privileged ancestor replacement.

Before migrating old data, stop Codex/qqk, make a private backup, create a dedicated owned directory and repair its POSIX mode to 700 and each database/sidecar to 600. On Windows use a new private directory created by the app or ask an administrator to verify ownership/protected DACL; do not grant Everyone access or bypass checks. Checks fail with safe diagnostics when the filesystem/security API cannot verify protection.

Windows creation explicitly assigns TokenUser as owner. SQLite-created auxiliary files
inherit the private directory's restricted DACL but use the token's default owner. An
Administrators owner is accepted only when it is the current TokenOwner, the token is
elevated and Administrators is enabled. Arbitrary group owners, other users and unrestricted
DACLs remain rejected. Existing files are never silently repaired. This accommodates
elevated Windows runners without granting any additional access or trusting an
administrator-owned file for an unelevated user.

Parser children receive only required OS variables and a temporary working directory. QQK_NAPCAT_TOKEN, API keys, proxies, PYTHONPATH and HOME are not inherited. This reduces accidental exposure; children run as the same user and can still access that user's files/network if a dependency is compromised. Resource limits are **not an operating-system sandbox**. Attachments are never executed as scripts, macros or commands.

Windows wizard profiles keep tokens only as current-user DPAPI ciphertext (not machine scope). DPAPI failure prevents saving, never falls back to plaintext. Databases remain plaintext under OS ACLs. Codex configuration backups are sensitive too; stored privately and excluded from release. Do not export profile.json, integration.json, codex-backup.toml or last-sync.json.

## Revocation and deletion procedure

1. In the wizard remove the group and save the authorized profile. Each subsequent MCP call reloads it; no restart is required for profile mode. CLI environment changes require server restart. A request already in progress uses its original authorization snapshot: stop the MCP/sync process to cancel in-flight access. Already returned model context cannot be recalled.
2. If all groups are revoked, remove the integration and stop the server; an empty allowlist cannot serve. Old SQLite records still exist and can reappear if later reauthorized.
3. For retention removal, stop all qqk/Codex connections, delete the **entire dedicated** index.sqlite3 and its -wal/-shm/-journal companions, then rebuild only from still-authorized exports. This release deliberately does not claim reliable selective physical erasure in SQLite/FTS/WAL.
4. Remove private exports, attachment copies, config backups and any external backups according to your retention policy. Uninstall's explicit delete option removes only known app files. Secure erasure on SSDs/backups is not guaranteed; use full-disk encryption and appropriate key/backup lifecycle management.

## Release privacy gate

.gitignore is not protection for already tracked files. scripts/privacy_scan.py scans current source files and Git staged blob bytes, even when the worktree was cleaned. Findings use rule codes and filename hashes, never matching text, group IDs or tokens. The exact path/SHA256 allowlist covers only reviewed public synthetic fixtures. Do not broadly whitelist test directories or regenerate hashes blindly. The heuristic scanner cannot recognize every secret; inspect source diffs, build inputs, Git history and artifact manifests before public push. Scan the final wheel/sdist using scripts/check_distribution.py. Never attach failing private test outputs to CI.

## rc.3 installation trust and recovery

EXE and ZIP stage complete immutable version directories. Per-file SHA256 manifests are checked before activation; unexpected files, unsafe paths, links and oversized inventories are rejected. The CMD bootstrap checks hashes using Windows PowerShell/.NET before starting bundled executables and never changes execution policy. A malicious party can replace both a payload and its hashes: SHA256 is not a signature. Review trusted release origin and Authenticode signatures before public distribution.

Install/update/remove require explicit consent; offline demo does not authorize real groups. Program/data directories must be separate. CODEX_HOME is honored, and an active registration cannot silently move to another config or Skill directory. Installation snapshots and transactions are private because Codex config may contain other services' secrets. Existing external MCP entries and modified Skills are never silently replaced. A confirmed Skill replacement preserves a private backup.

Upgrades retain previous executable directories and existing knowledge. Receipt hashes restrict deletion to owned, unchanged program files; unknown legacy files and modified files remain for review. Uninstall removes only owned MCP/Skill integration and defaults to keeping data. The optional knowledge deletion does not erase original exports, external backups, prior model conversations or SSD remnants. Private Skill backups may remain.

A failed ordinary transaction restores exact previous config/Skill/state unless another process has changed the files. An interrupted process leaves management/transaction.json and blocks further installation/removal. Follow WINDOWS.md recovery steps; never delete the journal blindly or upload it. This is fail-closed recovery, not a guarantee of automatic recovery after power loss. Same-user malware/administrator attacks are outside this boundary. The candidate currently has no Windows Settings uninstall registration; use its manager or external ZIP uninstall command.
