"""Small UI services. Metadata discovery never grants content authorization."""

from __future__ import annotations

import hashlib
import json
import socket
import sys
import time
from pathlib import Path
from urllib.parse import urlsplit

import httpx

from .config import Settings, _ids
from .db import Entry, KnowledgeBase
from .desktop import runtime_asset, server_executable
from .diagnostics import check_mcp
from .extract import TEXT_NAMES, TEXT_SUFFIXES, extract_file
from .importers import MAX_JSONL_LINE_BYTES, import_jsonl
from .integration import discover_codex, register, registration_status
from .napcat import NapCatClient, NapCatError, _read_bounded, validate_loopback_url
from .profile import private_write, read_profile, unprotect_token
from .storage import _plain, check_private

MAX_CHOICES = 256
MAX_SELECTION_FILES = 20
MAX_IMPORT_BYTES = 20 * 1024 * 1024
MAX_PREVIEW_BYTES = 8 * 1024 * 1024
MAX_PREVIEW_LINES = 10000


class SetupError(ValueError):
    """A safe code, never an exception containing private evidence."""


def setup_error(exc: Exception) -> str:
    from .messages import friendly_error

    messages = {
        "choose_groups": "请勾选允许检索的群，再确认您已获得授权。",
        "metadata_consent": "请先同意读取群名称和群号。此操作不会授权读取聊天内容。",
        "token_required": "需要连接口令。请从本机同步服务设置中复制后填写。",
        "token_rejected": "连接口令不正确或已失效。请重新复制口令后重试。",
        "group_catalog_invalid": "群列表格式与当前版本不兼容。可在高级设置中手动添加已获授权的群号。",
        "group_catalog_empty": "服务没有返回可选群。请确认已在同步服务中登录正确账号。",
        "choose_files": "请先选择要导入的本地文件。",
        "too_many_files": "一次最多选择20个文件，请分批导入。",
        "import_size_limit": "所选文件合计超过20 MB，请分批或拆分后导入。",
        "unsupported_format": "暂不支持此文件格式。聊天记录请使用 JSONL；文档支持 PDF、DOCX、ZIP 和文本代码文件。",
        "mixed_formats": "请将 JSONL 聊天记录与文档、代码文件分两次导入。",
        "codex_missing": "还没有找到 Codex。请先安装并打开它，再回来点击“连接 Codex”。",
        "health_failed": "知识库连接检查未通过。请检查程序是否完整、是否被安全软件阻止后重试。",
        "connection_consent": "请先确认允许连接 Codex。原有配置会先备份。",
        "no_search_text": "请输入想查找的关键词。",
        "settings_changed": "连接设置已改变，请重新读取可选群后再授权。",
    }
    if isinstance(exc, SetupError):
        return messages.get(str(exc), "配置尚未完成，请检查当前步骤后重试。")
    if isinstance(exc, NapCatError):
        return "没有连接成功。请确认本机同步服务正在运行、连接口令正确；也可以改用离线导入。"
    return friendly_error(exc).replace("运行诊断", "设置")


def probe_service(url: str, *, selected: bool = False) -> bool:
    """One loopback TCP probe, only after selecting the QQ source. No QQ API call."""
    if not selected:
        raise PermissionError("QQ source selection required")
    parsed = urlsplit(validate_loopback_url(url))
    try:
        with socket.create_connection((parsed.hostname, parsed.port), timeout=1.5):
            return True
    except OSError:
        return False


def connection_token(profile: Path, entered: str) -> str:
    if entered:
        return entered
    if profile.exists():
        data = read_profile(profile)
        if data["mode"] == "napcat":
            return unprotect_token(data.get("token_dpapi", ""))
    raise SetupError("token_required")


def group_catalog(url: str, token: str, *, consented: bool = False, transport=None) -> dict:
    """Fixed read-only metadata endpoint, deliberately outside the MCP/data action allowlist."""
    if not consented:
        raise SetupError("metadata_consent")
    address = validate_loopback_url(url)
    if not token or any(ord(c) < 32 for c in token):
        raise SetupError("token_required")
    try:
        with httpx.Client(
            base_url=address,
            timeout=8,
            follow_redirects=False,
            trust_env=False,
            transport=transport,
            headers={"Authorization": "Bearer " + token, "Accept-Encoding": "identity"},
        ) as client:
            with client.stream("POST", "/get_group_list", json={}) as response:
                if response.status_code in (401, 403):
                    raise SetupError("token_rejected")
                raw = _read_bounded(response, 1024 * 1024, time.monotonic() + 15)
        body = json.loads(raw)
    except (httpx.HTTPError, OSError):
        raise NapCatError("metadata_request_failed") from None
    except (json.JSONDecodeError, UnicodeDecodeError, RecursionError):
        raise SetupError("group_catalog_invalid") from None
    if (
        not isinstance(body, dict)
        or body.get("status") != "ok"
        or type(body.get("retcode")) is not int
        or body["retcode"] != 0
        or not isinstance(body.get("data"), list)
    ):
        raise SetupError("group_catalog_invalid")
    choices = {}
    for row in body["data"][:MAX_CHOICES]:
        if not isinstance(row, dict):
            raise SetupError("group_catalog_invalid")
        gid = str(row.get("group_id", ""))
        try:
            valid = _ids(gid)
        except ValueError:
            raise SetupError("group_catalog_invalid") from None
        if valid != (gid,):
            raise SetupError("group_catalog_invalid")
        choices[gid] = clean_name(row.get("group_name"), gid)
    if not choices:
        raise SetupError("group_catalog_empty")
    # Keep only names and identifiers in memory. Never retain member counts or other fields.
    return {"groups": choices, "truncated": len(body["data"]) > MAX_CHOICES}


def clean_name(value, fallback):
    return "".join(c for c in str(value or fallback) if c.isprintable())[:80] or fallback


def local_settings(profile: Path) -> Settings:
    """Local reads need the saved authorization, never the QQ credential or a connection."""
    data = read_profile(profile)
    settings = Settings(
        profile.parent / "index.sqlite3",
        _ids(",".join(data["group_ids"])),
        validate_loopback_url(data["napcat_url"]),
        "",
        tuple(data.get("allowed_download_hosts", [])),
    )
    settings.require_groups()
    return settings


def selected_files(paths) -> tuple[tuple[Path, ...], str]:
    files = tuple(dict.fromkeys(Path(p).absolute() for p in paths))
    if not files:
        raise SetupError("choose_files")
    if len(files) > MAX_SELECTION_FILES:
        raise SetupError("too_many_files")
    size = 0
    for path in files:
        _plain(path, False)
        size += path.stat().st_size
        if (
            path.suffix.lower() not in TEXT_SUFFIXES | {".pdf", ".docx", ".zip"}
            and path.name.lower() not in TEXT_NAMES
        ):
            raise SetupError("unsupported_format")
    if size > MAX_IMPORT_BYTES:
        raise SetupError("import_size_limit")
    jsonl = [p.suffix.lower() == ".jsonl" for p in files]
    if any(jsonl) and not all(jsonl):
        raise SetupError("mixed_formats")
    return files, "messages" if all(jsonl) else "documents"


def preview_messages(paths) -> dict:
    files, kind = selected_files(paths)
    if kind != "messages":
        raise SetupError("unsupported_format")
    groups, bad, read, lines = {}, 0, 0, 0
    for path in files:
        with path.open("rb") as stream:
            first = True
            while True:
                remaining = MAX_PREVIEW_BYTES - read
                if remaining <= 0 or lines >= MAX_PREVIEW_LINES:
                    return {"groups": groups, "invalid": bad, "truncated": True}
                line = stream.readline(min(MAX_JSONL_LINE_BYTES + 1, remaining + 1))
                if not line:
                    break
                read += len(line)
                lines += 1
                if read > MAX_PREVIEW_BYTES or len(line) > MAX_JSONL_LINE_BYTES:
                    return {"groups": groups, "invalid": bad + 1, "truncated": True}
                try:
                    value = line.decode("utf-8-sig" if first else "utf-8", errors="strict")
                    first = False
                    if not value.strip():
                        continue
                    row = json.loads(value)
                    gid = str(row.get("group_id", "")) if isinstance(row, dict) else ""
                    if _ids(gid) != (gid,):
                        raise ValueError("invalid group identifier")
                    if gid not in groups and len(groups) >= MAX_CHOICES:
                        return {"groups": groups, "invalid": bad, "truncated": True}
                    groups[gid] = clean_name(row.get("group_name"), "群 " + gid)
                except (ValueError, TypeError, RecursionError):
                    first = False
                    bad += 1
    return {"groups": groups, "invalid": bad, "truncated": False}


def import_selection(paths, profile: Path, *, document_group: str = "") -> dict:
    files, kind = selected_files(paths)
    settings = local_settings(profile)
    if kind == "messages":
        counts = {}
        for path in files:
            for key, value in import_jsonl(path, settings).items():
                counts[key] = counts.get(key, 0) + value
        return {"kind": kind, **counts}
    gid = settings.check_group(document_group)
    indexed, complete, reasons = 0, 0, {}
    with KnowledgeBase(settings) as db:
        for path in files:
            text, state = extract_file(path, settings.max_file_bytes)
            reason = (
                "完整解析"
                if state == "ok"
                else "正文不完整"
                if state in ("partial", "truncated")
                else "正文无法解析"
            )
            reasons[reason] = reasons.get(reason, 0) + 1
            fid = hashlib.sha256((gid + "\0" + str(path)).encode()).hexdigest()[:24]
            db.upsert(
                Entry(
                    uid=f"file:{gid}:local:{fid}",
                    group_id=gid,
                    group_name=gid,
                    kind="file",
                    timestamp=int(path.stat().st_mtime),
                    sender="",
                    title=path.name,
                    content=text,
                    source_id=f"local:{fid}",
                    metadata={
                        "source": "local-import",
                        "relative_path": path.name,
                        "extract_status": state,
                        "byte_size": path.stat().st_size,
                    },
                )
            )
            indexed += 1
            complete += state == "ok"
    return {
        "kind": kind,
        "indexed": indexed,
        "complete": complete,
        "failed": indexed - complete,
        "reasons": reasons,
    }


def import_summary(result: dict) -> str:
    if result.get("kind") == "documents":
        return (
            f"已索引 {result['indexed']} 个文件名，{result['complete']} 个正文完整，"
            f"{result['failed']} 个正文失败或不完整。"
            + " ".join(f"{k}：{v}。" for k, v in result["reasons"].items() if k != "完整解析")
        )
    return (
        f"已导入 {result.get('imported', 0)} 条消息；"
        f"失败 {result.get('malformed', 0)} 条，未授权跳过 {result.get('unauthorized_skipped', 0)} 条。"
        + " ".join(
            f"{label} {result.get(key, 0)} 条。"
            for key, label in (
                ("encoding_errors", "编码错误"),
                ("json_errors", "格式错误"),
                ("record_errors", "字段错误"),
                ("oversized_lines", "单条过大"),
            )
            if result.get(key)
        )
    )


def verify_selected_groups(settings: Settings):
    with NapCatClient(settings) as client:
        for gid in settings.group_ids:
            info = client.call("get_group_info", {"group_id": gid})
            if str(info.get("group_id")) != gid:
                raise NapCatError("group_identity_mismatch")


def connect_codex(
    profile: Path,
    *,
    consented=False,
    codex=None,
    codex_home=None,
    skills_home=None,
    replace_modified_skill=False,
) -> dict:
    if not consented:
        raise SetupError("connection_consent")
    chosen = codex or discover_codex()
    if chosen is None or not Path(chosen).is_file():
        raise SetupError("codex_missing")
    exe = server_executable()
    health = check_mcp(exe, profile)
    if not health.get("mcp_ok"):
        raise SetupError("health_failed")
    status = register(
        profile,
        exe,
        codex=Path(chosen),
        codex_home=codex_home,
        skills_home=skills_home,
        skill_source=runtime_asset("qq-research/SKILL.md"),
        replace_modified_skill=replace_modified_skill,
    )
    return {**health, **status}


def sync_summary(result: dict) -> str:
    groups = result.get("groups", {})
    failures = sum(
        bool(
            v.get("error")
            or v.get("downloads_failed")
            or v.get("extraction_incomplete")
            or v.get("skipped")
        )
        for v in groups.values()
    )
    return f"{len(groups)} 个群已处理，{failures} 个群失败或结果不完整；仅覆盖本次范围。"


def record_activity(profile: Path, operation: str, result: dict | None = None, *, transaction=None):
    """Persist bounded counters only, using the existing private activity file."""
    if operation not in ("import", "demo"):
        raise ValueError("Unsupported activity")
    record = {"operation": operation, "state": "incomplete"}
    if result is not None:
        safe = {"kind": result.get("kind", "messages")}
        if safe["kind"] not in ("messages", "documents"):
            raise ValueError("Invalid activity kind")
        for key in (
            "imported",
            "malformed",
            "encoding_errors",
            "json_errors",
            "record_errors",
            "oversized_lines",
            "unauthorized_skipped",
            "indexed",
            "complete",
            "failed",
        ):
            value = result.get(key, 0)
            if type(value) is not int or value < 0:
                raise ValueError("Invalid activity counter")
            safe[key] = value
        safe["reasons"] = {
            key: value
            for key, value in result.get("reasons", {}).items()
            if key in ("完整解析", "正文不完整", "正文无法解析")
            and type(value) is int
            and value >= 0
        }
        record.update(state="completed", result=safe)
    path = profile.parent / "last-sync.json"
    payload = json.dumps(record, ensure_ascii=False).encode("utf-8")
    if transaction is not None:
        before = None
        if path.exists():
            check_private(path)
            if path.stat().st_size > 1024 * 1024:
                raise ValueError("Activity record too large")
            before = path.read_bytes()
        transaction.plan(path, before, payload)
    private_write(path, payload)


def home_status(profile: Path, *, verify_connection=False) -> dict:
    if not profile.exists():
        return {
            "registered": False,
            "mode": "offline",
            "authorized_groups": 0,
            "messages": 0,
            "files": 0,
            "last_sync": "尚未授权",
            "is_demo": False,
        }
    data = read_profile(profile)
    ids = _ids(",".join(data["group_ids"]))
    sources = []
    if ids and (profile.parent / "index.sqlite3").exists():
        with KnowledgeBase(local_settings(profile)) as db:
            sources = db.sources()
    connected = bool(ids) and registration_status(profile)
    if verify_connection and connected:
        try:
            connected = bool(discover_codex() and check_mcp(server_executable(), profile)["mcp_ok"])
        except Exception:
            connected = False
    messages = sum(x["messages"] for x in sources)
    files = sum(x["files"] for x in sources)
    summary = "尚未导入" if data["mode"] == "offline" else "尚未同步"
    if messages or files:
        summary = "已有索引；最近操作结果未记录"
    if not ids:
        summary = "尚未授权"
    last = profile.parent / "last-sync.json"
    record = {}
    if last.exists():
        check_private(last)
        if last.stat().st_size > 1024 * 1024:
            raise ValueError("Activity record too large")
        record = json.loads(last.read_text(encoding="utf-8"))
        if not isinstance(record, dict):
            raise ValueError("Invalid activity record")
        operation = record.get("operation")
        if operation in ("import", "demo"):
            if record.get("state") == "completed":
                summary = ("合成演示：" if operation == "demo" else "导入：") + import_summary(
                    record["result"]
                )
            else:
                summary = "上次导入未完成，请检查文件和权限后重试。"
        elif "groups" in record:
            summary = "同步：" + sync_summary(record)
    return {
        "registered": connected,
        "mode": data["mode"],
        "authorized_groups": len(ids),
        "messages": messages,
        "files": files,
        "last_sync": summary,
        "is_demo": data["mode"] == "offline" and record.get("operation") == "demo",
    }


def managed_context(executable: Path | None = None) -> dict:
    """Honor the shared installer's private receipt when opening an installed GUI."""
    if executable is None:
        if not getattr(sys, "frozen", False):
            return {}
        executable = Path(sys.executable)
    version = executable.absolute().parent
    if version.parent.name != "versions":
        return {}
    root = version.parent.parent
    receipt = root / "management" / "install-state.json"
    check_private(receipt)
    if receipt.stat().st_size > 65536:
        raise ValueError("Installation receipt too large")
    state = json.loads(receipt.read_text(encoding="utf-8"))
    active = (root / state["active"]).resolve()
    if state.get("schema") != 1 or active != version.resolve():
        raise ValueError("Open the current installed version")
    profile = Path(state["profile"])
    if not profile.is_absolute() or profile.name != "profile.json":
        raise ValueError("Invalid profile location")
    return {
        "folder": profile.parent,
        "codex_home": Path(state["codex_home"]),
        "skills_home": Path(state["skills_home"]),
    }
