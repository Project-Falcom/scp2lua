"""Authoritative 28-group command registry built from verified #scp .dat wrappers."""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass, field
import json
import os
import re
from typing import Any, Dict, List, Optional, Tuple

from .pac_reader import iter_pac_entries
from .scp_parser import (
    Opcode,
    ScpFunction,
    ScpProgram,
    TaggedValue,
    ValueType,
    parse_scp,
)

# Command group IDs (0..27)
COMMAND_GROUPS: Dict[int, str] = {
    0: "sys",
    1: "chr",
    2: "camera",
    3: "event",
    4: "fade",
    5: "mes",
    6: "sound",
    7: "pad",
    8: "movie",
    9: "trophy",
    10: "debug",
    11: "map",
    12: "party",
    13: "btl",
    14: "effect",
    15: "menu",
    16: "item",
    17: "savedata",
    18: "portrait",
    19: "screen",
    20: "avoice",
    21: "mapjump",
    22: "ui",
    23: "quest",
    24: "chrstatus",
    25: "shop",
    26: "minigame",
    27: "game",
}

# Command index capacities per group (0..27)
GROUP_CAPACITIES: Dict[int, int] = {
    0: 68,
    1: 223,
    2: 48,
    3: 52,
    4: 3,
    5: 19,
    6: 45,
    7: 1,
    8: 3,
    9: 1,
    10: 18,
    11: 102,
    12: 26,
    13: 132,
    14: 37,
    15: 24,
    16: 36,
    17: 6,
    18: 14,
    19: 29,
    20: 6,
    21: 18,
    22: 42,
    23: 18,
    24: 25,
    25: 10,
    26: 2,
    27: 16,
}

# Special script character ID constants
CHARA_CONSTANTS: List[Tuple[str, int, str]] = [
    ("OWNER", 0xFFFE, "当前脚本所属角色 (65534)"),
    ("PLAYER", 0xFFFD, "当前操作玩家角色 (65533)"),
    ("NONE", 0xFFFF, "全局/无指定角色 (65535)"),
    ("ALL", 0xFFFC, "全部角色 (65532)"),
    ("ALL_FLAGGED", 0xFFF9, "带标记的全部角色 (65529)"),
    ("PARTY_0", 0xFDE8, "当前队伍第 0 号成员 (65000)"),
    ("PARTY_1", 0xFDE9, "当前队伍第 1 号成员 (65001)"),
    ("PARTY_2", 0xFDEA, "当前队伍第 2 号成员 (65002)"),
    ("PARTY_3", 0xFDEB, "当前队伍第 3 号成员 (65003)"),
    ("FOLLOWER_0", 0xFE1A, "同行者第 0 号 (65050)"),
    ("FOLLOWER_1", 0xFE1B, "同行者第 1 号 (65051)"),
    ("FOLLOWER_2", 0xFE1C, "同行者第 2 号 (65052)"),
    ("ACTIVE_PARTY_0", 0xFE1D, "前排参战第 0 号 (65053)"),
    ("ACTIVE_PARTY_1", 0xFE1E, "前排参战第 1 号 (65054)"),
    ("BATTLE_ACTING", 0xFFE0, "战斗当前行动角色 (65504)"),
    ("BATTLE_PARTY", 0xFFE1, "战斗我方全体 (65505)"),
    ("BATTLE_TARGETS", 0xFFE2, "战斗当前目标列表 (65506)"),
    ("BATTLE_TARGET", 0xFFE3, "战斗当前主目标 (65507)"),
    ("BATTLE_NEAREST", 0xFFE4, "战斗最近目标角色 (65508)"),
    ("BATTLE_ACTIVE", 0xFFEA, "战斗当前回合角色 (65514)"),
    ("BATTLE_ACTION_TARGETS", 0xFFEB, "战斗动作目标列表 (65515)"),
    ("BATTLE_ACTION_TARGET", 0xFFEC, "战斗当前动作目标 (65516)"),
    ("BATTLE_CURRENT", 0xFFED, "战斗当前角色 (65517)"),
    ("BATTLE_TURN", 0xFFEE, "战斗回合角色 (65518)"),
]

CHARA_ID_TO_NAME: Dict[int, str] = {val: name for name, val, _doc in CHARA_CONSTANTS}

GROUP_NAME_TO_ID: Dict[str, int] = {name: gid for gid, name in COMMAND_GROUPS.items()}

# Prefixes to strip when forming method name under sora.<group>.<method>
GROUP_STRIP_PREFIXES: Dict[str, Tuple[str, ...]] = {
    "sys": ("sys_",),
    "chr": ("chr_",),
    "camera": ("camera_", "cam_"),
    "event": ("event_",),
    "fade": (),  # keep fade_in / fade_out etc.
    "mes": ("mes_",),
    "sound": ("sound_",),
    "pad": ("pad_",),
    "movie": ("movie_",),
    "trophy": ("trophy_",),
    "debug": ("debug_",),
    "map": ("map_",),
    "party": ("party_",),
    "btl": ("btl_",),
    "effect": ("effect_",),
    "menu": ("menu_",),
    "item": ("item_",),
    "savedata": ("savedata_",),
    "portrait": ("portrait_",),
    "screen": ("screen_",),
    "avoice": ("avoice_",),
    "mapjump": ("mapjump_",),
    "ui": ("ui_",),
    "quest": ("quest_",),
    "chrstatus": ("chr_status_", "chrstatus_"),
    "shop": ("shop_",),
    "minigame": ("minigame_",),
    "game": ("game_",),
}

# Prefixes that definitely belong to another group (guards against stale misaligned wrappers in old .dat files)
FOREIGN_PREFIX_OWNER: Dict[str, int] = {
    "chr_status_": 24,
    "chr_": 1,
    "camera_": 2,
    "event_": 3,
    "fade_": 4,
    "mes_": 5,
    "sound_": 6,
    "pad_": 7,
    "movie_": 8,
    "trophy_": 9,
    "mapjump_": 21,
    "map_": 11,
    "party_": 12,
    "btl_": 13,
    "effect_": 14,
    "menu_": 15,
    "item_": 16,
    "savedata_": 17,
    "portrait_": 18,
    "screen_": 19,
    "avoice_": 20,
    "ui_": 22,
    "quest_": 23,
    "shop_": 25,
    "minigame_": 26,
    "game_": 27,
}

LUA_KEYWORDS = {
    "and", "break", "do", "else", "elseif", "end", "false", "for", "function",
    "goto", "if", "in", "local", "nil", "not", "or", "repeat", "return",
    "then", "true", "until", "while",
}

# Verified inline / variadic commands that have no thin keepName==1 wrapper
INLINE_CANONICAL_NAMES: Dict[Tuple[int, int], Tuple[str, str]] = {
    (0, 3): ("call_thread", "在指定线程槽启动脚本函数（变参）"),
    (0, 10): ("printf", "脚本格式化日志输出（变参）"),
    (1, 47): ("play_anime", "播放角色动画片段（变参）"),
    (1, 208): ("set_node_anim_var", "设置角色节点动画参数（变参）"),
    (5, 0): ("message", "显示对话框消息（变参文本片段）"),
    (5, 6): ("popup", "显示头顶气泡消息（变参文本片段）"),
    (5, 8): ("talk", "显示角色对话消息（变参文本片段）"),
    (6, 34): ("play_voice_ext", "播放扩展语音（变参）"),
    (6, 35): ("play_voice_cond", "按条件播放语音（变参）"),
    (11, 20): ("play_obj_anime", "播放地图物体动画（变参）"),
    (13, 33): ("ai_skill", "登记战斗 AI 专有技能项（变参）"),
    (23, 9): ("open_report", "打开任务报告界面"),
}

# Verified command semantics: (group, command) -> (return_type, is_readonly)
#   return_type: "bool" (strictly 0/1 -> Lua boolean wrapper), "int" (strictly integer -> ~= 0),
#                or "any" (mixed/unverified -> keep sora.is_true)
#   is_readonly: True iff verified zero side effects (safe to short-circuit & keep un-flushed)
COMMAND_SEMANTICS: Dict[Tuple[int, int], Tuple[str, bool]] = {
    # ("bool", True): strict {0, 1} queries with zero side effects
    (0, 0): ("bool", True),      # sora.sys.flag
    (0, 37): ("bool", True),     # thread running query
    (0, 65): ("bool", True),     # thread running query (alias)
    (1, 43): ("bool", True),     # sora.chr.is_play_animeclip
    (1, 48): ("bool", True),     # sora.chr.is_play_ani
    (1, 109): ("bool", True),    # sora.chr.check_asset_name
    (1, 110): ("bool", True),    # sora.chr.check_status_id
    (1, 150): ("bool", True),    # sora.chr.has_ani_function
    (1, 151): ("bool", True),    # sora.chr.is_exist
    (1, 175): ("bool", True),    # sora.chr.is_node_exist
    (1, 191): ("bool", True),    # sora.chr.has_animeclip
    (3, 49): ("bool", True),     # sora.event.is_seamless_end
    (6, 44): ("bool", True),     # sora.sound.is_play_voice
    (11, 19): ("bool", True),    # sora.map.obj_check_asset_name
    (12, 5): ("bool", True),     # sora.party.is_join
    (12, 10): ("bool", True),    # sora.party.is_attacker
    (12, 11): ("bool", True),    # sora.party.is_leader
    (13, 6): ("bool", True),     # sora.btl.is_target
    (13, 29): ("bool", True),    # sora.btl.is_battle
    (13, 69): ("bool", True),    # sora.btl.chr_is_hostile
    (13, 70): ("bool", True),    # sora.btl.chr_is_need_weak_motion
    (13, 88): ("bool", True),    # sora.btl.check_flag
    (13, 91): ("bool", True),    # sora.btl.skip_is_running
    (14, 23): ("bool", True),    # sora.effect.is_play
    (15, 17): ("bool", True),    # sora.menu.is_canceled
    (20, 4): ("bool", True),     # sora.avoice.is_play
    # ("int", True): strict integer queries with zero side effects
    (1, 31): ("int", True),      # sora.chr.check_flag (state bitmask)
    (11, 8): ("int", True),      # sora.map.get_map_place_id
    (11, 9): ("int", True),      # sora.map.get_current_place_id
    (13, 4): ("int", True),      # sora.btl.get_remain_target
    (13, 56): ("int", True),     # sora.btl.check_condition
    # ("int", False): strict integer return WITH side effects (never short-circuit)
    (13, 14): ("int", False),    # sora.btl.check_hit (rolls hit check & mutates hit cache)
    # ("any", True): read-only queries returning mixed int/float/string (keep sora.is_true)
    (0, 12): ("any", True),      # sora.sys.global_work
    (0, 40): ("any", True),      # sora.sys.global_work (alias)
    (0, 35): ("any", True),      # sora.sys.info_35 (int or float)
    (0, 63): ("any", True),      # sora.sys.info (int or float)
    (1, 30): ("any", True),      # sora.chr.info (int or float)
}


@dataclass(frozen=True)
class ArgSlotSpec:
    kind: str  # "param", "int", "float", "string"
    value: Any  # param index (int) or literal value

    def to_dict(self) -> Dict[str, Any]:
        return {"kind": self.kind, "value": self.value}

    @staticmethod
    def from_dict(d: Dict[str, Any]) -> "ArgSlotSpec":
        return ArgSlotSpec(kind=d["kind"], value=d["value"])


@dataclass
class CommandEntry:
    group: int
    group_name: str
    command: int
    method: str
    full_name: str  # "sora.<group>.<method>"
    wrapper_name: str
    is_variadic: bool = False
    is_alias: bool = False
    param_count: int = 0
    defaults: List[Dict[str, Any]] = field(default_factory=list)
    varout_params: List[int] = field(default_factory=list)
    # Maps each CMD argument index (0..cmd_argc-1) to caller param or fixed constant
    arg_map: List[ArgSlotSpec] = field(default_factory=list)
    doc: str = ""
    return_type: str = "any"  # "bool" | "int" | "any"
    is_readonly: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "group": self.group,
            "group_name": self.group_name,
            "command": self.command,
            "method": self.method,
            "full_name": self.full_name,
            "wrapper_name": self.wrapper_name,
            "is_variadic": self.is_variadic,
            "is_alias": self.is_alias,
            "param_count": self.param_count,
            "defaults": self.defaults,
            "varout_params": self.varout_params,
            "arg_map": [a.to_dict() for a in self.arg_map],
            "doc": self.doc,
            "return_type": self.return_type,
            "is_readonly": self.is_readonly,
        }

    @staticmethod
    def from_dict(d: Dict[str, Any]) -> "CommandEntry":
        return CommandEntry(
            group=d["group"],
            group_name=d["group_name"],
            command=d["command"],
            method=d["method"],
            full_name=d["full_name"],
            wrapper_name=d["wrapper_name"],
            is_variadic=d.get("is_variadic", False),
            is_alias=d.get("is_alias", False),
            param_count=d.get("param_count", 0),
            defaults=d.get("defaults", []),
            varout_params=d.get("varout_params", []),
            arg_map=[ArgSlotSpec.from_dict(x) for x in d.get("arg_map", [])],
            doc=d.get("doc", ""),
            return_type=d.get("return_type", "any"),
            is_readonly=bool(d.get("is_readonly", False)),
        )


def _camel_to_snake(name: str) -> str:
    s = re.sub(r"^Scp[A-Z][a-z0-9]*?", "", name)
    if not s:
        s = name
    s = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1_\2", s)
    s = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", s)
    return s.lower().strip("_")


def _clean_method_name(group_name: str, raw_name: str) -> str:
    name = raw_name
    lo = name.lower()
    for pfx in GROUP_STRIP_PREFIXES.get(group_name, ()):
        if lo.startswith(pfx) and len(name) > len(pfx):
            name = name[len(pfx):]
            break
    # Keep lowercase snake_case if original was lowercase; preserve intentional casing otherwise
    if name in LUA_KEYWORDS:
        name = name + "_"
    if not re.match(r"^[A-Za-z_][A-Za-z0-9_]*$", name):
        name = "cmd_" + re.sub(r"[^A-Za-z0-9_]", "_", name)
    return name


def _is_foreign_wrapper(group: int, wrapper_name: str) -> bool:
    lo = wrapper_name.lower()
    for pfx, owner in FOREIGN_PREFIX_OWNER.items():
        if lo.startswith(pfx):
            return owner != group
    return False


def _tagged_to_json(tv: TaggedValue) -> Dict[str, Any]:
    if tv.kind == ValueType.INT:
        return {"kind": "int", "value": tv.int_val}
    if tv.kind == ValueType.FLOAT:
        return {"kind": "float", "value": tv.float_val, "raw": tv.raw}
    if tv.kind == ValueType.STRING:
        return {"kind": "string", "value": tv.str_val}
    return {"kind": "raw", "value": tv.raw}


def analyze_thin_wrapper(fn: ScpFunction) -> Optional[Tuple[int, int, int, List[ArgSlotSpec]]]:
    """If fn is a strict keepName==1 single-CMD wrapper, return (g, c, cmd_argc, arg_map).

    arg_map[i] describes CMD argument i (0-based, matching Thread::Argument(i)),
    where arg_map[0] is the top-of-stack argument at CMD execution time.
    """
    if not fn.keep_name:
        return None
    allowed = {
        Opcode.PUSH_IMMEDIATE,
        Opcode.POP,
        Opcode.PUSH_LOCAL,
        Opcode.PUSH_ADDRESS,
        Opcode.RETURN,
        Opcode.COMMAND,
        Opcode.LINE,
        Opcode.POP_VALUES,
        Opcode.PUSH_REGISTER,
        Opcode.STORE_REGISTER,
    }
    cmd_insns = [ins for ins in fn.instructions if ins.opcode == Opcode.COMMAND]
    if len(cmd_insns) != 1:
        return None
    if any(ins.opcode not in allowed for ins in fn.instructions):
        return None

    # Simulate exact stack depth & symbolic items from function entry
    sp = fn.param_count * 4
    # Initial stack slots 0..param_count-1: note in #scp caller pushes arg[N-1]..arg[0]
    # so at entry: stack[sp - 4] = arg[0], stack[sp - 8] = arg[1], ..., stack[0] = arg[N-1]
    stack: List[ArgSlotSpec] = [ArgSlotSpec("param", fn.param_count - 1 - i) for i in range(fn.param_count)]
    cmd_args: Optional[List[ArgSlotSpec]] = None
    cmd_g = cmd_c = cmd_argc = 0

    for ins in fn.instructions:
        op = ins.opcode
        if op == Opcode.LINE:
            continue
        if op == Opcode.PUSH_IMMEDIATE:
            tv = ins.value
            assert tv is not None
            if tv.kind == ValueType.INT:
                stack.append(ArgSlotSpec("int", tv.int_val))
            elif tv.kind == ValueType.FLOAT:
                stack.append(ArgSlotSpec("float", tv.float_val))
            elif tv.kind == ValueType.STRING:
                stack.append(ArgSlotSpec("string", tv.str_val))
            elif tv.kind == ValueType.RAW and tv.raw == 0:
                # Void return sentinel pushed right before STORE_REGISTER 0
                stack.append(ArgSlotSpec("void", 0))
            else:
                return None
            sp += 4
        elif op == Opcode.PUSH_LOCAL:
            addr = sp + ins.operand
            if addr < 0 or (addr % 4) != 0 or (addr // 4) >= len(stack):
                return None
            stack.append(stack[addr // 4])
            sp += 4
        elif op == Opcode.PUSH_ADDRESS:
            # Passing a parameter/local address to a SetArgument command
            addr = sp + ins.operand
            if addr < 0 or (addr % 4) != 0 or (addr // 4) >= len(stack):
                return None
            base = stack[addr // 4]
            if base.kind != "param":
                return None
            stack.append(ArgSlotSpec("param", base.value))
            sp += 4
        elif op == Opcode.COMMAND:
            cmd_g, cmd_c, cmd_argc = ins.group, ins.command, ins.argc
            if len(stack) < cmd_argc:
                return None
            # Thread::Argument(i) reads stack[sp - 4*(i+1)], so i=0 is top of stack
            cmd_args = [stack[len(stack) - 1 - i] for i in range(cmd_argc)]
            if any(a.kind == "void" for a in cmd_args):
                return None
        elif op == Opcode.POP:
            if (ins.operand % 4) != 0:
                return None
            cnt = ins.operand // 4
            if cnt > len(stack):
                return None
            del stack[len(stack) - cnt:]
            sp -= ins.operand
        elif op == Opcode.POP_VALUES:
            cnt = ins.operand
            if cnt > len(stack):
                return None
            del stack[len(stack) - cnt:]
            sp -= cnt * 4
        elif op == Opcode.PUSH_REGISTER:
            if ins.operand != 0:
                return None
            stack.append(ArgSlotSpec("int", 0))
            sp += 4
        elif op == Opcode.STORE_REGISTER:
            if ins.operand != 0 or not stack:
                return None
            stack.pop()
            sp -= 4
        elif op == Opcode.RETURN:
            break

    if cmd_args is None:
        return None
    return (cmd_g, cmd_c, cmd_argc, cmd_args)


def _load_optional_docs(docs_json: Optional[str]) -> Dict[Tuple[int, int], Tuple[str, str]]:
    """Optionally load external command docs JSON: {"group:cmd": {"method": "...", "doc": "..."}}."""
    if not docs_json or not os.path.isfile(docs_json):
        return {}
    with open(docs_json, "r", encoding="utf-8") as fh:
        raw = json.load(fh)
    out: Dict[Tuple[int, int], Tuple[str, str]] = {}
    if isinstance(raw, dict):
        for key, val in raw.items():
            if ":" not in key:
                continue
            gs, cs = key.split(":", 1)
            if gs.isdigit() and cs.isdigit():
                if isinstance(val, str):
                    out[(int(gs), int(cs))] = ("", val)
                elif isinstance(val, dict):
                    out[(int(gs), int(cs))] = (str(val.get("method", "")), str(val.get("doc", "")))
    return out


class CommandRegistry:
    """Lookup table for canonical sora.<group>.<method> commands and specialized aliases."""

    def __init__(self, capacities: Dict[int, int], entries: List[CommandEntry]) -> None:
        self.capacities = capacities
        self.entries = entries
        self.by_full_name: Dict[str, CommandEntry] = {e.full_name: e for e in entries}
        # Lookup by exact (group, cmd, arg_map_signature) for thin wrapper folding
        self.by_wrapper_sig: Dict[Tuple[int, int, Tuple[Tuple[str, Any], ...]], CommandEntry] = {}
        # Lookup by (group, cmd) for direct inline CMD instructions
        self.by_gc_inline: Dict[Tuple[int, int], CommandEntry] = {}
        self._gc_semantics: Dict[Tuple[int, int], Tuple[str, bool]] = {}
        for e in entries:
            if not e.is_variadic:
                sig = (e.group, e.command, tuple((a.kind, a.value) for a in e.arg_map))
                self.by_wrapper_sig.setdefault(sig, e)
            if not e.is_alias:
                self.by_gc_inline.setdefault((e.group, e.command), e)
            if (e.group, e.command) not in self._gc_semantics:
                self._gc_semantics[(e.group, e.command)] = (e.return_type, e.is_readonly)

    def get_return_type(self, group: int, command: int) -> str:
        sem = self._gc_semantics.get((group, command))
        return sem[0] if sem is not None else COMMAND_SEMANTICS.get((group, command), ("any", False))[0]

    def is_readonly(self, group: int, command: int) -> bool:
        sem = self._gc_semantics.get((group, command))
        return sem[1] if sem is not None else COMMAND_SEMANTICS.get((group, command), ("any", False))[1]

    def lookup_wrapper(
        self, group: int, command: int, arg_map: List[ArgSlotSpec]
    ) -> Optional[CommandEntry]:
        sig = (group, command, tuple((a.kind, a.value) for a in arg_map))
        return self.by_wrapper_sig.get(sig)

    def lookup_inline(self, group: int, command: int) -> Optional[CommandEntry]:
        return self.by_gc_inline.get((group, command))

    def save(self, path: str) -> None:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        payload = {
            "version": 1,
            "groups": {str(k): v for k, v in COMMAND_GROUPS.items()},
            "capacities": {str(k): v for k, v in sorted(self.capacities.items())},
            "commands": [e.to_dict() for e in self.entries],
        }
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(payload, fh, ensure_ascii=False, indent=2)
            fh.write("\n")

    @staticmethod
    def load(path: str) -> "CommandRegistry":
        with open(path, "r", encoding="utf-8") as fh:
            payload = json.load(fh)
        caps = {int(k): int(v) for k, v in payload["capacities"].items()}
        entries = [CommandEntry.from_dict(d) for d in payload["commands"]]
        return CommandRegistry(caps, entries)


def build_registry(
    game_dir: Optional[str] = None,
    dat_dir: Optional[str] = None,
    docs_json: Optional[str] = None,
) -> CommandRegistry:
    """Build CommandRegistry purely from #scp .dat wrappers (plus optional external docs JSON)."""
    capacities = dict(GROUP_CAPACITIES)
    ext_docs = _load_optional_docs(docs_json)

    # Collect thin wrapper observations across all .dat sources
    # Key: (g, c, sig_tuple) -> Counter of wrapper_name, and representative metadata
    obs_names: Dict[Tuple[int, int, Tuple[Tuple[str, Any], ...]], Counter] = defaultdict(Counter)
    obs_meta: Dict[Tuple[int, int, Tuple[Tuple[str, Any], ...]], Tuple[int, List[Dict[str, Any]], List[int], List[ArgSlotSpec]]] = {}

    def process_dat(raw: bytes, label: str) -> None:
        if len(raw) < 20 or raw[:4] != b"#scp":
            return
        prog = parse_scp(raw, label)
        for fn in prog.functions:
            res = analyze_thin_wrapper(fn)
            if res is None:
                continue
            g, c, _argc, arg_map = res
            if g not in COMMAND_GROUPS or c >= capacities.get(g, 256):
                continue
            if _is_foreign_wrapper(g, fn.name):
                continue
            sig = tuple((a.kind, a.value) for a in arg_map)
            key = (g, c, sig)
            obs_names[key][fn.name] += 1
            if key not in obs_meta:
                defs = [_tagged_to_json(d) for d in fn.defaults]
                obs_meta[key] = (fn.param_count, defs, list(fn.varout_params), arg_map)

    if dat_dir and os.path.isdir(dat_dir):
        for dp, _, fns in os.walk(dat_dir):
            for fn in sorted(fns):
                if fn.endswith(".dat"):
                    p = os.path.join(dp, fn)
                    with open(p, "rb") as fh:
                        process_dat(fh.read(), os.path.relpath(p, dat_dir))
    elif game_dir and os.path.isdir(game_dir):
        for rel_name, raw in iter_pac_entries(game_dir, prefix="script_sc/", suffix=".dat"):
            process_dat(raw, rel_name)

    entries: List[CommandEntry] = []
    used_method_names: Dict[int, set] = defaultdict(set)
    covered_gc: set = set()

    # Group observations by (g, c)
    by_gc: Dict[Tuple[int, int], List[Tuple[Tuple[Tuple[str, Any], ...], str, int]]] = defaultdict(list)
    for (g, c, sig), cnt in obs_names.items():
        top_name, freq = cnt.most_common(1)[0]
        by_gc[(g, c)].append((sig, top_name, freq))

    # Order (g, c) groups by highest observed frequency first so canonical aliases (e.g., sys 47 vs 19) get clean names
    gc_order = sorted(
        by_gc.items(),
        key=lambda kv: (-max(freq for _, _, freq in kv[1]), kv[0][0], kv[0][1]),
    )

    for (g, c), items in gc_order:
        gname = COMMAND_GROUPS[g]
        _ext_method, doc = ext_docs.get((g, c), ("", ""))
        # Pure pass-throughs first, then highest frequency
        def sort_key(it: Tuple[Tuple[Tuple[str, Any], ...], str, int]) -> Tuple[int, int, str]:
            sig, wname, freq = it
            pure = all(k == "param" for k, _ in sig)
            return (0 if pure else 1, -freq, wname)

        items.sort(key=sort_key)
        for idx, (sig, wname, _freq) in enumerate(items):
            pcnt, defs, varouts, arg_map = obs_meta[(g, c, sig)]
            pure = all(k == "param" for k, _ in sig)
            # If multiple variants share (g,c), keep full distinct suffix/name
            method = _clean_method_name(gname, wname)
            if method in used_method_names[g]:
                cand = f"{method}_{c}"
                n = 2
                while cand in used_method_names[g]:
                    cand = f"{method}_{c}_{n}"
                    n += 1
                method = cand
            used_method_names[g].add(method)
            is_alias = (idx > 0) or (not pure)
            ret_type, readonly = COMMAND_SEMANTICS.get((g, c), ("any", False))
            entries.append(
                CommandEntry(
                    group=g,
                    group_name=gname,
                    command=c,
                    method=method,
                    full_name=f"sora.{gname}.{method}",
                    wrapper_name=wname,
                    is_variadic=False,
                    is_alias=is_alias,
                    param_count=pcnt,
                    defaults=defs,
                    varout_params=varouts,
                    arg_map=arg_map,
                    doc=doc,
                    return_type=ret_type,
                    is_readonly=readonly,
                )
            )
            if not is_alias:
                covered_gc.add((g, c))

    # Register verified inline variadic commands
    for (g, c), (method_name, fallback_doc) in sorted(INLINE_CANONICAL_NAMES.items()):
        if (g, c) in covered_gc:
            continue
        gname = COMMAND_GROUPS[g]
        _ext_method, doc = ext_docs.get((g, c), ("", ""))
        method = method_name
        if method in used_method_names[g]:
            method = f"{method}_{c}"
        used_method_names[g].add(method)
        ret_type, readonly = COMMAND_SEMANTICS.get((g, c), ("any", False))
        entries.append(
            CommandEntry(
                group=g,
                group_name=gname,
                command=c,
                method=method,
                full_name=f"sora.{gname}.{method}",
                wrapper_name=f"{gname}_{method}",
                is_variadic=True,
                is_alias=False,
                param_count=0,
                defaults=[],
                varout_params=[],
                arg_map=[],
                doc=doc or fallback_doc,
                return_type=ret_type,
                is_readonly=readonly,
            )
        )
        covered_gc.add((g, c))

    # Optionally register any extra commands provided via --docs-json
    for (g, c), (ext_method, doc) in sorted(ext_docs.items()):
        if (g, c) in covered_gc or g not in COMMAND_GROUPS or c >= capacities.get(g, 256):
            continue
        if not ext_method:
            continue
        gname = COMMAND_GROUPS[g]
        method = _clean_method_name(gname, _camel_to_snake(ext_method))
        if not method or method in used_method_names[g]:
            method = f"cmd_{c}"
        used_method_names[g].add(method)
        ret_type, readonly = COMMAND_SEMANTICS.get((g, c), ("any", False))
        entries.append(
            CommandEntry(
                group=g,
                group_name=gname,
                command=c,
                method=method,
                full_name=f"sora.{gname}.{method}",
                wrapper_name="",
                is_variadic=True,
                is_alias=False,
                param_count=0,
                defaults=[],
                varout_params=[],
                arg_map=[],
                doc=doc,
                return_type=ret_type,
                is_readonly=readonly,
            )
        )

    entries.sort(key=lambda e: (e.group, e.command, 1 if e.is_alias else 0, e.method))
    return CommandRegistry(capacities, entries)
