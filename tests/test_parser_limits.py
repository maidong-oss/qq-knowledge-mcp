import io
import zipfile

import pytest
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject
from qq_knowledge.extract import MAX_TEXT_CHARS, extract_bytes


def archive(members, compression=zipfile.ZIP_DEFLATED):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=compression) as z:
        for name, data in members:
            z.writestr(name, data)
    return buf.getvalue()


def test_docx_zip_bomb_rejected_before_document_parse():
    data = archive([("word/document.xml", b"A" * 3_000_000)])
    text, status = extract_bytes("synthetic.docx", data)
    assert not text and status.startswith("extraction failed")


def test_docx_xml_entity_rejected():
    data = archive(
        [("word/document.xml", b'<!DOCTYPE x [<!ENTITY a SYSTEM "file:///private">]><x>&a;</x>')]
    )
    assert extract_bytes("synthetic.docx", data)[1].startswith("extraction failed")


def test_archive_paths_nested_and_symlink_ignored():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("valid.md", "synthetic useful")
        for name in ["../private.md", "/private.md", "C:/private.md", "..\\other-private.md"]:
            z.writestr(name, "PRIVATE_MARKER")
        info = zipfile.ZipInfo("link.md")
        info.create_system = 3
        info.external_attr = 0o120777 << 16
        z.writestr(info, "PRIVATE_MARKER")
        z.writestr("inner.zip", archive([("private.md", "PRIVATE_MARKER")]))
    text, status = extract_bytes("synthetic.zip", buf.getvalue())
    assert "synthetic useful" in text and "PRIVATE_MARKER" not in text
    assert status.startswith("archive partial")


def test_pdf_text_and_encrypted_and_empty():
    writer = PdfWriter()
    page = writer.add_blank_page(width=300, height=300)
    font = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        }
    )
    page[NameObject("/Resources")] = DictionaryObject(
        {NameObject("/Font"): DictionaryObject({NameObject("/F1"): writer._add_object(font)})}
    )
    stream = DecodedStreamObject()
    stream.set_data(b"BT /F1 12 Tf 20 100 Td (Synthetic connection timeout) Tj ET")
    page[NameObject("/Contents")] = writer._add_object(stream)
    buf = io.BytesIO()
    writer.write(buf)
    text, status = extract_bytes("synthetic.pdf", buf.getvalue())
    assert status == "ok" and "connection timeout" in text
    writer.encrypt("synthetic-password")
    buf = io.BytesIO()
    writer.write(buf)
    assert "encrypted" in extract_bytes("synthetic.pdf", buf.getvalue())[1]
    blank = PdfWriter()
    blank.add_blank_page(width=100, height=100)
    buf = io.BytesIO()
    blank.write(buf)
    assert "no extractable text" in extract_bytes("synthetic.pdf", buf.getvalue())[1]


def test_corrupt_pdf_is_safe():
    text, status = extract_bytes("private-name.pdf", b"not a pdf PRIVATE_DATA")
    assert not text and status.startswith("extraction failed")
    assert "PRIVATE_DATA" not in status and "private-name" not in status


def test_real_worker_deadline(monkeypatch):
    monkeypatch.setattr("qq_knowledge.extract.EXTRACTION_TIMEOUT", 0.001)
    assert extract_bytes("synthetic.docx", b"bad")[1] == "extraction timeout"


@pytest.mark.parametrize("encoding", ["utf-8-sig", "utf-16", "gb18030"])
def test_text_encodings(encoding):
    assert extract_bytes("synthetic.txt", "合成配置 timeout".encode(encoding)) == (
        "合成配置 timeout",
        "ok",
    )


def test_truncation_is_reported():
    text, status = extract_bytes("synthetic.txt", b"a" * (MAX_TEXT_CHARS + 1))
    assert len(text) == MAX_TEXT_CHARS and status == "text truncated"
