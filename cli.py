"""Command-line interface for scp2lua."""

from __future__ import annotations

import argparse
import os
import re
import sys
import time
from typing import Iterator, Optional, Tuple

from .command_registry import CommandRegistry, build_registry
from .game_profile import (
    BASE_LOCALE,
    DEFAULT_GAME,
    GAMES_DIR,
    PACKAGE_DIR,
    CommandSignature,
    EnumSpec,
    extract_script_dir,
    load_enums,
    load_game_profile,
    load_locales,
    load_script_functions,
    load_script_functions_list,
    load_signatures,
    resolve_game_dir,
    validate_game_data,
)
from .ir_builder import build_ir_program
from .lua_codegen import generate_lua_program
from .meta_gen import write_local_tables_meta, write_runtime_and_meta
from .pac_reader import iter_pac_entries
from .scp_parser import parse_scp
from .tbl_reader import load_item_names_from_game_dir


DEFAULT_GAME_PROFILE_DIR = resolve_game_dir(DEFAULT_GAME, GAMES_DIR)
DEFAULT_REGISTRY_PATH = os.path.join(DEFAULT_GAME_PROFILE_DIR, "commands.json")
DEFAULT_RUNTIME_DIR = os.path.join(DEFAULT_GAME_PROFILE_DIR, "runtime")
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
    *,
    signatures: Optional[dict] = None,
    enums: Optional[dict] = None,
    item_names: Optional[dict] = None,
    script_dir: Optional[str] = None,
    script_functions: Optional[dict] = None,
) -> Tuple[str, int, int]:
    if registry.profile is not None and registry.profile.profile_dir:
        if signatures is None and enums is None:
            signatures, _locales, enums = _load_profile_assets(registry.profile.profile_dir)
        if script_functions is None:
            script_functions = load_script_functions(
                os.path.join(registry.profile.profile_dir, "script_functions.json")
            )
    resolved_dir = script_dir if script_dir is not None else extract_script_dir(name)
    prog = parse_scp(raw, name)
    ir_funcs = build_ir_program(prog, registry, emit_lines=emit_lines)
    lua_src = generate_lua_program(
        prog,
        ir_funcs,
        profile=registry.profile,
        signatures=signatures,
        enums=enums,
        item_names=item_names,
        script_dir=resolved_dir,
        script_functions=script_functions,
    )
    folded = sum(1 for f in ir_funcs if f.is_folded_wrapper)
    return lua_src, len(ir_funcs), folded


def _resolve_paths(args: argparse.Namespace) -> Tuple[str, str, str, str]:
    game_id = getattr(args, "game", DEFAULT_GAME) or DEFAULT_GAME
    profile_dir = resolve_game_dir(game_id, GAMES_DIR)
    reg_path = getattr(args, "registry", None) or getattr(args, "output", None)
    if not reg_path:
        reg_path = os.path.join(profile_dir, "commands.json")
    runtime_dir = getattr(args, "runtime_dir", None)
    if not runtime_dir:
        runtime_dir = os.path.join(profile_dir, "runtime")
    return game_id, profile_dir, reg_path, runtime_dir


def _load_profile_assets(profile_dir: str):
    sig_path = os.path.join(profile_dir, "signatures.json")
    enum_path = os.path.join(profile_dir, "enums.json")
    i18n_dir = os.path.join(profile_dir, "i18n")
    signatures = load_signatures(sig_path)
    locales = load_locales(i18n_dir)
    enums = load_enums(enum_path)
    return signatures, locales, enums


def cmd_gen_registry(args: argparse.Namespace) -> int:
    if not args.dat_dir and not args.game_dir:
        raise SystemExit("error: specify --game-dir (or set SORA1ST_GAME_DIR) or --dat-dir")
    game_id, profile_dir, out_path, runtime_dir = _resolve_paths(args)
    profile = load_game_profile(game_id, GAMES_DIR)
    reg = build_registry(game_dir=args.game_dir, dat_dir=args.dat_dir, docs_json=args.docs_json, profile=profile)
    reg.save(out_path)
    signatures, locales, enums = _load_profile_assets(profile_dir)
    metas = write_runtime_and_meta(
        reg,
        runtime_dir,
        signatures=signatures,
        locales=locales,
        enums=enums,
        default_lang=args.default_lang,
    )
    print(f"Saved {len(reg.entries)} commands to {out_path}")
    print(f"Generated runtime & {len(metas)} locale meta file(s) in {runtime_dir}")
    return 0


def cmd_gen_meta(args: argparse.Namespace) -> int:
    game_id, profile_dir, reg_path, runtime_dir = _resolve_paths(args)
    profile = load_game_profile(game_id, GAMES_DIR)
    reg = CommandRegistry.load(reg_path, profile=profile)
    signatures, locales, enums = _load_profile_assets(profile_dir)
    sf_path = os.path.join(profile_dir, "script_functions.json")
    script_functions_list = load_script_functions_list(sf_path) if os.path.isfile(sf_path) else None
    if args.validate:
        errors = validate_game_data(
            profile,
            reg.entries,
            signatures,
            locales,
            enums=enums,
            script_functions=script_functions_list,
            require_complete=True,
            forbid_generic_args=True,
        )
        if errors:
            print(f"Validation failed with {len(errors)} error(s):", file=sys.stderr)
            for err in errors[:50]:
                print(f"  - {err}", file=sys.stderr)
            return 1
    metas = write_runtime_and_meta(
        reg,
        runtime_dir,
        signatures=signatures,
        locales=locales,
        enums=enums,
        default_lang=args.default_lang,
    )
    print(f"Generated runtime & {len(metas)} locale meta file(s) in {runtime_dir}")
    return 0


def cmd_convert(args: argparse.Namespace) -> int:
    game_id, profile_dir, reg_path, _runtime_dir = _resolve_paths(args)
    profile = load_game_profile(game_id, GAMES_DIR) if args.registry is None else None
    reg = CommandRegistry.load(reg_path, profile=profile)
    signatures, _locales, enums = _load_profile_assets(profile_dir)
    script_functions = load_script_functions(os.path.join(profile_dir, "script_functions.json"))
    prefix = reg.profile.default_script_prefix if reg.profile is not None else "script_sc/"
    item_names = load_item_names_from_game_dir(getattr(args, "game_dir", None), script_prefix=prefix)
    with open(args.input, "rb") as fh:
        raw = fh.read()
    lua_src, total_fns, folded = decompile_bytes(
        raw,
        os.path.basename(args.input),
        reg,
        emit_lines=args.emit_lines,
        signatures=signatures,
        enums=enums,
        item_names=item_names,
        script_dir=extract_script_dir(args.input),
        script_functions=script_functions,
    )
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
    game_id, profile_dir, reg_path, _runtime_dir = _resolve_paths(args)
    profile = load_game_profile(game_id, GAMES_DIR) if args.registry is None else None
    reg = CommandRegistry.load(reg_path, profile=profile)
    signatures, _locales, enums = _load_profile_assets(profile_dir)
    script_functions = load_script_functions(os.path.join(profile_dir, "script_functions.json"))
    prefix = reg.profile.default_script_prefix if reg.profile is not None else "script_sc/"
    item_names = load_item_names_from_game_dir(args.game_dir, script_prefix=prefix)
    source = iter_dir_scripts(args.dat_dir) if args.dat_dir else iter_pac_scripts(args.game_dir, prefix=prefix)

    ok_files = 0
    failed = []
    total_funcs = 0
    total_folded = 0
    total_gotos = 0

    for rel, raw in source:
        if len(raw) < 20 or raw[:4] != b"#scp":
            continue
        try:
            lua_src, fn_cnt, fld_cnt = decompile_bytes(
                raw,
                rel,
                reg,
                emit_lines=args.emit_lines,
                signatures=signatures,
                enums=enums,
                item_names=item_names,
                script_dir=extract_script_dir(rel),
                script_functions=script_functions,
            )
            total_funcs += fn_cnt
            total_folded += fld_cnt
            total_gotos += len(re.findall(r"(?m)^\s*goto\s+\w+", lua_src))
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


def cmd_gen_tables(args: argparse.Namespace) -> int:
    if not args.game_dir or not os.path.isdir(args.game_dir):
        print("Error: provide a valid --game-dir (or set SORA1ST_GAME_DIR)", file=sys.stderr)
        return 2
    game_dir_profile = resolve_game_dir(args.game)
    profile = load_game_profile(game_dir_profile)
    runtime_dir = args.runtime_dir or os.path.join(game_dir_profile, "runtime")
    skip_chara_ids = [c.value for c in profile.chara_constants]
    written_metas, written_ids, audio_ref, counts, tags = write_local_tables_meta(
        args.game_dir,
        runtime_dir,
        skip_chara_ids=skip_chara_ids,
    )
    summary = ", ".join(f"{k}={v}" for k, v in counts.items())
    print(f"Generated local sora.id tables & metadata ({'/'.join(tags)}): {summary}")
    for ip in written_ids:
        print(f"  ids:  {ip}")
    for mp in written_metas:
        print(f"  meta: {mp}")
    if audio_ref:
        print(f"  audio ref: {audio_ref}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="scp2lua", description="Falcom #scp binary script to Lua 5.4 decompiler")
    sub = p.add_subparsers(dest="subcmd", required=True)

    p_reg = sub.add_parser("gen-registry", help="Build commands.json + sora_runtime.lua + per-locale sora.meta.lua")
    p_reg.add_argument("--game", default=DEFAULT_GAME, help=f"Game profile ID under games/ (default: {DEFAULT_GAME})")
    p_reg.add_argument("--game-dir", default=DEFAULT_GAME_DIR, help="Game directory containing .pac archives (or $SORA1ST_GAME_DIR)")
    p_reg.add_argument("--dat-dir", default=None, help="Directory of extracted .dat scripts")
    p_reg.add_argument("--docs-json", default=None, help="Optional JSON file providing extra command docs")
    p_reg.add_argument("--output", default=None, help="Override output commands.json path")
    p_reg.add_argument("--runtime-dir", default=None, help="Override output runtime directory")
    p_reg.add_argument("--default-lang", default=BASE_LOCALE, help=f"Default locale for .luarc.json (default: {BASE_LOCALE})")
    p_reg.set_defaults(func=cmd_gen_registry)

    p_meta = sub.add_parser("gen-meta", help="Regenerate sora_runtime.lua + per-locale sora.meta.lua from game profile")
    p_meta.add_argument("--game", default=DEFAULT_GAME, help=f"Game profile ID under games/ (default: {DEFAULT_GAME})")
    p_meta.add_argument("--registry", default=None, help="Override commands.json path")
    p_meta.add_argument("--runtime-dir", default=None, help="Override output runtime directory")
    p_meta.add_argument("--default-lang", default=BASE_LOCALE, help=f"Default locale for .luarc.json (default: {BASE_LOCALE})")
    p_meta.add_argument("--validate", action="store_true", help="Fail if signatures or i18n bundles have missing/invalid entries")
    p_meta.set_defaults(func=cmd_gen_meta)

    p_tbl = sub.add_parser("gen-tables", help="Extract multi-locale game data tables into local tables.meta.lua")
    p_tbl.add_argument("--game", default=DEFAULT_GAME, help=f"Game profile ID under games/ (default: {DEFAULT_GAME})")
    p_tbl.add_argument("--game-dir", default=DEFAULT_GAME_DIR, help="Game directory containing table_*.pac archives (or $SORA1ST_GAME_DIR)")
    p_tbl.add_argument("--runtime-dir", default=None, help="Target runtime directory (writes meta/<lang>/tables.meta.lua + tables_audio_ref.txt)")
    p_tbl.set_defaults(func=cmd_gen_tables)

    p_conv = sub.add_parser("convert", help="Convert a single .dat file to .lua")
    p_conv.add_argument("input", help="Path to input .dat file")
    p_conv.add_argument("-o", "--output", default=None, help="Output .lua path (stdout if omitted)")
    p_conv.add_argument("--game", default=DEFAULT_GAME, help=f"Game profile ID under games/ (default: {DEFAULT_GAME})")
    p_conv.add_argument("--game-dir", default=DEFAULT_GAME_DIR, help="Optional game directory for t_item.tbl inline comments")
    p_conv.add_argument("--registry", default=None, help="Override commands.json path")
    p_conv.add_argument("--emit-lines", action="store_true")
    p_conv.set_defaults(func=cmd_convert)

    p_bat = sub.add_parser("batch", help="Batch convert all .dat scripts from PACs or a directory")
    p_bat.add_argument("--game", default=DEFAULT_GAME, help=f"Game profile ID under games/ (default: {DEFAULT_GAME})")
    p_bat.add_argument("--game-dir", default=DEFAULT_GAME_DIR, help="Game directory containing .pac archives (or $SORA1ST_GAME_DIR)")
    p_bat.add_argument("--dat-dir", default=None, help="Directory of extracted .dat scripts")
    p_bat.add_argument("-o", "--output-dir", default=None)
    p_bat.add_argument("--registry", default=None, help="Override commands.json path")
    p_bat.add_argument("--emit-lines", action="store_true")
    p_bat.set_defaults(func=cmd_batch)

    return p


def main(argv: Optional[list[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))
