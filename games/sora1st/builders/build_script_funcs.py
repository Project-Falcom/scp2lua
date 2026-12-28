#!/usr/bin/env python3
"""Build and validate games/sora1st/script_functions.json.

Every entry here is manually audited against engine call sites and actual script bodies.
Uncertain, opaque, unused, or cross-file conflicting slots are explicitly kept as None
so they remain `argN` in decompiled Lua output.
"""

from __future__ import annotations

import argparse
import glob
import importlib
import json
import os
import re
import sys
from collections import defaultdict
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

BUILDERS_DIR = os.path.dirname(os.path.abspath(__file__))
GAME_DIR = os.path.dirname(BUILDERS_DIR)
SCP2LUA_DIR = os.path.dirname(os.path.dirname(GAME_DIR))
SCP2LUA_PARENT = os.path.dirname(SCP2LUA_DIR)
SCP2LUA_PKG = os.path.basename(SCP2LUA_DIR)

if BUILDERS_DIR not in sys.path:
    sys.path.insert(0, BUILDERS_DIR)
if SCP2LUA_PARENT not in sys.path:
    sys.path.insert(0, SCP2LUA_PARENT)

_command_registry = importlib.import_module(f"{SCP2LUA_PKG}.command_registry")
_game_profile = importlib.import_module(f"{SCP2LUA_PKG}.game_profile")
CommandRegistry = _command_registry.CommandRegistry
ScriptFunctionSignature = _game_profile.ScriptFunctionSignature
ScriptParamSpec = _game_profile.ScriptParamSpec
load_enums = _game_profile.load_enums
load_game_profile = _game_profile.load_game_profile
load_locales = _game_profile.load_locales
load_signatures = _game_profile.load_signatures
validate_game_data = _game_profile.validate_game_data

from phase2_script_funcs import (
    ANI_TEMPLATE_3PARAM,
    SOUND_ANI_1P_PHASE,
    SOUND_ANI_2P_ACTION_DELAY,
    SOUND_ANI_2P_ACTION_ONLY,
    SOUND_ANI_2P_ACTION_START,
)

ParamEntry = Union[None, str, Dict[str, Any]]

CHARA = lambda name="chara_id": {"name": name, "enum": "chara"}
ITEM = lambda name="item_id": {"name": name, "table_comment": "item"}
CURVE = lambda name="curve": {"name": name, "enum": "curve"}


def _build_phase1_entries() -> List[Tuple[str, str, List[ParamEntry]]]:
    entries: List[Tuple[str, str, List[ParamEntry]]] = []

    def add(script_dir: str, func: str, params: List[ParamEntry]) -> None:
        entries.append((script_dir, func, params))

    def add_many(script_dir: str, funcs: Sequence[str], params: List[ParamEntry]) -> None:
        for fn in funcs:
            entries.append((script_dir, fn, list(params)))

    # =========================================================================
    # 0. Cross-directory shared wrappers ("*")
    # =========================================================================
    add("*", "screen_monotone_set_preset", ["preset_id", "duration", CURVE()])

    # =========================================================================
    # 1. ai/ — C++-invoked battle AI callbacks
    # =========================================================================
    add("ai", "SpecifyMovePos", ["skill_id"])
    add("ai", "CheckAlgoUse", ["skill_id", "param", "value"])

    # =========================================================================
    # 2. minigame/ — C++-invoked fishing minigame callbacks
    # =========================================================================
    add("minigame", "EventCheck", ["fish_id"])
    add("minigame", "EventExecute", ["fish_id"])
    add("minigame", "ShowHelp", ["help_mode"])
    add("minigame", "PlayVoiceFishing", [CHARA(), "voice_type", "fish_id", "size_rank"])

    # =========================================================================
    # 3. battle/ — battle/btlsys.lua + C++ battle callbacks
    # =========================================================================
    add("battle", "BattleDead", [CHARA()])
    add("battle", "BattleSetting", ["is_retry"])
    add("battle", "BattleStart", ["start_type", CHARA("enemy0"), CHARA("enemy1"), CHARA("enemy2")])
    add("battle", "BTL_HELP_SHOW", ["help_id0", "help_id1", "help_id2", "flags"])
    add("battle", "DressedEffectPlay", ["mode", None])
    add("battle", "GetHumanEnemyCount", ["check_voice"])
    add("battle", "PlayCommandPromptAVoice", ["kind"])
    add("battle", "PlayStartVoice", [CHARA()])

    # =========================================================================
    # 4. scena/ — system, sound, system2, npc_setting, talk_common, sys_event,
    #             and top repeated scenario wrappers
    # =========================================================================
    # talk_common & shared emotion/talk helpers
    add("scena", "CheckTalkMode", [CHARA()])
    add("scena", "SET_TALK_FLAG", ["flag_id"])
    add("scena", "TALK_BEGIN", ["flags", "cam_distance"])
    add("scena", "TALK_BEGIN_CAM", ["flags", "cam_distance", "cam_height"])
    add_many("scena", ["EMO_WAIT", "EMO_STOP"], [CHARA()])
    add_many(
        "scena",
        [
            "EMO_BIKKURI",
            "EMO_PA",
            "EMO_HIYAASE",
            "EMO_ASE",
            "EMO_TEN",
            "EMO_MUKA",
            "EMO_HATENA",
            "EMO_LOVE",
            "EMO_KIRAKIRA",
            "EMO_WAIWAI",
            "EMO_RUNRUN",
            "EMO_WBIKKURI",
            "EMO_MOYA_LOOP",
            "EMO_ZZZ",
            "EMO_TEN_LOOP",
            "EMO_AOZAME",
            "EMO_PIKO",
            "EMO_BIKHATE",
            "EMO_ZZZ_LOOP",
            "EMO_TEN_LOOP_NO_SE",
            "EMO_RUNRUN_NO_SE",
            "EMO_PA_NO_SE",
            "EMO_MUKA_NO_SE",
        ],
        [CHARA(), "offset_x", "offset_y", "offset_z", "scale"],
    )

    # sys_event & shared event helpers
    add("scena", "EVENT_BEGIN", ["event_id"])
    add("scena", "EVENT_NEXT", ["next_id", "no_fade"])
    add("scena", "HELP_SHOW", ["help_id0", "help_id1", "help_id2", "flags"])
    add("scena", "HelpBody", ["help_id0", "help_id1", "help_id2", "flags"])

    # system2.lua — party equipment & orbment presets
    add("scena", "Sora_SetEquip", [CHARA(), ITEM("weapon_id"), ITEM("armor_id"), ITEM("boots_id"), "free"])
    add("scena", "Sora_SetAccessory", [CHARA(), ITEM("acc1_id"), ITEM("acc2_id"), "free"])
    add(
        "scena",
        "Sora_SetSlotLevel",
        [CHARA(), "slot0_level", "slot1_level", "slot2_level", "slot3_level", "slot4_level", "slot5_level"],
    )
    add(
        "scena",
        "Sora_SetSlotQuartz",
        [
            CHARA(),
            ITEM("quartz0_id"),
            ITEM("quartz1_id"),
            ITEM("quartz2_id"),
            ITEM("quartz3_id"),
            ITEM("quartz4_id"),
            ITEM("quartz5_id"),
            "free",
        ],
    )
    add_many("scena", ["UnEquipALLChr", "UnEquipExceptWeaponChr"], [CHARA()])

    # npc_setting.lua
    add_many("scena", ["AniMobIdleTesuri", "AniMobIdleTesuri2"], ["rot_x"])
    add_many(
        "scena",
        [
            "ChickenProc",
            "ChikenFreeMove",
            "MARIELLE_camera_move",
            "npc_camera_move",
            "npc_clean_move",
            "npc_clean_move2",
            "npc_free_move",
        ],
        ["radius"],
    )
    add("scena", "npc_free_move_pos", ["center_x", "center_y", "center_z", "radius"])
    add("scena", "PigeonProc", ["flag_id"])
    add("scena", "SeagullProc", ["trigger_distance"])

    # sound.lua
    add("scena", "ChangeEnvSE", ["next_env_se_id", "prev_env_se_id"])
    add("scena", "EnvSESelect", ["env_se_id"])
    add("scena", "EvAnySE_LOOP", ["se_id", "volume_offset", "delay", "interval"])
    add_many(
        "scena",
        [
            "EvApplauseSELoop",
            "EvApplauseSELoop_4",
            "EvFootSERain",
            "EvFootSE_01",
            "EvFootSE_01_Far",
            "EvFootSE_02",
            "EvFootSE_02_EV",
            "EvFootSE_03",
            "EvFootSE_04",
            "EvFootSE_04B",
            "EvFootSE_05_58_01",
            "EvFootSE_06",
            "EvFootSE_07",
            "EvFootSE_08",
            "EvFootSE_ROLENT",
            "EvKeireiSE",
            "Ev_02_07_02_FOOT",
            "Ev_04_99_01_FLAP_SE",
        ],
        ["volume_offset", "interval"],
    )
    add_many("scena", ["EvFootSE_01_3D", "EvFootSE_02_3D"], [CHARA(), "volume_offset", "interval"])
    add("scena", "EvFlapSingleLoopSE", ["volume_offset", "interval", "delay", "pitch"])
    add("scena", "EvSingleFootSE_01", ["se_id", "volume_offset", "interval", "count"])
    add("scena", "EvSingleFootSE_END", ["volume_offset", None, "delay"])
    add_many(
        "scena",
        ["EvTimingSE_01", "EvTimingSE_EV", "EvWhileSE"],
        ["delay", "se_id", "volume_offset", "attack", "pan", "pitch"],
    )
    add("scena", "EvTimingSE_f", ["delay_frames", "se_id", "volume_offset", "attack", "pan", "pitch"])
    add("scena", "EvTimingStopSE_01", ["delay", "se_id", "fade_time"])
    add("scena", "EventBeginSound", ["event_id"])
    add("scena", "EyecatchSoundStop", ["keep_bgm"])
    add("scena", "InitBGM", ["bgm_id"])
    add("scena", "PlayBGM", ["bgm_id", "fade_time", "line", "volume_offset", "start_sample", "channel"])
    add("scena", "SOUND_PLAY_BGM", ["bgm_id", "fade_time", "line", "volume_offset", "start_sample", "channel", "thread_slot"])
    add("scena", "PlayEnvSeEvent", ["env_se_id"])
    add("scena", "PlayEnvSeEventLate", ["delay", "env_se_id"])
    add("scena", "PlayEnvSeEventLate02", ["delay"])
    add("scena", "PortraitSound", ["bgm_volume", "se_volume", "duration"])
    add("scena", "StopEnvSe", ["duration"])

    # system.lua
    add("scena", "BraveAttackRushVoice", [CHARA("attacker_id"), CHARA("partner_id"), "delay_offset"])
    add("scena", "CookPlay", [CHARA()])
    add(
        "scena",
        "EFFECT_PLAY_CHR",
        [
            CHARA("owner_id"),
            "slot",
            "effect_id",
            CHARA("target_id"),
            "offset_x",
            "offset_y",
            "offset_z",
            "rot_x",
            "rot_y",
            "rot_z",
            "scale_x",
            "scale_y",
            "scale_z",
            "start_time",
            "node_name",
            "flags",
        ],
    )
    add("scena", "ExecuteEventNext", ["next_id", "no_fade"])
    add_many(
        "scena",
        ["FC_Headno", "FC_Headyes", "FC_look_dir_AroundL", "FC_look_dir_AroundR"],
        ["speed", "angle_scale", "pitch_offset", "yaw_offset"],
    )
    add("scena", "FindQuestMonster", ["quest_id"])
    add(
        "scena",
        "MayaEventImpactFrame",
        ["time_scale", CHARA("chara0"), CHARA("chara1"), CHARA("chara2"), CHARA("chara3"), CHARA("chara4")],
    )
    add_many("scena", ["MoveCar_1_1_Lane", "MoveCar_2_2_Lane", "MoveCar_3_3_Lane"], ["lane_mode", "start_distance"])
    add("scena", "OnBooksNoteClose", [ITEM("book_item_id"), None, ITEM("reward_item_id"), None])
    add("scena", "OnChangePlace", ["prev_place_id", "next_place_id"])
    add("scena", "OnCheckTalkMode", [CHARA()])
    add("scena", "OnEventBegin", ["event_id", "keep_bgm"])
    add("scena", "OnEventEndMapChange", ["spot_id"])
    add("scena", "OnEventFinalize", ["keep_argument"])
    add("scena", "OnEventNext", ["next_id", "no_fade"])
    add("scena", "OnGeneralEventBegin", ["use_cinema_frame", "camera_mode", "cam_time_scale"])
    add("scena", "OnGeneralEventEnd", ["use_cinema_frame", "camera_mode", "cam_time_scale"])
    add("scena", "OnItemCountChanged", [ITEM()])
    add("scena", "OnLeaderChanged", [CHARA()])
    add("scena", "OnQuestAddBP", ["quest_id", "amount"])
    add("scena", "OnQuestEnd", ["quest_id", "play_voice"])
    add("scena", "OnQuestEndBattle", ["quest_id"])
    add("scena", "OnQuestFailed", ["quest_id"])
    add("scena", "OnShopGetItem", [ITEM(), None, None])
    add("scena", "OnShopOpen", ["shop_id", None])
    add("scena", "OnStopperBegin", [CHARA()])
    add("scena", "OnTalkBegin", ["flags", "shop_id", "cam_distance"])
    add("scena", "OnTalkBeginCam", ["flags", "shop_id", "cam_distance", "cam_height"])
    add("scena", "OnTalkEnd", ["flags"])
    add("scena", "OnTalkEndCam", ["shop_id"])
    add("scena", "PlayFoodEatVoice", [CHARA(), ITEM(), None, None])
    add("scena", "PlayQuestCompleteVoice", ["quest_id"])
    add("scena", "PlayReportVoice", ["kind", "mode"])
    add("scena", "QUEST_END", ["quest_id", "play_voice"])
    add("scena", "QuestFailedProcess", ["quest_id"])
    add("scena", "RegisterBook", [ITEM()])
    add("scena", "RestShopProcess", ["cost"])
    add("scena", "SetMonoToneFilterPresetParam", ["preset_id", "duration", CURVE()])
    add("scena", "SetShopByeVoice", ["shop_id"])
    add("scena", "SetTalkFlag", ["flag_id"])
    add("scena", "SetupShopCamera", ["shop_id"])
    add("scena", "ShopMenuOpen", ["shop_id"])
    add("scena", "SpecialResultCameraThread", [CHARA()])
    add("scena", "SpecialResultProcess", [CHARA("chara0"), CHARA("chara1"), CHARA("chara2"), CHARA("chara3")])
    add("scena", "StopperBack", ["yaw", "event_box_index"])
    add("scena", "StopperPlay", ["avoice_id", "yaw", "event_box_index"])
    add("scena", "TutorialOrbmentQuatzEditChr", [CHARA()])
    add("scena", "UnLockRecipe", [ITEM()])
    add("scena", "UsePortraitItem", [ITEM()])
    add_many("scena", ["WarpChrIn", "WarpChrOut"], ["delay", "effect_id"])

    # Top repeated scena/ wrappers across map/event scripts
    add_many("scena", ["CHR_DISABLE", "CHR_ERASE", "CHR_SHOW"], [CHARA()])
    add_many(
        "scena",
        ["CHR_HEAD_AROUND_L", "CHR_HEAD_NO", "CHR_HEAD_YES"],
        [CHARA(), "speed", "angle_scale", "pitch_offset", "yaw_offset"],
    )
    add("scena", "CHR_MOVE_TURN_WALK", [CHARA(), "x", "y", "z", "turn_angle", "turn_speed", "speed"])
    add("scena", "CROSS_FADE", ["duration"])
    add("scena", "DOF_ON", ["focus_far", "focus_near"])
    add("scena", "EVENT_END_BTL", ["area_name", "script_name", "flags", "next_event_id"])
    add("scena", "ITEM_ADD_MASSAGE2", ["prefix_text", None, ITEM(), "suffix_text", "work_id"])
    add("scena", "MAPOBJ_DISABLE", ["obj_name"])
    add("scena", "OBJ_DOOR_ANI", ["obj_name", "anim_name", "fade_time"])
    add("scena", "PlayTournamentEffect", ["skip_intro"])
    add_many("scena", ["REINIT_MAPOBJ_GROUP_LOAD", "REINIT_MAPOBJ_GROUP_NOLOAD"], ["group_name"])
    add("scena", "ST_PLAY", ["avoice_id", "yaw", None])

    # =========================================================================
    # 5. ani/ — C++ CallAniFunction callbacks, `this` callbacks, and core
    #           battle animation scripts (btlcom, btlmagic, btlsupport, chr_combi)
    # =========================================================================
    # Universal 1-param `blend` animation callbacks (C++ / `this` / shared)
    add_many(
        "ani",
        [
            "AniAfter",
            "AniBtlArmed",
            "AniBtlArts",
            "AniBtlAttack",
            "AniBtlAttack2",
            "AniBtlBackRolling",
            "AniBtlChangeCharaIn",
            "AniBtlChangeCharaOut",
            "AniBtlCounterAttack",
            "AniBtlCraft01",
            "AniBtlCraft02",
            "AniBtlCraft03",
            "AniBtlDamage",
            "AniBtlDamageAria",
            "AniBtlDamageWeak",
            "AniBtlDash",
            "AniBtlDead",
            "AniBtlDisarm",
            "AniBtlEscape",
            "AniBtlItem",
            "AniBtlKnockDown",
            "AniBtlKnockDownEnd",
            "AniBtlKnockDownLoop",
            "AniBtlRolling",
            "AniBtlSleep",
            "AniBtlStartBackStep",
            "AniBtlStartExpand",
            "AniBtlStopRun",
            "AniBtlStun",
            "AniBtlStunEnd",
            "AniBtlSupportGuard",
            "AniBtlTurnL",
            "AniBtlTurnR",
            "AniBtlWait",
            "AniBtlWalk",
            "AniBtlWalkBack",
            "AniBtlWalkLeft",
            "AniBtlWalkRight",
            "AniBtlWeak",
            "AniCampBtlWait",
            "AniCampWait",
            "AniChargeAttackEntry",
            "AniDamage",
            "AniDamageSmall",
            "AniDash",
            "AniDead",
            "AniFieldAttack",
            "AniFieldAttack2",
            "AniFieldAttack3",
            "AniFieldAttackEntry",
            "AniFieldAttackJump",
            "AniFieldChargeAttack",
            "AniHit",
            "AniRun",
            "AniRunEnd",
            "AniSprint",
            "AniStopRun",
            "AniSwim",
            "AniTurnL",
            "AniTurnR",
            "AniWait",
            "AniWalk",
            "AniWalkBack",
        ],
        ["blend"],
    )

    # Universal 3-param `(blend, speed, flags)` C++ CallAniFunction callbacks
    add_many(
        "ani",
        [
            "AniAttachEqu0330",
            "AniAttachOrbmentAria",
            "AniAttachPhone",
            "AniBtlAria",
            "AniBtlCharge",
            "AniBtlDamageWeak",
            "AniBtlDead",
            "AniBtlDisarmShort",
            "AniBtlRun",
            "AniBtlSupportGuard",
            "AniBtlTurnLLever",
            "AniBtlTurnRLever",
            "AniDead",
            "AniDoorOpenLeftArm",
            "AniDoorOpenRightArm",
            "AniEvArmed",
            "AniEvAttack1",
            "AniEvAttack2",
            "AniEvDisarm",
            "AniFall",
            "AniFieldAttack",
            "AniFieldCombiAttackSingle",
            "AniFieldSuicide",
            "AniLadderDown",
            "AniLadderDownEnd",
            "AniLadderDownStart",
            "AniLadderUp",
            "AniLadderUpEnd",
            "AniLadderUpStart",
            "AniLand",
            "AniMgFish",
            "AniMgFishEnd",
            "AniMgFishHitting",
            "AniMgFishResult",
            "AniMgFishStart",
            "AniRunEnd",
            "AniTurnL",
            "AniTurnL140",
            "AniTurnL140Walk",
            "AniTurnL35",
            "AniTurnL70Walk",
            "AniTurnLLever",
            "AniTurnR",
            "AniTurnR140",
            "AniTurnR140Walk",
            "AniTurnR35",
            "AniTurnR70Walk",
            "AniTurnRLever",
            "AniWalkBack",
            "AniWalkEnd",
            "AniWalkStart",
        ],
        ["blend", "speed", "flags"],
    )

    # Other `this` & shared ani/ callbacks
    add("ani", "AdjustBlend", ["blend", "default_blend"])
    add("ani", "AdjustSpeed", ["speed"])
    add_many("ani", ["AdjustSitHeight", "AdjustSitHeightOff", "AdjustSitHeightOffDelCon"], ["duration"])
    add("ani", "AniAttachFaceColor", ["attach_id"])
    add("ani", "AniBtlArtsStEquip", ["blend", "speed"])
    add("ani", "AniBtlAttack", ["blend", None])
    add("ani", "AniBtlBuffEffect", ["is_buff"])
    add("ani", "AniBtlBuffEffect", ["is_buff", "offset_x", "offset_y", "offset_z"])
    add("ani", "AniBtlDamageWeak", ["blend", "flags"])
    add("ani", "AniBtlDead", ["blend", "speed", "flags", "force_ally_voice"])
    add("ani", "AniBtlSupportAttack", [None, "timing", None, "use_dash", None, None, "voice_mode"])
    add("ani", "AniBtlSupportUniquesSimple", ["cam_in_duration", "cam_out_duration"])
    add("ani", "AniBtlVoiceDamage", ["flags"])
    add("ani", "AniRun", ["blend", "speed"])
    add_many(
        "ani",
        ["AniTurnClipWithMotionMode", "AniWaitClipWithMotionMode", "AniWalkClipWithMotionMode"],
        ["blend", "loop"],
    )
    add("ani", "AniVoiceFieldChange", ["voice_id0", "voice_id1"])
    add("ani", "CommonSetMotionSpeedMem", ["speed"])
    add("ani", "DynamicJointOffLow", ["duration"])
    add("ani", "DynamicJointOffLow", ["duration", "use_chair_collider"])
    add("ani", "DynamicJointOffLow", ["duration", None, None, "use_chair_collider"])
    add("ani", "DynamicJointOn", ["duration"])
    add_many("ani", ["AniLadderDown", "AniLadderUp", "AniLadderUpEnd"], ["blend", "speed", "flags", "ladder_arm"])
    add(
        "ani",
        "AniFieldAttackOmen",
        [
            "wait_clip",
            "attack_clip",
            "blend",
            "flags",
            "wait_speed",
            "attack_speed",
            "charge_frames",
            "effect_scale",
            "node_name",
            "start_frame",
            None,
        ],
    )

    # ani/btlcom.lua, btlmagic.lua, btlsupport.lua, chr_combi.lua
    add_many(
        "ani",
        ["AniBigMonsDeadEffect", "AniMonsDeadEffect"],
        ["blend", "effect_scale", "offset_y", "offset_z", "node_name", "damage_clip", "weak_damage_clip", "aria_damage_clip"],
    )
    add("ani", "AniBtlAbsorb", ["absorb_type", "use_camera", "cam_dist_offset"])
    add_many("ani", ["AniBtlHPAbsorb", "AniBtlEPAbsorb", "AniBtlCPAbsorb"], ["use_camera", "cam_dist_offset"])
    add("ani", "AniBtlAria", ["blend", "flags", "voice_id0", "voice_id1"])
    add("ani", "AniBtlAriaEffectPlay", [CHARA()])
    add("ani", "AniBtlAriaMon", [None, "flags", "offset_x", "offset_y", "offset_z", "scale"])
    add("ani", "AniBtlAriaOrbEffectOn", ["mode", CHARA()])
    add("ani", "AniBtlArts", ["wait_frame", "scale", "offset_y"])
    add_many(
        "ani",
        [
            "AniBtlArtsBegin",
            "AniBtlArtsEnd",
            "AniBtlBraveAttackBegin",
            "AniBtlBraveAttackEnd",
            "AniBtlSpecialArtsBegin",
            "AniBtlSupportAblBegin",
        ],
        ["flags"],
    )
    add("ani", "AniBtlSupportAblEnd", ["flags", "reset_camera"])
    add("ani", "AniBtlArtsMon", ["offset_x", "offset_y", "offset_z", "scale"])
    add("ani", "AniBtlAvoidEffect", ["offset_x", "offset_y", "offset_z", "scale", "alpha"])
    add(
        "ani",
        "AniBtlBackRolling",
        ["blend", None, "voice_id0", "voice_id1", "move_scale", "eff0_offset_z", "eff1_offset_z", "frame_offset", "mode"],
    )
    add(
        "ani",
        "AniBtlRolling",
        ["blend", "se_id", "voice_id0", "voice_id1", "eff_offset_z", "end_frame", "frame_offset", None],
    )
    add("ani", "AniBtlBluffCommon", ["mode", "use_camera", "wait_seconds"])
    add("ani", "AniBtlBluffExitCommon", ["force_wait", "wait_seconds"])
    add_many(
        "ani",
        ["AniBtlBraveAttackBurst", "AniBtlBraveAttackFullBurst", "AniBtlBraveAttackBurstVoice"],
        [CHARA("chara0"), CHARA("chara1"), CHARA("chara2"), CHARA("chara3")],
    )
    add_many(
        "ani",
        ["AniBtlBraveAttackChase", "AniBtlBraveAttackRush", "AniBtlBraveAtkFullBurstCutin"],
        [CHARA("chara0"), CHARA("chara1")],
    )
    add("ani", "AniBtlCombiCraft00EstelleJoshua", [CHARA("chara0"), CHARA("chara1"), CHARA("target_id")])
    add("ani", "AniBtlBraveAttackCutinSetup", ["camera_id"])
    add("ani", "AniBtlBraveAttackEffect", ["effect_type"])
    add_many("ani", ["AniBtlBraveFullBurstAttackVoice", "AniBtlBraveFullBurstLateChrHide"], [CHARA()])
    add_many(
        "ani",
        ["AniBtlBraveBurstCutin", "AniBtlBraveFullBurstCutin"],
        ["offscreen_id", "player_index", "cutin_id", "member_count", "slot_index", "effect_id", None],
    )
    add(
        "ani",
        "AniBtlBraveAtkBurstCutin",
        ["is_full_burst", "view", "player_index", "effect_id", "total_time", "rise_time", "exit_time", "rise_y", "start_y", "exit_y"],
    )
    add("ani", "AniBtlCharge", ["blend", "flags", "voice_id0", "voice_id1"])
    add("ani", "AniBtlChargeMon", ["blend", "flags"])
    add_many("ani", ["AniBtlConditionCantAction", "AniBtlConditionEndEffect"], ["condition_id"])
    add("ani", "AniBtlConditionEffect", ["condition_id", None, None, "play_se"])
    add("ani", "AniBtlConditionEffectHide", [CHARA(), "fade_time"])
    add("ani", "AniBtlConditionEffectShow", [CHARA(), None, None])
    add_many(
        "ani",
        [
            "AniBtlConditionConfusion",
            "AniBtlConditionDarkness",
            "AniBtlConditionDeath",
            "AniBtlConditionDebuffAura",
            "AniBtlConditionFire",
            "AniBtlConditionFreeze",
            "AniBtlConditionPoison",
            "AniBtlConditionRageBoost",
            "AniBtlConditionSealArts",
            "AniBtlConditionSealCraft",
            "AniBtlConditionSleep",
            "AniBtlConditionStone",
        ],
        [CHARA(), "play_se"],
    )
    add_many(
        "ani",
        [
            "AniBtlConditionFire",
            "AniBtlConditionFreeze",
            "AniBtlConditionPoison",
            "AniBtlConditionSealArts",
            "AniBtlConditionSealCraft",
        ],
        ["play_se"],
    )
    add("ani", "AniBtlConditionSleep", [CHARA()])
    add("ani", "AniBtlConditionOverDrive", [CHARA(), "play_se", "condition_id"])
    add("ani", "AniBtlConditionReset", ["stop_mode"])
    add("ani", "AniBtlConditionStun", [CHARA(), "play_se", "is_field"])
    add("ani", "AniBtlCraftBegin", ["hide_duration", "keep_others"])
    add("ani", "AniBtlCraftEnd", [None, "end_flags"])
    add("ani", "AniBtlCraftEndMonster", ["keep_camera"])
    add("ani", "AniBtlCraftPreEnd", ["duration"])
    add("ani", "AniBtlDamageTargets", ["apply_damage", "play_anime", "effect_slot", "sort_mode"])
    add_many("ani", ["AniBtlHideCharaArtsEffect", "AniBtlHideCharaEffect"], ["flags", None])
    add_many(
        "ani",
        ["AniBtlHideOthers", "AniBtlHideSelfOthers", "AniBtlShowOthers", "AniBtlShowSelfOthers", "AniBtlPauseFilterOff"],
        ["duration"],
    )
    add(
        "ani",
        "AniBtlHitEffect",
        [
            "effect_slot",
            "effect_id",
            CHARA("target_id"),
            "node_name",
            "attach_id",
            "scale",
            "rand_range",
            "vibrate_mode",
            "rot_x",
            "rot_y",
            "rot_z",
            "offset_y",
            "flags",
        ],
    )
    add(
        "ani",
        "AniBtlItem",
        ["blend", "speed", None, "voice_id", "offset_x", "offset_y", "offset_z", "use_frame", "end_frame"],
    )
    add_many("ani", ["AniBtlMonsResize", "AniBtlMonsResizeReset"], [CHARA()])
    add("ani", "AniBtlMoveCamera", [CHARA(), "duration"])
    add("ani", "AniBtlMoveSkill", ["is_instant", "stop_distance"])
    add("ani", "AniBtlSCraftCutin", ["rot_x", "rot_y", "rot_z", "red", "green", "blue"])
    add("ani", "AniFieldAria", ["blend", None, "voice_id0", "voice_id1"])
    add("ani", "AniFieldAttackChase", [None, "speed"])
    add("ani", "AniFieldHitStop", ["frames", None])
    add("ani", "AniFieldLand", ["offset_z", "offset_x", "scale"])
    add("ani", "AniFieldMonsZanzouCreate", [CHARA("clone_id")])
    add("ani", "CheckFieldAttackJump", ["frames", None])
    add("ani", "ChrGetDistance", [CHARA("chara_a"), CHARA("chara_b")])
    add_many(
        "ani",
        ["ArtsDamage", "CraftDamage"],
        ["effect_slot", "effect_scale", "vibrate_mode", "vibrate_offset", "use_hit_stop"],
    )
    add(
        "ani",
        "ImpactFrame",
        [
            "time_scale",
            "alpha_scale",
            "use_mask",
            "red",
            "green",
            "blue",
            CHARA("owner_id"),
            "include_targets",
            CHARA("extra0"),
            CHARA("extra1"),
            CHARA("extra2"),
        ],
    )
    add("ani", "ImpactFrameTest", ["enable", CHARA()])
    add("ani", "MapcolorBright", ["duration"])
    add("ani", "MapcolorDark", ["brightness", "duration"])
    add_many(
        "ani",
        [
            "OnFieldAttackDamageFlash",
            "OnFieldAttackDamageFlashCharge",
            "OnFieldAttackDamageFlashFollower",
            "OnFieldAttackHitCharge",
        ],
        [CHARA("target_id")],
    )
    add("ani", "OnFieldAttackMapHit", ["hit_x", "hit_y", "hit_z"])
    add_many(
        "ani",
        [
            "OnFieldAttackHitNormal",
            "OnFieldAttackHitHard",
            "OnFieldAttackReflect",
            "OnFieldAttackPartyAbsorbL",
            "OnFieldAttackPartyAbsorbLNonStop",
            "OnFieldAttackPartyAbsorbM",
            "OnFieldAttackPartyAbsorbMNonStop",
            "OnFieldAttackPartyAbsorbS",
            "OnFieldAttackPartyAbsorbSNonStop",
            "OnFieldAttackPartyAbsorbXL",
            "OnFieldAttackPartyAbsorbXLNonStop",
            "OnFieldAttackPartyBlowCharge",
            "OnFieldAttackPartyBlowChargeL",
            "OnFieldAttackPartyBlowChargeM",
            "OnFieldAttackPartyBlowChargeS",
            "OnFieldAttackPartyBlowChargeSp",
            "OnFieldAttackPartyBlowChargeXL",
            "OnFieldAttackPartyBlowL",
            "OnFieldAttackPartyBlowLNonStop",
            "OnFieldAttackPartyBlowM",
            "OnFieldAttackPartyBlowMHitStopStrong",
            "OnFieldAttackPartyBlowML",
            "OnFieldAttackPartyBlowMNonStop",
            "OnFieldAttackPartyBlowS",
            "OnFieldAttackPartyBlowSNonStop",
            "OnFieldAttackPartyBlowSS",
            "OnFieldAttackPartyBlowXL",
            "OnFieldAttackPartyBlowXL2",
            "OnFieldAttackPartyBlowXLNonStop",
            "OnFieldAttackPartyShotCharge",
            "OnFieldAttackPartyShotL",
            "OnFieldAttackPartyShotM",
            "OnFieldAttackPartyShotS",
            "OnFieldAttackPartyShotSHitStop",
            "OnFieldAttackPartyShotSS",
            "OnFieldAttackPartyShotXL",
            "OnFieldAttackPartyShotXLHitStop",
        ],
        [CHARA("target_id"), "hit_x", "hit_y", "hit_z"],
    )
    add(
        "ani",
        "OnFieldAttackPartyBase",
        [
            CHARA("target_id"),
            "hit_x",
            "hit_y",
            "hit_z",
            "owner_hitstop_delay",
            "target_hitstop_delay",
            "hitstop_frames",
            "knockback_power",
            "knockback_duration",
            "vib_x",
            "vib_y",
            "vib_z",
            "vib_duration",
            "pad_left",
            "pad_right",
            "pad_duration",
        ],
    )
    add("ani", "PlayFielctAttackReflectEffect", ["rot_y"])
    add("ani", "PlayOriginalMotion", [CHARA()])
    add("ani", "ShowUnlockRecipeMessage", [ITEM()])
    add(
        "ani",
        "SortFullBurstChr",
        [CHARA("in0"), CHARA("in1"), CHARA("in2"), CHARA("in3"), "out0", "out1", "out2", "out3"],
    )
    add("ani", "TargetsSetAround", [CHARA("owner_id"), "radius", "center_x", "center_y", "center_z"])
    add("ani", "AniBtlArtsGetTargetMaxScale", ["out_scale"])
    add_many("ani", ["AniBtlArtsSupportCameraCut1", "AniBtlArtsSupportCameraCut2"], [None, "duration"])
    add("ani", "AniBtlLastAttack", ["is_last_attack"])
    add("ani", "AniBtlSupportAttack", ["ability_id"])
    add("ani", "AniBtlSupportBoost", ["ability_id", "skip_camera", CHARA("target_id")])
    add("ani", "AniBtlSupportRebirth", ["ability_id"])
    add("ani", "AniBtlSupportUnique", ["ability_key"])

    return entries


def _build_phase2_entries() -> List[Tuple[str, str, List[ParamEntry]]]:
    """Phase 2 template libraries (common, chrx000, chrx001, sound_ani) — 100% audited."""
    entries: List[Tuple[str, str, List[ParamEntry]]] = []

    def add(script_dir: str, func: str, params: List[ParamEntry]) -> None:
        entries.append((script_dir, func, params))

    def add_many(script_dir: str, funcs: Sequence[str], params: List[ParamEntry]) -> None:
        for fn in funcs:
            entries.append((script_dir, fn, list(params)))

    # 1. common / chrx000 / chrx001: 1,363 verified 3-param Ani*(blend, speed, flags) templates
    add_many("ani", ANI_TEMPLATE_3PARAM, ["blend", "speed", "flags"])

    # 2. common / chrx000 / chrx001: audited non-3-param utilities & helpers
    add("ani", "Abs", ["value"])
    add_many(
        "ani",
        [
            "AniAttachFaceEyeGuru",
            "AniAttachFaceEyeKira",
            "AniAttachFaceEyeKu",
            "AniAttachFaceEyeShock",
            "AniAttachFaceEyeTears",
        ],
        ["attach_id"],
    )
    add_many(
        "ani",
        [
            "AniEvDeskSitDown",
            "AniEvDeskStandUp",
            "AniEvpReiEnd",
            "AniEvpTeburi",
            "AniEvpToridasiEnd",
            "AniEvpToridasiKamiEnd",
            "AniEvpWatasuEnd",
            "AniEvpWatasuKamiEnd",
        ],
        ["blend", "speed", "flags", None],
    )
    add_many(
        "ani",
        [
            "AniEvKaiwaSimpleEndHook",
            "AniEvWaraiEndHook",
            "SitHanyoEndHook",
            "StandHanyoEndHook",
            "StopSlot1",
        ],
        ["fade_time"],
    )
    add_many(
        "ani",
        [
            "AniSitDesk",
            "AniSitWait",
            "AniWait1to2",
            "AniWait2",
            "AniWait2Play",
            "AniWait2edPlay",
            "AniWait2stPlay",
            "AniWait2to1",
        ],
        ["blend"],
    )
    add_many("ani", ["DynamicJointOff", "FootIKOff", "FootIKOn", "FootPinOff", "FootPinOn"], ["duration"])
    add("ani", "GetAngleAtFrameTurn140", ["frame"])
    add("ani", "LockBackHair", ["state"])
    add("ani", "ResetRotateAniParam", ["node_name", "param_key", "duration"])
    add("ani", "SetRotateAniParam", ["node_name", "param_key", "duration", "scale_x", "scale_y", "scale_z"])
    add(
        "ani",
        "AniEvStandHanyoEd",
        [
            "clip_name",
            "blend",
            "speed",
            "flags",
            "end_hook",
            "end_wait_frame",
            "use_foot_ik",
            None,
            None,
            None,
            None,
            None,
            None,
            None,
            None,
            "start_frame",
        ],
    )
    add(
        "ani",
        "AniEvStandHanyoLp",
        [
            "clip_name",
            "blend",
            "speed",
            "flags",
            "end_hook",
            "use_foot_ik",
            None,
            None,
            None,
            None,
            None,
            None,
            "alt_clip_name",
        ],
    )
    add(
        "ani",
        "AniEvStandHanyoPlayToWait",
        [
            "clip_name",
            "blend",
            "speed",
            "flags",
            "end_hook",
            "end_wait_frame",
            "use_foot_ik",
            None,
            None,
            None,
            None,
            None,
            None,
            "ik_duration",
        ],
    )
    add(
        "ani",
        "AniEvStandHanyoSt",
        [
            "start_clip",
            "loop_clip",
            "blend",
            "speed",
            "flags",
            "end_hook",
            "end_wait_frame",
            "use_foot_ik",
            None,
            None,
            None,
            None,
            None,
            None,
            None,
            None,
            None,
            None,
            None,
            "se_id",
            None,
            None,
            "attach_node",
            "alt_start_clip",
            "alt_loop_clip",
        ],
    )
    add("ani", "ArmIKWork", ["flags", None, None, "duration", None, None, None, None])

    # 3. sound_ani.lua: audited battle SE & voice helpers
    add_many("ani", SOUND_ANI_1P_PHASE, ["phase_id"])
    add_many("ani", SOUND_ANI_2P_ACTION_DELAY, ["action_id", "delay_frames"])
    add_many("ani", SOUND_ANI_2P_ACTION_START, ["action_id", "start_frame"])
    add_many("ani", list(SOUND_ANI_2P_ACTION_ONLY) + ["SeBattleMon5103"], ["action_id", None])
    add("ani", "AniVoiceBurstFinal", [CHARA()])
    add("ani", "SeBattleWaitingVoice", ["mode"])
    add("ani", "SeGimSlide", ["slide_id"])
    add("ani", "SeBattleGetModule", [CHARA(), "action_id"])
    add_many("ani", ["SeBattleGetModuleVoice", "SeBattleStartScraft"], [CHARA()])
    add("ani", "SeBattleSetModule", ["module_id"])
    add("ani", "SeBattleSetModuleFlag", ["index", "bits", "enable"])
    add_many(
        "ani",
        ["SeBattleSetCompressor", "SeBattleSetDelay", "SeBattleSetEnvse", "SeBattleSetReverb", "SeBattleSetVolume"],
        ["preset_id", "duration"],
    )
    add("ani", "SeBattleSetFilter", ["preset_id", None])
    add_many("ani", ["SeGimM2200", "SeGimM2310", "SeGimM3300", "SeGimM7500"], ["volume_offset", "pitch", "channel", "group_id"])
    add_many("ani", ["SeBattlePlaySe", "SeBattlePlaySe2d"], ["se_id", "channel", "volume_offset", "attack", "pitch"])
    add("ani", "SeBattleSub0003", ["se_id", "volume_offset", "count", "interval_frames", "channel", "group_id"])
    add(
        "ani",
        "SeGimSlideStop",
        ["se_id", "volume_offset", "pitch", "fade_duration", "play_stop_se", "group_id", "channel", "thread_slot"],
    )
    add(
        "ani",
        "SeGimSlideLoop",
        ["se_id", "x", "y", "z", "range", "volume_offset", "channel", "group_id", "pitch"],
    )

    return entries


def build_all_signatures() -> List[ScriptFunctionSignature]:
    raw = _build_phase1_entries() + _build_phase2_entries()
    sigs: List[ScriptFunctionSignature] = []
    for sdir, fn, params in raw:
        sigs.append(
            ScriptFunctionSignature(
                script_dir=sdir,
                func=fn,
                params=tuple(ScriptParamSpec.from_value(p) for p in params),
            )
        )
    sigs.sort(key=lambda s: (s.script_dir, s.func, len(s.params)))
    return sigs


def verify_against_vanilla(sigs: Sequence[ScriptFunctionSignature], vanilla_dir: str) -> None:
    if not os.path.isdir(vanilla_dir):
        print(f"Skipping vanilla cross-check (dir not found: {vanilla_dir})")
        return
    def_re = re.compile(r"^function\s+([A-Za-z_][A-Za-z0-9_]*)\(([^)]*)\)", re.M)
    existing: Dict[Tuple[str, str, int], int] = defaultdict(int)
    for path in glob.glob(os.path.join(vanilla_dir, "**", "*.lua"), recursive=True):
        rel = os.path.relpath(path, vanilla_dir).replace("\\", "/")
        parts = rel.split("/")
        sdir = parts[1] if len(parts) >= 3 else ""
        src = open(path, encoding="utf-8").read()
        for m in def_re.finditer(src):
            ps = m.group(2).strip()
            if not ps:
                continue
            pc = len([p for p in ps.split(",") if p.strip()])
            existing[(sdir, m.group(1), pc)] += 1

    missing = []
    matched_defs = 0
    for s in sigs:
        if s.script_dir == "*":
            cnt = sum(c for (sd, fn, pc), c in existing.items() if fn == s.func and pc == len(s.params))
        else:
            cnt = existing.get(s.key, 0)
        if cnt == 0:
            missing.append(f"{s.script_dir}/{s.func}({len(s.params)})")
        else:
            matched_defs += cnt
    if missing:
        raise RuntimeError(f"Curated entries not found in vanilla scripts ({len(missing)}): {missing[:20]}")
    print(f"Vanilla cross-check OK: all {len(sigs)} curated signatures exist (covering {matched_defs} function definitions)")


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Build and validate games/sora1st/script_functions.json")
    parser.add_argument(
        "--vanilla-dir",
        default=None,
        help="Optional directory of decompiled .lua scripts to verify all curated entries exist",
    )
    args = parser.parse_args(argv)

    profile_dir = GAME_DIR
    out_path = os.path.join(profile_dir, "script_functions.json")

    sigs = build_all_signatures()

    # Validate against game profile, enums, and schema rules
    profile = load_game_profile("sora1st")
    reg = CommandRegistry.load(os.path.join(profile_dir, "commands.json"), profile=profile)
    cmd_sigs = load_signatures(os.path.join(profile_dir, "signatures.json"))
    enums = load_enums(os.path.join(profile_dir, "enums.json"))
    locales = load_locales(os.path.join(profile_dir, "i18n"))

    errors = validate_game_data(
        profile,
        reg.entries,
        cmd_sigs,
        locales,
        enums=enums,
        script_functions=sigs,
        require_complete=True,
        forbid_generic_args=True,
    )
    if errors:
        print(f"Validation FAILED with {len(errors)} error(s):", file=sys.stderr)
        for err in errors[:30]:
            print(f"  - {err}", file=sys.stderr)
        return 1

    if args.vanilla_dir:
        verify_against_vanilla(sigs, args.vanilla_dir)

    payload = {
        "version": 1,
        "functions": [s.to_dict() for s in sigs],
    }
    encoded = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"

    for pat in (r"0x140[0-9A-Fa-f]{5,6}", r"\.i64\b", r"\.(cpp|hpp)\b"):
        if re.search(pat, encoded):
            raise RuntimeError(f"Sanity check failed: found forbidden pattern '{pat}' in output")

    with open(out_path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(encoded)

    total_slots = sum(len(s.params) for s in sigs)
    named_slots = sum(1 for s in sigs for p in s.params if p.name is not None)
    null_slots = total_slots - named_slots
    print(
        f"Wrote {out_path}: {len(sigs)} curated signatures "
        f"({named_slots} named params, {null_slots} explicit null slots)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
