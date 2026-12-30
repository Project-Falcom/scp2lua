"""Lua 5.4 code generator for structured #scp IR functions."""

from __future__ import annotations

from collections import Counter
from contextvars import ContextVar
import re
from typing import Dict, FrozenSet, List, Optional, Set, Tuple

from .cfg_structurer import (
    BreakNode,
    CfgNode,
    GotoNode,
    IfNode,
    LabelNode,
    StmtsNode,
    WhileNode,
    structure_function,
)
from .game_profile import (
    CommandSignature,
    EnumSpec,
    FORBIDDEN_PARAM_NAMES,
    GameProfile,
    LUA_KEYWORDS,
    PARAM_IDENT_RE,
    RESERVED_LOCAL_RE,
    ScriptFunctionSignature,
    ScriptParamSpec,
)
from .ir_builder import (
    AddrOfExpr,
    AssignStmt,
    BinaryExpr,
    CallExpr,
    DerefAssignStmt,
    DerefExpr,
    EvalCallStmt,
    Expr,
    GlobalAddrExpr,
    GlobalAssignStmt,
    GlobalExpr,
    GotoScriptStmt,
    IrFunction,
    JumpStmt,
    LineStmt,
    LiteralExpr,
    RegAssignStmt,
    RegExpr,
    ReturnStmt,
    Stmt,
    UnaryExpr,
    VarExpr,
    _expr_is_pure,
    _expr_is_readonly,
)
from .scp_parser import Opcode, ScpProgram, TaggedValue, ValueType, format_float30


IDENT_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")

BOOL_OPS = {
    Opcode.EQUAL,
    Opcode.NOT_EQUAL,
    Opcode.GREATER,
    Opcode.GREATER_EQUAL,
    Opcode.LESS,
    Opcode.LESS_EQUAL,
}

# Operator precedence (higher binds tighter), matching Lua 5.4
PREC = {
    Opcode.LOGICAL_OR: 1,
    Opcode.LOGICAL_AND: 2,
    Opcode.EQUAL: 3,
    Opcode.NOT_EQUAL: 3,
    Opcode.GREATER: 3,
    Opcode.GREATER_EQUAL: 3,
    Opcode.LESS: 3,
    Opcode.LESS_EQUAL: 3,
    Opcode.BIT_OR: 4,
    Opcode.BIT_AND: 6,
    Opcode.ADD: 8,
    Opcode.SUBTRACT: 8,
    Opcode.MULTIPLY: 9,
    Opcode.DIVIDE: 9,
    Opcode.MODULO: 9,
    Opcode.NEGATE: 10,
    Opcode.NOT: 10,
    Opcode.BIT_NOT: 10,
}

BIN_SYM = {
    Opcode.ADD: "+",
    Opcode.SUBTRACT: "-",
    Opcode.MULTIPLY: "*",
    Opcode.EQUAL: "==",
    Opcode.NOT_EQUAL: "~=",
    Opcode.GREATER: ">",
    Opcode.GREATER_EQUAL: ">=",
    Opcode.LESS: "<",
    Opcode.LESS_EQUAL: "<=",
}


def escape_lua_string(text: str) -> str:
    out = ['"']
    for ch in text:
        code = ord(ch)
        if ch == "\\":
            out.append("\\\\")
        elif ch == '"':
            out.append('\\"')
        elif ch == "\n":
            out.append("\\n")
        elif ch == "\r":
            out.append("\\r")
        elif ch == "\t":
            out.append("\\t")
        elif code < 0x20 or code == 0x7F:
            out.append(f"\\x{code:02X}")
        else:
            out.append(ch)
    out.append('"')
    return "".join(out)


_ACTIVE_CHARA_ID_TO_NAME: ContextVar[Dict[int, str]] = ContextVar("_ACTIVE_CHARA_ID_TO_NAME", default={})
_ACTIVE_NO_CHARA_SYMBOL_CALLS: ContextVar[FrozenSet[str]] = ContextVar(
    "_ACTIVE_NO_CHARA_SYMBOL_CALLS", default=frozenset()
)
_ACTIVE_SIGNATURES: ContextVar[Dict[str, CommandSignature]] = ContextVar("_ACTIVE_SIGNATURES", default={})
_ACTIVE_ENUMS: ContextVar[Dict[str, EnumSpec]] = ContextVar("_ACTIVE_ENUMS", default={})
_ACTIVE_ITEM_NAMES: ContextVar[Dict[int, str]] = ContextVar("_ACTIVE_ITEM_NAMES", default={})
_ACTIVE_SCRIPT_DIR: ContextVar[Optional[str]] = ContextVar("_ACTIVE_SCRIPT_DIR", default=None)
_ACTIVE_SCRIPT_FUNCTIONS: ContextVar[Dict[Tuple[str, str, int], ScriptFunctionSignature]] = ContextVar(
    "_ACTIVE_SCRIPT_FUNCTIONS", default={}
)
_ACTIVE_LOCAL_FN_ARITIES: ContextVar[Dict[str, int]] = ContextVar("_ACTIVE_LOCAL_FN_ARITIES", default={})
_ACTIVE_PARAM_MAP: ContextVar[Dict[str, str]] = ContextVar("_ACTIVE_PARAM_MAP", default={})


def _map_var_name(name: str) -> str:
    pmap = _ACTIVE_PARAM_MAP.get()
    return pmap.get(name, name) if pmap else name


def _resolve_script_function_sig(
    script_dir: Optional[str],
    func_name: str,
    param_count: int,
) -> Optional[ScriptFunctionSignature]:
    sfuncs = _ACTIVE_SCRIPT_FUNCTIONS.get()
    if not sfuncs:
        return None
    if script_dir is not None:
        sig = sfuncs.get((script_dir, func_name, param_count))
        if sig is not None:
            return sig
    return sfuncs.get(("*", func_name, param_count))


def _build_param_rename_map(ir_fn: IrFunction, sibling_fn_names: FrozenSet[str]) -> Dict[str, str]:
    sig = _resolve_script_function_sig(_ACTIVE_SCRIPT_DIR.get(), ir_fn.scp.name, ir_fn.scp.param_count)
    if sig is None:
        return {}
    rename_map: Dict[str, str] = {}
    used_names: Set[str] = set()
    for idx, pspec in enumerate(sig.params):
        cand = pspec.name
        if cand is None:
            continue
        if (
            not PARAM_IDENT_RE.match(cand)
            or cand in FORBIDDEN_PARAM_NAMES
            or RESERVED_LOCAL_RE.match(cand)
            or cand in sibling_fn_names
            or cand in used_names
        ):
            continue
        rename_map[f"arg{idx}"] = cand
        used_names.add(cand)
    return rename_map


def _resolve_callsite_script_params(
    kind: str,
    script: str,
    func_name: str,
    arg_count: int,
) -> Optional[Tuple[ScriptParamSpec, ...]]:
    """Resolve consensus parameter specs for a script/local function call site.

    Fail-closed: if multiple matching signatures disagree on enum or table_comment at slot i,
    that slot's enum/table_comment becomes None.
    """
    sfuncs = _ACTIVE_SCRIPT_FUNCTIONS.get()
    if not sfuncs or arg_count <= 0:
        return None

    cur_dir = _ACTIVE_SCRIPT_DIR.get()
    is_local_or_this = kind == "func" or (kind == "script" and script == "this")

    candidates: List[ScriptFunctionSignature] = []
    if is_local_or_this:
        exact_pc = _ACTIVE_LOCAL_FN_ARITIES.get().get(func_name)
        if exact_pc is not None and arg_count <= exact_pc:
            exact_sig = _resolve_script_function_sig(cur_dir, func_name, exact_pc)
            if exact_sig is not None:
                candidates.append(exact_sig)
        else:
            # Collect per-arity with cur_dir shadowing '*'
            by_pc: Dict[int, ScriptFunctionSignature] = {}
            for (sdir, fn, pc), sig in sfuncs.items():
                if fn != func_name or pc < arg_count:
                    continue
                if cur_dir is not None and sdir == cur_dir:
                    by_pc[pc] = sig
                elif sdir == "*" and pc not in by_pc:
                    by_pc[pc] = sig
            candidates = list(by_pc.values())
    else:
        for (_sdir, fn, pc), sig in sfuncs.items():
            if fn == func_name and pc >= arg_count:
                candidates.append(sig)

    if not candidates:
        return None

    out: List[ScriptParamSpec] = []
    for idx in range(arg_count):
        enum_vals = {c.params[idx].enum for c in candidates}
        tcmt_vals = {c.params[idx].table_comment for c in candidates}
        agreed_enum = next(iter(enum_vals)) if len(enum_vals) == 1 else None
        agreed_tcmt = next(iter(tcmt_vals)) if len(tcmt_vals) == 1 else None
        out.append(ScriptParamSpec(name=None, enum=agreed_enum, table_comment=agreed_tcmt))
    return tuple(out)


def _emit_script_call_args(kind: str, script: str, func_name: str, args: List[Expr]) -> List[str]:
    enums = _ACTIVE_ENUMS.get()
    pspecs = _resolve_callsite_script_params(kind, script, func_name, len(args))
    if pspecs is None:
        return [emit_expr(a, 0, False, symbolize_ids=True) for a in args]

    out_args: List[str] = []
    for idx, a in enumerate(args):
        pspec = pspecs[idx]
        if pspec.enum and pspec.enum != "chara" and enums:
            espec = enums.get(pspec.enum)
            if espec is not None and espec.is_flags:
                folded = _format_flag_expr(a, pspec.enum, enums)
                if folded is not None:
                    out_args.append(folded)
                    continue
            else:
                iv = _extract_int_literal(a)
                if iv is not None:
                    folded = _format_enum_literal(iv, pspec.enum, enums)
                    if folded is not None:
                        out_args.append(folded)
                        continue
            out_args.append(emit_expr(a, 0, False, symbolize_ids=False))
        else:
            out_args.append(emit_expr(a, 0, False, symbolize_ids=True))
    return out_args


def _extract_int_literal(expr: Expr) -> Optional[int]:
    if isinstance(expr, LiteralExpr) and expr.value.kind == ValueType.INT:
        return expr.value.int_val
    if (
        isinstance(expr, UnaryExpr)
        and expr.op == Opcode.NEGATE
        and isinstance(expr.operand, LiteralExpr)
        and expr.operand.value.kind == ValueType.INT
    ):
        return -expr.operand.value.int_val
    return None


def _format_enum_literal(val: int, enum_name: str, enums: Dict[str, EnumSpec]) -> Optional[str]:
    espec = enums.get(enum_name)
    if espec is None:
        return None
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
    if not parts:
        return None
    if rem != 0:
        parts.append(f"0x{rem:X}")
    return " | ".join(parts)


def _format_flag_expr(expr: Expr, enum_name: str, enums: Dict[str, EnumSpec]) -> Optional[str]:
    """Fold integer literals and nested BIT_OR chains for flag enums."""
    espec = enums.get(enum_name)
    if espec is None or not espec.is_flags:
        return None
    iv = _extract_int_literal(expr)
    if iv is not None:
        return _format_enum_literal(iv, enum_name, enums)
    if isinstance(expr, BinaryExpr) and expr.op == Opcode.BIT_OR:
        left_folded = _format_flag_expr(expr.left, enum_name, enums)
        right_folded = _format_flag_expr(expr.right, enum_name, enums)
        if left_folded is None and right_folded is None:
            return None
        p_or = PREC[Opcode.BIT_OR]
        ls = left_folded if left_folded is not None else emit_expr(expr.left, p_or, False, symbolize_ids=False)
        rs = right_folded if right_folded is not None else emit_expr(expr.right, p_or + 1, False, symbolize_ids=False)
        return f"{ls} | {rs}"
    return None


def _emit_sora_call_args(target: str, args: List[Expr]) -> str:
    sym_args = target not in _ACTIVE_NO_CHARA_SYMBOL_CALLS.get()
    sigs = _ACTIVE_SIGNATURES.get()
    enums = _ACTIVE_ENUMS.get()
    sig = sigs.get(target)
    if sig is None or not enums:
        return ", ".join(emit_expr(a, 0, False, symbolize_ids=sym_args) for a in args)

    out_args: List[str] = []
    fixed_count = len(sig.params)

    # Fixed parameters
    for idx, a in enumerate(args[:fixed_count]):
        pspec = sig.params[idx]
        if pspec.enum and pspec.enum != "chara":
            espec = enums.get(pspec.enum)
            if espec is not None and espec.is_flags:
                folded = _format_flag_expr(a, pspec.enum, enums)
                if folded is not None:
                    out_args.append(folded)
                    continue
            else:
                iv = _extract_int_literal(a)
                if iv is not None:
                    folded = _format_enum_literal(iv, pspec.enum, enums)
                    if folded is not None:
                        out_args.append(folded)
                        continue
            out_args.append(emit_expr(a, 0, False, symbolize_ids=False))
        else:
            use_sym = pspec.enum == "chara"
            out_args.append(emit_expr(a, 0, False, symbolize_ids=use_sym))

    # Variadic parameters (e.g. sora.mes.message/talk/popup with sora.mes_code)
    var_args = args[fixed_count:]
    if var_args:
        venum = sig.variadic_enum
        espec = enums.get(venum) if venum else None
        if venum and espec is not None:
            codes_with_arg = set(espec.codes_with_arg)
            skip_next = False
            for a in var_args:
                if skip_next:
                    skip_next = False
                    out_args.append(emit_expr(a, 0, False, symbolize_ids=False))
                    continue
                iv = _extract_int_literal(a)
                if iv is not None:
                    folded = _format_enum_literal(iv, venum, enums)
                    if folded is not None:
                        out_args.append(folded)
                        if iv in codes_with_arg:
                            skip_next = True
                        continue
                out_args.append(emit_expr(a, 0, False, symbolize_ids=sym_args))
        else:
            for a in var_args:
                out_args.append(emit_expr(a, 0, False, symbolize_ids=sym_args))

    return ", ".join(out_args)


def _collect_item_comments(expr: Optional[Expr]) -> List[str]:
    if expr is None:
        return []
    item_names = _ACTIVE_ITEM_NAMES.get()
    if not item_names:
        return []
    sigs = _ACTIVE_SIGNATURES.get()
    enums = _ACTIVE_ENUMS.get()
    found: List[str] = []

    def add_id(item_id: Optional[int]) -> None:
        if item_id is not None and item_id in item_names:
            name = item_names[item_id]
            if name not in found:
                found.append(name)

    def walk(e: Expr) -> None:
        if isinstance(e, CallExpr):
            if e.kind == "sora":
                sig = sigs.get(e.target)
                if sig is not None:
                    fixed_n = len(sig.params)
                    for idx, a in enumerate(e.args[:fixed_n]):
                        if sig.params[idx].table_comment == "item":
                            add_id(_extract_int_literal(a))
                    if sig.variadic_enum and len(e.args) > fixed_n:
                        espec = enums.get(sig.variadic_enum)
                        if espec is not None and espec.item_arg_codes:
                            cwa = set(espec.codes_with_arg)
                            item_codes = set(espec.item_arg_codes)
                            expect_item = False
                            skip_other = False
                            for a in e.args[fixed_n:]:
                                if expect_item:
                                    expect_item = False
                                    add_id(_extract_int_literal(a))
                                    continue
                                if skip_other:
                                    skip_other = False
                                    continue
                                iv = _extract_int_literal(a)
                                if iv is not None:
                                    if iv in item_codes:
                                        expect_item = True
                                    elif iv in cwa:
                                        skip_other = True
            elif e.kind in ("func", "script"):
                pspecs = _resolve_callsite_script_params(e.kind, e.script, e.target, len(e.args))
                if pspecs is not None:
                    for idx, a in enumerate(e.args):
                        if pspecs[idx].table_comment == "item":
                            add_id(_extract_int_literal(a))
            for a in e.args:
                walk(a)
        elif isinstance(e, BinaryExpr):
            walk(e.left)
            walk(e.right)
        elif isinstance(e, UnaryExpr):
            walk(e.operand)
        elif isinstance(e, DerefExpr):
            walk(e.target)

    walk(expr)
    return found


def _append_item_comment(lines: List[str], names: List[str]) -> List[str]:
    if not names or not lines:
        return lines
    out = list(lines)
    out[-1] = f"{out[-1]} -- {', '.join(names)}"
    return out


def format_tagged_literal(
    tv: TaggedValue,
    symbolize_ids: bool = True,
    chara_id_to_name: Optional[Dict[int, str]] = None,
) -> str:
    if tv.kind == ValueType.INT:
        id_map = _ACTIVE_CHARA_ID_TO_NAME.get() if chara_id_to_name is None else chara_id_to_name
        if symbolize_ids and tv.int_val in id_map:
            return f"sora.chara.{id_map[tv.int_val]}"
        return str(tv.int_val)
    if tv.kind == ValueType.FLOAT:
        return format_float30(tv.float_val, tv.raw)
    if tv.kind == ValueType.STRING:
        return escape_lua_string(tv.str_val)
    return str(tv.raw)


def sanitize_ident(name: str) -> str:
    if name not in LUA_KEYWORDS and IDENT_RE.match(name):
        return name
    clean = re.sub(r"[^A-Za-z0-9_]", "_", name)
    if not clean or clean[0].isdigit() or clean in LUA_KEYWORDS:
        clean = "_" + clean
    return clean


def _is_int_expr(e: Expr) -> bool:
    """Return True if expression is a non-negative integer constant/bitwise expression exact in Lua 5.4."""
    if isinstance(e, LiteralExpr):
        return e.value.kind == ValueType.INT and e.value.int_val >= 0
    if isinstance(e, BinaryExpr) and e.op in (Opcode.BIT_AND, Opcode.BIT_OR):
        return _is_int_expr(e.left) and _is_int_expr(e.right)
    return False


def _is_bool_expr(e: Expr) -> bool:
    if isinstance(e, BinaryExpr):
        return e.op in BOOL_OPS
    if isinstance(e, UnaryExpr):
        return e.op == Opcode.NOT and _is_bool_expr(e.operand)
    return False


def _is_lua_bool_call(e: Expr) -> bool:
    """Return True iff `e` is a sora.<group>.<method> call whose runtime wrapper returns Lua boolean."""
    return isinstance(e, CallExpr) and e.kind == "sora" and e.return_type == "bool"


def _is_int_call(e: Expr) -> bool:
    """Return True iff `e` is a command call returning an integer (not wrapped as Lua boolean)."""
    return isinstance(e, CallExpr) and (
        e.return_type == "int" or (e.kind == "cmd" and e.return_type == "bool")
    )


def _needs_call_r0_capture(ir_fn: IrFunction) -> bool:
    """Return True only if some RegExpr(0) read can actually observe a prior EvalCallStmt (not a RegAssignStmt(0))."""
    def expr_has_r0(e: Expr) -> bool:
        if isinstance(e, RegExpr):
            return e.index == 0
        if isinstance(e, DerefExpr):
            return expr_has_r0(e.target)
        if isinstance(e, UnaryExpr):
            return expr_has_r0(e.operand)
        if isinstance(e, BinaryExpr):
            return expr_has_r0(e.left) or expr_has_r0(e.right)
        if isinstance(e, CallExpr):
            return any(expr_has_r0(a) for a in e.args)
        return False

    # Backward dataflow over basic blocks: r0_live_in[b] = True iff a RegExpr(0) may be reached before a RegAssignStmt(0)
    live_in = {bpc: False for bpc in ir_fn.block_order}
    changed = True
    while changed:
        changed = False
        for bpc in reversed(ir_fn.block_order):
            bb = ir_fn.blocks[bpc]
            live = any(live_in.get(s, False) for s in bb.succs)
            for st in reversed(bb.stmts):
                if isinstance(st, RegAssignStmt) and st.index == 0:
                    live = expr_has_r0(st.value)
                elif isinstance(st, EvalCallStmt):
                    if live:
                        return True
                    live = expr_has_r0(st.call)
                elif isinstance(st, (AssignStmt, GlobalAssignStmt, RegAssignStmt)):
                    live = live or expr_has_r0(st.value)
                elif isinstance(st, DerefAssignStmt):
                    live = live or expr_has_r0(st.target) or expr_has_r0(st.value)
                elif isinstance(st, ReturnStmt) and st.value is not None:
                    live = live or expr_has_r0(st.value)
                elif isinstance(st, GotoScriptStmt):
                    live = live or any(expr_has_r0(a) for a in st.args)
                elif hasattr(st, "cond"):
                    live = live or expr_has_r0(st.cond)  # type: ignore[attr-defined]
            if live != live_in[bpc]:
                live_in[bpc] = live
                changed = True
    return False


def emit_expr(
    expr: Expr,
    parent_prec: int = 0,
    as_bool_cond: bool = False,
    symbolize_ids: bool = True,
    allow_lua_bool: bool = False,
) -> str:
    if isinstance(expr, LiteralExpr):
        if as_bool_cond:
            tv = expr.value
            if tv.kind == ValueType.INT:
                return "true" if tv.int_val != 0 else "false"
            if tv.kind == ValueType.FLOAT:
                return "true" if int(tv.float_val) != 0 else "false"
            return "false"
        return format_tagged_literal(expr.value, symbolize_ids=symbolize_ids)

    if isinstance(expr, VarExpr):
        vname = _map_var_name(expr.name)
        code = f"{vname}.v" if expr.is_ref_box else vname
        return f"sora.is_true({code})" if as_bool_cond else code

    if isinstance(expr, AddrOfExpr):
        code = _map_var_name(expr.name)
        return f"sora.is_true({code})" if as_bool_cond else code

    if isinstance(expr, GlobalExpr):
        code = f"globals.{sanitize_ident(expr.name)}"
        return f"sora.is_true({code})" if as_bool_cond else code

    if isinstance(expr, GlobalAddrExpr):
        return f"sora.field_ref(globals, {escape_lua_string(sanitize_ident(expr.name))})"

    if isinstance(expr, DerefExpr):
        inner = emit_expr(expr.target, 11, as_bool_cond=False)
        code = f"{inner}.v"
        return f"sora.is_true({code})" if as_bool_cond else code

    if isinstance(expr, RegExpr):
        code = f"_r{expr.index}"
        return f"sora.is_true({code})" if as_bool_cond else code

    if isinstance(expr, CallExpr):
        if expr.kind == "sora":
            args_s = _emit_sora_call_args(expr.target, expr.args)
            code = f"{expr.target}({args_s})"
        elif expr.kind == "cmd":
            parts = [str(expr.group), str(expr.command)] + [emit_expr(a, 0, False, symbolize_ids=True) for a in expr.args]
            code = f"sora.cmd({', '.join(parts)})"
        elif expr.kind == "script":
            parts = [escape_lua_string(expr.script), escape_lua_string(expr.target)] + _emit_script_call_args(
                "script", expr.script, expr.target, expr.args
            )
            code = f"sora.call({', '.join(parts)})"
        else:
            args_s = ", ".join(_emit_script_call_args("func", "", expr.target, expr.args))
            code = f"{sanitize_ident(expr.target)}({args_s})"

        if _is_lua_bool_call(expr):
            if as_bool_cond or allow_lua_bool:
                return code
            return f"sora.b2i({code})"
        if _is_int_call(expr):
            if as_bool_cond:
                cond_s = f"{code} ~= 0"
                return f"({cond_s})" if parent_prec > PREC[Opcode.NOT_EQUAL] else cond_s
            return code
        return f"sora.is_true({code})" if as_bool_cond else code

    if isinstance(expr, UnaryExpr):
        if expr.op == Opcode.NEGATE:
            inner = emit_expr(expr.operand, PREC[Opcode.NEGATE], False, symbolize_ids=False)
            code = f"-{inner}" if not inner.startswith("-") else f"-({inner})"
            if parent_prec > PREC[Opcode.NEGATE]:
                code = f"({code})"
            return f"sora.is_true({code})" if as_bool_cond else code
        if expr.op == Opcode.NOT:
            if as_bool_cond:
                # Simplify `not (a == b)` -> `a ~= b` etc.
                if isinstance(expr.operand, BinaryExpr) and expr.operand.op in {
                    Opcode.EQUAL, Opcode.NOT_EQUAL, Opcode.LESS, Opcode.LESS_EQUAL, Opcode.GREATER, Opcode.GREATER_EQUAL
                }:
                    inv = {
                        Opcode.EQUAL: Opcode.NOT_EQUAL,
                        Opcode.NOT_EQUAL: Opcode.EQUAL,
                        Opcode.LESS: Opcode.GREATER_EQUAL,
                        Opcode.LESS_EQUAL: Opcode.GREATER,
                        Opcode.GREATER: Opcode.LESS_EQUAL,
                        Opcode.GREATER_EQUAL: Opcode.LESS,
                    }[expr.operand.op]
                    return emit_expr(BinaryExpr(inv, expr.operand.left, expr.operand.right), parent_prec, True)
                # Simplify `not (int_call ~= 0)` -> `int_call == 0`
                if _is_int_call(expr.operand):
                    inner_val = emit_expr(expr.operand, PREC[Opcode.EQUAL], False)
                    code = f"{inner_val} == 0"
                    return f"({code})" if parent_prec > PREC[Opcode.EQUAL] else code
                # Simplify `not (sora.band/bor/land/lor ~= 0)` -> `... == 0`
                if isinstance(expr.operand, BinaryExpr) and expr.operand.op in (
                    Opcode.BIT_AND,
                    Opcode.BIT_OR,
                ):
                    inner_val = emit_expr(expr.operand, PREC[Opcode.EQUAL], False)
                    code = f"{inner_val} == 0"
                    return f"({code})" if parent_prec > PREC[Opcode.EQUAL] else code
                if (
                    isinstance(expr.operand, BinaryExpr)
                    and expr.operand.op in (Opcode.LOGICAL_AND, Opcode.LOGICAL_OR)
                    and not _expr_is_readonly(expr.operand.right)
                ):
                    inner_val = emit_expr(expr.operand, PREC[Opcode.EQUAL], False)
                    code = f"{inner_val} == 0"
                    return f"({code})" if parent_prec > PREC[Opcode.EQUAL] else code
                inner = emit_expr(expr.operand, PREC[Opcode.NOT], True)
                code = f"not {inner}"
                return f"({code})" if parent_prec > PREC[Opcode.NOT] else code
            if allow_lua_bool and _is_lua_bool_call(expr.operand):
                inner = emit_expr(expr.operand, PREC[Opcode.NOT], True)
                code = f"not {inner}"
                return f"({code})" if parent_prec > PREC[Opcode.NOT] else code
            return f"sora.lnot({emit_expr(expr.operand, 0, False, symbolize_ids=False, allow_lua_bool=True)})"
        if expr.op == Opcode.BIT_NOT:
            code = f"sora.bnot({emit_expr(expr.operand, 0, False, symbolize_ids=False)})"
            if as_bool_cond:
                cond_s = f"{code} ~= 0"
                return f"({cond_s})" if parent_prec > PREC[Opcode.NOT_EQUAL] else cond_s
            return code

    if isinstance(expr, BinaryExpr):
        op = expr.op
        if op == Opcode.DIVIDE:
            code = f"sora.div({emit_expr(expr.left, 0, False, symbolize_ids=False)}, {emit_expr(expr.right, 0, False, symbolize_ids=False)})"
            return f"sora.is_true({code})" if as_bool_cond else code
        if op == Opcode.MODULO:
            code = f"sora.mod({emit_expr(expr.left, 0, False, symbolize_ids=False)}, {emit_expr(expr.right, 0, False, symbolize_ids=False)})"
            return f"sora.is_true({code})" if as_bool_cond else code
        if op == Opcode.BIT_AND:
            if _is_int_expr(expr.left) and _is_int_expr(expr.right):
                p = PREC[op]
                code = f"{emit_expr(expr.left, p, False, symbolize_ids=False)} & {emit_expr(expr.right, p + 1, False, symbolize_ids=False)}"
                if parent_prec > p:
                    code = f"({code})"
            else:
                code = f"sora.band({emit_expr(expr.left, 0, False, symbolize_ids=False)}, {emit_expr(expr.right, 0, False, symbolize_ids=False)})"
            if as_bool_cond:
                cond_s = f"{code} ~= 0"
                return f"({cond_s})" if parent_prec > PREC[Opcode.NOT_EQUAL] else cond_s
            return code
        if op == Opcode.BIT_OR:
            if _is_int_expr(expr.left) and _is_int_expr(expr.right):
                p = PREC[op]
                code = f"{emit_expr(expr.left, p, False, symbolize_ids=False)} | {emit_expr(expr.right, p + 1, False, symbolize_ids=False)}"
                if parent_prec > p:
                    code = f"({code})"
            else:
                code = f"sora.bor({emit_expr(expr.left, 0, False, symbolize_ids=False)}, {emit_expr(expr.right, 0, False, symbolize_ids=False)})"
            if as_bool_cond:
                cond_s = f"{code} ~= 0"
                return f"({cond_s})" if parent_prec > PREC[Opcode.NOT_EQUAL] else cond_s
            return code
        if op == Opcode.LOGICAL_AND:
            if as_bool_cond and _expr_is_readonly(expr.right):
                p = PREC[op]
                l = emit_expr(expr.left, p, True)
                r = emit_expr(expr.right, p + 1, True)
                code = f"{l} and {r}"
                return f"({code})" if parent_prec > p else code
            terms = _flatten_eager_logic(expr, Opcode.LOGICAL_AND)
            args_s = ", ".join(emit_expr(t, 0, False, allow_lua_bool=True) for t in terms)
            code = f"sora.land({args_s})"
            if as_bool_cond:
                cond_s = f"{code} ~= 0"
                return f"({cond_s})" if parent_prec > PREC[Opcode.NOT_EQUAL] else cond_s
            return code
        if op == Opcode.LOGICAL_OR:
            if as_bool_cond and _expr_is_readonly(expr.right):
                p = PREC[op]
                l = emit_expr(expr.left, p, True)
                r = emit_expr(expr.right, p + 1, True)
                code = f"{l} or {r}"
                return f"({code})" if parent_prec > p else code
            terms = _flatten_eager_logic(expr, Opcode.LOGICAL_OR)
            args_s = ", ".join(emit_expr(t, 0, False, allow_lua_bool=True) for t in terms)
            code = f"sora.lor({args_s})"
            if as_bool_cond:
                cond_s = f"{code} ~= 0"
                return f"({cond_s})" if parent_prec > PREC[Opcode.NOT_EQUAL] else cond_s
            return code

        # Simplify `bool_call == 0/1` and `bool_call ~= 0/1`
        if op in (Opcode.EQUAL, Opcode.NOT_EQUAL):
            bool_call: Optional[Expr] = None
            lit_int: Optional[int] = None
            if _is_lua_bool_call(expr.left) and isinstance(expr.right, LiteralExpr) and expr.right.value.kind == ValueType.INT and expr.right.value.int_val in (0, 1):
                bool_call = expr.left
                lit_int = expr.right.value.int_val
            elif _is_lua_bool_call(expr.right) and isinstance(expr.left, LiteralExpr) and expr.left.value.kind == ValueType.INT and expr.left.value.int_val in (0, 1):
                bool_call = expr.right
                lit_int = expr.left.value.int_val
            if bool_call is not None and lit_int is not None:
                want_true = (op == Opcode.EQUAL and lit_int == 1) or (op == Opcode.NOT_EQUAL and lit_int == 0)
                if want_true:
                    if as_bool_cond or allow_lua_bool:
                        return emit_expr(bool_call, parent_prec, as_bool_cond=True)
                    return f"sora.b2i({emit_expr(bool_call, 0, as_bool_cond=True)})"
                inner = emit_expr(bool_call, PREC[Opcode.NOT], as_bool_cond=True)
                if as_bool_cond or allow_lua_bool:
                    code = f"not {inner}"
                    return f"({code})" if parent_prec > PREC[Opcode.NOT] else code
                return f"sora.b2i(not {inner})"

        # Standard arithmetic or comparison
        sym = BIN_SYM[op]
        p = PREC[op]
        sym_operands = op in (Opcode.EQUAL, Opcode.NOT_EQUAL)
        l = emit_expr(expr.left, p, False, symbolize_ids=sym_operands)
        r = emit_expr(expr.right, p + 1, False, symbolize_ids=sym_operands)
        code = f"{l} {sym} {r}"
        if op in BOOL_OPS:
            if as_bool_cond or allow_lua_bool:
                return f"({code})" if parent_prec > p else code
            return f"sora.b2i({code})"
        if parent_prec > p:
            code = f"({code})"
        return f"sora.is_true({code})" if as_bool_cond else code

    raise TypeError(f"Unsupported Expr node: {type(expr)}")


def _emit_stmt(
    stmt: Stmt,
    indent: str,
    capture_r0: bool,
    is_last_in_block: bool = True,
    declare_local: bool = False,
) -> List[str]:
    if isinstance(stmt, LineStmt):
        return [f"{indent}-- @line {stmt.line}"]
    if isinstance(stmt, AssignStmt):
        tname = _map_var_name(stmt.target)
        lhs = f"{tname}.v" if stmt.is_ref_box else tname
        prefix = "local " if (declare_local and not stmt.is_ref_box) else ""
        rhs_s = emit_expr(stmt.value, 0, False)
        single = f"{indent}{prefix}{lhs} = {rhs_s}"
        if (
            len(single) > 112
            and isinstance(stmt.value, BinaryExpr)
            and stmt.value.op in (Opcode.LOGICAL_OR, Opcode.LOGICAL_AND)
        ):
            terms = _flatten_eager_logic(stmt.value, stmt.value.op)
            if len(terms) >= 2:
                fn_name = "sora.lor" if stmt.value.op == Opcode.LOGICAL_OR else "sora.land"
                cont_indent = indent + "    "
                out = [f"{indent}{prefix}{lhs} = {fn_name}("]
                for idx_t, t in enumerate(terms):
                    comma = "," if idx_t + 1 < len(terms) else ""
                    out.append(f"{cont_indent}{emit_expr(t, 0, False, allow_lua_bool=True)}{comma}")
                out.append(f"{indent})")
                return _append_item_comment(out, _collect_item_comments(stmt.value))
        return _append_item_comment([single], _collect_item_comments(stmt.value))
    if isinstance(stmt, GlobalAssignStmt):
        return _append_item_comment(
            [f"{indent}globals.{sanitize_ident(stmt.name)} = {emit_expr(stmt.value, 0, False)}"],
            _collect_item_comments(stmt.value),
        )
    if isinstance(stmt, DerefAssignStmt):
        lhs = emit_expr(stmt.target, 11, False)
        return _append_item_comment(
            [f"{indent}{lhs}.v = {emit_expr(stmt.value, 0, False)}"],
            _collect_item_comments(stmt.value),
        )
    if isinstance(stmt, RegAssignStmt):
        return _append_item_comment(
            [f"{indent}_r{stmt.index} = {emit_expr(stmt.value, 0, False)}"],
            _collect_item_comments(stmt.value),
        )
    if isinstance(stmt, EvalCallStmt):
        items = _collect_item_comments(stmt.call)
        if capture_r0:
            call_s = emit_expr(stmt.call, 0, False)
            return _append_item_comment([f"{indent}_r0 = {call_s}"], items)
        call_s = emit_expr(stmt.call, 0, False, allow_lua_bool=True)
        return _append_item_comment([f"{indent}{call_s}"], items)
    if isinstance(stmt, ReturnStmt):
        if stmt.value is None or (
            isinstance(stmt.value, LiteralExpr) and stmt.value.value.kind == ValueType.RAW and stmt.value.value.raw == 0
        ):
            ret_s = "return"
        else:
            ret_s = f"return {emit_expr(stmt.value, 0, False)}"
        return [f"{indent}{ret_s}" if is_last_in_block else f"{indent}do {ret_s} end"]
    if isinstance(stmt, GotoScriptStmt):
        parts = [escape_lua_string(stmt.script), escape_lua_string(stmt.func)] + _emit_script_call_args(
            "script", stmt.script, stmt.func, stmt.args
        )
        ret_s = f"return sora.goto_script({', '.join(parts)})"
        out_line = f"{indent}{ret_s}" if is_last_in_block else f"{indent}do {ret_s} end"
        # Collect item comments from GotoScript args if curated
        item_names = _ACTIVE_ITEM_NAMES.get()
        found_items: List[str] = []
        if item_names and stmt.args:
            pspecs = _resolve_callsite_script_params("script", stmt.script, stmt.func, len(stmt.args))
            if pspecs is not None:
                for idx, a in enumerate(stmt.args):
                    if pspecs[idx].table_comment == "item":
                        iv = _extract_int_literal(a)
                        if iv is not None and iv in item_names and item_names[iv] not in found_items:
                            found_items.append(item_names[iv])
            for a in stmt.args:
                for nm in _collect_item_comments(a):
                    if nm not in found_items:
                        found_items.append(nm)
        return _append_item_comment([out_line], found_items)
    return []


BEAT_BREAK_CALLS = frozenset({
    "sora.sys.wait",
    "sora.sys.wait_f",
    "sora.sys.wait_i",
    "sora.sys.wait_i_27",
    "sora.sys.wait_t",
    "sora.sys.wait_timer",
    "sora.sys.end_async",
    "sora.sys.end_async_17",
    "sora.mes.wait_prompt",
    "sora.mes.wait_message_close",
    "sora.fade.wait",
    "sora.fade.fade_wait",
})


def _node_has_code(node: CfgNode) -> bool:
    if isinstance(node, StmtsNode):
        return any(not isinstance(st, LineStmt) for st in node.stmts)
    return True


def _expr_uses_r0(e: Expr) -> bool:
    if isinstance(e, RegExpr):
        return e.index == 0
    if isinstance(e, DerefExpr):
        return _expr_uses_r0(e.target)
    if isinstance(e, UnaryExpr):
        return _expr_uses_r0(e.operand)
    if isinstance(e, BinaryExpr):
        return _expr_uses_r0(e.left) or _expr_uses_r0(e.right)
    if isinstance(e, CallExpr):
        return any(_expr_uses_r0(a) for a in e.args)
    return False


def _is_beat_break_stmt(stmt: Stmt) -> bool:
    return (
        isinstance(stmt, EvalCallStmt)
        and stmt.call.kind == "sora"
        and stmt.call.target in BEAT_BREAK_CALLS
    )


def _append_blank(lines: List[str]) -> None:
    if lines and lines[-1] != "":
        lines.append("")


def _flatten_eager_logic(expr: BinaryExpr, op: Opcode) -> List[Expr]:
    """Flatten left-nested LOGICAL_AND or LOGICAL_OR chains for variadic sora.land/sora.lor."""
    terms: List[Expr] = []

    def walk(e: Expr) -> None:
        if isinstance(e, BinaryExpr) and e.op == op:
            walk(e.left)
            walk(e.right)
        else:
            terms.append(e)

    walk(expr)
    return terms


def _flatten_shortcircuit_terms(expr: Expr, op: Opcode) -> Optional[List[Expr]]:
    """If `expr` is a chain of short-circuitable LOGICAL_OR/LOGICAL_AND terms, return the flat list."""
    if not (isinstance(expr, BinaryExpr) and expr.op == op and _expr_is_readonly(expr.right)):
        return None
    terms: List[Expr] = []

    def walk(e: Expr) -> None:
        if isinstance(e, BinaryExpr) and e.op == op and _expr_is_readonly(e.right):
            walk(e.left)
            walk(e.right)
        else:
            terms.append(e)

    walk(expr)
    return terms if len(terms) >= 2 else None


def _is_shortcircuit_logic(expr: Expr) -> bool:
    return (
        isinstance(expr, BinaryExpr)
        and expr.op in (Opcode.LOGICAL_OR, Opcode.LOGICAL_AND)
        and _expr_is_readonly(expr.right)
    )


def _format_shortcircuit_term(
    expr: Expr,
    parent_op: Opcode,
    cur_indent: str,
    first_prefix: str,
) -> List[str]:
    """Recursively format a term inside a wrapped short-circuit `and`/`or` chain, one atomic term per line."""
    # Negated nested logic: `not (a or b)`
    if isinstance(expr, UnaryExpr) and expr.op == Opcode.NOT and _is_shortcircuit_logic(expr.operand):
        inner = expr.operand
        assert isinstance(inner, BinaryExpr)
        inner_indent = cur_indent + "    "
        inner_lines = _format_shortcircuit_chain(inner, inner_indent, inner_indent)
        return [f"{first_prefix}not ("] + inner_lines + [f"{cur_indent})"]

    if _is_shortcircuit_logic(expr):
        assert isinstance(expr, BinaryExpr)
        if PREC[expr.op] < PREC[parent_op]:
            # Lower-precedence sub-expression (e.g. `or` inside `and`): wrap in parentheses
            inner_indent = cur_indent + "    "
            inner_lines = _format_shortcircuit_chain(expr, inner_indent, inner_indent)
            return [f"{first_prefix}("] + inner_lines + [f"{cur_indent})"]
        # Higher-precedence sub-expression (e.g. `and` inside `or`): inline at same level, one term per line
        return _format_shortcircuit_chain(expr, cur_indent, first_prefix)

    return [f"{first_prefix}{emit_expr(expr, PREC[parent_op], True)}"]


def _format_shortcircuit_chain(expr: BinaryExpr, cont_indent: str, first_prefix: str) -> List[str]:
    op = expr.op
    kw_op = "or" if op == Opcode.LOGICAL_OR else "and"
    terms = _flatten_shortcircuit_terms(expr, op)
    if not terms:
        return [f"{first_prefix}{emit_expr(expr, PREC[op], True)}"]
    out: List[str] = []
    for idx, t in enumerate(terms):
        prefix = first_prefix if idx == 0 else f"{cont_indent}{kw_op} "
        out.extend(_format_shortcircuit_term(t, op, cont_indent, prefix))
    return out


def _emit_cond_header(indent: str, keyword: str, cond: Expr, suffix: str = "then") -> List[str]:
    """Emit `if <cond> then`, `elseif <cond> then`, or `while <cond> do`.

    Keeps the header on a single line up to 112 chars; when wrapping a multi-term
    `or`/`and` (including nested parenthesized logic) or eager `sora.lor`/`sora.land`
    chain, puts every atomic term on its own line.
    """
    items = _collect_item_comments(cond)
    cond_s = emit_expr(cond, 0, True)
    single = f"{indent}{keyword} {cond_s} {suffix}"
    if len(single) <= 112:
        return _append_item_comment([single], items)

    # Case 1: long eager sora.lor(...) ~= 0 or sora.land(...) ~= 0 (or negated == 0)
    target_bin: Optional[BinaryExpr] = None
    cmp_suffix = " ~= 0"
    if isinstance(cond, BinaryExpr) and cond.op in (Opcode.LOGICAL_OR, Opcode.LOGICAL_AND) and not _expr_is_readonly(cond.right):
        target_bin = cond
    elif (
        isinstance(cond, UnaryExpr)
        and cond.op == Opcode.NOT
        and isinstance(cond.operand, BinaryExpr)
        and cond.operand.op in (Opcode.LOGICAL_OR, Opcode.LOGICAL_AND)
        and not _expr_is_readonly(cond.operand.right)
    ):
        target_bin = cond.operand
        cmp_suffix = " == 0"

    if target_bin is not None:
        terms = _flatten_eager_logic(target_bin, target_bin.op)
        if len(terms) >= 2:
            fn_name = "sora.lor" if target_bin.op == Opcode.LOGICAL_OR else "sora.land"
            cont_indent = indent + "    "
            out = [f"{indent}{keyword} {fn_name}("]
            for idx_t, t in enumerate(terms):
                comma = "," if idx_t + 1 < len(terms) else ""
                out.append(f"{cont_indent}{emit_expr(t, 0, False, allow_lua_bool=True)}{comma}")
            out.append(f"{indent}){cmp_suffix} {suffix}")
            return _append_item_comment(out, items)

    # Case 2: long short-circuit `a or b ...` or `a and b ...` chain (recursively 1 atomic term per line)
    if _is_shortcircuit_logic(cond):
        assert isinstance(cond, BinaryExpr)
        cont_indent = indent + "    "
        out = _format_shortcircuit_chain(cond, cont_indent, f"{indent}{keyword} ")
        out[-1] = f"{out[-1]} {suffix}"
        return _append_item_comment(out, items)

    if isinstance(cond, UnaryExpr) and cond.op == Opcode.NOT and _is_shortcircuit_logic(cond.operand):
        assert isinstance(cond.operand, BinaryExpr)
        cont_indent = indent + "    "
        inner_indent = cont_indent + "    "
        inner_lines = _format_shortcircuit_chain(cond.operand, inner_indent, inner_indent)
        out = [f"{indent}{keyword} not ("] + inner_lines + [f"{cont_indent}) {suffix}"]
        return _append_item_comment(out, items)

    return _append_item_comment([single], items)


def _subst_r0(expr: Expr, replacement: Expr) -> Expr:
    if isinstance(expr, RegExpr) and expr.index == 0:
        return replacement
    if isinstance(expr, DerefExpr):
        return DerefExpr(_subst_r0(expr.target, replacement))
    if isinstance(expr, UnaryExpr):
        return UnaryExpr(expr.op, _subst_r0(expr.operand, replacement))
    if isinstance(expr, BinaryExpr):
        return BinaryExpr(expr.op, _subst_r0(expr.left, replacement), _subst_r0(expr.right, replacement))
    if isinstance(expr, CallExpr):
        return CallExpr(
            kind=expr.kind,
            target=expr.target,
            args=tuple(_subst_r0(a, replacement) for a in expr.args),
            script=expr.script,
            group=expr.group,
            command=expr.command,
            return_type=expr.return_type,
            is_readonly=expr.is_readonly,
        )
    return expr


def _r0_read_before_write_in_stmts(stmts: List[Stmt], capture_r0: bool) -> Optional[bool]:
    """Return True if _r0 is read before written, False if written before read, None if untouched."""
    for st in stmts:
        if isinstance(st, RegAssignStmt) and st.index == 0:
            return True if _expr_uses_r0(st.value) else False
        if isinstance(st, EvalCallStmt):
            if _expr_uses_r0(st.call):
                return True
            if capture_r0:
                return False
        elif isinstance(st, (AssignStmt, GlobalAssignStmt, RegAssignStmt)):
            if _expr_uses_r0(st.value):
                return True
        elif isinstance(st, DerefAssignStmt):
            if _expr_uses_r0(st.target) or _expr_uses_r0(st.value):
                return True
        elif isinstance(st, ReturnStmt) and st.value is not None:
            if _expr_uses_r0(st.value):
                return True
        elif isinstance(st, GotoScriptStmt):
            if any(_expr_uses_r0(a) for a in st.args):
                return True
    return None


def _r0_read_before_write_in_nodes(nodes: List[CfgNode], capture_r0: bool, live_out: bool) -> bool:
    """Conservative check: could _r0 be read before being overwritten anywhere along execution of `nodes`?"""
    for n in nodes:
        if isinstance(n, StmtsNode):
            st = _r0_read_before_write_in_stmts(n.stmts, capture_r0)
            if st is not None:
                return st
        elif isinstance(n, LabelNode):
            # Conservative across labels/gotos
            return True
        elif isinstance(n, (GotoNode, BreakNode)):
            return True
        elif isinstance(n, IfNode):
            if _expr_uses_r0(n.cond) or any(_expr_uses_r0(ec) for ec, _ in n.elifs):
                return True
            branches = [n.then_body] + [eb for _, eb in n.elifs] + ([n.else_body] if n.else_body else [])
            if any(_r0_read_before_write_in_nodes(b, capture_r0, live_out) for b in branches):
                return True
            if n.else_body and all(
                not _r0_read_before_write_in_nodes(b, capture_r0, True) for b in branches
            ):
                # All branches definitely overwrite _r0 before reading
                return False
        elif isinstance(n, WhileNode):
            if n.cond is not None and _expr_uses_r0(n.cond):
                return True
            if _r0_read_before_write_in_nodes(n.body, capture_r0, True):
                return True
    return live_out


def _fold_switch_r0(nodes: List[CfgNode], capture_r0: bool, live_out: bool = False) -> List[CfgNode]:
    """Eliminate redundant `_r0 = var` right before `if _r0 == ...` switch ladders when _r0 is dead afterwards."""
    # First recursively fold inside child blocks
    recursed: List[CfgNode] = []
    for idx, n in enumerate(nodes):
        after_live = _r0_read_before_write_in_nodes(nodes[idx + 1 :], capture_r0, live_out)
        if isinstance(n, IfNode):
            recursed.append(
                IfNode(
                    cond=n.cond,
                    then_body=_fold_switch_r0(n.then_body, capture_r0, after_live),
                    elifs=[(ec, _fold_switch_r0(eb, capture_r0, after_live)) for ec, eb in n.elifs],
                    else_body=_fold_switch_r0(n.else_body, capture_r0, after_live),
                )
            )
        elif isinstance(n, WhileNode):
            recursed.append(WhileNode(cond=n.cond, body=_fold_switch_r0(n.body, capture_r0, True)))
        else:
            recursed.append(n)

    out: List[CfgNode] = []
    i = 0
    while i < len(recursed):
        n = recursed[i]
        if (
            isinstance(n, StmtsNode)
            and i + 1 < len(recursed)
            and isinstance(recursed[i + 1], IfNode)
        ):
            # Find last non-LineStmt in StmtsNode
            last_code_idx = -1
            for k in range(len(n.stmts) - 1, -1, -1):
                if not isinstance(n.stmts[k], LineStmt):
                    last_code_idx = k
                    break
            if last_code_idx >= 0:
                last_st = n.stmts[last_code_idx]
                if_node = recursed[i + 1]
                assert isinstance(if_node, IfNode)
                if (
                    isinstance(last_st, RegAssignStmt)
                    and last_st.index == 0
                    and isinstance(last_st.value, VarExpr)
                    and not last_st.value.is_ref_box
                    and _expr_uses_r0(if_node.cond)
                    and _expr_is_pure(if_node.cond)
                    and all(_expr_is_pure(ec) for ec, _ in if_node.elifs)
                ):
                    after_live = _r0_read_before_write_in_nodes(recursed[i + 2 :], capture_r0, live_out)
                    branches = [if_node.then_body] + [eb for _, eb in if_node.elifs] + [if_node.else_body]
                    r0_used_in_body = any(_r0_read_before_write_in_nodes(b, capture_r0, after_live) for b in branches)
                    if not r0_used_in_body and not after_live:
                        src = last_st.value
                        rem_stmts = n.stmts[:last_code_idx] + n.stmts[last_code_idx + 1 :]
                        if rem_stmts:
                            out.append(StmtsNode(rem_stmts))
                        out.append(
                            IfNode(
                                cond=_subst_r0(if_node.cond, src),
                                then_body=if_node.then_body,
                                elifs=[(_subst_r0(ec, src), eb) for ec, eb in if_node.elifs],
                                else_body=if_node.else_body,
                            )
                        )
                        i += 2
                        continue
        out.append(n)
        i += 1
    return out


def _has_any_goto(nodes: List[CfgNode]) -> bool:
    for n in nodes:
        if isinstance(n, GotoNode):
            return True
        if isinstance(n, IfNode):
            if _has_any_goto(n.then_body) or _has_any_goto(n.else_body) or any(_has_any_goto(eb) for _, eb in n.elifs):
                return True
        elif isinstance(n, WhileNode):
            if _has_any_goto(n.body):
                return True
    return False


def _collect_vars_in_expr(e: Expr, out: Set[str]) -> None:
    if isinstance(e, (VarExpr, AddrOfExpr)):
        out.add(e.name)
    elif isinstance(e, DerefExpr):
        _collect_vars_in_expr(e.target, out)
    elif isinstance(e, UnaryExpr):
        _collect_vars_in_expr(e.operand, out)
    elif isinstance(e, BinaryExpr):
        _collect_vars_in_expr(e.left, out)
        _collect_vars_in_expr(e.right, out)
    elif isinstance(e, CallExpr):
        for a in e.args:
            _collect_vars_in_expr(a, out)


def _collect_vars_in_stmt(st: Stmt, out: Set[str]) -> None:
    if isinstance(st, AssignStmt):
        out.add(st.target)
        _collect_vars_in_expr(st.value, out)
    elif isinstance(st, (GlobalAssignStmt, RegAssignStmt)):
        _collect_vars_in_expr(st.value, out)
    elif isinstance(st, DerefAssignStmt):
        _collect_vars_in_expr(st.target, out)
        _collect_vars_in_expr(st.value, out)
    elif isinstance(st, EvalCallStmt):
        _collect_vars_in_expr(st.call, out)
    elif isinstance(st, ReturnStmt) and st.value is not None:
        _collect_vars_in_expr(st.value, out)
    elif isinstance(st, GotoScriptStmt):
        for a in st.args:
            _collect_vars_in_expr(a, out)


def _collect_vars_in_nodes(nodes: List[CfgNode], out: Set[str]) -> None:
    for n in nodes:
        if isinstance(n, StmtsNode):
            for st in n.stmts:
                _collect_vars_in_stmt(st, out)
        elif isinstance(n, IfNode):
            _collect_vars_in_expr(n.cond, out)
            _collect_vars_in_nodes(n.then_body, out)
            for ec, eb in n.elifs:
                _collect_vars_in_expr(ec, out)
                _collect_vars_in_nodes(eb, out)
            _collect_vars_in_nodes(n.else_body, out)
        elif isinstance(n, WhileNode):
            if n.cond is not None:
                _collect_vars_in_expr(n.cond, out)
            _collect_vars_in_nodes(n.body, out)


def _plan_inline_locals(nodes: List[CfgNode], plain_locals: List[str]) -> Tuple[List[str], Set[Tuple[int, int]]]:
    """For goto-free functions, inline top-level `local v = rhs` at first assignment when provably safe."""
    if not plain_locals or _has_any_goto(nodes):
        return list(plain_locals), set()
    plain_set = set(plain_locals)
    inlined_vars: Set[str] = set()
    inline_sites: Set[Tuple[int, int]] = set()
    seen: Set[str] = set()

    for n_idx, n in enumerate(nodes):
        if isinstance(n, StmtsNode):
            for s_idx, st in enumerate(n.stmts):
                if (
                    isinstance(st, AssignStmt)
                    and not st.is_ref_box
                    and st.target in plain_set
                    and st.target not in seen
                ):
                    rhs_vars: Set[str] = set()
                    _collect_vars_in_expr(st.value, rhs_vars)
                    if st.target not in rhs_vars:
                        inlined_vars.add(st.target)
                        inline_sites.add((n_idx, s_idx))
                _collect_vars_in_stmt(st, seen)
        elif isinstance(n, IfNode):
            _collect_vars_in_nodes([n], seen)
        elif isinstance(n, WhileNode):
            _collect_vars_in_nodes([n], seen)

    remaining = [v for v in plain_locals if v not in inlined_vars]
    return remaining, inline_sites


def _count_var_uses(e: Expr, vname: str) -> int:
    if isinstance(e, VarExpr):
        return 1 if e.name == vname else 0
    if isinstance(e, AddrOfExpr):
        return 1 if e.name == vname else 0
    if isinstance(e, DerefExpr):
        return _count_var_uses(e.target, vname)
    if isinstance(e, UnaryExpr):
        return _count_var_uses(e.operand, vname)
    if isinstance(e, BinaryExpr):
        return _count_var_uses(e.left, vname) + _count_var_uses(e.right, vname)
    if isinstance(e, CallExpr):
        return sum(_count_var_uses(a, vname) for a in e.args)
    return 0


def _is_leftmost_var_use(e: Expr, vname: str) -> bool:
    """Return True iff `VarExpr(vname)` is the very first evaluated subexpression of `e` (exact eval order)."""
    if isinstance(e, VarExpr):
        return e.name == vname and not e.is_ref_box
    if isinstance(e, UnaryExpr):
        return _is_leftmost_var_use(e.operand, vname)
    if isinstance(e, BinaryExpr):
        return _is_leftmost_var_use(e.left, vname)
    return False


def _subst_var_once(e: Expr, vname: str, replacement: Expr) -> Expr:
    if isinstance(e, VarExpr) and e.name == vname and not e.is_ref_box:
        return replacement
    if isinstance(e, UnaryExpr):
        return UnaryExpr(e.op, _subst_var_once(e.operand, vname, replacement))
    if isinstance(e, BinaryExpr):
        return BinaryExpr(e.op, _subst_var_once(e.left, vname, replacement), e.right)
    return e


def _var_read_before_write_in_stmts(stmts: List[Stmt], vname: str) -> Optional[bool]:
    for st in stmts:
        if isinstance(st, AssignStmt) and st.target == vname and not st.is_ref_box:
            return True if _count_var_uses(st.value, vname) > 0 else False
        s_vars: Set[str] = set()
        _collect_vars_in_stmt(st, s_vars)
        if vname in s_vars:
            return True
    return None


def _var_read_before_write_in_nodes(nodes: List[CfgNode], vname: str, live_out: bool) -> bool:
    for n in nodes:
        if isinstance(n, StmtsNode):
            res = _var_read_before_write_in_stmts(n.stmts, vname)
            if res is not None:
                return res
        elif isinstance(n, (LabelNode, GotoNode, BreakNode)):
            return True
        elif isinstance(n, IfNode):
            if _count_var_uses(n.cond, vname) > 0 or any(_count_var_uses(ec, vname) > 0 for ec, _ in n.elifs):
                return True
            branches = [n.then_body] + [eb for _, eb in n.elifs] + ([n.else_body] if n.else_body else [])
            if any(_var_read_before_write_in_nodes(b, vname, live_out) for b in branches):
                return True
            if n.else_body and all(not _var_read_before_write_in_nodes(b, vname, True) for b in branches):
                return False
        elif isinstance(n, WhileNode):
            if n.cond is not None and _count_var_uses(n.cond, vname) > 0:
                return True
            if _var_read_before_write_in_nodes(n.body, vname, True):
                return True
    return live_out


def _fold_leftmost_temps(
    nodes: List[CfgNode],
    plain_local_set: Set[str],
    tail_nodes: Optional[List[CfgNode]] = None,
    live_out: bool = False,
) -> List[CfgNode]:
    """Fold single-use leftmost temporary assignments (e.g. `v2 = a(); v2 = lor(v2, b()); if lor(v2, c())`)
    while strictly preserving left-to-right evaluation order, then re-collapse `else { if ... }` into `elseif`."""
    tail = tail_nodes or []
    # First fold recursively in child blocks
    recursed: List[CfgNode] = []
    for idx, n in enumerate(nodes):
        child_tail = nodes[idx + 1 :] + tail
        if isinstance(n, IfNode):
            then_b = _fold_leftmost_temps(n.then_body, plain_local_set, child_tail, live_out)
            elifs_b = [(ec, _fold_leftmost_temps(eb, plain_local_set, child_tail, live_out)) for ec, eb in n.elifs]
            else_b = _fold_leftmost_temps(n.else_body, plain_local_set, child_tail, live_out)
            while len(else_b) == 1 and isinstance(else_b[0], IfNode):
                inner = else_b[0]
                elifs_b.append((inner.cond, inner.then_body))
                elifs_b.extend(inner.elifs)
                else_b = inner.else_body
            recursed.append(IfNode(cond=n.cond, then_body=then_b, elifs=elifs_b, else_body=else_b))
        elif isinstance(n, WhileNode):
            recursed.append(WhileNode(cond=n.cond, body=_fold_leftmost_temps(n.body, plain_local_set, [], True)))
        elif isinstance(n, StmtsNode):
            # Intra-StmtsNode fold: `v = A; v = op(v, B)` -> `v = op(A, B)`
            stmts = list(n.stmts)
            folded_s: List[Stmt] = []
            for st in stmts:
                if (
                    folded_s
                    and isinstance(st, AssignStmt)
                    and not st.is_ref_box
                    and st.target in plain_local_set
                    and isinstance(folded_s[-1], AssignStmt)
                    and not folded_s[-1].is_ref_box
                    and folded_s[-1].target == st.target
                    and _count_var_uses(st.value, st.target) == 1
                    and _is_leftmost_var_use(st.value, st.target)
                ):
                    prev_a = folded_s.pop()
                    assert isinstance(prev_a, AssignStmt)
                    folded_s.append(AssignStmt(st.target, _subst_var_once(st.value, st.target, prev_a.value), False))
                else:
                    folded_s.append(st)
            recursed.append(StmtsNode(folded_s))
        else:
            recursed.append(n)

    # Inter-node fold: `StmtsNode(..., v = A)` immediately before `IfNode(cond=op(v, B))` when v is dead afterwards
    out: List[CfgNode] = []
    i = 0
    while i < len(recursed):
        n = recursed[i]
        if isinstance(n, StmtsNode) and i + 1 < len(recursed) and isinstance(recursed[i + 1], IfNode):
            last_code_idx = -1
            for k in range(len(n.stmts) - 1, -1, -1):
                if not isinstance(n.stmts[k], LineStmt):
                    last_code_idx = k
                    break
            if last_code_idx >= 0:
                last_st = n.stmts[last_code_idx]
                if_node = recursed[i + 1]
                assert isinstance(if_node, IfNode)
                if (
                    isinstance(last_st, AssignStmt)
                    and not last_st.is_ref_box
                    and last_st.target in plain_local_set
                    and _count_var_uses(if_node.cond, last_st.target) == 1
                    and _is_leftmost_var_use(if_node.cond, last_st.target)
                    and all(_count_var_uses(ec, last_st.target) == 0 for ec, _ in if_node.elifs)
                ):
                    vn = last_st.target
                    after_live = _var_read_before_write_in_nodes(recursed[i + 2 :] + tail, vn, live_out)
                    branches = [if_node.then_body] + [eb for _, eb in if_node.elifs] + [if_node.else_body]
                    if not after_live and not any(_var_read_before_write_in_nodes(b, vn, after_live) for b in branches):
                        rem = n.stmts[:last_code_idx] + n.stmts[last_code_idx + 1 :]
                        if rem:
                            out.append(StmtsNode(rem))
                        new_cond = _subst_var_once(if_node.cond, vn, last_st.value)
                        out.append(
                            IfNode(
                                cond=new_cond,
                                then_body=if_node.then_body,
                                elifs=if_node.elifs,
                                else_body=if_node.else_body,
                            )
                        )
                        i += 2
                        continue
        out.append(n)
        i += 1
    return out


def _assign_label_names(ir_fn: IrFunction, nodes: List[CfgNode]) -> Dict[int, str]:
    """Assign deterministic, readable function-scoped label names (`<FnName>_<role>[_N]`)."""
    label_order: List[int] = []
    label_pos: Dict[int, int] = {}
    goto_positions: Dict[int, List[int]] = {}
    precedes_while: Set[int] = set()
    inside_while: Set[int] = set()
    seq_idx = 0

    def walk(seq: List[CfgNode], in_while: bool) -> None:
        nonlocal seq_idx
        for i, node in enumerate(seq):
            seq_idx += 1
            if isinstance(node, LabelNode):
                if node.pc not in label_pos:
                    label_order.append(node.pc)
                    label_pos[node.pc] = seq_idx
                if in_while:
                    inside_while.add(node.pc)
                if i + 1 < len(seq) and isinstance(seq[i + 1], WhileNode):
                    precedes_while.add(node.pc)
            elif isinstance(node, GotoNode):
                goto_positions.setdefault(node.target_pc, []).append(seq_idx)
            elif isinstance(node, IfNode):
                walk(node.then_body, in_while)
                for _ec, eb in node.elifs:
                    walk(eb, in_while)
                walk(node.else_body, in_while)
            elif isinstance(node, WhileNode):
                walk(node.body, True)

    walk(nodes, False)
    if not label_order:
        return {}

    roles: Dict[int, str] = {}
    for pc in label_order:
        bb = ir_fn.blocks.get(pc)
        term = bb.stmts[-1] if (bb is not None and bb.stmts) else None
        is_exit = isinstance(term, (ReturnStmt, GotoScriptStmt))
        is_backward = any(gpos > label_pos[pc] for gpos in goto_positions.get(pc, []))

        if pc in precedes_while or (is_backward and not is_exit):
            roles[pc] = "loop"
        elif is_exit:
            roles[pc] = "exit"
        elif pc in inside_while and isinstance(term, JumpStmt) and (
            term.target_pc in precedes_while or term.target_pc <= pc
        ):
            roles[pc] = "continue"
        else:
            roles[pc] = "merge"

    fn_prefix = sanitize_ident(ir_fn.scp.name)
    role_totals = Counter(roles.values())
    role_seen: Counter[str] = Counter()
    used_names: Set[str] = set()
    label_names: Dict[int, str] = {}

    for pc in label_order:
        role = roles[pc]
        if role_totals[role] == 1:
            cand = f"{fn_prefix}_{role}"
        else:
            role_seen[role] += 1
            cand = f"{fn_prefix}_{role}_{role_seen[role]}"
        while cand in used_names:
            role_seen[role] += 1
            cand = f"{fn_prefix}_{role}_{role_seen[role]}"
        used_names.add(cand)
        label_names[pc] = cand

    return label_names


def _emit_nodes(
    nodes: List[CfgNode],
    level: int,
    capture_r0: bool,
    is_fn_top: bool = False,
    inline_local_sites: Optional[Set[Tuple[int, int]]] = None,
    label_names: Optional[Dict[int, str]] = None,
) -> List[str]:
    indent = "    " * level
    lines: List[str] = []
    # prev_kind: None | "label" | "stmt" | "block" | "switch_setup" | "beat" | "local"
    prev_kind: Optional[str] = None

    for idx, node in enumerate(nodes):
        has_following_node = any(_node_has_code(n) for n in nodes[idx + 1 :])
        is_last_top = is_fn_top and (not has_following_node)
        next_code_node = next((n for n in nodes[idx + 1 :] if _node_has_code(n)), None)

        if isinstance(node, LabelNode):
            if prev_kind not in (None, "label"):
                _append_blank(lines)
            lname = label_names.get(node.pc, f"L_{node.pc:06X}") if label_names else f"L_{node.pc:06X}"
            lines.append(f"{indent}::{lname}::")
            prev_kind = "label"

        elif isinstance(node, GotoNode):
            if prev_kind not in (None, "label"):
                _append_blank(lines)
            lname = label_names.get(node.target_pc, f"L_{node.target_pc:06X}") if label_names else f"L_{node.target_pc:06X}"
            lines.append(f"{indent}goto {lname}")
            prev_kind = "stmt"

        elif isinstance(node, BreakNode):
            if prev_kind not in (None, "label"):
                _append_blank(lines)
            lines.append(f"{indent}break")
            prev_kind = "stmt"

        elif isinstance(node, StmtsNode):
            stmts = node.stmts
            for s_idx, st in enumerate(stmts):
                has_following_stmt = has_following_node or any(not isinstance(s, LineStmt) for s in stmts[s_idx + 1 :])
                if (
                    is_last_top
                    and not has_following_stmt
                    and isinstance(st, ReturnStmt)
                    and (
                        st.value is None
                        or (
                            isinstance(st.value, LiteralExpr)
                            and st.value.value.kind == ValueType.RAW
                            and st.value.value.raw == 0
                        )
                    )
                ):
                    continue

                is_line = isinstance(st, LineStmt)
                is_ret = isinstance(st, (ReturnStmt, GotoScriptStmt))
                is_beat = _is_beat_break_stmt(st)
                decl_loc = bool(is_fn_top and inline_local_sites and (idx, s_idx) in inline_local_sites)
                is_local = decl_loc and isinstance(st, AssignStmt) and not st.is_ref_box
                # Detect `_r0 = expr` immediately preceding `if _r0 == ... then`
                is_switch_setup = (
                    isinstance(st, RegAssignStmt)
                    and st.index == 0
                    and not any(not isinstance(s, LineStmt) for s in stmts[s_idx + 1 :])
                    and isinstance(next_code_node, IfNode)
                    and _expr_uses_r0(next_code_node.cond)
                )

                if not is_line:
                    if prev_kind == "block":
                        _append_blank(lines)
                    elif prev_kind == "beat" and not is_beat:
                        _append_blank(lines)
                    elif prev_kind == "local" and not is_local:
                        _append_blank(lines)
                    elif is_local and prev_kind not in (None, "label", "local"):
                        _append_blank(lines)
                    elif (is_ret or is_switch_setup) and prev_kind not in (None, "label"):
                        _append_blank(lines)

                emitted_st = _emit_stmt(
                    st,
                    indent,
                    capture_r0,
                    is_last_in_block=not has_following_stmt,
                    declare_local=decl_loc,
                )
                if emitted_st:
                    lines.extend(emitted_st)
                    if not is_line:
                        if is_switch_setup:
                            prev_kind = "switch_setup"
                        elif is_local:
                            prev_kind = "local"
                        elif is_beat:
                            prev_kind = "beat"
                        else:
                            prev_kind = "stmt"

        elif isinstance(node, IfNode):
            if prev_kind not in (None, "label", "switch_setup"):
                _append_blank(lines)
            lines.extend(_emit_cond_header(indent, "if", node.cond))
            prev_branch_lines = _emit_nodes(node.then_body, level + 1, capture_r0, label_names=label_names)
            lines.extend(prev_branch_lines)
            for ec, eb in node.elifs:
                if prev_branch_lines:
                    _append_blank(lines)
                lines.extend(_emit_cond_header(indent, "elseif", ec))
                prev_branch_lines = _emit_nodes(eb, level + 1, capture_r0, label_names=label_names)
                lines.extend(prev_branch_lines)
            if node.else_body:
                if node.elifs and prev_branch_lines:
                    _append_blank(lines)
                lines.append(f"{indent}else")
                lines.extend(_emit_nodes(node.else_body, level + 1, capture_r0, label_names=label_names))
            lines.append(f"{indent}end")
            prev_kind = "block"

        elif isinstance(node, WhileNode):
            if prev_kind not in (None, "label"):
                _append_blank(lines)
            if node.cond is None:
                lines.append(f"{indent}while true do")
            else:
                lines.extend(_emit_cond_header(indent, "while", node.cond, suffix="do"))
            lines.extend(_emit_nodes(node.body, level + 1, capture_r0, label_names=label_names))
            lines.append(f"{indent}end")
            prev_kind = "block"

    return lines


def generate_lua_function(
    ir_fn: IrFunction,
    *,
    sibling_fn_names: FrozenSet[str] = frozenset(),
) -> List[str]:
    fn = ir_fn.scp
    param_map = _build_param_rename_map(ir_fn, sibling_fn_names)
    tok_pmap = _ACTIVE_PARAM_MAP.set(param_map)
    try:
        params_s = ", ".join(_map_var_name(p) for p in ir_fn.params)
        lines: List[str] = [f"function {sanitize_ident(fn.name)}({params_s})"]

        # Default parameters (aligned to trailing parameters; keep raw literals for C++ signature scanner)
        default_lines: List[str] = []
        if fn.default_count > 0:
            first_def = fn.param_count - fn.default_count
            for di, tv in enumerate(fn.defaults):
                pidx = first_def + di
                if 0 <= pidx < fn.param_count:
                    pname = _map_var_name(f"arg{pidx}")
                    lit = format_tagged_literal(tv, symbolize_ids=False)
                    default_lines.append(f"    if {pname} == nil then {pname} = {lit} end")

        # Wrap non-varout parameters whose address is taken inside this function
        for pidx in range(fn.param_count):
            orig_name = f"arg{pidx}"
            if orig_name in ir_fn.ref_box_vars and pidx not in ir_fn.varout_params:
                out_name = _map_var_name(orig_name)
                default_lines.append(f"    {out_name} = sora.ref({out_name})")

        nodes = structure_function(ir_fn)
        capture_r0 = _needs_call_r0_capture(ir_fn)
        nodes = _fold_switch_r0(nodes, capture_r0, live_out=False)
        plain_local_candidates = {v for v in ir_fn.local_vars if v not in ir_fn.ref_box_vars}
        nodes = _fold_leftmost_temps(nodes, plain_local_candidates, live_out=False)

        # Hoist remaining locals and used registers to top of function (guarantees Lua 5.4 goto scope validity)
        decl_lines: List[str] = []
        emitted_regs = _collect_emitted_regs(nodes, capture_r0)
        for r in sorted(emitted_regs):
            decl_lines.append(f"    local _r{r} = 0")

        used_vars: Set[str] = set()
        _collect_vars_in_nodes(nodes, used_vars)
        plain_locals = [v for v in ir_fn.local_vars if v not in ir_fn.ref_box_vars and v in used_vars]
        ref_locals = [v for v in ir_fn.local_vars if v in ir_fn.ref_box_vars and v in used_vars]

        hoisted_plain, inline_local_sites = _plan_inline_locals(nodes, plain_locals)
        if hoisted_plain:
            # Declare in chunks of 12 for readability
            for pos in range(0, len(hoisted_plain), 12):
                chunk = hoisted_plain[pos:pos + 12]
                decl_lines.append("    local " + ", ".join(chunk))
        for rv in ref_locals:
            decl_lines.append(f"    local {rv} = sora.ref(0)")

        label_names = _assign_label_names(ir_fn, nodes)
        body_lines = _emit_nodes(
            nodes,
            1,
            capture_r0,
            is_fn_top=True,
            inline_local_sites=inline_local_sites,
            label_names=label_names,
        )

        sections = [s for s in (default_lines, decl_lines, body_lines) if s]
        for s_idx, sec in enumerate(sections):
            if s_idx > 0:
                lines.append("")
            lines.extend(sec)

        lines.append("end")
        return lines
    finally:
        _ACTIVE_PARAM_MAP.reset(tok_pmap)


def _collect_emitted_regs(nodes: List[CfgNode], capture_r0: bool) -> Set[int]:
    regs: Set[int] = set()
    if capture_r0:
        regs.add(0)

    def scan_e(e: Expr) -> None:
        if isinstance(e, RegExpr):
            regs.add(e.index)
        elif isinstance(e, DerefExpr):
            scan_e(e.target)
        elif isinstance(e, UnaryExpr):
            scan_e(e.operand)
        elif isinstance(e, BinaryExpr):
            scan_e(e.left)
            scan_e(e.right)
        elif isinstance(e, CallExpr):
            for a in e.args:
                scan_e(a)

    def scan_n(ns: List[CfgNode]) -> None:
        for n in ns:
            if isinstance(n, StmtsNode):
                for st in n.stmts:
                    if isinstance(st, RegAssignStmt):
                        regs.add(st.index)
                        scan_e(st.value)
                    elif isinstance(st, (AssignStmt, GlobalAssignStmt)):
                        scan_e(st.value)
                    elif isinstance(st, DerefAssignStmt):
                        scan_e(st.target)
                        scan_e(st.value)
                    elif isinstance(st, EvalCallStmt):
                        scan_e(st.call)
                    elif isinstance(st, ReturnStmt) and st.value is not None:
                        scan_e(st.value)
                    elif isinstance(st, GotoScriptStmt):
                        for a in st.args:
                            scan_e(a)
            elif isinstance(n, IfNode):
                scan_e(n.cond)
                scan_n(n.then_body)
                for c, b in n.elifs:
                    scan_e(c)
                    scan_n(b)
                scan_n(n.else_body)
            elif isinstance(n, WhileNode):
                if n.cond is not None:
                    scan_e(n.cond)
                scan_n(n.body)

    scan_n(nodes)
    return regs


def generate_lua_program(
    prog: ScpProgram,
    ir_funcs: List[IrFunction],
    profile: Optional[GameProfile] = None,
    signatures: Optional[Dict[str, CommandSignature]] = None,
    enums: Optional[Dict[str, EnumSpec]] = None,
    item_names: Optional[Dict[int, str]] = None,
    script_dir: Optional[str] = None,
    script_functions: Optional[Dict[Tuple[str, str, int], ScriptFunctionSignature]] = None,
) -> str:
    sibling_fn_names = frozenset(sanitize_ident(f.name) for f in prog.functions)
    local_fn_arities = {f.name: f.param_count for f in prog.functions}
    tok_ids = _ACTIVE_CHARA_ID_TO_NAME.set(profile.chara_id_to_name if profile is not None else {})
    tok_nosym = _ACTIVE_NO_CHARA_SYMBOL_CALLS.set(
        profile.no_chara_symbol_calls if profile is not None else frozenset()
    )
    tok_sigs = _ACTIVE_SIGNATURES.set(signatures or {})
    tok_enums = _ACTIVE_ENUMS.set(enums or {})
    tok_items = _ACTIVE_ITEM_NAMES.set(item_names or {})
    tok_sdir = _ACTIVE_SCRIPT_DIR.set(script_dir)
    tok_sfuncs = _ACTIVE_SCRIPT_FUNCTIONS.set(script_functions or {})
    tok_arities = _ACTIVE_LOCAL_FN_ARITIES.set(local_fn_arities)
    try:
        lines: List[str] = [
            f"-- Decompiled by scp2lua from {prog.name}",
            "",
        ]
        if prog.globals:
            lines.append("globals = {")
            for g in prog.globals:
                init = '""' if g.is_string else "0"
                lines.append(f"    {sanitize_ident(g.name)} = {init},")
            lines.append("}")
            lines.append("")

        emitted_count = 0
        for ir_fn in ir_funcs:
            if ir_fn.is_folded_wrapper:
                continue
            lines.extend(generate_lua_function(ir_fn, sibling_fn_names=sibling_fn_names))
            lines.append("")
            emitted_count += 1

        if emitted_count == 0 and not prog.globals:
            lines.append("-- (no non-wrapper functions)")
            lines.append("")

        return "\n".join(lines)
    finally:
        _ACTIVE_CHARA_ID_TO_NAME.reset(tok_ids)
        _ACTIVE_NO_CHARA_SYMBOL_CALLS.reset(tok_nosym)
        _ACTIVE_SIGNATURES.reset(tok_sigs)
        _ACTIVE_ENUMS.reset(tok_enums)
        _ACTIVE_ITEM_NAMES.reset(tok_items)
        _ACTIVE_SCRIPT_DIR.reset(tok_sdir)
        _ACTIVE_SCRIPT_FUNCTIONS.reset(tok_sfuncs)
        _ACTIVE_LOCAL_FN_ARITIES.reset(tok_arities)
