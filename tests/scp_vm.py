"""Faithful Python reference #scp VM matching #scp bytecode & 30-bit value semantics.

Used for trace-equivalence verification against decompiled Lua scripts.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import math
import struct
from typing import Any, Callable, Dict, List, Optional, Tuple

from ..scp_parser import (
    GLOBAL_INDEX_MASK,
    GLOBAL_REF_MASK,
    Opcode,
    REF_PARAM_FLAG,
    SCRIPT_FRAME_MARKER,
    ScpProgram,
    TOP_FRAME_MARKER,
    VALUE_PAYLOAD_MASK,
    VALUE_PAYLOAD_SHIFT,
    VALUE_TYPE_SHIFT,
    ValueType,
    decode_float30,
    encode_float30,
    read_cstring,
    sign_extend_30,
)


INT_BITS = int(ValueType.INT) << VALUE_TYPE_SHIFT
FLOAT_BITS = int(ValueType.FLOAT) << VALUE_TYPE_SHIFT
STRING_BITS = int(ValueType.STRING) << VALUE_TYPE_SHIFT
INT_ZERO = INT_BITS


def make_int(v: int) -> int:
    return (v & VALUE_PAYLOAD_MASK) | INT_BITS


def make_bool(b: bool) -> int:
    return make_int(1 if b else 0)


def type_of(raw: int) -> ValueType:
    return ValueType((raw >> VALUE_TYPE_SHIFT) & 0x3)


def int_or_zero(raw: int) -> int:
    if type_of(raw) == ValueType.INT:
        return sign_extend_30(raw)
    return 0


def to_int(raw: int) -> int:
    k = type_of(raw)
    if k == ValueType.INT:
        return sign_extend_30(raw)
    if k == ValueType.FLOAT:
        f = decode_float30(raw)
        return int(math.trunc(f))
    return 0


def float_or_zero(raw: int) -> float:
    k = type_of(raw)
    if k == ValueType.FLOAT:
        return decode_float30(raw)
    if k == ValueType.INT:
        return float(sign_extend_30(raw))
    return 0.0


def to_float(raw: int) -> Optional[float]:
    k = type_of(raw)
    if k == ValueType.FLOAT:
        return decode_float30(raw)
    if k == ValueType.INT:
        return float(sign_extend_30(raw))
    return None


def c_trunc_div(a: int, b: int) -> int:
    q = abs(a) // abs(b)
    return -q if (a < 0) ^ (b < 0) else q


def c_trunc_mod(a: int, b: int) -> int:
    return a - c_trunc_div(a, b) * b


def wrap32(v: int) -> int:
    v &= 0xFFFFFFFF
    return v - 0x100000000 if (v & 0x80000000) else v


def uses_float(left: int, right: int) -> bool:
    return type_of(left) == ValueType.FLOAT or type_of(right) == ValueType.FLOAT


@dataclass
class TraceEvent:
    kind: str  # "cmd", "call_script", "goto_script"
    target: Any
    args: Tuple[Any, ...]


class ScpVmError(RuntimeError):
    pass


class ScpVm:
    """Reference interpreter for raw #scp bytecode (fdk::script::Thread)."""

    def __init__(
        self,
        program: ScpProgram,
        cmd_handler: Optional[Callable[["ScpVm", int, int, List[Any]], Any]] = None,
        script_call_handler: Optional[Callable[["ScpVm", str, str, List[Any]], Any]] = None,
        goto_script_handler: Optional[Callable[["ScpVm", str, str, List[Any]], Any]] = None,
        extra_programs: Optional[Dict[str, ScpProgram]] = None,
        max_steps: int = 200_000,
    ) -> None:
        self.program = program
        self.programs: Dict[str, ScpProgram] = {program.name: program}
        if extra_programs:
            self.programs.update(extra_programs)
        self.cmd_handler = cmd_handler
        self.script_call_handler = script_call_handler
        self.goto_script_handler = goto_script_handler
        self.max_steps = max_steps

        self.stack = bytearray(0x8000)
        self.sp = 0
        self.pc = 0
        self.function_index = 0
        self.regs = [INT_ZERO, INT_ZERO, INT_ZERO, INT_ZERO]
        self.globals: Dict[str, List[int]] = {}
        self._init_globals(program)
        for p in (extra_programs or {}).values():
            self._init_globals(p)
        # Dynamic string pool for values returned by mock commands
        self._dyn_strings: Dict[int, str] = {}
        self._next_dyn_str_off = 0x20000000
        # Program pointer table for PushFrame / Return
        self._prog_ptrs: List[ScpProgram] = [program]
        self.trace: List[TraceEvent] = []
        self._cmd_argc = 0

    def _init_globals(self, prog: ScpProgram) -> None:
        if prog.name not in self.globals:
            vals = []
            for g in prog.globals:
                if g.is_string:
                    vals.append(STRING_BITS)
                else:
                    vals.append(INT_ZERO)
            self.globals[prog.name] = vals

    def _u32_at_stack(self, addr: int) -> int:
        return struct.unpack_from("<I", self.stack, addr)[0]

    def _write_u32_stack(self, addr: int, val: int) -> None:
        struct.pack_into("<I", self.stack, addr, val & 0xFFFFFFFF)

    def _push_u32(self, val: int) -> None:
        self._write_u32_stack(self.sp, val)
        self.sp += 4

    def _pop_u32(self) -> int:
        self.sp -= 4
        return self._u32_at_stack(self.sp)

    def encode_py(self, val: Any) -> int:
        if val is None:
            return INT_ZERO
        if isinstance(val, bool):
            return make_bool(val)
        if isinstance(val, int):
            return make_int(val)
        if isinstance(val, float):
            return encode_float30(val)
        if isinstance(val, str):
            off = self._next_dyn_str_off
            self._next_dyn_str_off += 1
            self._dyn_strings[off] = val
            return (off & VALUE_PAYLOAD_MASK) | STRING_BITS
        raise TypeError(f"Unsupported VM value: {val!r}")

    def decode_py(self, raw: int, prog: Optional[ScpProgram] = None) -> Any:
        p = prog or self.program
        k = type_of(raw)
        if k == ValueType.INT:
            return sign_extend_30(raw)
        if k == ValueType.FLOAT:
            return decode_float30(raw)
        if k == ValueType.STRING:
            off = raw & VALUE_PAYLOAD_MASK
            if off in self._dyn_strings:
                return self._dyn_strings[off]
            return read_cstring(p.raw, off) if off != 0 else ""
        return 0

    def cmd_argument_raw(self, index: int) -> int:
        return self._u32_at_stack(self.sp - 4 * (index + 1))

    def set_argument(self, index: int, value: Any) -> None:
        """Matches fdk::script::Thread::SetArgument(index, value) for varout commands."""
        raw_ref = self.cmd_argument_raw(index)
        ref = to_int(raw_ref)
        encoded = self.encode_py(value)
        if (ref & GLOBAL_REF_MASK) != 0:
            gidx = ref & GLOBAL_INDEX_MASK
            glist = self.globals[self.program.name]
            if gidx < len(glist):
                glist[gidx] = encoded
        else:
            self._write_u32_stack(ref, encoded)

    def set_result(self, value: Any) -> None:
        self.regs[0] = self.encode_py(value)

    def _read_str_from(self, raw: int, prog: ScpProgram) -> str:
        if type_of(raw) != ValueType.STRING:
            return ""
        off = raw & VALUE_PAYLOAD_MASK
        if off in self._dyn_strings:
            return self._dyn_strings[off]
        return read_cstring(prog.raw, off) if off != 0 else ""

    def call_function(self, func_name: str, args: Optional[List[Any]] = None) -> Any:
        args = args or []
        target_idx = -1
        for fn in self.program.functions:
            if fn.name == func_name:
                target_idx = fn.index
                break
        if target_idx < 0:
            raise ScpVmError(f"Function not found: {func_name}")

        fn = self.program.functions[target_idx]
        self.sp = 0
        self.regs = [INT_ZERO, INT_ZERO, INT_ZERO, INT_ZERO]
        self._push_u32(TOP_FRAME_MARKER)

        # Push defaults for omitted trailing args (highest index first, matching Thread::CallByIndex)
        n_args = len(args)
        defaults_needed = min(fn.default_count, max(0, fn.param_count - n_args))
        for i in range(defaults_needed):
            def_idx = fn.default_count - i - 1
            self._push_u32(fn.defaults[def_idx].raw)

        missing = fn.param_count - defaults_needed - n_args
        for _ in range(max(0, missing)):
            self._push_u32(INT_ZERO)

        count = min(n_args, fn.param_count)
        for i in range(count - 1, -1, -1):
            self._push_u32(self.encode_py(args[i]))

        self.pc = fn.code_offset
        self.function_index = target_idx
        self._run_loop()
        return self.decode_py(self.regs[0])

    def _run_loop(self) -> None:
        steps = 0
        while True:
            steps += 1
            if steps > self.max_steps:
                raise ScpVmError(f"Step limit ({self.max_steps}) exceeded at pc=0x{self.pc:X}")
            data = self.program.raw
            if self.pc >= len(data):
                return
            op = Opcode(data[self.pc])
            start = self.pc
            self.pc += 1

            if op == Opcode.PUSH_IMMEDIATE:
                sz = data[self.pc]
                val = struct.unpack_from("<I", data, start + 2)[0]
                self.pc = start + 6
                if sz == 4:
                    self._push_u32(val)
                else:
                    for b in range(sz):
                        self.stack[self.sp + b] = (val >> (b * 8)) & 0xFF if b < 4 else 0
                    self.sp += sz

            elif op == Opcode.POP:
                n = data[self.pc]
                self.sp -= n
                self.pc = start + 2

            elif op == Opcode.PUSH_LOCAL:
                off = struct.unpack_from("<i", data, self.pc)[0]
                self.pc = start + 5
                val = self._u32_at_stack(self.sp + off)
                self._push_u32(val)

            elif op == Opcode.PUSH_DEREFERENCE:
                off = struct.unpack_from("<i", data, self.pc)[0]
                self.pc = start + 5
                slot = self._u32_at_stack(self.sp + off)
                ref = to_int(slot)
                if (ref & GLOBAL_REF_MASK) != 0:
                    gidx = ref & GLOBAL_INDEX_MASK
                    glist = self.globals[self.program.name]
                    val = glist[gidx] if gidx < len(glist) else INT_ZERO
                else:
                    val = self._u32_at_stack(ref)
                self._push_u32(val)

            elif op == Opcode.PUSH_ADDRESS:
                off = struct.unpack_from("<i", data, self.pc)[0]
                self.pc = start + 5
                addr = ((self.sp + off) & VALUE_PAYLOAD_MASK) | INT_BITS
                self._push_u32(addr)

            elif op == Opcode.STORE_LOCAL:
                off = struct.unpack_from("<i", data, self.pc)[0]
                self.pc = start + 5
                self.sp -= 4
                val = self._u32_at_stack(self.sp)
                self._write_u32_stack(self.sp + off, val)

            elif op == Opcode.STORE_DEREFERENCE:
                off = struct.unpack_from("<i", data, self.pc)[0]
                self.pc = start + 5
                self.sp -= 4
                val = self._u32_at_stack(self.sp)
                slot = self._u32_at_stack(self.sp + off)
                ref = to_int(slot)
                if (ref & GLOBAL_REF_MASK) != 0:
                    gidx = ref & GLOBAL_INDEX_MASK
                    glist = self.globals[self.program.name]
                    if gidx < len(glist):
                        glist[gidx] = val
                else:
                    self._write_u32_stack(ref, val)

            elif op == Opcode.PUSH_GLOBAL:
                idx = struct.unpack_from("<I", data, self.pc)[0]
                self.pc = start + 5
                glist = self.globals[self.program.name]
                if (idx & GLOBAL_REF_MASK) != 0:
                    self._push_u32(make_int(idx))
                else:
                    self._push_u32(glist[idx] if idx < len(glist) else INT_ZERO)

            elif op == Opcode.STORE_GLOBAL:
                idx = struct.unpack_from("<I", data, self.pc)[0]
                self.pc = start + 5
                val = self._pop_u32()
                glist = self.globals[self.program.name]
                if idx < len(glist):
                    glist[idx] = val

            elif op == Opcode.PUSH_REGISTER:
                ridx = data[self.pc]
                self.pc = start + 2
                self._push_u32(self.regs[ridx])

            elif op == Opcode.STORE_REGISTER:
                ridx = data[self.pc]
                self.pc = start + 2
                self.regs[ridx] = self._pop_u32()

            elif op == Opcode.JUMP:
                target = struct.unpack_from("<I", data, self.pc)[0]
                self.pc = target

            elif op == Opcode.CALL_FUNCTION:
                fid = struct.unpack_from("<H", data, self.pc)[0]
                fn = self.program.functions[fid]
                self.function_index = fid
                self.pc = fn.code_offset

            elif op == Opcode.RETURN:
                marker = self._pop_u32()
                if marker == TOP_FRAME_MARKER:
                    return
                if marker == SCRIPT_FRAME_MARKER:
                    prog_id = self._pop_u32()
                    _hi = self._pop_u32()
                    ret_pc = self._pop_u32()
                    ret_fid = self._pop_u32()
                    self.program = self._prog_ptrs[prog_id]
                    self.function_index = ret_fid
                    self.pc = ret_pc
                else:
                    # marker was actually ret_pc; next pop is ret_fid
                    ret_pc = marker
                    ret_fid = self._pop_u32()
                    self.function_index = ret_fid
                    self.pc = ret_pc

            elif op in (Opcode.JUMP_IF_TRUE, Opcode.JUMP_IF_FALSE):
                target = struct.unpack_from("<I", data, self.pc)[0]
                self.pc = start + 5
                v = self._pop_u32()
                k = type_of(v)
                truthy = (k in (ValueType.INT, ValueType.FLOAT)) and (to_int(v) != 0)
                if (op == Opcode.JUMP_IF_TRUE and truthy) or (op == Opcode.JUMP_IF_FALSE and not truthy):
                    self.pc = target

            elif op in (
                Opcode.ADD,
                Opcode.SUBTRACT,
                Opcode.MULTIPLY,
                Opcode.DIVIDE,
                Opcode.MODULO,
                Opcode.EQUAL,
                Opcode.NOT_EQUAL,
                Opcode.GREATER,
                Opcode.GREATER_EQUAL,
                Opcode.LESS,
                Opcode.LESS_EQUAL,
                Opcode.BIT_AND,
                Opcode.BIT_OR,
                Opcode.LOGICAL_AND,
                Opcode.LOGICAL_OR,
            ):
                right = self._pop_u32()
                left = self._pop_u32()
                self._push_u32(self._eval_binary(op, left, right))

            elif op == Opcode.NEGATE:
                v = self._pop_u32()
                if type_of(v) == ValueType.FLOAT:
                    bits = ((v << VALUE_PAYLOAD_SHIFT) & 0xFFFFFFFF) ^ 0x80000000
                    f = struct.unpack("<f", struct.pack("<I", bits))[0]
                    self._push_u32(encode_float30(f))
                elif type_of(v) == ValueType.INT:
                    self._push_u32(make_int(wrap32(-sign_extend_30(v))))
                else:
                    self._push_u32(v)

            elif op == Opcode.NOT:
                v = self._pop_u32()
                if type_of(v) == ValueType.INT:
                    self._push_u32(make_bool(sign_extend_30(v) == 0))
                else:
                    self._push_u32(v)

            elif op == Opcode.BIT_NOT:
                v = self._pop_u32()
                if type_of(v) == ValueType.INT:
                    self._push_u32(make_int(~sign_extend_30(v)))
                else:
                    self._push_u32(v)

            elif op == Opcode.PUSH_FRAME:
                ret_pc = struct.unpack_from("<I", data, self.pc)[0]
                self.pc = start + 5
                if self.program not in self._prog_ptrs:
                    self._prog_ptrs.append(self.program)
                prog_id = self._prog_ptrs.index(self.program)
                self._push_u32(self.function_index)
                self._push_u32(ret_pc)
                self._push_u32(0)       # high 32 bits of 64-bit pointer
                self._push_u32(prog_id) # low 32 bits
                self._push_u32(SCRIPT_FRAME_MARKER)

            elif op == Opcode.CALL_SCRIPT:
                s_raw, f_raw, argc = struct.unpack_from("<IIB", data, self.pc)
                self.pc = start + 10
                sname = self._read_str_from(s_raw, self.program)
                fname = self._read_str_from(f_raw, self.program)
                # Arguments are top of stack: arg[0] at sp-4, arg[argc-1] at sp-4*argc
                raw_args = [self._u32_at_stack(self.sp - 4 * (i + 1)) for i in range(argc)]
                py_args = [self.decode_py(r) for r in raw_args]
                self.sp -= argc * 4
                self.trace.append(TraceEvent("call_script", (sname, fname), tuple(py_args)))
                if self.script_call_handler is not None:
                    res = self.script_call_handler(self, sname, fname, py_args)
                    if res is not None:
                        self.regs[0] = self.encode_py(res)
                # Return via the ScriptFrame pushed right before CALL_SCRIPT
                marker = self._pop_u32()
                assert marker == SCRIPT_FRAME_MARKER
                prog_id = self._pop_u32()
                _hi = self._pop_u32()
                ret_pc = self._pop_u32()
                ret_fid = self._pop_u32()
                self.program = self._prog_ptrs[prog_id]
                self.function_index = ret_fid
                self.pc = ret_pc

            elif op == Opcode.GOTO_SCRIPT:
                s_raw, f_raw, argc = struct.unpack_from("<IIB", data, self.pc)
                self.pc = start + 10
                sname = self._read_str_from(s_raw, self.program)
                fname = self._read_str_from(f_raw, self.program)
                raw_args = [self._u32_at_stack(self.sp - 4 * (i + 1)) for i in range(argc)]
                py_args = [self.decode_py(r) for r in raw_args]
                self.trace.append(TraceEvent("goto_script", (sname, fname), tuple(py_args)))
                if self.goto_script_handler is not None:
                    res = self.goto_script_handler(self, sname, fname, py_args)
                    if res is not None:
                        self.regs[0] = self.encode_py(res)
                return

            elif op == Opcode.COMMAND:
                group, cmd, argc = data[self.pc], data[self.pc + 1], data[self.pc + 2]
                self.pc = start + 4
                self._cmd_argc = argc
                raw_args = [self._u32_at_stack(self.sp - 4 * (i + 1)) for i in range(argc)]
                py_args = [self.decode_py(r) for r in raw_args]
                self.trace.append(TraceEvent("cmd", (group, cmd), tuple(py_args)))
                if self.cmd_handler is not None:
                    res = self.cmd_handler(self, group, cmd, py_args)
                    if res is not None:
                        self.regs[0] = self.encode_py(res)

            elif op == Opcode.LINE:
                self.pc = start + 3

            elif op == Opcode.POP_VALUES:
                cnt = data[self.pc]
                self.sp -= cnt * 4
                self.pc = start + 2

            elif op == Opcode.DEBUG:
                self.pc = start + 5

            else:
                raise ScpVmError(f"Unsupported opcode 0x{op:02X} at pc=0x{start:X}")

    def _eval_binary(self, op: Opcode, left: int, right: int) -> int:
        if op == Opcode.ADD:
            if uses_float(left, right):
                return encode_float30(float_or_zero(right) + float_or_zero(left))
            base = int_or_zero(left)
            return make_int(wrap32(base + sign_extend_30(right))) if type_of(right) == ValueType.INT else make_int(base)

        if op == Opcode.SUBTRACT:
            if uses_float(left, right):
                return encode_float30(float_or_zero(left) - float_or_zero(right))
            base = int_or_zero(left)
            return make_int(wrap32(base - sign_extend_30(right))) if type_of(right) == ValueType.INT else make_int(base)

        if op == Opcode.MULTIPLY:
            if uses_float(left, right):
                return encode_float30(float_or_zero(right) * float_or_zero(left))
            if type_of(right) != ValueType.INT:
                return INT_ZERO
            return make_int(wrap32(int_or_zero(left) * sign_extend_30(right)))

        if op == Opcode.DIVIDE:
            if uses_float(left, right):
                lv = float_or_zero(left)
                rv = float_or_zero(right)
                if rv == 0.0:
                    if lv == 0.0 or math.isnan(lv):
                        res = float("nan")
                    else:
                        neg = (math.copysign(1.0, lv) < 0) ^ (math.copysign(1.0, rv) < 0)
                        res = float("-inf") if neg else float("inf")
                else:
                    res = lv / rv
                return encode_float30(res)
            b = int_or_zero(right)
            if b == 0:
                raise ScpVmError("Integer division by zero")
            return make_int(c_trunc_div(int_or_zero(left), b))

        if op == Opcode.MODULO:
            if type_of(right) != ValueType.INT and type_of(left) != ValueType.INT:
                return left
            b = to_int(right)
            if b == 0:
                raise ScpVmError("Integer modulo by zero")
            return make_int(c_trunc_mod(to_int(left), b))

        if op in (Opcode.EQUAL, Opcode.NOT_EQUAL):
            if type_of(left) == ValueType.STRING and type_of(right) == ValueType.STRING:
                same = self._read_str_from(left, self.program) == self._read_str_from(right, self.program)
            elif uses_float(left, right):
                same = float_or_zero(left) == float_or_zero(right)
            else:
                base = int_or_zero(left)
                same = (base == sign_extend_30(right)) if type_of(right) == ValueType.INT else (base == 0)
            return make_bool(same if op == Opcode.EQUAL else (not same))

        if op == Opcode.GREATER:
            if uses_float(left, right):
                return make_bool(float_or_zero(left) > float_or_zero(right))
            base = int_or_zero(left)
            return make_bool(base > sign_extend_30(right) if type_of(right) == ValueType.INT else base > 0)

        if op == Opcode.GREATER_EQUAL:
            if uses_float(left, right):
                return make_bool(float_or_zero(left) >= float_or_zero(right))
            base = int_or_zero(left)
            return make_bool(base >= sign_extend_30(right) if type_of(right) == ValueType.INT else base >= 0)

        if op == Opcode.LESS:
            if uses_float(left, right):
                return make_bool(float_or_zero(right) > float_or_zero(left))
            base = int_or_zero(left)
            return make_bool(base < sign_extend_30(right) if type_of(right) == ValueType.INT else base < 0)

        if op == Opcode.LESS_EQUAL:
            if uses_float(left, right):
                return make_bool(float_or_zero(right) >= float_or_zero(left))
            base = int_or_zero(left)
            return make_bool(base <= sign_extend_30(right) if type_of(right) == ValueType.INT else base <= 0)

        if op == Opcode.BIT_AND:
            if type_of(right) != ValueType.INT and type_of(left) != ValueType.INT:
                return left
            return make_int(to_int(left) & to_int(right))

        if op == Opcode.BIT_OR:
            if type_of(right) != ValueType.INT and type_of(left) != ValueType.INT:
                return left
            return make_int(to_int(left) | to_int(right))

        if op == Opcode.LOGICAL_AND:
            if uses_float(left, right):
                lf, rf = to_float(left), to_float(right)
                return make_bool(lf is not None and lf != 0.0 and rf is not None and rf != 0.0)
            return make_bool(
                type_of(left) == ValueType.INT
                and sign_extend_30(left) != 0
                and type_of(right) == ValueType.INT
                and sign_extend_30(right) != 0
            )

        if op == Opcode.LOGICAL_OR:
            if uses_float(left, right):
                lf, rf = to_float(left), to_float(right)
                if lf is not None and lf != 0.0:
                    return make_bool(True)
                return make_bool(rf is not None and rf != 0.0)
            if type_of(left) == ValueType.INT and sign_extend_30(left) != 0:
                return make_bool(True)
            return make_bool(type_of(right) == ValueType.INT and sign_extend_30(right) != 0)

        raise ScpVmError(f"Unhandled binary op: {op}")
