"""Curated engine enum definitions and signature bindings for sora1st.

Every enum name, numeric value, and bit position here is directly verified against
the engine implementation. Data-table IDs (items, skills, NPCs, etc.) are NOT placed
here; item IDs are annotated via inline comments from t_item.tbl during decompilation.
"""

from __future__ import annotations

from typing import Any, Dict, List, Tuple


def _ev(name: str, value: int, zh: str, en: str) -> Tuple[str, int, str, str]:
    return (name, value, zh, en)


# enum_name -> {
#   "is_flags": bool,
#   "zh": str,
#   "en": str,
#   "values": [(member_name, int_val, zh_doc, en_doc), ...],
#   "codes_with_arg": [...],   # optional: variadic codes consuming the next integer arg
#   "item_arg_codes": [...],   # optional: variadic codes whose next integer arg is an item ID
# }
ENUMS: Dict[str, Dict[str, Any]] = {
    "mes_code": {
        "is_flags": False,
        "zh": "消息文本内嵌控制码（用于 `sora.mes.message` / `talk` / `popup` 变参）",
        "en": "Inline message control codes for sora.mes.message / talk / popup variadic arguments",
        "codes_with_arg": [11, 12, 17, 18, 21, 23],
        "item_arg_codes": [17],
        "values": [
            _ev("SUBTITLE_WHITE_OUTLINE", 7, "字幕启用白边描边", "Enable white outline on subtitles"),
            _ev("NO_AUTO_CLOSE", 8, "禁止消息窗口自动关闭", "Disable automatic window closing"),
            _ev("SILENT", 9, "关闭文字逐字打字音效", "Mute text typewriter sound effect"),
            _ev("NEWLINE", 10, "插入换行符 (\\n)", "Insert line break (\\n)"),
            _ev("VOICE", 11, "播放 2D 角色语音（消耗后 1 个整数参数: voice_id）", "Play 2D voice clip (consumes next integer: voice_id)"),
            _ev("VOICE_3D", 12, "播放 3D 空间角色语音（消耗后 1 个整数参数: voice_id）", "Play 3D spatialized voice clip (consumes next integer: voice_id)"),
            _ev("SILENT_DECIDE", 13, "关闭玩家确认翻页时的按键音效", "Mute confirm/advance sound effect"),
            _ev("HIDE_POPUP", 14, "隐藏气泡框本体（或字幕关闭标记）", "Hide popup bubble frame (or subtitle closing flag)"),
            _ev("HIDE_NAME", 15, "隐藏说话人名称栏", "Hide speaker name plate"),
            _ev("INSTANT", 16, "瞬间显示整段文本（不逐字打出）", "Display entire text immediately without typewriter reveal"),
            _ev("ITEM", 17, "插入带图标的道具名称（消耗后 1 个整数参数: item_id）", "Insert formatted item icon and name (consumes next integer: item_id)"),
            _ev("NUMBER", 18, "插入半角十进制数字（消耗后 1 个整数参数: value）", "Insert half-width decimal number (consumes next integer: value)"),
            _ev("WHITE_OUTLINE", 19, "主对话框启用白边描边", "Enable white text outline in main message window"),
            _ev("MONO_FACE", 20, "气泡单色表情（或字幕备用样式框）", "Monochrome popup portrait (or alternate subtitle frame)"),
            _ev("SKILL", 21, "插入带图标的战技/魔法名称（消耗后 1 个整数参数: skill_id）", "Insert formatted skill/arts icon and name (consumes next integer: skill_id)"),
            _ev("NO_LOG", 22, "本条消息不记入对话履历", "Do not record this line in the message log"),
            _ev("FULLWIDTH_NUMBER", 23, "插入全角数字（韩文版除外；消耗后 1 个整数参数: value）", "Insert full-width decimal number except Korean (consumes next integer: value)"),
            _ev("CENTERED", 24, "文本居中对齐显示", "Center-align message text"),
            _ev("OPEN_CLOSE", 25, "气泡开合过渡标志", "Popup open/close transition flag"),
            _ev("FRAME_ALT", 26, "切换备用样式 1（气泡白字；后续 ITEM 改用颜色 6）", "Alternate frame style 1 (white popup text; subsequent ITEM uses color 6)"),
            _ev("KEEP_ICON", 27, "气泡关闭后保留角色头顶图标", "Keep overhead icon after popup closes"),
            _ev("FRAME_ALT2", 28, "切换备用样式 2（禁用自动推进；后续 ITEM 改用颜色 6）", "Alternate frame style 2 (disables auto-advance; subsequent ITEM uses color 6)"),
        ],
    },
    "curve": {
        "is_flags": False,
        "zh": "插值缓动曲线类型",
        "en": "Interpolation easing curve types",
        "values": [
            _ev("LINEAR", 0, "线性匀速插值", "Linear interpolation"),
            _ev("EASE_IN", 1, "缓入（先慢后快）", "Ease-in (slow start)"),
            _ev("EASE_OUT", 2, "缓出（先快后慢）", "Ease-out (slow finish)"),
            _ev("COSINE_IN_OUT", 3, "余弦缓入缓出（平滑起止）", "Cosine ease-in-out"),
            _ev("SINE_IN_OUT", 4, "正弦缓入缓出", "Sine ease-in-out"),
            _ev("STEP", 5, "阶跃跳变（无中间过渡）", "Step (instant jump)"),
            _ev("HERMITE", 6, "Hermite 曲线（相机 Keyframe 路径专用）", "Hermite curve (camera keyframe path)"),
            _ev("SPLINE", 7, "Spline 样条曲线（相机 Keyframe 路径专用）", "Spline curve (camera keyframe path)"),
        ],
    },
    "fade_mode": {
        "is_flags": False,
        "zh": "画面 Fade 淡入淡出样式模式",
        "en": "Screen fade style modes",
        "values": [
            _ev("BLACK", 0, "黑色遮罩淡入/淡出", "Fade to/from black"),
            _ev("WHITE", 1, "白色遮罩淡入/淡出", "Fade to/from white"),
            _ev("TARGET", 2, "截屏画面交叉混合渐变", "Cross-fade using captured screen target"),
        ],
    },
    "camera_part": {
        "is_flags": True,
        "zh": "相机通道位掩码（用于 `camera.wait` / `camera.pop_status`）",
        "en": "Camera channel bitmask for camera.wait and camera.pop_status",
        "values": [
            _ev("TARGET", 0x1, "注视目标点 (LookAt Target)", "Look-at target position"),
            _ev("EYE", 0x2, "相机视点位置 (Eye)", "Camera eye position"),
            _ev("ROTATION", 0x4, "相机旋转角 (Rotation)", "Camera rotation"),
            _ev("DISTANCE", 0x8, "相机视距 (Distance)", "Camera distance"),
            _ev("FOV", 0x10, "相机视野角 (FOV)", "Camera field of view"),
            _ev("ALL", 0xFFFF, "全部相机通道", "All camera channels"),
        ],
    },
    "event_mode": {
        "is_flags": False,
        "zh": "剧情事件与对话运行模式",
        "en": "Scripted event and talk modes",
        "values": [
            _ev("EVENT", 1, "标准剧情演出模式", "Standard cutscene event mode"),
            _ev("TALK", 2, "普通 NPC 对话模式", "Standard NPC talk mode"),
            _ev("TALK_CAMERA", 3, "带对话镜头的对话模式", "Talk mode with dialogue camera"),
            _ev("GENERAL_EVENT", 4, "通用剧情事件模式", "General event mode"),
            _ev("EVENT_KEEP_PARTY", 100, "剧情演出模式（保留当前队伍不隐藏）", "Cutscene event mode keeping active party visible"),
        ],
    },
    "async_mode": {
        "is_flags": False,
        "zh": "脚本异步块执行模式（用于 `sys.begin_async`）",
        "en": "Script asynchronous block execution modes for sys.begin_async",
        "values": [
            _ev("NONE", 0, "同步模式（无异步）", "Synchronous (non-async)"),
            _ev("NORMAL", 1, "常规异步执行模式", "Normal asynchronous execution"),
            _ev("LOADING", 2, "加载阶段异步执行模式", "Loading-phase asynchronous execution"),
        ],
    },
    "sys_info": {
        "is_flags": False,
        "zh": "系统状态与输入查询编号（用于 `sys.info`）",
        "en": "System state and input query IDs for sys.info",
        "values": [
            _ev("NONE", 0, "无查询（固定返回 0）", "No query (always returns 0)"),
            _ev("MOVING", 1, "玩家当前是否正在推摇杆/按键移动", "Whether player movement input is active"),
            _ev("MOVE_X", 2, "玩家移动输入水平分量 X", "Player movement horizontal input X"),
            _ev("MOVE_Y", 3, "玩家移动输入垂直分量 Y", "Player movement vertical input Y"),
            _ev("VOICE_LANGUAGE", 4, "当前设置的语音语言编号", "Current voice language setting ID"),
            _ev("APPLY_COSTUME", 5, "当前服装显示开关设置", "Current costume application setting"),
            _ev("TEXT_LANGUAGE", 6, "文本语言区分编号（用于字幕时长微调）", "Text language category ID (used for subtitle timing)"),
        ],
    },
    "chr_flag": {
        "is_flags": True,
        "zh": "角色状态标志位（用于 `chr.set_flag` / `reset_flag` / `check_flag` / `create`）",
        "en": "Character actor state flag bits",
        "values": [
            _ev("SILENT", 0x1, "静音并跳过常规更新、隐藏特效与头顶图标", "Mute voices, skip update, hide VFX and balloons"),
            _ev("HIDDEN", 0x2, "隐藏角色模型", "Hide character model"),
            _ev("NO_COLLISION", 0x4, "禁用角色碰撞体", "Disable character collision"),
            _ev("FREE_Y", 0x8, "允许 Y 轴自由上下移动（不强制贴地）", "Allow free vertical Y movement without ground snap"),
            _ev("NO_DISTANCE_FADE", 0x10, "禁用远距离淡出透明", "Disable distance-based alpha fading"),
            _ev("EVENT_ENTRY", 0x20, "标记为剧情事件参与角色（跳过视锥剔除与常规贴地）", "Mark as event participant (skip frustum cull and ground snap)"),
            _ev("NO_SHADOW", 0x40, "禁止角色投射阴影", "Disable shadow casting"),
            _ev("NO_ACTOR_COLLISION", 0x80, "禁用与其他角色之间的碰撞体阻挡", "Disable actor-to-actor collision"),
            _ev("AUTO_LOOK_PLAYER", 0x100, "启用自动 Look IK 注视玩家", "Enable automatic Look IK toward player"),
            _ev("NO_TALK_LOOK", 0x200, "对话时不自动转头注视对话对象", "Do not look at talk partner during conversation"),
            _ev("NO_TALK_TURN", 0x400, "对话时不自动转身面向对话对象", "Do not turn toward talk partner during conversation"),
            _ev("IGNORE_GAME_SPEED", 0x800, "忽略全局脚本时间流速倍率缩放", "Ignore global script speed scale"),
            _ev("KEEP_SUSPENDED", 0x1000, "恢复状态快照时保持挂起状态", "Keep suspended state when popping state snapshot"),
            _ev("WAIT_EVENT_TURN", 0x2000, "等待事件转向完成标志", "Wait for event turn completion"),
            _ev("LOOK_SPINE", 0x4000, "Look IK 启用脊柱关节参与旋转", "Include spine joint in Look IK solver"),
            _ev("DISTANCE_CULL", 0x8000, "启用远距离剔除", "Enable distance culling"),
            _ev("FIXED_POSITION", 0x10000, "回合战斗开战时保持原地不重排站位", "Keep fixed position without battle formation placement"),
            _ev("DISABLE_LOD", 0x20000, "禁用模型 LOD 降级（强制最高精度）", "Disable model LOD reduction (force highest detail)"),
            _ev("BATTLE_HIDDEN", 0x40000, "战斗期间隐藏角色", "Hide character during battle"),
            _ev("SHOP_DISABLED", 0x80000, "禁用商店交互", "Disable shop interaction"),
            _ev("RELOAD_NPC", 0x100000, "事件重置后重新载入 NPC 状态", "Reload NPC state after event reset"),
            _ev("KEEP_FACE", 0x200000, "恢复状态快照时保留当前面部表情", "Preserve facial expression when popping state snapshot"),
            _ev("SKIP_TALKED", 0x800000, "批量设置已交谈标志时跳过此角色", "Skip this character when batch-marking talked flags"),
            _ev("NO_ACTOR_PUSH", 0x4000000, "禁用与其他角色之间的推挤力", "Disable actor-to-actor push separation"),
            _ev("DISABLE_SUB_COLLIDER", 0x8000000, "停用角色辅助碰撞体", "Disable secondary character collider"),
        ],
    },
    "chr_gait": {
        "is_flags": False,
        "zh": "角色移动步态类型（用于 `chr.move_to` / `move_forward` / `jump_to` 等）",
        "en": "Character movement gait animation types",
        "values": [
            _ev("NONE", -1, "无步态（保持当前动作）", "None (keep current motion)"),
            _ev("NO_ANIMATION", 0, "不播放移动步态动画", "No gait animation"),
            _ev("WALK", 1, "行走", "Walk"),
            _ev("RUN", 2, "奔跑", "Run"),
            _ev("DASH", 3, "冲刺", "Dash"),
            _ev("SPRINT", 4, "疾跑", "Sprint"),
            _ev("WALK_BACK", 5, "后退行走", "Walk backward"),
            _ev("AUTO", 6, "根据移动速度自动切换走/跑步态", "Automatically select gait from movement speed"),
        ],
    },
    "chr_move_flag": {
        "is_flags": True,
        "zh": "角色移动行为标志位（用于 `chr.move_to` / `move_forward` / `curve_to` / `jump_to` 等）",
        "en": "Character movement controller behavior flags",
        "values": [
            _ev("TARGET", 0x1, "向目标坐标直线移动", "Move toward target position"),
            _ev("PATH", 0x2, "沿路径曲线移动", "Move along path spline"),
            _ev("NO_ARRIVE", 0x4, "路径移动到达端点直接停止且不播停步动画", "Stop directly at path end without arrival animation"),
            _ev("HIT_ACCUMULATE_ONLY", 0x8, "碰撞时仅累计推移量不中断移动", "Accumulate collision push without stopping"),
            _ev("STOP_ON_HIT", 0x10, "撞到障碍物时立即停止移动", "Stop movement on collision hit"),
            _ev("PATH_DIRECT", 0x20, "直接沿路径曲线坐标放置（跳过物理移动）", "Place directly along path curve without physics"),
            _ev("NO_ROTATE", 0x40, "移动过程中保持原朝向不转向", "Keep facing direction without turning toward velocity"),
            _ev("NO_ACCELERATE", 0x80, "禁用起步加速与减速过渡", "Disable acceleration/deceleration ramp"),
            _ev("JUMP", 0x100, "按跳跃抛物线轨迹运动", "Parabolic jump trajectory"),
            _ev("JUMP_GROUND", 0x200, "跳跃时沿途探测地面以修正最高高度", "Probe ground along jump arc to adjust apex height"),
            _ev("BACKWARD", 0x400, "面朝移动方向的反方向倒退移动", "Face opposite to movement direction"),
            _ev("INTERPOLATE", 0x800, "使用直接坐标插值移动", "Use direct position interpolation"),
            _ev("PAUSE_ON_FADE", 0x1000, "速度淡出至 0 时转为暂停并切待机", "Pause and play idle when speed fades to zero"),
            _ev("DIRECTION", 0x2000, "沿指定方向持续移动（不判定到达）", "Move continuously along direction vector"),
            _ev("DECELERATE", 0x4000, "启用减速段平滑停步", "Enable deceleration ramp"),
            _ev("PAUSED", 0x8000, "暂停移动更新", "Pause movement update"),
            _ev("NO_RADIUS", 0x10000, "接近目标时不额外叠加双方碰撞半径", "Do not add character radii to stopping distance"),
            _ev("MOTION_SPEED_RANGE", 0x20000, "按移动速度映射步态动画倍速范围", "Scale gait animation speed from movement speed range"),
            _ev("TURN_ON_STOP", 0x40000, "移动停止时自动执行收尾转向", "Perform end-of-movement turn on stop"),
            _ev("FOLLOW", 0x80000, "建立持续跟随目标角色的移动模式", "Continuously follow target character"),
            _ev("CHECK_MOVED", 0x100000, "停步等待期间若离开原点则立即结束等待", "End stop-wait immediately if displaced from stop point"),
            _ev("SNAP_GROUND", 0x200000, "移动时沿坡面自动贴合地面", "Snap to walkable ground slopes while moving"),
            _ev("NO_END_STAMP", 0x400000, "停步收尾动画不播放脚步顿步动作", "Suppress foot-stamp animation on stop"),
            _ev("KEEP_END_ANIMATION", 0x800000, "起步时不打断正在播放的停步收尾动画", "Do not interrupt active stop-end animation on start"),
            _ev("APPROACH_DISTANCE", 0x1000000, "按指定接近距离计算落点（不叠加半径）", "Compute approach stop point directly by distance"),
            _ev("FORWARD_TARGET", 0x2000000, "目标点取当前朝向前方减速距离处", "Compute target along forward deceleration distance"),
            _ev("NO_WALK_START", 0x4000000, "不播放起步与行走转身动画", "Skip walk-start and walk-turn animations"),
            _ev("NO_END_ANIMATION", 0x8000000, "到达终点时不播放停步收尾动画", "Skip stop-end animation on arrival"),
            _ev("GRAVITY_SNAP", 0x10000000, "移动中始终按重力吸附地面", "Always snap to ground under gravity"),
        ],
    },
    "chr_turn_flag": {
        "is_flags": True,
        "zh": "角色转向行为标志位（用于 `chr.turn_to` / `turn_to_chr` / `turn_to_fit_chr`）",
        "en": "Character turn controller behavior flags",
        "values": [
            _ev("ACTIVE", 0x1, "转向进行中状态位", "Turn active flag"),
            _ev("NO_ANIMATION", 0x2, "转向时不播放转身动画", "Turn without playing turn animation"),
            _ev("FOLLOW", 0x4, "持续追踪转向目标朝向", "Continuously track target facing"),
            _ev("ADD_YAW", 0x8, "在当前偏航角基础上叠加相对旋转量", "Add relative yaw delta to current yaw"),
            _ev("SECOND_THREAD", 0x10, "在角色线程槽 3（而非槽 2）播放转身动画", "Play turn animation on thread slot 3 instead of 2"),
            _ev("YAW", 0x20, "按偏航角插值方式转向", "Turn via yaw angle interpolation"),
            _ev("KEEP_ANIMATION", 0x80, "转向结束后不自动切回待机动画", "Do not return to idle animation after turn completes"),
        ],
    },
    "chr_info": {
        "is_flags": False,
        "zh": "角色运行时属性查询编号（用于 `chr.info`）",
        "en": "Character runtime property query IDs for chr.info",
        "values": [
            _ev("CHARA_ID", 0, "角色 ID", "Character ID"),
            _ev("POS_X", 1, "当前世界坐标 X", "Current world X position"),
            _ev("POS_Y", 2, "当前世界坐标 Y", "Current world Y position"),
            _ev("POS_Z", 3, "当前世界坐标 Z", "Current world Z position"),
            _ev("BATTLE_STATE", 4, "战斗状态位（低血、防御、眩晕等）", "Battle state flags (low HP, defending, stunned)"),
            _ev("USING_ORBMENT_SKILL", 5, "当前是否正在施放导力魔法", "Whether currently casting an orbment art"),
            _ev("IS_PLAYER", 6, "是否为当前玩家操作角色", "Whether this is the controlled player character"),
            _ev("RADIUS", 7, "角色碰撞半径", "Character collision radius"),
            _ev("HEIGHT", 8, "角色身高/高度", "Character height"),
            _ev("YAW", 9, "当前水平朝向偏航角（度）", "Current horizontal facing yaw in degrees"),
            _ev("HP_RATIO", 10, "当前 HP 比例（0.0~1.0）", "Current HP ratio (0.0 to 1.0)"),
            _ev("STATUS_SPECIES", 11, "状态表种族/分类编号", "Status table species/category ID"),
            _ev("IS_STUNNED", 14, "是否处于眩晕/破防状态", "Whether currently stunned"),
            _ev("IS_KNOCKED_DOWN", 15, "是否处于倒地状态", "Whether currently knocked down"),
            _ev("IS_ALLY", 16, "是否属于我方阵营", "Whether on the allied side"),
            _ev("IS_FRONT_MEMBER", 17, "是否为前排参战成员", "Whether in the active front-line party"),
            _ev("IS_RESERVE_MEMBER", 18, "是否为后备支援成员", "Whether in the reserve party"),
            _ev("IS_GUEST", 19, "是否为客座/同行角色", "Whether a guest/follower character"),
            _ev("IS_ENEMY", 20, "是否属于敌方魔兽阵营", "Whether an enemy character"),
            _ev("MUTE_ACTIVE_VOICE", 21, "是否静音 Active Voice", "Whether Active Voice is muted"),
            _ev("MONSTER_EVENT_ID", 22, "关联的魔兽事件编号", "Associated monster event ID"),
            _ev("HAS_PARENT", 23, "当前是否挂接在父节点/地图物体上", "Whether currently attached to a parent object/node"),
            _ev("IS_OPPOSED", 24, "是否处于敌对关系", "Whether hostile"),
            _ev("IS_SUB_UNIT", 25, "是否为召唤附属子单位", "Whether a summoned sub-unit"),
            _ev("VOICE_ID", 26, "角色默认语音组 ID", "Character voice group ID"),
            _ev("HAS_OPTION", 28, "是否拥有随从/Option 子对象", "Whether owning an option/familiar controller"),
            _ev("IS_NPC", 29, "是否为常规地图 NPC", "Whether a field NPC"),
            _ev("PATH_POSITION", 30, "当前沿路径移动的进度位置", "Current progress position along movement path"),
            _ev("IS_MOVING", 31, "当前是否正在移动中", "Whether currently moving"),
            _ev("IS_MENU", 32, "是否为菜单展示用角色", "Whether a menu preview actor"),
            _ev("RESIDENT_EFFECT_LOADED", 34, "常驻特效是否已加载完毕", "Whether resident VFX are loaded"),
            _ev("IS_INCAPACITATED", 35, "是否处于无法战斗状态", "Whether incapacitated / knocked out"),
            _ev("HAS_FOOT_IK", 36, "是否启用了脚部 IK", "Whether foot IK is enabled"),
            _ev("IS_TURN_INVOLVED", 37, "是否参与当前回合战斗", "Whether participating in turn-based battle"),
            _ev("HAS_LOOK_IK", 38, "是否启用了 Look IK", "Whether Look IK is enabled"),
            _ev("IS_LOADED", 40, "角色模型资源是否已加载完成", "Whether character model assets are loaded"),
        ],
    },
    "btl_mode": {
        "is_flags": True,
        "zh": "战斗模式位掩码（用于 `btl.is_battle`）",
        "en": "Combat mode bitmask for btl.is_battle",
        "values": [
            _ev("TURN_BATTLE", 0x1, "指令回合制战斗", "Command turn-based battle"),
            _ev("FIELD_ACTION", 0x2, "地图即时快捷战斗", "Field action combat"),
        ],
    },
    "btl_chr_info": {
        "is_flags": False,
        "zh": "战斗角色运行时信息查询编号（用于 `btl.get_chr_info`）",
        "en": "Battle character runtime info query IDs for btl.get_chr_info",
        "values": [
            _ev("SKILL_ID", 2, "当前正在使用的技能编号", "Active skill ID"),
            _ev("SKILL_KIND", 3, "当前技能分类（物理/魔法等）", "Active skill category"),
            _ev("SKILL_TYPE", 4, "当前技能回复/增益类型（1 回复，2 支援/增益）", "Active skill heal/support classification (1 = heal, 2 = support/buff)"),
            _ev("ARTS_RANGE_BONUS", 5, "道具/回路带来的导力魔法范围加成", "Orbment arts AoE range bonus"),
            _ev("SUMMONER", 12, "召唤者的角色 ID（无则返回 65535）", "Summoner character ID (65535 if none)"),
            _ev("IN_SBREAK", 13, "当前是否处于 S-Break 插队行动中", "Whether currently acting via S-Break"),
            _ev("SKILL_ATTRIBUTE", 14, "当前技能的元素属性编号", "Active skill elemental affinity ID"),
            _ev("PULLER", 15, "施加牵引效果的来源角色 ID（无则返回 65535）", "Puller source character ID (65535 if none)"),
            _ev("UNLOCKED_RECIPE_ITEM_ID", 16, "解锁的料理配方道具 ID", "Unlocked recipe item ID"),
        ],
    },
    "btl_sys_info": {
        "is_flags": False,
        "zh": "战斗全局系统信息查询编号（用于 `btl.get_sys_info`）",
        "en": "Global battle system info query IDs for btl.get_sys_info",
        "values": [
            _ev("BATTLE_FLAGS_BITS", 1, "战斗开局状态低位掩码（flags & 0x6）", "Battle start status flag bits (flags & 0x6)"),
            _ev("CURRENT_CHARA", 2, "当前行动角色 ID", "Active acting character ID"),
            _ev("PREVIOUS_ACTIVE_CHARA", 3, "上一个行动角色 ID", "Previously active character ID"),
            _ev("BATTLE_FLAGS", 5, "完整战斗管理器标志位", "Full battle manager flags"),
            _ev("TURN_FLOW_RESULT", 6, "当前回合流程结算结果码", "Current turn-flow result code"),
            _ev("ACTION_TURN_COUNT", 7, "本场战斗已进行的行动回合数", "Elapsed action turn count"),
            _ev("DEFEATED_ENEMY_COUNT", 8, "本场战斗已击倒敌人数", "Number of defeated enemies"),
            _ev("PENDING_COMBO", 9, "是否存在待衔接的合体/连携技", "Whether a combo/link follow-up is pending"),
            _ev("TURN_ACTIVE", 10, "当前回合是否处于活动状态", "Whether a battle turn is currently active"),
            _ev("MOVE_SKILL_REACHABLE", 11, "移动后技能射程是否可达", "Whether target is reachable after skill approach"),
        ],
    },
    "chrstatus_kind": {
        "is_flags": False,
        "zh": "角色能力与状态效果种类（用于 `chrstatus.set` / `chrstatus.get`）",
        "en": "Character stat/effect kinds for chrstatus.set and chrstatus.get",
        "values": [
            _ev("LEVEL_UP_TO", 0, "提升等级至目标值（get 时读取当前等级）", "Raise level up to target (reads current level on get)"),
            _ev("RESTORE_HP", 1, "按数值回复 HP", "Restore HP"),
            _ev("RESTORE_EP", 2, "按数值回复 EP", "Restore EP"),
            _ev("RESTORE_CP", 3, "按数值回复 CP", "Restore CP"),
            _ev("RESTORE_ALL", 4, "全回复 HP / EP / CP", "Fully restore HP, EP, and CP"),
            _ev("RESTORE_HP_EP", 5, "同时回复 HP 与 EP", "Restore both HP and EP"),
            _ev("RESTORE_HP_CP", 6, "同时回复 HP 与 CP", "Restore both HP and CP"),
            _ev("SET_HP", 7, "设置当前 HP（get 时读取当前 HP）", "Set current HP (reads current HP on get)"),
            _ev("ADD_HP", 8, "增减当前 HP", "Add delta to current HP"),
            _ev("SET_EP", 9, "设置当前 EP（get 时读取当前 EP）", "Set current EP (reads current EP on get)"),
            _ev("ADD_EP", 10, "增减当前 EP", "Add delta to current EP"),
            _ev("SET_CP", 11, "设置当前 CP（get 时读取当前 CP）", "Set current CP (reads current CP on get)"),
            _ev("ADD_CP", 12, "增减当前 CP", "Add delta to current CP"),
            _ev("SET_HP_PERCENT", 13, "按百分比设置 HP（get 时读取 HP 百分比）", "Set HP by percentage (reads HP% on get)"),
            _ev("SET_LEVEL", 14, "直接设定等级（可降级并重算经验）", "Force-set character level"),
            _ev("SET_STUN_PERCENT", 15, "按百分比设置眩晕/破防值", "Set stun gauge by percentage"),
            _ev("SUPPORT_LEVEL_UP_TO", 16, "提升支援等级至目标值", "Raise support level up to target"),
            _ev("SET_SUPPORT_LEVEL", 17, "直接设定支援等级", "Force-set support level"),
            _ev("ADD_SUPPORT_POINTS", 18, "增加支援点数", "Add support points"),
            _ev("ADD_SUPPORT_POINTS_INLINE", 40, "直接追加支援点数（内联模式）", "Add support points (inline variant)"),
        ],
    },
    "quest_state": {
        "is_flags": True,
        "zh": "游击士任务状态标志位（用于 `quest.set_state` / `quest.check_state`）",
        "en": "Quest state flag bits for quest.set_state and quest.check_state",
        "values": [
            _ev("ACTIVE", 0x2, "任务进行中", "Quest active / in progress"),
            _ev("DONE", 0x4, "任务已完成", "Quest completed"),
            _ev("FAILED", 0x8, "任务已失败/过期", "Quest failed / expired"),
            _ev("SHOWN", 0x10, "已在委托告示板查看过", "Viewed on the quest notice board"),
            _ev("STARTED", 0x20, "任务已接取/触发", "Quest started / accepted"),
        ],
    },
    "effect_load": {
        "is_flags": False,
        "zh": "特效资源槽位加载模式（用于 `effect.load`）",
        "en": "VFX resource slot load modes for effect.load",
        "values": [
            _ev("NORMAL", 0, "常规加载（若槽位未就绪则等待）", "Normal load"),
            _ev("REPLACE", 1, "强制卸载旧槽位并覆盖加载", "Force unload existing slot and replace"),
            _ev("WAIT_FREE", 2, "等待当前槽位释放后再加载", "Wait until slot is free before loading"),
        ],
    },
    "movie_flag": {
        "is_flags": True,
        "zh": "过场视频播放选项标志位（用于 `movie.play`）",
        "en": "Cutscene movie playback option flags for movie.play",
        "values": [
            _ev("NO_WINDOW", 0x4, "仅在后台解码播放，不打开全屏影片窗", "Decode without opening the fullscreen movie window"),
        ],
    },
}


# ---------------------------------------------------------------------------
# Signature enum & table_comment bindings
# ---------------------------------------------------------------------------

# (full_name, param_name) -> enum_name
EXPLICIT_PARAM_ENUMS: Dict[Tuple[str, str], str] = {
    # sys
    ("sora.sys.begin_async", "mode"): "async_mode",
    ("sora.sys.begin_async_16", "mode"): "async_mode",
    ("sora.sys.info", "info_id"): "sys_info",
    ("sora.sys.info_35", "info_id"): "sys_info",
    # fade
    ("sora.fade.fade_in", "mode"): "fade_mode",
    # camera
    ("sora.camera.wait", "part_mask"): "camera_part",
    ("sora.camera.pop_status", "parts"): "camera_part",
    # event
    ("sora.event.begin", "requested"): "event_mode",
    ("sora.event.end_", "requested"): "event_mode",
    # movie
    ("sora.movie.play", "flags"): "movie_flag",
    # chr flags / info / gait / move_flags / turn_flags
    ("sora.chr.set_flag", "flags"): "chr_flag",
    ("sora.chr.reset_flag", "flags"): "chr_flag",
    ("sora.chr.check_flag", "mask"): "chr_flag",
    ("sora.chr.create", "state_flags"): "chr_flag",
    ("sora.chr.create_clone", "state_flags"): "chr_flag",
    ("sora.btl.chr_create", "state_flags"): "chr_flag",
    ("sora.btl.chr_create_clone", "state_flags"): "chr_flag",
    ("sora.chr.info", "info_id"): "chr_info",
    ("sora.chr.move_to", "flags"): "chr_move_flag",
    ("sora.chr.move_forward", "flags"): "chr_move_flag",
    ("sora.chr.curve_to", "flags"): "chr_move_flag",
    ("sora.chr.move_to_chr", "flags"): "chr_move_flag",
    ("sora.chr.move_to_chr_pos", "flags"): "chr_move_flag",
    ("sora.chr.free_move", "flags"): "chr_move_flag",
    ("sora.chr.free_move_base_pos", "flags"): "chr_move_flag",
    ("sora.chr.jump_to", "flags"): "chr_move_flag",
    ("sora.chr.jump_to_chr", "flags"): "chr_move_flag",
    ("sora.chr.move_forward_accelerate", "flags"): "chr_move_flag",
    ("sora.chr.move_to_path", "flags"): "chr_move_flag",
    ("sora.chr.turn_to", "flags"): "chr_turn_flag",
    ("sora.chr.turn_to_chr", "flags"): "chr_turn_flag",
    ("sora.chr.turn_to_fit_chr", "flags"): "chr_turn_flag",
    ("sora.chr.turn_to_safety_angle", "flags"): "chr_turn_flag",
    # btl
    ("sora.btl.is_battle", "bits"): "btl_mode",
    ("sora.btl.get_chr_info", "kind"): "btl_chr_info",
    ("sora.btl.get_sys_info", "kind"): "btl_sys_info",
    # chrstatus
    ("sora.chrstatus.set", "kind"): "chrstatus_kind",
    ("sora.chrstatus.get", "kind"): "chrstatus_kind",
    # quest
    ("sora.quest.set_state", "flags"): "quest_state",
    ("sora.quest.check_state", "bits"): "quest_state",
    # effect
    ("sora.effect.load", "mode"): "effect_load",
}

# Exact param names that uniformly map to an enum when typed as integer
PARAM_NAME_ENUM_DEFAULTS: Dict[str, str] = {
    "curve": "curve",
    "curve_2": "curve",
    "gait": "chr_gait",
    "chara_id": "chara",
    "chara_id_2": "chara",
    "speaker_id": "chara",
    "target_id": "chara",
    "other_chara_id": "chara",
    "owner": "chara",
    "owner_id": "chara",
    "chara_a_id": "chara",
    "chara_b_id": "chara",
    "first_id": "chara",
    "second_id": "chara",
    "source_id": "chara",
    "parent_id": "chara",
    "clone_id": "chara",
    "center_target": "chara",
    "targets": "chara",
}

# Commands where a parameter named `group`, `target`, or `id` is a character ID
CHARA_EXTRA_PARAMS: Dict[Tuple[str, str], str] = {
    ("sora.chr.set_alpha", "group"): "chara",
    ("sora.chr.turn_to_chr", "group"): "chara",
    ("sora.chr.turn_to_chr", "target"): "chara",
    ("sora.chr.move_to_chr", "group"): "chara",
    ("sora.chr.move_to_chr", "target"): "chara",
    ("sora.chr.turn_to_fit_chr", "group"): "chara",
    ("sora.chr.turn_to_fit_chr", "target"): "chara",
    ("sora.chr.get_distance", "target"): "chara",
    ("sora.chr.get_rotation_diff_to_other_chr", "target"): "chara",
    ("sora.chr.create_clone", "id"): "chara",
    ("sora.mes.popup_close_wait", "id"): "chara",
    ("sora.mes.subtitle_close_wait", "id"): "chara",
    ("sora.mes.close_wait", "id"): "chara",
    ("sora.map.add_wind_field", "target"): "chara",
    ("sora.btl.get_slope_angle_to_chr", "target"): "chara",
    ("sora.btl.slope_camera_to_chr", "target"): "chara",
    ("sora.btl.chr_find_position_to_put", "target"): "chara",
}

VARIADIC_ENUMS: Dict[str, str] = {
    "sora.mes.message": "mes_code",
    "sora.mes.popup": "mes_code",
    "sora.mes.talk": "mes_code",
}

# (full_name, param_name) -> table_comment kind ("item")
ITEM_COMMENT_PARAMS = {
    ("sora.item.add", "id"),
    ("sora.item.sub", "id"),
    ("sora.item.count_get", "id"),
    ("sora.item.set_used", "id"),
    ("sora.item.is_eat", "id"),
    ("sora.item.is_food", "id"),
    ("sora.chrstatus.set_equip", "id"),
    ("sora.chrstatus.check_equip", "value"),
    ("sora.chrstatus.set_quartz", "id"),
    ("sora.chrstatus.check_quartz", "value"),
}

# (full_name, param_name) -> local LuaLS table alias name (sora.<alias>|integer)
PARAM_TABLE_ALIASES: Dict[Tuple[str, str], str] = {
    # Item IDs (t_item.tbl)
    ("sora.item.add", "id"): "item_id",
    ("sora.item.sub", "id"): "item_id",
    ("sora.item.count_get", "id"): "item_id",
    ("sora.item.set_used", "id"): "item_id",
    ("sora.item.is_eat", "id"): "item_id",
    ("sora.item.is_food", "id"): "item_id",
    ("sora.chrstatus.set_equip", "id"): "item_id",
    ("sora.chrstatus.check_equip", "value"): "item_id",
    ("sora.chrstatus.set_quartz", "id"): "item_id",
    ("sora.chrstatus.check_quartz", "value"): "item_id",
    # Skill / Craft / Arts IDs (t_skill.tbl)
    ("sora.btl.ai_skill", "skill_id"): "skill_id",
    ("sora.btl.show_skill_name", "skill_id"): "skill_id",
    ("sora.chrstatus.add_craft", "craft_id"): "skill_id",
    ("sora.chrstatus.check_arts", "item_id"): "skill_id",
    ("sora.chrstatus.set_sbreak_craft", "skill_id"): "skill_id",
    ("sora.effect.play_fattack", "skill_id"): "skill_id",
    # Quest IDs (t_quest.tbl)
    ("sora.quest.set_flag", "index"): "quest_id",
    ("sora.quest.set_state", "index"): "quest_id",
    ("sora.quest.set_add_bp", "index"): "quest_id",
    ("sora.quest.check_state", "index"): "quest_id",
    ("sora.quest.get_add_bp", "index"): "quest_id",
    ("sora.quest.get_report_voiceid", "id"): "quest_id",
    # BGM IDs (t_bgm.tbl)
    ("sora.sound.play_bgm", "bgm_id"): "bgm_id",
    ("sora.sound.play_bgm_table", "bgm_id"): "bgm_id",
    ("sora.sound.is_play_bgm", "bgm_id"): "bgm_id",
}

VARIADIC_TABLE_ALIASES: Dict[str, str] = {
    "sora.quest.open_report": "quest_id",
}


def resolve_param_enum(full_name: str, param_name: str, param_type: str) -> str | None:
    if (full_name, param_name) in EXPLICIT_PARAM_ENUMS:
        return EXPLICIT_PARAM_ENUMS[(full_name, param_name)]
    if (full_name, param_name) in CHARA_EXTRA_PARAMS:
        return CHARA_EXTRA_PARAMS[(full_name, param_name)]
    if param_type == "integer" and param_name in PARAM_NAME_ENUM_DEFAULTS:
        return PARAM_NAME_ENUM_DEFAULTS[param_name]
    return None
