#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the QCM6125-BUILDER authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Find and render DEX call sites for one target method."""

from __future__ import annotations

import argparse
import struct
import sys
import zipfile
from pathlib import Path

try:
    from .extract_dex_api import DexFormatError, iter_dex_inputs, normalize_class_name
    from .inspect_dex_code import CodeReader, instruction_width, payload_width, render_instruction
except ImportError:  # Direct execution.
    from extract_dex_api import DexFormatError, iter_dex_inputs, normalize_class_name
    from inspect_dex_code import CodeReader, instruction_width, payload_width, render_instruction


INVOKE_OPCODES = set(range(0x6E, 0x73)) | set(range(0x74, 0x79))


def iter_class_bodies(reader: CodeReader):
    count, table = reader._u32(0x60), reader._u32(0x64)
    for class_position in range(count):
        values = struct.unpack_from("<8I", reader.data, table + class_position * 32)
        descriptor, class_data = reader.types[values[0]], values[6]
        if class_data:
            yield descriptor, reader._read_method_bodies(class_data)


def decode_body(reader: CodeReader, instructions: tuple[int, ...]):
    decoded = []
    cursor = 0
    while cursor < len(instructions):
        rendered, width = render_instruction(reader, instructions, cursor)
        decoded.append((cursor, rendered, width))
        cursor += width
    return decoded


def find_callers(path: Path, target_class: str, target_method: str, context: int) -> str:
    target_descriptor = normalize_class_name(target_class)
    sections = []
    for entry_name, data in iter_dex_inputs(path):
        reader = CodeReader(data, entry_name)
        target_indexes = {
            index
            for index, (class_idx, _, name) in enumerate(reader.method_ids)
            if reader.types[class_idx] == target_descriptor and name == target_method
        }
        if not target_indexes:
            continue
        for _, bodies in iter_class_bodies(reader):
            for body in bodies:
                decoded = decode_body(reader, body.instructions)
                for position, (offset, _, width) in enumerate(decoded):
                    opcode = body.instructions[offset] & 0xFF
                    if opcode not in INVOKE_OPCODES or width < 2:
                        continue
                    if body.instructions[offset + 1] not in target_indexes:
                        continue
                    start, end = max(0, position - context), min(len(decoded), position + context + 1)
                    lines = [f"dex: {entry_name}", f"caller: {reader.method_label(body.method_index)}"]
                    for item_position in range(start, end):
                        item_offset, rendered, _ = decoded[item_position]
                        marker = ">" if item_position == position else " "
                        lines.append(f"{marker} {item_offset:04x}: {rendered}")
                    sections.append("\n".join(lines))
    if not sections:
        raise DexFormatError(f"no callers of {target_descriptor}.{target_method} in {path}")
    return "\n\n".join(sections)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("artifact", type=Path)
    parser.add_argument("target_class")
    parser.add_argument("target_method")
    parser.add_argument("--context", type=int, default=8)
    args = parser.parse_args(argv)
    if args.context < 0:
        parser.error("--context must be non-negative")
    try:
        print(find_callers(args.artifact, args.target_class, args.target_method, args.context))
    except (OSError, IndexError, struct.error, zipfile.BadZipFile, DexFormatError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
