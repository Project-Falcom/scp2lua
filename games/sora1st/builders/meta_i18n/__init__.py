"""Curated bilingual (zh-CN / en) documentation data for sora1st script commands.

Each batch module exposes:
- COMMANDS: dict[str, dict] mapping full_name -> {
    "zh": str,
    "en": str,
    "p": dict[str, tuple[str, str]],   # param_name -> (zh_desc, en_desc)
    "v": tuple[str, str],              # optional variadic_doc (zh, en)
    "r": tuple[str, str],              # optional return_doc (zh, en)
  }
- ALIASES (optional): dict[str, str] mapping alias_full_name -> canonical_full_name
  (or dict[str, tuple[str, dict[str, tuple[str, str]]]] if param overrides are needed).
"""

from __future__ import annotations

from typing import Any, Dict, Tuple


def expand_aliases(
    commands: Dict[str, Dict[str, Any]],
    aliases: Dict[str, Any],
) -> Dict[str, Dict[str, Any]]:
    """Expand alias definitions into full bilingual command doc entries."""
    out = dict(commands)
    for alias_name, spec in aliases.items():
        if isinstance(spec, tuple):
            target, param_overrides = spec
        else:
            target, param_overrides = spec, None
        base = out[target]
        entry: Dict[str, Any] = {
            "zh": f"同 {target}。{base['zh']}",
            "en": f"Alias of {target}. {base['en']}",
            "p": dict(base.get("p", {})),
        }
        if param_overrides:
            entry["p"].update(param_overrides)
        if "v" in base:
            entry["v"] = base["v"]
        if "r" in base:
            entry["r"] = base["r"]
        out[alias_name] = entry
    return out


def cmd(
    zh: str,
    en: str,
    p: Dict[str, Tuple[str, str]] | None = None,
    *,
    v: Tuple[str, str] | None = None,
    r: Tuple[str, str] | None = None,
) -> Dict[str, Any]:
    """Build a compact bilingual command documentation entry."""
    entry: Dict[str, Any] = {"zh": zh, "en": en, "p": p or {}}
    if v is not None:
        entry["v"] = v
    if r is not None:
        entry["r"] = r
    return entry
