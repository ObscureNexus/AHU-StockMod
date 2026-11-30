#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the QCM6125-BUILDER authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Extract a class method surface from DEX files or multi-DEX APK/JAR files.

The tool is intentionally dependency-free and read-only. It is used to recover
the exact HCT framework contract from privately held stock artifacts without
copying those artifacts into this repository.
"""

from __future__ import annotations

import argparse
import json
import struct
import sys
import zipfile
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable


NO_INDEX = 0xFFFFFFFF


class DexFormatError(ValueError):
    pass


def read_uleb128(data: bytes, offset: int) -> tuple[int, int]:
    value = 0
    for shift in range(0, 35, 7):
        if offset >= len(data):
            raise DexFormatError("truncated ULEB128")
        byte = data[offset]
        offset += 1
        value |= (byte & 0x7F) << shift
        if not byte & 0x80:
            return value, offset
    raise DexFormatError("ULEB128 exceeds 5 bytes")


def descriptor_to_java(descriptor: str) -> str:
    arrays = 0
    while descriptor.startswith("["):
        arrays += 1
        descriptor = descriptor[1:]
    primitives = {
        "V": "void",
        "Z": "boolean",
        "B": "byte",
        "S": "short",
        "C": "char",
        "I": "int",
        "J": "long",
        "F": "float",
        "D": "double",
    }
    if descriptor in primitives:
        result = primitives[descriptor]
    elif descriptor.startswith("L") and descriptor.endswith(";"):
        result = descriptor[1:-1].replace("/", ".")
    else:
        result = descriptor
    return result + "[]" * arrays


def access_flag_names(flags: int) -> list[str]:
    mapping = (
        (0x1, "public"),
        (0x2, "private"),
        (0x4, "protected"),
        (0x8, "static"),
        (0x10, "final"),
        (0x20, "synchronized"),
        (0x40, "bridge"),
        (0x80, "varargs"),
        (0x100, "native"),
        (0x400, "abstract"),
        (0x800, "strictfp"),
        (0x1000, "synthetic"),
        (0x10000, "constructor"),
        (0x20000, "declared_synchronized"),
    )
    return [name for bit, name in mapping if flags & bit]


@dataclass(frozen=True)
class MethodApi:
    name: str
    return_type: str
    parameters: list[str]
    access_flags: list[str]
    direct: bool


@dataclass(frozen=True)
class ClassApi:
    descriptor: str
    java_name: str
    superclass: str | None
    access_flags: list[str]
    methods: list[MethodApi]
    dex_entry: str


class DexReader:
    def __init__(self, data: bytes, entry_name: str):
        if len(data) < 0x70 or not data.startswith(b"dex\n"):
            raise DexFormatError(f"{entry_name}: not a DEX file")
        self.data = data
        self.entry_name = entry_name
        self.strings = self._read_strings()
        self.types = self._read_types()
        self.protos = self._read_protos()
        self.method_ids = self._read_method_ids()
        self.defined_types = self._read_defined_types()

    def _u32(self, offset: int) -> int:
        try:
            return struct.unpack_from("<I", self.data, offset)[0]
        except struct.error as exc:
            raise DexFormatError(f"{self.entry_name}: truncated table") from exc

    def _read_strings(self) -> list[str]:
        count, table_offset = self._u32(0x38), self._u32(0x3C)
        result: list[str] = []
        for index in range(count):
            string_offset = self._u32(table_offset + index * 4)
            _, cursor = read_uleb128(self.data, string_offset)
            end = self.data.find(b"\0", cursor)
            if end < 0:
                raise DexFormatError(f"{self.entry_name}: unterminated string")
            result.append(self.data[cursor:end].decode("utf-8", errors="replace"))
        return result

    def _read_types(self) -> list[str]:
        count, table_offset = self._u32(0x40), self._u32(0x44)
        return [self.strings[self._u32(table_offset + index * 4)] for index in range(count)]

    def _read_protos(self) -> list[tuple[str, list[str]]]:
        count, table_offset = self._u32(0x48), self._u32(0x4C)
        result: list[tuple[str, list[str]]] = []
        for index in range(count):
            _, return_type_idx, params_offset = struct.unpack_from(
                "<III", self.data, table_offset + index * 12
            )
            parameters: list[str] = []
            if params_offset:
                parameter_count = self._u32(params_offset)
                for parameter_index in range(parameter_count):
                    type_idx = struct.unpack_from(
                        "<H", self.data, params_offset + 4 + parameter_index * 2
                    )[0]
                    parameters.append(self.types[type_idx])
            result.append((self.types[return_type_idx], parameters))
        return result

    def _read_method_ids(self) -> list[tuple[int, int, str]]:
        count, table_offset = self._u32(0x58), self._u32(0x5C)
        result: list[tuple[int, int, str]] = []
        for index in range(count):
            class_idx, proto_idx, name_idx = struct.unpack_from(
                "<HHI", self.data, table_offset + index * 8
            )
            result.append((class_idx, proto_idx, self.strings[name_idx]))
        return result

    def _read_defined_types(self) -> set[str]:
        count, table_offset = self._u32(0x60), self._u32(0x64)
        return {
            self.types[self._u32(table_offset + index * 32)]
            for index in range(count)
        }

    def find_class(self, descriptor: str) -> ClassApi | None:
        count, table_offset = self._u32(0x60), self._u32(0x64)
        for index in range(count):
            values = struct.unpack_from("<8I", self.data, table_offset + index * 32)
            class_idx, flags, superclass_idx, _, _, _, class_data_offset, _ = values
            if self.types[class_idx] != descriptor:
                continue
            superclass = None if superclass_idx == NO_INDEX else self.types[superclass_idx]
            methods = self._read_class_methods(class_data_offset)
            return ClassApi(
                descriptor=descriptor,
                java_name=descriptor_to_java(descriptor),
                superclass=None if superclass is None else descriptor_to_java(superclass),
                access_flags=access_flag_names(flags),
                methods=methods,
                dex_entry=self.entry_name,
            )
        return None

    def method_references(
        self, descriptor_prefix: str, excluded_types: set[str] | None = None
    ) -> set[tuple[str, str, str, tuple[str, ...]]]:
        references: set[tuple[str, str, str, tuple[str, ...]]] = set()
        excluded_types = excluded_types or set()
        for class_idx, proto_idx, name in self.method_ids:
            class_descriptor = self.types[class_idx]
            if not class_descriptor.startswith(descriptor_prefix) or class_descriptor in excluded_types:
                continue
            return_descriptor, parameter_descriptors = self.protos[proto_idx]
            references.add(
                (
                    descriptor_to_java(class_descriptor),
                    name,
                    descriptor_to_java(return_descriptor),
                    tuple(descriptor_to_java(item) for item in parameter_descriptors),
                )
            )
        return references

    def _read_class_methods(self, offset: int) -> list[MethodApi]:
        if not offset:
            return []
        static_fields, offset = read_uleb128(self.data, offset)
        instance_fields, offset = read_uleb128(self.data, offset)
        direct_methods, offset = read_uleb128(self.data, offset)
        virtual_methods, offset = read_uleb128(self.data, offset)
        for _ in range(static_fields + instance_fields):
            _, offset = read_uleb128(self.data, offset)
            _, offset = read_uleb128(self.data, offset)

        methods: list[MethodApi] = []
        for count, direct in ((direct_methods, True), (virtual_methods, False)):
            method_index = 0
            for _ in range(count):
                difference, offset = read_uleb128(self.data, offset)
                method_index += difference
                flags, offset = read_uleb128(self.data, offset)
                _, offset = read_uleb128(self.data, offset)
                _, proto_index, name = self.method_ids[method_index]
                return_descriptor, parameter_descriptors = self.protos[proto_index]
                methods.append(
                    MethodApi(
                        name=name,
                        return_type=descriptor_to_java(return_descriptor),
                        parameters=[descriptor_to_java(item) for item in parameter_descriptors],
                        access_flags=access_flag_names(flags),
                        direct=direct,
                    )
                )
        return methods


def normalize_class_name(value: str) -> str:
    if value.startswith("L") and value.endswith(";"):
        return value
    return "L" + value.replace(".", "/") + ";"


def iter_dex_inputs(path: Path) -> Iterable[tuple[str, bytes]]:
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as archive:
            names = sorted(
                (name for name in archive.namelist() if name.startswith("classes") and name.endswith(".dex")),
                key=lambda name: (len(name), name),
            )
            if not names:
                raise DexFormatError(f"{path}: archive contains no classes*.dex")
            for name in names:
                yield name, archive.read(name)
        return
    yield path.name, path.read_bytes()


def extract_class_api(path: Path, class_name: str) -> ClassApi:
    descriptor = normalize_class_name(class_name)
    for entry_name, data in iter_dex_inputs(path):
        result = DexReader(data, entry_name).find_class(descriptor)
        if result is not None:
            return result
    raise DexFormatError(f"{descriptor} not found in {path}")


def render_text(api: ClassApi) -> str:
    lines = [
        f"class {api.java_name}",
        f"dex: {api.dex_entry}",
        f"superclass: {api.superclass or '-'}",
    ]
    for method in api.methods:
        flags = " ".join(method.access_flags)
        parameters = ", ".join(method.parameters)
        lines.append(f"{flags} {method.return_type} {method.name}({parameters})".strip())
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("artifact", type=Path, help="DEX, APK or JAR to inspect")
    parser.add_argument("class_name", help="Java name or DEX descriptor")
    parser.add_argument("--json", action="store_true", help="emit structured JSON")
    args = parser.parse_args(argv)
    try:
        api = extract_class_api(args.artifact, args.class_name)
    except (OSError, zipfile.BadZipFile, DexFormatError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(asdict(api), indent=2, sort_keys=True))
    else:
        print(render_text(api))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
