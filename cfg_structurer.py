"""CFG dominator analysis and structured control-flow recovery with lossless Lua 5.4 goto fallback."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Tuple

from .ir_builder import (
    BasicBlock,
    BinaryExpr,
    BranchStmt,
    Expr,
    GotoScriptStmt,
    IrFunction,
    JumpStmt,
    LineStmt,
    LiteralExpr,
    ReturnStmt,
    Stmt,
    UnaryExpr,
    _expr_is_pure,
)
from .scp_parser import Opcode, ValueType


class CfgNode:
    pass


@dataclass
class StmtsNode(CfgNode):
    stmts: List[Stmt]


@dataclass
class LabelNode(CfgNode):
    pc: int


@dataclass
class GotoNode(CfgNode):
    target_pc: int


@dataclass
class BreakNode(CfgNode):
    pass


@dataclass
class IfNode(CfgNode):
    cond: Expr
    then_body: List[CfgNode]
    elifs: List[Tuple[Expr, List[CfgNode]]] = field(default_factory=list)
    else_body: List[CfgNode] = field(default_factory=list)


@dataclass
class WhileNode(CfgNode):
    cond: Optional[Expr]  # None => while true do
    body: List[CfgNode]


def _negate_cond(expr: Expr) -> Expr:
    if isinstance(expr, UnaryExpr) and expr.op == Opcode.NOT:
        return expr.operand
    return UnaryExpr(Opcode.NOT, expr)


def _compute_dominators(blocks: Dict[int, BasicBlock], entry: int, order: List[int]) -> Dict[int, Set[int]]:
    all_nodes = set(order)
    dom: Dict[int, Set[int]] = {n: set(all_nodes) for n in order}
    dom[entry] = {entry}
    changed = True
    while changed:
        changed = False
        for n in order:
            if n == entry:
                continue
            preds = [p for p in blocks[n].preds if p in dom]
            if not preds:
                new_dom = {n}
            else:
                new_dom = set.intersection(*(dom[p] for p in preds)) | {n}
            if new_dom != dom[n]:
                dom[n] = new_dom
                changed = True
    return dom


def _compute_post_dominators(blocks: Dict[int, BasicBlock], order: List[int]) -> Tuple[Dict[int, Set[int]], Dict[int, Optional[int]]]:
    """Compute post-dominators and immediate post-dominator (ipdom) using a virtual EXIT sentinel (-1)."""
    EXIT = -1
    all_nodes = set(order) | {EXIT}
    pdom: Dict[int, Set[int]] = {n: set(all_nodes) for n in order}
    pdom[EXIT] = {EXIT}

    # Build reverse CFG successors (nodes with no succs connect to EXIT)
    succs_ext: Dict[int, List[int]] = {}
    for n in order:
        s = [x for x in blocks[n].succs if x in blocks]
        succs_ext[n] = s if s else [EXIT]

    rev_order = list(reversed(order))
    changed = True
    while changed:
        changed = False
        for n in rev_order:
            new_pdom = set.intersection(*(pdom[s] for s in succs_ext[n])) | {n}
            if new_pdom != pdom[n]:
                pdom[n] = new_pdom
                changed = True

    ipdom: Dict[int, Optional[int]] = {}
    for n in order:
        strict = pdom[n] - {n}
        # Immediate post-dominator is the unique node in strict that is post-dominated by all others in strict
        # (equivalently has the largest pdom set size among strict post-dominators)
        best: Optional[int] = None
        best_size = -1
        for cand in strict:
            sz = len(pdom[cand])
            if sz > best_size:
                best_size = sz
                best = cand
        ipdom[n] = None if best == EXIT else best
    return pdom, ipdom


def _natural_loop_nodes(blocks: Dict[int, BasicBlock], header: int, back_preds: List[int]) -> Set[int]:
    loop: Set[int] = {header}
    stack = list(back_preds)
    while stack:
        node = stack.pop()
        if node not in loop:
            loop.add(node)
            for p in blocks[node].preds:
                if p in blocks and p not in loop:
                    stack.append(p)
    return loop


def _is_terminal_block(bb: BasicBlock) -> bool:
    return bool(bb.stmts) and isinstance(bb.stmts[-1], (ReturnStmt, GotoScriptStmt))


def structure_function(ir_fn: IrFunction) -> List[CfgNode]:
    """Convert an IrFunction's basic-block CFG into structured Lua AST nodes with lossless goto fallback."""
    if not ir_fn.blocks or not ir_fn.block_order:
        return []

    blocks = ir_fn.blocks
    order = ir_fn.block_order
    entry = ir_fn.entry_pc
    dom = _compute_dominators(blocks, entry, order)
    pdom, ipdom = _compute_post_dominators(blocks, order)

    # Identify natural loops keyed by header_pc -> (loop_nodes, exit_pc)
    loops: Dict[int, Tuple[Set[int], Optional[int]]] = {}
    for h in order:
        back_preds = [p for p in blocks[h].preds if p in dom and h in dom[p]]
        if not back_preds:
            continue
        lnodes = _natural_loop_nodes(blocks, h, back_preds)
        # Collect unique exit targets outside lnodes
        exits: Set[int] = set()
        for n in lnodes:
            for s in blocks[n].succs:
                if s not in lnodes:
                    exits.add(s)
        exit_pc = next(iter(exits)) if len(exits) == 1 else ipdom.get(h)
        if exit_pc is None:
            hterm = blocks[h].stmts[-1] if blocks[h].stmts else None
            if isinstance(hterm, BranchStmt):
                h_exit: Optional[int] = None
                if hterm.true_pc in lnodes and hterm.false_pc not in lnodes:
                    h_exit = hterm.false_pc
                elif hterm.false_pc in lnodes and hterm.true_pc not in lnodes:
                    h_exit = hterm.true_pc
                if h_exit is not None and all(
                    s == h_exit or (s in blocks and _is_terminal_block(blocks[s])) for s in exits
                ):
                    exit_pc = h_exit
        # Also include break-tail blocks dominated by header h that sit before exit_pc
        # (e.g., switch/if arms inside a while loop that run cleanup then break to exit_pc)
        if exit_pc is not None:
            extended = set(lnodes)
            changed_ext = True
            while changed_ext:
                changed_ext = False
                for n in list(extended):
                    for s in blocks[n].succs:
                        if (
                            s not in extended
                            and s != exit_pc
                            and s in blocks
                            and h in dom.get(s, set())
                            and exit_pc not in dom.get(s, set())
                        ):
                            extended.add(s)
                            changed_ext = True
            lnodes = extended
        loops[h] = (lnodes, exit_pc)

    def _run_structure(forbidden_inline: Set[int]) -> List[CfgNode]:
        emitted: Set[int] = set()
        needed_labels: Set[int] = set()

        def body_stmts(bb: BasicBlock) -> List[Stmt]:
            if bb.stmts and isinstance(bb.stmts[-1], (JumpStmt, BranchStmt)):
                return list(bb.stmts[:-1])
            return list(bb.stmts)

        def emit_edge(target_pc: int, fallthrough_pc: Optional[int], loop_exit: Optional[int]) -> List[CfgNode]:
            if fallthrough_pc is not None and target_pc == fallthrough_pc:
                return []
            if loop_exit is not None and target_pc == loop_exit:
                return [BreakNode()]
            if target_pc not in blocks:
                return []
            needed_labels.add(target_pc)
            return [GotoNode(target_pc)]

        def can_inline_branch(
            target_pc: int,
            merge_pc: Optional[int],
            allowed: Optional[Set[int]],
            extra_owned_preds: Optional[Set[int]] = None,
        ) -> bool:
            if target_pc == merge_pc or target_pc in emitted or target_pc not in blocks:
                return False
            if target_pc in forbidden_inline:
                return False
            if allowed is not None and target_pc not in allowed:
                return False
            preds = [p for p in blocks[target_pc].preds if p in blocks]
            if target_pc in loops:
                lnodes, _ = loops[target_pc]
                preds = [p for p in preds if p not in lnodes]
            if extra_owned_preds is not None:
                return set(preds).issubset(extra_owned_preds)
            return len(preds) <= 1

        def match_or_chain(
            head_pc: int,
            head_term: BranchStmt,
            stop_pc: Optional[int],
            allowed: Optional[Set[int]],
            loop_header: Optional[int],
        ) -> Tuple[List[int], Expr, int, int]:
            """Collapse consecutive pure single-pred branches sharing the same target into `c0 or c1 or ...`.

            Handles both:
              - true-shared:  if c0 -> T else b1; if c1 -> T else b2; ... => (c0 or c1 ...), T, F_last
              - false-shared: if c0 -> b1 else F; if c1 -> b2 else F; ... => (not c0 or not c1 ...), F, T_last
            """
            # Direction 1: shared true_pc, chaining along false_pc
            chain: List[int] = [head_pc]
            cond: Expr = head_term.cond
            shared_t = head_term.true_pc
            nxt = head_term.false_pc
            while (
                nxt in blocks
                and nxt not in emitted
                and nxt not in forbidden_inline
                and nxt != stop_pc
                and nxt != loop_header
                and nxt != shared_t
                and nxt not in chain
                and (allowed is None or nxt in allowed)
            ):
                nbb = blocks[nxt]
                if body_stmts(nbb) or not nbb.stmts or not isinstance(nbb.stmts[-1], BranchStmt):
                    break
                npreds = [p for p in nbb.preds if p in blocks]
                if len(npreds) != 1 or npreds[0] != chain[-1]:
                    break
                nterm = nbb.stmts[-1]
                if nterm.true_pc != shared_t or not _expr_is_pure(nterm.cond):
                    break
                chain.append(nxt)
                cond = BinaryExpr(Opcode.LOGICAL_OR, cond, nterm.cond)
                nxt = nterm.false_pc
            if len(chain) > 1:
                return chain, cond, shared_t, nxt

            # Direction 2: shared false_pc, chaining along true_pc
            chain2: List[int] = [head_pc]
            cond2: Expr = _negate_cond(head_term.cond)
            shared_f = head_term.false_pc
            nxt2 = head_term.true_pc
            while (
                nxt2 in blocks
                and nxt2 not in emitted
                and nxt2 not in forbidden_inline
                and nxt2 != stop_pc
                and nxt2 != loop_header
                and nxt2 != shared_f
                and nxt2 not in chain2
                and (allowed is None or nxt2 in allowed)
            ):
                nbb = blocks[nxt2]
                if body_stmts(nbb) or not nbb.stmts or not isinstance(nbb.stmts[-1], BranchStmt):
                    break
                npreds = [p for p in nbb.preds if p in blocks]
                if len(npreds) != 1 or npreds[0] != chain2[-1]:
                    break
                nterm = nbb.stmts[-1]
                if nterm.false_pc != shared_f or not _expr_is_pure(nterm.cond):
                    break
                chain2.append(nxt2)
                cond2 = BinaryExpr(Opcode.LOGICAL_OR, cond2, _negate_cond(nterm.cond))
                nxt2 = nterm.true_pc
            if len(chain2) > 1:
                return chain2, cond2, shared_f, nxt2

            return [head_pc], head_term.cond, head_term.true_pc, head_term.false_pc

        MAX_NEST_DEPTH = 40

        def emit_region(
            start_pc: int,
            stop_pc: Optional[int],
            allowed: Optional[Set[int]],
            loop_header: Optional[int],
            loop_exit: Optional[int],
            depth: int = 0,
        ) -> List[CfgNode]:
            out: List[CfgNode] = []
            cur: Optional[int] = start_pc

            while cur is not None and cur != stop_pc:
                if cur not in blocks or (allowed is not None and cur not in allowed):
                    out.extend(emit_edge(cur, stop_pc, loop_exit))
                    break
                if cur != start_pc and stop_pc is not None and start_pc not in dom.get(cur, set()):
                    out.extend(emit_edge(cur, stop_pc, loop_exit))
                    break
                if cur in forbidden_inline and depth > 0:
                    out.extend(emit_edge(cur, stop_pc, loop_exit))
                    break
                if cur in emitted:
                    out.extend(emit_edge(cur, stop_pc, loop_exit))
                    break

                # Handle natural while loop when entering a new loop header
                if cur in loops and cur != loop_header and cur not in forbidden_inline and depth < MAX_NEST_DEPTH:
                    lnodes, lexit = loops[cur]
                    bb = blocks[cur]
                    term = bb.stmts[-1] if bb.stmts else None
                    pre = body_stmts(bb)
                    if (
                        isinstance(term, BranchStmt)
                        and lexit is not None
                        and not (lnodes & forbidden_inline)
                        and (
                            (term.true_pc in lnodes and term.false_pc == lexit)
                            or (term.false_pc in lnodes and term.true_pc == lexit)
                        )
                    ):
                        emitted.add(cur)
                        out.append(LabelNode(cur))
                        if term.true_pc in lnodes and term.false_pc == lexit:
                            wcond = term.cond
                            wbody_start = term.true_pc
                        else:
                            wcond = _negate_cond(term.cond)
                            wbody_start = term.false_pc
                        inner_allowed = lnodes if allowed is None else (lnodes & allowed)
                        wbody = emit_region(wbody_start, cur, inner_allowed, cur, lexit, depth + 1)
                        for lpc in order:
                            if lpc in inner_allowed and lpc not in emitted:
                                if wbody and not _always_terminates(wbody):
                                    needed_labels.add(cur)
                                    wbody.append(GotoNode(cur))
                                wbody.extend(emit_region(lpc, cur, inner_allowed, cur, lexit, depth + 1))
                        if not pre:
                            out.append(WhileNode(cond=wcond, body=wbody))
                        else:
                            guarded_body: List[CfgNode] = [
                                StmtsNode(pre),
                                IfNode(cond=_negate_cond(wcond), then_body=[BreakNode()]),
                            ]
                            guarded_body.extend(wbody)
                            out.append(WhileNode(cond=None, body=guarded_body))
                        cur = lexit
                        continue

                # Regular basic block emission
                emitted.add(cur)
                bb = blocks[cur]
                out.append(LabelNode(cur))
                pre = body_stmts(bb)
                if pre:
                    out.append(StmtsNode(pre))

                term = bb.stmts[-1] if bb.stmts else None
                if term is None or isinstance(term, (ReturnStmt, GotoScriptStmt)):
                    break

                if isinstance(term, JumpStmt):
                    nxt = term.target_pc
                    if nxt == stop_pc:
                        break
                    if loop_exit is not None and nxt == loop_exit:
                        out.append(BreakNode())
                        break
                    if (
                        nxt not in emitted
                        and (allowed is None or nxt in allowed)
                        and (stop_pc is None or (start_pc in dom.get(nxt, set()) and nxt not in forbidden_inline))
                    ):
                        cur = nxt
                        continue
                    out.extend(emit_edge(nxt, stop_pc, loop_exit))
                    break

                if isinstance(term, BranchStmt):
                    chain, br_cond, t_pc, f_pc = match_or_chain(cur, term, stop_pc, allowed, loop_header)
                    owned_preds = set(chain) if len(chain) > 1 else None
                    if len(chain) > 1:
                        for cpc in chain[1:]:
                            emitted.add(cpc)

                    merge = ipdom.get(cur)
                    if merge is not None and allowed is not None and merge not in allowed:
                        merge = stop_pc
                    if merge is None:
                        merge = stop_pc

                    can_nest = depth < MAX_NEST_DEPTH

                    if can_nest and t_pc == merge and can_inline_branch(f_pc, merge, allowed):
                        f_body = emit_region(f_pc, merge, allowed, loop_header, loop_exit, depth + 1)
                        out.append(IfNode(cond=_negate_cond(br_cond), then_body=f_body))
                        cur = merge
                        continue

                    if can_nest and f_pc == merge and can_inline_branch(t_pc, merge, allowed, owned_preds):
                        t_body = emit_region(t_pc, merge, allowed, loop_header, loop_exit, depth + 1)
                        out.append(IfNode(cond=br_cond, then_body=t_body))
                        cur = merge
                        continue

                    t_ok = can_nest and can_inline_branch(t_pc, merge, allowed, owned_preds)
                    f_ok = can_nest and can_inline_branch(f_pc, merge, allowed)
                    if t_ok and f_ok:
                        t_body = emit_region(t_pc, merge, allowed, loop_header, loop_exit, depth + 1)
                        # Preserve depth for else-branch when it collapses into flat `elseif` chain,
                        # while keeping depth >= 1 so forbidden_inline labels are never emitted inside else_body.
                        f_is_elif = (
                            f_pc in blocks
                            and not body_stmts(blocks[f_pc])
                            and bool(blocks[f_pc].stmts)
                            and isinstance(blocks[f_pc].stmts[-1], BranchStmt)
                        )
                        f_body = emit_region(
                            f_pc, merge, allowed, loop_header, loop_exit, max(1, depth) if f_is_elif else depth + 1
                        )
                        out.append(_make_if_node(br_cond, t_body, f_body))
                        cur = merge
                        continue

                    if t_ok and not f_ok:
                        if f_pc in pdom.get(t_pc, set()) or f_pc == loop_exit:
                            t_body = emit_region(t_pc, f_pc, allowed, loop_header, loop_exit, depth + 1)
                            out.append(IfNode(cond=br_cond, then_body=t_body))
                            cur = f_pc
                            continue
                        f_edge = emit_edge(f_pc, None, loop_exit)
                        if f_edge:
                            out.append(IfNode(cond=_negate_cond(br_cond), then_body=f_edge))
                        cur = t_pc
                        continue

                    if f_ok and not t_ok:
                        if t_pc in pdom.get(f_pc, set()) or t_pc == loop_exit:
                            f_body = emit_region(f_pc, t_pc, allowed, loop_header, loop_exit, depth + 1)
                            out.append(IfNode(cond=_negate_cond(br_cond), then_body=f_body))
                            cur = t_pc
                            continue
                        t_edge = emit_edge(t_pc, None, loop_exit)
                        if t_edge:
                            out.append(IfNode(cond=br_cond, then_body=t_edge))
                        cur = f_pc
                        continue

                    t_edge = emit_edge(t_pc, None, loop_exit)
                    if t_edge:
                        out.append(IfNode(cond=br_cond, then_body=t_edge))
                    cur = f_pc
                    continue

                break

            return out

        nodes = emit_region(entry, None, None, None, None)

        # Guarantee 100% of reachable blocks are emitted even in irreducible CFGs
        for bpc in order:
            if bpc not in emitted:
                nodes.extend(emit_region(bpc, None, None, None, None))

        return _finalize_cfg_nodes(nodes, blocks)

    def _emit_flat_fallback() -> List[CfgNode]:
        """Provably valid Lua 5.4 top-level label/goto CFG fallback (depth 0 everywhere)."""
        out: List[CfgNode] = []
        for idx, bpc in enumerate(order):
            bb = blocks[bpc]
            out.append(LabelNode(bpc))
            pre = list(bb.stmts[:-1]) if (bb.stmts and isinstance(bb.stmts[-1], (JumpStmt, BranchStmt))) else list(bb.stmts)
            if pre:
                out.append(StmtsNode(pre))
            next_pc = order[idx + 1] if idx + 1 < len(order) else None
            term = bb.stmts[-1] if bb.stmts else None
            if isinstance(term, JumpStmt):
                if term.target_pc != next_pc:
                    out.append(GotoNode(term.target_pc))
            elif isinstance(term, BranchStmt):
                out.append(IfNode(cond=term.cond, then_body=[GotoNode(term.true_pc)]))
                if term.false_pc != next_pc:
                    out.append(GotoNode(term.false_pc))
        return _finalize_cfg_nodes(out, blocks)

    # Iteratively pin any label that was illegally targeted across Lua 5.4 block boundaries
    forbidden: Set[int] = set()
    for _ in range(16):
        nodes = _run_structure(forbidden)
        illegal = _find_illegal_gotos(nodes)
        if not illegal:
            return nodes
        if illegal.issubset(forbidden):
            break
        forbidden |= illegal

    return _emit_flat_fallback()


def _find_illegal_gotos(nodes: List[CfgNode]) -> Set[int]:
    """Return set of target_pc labels violated by Lua 5.4 goto visibility rules.

    In Lua 5.4 (with all locals hoisted to function top), `goto L` in scope S is valid
    iff `::L::` is declared in S or an enclosing ancestor scope of S.
    """
    label_scope: Dict[int, Tuple[int, ...]] = {}
    gotos: List[Tuple[int, Tuple[int, ...]]] = []
    scope_counter = 0

    def walk(seq: List[CfgNode], scope_path: Tuple[int, ...]) -> None:
        nonlocal scope_counter
        for n in seq:
            if isinstance(n, LabelNode):
                label_scope[n.pc] = scope_path
            elif isinstance(n, GotoNode):
                gotos.append((n.target_pc, scope_path))
            elif isinstance(n, IfNode):
                scope_counter += 1
                walk(n.then_body, scope_path + (scope_counter,))
                for _ec, eb in n.elifs:
                    scope_counter += 1
                    walk(eb, scope_path + (scope_counter,))
                if n.else_body:
                    scope_counter += 1
                    walk(n.else_body, scope_path + (scope_counter,))
            elif isinstance(n, WhileNode):
                scope_counter += 1
                walk(n.body, scope_path + (scope_counter,))

    walk(nodes, (0,))
    illegal: Set[int] = set()
    for target_pc, goto_path in gotos:
        lpath = label_scope.get(target_pc)
        if lpath is None:
            illegal.add(target_pc)
        elif len(lpath) > len(goto_path) or goto_path[: len(lpath)] != lpath:
            illegal.add(target_pc)
    return illegal


def _make_if_node(cond: Expr, then_body: List[CfgNode], else_body: List[CfgNode]) -> IfNode:
    """Fold `else { if c2 then b2 else b3 }` into clean elseif chains."""
    stripped_else = [n for n in else_body if not isinstance(n, LabelNode)]
    if len(stripped_else) == 1 and isinstance(stripped_else[0], IfNode) and len(else_body) == 1:
        inner = stripped_else[0]
        elifs = [(inner.cond, inner.then_body)] + list(inner.elifs)
        return IfNode(cond=cond, then_body=then_body, elifs=elifs, else_body=inner.else_body)
    return IfNode(cond=cond, then_body=then_body, else_body=else_body)


def _always_terminates(seq: List[CfgNode]) -> bool:
    """Return True iff every control path through `seq` exits via return/goto_script/break/goto."""
    if not seq:
        return False
    last = seq[-1]
    if isinstance(last, (GotoNode, BreakNode)):
        return True
    if isinstance(last, StmtsNode) and last.stmts:
        return isinstance(last.stmts[-1], (ReturnStmt, GotoScriptStmt))
    if isinstance(last, IfNode) and last.else_body:
        return (
            _always_terminates(last.then_body)
            and all(_always_terminates(eb) for _ec, eb in last.elifs)
            and _always_terminates(last.else_body)
        )
    return False


def _const_bool(expr: Expr) -> Optional[bool]:
    if isinstance(expr, LiteralExpr):
        tv = expr.value
        if tv.kind == ValueType.INT:
            return tv.int_val != 0
        if tv.kind == ValueType.FLOAT:
            return int(tv.float_val) != 0
        return False
    return None


def _single_exit_stmt(bb: BasicBlock) -> Optional[Stmt]:
    """Return the sole ReturnStmt/GotoScriptStmt if bb contains no other executable statements."""
    code = [st for st in bb.stmts if not isinstance(st, LineStmt)]
    if len(code) == 1 and isinstance(code[0], (ReturnStmt, GotoScriptStmt)):
        return code[0]
    return None


def _has_any_label(node: CfgNode) -> bool:
    if isinstance(node, LabelNode):
        return True
    if isinstance(node, IfNode):
        return (
            any(_has_any_label(n) for n in node.then_body)
            or any(any(_has_any_label(n) for n in eb) for _, eb in node.elifs)
            or any(_has_any_label(n) for n in node.else_body)
        )
    if isinstance(node, WhileNode):
        return any(_has_any_label(n) for n in node.body)
    return False


def _eliminate_fallthrough_gotos(nodes: List[CfgNode], fallthrough_label: Optional[int]) -> List[CfgNode]:
    """Drop redundant `goto L` statements whose immediate fallthrough target is already `::L::`."""
    out: List[CfgNode] = []
    count = len(nodes)
    for idx, node in enumerate(nodes):
        next_lbl: Optional[int] = fallthrough_label
        for j in range(idx + 1, count):
            nxt = nodes[j]
            if isinstance(nxt, LabelNode):
                next_lbl = nxt.pc
                break
            if isinstance(nxt, StmtsNode) and not any(not isinstance(st, LineStmt) for st in nxt.stmts):
                continue
            next_lbl = None
            break

        if isinstance(node, GotoNode):
            if next_lbl == node.target_pc:
                continue
            out.append(node)
        elif isinstance(node, IfNode):
            out.append(
                IfNode(
                    cond=node.cond,
                    then_body=_eliminate_fallthrough_gotos(node.then_body, next_lbl),
                    elifs=[(ec, _eliminate_fallthrough_gotos(eb, next_lbl)) for ec, eb in node.elifs],
                    else_body=_eliminate_fallthrough_gotos(node.else_body, next_lbl),
                )
            )
        elif isinstance(node, WhileNode):
            # Falling off the end of a while body loops back to the header, never to outer next_lbl
            out.append(WhileNode(cond=node.cond, body=_eliminate_fallthrough_gotos(node.body, None)))
        else:
            out.append(node)
    return out


def _inline_single_exit_gotos(nodes: List[CfgNode], blocks: Dict[int, BasicBlock]) -> List[CfgNode]:
    """Inline `goto L` directly as `return ...` / `goto_script` when target block is a single exit stmt."""
    out: List[CfgNode] = []
    for node in nodes:
        if isinstance(node, GotoNode):
            bb = blocks.get(node.target_pc)
            exit_st = _single_exit_stmt(bb) if bb is not None else None
            if exit_st is not None:
                out.append(StmtsNode([exit_st]))
                continue
            out.append(node)
        elif isinstance(node, IfNode):
            out.append(
                IfNode(
                    cond=node.cond,
                    then_body=_inline_single_exit_gotos(node.then_body, blocks),
                    elifs=[(ec, _inline_single_exit_gotos(eb, blocks)) for ec, eb in node.elifs],
                    else_body=_inline_single_exit_gotos(node.else_body, blocks),
                )
            )
        elif isinstance(node, WhileNode):
            out.append(WhileNode(cond=node.cond, body=_inline_single_exit_gotos(node.body, blocks)))
        else:
            out.append(node)
    return out


def _collect_goto_targets(nodes: List[CfgNode]) -> Set[int]:
    targets: Set[int] = set()

    def walk(seq: List[CfgNode]) -> None:
        for node in seq:
            if isinstance(node, GotoNode):
                targets.add(node.target_pc)
            elif isinstance(node, IfNode):
                walk(node.then_body)
                for _, eb in node.elifs:
                    walk(eb)
                walk(node.else_body)
            elif isinstance(node, WhileNode):
                walk(node.body)

    walk(nodes)
    return targets


def _trim_unreachable(nodes: List[CfgNode]) -> List[CfgNode]:
    """Drop dead label-free nodes immediately following an unconditionally terminating node."""
    out: List[CfgNode] = []
    dead = False
    for node in nodes:
        if dead:
            if _has_any_label(node):
                dead = False
            else:
                continue
        if isinstance(node, IfNode):
            node = IfNode(
                cond=node.cond,
                then_body=_trim_unreachable(node.then_body),
                elifs=[(ec, _trim_unreachable(eb)) for ec, eb in node.elifs],
                else_body=_trim_unreachable(node.else_body),
            )
        elif isinstance(node, WhileNode):
            node = WhileNode(cond=node.cond, body=_trim_unreachable(node.body))
        out.append(node)
        if _always_terminates([node]):
            dead = True
    return out


def _finalize_cfg_nodes(nodes: List[CfgNode], blocks: Dict[int, BasicBlock]) -> List[CfgNode]:
    def settle(seq: List[CfgNode]) -> List[CfgNode]:
        for _ in range(8):
            prev = seq
            seq = _eliminate_fallthrough_gotos(seq, None)
            seq = _prune_labels(seq, _collect_goto_targets(seq))
            seq = _trim_unreachable(seq)
            if seq == prev:
                break
        return seq

    nodes = settle(nodes)
    nodes = _inline_single_exit_gotos(nodes, blocks)
    return settle(nodes)


def _prune_labels(nodes: List[CfgNode], needed: Set[int]) -> List[CfgNode]:
    res: List[CfgNode] = []
    for n in nodes:
        if isinstance(n, LabelNode):
            if n.pc in needed:
                res.append(n)
        elif isinstance(n, IfNode):
            then_b = _prune_labels(n.then_body, needed)
            elifs_b = [(c, _prune_labels(b, needed)) for c, b in n.elifs]
            else_b = _prune_labels(n.else_body, needed)
            # Collapse `else { if c2 then b2 ... }` into elseif chains after unused labels are removed
            while len(else_b) == 1 and isinstance(else_b[0], IfNode):
                inner = else_b[0]
                elifs_b.append((inner.cond, inner.then_body))
                elifs_b.extend(inner.elifs)
                else_b = inner.else_body

            # Eliminate constant `if true then ... end` / `if false then ... end`
            cb = _const_bool(n.cond)
            if cb is True:
                res.extend(then_b)
                continue
            if cb is False:
                if elifs_b:
                    new_cond, new_then = elifs_b[0]
                    n = IfNode(cond=new_cond, then_body=new_then, elifs=elifs_b[1:], else_body=else_b)
                    then_b, elifs_b = n.then_body, n.elifs
                else:
                    res.extend(else_b)
                    continue

            # Guard-clause early-return unnesting:
            # If all preceding branches unconditionally terminate and `else` contains multi-stmt or nested block,
            # lift `else` out to the enclosing level to eliminate deep staircase nesting.
            if (
                else_b
                and _always_terminates(then_b)
                and all(_always_terminates(eb) for _ec, eb in elifs_b)
                and (len(else_b) > 1 or any(isinstance(x, (IfNode, WhileNode)) for x in else_b))
            ):
                res.append(IfNode(cond=n.cond, then_body=then_b, elifs=elifs_b, else_body=[]))
                res.extend(else_b)
                continue

            res.append(IfNode(cond=n.cond, then_body=then_b, elifs=elifs_b, else_body=else_b))
        elif isinstance(n, WhileNode):
            res.append(WhileNode(cond=n.cond, body=_prune_labels(n.body, needed)))
        else:
            res.append(n)
    return res
