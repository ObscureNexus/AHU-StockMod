#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the QCM6125-BUILDER authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Read the relevant fields from an APK binary AndroidManifest.xml."""

from __future__ import annotations

import argparse
import json
import struct
import sys
import zipfile
from dataclasses import asdict, dataclass
from pathlib import Path


RES_STRING_POOL_TYPE = 0x0001
RES_XML_TYPE = 0x0003
RES_XML_START_ELEMENT_TYPE = 0x0102
UTF8_FLAG = 0x00000100
NO_INDEX = 0xFFFFFFFF


class BinaryXmlError(ValueError):
    pass


def u16(data: bytes, offset: int) -> int:
    try:
        return struct.unpack_from("<H", data, offset)[0]
    except struct.error as exc:
        raise BinaryXmlError("truncated binary XML") from exc


def u32(data: bytes, offset: int) -> int:
    try:
        return struct.unpack_from("<I", data, offset)[0]
    except struct.error as exc:
        raise BinaryXmlError("truncated binary XML") from exc


def read_length8(data: bytes, offset: int) -> tuple[int, int]:
    first = data[offset]
    if first & 0x80:
        return ((first & 0x7F) << 8) | data[offset + 1], offset + 2
    return first, offset + 1


def read_length16(data: bytes, offset: int) -> tuple[int, int]:
    first = u16(data, offset)
    if first & 0x8000:
        return ((first & 0x7FFF) << 16) | u16(data, offset + 2), offset + 4
    return first, offset + 2


def read_string_pool(data: bytes, offset: int) -> tuple[list[str], int]:
    if u16(data, offset) != RES_STRING_POOL_TYPE:
        raise BinaryXmlError("missing binary XML string pool")
    header_size, chunk_size = u16(data, offset + 2), u32(data, offset + 4)
    string_count = u32(data, offset + 8)
    flags, strings_start = u32(data, offset + 16), u32(data, offset + 20)
    offsets_start = offset + header_size
    strings = []
    for index in range(string_count):
        cursor = offset + strings_start + u32(data, offsets_start + index * 4)
        if flags & UTF8_FLAG:
            _, cursor = read_length8(data, cursor)
            byte_count, cursor = read_length8(data, cursor)
            value = data[cursor:cursor + byte_count].decode("utf-8", errors="replace")
        else:
            char_count, cursor = read_length16(data, cursor)
            value = data[cursor:cursor + char_count * 2].decode("utf-16le", errors="replace")
        strings.append(value)
    return strings, chunk_size


def typed_value(strings: list[str], data_type: int, value: int):
    if data_type == 0x00:
        return None
    if data_type == 0x03:
        return strings[value]
    if data_type == 0x10:
        return value if value < 0x80000000 else value - 0x100000000
    if data_type == 0x11:
        return f"0x{value:x}"
    if data_type == 0x12:
        return value != 0
    if data_type == 0x01:
        return f"@0x{value:08x}"
    if data_type == 0x02:
        return f"?0x{value:08x}"
    return f"type=0x{data_type:02x}:0x{value:08x}"


@dataclass(frozen=True)
class Element:
    name: str
    attributes: dict[str, object]


def parse_elements(data: bytes) -> list[Element]:
    if len(data) < 8 or u16(data, 0) != RES_XML_TYPE:
        raise BinaryXmlError("not an Android binary XML document")
    root_header, root_size = u16(data, 2), u32(data, 4)
    cursor, limit = root_header, min(root_size, len(data))
    strings: list[str] | None = None
    elements = []
    while cursor + 8 <= limit:
        chunk_type, header_size, chunk_size = u16(data, cursor), u16(data, cursor + 2), u32(data, cursor + 4)
        if chunk_size < header_size or chunk_size < 8 or cursor + chunk_size > limit:
            raise BinaryXmlError(f"invalid chunk at 0x{cursor:x}")
        if chunk_type == RES_STRING_POOL_TYPE:
            strings, _ = read_string_pool(data, cursor)
        elif chunk_type == RES_XML_START_ELEMENT_TYPE:
            if strings is None:
                raise BinaryXmlError("element encountered before string pool")
            extension = cursor + header_size
            name_index = u32(data, extension + 4)
            attribute_start = u16(data, extension + 8)
            attribute_size = u16(data, extension + 10)
            attribute_count = u16(data, extension + 12)
            if attribute_size < 20:
                raise BinaryXmlError("invalid attribute size")
            attributes = {}
            attribute_cursor = extension + attribute_start
            for attribute_index in range(attribute_count):
                item = attribute_cursor + attribute_index * attribute_size
                attr_name_index = u32(data, item + 4)
                raw_index = u32(data, item + 8)
                data_type = data[item + 15]
                value = u32(data, item + 16)
                attr_name = strings[attr_name_index]
                attributes[attr_name] = strings[raw_index] if raw_index != NO_INDEX else typed_value(strings, data_type, value)
            elements.append(Element(strings[name_index], attributes))
        cursor += chunk_size
    if strings is None:
        raise BinaryXmlError("binary XML contains no string pool")
    return elements


def first(elements: list[Element], name: str) -> Element | None:
    return next((element for element in elements if element.name == name), None)


def summarize(elements: list[Element]) -> dict[str, object]:
    manifest = first(elements, "manifest")
    if manifest is None:
        raise BinaryXmlError("manifest element missing")
    sdk = first(elements, "uses-sdk")
    application = first(elements, "application")
    permissions = [
        element.attributes.get("name")
        for element in elements
        if element.name == "uses-permission" and element.attributes.get("name")
    ]
    libraries = [
        {
            "name": element.attributes.get("name"),
            "required": element.attributes.get("required", True),
        }
        for element in elements
        if element.name == "uses-library"
    ]
    activities = [
        {
            "name": element.attributes.get("name"),
            "exported": element.attributes.get("exported"),
            "permission": element.attributes.get("permission"),
        }
        for element in elements
        if element.name in {"activity", "activity-alias"}
    ]
    return {
        "package": manifest.attributes.get("package"),
        "shared_user_id": manifest.attributes.get("sharedUserId"),
        "version_code": manifest.attributes.get("versionCode"),
        "version_name": manifest.attributes.get("versionName"),
        "compile_sdk": manifest.attributes.get("compileSdkVersion"),
        "min_sdk": None if sdk is None else sdk.attributes.get("minSdkVersion"),
        "target_sdk": None if sdk is None else sdk.attributes.get("targetSdkVersion"),
        "max_sdk": None if sdk is None else sdk.attributes.get("maxSdkVersion"),
        "uses_non_sdk_api": False if application is None else application.attributes.get("usesNonSdkApi", False),
        "application_permission": None if application is None else application.attributes.get("permission"),
        "permissions": sorted(permissions),
        "uses_libraries": libraries,
        "activities": activities,
    }


def inspect_apk(path: Path) -> dict[str, object]:
    with zipfile.ZipFile(path) as archive:
        return summarize(parse_elements(archive.read("AndroidManifest.xml")))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("apks", nargs="+", type=Path)
    args = parser.parse_args(argv)
    try:
        result = {path.name: inspect_apk(path) for path in args.apks}
    except (OSError, KeyError, IndexError, zipfile.BadZipFile, BinaryXmlError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
