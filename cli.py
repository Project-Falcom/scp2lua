"""Command-line interface for scp2lua."""

from __future__ import annotations

import argparse
import os
import sys
import time
from typing import Iterator, Optional, Tuple

from .command_registry import CommandRegistry, build_registry
from .ir_builder import build_ir_program
from .lua_codegen import generate_lua_program
from .meta_gen import write_runtime_and_meta
from .pac_reader import iter_pac_entries
from .scp_parser import parse_scp


PACKAGE_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_REGISTRY_PATH = os.path.join(PACKAGE_DIR, "data", "commands.json")
DEFAULT_RUNTIME_DIR = os.path.join(PACKAGE_DIR, "runtime")
DEFAULT_GAME_DIR = os.environ.get("SORA1ST_GAME_DIR", "")


def iter_pac_scripts(game_dir: str, prefix: str = "script_sc/") -> Iterator[Tuple[str, bytes]]:
    return iter_pac_entries(game_dir, prefix=prefix, suffix=".dat")


def iter_dir_scripts(dat_dir: str) -> Iterator[Tuple[str, bytes]]:
    for dp, _, fns in os.walk(dat_dir):
        for fn in sorted(fns):
            if fn.endswith(".dat"):
                p = os.path.join(dp, fn)
                rel = os.path.relpath(p, dat_dir).replace("\\", "/")
                with open(p, "rb") as fh:
                    yield (rel, fh.read())


def decompile_bytes(
    raw: bytes,
    name: str,
    registry: CommandRegistry,
    emit_lines: bool = False,
) -> Tuple[str, int, int]:
    prog = parse_scp(raw, name)
    ir_funcs = build_ir_program(prog, registry, emit_lines=emit_lines)
    lua_src = generate_lua_program(prog, ir_funcs)
    folded = sum(1 for f in ir_funcs if f.is_folded_wrapper)
    return lua_src, len(ir_funcs), folded


def cmd_gen_registry(args: argparse.Namespace) -> int:
    if not args.dat_dir and not args.game_dir:
        raise SystemExit("error: specify --game-dir (or set SORA1ST_GAME_DIR) or --dat-dir")
    reg = build_registry(game_dir=args.game_dir, dat_dir=args.dat_dir, docs_json=args.docs_json)
    reg.save(args.output)
    write_runtime_and_meta(reg, args.runtime_dir)
    print(f"Saved {len(reg.entries)} commands to {args.output}")
    print(f"Generated runtime & VS Code meta files in {args.runtime_dir}")
    return 0


def cmd_gen_meta(args: argparse.Namespace) -> int:
    reg = CommandRegistry.load(args.registry)
    write_runtime_and_meta(reg, args.runtime_dir)
    print(f"Generated runtime & VS Code meta files in {args.runtime_dir}")
    return 0


def cmd_convert(args: argparse.Namespace) -> int:
    reg = CommandRegistry.load(args.registry)
    with open(args.input, "rb") as fh:
        raw = fh.read()
    lua_src, total_fns, folded = decompile_bytes(raw, os.path.basename(args.input), reg, emit_lines=args.emit_lines)
    if args.output:
        os.makedirs(os.path.dirname(os.path.abspath(args.output)), exist_ok=True)
        with open(args.output, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(lua_src)
        print(f"Converted {args.input} -> {args.output} ({total_fns} funcs, {folded} wrappers folded)")
    else:
        sys.stdout.write(lua_src)
    return 0


def cmd_batch(args: argparse.Namespace) -> int:
    if not args.dat_dir and not args.game_dir:
        raise SystemExit("error: specify --game-dir (or set SORA1ST_GAME_DIR) or --dat-dir")
    t0 = time.monotonic()
    reg = CommandRegistry.load(args.registry)
    source = iter_dir_scripts(args.dat_dir) if args.dat_dir else iter_pac_scripts(args.game_dir)

    ok_files = 0
    failed = []
    total_funcs = 0
    total_folded = 0
    total_gotos = 0

    for rel, raw in source:
        if len(raw) < 20 or raw[:4] != b"#scp":
            continue
        try:
            lua_src, fn_cnt, fld_cnt = decompile_bytes(raw, rel, reg, emit_lines=args.emit_lines)
            total_funcs += fn_cnt
            total_folded += fld_cnt
            total_gotos += lua_src.count("goto L_")
            if args.output_dir:
                out_rel = os.path.splitext(rel)[0] + ".lua"
                out_path = os.path.join(args.output_dir, out_rel)
                os.makedirs(os.path.dirname(out_path), exist_ok=True)
                with open(out_path, "w", encoding="utf-8", newline="\n") as fh:
                    fh.write(lua_src)
            ok_files += 1
        except Exception as exc:
            failed.append((rel, f"{type(exc).__name__}: {exc}"))

    dt = time.monotonic() - t0
    print(
        f"Batch complete in {dt:.2f}s: ok={ok_files}, failed={len(failed)}, "
        f"funcs={total_funcs}, folded_wrappers={total_folded}, fallback_gotos={total_gotos}"
    )
    for rel, err in failed[:30]:
        print(f"  FAIL {rel}: {err}")
    return 0 if not failed else 1


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="scp2lua", description="Falcom #scp binary script to Lua 5.4 decompiler")
    sub = p.add_subparsers(dest="subcmd", required=True)

    p_reg = sub.add_parser("gen-registry", help="Build commands.json + sora_runtime.lua + sora.meta.lua")
    p_reg.add_argument("--game-dir", default=DEFAULT_GAME_DIR, help="Game directory containing .pac archives (or $SORA1ST_GAME_DIR)")
    p_reg.add_argument("--dat-dir", default=None, help="Directory of extracted .dat scripts")
    p_reg.add_argument("--docs-json", default=None, help="Optional JSON file providing extra command docs")
    p_reg.add_argument("--output", default=DEFAULT_REGISTRY_PATH)
    p_reg.add_argument("--runtime-dir", default=DEFAULT_RUNTIME_DIR)
    p_reg.set_defaults(func=cmd_gen_registry)

    p_meta = sub.add_parser("gen-meta", help="Regenerate sora_runtime.lua + sora.meta.lua from commands.json")
    p_meta.add_argument("--registry", default=DEFAULT_REGISTRY_PATH)
    p_meta.add_argument("--runtime-dir", default=DEFAULT_RUNTIME_DIR)
    p_meta.set_defaults(func=cmd_gen_meta)

    p_conv = sub.add_parser("convert", help="Convert a single .dat file to .lua")
    p_conv.add_argument("input", help="Path to input .dat file")
    p_conv.add_argument("-o", "--output", default=None, help="Output .lua path (stdout if omitted)")
    p_conv.add_argument("--registry", default=DEFAULT_REGISTRY_PATH)
    p_conv.add_argument("--emit-lines", action="store_true")
    p_conv.set_defaults(func=cmd_convert)

    p_bat = sub.add_parser("batch", help="Batch convert all .dat scripts from PACs or a directory")
    p_bat.add_argument("--game-dir", default=DEFAULT_GAME_DIR, help="Game directory containing .pac archives (or $SORA1ST_GAME_DIR)")
    p_bat.add_argument("--dat-dir", default=None, help="Directory of extracted .dat scripts")
    p_bat.add_argument("-o", "--output-dir", default=None)
    p_bat.add_argument("--registry", default=DEFAULT_REGISTRY_PATH)
    p_bat.add_argument("--emit-lines", action="store_true")
    p_bat.set_defaults(func=cmd_batch)

    return p


def main(argv: Optional[list[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))
