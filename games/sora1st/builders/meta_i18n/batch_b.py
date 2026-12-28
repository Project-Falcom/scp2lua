"""Batch B curated i18n docs: chr(1) — all 200 character commands."""

from __future__ import annotations

from . import cmd

_CID = ("目标角色 ID（支持 sora.chara.*）", "Target character ID (supports sora.chara.*)")
_CGRP = ("目标角色 ID 或角色组 ID（支持 sora.chara.*）", "Target character or group ID (supports sora.chara.*)")
_TID = ("目标角色或战斗目标 ID（支持 sora.chara.*）", "Target character or battle target ID (supports sora.chara.*)")
_DUR = ("插值过渡时长（秒，0 为立即生效）", "Transition duration in seconds (0 = immediate)")
_CURVE = ("缓动曲线类型（0 为线性，其余为缓入/缓出曲线）", "Easing curve type (0 = linear, others = ease-in/out)")
_LAYER = ("动画层索引（0 为主动作层）", "Animation layer index (0 = main motion layer)")
_GAIT = ("移动步态类型（如 0 走、1 跑等）", "Movement gait type (e.g. walk, run)")
_MFLAGS = ("移动行为标志位（如忽略碰撞、不自动转向等）", "Movement behavior flags (e.g. ignore collision, keep facing)")
_TFLAGS = ("转向行为标志位（如最短路径、顺/逆时针等）", "Turn behavior flags (e.g. shortest arc, rotation direction)")
_ATT_ID = ("附加物槽位编号", "Attachment object slot ID")
_NODE = ("模型骨骼或节点名称（空字符串表示根节点）", "Model bone or node name (empty string = root node)")

COMMANDS = {
    "sora.chr.set_pos": cmd(
        "立即将角色传送到指定世界坐标并设置朝向角。",
        "Immediately teleport a character to a world position and set its facing yaw.",
        {
            "chara_id": _CID,
            "x": ("世界坐标 X", "World X coordinate"),
            "y": ("世界坐标 Y（高度）", "World Y coordinate (height)"),
            "z": ("世界坐标 Z", "World Z coordinate"),
            "yaw": ("水平朝向偏航角（度）", "Facing yaw angle in degrees"),
        },
    ),
    "sora.chr.set_rot": cmd(
        "立即设置角色模型的三轴欧拉旋转角（单位：度）并复位动态骨骼。",
        "Immediately set a character's Euler rotation in degrees and reset dynamic bones.",
        {
            "chara_id": _CID,
            "x": ("绕 X 轴旋转角（度）", "X rotation angle in degrees"),
            "y": ("绕 Y 轴旋转角（度）", "Y rotation angle in degrees"),
            "z": ("绕 Z 轴旋转角（度）", "Z rotation angle in degrees"),
        },
    ),
    "sora.chr.set_flag": cmd(
        "为角色（或角色组）置位指定的角色状态标志位。",
        "Set character state flag bits on a character or character group.",
        {
            "chara_id": _CGRP,
            "flags": ("要置位的角色状态标志位掩码", "Character state flag bits to set"),
        },
    ),
    "sora.chr.reset_flag": cmd(
        "为角色（或角色组）清除指定的角色状态标志位。",
        "Clear character state flag bits on a character or character group.",
        {
            "chara_id": _CGRP,
            "flags": ("要清除的角色状态标志位掩码", "Character state flag bits to clear"),
        },
    ),
    "sora.chr.look_dir": cmd(
        "让角色头部/视线平滑转向指定的相对水平与俯仰角度。",
        "Smoothly turn a character's head/gaze toward relative yaw and pitch angles.",
        {
            "chara_id": _CID,
            "angle_a": ("水平偏转角（度）", "Horizontal gaze yaw angle in degrees"),
            "angle_b": ("垂直俯仰角（度）", "Vertical gaze pitch angle in degrees"),
            "duration": _DUR,
        },
    ),
    "sora.chr.look_chr": cmd(
        "让角色的头部与视线平滑转向并注视另一名目标角色。",
        "Smoothly turn a character's gaze to look at another character.",
        {
            "chara_id": _CID,
            "target_id": _TID,
            "duration": _DUR,
        },
    ),
    "sora.chr.look_pos": cmd(
        "让角色的头部与视线平滑转向并注视指定的世界坐标点。",
        "Smoothly turn a character's gaze to look at a world-space point.",
        {
            "chara_id": _CID,
            "x": ("注视点世界坐标 X", "Look target world X coordinate"),
            "y": ("注视点世界坐标 Y", "Look target world Y coordinate"),
            "z": ("注视点世界坐标 Z", "Look target world Z coordinate"),
            "duration": _DUR,
        },
    ),
    "sora.chr.look_roll": cmd(
        "让角色头部平滑侧倾（歪头）到指定滚转角度。",
        "Smoothly tilt (roll) a character's head to a target angle.",
        {
            "chara_id": _CID,
            "angle": ("头部侧倾滚转角（度）", "Head roll tilt angle in degrees"),
            "duration": _DUR,
        },
    ),
    "sora.chr.look_reset": cmd(
        "将角色的头部与视线注视平滑复位回正面默认姿态。",
        "Smoothly reset a character's head and gaze back to neutral.",
        {
            "chara_id": _CID,
            "duration": _DUR,
        },
    ),
    "sora.chr.move_to": cmd(
        "命令角色向指定世界坐标直线移动。",
        "Move a character toward a world-space destination.",
        {
            "chara_id": _CID,
            "x": ("目标世界坐标 X", "Destination world X coordinate"),
            "y": ("目标世界坐标 Y", "Destination world Y coordinate"),
            "z": ("目标世界坐标 Z", "Destination world Z coordinate"),
            "speed": ("移动速度", "Movement speed"),
            "gait": _GAIT,
            "flags": _MFLAGS,
        },
    ),
    "sora.chr.move_forward": cmd(
        "命令角色沿当前正面朝向前进指定距离。",
        "Move a character forward along its current facing direction.",
        {
            "chara_id": _CID,
            "distance": ("前进距离（负值为后退）", "Forward distance (negative moves backward)"),
            "speed": ("移动速度", "Movement speed"),
            "gait": _GAIT,
            "flags": _MFLAGS,
        },
    ),
    "sora.chr.wait_move": cmd(
        "挂起当前线程，直到角色的当前移动或跳跃动作结束。",
        "Wait until the character's active movement or jump completes.",
        {"chara_id": _CID},
    ),
    "sora.chr.stop_move": cmd(
        "中止角色的当前移动，并按指定时间淡出回到待机动作。",
        "Stop the character's movement and blend back into idle.",
        {
            "chara_id": _CID,
            "blend_time": ("动作切回待机的淡出混合时间（秒）", "Blend-out time to idle in seconds"),
        },
    ),
    "sora.chr.set_move_easing": cmd(
        "设置角色下一次或当前移动的起步加速与到点减速时长。",
        "Configure acceleration and deceleration durations for character movement.",
        {
            "chara_id": _CID,
            "duration": ("起步加速时长（秒）", "Acceleration ramp-up time in seconds"),
            "decel_time": ("到点减速时长（秒）", "Deceleration ramp-down time in seconds"),
        },
    ),
    "sora.chr.turn_to": cmd(
        "让角色平滑转身到指定的绝对水平偏航角。",
        "Smoothly turn a character to an absolute world yaw angle.",
        {
            "chara_id": _CID,
            "yaw": ("目标水平朝向角（度）", "Target facing yaw angle in degrees"),
            "duration": _DUR,
            "flags": _TFLAGS,
            "curve": _CURVE,
        },
    ),
    "sora.chr.turn_to_chr": cmd(
        "让角色（或角色组）平滑转身面向指定目标角色。",
        "Smoothly turn a character (or group) to face a target character.",
        {
            "group": _CGRP,
            "target": _TID,
            "duration": _DUR,
            "flags": _TFLAGS,
            "curve": _CURVE,
        },
    ),
    "sora.chr.wait_turn": cmd(
        "挂起当前线程，直到角色的转向插值完成。",
        "Wait until the character finishes turning.",
        {"chara_id": _CID},
    ),
    "sora.chr.curve_reset": cmd(
        "清空角色待执行的曲线路径点列表。",
        "Clear the character's queued curve path waypoints.",
        {"chara_id": _CID},
    ),
    "sora.chr.curve_add": cmd(
        "向角色的曲线路径列表追加一个世界坐标途经点。",
        "Append a world-space waypoint to the character's curve movement path.",
        {
            "chara_id": _CID,
            "x": ("途经点世界坐标 X", "Waypoint world X coordinate"),
            "y": ("途经点世界坐标 Y", "Waypoint world Y coordinate"),
            "z": ("途经点世界坐标 Z", "Waypoint world Z coordinate"),
        },
    ),
    "sora.chr.curve_to": cmd(
        "命令角色沿已通过 curve_add 添加的曲线路径依次移动。",
        "Move a character along the curve path built with curve_add.",
        {
            "chara_id": _CID,
            "speed": ("沿路径移动的速度", "Movement speed along the curve"),
            "gait": _GAIT,
            "flags": _MFLAGS,
        },
    ),
    "sora.chr.set_color": cmd(
        "平滑调整角色模型的颜色乘算染色通道（RGB）。",
        "Interpolate a character model's RGB color tint multiplier channel.",
        {
            "chara_id": _CID,
            "red": ("红色通道乘数（1.0 为原色）", "Red multiplier (1.0 = neutral)"),
            "green": ("绿色通道乘数（1.0 为原色）", "Green multiplier (1.0 = neutral)"),
            "blue": ("蓝色通道乘数（1.0 为原色）", "Blue multiplier (1.0 = neutral)"),
            "duration": _DUR,
            "curve": _CURVE,
            "index": ("颜色叠加槽位索引（0~3）", "Color tint slot index (0-3)"),
            "enabled": ("是否使用备用基准组（非 0 开启）", "Use alternate color baseline (non-zero = on)"),
        },
    ),
    "sora.chr.set_alpha": cmd(
        "平滑调整角色（或角色组）的整体不透明度。",
        "Interpolate the overall opacity of a character or character group.",
        {
            "group": _CGRP,
            "alpha": ("目标不透明度（0.0 全透明，1.0 不透明）", "Target opacity (0.0 = invisible, 1.0 = opaque)"),
            "duration": _DUR,
            "curve": _CURVE,
        },
    ),
    "sora.chr.set_specular": cmd(
        "平滑调整角色模型的高光/自发光附加色通道（RGB）。",
        "Interpolate a character model's additive/specular RGB color channel.",
        {
            "chara_id": _CID,
            "red": ("红色分量", "Red component"),
            "green": ("绿色分量", "Green component"),
            "blue": ("蓝色分量", "Blue component"),
            "duration": _DUR,
            "curve": _CURVE,
            "index": ("高光色槽位索引（0~3）", "Specular color slot index (0-3)"),
            "enabled": ("是否使用备用基准组（非 0 开启）", "Use alternate baseline (non-zero = on)"),
        },
    ),
    "sora.chr.play_animeclip": cmd(
        "在指定动画层上播放角色的骨骼动画片段。",
        "Play a skeletal animation clip on a character's animation layer.",
        {
            "chara_id": _CID,
            "clip_name": ("动画片段名称", "Animation clip name"),
            "blend_time": ("与上一动作的淡入混合时长（秒）", "Cross-fade blend duration in seconds"),
            "loop": ("播放循环标志（0 单次播放，非 0 循环等）", "Playback loop flags (0 = one-shot, non-zero = loop/options)"),
            "layer": _LAYER,
        },
    ),
    "sora.chr.stop_animeclip": cmd(
        "将角色指定动画层上的动画淡出并停止。",
        "Fade out and stop the animation playing on a character layer.",
        {
            "chara_id": _CID,
            "fade_time": ("动画淡出混合时长（秒）", "Fade-out duration in seconds"),
            "layer": _LAYER,
        },
    ),
    "sora.chr.wait_animeclip": cmd(
        "挂起当前线程，直到角色指定动画层的单次动画播放结束。",
        "Wait until the animation on the specified layer finishes playing.",
        {
            "chara_id": _CID,
            "layer": _LAYER,
        },
        r=("等待结束时的完成状态码（1 表示正常播完）", "Completion status code (1 when finished normally)"),
    ),
    "sora.chr.wait_animeclip_frame": cmd(
        "挂起当前线程，直到角色指定层的动画播放到目标帧（30 FPS 基准）。",
        "Wait until the character animation on the given layer reaches the target frame (30 FPS).",
        {
            "chara_id": _CID,
            "frame": ("目标帧数（按 30 FPS 换算）", "Target frame number (30 FPS basis)"),
            "layer": _LAYER,
        },
        r=("等待结果状态码（1 表示到达目标帧）", "Wait completion status code (1 when reached)"),
    ),
    "sora.chr.wait_animeclip_frame_by_name": cmd(
        "同 sora.chr.wait_animeclip_frame。仅当指定层当前正在播放指定名称的动画时，才等待至目标帧。",
        "Alias of sora.chr.wait_animeclip_frame. Waits for the target frame only if the specified clip is playing on that layer.",
        {
            "chara_id": _CID,
            "frame": ("目标帧数（按 30 FPS 换算）", "Target frame number (30 FPS basis)"),
            "clip_name": ("要求匹配的动画片段名称（不匹配则立即返回）", "Expected animation clip name (returns immediately if different)"),
            "layer": _LAYER,
        },
    ),
    "sora.chr.set_animeclip_speed": cmd(
        "设置角色指定动画层的播放速度倍率。",
        "Set the playback speed multiplier for a character's animation layer.",
        {
            "chara_id": _CID,
            "speed": ("动画播放倍率（1.0 为原速，0 为暂停）", "Playback speed multiplier (1.0 = normal, 0 = paused)"),
            "layer": _LAYER,
        },
    ),
    "sora.chr.create": cmd(
        "在当前场景动态创建一名角色实体，并加载其模型与状态数据。",
        "Dynamically spawn a character actor with the specified model and status table entry.",
        {
            "chara_id": ("要分配的角色 ID", "Character ID to assign"),
            "model": ("角色模型资源名（如 \"chr0000\"）", "Character model asset name (e.g. \"chr0000\")"),
            "status_name": ("角色状态表条目名（空字符串使用默认）", "Character status table key (empty string = default)"),
            "state_flags": ("创建时附带的初始角色状态标志位", "Initial character state flag bits"),
        },
    ),
    "sora.chr.release": cmd(
        "从场景中销毁并释放指定角色及其关联资源。",
        "Destroy and release a character actor from the scene.",
        {"chara_id": _CID},
    ),
    "sora.chr.info": cmd(
        "查询角色的运行时属性（坐标、朝向、半径、模型状态、AI 参数等）。",
        "Query a runtime property of a character (position, yaw, radius, model state, etc.).",
        {
            "chara_id": _CID,
            "info_id": ("角色属性查询编号", "Character property query ID"),
        },
        r=("对应的整数或浮点属性值", "Queried integer or floating-point property value"),
    ),
    "sora.chr.check_flag": cmd(
        "按位掩码检测角色状态标志位（返回当前状态位与掩码的按位与结果）。",
        "Test character state flags against a bitmask (returns bitwise AND of flags and mask).",
        {
            "chara_id": _CID,
            "mask": ("要检测的状态标志位掩码", "State flag bitmask to test"),
        },
        r=("按位与结果（非 0 表示对应标志已置位）", "Bitwise AND result (non-zero if any masked bit is set)"),
    ),
    "sora.chr.add_animeclip_table": cmd(
        "向当前脚本所属角色的动画表登记一条可按组加载的动画定义。",
        "Register an animation clip entry into a loadable group on the owning character's animation table.",
        {
            "group": ("动画分组编号", "Animation group ID"),
            "file": ("动画文件资源路径", "Animation file asset path"),
            "name": ("登记后的动画片段名", "Registered clip name"),
            "include_node": ("仅应用动画的骨骼节点过滤（空串表示全部）", "Bone include filter (empty = all bones)"),
            "exclude_node": ("排除动画应用的骨骼节点过滤（空串表示不排除）", "Bone exclude filter (empty = none)"),
        },
    ),
    "sora.chr.load_animeclip": cmd(
        "立即为指定角色异步加载一条骨骼动画资源并注册名称。",
        "Load and register a skeletal animation clip for a character.",
        {
            "chara_id": _CID,
            "file": ("动画文件资源路径", "Animation file asset path"),
            "name": ("登记后的动画片段名", "Registered clip name"),
            "include_node": ("仅应用动画的骨骼节点过滤（空串表示全部）", "Bone include filter (empty = all bones)"),
            "exclude_node": ("排除动画应用的骨骼节点过滤（空串表示不排除）", "Bone exclude filter (empty = none)"),
        },
    ),
    "sora.chr.release_animeclip": cmd(
        "按名称卸载并释放角色已加载的单条骨骼动画。",
        "Release a loaded skeletal animation clip from a character by name.",
        {
            "chara_id": _CID,
            "name": ("要释放的动画片段名", "Animation clip name to release"),
        },
    ),
    "sora.chr.load_animeclip_group": cmd(
        "批量加载角色动画表中属于指定分组的全部动画资源。",
        "Load all animation clips registered under a group ID for a character.",
        {
            "chara_id": _CID,
            "group": ("动画分组编号", "Animation group ID to load"),
        },
    ),
    "sora.chr.release_animeclip_group": cmd(
        "批量释放角色动画表中属于指定分组的全部已加载动画资源。",
        "Release all loaded animation clips belonging to a group ID on a character.",
        {
            "chara_id": _CID,
            "group": ("动画分组编号", "Animation group ID to release"),
        },
    ),
    "sora.chr.load_animeclip_by_anifunc": cmd(
        "预加载指定角色动画脚本函数所依赖的全部动画资源。",
        "Preload all animation clips referenced by a character's Ani script function.",
        {
            "chara_id": _CID,
            "func_name": ("动画脚本函数名", "Ani script function name"),
        },
    ),
    "sora.chr.release_animeclip_by_anifunc": cmd(
        "释放指定角色动画脚本函数所预加载的动画资源。",
        "Release animation clips preloaded for a character's Ani script function.",
        {
            "chara_id": _CID,
            "func_name": ("动画脚本函数名", "Ani script function name"),
        },
    ),
    "sora.chr.set_animeclip_frame": cmd(
        "将角色指定动画层的播放进度直接跳转到指定帧（30 FPS 基准）。",
        "Seek a character's animation layer to an exact frame (30 FPS basis).",
        {
            "chara_id": _CID,
            "frame": ("目标帧位置（按 30 FPS 换算）", "Target frame number (30 FPS basis)"),
            "layer": _LAYER,
        },
    ),
    "sora.chr.get_animeclip_frame": cmd(
        "获取角色指定动画层当前已播放到的帧数（30 FPS 基准）。",
        "Get the current playback frame of a character's animation layer (30 FPS basis).",
        {
            "chara_id": _CID,
            "layer": _LAYER,
        },
        r=("当前动画帧位置（30 FPS 基准）", "Current animation frame (30 FPS basis)"),
    ),
    "sora.chr.set_animeclip_frame_ratio": cmd(
        "按归一化进度比例（0.0~1.0）跳转角色指定动画层的播放位置。",
        "Seek a character's animation layer using a normalized progress ratio (0.0 to 1.0).",
        {
            "chara_id": _CID,
            "progress": ("归一化播放进度（0.0 为开头，1.0 为结尾）", "Normalized playback progress (0.0 = start, 1.0 = end)"),
            "layer": _LAYER,
        },
    ),
    "sora.chr.get_animeclip_frame_ratio": cmd(
        "获取角色指定动画层当前的归一化播放进度（0.0~1.0）。",
        "Get the normalized playback progress (0.0 to 1.0) of a character's animation layer.",
        {
            "chara_id": _CID,
            "layer": _LAYER,
        },
        r=("归一化播放进度（0.0~1.0）", "Normalized progress ratio (0.0 to 1.0)"),
    ),
    "sora.chr.is_play_animeclip": cmd(
        "检查角色指定动画层当前是否正在播放目标名称的动画片段。",
        "Check whether a specific animation clip is currently playing on a character layer.",
        {
            "chara_id": _CID,
            "name": ("要检查的动画片段名（空字符串表示检查任意动画）", "Animation clip name to check (empty checks if any clip is playing)"),
            "layer": _LAYER,
        },
        r=("正在播放对应动画时返回 true", "True if the specified clip is currently playing"),
    ),
    "sora.chr.set_animeclip_blend_easing": cmd(
        "设置角色指定动画层动作过渡时的混合缓动曲线类型。",
        "Set the blend easing curve for a character's animation layer.",
        {
            "chara_id": _CID,
            "curve": _CURVE,
            "layer": _LAYER,
        },
    ),
    "sora.chr.set_animeclip_blend_type": cmd(
        "设置角色指定动画层的混合叠加模式（如覆盖混合、增量叠加等）。",
        "Set the blending mode (e.g. override, additive) for a character's animation layer.",
        {
            "chara_id": _CID,
            "mode": ("动画层混合模式编号", "Animation layer blend mode ID"),
            "layer": _LAYER,
        },
    ),
    "sora.chr.wait_animeclip_loop": cmd(
        "挂起当前线程，直到角色指定动画层的循环动画完成当前周期（循环计数增加）。",
        "Wait until a looping animation on the specified layer completes one loop cycle.",
        {
            "chara_id": _CID,
            "layer": _LAYER,
        },
    ),
    "sora.chr.play_anime": cmd(
        "在角色指定线程槽上启动一条 Ani 动画脚本函数。\n\n可选变参 `[a0[, a1[, flags]]]` 依次传入目标 Ani 函数的第 1、第 2 参数及调用标志位，省略项沿用默认值。",
        "Start an animation script (Ani) function on a character's thread slot.\n\nOptional variadic `[a0[, a1[, flags]]]` passes up to two Ani arguments plus call flags; omitted items use defaults.",
        {
            "chara_id": _CID,
            "thread_slot": ("运行 Ani 函数的线程槽编号", "Thread slot index for the Ani function"),
            "func_name": ("Ani 函数名（如 \"AniWait\"、\"AniEv...\"）", "Ani function name (e.g. \"AniWait\")"),
        },
        v=(
            "可选 Ani 参数 `[a0[, a1[, flags]]]`",
            "Optional Ani arguments `[a0[, a1[, flags]]]`",
        ),
    ),
    "sora.chr.is_play_ani": cmd(
        "检查角色指定线程槽当前是否正在运行指定的 Ani 函数。",
        "Check whether a character's thread slot is currently running a specific Ani function.",
        {
            "chara_id": _CID,
            "slot": ("线程槽编号", "Thread slot index"),
            "name": ("要匹配的 Ani 函数名", "Ani function name to match"),
        },
        r=("指定线程正在运行该函数时返回 true", "True if the thread is running the specified Ani function"),
    ),
    "sora.chr.set_pointlight_enable": cmd(
        "开启或关闭角色自带点光源或模型内指定名称的光源。",
        "Enable or disable a character's personal point light or named model lights.",
        {
            "chara_id": _CID,
            "enabled": ("光源开关（非 0 开启，0 关闭）", "Light enable switch (non-zero = on, 0 = off)"),
            "name": ("光源名称（空串操作角色主光源，\"*\" 操作模型全部光源）", "Light name (empty = actor point light, \"*\" = all model lights)"),
        },
    ),
    "sora.chr.set_ik_influence": cmd(
        "平滑调整角色指定部位 IK 解算器的生效权重。",
        "Interpolate the influence weight of a named IK solver on a character.",
        {
            "chara_id": _CID,
            "name": ("IK 解算器名称", "IK solver name"),
            "weight": ("目标权重（0.0 关闭，1.0 完全生效）", "Target weight (0.0 = off, 1.0 = full influence)"),
            "duration": _DUR,
        },
    ),
    "sora.chr.set_arm_ik_target_pos": cmd(
        "设置角色手臂/肢体 IK 的目标坐标位置并平滑过渡。",
        "Set the target position for a character's limb/arm IK solver.",
        {
            "chara_id": _CID,
            "name": ("IK 解算器名称", "IK solver name"),
            "x": ("目标位置 X", "Target position X"),
            "y": ("目标位置 Y", "Target position Y"),
            "z": ("目标位置 Z", "Target position Z"),
            "duration": _DUR,
            "mode": ("坐标空间与定位模式", "Coordinate space / positioning mode"),
        },
    ),
    "sora.chr.reset_arm_ik_target_pos": cmd(
        "平滑清除角色手臂/肢体 IK 的自定义目标位置并恢复原动画姿态。",
        "Reset a character's limb/arm IK target position back to animated pose.",
        {
            "chara_id": _CID,
            "name": ("IK 解算器名称", "IK solver name"),
            "duration": _DUR,
        },
    ),
    "sora.chr.start_constrain_move": cmd(
        "启动基于骨骼节点位移约束的角色跟随移动（常用于贴合动画位移）。",
        "Start node-offset constrained movement driven by a bone animation.",
        {
            "chara_id": _CID,
            "name": ("驱动位移的基准骨骼节点名", "Reference bone node name driving movement"),
            "mode": ("约束移动模式编号", "Constrained movement mode ID"),
            "scale": ("位移缩放系数", "Displacement scale factor"),
            "layer": _LAYER,
        },
    ),
    "sora.chr.reset_constrain_move": cmd(
        "停止并清除角色当前的骨骼位移约束状态。",
        "Reset and stop node-offset constrained movement on a character.",
        {"chara_id": _CID},
    ),
    "sora.chr.pin_ik": cmd(
        "将角色指定 IK 末端锁定（固定）在当前世界位置或解除锁定。",
        "Pin or unpin a character's IK effector at its current world position.",
        {
            "chara_id": _CID,
            "name": ("IK 解算器名称", "IK solver name"),
            "enabled": ("锁定开关（非 0 锁定，0 解锁）", "Pin switch (non-zero = pin, 0 = unpin)"),
            "duration": _DUR,
            "keep": ("解除或过渡时是否保持当前锁定姿势（非 0 保持）", "Keep current pinned posture during transition (non-zero = keep)"),
        },
    ),
    "sora.chr.attach_ik": cmd(
        "将角色指定 IK 末端绑定到另一角色的骨骼节点加局部偏移处。",
        "Attach a character's IK effector to a bone node on a target character with an offset.",
        {
            "chara_id": _CID,
            "name": ("IK 解算器名称", "IK solver name"),
            "node_name": ("目标角色上的骨骼节点名", "Bone node name on the target character"),
            "x": ("附加局部偏移 X", "Local attachment offset X"),
            "y": ("附加局部偏移 Y", "Local attachment offset Y"),
            "z": ("附加局部偏移 Z", "Local attachment offset Z"),
            "target_id": _TID,
        },
    ),
    "sora.chr.detach_ik": cmd(
        "解除角色指定 IK 末端的节点附着绑定。",
        "Detach a character's IK effector from its bound target node.",
        {
            "chara_id": _CID,
            "name": ("IK 解算器名称", "IK solver name"),
        },
    ),
    "sora.chr.set_look_ik_node_lock": cmd(
        "控制 Look IK 中指定骨骼关节是否跳过旋转（锁定不动）。",
        "Lock or unlock a specific joint in the character's look-at IK solver.",
        {
            "chara_id": _CID,
            "name": ("Look IK 关节对应的骨骼节点名", "Bone node name in the look-at IK chain"),
            "skip": ("跳过标志（非 0 锁定该关节并复位为单位旋转，0 恢复参与）", "Skip flag (non-zero = lock joint at identity, 0 = active)"),
        },
    ),
    "sora.chr.set_look_ik_influence": cmd(
        "平滑调整角色 Look IK（头部/眼球注视）的整体影响权重。",
        "Smoothly fade the overall influence weight of a character's look-at IK solver.",
        {
            "chara_id": _CID,
            "weight": ("目标权重（负值按默认 0.5 处理）", "Target weight (negative defaults to 0.5)"),
            "duration": ("淡入/淡出时长（秒，非正数时权重立即置为 1.0）", "Fade duration in seconds (non-positive snaps weight to 1.0)"),
        },
    ),
    "sora.chr.look_camera": cmd(
        "让角色的头部与视线平滑转向并注视当前游戏镜头。",
        "Smoothly turn a character's gaze toward the active camera.",
        {
            "chara_id": _CID,
            "duration": _DUR,
            "index": ("目标相机控制器编号（-1 为当前主相机）", "Camera controller index (-1 = active main camera)"),
        },
    ),
    "sora.chr.move_to_chr": cmd(
        "命令角色（或角色组）向指定目标角色移动，停留在设定的安全间距外。",
        "Move a character (or group) toward a target character, stopping at a given spacing.",
        {
            "group": _CGRP,
            "target": _TID,
            "speed": ("移动速度", "Movement speed"),
            "distance": ("到达目标时的保留间距", "Stopping distance from target"),
            "gait": _GAIT,
            "flags": _MFLAGS,
        },
    ),
    "sora.chr.move_to_chr_pos": cmd(
        "命令角色移动到相对目标角色朝向偏移后的位置（或建立跟随移动）。",
        "Move a character to an offset relative to a target character's transform (or start following).",
        {
            "chara_id": _CID,
            "target_id": _TID,
            "offset_x": ("相对目标朝向的局部偏移 X", "Target-local offset X"),
            "offset_y": ("相对目标朝向的局部偏移 Y", "Target-local offset Y"),
            "offset_z": ("相对目标朝向的局部偏移 Z", "Target-local offset Z"),
            "speed": ("移动速度", "Movement speed"),
            "gait": _GAIT,
            "flags": _MFLAGS,
        },
    ),
    "sora.chr.stop_turn": cmd(
        "立即中止角色当前正在进行的转向插值。",
        "Immediately stop a character's ongoing turn interpolation.",
        {"chara_id": _CID},
    ),
    "sora.chr.free_move": cmd(
        "让角色以指定世界坐标为中心、在给定半径范围内随机徘徊移动。",
        "Make a character wander randomly within a radius around a world-space center.",
        {
            "chara_id": _CID,
            "center_x": ("徘徊中心世界坐标 X", "Wander center world X"),
            "center_y": ("徘徊中心世界坐标 Y", "Wander center world Y"),
            "center_z": ("徘徊中心世界坐标 Z", "Wander center world Z"),
            "radius": ("允许随机移动的最大半径", "Maximum wander radius"),
            "speed": ("移动速度", "Movement speed"),
            "gait": _GAIT,
            "flags": _MFLAGS,
        },
    ),
    "sora.chr.free_move_base_pos": cmd(
        "让角色以自身初始基准位置为中心、在给定半径内随机徘徊移动。",
        "Make a character wander randomly around its home/base position.",
        {
            "chara_id": _CID,
            "radius": ("允许随机移动的最大半径", "Maximum wander radius"),
            "speed": ("移动速度", "Movement speed"),
            "gait": _GAIT,
            "flags": _MFLAGS,
        },
    ),
    "sora.chr.attach_load_model": cmd(
        "为角色异步加载一个附加物模型（如武器、道具、饰品）并存入指定槽位。",
        "Load an attachment model (weapon, prop, accessory) into a character's attachment slot.",
        {
            "chara_id": _CID,
            "id": _ATT_ID,
            "model": ("附加物模型资源名", "Attachment model asset name"),
            "flags": ("加载与初始化选项标志位", "Attachment load/init flags"),
        },
    ),
    "sora.chr.attach_release_obj": cmd(
        "删除并释放角色指定槽位的附加物模型。",
        "Remove and destroy the attachment object in a character's slot.",
        {
            "chara_id": _CID,
            "id": _ATT_ID,
        },
    ),
    "sora.chr.attach_obj": cmd(
        "将已加载的附加物挂载到角色的指定骨骼节点上。",
        "Bind a loaded attachment object to a parent bone node on a character.",
        {
            "chara_id": _CID,
            "id": _ATT_ID,
            "parent_node": ("角色身上的父骨骼节点名", "Parent bone node name on the character"),
            "child_node": ("附加物自身用于对齐的子节点名（空串表示根节点）", "Child node name on the attachment (empty = root)"),
        },
    ),
    "sora.chr.detach_obj": cmd(
        "将角色指定槽位的附加物从骨骼上卸下（不销毁模型，保持当前世界位置）。",
        "Detach an attachment object from its parent bone without destroying it.",
        {
            "chara_id": _CID,
            "id": _ATT_ID,
        },
    ),
    "sora.chr.attach_bind_chr_animeclip": cmd(
        "保留的附加物动画绑定接口（当前引擎版本中为空操作）。",
        "Reserved attachment animation binding command (no-op in this engine).",
        {
            "chara_id": _CID,
            "unused_1": ("保留未使用参数 1", "Unused reserved argument 1"),
            "unused_2": ("保留未使用参数 2", "Unused reserved argument 2"),
        },
    ),
    "sora.chr.attach_play_animeclip": cmd(
        "在角色指定附加物的动画层上播放骨骼动画片段。",
        "Play an animation clip on a character's attachment object.",
        {
            "chara_id": _CID,
            "attach_id": _ATT_ID,
            "clip_name": ("附加物动画片段名", "Attachment animation clip name"),
            "blend_time": ("淡入混合时长（秒）", "Cross-fade blend duration in seconds"),
            "flags": ("播放循环与选项标志位", "Playback loop and option flags"),
            "layer": _LAYER,
        },
    ),
    "sora.chr.attach_wait_animeclip": cmd(
        "挂起当前线程，直到角色指定附加物该层的动画播放完成。",
        "Wait until an attachment object's animation layer finishes playing.",
        {
            "chara_id": _CID,
            "attach_id": _ATT_ID,
            "layer": _LAYER,
        },
    ),
    "sora.chr.attach_set_animeclip_frame": cmd(
        "将角色指定附加物动画层的进度跳转到指定帧（30 FPS 基准）。",
        "Seek an attachment object's animation layer to a specific frame (30 FPS basis).",
        {
            "chara_id": _CID,
            "attach_id": _ATT_ID,
            "frame": ("目标帧位置（30 FPS 基准）", "Target frame number (30 FPS basis)"),
            "layer": _LAYER,
        },
    ),
    "sora.chr.attach_set_animeclip_speed": cmd(
        "设置角色指定附加物动画层的播放倍速。",
        "Set the playback speed multiplier for an attachment object's animation layer.",
        {
            "chara_id": _CID,
            "attach_id": _ATT_ID,
            "speed": ("动画播放倍率（1.0 为原速）", "Playback speed multiplier (1.0 = normal)"),
            "layer": _LAYER,
        },
    ),
    "sora.chr.attach_set_color": cmd(
        "平滑调整角色指定附加物的三维缩放/色彩通道乘数。",
        "Interpolate the 3-component tint/scale multiplier of a character's attachment object.",
        {
            "chara_id": _CID,
            "id": _ATT_ID,
            "x": ("X / 红色分量", "X / red component"),
            "y": ("Y / 绿色分量", "Y / green component"),
            "z": ("Z / 蓝色分量", "Z / blue component"),
            "duration": _DUR,
            "curve": _CURVE,
        },
    ),
    "sora.chr.attach_set_alpha": cmd(
        "平滑调整角色指定附加物的不透明度。",
        "Interpolate the opacity of a character's attachment object.",
        {
            "chara_id": _CID,
            "attach_id": _ATT_ID,
            "alpha": ("目标不透明度（0.0 全透明，1.0 不透明）", "Target opacity (0.0 = invisible, 1.0 = opaque)"),
            "duration": _DUR,
            "curve": _CURVE,
        },
    ),
    "sora.chr.attach_set_specular": cmd(
        "平滑调整角色指定附加物的高光/自发光附加色（RGB）。",
        "Interpolate the specular/additive RGB color of a character's attachment object.",
        {
            "chara_id": _CID,
            "id": _ATT_ID,
            "x": ("高光红色分量", "Specular red component"),
            "y": ("高光绿色分量", "Specular green component"),
            "z": ("高光蓝色分量", "Specular blue component"),
            "duration": _DUR,
            "curve": _CURVE,
        },
    ),
    "sora.chr.attach_set_rim_power": cmd(
        "平滑调整角色指定附加物的 Rim Light（边缘光）强度。",
        "Interpolate the rim-lighting power of a character's attachment object.",
        {
            "chara_id": _CID,
            "attach_id": _ATT_ID,
            "rim_power": ("目标 Rim Light 强度", "Target rim-light intensity"),
            "duration": _DUR,
            "curve": _CURVE,
        },
    ),
    "sora.chr.attach_set_stealth": cmd(
        "平滑调整角色指定附加物的光学迷彩/折射隐身强度。",
        "Interpolate the stealth refraction effect strength of an attachment object.",
        {
            "chara_id": _CID,
            "attach_id": _ATT_ID,
            "refraction": ("目标折射/隐身强度（0.0 为正常显示）", "Target stealth refraction strength (0.0 = normal)"),
            "duration": _DUR,
            "curve": _CURVE,
        },
    ),
    "sora.chr.attach_set_offset": cmd(
        "设置角色指定附加物相对挂接骨骼的局部平移、旋转（度）与缩放变换。",
        "Set the local translation, Euler rotation (degrees), and scale offset of an attachment object.",
        {
            "chara_id": _CID,
            "id": _ATT_ID,
            "translation_x": ("局部平移 X", "Local translation X"),
            "translation_y": ("局部平移 Y", "Local translation Y"),
            "translation_z": ("局部平移 Z", "Local translation Z"),
            "angle_x": ("局部旋转 X（度）", "Local rotation X in degrees"),
            "angle_y": ("局部旋转 Y（度）", "Local rotation Y in degrees"),
            "angle_z": ("局部旋转 Z（度）", "Local rotation Z in degrees"),
            "scale_x": ("局部缩放 X", "Local scale X"),
            "scale_y": ("局部缩放 Y", "Local scale Y"),
            "scale_z": ("局部缩放 Z", "Local scale Z"),
        },
    ),
    "sora.chr.face": cmd(
        "通过表情指令串切换角色的面部表情、口型或眼部动作。",
        "Apply facial expression, eye, or mouth state commands to a character.",
        {
            "chara_id": _CID,
            "text": ("表情控制指令字符串", "Facial expression command string"),
        },
    ),
    "sora.chr.set_dynamic_bone_influence": cmd(
        "平滑调整角色头发、衣摆等 Dynamic Bone 的物理生效权重。",
        "Interpolate the influence weight of a character's dynamic bones (hair/cloth physics).",
        {
            "chara_id": _CID,
            "value": ("目标物理权重（0.0 冻结跟随动画，1.0 完全物理摆动）", "Target physics weight (0.0 = animated only, 1.0 = full physics)"),
            "duration": _DUR,
            "name": ("Dynamic Bone 或根骨骼名称（空串表示全部）", "Dynamic bone or root node name (empty = all)"),
            "flags": ("匹配方式标志位（位 0 按节点粒子匹配，位 1 递归子节点）", "Selection flags (bit 0 = match by node particle, bit 1 = recursive)"),
        },
    ),
    "sora.chr.set_dynamic_bone_collider_enable": cmd(
        "开启或关闭角色模型上指定 Dynamic Bone 碰撞体（空名称操作全部）。",
        "Enable or disable a dynamic-bone collider on a character model (empty name affects all).",
        {
            "chara_id": _CID,
            "enabled": ("碰撞体开关（非 0 开启，0 禁用）", "Enable switch (non-zero = on, 0 = disabled)"),
            "collider_name": ("碰撞体名称（空字符串表示全部碰撞体）", "Collider name (empty string = all colliders)"),
        },
    ),
    "sora.chr.reset_dynamic_bone": cmd(
        "复位角色（或角色组）的 Dynamic Bone 物理状态，防止瞬移后头发衣摆穿模。",
        "Reset dynamic bone simulation state on a character (or group) to prevent post-teleport snapping.",
        {
            "chara_id": _CGRP,
            "level": ("复位等级", "Reset level"),
            "frames": ("复位后稳定步进帧数", "Stabilization frame count"),
        },
    ),
    "sora.chr.set_dynamic_bone_move_sensitivity": cmd(
        "设置角色 Dynamic Bone 对角色位移的惯性响应灵敏度。",
        "Set the movement inertia sensitivity of a character's dynamic bones.",
        {
            "chara_id": _CID,
            "value": ("惯性灵敏度系数（负值恢复默认 0.2）", "Inertia sensitivity factor (negative resets to default 0.2)"),
        },
    ),
    "sora.chr.set_light_rot": cmd(
        "平滑调整角色或场景渲染器的主光照入射方向角。",
        "Interpolate directional light angles for a character or scene renderer.",
        {
            "chara_id": ("目标角色 ID（sora.chara.NONE 表示调整场景或离屏渲染器主光）", "Target character ID (sora.chara.NONE targets field/offscreen scene light)"),
            "x": ("光照俯仰角 X（度）", "Light pitch angle X (degrees for scene light)"),
            "y": ("光照偏航角 Y（度）", "Light yaw angle Y (degrees for scene light)"),
            "duration": _DUR,
            "curve": _CURVE,
            "view": ("离屏视图编号（仅角色为 sora.chara.NONE 时生效，-1 表示主地图场景）", "Offscreen view index when chara_id is NONE (-1 = main field scene)"),
        },
    ),
    "sora.chr.set_light_rot_99": cmd(
        "同 sora.chr.set_light_rot。省略视图编号的 5 参数便捷重载（默认作用于主地图场景或目标角色）。",
        "Alias of sora.chr.set_light_rot. 5-argument overload omitting the offscreen view index.",
        {
            "chara_id": ("目标角色 ID（sora.chara.NONE 表示调整主地图场景光）", "Target character ID (sora.chara.NONE targets main field scene light)"),
            "x": ("光照俯仰角 X", "Light pitch angle X"),
            "y": ("光照偏航角 Y", "Light yaw angle Y"),
            "duration": _DUR,
            "curve": _CURVE,
        },
    ),
    "sora.chr.reset_light_rot": cmd(
        "将角色或场景渲染器的光照方向重置回默认值。",
        "Reset directional light angles to default for a character or scene view.",
        {
            "chara_id": ("目标角色 ID（sora.chara.NONE 表示重置场景或离屏渲染器主光）", "Target character ID (sora.chara.NONE resets field/offscreen scene light)"),
            "view": ("离屏视图编号（仅角色为 sora.chara.NONE 时生效，-1 表示主地图场景）", "Offscreen view index when chara_id is NONE (-1 = main field scene)"),
        },
    ),
    "sora.chr.reset_light_rot_100": cmd(
        "同 sora.chr.reset_light_rot。省略视图编号的单参数便捷重载。",
        "Alias of sora.chr.reset_light_rot. Single-argument overload omitting the view index.",
        {"chara_id": ("目标角色 ID（sora.chara.NONE 表示重置主地图场景光）", "Target character ID (sora.chara.NONE resets main field scene light)")},
    ),
    "sora.chr.allow_attack_homing_rot": cmd(
        "在动作脚本中开启玩家攻击时的自动索敌追踪转向角度与转速。",
        "Configure player attack homing rotation angle and turn speed during an action.",
        {
            "chara_id": _CID,
            "homing_angle_deg": ("最大自动索敌追踪角（度）", "Maximum homing turn angle in degrees"),
            "homing_turn_speed_deg": ("追踪转向角速度（度/秒）", "Homing angular speed in degrees/sec"),
        },
    ),
    "sora.chr.allow_attack_lever": cmd(
        "在动作脚本中允许或禁止玩家在攻击期间通过摇杆微调朝向。",
        "Allow or disallow directional stick steering during a player attack.",
        {
            "chara_id": _CID,
            "enabled": ("摇杆微调开关（非 0 允许，0 禁止）", "Enable stick steering (non-zero = allow, 0 = disallow)"),
        },
    ),
    "sora.chr.allow_attack_turn_rot": cmd(
        "在动作脚本中设置玩家攻击期间手动转向的最大角度限制。",
        "Set the maximum manual turn angle allowed during a player attack.",
        {
            "chara_id": _CID,
            "turn_limit_deg": ("允许的最大转向角度（度）", "Maximum manual turn limit in degrees"),
        },
    ),
    "sora.chr.allow_controll": cmd(
        "在动作脚本中开放玩家动作取消窗口（允许打断当前动作执行闪避、移动等）。",
        "Open player action-cancel windows (allowing dodge, movement, etc.) during an action.",
        {
            "chara_id": _CID,
            "cancel_mask": ("允许取消的动作类型位掩码", "Bitmask of actions allowed to cancel the current motion"),
        },
    ),
    "sora.chr.allow_next_attack": cmd(
        "在动作脚本中触发或开放下一段连击动作的衔接窗口。",
        "Open or trigger the follow-up combo attack transition window.",
        {
            "chara_id": _CID,
            "input": ("允许衔接的输入动作类型编号", "Allowed follow-up input action type"),
        },
    ),
    "sora.chr.allow_next_attack_input": cmd(
        "在动作脚本中设置玩家可预输入的后续动作类型掩码。",
        "Set the accepted buffered-input action flags on the controlled player character.",
        {
            "chara_id": _CID,
            "flags": ("接受预输入的动作标志位掩码", "Accepted player action bitmask"),
        },
    ),
    "sora.chr.set_disable_damage_time": cmd(
        "为玩家角色设置无敌免伤持续时长（秒）。",
        "Set the invulnerability (damage-disabled) duration for the player character.",
        {
            "chara_id": _CID,
            "value": ("无敌持续时长（秒）", "Invulnerability duration in seconds"),
        },
    ),
    "sora.chr.set_super_armor_time": cmd(
        "为玩家角色设置霸体（不受受击硬直）持续时长（秒）。",
        "Set the super-armor (flinch immunity) duration for the player character.",
        {
            "chara_id": _CID,
            "value": ("霸体持续时长（秒）", "Super-armor duration in seconds"),
        },
    ),
    "sora.chr.set_animeclip_weight": cmd(
        "平滑调整角色指定动画层的混合权重。",
        "Interpolate the blend weight of a character's animation layer.",
        {
            "chara_id": _CID,
            "weight": ("目标层权重（0.0~1.0）", "Target layer weight (0.0 to 1.0)"),
            "duration": _DUR,
            "layer": _LAYER,
        },
    ),
    "sora.chr.set_rim_power": cmd(
        "平滑调整角色模型的 Rim Light（边缘光）强度通道。",
        "Interpolate a character model's rim-light intensity channel.",
        {
            "chara_id": _CID,
            "value": ("目标 Rim Light 强度", "Target rim-light intensity"),
            "duration": _DUR,
            "curve": _CURVE,
            "index": ("Rim Light 槽位索引（0~3）", "Rim-light channel slot index (0-3)"),
            "alternate": ("是否使用备用基准组（非 0 开启）", "Use alternate baseline (non-zero = on)"),
        },
    ),
    "sora.chr.set_stealth": cmd(
        "平滑调整角色模型的光学迷彩/折射隐身强度。",
        "Interpolate a character model's stealth refraction effect strength.",
        {
            "chara_id": _CID,
            "value": ("目标隐身折射强度（0.0 为正常显示）", "Target stealth refraction strength (0.0 = normal)"),
            "duration": _DUR,
            "curve": _CURVE,
        },
    ),
    "sora.chr.set_talk_event": cmd(
        "动态修改指定角色的对话触发脚本函数与交互提示文字。",
        "Set the talk interaction script function and prompt text for a character.",
        {
            "chara_id": _CID,
            "script_name": ("对话脚本函数名（支持 \"脚本名.函数名\"）", "Talk handler function name (\"script.func\" or local)"),
            "func_name": ("角色头顶或交互气泡的提示文本（空串保留默认）", "Interaction prompt label (empty keeps default)"),
        },
    ),
    "sora.chr.check_asset_name": cmd(
        "检查角色的当前模型资源名是否与指定名称一致。",
        "Check whether a character's model asset name matches the given name.",
        {
            "chara_id": _CID,
            "name": ("待比对的模型资源名（如 \"chr0000\"）", "Model asset name to compare"),
        },
        r=("模型资源名匹配时返回 true", "True if the character's model asset name matches"),
    ),
    "sora.chr.check_status_id": cmd(
        "检查角色的状态表条目名是否与指定名称一致。",
        "Check whether a character's status table identifier matches the given name.",
        {
            "chara_id": _CID,
            "name": ("待比对的状态表条目名", "Status table ID string to compare"),
        },
        r=("状态表条目名匹配时返回 true", "True if the character's status ID matches"),
    ),
    "sora.chr.get_distance": cmd(
        "计算角色到目标角色（或战斗目标）之间扣除双方碰撞半径后的边缘距离。",
        "Get the edge-to-edge distance between a character and a target character (subtracting radii).",
        {
            "chara_id": _CID,
            "target": _TID,
        },
        r=("双方边缘间距（米）", "Edge-to-edge distance in world units"),
    ),
    "sora.chr.create_clone": cmd(
        "以已有角色为模板复制生成一名分身/克隆角色实体。",
        "Spawn a cloned character actor based on an existing character.",
        {
            "chara_id": ("要分配给克隆体的新角色 ID", "New character ID for the clone"),
            "id": ("作为模板的源角色 ID", "Source character ID to clone from"),
            "state_flags": ("克隆体的初始角色状态标志位", "Initial character state flag bits for the clone"),
        },
    ),
    "sora.chr.jump_to": cmd(
        "命令角色沿抛物线跳跃到指定的世界坐标落点。",
        "Make a character jump along a parabolic arc to a world-space landing point.",
        {
            "chara_id": _CID,
            "x": ("落点世界坐标 X", "Landing world X coordinate"),
            "y": ("落点世界坐标 Y", "Landing world Y coordinate"),
            "z": ("落点世界坐标 Z", "Landing world Z coordinate"),
            "height": ("跳跃最高点相对高度", "Peak jump height"),
            "gravity": ("重力加速度参数", "Gravity acceleration"),
            "gait": _GAIT,
            "flags": _MFLAGS,
        },
    ),
    "sora.chr.jump_to_chr": cmd(
        "命令角色沿抛物线跳跃到目标角色附近（保持指定间距）。",
        "Make a character jump along an arc toward a target character, stopping at the given spacing.",
        {
            "chara_id": _CID,
            "target_id": _TID,
            "spacing": ("落地时与目标保持的边缘间距", "Landing clearance spacing from target"),
            "height": ("跳跃最高点相对高度", "Peak jump height"),
            "gravity": ("重力加速度参数", "Gravity acceleration"),
            "gait": _GAIT,
            "flags": _MFLAGS,
        },
    ),
    "sora.chr.get_jump_max_height_time_remain": cmd(
        "获取角色当前跳跃距离到达最高点还剩余的时间（秒）。",
        "Get the remaining time in seconds until the character's current jump reaches its apex.",
        {"chara_id": _CID},
        r=("距离最高点的剩余时间（秒，未跳跃或已过最高点时为 0）", "Seconds remaining until jump apex (0 if not jumping or past apex)"),
    ),
    "sora.chr.add_foot_step": cmd(
        "为角色动画注册一条帧触发的脚步声/落脚特效事件。",
        "Register a frame-triggered footstep sound/effect event for a character.",
        {
            "chara_id": _CID,
            "frame": ("触发帧位置（30 FPS 基准）", "Trigger frame number (30 FPS basis)"),
            "layer": _LAYER,
            "node_name": ("对应的脚部骨骼节点名", "Foot bone node name"),
            "flags": ("脚步事件选项标志位", "Footstep event option flags"),
            "kind": ("脚步声/特效种类编号", "Footstep sound/VFX kind ID"),
        },
    ),
    "sora.chr.clear_foot_step": cmd(
        "清空角色已注册的全部动画脚步事件。",
        "Clear all registered footstep events on a character.",
        {"chara_id": _CID},
    ),
    "sora.chr.set_display_name": cmd(
        "临时覆盖指定角色在对话窗口与界面中显示的名称。",
        "Override the display name shown for a character in dialogue and UI.",
        {
            "chara_id": _CID,
            "name": ("新的显示名称（空字符串恢复默认名称）", "Override display name (empty string restores default)"),
        },
    ),
    "sora.chr.knockback": cmd(
        "对目标角色施加击退位移效果（沿施力者指向目标的方向推开）。",
        "Apply a knockback displacement to a character away from a source character.",
        {
            "first_id": ("受击退的目标角色 ID（支持 sora.chara.*）", "Character ID to be knocked back (supports sora.chara.*)"),
            "second_id": ("击退来源/施力方向参考角色 ID", "Source character ID defining knockback direction"),
            "power": ("击退总距离或力度", "Knockback distance / force"),
            "duration": ("击退持续时长（秒）", "Knockback duration in seconds"),
            "curve": _CURVE,
            "ratio": ("击退衰减/权重比例", "Knockback attenuation / weight ratio"),
        },
    ),
    "sora.chr.vibrate": cmd(
        "让角色模型在原地剧烈抖动（常用于受击硬直或震惊演出）。",
        "Shake a character's model in place (commonly used for hit-stop or shock reactions).",
        {
            "chara_id": _CID,
            "x": ("X 方向抖动幅度", "Shake amplitude along X"),
            "y": ("Y 方向抖动幅度", "Shake amplitude along Y"),
            "z": ("Z 方向抖动幅度", "Shake amplitude along Z"),
            "duration": ("抖动持续时长（秒）", "Shake duration in seconds"),
        },
    ),
    "sora.chr.set_speed": cmd(
        "调整指定角色的局部时间流速倍率（支持延迟触发与平滑过渡）。",
        "Set a character's local time-scale multiplier with optional delay and interpolation.",
        {
            "chara_id": _CID,
            "value": ("目标时间倍率（1.0 为原速，0.0 为静止）", "Target time scale (1.0 = normal, 0.0 = frozen)"),
            "delay": ("开始过渡前的延迟时间（秒）", "Delay before starting interpolation in seconds"),
            "duration": _DUR,
            "curve": _CURVE,
        },
    ),
    "sora.chr.get_ani_param": cmd(
        "查询角色动画脚本运行时的参数值。",
        "Query a runtime animation script parameter value for a character.",
        {
            "chara_id": _CID,
            "key": ("动画参数类型编号", "Animation parameter key ID"),
            "index": ("子项索引", "Sub-item index"),
        },
        r=("查询到的浮点参数值", "Queried floating-point animation parameter"),
    ),
    "sora.chr.set_talk_distance": cmd(
        "设置角色允许触发对话交互的额外距离余量。",
        "Set the extra interaction distance margin for talking to a character.",
        {
            "chara_id": _CID,
            "value": ("对话触发距离余量（非正数时恢复默认 0.75）", "Talk distance margin (non-positive resets to default 0.75)"),
        },
    ),
    "sora.chr.set_collision_radius": cmd(
        "平滑调整角色的碰撞体半径。",
        "Interpolate a character's collision capsule radius.",
        {
            "chara_id": _CID,
            "value": ("目标碰撞半径", "Target collision radius"),
            "duration": _DUR,
            "curve": _CURVE,
        },
    ),
    "sora.chr.reset_collision_radius": cmd(
        "将角色的碰撞体半径平滑恢复为角色默认值。",
        "Smoothly restore a character's collision radius to its default value.",
        {
            "chara_id": _CID,
            "duration": _DUR,
            "curve": _CURVE,
        },
    ),
    "sora.chr.update": cmd(
        "立即强制刷新一次角色模型与骨骼变换矩阵。",
        "Immediately force a model and transform update for a character.",
        {"chara_id": _CID},
    ),
    "sora.chr.create_joint_controller": cmd(
        "为角色模型的指定骨骼节点创建程序化骨骼覆盖控制器。",
        "Create a procedural bone-override controller on a character's model node.",
        {
            "chara_id": _CID,
            "name": _NODE,
        },
    ),
    "sora.chr.delete_joint_controller": cmd(
        "淡出并删除角色指定骨骼节点的程序化覆盖控制器。",
        "Fade out and remove a procedural bone-override controller from a character node.",
        {
            "chara_id": _CID,
            "name": _NODE,
            "duration": ("权重淡出时长（秒，0 为立即移除）", "Weight fade-out duration in seconds (0 = immediate)"),
            "curve": _CURVE,
        },
    ),
    "sora.chr.set_joint_pos": cmd(
        "通过骨骼覆盖控制器平滑调整指定骨骼节点的局部平移偏移。",
        "Interpolate the local translation override on a character bone node.",
        {
            "chara_id": _CID,
            "node_name": _NODE,
            "x": ("局部平移 X", "Local translation X"),
            "y": ("局部平移 Y", "Local translation Y"),
            "z": ("局部平移 Z", "Local translation Z"),
            "duration": _DUR,
            "curve": _CURVE,
            "flags": ("保留选项标志位", "Reserved option flags"),
        },
    ),
    "sora.chr.set_joint_rot": cmd(
        "通过骨骼覆盖控制器平滑调整指定骨骼节点的局部欧拉旋转角（度）。",
        "Interpolate the local Euler rotation override (degrees) on a character bone node.",
        {
            "chara_id": _CID,
            "node_name": _NODE,
            "rot_x": ("局部旋转 X（度）", "Local rotation X in degrees"),
            "rot_y": ("局部旋转 Y（度）", "Local rotation Y in degrees"),
            "rot_z": ("局部旋转 Z（度）", "Local rotation Z in degrees"),
            "duration": _DUR,
            "curve": _CURVE,
            "flags": ("保留选项标志位", "Reserved option flags"),
        },
    ),
    "sora.chr.set_joint_scl": cmd(
        "通过骨骼覆盖控制器平滑调整指定骨骼节点的局部缩放比例。",
        "Interpolate the local scale override on a character bone node.",
        {
            "chara_id": _CID,
            "node_name": _NODE,
            "scale_x": ("局部缩放 X", "Local scale X"),
            "scale_y": ("局部缩放 Y", "Local scale Y"),
            "scale_z": ("局部缩放 Z", "Local scale Z"),
            "duration": _DUR,
            "curve": _CURVE,
            "flags": ("保留选项标志位", "Reserved option flags"),
        },
    ),
    "sora.chr.move_forward_accelerate": cmd(
        "命令角色沿当前朝向带加速与减速过程向前（或向后）滑行一段距离。",
        "Move a character forward (or backward if speed is negative) with explicit acceleration and deceleration phases.",
        {
            "chara_id": _CID,
            "speed": ("峰值移动速度（负值表示沿反方向退行）", "Peak speed (negative moves backward)"),
            "accel_time": ("加速段时长（秒）", "Acceleration duration in seconds"),
            "decel_time": ("减速段时长（秒，负值表示持续滑行不减速）", "Deceleration duration in seconds (negative = long coast)"),
            "gait": _GAIT,
            "flags": _MFLAGS,
        },
    ),
    "sora.chr.wait_turn_ratio": cmd(
        "挂起当前线程，直到角色的当前转向进度达到指定归一化比例（0.0~1.0）。",
        "Wait until the character's ongoing turn reaches a normalized completion ratio (0.0 to 1.0).",
        {
            "chara_id": _CID,
            "target": ("目标转向完成比例（0.0~1.0）", "Target normalized turn progress (0.0 to 1.0)"),
        },
    ),
    "sora.chr.move_to_path": cmd(
        "命令角色沿地图中预置的命名路径对象移动。",
        "Move a character along a named spline path placed in the field map.",
        {
            "chara_id": _CID,
            "path_name": ("地图路径对象名称", "Field map path object name"),
            "speed": ("沿路径移动速度", "Movement speed along the path"),
            "start_distance": ("路径起始进度位置", "Starting progress/distance along the path"),
            "gait": _GAIT,
            "flags": _MFLAGS,
            "turn_rate": ("路径拐弯时的转向速率", "Turning rate along path curves"),
            "end_distance": ("跟随或终止距离余量", "Follow spacing / end distance margin"),
        },
    ),
    "sora.chr.show_emotion": cmd(
        "在角色头顶弹出情绪气泡图标（如感叹号、问号、汗滴、音符等）。",
        "Show an emotion balloon icon above a character's head (exclamation, sweat, note, etc.).",
        {
            "emotion_id": ("情绪图标类型编号", "Emotion balloon icon ID"),
            "chara_id": _CID,
            "offset_x": ("相对头顶的显示偏移 X", "Display offset X"),
            "offset_y": ("相对头顶的显示偏移 Y", "Display offset Y"),
            "offset_z": ("相对头顶的显示偏移 Z", "Display offset Z"),
            "scale": ("图标缩放倍率", "Icon scale multiplier"),
            "flags": ("图标显示选项标志位", "Display option flags"),
        },
    ),
    "sora.chr.wait_emotion": cmd(
        "挂起当前线程，直到角色头顶当前打开的情绪图标演出结束并关闭。",
        "Wait until the character's active emotion balloon finishes and closes.",
        {"chara_id": _CID},
    ),
    "sora.chr.stop_emotion": cmd(
        "立即关闭角色头顶正在显示的情绪图标。",
        "Immediately close any active emotion balloon above a character.",
        {"chara_id": _CID},
    ),
    "sora.chr.attach_chr": cmd(
        "将另一名角色挂接到主角色的指定骨骼节点上随其运动。",
        "Attach another character onto a bone node of a parent character.",
        {
            "chara_id": ("作为承载父级的角色 ID（支持 sora.chara.*）", "Parent character ID (supports sora.chara.*)"),
            "node_name": ("父角色上的挂接骨骼节点名", "Bone node name on the parent character"),
            "other_chara_id": ("要被挂接的子角色 ID", "Child character ID to attach"),
            "offset_x": ("相对挂接节点的偏移 X", "Local offset X"),
            "offset_y": ("相对挂接节点的偏移 Y", "Local offset Y"),
            "offset_z": ("相对挂接节点的偏移 Z", "Local offset Z"),
        },
    ),
    "sora.chr.detach_chr": cmd(
        "解除两名角色之间的骨骼挂接绑定关系。",
        "Detach a child character from its parent character.",
        {
            "chara_id": ("父角色 ID（支持 sora.chara.*）", "Parent character ID (supports sora.chara.*)"),
            "chara_id_2": ("要解绑的子角色 ID", "Child character ID to detach"),
        },
    ),
    "sora.chr.replace_material": cmd(
        "切换角色的材质替换模式（如石像化、全息、特效覆盖等）。",
        "Switch a character's material replacement mode.",
        {
            "chara_id": _CID,
            "mode": ("材质替换模式编号（0 恢复原材质）", "Material replacement mode ID (0 = restore original)"),
        },
    ),
    "sora.chr.set_move_sensor": cmd(
        "为移动中的角色配置前方障碍/避让感应区域及停顿恢复参数。",
        "Configure a character's movement obstacle-avoidance sensor box and pause/resume timing.",
        {
            "chara_id": _CID,
            "center_x": ("感应盒中心局部偏移 X", "Sensor box local center X"),
            "center_y": ("感应盒中心局部偏移 Y", "Sensor box local center Y"),
            "center_z": ("感应盒中心局部偏移 Z", "Sensor box local center Z"),
            "half_extent_x": ("感应盒半宽 X", "Sensor box half-extent X"),
            "half_extent_z": ("感应盒半深 Z", "Sensor box half-extent Z"),
            "stop_fade": ("遇到遮挡时停步的淡出时长（秒）", "Stop fade-out duration when blocked in seconds"),
            "wait_limit": ("最长等待让行时长（秒）", "Maximum wait limit before resuming in seconds"),
            "restart_accel_time": ("恢复前进时的重新加速时长（秒）", "Re-acceleration time on resume in seconds"),
        },
    ),
    "sora.chr.set_stand_type": cmd(
        "设置角色静止站立时的避让/占位形状类型与尺寸参数。",
        "Set a character's standing footprint type and dimensions.",
        {
            "chara_id": _CID,
            "stand_type": ("站立占位类型编号", "Standing footprint type ID"),
            "param_a": ("占位长度参数", "Footprint length parameter"),
            "param_b": ("占位宽度参数", "Footprint width parameter"),
        },
    ),
    "sora.chr.get_joint_pos": cmd(
        "获取角色指定骨骼节点的三维坐标，并通过输出参数写回。",
        "Read the 3D position of a character's bone node into output references.",
        {
            "chara_id": _CID,
            "node_name": _NODE,
            "out_x": ("输出坐标 X", "Output X coordinate"),
            "out_y": ("输出坐标 Y", "Output Y coordinate"),
            "out_z": ("输出坐标 Z", "Output Z coordinate"),
            "flags": ("坐标空间标志（位 2 世界坐标，位 0 局部平移，否则角色空间坐标）", "Coordinate space flags (bit 2 = world, bit 0 = local, else actor space)"),
        },
    ),
    "sora.chr.merge_ani_script": cmd(
        "加载并合并一份附加动画脚本（ani/<名称>）到角色的可调用函数表中。",
        "Load and merge an additional Ani script (ani/<name>) into a character's script table.",
        {
            "chara_id": _CID,
            "name": ("附加动画脚本名（不含目录前缀）", "Ani script name (without directory prefix)"),
        },
    ),
    "sora.chr.turn_to_fit_chr": cmd(
        "让角色（或角色组）平滑转身到与目标角色相同的朝向（可叠加角度偏移）。",
        "Smoothly turn a character (or group) to match another character's facing yaw plus an offset.",
        {
            "group": _CGRP,
            "target": _TID,
            "offset": ("相对目标朝向叠加的偏航角偏移（度）", "Additional yaw offset in degrees"),
            "duration": _DUR,
            "flags": _TFLAGS,
            "curve": _CURVE,
        },
    ),
    "sora.chr.get_animeclip_speed": cmd(
        "获取角色指定动画层当前的播放速度倍率。",
        "Get the current playback speed multiplier of a character's animation layer.",
        {
            "chara_id": _CID,
            "layer": _LAYER,
        },
        r=("当前动画播放倍率（角色不存在时返回 0.0）", "Current animation speed multiplier (0.0 if character not found)"),
    ),
    "sora.chr.has_ani_function": cmd(
        "检查指定角色已挂载的动画脚本中是否存在目标函数。",
        "Check whether a character's loaded Ani scripts define a given function.",
        {
            "chara_id": _CID,
            "name": ("要查询的动画脚本函数名", "Ani script function name to check"),
        },
        r=("存在该函数时返回 true", "True if the Ani function exists on the character"),
    ),
    "sora.chr.is_exist": cmd(
        "检查指定 ID 的角色实体当前是否存在于场景中。",
        "Check whether a character actor with the given ID currently exists in the scene.",
        {"chara_id": _CID},
        r=("角色存在时返回 true", "True if the character exists"),
    ),
    "sora.chr.change_skin": cmd(
        "切换角色的模型外观/服装皮肤（支持同步或异步加载，并自动刷新战斗头像与挂件）。",
        "Switch a character's model skin/costume (synchronously or asynchronously) and refresh portraits/bindings.",
        {
            "chara_id": _CID,
            "skin": ("目标皮肤/模型资源名", "Target skin / model asset name"),
            "immediate": ("是否使用后台异步任务切换（非 0 走读取线程异步加载）", "Whether to load via async background task (non-zero = async)"),
        },
    ),
    "sora.chr.is_armed": cmd(
        "查询角色当前是否处于拔出武器的武装状态。",
        "Query whether a character is currently in an armed (weapon drawn) state.",
        {"chara_id": _CID},
        r=("武装状态值（非 0 表示已拔出武器）", "Armed state value (non-zero if armed)"),
    ),
    "sora.chr.attach_to_map_obj": cmd(
        "将角色挂接到地图物体的指定骨骼节点上随地图物体移动（如电梯、船只、飞艇）。",
        "Attach a character to a bone node on a field map object (e.g. elevator, ship, airship).",
        {
            "chara_id": _CID,
            "object_name": ("地图物体名称（空字符串表示当前脚本所属地图物体）", "Map object name (empty string uses the thread's owning map object)"),
            "node_name": ("地图物体模型上的挂接节点名", "Node name on the map object model"),
            "x": ("相对挂接节点的局部偏移 X", "Local offset X"),
            "y": ("相对挂接节点的局部偏移 Y", "Local offset Y"),
            "z": ("相对挂接节点的局部偏移 Z", "Local offset Z"),
        },
    ),
    "sora.chr.detach_from_map_obj": cmd(
        "解除角色与地图物体的挂接关系，并将当前世界坐标与朝向回写至角色。",
        "Detach a character from its parent map object and bake its world position and rotation.",
        {"chara_id": _CID},
    ),
    "sora.chr.set_wind_influence": cmd(
        "平滑调整风场对角色头发、衣摆动态骨骼的影响强度。",
        "Interpolate how strongly field wind affects a character's dynamic bones.",
        {
            "chara_id": _CID,
            "value": ("目标风力影响强度", "Target wind influence strength"),
            "duration": _DUR,
            "curve": _CURVE,
        },
    ),
    "sora.chr.adjust_motion_speed_by_move_to_speed": cmd(
        "设置角色移动速度与步态动画播放速率之间的映射范围。",
        "Configure the linear mapping between character movement speed and gait animation speed.",
        {
            "chara_id": _CID,
            "min_move_speed": ("映射下限对应的移动速度", "Lower bound movement speed"),
            "max_move_speed": ("映射上限对应的移动速度", "Upper bound movement speed"),
            "min_motion_speed": ("下限对应的最小动画倍率", "Minimum animation speed multiplier"),
            "max_motion_speed": ("上限对应的最大动画倍率", "Maximum animation speed multiplier"),
        },
    ),
    "sora.chr.set_move_end_turn": cmd(
        "设置角色移动结束停步时的自动收尾转向角度与混合参数。",
        "Configure automatic end-of-movement turn alignment angles and blend parameters.",
        {
            "chara_id": _CID,
            "turn_angle": ("目标收尾转向角度（度）", "End-turn angle threshold in degrees"),
            "turn_speed": ("收尾转向速度/角度参数（度）", "End-turn angular rate / limit in degrees"),
            "turn_mode": ("收尾转向模式编号", "End-turn mode ID"),
            "blend_time": ("转向结束角度容差/过渡参数", "End-turn blend / tolerance parameter"),
        },
    ),
    "sora.chr.set_bounding": cmd(
        "手动覆盖角色模型用于视锥剔除的 AABB 包围盒。",
        "Override the axis-aligned bounding box (AABB) used for culling a character model.",
        {
            "chara_id": _CID,
            "min_x": ("包围盒最小点 X", "Bounding box min X"),
            "min_y": ("包围盒最小点 Y", "Bounding box min Y"),
            "min_z": ("包围盒最小点 Z", "Bounding box min Z"),
            "max_x": ("包围盒最大点 X", "Bounding box max X"),
            "max_y": ("包围盒最大点 Y", "Bounding box max Y"),
            "max_z": ("包围盒最大点 Z", "Bounding box max Z"),
        },
    ),
    "sora.chr.reset_bounding": cmd(
        "将角色模型的包围盒恢复为模型资源默认定义。",
        "Reset a character model's culling bounding box back to its asset default.",
        {"chara_id": _CID},
    ),
    "sora.chr.set_node_visible": cmd(
        "显示或隐藏角色模型中指定名称的网格节点（如武器、帽子、道具部件）。",
        "Show or hide a named mesh node on a character model (e.g. weapon, hat, accessory).",
        {
            "chara_id": _CID,
            "name": ("要控制显隐的网格节点名", "Mesh node name"),
            "value": ("显示开关（非 0 显示，0 隐藏）", "Visibility switch (non-zero = visible, 0 = hidden)"),
        },
    ),
    "sora.chr.set_shop_function": cmd(
        "为角色绑定商店交互脚本与商店入口参数。",
        "Bind a shop interaction script function and metadata to a character.",
        {
            "chara_id": _CID,
            "script_name": ("商店脚本名或函数名", "Shop script / function name"),
            "func_name": ("商店入口函数名", "Shop entry function name"),
            "extra_name": ("附加标识或提示文本", "Additional label or prompt string"),
        },
    ),
    "sora.chr.is_attach_asset": cmd(
        "检查角色当前是否已挂接指定模型资源（提供父节点名时同时校验挂接位置）。",
        "Check whether a character currently has a specific attachment model bound (optionally on a specific parent node).",
        {
            "chara_id": _CID,
            "model_name": ("要检查的附加物模型资源名", "Attachment model asset name"),
            "node_name": ("要求匹配的父骨骼节点名（空串表示不限节点）", "Parent bone node name filter (empty = any node)"),
        },
        r=("已挂接匹配模型时返回 1，否则返回 0", "1 if a matching attachment is mounted, otherwise 0"),
    ),
    "sora.chr.load_replace_material": cmd(
        "从指定模型资源加载一组材质替换方案并登记到角色的替换槽位。",
        "Load a material replacement entry from a model asset into a character's replacer slot.",
        {
            "chara_id": _CID,
            "id": ("材质替换条目槽位编号", "Material replacement entry slot ID"),
            "model_name": ("提供替换材质的模型资源名", "Source model asset name providing replacement materials"),
        },
    ),
    "sora.chr.release_replace_material": cmd(
        "卸载并移除角色指定槽位的材质替换条目。",
        "Unload and remove a material replacement entry from a character.",
        {
            "chara_id": _CID,
            "entry": ("要移除的材质替换条目编号", "Material replacement entry ID to remove"),
        },
    ),
    "sora.chr.set_replace_material_enable": cmd(
        "启用或停用角色指定槽位的已加载材质替换效果。",
        "Enable or disable a loaded material replacement entry on a character.",
        {
            "chara_id": _CID,
            "id": ("材质替换条目槽位编号", "Material replacement entry slot ID"),
            "enabled": ("启用开关（非 0 启用，0 停用）", "Enable switch (non-zero = enabled, 0 = disabled)"),
        },
    ),
    "sora.chr.is_node_exist": cmd(
        "检查角色当前加载的模型中是否存在指定名称的骨骼或网格节点。",
        "Check whether a named bone or mesh node exists in a character's model.",
        {
            "chara_id": _CID,
            "name": ("要检查的节点名称", "Node name to check"),
        },
        r=("模型中存在该节点时返回 true", "True if the node exists in the character model"),
    ),
    "sora.chr.get_animeclip_time_length": cmd(
        "获取角色指定动画层当前动画片段的总时长（秒）。",
        "Get the total duration in seconds of the animation playing on a character layer.",
        {
            "chara_id": _CID,
            "layer": _LAYER,
        },
        r=("当前动画片段总时长（秒，无动画或角色不存在时为 0.0）", "Clip length in seconds (0.0 if none)"),
    ),
    "sora.chr.is_other_chr_nearby": cmd(
        "检测指定角色前方视野扇区内是否存在其他活跃角色。",
        "Check whether another active character is within a given distance and forward viewing cone.",
        {
            "chara_id": _CID,
            "range": ("检测最大边缘距离", "Maximum edge-to-edge detection distance"),
            "max_angle": ("前方视野半角（度，负值按 180 度全周检测）", "Forward half-angle in degrees (negative = 180° full circle)"),
        },
        r=("检测到附近有其他角色时返回 1，否则返回 0", "1 if another character is in sight/range, otherwise 0"),
    ),
    "sora.chr.create_dynamic_bone_collider_plane": cmd(
        "在角色模型上创建一个平面型动态骨骼碰撞体（防止衣摆穿透地面或坐椅）。",
        "Create a plane-shaped dynamic-bone collider on a character model (e.g. for sitting/floor contact).",
        {
            "chara_id": _CID,
            "id": ("碰撞体编号", "Collider ID"),
            "point_x": ("平面基准点 X", "Plane origin point X"),
            "point_y": ("平面基准点 Y", "Plane origin point Y"),
            "point_z": ("平面基准点 Z", "Plane origin point Z"),
            "angle_x": ("平面法线欧拉角 X（度）", "Plane orientation X in degrees"),
            "angle_y": ("平面法线欧拉角 Y（度）", "Plane orientation Y in degrees"),
            "angle_z": ("平面法线欧拉角 Z（度）", "Plane orientation Z in degrees"),
            "name": ("附着的骨骼节点名（flags 位 0 置位时生效）", "Bone node to attach the plane to (when bit 0 of flags is set)"),
            "flags": ("碰撞体选项标志位（位 0 附着至指定骨骼）", "Collider option flags (bit 0 = attach to bone node)"),
        },
    ),
    "sora.chr.delete_dynamic_bone_collider": cmd(
        "删除角色模型上指定编号的自定义动态骨骼碰撞体。",
        "Remove a custom dynamic-bone collider from a character model by ID.",
        {
            "chara_id": _CID,
            "id": ("要删除的碰撞体编号", "Collider ID to remove"),
        },
    ),
    "sora.chr.pause_move": cmd(
        "暂停或恢复角色当前正在执行的路径/目标移动。",
        "Pause or resume a character's ongoing movement.",
        {
            "chara_id": _CID,
            "pause": ("暂停开关（非 0 暂停，0 恢复）", "Pause switch (non-zero = pause, 0 = resume)"),
            "duration": ("停顿或恢复动作的混合时长（秒）", "Blend transition duration in seconds"),
        },
    ),
    "sora.chr.set_shadow_dir": cmd(
        "设置地图场景渲染器 SSAO 的光源投影方向向量。",
        "Set the field scene renderer's SSAO directional shadow vector.",
        {
            "x": ("方向向量 X 分量", "Direction vector X"),
            "y": ("方向向量 Y 分量", "Direction vector Y"),
            "z": ("方向向量 Z 分量", "Direction vector Z"),
        },
    ),
    "sora.chr.turn_to_camera": cmd(
        "让角色平滑转身面向当前游戏镜头所在方向。",
        "Smoothly turn a character to face the active camera.",
        {
            "chara_id": _CID,
            "duration": _DUR,
            "length": ("镜头方向参考偏移/距离参数", "Camera look reference length/offset"),
            "curve": _CURVE,
        },
    ),
    "sora.chr.turn_to_safety_angle": cmd(
        "让角色平滑转身面向周围视野开阔、无墙体遮挡的安全方向。",
        "Smoothly turn a character toward an unobstructed open direction.",
        {
            "chara_id": _CID,
            "duration": ("转向检测与插值主时长（秒）", "Primary turn duration in seconds"),
            "length": ("障碍探测射线长度", "Obstacle probe distance"),
            "curve": _CURVE,
            "offset": ("附加角度偏移（度）", "Additional yaw offset in degrees"),
            "duration_2": ("辅助转向时长（秒）", "Secondary turn duration in seconds"),
            "flags": _TFLAGS,
            "curve_2": ("辅助转向缓动曲线类型", "Secondary easing curve type"),
        },
    ),
    "sora.chr.get_move_distance": cmd(
        "获取角色本帧实际移动的三维距离或折算后的实时移动速率。",
        "Get the character's 3D movement distance for the current frame or its instantaneous speed.",
        {
            "chara_id": _CID,
            "use_value": ("是否读取实际位移（非 0 读取，0 返回 0）", "Return actual value flag (0 returns 0)"),
            "per_second": ("是否换算为每秒速率（非 0 除以帧时间步长）", "Convert to units/second (non-zero divides by delta time)"),
        },
        r=("三维移动距离或瞬时速率", "3D movement distance or speed (units/sec)"),
    ),
    "sora.chr.start_eye_dart": cmd(
        "开启角色眼球的自然随机微动（扫视/眨眼抖动），增加站姿生动感。",
        "Start subtle random eye-darting motion on a character's facial controller.",
        {
            "chara_id": _CID,
            "range_x": ("水平眼球偏转幅度", "Horizontal eye-dart range"),
            "range_y": ("垂直眼球偏转幅度", "Vertical eye-dart range"),
            "wait_min": ("两次眼球微动之间的最短间隔（秒）", "Minimum interval between eye darts in seconds"),
            "wait_max": ("两次眼球微动之间的最长间隔（秒）", "Maximum interval between eye darts in seconds"),
        },
    ),
    "sora.chr.stop_eye_dart": cmd(
        "同 sora.chr.start_eye_dart。以零幅度关闭角色的眼球随机微动。",
        "Alias of sora.chr.start_eye_dart. Stops random eye-darting motion on a character.",
        {"chara_id": _CID},
    ),
    "sora.chr.set_look_ik_interpolate_speed": cmd(
        "设置角色视线 IK 旋转追踪的后置插值平滑权重（0.0~1.0）。",
        "Set the post-interpolation smoothing weight (0.0 to 1.0) of a character's look-at IK.",
        {
            "chara_id": _CID,
            "value": ("插值平滑系数（超出 0~1 范围时默认 0.1）", "Smoothing factor (defaults to 0.1 if outside [0, 1])"),
        },
    ),
    "sora.chr.replace_animeclip_table": cmd(
        "覆盖替换当前脚本所属角色动画表中已登记的指定动画条目。",
        "Replace an existing animation entry in the owning character's animation table.",
        {
            "group": ("动画分组编号", "Animation group ID"),
            "file": ("新的动画文件资源路径", "Replacement animation file asset path"),
            "name": ("要替换的动画片段名", "Registered animation clip name to replace"),
            "include_node": ("仅应用动画的骨骼节点过滤（空串表示全部）", "Bone include filter (empty = all)"),
            "exclude_node": ("排除动画应用的骨骼节点过滤（空串表示不排除）", "Bone exclude filter (empty = none)"),
        },
    ),
    "sora.chr.has_animeclip": cmd(
        "检查角色的动画表或动画播放器中是否包含指定名称的动画片段。",
        "Check whether a character's animation table or player contains a named clip.",
        {
            "chara_id": _CID,
            "name": ("要查询的动画片段名", "Animation clip name to look up"),
        },
        r=("角色拥有该动画片段时返回 true", "True if the character has the named clip"),
    ),
    "sora.chr.attach_load_replace_material": cmd(
        "为角色指定附加物从模型资源加载一组材质替换方案。",
        "Load a material replacement entry from a model asset onto a character's attachment object.",
        {
            "chara_id": _CID,
            "attach_id": _ATT_ID,
            "id": ("材质替换条目槽位编号", "Material replacement entry slot ID"),
            "model_name": ("提供替换材质的模型资源名", "Source model asset name providing replacement materials"),
        },
    ),
    "sora.chr.attach_release_replace_material": cmd(
        "移除角色指定附加物上的材质替换条目。",
        "Remove a material replacement entry from a character's attachment object.",
        {
            "chara_id": _CID,
            "id": _ATT_ID,
            "entry": ("要移除的材质替换条目编号", "Material replacement entry ID to remove"),
        },
    ),
    "sora.chr.attach_set_replace_material_enable": cmd(
        "启用或停用角色指定附加物上已加载的材质替换条目。",
        "Enable or disable a material replacement entry on a character's attachment object.",
        {
            "chara_id": _CID,
            "id": _ATT_ID,
            "entry_id": ("材质替换条目槽位编号", "Material replacement entry slot ID"),
            "enabled": ("启用开关（非 0 启用，0 停用）", "Enable switch (non-zero = enabled, 0 = disabled)"),
        },
    ),
    "sora.chr.set_joint_weight": cmd(
        "平滑调整角色指定骨骼节点程序化覆盖控制器的混合权重。",
        "Interpolate the blend weight of a character's procedural bone-override controller.",
        {
            "chara_id": _CID,
            "name": _NODE,
            "weight": ("目标覆盖权重（0.0~1.0）", "Target override weight (0.0 to 1.0)"),
            "duration": _DUR,
            "curve": _CURVE,
        },
    ),
    "sora.chr.attach_set_dynamic_bone_influence": cmd(
        "平滑调整角色指定附加物模型上动态骨骼的物理影响权重。",
        "Interpolate the dynamic-bone physics influence weight on a character's attachment model.",
        {
            "chara_id": _CID,
            "id": _ATT_ID,
            "value": ("目标物理权重（0.0~1.0）", "Target physics weight (0.0 to 1.0)"),
            "duration": _DUR,
            "name": ("动态骨骼名称（空字符串表示全部）", "Dynamic bone name (empty string = all)"),
        },
    ),
    "sora.chr.set_shadow_offset": cmd(
        "覆盖角色模型投影的阴影偏移距离，用于修正自阴影瑕疵。",
        "Override the shadow offset distance on a character model to mitigate shadow artifacts.",
        {
            "chara_id": _CID,
            "value": ("阴影偏移距离覆盖值（不大于 -999 时恢复默认）", "Shadow offset override (<= -999 disables override)"),
        },
    ),
    "sora.chr.lock_dynamic_bone": cmd(
        "锁定或解锁角色指定动态骨骼的物理模拟状态。",
        "Lock or unlock simulation state on a character's dynamic bone.",
        {
            "chara_id": _CID,
            "name": ("动态骨骼名称", "Dynamic bone name"),
            "state": ("锁定状态（非 0 锁定，0 恢复自由模拟）", "Lock state (non-zero = locked, 0 = unlocked)"),
        },
    ),
    "sora.chr.set_look_ik_angle_limit": cmd(
        "为角色视线 IK 中的指定关节设置俯仰与偏航的最大转动角度限制。",
        "Set pitch and yaw rotation limits on a joint in a character's look-at IK chain.",
        {
            "chara_id": _CID,
            "node_name": ("视线 IK 关节骨骼节点名", "Bone node name in the look-at IK chain"),
            "pitch_min": ("俯仰角下限（度）", "Minimum pitch angle in degrees"),
            "pitch_max": ("俯仰角上限（度）", "Maximum pitch angle in degrees"),
            "yaw_min": ("偏航角下限（度）", "Minimum yaw angle in degrees"),
            "yaw_max": ("偏航角上限（度）", "Maximum yaw angle in degrees"),
        },
    ),
    "sora.chr.check_hit_event_box": cmd(
        "检测角色当前是否位于指定地图事件触发盒范围内。",
        "Check whether a character is currently inside a field map event trigger box.",
        {
            "chara_id": _CID,
            "index": ("地图事件盒索引（无效索引时检测任意入口类事件盒）", "Event box index (invalid index tests any map-entry event box)"),
        },
        r=("角色在事件盒内时返回 1，否则返回 0", "1 if the character is inside the event box, otherwise 0"),
    ),
    "sora.chr.check_side_event_box": cmd(
        "检测角色相对于指定地图事件盒朝向参考轴处于正面一侧还是背面一侧。",
        "Determine which side of a map event box a character is on relative to a reference angle.",
        {
            "chara_id": _CID,
            "index": ("地图事件盒索引", "Event box index"),
            "angle": ("划分正反侧的水平参考角（度）", "Reference yaw angle dividing the two sides in degrees"),
        },
        r=("位于正面侧返回 1，背面侧返回 -1，重合或无效返回 0", "1 on the front side, -1 on the back side, 0 if overlapping or invalid"),
    ),
    "sora.chr.set_dissolve": cmd(
        "平滑调整角色模型的溶解消散特效进度。",
        "Interpolate the dissolve visual effect progress on a character model.",
        {
            "chara_id": _CID,
            "value": ("目标溶解程度（0.0 完整显示，1.0 完全消散）", "Target dissolve amount (0.0 = solid, 1.0 = fully dissolved)"),
            "duration": _DUR,
            "curve": _CURVE,
        },
    ),
    "sora.chr.set_driven_key_influence": cmd(
        "平滑调整角色模型中 Driven Key 骨骼的影响权重。",
        "Interpolate the weight of driven-key corrective bones on a character model.",
        {
            "chara_id": _CID,
            "name": ("目标骨骼节点名（空字符串表示全部 Driven Key）", "Target bone node name (empty string = all driven keys)"),
            "weight": ("目标权重（0.0~1.0）", "Target influence weight (0.0 to 1.0)"),
            "duration": _DUR,
            "flags": ("Driven Key 类别过滤掩码（位 0 旋转类、位 1 类型 7、位 2 Dynamic Bone 类）", "Driven-key category filter bitmask (bit 0 = rotation, bit 1 = type 7, bit 2 = dynamic bone)"),
        },
    ),
    "sora.chr.set_node_anim_var": cmd(
        "以指定角色为所有者立即同步调用其 Ani 动画脚本函数。",
        "Immediately invoke one of a character's Ani script functions synchronously.",
        {
            "chara_id": _CID,
            "func_name": ("要调用的 Ani 函数名", "Ani script function name to call"),
        },
        v=(
            "按目标 Ani 函数签名依次传入的实参列表（最多 32 个，支持整数、浮点、字符串）",
            "Positional arguments forwarded to the target Ani function (up to 32 integer, number, or string values)",
        ),
    ),
    "sora.chr.wait_animeclip_frame_from_end": cmd(
        "挂起当前线程，直到角色指定层动画的剩余帧数不足目标帧数（30 FPS 基准）。",
        "Wait until fewer than the specified number of frames remain on a character's animation layer (30 FPS).",
        {
            "chara_id": _CID,
            "frame": ("距离动画结束的剩余帧数阈值（30 FPS 基准）", "Remaining frame threshold from clip end (30 FPS basis)"),
            "layer": _LAYER,
        },
        r=("等待结果状态码（1 表示已达到剩余帧阈值）", "Completion status code (1 when threshold reached)"),
    ),
    "sora.chr.node_bind_pose": cmd(
        "将角色指定骨骼节点平滑混合回模型的默认 Bind Pose。",
        "Smoothly blend a character model's bone node back toward its bind pose.",
        {
            "chara_id": _CID,
            "name": ("要混合回 Bind Pose 的骨骼节点名", "Bone node name to blend toward bind pose"),
            "duration": _DUR,
            "curve": _CURVE,
        },
    ),
    "sora.chr.clone_state": cmd(
        "将源角色的当前动作姿势与指定状态复制到目标角色身上。",
        "Copy the current pose and selected runtime state from a source character to a target character.",
        {
            "chara_id": ("接收姿势与状态的目标角色 ID", "Destination character ID"),
            "source_id": ("作为复制来源的源角色 ID", "Source character ID"),
            "flags": ("要复制的状态项位掩码", "Bitmask of state items to copy"),
        },
    ),
    "sora.chr.get_rotation_diff_to_other_chr": cmd(
        "计算角色当前正面朝向与指向目标角色方向之间的水平夹角（度）。",
        "Get the horizontal angle difference in degrees between a character's facing and the direction to a target.",
        {
            "chara_id": _CID,
            "target": _TID,
            "unsigned_angle": ("是否取绝对值（非 0 返回无符号夹角，0 返回带左右正负号的夹角）", "Return unsigned magnitude (non-zero = abs angle, 0 = signed)"),
        },
        r=("水平朝向夹角（度）", "Horizontal angle difference in degrees"),
    ),
    "sora.chr.set_look_event": cmd(
        "为角色配置视野感应扇形参数（用于自动注视或发现玩家触发）。",
        "Configure a character's view-cone detection sector (for gaze or awareness events).",
        {
            "chara_id": _CID,
            "name": ("视野事件标识或触发函数名", "View-cone event name / handler"),
            "value": ("视野感应半径/距离", "View-cone detection distance"),
            "angle": ("视野张角（度）", "View-cone angle in degrees"),
        },
    ),
    "sora.chr.clear_animeclip_table_group": cmd(
        "从当前脚本所属角色的动画表中移除并释放指定分组的全部动画定义。",
        "Remove and release all animation table entries in a group on the owning character.",
        {"group": ("要清空的动画分组编号", "Animation group ID to clear")},
    ),
    "sora.chr.fit_ground": cmd(
        "向下投射地面碰撞射线，将角色的高度立即贴合到脚下地面。",
        "Cast a downward ray and snap a character's Y height onto the ground below.",
        {"chara_id": _CID},
    ),
    "sora.chr.attach_check_asset_name": cmd(
        "检查角色指定槽位是否存在附加物（提供名称时同时比对其模型资源名）。",
        "Check whether an attachment slot is occupied (and optionally matches a specific model asset name).",
        {
            "chara_id": _CID,
            "id": _ATT_ID,
            "name": ("待比对的模型资源名（空字符串仅检查槽位是否存在附加物）", "Model asset name to match (empty string checks existence only)"),
        },
        r=("存在且资源名匹配时返回 1，否则返回 0", "1 if present and matching, otherwise 0"),
    ),
    "sora.chr.is_attach_obj": cmd(
        "同 sora.chr.attach_check_asset_name。仅检查角色指定槽位当前是否存在附加物。",
        "Alias of sora.chr.attach_check_asset_name. Checks whether the given attachment slot is currently occupied.",
        {
            "chara_id": _CID,
            "id": _ATT_ID,
        },
        r=("槽位存在附加物时返回 1，否则返回 0", "1 if an attachment exists in the slot, otherwise 0"),
    ),
    "sora.chr.attach_backup_state": cmd(
        "备份角色指定附加物当前的挂接节点与变换状态，供后续恢复。",
        "Save a snapshot of an attachment object's current mount and transform state.",
        {
            "chara_id": _CID,
            "id": _ATT_ID,
        },
    ),
    "sora.chr.attach_restore_state": cmd(
        "将角色指定附加物恢复到先前通过 attach_backup_state 备份的状态。",
        "Restore an attachment object to the state saved by attach_backup_state.",
        {
            "chara_id": _CID,
            "id": _ATT_ID,
        },
    ),
    "sora.chr.get_map_height": cmd(
        "从角色位置叠加局部偏移处向下探测地面高度，并将结果写回输出参数。",
        "Raycast downward from a character-relative offset to query ground height into an output reference.",
        {
            "chara_id": _CID,
            "offset_x": ("角色局部探测偏移 X", "Character-local probe offset X"),
            "offset_y": ("角色局部探测偏移 Y", "Character-local probe offset Y"),
            "offset_z": ("角色局部探测偏移 Z", "Character-local probe offset Z"),
            "out_height": ("输出探测到的地面世界高度 Y（未命中时写入 0）", "Output ground world Y height (0 if no hit)"),
        },
        r=("射线命中地面返回 1，未命中返回 0", "1 if ground was hit, otherwise 0"),
    ),
    "sora.chr.check_occlude": cmd(
        "检测两名角色之间的直线视线是否被地图地形或障碍物遮挡。",
        "Check whether line of sight between two characters is blocked by terrain or obstacles.",
        {
            "first_id": ("起点角色 ID（支持 sora.chara.*）", "First character ID (supports sora.chara.*)"),
            "second_id": ("终点角色 ID（支持 sora.chara.*）", "Second character ID (supports sora.chara.*)"),
        },
        r=("视线被遮挡时返回 true，畅通时返回 false", "True if line of sight is occluded, false if clear"),
    ),
    "sora.chr.set_look_distance": cmd(
        "设置角色视线 IK 自动注视附近目标时的最大有效距离。",
        "Set the maximum automatic gaze range for a character's look-at IK.",
        {
            "chara_id": _CID,
            "value": ("自动注视的最大距离", "Maximum auto-look range"),
        },
    ),
}
