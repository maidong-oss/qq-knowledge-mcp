"""Private storage, strict line recovery, parser environment and release leakage tests."""

import importlib.util
import io
import json
import os
import sqlite3
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from docx import Document
from qq_knowledge.config import Settings
from qq_knowledge.db import Entry, KnowledgeBase
from qq_knowledge.extract import extract_bytes
from qq_knowledge.importers import MAX_JSONL_LINE_BYTES, import_jsonl
from qq_knowledge.storage import StorageSecurityError, check_private, secure_directory


def cfg(path):
    return Settings(path / "private" / "index.sqlite3", ("10001",), "", "", ())


def test_new_storage_and_sidecars_private(tmp_path):
    settings = cfg(tmp_path)
    with KnowledgeBase(settings) as db:
        db.upsert(Entry("msg:10001:1", "10001", "", "message", 1, "", "", "synthetic", "1"))
        check_private(settings.db_path.parent, directory=True)
        for path in settings.db_path.parent.iterdir():
            check_private(path)


@pytest.mark.skipif(os.name != "posix", reason="Requires actual POSIX permissions")
def test_umask_022_and_unsafe_existing_posix_modes(tmp_path):
    previous = os.umask(0o022)
    try:
        settings = cfg(tmp_path)
        with KnowledgeBase(settings):
            pass
        assert settings.db_path.parent.stat().st_mode & 0o777 == 0o700
        assert settings.db_path.stat().st_mode & 0o777 == 0o600
        settings.db_path.chmod(0o644)
        with pytest.raises(StorageSecurityError):
            KnowledgeBase(settings)
        settings.db_path.chmod(0o600)
        settings.db_path.parent.chmod(0o755)
        with pytest.raises(StorageSecurityError):
            KnowledgeBase(settings)
    finally:
        os.umask(previous)


@pytest.mark.skipif(os.name != "nt", reason="Requires actual Windows ACL")
def test_windows_world_readable_acl_rejected(tmp_path):
    import win32security
    from qq_knowledge.storage import _windows_security

    settings = cfg(tmp_path)
    with KnowledgeBase(settings):
        pass
    _, sa = _windows_security()
    acl = sa.SECURITY_DESCRIPTOR.GetSecurityDescriptorDacl()
    acl.AddAccessAllowedAce(
        win32security.ACL_REVISION, 1, win32security.CreateWellKnownSid(win32security.WinWorldSid)
    )
    win32security.SetNamedSecurityInfo(
        str(settings.db_path),
        win32security.SE_FILE_OBJECT,
        win32security.DACL_SECURITY_INFORMATION,
        None,
        None,
        acl,
        None,
    )
    with pytest.raises(StorageSecurityError):
        KnowledgeBase(settings)


def test_concurrent_private_creation(tmp_path):
    settings = cfg(tmp_path)

    def create(_):
        with KnowledgeBase(settings) as db:
            return db.sources()

    with ThreadPoolExecutor(max_workers=4) as pool:
        assert list(pool.map(create, range(8))) == [[]] * 8


def test_bad_sidecar_denied_before_sqlite(tmp_path, monkeypatch):
    settings = cfg(tmp_path)
    secure_directory(settings.db_path.parent)
    sidecar = Path(str(settings.db_path) + "-wal")
    sidecar.mkdir()
    monkeypatch.setattr(
        sqlite3, "connect", lambda *a, **k: pytest.fail("SQLite opened unsafe storage")
    )
    with pytest.raises(StorageSecurityError):
        KnowledgeBase(settings)


def test_database_hardlink_refused(tmp_path):
    settings = cfg(tmp_path)
    with KnowledgeBase(settings):
        pass
    other = settings.db_path.parent / "other.sqlite3"
    os.link(settings.db_path, other)
    with pytest.raises(StorageSecurityError):
        KnowledgeBase(settings)
    other.unlink()


@pytest.mark.skipif(os.name != "posix", reason="No Windows symlink privilege assumed")
def test_symlink_and_live_replacement_refused(tmp_path):
    settings = cfg(tmp_path)
    with KnowledgeBase(settings) as db:
        old = settings.db_path.with_suffix(".old")
        settings.db_path.rename(old)
        settings.db_path.symlink_to(old)
        with pytest.raises(StorageSecurityError):
            db.sources()
    settings.db_path.unlink()


def test_initializer_failure_releases_handles(tmp_path, monkeypatch):
    settings = cfg(tmp_path)
    monkeypatch.setattr(
        KnowledgeBase, "_initialize", lambda self: (_ for _ in ()).throw(RuntimeError("synthetic"))
    )
    with pytest.raises(RuntimeError):
        KnowledgeBase(settings)
    settings.db_path.unlink()  # On Windows pinned handles would prevent this.


def test_jsonl_mixed_invalid_utf8_json_size_and_authorization(tmp_path):
    settings = cfg(tmp_path)

    def good(mid, gid="10001"):
        return json.dumps(
            {"group_id": gid, "message_id": mid, "text": "原样中文 &amp; 配置"}, ensure_ascii=False
        ).encode()

    path = tmp_path / "synthetic.jsonl"
    path.write_bytes(
        b"\xef\xbb\xbf"
        + good(1)
        + b"\r\n"
        + b"\xffbad\n"
        + b"{bad}\n"
        + b"x" * (MAX_JSONL_LINE_BYTES + 2)
        + b"\n"
        + good(2, "99999")
        + b"\n"
        + b"[]\n"
        + good(3)
    )
    result = import_jsonl(path, settings)
    assert result == {
        "imported": 2,
        "unauthorized_skipped": 1,
        "malformed": 4,
        "encoding_errors": 1,
        "json_errors": 1,
        "record_errors": 1,
        "oversized_lines": 1,
    }
    with KnowledgeBase(settings) as db:
        # text export is literal data, never repaired or decoded as CQ markup.
        assert db.get("msg:10001:3")["content"] == "原样中文 &amp; 配置"
        assert db.get("msg:99999:2") is None


def test_storage_denial_not_counted_as_unauthorized_record(tmp_path, monkeypatch):
    path = tmp_path / "synthetic.jsonl"
    path.write_text('{"group_id":"10001","message_id":1,"text":"synthetic"}')
    monkeypatch.setattr(
        KnowledgeBase, "upsert", lambda *a: (_ for _ in ()).throw(StorageSecurityError("synthetic"))
    )
    with pytest.raises(StorageSecurityError):
        import_jsonl(path, cfg(tmp_path))


def test_parser_has_minimal_environment_and_isolated_cwd(tmp_path, monkeypatch):
    from qq_knowledge import extract

    real = extract.run_worker
    seen = []
    monkeypatch.setenv("QQK_NAPCAT_TOKEN", "SYNTHETIC_PRIVATE_MARKER")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "SYNTHETIC_PRIVATE_MARKER")
    monkeypatch.setenv("PYTHONPATH", str(tmp_path))

    def capture(command, **kwargs):
        seen.append(kwargs)
        assert set(kwargs["env"]) <= {
            "SYSTEMROOT",
            "SystemRoot",
            "WINDIR",
            "windir",
            "TEMP",
            "TMP",
            "TMPDIR",
        }
        assert "SYNTHETIC_PRIVATE_MARKER" not in str(kwargs["env"])
        assert "-I" in command
        return real(command, **kwargs)

    monkeypatch.setattr(extract, "run_worker", capture)
    doc = Document()
    doc.add_paragraph("synthetic safe text")
    buf = io.BytesIO()
    doc.save(buf)
    assert extract_bytes("synthetic.docx", buf.getvalue())[1] == "ok"
    assert not Path(seen[0]["cwd"]).exists()


def test_release_scan_checks_staged_secret_even_when_worktree_is_clean(tmp_path):
    script = Path(__file__).resolve().parents[1] / "scripts/privacy_scan.py"
    spec = importlib.util.spec_from_file_location("privacy_scan", script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    def git(*args):
        return subprocess.run(["git", "-C", str(tmp_path), *args], capture_output=True, check=True)

    git("init")
    path = tmp_path / "config.txt"
    path.write_text('QQK_NAPCAT_TOKEN="UNPUBLISHED_SYNTHETIC_MARKER_LONG"')
    git("add", "config.txt")
    path.write_text("safe working copy")
    report = module.scan(tmp_path)
    assert any(
        x["origin"] == "git-index" and x["rule"] == "possible_credential"
        for x in report["findings"]
    )
    assert "UNPUBLISHED_SYNTHETIC_MARKER_LONG" not in json.dumps(report)
    assert "config.txt" not in json.dumps(report)


def test_release_sample_allowlist_is_hash_bound(tmp_path):
    import hashlib

    script = Path(__file__).resolve().parents[1] / "scripts/privacy_scan.py"
    spec = importlib.util.spec_from_file_location("privacy_scan", script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    path = tmp_path / "synthetic.jsonl"
    path.write_bytes(b'{"synthetic":true}\n')
    (tmp_path / "release-allowlist.json").write_text(
        json.dumps({"synthetic.jsonl": hashlib.sha256(path.read_bytes()).hexdigest()})
    )
    assert module.scan(tmp_path)["findings"] == []
    path.write_bytes(b'{"changed":true}')
    assert module.scan(tmp_path)["findings"]
