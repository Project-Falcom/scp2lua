"""Generic reader for Falcom FDK binary .tbl data tables (e.g. table/t_item.tbl)."""

from __future__ import annotations

import os
import re
import struct
from typing import Dict, List, Optional, Sequence, Tuple

from .pac_reader import read_pac_file

TABLE_HEADER_OFFSET = 8
TABLE_SECTION_COUNT_OFFSET = 4
TABLE_SECTION_SIZE = 0x50
TABLE_SECTION_NAME_CAP = 0x44

# Known FDK table row layouts: (section_name, id_fmt, id_offset, name_ptr_offset, subtitle_ptr_offset)
TABLE_SPECS: Dict[str, Tuple[str, str, str, int, int, Optional[int]]] = {
    "item": ("t_item.tbl", "ItemTableData", "<I", 0x00, 0xC8, None),
    "skill": ("t_skill.tbl", "SkillParam", "<H", 0x00, 0x98, None),
    "quest": ("t_quest.tbl", "QuestTitle", "<H", 0x00, 0x08, None),
    "chara_name": ("t_name.tbl", "NameTableData", "<H", 0x00, 0x08, None),
    "bgm": ("t_bgm.tbl", "BGMTableData", "<I", 0x00, 0x08, None),
    "se": ("t_se.tbl", "SETableData", "<I", 0x00, 0x08, None),
    "voice": ("t_voice.tbl", "VoiceTableData", "<I", 0x00, 0x08, 0x20),
}

# Locale directory suffix -> display tag in multi-locale exports
DEFAULT_TABLE_LOCALES: Tuple[Tuple[str, str], ...] = (
    ("sc", "ZH"),
    ("tc", "ZW"),
    ("kr", "KR"),
    ("en", "EN"),
)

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


def _clean_text(text: str) -> str:
    cleaned = _MARKUP_TAG_RE.sub("", text)
    cleaned = cleaned.replace("\r", " ").replace("\n", " ")
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def parse_table_entries(
    raw: bytes,
    section_name: str,
    id_fmt: str,
    id_offset: int,
    name_ptr_offset: int,
    subtitle_ptr_offset: Optional[int] = None,
) -> Dict[int, Tuple[str, str]]:
    """Extract {id: (name, subtitle)} from a binary .tbl section."""
    sections = parse_tbl_sections(raw)
    sec = sections.get(section_name)
    if sec is None:
        return {}
    rows_off, row_stride, row_count = sec
    min_req = max(id_offset + struct.calcsize(id_fmt), name_ptr_offset + 8)
    if subtitle_ptr_offset is not None:
        min_req = max(min_req, subtitle_ptr_offset + 8)
    if row_stride < min_req:
        return {}
    out: Dict[int, Tuple[str, str]] = {}
    for i in range(row_count):
        base = rows_off + i * row_stride
        if base + min_req > len(raw):
            break
        (row_id,) = struct.unpack_from(id_fmt, raw, base + id_offset)
        (name_off,) = struct.unpack_from("<Q", raw, base + name_ptr_offset)
        name = _clean_text(read_cstr(raw, name_off))
        sub = ""
        if subtitle_ptr_offset is not None:
            (sub_off,) = struct.unpack_from("<Q", raw, base + subtitle_ptr_offset)
            sub = _clean_text(read_cstr(raw, sub_off))
        if name or sub:
            out[int(row_id)] = (name, sub)
    return out


def parse_item_names(raw: bytes) -> Dict[int, str]:
    """Extract {item_id: display_name} from a t_item.tbl binary buffer."""
    _, sec_name, id_fmt, id_off, name_off, _ = TABLE_SPECS["item"]
    entries = parse_table_entries(raw, sec_name, id_fmt, id_off, name_off)
    return {k: v[0] for k, v in entries.items() if v[0]}


def _read_tbl_bytes(game_dir: str, rel_path: str) -> Optional[bytes]:
    """Read a .tbl file from game_dir, preferring loose files over PAC archives."""
    loose = os.path.join(game_dir, rel_path)
    if os.path.isfile(loose):
        try:
            with open(loose, "rb") as fh:
                return fh.read()
        except OSError:
            pass
    try:
        return read_pac_file(game_dir, rel_path)
    except (FileNotFoundError, KeyError, OSError, ValueError):
        return None


def _table_entry_candidates(script_prefix: str, filename: str = "t_item.tbl") -> List[str]:
    """Derive likely .tbl entry paths inside PACs for a script prefix."""
    m = re.match(r"^script_([a-z0-9]+)/?$", script_prefix.strip().lower())
    cands: List[str] = []
    if m:
        lang_tag = m.group(1)
        cands.append(f"table_{lang_tag}/{filename}")
    cands.append(f"table/{filename}")
    for suffix, _ in DEFAULT_TABLE_LOCALES:
        cand = f"table_{suffix}/{filename}"
        if cand not in cands:
            cands.append(cand)
    return cands


def load_item_names_from_game_dir(
    game_dir: Optional[str],
    script_prefix: str = "script_sc/",
) -> Dict[int, str]:
    """Load {item_id: display_name} from t_item.tbl inside game_dir (or return {} if unavailable)."""
    if not game_dir or not os.path.isdir(game_dir):
        return {}
    for rel in _table_entry_candidates(script_prefix, "t_item.tbl"):
        raw = _read_tbl_bytes(game_dir, rel)
        if raw is not None:
            names = parse_item_names(raw)
            if names:
                return names
    return {}


def format_multilocale_label(
    by_tag: Dict[str, str],
    tag_order: Sequence[str] = ("ZH", "ZW", "KR", "EN"),
    *,
    dedupe_identical: bool = False,
) -> str:
    """Format per-locale names as `ZH: ... | ZW: ... | KR: ...`."""
    ordered = [(tag, by_tag[tag]) for tag in tag_order if tag in by_tag and by_tag[tag]]
    if not ordered:
        return ""
    if dedupe_identical:
        unique_vals = {v for _, v in ordered}
        if len(unique_vals) == 1:
            return ordered[0][1]
    return " | ".join(f"{tag}: {val}" for tag, val in ordered)


def load_multilocale_tables_from_game_dir(
    game_dir: Optional[str],
    table_keys: Sequence[str] = ("item", "skill", "quest", "chara_name", "bgm", "se", "voice"),
    locales: Sequence[Tuple[str, str]] = DEFAULT_TABLE_LOCALES,
) -> Tuple[Dict[str, Dict[int, Dict[str, Tuple[str, str]]]], List[str]]:
    """Load selected FDK tables across all present locale PACs/folders in game_dir.

    Returns (tables, detected_tags), where:
      tables[table_key][row_id][locale_tag] = (name, subtitle)
      detected_tags = list of locale display tags (e.g. ["ZH", "ZW", "KR"]) actually found.
    """
    result: Dict[str, Dict[int, Dict[str, Tuple[str, str]]]] = {k: {} for k in table_keys}
    if not game_dir or not os.path.isdir(game_dir):
        return result, []

    detected_tags: List[str] = []
    for suffix, tag in locales:
        found_any_for_locale = False
        for tkey in table_keys:
            if tkey not in TABLE_SPECS:
                continue
            filename, sec_name, id_fmt, id_off, name_off, sub_off = TABLE_SPECS[tkey]
            raw = _read_tbl_bytes(game_dir, f"table_{suffix}/{filename}")
            if raw is None:
                continue
            entries = parse_table_entries(raw, sec_name, id_fmt, id_off, name_off, sub_off)
            if not entries:
                continue
            found_any_for_locale = True
            tmap = result[tkey]
            for rid, pair in entries.items():
                tmap.setdefault(rid, {})[tag] = pair
        if found_any_for_locale:
            detected_tags.append(tag)

    # Fallback: single unprefixed table/ directory when no table_<lang>/ archives exist
    if not detected_tags:
        found_plain = False
        for tkey in table_keys:
            if tkey not in TABLE_SPECS:
                continue
            filename, sec_name, id_fmt, id_off, name_off, sub_off = TABLE_SPECS[tkey]
            raw = _read_tbl_bytes(game_dir, f"table/{filename}")
            if raw is None:
                continue
            entries = parse_table_entries(raw, sec_name, id_fmt, id_off, name_off, sub_off)
            if not entries:
                continue
            found_plain = True
            tmap = result[tkey]
            for rid, pair in entries.items():
                tmap.setdefault(rid, {})["DEFAULT"] = pair
        if found_plain:
            detected_tags.append("DEFAULT")

    return result, detected_tags
