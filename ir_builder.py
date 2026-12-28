"""Exact stack-depth solver, calling-convention stripper, and IR builder for #scp."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set, Tuple

from .command_registry import ArgSlotSpec, CommandEntry, CommandRegistry, analyze_thin_wrapper
from .scp_parser import (
    GLOBAL_INDEX_MASK,
    GLOBAL_REF_MASK,
    Instruction,
    Opcode,
    ScpFunction,
    ScpProgram,
    TaggedValue,
    ValueType,
)


SCRIPT_FRAME_BYTES = 20  # fid(4) + retPc(4) + program*(8) + ScriptFrameMarker(4)
CALL_FRAME_BYTES = 8     # fid(4) + retPc(4)


class IrBuildError(ValueError):
    """Raised on stack-depth mismatch or malformed calling convention (Fail-Closed)."""


# --- Expression AST nodes ---

class Expr:
    pass


@dataclass(frozen=True)
class LiteralExpr(Expr):
    value: TaggedValue


@dataclass(frozen=True)
class VarExpr(Expr):
    name: str
    is_ref_box: bool = False  # True -> read as name.v


@dataclass(frozen=True)
class AddrOfExpr(Expr):
    name: str  # Passes the ref-box object itself (no .v)


@dataclass(frozen=True)
class GlobalExpr(Expr):
    index: int
    name: str


@dataclass(frozen=True)
class GlobalAddrExpr(Expr):
    index: int
    name: str


@dataclass(frozen=True)
class DerefExpr(Expr):
    target: Expr  # Reads target.v


@dataclass(frozen=True)
class RegExpr(Expr):
    index: int


@dataclass(frozen=True)
class UnaryExpr(Expr):
    op: Opcode
    operand: Expr


@dataclass(frozen=True)
class BinaryExpr(Expr):
    op: Opcode
    left: Expr
    right: Expr


@dataclass(frozen=True)
class CallExpr(Expr):
    kind: str  # "func", "script", "cmd", "sora"
    target: str
    args: Tuple[Expr, ...]
    script: str = ""
    group: int = 0
    command: int = 0
    return_type: str = "any"  # "bool" | "int" | "any"
    is_readonly: bool = False


# --- Statement IR nodes ---

class Stmt:
    pass


@dataclass
class LineStmt(Stmt):
    line: int


@dataclass
class AssignStmt(Stmt):
    target: str
    value: Expr
    is_ref_box: bool = False  # True -> target.v = value


@dataclass
class GlobalAssignStmt(Stmt):
    index: int
    name: str
    value: Expr


@dataclass
class DerefAssignStmt(Stmt):
    target: Expr  # target.v = value
    value: Expr


@dataclass
class RegAssignStmt(Stmt):
    index: int
    value: Expr


@dataclass
class EvalCallStmt(Stmt):
    call: CallExpr


@dataclass
class ReturnStmt(Stmt):
    value: Optional[Expr] = None


@dataclass
class GotoScriptStmt(Stmt):
    script: str
    func: str
    args: Tuple[Expr, ...]


@dataclass
class JumpStmt(Stmt):
    target_pc: int


@dataclass
class BranchStmt(Stmt):
    cond: Expr
    jump_if_true: bool
    true_pc: int
    false_pc: int


@dataclass
class BasicBlock:
    start_pc: int
    end_pc: int
    sp_in: int
    stmts: List[Stmt] = field(default_factory=list)
    succs: List[int] = field(default_factory=list)
    preds: List[int] = field(default_factory=list)


@dataclass
class IrFunction:
    scp: ScpFunction
    params: List[str]
    varout_params: Set[int]
    local_vars: List[str]
    ref_box_vars: Set[str]
    used_regs: Set[int]
    blocks: Dict[int, BasicBlock]
    block_order: List[int]
    entry_pc: int
    is_folded_wrapper: bool = False
    folded_entry: Optional[CommandEntry] = None


def _is_frame_header_pair(ins0: Instruction, ins1: Instruction, caller_fid: int) -> bool:
    return (
        ins0.opcode == Opcode.PUSH_IMMEDIATE
        and ins1.opcode == Opcode.PUSH_IMMEDIATE
        and ins0.value is not None
        and ins1.value is not None
        and ins0.value.kind == ValueType.RAW
        and ins1.value.kind == ValueType.RAW
        and ins0.value.raw == caller_fid
    )


def _solve_stack_depths(
    prog: ScpProgram, fn: ScpFunction
) -> Tuple[Dict[int, int], Set[int], Dict[int, Instruction]]:
    """Worklist pass computing exact sp_in (bytes) for every reachable instruction."""
    by_pc: Dict[int, Instruction] = {ins.pc: ins for ins in fn.instructions}
    if not fn.instructions:
        return {}, set(), by_pc

    entry_pc = fn.instructions[0].pc
    entry_sp = fn.param_count * 4
    sp_in: Dict[int, int] = {entry_pc: entry_sp}
    block_starts: Set[int] = {entry_pc}
    queue: deque[int] = deque([entry_pc])

    while queue:
        pc = queue.popleft()
        ins = by_pc.get(pc)
        if ins is None:
            continue
        sp = sp_in[pc]
        op = ins.opcode
        next_pc = pc + ins.size
        succs: List[Tuple[int, int]] = []

        if op == Opcode.PUSH_IMMEDIATE:
            succs.append((next_pc, sp + ins.imm_size))
        elif op == Opcode.POP:
            succs.append((next_pc, sp - ins.operand))
        elif op == Opcode.POP_VALUES:
            succs.append((next_pc, sp - ins.operand * 4))
        elif op in (Opcode.PUSH_LOCAL, Opcode.PUSH_DEREFERENCE, Opcode.PUSH_ADDRESS, Opcode.PUSH_GLOBAL, Opcode.PUSH_REGISTER):
            succs.append((next_pc, sp + 4))
        elif op in (Opcode.STORE_LOCAL, Opcode.STORE_DEREFERENCE, Opcode.STORE_GLOBAL, Opcode.STORE_REGISTER):
            succs.append((next_pc, sp - 4))
        elif op in (
            Opcode.ADD, Opcode.SUBTRACT, Opcode.MULTIPLY, Opcode.DIVIDE, Opcode.MODULO,
            Opcode.EQUAL, Opcode.NOT_EQUAL, Opcode.GREATER, Opcode.GREATER_EQUAL,
            Opcode.LESS, Opcode.LESS_EQUAL, Opcode.BIT_AND, Opcode.BIT_OR,
            Opcode.LOGICAL_AND, Opcode.LOGICAL_OR,
        ):
            succs.append((next_pc, sp - 4))
        elif op in (Opcode.NEGATE, Opcode.NOT, Opcode.BIT_NOT, Opcode.LINE, Opcode.COMMAND, Opcode.DEBUG):
            succs.append((next_pc, sp))
        elif op == Opcode.PUSH_FRAME:
            succs.append((next_pc, sp + SCRIPT_FRAME_BYTES))
        elif op == Opcode.CALL_FUNCTION:
            callee = prog.function_by_index(ins.operand)
            delta = CALL_FRAME_BYTES + callee.param_count * 4
            succs.append((next_pc, sp - delta))
        elif op == Opcode.CALL_SCRIPT:
            delta = SCRIPT_FRAME_BYTES + ins.argc * 4
            succs.append((next_pc, sp - delta))
        elif op == Opcode.JUMP:
            tgt = ins.operand
            if tgt not in by_pc:
                raise IrBuildError(f"{prog.name}:{fn.name} @ 0x{pc:X}: jump target 0x{tgt:X} outside function")
            block_starts.add(tgt)
            succs.append((tgt, sp))
        elif op in (Opcode.JUMP_IF_TRUE, Opcode.JUMP_IF_FALSE):
            tgt = ins.operand
            if tgt not in by_pc:
                raise IrBuildError(f"{prog.name}:{fn.name} @ 0x{pc:X}: branch target 0x{tgt:X} outside function")
            block_starts.add(tgt)
            if next_pc in by_pc:
                block_starts.add(next_pc)
            succs.append((tgt, sp - 4))
            succs.append((next_pc, sp - 4))
        elif op in (Opcode.RETURN, Opcode.GOTO_SCRIPT):
            pass
        else:
            raise IrBuildError(f"{prog.name}:{fn.name} @ 0x{pc:X}: unhandled opcode {op}")

        for npc, nsp in succs:
            if nsp < 0:
                raise IrBuildError(
                    f"{prog.name}:{fn.name} @ 0x{pc:X} ({op.name}): negative stack depth {nsp} (from sp={sp})"
                )
            if npc not in by_pc:
                continue
            if npc in sp_in:
                if sp_in[npc] != nsp:
                    raise IrBuildError(
                        f"{prog.name}:{fn.name} @ 0x{npc:X}: stack depth conflict {sp_in[npc]} vs {nsp} (from 0x{pc:X})"
                    )
            else:
                sp_in[npc] = nsp
                queue.append(npc)

    return sp_in, block_starts, by_pc


def _slot_name(addr: int, param_count: int) -> Tuple[str, bool, int]:
    """Map absolute stack byte offset to (var_name, is_param, index)."""
    slot = addr // 4
    if slot < param_count:
        pidx = (param_count - 1) - slot
        return (f"arg{pidx}", True, pidx)
    return (f"v{slot - param_count}", False, slot - param_count)


@dataclass
class _StackSlot:
    addr: int
    size: int  # 4 or 20 (SCRIPT_FRAME_BYTES)
    kind: str  # "expr", "call_fid", "call_retpc", "script_frame"
    expr: Optional[Expr] = None
    raw_val: int = 0


def _expr_is_pure(e: Expr) -> bool:
    if isinstance(e, (LiteralExpr, VarExpr, AddrOfExpr, GlobalExpr, GlobalAddrExpr, RegExpr)):
        return True
    if isinstance(e, DerefExpr):
        return _expr_is_pure(e.target)
    if isinstance(e, UnaryExpr):
        return _expr_is_pure(e.operand)
    if isinstance(e, BinaryExpr):
        return _expr_is_pure(e.left) and _expr_is_pure(e.right)
    return False


def _expr_is_readonly(e: Expr) -> bool:
    """Return True iff evaluating `e` has zero verified side effects (pure ops + verified readonly commands)."""
    if isinstance(e, (LiteralExpr, VarExpr, AddrOfExpr, GlobalExpr, GlobalAddrExpr, RegExpr)):
        return True
    if isinstance(e, DerefExpr):
        return _expr_is_readonly(e.target)
    if isinstance(e, UnaryExpr):
        return _expr_is_readonly(e.operand)
    if isinstance(e, BinaryExpr):
        return _expr_is_readonly(e.left) and _expr_is_readonly(e.right)
    if isinstance(e, CallExpr):
        return e.is_readonly and all(_expr_is_readonly(a) for a in e.args)
    return False


def _expr_uses_var(e: Expr, name: str) -> bool:
    if isinstance(e, (VarExpr, AddrOfExpr)):
        return e.name == name
    if isinstance(e, DerefExpr):
        return _expr_uses_var(e.target, name)
    if isinstance(e, UnaryExpr):
        return _expr_uses_var(e.operand, name)
    if isinstance(e, BinaryExpr):
        return _expr_uses_var(e.left, name) or _expr_uses_var(e.right, name)
    if isinstance(e, CallExpr):
        return any(_expr_uses_var(a, name) for a in e.args)
    return False


def _expr_uses_reg(e: Expr, reg: int) -> bool:
    if isinstance(e, RegExpr):
        return e.index == reg
    if isinstance(e, DerefExpr):
        return _expr_uses_reg(e.target, reg)
    if isinstance(e, UnaryExpr):
        return _expr_uses_reg(e.operand, reg)
    if isinstance(e, BinaryExpr):
        return _expr_uses_reg(e.left, reg) or _expr_uses_reg(e.right, reg)
    if isinstance(e, CallExpr):
        return any(_expr_uses_reg(a, reg) for a in e.args)
    return False


def _expr_uses_global(e: Expr) -> bool:
    if isinstance(e, (GlobalExpr, GlobalAddrExpr, DerefExpr)):
        return True
    if isinstance(e, UnaryExpr):
        return _expr_uses_global(e.operand)
    if isinstance(e, BinaryExpr):
        return _expr_uses_global(e.left) or _expr_uses_global(e.right)
    if isinstance(e, CallExpr):
        return True
    return False


def build_ir_function(
    prog: ScpProgram,
    fn: ScpFunction,
    registry: CommandRegistry,
    folded_wrappers: Dict[int, CommandEntry],
    emit_lines: bool = False,
) -> IrFunction:
    if fn.index in folded_wrappers:
        return IrFunction(
            scp=fn,
            params=[f"arg{i}" for i in range(fn.param_count)],
            varout_params=set(fn.varout_params),
            local_vars=[],
            ref_box_vars=set(),
            used_regs=set(),
            blocks={},
            block_order=[],
            entry_pc=fn.code_offset,
            is_folded_wrapper=True,
            folded_entry=folded_wrappers[fn.index],
        )

    sp_in, block_starts, by_pc = _solve_stack_depths(prog, fn)
    if not fn.instructions or fn.instructions[0].pc not in sp_in:
        return IrFunction(
            scp=fn,
            params=[f"arg{i}" for i in range(fn.param_count)],
            varout_params=set(fn.varout_params),
            local_vars=[],
            ref_box_vars=set(),
            used_regs=set(),
            blocks={},
            block_order=[],
            entry_pc=fn.code_offset,
        )

    # Identify all local addresses referenced by address-of, local load/store, or live across block entries
    addressed_addrs: Set[int] = set()
    referenced_addrs: Set[int] = set()
    varout_set = set(fn.varout_params)
    for pidx in varout_set:
        addr = (fn.param_count - 1 - pidx) * 4
        addressed_addrs.add(addr)
        referenced_addrs.add(addr)

    # First pass over reachable instructions to collect referenced_addrs & addressed_addrs
    for ins in fn.instructions:
        if ins.pc not in sp_in:
            continue
        sp = sp_in[ins.pc]
        op = ins.opcode
        if op == Opcode.PUSH_ADDRESS:
            # PUSH_ADDRESS operand is u32 signed offset relative to sp
            off = ins.operand if ins.operand < 0x80000000 else ins.operand - 0x100000000
            addr = sp + off
            addressed_addrs.add(addr)
            referenced_addrs.add(addr)
        elif op in (Opcode.PUSH_LOCAL, Opcode.PUSH_DEREFERENCE):
            addr = sp + ins.operand
            referenced_addrs.add(addr)
        elif op in (Opcode.STORE_LOCAL, Opcode.STORE_DEREFERENCE):
            addr = sp - 4 + ins.operand
            referenced_addrs.add(addr)

    # Mark slots live at any block entry (above parameter area) as referenced so cross-block temps survive
    for bpc in block_starts:
        if bpc not in sp_in:
            continue
        bsp = sp_in[bpc]
        for addr in range(fn.param_count * 4, bsp, 4):
            referenced_addrs.add(addr)

    # Partition reachable instructions into basic blocks
    sorted_starts = sorted(pc for pc in block_starts if pc in sp_in)
    start_set = set(sorted_starts)
    raw_blocks: Dict[int, List[Instruction]] = {}
    for bpc in sorted_starts:
        b_insns: List[Instruction] = []
        pc = bpc
        while pc in by_pc and pc in sp_in:
            if pc != bpc and pc in start_set:
                break
            ins = by_pc[pc]
            b_insns.append(ins)
            if ins.opcode in (Opcode.JUMP, Opcode.JUMP_IF_TRUE, Opcode.JUMP_IF_FALSE, Opcode.RETURN, Opcode.GOTO_SCRIPT):
                break
            pc += ins.size
        raw_blocks[bpc] = b_insns

    # Identify all raw call-header PCs in each block so we never mistake them for local variable stores
    # We detect them dynamically on the stack as well, plus mark locals/regs used
    local_var_set: Set[str] = set()
    ref_box_vars: Set[str] = set()
    used_regs: Set[int] = set()
    for addr in sorted(addressed_addrs):
        vname, is_param, _ = _slot_name(addr, fn.param_count)
        ref_box_vars.add(vname)
        if not is_param:
            local_var_set.add(vname)
    for addr in sorted(referenced_addrs):
        vname, is_param, _ = _slot_name(addr, fn.param_count)
        if not is_param:
            local_var_set.add(vname)

    blocks: Dict[int, BasicBlock] = {}

    for bpc in sorted_starts:
        b_insns = raw_blocks[bpc]
        bsp = sp_in[bpc]
        end_pc = b_insns[-1].pc + b_insns[-1].size if b_insns else bpc
        bb = BasicBlock(start_pc=bpc, end_pc=end_pc, sp_in=bsp)

        # Initialize stack slots live at block entry
        stack: List[_StackSlot] = []
        for addr in range(0, bsp, 4):
            vname, is_param, pidx = _slot_name(addr, fn.param_count)
            is_ref = vname in ref_box_vars
            if is_param and pidx in varout_set:
                # Parameter already holds a ref-box passed in by caller
                stack.append(_StackSlot(addr=addr, size=4, kind="expr", expr=VarExpr(vname, is_ref_box=False)))
            else:
                stack.append(_StackSlot(addr=addr, size=4, kind="expr", expr=VarExpr(vname, is_ref_box=is_ref)))

        cur_sp = bsp

        def flush_if_needed(predicate, limit: Optional[int] = None) -> None:
            """Materialize any pending expression on stack[:limit] that matches predicate before a mutation."""
            end_idx = len(stack) if limit is None else min(limit, len(stack))
            for idx_s in range(end_idx):
                s = stack[idx_s]
                if s.kind == "expr" and s.expr is not None and not isinstance(s.expr, (LiteralExpr, VarExpr, AddrOfExpr)):
                    if predicate(s.expr):
                        vname, is_param, _ = _slot_name(s.addr, fn.param_count)
                        if not is_param:
                            local_var_set.add(vname)
                        is_ref = vname in ref_box_vars
                        bb.stmts.append(AssignStmt(vname, s.expr, is_ref_box=is_ref))
                        stack[idx_s] = _StackSlot(
                            addr=s.addr, size=4, kind="expr", expr=VarExpr(vname, is_ref_box=is_ref)
                        )

        def flush_all_live_before_branch(target_sp: int) -> None:
            """Ensure any modified stack slot surviving into successor block is stored into its named slot."""
            for idx_s, s in enumerate(stack):
                if s.addr >= target_sp:
                    break
                if s.kind != "expr" or s.expr is None:
                    continue
                vname, is_param, pidx = _slot_name(s.addr, fn.param_count)
                is_ref = vname in ref_box_vars and not (is_param and pidx in varout_set)
                expected = VarExpr(vname, is_ref_box=is_ref)
                if s.expr != expected:
                    if not is_param:
                        local_var_set.add(vname)
                    bb.stmts.append(AssignStmt(vname, s.expr, is_ref_box=is_ref))
                    stack[idx_s] = _StackSlot(addr=s.addr, size=4, kind="expr", expr=expected)

        def push_expr(expr: Expr) -> None:
            nonlocal cur_sp
            addr = cur_sp
            stack.append(_StackSlot(addr=addr, size=4, kind="expr", expr=expr))
            cur_sp += 4

        def pop_expr() -> Expr:
            nonlocal cur_sp
            if not stack:
                raise IrBuildError(f"{prog.name}:{fn.name} @ 0x{bpc:X}: stack underflow")
            s = stack.pop()
            cur_sp -= s.size
            assert s.expr is not None, f"popped non-expr slot {s.kind}"
            return s.expr

        i = 0
        while i < len(b_insns):
            ins = b_insns[i]
            op = ins.opcode

            if op == Opcode.LINE:
                if emit_lines:
                    bb.stmts.append(LineStmt(ins.operand))
                i += 1
                continue

            if op == Opcode.DEBUG:
                i += 1
                continue

            # Detect CallFunction 8-byte frame header: PUSH_IMM raw(caller_fid), PUSH_IMM raw(ret_pc)
            if (
                i + 1 < len(b_insns)
                and _is_frame_header_pair(b_insns[i], b_insns[i + 1], fn.index)
                and b_insns[i + 1].value is not None
                and fn.code_offset <= b_insns[i + 1].value.raw <= fn.code_end
            ):
                stack.append(_StackSlot(addr=cur_sp, size=4, kind="call_fid", raw_val=b_insns[i].value.raw))
                cur_sp += 4
                stack.append(_StackSlot(addr=cur_sp, size=4, kind="call_retpc", raw_val=b_insns[i + 1].value.raw))
                cur_sp += 4
                i += 2
                continue

            if op == Opcode.PUSH_IMMEDIATE:
                assert ins.value is not None
                tv = ins.value
                # Check for global reference passed to varout (positive int with 0x0F000000 bits & not negative)
                if (
                    tv.kind == ValueType.INT
                    and tv.int_val > 0
                    and (tv.int_val & GLOBAL_REF_MASK) == GLOBAL_REF_MASK
                    and (tv.int_val & GLOBAL_INDEX_MASK) < len(prog.globals)
                ):
                    gidx = tv.int_val & GLOBAL_INDEX_MASK
                    push_expr(GlobalAddrExpr(gidx, prog.globals[gidx].name))
                else:
                    push_expr(LiteralExpr(tv))
                i += 1
                continue

            if op == Opcode.PUSH_FRAME:
                stack.append(_StackSlot(addr=cur_sp, size=SCRIPT_FRAME_BYTES, kind="script_frame", raw_val=ins.operand))
                cur_sp += SCRIPT_FRAME_BYTES
                i += 1
                continue

            if op == Opcode.PUSH_LOCAL:
                addr = cur_sp + ins.operand
                vname, is_param, pidx = _slot_name(addr, fn.param_count)
                # If the slot is currently live on our stack with a materialized expr, flush it first so order is exact
                slot_idx = _find_slot_index(stack, addr)
                if slot_idx is not None and stack[slot_idx].kind == "expr":
                    existing = stack[slot_idx].expr
                    is_ref = vname in ref_box_vars and not (is_param and pidx in varout_set)
                    expected = VarExpr(vname, is_ref_box=is_ref)
                    if existing is not None and existing != expected:
                        if not is_param:
                            local_var_set.add(vname)
                        bb.stmts.append(AssignStmt(vname, existing, is_ref_box=is_ref))
                        stack[slot_idx] = _StackSlot(addr=addr, size=4, kind="expr", expr=expected)
                    push_expr(expected)
                else:
                    is_ref = vname in ref_box_vars and not (is_param and pidx in varout_set)
                    push_expr(VarExpr(vname, is_ref_box=is_ref))
                i += 1
                continue

            if op == Opcode.PUSH_ADDRESS:
                off = ins.operand if ins.operand < 0x80000000 else ins.operand - 0x100000000
                addr = cur_sp + off
                vname, is_param, pidx = _slot_name(addr, fn.param_count)
                slot_idx = _find_slot_index(stack, addr)
                if slot_idx is not None and stack[slot_idx].kind == "expr":
                    existing = stack[slot_idx].expr
                    expected = VarExpr(vname, is_ref_box=True)
                    if existing is not None and existing != expected:
                        if not is_param:
                            local_var_set.add(vname)
                        bb.stmts.append(AssignStmt(vname, existing, is_ref_box=True))
                        stack[slot_idx] = _StackSlot(addr=addr, size=4, kind="expr", expr=expected)
                push_expr(AddrOfExpr(vname))
                i += 1
                continue

            if op == Opcode.PUSH_DEREFERENCE:
                addr = cur_sp + ins.operand
                vname, is_param, pidx = _slot_name(addr, fn.param_count)
                slot_idx = _find_slot_index(stack, addr)
                if slot_idx is not None and stack[slot_idx].kind == "expr" and stack[slot_idx].expr is not None:
                    base_expr = stack[slot_idx].expr
                    # If it's a varout param holding a ref box, Deref reads base_expr.v
                    push_expr(DerefExpr(base_expr))
                else:
                    push_expr(DerefExpr(VarExpr(vname, is_ref_box=False)))
                i += 1
                continue

            if op == Opcode.STORE_LOCAL:
                val = pop_expr()
                addr = cur_sp + ins.operand  # cur_sp already decremented by 4!
                vname, is_param, pidx = _slot_name(addr, fn.param_count)
                flush_if_needed(lambda e, vn=vname: _expr_uses_var(e, vn))
                is_ref = vname in ref_box_vars and not (is_param and pidx in varout_set)
                if not is_param:
                    local_var_set.add(vname)
                bb.stmts.append(AssignStmt(vname, val, is_ref_box=is_ref))
                slot_idx = _find_slot_index(stack, addr)
                if slot_idx is not None:
                    stack[slot_idx] = _StackSlot(addr=addr, size=4, kind="expr", expr=VarExpr(vname, is_ref_box=is_ref))
                i += 1
                continue

            if op == Opcode.STORE_DEREFERENCE:
                val = pop_expr()
                addr = cur_sp + ins.operand  # cur_sp already decremented by 4!
                vname, is_param, pidx = _slot_name(addr, fn.param_count)
                # Deref store may alias any ref-boxed local or global
                flush_if_needed(lambda e: True)
                slot_idx = _find_slot_index(stack, addr)
                if slot_idx is not None and stack[slot_idx].kind == "expr" and stack[slot_idx].expr is not None:
                    target_expr = stack[slot_idx].expr
                else:
                    target_expr = VarExpr(vname, is_ref_box=False)
                bb.stmts.append(DerefAssignStmt(target_expr, val))
                i += 1
                continue

            if op == Opcode.PUSH_GLOBAL:
                gidx = ins.operand
                gname = prog.globals[gidx].name if gidx < len(prog.globals) else f"global_{gidx}"
                push_expr(GlobalExpr(gidx, gname))
                i += 1
                continue

            if op == Opcode.STORE_GLOBAL:
                val = pop_expr()
                gidx = ins.operand
                gname = prog.globals[gidx].name if gidx < len(prog.globals) else f"global_{gidx}"
                flush_if_needed(_expr_uses_global)
                bb.stmts.append(GlobalAssignStmt(gidx, gname, val))
                i += 1
                continue

            if op == Opcode.PUSH_REGISTER:
                ridx = ins.operand
                used_regs.add(ridx)
                push_expr(RegExpr(ridx))
                i += 1
                continue

            if op == Opcode.STORE_REGISTER:
                val = pop_expr()
                ridx = ins.operand
                used_regs.add(ridx)
                flush_if_needed(lambda e, r=ridx: _expr_uses_reg(e, r))
                bb.stmts.append(RegAssignStmt(ridx, val))
                i += 1
                continue

            if op in (Opcode.POP, Opcode.POP_VALUES):
                bytes_to_pop = ins.operand if op == Opcode.POP else ins.operand * 4
                rem = bytes_to_pop
                while rem > 0:
                    if not stack:
                        raise IrBuildError(f"{prog.name}:{fn.name} @ 0x{ins.pc:X}: pop underflow")
                    s = stack.pop()
                    cur_sp -= s.size
                    rem -= s.size
                    # Side-effecting call expressions shouldn't be dropped silently
                    if s.kind == "expr" and isinstance(s.expr, CallExpr):
                        bb.stmts.append(EvalCallStmt(s.expr))
                if rem != 0:
                    raise IrBuildError(f"{prog.name}:{fn.name} @ 0x{ins.pc:X}: unaligned pop remainder {rem}")
                i += 1
                continue

            if op in (
                Opcode.ADD, Opcode.SUBTRACT, Opcode.MULTIPLY, Opcode.DIVIDE, Opcode.MODULO,
                Opcode.EQUAL, Opcode.NOT_EQUAL, Opcode.GREATER, Opcode.GREATER_EQUAL,
                Opcode.LESS, Opcode.LESS_EQUAL, Opcode.BIT_AND, Opcode.BIT_OR,
                Opcode.LOGICAL_AND, Opcode.LOGICAL_OR,
            ):
                right = pop_expr()
                left = pop_expr()
                push_expr(BinaryExpr(op, left, right))
                i += 1
                continue

            if op in (Opcode.NEGATE, Opcode.NOT, Opcode.BIT_NOT):
                val = pop_expr()
                push_expr(UnaryExpr(op, val))
                i += 1
                continue

            if op == Opcode.CALL_FUNCTION:
                callee = prog.function_by_index(ins.operand)
                args = [pop_expr() for _ in range(callee.param_count)]
                # Pop 8-byte call header (retPc, callerFid)
                if len(stack) < 2:
                    raise IrBuildError(f"{prog.name}:{fn.name} @ 0x{ins.pc:X}: missing call frame header")
                s_ret = stack.pop()
                cur_sp -= s_ret.size
                s_fid = stack.pop()
                cur_sp -= s_fid.size
                if callee.index in folded_wrappers:
                    entry = folded_wrappers[callee.index]
                    if entry.is_readonly:
                        flush_if_needed(lambda e: not _expr_is_readonly(e) or _expr_uses_reg(e, 0))
                    else:
                        flush_if_needed(lambda e: not _expr_is_pure(e) or _expr_uses_global(e) or _expr_uses_reg(e, 0))
                    call = CallExpr(
                        kind="sora",
                        target=entry.full_name,
                        args=tuple(args),
                        group=entry.group,
                        command=entry.command,
                        return_type=entry.return_type,
                        is_readonly=entry.is_readonly,
                    )
                else:
                    flush_if_needed(lambda e: not _expr_is_pure(e) or _expr_uses_global(e) or _expr_uses_reg(e, 0))
                    call = CallExpr(kind="func", target=callee.name, args=tuple(args))
                # Lookahead: if next instruction is PUSH_REGISTER 0 (skipping LINE), fold directly as return expr
                next_non_line = _peek_non_line(b_insns, i + 1)
                if (
                    next_non_line is not None
                    and b_insns[next_non_line].opcode == Opcode.PUSH_REGISTER
                    and b_insns[next_non_line].operand == 0
                ):
                    push_expr(call)
                    i = next_non_line + 1
                else:
                    bb.stmts.append(EvalCallStmt(call))
                    i += 1
                continue

            if op == Opcode.CALL_SCRIPT:
                args = [pop_expr() for _ in range(ins.argc)]
                if not stack or stack[-1].kind != "script_frame":
                    raise IrBuildError(f"{prog.name}:{fn.name} @ 0x{ins.pc:X}: missing PushFrame before CallScript")
                sf = stack.pop()
                cur_sp -= sf.size
                flush_if_needed(lambda e: not _expr_is_pure(e) or _expr_uses_global(e) or _expr_uses_reg(e, 0))
                call = CallExpr(
                    kind="script",
                    target=ins.func_name,
                    script=ins.script_name,
                    args=tuple(args),
                )
                next_non_line = _peek_non_line(b_insns, i + 1)
                if (
                    next_non_line is not None
                    and b_insns[next_non_line].opcode == Opcode.PUSH_REGISTER
                    and b_insns[next_non_line].operand == 0
                ):
                    push_expr(call)
                    i = next_non_line + 1
                else:
                    bb.stmts.append(EvalCallStmt(call))
                    i += 1
                continue

            if op == Opcode.GOTO_SCRIPT:
                args = [pop_expr() for _ in range(ins.argc)]
                bb.stmts.append(GotoScriptStmt(ins.script_name, ins.func_name, tuple(args)))
                i += 1
                break

            if op == Opcode.COMMAND:
                # Thread::Argument(0) is top of stack; arguments stay on stack until following POP
                if len(stack) < ins.argc:
                    raise IrBuildError(f"{prog.name}:{fn.name} @ 0x{ins.pc:X}: insufficient args for CMD")
                below_limit = len(stack) - ins.argc
                cmd_ret_type = registry.get_return_type(ins.group, ins.command)
                cmd_readonly = registry.is_readonly(ins.group, ins.command)
                # Flush any items strictly BELOW the command's arguments that could be clobbered or reordered
                if cmd_readonly:
                    flush_if_needed(
                        lambda e: not _expr_is_readonly(e) or _expr_uses_reg(e, 0),
                        limit=below_limit,
                    )
                else:
                    flush_if_needed(
                        lambda e: not _expr_is_pure(e) or _expr_uses_global(e) or _expr_uses_reg(e, 0),
                        limit=below_limit,
                    )
                args = [stack[len(stack) - 1 - k].expr for k in range(ins.argc)]
                assert all(a is not None for a in args)
                entry = registry.lookup_inline(ins.group, ins.command)
                inline_ok = entry is not None and (
                    entry.is_variadic
                    or (
                        len(entry.arg_map) == ins.argc
                        and all(a.kind == "param" and a.value == idx for idx, a in enumerate(entry.arg_map))
                    )
                )
                if inline_ok and entry is not None:
                    call = CallExpr(
                        kind="sora",
                        target=entry.full_name,
                        args=tuple(args),  # type: ignore[arg-type]
                        group=ins.group,
                        command=ins.command,
                        return_type=entry.return_type,
                        is_readonly=entry.is_readonly,
                    )
                else:
                    call = CallExpr(
                        kind="cmd",
                        target="sora.cmd",
                        args=tuple(args),  # type: ignore[arg-type]
                        group=ins.group,
                        command=ins.command,
                        return_type=cmd_ret_type,
                        is_readonly=cmd_readonly,
                    )
                # Check if immediately followed by POP(argc*4) + PUSH_REGISTER 0
                p1 = _peek_non_line(b_insns, i + 1)
                consumed = False
                if p1 is not None and (
                    (b_insns[p1].opcode == Opcode.POP and b_insns[p1].operand == ins.argc * 4)
                    or (b_insns[p1].opcode == Opcode.POP_VALUES and b_insns[p1].operand == ins.argc)
                ):
                    p2 = _peek_non_line(b_insns, p1 + 1)
                    if p2 is not None and b_insns[p2].opcode == Opcode.PUSH_REGISTER and b_insns[p2].operand == 0:
                        for _ in range(ins.argc):
                            s = stack.pop()
                            cur_sp -= s.size
                        push_expr(call)
                        i = p2 + 1
                        consumed = True
                if not consumed:
                    bb.stmts.append(EvalCallStmt(call))
                    # Mark argument slots as already evaluated so following POP won't re-emit CallExprs
                    for k in range(ins.argc):
                        s_old = stack[below_limit + k]
                        stack[below_limit + k] = _StackSlot(addr=s_old.addr, size=s_old.size, kind="consumed_arg")
                    i += 1
                continue

            if op == Opcode.JUMP:
                tgt = ins.operand
                flush_all_live_before_branch(sp_in[tgt])
                bb.stmts.append(JumpStmt(tgt))
                bb.succs.append(tgt)
                i += 1
                break

            if op in (Opcode.JUMP_IF_TRUE, Opcode.JUMP_IF_FALSE):
                cond = pop_expr()
                tgt = ins.operand
                fall = ins.pc + ins.size
                flush_all_live_before_branch(cur_sp)
                if op == Opcode.JUMP_IF_TRUE:
                    bb.stmts.append(BranchStmt(cond=cond, jump_if_true=True, true_pc=tgt, false_pc=fall))
                    bb.succs.extend([tgt, fall])
                else:
                    bb.stmts.append(BranchStmt(cond=cond, jump_if_true=False, true_pc=fall, false_pc=tgt))
                    bb.succs.extend([fall, tgt])
                i += 1
                break

            if op == Opcode.RETURN:
                # Fold immediately preceding `RegAssignStmt(0, expr)` into `return expr`
                ret_val: Optional[Expr] = None
                if bb.stmts and isinstance(bb.stmts[-1], RegAssignStmt) and bb.stmts[-1].index == 0:
                    ret_val = bb.stmts.pop().value
                bb.stmts.append(ReturnStmt(ret_val))
                i += 1
                break

            raise IrBuildError(f"{prog.name}:{fn.name} @ 0x{ins.pc:X}: unexpected opcode {op}")

        # Implicit fallthrough to next basic block
        if not bb.stmts or not isinstance(bb.stmts[-1], (JumpStmt, BranchStmt, ReturnStmt, GotoScriptStmt)):
            fall = end_pc
            if fall in sp_in:
                flush_all_live_before_branch(sp_in[fall])
                bb.stmts.append(JumpStmt(fall))
                bb.succs.append(fall)

        blocks[bpc] = bb

    # Populate predecessor lists
    for bpc, bb in blocks.items():
        for spc in bb.succs:
            if spc in blocks and bpc not in blocks[spc].preds:
                blocks[spc].preds.append(bpc)

    # Sort locals numerically (v0, v1, v2, ...)
    sorted_locals = sorted(local_var_set, key=lambda s: int(s[1:]) if s.startswith("v") and s[1:].isdigit() else 99999)

    ir_fn = IrFunction(
        scp=fn,
        params=[f"arg{i}" for i in range(fn.param_count)],
        varout_params=varout_set,
        local_vars=sorted_locals,
        ref_box_vars=ref_box_vars,
        used_regs=used_regs,
        blocks=blocks,
        block_order=sorted_starts,
        entry_pc=sorted_starts[0],
    )
    _fold_cfg_leftmost_temps(ir_fn)
    return ir_fn


def _collect_expr_vars(expr: Expr, out: Set[str]) -> None:
    if isinstance(expr, (VarExpr, AddrOfExpr)):
        out.add(expr.name)
    elif isinstance(expr, DerefExpr):
        _collect_expr_vars(expr.target, out)
    elif isinstance(expr, UnaryExpr):
        _collect_expr_vars(expr.operand, out)
    elif isinstance(expr, BinaryExpr):
        _collect_expr_vars(expr.left, out)
        _collect_expr_vars(expr.right, out)
    elif isinstance(expr, CallExpr):
        for arg in expr.args:
            _collect_expr_vars(arg, out)


def _count_expr_var_uses(expr: Expr, vname: str) -> int:
    if isinstance(expr, (VarExpr, AddrOfExpr)):
        return 1 if expr.name == vname else 0
    if isinstance(expr, DerefExpr):
        return _count_expr_var_uses(expr.target, vname)
    if isinstance(expr, UnaryExpr):
        return _count_expr_var_uses(expr.operand, vname)
    if isinstance(expr, BinaryExpr):
        return _count_expr_var_uses(expr.left, vname) + _count_expr_var_uses(expr.right, vname)
    if isinstance(expr, CallExpr):
        return sum(_count_expr_var_uses(arg, vname) for arg in expr.args)
    return 0


def _is_leftmost_expr_var_use(expr: Expr, vname: str) -> bool:
    """Return True iff `VarExpr(vname)` is the very first evaluated subexpression of `expr`."""
    if isinstance(expr, VarExpr):
        return expr.name == vname and not expr.is_ref_box
    if isinstance(expr, UnaryExpr):
        return _is_leftmost_expr_var_use(expr.operand, vname)
    if isinstance(expr, BinaryExpr):
        return _is_leftmost_expr_var_use(expr.left, vname)
    return False


def _subst_leftmost_expr_var(expr: Expr, vname: str, replacement: Expr) -> Expr:
    if isinstance(expr, VarExpr) and expr.name == vname and not expr.is_ref_box:
        return replacement
    if isinstance(expr, UnaryExpr):
        return UnaryExpr(expr.op, _subst_leftmost_expr_var(expr.operand, vname, replacement))
    if isinstance(expr, BinaryExpr):
        return BinaryExpr(expr.op, _subst_leftmost_expr_var(expr.left, vname, replacement), expr.right)
    return expr


def _fold_cfg_leftmost_temps(ir_fn: IrFunction) -> None:
    """Fold dead intra-block leftmost temporary spills before CFG structuring using exact CFG liveness."""
    plain_locals = {v for v in ir_fn.local_vars if v not in ir_fn.ref_box_vars}
    if not plain_locals or not ir_fn.blocks or not ir_fn.block_order:
        return

    blocks = ir_fn.blocks
    block_use: Dict[int, Set[str]] = {}
    block_def: Dict[int, Set[str]] = {}
    for bpc, bb in blocks.items():
        use_b: Set[str] = set()
        def_b: Set[str] = set()
        for st in bb.stmts:
            reads: Set[str] = set()
            if isinstance(st, AssignStmt):
                _collect_expr_vars(st.value, reads)
                if st.is_ref_box:
                    reads.add(st.target)
                use_b |= reads - def_b
                if not st.is_ref_box:
                    def_b.add(st.target)
            elif isinstance(st, GlobalAssignStmt):
                _collect_expr_vars(st.value, reads)
                use_b |= reads - def_b
            elif isinstance(st, DerefAssignStmt):
                _collect_expr_vars(st.target, reads)
                _collect_expr_vars(st.value, reads)
                use_b |= reads - def_b
            elif isinstance(st, RegAssignStmt):
                _collect_expr_vars(st.value, reads)
                use_b |= reads - def_b
            elif isinstance(st, EvalCallStmt):
                _collect_expr_vars(st.call, reads)
                use_b |= reads - def_b
            elif isinstance(st, ReturnStmt):
                if st.value is not None:
                    _collect_expr_vars(st.value, reads)
                use_b |= reads - def_b
            elif isinstance(st, GotoScriptStmt):
                for arg in st.args:
                    _collect_expr_vars(arg, reads)
                use_b |= reads - def_b
            elif isinstance(st, BranchStmt):
                _collect_expr_vars(st.cond, reads)
                use_b |= reads - def_b
        block_use[bpc] = use_b
        block_def[bpc] = def_b

    live_in: Dict[int, Set[str]] = {bpc: set() for bpc in blocks}
    live_out: Dict[int, Set[str]] = {bpc: set() for bpc in blocks}
    changed = True
    while changed:
        changed = False
        for bpc in reversed(ir_fn.block_order):
            out_s: Set[str] = set()
            for spc in blocks[bpc].succs:
                if spc in live_in:
                    out_s |= live_in[spc]
            in_s = block_use[bpc] | (out_s - block_def[bpc])
            if out_s != live_out[bpc] or in_s != live_in[bpc]:
                live_out[bpc] = out_s
                live_in[bpc] = in_s
                changed = True

    for bpc in ir_fn.block_order:
        bb = blocks[bpc]
        if not bb.stmts:
            continue
        folded_any = True
        while folded_any:
            folded_any = False
            # Step A: fold adjacent same-target `v = E1; v = op(v, E2)` (skipping LineStmt)
            stmts = bb.stmts
            new_stmts: List[Stmt] = []
            prev_code_idx: Optional[int] = None
            for st in stmts:
                if isinstance(st, LineStmt):
                    new_stmts.append(st)
                    continue
                if (
                    prev_code_idx is not None
                    and isinstance(st, AssignStmt)
                    and not st.is_ref_box
                    and st.target in plain_locals
                ):
                    prev_st = new_stmts[prev_code_idx]
                    if (
                        isinstance(prev_st, AssignStmt)
                        and not prev_st.is_ref_box
                        and prev_st.target == st.target
                        and _count_expr_var_uses(st.value, st.target) == 1
                        and _is_leftmost_expr_var_use(st.value, st.target)
                    ):
                        merged = AssignStmt(
                            st.target,
                            _subst_leftmost_expr_var(st.value, st.target, prev_st.value),
                            is_ref_box=False,
                        )
                        new_stmts.pop(prev_code_idx)
                        new_stmts.append(merged)
                        prev_code_idx = len(new_stmts) - 1
                        folded_any = True
                        continue
                new_stmts.append(st)
                prev_code_idx = len(new_stmts) - 1
            bb.stmts = new_stmts

            # Step B: fold last non-LineStmt `v = E1` directly into terminal `BranchStmt(op(v, E2))` when v is dead out
            if bb.stmts and isinstance(bb.stmts[-1], BranchStmt):
                branch = bb.stmts[-1]
                last_code_idx = -1
                for idx in range(len(bb.stmts) - 2, -1, -1):
                    if not isinstance(bb.stmts[idx], LineStmt):
                        last_code_idx = idx
                        break
                if last_code_idx >= 0:
                    last_st = bb.stmts[last_code_idx]
                    if (
                        isinstance(last_st, AssignStmt)
                        and not last_st.is_ref_box
                        and last_st.target in plain_locals
                        and last_st.target not in live_out[bpc]
                        and _count_expr_var_uses(branch.cond, last_st.target) == 1
                        and _is_leftmost_expr_var_use(branch.cond, last_st.target)
                    ):
                        bb.stmts[-1] = BranchStmt(
                            cond=_subst_leftmost_expr_var(branch.cond, last_st.target, last_st.value),
                            jump_if_true=branch.jump_if_true,
                            true_pc=branch.true_pc,
                            false_pc=branch.false_pc,
                        )
                        bb.stmts.pop(last_code_idx)
                        folded_any = True


def _find_slot_index(stack: List[_StackSlot], addr: int) -> Optional[int]:
    for idx, s in enumerate(stack):
        if s.addr == addr:
            return idx
    return None


def _peek_non_line(insns: List[Instruction], start_idx: int) -> Optional[int]:
    j = start_idx
    while j < len(insns) and insns[j].opcode == Opcode.LINE:
        j += 1
    return j if j < len(insns) else None


def build_ir_program(
    prog: ScpProgram, registry: CommandRegistry, emit_lines: bool = False
) -> List[IrFunction]:
    """Identify validated thin wrappers and build IR for all functions in prog."""
    folded_wrappers: Dict[int, CommandEntry] = {}
    for fn in prog.functions:
        res = analyze_thin_wrapper(fn)
        if res is None:
            continue
        g, c, _argc, arg_map = res
        entry = registry.lookup_wrapper(g, c, arg_map)
        if entry is not None:
            folded_wrappers[fn.index] = entry

    return [build_ir_function(prog, fn, registry, folded_wrappers, emit_lines=emit_lines) for fn in prog.functions]
