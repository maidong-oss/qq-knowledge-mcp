import hashlib
from pathlib import Path


def test_pinned_chinese_language_available_without_compiler_language_pack():
    root = Path(__file__).resolve().parents[1] / "packaging/windows"
    content = (root / "ChineseSimplified.isl").read_bytes()
    assert hashlib.sha256(content).hexdigest() == (
        "7d544b9bb1d142cfa11f2e5d3cc8abe2e55f8e066c5124e3772675aa236e1278"
    )
    assert 'MessagesFile: "ChineseSimplified.isl"' in (root / "installer.iss").read_text()
    assert (root / "INNO-LANGUAGE-LICENSE.txt").is_file()
