"""Generic reader for Falcom FDK binary .tbl data tables (e.g. table/t_item.tbl)."""

from __future__ import annotations

import os
import re
import struct
from typing import Dict, List, Optional, Tuple

from .pac_reader import read_pac_file

TABLE_HEADER_OFFSET = 8
TABLE_SECTION_COUNT_OFFSET = 4
TABLE_SECTION_SIZE = 0x50
TABLE_SECTION_NAME_CAP = 0x44

# ItemTableData row layout
ITEM_ROW_ID_OFFSET = 0x00
ITEM_ROW_NAME_PTR_OFFSET = 0xC8

_MARKUP_TAG_RE = re.compile(r"<[^>]+>")


def parse_tbl_sections(raw: bytes) -> Dict[str, Tuple[int, int, int]]:
    """Return mapping section_name -> (rows_offset, row_stride, row_count)."""
    if len(raw) < TABLE_HEADER_OFFSET:
        return {}
    (section_count,) = struct.unpack_from("<I", raw, TABLE_SECTION_COUNT_OFFSET)
    out: Dict[str, Tuple[int, int, int]] = {}
    pos = TABLE_HEADER_OFFSET
    for _ in range(section_count):
        if pos + TABLE_SECTION_SIZE > len(raw):
            break
        name_bytes = raw[pos : pos + TABLE_SECTION_NAME_CAP]
        nul = name_bytes.find(b"\x00")
        name = (name_bytes[:nul] if nul >= 0 else name_bytes).decode("ascii", errors="replace")
        rows_off, row_stride, row_count = struct.unpack_from("<III", raw, pos + TABLE_SECTION_NAME_CAP)
        out[name] = (rows_off, row_stride, row_count)
        pos += TABLE_SECTION_SIZE
    return out


def read_cstr(raw: bytes, offset: int) -> str:
    """Read a NUL-terminated UTF-8 string from raw[offset:]."""
    if offset <= 0 or offset >= len(raw):
        return ""
    end = raw.find(b"\x00", offset)
    if end < 0:
        end = len(raw)
    return raw[offset:end].decode("utf-8", errors="replace")


def parse_item_names(raw: bytes) -> Dict[int, str]:
    """Extract {item_id: display_name} from a t_item.tbl binary buffer."""
    sections = parse_tbl_sections(raw)
    sec = sections.get("ItemTableData")
    if sec is None:
        return {}
    rows_off, row_stride, row_count = sec
    if row_stride < ITEM_ROW_NAME_PTR_OFFSET + 8:
        return {}
    out: Dict[int, str] = {}
    for i in range(row_count):
        base = rows_off + i * row_stride
        if base + ITEM_ROW_NAME_PTR_OFFSET + 8 > len(raw):
            break
        (item_id,) = struct.unpack_from("<I", raw, base + ITEM_ROW_ID_OFFSET)
        (name_off,) = struct.unpack_from("<Q", raw, base + ITEM_ROW_NAME_PTR_OFFSET)
        name = read_cstr(raw, name_off).strip()
        if name:
            clean = _MARKUP_TAG_RE.sub("", name).replace("\r", " ").replace("\n", " ").strip()
            if clean:
                out[item_id] = clean
    return out


def _table_entry_candidates(script_prefix: str) -> List[str]:
    """Derive likely t_item.tbl entry paths inside PACs for a script prefix."""
    m = re.match(r"^script_([a-z0-9]+)/?$", script_prefix.strip().lower())
    cands: List[str] = []
    if m:
        lang_tag = m.group(1)
        cands.append(f"table_{lang_tag}/t_item.tbl")
    cands.append("table/t_item.tbl")
    for fallback in ("table_sc/t_item.tbl", "table_tc/t_item.tbl", "table_kr/t_item.tbl", "table_en/t_item.tbl"):
        if fallback not in cands:
            cands.append(fallback)
    return cands


def load_item_names_from_game_dir(
    game_dir: Optional[str],
    script_prefix: str = "script_sc/",
) -> Dict[int, str]:
    """Load {item_id: display_name} from t_item.tbl inside game_dir (or return {} if unavailable)."""
    if not game_dir or not os.path.isdir(game_dir):
        return {}
    for rel in _table_entry_candidates(script_prefix):
        # First check loose file
        loose = os.path.join(game_dir, rel)
        if os.path.isfile(loose):
            try:
                with open(loose, "rb") as fh:
                    names = parse_item_names(fh.read())
                if names:
                    return names
            except OSError:
                pass
        # Then check PAC archives (read_pac_file searches pac/ and subdirectories)
        try:
            raw = read_pac_file(game_dir, rel)
            names = parse_item_names(raw)
            if names:
                return names
        except (FileNotFoundError, KeyError, OSError, ValueError):
            continue
    return {}
