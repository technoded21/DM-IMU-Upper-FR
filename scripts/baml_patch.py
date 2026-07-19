"""Small fixed-size and local-size helpers for WPF BAML resources."""

from __future__ import annotations


def padded_utf8(old: str, new: str) -> tuple[bytes, bytes]:
    old_bytes = old.encode("utf-8")
    new_bytes = new.encode("utf-8")
    if len(new_bytes) > len(old_bytes):
        raise ValueError(
            f"Translation too long: {old!r} ({len(old_bytes)}) -> "
            f"{new!r} ({len(new_bytes)})"
        )
    return old_bytes, new_bytes + b" " * (len(old_bytes) - len(new_bytes))


def replace_equal_size(data: bytes, old: str, new: str) -> tuple[bytes, int]:
    old_bytes, replacement = padded_utf8(old, new)
    count = data.count(old_bytes)
    return data.replace(old_bytes, replacement), count


def replace_baml_string(data: bytes, old: str, new: str) -> bytes:
    """Replace one BAML property string while updating its local sizes."""
    old_bytes = old.encode("utf-8")
    new_bytes = new.encode("utf-8")
    positions = []
    start = 0
    while True:
        pos = data.find(old_bytes, start)
        if pos < 0:
            break
        # PropertyWithConverter-like record used by the MainWindow values:
        # 0x24, record-size, attribute-id(2), string-size, string, converter-id(2)
        if pos >= 5 and data[pos - 5] == 0x24 and data[pos - 1] == len(old_bytes):
            positions.append(pos)
        start = pos + 1
    if len(positions) != 1:
        raise ValueError(
            f"Expected one BAML occurrence of {old!r}, found {len(positions)}"
        )

    pos = positions[0]
    size_pos = pos - 4
    length_pos = pos - 1
    delta = len(new_bytes) - len(old_bytes)
    record_size = data[size_pos] + delta
    if not (0 <= record_size < 128 and len(new_bytes) < 128):
        raise ValueError("BAML patch expects one-byte sizes")

    return (
        data[:size_pos]
        + bytes([record_size])
        + data[size_pos + 1 : length_pos]
        + bytes([len(new_bytes)])
        + new_bytes
        + data[pos + len(old_bytes) :]
    )
