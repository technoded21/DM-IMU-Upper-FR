#!/usr/bin/env python3
"""Extract files from a .NET 6+ single-file bundle.

This small extractor follows the bundle manifest layout used by the official
Microsoft.NET.HostModel implementation. It is intentionally read-only with
respect to the input executable.
"""

from __future__ import annotations

import argparse
import struct
import zlib
from dataclasses import dataclass
from pathlib import Path


BUNDLE_MARKER = bytes.fromhex(
    "8b1202b96a612038727b930214d7a03213f5b9e6efae3318ee3b2dce24b36aae"
)

FILE_TYPES = {
    0: "Unknown",
    1: "Assembly",
    2: "NativeBinary",
    3: "DepsJson",
    4: "RuntimeConfigJson",
    5: "Symbols",
}


@dataclass(frozen=True)
class Entry:
    offset: int
    size: int
    compressed_size: int
    file_type: int
    relative_path: str


class Reader:
    def __init__(self, data: bytes, offset: int = 0) -> None:
        self.data = data
        self.offset = offset

    def unpack(self, fmt: str):
        result = struct.unpack_from(fmt, self.data, self.offset)
        self.offset += struct.calcsize(fmt)
        return result[0] if len(result) == 1 else result

    def read_7bit_int(self) -> int:
        value = 0
        shift = 0
        while shift < 35:
            byte = self.unpack("<B")
            value |= (byte & 0x7F) << shift
            if not byte & 0x80:
                return value
            shift += 7
        raise ValueError("Invalid 7-bit encoded integer")

    def read_string(self) -> str:
        length = self.read_7bit_int()
        raw = self.data[self.offset : self.offset + length]
        if len(raw) != length:
            raise ValueError("Truncated bundle string")
        self.offset += length
        return raw.decode("utf-8")


def parse_bundle(data: bytes) -> tuple[int, int, str, list[Entry]]:
    marker_offset = data.find(BUNDLE_MARKER)
    if marker_offset < 8:
        raise ValueError(".NET single-file bundle marker not found")

    manifest_offset = struct.unpack_from("<Q", data, marker_offset - 8)[0]
    reader = Reader(data, manifest_offset)
    major, minor, file_count = reader.unpack("<IIi")
    bundle_id = reader.read_string()

    if major >= 2:
        reader.unpack("<qqqqQ")  # deps/runtimeconfig locations and flags

    entries: list[Entry] = []
    for _ in range(file_count):
        offset = reader.unpack("<q")
        size = reader.unpack("<q")
        compressed_size = reader.unpack("<q") if major >= 6 else 0
        file_type = reader.unpack("<B")
        relative_path = reader.read_string()
        entries.append(Entry(offset, size, compressed_size, file_type, relative_path))

    return major, minor, bundle_id, entries


def safe_destination(root: Path, relative_path: str) -> Path:
    candidate = (root / relative_path.replace("\\", "/")).resolve()
    root = root.resolve()
    if root not in candidate.parents and candidate != root:
        raise ValueError(f"Unsafe bundle path: {relative_path!r}")
    return candidate


def extract(input_path: Path, output_dir: Path) -> None:
    data = input_path.read_bytes()
    major, minor, bundle_id, entries = parse_bundle(data)
    print(f"Bundle {major}.{minor} id={bundle_id} files={len(entries)}")

    for entry in entries:
        stored_size = entry.compressed_size or entry.size
        payload = data[entry.offset : entry.offset + stored_size]
        if len(payload) != stored_size:
            raise ValueError(f"Truncated payload: {entry.relative_path}")
        if entry.compressed_size:
            payload = zlib.decompress(payload)
        if len(payload) != entry.size:
            raise ValueError(
                f"Size mismatch for {entry.relative_path}: {len(payload)} != {entry.size}"
            )

        destination = safe_destination(output_dir, entry.relative_path)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(payload)
        kind = FILE_TYPES.get(entry.file_type, f"Type{entry.file_type}")
        print(
            f"{kind:17} {entry.size:10d} bytes  "
            f"compressed={entry.compressed_size:10d}  {entry.relative_path}"
        )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    extract(args.input, args.output)


if __name__ == "__main__":
    main()
