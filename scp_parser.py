"""Binary #scp parser and linear disassembler."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import IntEnum
import math
import struct
from typing import List, Optional, Tuple


SCP_MAGIC = 0x70637323  # b"#scp"
HEADER_SIZE = 0x14
FUNC_ENTRY_SIZE = 0x20
GLOBAL_ENTRY_SIZE = 0x08
STMT_ENTRY_SIZE = 0x0C
STMT_ARG_SIZE = 0x08

VALUE_TYPE_SHIFT = 30
VALUE_PAYLOAD_SHIFT = 2
VALUE_PAYLOAD_MASK = 0x3FFFFFFF
GLOBAL_REF_MASK = 0x0F000000
GLOBAL_INDEX_MASK = 0xF0FFFFFF
REF_PARAM_FLAG = 0x04

TOP_FRAME_MARKER = 0x0FFFFFFF
SCRIPT_FRAME_MARKER = 0xF0000000


class ValueType(IntEnum):
    RAW = 0
    INT = 1
    FLOAT = 2
    STRING = 3


class Opcode(IntEnum):
    PUSH_IMMEDIATE = 0x00
    POP = 0x01
    PUSH_LOCAL = 0x02
    PUSH_DEREFERENCE = 0x03
    PUSH_ADDRESS = 0x04
    STORE_LOCAL = 0x05
    STORE_DEREFERENCE = 0x06
    PUSH_GLOBAL = 0x07
    STORE_GLOBAL = 0x08
    PUSH_REGISTER = 0x09
    STORE_REGISTER = 0x0A
    JUMP = 0x0B
    CALL_FUNCTION = 0x0C
    RETURN = 0x0D
    JUMP_IF_TRUE = 0x0E
    JUMP_IF_FALSE = 0x0F
    ADD = 0x10
    SUBTRACT = 0x11
    MULTIPLY = 0x12
    DIVIDE = 0x13
    MODULO = 0x14
    EQUAL = 0x15
    NOT_EQUAL = 0x16
    GREATER = 0x17
    GREATER_EQUAL = 0x18
    LESS = 0x19
    LESS_EQUAL = 0x1A
    BIT_AND = 0x1B
    BIT_OR = 0x1C
    LOGICAL_AND = 0x1D
    LOGICAL_OR = 0x1E
    NEGATE = 0x1F
    NOT = 0x20
    BIT_NOT = 0x21
    CALL_SCRIPT = 0x22
    GOTO_SCRIPT = 0x23
    COMMAND = 0x24
    PUSH_FRAME = 0x25
    LINE = 0x26
    POP_VALUES = 0x27
    DEBUG = 0x28


OPCODE_LENGTHS = {
    Opcode.PUSH_IMMEDIATE: 6,
    Opcode.POP: 2,
    Opcode.PUSH_LOCAL: 5,
    Opcode.PUSH_DEREFERENCE: 5,
    Opcode.PUSH_ADDRESS: 5,
    Opcode.STORE_LOCAL: 5,
    Opcode.STORE_DEREFERENCE: 5,
    Opcode.PUSH_GLOBAL: 5,
    Opcode.STORE_GLOBAL: 5,
    Opcode.PUSH_REGISTER: 2,
    Opcode.STORE_REGISTER: 2,
    Opcode.JUMP: 5,
    Opcode.CALL_FUNCTION: 3,
    Opcode.RETURN: 1,
    Opcode.JUMP_IF_TRUE: 5,
    Opcode.JUMP_IF_FALSE: 5,
    Opcode.ADD: 1,
    Opcode.SUBTRACT: 1,
    Opcode.MULTIPLY: 1,
    Opcode.DIVIDE: 1,
    Opcode.MODULO: 1,
    Opcode.EQUAL: 1,
    Opcode.NOT_EQUAL: 1,
    Opcode.GREATER: 1,
    Opcode.GREATER_EQUAL: 1,
    Opcode.LESS: 1,
    Opcode.LESS_EQUAL: 1,
    Opcode.BIT_AND: 1,
    Opcode.BIT_OR: 1,
    Opcode.LOGICAL_AND: 1,
    Opcode.LOGICAL_OR: 1,
    Opcode.NEGATE: 1,
    Opcode.NOT: 1,
    Opcode.BIT_NOT: 1,
    Opcode.CALL_SCRIPT: 10,
    Opcode.GOTO_SCRIPT: 10,
    Opcode.COMMAND: 4,
    Opcode.PUSH_FRAME: 5,
    Opcode.LINE: 3,
    Opcode.POP_VALUES: 2,
    Opcode.DEBUG: 5,
}


@dataclass(frozen=True)
class TaggedValue:
    kind: ValueType
    raw: int
    int_val: int = 0
    float_val: float = 0.0
    str_val: str = ""


def sign_extend_30(payload: int) -> int:
    payload &= VALUE_PAYLOAD_MASK
    if payload & 0x20000000:
        return payload - 0x40000000
    return payload


def encode_float30(value: float) -> int:
    bits = struct.unpack("<I", struct.pack("<f", value))[0]
    return ((bits >> VALUE_PAYLOAD_SHIFT) & VALUE_PAYLOAD_MASK) | (ValueType.FLOAT << VALUE_TYPE_SHIFT)


def decode_float30(raw_u32: int) -> float:
    bits = (raw_u32 << VALUE_PAYLOAD_SHIFT) & 0xFFFFFFFF
    return struct.unpack("<f", struct.pack("<I", bits))[0]


def format_float30(value: float, raw_u32: int) -> str:
    """Return shortest decimal representation that round-trips identically to raw_u32."""
    if math.isnan(value):
        return "(0.0 / 0.0)"
    if math.isinf(value):
        return "math.huge" if value > 0 else "-math.huge"
    if value == 0.0:
        return "-0.0" if math.copysign(1.0, value) < 0 else "0.0"

    target_payload = raw_u32 & VALUE_PAYLOAD_MASK
    abs_val = abs(value)
    if 1e-4 <= abs_val < 1e7:
        for frac in range(0, 8):
            cand = f"{value:.{frac}f}"
            if "." in cand:
                cand = cand.rstrip("0")
                if cand.endswith("."):
                    cand += "0"
            else:
                cand += ".0"
            try:
                rt_raw = encode_float30(float(cand))
            except OverflowError:
                continue
            if (rt_raw & VALUE_PAYLOAD_MASK) == target_payload:
                return cand
    for digits in range(1, 10):
        cand = f"{value:.{digits}g}"
        if "." not in cand and "e" not in cand and "E" not in cand:
            cand += ".0"
        try:
            rt_raw = encode_float30(float(cand))
        except OverflowError:
            continue
        if (rt_raw & VALUE_PAYLOAD_MASK) == target_payload:
            return cand
    s = repr(value)
    if "." not in s and "e" not in s and "E" not in s:
        s += ".0"
    return s


def read_cstring(data: bytes, offset: int) -> str:
    if offset <= 0 or offset >= len(data):
        return ""
    end = data.find(b"\x00", offset)
    if end < 0:
        end = len(data)
    return data[offset:end].decode("utf-8", errors="replace")


def decode_tagged_value(data: bytes, raw_u32: int) -> TaggedValue:
    kind = ValueType((raw_u32 >> VALUE_TYPE_SHIFT) & 0x3)
    if kind == ValueType.RAW:
        return TaggedValue(kind=kind, raw=raw_u32, int_val=raw_u32)
    if kind == ValueType.INT:
        return TaggedValue(kind=kind, raw=raw_u32, int_val=sign_extend_30(raw_u32))
    if kind == ValueType.FLOAT:
        return TaggedValue(kind=kind, raw=raw_u32, float_val=decode_float30(raw_u32))
    offset = sign_extend_30(raw_u32) & 0xFFFFFFFF
    return TaggedValue(kind=kind, raw=raw_u32, int_val=offset, str_val=read_cstring(data, offset))


@dataclass(frozen=True)
class Instruction:
    pc: int
    size: int
    opcode: Opcode
    imm_size: int = 0
    value: Optional[TaggedValue] = None
    operand: int = 0
    group: int = 0
    command: int = 0
    argc: int = 0
    script_name: str = ""
    func_name: str = ""


@dataclass
class GlobalVar:
    index: int
    name: str
    is_string: bool


@dataclass
class ScpFunction:
    index: int
    name: str
    code_offset: int
    code_end: int
    param_count: int
    keep_name: bool
    default_count: int
    defaults: List[TaggedValue]
    param_flags: List[int]
    statement_count: int
    name_hash: int
    instructions: List[Instruction] = field(default_factory=list)

    @property
    def varout_params(self) -> Tuple[int, ...]:
        return tuple(i for i, fl in enumerate(self.param_flags) if (fl & REF_PARAM_FLAG) != 0)


@dataclass
class ScpProgram:
    name: str
    raw: bytes
    function_table_offset: int
    global_table_offset: int
    functions: List[ScpFunction]
    globals: List[GlobalVar]

    def function_by_index(self, index: int) -> ScpFunction:
        return self.functions[index]


class ScpParseError(ValueError):
    """Raised when a #scp binary violates expected format or opcode constraints."""


def parse_scp(data: bytes, name: str = "") -> ScpProgram:
    if len(data) < HEADER_SIZE:
        raise ScpParseError(f"{name}: file too short ({len(data)} bytes)")
    magic, func_off, func_cnt, glob_off, glob_cnt = struct.unpack_from("<IIIII", data, 0)
    if magic != SCP_MAGIC:
        raise ScpParseError(f"{name}: invalid magic 0x{magic:08X}")

    globals_list: List[GlobalVar] = []
    for gi in range(glob_cnt):
        base = glob_off + gi * GLOBAL_ENTRY_SIZE
        if base + GLOBAL_ENTRY_SIZE > len(data):
            raise ScpParseError(f"{name}: global entry {gi} out of bounds")
        name_val, is_str = struct.unpack_from("<IB", data, base)
        gname = decode_tagged_value(data, name_val).str_val
        globals_list.append(GlobalVar(index=gi, name=gname, is_string=is_str != 0))

    raw_funcs: List[ScpFunction] = []
    for fi in range(func_cnt):
        base = func_off + fi * FUNC_ENTRY_SIZE
        if base + FUNC_ENTRY_SIZE > len(data):
            raise ScpParseError(f"{name}: function entry {fi} out of bounds")
        (
            code_off,
            param_cnt,
            keep_name,
            _res06,
            def_cnt,
            def_off,
            pflags_off,
            stmt_cnt,
            _stmt_off,
            name_hash,
            name_val,
        ) = struct.unpack_from("<IBBBBIIIIII", data, base)
        fname = decode_tagged_value(data, name_val).str_val

        defaults: List[TaggedValue] = []
        for di in range(def_cnt):
            raw_def = struct.unpack_from("<I", data, def_off + di * 4)[0]
            defaults.append(decode_tagged_value(data, raw_def))

        pflags: List[int] = []
        for pi in range(param_cnt):
            pflags.append(struct.unpack_from("<I", data, pflags_off + pi * 4)[0])

        raw_funcs.append(
            ScpFunction(
                index=fi,
                name=fname,
                code_offset=code_off,
                code_end=0,
                param_count=param_cnt,
                keep_name=keep_name != 0,
                default_count=def_cnt,
                defaults=defaults,
                param_flags=pflags,
                statement_count=stmt_cnt,
                name_hash=name_hash,
            )
        )

    # Collect all known section/table offsets to establish safe upper bounds for each function
    section_bounds = {len(data), func_off}
    if glob_cnt > 0:
        section_bounds.add(glob_off)
    for fi in range(func_cnt):
        base = func_off + fi * FUNC_ENTRY_SIZE
        (
            code_off,
            param_cnt,
            _keep,
            _res06,
            def_cnt,
            def_off,
            pflags_off,
            stmt_cnt,
            stmt_off,
            _nh,
            name_val,
        ) = struct.unpack_from("<IBBBBIIIIII", data, base)
        section_bounds.add(code_off)
        if def_cnt > 0:
            section_bounds.add(def_off)
        if param_cnt > 0:
            section_bounds.add(pflags_off)
        if stmt_cnt > 0:
            section_bounds.add(stmt_off)
        name_off = decode_tagged_value(data, name_val).int_val
        if name_off > 0:
            section_bounds.add(name_off)
    for gi in range(glob_cnt):
        base = glob_off + gi * GLOBAL_ENTRY_SIZE
        name_val = struct.unpack_from("<I", data, base)[0]
        name_off = decode_tagged_value(data, name_val).int_val
        if name_off > 0:
            section_bounds.add(name_off)

    sorted_bounds = sorted(b for b in section_bounds if 0 < b <= len(data))

    for fn in raw_funcs:
        # Upper bound is the smallest known section/function/string offset strictly greater than code_offset
        upper = len(data)
        for b in sorted_bounds:
            if b > fn.code_offset:
                upper = b
                break
        if fn.code_offset >= len(data):
            raise ScpParseError(f"{name}:{fn.name}: code_offset 0x{fn.code_offset:X} out of bounds")
        fn.instructions = _disassemble_reachable(data, fn.code_offset, upper, f"{name}:{fn.name}")
        fn.code_end = fn.instructions[-1].pc + fn.instructions[-1].size if fn.instructions else fn.code_offset

    return ScpProgram(
        name=name,
        raw=data,
        function_table_offset=func_off,
        global_table_offset=glob_off,
        functions=raw_funcs,
        globals=globals_list,
    )


def _decode_one(data: bytes, pc: int, end: int, label: str) -> Instruction:
    op_byte = data[pc]
    try:
        op = Opcode(op_byte)
    except ValueError as exc:
        raise ScpParseError(f"{label} @ 0x{pc:X}: unknown opcode 0x{op_byte:02X}") from exc
    ln = OPCODE_LENGTHS[op]
    if pc + ln > end:
        raise ScpParseError(f"{label} @ 0x{pc:X}: truncated opcode {op.name} (need {ln}, end 0x{end:X})")

    if op == Opcode.PUSH_IMMEDIATE:
        imm_sz = data[pc + 1]
        raw_u32 = struct.unpack_from("<I", data, pc + 2)[0]
        return Instruction(pc=pc, size=ln, opcode=op, imm_size=imm_sz, value=decode_tagged_value(data, raw_u32))
    if op in (Opcode.POP, Opcode.PUSH_REGISTER, Opcode.STORE_REGISTER, Opcode.POP_VALUES):
        return Instruction(pc=pc, size=ln, opcode=op, operand=data[pc + 1])
    if op in (
        Opcode.PUSH_LOCAL,
        Opcode.PUSH_DEREFERENCE,
        Opcode.STORE_LOCAL,
        Opcode.STORE_DEREFERENCE,
    ):
        off = struct.unpack_from("<i", data, pc + 1)[0]
        return Instruction(pc=pc, size=ln, opcode=op, operand=off)
    if op in (
        Opcode.PUSH_ADDRESS,
        Opcode.PUSH_GLOBAL,
        Opcode.STORE_GLOBAL,
        Opcode.JUMP,
        Opcode.JUMP_IF_TRUE,
        Opcode.JUMP_IF_FALSE,
        Opcode.PUSH_FRAME,
        Opcode.DEBUG,
    ):
        uval = struct.unpack_from("<I", data, pc + 1)[0]
        return Instruction(pc=pc, size=ln, opcode=op, operand=uval)
    if op in (Opcode.CALL_FUNCTION, Opcode.LINE):
        u16 = struct.unpack_from("<H", data, pc + 1)[0]
        return Instruction(pc=pc, size=ln, opcode=op, operand=u16)
    if op in (Opcode.CALL_SCRIPT, Opcode.GOTO_SCRIPT):
        s1, s2 = struct.unpack_from("<II", data, pc + 1)
        argc = data[pc + 9]
        return Instruction(
            pc=pc,
            size=ln,
            opcode=op,
            argc=argc,
            script_name=decode_tagged_value(data, s1).str_val,
            func_name=decode_tagged_value(data, s2).str_val,
        )
    if op == Opcode.COMMAND:
        g, c, argc = data[pc + 1], data[pc + 2], data[pc + 3]
        return Instruction(pc=pc, size=ln, opcode=op, group=g, command=c, argc=argc)
    return Instruction(pc=pc, size=ln, opcode=op)


def _disassemble_reachable(data: bytes, start: int, upper: int, label: str) -> List[Instruction]:
    """Graph-driven disassembly from entry `start`, stopping at terminators so trailing string pools are never parsed."""
    decoded = {}
    queue = [start]
    while queue:
        pc = queue.pop()
        while pc not in decoded and start <= pc < upper:
            ins = _decode_one(data, pc, upper, label)
            decoded[pc] = ins
            op = ins.opcode
            next_pc = pc + ins.size
            if op in (Opcode.RETURN, Opcode.GOTO_SCRIPT):
                break
            if op == Opcode.JUMP:
                tgt = ins.operand
                if start <= tgt < upper and tgt not in decoded:
                    queue.append(tgt)
                break
            if op in (Opcode.JUMP_IF_TRUE, Opcode.JUMP_IF_FALSE):
                tgt = ins.operand
                if start <= tgt < upper and tgt not in decoded:
                    queue.append(tgt)
                pc = next_pc
                continue
            pc = next_pc
    return [decoded[pc] for pc in sorted(decoded)]
