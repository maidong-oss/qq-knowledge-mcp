import io
import zipfile

from docx import Document
from qq_knowledge.extract import extract_bytes


def test_word_extraction():
    doc = Document()
    doc.add_paragraph("数据库连接超时")
    table = doc.add_table(rows=1, cols=2)
    table.cell(0, 0).text = "name"
    table.cell(0, 1).text = "timeout"
    fp = io.BytesIO()
    doc.save(fp)
    text, status = extract_bytes("report.docx", fp.getvalue())
    assert status == "ok" and "timeout" in text and "数据库连接超时" in text


def test_safe_zip_extraction():
    fp = io.BytesIO()
    with zipfile.ZipFile(fp, "w") as z:
        z.writestr("project/conf/settings.yaml", "pool: 10\nregion: local")
        z.writestr("../evil.py", "SHOULD_NOT_INDEX")
        z.writestr("assets/secret.bin", b"\x00\x01")
    text, status = extract_bytes("group.zip", fp.getvalue())
    assert status.startswith("archive partial")
    assert "pool: 10" in text and "SHOULD_NOT_INDEX" not in text


def test_binary_unsupported_and_untrusted_archive():
    assert extract_bytes("abc.exe", b"program")[1].startswith("unsupported")
    fp = io.BytesIO()
    with zipfile.ZipFile(fp, "w") as z:
        for n in range(61):
            z.writestr(f"{n}.py", "print(1)")
    assert extract_bytes("archive.zip", fp.getvalue())[1] == "archive too many entries"
