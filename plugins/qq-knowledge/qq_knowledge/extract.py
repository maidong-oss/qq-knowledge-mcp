"""Bounded text extraction. Complex formats run in a time-limited child process."""

from __future__ import annotations

import io
import json
import os
import stat
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path, PurePosixPath

from .parser_process import MemoryLimitError, run_worker

TEXT_SUFFIXES = {
    ".txt",
    ".md",
    ".markdown",
    ".py",
    ".pyi",
    ".js",
    ".ts",
    ".tsx",
    ".jsx",
    ".go",
    ".rs",
    ".java",
    ".kt",
    ".c",
    ".h",
    ".cpp",
    ".hpp",
    ".cs",
    ".rb",
    ".php",
    ".sh",
    ".bat",
    ".ps1",
    ".yaml",
    ".yml",
    ".json",
    ".jsonl",
    ".toml",
    ".ini",
    ".properties",
    ".cfg",
    ".conf",
    ".xml",
    ".html",
    ".css",
    ".scss",
    ".sql",
    ".log",
    ".csv",
    ".dockerfile",
    ".gradle",
}
TEXT_NAMES = {"dockerfile", "makefile", ".gitignore", ".env.example"}
MAX_TEXT_CHARS = 200_000
MAX_ZIP_ENTRIES = 60
MAX_INPUT_BYTES = 100 * 1024 * 1024
MAX_EXPANDED_BYTES = 12 * 1024 * 1024
EXTRACTION_TIMEOUT = 15


def _is_text(name: str) -> bool:
    return Path(name).suffix.lower() in TEXT_SUFFIXES or Path(name).name.lower() in TEXT_NAMES


def _text(data: bytes) -> str:
    encodings = (
        ("utf-16",) if data.startswith((b"\xff\xfe", b"\xfe\xff")) else ("utf-8-sig", "gb18030")
    )
    if encodings != ("utf-16",) and b"\x00" in data[:8192]:
        raise ValueError("binary content")
    for encoding in encodings:
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            pass
    raise ValueError("unsupported text encoding")


def _safe_member(info: zipfile.ZipInfo) -> bool:
    name = PurePosixPath(info.filename.replace("\\", "/"))
    mode = (info.external_attr >> 16) & 0xFFFF
    return not (
        info.is_dir()
        or name.is_absolute()
        or ".." in name.parts
        or ":" in str(name)
        or info.flag_bits & 1
        or stat.S_ISLNK(mode)
        or info.file_size > 2 * 1024 * 1024
        or info.file_size > 100 * max(info.compress_size, 1)
    )


def _docx_preflight(payload: bytes) -> None:
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        infos = archive.infolist()
        if len(infos) > 256 or sum(i.file_size for i in infos) > MAX_EXPANDED_BYTES:
            raise ValueError("DOCX expanded size limit")
        for info in infos:
            if info.is_dir():
                continue
            if not _safe_member(info):
                raise ValueError("Unsafe DOCX member")
            # Explicitly refuse entity/DTD declarations before handing XML to lxml.
            if info.filename.endswith((".xml", ".rels")):
                data = archive.read(info)
                normalized = data.replace(b"\x00", b"").upper()
                if b"<!DOCTYPE" in normalized or b"<!ENTITY" in normalized:
                    raise ValueError("XML entities are not supported")


def _extract_bytes(filename: str, payload: bytes, *, archive_depth: int = 0) -> tuple[str, str]:
    suffix = Path(filename).suffix.lower()
    try:
        if _is_text(filename):
            text = _text(payload)
            return text[:MAX_TEXT_CHARS], "ok" if len(text) <= MAX_TEXT_CHARS else "text truncated"
        if suffix == ".pdf":
            import pypdf.filters
            from pypdf import PdfReader

            pypdf.filters.ZLIB_MAX_OUTPUT_LENGTH = MAX_EXPANDED_BYTES
            reader = PdfReader(io.BytesIO(payload), strict=False)
            if reader.is_encrypted:
                return "", "encrypted PDF (not indexed)"
            parts, length = [], 0
            truncated = len(reader.pages) > 100
            for page in reader.pages[:100]:
                text = page.extract_text() or ""
                parts.append(text)
                length += len(text) + 1
                if length > MAX_TEXT_CHARS:
                    truncated = True
                    break
            result = "\n".join(parts)[:MAX_TEXT_CHARS]
            status = "text truncated" if truncated else "ok"
            return (
                result,
                status if result.strip() else "no extractable text (scan/OCR not supported)",
            )
        if suffix == ".docx":
            _docx_preflight(payload)
            from docx import Document

            doc = Document(io.BytesIO(payload))
            parts = [p.text for p in doc.paragraphs]
            length = sum(map(len, parts))
            truncated = len(doc.tables) > 100
            for table in doc.tables[:100]:
                for row in table.rows:
                    text = " | ".join(cell.text for cell in row.cells)
                    parts.append(text)
                    length += len(text) + 1
                    if length > MAX_TEXT_CHARS:
                        truncated = True
                        break
                if length > MAX_TEXT_CHARS:
                    break
            result = "\n".join(parts)
            return result[:MAX_TEXT_CHARS], "text truncated" if truncated or len(
                result
            ) > MAX_TEXT_CHARS else "ok"
        if suffix == ".zip" and archive_depth == 0:
            parts, total, chars = [], 0, 0
            limited = False
            with zipfile.ZipFile(io.BytesIO(payload)) as archive:
                infos = archive.infolist()
                if len(infos) > MAX_ZIP_ENTRIES:
                    return "", "archive too many entries"
                for info in infos:
                    if not _safe_member(info):
                        limited |= not info.is_dir()
                        continue
                    name = PurePosixPath(info.filename.replace("\\", "/"))
                    if not _is_text(str(name)) and name.suffix.lower() not in (".pdf", ".docx"):
                        limited = True
                        continue
                    total += info.file_size
                    if total > MAX_EXPANDED_BYTES:
                        limited = True
                        break
                    with archive.open(info) as stream:
                        data = stream.read(2 * 1024 * 1024 + 1)
                    if len(data) > 2 * 1024 * 1024:
                        limited = True
                        continue
                    text, status = _extract_bytes(str(name), data, archive_depth=1)
                    limited |= status != "ok"
                    if text:
                        part = f"\n--- {name} ---\n{text}"
                        parts.append(part)
                        chars += len(part)
                    if chars > MAX_TEXT_CHARS:
                        limited = True
                        break
            result = "\n".join(parts)[:MAX_TEXT_CHARS]
            if not result:
                return "", "no supported text in archive"
            return result, "archive partial (skipped or limited entries)" if limited else "ok"
        return "", "unsupported file type"
    except Exception as exc:
        return "", f"extraction failed: {type(exc).__name__}"


def extract_bytes(filename: str, payload: bytes, *, archive_depth: int = 0) -> tuple[str, str]:
    if len(payload) > MAX_INPUT_BYTES:
        return "", "file exceeds hard byte limit"
    suffix = Path(filename).suffix.lower()
    if suffix not in (".pdf", ".docx", ".zip"):
        return _extract_bytes(filename, payload, archive_depth=archive_depth)
    if archive_depth not in (0, 1):
        return "", "archive nesting limit"
    # No credentials, Python injection variables, user home or proxy environment.
    # -I prevents cwd/PYTHONPATH imports. Frozen builds dispatch their own worker.
    env = {
        key: value for key, value in os.environ.items() if key.upper() in {"SYSTEMROOT", "WINDIR"}
    }
    command = (
        [
            str(Path(sys.executable).with_name("qqk.exe")),
            "--extract-worker",
            suffix,
            str(archive_depth),
        ]
        if getattr(sys, "frozen", False)
        else [sys.executable, "-I", "-m", "qq_knowledge.extract_worker", suffix, str(archive_depth)]
    )
    # The child receives a generic suffix, never the original private filename.
    try:
        with tempfile.TemporaryDirectory(prefix="qqk-parser-") as scratch:
            env.update(TEMP=scratch, TMP=scratch, TMPDIR=scratch)
            result = run_worker(
                command,
                env=env,
                cwd=scratch,
                input=payload,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                timeout=EXTRACTION_TIMEOUT,
                check=False,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
            )
        if result.returncode != 0:
            return "", "extraction worker failed or exceeded resource limit"
        text, status = json.loads(result.stdout)
        return text[:MAX_TEXT_CHARS], status
    except subprocess.TimeoutExpired:
        return "", "extraction timeout"
    except MemoryLimitError:
        return "", "extraction memory limit"
    except (OSError, ValueError):
        return "", "extraction worker failed"


def extract_file(path: Path, max_bytes: int) -> tuple[str, str]:
    if path.is_symlink() or not path.is_file():
        return "", "not a regular file"
    if path.stat().st_size > max_bytes:
        return "", "file exceeds configured byte limit"
    with path.open("rb") as stream:
        data = stream.read(max_bytes + 1)
    if len(data) > max_bytes:
        return "", "file exceeds configured byte limit"
    return extract_bytes(path.name, data)
