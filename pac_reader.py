"""Self-contained FPAC (.pac) archive reader.

Zero external dependencies: parses both standard 16-byte and 32-byte large
FPAC entry tables directly using Python stdlib `struct`.
"""

from __future__ import annotations

from dataclasses import dataclass
import glob
import os
import struct
from typing import BinaryIO, Iterator, List, Optional, Tuple


FPAC_MAGIC = b"FPAC"
HEADER_FMT = "<4sIII"
HEADER_SIZE = 0x10
FLAG_LARGE_ENTRIES = 0x1
ENTRY_FMT = "<IIII"          # hash(u32), nameOffset(u32), size(u32), offset(u32)
ENTRY_SIZE = 0x10
ENTRY_LARGE_FMT = "<I4xQQQ"  # hash(u32), pad(4), nameOffset(u64), size(u64), offset(u64)
ENTRY_LARGE_SIZE = 0x20


class PacFormatError(ValueError):
    """Raised when a .pac archive header or entry table is malformed."""


@dataclass(frozen=True)
class PacEntry:
    hash: int
    name: str
    size: int
    data_offset: int


def read_pac_directory(fh: BinaryIO) -> List[PacEntry]:
    """Read and parse the FPAC header, entry table, and string table from an open binary file."""
    fh.seek(0)
    hdr_bytes = fh.read(HEADER_SIZE)
    if len(hdr_bytes) < HEADER_SIZE:
        raise PacFormatError("PAC file too short for header")
    magic, entry_count, dir_size, flags = struct.unpack(HEADER_FMT, hdr_bytes)
    if magic != FPAC_MAGIC:
        raise PacFormatError(f"Invalid PAC magic: {magic!r}")
    if dir_size < HEADER_SIZE:
        raise PacFormatError(f"Invalid PAC directory size: {dir_size}")

    fh.seek(0)
    buf = fh.read(dir_size)
    if len(buf) < dir_size:
        raise PacFormatError(f"Truncated PAC directory ({len(buf)} < {dir_size})")

    is_large = (flags & FLAG_LARGE_ENTRIES) != 0
    rec_fmt = ENTRY_LARGE_FMT if is_large else ENTRY_FMT
    rec_size = ENTRY_LARGE_SIZE if is_large else ENTRY_SIZE
    table_end = HEADER_SIZE + entry_count * rec_size
    if table_end > dir_size:
        raise PacFormatError(f"PAC entry table exceeds directory size ({table_end} > {dir_size})")

    entries: List[PacEntry] = []
    pos = HEADER_SIZE
    for _ in range(entry_count):
        ehash, name_off, esize, eoffset = struct.unpack_from(rec_fmt, buf, pos)
        pos += rec_size
        if name_off >= dir_size:
            raise PacFormatError(f"PAC nameOffset out of bounds: {name_off} >= {dir_size}")
        nul = buf.find(b"\x00", name_off)
        if nul < 0:
            nul = dir_size
        name = buf[name_off:nul].decode("utf-8", errors="replace")
        entries.append(PacEntry(hash=ehash, name=name, size=esize, data_offset=eoffset))
    return entries


def find_pac_files(game_dir: str) -> List[str]:
    """Return sorted list of .pac archive paths under `<game_dir>/pac/`."""
    return sorted(glob.glob(os.path.join(game_dir, "pac", "**", "*.pac"), recursive=True))


def iter_pac_entries(
    game_dir: str,
    prefix: str = "script_sc/",
    suffix: str = ".dat",
) -> Iterator[Tuple[str, bytes]]:
    """Yield `(normalized_rel_path, raw_bytes)` for matching files across all game .pac archives."""
    prefix_l = prefix.lower()
    suffix_l = suffix.lower()
    seen = set()
    for pf in find_pac_files(game_dir):
        with open(pf, "rb") as fh:
            for entry in read_pac_directory(fh):
                low = entry.name.lower()
                if low.startswith(prefix_l) and low.endswith(suffix_l) and low not in seen:
                    seen.add(low)
                    fh.seek(entry.data_offset)
                    yield (low, fh.read(entry.size))


def read_pac_file(game_dir: str, rel_path: str) -> Optional[bytes]:
    """Read a single file by relative path (case-insensitive) from `<game_dir>/pac/**/*.pac`."""
    target = rel_path.lower()
    for pf in find_pac_files(game_dir):
        with open(pf, "rb") as fh:
            for entry in read_pac_directory(fh):
                if entry.name.lower() == target:
                    fh.seek(entry.data_offset)
                    return fh.read(entry.size)
    return None
