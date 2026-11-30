#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the QCM6125-BUILDER authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Inspect selected DEX method bodies without external decompiler dependencies.

This is deliberately a narrow, read-only inspector.  It resolves the symbolic
references needed for framework compatibility work while retaining raw register
and branch operands for instructions that do not need higher-level rendering.
"""

from __future__ import annotations

import argparse
import struct
import sys
import zipfile
from dataclasses import dataclass
from pathlib import Path

try:
    from .extract_dex_api import (
        DexFormatError,
        DexReader,
        access_flag_names,
        descriptor_to_java,
        iter_dex_inputs,
        normalize_class_name,
        read_uleb128,
    )
except ImportError:  # Direct execution: python3 tools/inspect_dex_code.py ...
    from extract_dex_api import (
        DexFormatError,
        DexReader,
        access_flag_names,
        descriptor_to_java,
        iter_dex_inputs,
        normalize_class_name,
        read_uleb128,
    )


OPCODE_NAMES = {
    0x00: "nop", 0x01: "move", 0x02: "move/from16", 0x03: "move/16",
    0x04: "move-wide", 0x05: "move-wide/from16", 0x06: "move-wide/16",
    0x07: "move-object", 0x08: "move-object/from16", 0x09: "move-object/16",
    0x0A: "move-result", 0x0B: "move-result-wide", 0x0C: "move-result-object",
    0x0D: "move-exception", 0x0E: "return-void", 0x0F: "return",
    0x10: "return-wide", 0x11: "return-object", 0x12: "const/4",
    0x13: "const/16", 0x14: "const", 0x15: "const/high16",
    0x16: "const-wide/16", 0x17: "const-wide/32", 0x18: "const-wide",
    0x19: "const-wide/high16", 0x1A: "const-string", 0x1B: "const-string/jumbo",
    0x1C: "const-class", 0x1D: "monitor-enter", 0x1E: "monitor-exit",
    0x1F: "check-cast", 0x20: "instance-of", 0x21: "array-length",
    0x22: "new-instance", 0x23: "new-array", 0x24: "filled-new-array",
    0x25: "filled-new-array/range", 0x26: "fill-array-data", 0x27: "throw",
    0x28: "goto", 0x29: "goto/16", 0x2A: "goto/32",
    0x2B: "packed-switch", 0x2C: "sparse-switch",
    0x2D: "cmpl-float", 0x2E: "cmpg-float", 0x2F: "cmpl-double",
    0x30: "cmpg-double", 0x31: "cmp-long", 0x32: "if-eq", 0x33: "if-ne",
    0x34: "if-lt", 0x35: "if-ge", 0x36: "if-gt", 0x37: "if-le",
    0x38: "if-eqz", 0x39: "if-nez", 0x3A: "if-ltz", 0x3B: "if-gez",
    0x3C: "if-gtz", 0x3D: "if-lez",
}

for base, names in (
    (0x44, ("aget", "aget-wide", "aget-object", "aget-boolean", "aget-byte", "aget-char", "aget-short",
            "aput", "aput-wide", "aput-object", "aput-boolean", "aput-byte", "aput-char", "aput-short")),
    (0x52, ("iget", "iget-wide", "iget-object", "iget-boolean", "iget-byte", "iget-char", "iget-short",
            "iput", "iput-wide", "iput-object", "iput-boolean", "iput-byte", "iput-char", "iput-short")),
    (0x60, ("sget", "sget-wide", "sget-object", "sget-boolean", "sget-byte", "sget-char", "sget-short",
            "sput", "sput-wide", "sput-object", "sput-boolean", "sput-byte", "sput-char", "sput-short")),
    (0x6E, ("invoke-virtual", "invoke-super", "invoke-direct", "invoke-static", "invoke-interface")),
    (0x74, ("invoke-virtual/range", "invoke-super/range", "invoke-direct/range", "invoke-static/range", "invoke-interface/range")),
):
    OPCODE_NAMES.update({base + index: name for index, name in enumerate(names)})

UNARY_NAMES = (
    "neg-int", "not-int", "neg-long", "not-long", "neg-float", "neg-double",
    "int-to-long", "int-to-float", "int-to-double", "long-to-int", "long-to-float",
    "long-to-double", "float-to-int", "float-to-long", "float-to-double",
    "double-to-int", "double-to-long", "double-to-float", "int-to-byte", "int-to-char", "int-to-short",
)
OPCODE_NAMES.update({0x7B + index: name for index, name in enumerate(UNARY_NAMES)})

BINARY_NAMES = (
    "add-int", "sub-int", "mul-int", "div-int", "rem-int", "and-int", "or-int", "xor-int", "shl-int", "shr-int", "ushr-int",
    "add-long", "sub-long", "mul-long", "div-long", "rem-long", "and-long", "or-long", "xor-long", "shl-long", "shr-long", "ushr-long",
    "add-float", "sub-float", "mul-float", "div-float", "rem-float",
    "add-double", "sub-double", "mul-double", "div-double", "rem-double",
)
OPCODE_NAMES.update({0x90 + index: name for index, name in enumerate(BINARY_NAMES)})
OPCODE_NAMES.update({0xB0 + index: name + "/2addr" for index, name in enumerate(BINARY_NAMES)})
LIT16_NAMES = ("add-int/lit16", "rsub-int", "mul-int/lit16", "div-int/lit16", "rem-int/lit16", "and-int/lit16", "or-int/lit16", "xor-int/lit16")
LIT8_NAMES = ("add-int/lit8", "rsub-int/lit8", "mul-int/lit8", "div-int/lit8", "rem-int/lit8", "and-int/lit8", "or-int/lit8", "xor-int/lit8", "shl-int/lit8", "shr-int/lit8", "ushr-int/lit8")
OPCODE_NAMES.update({0xD0 + index: name for index, name in enumerate(LIT16_NAMES)})
OPCODE_NAMES.update({0xD8 + index: name for index, name in enumerate(LIT8_NAMES)})
OPCODE_NAMES.update({0xFA: "invoke-polymorphic", 0xFB: "invoke-polymorphic/range", 0xFC: "invoke-custom", 0xFD: "invoke-custom/range", 0xFE: "const-method-handle", 0xFF: "const-method-type"})


def instruction_width(opcode: int) -> int:
    if opcode == 0x18:
        return 5
    if opcode in {0xFA, 0xFB}:
        return 4
    if opcode in {0x03, 0x06, 0x09, 0x14, 0x17, 0x1B, 0x24, 0x25, 0x26, 0x2A, 0x2B, 0x2C, 0xFC, 0xFD} or 0x6E <= opcode <= 0x72 or 0x74 <= opcode <= 0x78:
        return 3
    if opcode in {0x02, 0x05, 0x08, 0x13, 0x15, 0x16, 0x19, 0x1A, 0x1C, 0x1F, 0x20, 0x22, 0x23, 0x29, 0xFE, 0xFF}:
        return 2
    if 0x2D <= opcode <= 0x3D or 0x44 <= opcode <= 0x6D or 0x90 <= opcode <= 0xAF or 0xD0 <= opcode <= 0xE2:
        return 2
    return 1


def signed(value: int, bits: int) -> int:
    sign = 1 << (bits - 1)
    return (value ^ sign) - sign


@dataclass(frozen=True)
class MethodBody:
    method_index: int
    access_flags: int
    code_offset: int
    registers: int
    incoming: int
    outgoing: int
    instructions: tuple[int, ...]


class CodeReader(DexReader):
    def __init__(self, data: bytes, entry_name: str):
        super().__init__(data, entry_name)
        self.fields = self._read_fields()

    def _read_fields(self) -> list[tuple[int, int, str]]:
        count, table_offset = self._u32(0x50), self._u32(0x54)
        result = []
        for index in range(count):
            class_idx, type_idx, name_idx = struct.unpack_from("<HHI", self.data, table_offset + index * 8)
            result.append((class_idx, type_idx, self.strings[name_idx]))
        return result

    def class_method_bodies(self, descriptor: str) -> list[MethodBody]:
        count, table_offset = self._u32(0x60), self._u32(0x64)
        for index in range(count):
            values = struct.unpack_from("<8I", self.data, table_offset + index * 32)
            class_idx, class_data_offset = values[0], values[6]
            if self.types[class_idx] == descriptor:
                return self._read_method_bodies(class_data_offset)
        return []

    def _read_method_bodies(self, offset: int) -> list[MethodBody]:
        if not offset:
            return []
        static_fields, offset = read_uleb128(self.data, offset)
        instance_fields, offset = read_uleb128(self.data, offset)
        direct_methods, offset = read_uleb128(self.data, offset)
        virtual_methods, offset = read_uleb128(self.data, offset)
        for _ in range(static_fields + instance_fields):
            _, offset = read_uleb128(self.data, offset)
            _, offset = read_uleb128(self.data, offset)

        bodies = []
        for method_count in (direct_methods, virtual_methods):
            method_index = 0
            for _ in range(method_count):
                difference, offset = read_uleb128(self.data, offset)
                method_index += difference
                flags, offset = read_uleb128(self.data, offset)
                code_offset, offset = read_uleb128(self.data, offset)
                if code_offset:
                    registers, incoming, outgoing, _, _, size = struct.unpack_from("<HHHHII", self.data, code_offset)
                    insns_offset = code_offset + 16
                    instructions = struct.unpack_from(f"<{size}H", self.data, insns_offset)
                else:
                    registers = incoming = outgoing = 0
                    instructions = ()
                bodies.append(MethodBody(method_index, flags, code_offset, registers, incoming, outgoing, tuple(instructions)))
        return bodies

    def method_label(self, index: int) -> str:
        class_idx, proto_idx, name = self.method_ids[index]
        return_type, parameters = self.protos[proto_idx]
        params = ", ".join(descriptor_to_java(value) for value in parameters)
        return f"{descriptor_to_java(self.types[class_idx])}.{name}({params}):{descriptor_to_java(return_type)}"

    def field_label(self, index: int) -> str:
        class_idx, type_idx, name = self.fields[index]
        return f"{descriptor_to_java(self.types[class_idx])}.{name}:{descriptor_to_java(self.types[type_idx])}"


def payload_width(units: tuple[int, ...], cursor: int) -> int | None:
    ident = units[cursor]
    if ident == 0x0100:
        if cursor + 1 >= len(units):
            raise DexFormatError("truncated packed-switch payload")
        return 4 + 2 * units[cursor + 1]
    if ident == 0x0200:
        if cursor + 1 >= len(units):
            raise DexFormatError("truncated sparse-switch payload")
        return 2 + 4 * units[cursor + 1]
    if ident == 0x0300:
        if cursor + 3 >= len(units):
            raise DexFormatError("truncated fill-array payload")
        element_width = units[cursor + 1]
        size = units[cursor + 2] | units[cursor + 3] << 16
        return 4 + (element_width * size + 1) // 2
    return None


def render_instruction(reader: CodeReader, units: tuple[int, ...], cursor: int) -> tuple[str, int]:
    first = units[cursor]
    opcode = first & 0xFF
    if opcode == 0:
        width = payload_width(units, cursor)
        if width is not None:
            return f"payload 0x{first:04x} ({width} code units)", width
    name = OPCODE_NAMES.get(opcode, f"op_{opcode:02x}")
    width = instruction_width(opcode)
    raw = units[cursor:cursor + width]
    aa = first >> 8

    if opcode == 0x1A:
        return f'{name} v{aa}, {reader.strings[raw[1]]!r}', width
    if opcode == 0x1B:
        index = raw[1] | raw[2] << 16
        return f'{name} v{aa}, {reader.strings[index]!r}', width
    if opcode in {0x1C, 0x1F, 0x22}:
        return f"{name} v{aa}, {descriptor_to_java(reader.types[raw[1]])}", width
    if opcode in {0x20, 0x23}:
        a, b = (first >> 8) & 0xF, first >> 12
        return f"{name} v{a}, v{b}, {descriptor_to_java(reader.types[raw[1]])}", width
    if 0x52 <= opcode <= 0x5F:
        a, b = (first >> 8) & 0xF, first >> 12
        return f"{name} v{a}, v{b}, {reader.field_label(raw[1])}", width
    if 0x60 <= opcode <= 0x6D:
        return f"{name} v{aa}, {reader.field_label(raw[1])}", width
    if 0x6E <= opcode <= 0x72:
        count, g = first >> 12, (first >> 8) & 0xF
        packed = raw[2]
        registers = [packed & 0xF, (packed >> 4) & 0xF, (packed >> 8) & 0xF, (packed >> 12) & 0xF, g][:count]
        return f"{name} {{{', '.join('v' + str(value) for value in registers)}}}, {reader.method_label(raw[1])}", width
    if 0x74 <= opcode <= 0x78:
        count, first_register = aa, raw[2]
        registers = range(first_register, first_register + count)
        return f"{name} {{{', '.join('v' + str(value) for value in registers)}}}, {reader.method_label(raw[1])}", width
    if opcode == 0x12:
        return f"{name} v{(first >> 8) & 0xF}, {signed(first >> 12, 4)}", width
    if opcode in {0x13, 0x16}:
        return f"{name} v{aa}, {signed(raw[1], 16)}", width
    if opcode in {0x14, 0x17}:
        value = raw[1] | raw[2] << 16
        return f"{name} v{aa}, {signed(value, 32)}", width
    if opcode in {0x0A, 0x0B, 0x0C, 0x0D, 0x0F, 0x10, 0x11, 0x1D, 0x1E, 0x21, 0x27}:
        return f"{name} v{aa}", width
    if opcode in {0x01, 0x04, 0x07} or 0x7B <= opcode <= 0x8F or 0xB0 <= opcode <= 0xCF:
        return f"{name} v{(first >> 8) & 0xF}, v{first >> 12}", width
    if opcode in {0x02, 0x05, 0x08}:
        return f"{name} v{aa}, v{raw[1]}", width
    if opcode in {0x03, 0x06, 0x09}:
        return f"{name} v{raw[1]}, v{raw[2]}", width
    if 0x32 <= opcode <= 0x37:
        a, b = (first >> 8) & 0xF, first >> 12
        return f"{name} v{a}, v{b}, {cursor + signed(raw[1], 16):04x}", width
    if 0x38 <= opcode <= 0x3D:
        return f"{name} v{aa}, {cursor + signed(raw[1], 16):04x}", width
    if opcode == 0x28:
        return f"{name} {cursor + signed(aa, 8):04x}", width
    if opcode == 0x29:
        return f"{name} {cursor + signed(raw[1], 16):04x}", width
    if opcode == 0x2A:
        value = raw[1] | raw[2] << 16
        return f"{name} {cursor + signed(value, 32):04x}", width
    return f"{name} " + " ".join(f"0x{value:04x}" for value in raw), width


def render_body(reader: CodeReader, body: MethodBody) -> str:
    lines = [
        reader.method_label(body.method_index),
        f"  flags: {' '.join(access_flag_names(body.access_flags)) or '-'}",
        f"  registers: {body.registers}; incoming: {body.incoming}; outgoing: {body.outgoing}; code_offset: 0x{body.code_offset:x}",
    ]
    cursor = 0
    while cursor < len(body.instructions):
        rendered, width = render_instruction(reader, body.instructions, cursor)
        lines.append(f"  {cursor:04x}: {rendered}")
        cursor += width
    return "\n".join(lines)


def inspect(path: Path, class_name: str, method_name: str | None) -> str:
    descriptor = normalize_class_name(class_name)
    for entry_name, data in iter_dex_inputs(path):
        reader = CodeReader(data, entry_name)
        bodies = reader.class_method_bodies(descriptor)
        if not bodies:
            continue
        selected = [body for body in bodies if method_name is None or reader.method_ids[body.method_index][2] == method_name]
        if not selected:
            raise DexFormatError(f"{descriptor}.{method_name} not found in {path}")
        header = f"dex: {entry_name}\nclass: {descriptor_to_java(descriptor)}"
        return header + "\n\n" + "\n\n".join(render_body(reader, body) for body in selected)
    raise DexFormatError(f"{descriptor} not found in {path}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("artifact", type=Path, help="DEX, APK, or JAR to inspect")
    parser.add_argument("class_name", help="Java name or DEX descriptor")
    parser.add_argument("--method", help="only methods with this name")
    args = parser.parse_args(argv)
    try:
        print(inspect(args.artifact, args.class_name, args.method))
    except (OSError, IndexError, struct.error, zipfile.BadZipFile, DexFormatError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
