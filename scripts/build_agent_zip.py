"""Create the Windows Agent ZIP with UTF-8 names and POSIX separators."""

from __future__ import annotations

import argparse
import os
import zipfile
from pathlib import Path, PurePosixPath

UTF8_FLAG = 0x800
FIXED_TIME = (1980, 1, 1, 0, 0, 0)


def _entries(folder: Path):
    root = folder.resolve()
    for path in sorted(root.rglob("*"), key=lambda item: item.as_posix().casefold()):
        if path.is_symlink():
            raise ValueError("agent bundle contains a symbolic link")
        if path.is_dir():
            continue
        if not path.is_file():
            raise ValueError("agent bundle contains an unsupported file type")
        relative = path.relative_to(root).as_posix()
        pure = PurePosixPath(relative)
        if (
            not relative
            or pure.is_absolute()
            or ".." in pure.parts
            or "\\" in relative
            or ":" in relative
        ):
            raise ValueError("agent bundle contains an unsafe path")
        yield path, relative


def create_agent_zip(folder: Path, output: Path) -> None:
    root = folder.resolve()
    destination = output.resolve()
    if destination == root or root in destination.parents:
        raise ValueError("output ZIP must be outside the Agent bundle directory")
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_name(destination.name + ".tmp")
    if temporary.exists():
        temporary.unlink()
    try:
        with zipfile.ZipFile(
            temporary,
            mode="w",
            compression=zipfile.ZIP_DEFLATED,
            compresslevel=9,
            strict_timestamps=False,
        ) as archive:
            for source, relative in _entries(root):
                info = zipfile.ZipInfo(relative, date_time=FIXED_TIME)
                info.compress_type = zipfile.ZIP_DEFLATED
                info.create_system = 0
                info.external_attr = (0o100644 & 0xFFFF) << 16
                info.flag_bits |= UTF8_FLAG
                with source.open("rb") as stream:
                    archive.writestr(info, stream.read(), compress_type=zipfile.ZIP_DEFLATED)
        with zipfile.ZipFile(temporary) as archive:
            bad = archive.testzip()
            if bad is not None:
                raise ValueError(f"ZIP CRC check failed: {bad}")
            for info in archive.infolist():
                non_ascii = any(ord(character) > 127 for character in info.filename)
                if "\\" in info.filename or (non_ascii and not info.flag_bits & UTF8_FLAG):
                    raise ValueError("ZIP entry lacks UTF-8 marker or uses backslashes")
        os.replace(temporary, destination)
    except BaseException:
        try:
            temporary.unlink()
        except FileNotFoundError:
            pass
        raise


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    create_agent_zip(args.folder, args.output)
    print("Agent ZIP created with UTF-8 names and POSIX separators")


if __name__ == "__main__":
    main()
