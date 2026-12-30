"""End-to-end verification suite for scp2lua.

Covers:
1. #scp binary parser & 30-bit value round-trip invariants
2. Authoritative 28-group command registry & VS Code meta / runtime validation
3. Lua 5.4 syntax & §3.3.4 goto/label/local-scope negative & positive checks
4. Full real game .dat -> .lua Lua 5.4 syntax + goto-visibility gate (when SORA1ST_GAME_DIR & exported dir exist)
5. Trace equivalence (ScpVm raw #scp bytecode vs LuaInterpreter on sora_runtime.lua + decompiled .lua)
   across real game scripts covering switch ladders, while/break, default args, globals,
   varout SetArgument ref-boxes, user-defined varout functions, CallScript, GotoScript, and r0/r1.
"""

from __future__ import annotations

import glob
import io
import json
import math
import os
import struct
import tempfile
import unittest
from typing import Any, Callable, Dict, List, Optional, Tuple

from ..cli import (
    DEFAULT_GAME_DIR,
    DEFAULT_GAME_PROFILE_DIR,
    DEFAULT_REGISTRY_PATH,
    DEFAULT_RUNTIME_DIR,
    decompile_bytes,
)
from ..cfg_structurer import structure_function
from ..command_registry import ArgSlotSpec, CommandEntry, CommandRegistry
from ..game_profile import (
    CharaConstant,
    CommandSignature,
    EnumSpec,
    EnumValue,
    GameProfile,
    LocaleBundle,
    ParamSpec,
    ScriptFunctionSignature,
    ScriptParamSpec,
    extract_script_dir,
    load_enums,
    load_locales,
    load_script_functions,
    load_script_functions_list,
    load_signatures,
    validate_game_data,
)
from ..ir_builder import (
    AddrOfExpr,
    AssignStmt,
    BasicBlock,
    BinaryExpr,
    BranchStmt,
    CallExpr,
    DerefAssignStmt,
    DerefExpr,
    EvalCallStmt,
    GotoScriptStmt,
    IrFunction,
    JumpStmt,
    LiteralExpr,
    ReturnStmt,
    UnaryExpr,
    VarExpr,
    _fold_cfg_leftmost_temps,
)
from ..lua_codegen import _emit_cond_header, generate_lua_function, generate_lua_program
from ..meta_gen import (
    build_multilocale_name_to_id_entries,
    generate_audio_tables_ref_text,
    generate_id_table_lua,
    generate_sora_meta_lua,
    generate_tables_meta_lua,
    generate_tables_stub_meta_lua,
    write_runtime_and_meta,
)
from ..pac_reader import FLAG_LARGE_ENTRIES, FPAC_MAGIC, read_pac_directory, read_pac_file
from ..scp_parser import (
    VALUE_PAYLOAD_MASK,
    Opcode,
    ScpFunction,
    ScpProgram,
    TaggedValue,
    ValueType,
    decode_float30,
    encode_float30,
    format_float30,
    parse_scp,
    sign_extend_30,
)
from .diff_verify import run_differential_suite
from .lua_checker import (
    LuaInterpreter,
    LuaSyntaxError,
    LuaTable,
    check_lua54_source,
    check_with_luac_if_available,
)
from .scp_vm import ScpVm, TraceEvent


PKG_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
GAME_DIR = DEFAULT_GAME_DIR
REGISTRY_PATH = DEFAULT_REGISTRY_PATH
RUNTIME_DIR = DEFAULT_RUNTIME_DIR
SCP_OUT_DIR = os.path.join(PKG_DIR, "scp")
BATCH_OUT_DIR = os.environ.get("SCP2LUA_OUT_DIR", "") or SCP_OUT_DIR


def _load_pac_bytes(rel_path: str) -> Optional[bytes]:
    if not GAME_DIR or not os.path.isdir(GAME_DIR):
        return None
    return read_pac_file(GAME_DIR, rel_path)


def _values_equiv(a: Any, b: Any) -> bool:
    if isinstance(a, bool):
        a = 1 if a else 0
    if isinstance(b, bool):
        b = 1 if b else 0
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        if math.isnan(a) and math.isnan(b):
            return True
        # 30-bit float has 21-bit mantissa (~1e-6 relative precision)
        return math.isclose(float(a), float(b), rel_tol=1e-5, abs_tol=1e-5)
    return a == b


def _assert_traces_equal(tc: unittest.TestCase, vm_trace: List[TraceEvent], lua_trace: List[TraceEvent], ctx: str) -> None:
    tc.assertEqual(
        len(vm_trace),
        len(lua_trace),
        f"{ctx}: trace length mismatch (vm={len(vm_trace)}, lua={len(lua_trace)})\n"
        f"  VM : {vm_trace[:15]}\n"
        f"  LUA: {lua_trace[:15]}",
    )
    for idx, (ev_v, ev_l) in enumerate(zip(vm_trace, lua_trace)):
        tc.assertEqual(ev_v.kind, ev_l.kind, f"{ctx}[{idx}]: kind mismatch {ev_v} vs {ev_l}")
        tc.assertEqual(ev_v.target, ev_l.target, f"{ctx}[{idx}]: target mismatch {ev_v} vs {ev_l}")
        tc.assertEqual(len(ev_v.args), len(ev_l.args), f"{ctx}[{idx}]: argc mismatch {ev_v} vs {ev_l}")
        for ai, (av, al) in enumerate(zip(ev_v.args, ev_l.args)):
            tc.assertTrue(
                _values_equiv(av, al),
                f"{ctx}[{idx}] arg[{ai}] mismatch: vm={av!r} vs lua={al!r}\n  VM={ev_v}\n  LUA={ev_l}",
            )


class TestParserAndRegistry(unittest.TestCase):
    def test_pac_reader_standard_and_large_entries(self) -> None:
        # Synthetic standard (16B entry) FPAC
        name_bytes = b"script_sc/test.dat\x00"
        payload = b"#scpDATA"
        dir_size = 0x10 + 0x10 + len(name_bytes)
        hdr = struct.pack("<4sIII", FPAC_MAGIC, 1, dir_size, 0)
        entry = struct.pack("<IIII", 0x12345678, 0x20, len(payload), dir_size)
        buf = io.BytesIO(hdr + entry + name_bytes + payload)
        entries = read_pac_directory(buf)
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0].name, "script_sc/test.dat")
        self.assertEqual(entries[0].size, len(payload))
        self.assertEqual(entries[0].data_offset, dir_size)

        # Synthetic large (32B entry) FPAC
        dir_size_l = 0x10 + 0x20 + len(name_bytes)
        hdr_l = struct.pack("<4sIII", FPAC_MAGIC, 1, dir_size_l, FLAG_LARGE_ENTRIES)
        entry_l = struct.pack("<I4xQQQ", 0x87654321, 0x30, len(payload), dir_size_l)
        buf_l = io.BytesIO(hdr_l + entry_l + name_bytes + payload)
        entries_l = read_pac_directory(buf_l)
        self.assertEqual(len(entries_l), 1)
        self.assertEqual(entries_l[0].name, "script_sc/test.dat")
        self.assertEqual(entries_l[0].size, len(payload))
        self.assertEqual(entries_l[0].data_offset, dir_size_l)

    def test_int30_sign_extend(self) -> None:
        self.assertEqual(sign_extend_30(0), 0)
        self.assertEqual(sign_extend_30(1), 1)
        self.assertEqual(sign_extend_30(0x1FFFFFFF), 536870911)
        self.assertEqual(sign_extend_30(0x20000000), -536870912)
        self.assertEqual(sign_extend_30(0x3FFFFFFF), -1)

    def test_float30_round_trip(self) -> None:
        samples = [0.0, -0.0, 0.25, 1.25, 200.0, 3.141592, -150.6, 0.017453, 1e-5, 1e8, -0.00125]
        for val in samples:
            raw = encode_float30(val)
            decoded = decode_float30(raw)
            lit = format_float30(decoded, raw)
            rt_raw = encode_float30(float(lit))
            self.assertEqual(
                rt_raw & VALUE_PAYLOAD_MASK,
                raw & VALUE_PAYLOAD_MASK,
                f"Float30 round-trip failed for {val}: lit={lit}",
            )
        # Ensure clean fixed-point formatting for moderate numbers like 200.0
        raw200 = encode_float30(200.0)
        self.assertEqual(format_float30(decode_float30(raw200), raw200), "200.0")

    def test_registry_integrity_and_meta(self) -> None:
        reg = CommandRegistry.load(REGISTRY_PATH)
        self.assertIsNotNone(reg.profile)
        assert reg.profile is not None
        self.assertEqual(reg.profile.game_id, "sora1st")
        self.assertEqual(len(reg.capacities), len(reg.groups))
        # Regression check: chrstatus/mapjump must not overwrite chr/map capacities
        self.assertGreaterEqual(reg.capacities[1], 200)
        self.assertGreaterEqual(reg.capacities[11], 100)
        self.assertGreaterEqual(len(reg.entries), 750)
        # No foreign ui_* wrapper contamination in group 23 (quest)
        for e in reg.entries:
            if e.group == 23:
                self.assertFalse(e.wrapper_name.startswith("ui_"), f"Foreign wrapper in group 23: {e}")
        # 0-arg wrappers must be registered for folding (e.g. mes_reset_coordinate -> (5, 11))
        self.assertIsNotNone(reg.lookup_wrapper(5, 11, []))

        # C++-verified command semantics invariants (Fail-Closed & orthogonal return_type / is_readonly)
        self.assertEqual(reg.get_return_type(0, 0), "bool")
        self.assertTrue(reg.is_readonly(0, 0))
        self.assertEqual(reg.get_return_type(13, 14), "int")
        self.assertFalse(reg.is_readonly(13, 14))  # btl.check_hit rolls RNG & mutates cache
        self.assertEqual(reg.get_return_type(1, 30), "any")
        self.assertTrue(reg.is_readonly(1, 30))    # chr.info can return float
        self.assertEqual(reg.get_return_type(0, 12), "any")
        self.assertTrue(reg.is_readonly(0, 12))    # sys.global_work holds raw tagged value
        self.assertEqual(reg.get_return_type(0, 63), "any")
        self.assertTrue(reg.is_readonly(0, 63))    # sys.info can return float MoveX/MoveY

        # Runtime & per-locale meta files must parse cleanly as Lua 5.4 and avoid duplicate flat sora.meta.lua
        rt_path = os.path.join(RUNTIME_DIR, "sora_runtime.lua")
        luarc_path = os.path.join(RUNTIME_DIR, ".luarc.json")
        self.assertFalse(os.path.exists(os.path.join(RUNTIME_DIR, "sora.meta.lua")))
        with open(rt_path, "r", encoding="utf-8") as fh:
            rt_src = fh.read()
        check_lua54_source(rt_src, rt_path)
        self.assertIn("function sora.is_true(", rt_src)
        self.assertNotIn("sora.truthy", rt_src)

        meta_files = sorted(glob.glob(os.path.join(RUNTIME_DIR, "meta", "*", "sora.meta.lua")))
        self.assertGreaterEqual(len(meta_files), 1)
        for meta_path in meta_files:
            with open(meta_path, "r", encoding="utf-8") as fh:
                meta_src = fh.read()
            check_lua54_source(meta_src, meta_path)
            self.assertIn("function sora.is_true(", meta_src)
            self.assertNotIn("sora.truthy", meta_src)
            # Multi-line docs must never create '----' separators, and @param lines must stay concise
            for line in meta_src.splitlines():
                self.assertFalse(line.startswith("----"), f"Unexpected 4-dash doc comment in {meta_path}: {line}")
                if line.startswith("---@param "):
                    self.assertLessEqual(len(line), 170, f"Overlong @param line in {meta_path}: {line}")
                if "part_mask?" in line:
                    self.assertNotIn("sora.chara.NONE", line)
                    self.assertIn("sora.camera_part.ALL", line)

        with open(luarc_path, "r", encoding="utf-8") as fh:
            cfg = json.load(fh)
        self.assertEqual(cfg["runtime.version"], "Lua 5.4")
        self.assertIn("meta", cfg.get("workspace.ignoreDir", []))
        self.assertGreaterEqual(cfg.get("workspace.preloadFileSize", 0), 2000)
        self.assertGreaterEqual(cfg.get("workspace.maxPreload", 0), 2000)
        self.assertGreaterEqual(cfg.get("completion.maxSuggestCount", 0), 5000)
        libs = cfg["workspace.library"]
        self.assertEqual(len(libs), 1)
        self.assertTrue(libs[0].startswith("meta/"), f"Expected single locale subdir in .luarc.json, got {libs}")
        self.assertTrue(os.path.isfile(os.path.join(RUNTIME_DIR, libs[0], "sora.meta.lua")))

    def test_multi_game_profile_isolation_and_i18n_fallback(self) -> None:
        mock_profile = GameProfile(
            game_id="mock2nd",
            display_name="Mock 2nd Chapter",
            default_script_prefix="script_2nd/",
            groups={0: "sys", 1: "actor"},
            capacities={0: 4, 1: 4},
            chara_constants=[CharaConstant("SELF", 65001)],
        )
        entries = [
            CommandEntry(
                group=1,
                group_name="actor",
                command=2,
                method="jump",
                full_name="sora.actor.jump",
                wrapper_name="actor_jump",
                param_count=2,
                defaults=[{"kind": "int", "value": 65001}],
                arg_map=[ArgSlotSpec("param", 0), ArgSlotSpec("param", 1)],
                return_type="bool",
                is_readonly=False,
            ),
        ]
        reg = CommandRegistry(mock_profile.capacities, entries, groups=mock_profile.groups, profile=mock_profile)
        sigs = {
            "sora.actor.jump": CommandSignature(
                params=(ParamSpec("height", "number"), ParamSpec("target_id", "integer")),
                return_type="boolean",
            ),
        }
        locales = {
            "en": LocaleBundle(
                lang="en",
                chara={"SELF": "Current actor (65001)"},
                commands={
                    "sora.actor.jump": {
                        "doc": "Make actor jump.",
                        "params": {"height": "Jump height", "target_id": "Actor ID"},
                    }
                },
            ),
            "zh-CN": LocaleBundle(
                lang="zh-CN",
                ui={"wrapper_label": "原版封装", "default_label": "默认"},
                chara={"SELF": "当前角色 (65001)"},
                commands={
                    "sora.actor.jump": {
                        "doc": "让角色跳跃",
                        "params": {"height": "跳跃高度"},
                    }
                },
            ),
        }
        self.assertEqual(
            validate_game_data(mock_profile, entries, sigs, {"en": locales["en"]}, require_complete=True),
            [],
        )
        with tempfile.TemporaryDirectory() as td:
            metas = write_runtime_and_meta(reg, td, signatures=sigs, locales=locales, default_lang="zh-CN")
            self.assertEqual(len(metas), 2)
            with open(os.path.join(td, "sora_runtime.lua"), "r", encoding="utf-8") as fh:
                rt = fh.read()
            self.assertIn("SELF = 65001", rt)
            self.assertIn("function sora.actor.jump(p0, p1)", rt)
            self.assertIn("sora.chara.SELF", rt)
            with open(os.path.join(td, "meta", "zh-CN", "sora.meta.lua"), "r", encoding="utf-8") as fh:
                zh_meta = fh.read()
            self.assertIn("function _actor.jump(height, target_id) end", zh_meta)
            self.assertIn("跳跃高度", zh_meta)
            # Missing target_id translation falls back cleanly to English
            self.assertIn("Actor ID (默认 sora.chara.SELF)", zh_meta)
            with open(os.path.join(td, ".luarc.json"), "r", encoding="utf-8") as fh:
                luarc = json.load(fh)
            self.assertEqual(luarc["workspace.ignoreDir"], [".vscode", "meta"])
            self.assertEqual(luarc["workspace.library"], ["meta/zh-CN"])
            self.assertEqual(luarc["workspace.preloadFileSize"], 2000)
            self.assertEqual(luarc["workspace.maxPreload"], 2000)

    def test_sora1st_signatures_and_i18n_complete_when_present(self) -> None:
        sig_path = os.path.join(DEFAULT_GAME_PROFILE_DIR, "signatures.json")
        enum_path = os.path.join(DEFAULT_GAME_PROFILE_DIR, "enums.json")
        i18n_dir = os.path.join(DEFAULT_GAME_PROFILE_DIR, "i18n")
        if not os.path.isfile(sig_path):
            self.skipTest("signatures.json not yet generated")
        reg = CommandRegistry.load(REGISTRY_PATH)
        assert reg.profile is not None
        sigs = load_signatures(sig_path)
        enums = load_enums(enum_path)
        locales = load_locales(i18n_dir)
        self.assertIn("en", locales)
        self.assertIn("zh-CN", locales)
        self.assertIn("mes_code", enums)
        self.assertIn("curve", enums)
        errs = validate_game_data(
            reg.profile,
            reg.entries,
            sigs,
            locales,
            enums=enums,
            require_complete=True,
            forbid_generic_args=True,
            require_return_docs=True,
        )
        self.assertEqual(errs, [], "Validation errors:\n" + "\n".join(errs[:20]))
        meta_zh = generate_sora_meta_lua(reg, sigs, locales["zh-CN"], locales["en"], enums=enums)
        meta_en = generate_sora_meta_lua(reg, sigs, locales["en"], locales["en"], enums=enums)
        self.assertIn(
            "---挂起当前线程，直到角色指定层的动画播放到目标帧（30 FPS 基准）。\n"
            "---\n"
            "---SCP: `chr_wait_animeclip_frame` (`sora.cmd(1, 26)`)",
            meta_zh,
        )
        self.assertIn(
            "---Wait until the character animation on the given layer reaches the target frame (30 FPS).\n"
            "---\n"
            "---SCP: `chr_wait_animeclip_frame` (`sora.cmd(1, 26)`)",
            meta_en,
        )
        self.assertIn("---@enum sora.mes_code", meta_zh)
        self.assertIn("---@enum sora.curve", meta_zh)
        self.assertIn("---@param mode? sora.fade_mode|integer", meta_zh)
        self.assertIn("---@param ... sora.mes_code|integer|number|string", meta_zh)
        self.assertIn("---@param id sora.item_id|integer", meta_zh)
        self.assertIn("---@param skill_id sora.skill_id|integer", meta_zh)
        self.assertIn("---@param speaker_id sora.chara|sora.chara_name_id|integer", meta_zh)

        self.assertIn("---@field id sora.id", meta_zh)

        stub_src = generate_tables_stub_meta_lua()
        check_lua54_source(stub_src, "tables.meta.lua")
        self.assertIn("---@alias sora.item_id integer", stub_src)
        self.assertIn("---@class sora.id", stub_src)
        self.assertIn("---@field item table<string, integer>", stub_src)

        sample_tables = {
            "item": {342: {"ZH": ("红耀石·第１卷", ""), "ZW": ("紅耀石·第１卷", ""), "KR": ("카넬리아 1권", "")}},
            "skill": {60: {"ZH": ("待命", ""), "ZW": ("待命", ""), "KR": ("대기", "")}},
            "quest": {151: {"ZH": ("实地研修", ""), "ZW": ("實地研修", ""), "KR": ("현장 연수", "")}},
            "bgm": {1: {"ZH": ("ed6001", ""), "ZW": ("ed6001", ""), "KR": ("ed6001", "")}},
            "chara_name": {
                7: {"ZH": ("阵", ""), "ZW": ("陣", ""), "KR": ("진", "")},
                151: {"ZH": ("伊莉莎", ""), "ZW": ("伊莉莎", ""), "KR": ("엘리사", "")},
                2004: {"ZH": ("阵", ""), "ZW": ("陣", ""), "KR": ("진", "")},
                65535: {"ZH": ("无", ""), "ZW": ("無", ""), "KR": ("없음", "")},
            },
            "se": {1005: {"ZH": ("se_k35002", ""), "ZW": ("se_k35002", ""), "KR": ("se_k35002", "")}},
            "voice": {30001: {"ZH": ("v015_00_0001", "台词A"), "ZW": ("v015_00_0001", "台詞A"), "KR": ("v015_00_0001", "대사A")}},
        }
        full_tbl = generate_tables_meta_lua(sample_tables, ("ZH", "ZW", "KR"), skip_chara_ids=[65535])
        check_lua54_source(full_tbl, "tables.meta.lua")
        self.assertNotIn("---| 342 #", full_tbl)
        self.assertIn('["红耀石·第１卷"] = 342,', full_tbl)
        self.assertIn('["紅耀石·第１卷"] = 342,', full_tbl)
        self.assertIn('["카넬리아 1권"] = 342,', full_tbl)
        self.assertIn('["阵"] = 7,', full_tbl)
        self.assertIn('["阵#7"] = 7,', full_tbl)
        self.assertIn('["阵#2004"] = 2004,', full_tbl)
        self.assertNotIn("= 65535,", full_tbl)

        item_entries = build_multilocale_name_to_id_entries(sample_tables["item"], ("ZH", "ZW", "KR"))
        item_lua = generate_id_table_lua("item", "Item IDs", item_entries, "ZH / ZW / KR")
        check_lua54_source(item_lua, "item.lua")
        self.assertIn("return {", item_lua)
        self.assertIn('["红耀石·第１卷"] = 342,', item_lua)

        audio_ref = generate_audio_tables_ref_text(sample_tables, ("ZH", "ZW", "KR"))
        self.assertIn("SE 1005: se_k35002", audio_ref)
        self.assertIn("VOICE 30001: v015_00_0001 | ZH: 台词A | ZW: 台詞A | KR: 대사A", audio_ref)


class TestLoopStructuringAndFormatting(unittest.TestCase):
    @staticmethod
    def _int_lit(val: int) -> LiteralExpr:
        return LiteralExpr(TaggedValue(kind=ValueType.INT, raw=0, int_val=val))

    @staticmethod
    def _dummy_scp_fn(name: str = "TestFn") -> ScpFunction:
        return ScpFunction(
            index=0,
            name=name,
            code_offset=0,
            code_end=0x40,
            param_count=0,
            keep_name=False,
            default_count=0,
            defaults=[],
            param_flags=[],
            statement_count=0,
            name_hash=0,
            instructions=[],
        )

    def test_cfg_leftmost_temp_fold_recovers_while_and_preserves_live_out(self) -> None:
        # Case 1: dead multi-step leftmost spill in loop header folds into clean `while`
        get_mode = CallExpr(kind="sora", target="sora.event.get_mode", args=(), is_readonly=False)
        flag58 = CallExpr(kind="sora", target="sora.sys.flag", args=(self._int_lit(58),), return_type="bool", is_readonly=True)
        flag62 = CallExpr(kind="sora", target="sora.sys.flag", args=(self._int_lit(62),), return_type="bool", is_readonly=True)
        wait_call = CallExpr(kind="sora", target="sora.sys.wait_f", args=(self._int_lit(300),), is_readonly=False)

        b_hdr = BasicBlock(
            start_pc=0x10,
            end_pc=0x20,
            sp_in=0,
            stmts=[
                AssignStmt("v0", BinaryExpr(Opcode.NOT_EQUAL, get_mode, self._int_lit(0))),
                AssignStmt("v0", BinaryExpr(Opcode.LOGICAL_OR, VarExpr("v0"), flag58)),
                BranchStmt(
                    cond=BinaryExpr(Opcode.LOGICAL_OR, VarExpr("v0"), flag62),
                    jump_if_true=False,
                    true_pc=0x20,
                    false_pc=0x30,
                ),
            ],
            succs=[0x20, 0x30],
            preds=[0x20],
        )
        b_body = BasicBlock(
            start_pc=0x20,
            end_pc=0x30,
            sp_in=0,
            stmts=[EvalCallStmt(wait_call), JumpStmt(0x10)],
            succs=[0x10],
            preds=[0x10],
        )
        b_exit = BasicBlock(start_pc=0x30, end_pc=0x40, sp_in=0, stmts=[ReturnStmt(None)], succs=[], preds=[0x10])
        ir_fn = IrFunction(
            scp=self._dummy_scp_fn("LoopSpill"),
            params=[],
            varout_params=set(),
            local_vars=["v0"],
            ref_box_vars=set(),
            used_regs=set(),
            blocks={0x10: b_hdr, 0x20: b_body, 0x30: b_exit},
            block_order=[0x10, 0x20, 0x30],
            entry_pc=0x10,
        )
        _fold_cfg_leftmost_temps(ir_fn)
        src = "\n".join(generate_lua_function(ir_fn))
        check_lua54_source(src, "loop_spill.lua")
        self.assertIn("while sora.event.get_mode() ~= 0 or sora.sys.flag(58) or sora.sys.flag(62) do", src)
        self.assertNotIn("goto ", src)
        self.assertNotIn("local v0", src)

        # Case 2: live-out header statement (`v0 = v0 + 1`) must NOT be folded, but still becomes `while true do`
        b_init = BasicBlock(
            start_pc=0x00,
            end_pc=0x10,
            sp_in=0,
            stmts=[AssignStmt("v0", self._int_lit(0)), JumpStmt(0x10)],
            succs=[0x10],
            preds=[],
        )
        b_hdr2 = BasicBlock(
            start_pc=0x10,
            end_pc=0x20,
            sp_in=0,
            stmts=[
                AssignStmt("v0", BinaryExpr(Opcode.ADD, VarExpr("v0"), self._int_lit(1))),
                BranchStmt(
                    cond=BinaryExpr(Opcode.LESS, VarExpr("v0"), self._int_lit(10)),
                    jump_if_true=False,
                    true_pc=0x20,
                    false_pc=0x30,
                ),
            ],
            succs=[0x20, 0x30],
            preds=[0x00, 0x20],
        )
        b_body2 = BasicBlock(
            start_pc=0x20,
            end_pc=0x30,
            sp_in=0,
            stmts=[EvalCallStmt(wait_call), JumpStmt(0x10)],
            succs=[0x10],
            preds=[0x10],
        )
        b_exit2 = BasicBlock(start_pc=0x30, end_pc=0x40, sp_in=0, stmts=[ReturnStmt(VarExpr("v0"))], succs=[], preds=[0x10])
        ir_fn2 = IrFunction(
            scp=self._dummy_scp_fn("LoopLivePre"),
            params=[],
            varout_params=set(),
            local_vars=["v0"],
            ref_box_vars=set(),
            used_regs=set(),
            blocks={0x00: b_init, 0x10: b_hdr2, 0x20: b_body2, 0x30: b_exit2},
            block_order=[0x00, 0x10, 0x20, 0x30],
            entry_pc=0x00,
        )
        _fold_cfg_leftmost_temps(ir_fn2)
        src2 = "\n".join(generate_lua_function(ir_fn2))
        check_lua54_source(src2, "loop_live_pre.lua")
        self.assertIn("while true do", src2)
        self.assertIn("v0 = v0 + 1", src2)
        self.assertIn("break", src2)
        self.assertNotIn("goto ", src2)

    def test_while_with_early_return_recovers_loop_without_goto(self) -> None:
        rem_call = CallExpr(kind="sora", target="sora.btl.chr_list_get_remain", args=(), return_type="int", is_readonly=True)
        chk_call = CallExpr(kind="sora", target="sora.btl.check_condition", args=(), return_type="int", is_readonly=True)
        nxt_call = CallExpr(kind="sora", target="sora.btl.chr_list_next", args=(), is_readonly=False)

        b_hdr = BasicBlock(
            start_pc=0x10,
            end_pc=0x20,
            sp_in=0,
            stmts=[
                BranchStmt(
                    cond=BinaryExpr(Opcode.GREATER, rem_call, self._int_lit(0)),
                    jump_if_true=False,
                    true_pc=0x20,
                    false_pc=0x50,
                )
            ],
            succs=[0x20, 0x50],
            preds=[0x40],
        )
        b_chk = BasicBlock(
            start_pc=0x20,
            end_pc=0x30,
            sp_in=0,
            stmts=[
                BranchStmt(
                    cond=BinaryExpr(Opcode.EQUAL, chk_call, self._int_lit(0)),
                    jump_if_true=False,
                    true_pc=0x30,
                    false_pc=0x40,
                )
            ],
            succs=[0x30, 0x40],
            preds=[0x10],
        )
        b_ret1 = BasicBlock(start_pc=0x30, end_pc=0x40, sp_in=0, stmts=[ReturnStmt(self._int_lit(1))], succs=[], preds=[0x20])
        b_step = BasicBlock(start_pc=0x40, end_pc=0x50, sp_in=0, stmts=[EvalCallStmt(nxt_call), JumpStmt(0x10)], succs=[0x10], preds=[0x20])
        b_ret0 = BasicBlock(start_pc=0x50, end_pc=0x60, sp_in=0, stmts=[ReturnStmt(self._int_lit(0))], succs=[], preds=[0x10])

        ir_fn = IrFunction(
            scp=self._dummy_scp_fn("EarlyRetLoop"),
            params=[],
            varout_params=set(),
            local_vars=[],
            ref_box_vars=set(),
            used_regs=set(),
            blocks={0x10: b_hdr, 0x20: b_chk, 0x30: b_ret1, 0x40: b_step, 0x50: b_ret0},
            block_order=[0x10, 0x20, 0x30, 0x40, 0x50],
            entry_pc=0x10,
        )
        src = "\n".join(generate_lua_function(ir_fn))
        check_lua54_source(src, "early_ret_loop.lua")
        self.assertIn("while sora.btl.chr_list_get_remain() > 0 do", src)
        self.assertIn("return 1", src)
        self.assertIn("return 0", src)
        self.assertNotIn("goto ", src)

    def test_while_orphan_block_does_not_receive_fallthrough_from_earlier_branch(self) -> None:
        # Regression test: when an orphan merge block inside a while loop (e.g. shared step `v0 = v0 + 1`)
        # is appended after an if/else whose then-branch already looped back to header, an explicit back-edge
        # must guard the fallthrough so the then-branch does not execute the orphan block twice.
        check_a = CallExpr(kind="sora", target="sora.chr.is_exist", args=(VarExpr("v0"),), return_type="bool", is_readonly=True)
        check_b = CallExpr(kind="sora", target="sora.sys.flag", args=(self._int_lit(1),), return_type="bool", is_readonly=True)
        check_c = CallExpr(kind="sora", target="sora.sys.flag", args=(self._int_lit(2),), return_type="bool", is_readonly=True)

        b_init = BasicBlock(0x00, 0x10, 0, [AssignStmt("v0", self._int_lit(0)), JumpStmt(0x10)], [0x10], [])
        b_hdr = BasicBlock(
            0x10, 0x20, 0,
            [BranchStmt(BinaryExpr(Opcode.LESS, VarExpr("v0"), self._int_lit(4)), False, 0x20, 0x80)],
            [0x20, 0x80], [0x00, 0x30, 0x70],
        )
        b_if1 = BasicBlock(0x20, 0x30, 0, [BranchStmt(check_a, False, 0x30, 0x40)], [0x30, 0x40], [0x10])
        b_then = BasicBlock(
            0x30, 0x40, 0,
            [AssignStmt("v0", BinaryExpr(Opcode.ADD, VarExpr("v0"), self._int_lit(1))), JumpStmt(0x10)],
            [0x10], [0x20],
        )
        b_else1 = BasicBlock(0x40, 0x50, 0, [BranchStmt(check_b, False, 0x70, 0x50)], [0x70, 0x50], [0x20])
        b_else2 = BasicBlock(0x50, 0x60, 0, [BranchStmt(check_c, False, 0x60, 0x70)], [0x60, 0x70], [0x40])
        b_ret0 = BasicBlock(0x60, 0x70, 0, [ReturnStmt(self._int_lit(0))], [], [0x50])
        b_step = BasicBlock(
            0x70, 0x80, 0,
            [AssignStmt("v0", BinaryExpr(Opcode.ADD, VarExpr("v0"), self._int_lit(1))), JumpStmt(0x10)],
            [0x10], [0x40, 0x50],
        )
        b_ret1 = BasicBlock(0x80, 0x90, 0, [ReturnStmt(self._int_lit(1))], [], [0x10])

        ir_fn = IrFunction(
            scp=self._dummy_scp_fn("OrphanStepLoop"),
            params=[],
            varout_params=set(),
            local_vars=["v0"],
            ref_box_vars=set(),
            used_regs=set(),
            blocks={
                0x00: b_init, 0x10: b_hdr, 0x20: b_if1, 0x30: b_then,
                0x40: b_else1, 0x50: b_else2, 0x60: b_ret0, 0x70: b_step, 0x80: b_ret1,
            },
            block_order=[0x00, 0x10, 0x20, 0x30, 0x40, 0x50, 0x60, 0x70, 0x80],
            entry_pc=0x00,
        )
        src = "\n".join(generate_lua_function(ir_fn))
        check_lua54_source(src, "orphan_step_loop.lua")
        self.assertIn("while v0 < 4 do", src)
        # Must guard fallthrough into ::OrphanStepLoop_continue:: with `goto OrphanStepLoop_loop`
        self.assertIn("::OrphanStepLoop_loop::", src)
        self.assertIn("goto OrphanStepLoop_loop", src)
        self.assertIn("::OrphanStepLoop_continue::", src)
        self.assertLess(src.index("goto OrphanStepLoop_loop"), src.index("::OrphanStepLoop_continue::"))
        self.assertNotIn("L_0000", src)

    def test_fallthrough_goto_removal_single_return_inline_and_readable_labels(self) -> None:
        flag1 = CallExpr(kind="sora", target="sora.sys.flag", args=(self._int_lit(1),), return_type="bool", is_readonly=True)
        flag2 = CallExpr(kind="sora", target="sora.sys.flag", args=(self._int_lit(2),), return_type="bool", is_readonly=True)
        talk_end = CallExpr(kind="func", target="TALK_END", args=(), is_readonly=False)
        body_call = CallExpr(kind="func", target="DO_WORK", args=(), is_readonly=False)

        # Case A: redundant fallthrough goto right before shared epilogue label is eliminated
        b_a0 = BasicBlock(0x00, 0x10, 0, [BranchStmt(flag1, False, 0x10, 0x20)], [0x10, 0x20], [])
        b_a1 = BasicBlock(0x10, 0x20, 0, [EvalCallStmt(body_call), JumpStmt(0x30)], [0x30], [0x00])
        b_a2 = BasicBlock(0x20, 0x30, 0, [BranchStmt(flag2, False, 0x30, 0x30)], [0x30, 0x30], [0x00])
        b_a3 = BasicBlock(0x30, 0x40, 0, [EvalCallStmt(talk_end), ReturnStmt(None)], [], [0x10, 0x20])
        ir_a = IrFunction(
            scp=self._dummy_scp_fn("FallthroughTest"),
            params=[],
            varout_params=set(),
            local_vars=[],
            ref_box_vars=set(),
            used_regs=set(),
            blocks={0x00: b_a0, 0x10: b_a1, 0x20: b_a2, 0x30: b_a3},
            block_order=[0x00, 0x10, 0x20, 0x30],
            entry_pc=0x00,
        )
        src_a = "\n".join(generate_lua_function(ir_a))
        check_lua54_source(src_a, "fallthrough_test.lua")
        self.assertNotIn("goto ", src_a)
        self.assertEqual(src_a.count("TALK_END()"), 1)

        # Case B: guard jumping to pure single `return 0` inlines cleanly without nesting or goto
        b_b0 = BasicBlock(0x00, 0x10, 0, [BranchStmt(flag1, False, 0x10, 0x30)], [0x10, 0x30], [])
        b_b1 = BasicBlock(0x10, 0x20, 0, [BranchStmt(flag2, False, 0x20, 0x30)], [0x20, 0x30], [0x00])
        b_b2 = BasicBlock(0x20, 0x30, 0, [EvalCallStmt(body_call), ReturnStmt(self._int_lit(1))], [], [0x10])
        b_b3 = BasicBlock(0x30, 0x40, 0, [ReturnStmt(self._int_lit(0))], [], [0x00, 0x10])
        ir_b = IrFunction(
            scp=self._dummy_scp_fn("SingleRetTest"),
            params=[],
            varout_params=set(),
            local_vars=[],
            ref_box_vars=set(),
            used_regs=set(),
            blocks={0x00: b_b0, 0x10: b_b1, 0x20: b_b2, 0x30: b_b3},
            block_order=[0x00, 0x10, 0x20, 0x30],
            entry_pc=0x00,
        )
        src_b = "\n".join(generate_lua_function(ir_b))
        check_lua54_source(src_b, "single_ret_test.lua")
        self.assertNotIn("goto ", src_b)
        self.assertIn("return 0", src_b)
        self.assertIn("return 1", src_b)

        # Case C: guards jumping to multi-stmt epilogue stay flat with readable `<Fn>_exit` label (no duplication)
        b_c0 = BasicBlock(0x00, 0x10, 0, [BranchStmt(flag1, False, 0x10, 0x30)], [0x10, 0x30], [])
        b_c1 = BasicBlock(0x10, 0x20, 0, [BranchStmt(flag2, False, 0x20, 0x30)], [0x20, 0x30], [0x00])
        b_c2 = BasicBlock(0x20, 0x30, 0, [EvalCallStmt(body_call), ReturnStmt(self._int_lit(0))], [], [0x10])
        b_c3 = BasicBlock(0x30, 0x40, 0, [EvalCallStmt(talk_end), ReturnStmt(self._int_lit(1))], [], [0x00, 0x10])
        ir_c = IrFunction(
            scp=self._dummy_scp_fn("MultiExit"),
            params=[],
            varout_params=set(),
            local_vars=[],
            ref_box_vars=set(),
            used_regs=set(),
            blocks={0x00: b_c0, 0x10: b_c1, 0x20: b_c2, 0x30: b_c3},
            block_order=[0x00, 0x10, 0x20, 0x30],
            entry_pc=0x00,
        )
        src_c = "\n".join(generate_lua_function(ir_c))
        check_lua54_source(src_c, "multi_exit.lua")
        self.assertIn("goto MultiExit_exit", src_c)
        self.assertIn("::MultiExit_exit::", src_c)
        self.assertEqual(src_c.count("TALK_END()"), 1)
        self.assertNotIn("L_0000", src_c)

    def test_top_level_elseif_chain_with_early_return_and_shared_epilogue_avoids_flat_fallback(self) -> None:
        # Regression test for TK_OVID/TK_SOLENO/TK_LOGIC: top-level `if / elseif` chain where
        # one arm has an early `return` (making ipdom=None) and other arms jump to a shared
        # multi-stmt epilogue (`TALK_END(); return`). Must stay structured with 0 gotos, not flat fallback.
        flag1 = CallExpr(kind="sora", target="sora.sys.flag", args=(self._int_lit(1),), return_type="bool", is_readonly=True)
        flag2 = CallExpr(kind="sora", target="sora.sys.flag", args=(self._int_lit(2),), return_type="bool", is_readonly=True)
        flag3 = CallExpr(kind="sora", target="sora.sys.flag", args=(self._int_lit(3),), return_type="bool", is_readonly=True)
        flag4 = CallExpr(kind="sora", target="sora.sys.flag", args=(self._int_lit(4),), return_type="bool", is_readonly=True)
        ev_next = CallExpr(kind="func", target="EVENT_NEXT", args=(), is_readonly=False)
        talk_body = CallExpr(kind="func", target="TALK_BODY", args=(), is_readonly=False)
        talk_end = CallExpr(kind="func", target="TALK_END", args=(), is_readonly=False)

        b0 = BasicBlock(0x00, 0x10, 0, [BranchStmt(flag1, False, 0x10, 0x20)], [0x10, 0x20], [])
        b1 = BasicBlock(0x10, 0x20, 0, [JumpStmt(0x80)], [0x80], [0x00])
        b2 = BasicBlock(0x20, 0x30, 0, [BranchStmt(flag2, False, 0x30, 0x60)], [0x30, 0x60], [0x00])
        b3 = BasicBlock(0x30, 0x40, 0, [BranchStmt(flag3, False, 0x40, 0x50)], [0x40, 0x50], [0x20])
        b4 = BasicBlock(0x40, 0x50, 0, [EvalCallStmt(ev_next), ReturnStmt(None)], [], [0x30])
        b5 = BasicBlock(0x50, 0x60, 0, [EvalCallStmt(talk_body), JumpStmt(0x80)], [0x80], [0x30])
        b6 = BasicBlock(0x60, 0x70, 0, [BranchStmt(flag4, False, 0x70, 0x80)], [0x70, 0x80], [0x20])
        b7 = BasicBlock(0x70, 0x80, 0, [JumpStmt(0x80)], [0x80], [0x60])
        b8 = BasicBlock(0x80, 0x90, 0, [EvalCallStmt(talk_end), ReturnStmt(None)], [], [0x10, 0x50, 0x60, 0x70])

        ir_fn = IrFunction(
            scp=self._dummy_scp_fn("TopElifSharedEpilogue"),
            params=[],
            varout_params=set(),
            local_vars=[],
            ref_box_vars=set(),
            used_regs=set(),
            blocks={0x00: b0, 0x10: b1, 0x20: b2, 0x30: b3, 0x40: b4, 0x50: b5, 0x60: b6, 0x70: b7, 0x80: b8},
            block_order=[0x00, 0x10, 0x20, 0x30, 0x40, 0x50, 0x60, 0x70, 0x80],
            entry_pc=0x00,
        )
        src = "\n".join(generate_lua_function(ir_fn))
        check_lua54_source(src, "top_elif_shared_epilogue.lua")
        self.assertIn("elseif sora.sys.flag(2) then", src)
        self.assertNotIn("goto ", src)
        self.assertEqual(src.count("TALK_END()"), 1)

    def test_cond_header_uniform_wrapping_for_if_elseif_and_while(self) -> None:
        # Short chain stays on a single line
        short_or = BinaryExpr(
            Opcode.LOGICAL_OR,
            BinaryExpr(Opcode.EQUAL, VarExpr("v0"), self._int_lit(1)),
            BinaryExpr(Opcode.EQUAL, VarExpr("v1"), self._int_lit(2)),
        )
        self.assertEqual(
            _emit_cond_header("    ", "if", short_or),
            ["    if v0 == 1 or v1 == 2 then"],
        )

        # Long 2-term `and` wraps strictly 1 term per line
        long_call_a = CallExpr(
            kind="sora",
            target="sora.chr.is_play_animeclip",
            args=(self._int_lit(65534), LiteralExpr(TaggedValue(ValueType.STRING, 0, str_val="btl_weak_long_clip_a")), self._int_lit(0)),
            return_type="bool",
            is_readonly=True,
        )
        long_call_b = CallExpr(
            kind="sora",
            target="sora.chr.is_play_animeclip",
            args=(self._int_lit(65534), LiteralExpr(TaggedValue(ValueType.STRING, 0, str_val="btl_weak_long_clip_b")), self._int_lit(0)),
            return_type="bool",
            is_readonly=True,
        )
        two_and = BinaryExpr(Opcode.LOGICAL_AND, long_call_a, long_call_b)
        wrapped_2 = _emit_cond_header("    ", "if", two_and)
        self.assertEqual(len(wrapped_2), 2)
        self.assertNotIn(" and ", wrapped_2[0])
        self.assertTrue(wrapped_2[1].startswith("        and "))
        self.assertTrue(wrapped_2[1].endswith(" then"))

        # Long 4-term `or` in `while` wraps strictly 1 term per line (never greedy-packed)
        t0 = BinaryExpr(Opcode.NOT_EQUAL, CallExpr(kind="sora", target="sora.event.get_mode", args=(), is_readonly=False), self._int_lit(0))
        t1 = CallExpr(kind="sora", target="sora.sys.flag", args=(self._int_lit(58),), return_type="bool", is_readonly=True)
        t2 = CallExpr(kind="sora", target="sora.party.is_join", args=(self._int_lit(65534), self._int_lit(-1)), return_type="bool", is_readonly=True)
        t3 = CallExpr(kind="sora", target="sora.sys.flag", args=(self._int_lit(62),), return_type="bool", is_readonly=True)
        four_or = BinaryExpr(Opcode.LOGICAL_OR, BinaryExpr(Opcode.LOGICAL_OR, BinaryExpr(Opcode.LOGICAL_OR, t0, t1), t2), t3)
        wrapped_w = _emit_cond_header("        ", "while", four_or, suffix="do")
        self.assertEqual(len(wrapped_w), 4)
        self.assertNotIn(" or ", wrapped_w[0])
        self.assertTrue(wrapped_w[1].startswith("            or "))
        self.assertTrue(wrapped_w[2].startswith("            or "))
        self.assertTrue(wrapped_w[3].startswith("            or ") and wrapped_w[3].endswith(" do"))

        # Long 2-term eager `sora.lor` wraps cleanly one arg per line
        impure_a = CallExpr(
            kind="sora",
            target="sora.chr.get_animeclip_frame_ratio",
            args=(self._int_lit(65534), self._int_lit(0)),
            is_readonly=False,
        )
        impure_b = CallExpr(
            kind="sora",
            target="sora.chr.is_other_chr_nearby",
            args=(self._int_lit(65534), self._int_lit(1), self._int_lit(-1)),
            is_readonly=False,
        )
        two_eager = BinaryExpr(Opcode.LOGICAL_OR, impure_a, impure_b)
        wrapped_eager = _emit_cond_header("        ", "while", two_eager, suffix="do")
        self.assertEqual(len(wrapped_eager), 4)
        self.assertEqual(wrapped_eager[0], "        while sora.lor(")
        self.assertEqual(wrapped_eager[-1], "        ) ~= 0 do")

    def test_nested_shortcircuit_and_or_recursive_wrapping(self) -> None:
        f1 = CallExpr("sora", "sora.sys.flag", [self._int_lit(10371)], return_type="bool", is_readonly=True)
        f2 = UnaryExpr(
            Opcode.NOT,
            CallExpr("sora", "sora.sys.flag", [self._int_lit(10372)], return_type="bool", is_readonly=True),
        )
        f3 = CallExpr("sora", "sora.sys.flag", [self._int_lit(10373)], return_type="bool", is_readonly=True)
        f4 = UnaryExpr(
            Opcode.NOT,
            CallExpr("sora", "sora.sys.flag", [self._int_lit(10377)], return_type="bool", is_readonly=True),
        )
        inner_or = BinaryExpr(Opcode.LOGICAL_OR, BinaryExpr(Opcode.LOGICAL_AND, f1, f2), f3)
        outer_and = BinaryExpr(Opcode.LOGICAL_AND, inner_or, f4)
        lines = _emit_cond_header("    ", "if", outer_and, "then")
        self.assertEqual(
            lines,
            [
                "    if (",
                "            sora.sys.flag(10371)",
                "            and not sora.sys.flag(10372)",
                "            or sora.sys.flag(10373)",
                "        )",
                "        and not sora.sys.flag(10377) then",
            ],
        )
        check_lua54_source("\n".join(lines + ["    end"]), "nested_cond.lua")

    def test_enum_folding_bitmask_mes_code_and_item_comments(self) -> None:
        sigs = {
            "sora.fade.fade_in": CommandSignature(
                params=(
                    ParamSpec("duration", "number"),
                    ParamSpec("mode", "integer", enum="fade_mode"),
                ),
            ),
            "sora.chr.set_flag": CommandSignature(
                params=(
                    ParamSpec("chara_id", "integer", enum="chara"),
                    ParamSpec("flags", "integer", enum="chr_flag"),
                ),
            ),
            "sora.item.add": CommandSignature(
                params=(
                    ParamSpec("id", "integer", table_comment="item"),
                    ParamSpec("count", "integer"),
                ),
            ),
            "sora.camera.wait": CommandSignature(
                params=(ParamSpec("part_mask", "integer", enum="camera_part"),),
            ),
            "sora.mes.message": CommandSignature(
                params=(ParamSpec("speaker_id", "integer", enum="chara"),),
                variadic_type="integer|number|string",
                variadic_enum="mes_code",
            ),
        }
        enums = {
            "fade_mode": EnumSpec("fade_mode", False, (EnumValue("BLACK", 0), EnumValue("WHITE", 1))),
            "chr_flag": EnumSpec(
                "chr_flag",
                True,
                (EnumValue("HIDDEN", 2), EnumValue("NO_COLLISION", 4), EnumValue("FREE_Y", 8)),
            ),
            "camera_part": EnumSpec(
                "camera_part",
                True,
                (EnumValue("TARGET", 1), EnumValue("ALL", 0xFFFF)),
            ),
            "mes_code": EnumSpec(
                "mes_code",
                False,
                (EnumValue("NEWLINE", 10), EnumValue("VOICE", 11), EnumValue("ITEM", 17)),
                codes_with_arg=(11, 17),
                item_arg_codes=(17,),
            ),
        }
        items = {342: "红耀石·第１卷"}

        def str_lit(s: str) -> LiteralExpr:
            return LiteralExpr(TaggedValue(kind=ValueType.STRING, raw=0, str_val=s))

        stmts = [
            EvalCallStmt(CallExpr("sora", "sora.fade.fade_in", [self._int_lit(0), self._int_lit(0)])),
            EvalCallStmt(CallExpr("sora", "sora.chr.set_flag", [self._int_lit(1), self._int_lit(6)])),
            EvalCallStmt(CallExpr("sora", "sora.chr.set_flag", [self._int_lit(1), self._int_lit(0x40000002)])),
            EvalCallStmt(
                CallExpr(
                    "sora",
                    "sora.chr.set_flag",
                    [
                        self._int_lit(1),
                        BinaryExpr(
                            Opcode.BIT_OR,
                            BinaryExpr(Opcode.BIT_OR, self._int_lit(8), self._int_lit(2)),
                            self._int_lit(4),
                        ),
                    ],
                )
            ),
            EvalCallStmt(CallExpr("sora", "sora.camera.wait", [self._int_lit(0xFFFF)])),
            EvalCallStmt(CallExpr("sora", "sora.item.add", [self._int_lit(342), self._int_lit(1)])),
            EvalCallStmt(
                CallExpr(
                    "sora",
                    "sora.mes.message",
                    [
                        self._int_lit(10031),
                        self._int_lit(11),
                        self._int_lit(10),
                        str_lit("获得"),
                        self._int_lit(17),
                        self._int_lit(342),
                        self._int_lit(10),
                        str_lit("完"),
                    ],
                )
            ),
            ReturnStmt(None),
        ]
        bb = BasicBlock(start_pc=0, end_pc=0x20, sp_in=0, stmts=stmts, succs=[], preds=[])
        ir_fn = IrFunction(
            scp=self._dummy_scp_fn("EnumFoldTest"),
            params=[],
            varout_params=set(),
            local_vars=[],
            ref_box_vars=set(),
            used_regs=set(),
            blocks={0: bb},
            block_order=[0],
            entry_pc=0,
        )
        dummy_prog = ScpProgram(
            name="test.dat",
            raw=b"",
            function_table_offset=0,
            global_table_offset=0,
            functions=[ir_fn.scp],
            globals=[],
        )
        src = generate_lua_program(dummy_prog, [ir_fn], signatures=sigs, enums=enums, item_names=items)
        check_lua54_source(src, "enum_fold.lua")
        self.assertIn("sora.fade.fade_in(0, sora.fade_mode.BLACK)", src)
        self.assertIn("sora.chr.set_flag(1, sora.chr_flag.HIDDEN | sora.chr_flag.NO_COLLISION)", src)
        self.assertIn("sora.chr.set_flag(1, sora.chr_flag.HIDDEN | 0x40000000)", src)
        self.assertIn(
            "sora.chr.set_flag(1, sora.chr_flag.FREE_Y | sora.chr_flag.HIDDEN | sora.chr_flag.NO_COLLISION)",
            src,
        )
        self.assertIn("sora.camera.wait(sora.camera_part.ALL)", src)
        self.assertIn("sora.item.add(342, 1) -- 红耀石·第１卷", src)
        self.assertIn(
            'sora.mes.message(10031, sora.mes_code.VOICE, 10, "获得", sora.mes_code.ITEM, 342, sora.mes_code.NEWLINE, "完") -- 红耀石·第１卷',
            src,
        )

    def test_extract_script_dir_and_validation(self) -> None:
        self.assertEqual(extract_script_dir("script_sc/ani/chr0000.dat"), "ani")
        self.assertEqual(extract_script_dir("ani/chr0000.dat"), "ani")
        self.assertEqual(extract_script_dir(r"script_sc\scena\system.dat"), "scena")
        self.assertEqual(extract_script_dir("/abs/path/script_tc/battle/btlsys.dat"), "battle")
        self.assertIsNone(extract_script_dir("chr0000.dat"))
        self.assertIsNone(extract_script_dir("unknown_dir/foo.dat"))
        self.assertIsNone(extract_script_dir(""))
        self.assertIsNone(extract_script_dir(None))

        profile = GameProfile(
            game_id="test",
            display_name="Test",
            default_script_prefix="script_sc/",
            groups={0: "sys"},
            capacities={0: 1},
            chara_constants=[CharaConstant("SELF", 65535)],
        )
        enums = {"fade_mode": EnumSpec(name="fade_mode", is_flags=False, values=(EnumValue("BLACK", 1),))}
        valid_sfs = [
            ScriptFunctionSignature(
                script_dir="ani",
                func="AniBtlDead",
                params=(
                    ScriptParamSpec("blend"),
                    ScriptParamSpec("speed"),
                    ScriptParamSpec(None),
                    ScriptParamSpec("keep_pose"),
                ),
            ),
            ScriptFunctionSignature(
                script_dir="*",
                func="GiveReward",
                params=(
                    ScriptParamSpec("chara", enum="chara"),
                    ScriptParamSpec("item_id", table_comment="item"),
                    ScriptParamSpec("fade", enum="fade_mode"),
                ),
            ),
        ]
        self.assertEqual(
            validate_game_data(profile, [], {}, {}, enums=enums, script_functions=valid_sfs, require_complete=False),
            [],
        )

        # Duplicate, invalid dir, reserved local name, keyword, unknown enum, all-null entry
        bad_sfs = [
            ScriptFunctionSignature("bad_dir", "Foo", (ScriptParamSpec("x"),)),
            ScriptFunctionSignature("ani", "Dup", (ScriptParamSpec("v0"),)),
            ScriptFunctionSignature("ani", "Dup", (ScriptParamSpec("arg0"),)),
            ScriptFunctionSignature("ani", "Kw", (ScriptParamSpec("end"), ScriptParamSpec("x", enum="nope"))),
            ScriptFunctionSignature("ani", "AllNull", (ScriptParamSpec(None),)),
        ]
        errs = validate_game_data(profile, [], {}, {}, enums=enums, script_functions=bad_sfs, require_complete=False)
        joined = "\n".join(errs)
        self.assertIn("invalid script_dir 'bad_dir'", joined)
        self.assertIn("reserved name 'v0'", joined)
        self.assertIn("duplicate entry 'ani/Dup(1)'", joined)
        self.assertIn("reserved name 'arg0'", joined)
        self.assertIn("forbidden name 'end'", joined)
        self.assertIn("unknown enum 'nope'", joined)
        self.assertIn("no parameter names or metadata", joined)

    def test_script_function_renaming_precedence_guards_and_callsite_folding(self) -> None:
        profile = GameProfile(
            game_id="test",
            display_name="Test",
            default_script_prefix="script_sc/",
            groups={0: "sys"},
            capacities={0: 1},
            chara_constants=[CharaConstant("OWNER", 65534), CharaConstant("SELF", 65535)],
        )
        enums = {
            "fade_mode": EnumSpec(name="fade_mode", is_flags=False, values=(EnumValue("BLACK", 1),)),
            "chr_flag": EnumSpec(
                name="chr_flag",
                is_flags=True,
                values=(EnumValue("HIDDEN", 0x1), EnumValue("NO_COLLISION", 0x2)),
            ),
        }
        items = {342: "红耀石·第１卷"}

        # Curated entries:
        # 1. ani/MyCallback(4) shadows */MyCallback(4); slot 2 is null (stays arg2)
        # 2. */SharedHelper(3) matches even bare path (script_dir=None), has item + enum + chara
        # 3. ani/Ambig(2) and scena/Ambig(2) disagree on slot 0 enum (fail-closed for cross-script call!)
        # 4. ani/ShadowTest(2) has param 'helper' colliding with sibling function name 'helper'
        sfs_list = [
            ScriptFunctionSignature(
                "ani",
                "MyCallback",
                (
                    ScriptParamSpec("chara", enum="chara"),
                    ScriptParamSpec("flags", enum="chr_flag"),
                    ScriptParamSpec(None),
                    ScriptParamSpec("out_val"),
                ),
            ),
            ScriptFunctionSignature(
                "*",
                "MyCallback",
                (
                    ScriptParamSpec("wrong_a"),
                    ScriptParamSpec("wrong_b"),
                    ScriptParamSpec("wrong_c"),
                    ScriptParamSpec("wrong_d"),
                ),
            ),
            ScriptFunctionSignature(
                "*",
                "SharedHelper",
                (
                    ScriptParamSpec("chara", enum="chara"),
                    ScriptParamSpec("item_id", table_comment="item"),
                    ScriptParamSpec("fade", enum="fade_mode"),
                ),
            ),
            ScriptFunctionSignature("ani", "Ambig", (ScriptParamSpec("mode", enum="fade_mode"), ScriptParamSpec("x"))),
            ScriptFunctionSignature("scena", "Ambig", (ScriptParamSpec("flags", enum="chr_flag"), ScriptParamSpec("x"))),
            ScriptFunctionSignature("ani", "ShadowTest", (ScriptParamSpec("helper"), ScriptParamSpec("speed"))),
        ]
        sfs = {s.key: s for s in sfs_list}

        # Function 1: MyCallback(arg0, arg1, arg2, arg3) with default arg0=65534 (MUST remain raw 65534!),
        # arg2=10, arg1 ref-boxed (non-varout), arg3 varout, calls SharedHelper (omitting trailing default!),
        # calls Ambig cross-script (must NOT fold conflicting enum), and GotoScript to SharedHelper.
        fn1_scp = ScpFunction(
            index=0,
            name="MyCallback",
            code_offset=0,
            code_end=0x40,
            param_count=4,
            keep_name=False,
            default_count=2,
            defaults=[
                TaggedValue(ValueType.INT, 0, int_val=65534),
                TaggedValue(ValueType.INT, 0, int_val=0),
            ],
            param_flags=[0, 0, 0, 1],
            statement_count=0,
            name_hash=0,
            instructions=[],
        )
        fn1_stmts = [
            AssignStmt("arg1", BinaryExpr(Opcode.ADD, VarExpr("arg1", is_ref_box=True), self._int_lit(1)), is_ref_box=True),
            DerefAssignStmt(VarExpr("arg3"), AddrOfExpr("arg1")),
            EvalCallStmt(CallExpr("func", "SharedHelper", (self._int_lit(65534), self._int_lit(342)))),
            EvalCallStmt(CallExpr("script", "Ambig", (self._int_lit(1), self._int_lit(2)), script="other")),
            EvalCallStmt(CallExpr("script", "MyCallback", (self._int_lit(65534), self._int_lit(3), self._int_lit(0)), script="this")),
            GotoScriptStmt("system", "SharedHelper", [self._int_lit(65535), self._int_lit(342), self._int_lit(1)]),
        ]
        ir_fn1 = IrFunction(
            scp=fn1_scp,
            params=["arg0", "arg1", "arg2", "arg3"],
            varout_params={3},
            local_vars=[],
            ref_box_vars={"arg1"},
            used_regs=set(),
            blocks={0: BasicBlock(0, 0x20, 0, fn1_stmts, [], [])},
            block_order=[0],
            entry_pc=0,
        )

        # Function 2: ShadowTest(arg0, arg1) where sibling function 'helper' exists
        fn2_scp = ScpFunction(
            index=1,
            name="ShadowTest",
            code_offset=0,
            code_end=0x20,
            param_count=2,
            keep_name=False,
            default_count=0,
            defaults=[],
            param_flags=[0, 0],
            statement_count=0,
            name_hash=0,
            instructions=[],
        )
        ir_fn2 = IrFunction(
            scp=fn2_scp,
            params=["arg0", "arg1"],
            varout_params=set(),
            local_vars=[],
            ref_box_vars=set(),
            used_regs=set(),
            blocks={0: BasicBlock(0, 0x10, 0, [EvalCallStmt(CallExpr("func", "helper", (VarExpr("arg0"), VarExpr("arg1")))), ReturnStmt(None)], [], [])},
            block_order=[0],
            entry_pc=0,
        )
        # Sibling function named 'helper'
        fn3_scp = self._dummy_scp_fn("helper")
        ir_fn3 = IrFunction(
            scp=fn3_scp,
            params=[],
            varout_params=set(),
            local_vars=[],
            ref_box_vars=set(),
            used_regs=set(),
            blocks={0: BasicBlock(0, 0x10, 0, [ReturnStmt(None)], [], [])},
            block_order=[0],
            entry_pc=0,
        )

        prog = ScpProgram("script_sc/ani/test.dat", b"", 0, 0, [fn1_scp, fn2_scp, fn3_scp], [])
        src_ani = generate_lua_program(
            prog,
            [ir_fn1, ir_fn2, ir_fn3],
            profile=profile,
            enums=enums,
            item_names=items,
            script_dir="ani",
            script_functions=sfs,
        )
        check_lua54_source(src_ani, "script_func_ani.lua")
        # ani/MyCallback(4) wins over */MyCallback(4); null slot 2 stays arg2
        self.assertIn("function MyCallback(chara, flags, arg2, out_val)", src_ani)
        # Default guards keep raw literals (65534, NOT sora.chara.OWNER) for C++ signature scanner
        self.assertIn("if arg2 == nil then arg2 = 65534 end", src_ani)
        self.assertIn("if out_val == nil then out_val = 0 end", src_ani)
        # Non-varout ref_box wrap & body references use renamed identifier 'flags' and 'out_val'
        self.assertIn("flags = sora.ref(flags)", src_ani)
        self.assertIn("flags.v = flags.v + 1", src_ani)
        self.assertIn("out_val.v = flags", src_ani)
        # Local call with omitted trailing default still gets chara + item comment
        self.assertIn("SharedHelper(sora.chara.OWNER, 342) -- 红耀石·第１卷", src_ani)
        # Cross-script Ambig fails closed (1 is NOT folded to fade_mode.BLACK or chr_flag.HIDDEN)
        self.assertIn('sora.call("other", "Ambig", 1, 2)', src_ani)
        # "this" call to local MyCallback folds chr_flag bitmask (3 -> HIDDEN | NO_COLLISION)
        self.assertIn('sora.call("this", "MyCallback", sora.chara.OWNER, sora.chr_flag.HIDDEN | sora.chr_flag.NO_COLLISION, 0)', src_ani)
        # GotoScript folds fade_mode + item comment
        self.assertIn('return sora.goto_script("system", "SharedHelper", sora.chara.SELF, 342, sora.fade_mode.BLACK) -- 红耀石·第１卷', src_ani)
        # Sibling function shadowing guard: 'helper' falls back to arg0, while 'speed' still renames
        self.assertIn("function ShadowTest(arg0, speed)", src_ani)
        self.assertIn("helper(arg0, speed)", src_ani)

        # Bare path (script_dir=None) matches ONLY '*' entries (NOT ani/ShadowTest)
        src_bare = generate_lua_program(
            prog,
            [ir_fn1, ir_fn2, ir_fn3],
            profile=profile,
            enums=enums,
            item_names=items,
            script_dir=None,
            script_functions=sfs,
        )
        check_lua54_source(src_bare, "script_func_bare.lua")
        self.assertIn("function MyCallback(wrong_a, wrong_b, wrong_c, wrong_d)", src_bare)
        self.assertIn("function ShadowTest(arg0, arg1)", src_bare)

    def test_local_declaration_blank_line_spacing(self) -> None:
        """Verify blank lines around inline local declarations except at the start of a function/block."""
        fn_head = IrFunction(
            scp=self._dummy_scp_fn("HeadLocal"),
            params=[],
            varout_params=set(),
            local_vars=["v0"],
            ref_box_vars=set(),
            used_regs=set(),
            blocks={
                0x00: BasicBlock(
                    0x00,
                    0x10,
                    0,
                    [
                        AssignStmt("v0", self._int_lit(1)),
                        EvalCallStmt(CallExpr(kind="func", target="Use", args=(VarExpr("v0"),))),
                        ReturnStmt(None),
                    ],
                    [],
                    [],
                )
            },
            block_order=[0x00],
            entry_pc=0x00,
        )
        self.assertEqual(
            "\n".join(generate_lua_function(fn_head)),
            "function HeadLocal()\n    local v0 = 1\n\n    Use(v0)\nend",
        )

        fn_mid = IrFunction(
            scp=self._dummy_scp_fn("MidLocal"),
            params=[],
            varout_params=set(),
            local_vars=["v0", "v1"],
            ref_box_vars=set(),
            used_regs=set(),
            blocks={
                0x00: BasicBlock(
                    0x00,
                    0x10,
                    0,
                    [
                        EvalCallStmt(CallExpr(kind="func", target="Before", args=())),
                        AssignStmt("v0", self._int_lit(1)),
                        AssignStmt("v1", self._int_lit(2)),
                        EvalCallStmt(CallExpr(kind="func", target="After", args=(VarExpr("v0"), VarExpr("v1")))),
                        ReturnStmt(None),
                    ],
                    [],
                    [],
                )
            },
            block_order=[0x00],
            entry_pc=0x00,
        )
        self.assertEqual(
            "\n".join(generate_lua_function(fn_mid)),
            "function MidLocal()\n    Before()\n\n    local v0 = 1\n    local v1 = 2\n\n    After(v0, v1)\nend",
        )

        fn_only = IrFunction(
            scp=self._dummy_scp_fn("OnlyLocal"),
            params=[],
            varout_params=set(),
            local_vars=["v0"],
            ref_box_vars=set(),
            used_regs=set(),
            blocks={
                0x00: BasicBlock(
                    0x00,
                    0x10,
                    0,
                    [
                        AssignStmt("v0", self._int_lit(1)),
                        ReturnStmt(None),
                    ],
                    [],
                    [],
                )
            },
            block_order=[0x00],
            entry_pc=0x00,
        )
        self.assertEqual(
            "\n".join(generate_lua_function(fn_only)),
            "function OnlyLocal()\n    local v0 = 1\nend",
        )


class TestLua54Validator(unittest.TestCase):
    def test_rejects_goto_into_nested_block(self) -> None:
        bad = """
function f(x)
    if x == 1 then
        ::inner::
        return 1
    end
    goto inner
end
"""
        with self.assertRaises(LuaSyntaxError):
            check_lua54_source(bad, "bad_nested_goto.lua")

    def test_rejects_goto_into_local_scope(self) -> None:
        bad = """
function f()
    goto skip
    local x = 1
    ::skip::
    return x
end
"""
        with self.assertRaises(LuaSyntaxError):
            check_lua54_source(bad, "bad_local_goto.lua")

    def test_allows_goto_to_outer_scope_and_trailing_label(self) -> None:
        good = """
function f(x)
    local y = 0
    if x == 1 then
        goto done
    end
    y = 2
    ::done::
    return y
end
"""
        check_lua54_source(good, "good_goto.lua")

    def test_rejects_break_outside_loop(self) -> None:
        with self.assertRaises(LuaSyntaxError):
            check_lua54_source("function f() break end", "bad_break.lua")

    def test_rejects_stmt_after_return(self) -> None:
        with self.assertRaises(LuaSyntaxError):
            check_lua54_source("function f() return 1 local x = 2 end", "bad_return.lua")


class TestAll789DecompiledScriptsSyntax(unittest.TestCase):
    def test_all_exported_lua_files_valid_lua54(self) -> None:
        if not os.path.isdir(BATCH_OUT_DIR):
            self.skipTest(f"Batch output dir missing: {BATCH_OUT_DIR}")
        lua_files = sorted(glob.glob(os.path.join(BATCH_OUT_DIR, "**", "*.lua"), recursive=True))
        self.assertEqual(len(lua_files), 789, f"Expected 789 exported .lua files, found {len(lua_files)}")
        errors: List[str] = []
        for path in lua_files:
            try:
                with open(path, "r", encoding="utf-8") as fh:
                    check_lua54_source(fh.read(), os.path.relpath(path, BATCH_OUT_DIR))
            except Exception as exc:
                errors.append(f"{os.path.relpath(path, BATCH_OUT_DIR)}: {exc}")
                if len(errors) >= 10:
                    break
        self.assertEqual(errors, [], f"Lua 5.4 syntax/scope errors:\n" + "\n".join(errors))

    def test_all_exported_lua_files_pass_official_luac54(self) -> None:
        if not os.path.isdir(BATCH_OUT_DIR):
            self.skipTest(f"Batch output dir missing: {BATCH_OUT_DIR}")
        probe = check_with_luac_if_available(os.path.join(RUNTIME_DIR, "sora_runtime.lua"))
        if probe is None:
            self.skipTest("Official luac5.4 binary not installed")
        self.assertEqual(probe, "", f"sora_runtime.lua failed luac5.4: {probe}")
        for meta_path in sorted(glob.glob(os.path.join(RUNTIME_DIR, "meta", "*", "sora.meta.lua"))):
            meta_err = check_with_luac_if_available(meta_path)
            self.assertEqual(meta_err, "", f"{meta_path} failed luac5.4: {meta_err}")

        lua_files = sorted(glob.glob(os.path.join(BATCH_OUT_DIR, "**", "*.lua"), recursive=True))
        self.assertEqual(len(lua_files), 789)
        errors: List[str] = []
        for path in lua_files:
            err = check_with_luac_if_available(path)
            if err:
                errors.append(f"{os.path.relpath(path, BATCH_OUT_DIR)}: {err}")
                if len(errors) >= 10:
                    break
        self.assertEqual(errors, [], "Official luac5.4 errors:\n" + "\n".join(errors))

    def test_official_lua54_differential_high_risk_suite(self) -> None:
        if not os.path.isdir(BATCH_OUT_DIR) or not GAME_DIR or not os.path.isdir(GAME_DIR):
            self.skipTest("Game PAC or exported Lua dir missing")
        if check_with_luac_if_available(os.path.join(RUNTIME_DIR, "sora_runtime.lua")) is None:
            self.skipTest("Official lua5.4 binary not installed")
        funcs, runs, mismatches, _cats = run_differential_suite(
            game_dir=GAME_DIR,
            lua_dir=BATCH_OUT_DIR,
            breadth_per_file=1,
            verbose=False,
        )
        self.assertGreaterEqual(funcs, 1000)
        self.assertGreaterEqual(runs, 3000)
        self.assertEqual(mismatches, [], "Real lua5.4 differential mismatches:\n" + "\n".join(mismatches[:10]))


class TestTraceEquivalence(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.reg = CommandRegistry.load(REGISTRY_PATH)
        with open(os.path.join(RUNTIME_DIR, "sora_runtime.lua"), "r", encoding="utf-8") as fh:
            cls.runtime_src = fh.read()
        cls.dat_cache: Dict[str, Tuple[bytes, str]] = {}

    def _get_script(self, rel_dat: str) -> Tuple[bytes, str]:
        if rel_dat not in self.dat_cache:
            raw = _load_pac_bytes(rel_dat)
            if raw is None:
                self.skipTest(f"Game PAC not found for {rel_dat}")
            lua_src, _nfuncs, _folded = decompile_bytes(raw, rel_dat, self.reg)
            self.dat_cache[rel_dat] = (raw, lua_src)
        return self.dat_cache[rel_dat]

    def _run_both_and_compare(
        self,
        rel_dat: str,
        func_name: str,
        args: List[Any],
        mock_cmd: Callable[[int, int, List[Any], Callable[[int, Any], None]], Any],
        mock_call: Optional[Callable[[str, str, List[Any]], Any]] = None,
        mock_goto: Optional[Callable[[str, str, List[Any]], Any]] = None,
        label: str = "",
    ) -> Tuple[Any, Any, List[TraceEvent]]:
        raw, lua_src = self._get_script(rel_dat)
        prog = parse_scp(raw, rel_dat)

        # 1. Run raw #scp bytecode in ScpVm
        def vm_cmd(vm: ScpVm, g: int, c: int, cargs: List[Any]) -> Any:
            return mock_cmd(g, c, cargs, vm.set_argument)

        def vm_call(_vm: ScpVm, s: str, f: str, cargs: List[Any]) -> Any:
            return mock_call(s, f, cargs) if mock_call else None

        def vm_goto(_vm: ScpVm, s: str, f: str, cargs: List[Any]) -> Any:
            return mock_goto(s, f, cargs) if mock_goto else None

        vm = ScpVm(prog, cmd_handler=vm_cmd, script_call_handler=vm_call, goto_script_handler=vm_goto)
        vm_ret = vm.call_function(func_name, list(args))

        # 2. Run sora_runtime.lua + decompiled .lua in LuaInterpreter
        interp = LuaInterpreter()
        sora_tbl = interp.exec_source(self.runtime_src, "sora_runtime.lua")
        interp.globals.set("sora", sora_tbl)
        lua_trace: List[TraceEvent] = []

        def lua_cmd_hook(group: int, cmd: int, *raw_args: Any) -> Any:
            cargs_list = list(raw_args)

            def set_arg(idx: int, val: Any) -> None:
                box = cargs_list[idx]
                if isinstance(box, LuaTable) and box.get("__sora_ref"):
                    box.set("v", val)

            # Record unwrapped values (for ref-boxes, record placeholder int 0? Wait:
            # in ScpVm, raw address int is recorded for ref slots; normalize ref slots below!)
            recorded = [
                "<ref>" if (isinstance(a, LuaTable) and a.get("__sora_ref")) else a
                for a in cargs_list
            ]
            lua_trace.append(TraceEvent("cmd", (group, cmd), tuple(recorded)))
            return mock_cmd(group, cmd, cargs_list, set_arg)

        def lua_call_hook(sname: str, fname: str, *cargs: Any) -> Any:
            lua_trace.append(TraceEvent("call_script", (sname, fname), tuple(cargs)))
            return mock_call(sname, fname, list(cargs)) if mock_call else None

        def lua_goto_hook(sname: str, fname: str, *cargs: Any) -> Any:
            lua_trace.append(TraceEvent("goto_script", (sname, fname), tuple(cargs)))
            return mock_goto(sname, fname, list(cargs)) if mock_goto else None

        sora_tbl.set("cmd", lua_cmd_hook)
        sora_tbl.set("call", lua_call_hook)
        sora_tbl.set("goto_script", lua_goto_hook)
        interp.exec_source(lua_src, rel_dat + ".lua")
        lua_ret = interp.call_global(func_name, list(args))

        # Compare side-effecting traces (excluding verified readonly queries which may short-circuit)
        eff_vm_trace = [
            ev for ev in vm.trace
            if not (ev.kind == "cmd" and self.reg.is_readonly(ev.target[0], ev.target[1]))
        ]
        eff_lua_trace = [
            ev for ev in lua_trace
            if not (ev.kind == "cmd" and self.reg.is_readonly(ev.target[0], ev.target[1]))
        ]

        # Normalize ref-slot args on VM trace wherever Lua trace passed a ref-box
        norm_vm_trace: List[TraceEvent] = []
        for idx, ev in enumerate(eff_vm_trace):
            if idx < len(eff_lua_trace) and ev.kind == "cmd" and eff_lua_trace[idx].kind == "cmd":
                new_args = tuple(
                    "<ref>" if (ai < len(eff_lua_trace[idx].args) and eff_lua_trace[idx].args[ai] == "<ref>") else av
                    for ai, av in enumerate(ev.args)
                )
                norm_vm_trace.append(TraceEvent(ev.kind, ev.target, new_args))
            else:
                norm_vm_trace.append(ev)

        _assert_traces_equal(self, norm_vm_trace, eff_lua_trace, label or f"{rel_dat}:{func_name}({args})")
        return vm_ret, lua_ret, eff_lua_trace

    def test_system_battle_trial_switch_ladder(self) -> None:
        for menu_choice in (0, 1, 2):
            def mock_cmd(g: int, c: int, _args: List[Any], _set_arg: Callable[[int, Any], None]) -> Any:
                if (g, c) == (15, 4):  # menu_wait
                    return menu_choice
                return 0

            _vm_r, _lua_r, trace = self._run_both_and_compare(
                "script_sc/scena/system.dat",
                "BattleTrial20241220",
                [],
                mock_cmd,
                label=f"BattleTrial20241220(choice={menu_choice})",
            )
            self.assertGreater(len(trace), 10)

    def test_system_brave_attack_rush_voice(self) -> None:
        for attacker in (0, 1):
            for partner in (1, 3, 4):
                if attacker == partner:
                    continue
                for rand_val in (0, 1):
                    def mock_cmd(g: int, c: int, _args: List[Any], _set_arg: Callable[[int, Any], None]) -> Any:
                        if (g, c) in ((0, 19), (0, 47)):  # rand
                            return rand_val
                        if (g, c) == (0, 0):  # flag
                            return 1
                        return 0

                    self._run_both_and_compare(
                        "script_sc/scena/system.dat",
                        "BraveAttackRushVoice",
                        [attacker, partner, 0.5],
                        mock_cmd,
                        label=f"BraveAttackRushVoice({attacker},{partner},r={rand_val})",
                    )

    def test_btlcom_targets_set_around_while_and_div(self) -> None:
        for remain_init in (0, 1, 3):
            state = {"rem": remain_init}

            def make_mock() -> Callable[[int, int, List[Any], Callable[[int, Any], None]], Any]:
                rem = remain_init

                def mock_cmd(g: int, c: int, args: List[Any], _set_arg: Callable[[int, Any], None]) -> Any:
                    nonlocal rem
                    if (g, c) == (13, 3):  # btl_get_remain_target
                        return rem
                    if (g, c) == (13, 2):  # btl_next_target
                        rem = max(0, rem - 1)
                        return 0
                    if (g, c) in ((0, 20), (0, 48)):  # math_sin
                        return math.sin(float(args[0]))
                    if (g, c) in ((0, 21), (0, 49)):  # math_cos
                        return math.cos(float(args[0]))
                    return 0

                return mock_cmd

            # Run both with fresh identical state closures
            raw, lua_src = self._get_script("script_sc/ani/btlcom.dat")
            prog = parse_scp(raw, "script_sc/ani/btlcom.dat")
            m_vm = make_mock()
            vm = ScpVm(prog, cmd_handler=lambda v, g, c, a: m_vm(g, c, a, v.set_argument))
            vm.call_function("TargetsSetAround", [0, 4, 1.5, 0.0, -2.5])

            m_lua = make_mock()
            interp = LuaInterpreter()
            sora_tbl = interp.exec_source(self.runtime_src, "sora_runtime.lua")
            interp.globals.set("sora", sora_tbl)
            lua_trace: List[TraceEvent] = []

            def lua_cmd(g: int, c: int, *raw_args: Any) -> Any:
                lua_trace.append(TraceEvent("cmd", (g, c), tuple(raw_args)))
                return m_lua(g, c, list(raw_args), lambda _i, _v: None)

            sora_tbl.set("cmd", lua_cmd)
            interp.exec_source(lua_src, "btlcom.lua")
            interp.call_global("TargetsSetAround", [0, 4, 1.5, 0.0, -2.5])
            _assert_traces_equal(self, vm.trace, lua_trace, f"TargetsSetAround(rem={remain_init})")

    def test_btlcom_varout_set_argument_writeback(self) -> None:
        """AniBtlConditionDeath calls chr_get_joint_pos (SetArgument on args 2,3,4) then passes written values to effect.attach_chr."""
        def mock_cmd(g: int, c: int, _args: List[Any], set_arg: Callable[[int, Any], None]) -> Any:
            if (g, c) == (1, 145):  # chr_get_joint_pos
                set_arg(2, 12.5)
                set_arg(3, -3.25)
                set_arg(4, 7.75)
                return 0
            return 0

        _vm_r, _lua_r, trace = self._run_both_and_compare(
            "script_sc/ani/btlcom.dat",
            "AniBtlConditionDeath",
            [65534, 1],
            mock_cmd,
            label="AniBtlConditionDeath(varout)",
        )
        # Confirm attach_chr (group 14, cmd 7) actually received the written-back coordinates 12.5, -3.25, 7.75
        attach_events = [ev for ev in trace if ev.kind == "cmd" and ev.target == (14, 7)]
        self.assertEqual(len(attach_events), 1)
        self.assertAlmostEqual(attach_events[0].args[3], 12.5, places=4)
        self.assertAlmostEqual(attach_events[0].args[4], -3.25, places=4)
        self.assertAlmostEqual(attach_events[0].args[5], 7.75, places=4)

    def test_btlcom_varout_user_function_sort_full_burst(self) -> None:
        """AniBtlBraveAttackFullBurst calls user-defined varout SortFullBurstChr (while + break + 4 ref-boxes)."""
        for rand_val in (0, 1):
            def mock_cmd(g: int, c: int, _args: List[Any], _set_arg: Callable[[int, Any], None]) -> Any:
                if (g, c) in ((0, 19), (0, 47)):  # rand
                    return rand_val
                return 0

            _vm_r, _lua_r, trace = self._run_both_and_compare(
                "script_sc/ani/btlcom.dat",
                "AniBtlBraveAttackFullBurst",
                [2, 0, 1, 3],
                mock_cmd,
                label=f"AniBtlBraveAttackFullBurst(r={rand_val})",
            )
            self.assertGreater(len(trace), 10)

    def test_btlcom_ani_big_mons_dead_effect(self) -> None:
        for info11 in (1, 2):
            def mock_cmd(g: int, c: int, args: List[Any], _set_arg: Callable[[int, Any], None]) -> Any:
                if (g, c) == (1, 30):  # chr_info
                    if len(args) >= 2 and args[1] == 11:
                        return info11
                    if len(args) >= 2 and args[1] == 4:
                        return 8
                    return 0
                if (g, c) == (13, 0):  # btl_is_battle
                    return 1
                if (g, c) in ((0, 19), (0, 47)):
                    return 0.5
                return 0

            self._run_both_and_compare(
                "script_sc/ani/btlcom.dat",
                "AniBigMonsDeadEffect",
                [0.25],  # exercises 7 default args!
                mock_cmd,
                label=f"AniBigMonsDeadEffect(info11={info11})",
            )

    def test_mon9994_goto_script_and_r1(self) -> None:
        """AniBtlKnockDown & AniFieldAttack exercise GotoScript, globals, default args, and register r1."""
        def mock_cmd(_g: int, _c: int, _args: List[Any], _set_arg: Callable[[int, Any], None]) -> Any:
            return 0

        _vm_r, _lua_r, trace1 = self._run_both_and_compare(
            "script_sc/ani/mon9994.dat",
            "AniBtlKnockDown",
            [],
            mock_cmd,
            label="mon9994:AniBtlKnockDown",
        )
        self.assertEqual(trace1[-1].kind, "goto_script")
        self.assertEqual(trace1[-1].target, ("", "AniBtlKnockDownLoop"))

        _vm_r2, _lua_r2, trace2 = self._run_both_and_compare(
            "script_sc/ani/mon9994.dat",
            "AniFieldAttack",
            [0.2, 1.0, 64],
            mock_cmd,
            label="mon9994:AniFieldAttack(r1+goto_script)",
        )
        self.assertEqual(trace2[-1].kind, "goto_script")
        self.assertEqual(trace2[-1].target, ("", "AniWait"))
        self.assertAlmostEqual(trace2[-1].args[0], 0.2, places=4)

    def test_bool_readability_and_side_effect_guards(self) -> None:
        """Verify bool queries emit bare conditions, wrap value contexts in b2i, and never short-circuit btl.check_hit."""
        _, sys_lua = self._get_script("script_sc/scena/system.dat")
        self.assertNotIn("sora.truthy(", sys_lua)
        self.assertNotIn("sora.is_true(sora.sys.flag(", sys_lua)
        self.assertIn("if sora.sys.flag(", sys_lua)

        _, door_lua = self._get_script("script_sc/obj/door.dat")
        self.assertNotIn("sora.lor(", door_lua)
        self.assertIn("sora.map.obj_check_asset_name(", door_lua)

        # Ensure btl.check_hit is never short-circuited on RHS of `and`/`or` in btlcom.dat
        _, btl_lua = self._get_script("script_sc/ani/btlcom.dat")
        self.assertNotIn("sora.truthy(", btl_lua)
        self.assertNotRegex(btl_lua, r"\b(?:and|or)\s+sora\.btl\.check_hit\(")
        # Mid-block inline local declaration is separated by blank lines before and after
        self.assertIn(
            "    AniBtlPauseFilterOff(0.2)\n\n    local v0 = 1\n\n    sora.camera.reset_fit_charas(",
            btl_lua,
        )


if __name__ == "__main__":
    unittest.main()
