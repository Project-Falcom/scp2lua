"""Generates sora_runtime.lua, per-locale sora.meta.lua (LuaLS ---@meta), and .luarc.json."""

from __future__ import annotations

import json
import os
from typing import Any, Dict, List, Optional, Sequence, Tuple

from .command_registry import CommandEntry, CommandRegistry
from .game_profile import BASE_LOCALE, CommandSignature, EnumSpec, GameProfile, LocaleBundle
from .lua_codegen import escape_lua_string
from .tbl_reader import format_multilocale_label, load_multilocale_tables_from_game_dir


DEFAULT_EN_UI: Dict[str, str] = {
    "wrapper_label": "SCP",
    "wrapper_meta_fmt": "SCP: `{wrapper}` (`sora.cmd({group}, {command})`)",
    "raw_meta_fmt": "Command: `sora.cmd({group}, {command})`",
    "default_label": "default",
    "default_fmt": " (default {value})",
    "varout_label": "varout",
    "varout_fmt": " (varout)",
    "chara_table_doc": "Special character ID constants",
    "id_table_doc": "Multi-locale read-only name-to-ID lookup tables (item / skill / quest / chara / bgm)",
    "group_table_fmt": "CommandGroup {gid} ({count} commands)",
}

DEFAULT_BUILTINS_EN: List[Dict[str, Any]] = [
    {
        "name": "sora.cmd",
        "doc": "Invoke a raw script command by group and command ID.",
        "params": [
            ("group", "integer", "Command group ID"),
            ("command", "integer", "Command index within group"),
            ("...", "integer|number|string|SoraRef", "Raw command arguments"),
        ],
        "return": ("integer|number|string|nil", ""),
        "signature": "function sora.cmd(group, command, ...) end",
    },
    {
        "name": "sora.call",
        "doc": "Call a function in another script (Opcode::CallScript).",
        "params": [
            ("script_name", "string", "Target script name (empty string for current script)"),
            ("func_name", "string", "Target function name"),
            ("...", "integer|number|string|SoraRef", "Call arguments"),
        ],
        "return": ("integer|number|string|nil", ""),
        "signature": "function sora.call(script_name, func_name, ...) end",
    },
    {
        "name": "sora.goto_script",
        "doc": "Tail-jump to a function in another script, replacing the active thread (Opcode::GotoScript).",
        "params": [
            ("script_name", "string", "Target script name"),
            ("func_name", "string", "Target function name"),
            ("...", "integer|number|string|SoraRef", "Call arguments"),
        ],
        "return": None,
        "signature": "function sora.goto_script(script_name, func_name, ...) end",
    },
    {
        "name": "sora.ref",
        "doc": "Create a varout reference box holding an initial value.",
        "generic": "T",
        "params": [("initial", "T", "Initial value")],
        "return": ("SoraRef<T>", ""),
        "signature": "function sora.ref(initial) end",
    },
    {
        "name": "sora.field_ref",
        "doc": "Create a varout reference proxy bound to a table field (typically globals).",
        "params": [
            ("tbl", "table", "Target table"),
            ("key", "string", "Field name"),
        ],
        "return": ("SoraRef<any>", ""),
        "signature": "function sora.field_ref(tbl, key) end",
    },
    {
        "name": "sora.is_true",
        "doc": "Evaluate #scp truthiness (strings are false; floats truncate to int; non-zero ints are true).",
        "params": [("v", "any", "Value to test")],
        "return": ("boolean", ""),
        "signature": "function sora.is_true(v) end",
    },
    {
        "name": "sora.b2i",
        "doc": "Convert a Lua boolean to #scp integer (1 or 0).",
        "params": [("v", "boolean", "Boolean value")],
        "return": ("integer", ""),
        "signature": "function sora.b2i(v) end",
    },
    {
        "name": "sora.div",
        "doc": "Perform #scp division (truncating int division when both operands are integers, float otherwise).",
        "params": [
            ("a", "number", "Dividend"),
            ("b", "number", "Divisor"),
        ],
        "return": ("number", ""),
        "signature": "function sora.div(a, b) end",
    },
    {
        "name": "sora.mod",
        "doc": "Perform 30-bit signed #scp remainder (truncating toward zero).",
        "params": [
            ("a", "number", "Dividend"),
            ("b", "number", "Divisor"),
        ],
        "return": ("integer", ""),
        "signature": "function sora.mod(a, b) end",
    },
    {
        "name": "sora.land",
        "doc": "Eager #scp logical AND returning 0 or 1.",
        "params": [("a", "any", "Left operand"), ("b", "any", "Right operand")],
        "return": ("integer", ""),
        "signature": "function sora.land(a, b) end",
    },
    {
        "name": "sora.lor",
        "doc": "Eager #scp logical OR returning 0 or 1.",
        "params": [("a", "any", "Left operand"), ("b", "any", "Right operand")],
        "return": ("integer", ""),
        "signature": "function sora.lor(a, b) end",
    },
    {
        "name": "sora.lnot",
        "doc": "#scp logical NOT returning 0 or 1.",
        "params": [("a", "any", "Operand")],
        "return": ("integer", ""),
        "signature": "function sora.lnot(a) end",
    },
    {
        "name": "sora.band",
        "doc": "30-bit signed #scp bitwise AND.",
        "params": [("a", "number", "Left operand"), ("b", "number", "Right operand")],
        "return": ("integer", ""),
        "signature": "function sora.band(a, b) end",
    },
    {
        "name": "sora.bor",
        "doc": "30-bit signed #scp bitwise OR.",
        "params": [("a", "number", "Left operand"), ("b", "number", "Right operand")],
        "return": ("integer", ""),
        "signature": "function sora.bor(a, b) end",
    },
    {
        "name": "sora.bnot",
        "doc": "30-bit signed #scp bitwise NOT.",
        "params": [("a", "number", "Operand")],
        "return": ("integer", ""),
        "signature": "function sora.bnot(a) end",
    },
    {
        "name": "sora.task.spawn",
        "doc": "Spawn a Lua closure on a target character or manager script thread slot.",
        "params": [
            ("chara_id", "sora.chara|integer", "Target actor ID (or sora.chara.NONE for manager slots)"),
            ("slot", "integer", "Thread slot (0-4 for actor threads, 0xF0-0xFA for manager threads)"),
            ("fn", "fun(...: any)", "Closure to run on the target thread"),
            ("...", "any", "Arguments forwarded directly to fn"),
        ],
        "return": ("SoraTaskHandle", "ABA-safe handle for waiting, polling, or stopping the spawned task"),
        "signature": "function sora.task.spawn(chara_id, slot, fn, ...) end",
    },
    {
        "name": "sora.task.all",
        "doc": "Spawn multiple closures on distinct target thread slots in parallel and wait for all to finish.",
        "params": [
            ("specs", "table[]", "Array of { chara_id, slot, fn, ... } task descriptors (max 16)"),
        ],
        "return": ("boolean", "True if every spawned task completed normally"),
        "signature": "function sora.task.all(specs) end",
    },
    {
        "name": "sora.task.on_end",
        "doc": "Register a synchronous LIFO cleanup closure executed when the current script thread ends or is stopped.",
        "params": [
            ("fn", "fun()", "Non-yielding cleanup closure (max 16 per thread)"),
        ],
        "return": ("SoraEndHookHandle", "Handle whose :cancel() suppresses the cleanup hook"),
        "signature": "function sora.task.on_end(fn) end",
    },
    {
        "name": "sora.task.run_as",
        "doc": "Execute a closure synchronously (yield-safe) with the current thread owner temporarily switched to chara_id.",
        "params": [
            ("chara_id", "sora.chara|integer", "Temporary owner actor ID (or sora.chara.NONE)"),
            ("fn", "fun(...: any): ...", "Closure to execute under the temporary owner"),
            ("...", "any", "Arguments forwarded to fn"),
        ],
        "return": ("...", "All return values produced by fn"),
        "signature": "function sora.task.run_as(chara_id, fn, ...) end",
    },
    {
        "name": "sora.task.async",
        "doc": "Run fn inside a paired sora.sys.begin_async(mode) / sora.sys.end_async() block, ensuring end_async on error.",
        "params": [
            ("mode", "sora.async_mode|integer", "Async execution mode"),
            ("fn", "fun(): ...", "Closure executed inside the async block"),
        ],
        "return": ("...", "All return values produced by fn"),
        "signature": "function sora.task.async(mode, fn) end",
    },
    {
        "name": "sora.task.event",
        "doc": "Run fn inside a paired sora.event.begin(mode) / sora.event.end_(mode) block, ensuring cleanup on error.",
        "params": [
            ("mode", "sora.event_mode|integer", "Event mode"),
            ("fn", "fun(): ...", "Closure executed while the event is active"),
        ],
        "return": ("...", "All return values produced by fn"),
        "signature": "function sora.task.event(mode, fn) end",
    },
]


def _lua_default_literal(d: Dict[str, Any], chara_id_to_name: Dict[int, str]) -> str:
    kind = d.get("kind")
    val = d.get("value")
    if kind == "int":
        iv = int(val)
        if iv in chara_id_to_name:
            return f"sora.chara.{chara_id_to_name[iv]}"
        return str(iv)
    if kind == "float":
        s = repr(float(val))
        if "." not in s and "e" not in s and "E" not in s:
            s += ".0"
        return s
    if kind == "string":
        return escape_lua_string(str(val))
    return "0"


def _meta_type_of_default(d: Dict[str, Any]) -> str:
    kind = d.get("kind")
    if kind == "int":
        return "integer"
    if kind == "float":
        return "number"
    if kind == "string":
        return "string"
    return "any"


def _get_ui_text(key: str, locale: Optional[LocaleBundle], fallback: Optional[LocaleBundle]) -> str:
    if locale is not None and key in locale.ui:
        return locale.ui[key]
    if fallback is not None and key in fallback.ui:
        return fallback.ui[key]
    return DEFAULT_EN_UI.get(key, key)


def _format_enum_val(val: int, is_flags: bool) -> str:
    if is_flags and val > 0:
        return f"0x{val:X}"
    return str(val)


def _format_enum_int(val: int, enum_name: str, enums: Optional[Dict[str, EnumSpec]]) -> Optional[str]:
    if not enums or enum_name not in enums:
        return None
    espec = enums[enum_name]
    if not espec.is_flags:
        m = espec.value_to_name.get(val)
        return f"sora.{enum_name}.{m}" if m is not None else None
    exact = espec.value_to_name.get(val)
    if exact is not None:
        return f"sora.{enum_name}.{exact}"
    if val <= 0:
        return None
    rem = val
    parts: List[str] = []
    for ev in espec.values:
        if ev.value > 0 and (ev.value & (ev.value - 1)) == 0 and (rem & ev.value) == ev.value:
            parts.append(f"sora.{enum_name}.{ev.name}")
            rem &= ~ev.value
    if parts and rem == 0:
        return " | ".join(parts)
    return None


def _append_doc_lines(lines: List[str], doc: str, meta_line: Optional[str] = None) -> None:
    """Emit LuaLS `---` doc lines, placing `meta_line` on its own paragraph after the summary."""
    doc_lines = doc.splitlines() if doc else []
    if doc_lines:
        lines.append(f"---{doc_lines[0]}" if doc_lines[0] else "---")
    if meta_line:
        if doc_lines:
            lines.append("---")
        lines.append(f"---{meta_line}")
    for dl in doc_lines[1:]:
        if not dl:
            lines.append("---")
        else:
            lines.append(f"--- {dl}")


def _lua_default_literal_with_enum(
    d: Dict[str, Any],
    chara_id_to_name: Dict[int, str],
    enum_name: Optional[str],
    enums: Optional[Dict[str, EnumSpec]],
) -> str:
    if d.get("kind") == "int":
        v = int(d["value"])
        if enum_name:
            if enum_name == "chara":
                if v in chara_id_to_name:
                    return f"sora.chara.{chara_id_to_name[v]}"
                return str(v)
            sym = _format_enum_int(v, enum_name, enums)
            if sym is not None:
                return sym
            espec = enums.get(enum_name) if enums else None
            if espec is not None and espec.is_flags and v > 0:
                return f"0x{v:X}"
            return str(v)
        if enums:
            return str(v)
    return _lua_default_literal(d, chara_id_to_name)


def _apply_enum_type(
    base_type: str,
    enum_name: Optional[str],
    table_alias: Optional[str] = None,
) -> str:
    parts = base_type.split("|")
    prefix: List[str] = []
    if enum_name:
        et = f"sora.{enum_name}"
        if et not in parts and et not in prefix:
            prefix.append(et)
        if enum_name == "chara":
            cn = "sora.chara_name_id"
            if cn not in parts and cn not in prefix:
                prefix.append(cn)
    if table_alias:
        ta = f"sora.{table_alias}"
        if ta not in parts and ta not in prefix:
            prefix.append(ta)
    return "|".join(prefix + parts) if prefix else base_type


def _lookup_enum_doc(
    enum_name: str,
    locale: Optional[LocaleBundle],
    fallback: Optional[LocaleBundle],
) -> Tuple[str, Dict[str, str]]:
    loc_e = locale.enums.get(enum_name, {}) if locale is not None else {}
    fb_e = fallback.enums.get(enum_name, {}) if fallback is not None else {}
    doc = str(loc_e.get("doc") or fb_e.get("doc") or "")
    vdocs: Dict[str, str] = {}
    for src in (fb_e.get("values", {}), loc_e.get("values", {})):
        if isinstance(src, dict):
            for k, v in src.items():
                if v:
                    vdocs[str(k)] = str(v)
    return doc, vdocs


def generate_sora_runtime_lua(
    registry: CommandRegistry,
    en_locale: Optional[LocaleBundle] = None,
    enums: Optional[Dict[str, EnumSpec]] = None,
) -> str:
    """Generate runnable Lua 5.4 runtime contract (sora_runtime.lua)."""
    profile: Optional[GameProfile] = registry.profile
    groups = profile.groups if profile is not None else registry.groups
    chara_constants = profile.chara_constants if profile is not None else []
    chara_id_to_name = profile.chara_id_to_name if profile is not None else {}

    lines: List[str] = [
        "-- Auto-generated by scp2lua/meta_gen.py",
        "-- Lua 5.4 runtime contract matching #scp Thread & Value semantics.",
        "",
        "local sora = {}",
        "",
        "local INT30_MASK = 0x3FFFFFFF",
        "local INT30_SIGN = 0x20000000",
        "local INT30_SPAN = 0x40000000",
        "",
        "local function to_int30(v)",
        "    if type(v) == 'boolean' then return v and 1 or 0 end",
        "    if type(v) ~= 'number' then return 0 end",
        "    local i = math.type(v) == 'integer' and v or (v >= 0 and math.floor(v) or math.ceil(v))",
        "    i = i & INT30_MASK",
        "    if (i & INT30_SIGN) ~= 0 then i = i - INT30_SPAN end",
        "    return i",
        "end",
        "",
        "function sora.b2i(v)",
        "    return v and 1 or 0",
        "end",
        "",
        "function sora.is_true(v)",
        "    if type(v) == 'boolean' then return v end",
        "    if type(v) ~= 'number' then return false end",
        "    return to_int30(v) ~= 0",
        "end",
        "",
        "function sora.lnot(v)",
        "    if type(v) == 'boolean' then return v and 0 or 1 end",
        "    if type(v) == 'number' and math.type(v) == 'integer' then",
        "        return to_int30(v) == 0 and 1 or 0",
        "    end",
        "    return v",
        "end",
        "",
        "local function land2(a, b)",
        "    local af = type(a) == 'number' and math.type(a) == 'float'",
        "    local bf = type(b) == 'number' and math.type(b) == 'float'",
        "    if af or bf then",
        "        local av = type(a) == 'number' and a or 0.0",
        "        local bv = type(b) == 'number' and b or 0.0",
        "        return (av ~= 0.0 and bv ~= 0.0) and 1 or 0",
        "    end",
        "    return (sora.is_true(a) and sora.is_true(b)) and 1 or 0",
        "end",
        "",
        "function sora.land(a, b, ...)",
        "    local res = land2(a, b)",
        "    for i = 1, select('#', ...) do",
        "        res = land2(res, select(i, ...))",
        "    end",
        "    return res",
        "end",
        "",
        "local function lor2(a, b)",
        "    local af = type(a) == 'number' and math.type(a) == 'float'",
        "    local bf = type(b) == 'number' and math.type(b) == 'float'",
        "    if af or bf then",
        "        local av = type(a) == 'number' and a or 0.0",
        "        local bv = type(b) == 'number' and b or 0.0",
        "        return (av ~= 0.0 or bv ~= 0.0) and 1 or 0",
        "    end",
        "    return (sora.is_true(a) or sora.is_true(b)) and 1 or 0",
        "end",
        "",
        "function sora.lor(a, b, ...)",
        "    local res = lor2(a, b)",
        "    for i = 1, select('#', ...) do",
        "        res = lor2(res, select(i, ...))",
        "    end",
        "    return res",
        "end",
        "",
        "function sora.div(a, b)",
        "    local af = type(a) == 'number' and math.type(a) == 'float'",
        "    local bf = type(b) == 'number' and math.type(b) == 'float'",
        "    if af or bf then",
        "        local av = type(a) == 'number' and a or 0.0",
        "        local bv = type(b) == 'number' and b or 0.0",
        "        return av / bv",
        "    end",
        "    local ai = to_int30(a)",
        "    local bi = to_int30(b)",
        "    local q = ai / bi",
        "    return to_int30(q >= 0 and math.floor(q) or math.ceil(q))",
        "end",
        "",
        "function sora.mod(a, b)",
        "    local ai = to_int30(a)",
        "    local bi = to_int30(b)",
        "    local q = ai / bi",
        "    local t = q >= 0 and math.floor(q) or math.ceil(q)",
        "    return to_int30(ai - t * bi)",
        "end",
        "",
        "function sora.band(a, b)",
        "    return to_int30(to_int30(a) & to_int30(b))",
        "end",
        "",
        "function sora.bor(a, b)",
        "    return to_int30(to_int30(a) | to_int30(b))",
        "end",
        "",
        "function sora.bnot(a)",
        "    return to_int30(~to_int30(a))",
        "end",
        "",
        "function sora.ref(initial)",
        "    return { v = initial, __sora_ref = true }",
        "end",
        "",
        "function sora.field_ref(tbl, key)",
        "    return setmetatable({ __sora_ref = true }, {",
        "        __index = function(_, k) if k == 'v' then return tbl[key] end end,",
        "        __newindex = function(_, k, val) if k == 'v' then tbl[key] = val end end,",
        "    })",
        "end",
        "",
        "-- Engine / test harness overrides these three hooks:",
        "function sora.cmd(group, command, ...)",
        "    error(string.format('sora.cmd(%d, %d) hook not installed', group, command))",
        "end",
        "",
        "function sora.call(script_name, func_name, ...)",
        "    error(string.format('sora.call(%s, %s) hook not installed', tostring(script_name), tostring(func_name)))",
        "end",
        "",
        "function sora.goto_script(script_name, func_name, ...)",
        "    error(string.format('sora.goto_script(%s, %s) hook not installed', tostring(script_name), tostring(func_name)))",
        "end",
        "",
        "sora.task = {}",
        "",
        "function sora.task.spawn(chara_id, slot, fn, ...)",
        "    error('sora.task.spawn hook not installed')",
        "end",
        "",
        "function sora.task.on_end(fn)",
        "    error('sora.task.on_end hook not installed')",
        "end",
        "",
        "function sora.task.run_as(chara_id, fn, ...)",
        "    error('sora.task.run_as hook not installed')",
        "end",
        "",
        "function sora.task._validate_batch(specs)",
        "    error('sora.task._validate_batch hook not installed')",
        "end",
        "",
        "function sora.task.all(specs)",
        "    sora.task._validate_batch(specs)",
        "    local handles = {}",
        "    local count = #specs",
        "    for i = 1, count do",
        "        local spec = specs[i]",
        "        local ok, res = pcall(sora.task.spawn, table.unpack(spec, 1, #spec))",
        "        if not ok then",
        "            for j = 1, #handles do",
        "                handles[j]:stop()",
        "            end",
        "            error(res, 0)",
        "        end",
        "        handles[i] = res",
        "    end",
        "    local all_ok = true",
        "    for i = 1, count do",
        "        if not handles[i]:wait() then",
        "            all_ok = false",
        "        end",
        "    end",
        "    return all_ok",
        "end",
        "",
        "function sora.task.async(mode, fn)",
        "    if type(fn) ~= 'function' then",
        "        error('sora.task.async expects (mode, function)', 2)",
        "    end",
        "    sora.sys.begin_async(mode)",
        "    local results = table.pack(pcall(fn))",
        "    sora.sys.end_async()",
        "    if not results[1] then",
        "        error(results[2], 0)",
        "    end",
        "    return table.unpack(results, 2, results.n)",
        "end",
        "",
        "function sora.task.event(mode, fn)",
        "    if type(fn) ~= 'function' then",
        "        error('sora.task.event expects (mode, function)', 2)",
        "    end",
        "    sora.event.begin(mode)",
        "    local results = table.pack(pcall(fn))",
        "    sora.event.end_(mode)",
        "    if not results[1] then",
        "        error(results[2], 0)",
        "    end",
        "    return table.unpack(results, 2, results.n)",
        "end",
        "",
        "sora.chara = {",
    ]
    for cc in chara_constants:
        cdoc = en_locale.chara.get(cc.name, "") if en_locale is not None else ""
        if cdoc:
            lines.append(f"    {cc.name} = {cc.value}, -- {cdoc}")
        else:
            lines.append(f"    {cc.name} = {cc.value},")
    lines.append("}")
    lines.append("")

    lines.append("-- Multi-locale name-to-ID lookup tables (populated at runtime from runtime/id/*.lua if present)")
    lines.append("sora.id = {")
    lines.append("    item = {},")
    lines.append("    skill = {},")
    lines.append("    quest = {},")
    lines.append("    chara = {},")
    lines.append("    bgm = {},")
    lines.append("}")
    lines.append("")

    if enums:
        for ename in sorted(enums):
            espec = enums[ename]
            edoc, vdocs = _lookup_enum_doc(ename, en_locale, None)
            if edoc:
                lines.append(f"-- {edoc}")
            lines.append(f"sora.{ename} = {{")
            for ev in espec.values:
                vlit = _format_enum_val(ev.value, espec.is_flags)
                vdoc = vdocs.get(ev.name, "")
                if vdoc:
                    lines.append(f"    {ev.name} = {vlit}, -- {vdoc}")
                else:
                    lines.append(f"    {ev.name} = {vlit},")
            lines.append("}")
            lines.append("")

    for gid in sorted(groups):
        gname = groups[gid]
        lines.append(f"sora.{gname} = {{}}")
    lines.append("")

    # Always keep p0..pN inside sora_runtime.lua to guarantee zero shadowing of `sora` or Lua globals
    for e in registry.entries:
        if e.is_variadic or not e.arg_map:
            call_expr = f"sora.cmd({e.group}, {e.command}, ...)"
            if e.return_type == "bool":
                call_expr = f"sora.is_true({call_expr})"
            lines.append(f"function sora.{e.group_name}.{e.method}(...) return {call_expr} end")
            continue

        params = [f"p{i}" for i in range(e.param_count)]
        def_stmts: List[str] = []
        if e.defaults:
            first_def = e.param_count - len(e.defaults)
            for di, d in enumerate(e.defaults):
                pidx = first_def + di
                if 0 <= pidx < e.param_count:
                    lit = _lua_default_literal(d, chara_id_to_name)
                    def_stmts.append(f"if p{pidx} == nil then p{pidx} = {lit} end")

        fwd_args: List[str] = []
        for slot in e.arg_map:
            if slot.kind == "param":
                fwd_args.append(f"p{slot.value}")
            elif slot.kind == "int":
                fwd_args.append(str(int(slot.value)))
            elif slot.kind == "float":
                s = repr(float(slot.value))
                if "." not in s and "e" not in s and "E" not in s:
                    s += ".0"
                fwd_args.append(s)
            elif slot.kind == "string":
                fwd_args.append(escape_lua_string(str(slot.value)))
            else:
                fwd_args.append("0")

        call_parts = [str(e.group), str(e.command)] + fwd_args
        call_expr = f"sora.cmd({', '.join(call_parts)})"
        if e.return_type == "bool":
            call_expr = f"sora.is_true({call_expr})"
        if not def_stmts:
            lines.append(
                f"function sora.{e.group_name}.{e.method}({', '.join(params)}) return {call_expr} end"
            )
        else:
            lines.append(f"function sora.{e.group_name}.{e.method}({', '.join(params)})")
            for ds in def_stmts:
                lines.append(f"    {ds}")
            lines.append(f"    return {call_expr}")
            lines.append("end")

    lines.append("")
    lines.append("return sora")
    lines.append("")
    return "\n".join(lines)


def _lookup_cmd_doc(
    full_name: str,
    locale: Optional[LocaleBundle],
    fallback: Optional[LocaleBundle],
) -> Tuple[str, Dict[str, str], str, str]:
    loc_entry = locale.commands.get(full_name, {}) if locale is not None else {}
    fb_entry = fallback.commands.get(full_name, {}) if fallback is not None else {}
    doc = str(loc_entry.get("doc") or fb_entry.get("doc") or "")
    ret_doc = str(loc_entry.get("return_doc") or fb_entry.get("return_doc") or "")
    var_doc = str(loc_entry.get("variadic_doc") or fb_entry.get("variadic_doc") or "")
    pdocs: Dict[str, str] = {}
    for src in (fb_entry.get("params", {}), loc_entry.get("params", {})):
        if isinstance(src, dict):
            for k, v in src.items():
                if v:
                    pdocs[str(k)] = str(v)
    return doc, pdocs, ret_doc, var_doc


def _resolve_meta_return_type(entry: CommandEntry, sig: Optional[CommandSignature]) -> Optional[str]:
    if sig is not None and sig.return_type is not None:
        if sig.return_type == "void":
            return None
        return sig.return_type
    if entry.return_type == "bool":
        return "boolean"
    if entry.return_type == "int":
        return "integer"
    return "integer|number|string|nil"


def generate_sora_meta_lua(
    registry: CommandRegistry,
    signatures: Optional[Dict[str, CommandSignature]] = None,
    locale: Optional[LocaleBundle] = None,
    fallback_locale: Optional[LocaleBundle] = None,
    enums: Optional[Dict[str, EnumSpec]] = None,
) -> str:
    """Generate LuaLS (sumneko.lua) ---@meta declaration file for a specific locale."""
    profile: Optional[GameProfile] = registry.profile
    groups = profile.groups if profile is not None else registry.groups
    chara_constants = profile.chara_constants if profile is not None else []
    chara_id_to_name = profile.chara_id_to_name if profile is not None else {}
    game_label = profile.display_name if profile is not None else "scp2lua"
    lang_id = locale.lang if locale is not None else BASE_LOCALE
    enum_map = enums or {}

    wrapper_meta_fmt = _get_ui_text("wrapper_meta_fmt", locale, fallback_locale)
    raw_meta_fmt = _get_ui_text("raw_meta_fmt", locale, fallback_locale)
    default_label = _get_ui_text("default_label", locale, fallback_locale)
    default_fmt = (
        locale.ui.get("default_fmt")
        if (locale is not None and "default_fmt" in locale.ui)
        else (
            None
            if (locale is not None and "default_label" in locale.ui)
            else _get_ui_text("default_fmt", locale, fallback_locale)
        )
    )
    varout_label = _get_ui_text("varout_label", locale, fallback_locale)
    varout_fmt = (
        locale.ui.get("varout_fmt")
        if (locale is not None and "varout_fmt" in locale.ui)
        else (
            None
            if (locale is not None and "varout_label" in locale.ui)
            else _get_ui_text("varout_fmt", locale, fallback_locale)
        )
    )
    chara_table_doc = _get_ui_text("chara_table_doc", locale, fallback_locale)
    id_table_doc = _get_ui_text("id_table_doc", locale, fallback_locale)
    group_table_fmt = _get_ui_text("group_table_fmt", locale, fallback_locale)

    lines: List[str] = [
        "---@meta",
        f"-- Auto-generated by scp2lua/meta_gen.py for Lua Language Server ({game_label}, locale={lang_id}).",
        "",
        "---@class SoraRef<T>",
        "---@field v any",
        "",
        "---@class SoraTaskHandle",
        "local _SoraTaskHandle = {}",
        "---Wait until the spawned task finishes (yields caller coroutine).",
        "---@return boolean completed_normally True if the task finished without error/stop",
        "function _SoraTaskHandle:wait() end",
        "---Stop the spawned task if it is still running at its original generation.",
        "function _SoraTaskHandle:stop() end",
        "---Check whether the spawned task is still running at its original generation.",
        "---@return boolean",
        "function _SoraTaskHandle:is_running() end",
        "",
        "---@class SoraEndHookHandle",
        "local _SoraEndHookHandle = {}",
        "---Cancel this end-hook so it will not execute when the thread stops.",
        "---@return boolean canceled True if the hook was active and canceled",
        "function _SoraEndHookHandle:cancel() end",
        "",
        "---@class sora.task",
        "local _task = {}",
        "",
    ]

    by_group: Dict[int, List[CommandEntry]] = {gid: [] for gid in groups}
    for e in registry.entries:
        by_group.setdefault(e.group, []).append(e)

    for gid in sorted(groups):
        gname = groups[gid]
        lines.append(f"---@class sora.{gname}")
        lines.append(f"local _{gname} = {{}}")
        lines.append("")
        for e in by_group.get(gid, []):
            sig = signatures.get(e.full_name) if signatures else None
            doc, pdocs, ret_doc, var_doc = _lookup_cmd_doc(e.full_name, locale, fallback_locale)
            if not doc and e.doc:
                doc = e.doc

            if e.wrapper_name:
                meta_line = wrapper_meta_fmt.format(
                    wrapper=e.wrapper_name,
                    group=e.group,
                    group_name=e.group_name,
                    command=e.command,
                )
            else:
                meta_line = raw_meta_fmt.format(
                    group=e.group,
                    group_name=e.group_name,
                    command=e.command,
                )
            _append_doc_lines(lines, doc, meta_line)

            meta_ret = _resolve_meta_return_type(e, sig)

            if e.is_variadic or (not e.arg_map and e.param_count == 0 and (sig is None or sig.variadic_type is not None)):
                leading_names: List[str] = []
                if sig is not None and sig.params:
                    for p in sig.params:
                        leading_names.append(p.name)
                        ptype = _apply_enum_type(p.type, p.enum, p.table_alias)
                        pdesc = pdocs.get(p.name, "")
                        suffix = f" {pdesc}" if pdesc else ""
                        lines.append(f"---@param {p.name} {ptype}{suffix}")
                vtype = sig.variadic_type if (sig is not None and sig.variadic_type) else "integer|number|string|SoraRef"
                if sig is not None and (sig.variadic_enum or sig.variadic_table_alias):
                    vtype = _apply_enum_type(vtype, sig.variadic_enum, sig.variadic_table_alias)
                vsuffix = f" {var_doc}" if var_doc else ""
                lines.append(f"---@param ... {vtype}{vsuffix}")
                if meta_ret:
                    rsuffix = f" {ret_doc}" if ret_doc else ""
                    lines.append(f"---@return {meta_ret}{rsuffix}")
                sig_args = ", ".join(leading_names + ["..."])
                lines.append(f"function _{gname}.{e.method}({sig_args}) end")
            else:
                first_def = e.param_count - len(e.defaults)
                varout_set = set(e.varout_params)
                params: List[str] = []
                for pi in range(e.param_count):
                    if sig is not None and pi < len(sig.params):
                        pspec = sig.params[pi]
                        pname = pspec.name
                        sig_type = pspec.type
                        penum = pspec.enum
                        ptalias = pspec.table_alias
                    else:
                        pname = f"arg{pi}"
                        sig_type = None
                        penum = None
                        ptalias = None
                    params.append(pname)
                    is_opt = pi >= first_def and (pi - first_def) < len(e.defaults)
                    if pi in varout_set:
                        ptype = "SoraRef"
                        base_desc = pdocs.get(pname, "")
                        if base_desc:
                            pdesc = f"{base_desc}{varout_fmt}" if varout_fmt else f"{base_desc} ({varout_label})"
                        else:
                            pdesc = varout_label
                    elif is_opt:
                        d = e.defaults[pi - first_def]
                        ptype = _apply_enum_type(sig_type or _meta_type_of_default(d), penum, ptalias)
                        def_lit = _lua_default_literal_with_enum(
                            d,
                            chara_id_to_name,
                            penum,
                            enum_map,
                        )
                        base_desc = pdocs.get(pname, "")
                        if base_desc:
                            pdesc = (
                                f"{base_desc}{default_fmt.format(value=def_lit)}"
                                if default_fmt
                                else f"{base_desc} ({default_label} {def_lit})"
                            )
                        else:
                            pdesc = f"{default_label} {def_lit}"
                    else:
                        ptype = _apply_enum_type(sig_type or "integer|number|string", penum, ptalias)
                        pdesc = pdocs.get(pname, "")
                    opt = "?" if is_opt else ""
                    suffix = f" {pdesc}" if pdesc else ""
                    lines.append(f"---@param {pname}{opt} {ptype}{suffix}")
                if meta_ret:
                    rsuffix = f" {ret_doc}" if ret_doc else ""
                    lines.append(f"---@return {meta_ret}{rsuffix}")
                lines.append(f"function _{gname}.{e.method}({', '.join(params)}) end")
            lines.append("")

    lines.append("---@class sora")
    lines.append(f"---@field id sora.id {id_table_doc}")
    lines.append(f"---@field chara sora.chara {chara_table_doc}")
    lines.append("---@field task sora.task Lua-exclusive closure task, concurrency, and lifecycle helpers")
    for ename in sorted(enum_map):
        edoc, _ = _lookup_enum_doc(ename, locale, fallback_locale)
        esuffix = f" {edoc}" if edoc else ""
        lines.append(f"---@field {ename} sora.{ename}{esuffix}")
    for gid in sorted(groups):
        gname = groups[gid]
        gdoc = ""
        if locale is not None and gname in locale.groups:
            gdoc = locale.groups[gname]
        elif fallback_locale is not None and gname in fallback_locale.groups:
            gdoc = fallback_locale.groups[gname]
        else:
            gdoc = group_table_fmt.format(gid=gid, count=len(by_group.get(gid, [])))
        lines.append(f"---@field {gname} sora.{gname} {gdoc}")
    lines.append("sora = {}")
    lines.append("sora.task = _task")
    lines.append("")

    lines.append(f"---{chara_table_doc}")
    lines.append("---@enum sora.chara")
    lines.append("sora.chara = {")
    for cc in chara_constants:
        cdoc = ""
        if locale is not None and cc.name in locale.chara:
            cdoc = locale.chara[cc.name]
        elif fallback_locale is not None and cc.name in fallback_locale.chara:
            cdoc = fallback_locale.chara[cc.name]
        if cdoc:
            lines.append(f"    ---{cdoc}")
        lines.append(f"    {cc.name} = {cc.value},")
    lines.append("}")
    lines.append("")

    for ename in sorted(enum_map):
        espec = enum_map[ename]
        edoc, vdocs = _lookup_enum_doc(ename, locale, fallback_locale)
        if edoc:
            lines.append(f"---{edoc}")
        lines.append(f"---@enum sora.{ename}")
        lines.append(f"sora.{ename} = {{")
        for ev in espec.values:
            vdoc = vdocs.get(ev.name, "")
            vlit = _format_enum_val(ev.value, espec.is_flags)
            if vdoc:
                lines.append(f"    ---{vdoc}")
            lines.append(f"    {ev.name} = {vlit},")
        lines.append("}")
        lines.append("")

    for item in DEFAULT_BUILTINS_EN:
        bname = item["name"]
        loc_b = locale.builtins.get(bname, {}) if locale is not None else {}
        fb_b = fallback_locale.builtins.get(bname, {}) if fallback_locale is not None else {}
        bdoc = str(loc_b.get("doc") or fb_b.get("doc") or item["doc"])
        bpdocs: Dict[str, str] = {}
        for src in (fb_b.get("params", {}), loc_b.get("params", {})):
            if isinstance(src, dict):
                for k, v in src.items():
                    if v:
                        bpdocs[str(k)] = str(v)
        lines.append(f"---{bdoc}")
        if item.get("generic"):
            lines.append(f"---@generic {item['generic']}")
        for pname, ptype, pdefault_doc in item["params"]:
            pdesc = bpdocs.get(pname, pdefault_doc)
            lines.append(f"---@param {pname} {ptype} {pdesc}" if pdesc else f"---@param {pname} {ptype}")
        if item["return"] is not None:
            rtype, rdefault_doc = item["return"]
            rdoc = str(loc_b.get("return_doc") or fb_b.get("return_doc") or rdefault_doc)
            lines.append(f"---@return {rtype} {rdoc}" if rdoc else f"---@return {rtype}")
        lines.append(item["signature"])
        lines.append("")

    return "\n".join(lines)


def generate_luarc_json(
    library_path: str = "meta/en",
    ignore_dirs: Optional[List[str]] = None,
) -> str:
    if ignore_dirs is None:
        meta_root = library_path.rsplit("/", 1)[0] if "/" in library_path else "meta"
        ignore_dirs = [".vscode", meta_root]
    cfg = {
        "$schema": "https://raw.githubusercontent.com/LuaLS/vscode-lua/master/setting/schema.json",
        "runtime.version": "Lua 5.4",
        "diagnostics.globals": ["sora", "globals"],
        "workspace.ignoreDir": ignore_dirs,
        "workspace.library": [library_path],
        "workspace.preloadFileSize": 2000,
        "workspace.maxPreload": 2000,
        "workspace.checkThirdParty": False,
        "completion.callSnippet": "Replace",
        "completion.maxSuggestCount": 5000,
    }
    return json.dumps(cfg, ensure_ascii=False, indent=2) + "\n"


def write_runtime_and_meta(
    registry: CommandRegistry,
    runtime_dir: str,
    *,
    signatures: Optional[Dict[str, CommandSignature]] = None,
    locales: Optional[Dict[str, LocaleBundle]] = None,
    enums: Optional[Dict[str, EnumSpec]] = None,
    default_lang: str = BASE_LOCALE,
) -> List[str]:
    """Write sora_runtime.lua, meta/<lang>/sora.meta.lua for every locale, and .luarc.json.

    Returns the list of generated locale meta file paths.
    """
    os.makedirs(runtime_dir, exist_ok=True)

    # Remove legacy flat sora.meta.lua if present so LuaLS never loads duplicates
    legacy_meta = os.path.join(runtime_dir, "sora.meta.lua")
    if os.path.isfile(legacy_meta):
        os.remove(legacy_meta)

    en_locale = locales.get(BASE_LOCALE) if locales else None
    with open(os.path.join(runtime_dir, "sora_runtime.lua"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(generate_sora_runtime_lua(registry, en_locale=en_locale, enums=enums))

    generated_metas: List[str] = []
    if locales:
        lang_items = sorted(locales.items())
    else:
        lang_items = [(BASE_LOCALE, LocaleBundle(lang=BASE_LOCALE))]

    for lang_id, bundle in lang_items:
        meta_dir = os.path.join(runtime_dir, "meta", lang_id)
        os.makedirs(meta_dir, exist_ok=True)
        meta_path = os.path.join(meta_dir, "sora.meta.lua")
        with open(meta_path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(
                generate_sora_meta_lua(
                    registry,
                    signatures=signatures,
                    locale=bundle,
                    fallback_locale=en_locale if lang_id != BASE_LOCALE else None,
                    enums=enums,
                )
            )
        stub_path = os.path.join(meta_dir, "tables.meta.lua")
        with open(stub_path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(generate_tables_stub_meta_lua())
        generated_metas.append(meta_path)

    effective_default = default_lang if (locales and default_lang in locales) else lang_items[0][0]
    with open(os.path.join(runtime_dir, ".luarc.json"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(generate_luarc_json(library_path=f"meta/{effective_default}"))

    return generated_metas


# (table_key, sora.id.<field>, alias_name, desc, dedupe_identical)
TABLE_ID_SPECS: Tuple[Tuple[str, str, str, str, bool], ...] = (
    ("item", "item", "sora.item_id", "Item IDs (t_item.tbl)", False),
    ("skill", "skill", "sora.skill_id", "Skill / Craft / Arts IDs (t_skill.tbl)", False),
    ("quest", "quest", "sora.quest_id", "Quest IDs (t_quest.tbl)", False),
    ("chara_name", "chara", "sora.chara_name_id", "Character / NPC IDs (t_name.tbl)", False),
    ("bgm", "bgm", "sora.bgm_id", "BGM track IDs (t_bgm.tbl)", True),
)


def build_multilocale_name_to_id_entries(
    tmap: Dict[int, Dict[str, Tuple[str, str]]],
    tag_order: Sequence[str] = ("ZH", "ZW", "KR", "EN"),
    *,
    skip_ids: Optional[Sequence[int]] = None,
    dedupe_identical: bool = False,
) -> List[Tuple[str, int, str]]:
    """Build deterministic (key_name, row_id, doc_label) entries across all locales.

    When multiple row IDs share the same localized name:
    - the lowest row ID keeps the bare name key (e.g. ["Name"] = id1)
    - every colliding row ID also gets a disambiguated key (e.g. ["Name#id1"] = id1, ["Name#id2"] = id2).
    """
    skip_set = set(skip_ids or ())
    name_to_ids: Dict[str, List[int]] = {}
    row_labels: Dict[int, str] = {}
    row_names: Dict[int, List[str]] = {}

    for rid in sorted(tmap):
        if rid in skip_set:
            continue
        by_tag = {tag: pair[0] for tag, pair in tmap[rid].items() if pair[0]}
        label = format_multilocale_label(by_tag, tag_order, dedupe_identical=dedupe_identical)
        if not label:
            continue
        row_labels[rid] = label
        seen_for_row: List[str] = []
        for tag in tag_order:
            nm = by_tag.get(tag, "")
            if nm and nm not in seen_for_row:
                seen_for_row.append(nm)
        row_names[rid] = seen_for_row
        for nm in seen_for_row:
            name_to_ids.setdefault(nm, []).append(rid)

    entries: List[Tuple[str, int, str]] = []
    emitted_keys: set[str] = set()
    for rid in sorted(row_names):
        label = row_labels[rid]
        for nm in row_names[rid]:
            ids_for_name = name_to_ids[nm]
            if len(ids_for_name) == 1:
                if nm not in emitted_keys:
                    emitted_keys.add(nm)
                    entries.append((nm, rid, f"ID {rid} | {label}"))
            else:
                if rid == ids_for_name[0] and nm not in emitted_keys:
                    emitted_keys.add(nm)
                    entries.append((nm, rid, f"ID {rid} | {label}"))
                disambig = f"{nm}#{rid}"
                if disambig not in emitted_keys:
                    emitted_keys.add(disambig)
                    entries.append((disambig, rid, f"ID {rid} | {label}"))
    return entries


def generate_id_table_lua(
    field_name: str,
    desc: str,
    entries: Sequence[Tuple[str, int, str]],
    tags_label: str,
) -> str:
    """Generate a runnable Lua 5.4 module returning { [name] = id } for runtime/id/<field>.lua."""
    lines: List[str] = [
        f"-- Auto-generated locally by scp2lua gen-tables ({tags_label}).",
        f"-- {desc} ({len(entries)} keys)",
        f"-- Mounted at runtime as sora.id.{field_name} (read-only).",
        "",
        "return {",
    ]
    for key_name, rid, _doc in entries:
        lines.append(f"    [{escape_lua_string(key_name)}] = {rid},")
    lines.append("}")
    lines.append("")
    return "\n".join(lines)


def generate_tables_stub_meta_lua() -> str:
    """Generate a zero-game-data placeholder tables.meta.lua for repository distribution."""
    lines = [
        "---@meta",
        "-- Placeholder game table ID definitions (no game data bundled).",
        "-- Run `python3 -m tools.scp2lua gen-tables --game-dir <GAME_DIR> --runtime-dir <RUNTIME_DIR>`",
        "-- to generate local runtime/id/*.lua and populate meta/<lang>/tables.meta.lua (ZH / ZW / KR).",
        "",
    ]
    for _tkey, _field, alias_name, desc, _dedupe in TABLE_ID_SPECS:
        lines.append(f"---{desc}")
        lines.append(f"---@alias {alias_name} integer")
        lines.append("")
    lines.append("---Multi-locale read-only name-to-ID lookup tables")
    lines.append("---@class sora.id")
    for _tkey, field_name, _alias, desc, _dedupe in TABLE_ID_SPECS:
        lines.append(f"---@field {field_name} table<string, integer> {desc}")
    lines.append("sora.id = {}")
    lines.append("")
    return "\n".join(lines)


def generate_tables_meta_lua(
    tables_data: Dict[str, Dict[int, Dict[str, Tuple[str, str]]]],
    tag_order: Sequence[str] = ("ZH", "ZW", "KR", "EN"),
    *,
    skip_chara_ids: Optional[Sequence[int]] = None,
) -> str:
    """Generate locally extracted multi-locale tables.meta.lua defining sora.id.* for LuaLS."""
    tags_label = " / ".join(tag_order) if tag_order else "DEFAULT"
    lines: List[str] = [
        "---@meta",
        f"-- Auto-generated locally by scp2lua gen-tables ({tags_label}).",
        "-- Declares sora.id.<table_name>[\"Name\"] -> integer for VS Code autocomplete & hover.",
        "",
    ]

    for _tkey, _field, alias_name, desc, _dedupe in TABLE_ID_SPECS:
        lines.append(f"---{desc}")
        lines.append(f"---@alias {alias_name} integer")
        lines.append("")

    lines.append("---Multi-locale read-only name-to-ID lookup tables")
    lines.append("---@class sora.id")
    lines.append("sora.id = {}")
    lines.append("")

    for tkey, field_name, _alias, desc, dedupe_identical in TABLE_ID_SPECS:
        tmap = tables_data.get(tkey, {})
        entries = build_multilocale_name_to_id_entries(
            tmap,
            tag_order,
            skip_ids=skip_chara_ids if tkey == "chara_name" else None,
            dedupe_identical=dedupe_identical,
        )
        lines.append(f"---{desc} ({len(entries)} keys)")
        lines.append(f"sora.id.{field_name} = {{")
        for key_name, rid, doc_label in entries:
            lines.append(f"    ---{doc_label}")
            lines.append(f"    [{escape_lua_string(key_name)}] = {rid},")
        lines.append("}")
        lines.append("")

    return "\n".join(lines)


def generate_audio_tables_ref_text(
    tables_data: Dict[str, Dict[int, Dict[str, Tuple[str, str]]]],
    tag_order: Sequence[str] = ("ZH", "ZW", "KR", "EN"),
) -> str:
    """Generate a searchable plain-text reference for SE & Voice IDs (ignored by LuaLS)."""
    tags_label = " / ".join(tag_order) if tag_order else "DEFAULT"
    se_map = tables_data.get("se", {})
    voice_map = tables_data.get("voice", {})
    lines: List[str] = [
        f"# Auto-generated locally by scp2lua gen-tables ({tags_label}).",
        "# Searchable SE & Voice ID reference (plain text so LuaLS does not preload 24k entries).",
        "",
        f"=== SE IDs (t_se.tbl: {len(se_map)} entries) ===",
    ]
    for rid in sorted(se_map):
        by_tag = {tag: pair[0] for tag, pair in se_map[rid].items() if pair[0]}
        label = format_multilocale_label(by_tag, tag_order, dedupe_identical=True)
        if label:
            lines.append(f"SE {rid}: {label}")
    lines.append("")
    lines.append(f"=== Voice IDs (t_voice.tbl: {len(voice_map)} entries) ===")
    for rid in sorted(voice_map):
        name_by_tag = {tag: pair[0] for tag, pair in voice_map[rid].items() if pair[0]}
        sub_by_tag = {tag: pair[1] for tag, pair in voice_map[rid].items() if pair[1]}
        vname = format_multilocale_label(name_by_tag, tag_order, dedupe_identical=True)
        vsub = format_multilocale_label(sub_by_tag, tag_order, dedupe_identical=True)
        if vname and vsub:
            lines.append(f"VOICE {rid}: {vname} | {vsub}")
        elif vname:
            lines.append(f"VOICE {rid}: {vname}")
        elif vsub:
            lines.append(f"VOICE {rid}: {vsub}")
    lines.append("")
    return "\n".join(lines)


def write_local_tables_meta(
    game_dir: str,
    runtime_dir: str,
    *,
    skip_chara_ids: Optional[Sequence[int]] = None,
    locales: Optional[Sequence[str]] = None,
) -> Tuple[List[str], List[str], Optional[str], Dict[str, int], List[str]]:
    """Extract multi-locale game tables and write runtime/ids/*.lua, tables.meta.lua, and audio ref."""
    tables_data, detected_tags = load_multilocale_tables_from_game_dir(game_dir)
    if not detected_tags:
        raise FileNotFoundError(f"No FDK .tbl data tables found under {game_dir}")

    tags_label = " / ".join(detected_tags)
    ids_dir = os.path.join(runtime_dir, "id")
    os.makedirs(ids_dir, exist_ok=True)
    written_ids: List[str] = []
    for tkey, field_name, _alias, desc, dedupe_identical in TABLE_ID_SPECS:
        tmap = tables_data.get(tkey, {})
        entries = build_multilocale_name_to_id_entries(
            tmap,
            detected_tags,
            skip_ids=skip_chara_ids if tkey == "chara_name" else None,
            dedupe_identical=dedupe_identical,
        )
        id_path = os.path.join(ids_dir, f"{field_name}.lua")
        with open(id_path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(generate_id_table_lua(field_name, desc, entries, tags_label))
        written_ids.append(id_path)

    tables_lua = generate_tables_meta_lua(
        tables_data,
        tag_order=detected_tags,
        skip_chara_ids=skip_chara_ids,
    )

    meta_root = os.path.join(runtime_dir, "meta")
    target_langs: List[str] = []
    if locales:
        target_langs = list(locales)
    elif os.path.isdir(meta_root):
        target_langs = sorted(
            d for d in os.listdir(meta_root) if os.path.isdir(os.path.join(meta_root, d))
        )
    if not target_langs:
        target_langs = ["zh-CN", "en"]

    written_metas: List[str] = []
    for lang_id in target_langs:
        lang_dir = os.path.join(meta_root, lang_id)
        os.makedirs(lang_dir, exist_ok=True)
        out_path = os.path.join(lang_dir, "tables.meta.lua")
        with open(out_path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(tables_lua)
        written_metas.append(out_path)

    audio_ref_path: Optional[str] = None
    if tables_data.get("se") or tables_data.get("voice"):
        os.makedirs(runtime_dir, exist_ok=True)
        old_lua_ref = os.path.join(runtime_dir, "tables_audio_ref.lua")
        if os.path.isfile(old_lua_ref):
            os.remove(old_lua_ref)
        audio_ref_path = os.path.join(runtime_dir, "tables_audio_ref.txt")
        with open(audio_ref_path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(generate_audio_tables_ref_text(tables_data, tag_order=detected_tags))

    counts = {k: len(v) for k, v in tables_data.items()}
    return written_metas, written_ids, audio_ref_path, counts, detected_tags
