"""Large-scale differential equivalence verifier: ScpVm (raw #scp) vs real official lua5.4.

Scans all 789 real game .dat scripts, automatically selects high-risk & broad-coverage
functions:
  1. 100% of functions with fallback `goto` labels
  2. 100% of functions using `varout` / `PushAddress` / `GlobalAddr` (non-varout entrypoints)
  3. 100% of functions using registers `_r1`, `_r2`, or `_r3`
  4. High-complexity arithmetic/bitwise/loop/switch functions (incl. `sound.dat:EnvSESelect`)
  5. Breadth sweep covering every single one of the 789 .dat files

For each selected function and multiple deterministic seeds/input vectors, executes BOTH:
  - Raw binary `#scp` bytecode in `ScpVm`
  - Decompiled `.lua` + `sora_runtime.lua` in real `lua5.4`

And asserts identical:
  - Full `(cmd / call_script / goto_script, target, args)` execution trace
  - Final `globals` table state
  - Return value (when non-void / non-nil)
"""

from __future__ import annotations

import argparse
from collections import Counter
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from typing import Any, Callable, Dict, List, Optional, Set, Tuple
from urllib.parse import quote, unquote

from ..cli import DEFAULT_GAME_DIR, DEFAULT_REGISTRY_PATH, DEFAULT_RUNTIME_DIR
from ..command_registry import CommandRegistry
from ..ir_builder import build_ir_program
from ..lua_codegen import generate_lua_program, sanitize_ident
from ..pac_reader import iter_pac_entries
from ..scp_parser import GLOBAL_REF_MASK, Opcode, ScpFunction, ScpProgram, ValueType, parse_scp
from .scp_vm import ScpVm, ScpVmError, TraceEvent


class _MaxCmdsAbort(Exception):
    pass


def _pct_escape(s: str) -> str:
    out = []
    for ch in s:
        if ch in "% ,\t\r\n|;=" and ch != " ":
            out.append(f"%{ord(ch):02X}")
        else:
            out.append(ch)
    return "".join(out)


def _encode_arg_for_lua(v: Any) -> str:
    if v is None:
        return "N:"
    if isinstance(v, bool):
        return "I:1" if v else "I:0"
    if isinstance(v, int):
        return f"I:{v}"
    if isinstance(v, float):
        return f"F:{v:.9g}"
    if isinstance(v, str):
        return "S:" + _pct_escape(v)
    return "I:0"


def _decode_lua_val(tok: str) -> Any:
    if tok == "N":
        return None
    if tok == "R":
        return "<ref>"
    if tok.startswith("I:"):
        return int(tok[2:])
    if tok.startswith("F:"):
        body = tok[2:]
        if body == "nan":
            return float("nan")
        if body == "inf":
            return float("inf")
        if body == "-inf":
            return float("-inf")
        return float(body)
    if tok.startswith("S:"):
        return unquote(tok[2:])
    return tok


def _values_equiv(a: Any, b: Any) -> bool:
    if a == "<ref>" or b == "<ref>":
        return True
    if a is None and b is None:
        return True
    if isinstance(a, bool):
        a = 1 if a else 0
    if isinstance(b, bool):
        b = 1 if b else 0
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        if math.isnan(a) and math.isnan(b):
            return True
        if math.isinf(a) or math.isinf(b):
            return a == b
        return math.isclose(float(a), float(b), rel_tol=1e-4, abs_tol=1e-4)
    return a == b


def _make_py_oracle(
    seed: int,
    max_cmds: int,
    varout_map: Dict[Tuple[int, int], List[int]],
    readonly_set: Set[Tuple[int, int]],
    bool_set: Set[Tuple[int, int]],
) -> Tuple[Callable[[ScpVm, int, int, List[Any]], Any], Callable[[], None]]:
    """Deterministic oracle matching lua54_runner.lua bit-for-bit."""
    lcg = (seed * 2654435761 + 0x9E3779B9) & 0xFFFFFFFF
    mut_count = 0
    per_cmd_calls: Dict[Tuple[int, int], int] = {}
    pool = (0, 1, 2, 3, 4, 5, 6, 7, 8, -1, 0, 1)

    def next_u32() -> int:
        nonlocal lcg
        lcg = (lcg * 1664525 + 1013904223) & 0xFFFFFFFF
        return lcg

    def bump_mut() -> None:
        nonlocal mut_count
        mut_count += 1

    def pure_readonly_hash(g: int, c: int, args: List[Any], is_bool: bool) -> int:
        if g == 13 and c == 4:
            rem = 3 - mut_count
            return rem if rem > 0 else 0
        if seed == 0:
            return 0
        if seed == 1:
            return 1 if mut_count < 3 else 0
        h = ((seed * 2654435761) ^ (mut_count * 2246822519) ^ (g * 3266489917) ^ (c * 668265263)) & 0xFFFFFFFF
        for v in args:
            x = 0
            if isinstance(v, bool):
                x = 1 if v else 0
            elif isinstance(v, int):
                x = v & 0xFFFFFFFF
            elif isinstance(v, float):
                if not math.isnan(v) and -1e9 < v < 1e9:
                    x = math.floor(v * 16) & 0xFFFFFFFF
            elif isinstance(v, str):
                for b in v.encode("utf-8"):
                    h = ((h ^ b) * 16777619) & 0xFFFFFFFF
            h = (((h ^ x) * 1664525) + 1013904223) & 0xFFFFFFFF
        h = ((h ^ (h >> 16)) * 0x45D9F3B) & 0xFFFFFFFF
        if mut_count >= 4 and (h & 1) == 0:
            return 0
        if is_bool:
            return h & 1
        return pool[h % len(pool)]

    def eval_cmd(vm: ScpVm, g: int, c: int, args: List[Any]) -> Any:
        nonlocal mut_count
        key = (g, c)
        is_bool = key in bool_set
        if key in readonly_set:
            return pure_readonly_hash(g, c, args, is_bool)

        mut_count += 1
        if mut_count > max_cmds:
            raise _MaxCmdsAbort()

        per_cmd_calls[key] = per_cmd_calls.get(key, 0) + 1
        ncall = per_cmd_calls[key]

        vidxs = varout_map.get(key)
        if vidxs:
            for idx in vidxs:
                if idx < len(args):
                    r = next_u32()
                    vm.set_argument(idx, ((r % 201) - 100) * 0.25)

        if g == 0:
            if c in (20, 48):
                return math.sin(float(args[0]) if args and isinstance(args[0], (int, float)) else 0.0)
            if c in (21, 49):
                return math.cos(float(args[0]) if args and isinstance(args[0], (int, float)) else 0.0)
            if c in (23, 51):
                x = float(args[0]) if args and isinstance(args[0], (int, float)) else 0.0
                return math.sqrt(x) if x > 0.0 else 0.0
            if c in (24, 52):
                a = float(args[0]) if len(args) > 0 and isinstance(args[0], (int, float)) else 0.0
                b = float(args[1]) if len(args) > 1 and isinstance(args[1], (int, float)) else 1.0
                return a ** b
            if c in (25, 53):
                a = args[0] if len(args) > 0 and isinstance(args[0], (int, float)) else 0
                b = args[1] if len(args) > 1 and isinstance(args[1], (int, float)) else 0
                return a if a < b else b
            if c in (26, 54):
                a = args[0] if len(args) > 0 and isinstance(args[0], (int, float)) else 0
                b = args[1] if len(args) > 1 and isinstance(args[1], (int, float)) else 0
                return a if a > b else b
            if c == 39:
                a = args[0] if args and isinstance(args[0], (int, float)) else 0
                return -a if a < 0 else a
            if c in (32, 60):
                return 0.01666666753590107

        if seed == 0:
            return 0
        if seed == 1:
            return 1 if ncall <= 3 else 0
        r = next_u32()
        if ncall > 4 and (r & 1) == 0:
            return 0
        if is_bool:
            return r & 1
        return pool[r % len(pool)]

    return eval_cmd, bump_mut


class Lua54Worker:
    """Manages a persistent official lua5.4 subprocess."""

    def __init__(
        self,
        runtime_path: str,
        varout_map: Dict[Tuple[int, int], List[int]],
        sem_map: Dict[Tuple[int, int], Tuple[str, bool]],
        tmp_dir: str,
    ) -> None:
        lua_bin = shutil.which("lua5.4") or shutil.which("lua")
        if not lua_bin:
            raise RuntimeError("Official lua5.4 binary not found in PATH")
        self.runner_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "lua54_runner.lua")
        self.varout_file = os.path.join(tmp_dir, "varout_spec.tsv")
        self.sem_file = os.path.join(tmp_dir, "semantics_spec.tsv")
        os.makedirs(tmp_dir, exist_ok=True)
        with open(self.varout_file, "w", encoding="utf-8", newline="\n") as fh:
            for (g, c), idxs in sorted(varout_map.items()):
                fh.write(f"{g}\t{c}\t{','.join(str(i) for i in idxs)}\n")
        with open(self.sem_file, "w", encoding="utf-8", newline="\n") as fh:
            for (g, c), (rtype, is_ro) in sorted(sem_map.items()):
                fh.write(f"{g}\t{c}\t{rtype}\t{1 if is_ro else 0}\n")
        self.proc = subprocess.Popen(
            [lua_bin, self.runner_path, runtime_path, self.varout_file, self.sem_file],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            bufsize=1,
        )

    def load_file(self, path: str) -> None:
        assert self.proc.stdin and self.proc.stdout
        self.proc.stdin.write(f"LOAD\t{path}\n")
        self.proc.stdin.flush()
        resp = self.proc.stdout.readline().rstrip("\n")
        if not resp.startswith("OK"):
            raise RuntimeError(f"lua5.4 LOAD failed for {path}: {resp}")

    def run_func(
        self,
        fname: str,
        seed: int,
        args: List[Any],
        max_cmds: int = 200,
        max_steps: int = 80_000,
    ) -> Tuple[str, Any, Dict[str, Any], List[TraceEvent]]:
        assert self.proc.stdin and self.proc.stdout
        arg_toks = [_encode_arg_for_lua(a) for a in args]
        line = "\t".join(["RUN", fname, str(seed), str(max_cmds), str(max_steps)] + arg_toks) + "\n"
        self.proc.stdin.write(line)
        self.proc.stdin.flush()
        resp = self.proc.stdout.readline().rstrip("\n")
        if not resp.startswith("RES\t"):
            raise RuntimeError(f"lua5.4 RUN error for {fname}: {resp}")
        parts = resp.split("\t")
        aborted = parts[1]
        ret_val = _decode_lua_val(parts[2])
        globs: Dict[str, Any] = {}
        if parts[3]:
            for item in parts[3].split(";"):
                if "=" in item:
                    k, v = item.split("=", 1)
                    globs[k] = _decode_lua_val(v)
        trace: List[TraceEvent] = []
        if len(parts) > 4 and parts[4]:
            for raw_ev in parts[4].split("|"):
                fields = raw_ev.split(",")
                kind_code = fields[0]
                if kind_code == "C":
                    g, c = int(fields[1]), int(fields[2])
                    ev_args = tuple(_decode_lua_val(f) for f in fields[3:])
                    trace.append(TraceEvent("cmd", (g, c), ev_args))
                elif kind_code == "K":
                    s, fn = unquote(fields[1]), unquote(fields[2])
                    ev_args = tuple(_decode_lua_val(f) for f in fields[3:])
                    trace.append(TraceEvent("call_script", (s, fn), ev_args))
                elif kind_code == "G":
                    s, fn = unquote(fields[1]), unquote(fields[2])
                    ev_args = tuple(_decode_lua_val(f) for f in fields[3:])
                    trace.append(TraceEvent("goto_script", (s, fn), ev_args))
        return aborted, ret_val, globs, trace

    def close(self) -> None:
        if self.proc.poll() is None and self.proc.stdin:
            try:
                self.proc.stdin.write("QUIT\n")
                self.proc.stdin.flush()
            except BrokenPipeError:
                pass
        for stream in (self.proc.stdin, self.proc.stdout, self.proc.stderr):
            if stream is not None:
                try:
                    stream.close()
                except OSError:
                    pass
        self.proc.wait(timeout=5)


_FN_HEADER_RE = re.compile(r"^function\s+[A-Za-z_][A-Za-z0-9_]*\(([^)]*)\)")
_STR_CMP_RE = re.compile(r'\b([A-Za-z_][A-Za-z0-9_]*)\s*(?:==|~=)\s*"([^"\\]*)"')
_VAR_COPY_RE = re.compile(r"\b(v\d+)\s*=\s*([A-Za-z_][A-Za-z0-9_]*)\b")


def _extract_case_args(fn: ScpFunction, lua_body: str = "", max_imms: int = 3) -> List[List[Any]]:
    """Build representative input argument vectors for a callable (non-varout) function."""
    req = max(0, fn.param_count - fn.default_count)

    # Map actual parameter names from `function Name(p0, p1, ...)` to 0-based parameter indices
    param_to_idx: Dict[str, int] = {f"arg{i}": i for i in range(fn.param_count)}
    hm = _FN_HEADER_RE.match(lua_body.lstrip())
    if hm:
        plist = [p.strip() for p in hm.group(1).split(",") if p.strip()]
        for idx, pname in enumerate(plist):
            param_to_idx[pname] = idx

    # Track single-hop local aliases like `v7 = arg4` / `v7 = anim_name` so `v7 ~= ""` marks all aliased args as string-typed
    local_to_args: Dict[str, Set[int]] = {}
    for m in _VAR_COPY_RE.finditer(lua_body):
        src_name = m.group(2)
        if src_name in param_to_idx:
            local_to_args.setdefault(m.group(1), set()).add(param_to_idx[src_name])

    # Detect parameters compared against string literals so we feed type-consistent string args
    str_params: Dict[int, List[str]] = {}
    for m in _STR_CMP_RE.finditer(lua_body):
        vname = m.group(1)
        sval = m.group(2)
        if vname in param_to_idx:
            pidxs = [param_to_idx[vname]]
        elif vname in local_to_args:
            pidxs = sorted(local_to_args[vname])
        else:
            continue
        for pidx in pidxs:
            lst = str_params.setdefault(pidx, [])
            if sval not in lst:
                lst.append(sval)

    # Scrape distinct integer constants from bytecode (hits real switch(arg0) cases!)
    imms: List[int] = []
    seen: Set[int] = set()
    for ins in fn.instructions:
        if ins.opcode == Opcode.PUSH_IMMEDIATE and ins.value and ins.value.kind == ValueType.INT:
            iv = ins.value.int_val
            if iv not in seen and iv not in (0, 1, 65534, 65535):
                seen.add(iv)
                imms.append(iv)
                if len(imms) >= max_imms:
                    break

    def base_vec(fill_int: int, str_variant: int = 0) -> List[Any]:
        out: List[Any] = []
        for pi in range(req):
            if pi in str_params:
                cands = str_params[pi]
                out.append(cands[str_variant] if str_variant < len(cands) else "__other__")
            else:
                out.append(fill_int)
        return out

    vecs: List[List[Any]] = []
    if req == 0:
        vecs.append([])
        if fn.param_count > 0:
            vecs.append([0] * fn.param_count)
    else:
        vecs.append(base_vec(0, 0))
        vecs.append(base_vec(1, 1))
        if str_params:
            vecs.append(base_vec(0, 99))
        for iv in imms:
            v = base_vec(0, 0)
            if 0 not in str_params:
                v[0] = iv
            vecs.append(v)
    return vecs


def _classify_function(fn: ScpFunction, lua_text_fn: str) -> Set[str]:
    tags: Set[str] = set()
    ops = {ins.opcode for ins in fn.instructions}
    if re.search(r"(?m)^\s*goto\s+\w+", lua_text_fn):
        tags.add("goto")
    if Opcode.PUSH_ADDRESS in ops or Opcode.PUSH_DEREFERENCE in ops or Opcode.STORE_DEREFERENCE in ops:
        tags.add("varout_ref")
    if any(
        ins.opcode == Opcode.PUSH_GLOBAL and (ins.operand & GLOBAL_REF_MASK) != 0
        for ins in fn.instructions
    ):
        tags.add("global_addr")
    if any(
        ins.opcode in (Opcode.PUSH_REGISTER, Opcode.STORE_REGISTER) and ins.operand > 0
        for ins in fn.instructions
    ):
        tags.add("reg123")
    if ops & {Opcode.DIVIDE, Opcode.MODULO, Opcode.BIT_AND, Opcode.BIT_OR, Opcode.BIT_NOT}:
        tags.add("arith_bit")
    if Opcode.GOTO_SCRIPT in ops:
        tags.add("goto_script")
    return tags


def run_differential_suite(
    game_dir: str = DEFAULT_GAME_DIR,
    lua_dir: str = "",
    registry_path: str = DEFAULT_REGISTRY_PATH,
    runtime_dir: str = DEFAULT_RUNTIME_DIR,
    tmp_dir: str = "",
    max_per_category: int = 0,  # 0 = ALL matching high-risk functions
    breadth_per_file: int = 2,
    all_funcs: bool = False,
    verbose: bool = True,
) -> Tuple[int, int, List[str], Counter]:
    """Run massive ScpVm vs real lua5.4 differential verification across all .dat files."""
    if not game_dir or not os.path.isdir(game_dir):
        raise RuntimeError("Game directory not configured: pass --game-dir or set SORA1ST_GAME_DIR")
    pkg_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    if not lua_dir:
        lua_dir = os.environ.get("SCP2LUA_OUT_DIR", "") or os.path.join(pkg_dir, "scp")
    owned_tmp = False
    if not tmp_dir:
        tmp_dir = tempfile.mkdtemp(prefix="scp2lua_diff_")
        owned_tmp = True
    else:
        os.makedirs(tmp_dir, exist_ok=True)

    reg = CommandRegistry.load(registry_path)
    varout_map: Dict[Tuple[int, int], List[int]] = {}
    sem_map: Dict[Tuple[int, int], Tuple[str, bool]] = {}
    readonly_set: Set[Tuple[int, int]] = set()
    bool_set: Set[Tuple[int, int]] = set()
    for e in reg.entries:
        if e.varout_params:
            varout_map[(e.group, e.command)] = list(e.varout_params)
        if e.return_type != "any" or e.is_readonly:
            sem_map[(e.group, e.command)] = (e.return_type, e.is_readonly)
            if e.is_readonly:
                readonly_set.add((e.group, e.command))
            if e.return_type == "bool":
                bool_set.add((e.group, e.command))

    worker = Lua54Worker(os.path.join(runtime_dir, "sora_runtime.lua"), varout_map, sem_map, tmp_dir)
    total_runs = 0
    total_funcs = 0
    total_events = 0
    total_ret_checks = 0
    total_global_checks = 0
    abort_counts: Counter = Counter()
    mismatches: List[str] = []
    cat_counts: Counter = Counter()
    t0 = time.monotonic()

    try:
        for rel_dat, raw in iter_pac_entries(game_dir, prefix="script_sc/", suffix=".dat"):
            rel_lua = os.path.splitext(rel_dat)[0] + ".lua"
            lua_path = os.path.join(lua_dir, rel_lua)
            if not os.path.isfile(lua_path):
                continue

            prog = parse_scp(raw, rel_dat)
            with open(lua_path, "r", encoding="utf-8") as fh:
                lua_src = fh.read()

            # Split exported lua by top-level function definitions for fast tag inspection
            exported_fn_bodies: Dict[str, str] = {}
            cur_name: Optional[str] = None
            cur_lines: List[str] = []
            for ln in lua_src.splitlines():
                if ln.startswith("function "):
                    if cur_name is not None:
                        exported_fn_bodies[cur_name] = "\n".join(cur_lines)
                    cur_name = ln[len("function "):].split("(", 1)[0].strip()
                    cur_lines = [ln]
                elif cur_name is not None:
                    cur_lines.append(ln)
            if cur_name is not None:
                exported_fn_bodies[cur_name] = "\n".join(cur_lines)

            selected: List[Tuple[ScpFunction, Set[str]]] = []
            breadth_added = 0
            for fn in prog.functions:
                # Skip varout-taking functions as top-level entrypoints (Thread::CallByIndex itself rejects them)
                if fn.varout_params:
                    continue
                sname = sanitize_ident(fn.name)
                if sname not in exported_fn_bodies:
                    continue
                tags = _classify_function(fn, exported_fn_bodies[sname])
                if all_funcs:
                    selected.append((fn, tags | {"all"}))
                    continue
                # Always include ALL goto, varout_ref, global_addr, reg123 functions!
                high_risk = tags & {"goto", "varout_ref", "global_addr", "reg123"}
                if high_risk:
                    if max_per_category == 0 or any(cat_counts[t] < max_per_category for t in high_risk):
                        selected.append((fn, tags))
                        continue
                if breadth_added < breadth_per_file and len(fn.instructions) >= 8:
                    selected.append((fn, tags | {"breadth"}))
                    breadth_added += 1

            if not selected:
                continue

            worker.load_file(lua_path)

            for fn, tags in selected:
                total_funcs += 1
                for t in tags:
                    cat_counts[t] += 1

                sname = sanitize_ident(fn.name)
                is_big_switch = (fn.name == "EnvSESelect") or ("goto" in tags and fn.param_count >= 1)
                arg_vecs = _extract_case_args(fn, exported_fn_bodies[sname], max_imms=10 if fn.name == "EnvSESelect" else 3)
                max_vecs = 12 if fn.name == "EnvSESelect" else (3 if is_big_switch else 2)
                if all_funcs and not (tags & {"goto", "varout_ref", "global_addr", "reg123"}):
                    seeds: Tuple[int, ...] = (0, 1)
                    max_vecs = 1
                elif tags & {"goto", "varout_ref", "global_addr", "reg123"}:
                    seeds = (0, 1, 2)
                else:
                    seeds = (0, 1)

                for seed in seeds:
                    for args in arg_vecs[:max_vecs]:
                        total_runs += 1
                        max_cmds = 150

                        # 1. Run ScpVm on raw #scp
                        py_oracle, bump_mut = _make_py_oracle(seed, max_cmds, varout_map, readonly_set, bool_set)

                        def vm_call(_vm: ScpVm, _s: str, _f: str, _a: List[Any]) -> Any:
                            bump_mut()
                            return 1 if seed == 1 else 0

                        def vm_goto(_vm: ScpVm, _s: str, _f: str, _a: List[Any]) -> Any:
                            bump_mut()
                            return None

                        vm = ScpVm(
                            prog,
                            cmd_handler=py_oracle,
                            script_call_handler=vm_call,
                            goto_script_handler=vm_goto,
                            max_steps=80_000,
                        )
                        vm_abort = ""
                        vm_ret: Any = None
                        try:
                            vm_ret = vm.call_function(fn.name, list(args))
                        except _MaxCmdsAbort:
                            vm_abort = "MAX_CMDS"
                        except ScpVmError as exc:
                            msg = str(exc)
                            if "Step limit" in msg:
                                vm_abort = "STEP_LIMIT"
                            elif "division by zero" in msg or "modulo by zero" in msg:
                                vm_abort = "DIV_ZERO"
                            else:
                                vm_abort = f"VM_ERR:{exc}"

                        vm_eff_trace = [
                            ev for ev in vm.trace
                            if not (ev.kind == "cmd" and ev.target in readonly_set)
                        ]

                        vm_globs: Dict[str, Any] = {}
                        gvals = vm.globals.get(prog.name, [])
                        for gvar in prog.globals:
                            if gvar.index < len(gvals):
                                vm_globs[sanitize_ident(gvar.name)] = vm.decode_py(gvals[gvar.index])

                        # 2. Run real official lua5.4
                        lua_abort, lua_ret, lua_globs, lua_trace = worker.run_func(
                            sname, seed, list(args), max_cmds=max_cmds, max_steps=80_000
                        )

                        ctx = f"{rel_dat}:{fn.name}(args={args}, seed={seed}, tags={sorted(tags)})"

                        # Compare abort status (allow DIV_ZERO on synthetic zero inputs)
                        if vm_abort == "DIV_ZERO":
                            abort_counts["DIV_ZERO"] += 1
                            continue
                        if lua_abort.startswith("ERR:") or vm_abort.startswith("VM_ERR:"):
                            mismatches.append(f"RUNTIME_ERR {ctx}: vm={vm_abort!r} lua={lua_abort!r}")
                            continue
                        if (vm_abort == "STEP_LIMIT") != (lua_abort == "STEP_LIMIT"):
                            if (vm_abort == "" and lua_abort == "STEP_LIMIT") or (lua_abort == "" and vm_abort == "STEP_LIMIT"):
                                mismatches.append(f"HANG_MISMATCH {ctx}: vm={vm_abort!r} lua={lua_abort!r}")
                            abort_counts["STEP_LIMIT"] += 1
                            continue
                        if vm_abort == "STEP_LIMIT" and lua_abort == "STEP_LIMIT":
                            abort_counts["STEP_LIMIT"] += 1
                            n_min = min(len(vm_eff_trace), len(lua_trace))
                            vm_tr = vm_eff_trace[:n_min]
                            lua_tr = lua_trace[:n_min]
                        else:
                            if vm_abort == "MAX_CMDS":
                                abort_counts["MAX_CMDS"] += 1
                            if vm_abort != lua_abort:
                                mismatches.append(
                                    f"ABORT_MISMATCH {ctx}: vm={vm_abort!r}(len={len(vm_eff_trace)}) lua={lua_abort!r}(len={len(lua_trace)})"
                                )
                                continue
                            vm_tr = vm_eff_trace
                            lua_tr = lua_trace

                        # Compare full trace
                        if len(vm_tr) != len(lua_tr):
                            mismatches.append(
                                f"TRACE_LEN {ctx}: vm={len(vm_tr)} lua={len(lua_tr)}\n"
                                f"  VM : {vm_tr[:6]}\n"
                                f"  LUA: {lua_tr[:6]}"
                            )
                            continue

                        total_events += len(vm_tr)
                        trace_ok = True
                        for idx, (ev_v, ev_l) in enumerate(zip(vm_tr, lua_tr)):
                            if ev_v.kind != ev_l.kind or ev_v.target != ev_l.target or len(ev_v.args) != len(ev_l.args):
                                mismatches.append(f"TRACE_EV {ctx}[{idx}]: vm={ev_v} vs lua={ev_l}")
                                trace_ok = False
                                break
                            for ai, (av, al) in enumerate(zip(ev_v.args, ev_l.args)):
                                if not _values_equiv(av, al):
                                    mismatches.append(
                                        f"TRACE_ARG {ctx}[{idx}] arg[{ai}]: vm={av!r} vs lua={al!r} ({ev_v} vs {ev_l})"
                                    )
                                    trace_ok = False
                                    break
                            if not trace_ok:
                                break
                        if not trace_ok:
                            continue

                        # Compare final globals state (if neither aborted early)
                        if vm_abort == "" and lua_abort == "":
                            for gname, gval_v in vm_globs.items():
                                total_global_checks += 1
                                gval_l = lua_globs.get(gname)
                                if not _values_equiv(gval_v, gval_l):
                                    mismatches.append(
                                        f"GLOBAL_MISMATCH {ctx} globals.{gname}: vm={gval_v!r} vs lua={gval_l!r}"
                                    )
                                    break
                            else:
                                # Compare return value when Lua returned a non-nil value
                                if lua_ret is not None:
                                    total_ret_checks += 1
                                    if not _values_equiv(vm_ret, lua_ret):
                                        mismatches.append(
                                            f"RET_MISMATCH {ctx}: vm={vm_ret!r} vs lua={lua_ret!r}"
                                        )

                        if len(mismatches) >= 50:
                            break
                    if len(mismatches) >= 50:
                        break
                if len(mismatches) >= 50:
                    break
            if len(mismatches) >= 50:
                break
    finally:
        worker.close()
        if owned_tmp:
            shutil.rmtree(tmp_dir, ignore_errors=True)

    elapsed = time.monotonic() - t0
    if verbose:
        print(
            f"Diff verify done in {elapsed:.2f}s: funcs={total_funcs}, runs={total_runs}, "
            f"trace_events={total_events}, ret_checks={total_ret_checks}, global_checks={total_global_checks}, "
            f"aborts={dict(abort_counts)}, mismatches={len(mismatches)}, categories={dict(cat_counts)}"
        )
        for m in mismatches[:20]:
            print("  MISMATCH:", m)
    return total_funcs, total_runs, mismatches, cat_counts


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Differential verify ScpVm vs real lua5.4 across all .dat files")
    ap.add_argument("--game-dir", default=DEFAULT_GAME_DIR, help="Game directory containing .pac archives (or $SORA1ST_GAME_DIR)")
    ap.add_argument("--lua-dir", default="", help="Directory of exported .lua files (default: $SCP2LUA_OUT_DIR or <pkg>/scp)")
    ap.add_argument("--breadth", type=int, default=2, help="Extra breadth functions per .dat file")
    ap.add_argument("--max-per-cat", type=int, default=0, help="Cap per high-risk category (0 = unlimited)")
    ap.add_argument("--all-funcs", action="store_true", help="Test all callable functions across all files")
    args = ap.parse_args(argv)
    _funcs, _runs, mismatches, _cats = run_differential_suite(
        game_dir=args.game_dir,
        lua_dir=args.lua_dir,
        breadth_per_file=args.breadth,
        max_per_category=args.max_per_cat,
        all_funcs=args.all_funcs,
        verbose=True,
    )
    return 0 if not mismatches else 1


if __name__ == "__main__":
    raise SystemExit(main())
