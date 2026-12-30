#!/usr/bin/env python3
"""Assemble sora1st enums.json, signatures.json annotations, and i18n/{en,zh-CN}.json.

Reads games/sora1st/{commands,signatures}.json, applies curated enum bindings and
bilingual docs from meta_i18n/, validates 100% command/parameter/return coverage,
and writes updated enums.json, signatures.json, and i18n locale bundles.
"""

from __future__ import annotations

import importlib
import json
import os
import re
import sys
from typing import Any, Dict, List, Tuple

BUILDERS_DIR = os.path.dirname(os.path.abspath(__file__))
GAME_DIR = os.path.dirname(BUILDERS_DIR)
SCP2LUA_DIR = os.path.dirname(os.path.dirname(GAME_DIR))
SCP2LUA_PARENT = os.path.dirname(SCP2LUA_DIR)
SCP2LUA_PKG = os.path.basename(SCP2LUA_DIR)

if BUILDERS_DIR not in sys.path:
    sys.path.insert(0, BUILDERS_DIR)
if SCP2LUA_PARENT not in sys.path:
    sys.path.insert(0, SCP2LUA_PARENT)

from meta_i18n import batch_a, batch_b, batch_c, batch_d, batch_e
from meta_i18n.enums import (
    ENUMS,
    ITEM_COMMENT_PARAMS,
    PARAM_TABLE_ALIASES,
    VARIADIC_ENUMS,
    VARIADIC_TABLE_ALIASES,
    resolve_param_enum,
)

_command_registry = importlib.import_module(f"{SCP2LUA_PKG}.command_registry")
_game_profile = importlib.import_module(f"{SCP2LUA_PKG}.game_profile")
CommandRegistry = _command_registry.CommandRegistry
load_enums = _game_profile.load_enums
load_game_profile = _game_profile.load_game_profile
load_locales = _game_profile.load_locales
load_signatures = _game_profile.load_signatures
validate_game_data = _game_profile.validate_game_data

COMMANDS_PATH = os.path.join(GAME_DIR, "commands.json")
SIGS_PATH = os.path.join(GAME_DIR, "signatures.json")
ENUMS_PATH = os.path.join(GAME_DIR, "enums.json")
I18N_DIR = os.path.join(GAME_DIR, "i18n")


# ---------------------------------------------------------------------------
# Group, character constant, UI, and builtin localized descriptions
# ---------------------------------------------------------------------------

GROUP_DOCS: Dict[str, Tuple[str, str]] = {
    "sys": ("System flags, threads, timers, global work, and math commands", "系统 Flag、线程、Timer、GlobalWork 与数学命令"),
    "chr": ("Character transform, movement, animation, attachments, and visuals", "角色坐标、移动、动画、Attachment 与外观控制命令"),
    "camera": ("Camera target, eye, orbit, FOV, follow, and keyframe path commands", "相机 Target、Eye、距离、FOV、跟随与 Keyframe 路径命令"),
    "event": ("Event lifecycle, Maya cutscene player, and skip control commands", "事件流程、Maya 过场播放器与跳过控制命令"),
    "fade": ("Screen fade-in, fade-out, and fade wait commands", "画面 Fade 淡入、淡出与等待命令"),
    "mes": ("Dialogue window, speech bubble, subtitle, and text style commands", "主对话框、Popup 气泡、Subtitle 字幕与文本样式命令"),
    "sound": ("Sound effects (2D/3D), BGM, voice playback, and DSP mixer commands", "2D/3D SE、BGM、Voice 播放与 DSP 混音器命令"),
    "pad": ("Gamepad vibration commands", "手柄震动命令"),
    "movie": ("Cutscene video playback and synchronization commands", "过场视频播放与同步命令"),
    "trophy": ("Achievement / trophy unlock commands", "成就/奖杯解锁命令"),
    "debug": ("Debug annotation commands (no-op in release builds)", "Debug 注释命令（发行版为空操作）"),
    "map": ("Field map objects, chests, lighting, fog, weather, and collision commands", "地图物体、宝箱、光照、Fog、天气与碰撞命令"),
    "party": ("Party roster, leader, battle lineup, and formation commands", "队伍编成、队长、参战阵容与队列管理命令"),
    "btl": ("Battle flow, targets, hit detection, AI registration, and stage commands", "战斗流程、目标、命中判定、AI 登记与场地命令"),
    "effect": ("VFX spawning, transforms, attachments, trajectories, and color commands", "VFX 特效生成、变换、挂载、轨迹与色彩命令"),
    "menu": ("Choice menu creation, items, selection, and wait commands", "选项菜单创建、条目配置、选择与等待命令"),
    "item": ("Inventory items, mira, medals, and recipe commands", "背包道具、Mira、勋章与料理配方命令"),
    "savedata": ("Save/load menu and persistent system data commands", "存读档界面与系统持久化数据命令"),
    "portrait": ("2D portrait/illustration display and animation commands", "2D 立绘/插画显示与动画命令"),
    "screen": ("Post-processing: motion blur, DOF, monotone, and screen filters", "屏幕后处理：Motion Blur、DOF、Monotone 与滤镜命令"),
    "avoice": ("Field Active Voice playback and status commands", "地图 Active Voice 播放与状态命令"),
    "mapjump": ("Fast-travel spot unlock, gray-out, and map jump commands", "快速移动传送点解锁、置灰与传送命令"),
    "ui": ("HUD, cut-in views, help windows, tips, and map name banner commands", "HUD、Cutin 窗口、Help 帮助、Tips 与地名横幅命令"),
    "quest": ("Quest state, objectives, and Bracer Guild report commands", "任务状态、步骤进度与游击士报告结算命令"),
    "chrstatus": ("Character stats, HP/EP/CP, equipment, quartz, and crafts commands", "角色属性、HP/EP/CP、装备、Quartz 与战技命令"),
    "shop": ("Shop opening, voice, camera, and transaction commands", "商店开启、语音、机位与交易控制命令"),
    "minigame": ("Minigame control commands", "小游戏控制命令"),
    "game": ("Global game mode, pause, trophy checks, and system utility commands", "全局游戏模式、暂停、奖杯开关与系统杂项命令"),
}

CHARA_DOCS: Dict[str, Tuple[str, str]] = {
    "OWNER": ("Character owning the current script (65534)", "当前脚本所属角色 (65534)"),
    "PLAYER": ("Currently controlled player character (65533)", "当前操作玩家角色 (65533)"),
    "NONE": ("Global / no specific character (65535)", "全局/无指定角色 (65535)"),
    "ALL": ("All characters (65532)", "全部角色 (65532)"),
    "ALL_FLAGGED": ("All flagged characters (65529)", "带标记的全部角色 (65529)"),
    "PARTY_0": ("Party member slot 0 (65000)", "当前队伍第 0 号成员 (65000)"),
    "PARTY_1": ("Party member slot 1 (65001)", "当前队伍第 1 号成员 (65001)"),
    "PARTY_2": ("Party member slot 2 (65002)", "当前队伍第 2 号成员 (65002)"),
    "PARTY_3": ("Party member slot 3 (65003)", "当前队伍第 3 号成员 (65003)"),
    "FOLLOWER_0": ("Follower slot 0 (65050)", "同行者第 0 号 (65050)"),
    "FOLLOWER_1": ("Follower slot 1 (65051)", "同行者第 1 号 (65051)"),
    "FOLLOWER_2": ("Follower slot 2 (65052)", "同行者第 2 号 (65052)"),
    "ACTIVE_PARTY_0": ("Active front-line party member 0 (65053)", "前排参战第 0 号 (65053)"),
    "ACTIVE_PARTY_1": ("Active front-line party member 1 (65054)", "前排参战第 1 号 (65054)"),
    "BATTLE_ACTING": ("Currently acting battle character (65504)", "战斗当前行动角色 (65504)"),
    "BATTLE_PARTY": ("All allied battle party members (65505)", "战斗我方全体 (65505)"),
    "BATTLE_TARGETS": ("Current battle target list (65506)", "战斗当前目标列表 (65506)"),
    "BATTLE_TARGET": ("Current primary battle target (65507)", "战斗当前主目标 (65507)"),
    "BATTLE_NEAREST": ("Nearest battle target character (65508)", "战斗最近目标角色 (65508)"),
    "BATTLE_ACTIVE": ("Active turn battle character (65514)", "战斗当前回合角色 (65514)"),
    "BATTLE_ACTION_TARGETS": ("Current action target list (65515)", "战斗动作目标列表 (65515)"),
    "BATTLE_ACTION_TARGET": ("Current primary action target (65516)", "战斗当前动作目标 (65516)"),
    "BATTLE_CURRENT": ("Current battle character context (65517)", "战斗当前角色 (65517)"),
    "BATTLE_TURN": ("Turn-owner battle character (65518)", "战斗回合角色 (65518)"),
    "BATTLE_FLANK": ("Battle target transform: flank position (65486)", "战斗位置目标：侧翼位置 (65486)"),
    "BATTLE_SELF_YAW": ("Battle target transform: self yaw / actor position (65487)", "战斗位置目标：自身朝向与位置 (65487)"),
    "BATTLE_FIELD": ("Battle target transform: turn-battle arena reference point (65488)", "战斗位置目标：回合战斗场地基准点 (65488)"),
    "BATTLE_ACTION_START": ("Battle target transform: action start position (65489)", "战斗位置目标：行动起始位置 (65489)"),
    "BATTLE_FREE_POS": ("Battle target transform: selected free target point (65509)", "战斗位置目标：自由选定目标点 (65509)"),
    "BATTLE_SUMMON": ("Summoned battle character slot (65511)", "战斗召唤角色槽位 (65511)"),
    "BATTLE_ROTATION": ("Battle target transform: target rotation reference (65512)", "战斗位置目标：目标旋转基准点 (65512)"),
    "BATTLE_PRE_POS": ("Battle target transform: saved pre-action position from btl.set_pre_pos (65513)", "战斗位置目标：行动前保存位置，对应 btl.set_pre_pos (65513)"),
    "BATTLE_TARGETS_CENTER": ("Battle target transform: center of current action targets (65519)", "战斗位置目标：行动目标群中心点 (65519)"),
    "BATTLE_GROUND": ("Battle target transform: ground reference point (65520)", "战斗位置目标：地面基准点 (65520)"),
    "ALL_STATUS": ("All party/character status entries for chrstatus commands (65530)", "全部角色状态槽位，用于 chrstatus 命令 (65530)"),
    "PLAYER_PARTY": ("Player with follower warp (chr.set_pos) / active party (chrstatus) (65531)", "玩家带跟随者瞬移（chr.set_pos）/ 当前队伍（chrstatus）(65531)"),
    "BATTLE_ALLY_0": ("Battle allied unit slot 0 (65440)", "战斗我方槽位 0 (65440)"),
    "BATTLE_ALLY_1": ("Battle allied unit slot 1 (65441)", "战斗我方槽位 1 (65441)"),
    "BATTLE_ALLY_2": ("Battle allied unit slot 2 (65442)", "战斗我方槽位 2 (65442)"),
    "BATTLE_ALLY_3": ("Battle allied unit slot 3 (65443)", "战斗我方槽位 3 (65443)"),
    "BATTLE_ALLY_4": ("Battle allied unit slot 4 (65444)", "战斗我方槽位 4 (65444)"),
    "BATTLE_ALLY_5": ("Battle allied unit slot 5 (65445)", "战斗我方槽位 5 (65445)"),
    "BATTLE_ALLY_6": ("Battle allied unit slot 6 (65446)", "战斗我方槽位 6 (65446)"),
    "BATTLE_ALLY_7": ("Battle allied unit slot 7 (65447)", "战斗我方槽位 7 (65447)"),
    "BATTLE_ENEMY_0": ("Battle enemy unit slot 0 (65460)", "战斗敌方槽位 0 (65460)"),
    "BATTLE_ENEMY_1": ("Battle enemy unit slot 1 (65461)", "战斗敌方槽位 1 (65461)"),
    "BATTLE_ENEMY_2": ("Battle enemy unit slot 2 (65462)", "战斗敌方槽位 2 (65462)"),
    "BATTLE_ENEMY_3": ("Battle enemy unit slot 3 (65463)", "战斗敌方槽位 3 (65463)"),
    "BATTLE_ENEMY_4": ("Battle enemy unit slot 4 (65464)", "战斗敌方槽位 4 (65464)"),
    "BATTLE_ENEMY_5": ("Battle enemy unit slot 5 (65465)", "战斗敌方槽位 5 (65465)"),
    "BATTLE_ENEMY_6": ("Battle enemy unit slot 6 (65466)", "战斗敌方槽位 6 (65466)"),
    "BATTLE_ENEMY_7": ("Battle enemy unit slot 7 (65467)", "战斗敌方槽位 7 (65467)"),
    "BATTLE_ENEMY_8": ("Battle enemy unit slot 8 (65468)", "战斗敌方槽位 8 (65468)"),
    "BATTLE_ENEMY_9": ("Battle enemy unit slot 9 (65469)", "战斗敌方槽位 9 (65469)"),
    "OWNED_0": ("Script-owned temporary actor slot 0 (22000)", "脚本临时角色槽位 0 (22000)"),
    "OWNED_1": ("Script-owned temporary actor slot 1 (22001)", "脚本临时角色槽位 1 (22001)"),
    "OWNED_2": ("Script-owned temporary actor slot 2 (22002)", "脚本临时角色槽位 2 (22002)"),
    "OWNED_3": ("Script-owned temporary actor slot 3 (22003)", "脚本临时角色槽位 3 (22003)"),
    "OWNED_4": ("Script-owned temporary actor slot 4 (22004)", "脚本临时角色槽位 4 (22004)"),
    "OWNED_5": ("Script-owned temporary actor slot 5 (22005)", "脚本临时角色槽位 5 (22005)"),
    "OWNED_6": ("Script-owned temporary actor slot 6 (22006)", "脚本临时角色槽位 6 (22006)"),
    "OWNED_7": ("Script-owned temporary actor slot 7 (22007)", "脚本临时角色槽位 7 (22007)"),
    "OWNED_8": ("Script-owned temporary actor slot 8 (22008)", "脚本临时角色槽位 8 (22008)"),
    "OWNED_9": ("Script-owned temporary actor slot 9 (22009)", "脚本临时角色槽位 9 (22009)"),
    "POPUP_PROXY": ("Popup proxy actor slot (22010)", "气泡/挂件代理角色槽位 (22010)"),
    "OWNED_11": ("Script-owned temporary actor slot 11 (22011)", "脚本临时角色槽位 11 (22011)"),
}

BUILTINS_EN: Dict[str, Dict[str, Any]] = {
    "sora.cmd": {
        "doc": "Invoke a raw script command directly by group and command ID.",
        "params": {"group": "Command group ID (0-27)", "command": "Command index within the group", "...": "Raw command arguments"},
        "return_doc": "Command return value, or nil if void",
    },
    "sora.call": {
        "doc": "Call a function in another script (or the current script when script_name is empty).",
        "params": {"script_name": "Target script name (empty string for current script)", "func_name": "Target function name", "...": "Call arguments"},
        "return_doc": "Return value from the called script function, or nil",
    },
    "sora.goto_script": {
        "doc": "Tail-jump to a function in another script, replacing the active thread target.",
        "params": {"script_name": "Target script name", "func_name": "Target function name", "...": "Call arguments"},
    },
    "sora.ref": {
        "doc": "Create an output-parameter reference box (varout) holding an initial value.",
        "params": {"initial": "Initial value stored in the reference box"},
        "return_doc": "Mutable reference box whose .v field receives the output value",
    },
    "sora.field_ref": {
        "doc": "Create a varout reference proxy bound to a table field (typically globals).",
        "params": {"tbl": "Target table", "key": "Field name on the table"},
        "return_doc": "Reference proxy reading/writing tbl[key] via .v",
    },
    "sora.is_true": {
        "doc": "Evaluate #scp truthiness (strings are false; floats truncate to int; non-zero ints are true).",
        "params": {"v": "Value to test"},
        "return_doc": "True if the value is truthy under #scp rules",
    },
    "sora.b2i": {
        "doc": "Convert a Lua boolean to an #scp integer (1 for true, 0 for false).",
        "params": {"v": "Boolean value"},
        "return_doc": "1 if true, 0 if false",
    },
    "sora.div": {
        "doc": "Perform #scp division (truncating integer division if both operands are integers, float otherwise).",
        "params": {"a": "Dividend", "b": "Divisor"},
        "return_doc": "Quotient following #scp numeric rules",
    },
    "sora.mod": {
        "doc": "Perform 30-bit signed #scp remainder (truncating toward zero).",
        "params": {"a": "Dividend", "b": "Divisor"},
        "return_doc": "30-bit signed remainder",
    },
    "sora.land": {
        "doc": "Evaluate eager #scp logical AND, returning 1 or 0.",
        "params": {"a": "Left operand", "b": "Right operand"},
        "return_doc": "1 if both operands are truthy, otherwise 0",
    },
    "sora.lor": {
        "doc": "Evaluate eager #scp logical OR, returning 1 or 0.",
        "params": {"a": "Left operand", "b": "Right operand"},
        "return_doc": "1 if either operand is truthy, otherwise 0",
    },
    "sora.lnot": {
        "doc": "Evaluate #scp logical NOT, returning 1 or 0.",
        "params": {"a": "Operand"},
        "return_doc": "1 if operand is falsy, otherwise 0",
    },
    "sora.band": {
        "doc": "Perform 30-bit signed #scp bitwise AND.",
        "params": {"a": "Left operand", "b": "Right operand"},
        "return_doc": "30-bit signed bitwise AND result",
    },
    "sora.bor": {
        "doc": "Perform 30-bit signed #scp bitwise OR.",
        "params": {"a": "Left operand", "b": "Right operand"},
        "return_doc": "30-bit signed bitwise OR result",
    },
    "sora.bnot": {
        "doc": "Perform 30-bit signed #scp bitwise NOT.",
        "params": {"a": "Operand"},
        "return_doc": "30-bit signed bitwise NOT result",
    },
    "sora.task.spawn": {
        "doc": "Spawn a Lua closure on a target character or manager script thread slot, returning an ABA-safe handle.",
        "params": {
            "chara_id": "Target actor ID (or sora.chara.NONE for manager thread slots)",
            "slot": "Thread slot (0-4 for actor threads, 0xF0-0xFA for manager threads)",
            "fn": "Closure to execute on the target thread",
            "...": "Arguments passed directly to fn (supports arbitrary Lua values)",
        },
        "return_doc": "Task handle providing :wait(), :stop(), and :is_running()",
    },
    "sora.task.all": {
        "doc": "Spawn multiple closures on distinct target thread slots in parallel and wait for all to complete.",
        "params": {"specs": "List of { chara_id, slot, fn, ... } task descriptors (max 16)"},
        "return_doc": "True if all spawned tasks completed normally",
    },
    "sora.task.on_end": {
        "doc": "Register a synchronous LIFO cleanup closure executed when the current script thread ends or is stopped.",
        "params": {"fn": "Non-yielding cleanup closure (max 16 per thread)"},
        "return_doc": "Hook handle providing :cancel() to suppress execution",
    },
    "sora.task.run_as": {
        "doc": "Execute a closure (yield-safe) with the current thread owner temporarily switched to chara_id, restoring on exit or stop.",
        "params": {
            "chara_id": "Temporary owner actor ID (or sora.chara.NONE)",
            "fn": "Closure executed under the temporary owner",
            "...": "Arguments forwarded to fn",
        },
        "return_doc": "All return values produced by fn",
    },
    "sora.task.async": {
        "doc": "Execute fn inside a paired sora.sys.begin_async(mode) / sora.sys.end_async() block with guaranteed cleanup on error.",
        "params": {"mode": "Async execution mode", "fn": "Closure executed inside the async block"},
        "return_doc": "All return values produced by fn",
    },
    "sora.task.event": {
        "doc": "Execute fn inside a paired sora.event.begin(mode) / sora.event.end_(mode) block with guaranteed cleanup on error.",
        "params": {"mode": "Event mode", "fn": "Closure executed while the event is active"},
        "return_doc": "All return values produced by fn",
    },
}

BUILTINS_ZH: Dict[str, Dict[str, Any]] = {
    "sora.cmd": {
        "doc": "按 CommandGroup 编号与命令号直接调用底层脚本命令。",
        "params": {"group": "CommandGroup 编号 (0..27)", "command": "命令编号", "...": "底层命令实参"},
        "return_doc": "命令返回值（无返回值时为 nil）",
    },
    "sora.call": {
        "doc": "跨脚本调用另一脚本中的函数（script_name 为空串时调用当前脚本函数）。",
        "params": {"script_name": "目标脚本名（空串表示当前脚本）", "func_name": "目标函数名", "...": "调用实参"},
        "return_doc": "被调脚本函数的返回值（无返回值时为 nil）",
    },
    "sora.goto_script": {
        "doc": "跨脚本尾跳转并替换当前线程执行目标。",
        "params": {"script_name": "目标脚本名", "func_name": "目标函数名", "...": "调用实参"},
    },
    "sora.ref": {
        "doc": "创建用于接收输出参数（varout）的引用盒。",
        "params": {"initial": "初始值"},
        "return_doc": "可变引用盒，通过 .v 字段读取写回的结果",
    },
    "sora.field_ref": {
        "doc": "创建指向表字段（通常为 globals）的 varout 输出引用代理。",
        "params": {"tbl": "目标表", "key": "字段名"},
        "return_doc": "读写 tbl[key] 的输出引用代理",
    },
    "sora.is_true": {
        "doc": "按 #scp 规则判定数值真值（字符串为假，浮点截断后非 0 为真，整数非 0 为真）。",
        "params": {"v": "待判定值"},
        "return_doc": "满足 #scp 真值规则时返回 true",
    },
    "sora.b2i": {
        "doc": "将 Lua 布尔值转为 #scp 整数（true 为 1，false 为 0）。",
        "params": {"v": "布尔值"},
        "return_doc": "转换后的整数（1 或 0）",
    },
    "sora.div": {
        "doc": "按 #scp 规则执行除法（双整数向零截断，任一浮点走浮点除法）。",
        "params": {"a": "被除数", "b": "除数"},
        "return_doc": "按 #scp 规则计算的商",
    },
    "sora.mod": {
        "doc": "按 #scp 规则执行 30 位有符号向零取模。",
        "params": {"a": "被除数", "b": "除数"},
        "return_doc": "30 位有符号余数",
    },
    "sora.land": {
        "doc": "按 #scp 规则执行急求值逻辑与，返回 1 或 0。",
        "params": {"a": "左操作数", "b": "右操作数"},
        "return_doc": "逻辑与结果（1 或 0）",
    },
    "sora.lor": {
        "doc": "按 #scp 规则执行急求值逻辑或，返回 1 或 0。",
        "params": {"a": "左操作数", "b": "右操作数"},
        "return_doc": "逻辑或结果（1 或 0）",
    },
    "sora.lnot": {
        "doc": "按 #scp 规则执行逻辑非，返回 1 或 0。",
        "params": {"a": "操作数"},
        "return_doc": "逻辑非结果（1 或 0）",
    },
    "sora.band": {
        "doc": "执行 30 位有符号按位与。",
        "params": {"a": "左操作数", "b": "右操作数"},
        "return_doc": "30 位有符号按位与结果",
    },
    "sora.bor": {
        "doc": "执行 30 位有符号按位或。",
        "params": {"a": "左操作数", "b": "右操作数"},
        "return_doc": "30 位有符号按位或结果",
    },
    "sora.bnot": {
        "doc": "执行 30 位有符号按位非。",
        "params": {"a": "操作数"},
        "return_doc": "30 位有符号按位非结果",
    },
    "sora.task.spawn": {
        "doc": "在指定角色或系统线程槽上直接启动 Lua 闭包，并返回防 ABA/UAF 的任务句柄。",
        "params": {
            "chara_id": "目标角色编号（管理器槽位可传 sora.chara.NONE）",
            "slot": "线程槽位（角色槽 0..4，管理器槽 0xF0..0xFA）",
            "fn": "要在目标线程上执行的闭包函数",
            "...": "直接传给闭包的任意 Lua 参数",
        },
        "return_doc": "任务句柄，支持 :wait()、:stop() 与 :is_running()",
    },
    "sora.task.all": {
        "doc": "在多个互不冲突的目标线程槽上并行启动闭包，并等待全部结束（任一启动失败自动回滚）。",
        "params": {"specs": "任务描述数组 { { chara_id, slot, fn, ... }, ... }（最多 16 项）"},
        "return_doc": "所有子任务均正常结束时返回 true",
    },
    "sora.task.on_end": {
        "doc": "为当前线程注册退出收尾闭包（按 LIFO 逆序同步执行，禁止跨帧 yield，每线程最多 16 条）。",
        "params": {"fn": "无参同步清理闭包"},
        "return_doc": "钩子句柄，可调用 :cancel() 主动取消",
    },
    "sora.task.run_as": {
        "doc": "临时切换当前线程的 owner_ 为 chara_id 并执行闭包（支持跨帧 yield），退出、报错或强停时自动还原。",
        "params": {
            "chara_id": "临时所有者角色编号（允许 sora.chara.NONE）",
            "fn": "在临时所有者上下文下执行的闭包",
            "...": "透传给闭包的实参",
        },
        "return_doc": "透传闭包的全部返回值",
    },
    "sora.task.async": {
        "doc": "在成对的 sora.sys.begin_async(mode) / sora.sys.end_async() 内执行闭包，报错时自动补齐 end_async。",
        "params": {"mode": "异步模式（sora.async_mode）", "fn": "异步块内执行的闭包"},
        "return_doc": "透传闭包的全部返回值",
    },
    "sora.task.event": {
        "doc": "在成对的 sora.event.begin(mode) / sora.event.end_(mode) 内执行闭包，报错时自动补齐 event.end_。",
        "params": {"mode": "事件模式（sora.event_mode）", "fn": "事件期间执行的闭包"},
        "return_doc": "透传闭包的全部返回值",
    },
}

UI_EN: Dict[str, str] = {
    "wrapper_label": "SCP",
    "wrapper_meta_fmt": "SCP: `{wrapper}` (`sora.cmd({group}, {command})`)",
    "raw_meta_fmt": "Command: `sora.cmd({group}, {command})`",
    "default_label": "default",
    "default_fmt": " (default {value})",
    "varout_label": "varout",
    "varout_fmt": " (varout)",
    "chara_table_doc": "Special character ID constants",
    "id_table_doc": "Multi-locale read-only name-to-ID lookup tables (item / skill / quest / chara / bgm)",
    "group_table_fmt": "CommandGroup {gid} ({count} commands)",
}

UI_ZH: Dict[str, str] = {
    "wrapper_label": "SCP",
    "wrapper_meta_fmt": "SCP: `{wrapper}` (`sora.cmd({group}, {command})`)",
    "raw_meta_fmt": "Command: `sora.cmd({group}, {command})`",
    "default_label": "默认",
    "default_fmt": "（默认 {value}）",
    "varout_label": "varout",
    "varout_fmt": " (varout)",
    "chara_table_doc": "特殊角色 ID 常量表",
    "id_table_doc": "多语言只读名称查 ID 映射表（item / skill / quest / chara / bgm）",
    "group_table_fmt": "CommandGroup {gid} ({count} commands)",
}


# ---------------------------------------------------------------------------
# Quality & privacy validation gates
# ---------------------------------------------------------------------------

# Genuine technical terms / game terms / code identifiers allowed in zh-CN docs
_ZH_ALLOWED_LATIN = {
    "BGM", "SE", "FPS", "HUD", "UI", "FOV", "DOF", "HP", "EP", "CP", "AI", "VFX",
    "2D", "3D", "Maya", "Active", "Voice", "SSAO", "LOD", "HDR", "NPC", "DLC",
    "SP", "AT", "BP", "DSP", "RGB", "RGBA", "HSV", "UV", "IK", "ID", "EXP", "UDS",
    "AABB", "SCP", "Ani", "Look", "Dynamic", "Bone", "Driven", "Key", "Bind", "Pose",
    "Rim", "Light", "Submix", "Master", "Mix", "Reverb", "Delay", "Compressor",
    "Side", "chain", "Env", "LookPoint", "Particle", "Fog", "ShadowMap", "Cutin",
    "Cinema", "Frame", "Motion", "Blur", "Monotone", "Negaposi", "Pause", "Filter",
    "Overdrive", "Brave", "Gauge", "Stopper", "GlobalWork", "Tips", "Mira", "Quartz",
    "Flag", "Timer", "Target", "Eye", "Keyframe", "Fade", "Popup", "Subtitle",
    "Attachment", "Debug", "Help", "CommandGroup", "Activity", "locator",
    "Lua", "SoraRef", "varout", "globals", "Now", "Loading", "Craft", "Break",
    "sora", "script_name", "func_name", "chara_id", "mode", "flags", "layer",
    "bgm_id", "pop_status", "curve_add", "attach_backup_state", "voice_id",
    "item_id", "skill_id", "quest_id", "num", "format_str", "VOICE", "VOICE_3D",
    "ITEM", "SKILL", "NUMBER", "FULLWIDTH_NUMBER", "LookAt", "Option", "CopyBlend",
    "Hermite", "Spline", "Rotation", "Distance", "value", "get", "set", "talk", "popup",
    "chr0000", "mp0000", "AniWait", "AniEv", "ani", "table", "tbl", "scene",
    "true", "false", "nil", "scp", "key",
}

_FORBIDDEN_ZH_PARAM_EXACT = {
    "资源或目标名称",
    "数值或通用参数",
    "编号 ID",
    "选项标志位",
    "模式",
    "动画或界面层索引",
    "开关值（非 0 开启，0 关闭）",
}

_FORBIDDEN_EN_PARAM_EXACT = {
    "Resource or target name",
    "Numeric or generic value",
    "Identifier",
    "Option flags",
    "Mode",
    "Animation or UI layer index",
    "Enable flag (non-zero to enable, 0 to disable)",
}

_PRIVACY_PATTERNS = [
    re.compile(r"0x140[0-9A-Fa-f]{5,6}"),
    re.compile(r"\bIDA\b"),
    re.compile(r"\.i64\b"),
    re.compile(r"\.(cpp|hpp)\b"),
]


def _privacy_scan(paths: List[str]) -> List[str]:
    hits: List[str] = []
    for p in paths:
        with open(p, "r", encoding="utf-8") as fh:
            text = fh.read()
        for pat in _PRIVACY_PATTERNS:
            m = pat.search(text)
            if m:
                hits.append(f"{p}: matched {pat.pattern!r} ({m.group(0)!r})")
    return hits


def _lint_zh_text(where: str, text: str, errors: List[str]) -> None:
    if text.startswith("执行"):
        errors.append(f"zh-CN robotic prefix '执行': {where} -> {text!r}")
    if re.search(r"（(整数|浮点|字符串|布尔|通用)参数）", text):
        errors.append(f"zh-CN type-filler param doc: {where} -> {text!r}")
    if "（别名）" in text:
        errors.append(f"zh-CN bare alias suffix: {where} -> {text!r}")
    # Strip sora.xxx.yyy identifiers, inline code spans, and file-path patterns
    cleaned = re.sub(r"\bsora\.[a-zA-Z0-9_.*]+", " ", text)
    cleaned = re.sub(r"`[^`]+`", " ", cleaned)
    cleaned = re.sub(r"\b(ani|table|scene)/<[^>]+>", " ", cleaned)
    cleaned = re.sub(r"tbl\[key\]", " ", cleaned)
    for m in re.finditer(r"[A-Za-z][A-Za-z0-9_]{2,}", cleaned):
        tok = m.group(0)
        if tok not in _ZH_ALLOWED_LATIN:
            errors.append(f"zh-CN unexpected Latin token {tok!r}: {where} -> {text!r}")


def _lint_en_text(where: str, text: str, errors: List[str]) -> None:
    if text.startswith("Execute "):
        errors.append(f"en robotic prefix 'Execute ': {where} -> {text!r}")
    if re.search(r"\((integer|float|number|string|boolean) parameter\)", text, re.IGNORECASE):
        errors.append(f"en type-filler param doc: {where} -> {text!r}")
    dup = re.search(r"\b([a-z]{3,})\s+\1\b", text, re.IGNORECASE)
    if dup:
        errors.append(f"en duplicated word {dup.group(0)!r}: {where} -> {text!r}")


def _load_all_curated_batches() -> Dict[str, Dict[str, Any]]:
    merged: Dict[str, Dict[str, Any]] = {}
    for mod in (batch_a, batch_b, batch_c, batch_d, batch_e):
        for fn, entry in mod.COMMANDS.items():
            if fn in merged:
                raise SystemExit(f"Duplicate curated command key across batches: {fn}")
            merged[fn] = entry
    return merged


def main() -> int:
    profile = load_game_profile(GAME_DIR)
    reg = CommandRegistry.load(COMMANDS_PATH)
    sigs = load_signatures(SIGS_PATH)
    curated = _load_all_curated_batches()

    expected_names = {e.full_name for e in reg.entries}
    curated_names = set(curated.keys())
    missing_cmds = sorted(expected_names - curated_names)
    extra_cmds = sorted(curated_names - expected_names)
    if missing_cmds or extra_cmds:
        print(f"ERROR: command set mismatch: missing={len(missing_cmds)}, extra={len(extra_cmds)}")
        for n in missing_cmds[:20]:
            print(f"  MISSING: {n}")
        for n in extra_cmds[:20]:
            print(f"  EXTRA:   {n}")
        return 1

    # Map (group, command) -> canonical full_name for alias checks
    canonical_by_gc: Dict[Tuple[int, int], str] = {}
    for e in reg.entries:
        if not e.is_alias:
            canonical_by_gc.setdefault((e.group, e.command), e.full_name)

    en_cmds: Dict[str, Dict[str, Any]] = {}
    zh_cmds: Dict[str, Dict[str, Any]] = {}
    lint_errors: List[str] = []

    for e in reg.entries:
        fn = e.full_name
        sig = sigs[fn]
        c = curated[fn]

        doc_zh = c["zh"].strip()
        doc_en = c["en"].strip()
        _lint_zh_text(f"{fn}.doc", doc_zh, lint_errors)
        _lint_en_text(f"{fn}.doc", doc_en, lint_errors)

        if e.is_alias:
            canon = canonical_by_gc.get((e.group, e.command))
            if canon and canon not in doc_zh:
                lint_errors.append(f"zh-CN alias {fn} does not reference canonical {canon}: {doc_zh!r}")
            if canon and canon not in doc_en:
                lint_errors.append(f"en alias {fn} does not reference canonical {canon}: {doc_en!r}")

        sig_param_names = [p.name for p in sig.params]
        cur_params: Dict[str, Tuple[str, str]] = c.get("p", {})
        if set(sig_param_names) != set(cur_params.keys()):
            lint_errors.append(
                f"{fn}: param mismatch: sig={sig_param_names} vs curated={list(cur_params.keys())}"
            )

        en_p: Dict[str, str] = {}
        zh_p: Dict[str, str] = {}
        first_def = e.param_count - len(e.defaults)
        for idx, pname in enumerate(sig_param_names):
            if pname not in cur_params:
                continue
            p_zh, p_en = cur_params[pname]
            p_zh = p_zh.strip()
            p_en = p_en.strip()
            if p_zh in _FORBIDDEN_ZH_PARAM_EXACT:
                lint_errors.append(f"zh-CN generic param doc: {fn}.{pname} -> {p_zh!r}")
            if p_en in _FORBIDDEN_EN_PARAM_EXACT:
                lint_errors.append(f"en generic param doc: {fn}.{pname} -> {p_en!r}")
            if idx >= first_def and ("默认" in p_zh or "default" in p_en.lower()):
                if re.search(r"（默认\s*[^）]+）", p_zh):
                    lint_errors.append(f"zh-CN duplicate default suffix on optional param: {fn}.{pname} -> {p_zh!r}")
                if re.search(r"\(default\s+[^)]+\)", p_en, re.IGNORECASE):
                    lint_errors.append(f"en duplicate default suffix on optional param: {fn}.{pname} -> {p_en!r}")
            _lint_zh_text(f"{fn}.{pname}", p_zh, lint_errors)
            _lint_en_text(f"{fn}.{pname}", p_en, lint_errors)
            zh_p[pname] = p_zh
            en_p[pname] = p_en

        zh_entry: Dict[str, Any] = {"doc": doc_zh, "params": zh_p}
        en_entry: Dict[str, Any] = {"doc": doc_en, "params": en_p}

        needs_variadic = bool(e.is_variadic or sig.variadic_type)
        if needs_variadic:
            if "v" not in c:
                lint_errors.append(f"{fn}: missing variadic_doc 'v'")
            else:
                v_zh, v_en = c["v"][0].strip(), c["v"][1].strip()
                _lint_zh_text(f"{fn}...", v_zh, lint_errors)
                _lint_en_text(f"{fn}...", v_en, lint_errors)
                zh_entry["variadic_doc"] = v_zh
                en_entry["variadic_doc"] = v_en
        elif "v" in c:
            lint_errors.append(f"{fn}: unexpected variadic_doc on non-variadic command")

        has_return = bool(sig.return_type and sig.return_type != "void") or (
            sig.return_type is None and e.returns_value
        )
        if has_return:
            if "r" not in c:
                lint_errors.append(f"{fn}: missing return_doc 'r' (return_type={sig.return_type})")
            else:
                r_zh, r_en = c["r"][0].strip(), c["r"][1].strip()
                _lint_zh_text(f"{fn}@return", r_zh, lint_errors)
                _lint_en_text(f"{fn}@return", r_en, lint_errors)
                zh_entry["return_doc"] = r_zh
                en_entry["return_doc"] = r_en
        elif "r" in c:
            lint_errors.append(f"{fn}: unexpected return_doc on void command")

        zh_cmds[fn] = zh_entry
        en_cmds[fn] = en_entry

    # Build enums.json and bilingual enum docs
    enums_json_out: Dict[str, Any] = {}
    en_enums: Dict[str, Any] = {}
    zh_enums: Dict[str, Any] = {}
    for ename, espec in ENUMS.items():
        ed: Dict[str, Any] = {
            "is_flags": bool(espec["is_flags"]),
            "values": [{"name": m, "value": val} for m, val, _, _ in espec["values"]],
        }
        if espec.get("codes_with_arg"):
            ed["codes_with_arg"] = list(espec["codes_with_arg"])
        if espec.get("item_arg_codes"):
            ed["item_arg_codes"] = list(espec["item_arg_codes"])
        enums_json_out[ename] = ed
        _lint_zh_text(f"enum.{ename}.doc", espec["zh"], lint_errors)
        _lint_en_text(f"enum.{ename}.doc", espec["en"], lint_errors)
        zh_v: Dict[str, str] = {}
        en_v: Dict[str, str] = {}
        for m, _val, m_zh, m_en in espec["values"]:
            _lint_zh_text(f"enum.{ename}.{m}", m_zh, lint_errors)
            _lint_en_text(f"enum.{ename}.{m}", m_en, lint_errors)
            zh_v[m] = m_zh
            en_v[m] = m_en
        zh_enums[ename] = {"doc": espec["zh"], "values": zh_v}
        en_enums[ename] = {"doc": espec["en"], "values": en_v}

    # Update signatures.json with enum / variadic_enum / table_comment metadata (preserving names/types)
    sigs_raw_out: Dict[str, Any] = {}
    for e in reg.entries:
        fn = e.full_name
        sig = sigs[fn]
        plist = []
        for p in sig.params:
            pd: Dict[str, Any] = {"name": p.name, "type": p.type}
            enm = resolve_param_enum(fn, p.name, p.type)
            if enm is not None:
                pd["enum"] = enm
            if (fn, p.name) in ITEM_COMMENT_PARAMS:
                pd["table_comment"] = "item"
            if (fn, p.name) in PARAM_TABLE_ALIASES:
                pd["table_alias"] = PARAM_TABLE_ALIASES[(fn, p.name)]
            plist.append(pd)
        sd: Dict[str, Any] = {"params": plist}
        if sig.variadic_type is not None:
            sd["variadic_type"] = sig.variadic_type
        if fn in VARIADIC_ENUMS:
            sd["variadic_enum"] = VARIADIC_ENUMS[fn]
        if fn in VARIADIC_TABLE_ALIASES:
            sd["variadic_table_alias"] = VARIADIC_TABLE_ALIASES[fn]
        if sig.return_type is not None:
            sd["return_type"] = sig.return_type
        sigs_raw_out[fn] = sd

    if lint_errors:
        print(f"LINT ERRORS ({len(lint_errors)}):")
        for err in lint_errors[:60]:
            print(f"  - {err}")
        return 1

    with open(ENUMS_PATH, "w", encoding="utf-8", newline="\n") as fh:
        json.dump({"version": 1, "game_id": "sora1st", "enums": enums_json_out}, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    with open(SIGS_PATH, "w", encoding="utf-8", newline="\n") as fh:
        json.dump({"version": 1, "game_id": "sora1st", "commands": sigs_raw_out}, fh, ensure_ascii=False, indent=2)
        fh.write("\n")

    os.makedirs(I18N_DIR, exist_ok=True)
    en_bundle = {
        "version": 1,
        "lang": "en",
        "ui": UI_EN,
        "chara": {k: v[0] for k, v in CHARA_DOCS.items()},
        "enums": en_enums,
        "groups": {k: v[0] for k, v in GROUP_DOCS.items()},
        "builtins": BUILTINS_EN,
        "commands": en_cmds,
    }
    zh_bundle = {
        "version": 1,
        "lang": "zh-CN",
        "ui": UI_ZH,
        "chara": {k: v[1] for k, v in CHARA_DOCS.items()},
        "enums": zh_enums,
        "groups": {k: v[1] for k, v in GROUP_DOCS.items()},
        "builtins": BUILTINS_ZH,
        "commands": zh_cmds,
    }

    en_path = os.path.join(I18N_DIR, "en.json")
    zh_path = os.path.join(I18N_DIR, "zh-CN.json")
    with open(en_path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(en_bundle, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    with open(zh_path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(zh_bundle, fh, ensure_ascii=False, indent=2)
        fh.write("\n")

    sigs_reloaded = load_signatures(SIGS_PATH)
    enums_reloaded = load_enums(ENUMS_PATH)
    locales_loaded = load_locales(I18N_DIR)
    errs = validate_game_data(
        profile,
        reg.entries,
        sigs_reloaded,
        locales_loaded,
        enums=enums_reloaded,
        require_complete=True,
        forbid_generic_args=True,
        require_return_docs=True,
    )
    leaks = _privacy_scan([os.path.join(GAME_DIR, "game.json"), SIGS_PATH, ENUMS_PATH, en_path, zh_path])

    print(f"Assembled {len(enums_reloaded)} enums + bilingual i18n for {len(zh_cmds)} commands")
    print(f"Validation errors: {len(errs)}")
    if errs:
        for e_msg in errs[:30]:
            print(f"  ERR: {e_msg}")
        return 1
    print(f"Privacy leak hits: {len(leaks)}")
    if leaks:
        for l_msg in leaks[:30]:
            print(f"  LEAK: {l_msg}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
