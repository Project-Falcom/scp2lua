"""Strict Lua 5.4 lexer, parser, goto/scope validator, and AST evaluator for verification.

Validates full Lua 5.4 syntax + §3.3.4 goto/label visibility & local-scope rules
across all decompiled scripts, and executes `sora_runtime.lua` + decompiled `.lua`
files directly to verify trace equivalence against `ScpVm`.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import math
import shutil
import subprocess
from typing import Any, Callable, Dict, List, Optional, Set, Tuple


LUA_KEYWORDS = frozenset({
    "and", "break", "do", "else", "elseif", "end", "false", "for",
    "function", "goto", "if", "in", "local", "nil", "not", "or",
    "repeat", "return", "then", "true", "until", "while",
})


class LuaSyntaxError(SyntaxError):
    pass


class LuaRuntimeError(RuntimeError):
    pass


# --- Lexer ---

@dataclass(frozen=True)
class Token:
    kind: str  # "IDENT", "NUMBER", "STRING", "KW", "SYM", "EOF"
    value: Any
    line: int
    col: int


MULTI_SYMS = ("...", "..", "==", "~=", "<=", ">=", "::", "//", "<<", ">>")
SINGLE_SYMS = set("+-*/%^#&~|<>=(){}[];:,.")


def tokenize(src: str, filename: str = "<lua>") -> List[Token]:
    tokens: List[Token] = []
    n = len(src)
    i = 0
    line = 1
    col = 1

    def advance(k: int = 1) -> None:
        nonlocal i, line, col
        for _ in range(k):
            if i < n and src[i] == "\n":
                line += 1
                col = 1
            else:
                col += 1
            i += 1

    def read_long_bracket() -> Optional[str]:
        """If src[i:] starts with [=*[ , consume up to matching ]=*] and return inner text."""
        if i >= n or src[i] != "[":
            return None
        j = i + 1
        while j < n and src[j] == "=":
            j += 1
        if j >= n or src[j] != "[":
            return None
        eqs = j - (i + 1)
        close_pat = "]" + ("=" * eqs) + "]"
        advance(j - i + 1)
        if i < n and src[i] == "\n":
            advance(1)
        start = i
        end = src.find(close_pat, i)
        if end < 0:
            raise LuaSyntaxError(f"{filename}:{line}:{col}: unfinished long string/comment")
        text = src[start:end]
        advance((end - i) + len(close_pat))
        return text

    # Optional shebang on line 1
    if src.startswith("#"):
        nl = src.find("\n")
        if nl < 0:
            return [Token("EOF", None, line, col)]
        advance(nl + 1)

    while i < n:
        ch = src[i]
        if ch in " \t\r\n\f\v":
            advance(1)
            continue

        # Comments
        if ch == "-" and i + 1 < n and src[i + 1] == "-":
            advance(2)
            if i < n and src[i] == "[":
                saved = (i, line, col)
                lb = read_long_bracket()
                if lb is not None:
                    continue
                i, line, col = saved
            while i < n and src[i] != "\n":
                advance(1)
            continue

        tline, tcol = line, col

        # Long string [[...]]
        if ch == "[" and i + 1 < n and src[i + 1] in ("[", "="):
            saved = (i, line, col)
            lb = read_long_bracket()
            if lb is not None:
                tokens.append(Token("STRING", lb, tline, tcol))
                continue
            i, line, col = saved

        # Quoted string
        if ch in ("'", '"'):
            quote = ch
            advance(1)
            chars: List[str] = []
            while i < n and src[i] != quote:
                c = src[i]
                if c == "\n":
                    raise LuaSyntaxError(f"{filename}:{line}:{col}: unfinished string")
                if c == "\\":
                    advance(1)
                    if i >= n:
                        raise LuaSyntaxError(f"{filename}:{line}:{col}: unfinished escape")
                    ec = src[i]
                    simple = {
                        "a": "\a", "b": "\b", "f": "\f", "n": "\n",
                        "r": "\r", "t": "\t", "v": "\v", "\\": "\\",
                        '"': '"', "'": "'", "\n": "\n",
                    }
                    if ec in simple:
                        chars.append(simple[ec])
                        advance(1)
                    elif ec == "x":
                        hex2 = src[i + 1 : i + 3]
                        if len(hex2) < 2:
                            raise LuaSyntaxError(f"{filename}:{line}:{col}: invalid \\x escape")
                        chars.append(chr(int(hex2, 16)))
                        advance(3)
                    elif ec == "u":
                        if i + 1 >= n or src[i + 1] != "{":
                            raise LuaSyntaxError(f"{filename}:{line}:{col}: invalid \\u escape")
                        endb = src.find("}", i + 2)
                        if endb < 0:
                            raise LuaSyntaxError(f"{filename}:{line}:{col}: unfinished \\u escape")
                        chars.append(chr(int(src[i + 2 : endb], 16)))
                        advance(endb - i + 1)
                    elif ec == "z":
                        advance(1)
                        while i < n and src[i] in " \t\r\n\f\v":
                            advance(1)
                    elif ec.isdigit():
                        d = ec
                        advance(1)
                        for _ in range(2):
                            if i < n and src[i].isdigit():
                                d += src[i]
                                advance(1)
                            else:
                                break
                        chars.append(chr(int(d)))
                    else:
                        raise LuaSyntaxError(f"{filename}:{line}:{col}: invalid escape \\{ec}")
                else:
                    chars.append(c)
                    advance(1)
            if i >= n or src[i] != quote:
                raise LuaSyntaxError(f"{filename}:{tline}:{tcol}: unterminated string")
            advance(1)
            tokens.append(Token("STRING", "".join(chars), tline, tcol))
            continue

        # Number
        if ch.isdigit() or (ch == "." and i + 1 < n and src[i + 1].isdigit()):
            start = i
            if ch == "0" and i + 1 < n and src[i + 1] in ("x", "X"):
                advance(2)
                is_float = False
                while i < n and src[i] in "0123456789abcdefABCDEF":
                    advance(1)
                if i < n and src[i] == ".":
                    is_float = True
                    advance(1)
                    while i < n and src[i] in "0123456789abcdefABCDEF":
                        advance(1)
                if i < n and src[i] in ("p", "P"):
                    is_float = True
                    advance(1)
                    if i < n and src[i] in ("+", "-"):
                        advance(1)
                    while i < n and src[i].isdigit():
                        advance(1)
                num_text = src[start:i]
                val: Any = float.fromhex(num_text) if is_float else int(num_text, 16)
            else:
                is_float = False
                while i < n and src[i].isdigit():
                    advance(1)
                if i < n and src[i] == ".":
                    is_float = True
                    advance(1)
                    while i < n and src[i].isdigit():
                        advance(1)
                if i < n and src[i] in ("e", "E"):
                    is_float = True
                    advance(1)
                    if i < n and src[i] in ("+", "-"):
                        advance(1)
                    if i >= n or not src[i].isdigit():
                        raise LuaSyntaxError(f"{filename}:{line}:{col}: malformed exponent")
                    while i < n and src[i].isdigit():
                        advance(1)
                num_text = src[start:i]
                val = float(num_text) if is_float else int(num_text, 10)
            tokens.append(Token("NUMBER", val, tline, tcol))
            continue

        # Identifier or keyword
        if ch.isalpha() or ch == "_":
            start = i
            while i < n and (src[i].isalnum() or src[i] == "_"):
                advance(1)
            ident = src[start:i]
            if ident in LUA_KEYWORDS:
                tokens.append(Token("KW", ident, tline, tcol))
            else:
                tokens.append(Token("IDENT", ident, tline, tcol))
            continue

        # Multi-char symbols
        matched_sym = None
        for sym in MULTI_SYMS:
            if src.startswith(sym, i):
                matched_sym = sym
                break
        if matched_sym is not None:
            advance(len(matched_sym))
            tokens.append(Token("SYM", matched_sym, tline, tcol))
            continue

        if ch in SINGLE_SYMS:
            advance(1)
            tokens.append(Token("SYM", ch, tline, tcol))
            continue

        raise LuaSyntaxError(f"{filename}:{tline}:{tcol}: unexpected character {ch!r}")

    tokens.append(Token("EOF", None, line, col))
    return tokens


# --- AST ---

class Node:
    pass


@dataclass
class Block(Node):
    stmts: List[Node]


@dataclass
class NilLit(Node):
    pass


@dataclass
class BoolLit(Node):
    val: bool


@dataclass
class NumLit(Node):
    val: Any  # int or float


@dataclass
class StrLit(Node):
    val: str


@dataclass
class VarargExpr(Node):
    pass


@dataclass
class VarRef(Node):
    name: str


@dataclass
class FieldAccess(Node):
    obj: Node
    field: str


@dataclass
class IndexAccess(Node):
    obj: Node
    key: Node


@dataclass
class TableCtor(Node):
    entries: List[Tuple[Optional[Node], Node]]  # (key_expr or None, val_expr)


@dataclass
class FuncExpr(Node):
    params: List[str]
    vararg: bool
    body: Block


@dataclass
class UnaryOp(Node):
    op: str
    operand: Node


@dataclass
class BinaryOp(Node):
    op: str
    left: Node
    right: Node


@dataclass
class CallOp(Node):
    callee: Node
    args: List[Node]
    method: Optional[str] = None


@dataclass
class AssignStmt(Node):
    targets: List[Node]
    values: List[Node]


@dataclass
class LocalStmt(Node):
    names: List[str]
    values: List[Node]
    line: int = 0


@dataclass
class CallStmt(Node):
    call: CallOp


@dataclass
class LabelStmt(Node):
    name: str
    line: int = 0


@dataclass
class GotoStmt(Node):
    name: str
    line: int = 0


@dataclass
class BreakStmt(Node):
    line: int = 0


@dataclass
class ReturnStmt(Node):
    values: List[Node]
    line: int = 0


@dataclass
class DoStmt(Node):
    body: Block


@dataclass
class WhileStmt(Node):
    cond: Node
    body: Block


@dataclass
class RepeatStmt(Node):
    body: Block
    cond: Node


@dataclass
class IfStmt(Node):
    branches: List[Tuple[Node, Block]]
    else_body: Optional[Block]


@dataclass
class ForNumStmt(Node):
    var: str
    start: Node
    stop: Node
    step: Optional[Node]
    body: Block


@dataclass
class ForInStmt(Node):
    vars: List[str]
    iters: List[Node]
    body: Block


@dataclass
class FuncDefStmt(Node):
    is_local: bool
    target: Node
    func: FuncExpr
    line: int = 0


# --- Recursive-descent Lua 5.4 parser ---

BIN_PREC: Dict[str, Tuple[int, int]] = {
    "or": (1, 1),
    "and": (2, 2),
    "<": (3, 3), ">": (3, 3), "<=": (3, 3), ">=": (3, 3), "~=": (3, 3), "==": (3, 3),
    "|": (4, 4),
    "~": (5, 5),
    "&": (6, 6),
    "<<": (7, 7), ">>": (7, 7),
    "..": (8, 7),  # right-associative
    "+": (9, 9), "-": (9, 9),
    "*": (10, 10), "/": (10, 10), "//": (10, 10), "%": (10, 10),
    "^": (12, 11),  # right-associative, higher than unary (11)
}
UNARY_PREC = 11


class LuaParser:
    def __init__(self, tokens: List[Token], filename: str = "<lua>") -> None:
        self.tokens = tokens
        self.pos = 0
        self.filename = filename

    def peek(self, offset: int = 0) -> Token:
        idx = self.pos + offset
        return self.tokens[idx] if idx < len(self.tokens) else self.tokens[-1]

    def match(self, kind: str, value: Any = None) -> Optional[Token]:
        t = self.peek()
        if t.kind == kind and (value is None or t.value == value):
            self.pos += 1
            return t
        return None

    def expect(self, kind: str, value: Any = None) -> Token:
        t = self.peek()
        if t.kind == kind and (value is None or t.value == value):
            self.pos += 1
            return t
        want = f"{kind}({value!r})" if value is not None else kind
        raise LuaSyntaxError(f"{self.filename}:{t.line}:{t.col}: expected {want}, got {t.kind}({t.value!r})")

    def parse_chunk(self) -> Block:
        blk = self.parse_block(stop_kws=set())
        if self.peek().kind != "EOF":
            t = self.peek()
            raise LuaSyntaxError(f"{self.filename}:{t.line}:{t.col}: unexpected token {t.value!r}")
        return blk

    def parse_block(self, stop_kws: Set[str]) -> Block:
        stmts: List[Node] = []
        while True:
            t = self.peek()
            if t.kind == "EOF":
                break
            if t.kind == "KW" and t.value in stop_kws:
                break
            if self.match("SYM", ";"):
                continue
            if t.kind == "KW" and t.value == "return":
                stmts.append(self.parse_return())
                self.match("SYM", ";")
                # In Lua 5.4, return must be the last statement in a block
                nxt = self.peek()
                if nxt.kind != "EOF" and not (nxt.kind == "KW" and nxt.value in stop_kws):
                    raise LuaSyntaxError(
                        f"{self.filename}:{nxt.line}:{nxt.col}: 'end' expected after return, got {nxt.value!r}"
                    )
                break
            stmts.append(self.parse_stmt())
        return Block(stmts)

    def parse_return(self) -> ReturnStmt:
        rt = self.expect("KW", "return")
        t = self.peek()
        if (
            t.kind == "EOF"
            or (t.kind == "SYM" and t.value == ";")
            or (t.kind == "KW" and t.value in ("end", "else", "elseif", "until"))
        ):
            return ReturnStmt([], rt.line)
        vals = self.parse_expr_list()
        return ReturnStmt(vals, rt.line)

    def parse_stmt(self) -> Node:
        t = self.peek()
        if t.kind == "SYM" and t.value == "::":
            self.pos += 1
            name = self.expect("IDENT").value
            self.expect("SYM", "::")
            return LabelStmt(name, t.line)
        if t.kind == "KW":
            kw = t.value
            if kw == "break":
                self.pos += 1
                return BreakStmt(t.line)
            if kw == "goto":
                self.pos += 1
                name = self.expect("IDENT").value
                return GotoStmt(name, t.line)
            if kw == "do":
                self.pos += 1
                body = self.parse_block({"end"})
                self.expect("KW", "end")
                return DoStmt(body)
            if kw == "while":
                self.pos += 1
                cond = self.parse_expr()
                self.expect("KW", "do")
                body = self.parse_block({"end"})
                self.expect("KW", "end")
                return WhileStmt(cond, body)
            if kw == "repeat":
                self.pos += 1
                body = self.parse_block({"until"})
                self.expect("KW", "until")
                cond = self.parse_expr()
                return RepeatStmt(body, cond)
            if kw == "if":
                return self.parse_if()
            if kw == "for":
                return self.parse_for()
            if kw == "function":
                return self.parse_func_def(is_local=False)
            if kw == "local":
                return self.parse_local()

        # Assignment or function call
        expr = self.parse_suffixed_expr()
        if self.peek().kind == "SYM" and self.peek().value in (",", "="):
            targets = [expr]
            while self.match("SYM", ","):
                targets.append(self.parse_suffixed_expr())
            for tgt in targets:
                if not isinstance(tgt, (VarRef, FieldAccess, IndexAccess)):
                    raise LuaSyntaxError(f"{self.filename}:{t.line}:{t.col}: invalid assignment target")
            self.expect("SYM", "=")
            values = self.parse_expr_list()
            return AssignStmt(targets, values)
        if isinstance(expr, CallOp):
            return CallStmt(expr)
        raise LuaSyntaxError(f"{self.filename}:{t.line}:{t.col}: unexpected expression statement")

    def parse_if(self) -> IfStmt:
        self.expect("KW", "if")
        cond = self.parse_expr()
        self.expect("KW", "then")
        branches = [(cond, self.parse_block({"elseif", "else", "end"}))]
        while self.match("KW", "elseif"):
            ec = self.parse_expr()
            self.expect("KW", "then")
            branches.append((ec, self.parse_block({"elseif", "else", "end"})))
        else_body = None
        if self.match("KW", "else"):
            else_body = self.parse_block({"end"})
        self.expect("KW", "end")
        return IfStmt(branches, else_body)

    def parse_for(self) -> Node:
        self.expect("KW", "for")
        first = self.expect("IDENT").value
        if self.match("SYM", "="):
            start = self.parse_expr()
            self.expect("SYM", ",")
            stop = self.parse_expr()
            step = self.parse_expr() if self.match("SYM", ",") else None
            self.expect("KW", "do")
            body = self.parse_block({"end"})
            self.expect("KW", "end")
            return ForNumStmt(first, start, stop, step, body)
        names = [first]
        while self.match("SYM", ","):
            names.append(self.expect("IDENT").value)
        self.expect("KW", "in")
        iters = self.parse_expr_list()
        self.expect("KW", "do")
        body = self.parse_block({"end"})
        self.expect("KW", "end")
        return ForInStmt(names, iters, body)

    def parse_local(self) -> Node:
        lt = self.expect("KW", "local")
        if self.peek().kind == "KW" and self.peek().value == "function":
            return self.parse_func_def(is_local=True, start_line=lt.line)
        names = [self._parse_local_name()]
        while self.match("SYM", ","):
            names.append(self._parse_local_name())
        values: List[Node] = []
        if self.match("SYM", "="):
            values = self.parse_expr_list()
        return LocalStmt(names, values, lt.line)

    def _parse_local_name(self) -> str:
        name = self.expect("IDENT").value
        # Lua 5.4 optional <const> / <close> attribute
        if self.match("SYM", "<"):
            self.expect("IDENT")
            self.expect("SYM", ">")
        return name

    def parse_func_def(self, is_local: bool, start_line: int = 0) -> FuncDefStmt:
        ft = self.expect("KW", "function")
        line = start_line or ft.line
        if is_local:
            name = self.expect("IDENT").value
            fn = self.parse_func_body(is_method=False)
            return FuncDefStmt(True, VarRef(name), fn, line)
        target: Node = VarRef(self.expect("IDENT").value)
        while self.match("SYM", "."):
            target = FieldAccess(target, self.expect("IDENT").value)
        is_method = False
        if self.match("SYM", ":"):
            target = FieldAccess(target, self.expect("IDENT").value)
            is_method = True
        fn = self.parse_func_body(is_method=is_method)
        return FuncDefStmt(False, target, fn, line)

    def parse_func_body(self, is_method: bool = False) -> FuncExpr:
        self.expect("SYM", "(")
        params: List[str] = ["self"] if is_method else []
        vararg = False
        if not self.match("SYM", ")"):
            while True:
                if self.match("SYM", "..."):
                    vararg = True
                    break
                params.append(self.expect("IDENT").value)
                if not self.match("SYM", ","):
                    break
            self.expect("SYM", ")")
        body = self.parse_block({"end"})
        self.expect("KW", "end")
        return FuncExpr(params, vararg, body)

    def parse_expr_list(self) -> List[Node]:
        items = [self.parse_expr()]
        while self.match("SYM", ","):
            items.append(self.parse_expr())
        return items

    def parse_expr(self, min_prec: int = 1) -> Node:
        t = self.peek()
        if (t.kind == "KW" and t.value == "not") or (t.kind == "SYM" and t.value in ("-", "#", "~")):
            op = t.value
            self.pos += 1
            operand = self.parse_expr(UNARY_PREC)
            left: Node = UnaryOp(op, operand)
        else:
            left = self.parse_simple_expr()

        while True:
            t = self.peek()
            op_str = t.value if t.kind in ("SYM", "KW") else None
            if op_str not in BIN_PREC:
                break
            lprec, rprec = BIN_PREC[op_str]
            if lprec < min_prec:
                break
            self.pos += 1
            right = self.parse_expr(rprec + 1)
            left = BinaryOp(op_str, left, right)
        return left

    def parse_simple_expr(self) -> Node:
        t = self.peek()
        if t.kind == "NUMBER":
            self.pos += 1
            return NumLit(t.value)
        if t.kind == "STRING":
            self.pos += 1
            return StrLit(t.value)
        if t.kind == "KW":
            if t.value == "nil":
                self.pos += 1
                return NilLit()
            if t.value == "true":
                self.pos += 1
                return BoolLit(True)
            if t.value == "false":
                self.pos += 1
                return BoolLit(False)
            if t.value == "function":
                self.pos += 1
                return self.parse_func_body(is_method=False)
        if t.kind == "SYM":
            if t.value == "...":
                self.pos += 1
                return VarargExpr()
            if t.value == "{":
                return self.parse_table_ctor()
        return self.parse_suffixed_expr()

    def parse_table_ctor(self) -> TableCtor:
        self.expect("SYM", "{")
        entries: List[Tuple[Optional[Node], Node]] = []
        while not self.match("SYM", "}"):
            if self.match("SYM", "["):
                key = self.parse_expr()
                self.expect("SYM", "]")
                self.expect("SYM", "=")
                val = self.parse_expr()
                entries.append((key, val))
            elif self.peek().kind == "IDENT" and self.peek(1).kind == "SYM" and self.peek(1).value == "=":
                kname = self.expect("IDENT").value
                self.expect("SYM", "=")
                val = self.parse_expr()
                entries.append((StrLit(kname), val))
            else:
                val = self.parse_expr()
                entries.append((None, val))
            if not (self.match("SYM", ",") or self.match("SYM", ";")):
                self.expect("SYM", "}")
                break
        return TableCtor(entries)

    def parse_suffixed_expr(self) -> Node:
        if self.match("SYM", "("):
            expr = self.parse_expr()
            self.expect("SYM", ")")
        else:
            expr = VarRef(self.expect("IDENT").value)

        while True:
            t = self.peek()
            if t.kind == "SYM" and t.value == ".":
                self.pos += 1
                expr = FieldAccess(expr, self.expect("IDENT").value)
            elif t.kind == "SYM" and t.value == "[":
                self.pos += 1
                key = self.parse_expr()
                self.expect("SYM", "]")
                expr = IndexAccess(expr, key)
            elif t.kind == "SYM" and t.value == ":":
                self.pos += 1
                mname = self.expect("IDENT").value
                args = self.parse_call_args()
                expr = CallOp(expr, args, method=mname)
            elif (t.kind == "SYM" and t.value in ("(", "{")) or t.kind == "STRING":
                args = self.parse_call_args()
                expr = CallOp(expr, args)
            else:
                break
        return expr

    def parse_call_args(self) -> List[Node]:
        t = self.peek()
        if t.kind == "SYM" and t.value == "(":
            self.pos += 1
            if self.match("SYM", ")"):
                return []
            args = self.parse_expr_list()
            self.expect("SYM", ")")
            return args
        if t.kind == "SYM" and t.value == "{":
            return [self.parse_table_ctor()]
        if t.kind == "STRING":
            self.pos += 1
            return [StrLit(t.value)]
        raise LuaSyntaxError(f"{self.filename}:{t.line}:{t.col}: function arguments expected")


# --- Lua 5.4 §3.3.4 Goto / Label / Break Semantic Validator ---

def validate_lua54_semantics(block: Block, filename: str = "<lua>") -> None:
    """Enforce Lua 5.4 label visibility, duplicate labels, local-scope jump, and break-in-loop rules."""

    def check_func_block(blk: Block) -> None:
        # Check a single function scope (labels/gotos cannot cross function boundaries)
        def check_block(b: Block, in_loop: bool) -> List[Tuple[str, int, bool]]:
            """Returns list of unresolved gotos (label_name, line, saw_local_after_goto)."""
            # Collect labels defined directly in this block: name -> (stmt_idx, is_trailing)
            # In Lua 5.4, a label at the end of a block (only followed by labels/void) is trailing
            # and does NOT count as jumping into a local's scope.
            last_non_label = -1
            for idx, st in enumerate(b.stmts):
                if not isinstance(st, LabelStmt):
                    last_non_label = idx

            labels: Dict[str, Tuple[int, bool]] = {}
            local_indices: List[int] = []
            for idx, st in enumerate(b.stmts):
                if isinstance(st, LabelStmt):
                    if st.name in labels:
                        raise LuaSyntaxError(f"{filename}:{st.line}: duplicate label '{st.name}'")
                    labels[st.name] = (idx, idx > last_non_label)
                elif isinstance(st, LocalStmt) or (isinstance(st, FuncDefStmt) and st.is_local):
                    local_indices.append(idx)

            # Collect gotos from this block and nested blocks
            # Each pending goto: (name, line, stmt_idx_in_this_block)
            pending: List[Tuple[str, int, int]] = []

            def visit_expr(e: Optional[Node]) -> None:
                if e is None:
                    return
                if isinstance(e, FuncExpr):
                    check_func_block(e.body)
                elif isinstance(e, UnaryOp):
                    visit_expr(e.operand)
                elif isinstance(e, BinaryOp):
                    visit_expr(e.left)
                    visit_expr(e.right)
                elif isinstance(e, CallOp):
                    visit_expr(e.callee)
                    for a in e.args:
                        visit_expr(a)
                elif isinstance(e, FieldAccess):
                    visit_expr(e.obj)
                elif isinstance(e, IndexAccess):
                    visit_expr(e.obj)
                    visit_expr(e.key)
                elif isinstance(e, TableCtor):
                    for k, v in e.entries:
                        visit_expr(k)
                        visit_expr(v)

            for idx, st in enumerate(b.stmts):
                if isinstance(st, GotoStmt):
                    pending.append((st.name, st.line, idx))
                elif isinstance(st, BreakStmt):
                    if not in_loop:
                        raise LuaSyntaxError(f"{filename}:{st.line}: break outside loop")
                elif isinstance(st, DoStmt):
                    for gname, gline, _ in check_block(st.body, in_loop):
                        pending.append((gname, gline, idx))
                elif isinstance(st, WhileStmt):
                    visit_expr(st.cond)
                    for gname, gline, _ in check_block(st.body, True):
                        pending.append((gname, gline, idx))
                elif isinstance(st, RepeatStmt):
                    for gname, gline, _ in check_block(st.body, True):
                        pending.append((gname, gline, idx))
                    visit_expr(st.cond)
                elif isinstance(st, IfStmt):
                    for cond, br in st.branches:
                        visit_expr(cond)
                        for gname, gline, _ in check_block(br, in_loop):
                            pending.append((gname, gline, idx))
                    if st.else_body is not None:
                        for gname, gline, _ in check_block(st.else_body, in_loop):
                            pending.append((gname, gline, idx))
                elif isinstance(st, ForNumStmt):
                    visit_expr(st.start)
                    visit_expr(st.stop)
                    visit_expr(st.step)
                    for gname, gline, _ in check_block(st.body, True):
                        pending.append((gname, gline, idx))
                elif isinstance(st, ForInStmt):
                    for it in st.iters:
                        visit_expr(it)
                    for gname, gline, _ in check_block(st.body, True):
                        pending.append((gname, gline, idx))
                elif isinstance(st, FuncDefStmt):
                    check_func_block(st.func.body)
                elif isinstance(st, AssignStmt):
                    for t in st.targets:
                        visit_expr(t)
                    for v in st.values:
                        visit_expr(v)
                elif isinstance(st, LocalStmt):
                    for v in st.values:
                        visit_expr(v)
                elif isinstance(st, CallStmt):
                    visit_expr(st.call)
                elif isinstance(st, ReturnStmt):
                    for v in st.values:
                        visit_expr(v)

            unresolved: List[Tuple[str, int, bool]] = []
            for gname, gline, gidx in pending:
                if gname in labels:
                    lidx, is_trailing = labels[gname]
                    if not is_trailing and gidx < lidx:
                        # Check if any local declaration lies strictly between gidx and lidx
                        for loc_idx in local_indices:
                            if gidx < loc_idx < lidx:
                                raise LuaSyntaxError(
                                    f"{filename}:{gline}: <goto {gname}> jumps into scope of local"
                                )
                else:
                    unresolved.append((gname, gline, False))
            return unresolved

        leftover = check_block(blk, in_loop=False)
        if leftover:
            gname, gline, _ = leftover[0]
            raise LuaSyntaxError(f"{filename}:{gline}: no visible label '{gname}' for <goto>")

    check_func_block(block)


def check_lua54_source(src: str, filename: str = "<lua>") -> Block:
    """Parse and semantically validate a Lua 5.4 source string."""
    tokens = tokenize(src, filename)
    ast = LuaParser(tokens, filename).parse_chunk()
    validate_lua54_semantics(ast, filename)
    return ast


def check_with_luac_if_available(path: str) -> Optional[str]:
    """If luac5.4 or luac is installed, run `luac -p` as an extra external syntax gate."""
    luac = shutil.which("luac5.4") or shutil.which("luac")
    if not luac:
        return None
    proc = subprocess.run([luac, "-p", path], capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        return proc.stderr.strip() or proc.stdout.strip() or f"luac exited {proc.returncode}"
    return ""


# --- Lua 5.4 AST Evaluator (for Trace Equivalence Verification) ---

class _ReturnSignal(Exception):
    def __init__(self, values: List[Any]) -> None:
        self.values = values


class _BreakSignal(Exception):
    pass


class _GotoSignal(Exception):
    def __init__(self, label: str) -> None:
        self.label = label


class LuaTable:
    def __init__(self) -> None:
        self.data: Dict[Any, Any] = {}
        self.metatable: Optional["LuaTable"] = None

    def get(self, key: Any) -> Any:
        if key in self.data:
            return self.data[key]
        if self.metatable is not None:
            idx = self.metatable.data.get("__index")
            if callable(idx):
                return idx(self, key)
            if isinstance(idx, LuaTable):
                return idx.get(key)
        return None

    def set(self, key: Any, val: Any) -> None:
        if key not in self.data and self.metatable is not None:
            nidx = self.metatable.data.get("__newindex")
            if callable(nidx):
                nidx(self, key, val)
                return
            if isinstance(nidx, LuaTable):
                nidx.set(key, val)
                return
        if val is None:
            self.data.pop(key, None)
        else:
            self.data[key] = val


class _Scope:
    def __init__(self, parent: Optional["_Scope"], globals_tbl: LuaTable) -> None:
        self.parent = parent
        self.globals_tbl = globals_tbl
        self.locals: Dict[str, Any] = {}

    def define(self, name: str, val: Any = None) -> None:
        self.locals[name] = val

    def get(self, name: str) -> Any:
        s: Optional[_Scope] = self
        while s is not None:
            if name in s.locals:
                return s.locals[name]
            s = s.parent
        return self.globals_tbl.get(name)

    def set(self, name: str, val: Any) -> None:
        s: Optional[_Scope] = self
        while s is not None:
            if name in s.locals:
                s.locals[name] = val
                return
            s = s.parent
        self.globals_tbl.set(name, val)


def _lua_truthy(v: Any) -> bool:
    return v is not None and v is not False


def _lua_to_int64(v: Any) -> int:
    if isinstance(v, bool):
        raise LuaRuntimeError("attempt to perform bitwise op on boolean")
    if isinstance(v, int):
        iv = v
    elif isinstance(v, float) and v.is_integer():
        iv = int(v)
    else:
        raise LuaRuntimeError(f"number has no integer representation: {v!r}")
    iv &= 0xFFFFFFFFFFFFFFFF
    return iv - 0x10000000000000000 if (iv & 0x8000000000000000) else iv


class LuaInterpreter:
    """Executes Lua 5.4 ASTs (including sora_runtime.lua and decompiled scripts)."""

    def __init__(self, max_steps: int = 300_000) -> None:
        self.globals = LuaTable()
        self.max_steps = max_steps
        self._steps = 0
        self._install_stdlib()

    def _install_stdlib(self) -> None:
        def lua_type(v: Any) -> str:
            if v is None:
                return "nil"
            if isinstance(v, bool):
                return "boolean"
            if isinstance(v, (int, float)):
                return "number"
            if isinstance(v, str):
                return "string"
            if isinstance(v, LuaTable):
                return "table"
            if callable(v):
                return "function"
            return "userdata"

        def lua_math_type(v: Any) -> Optional[str]:
            if isinstance(v, bool):
                return None
            if isinstance(v, int):
                return "integer"
            if isinstance(v, float):
                return "float"
            return None

        math_tbl = LuaTable()
        math_tbl.data["type"] = lua_math_type
        math_tbl.data["floor"] = lambda x: int(math.floor(x))
        math_tbl.data["ceil"] = lambda x: int(math.ceil(x))
        math_tbl.data["huge"] = math.inf
        self.globals.data["math"] = math_tbl

        str_tbl = LuaTable()
        str_tbl.data["format"] = lambda fmt, *a: fmt % tuple(a)
        self.globals.data["string"] = str_tbl

        self.globals.data["type"] = lua_type
        self.globals.data["tostring"] = lambda v: "nil" if v is None else ("true" if v is True else ("false" if v is False else str(v)))

        def lua_setmetatable(t: LuaTable, mt: Optional[LuaTable]) -> LuaTable:
            t.metatable = mt
            return t

        self.globals.data["setmetatable"] = lua_setmetatable

        def lua_select(idx: Any, *args: Any) -> Any:
            if idx == "#":
                return len(args)
            i = int(idx)
            if i < 0:
                i = len(args) + i + 1
            if 1 <= i <= len(args):
                return args[i - 1]
            return None

        self.globals.data["select"] = lua_select

        def lua_error(msg: Any = "") -> None:
            raise LuaRuntimeError(str(msg))

        self.globals.data["error"] = lua_error

    def exec_source(self, src: str, filename: str = "<lua>") -> Any:
        ast = check_lua54_source(src, filename)
        scope = _Scope(None, self.globals)
        try:
            self._exec_block(ast, scope, [])
        except _ReturnSignal as ret:
            return ret.values[0] if ret.values else None
        return None

    def call_global(self, func_name: str, args: List[Any]) -> Any:
        fn = self.globals.get(func_name)
        if not callable(fn):
            raise LuaRuntimeError(f"Global function not found: {func_name}")
        res = fn(*args)
        return res

    def _make_closure(self, fexpr: FuncExpr, env: _Scope) -> Callable[..., Any]:
        def closure(*call_args: Any) -> Any:
            fscope = _Scope(env, self.globals)
            for idx, pname in enumerate(fexpr.params):
                fscope.define(pname, call_args[idx] if idx < len(call_args) else None)
            varargs = list(call_args[len(fexpr.params):]) if fexpr.vararg else []
            try:
                self._exec_block(fexpr.body, fscope, varargs)
            except _ReturnSignal as ret:
                return ret.values[0] if ret.values else None
            return None

        return closure

    def _exec_block(self, blk: Block, parent_scope: _Scope, varargs: List[Any]) -> None:
        scope = _Scope(parent_scope, self.globals)
        labels: Dict[str, int] = {
            st.name: idx for idx, st in enumerate(blk.stmts) if isinstance(st, LabelStmt)
        }
        pc = 0
        while pc < len(blk.stmts):
            self._steps += 1
            if self._steps > self.max_steps:
                raise LuaRuntimeError(f"Lua step limit ({self.max_steps}) exceeded")
            st = blk.stmts[pc]
            try:
                if isinstance(st, LabelStmt):
                    pc += 1
                elif isinstance(st, GotoStmt):
                    if st.name in labels:
                        pc = labels[st.name] + 1
                    else:
                        raise _GotoSignal(st.name)
                elif isinstance(st, BreakStmt):
                    raise _BreakSignal()
                elif isinstance(st, ReturnStmt):
                    vals = self._eval_expr_list(st.values, scope, varargs)
                    raise _ReturnSignal(vals)
                elif isinstance(st, LocalStmt):
                    vals = self._eval_expr_list(st.values, scope, varargs) if st.values else []
                    for idx, name in enumerate(st.names):
                        scope.define(name, vals[idx] if idx < len(vals) else None)
                    pc += 1
                elif isinstance(st, AssignStmt):
                    vals = self._eval_expr_list(st.values, scope, varargs)
                    for idx, tgt in enumerate(st.targets):
                        v = vals[idx] if idx < len(vals) else None
                        self._assign(tgt, v, scope, varargs)
                    pc += 1
                elif isinstance(st, CallStmt):
                    self._eval_expr(st.call, scope, varargs)
                    pc += 1
                elif isinstance(st, FuncDefStmt):
                    fn = self._make_closure(st.func, scope)
                    if st.is_local:
                        assert isinstance(st.target, VarRef)
                        scope.define(st.target.name, fn)
                    else:
                        self._assign(st.target, fn, scope, varargs)
                    pc += 1
                elif isinstance(st, DoStmt):
                    self._exec_block(st.body, scope, varargs)
                    pc += 1
                elif isinstance(st, IfStmt):
                    ran = False
                    for cond, br in st.branches:
                        if _lua_truthy(self._eval_expr(cond, scope, varargs)):
                            self._exec_block(br, scope, varargs)
                            ran = True
                            break
                    if not ran and st.else_body is not None:
                        self._exec_block(st.else_body, scope, varargs)
                    pc += 1
                elif isinstance(st, WhileStmt):
                    while _lua_truthy(self._eval_expr(st.cond, scope, varargs)):
                        try:
                            self._exec_block(st.body, scope, varargs)
                        except _BreakSignal:
                            break
                    pc += 1
                elif isinstance(st, ForNumStmt):
                    start_v = self._eval_expr(st.start, scope, varargs)
                    stop_v = self._eval_expr(st.stop, scope, varargs)
                    step_v = self._eval_expr(st.step, scope, varargs) if st.step is not None else 1
                    cur_v = start_v
                    while (step_v > 0 and cur_v <= stop_v) or (step_v < 0 and cur_v >= stop_v):
                        fscope = _Scope(scope, self.globals)
                        fscope.define(st.var, cur_v)
                        try:
                            self._exec_block(st.body, fscope, varargs)
                        except _BreakSignal:
                            break
                        cur_v += step_v
                    pc += 1
                elif isinstance(st, RepeatStmt):
                    while True:
                        rscope = _Scope(scope, self.globals)
                        try:
                            self._exec_block(st.body, rscope, varargs)
                        except _BreakSignal:
                            break
                        if _lua_truthy(self._eval_expr(st.cond, rscope, varargs)):
                            break
                    pc += 1
                else:
                    raise LuaRuntimeError(f"Unsupported statement: {type(st).__name__}")
            except _GotoSignal as gs:
                if gs.label in labels:
                    pc = labels[gs.label] + 1
                else:
                    raise

    def _assign(self, tgt: Node, val: Any, scope: _Scope, varargs: List[Any]) -> None:
        if isinstance(tgt, VarRef):
            scope.set(tgt.name, val)
        elif isinstance(tgt, FieldAccess):
            obj = self._eval_expr(tgt.obj, scope, varargs)
            if not isinstance(obj, LuaTable):
                raise LuaRuntimeError(f"Attempt to index non-table ({type(obj).__name__}) with .{tgt.field}")
            obj.set(tgt.field, val)
        elif isinstance(tgt, IndexAccess):
            obj = self._eval_expr(tgt.obj, scope, varargs)
            key = self._eval_expr(tgt.key, scope, varargs)
            if not isinstance(obj, LuaTable):
                raise LuaRuntimeError("Attempt to index non-table")
            obj.set(key, val)
        else:
            raise LuaRuntimeError(f"Invalid assignment target: {type(tgt).__name__}")

    def _eval_expr_list(self, exprs: List[Node], scope: _Scope, varargs: List[Any]) -> List[Any]:
        out: List[Any] = []
        for idx, e in enumerate(exprs):
            if isinstance(e, VarargExpr) and idx == len(exprs) - 1:
                out.extend(varargs)
            else:
                out.append(self._eval_expr(e, scope, varargs))
        return out

    def _eval_expr(self, expr: Node, scope: _Scope, varargs: List[Any]) -> Any:
        if isinstance(expr, NilLit):
            return None
        if isinstance(expr, BoolLit):
            return expr.val
        if isinstance(expr, NumLit):
            return expr.val
        if isinstance(expr, StrLit):
            return expr.val
        if isinstance(expr, VarargExpr):
            return varargs[0] if varargs else None
        if isinstance(expr, VarRef):
            return scope.get(expr.name)
        if isinstance(expr, FuncExpr):
            return self._make_closure(expr, scope)
        if isinstance(expr, FieldAccess):
            obj = self._eval_expr(expr.obj, scope, varargs)
            if not isinstance(obj, LuaTable):
                raise LuaRuntimeError(f"Attempt to index {obj!r} with .{expr.field}")
            return obj.get(expr.field)
        if isinstance(expr, IndexAccess):
            obj = self._eval_expr(expr.obj, scope, varargs)
            key = self._eval_expr(expr.key, scope, varargs)
            if not isinstance(obj, LuaTable):
                raise LuaRuntimeError(f"Attempt to index {obj!r}")
            return obj.get(key)
        if isinstance(expr, TableCtor):
            tbl = LuaTable()
            arr_idx = 1
            for kexpr, vexpr in expr.entries:
                v = self._eval_expr(vexpr, scope, varargs)
                if kexpr is None:
                    tbl.set(arr_idx, v)
                    arr_idx += 1
                else:
                    k = self._eval_expr(kexpr, scope, varargs)
                    tbl.set(k, v)
            return tbl
        if isinstance(expr, UnaryOp):
            v = self._eval_expr(expr.operand, scope, varargs)
            if expr.op == "-":
                return -v
            if expr.op == "not":
                return not _lua_truthy(v)
            if expr.op == "~":
                return ~_lua_to_int64(v)
            if expr.op == "#":
                return len(v) if isinstance(v, str) else len(v.data)
            raise LuaRuntimeError(f"Unknown unary op {expr.op}")
        if isinstance(expr, BinaryOp):
            if expr.op == "and":
                lv = self._eval_expr(expr.left, scope, varargs)
                return lv if not _lua_truthy(lv) else self._eval_expr(expr.right, scope, varargs)
            if expr.op == "or":
                lv = self._eval_expr(expr.left, scope, varargs)
                return lv if _lua_truthy(lv) else self._eval_expr(expr.right, scope, varargs)
            lv = self._eval_expr(expr.left, scope, varargs)
            rv = self._eval_expr(expr.right, scope, varargs)
            op = expr.op
            if op == "+":
                return lv + rv
            if op == "-":
                return lv - rv
            if op == "*":
                return lv * rv
            if op == "/":
                return float(lv) / float(rv)
            if op == "//":
                return lv // rv
            if op == "%":
                return lv % rv
            if op == "^":
                return float(lv) ** float(rv)
            if op == "..":
                return f"{lv}{rv}"
            if op == "==":
                if isinstance(lv, bool) != isinstance(rv, bool):
                    return False
                return lv == rv
            if op == "~=":
                if isinstance(lv, bool) != isinstance(rv, bool):
                    return True
                return lv != rv
            if op == "<":
                return lv < rv
            if op == "<=":
                return lv <= rv
            if op == ">":
                return lv > rv
            if op == ">=":
                return lv >= rv
            if op == "&":
                return _lua_to_int64(lv) & _lua_to_int64(rv)
            if op == "|":
                return _lua_to_int64(lv) | _lua_to_int64(rv)
            if op == "~":
                return _lua_to_int64(lv) ^ _lua_to_int64(rv)
            if op == "<<":
                return _lua_to_int64(lv) << _lua_to_int64(rv)
            if op == ">>":
                return (_lua_to_int64(lv) & 0xFFFFFFFFFFFFFFFF) >> _lua_to_int64(rv)
            raise LuaRuntimeError(f"Unknown binary op {op}")
        if isinstance(expr, CallOp):
            if expr.method is not None:
                obj = self._eval_expr(expr.callee, scope, varargs)
                fn = obj.get(expr.method) if isinstance(obj, LuaTable) else getattr(obj, expr.method)
                args = [obj] + self._eval_expr_list(expr.args, scope, varargs)
            else:
                fn = self._eval_expr(expr.callee, scope, varargs)
                args = self._eval_expr_list(expr.args, scope, varargs)
            if not callable(fn):
                raise LuaRuntimeError(f"Attempt to call non-function: {fn!r}")
            return fn(*args)
        raise LuaRuntimeError(f"Unsupported expr: {type(expr).__name__}")
