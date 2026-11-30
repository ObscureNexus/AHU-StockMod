# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the QCM6125-BUILDER authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path, PurePosixPath
import re
import zipfile


SECTION_RE = re.compile(
    r"^={40,}\n"
    r"\[(?P<index>\d+)/(?P<total>\d+)\] (?P<name>[^\n]+)\n"
    r"Originalgr(?:ö|\u00f6)ße: (?P<size>\d+) Bytes\n"
    r"={40,}\n",
    re.MULTILINE,
)


@dataclass(frozen=True)
class Section:
    index: int
    total: int
    name: str
    declared_size: int
    content: str


def safe_relative_path(name: str) -> PurePosixPath:
    """Return a normalized archive path or reject unsafe/ambiguous names."""
    if "\\" in name or "\x00" in name:
        raise ValueError(f"unsafe path syntax: {name!r}")
    path = PurePosixPath(name)
    if path.is_absolute() or not path.parts or any(p in {"", ".", ".."} for p in path.parts):
        raise ValueError(f"unsafe relative path: {name!r}")
    return path


def parse_consolidated(path: Path) -> dict[str, Section]:
    """Parse the user's consolidated report without guessing section boundaries."""
    text = path.read_text(encoding="utf-8")
    matches = list(SECTION_RE.finditer(text))
    if not matches:
        raise ValueError("no consolidated diagnostic sections found")

    sections: dict[str, Section] = {}
    for pos, match in enumerate(matches):
        name = match.group("name")
        safe_relative_path(name)
        if name in sections:
            raise ValueError(f"duplicate section: {name}")
        declared_size = int(match.group("size"))
        end = matches[pos + 1].start() if pos + 1 < len(matches) else len(text)
        candidate = text[match.end():end]
        if declared_size == 0 and candidate.strip().startswith("[LEERE DATEI"):
            candidate = ""
        raw = candidate.encode("utf-8")
        if len(raw) < declared_size:
            raise ValueError(f"section {name} is truncated: {len(raw)} < {declared_size}")
        content_raw = raw[:declared_size]
        trailer = raw[declared_size:]
        if trailer.strip(b"\r\n \t"):
            raise ValueError(f"unexpected data after declared payload in {name}")
        try:
            content = content_raw.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ValueError(f"section {name} is not UTF-8 text") from exc
        sections[name] = Section(
            index=int(match.group("index")),
            total=int(match.group("total")),
            name=name,
            declared_size=declared_size,
            content=content,
        )
    return sections


def read_source(path: Path, section: str | None = None) -> tuple[str, str]:
    """Read a plain file or a named section from a ZIP/consolidated report."""
    if section:
        safe_relative_path(section)
        if zipfile.is_zipfile(path):
            with zipfile.ZipFile(path) as archive:
                names: set[str] = set()
                for info in archive.infolist():
                    if info.is_dir():
                        continue
                    safe_relative_path(info.filename)
                    if info.filename in names:
                        raise ValueError(f"duplicate ZIP entry: {info.filename}")
                    names.add(info.filename)
                if section not in names:
                    raise ValueError(f"missing ZIP entry: {section}")
                try:
                    content = archive.read(section).decode("utf-8")
                except UnicodeDecodeError as exc:
                    raise ValueError(f"ZIP entry {section} is not UTF-8 text") from exc
                return content, f"{path.name}::{section}"
        sections = parse_consolidated(path)
        try:
            return sections[section].content, f"{path.name}::{section}"
        except KeyError as exc:
            raise ValueError(f"missing section: {section}") from exc
    return path.read_text(encoding="utf-8"), str(path)
