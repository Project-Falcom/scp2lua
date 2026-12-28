"""Batch A curated i18n docs: sys(0), camera(2), event(3), fade(4), mes(5), pad(7), movie(8), trophy(9), debug(10)."""

from __future__ import annotations

from . import cmd, expand_aliases

# Shared camera parameter docs for consistency
_CAM_CURVE = ("缓动曲线类型（0 为线性，其余为缓入/缓出曲线）", "Easing curve type (0 = linear, others = ease-in/out)")
_CAM_ID = ("相机控制器编号（-1 为当前主相机，0 起为离屏相机）", "Camera controller index (-1 = active main camera, 0+ = offscreen camera)")
_CAM_DUR = ("插值过渡时长（秒，0 为立即生效）", "Transition duration in seconds (0 = immediate)")
_MAYA_IDX = ("Maya 场景播放器编号", "Maya scene player index")
_MES_DOC_TAIL_ZH = (
    "\n\n**变参 `...` 说明**\n"
    "- 字符串：直接拼入正文，支持 `<#E_0#M_0#B_0>` 表情标签\n"
    "- 表情字段：E/e=眼，M=嘴，B=眼球，L/l=眼睑，G/g=眉，S=瞳孔，H=腮红\n"
    "- 控制码：按 `sora.mes_code.*` 解析，以下需紧跟 1 个整数参数：\n"
    "  - VOICE / VOICE_3D：语音 ID\n"
    "  - ITEM：道具 ID\n"
    "  - SKILL：战技 ID\n"
    "  - NUMBER / FULLWIDTH_NUMBER：数值"
)
_MES_DOC_TAIL_EN = (
    "\n\n**Variadic `...` format**\n"
    "- Strings: append text directly; supports `<#E_0#M_0#B_0>` face tags\n"
    "- Face tags: E/e=eye, M=mouth, B=eyeball, L/l=lid, G/g=brow, S=scale, H=cheek\n"
    "- Codes: parsed as `sora.mes_code.*`; these consume the next integer arg:\n"
    "  - VOICE / VOICE_3D: voice ID\n"
    "  - ITEM: item ID\n"
    "  - SKILL: skill ID\n"
    "  - NUMBER / FULLWIDTH_NUMBER: number"
)
_MES_VAR = (
    "文本片段与控制码序列",
    "Text segments and control codes",
)

_RAW_COMMANDS = {
    # =========================================================================
    # Group 0: sora.sys (57 commands: 37 canonical + 20 duplicate-slot aliases)
    # =========================================================================
    "sora.sys.flag": cmd(
        "查询指定系统标志位是否已置位。",
        "Check whether a system flag is set.",
        {"flag_id": ("系统标志位编号", "System flag ID")},
        r=("标志位当前状态（已置位返回 true，否则返回 false）", "Whether the flag is currently set"),
    ),
    "sora.sys.set_flag": cmd(
        "将指定系统标志位置为开启状态。",
        "Set a system flag to true.",
        {"flag_id": ("系统标志位编号", "System flag ID")},
    ),
    "sora.sys.reset_flag": cmd(
        "清除指定系统标志位（置为关闭状态）。",
        "Clear a system flag (set to false).",
        {"flag_id": ("系统标志位编号", "System flag ID")},
    ),
    "sora.sys.call_thread": cmd(
        "在指定角色或系统线程槽上启动一个脚本函数。\n\n变参 `...` 按目标函数参数表依次传入（支持整数、浮点、字符串或 `sora.ref(...)` varout 引用），省略末尾项沿用默认值。",
        "Start a script function on a character or manager thread slot.\n\nVariadic `...` forwards positional arguments (integer, number, string, or `sora.ref(...)` varout); omitted trailing args use defaults.",
        {
            "chara_id": ("目标角色 ID（支持 sora.chara.*，高 4 位非 0 的槽位使用全局线程）", "Target character ID (supports sora.chara.*)"),
            "thread_slot": ("线程槽编号（高 4 位非 0 时使用脚本管理器线程）", "Thread slot index (uses script manager thread when upper nibble is non-zero)"),
            "func_target": ("目标函数名（支持 \"脚本名.函数名\" 或当前脚本内的 \"函数名\"）", "Target function name (\"script.func\" or local \"func\")"),
        },
        v=(
            "传递给目标脚本函数的实参列表（支持 `sora.ref(...)` varout）",
            "Positional arguments forwarded to the target script function",
        ),
    ),
    "sora.sys.terminate": cmd(
        "强制终止指定角色线程槽上正在运行的脚本线程。",
        "Terminate the script thread running in a character's thread slot.",
        {
            "chara_id": ("目标角色 ID（支持 sora.chara.*）", "Target character ID (supports sora.chara.*)"),
            "thread_slot": ("要终止的线程槽编号", "Thread slot index to terminate"),
        },
    ),
    "sora.sys.wait_terminate": cmd(
        "挂起当前线程，直到目标角色指定线程槽上的脚本执行结束。",
        "Wait until the script thread in the specified character thread slot finishes.",
        {
            "chara_id": ("目标角色 ID（支持 sora.chara.*）", "Target character ID (supports sora.chara.*)"),
            "thread_slot": ("要等待结束的线程槽编号", "Thread slot index to wait for"),
        },
    ),
    "sora.sys.wait": cmd(
        "按线程时间等待指定秒数（受游戏倍速缩放影响）。",
        "Wait for the specified duration in seconds (scaled by game speed).",
        {"seconds": ("等待时长（秒）", "Wait duration in seconds")},
    ),
    "sora.sys.wait_f": cmd(
        "按线程时间等待指定帧数（按 30 FPS 换算，受游戏倍速缩放影响）。",
        "Wait for the specified number of frames at 30 FPS (scaled by game speed).",
        {"frames": ("等待帧数（30 FPS 基准）", "Number of frames to wait (30 FPS basis)")},
    ),
    "sora.sys.reset_flag_range": cmd(
        "批量清除连续区间内的全部系统标志位（包含首尾编号）。",
        "Clear all system flags in an inclusive range.",
        {
            "first_flag": ("起始标志位编号（含）", "First flag ID in the range (inclusive)"),
            "last_flag": ("结束标志位编号（含）", "Last flag ID in the range (inclusive)"),
        },
    ),
    "sora.sys.printf": cmd(
        "按格式化字符串输出调试日志（发行版中默认为空操作）。",
        "Print a formatted debug log message (no-op in release builds).",
        {"format_str": ("格式化模板字符串", "Format string")},
        v=(
            "按顺序对应 `format_str` 中格式化占位符（如 `%d`、`%f`、`%s`）的实参列表",
            "Positional values matching format specifiers (e.g. `%d`, `%f`, `%s`) in `format_str`",
        ),
    ),
    "sora.sys.global_work": cmd(
        "读取指定编号的 GlobalWork 全局变量值。",
        "Read a global script work variable by index.",
        {"work_id": ("GlobalWork 变量编号", "Global work variable index")},
        r=("该 GlobalWork 当前保存的值", "Current value stored in the global work slot"),
    ),
    "sora.sys.set_end_hook_function": cmd(
        "登记当前脚本线程结束时自动调用的收尾回调函数（无参）。",
        "Register a parameterless callback function to run when the current thread ends.",
        {"name": ("收尾回调函数名", "Callback function name to invoke on thread exit")},
    ),
    "sora.sys.reset_end_hook_function": cmd(
        "取消当前脚本线程最近一次登记的结束回调函数。",
        "Unregister the most recently registered thread-end callback.",
    ),
    "sora.sys.begin_async": cmd(
        "开始异步脚本块，使块内命令在不阻塞当前流程的情况下并行推进。",
        "Begin an asynchronous execution block so subsequent commands run concurrently.",
        {"mode": ("异步执行模式标志", "Async execution mode")},
    ),
    "sora.sys.end_async": cmd(
        "结束当前异步脚本块，并在必要时同步等待块内任务完成。",
        "End the current asynchronous block and synchronize pending work.",
    ),
    "sora.sys.set_game_speed": cmd(
        "平滑调整游戏或指定通道的时间流速倍率。",
        "Smoothly adjust the time-scale multiplier for a speed channel.",
        {
            "value": ("目标时间倍率（1.0 为正常速度，0.5 为半速）", "Target time scale (1.0 = normal, 0.5 = half speed)"),
            "duration": ("倍率过渡时长（秒）", "Transition duration in seconds"),
            "curve": _CAM_CURVE,
            "index": ("时间倍率通道索引", "Speed-scale channel index"),
        },
    ),
    "sora.sys.rand": cmd(
        "在指定区间内生成随机数（两端均为整数时返回整数，否则返回浮点数）。",
        "Generate a random number in the given range (integer if both bounds are integers, otherwise float).",
        {
            "low": ("随机范围下限", "Lower bound"),
            "high": ("随机范围上限", "Upper bound"),
        },
        r=("生成的随机整数或浮点数", "Generated random integer or float"),
    ),
    "sora.sys.math_sin": cmd(
        "计算指定弧度角的正弦值。",
        "Compute the sine of an angle in radians.",
        {"radians": ("输入角度（弧度）", "Angle in radians")},
        r=("正弦结果", "Sine of the angle"),
    ),
    "sora.sys.math_cos": cmd(
        "计算指定弧度角的余弦值。",
        "Compute the cosine of an angle in radians.",
        {"radians": ("输入角度（弧度）", "Angle in radians")},
        r=("余弦结果", "Cosine of the angle"),
    ),
    "sora.sys.math_sqrt": cmd(
        "计算非负数值的平方根。",
        "Compute the square root of a value.",
        {"value": ("被开方数值", "Input value")},
        r=("平方根结果", "Square root of the value"),
    ),
    "sora.sys.math_pow": cmd(
        "计算底数的指定次幂。",
        "Raise a base value to an exponent.",
        {
            "base": ("底数", "Base value"),
            "exponent": ("指数", "Exponent"),
        },
        r=("幂运算结果", "Result of base raised to exponent"),
    ),
    "sora.sys.math_min": cmd(
        "返回两个值中的较小者。",
        "Return the smaller of two values.",
        {
            "left": ("第一个待比较值", "First value"),
            "right": ("第二个待比较值", "Second value"),
        },
        r=("两者中的较小值", "Smaller of the two values"),
    ),
    "sora.sys.math_max": cmd(
        "返回两个值中的较大者。",
        "Return the larger of two values.",
        {
            "left": ("第一个待比较值", "First value"),
            "right": ("第二个待比较值", "Second value"),
        },
        r=("两者中的较大值", "Larger of the two values"),
    ),
    "sora.sys.wait_i": cmd(
        "按真实帧时间等待指定帧数（按 30 FPS 换算，不受游戏倍速缩放影响）。",
        "Wait for the specified number of frames at 30 FPS using real unscaled time.",
        {"frames": ("等待帧数（30 FPS 基准）", "Number of frames to wait (30 FPS basis)")},
    ),
    "sora.sys.start_timer": cmd(
        "清零并启动系统计时器。",
        "Reset and start the system timer.",
    ),
    "sora.sys.stop_timer": cmd(
        "停止系统计时器。",
        "Stop the system timer.",
    ),
    "sora.sys.wait_timer": cmd(
        "挂起当前线程，直到系统计时器累计时间达到指定秒数。",
        "Wait until the system timer reaches the specified elapsed seconds.",
        {"duration": ("目标累计时长（秒）", "Target elapsed time in seconds")},
    ),
    "sora.sys.get_timer": cmd(
        "获取系统计时器当前的累计秒数。",
        "Get the current elapsed time of the system timer in seconds.",
        r=("当前累计时间（秒）", "Elapsed timer duration in seconds"),
    ),
    "sora.sys.get_deltatime": cmd(
        "获取当前帧的经过时间（秒）。",
        "Get the delta time of the current frame in seconds.",
        r=("当前帧时间步长（秒）", "Current frame delta time in seconds"),
    ),
    "sora.sys.show_now_loading": cmd(
        "显示画面上的载入中提示（Now Loading）。",
        "Show the Now Loading indicator overlay.",
    ),
    "sora.sys.hide_now_loading": cmd(
        "隐藏画面上的载入中提示（Now Loading）。",
        "Hide the Now Loading indicator overlay.",
    ),
    "sora.sys.info": cmd(
        "查询系统输入状态或系统设置项（如玩家移动方向、语音语言、服装应用开关等）。",
        "Query system input state or setting values (movement input, voice language, costume setting, etc.).",
        {"info_id": ("查询项编号（1 移动中、2/3 移动摇杆 X/Y、4 语音语言、5 服装设置等）", "Query ID (1 = moving, 2/3 = move stick X/Y, 4 = voice language, 5 = costume option, etc.)")},
        r=("查询结果数值", "Queried numeric or boolean-like value"),
    ),
    "sora.sys.math_atan2": cmd(
        "计算坐标 (y, x) 对应的方位角，返回值为角度制（度）。",
        "Compute the arctangent of y / x in degrees.",
        {
            "y": ("纵坐标分量 Y", "Y coordinate"),
            "x": ("横坐标分量 X", "X coordinate"),
        },
        r=("方位角（度）", "Angle in degrees"),
    ),
    "sora.sys.math_abs": cmd(
        "计算数值的绝对值。",
        "Compute the absolute value of a number.",
        {"value": ("输入数值", "Input number")},
        r=("绝对值结果", "Absolute value"),
    ),
    "sora.sys.set_global_work": cmd(
        "写入指定编号的 GlobalWork 全局变量。",
        "Write a value to a global script work variable slot.",
        {
            "work_id": ("GlobalWork 变量编号", "Global work variable index"),
            "value": ("要写入的值", "Value to store"),
        },
    ),
    "sora.sys.is_execute": cmd(
        "检查指定角色的线程槽是否正在运行脚本（提供函数名时同时校验函数名匹配）。",
        "Check whether a character's thread slot is running (optionally matching a specific function name).",
        {
            "chara_id": ("目标角色 ID（支持 sora.chara.*）", "Target character ID (supports sora.chara.*)"),
            "slot": ("线程槽编号", "Thread slot index"),
            "name": ("要匹配的函数名（空字符串表示不限函数名）", "Function name to match (empty string matches any running function)"),
        },
        r=("目标线程正在运行（且函数名匹配）时返回 true", "True if the thread is active and matches the optional function name"),
    ),
    "sora.sys.wait_t": cmd(
        "按真实时间等待指定秒数（不受游戏倍速缩放影响）。",
        "Wait for the specified duration in seconds using real unscaled time.",
        {"seconds": ("等待时长（秒）", "Wait duration in seconds")},
    ),

    # =========================================================================
    # Group 2: sora.camera (41 commands)
    # =========================================================================
    "sora.camera.lookat": cmd(
        "将相机注视点（目标坐标）插值移动到指定世界坐标。",
        "Interpolate the camera look-at target to a world-space position.",
        {
            "x": ("目标世界坐标 X", "Target world X coordinate"),
            "y": ("目标世界坐标 Y", "Target world Y coordinate"),
            "z": ("目标世界坐标 Z", "Target world Z coordinate"),
            "duration": _CAM_DUR,
            "curve": _CAM_CURVE,
            "camera_id": _CAM_ID,
        },
    ),
    "sora.camera.eye": cmd(
        "将相机视点（镜头位置）插值移动到指定世界坐标。",
        "Interpolate the camera eye position to a world-space point.",
        {
            "x": ("视点世界坐标 X", "Eye world X coordinate"),
            "y": ("视点世界坐标 Y", "Eye world Y coordinate"),
            "z": ("视点世界坐标 Z", "Eye world Z coordinate"),
            "duration": _CAM_DUR,
            "curve": _CAM_CURVE,
            "camera_id": _CAM_ID,
        },
    ),
    "sora.camera.rotate": cmd(
        "将相机旋转角插值调整到指定欧拉角（单位：度）。",
        "Interpolate the camera rotation to the specified Euler angles in degrees.",
        {
            "rot_x": ("俯仰角 X（度）", "Pitch angle X in degrees"),
            "rot_y": ("偏航角 Y（度）", "Yaw angle Y in degrees"),
            "rot_z": ("滚转角 Z（度）", "Roll angle Z in degrees"),
            "duration": _CAM_DUR,
            "curve": _CAM_CURVE,
            "camera_id": _CAM_ID,
        },
    ),
    "sora.camera.distance": cmd(
        "将相机到注视点的距离插值调整到指定值。",
        "Interpolate the distance between the camera eye and its look-at target.",
        {
            "distance": ("目标视距", "Target distance from look-at point"),
            "duration": _CAM_DUR,
            "curve": _CAM_CURVE,
            "camera_id": _CAM_ID,
        },
    ),
    "sora.camera.fov": cmd(
        "将相机垂直视野角（FOV）插值调整到指定度数。",
        "Interpolate the camera vertical field of view (FOV) in degrees.",
        {
            "fov": ("目标视野角（度）", "Target vertical FOV in degrees"),
            "duration": _CAM_DUR,
            "curve": _CAM_CURVE,
            "camera_id": _CAM_ID,
        },
    ),
    "sora.camera.wait": cmd(
        "挂起当前线程，直到相机指定通道的插值运动全部完成。",
        "Wait until the specified camera interpolation channels finish moving.",
        {
            "part_mask": ("待等待的相机通道掩码（如注视点、旋转、距离、FOV 等位组合）", "Bitmask of camera channels to wait for (target, rotation, distance, FOV, etc.)"),
            "camera_id": _CAM_ID,
        },
    ),
    "sora.camera.stop": cmd(
        "立即同步并停止相机当前正在进行的插值运动。",
        "Stop and synchronize ongoing interpolation on the specified camera.",
        {"camera_id": _CAM_ID},
    ),
    "sora.camera.pitch": cmd(
        "仅插值调整相机的俯仰角（X 轴旋转，保持当前偏航与滚转不变）。",
        "Interpolate only the camera pitch angle (X rotation), keeping yaw and roll unchanged.",
        {
            "pitch": ("目标俯仰角（度）", "Target pitch angle in degrees"),
            "duration": _CAM_DUR,
            "curve": _CAM_CURVE,
            "camera_id": _CAM_ID,
        },
    ),
    "sora.camera.near_plane_distance": cmd(
        "设置离屏相机的近裁剪面距离（主相机 -1 时无效）。",
        "Set the near clipping plane distance for an offscreen camera (ignored when id is -1).",
        {
            "near_clip": ("近裁剪面距离（非正数时按默认 0.1 处理）", "Near clipping plane distance (defaults to 0.1 if non-positive)"),
            "id": ("离屏相机控制器编号", "Offscreen camera controller index"),
        },
    ),
    "sora.camera.far_plane_distance": cmd(
        "设置离屏相机的远裁剪面距离（主相机 -1 时无效）。",
        "Set the far clipping plane distance for an offscreen camera (ignored when id is -1).",
        {
            "far_clip": ("远裁剪面距离", "Far clipping plane distance"),
            "id": ("离屏相机控制器编号", "Offscreen camera controller index"),
        },
    ),
    "sora.camera.lookat2": cmd(
        "在当前注视点基础上叠加世界坐标增量并平滑移动。",
        "Offset the current camera look-at target by a world-space delta.",
        {
            "offset_x": ("世界坐标增量 X", "World-space delta X"),
            "offset_y": ("世界坐标增量 Y", "World-space delta Y"),
            "offset_z": ("世界坐标增量 Z", "World-space delta Z"),
            "duration": _CAM_DUR,
            "curve": _CAM_CURVE,
            "camera_id": _CAM_ID,
        },
    ),
    "sora.camera.rotate2": cmd(
        "在当前旋转角基础上叠加欧拉角增量并平滑旋转（单位：度）。",
        "Add Euler angle deltas in degrees to the current camera rotation.",
        {
            "rot_x": ("俯仰角增量 X（度）", "Pitch delta X in degrees"),
            "rot_y": ("偏航角增量 Y（度）", "Yaw delta Y in degrees"),
            "rot_z": ("滚转角增量 Z（度）", "Roll delta Z in degrees"),
            "duration": _CAM_DUR,
            "curve": _CAM_CURVE,
            "camera_id": _CAM_ID,
        },
    ),
    "sora.camera.distance2": cmd(
        "在当前视距基础上增减距离并平滑过渡（结果不小于 0）。",
        "Add a delta to the current camera distance (clamped to >= 0).",
        {
            "delta": ("视距变化量（正值拉远，负值拉近）", "Distance delta (positive zooms out, negative zooms in)"),
            "duration": _CAM_DUR,
            "curve": _CAM_CURVE,
            "camera_id": _CAM_ID,
        },
    ),
    "sora.camera.set_calc_mode": cmd(
        "设置相机控制器的姿态解算方式（如注视点+距离模式或视点模式）。",
        "Set the camera controller calculation mode (e.g. target-plus-distance vs. eye-driven).",
        {
            "mode": ("相机解算模式编号", "Camera calculation mode ID"),
            "camera_id": _CAM_ID,
        },
    ),
    "sora.camera.lookat_chr": cmd(
        "将相机注视点对准指定角色（或其骨骼节点）加上世界空间偏移。",
        "Point the camera look-at target at a character (or bone node) plus a world-space offset.",
        {
            "target_id": ("目标角色或战斗目标 ID（支持 sora.chara.*）", "Target character or battle target ID (supports sora.chara.*)"),
            "node_name": ("骨骼节点名（空字符串表示角色基准位置）", "Model node name (empty string uses character base position)"),
            "offset_x": ("世界空间偏移 X", "World-space offset X"),
            "offset_y": ("世界空间偏移 Y", "World-space offset Y"),
            "offset_z": ("世界空间偏移 Z", "World-space offset Z"),
            "duration": _CAM_DUR,
            "curve": _CAM_CURVE,
            "camera_id": _CAM_ID,
        },
    ),
    "sora.camera.lookat_chr2": cmd(
        "将相机注视点对准指定角色（或其骨骼节点）加上角色局部空间偏移。",
        "Point the camera look-at target at a character (or bone node) plus a character-local offset.",
        {
            "target_id": ("目标角色或战斗目标 ID（支持 sora.chara.*）", "Target character or battle target ID (supports sora.chara.*)"),
            "node_name": ("骨骼节点名（空字符串表示角色基准位置）", "Model node name (empty string uses character base position)"),
            "offset_x": ("角色局部偏移 X（右方向）", "Character-local offset X"),
            "offset_y": ("角色局部偏移 Y（上方向）", "Character-local offset Y"),
            "offset_z": ("角色局部偏移 Z（前方向）", "Character-local offset Z"),
            "duration": _CAM_DUR,
            "curve": _CAM_CURVE,
            "camera_id": _CAM_ID,
        },
    ),
    "sora.camera.rotate_chr": cmd(
        "以指定角色朝向为基准设置相机旋转角（偏航角叠加角色当前朝向）。",
        "Set camera rotation relative to a character's facing yaw.",
        {
            "target_id": ("基准角色或战斗目标 ID（支持 sora.chara.*）", "Reference character or battle target ID (supports sora.chara.*)"),
            "rot_x": ("俯仰角 X（度）", "Pitch angle X in degrees"),
            "rot_y": ("相对角色的偏航角 Y（度）", "Yaw angle Y relative to the character in degrees"),
            "rot_z": ("滚转角 Z（度）", "Roll angle Z in degrees"),
            "duration": _CAM_DUR,
            "curve": _CAM_CURVE,
            "camera_id": _CAM_ID,
        },
    ),
    "sora.camera.reset_fit_charas": cmd(
        "重置地图相机的多角色同框接近状态或清空待避让角色列表。",
        "Reset the field camera's group-framing approach state or clear its framing character list.",
        {"mode": ("重置模式（1 保持不变、2 仅清空角色列表、其余停止接近并重置）", "Reset mode (1 = no-op, 2 = clear character list only, others = stop approach and reset)")},
    ),
    "sora.camera.add_fit_chara": cmd(
        "将指定角色加入地图相机的同框构图/防遮挡角色列表。",
        "Add a character with a bounding radius to the field camera's framing/occlusion list.",
        {
            "chara_id": ("要加入的角色 ID（支持 sora.chara.*）", "Character ID to register (supports sora.chara.*)"),
            "radius": ("构图包围半径", "Framing bounding radius"),
        },
    ),
    "sora.camera.fit_charas": cmd(
        "自动拉近或调整地图相机，将已登记的角色组完整收入镜头范围。",
        "Start automatic camera framing to keep all registered characters in view.",
        {
            "duration": ("镜头调整时长（秒）", "Adjustment duration in seconds"),
            "min_distance": ("允许的最近视距", "Minimum allowed camera distance"),
            "max_distance": ("允许的最远视距", "Maximum allowed camera distance"),
            "smooth": ("是否启用平滑插值（非 0 开启，0 关闭）", "Enable smooth interpolation (non-zero = on, 0 = off)"),
        },
    ),
    "sora.camera.rotate_safety_angle": cmd(
        "将地图相机平滑旋转至视野开阔、无地形遮挡的安全角度。",
        "Smoothly rotate the field camera toward an unobstructed open angle.",
        {
            "duration": _CAM_DUR,
            "curve": _CAM_CURVE,
        },
    ),
    "sora.camera.battle_neutral": cmd(
        "将战斗相机回归以指定角色为中心的中立视角。",
        "Return the battle camera to a neutral view focused on a battle character.",
        {
            "clear_side_view": ("是否清除侧视标记（非 0 清除）", "Whether to clear the side-view flag (non-zero = clear)"),
            "duration": _CAM_DUR,
            "chara_id": ("目标角色 ID（sora.chara.NONE 时聚焦当前行动角色）", "Target character ID (sora.chara.NONE focuses the active battle character)"),
        },
    ),
    "sora.camera.vibrate": cmd(
        "触发镜头震动效果，可配置振幅、滚转、包络时间与周期。",
        "Trigger a camera shake effect with configurable amplitude, roll, envelope, and period.",
        {
            "x": ("水平方向振幅 X", "Horizontal shake amplitude X"),
            "y": ("垂直方向振幅 Y", "Vertical shake amplitude Y"),
            "roll": ("画面滚转振幅（度）", "Camera roll shake amplitude in degrees"),
            "fade_in": ("震动淡入时长（秒）", "Fade-in duration in seconds"),
            "duration": ("震动持续时长（秒）", "Sustain duration in seconds"),
            "fade_out": ("震动淡出时长（秒）", "Fade-out duration in seconds"),
            "flags": ("震动行为标志位", "Shake behavior flags"),
            "period": ("震动周期（秒，非正数时默认 1/30 秒）", "Oscillation period in seconds (defaults to 1/30 s when non-positive)"),
            "index": ("震动通道编号（0 或 1）", "Shake channel index (0 or 1)"),
        },
    ),
    "sora.camera.push_status": cmd(
        "将当前相机状态压入状态栈，以便后续用 pop_status 恢复。",
        "Push the current camera state onto the state stack for later restoration.",
    ),
    "sora.camera.pop_status": cmd(
        "从状态栈弹出并插值恢复先前保存的相机状态。",
        "Pop and interpolate back to a previously saved camera state.",
        {
            "parts": ("要恢复的相机属性通道掩码", "Bitmask of camera state channels to restore"),
            "duration": _CAM_DUR,
            "curve": _CAM_CURVE,
        },
    ),
    "sora.camera.set_talk_mode": cmd(
        "将地图相机切换为对话镜头，自动对准当前事件对话角色组。",
        "Frame the current event talk group with the field dialogue camera.",
        {
            "distance": ("目标镜头距离", "Target camera distance"),
            "duration": _CAM_DUR,
            "curve": _CAM_CURVE,
        },
    ),
    "sora.camera.set_first_person_talk_mode": cmd(
        "立即将地图相机切换至玩家一侧视角，注视当前对话角色组。",
        "Immediately position the field camera from the player's side looking at the current talk group.",
        {
            "distance": ("镜头距离", "Camera distance"),
            "fov_degrees": ("垂直视野角（度）", "Vertical FOV in degrees"),
            "height": ("镜头高度偏移", "Camera height offset"),
        },
    ),
    "sora.camera.set_lp_mode": cmd(
        "将地图相机调整至 LookPoint 与玩家之间的构图视角。",
        "Frame the field camera between the player and the current look point.",
        {
            "distance": ("目标镜头距离", "Target camera distance"),
            "duration": _CAM_DUR,
            "curve": _CAM_CURVE,
        },
    ),
    "sora.camera.update": cmd(
        "立即刷新一次当前相机控制器（按 0 秒步进同步状态）。",
        "Immediately evaluate and sync the active camera controller with zero delta time.",
    ),
    "sora.camera.follow_chr": cmd(
        "使相机持续跟随指定角色（或其指定骨骼节点）移动。",
        "Attach the camera to continuously follow a character or one of its model nodes.",
        {
            "chara_id": ("要跟随的角色 ID（支持 sora.chara.*）", "Character ID to follow (supports sora.chara.*)"),
            "offset_x": ("跟随偏移 X", "Follow offset X"),
            "offset_y": ("跟随偏移 Y", "Follow offset Y"),
            "offset_z": ("跟随偏移 Z", "Follow offset Z"),
            "node_name": ("跟随的骨骼节点名（空字符串表示根节点）", "Model node name to follow (empty string uses root node)"),
            "camera_id": _CAM_ID,
        },
    ),
    "sora.camera.follow_chr_reset": cmd(
        "解除相机当前的角色跟随绑定。",
        "Clear the camera's active character follow binding.",
        {"camera_id": _CAM_ID},
    ),
    "sora.camera.follow_chr_offset": cmd(
        "平滑调整相机跟随角色时的相对偏移量。",
        "Smoothly interpolate the camera's character-follow offset.",
        {
            "offset_x": ("目标跟随偏移 X", "Target follow offset X"),
            "offset_y": ("目标跟随偏移 Y", "Target follow offset Y"),
            "offset_z": ("目标跟随偏移 Z", "Target follow offset Z"),
            "duration": _CAM_DUR,
            "curve": _CAM_CURVE,
            "camera_id": _CAM_ID,
        },
    ),
    "sora.camera.remove_fit_chara": cmd(
        "将指定角色从地图相机的同框构图/防遮挡角色列表中移除。",
        "Remove a character from the field camera's framing/occlusion list.",
        {"chara_id": ("要移除的角色 ID（支持 sora.chara.*）", "Character ID to remove (supports sora.chara.*)")},
    ),
    "sora.camera.set_atari_enable": cmd(
        "开启或关闭地图相机的地形碰撞检测。",
        "Enable or disable terrain collision checking for the field camera.",
        {"enabled": ("碰撞开关（非 0 开启，0 关闭）", "Enable collision (non-zero = on, 0 = off)")},
    ),
    "sora.camera.keyframe_set": cmd(
        "开始记录相机关键帧轨道，后续相机命令将作为轨道关键帧追加。",
        "Begin recording camera keyframes so subsequent camera commands append to the path.",
        {"camera_id": _CAM_ID},
    ),
    "sora.camera.keyframe_start": cmd(
        "结束关键帧记录并构建相机运动轨道准备播放。",
        "Finish recording and build the recorded camera keyframe path.",
        {"camera_id": _CAM_ID},
    ),
    "sora.camera.get_distance": cmd(
        "获取指定相机当前到注视点的距离。",
        "Get the camera's current distance to its look-at target.",
        {"camera_id": _CAM_ID},
        r=("当前相机视距", "Current camera distance"),
    ),
    "sora.camera.get_pitch": cmd(
        "获取指定相机当前的俯仰角（单位：度）。",
        "Get the camera's current pitch angle in degrees.",
        {"camera_id": _CAM_ID},
        r=("当前俯仰角（度）", "Current pitch angle in degrees"),
    ),
    "sora.camera.behind_chr": cmd(
        "将镜头平滑回归到指定角色身后的地图默认视角（沿用角色当前朝向）。",
        "Smoothly return the camera to the field behind-character view using the character's facing yaw.",
        {
            "chara_id": ("目标角色 ID（支持 sora.chara.*）", "Target character ID (supports sora.chara.*)"),
            "pitch": ("目标俯仰角（度）", "Target pitch angle in degrees"),
            "duration": _CAM_DUR,
            "curve": _CAM_CURVE,
            "camera": _CAM_ID,
        },
    ),
    "sora.camera.behind_chr_rotate": cmd(
        "将镜头平滑回归到指定角色身后的地图视角，并显式指定俯仰角与偏航角。",
        "Smoothly return the camera to a behind-character field view with explicit pitch and yaw.",
        {
            "chara_id": ("目标角色 ID（支持 sora.chara.*）", "Target character ID (supports sora.chara.*)"),
            "pitch": ("目标俯仰角（度）", "Target pitch angle in degrees"),
            "yaw": ("目标偏航角（度）", "Target yaw angle in degrees"),
            "duration": _CAM_DUR,
            "curve": _CAM_CURVE,
            "camera": _CAM_ID,
        },
    ),
    "sora.camera.rotate_to_chr": cmd(
        "旋转相机朝向指定角色的局部目标点，并可叠加俯仰与偏航偏移。",
        "Rotate the camera to aim at a local point on a character, with optional pitch and yaw offsets.",
        {
            "chara_id": ("目标角色 ID（支持 sora.chara.*）", "Target character ID (supports sora.chara.*)"),
            "offset_x": ("角色局部目标点 X", "Character-local target point X"),
            "offset_y": ("角色局部目标点 Y", "Character-local target point Y"),
            "offset_z": ("角色局部目标点 Z", "Character-local target point Z"),
            "pitch_offset": ("额外俯仰角偏移（度）", "Additional pitch offset in degrees"),
            "yaw_offset": ("额外偏航角偏移（度）", "Additional yaw offset in degrees"),
            "duration": _CAM_DUR,
            "curve": _CAM_CURVE,
            "camera_id": _CAM_ID,
        },
    ),
    "sora.camera.change_mode": cmd(
        "切换当前激活的相机控制器槽位（0 或 1）。",
        "Switch the active camera controller slot (0 or 1).",
        {"index": ("相机控制器槽位编号（0 或 1）", "Camera controller slot index (0 or 1)")},
    ),

    # =========================================================================
    # Group 3: sora.event (38 commands)
    # =========================================================================
    "sora.event.begin": cmd(
        "开始剧情事件或对话演出，接管输入并初始化事件模式。",
        "Begin a scripted event or talk sequence and initialize event control.",
        {
            "requested": ("事件模式编号（如 1 剧情演出、2 普通对话、100 保留队伍演出等）", "Event mode ID (e.g. 1 = cutscene, 2 = talk, 100 = cutscene keeping party)"),
            "id": ("事件编号（无指定事件时传 0）", "Event ID (0 if none)"),
        },
    ),
    "sora.event.end_": cmd(
        "结束当前剧情事件或对话演出，恢复常规控制。",
        "End the current scripted event or talk sequence and restore normal control.",
        {"requested": ("要结束的事件模式编号（需与当前模式匹配）", "Event mode ID to end (must match active mode)")},
    ),
    "sora.event.maya_scene_load_animeclip": cmd(
        "向指定 Maya 场景播放器载入一条过场动画资源。",
        "Load an animation clip asset into a Maya scene player.",
        {
            "path": ("动画资源路径", "Animation clip asset path"),
            "state_name": ("动画状态名称（后续播放时引用）", "Animation state name used when playing"),
            "player_index": _MAYA_IDX,
        },
    ),
    "sora.event.maya_scene_release": cmd(
        "停止并释放指定 Maya 场景播放器的当前动画与绑定资源。",
        "Stop and release resources held by a Maya scene player.",
        {"player_index": _MAYA_IDX},
    ),
    "sora.event.maya_scene_play_animeclip": cmd(
        "在指定 Maya 场景播放器中播放已载入的过场动画状态。",
        "Play a loaded animation clip state on a Maya scene player.",
        {
            "clip_name": ("已载入的动画状态名", "Loaded animation state name"),
            "player_index": _MAYA_IDX,
        },
    ),
    "sora.event.maya_scene_wait_animeclip": cmd(
        "挂起当前线程，直到指定 Maya 场景播放器的当前动画播放完毕。",
        "Wait until the current animation finishes playing on a Maya scene player.",
        {"player_index": _MAYA_IDX},
    ),
    "sora.event.maya_scene_set_origin": cmd(
        "设置 Maya 场景播放器的世界原点与朝向（可基于目标角色叠加偏移）。",
        "Set the origin position and yaw of a Maya scene player, optionally relative to a character.",
        {
            "target_id": ("基准角色或战斗目标 ID（支持 sora.chara.*，无效时直接使用偏移）", "Reference character or battle target ID (falls back to pure offset if none)"),
            "offset_x": ("原点偏移 X", "Origin offset X"),
            "offset_y": ("原点偏移 Y", "Origin offset Y"),
            "offset_z": ("原点偏移 Z", "Origin offset Z"),
            "yaw_offset": ("偏航角偏移（度）", "Yaw offset in degrees"),
            "player_index": _MAYA_IDX,
        },
    ),
    "sora.event.maya_scene_set_animeclip_speed": cmd(
        "设置指定 Maya 场景播放器的动画播放倍速。",
        "Set the playback speed multiplier for a Maya scene player.",
        {
            "speed": ("播放速度倍率（1.0 为正常速度）", "Playback speed multiplier (1.0 = normal)"),
            "player_index": _MAYA_IDX,
        },
    ),
    "sora.event.maya_scene_set_animeclip_frame": cmd(
        "将指定 Maya 场景播放器的动画播放进度跳转到指定帧。",
        "Seek a Maya scene player's animation to a specific frame.",
        {
            "frames": ("目标帧位置", "Target frame number"),
            "player_index": _MAYA_IDX,
        },
    ),
    "sora.event.maya_scene_attach_camera": cmd(
        "将游戏相机绑定到 Maya 过场动画中的指定相机节点。",
        "Bind the camera to a named camera node inside a Maya scene.",
        {
            "name": ("Maya 场景中的相机节点名", "Camera node name in the Maya scene"),
            "index": _MAYA_IDX,
            "flags": ("绑定选项标志位（位 2 控制推近标志）", "Camera binding option flags (bit 2 toggles push-in flag)"),
        },
    ),
    "sora.event.maya_scene_detach_camera": cmd(
        "解除 Maya 过场动画的相机绑定并归还相机控制权。",
        "Unbind and release the camera from a Maya scene player.",
        {
            "index": _MAYA_IDX,
            "sync": ("解绑同步选项（位 0 置位时将当前控制器与渲染相机同步）", "Detach sync flags (bit 0 syncs active controller with render camera)"),
        },
    ),
    "sora.event.maya_scene_attach_chr": cmd(
        "将指定角色绑定到 Maya 过场动画的节点上随过场驱动。",
        "Attach a character to a node inside a Maya scene player.",
        {
            "chara_id": ("要绑定的角色 ID（支持 sora.chara.*）", "Character ID to bind (supports sora.chara.*)"),
            "node_name": ("Maya 场景中的骨骼或 locator 节点名", "Target node name in the Maya scene"),
            "index": _MAYA_IDX,
        },
    ),
    "sora.event.maya_scene_detach_chr": cmd(
        "将指定角色从 Maya 过场动画节点上解除绑定。",
        "Detach a character from a Maya scene player.",
        {
            "chara_id": ("要解绑的角色 ID（支持 sora.chara.*）", "Character ID to unbind (supports sora.chara.*)"),
            "index": _MAYA_IDX,
        },
    ),
    "sora.event.maya_scene_set_camera": cmd(
        "为 Maya 场景播放器指定目标相机（主相机或离屏视图相机）。",
        "Assign a main or offscreen view camera to a Maya scene player.",
        {
            "view": ("离屏视图编号（负数表示使用主相机）", "Offscreen view index (negative uses the main camera)"),
            "index": _MAYA_IDX,
        },
    ),
    "sora.event.finalize": cmd(
        "完成并收尾当前剧情事件，清理演出状态。",
        "Finalize and clean up the current scripted event.",
        {"keep_argument": ("是否保留无缝衔接状态（非 0 时保留并复位后期效果）", "Whether to preserve seamless transition state (non-zero resets post-FX and keeps state)")},
    ),
    "sora.event.next": cmd(
        "跳过当前演出段并推进至事件后续阶段。",
        "Skip the current event segment and advance.",
    ),
    "sora.event.pre_next": cmd(
        "预约当前事件结束后的下一衔接事件。",
        "Queue the next chained event to run after the current event.",
        {"next": ("下一事件编号（0 表示沿用事件表配置的默认后续事件）", "Next event ID (0 uses the default follow-up event from the event table)")},
    ),
    "sora.event.is_map_change": cmd(
        "检查当前事件是否处于异地地图（非事件表指定的地图）中。",
        "Check whether the active event is running outside its designated event map.",
        r=("当前不在事件归属地图或无活动事件时返回 true", "True if outside the event's designated map or no event is active"),
    ),
    "sora.event.pre_end": cmd(
        "在事件完全结束前预先将镜头交还地图相机。",
        "Return camera control to the field camera prior to event completion.",
    ),
    "sora.event.get_mode": cmd(
        "获取当前事件管理器的运行模式编号。",
        "Get the active event manager mode.",
        r=("当前事件模式编号", "Current event mode ID"),
    ),
    "sora.event.skip_enable": cmd(
        "标记事件已就绪并允许跳过，同时重置临时事件工作变量。",
        "Mark the event ready for skipping and reset temporary event work slots.",
    ),
    "sora.event.reset_allskip": cmd(
        "清除“跳过至事件末尾”的全跳过标记。",
        "Clear the skip-to-end flag on the event manager.",
    ),
    "sora.event.entry_chr": cmd(
        "等待角色加载就绪后将其登记加入当前剧情演出，并更新其状态标志位。",
        "Wait for a character to be ready, add it to the active event, and update its state flags.",
        {
            "chara_id": ("目标角色 ID（支持 sora.chara.*）", "Target character ID (supports sora.chara.*)"),
            "set_flags": ("要置位的角色演出状态标志位", "Event state flag bits to set on the character"),
            "clear_flags": ("要清除的角色演出状态标志位", "Event state flag bits to clear on the character"),
        },
    ),
    "sora.event.talk_entry": cmd(
        "将指定角色加入默认对话角色组，并配置其对话参与状态。",
        "Register a character into the default talk group with state flags.",
        {
            "chara_id": ("目标角色 ID（支持 sora.chara.*）", "Target character ID (supports sora.chara.*)"),
            "flags": ("要置位的对话组状态标志位", "Talk group state flag bits to apply"),
            "inactive": ("是否以非活跃状态加入（非 0 表示非活跃）", "Whether to register the character as inactive (non-zero = inactive)"),
        },
    ),
    "sora.event.set_talk_chr_flag": cmd(
        "为指定角色置位对话完成/已交谈标志位。",
        "Set talked-status flag bits for a character.",
        {
            "chara_id": ("目标角色 ID（支持 sora.chara.*）", "Target character ID (supports sora.chara.*)"),
            "bits": ("要置位的对话状态位掩码", "Talked flag bitmask to set"),
        },
    ),
    "sora.event.reset_talk_chr_flag": cmd(
        "清除指定角色的对话完成/已交谈标志位。",
        "Clear talked-status flag bits for a character.",
        {
            "chara_id": ("目标角色 ID（支持 sora.chara.*）", "Target character ID (supports sora.chara.*)"),
            "mask": ("要清除的对话状态位掩码", "Talked flag bitmask to clear"),
        },
    ),
    "sora.event.clear_talk_chr_flag_all": cmd(
        "清空所有常规 NPC 的对话状态标志位。",
        "Clear all general NPC talked-status flags.",
    ),
    "sora.event.set_talk_entry_chr_flag": cmd(
        "为当前对话组内所有符合条件的成员批量置位已交谈标志位。",
        "Set talked-status flag bits on all eligible characters in the current talk group.",
        {"bits": ("要置位的对话状态位掩码", "Talked flag bitmask to set")},
    ),
    "sora.event.party_charas_ready_to_talk": cmd(
        "将队伍成员集合站位并面向当前对话对象，准备进入对话演出。",
        "Gather party members into talk formation facing the active speaker.",
        {
            "mode": ("集合站位方式编号", "Gathering formation mode"),
            "flags": ("集合行为控制标志位", "Gathering behavior flags"),
        },
    ),
    "sora.event.is_talk_entry": cmd(
        "检查指定角色是否属于当前活跃事件或对话角色组。",
        "Check whether a character is registered in the current event or talk group.",
        {"chara_id": ("目标角色 ID（支持 sora.chara.*）", "Target character ID (supports sora.chara.*)")},
        r=("角色在当前事件或对话组中时返回 true", "True if the character belongs to the active event or talk group"),
    ),
    "sora.event.update_markers": cmd(
        "刷新地图上所有 NPC 头顶的对话与事件图标标记。",
        "Refresh talk and event icons above field NPCs.",
    ),
    "sora.event.get_id": cmd(
        "获取当前正在执行的剧情事件编号。",
        "Get the ID of the currently running event.",
        r=("当前事件编号", "Current event ID"),
    ),
    "sora.event.set_que": cmd(
        "将指定事件排入待执行事件队列。",
        "Enqueue an event ID in the event queue.",
        {
            "event_id": ("要排队的事件编号", "Event ID to enqueue"),
            "option": ("队列触发选项标志", "Queue trigger option flags"),
        },
    ),
    "sora.event.get_prev_talk_event_mode": cmd(
        "获取上一层嵌套对话组的组编号（无上一层时返回 0）。",
        "Get the previous nested talk group ID (or 0 if none).",
        r=("上一层对话组编号", "Previous talk group ID, or 0"),
    ),
    "sora.event.jump_event_end_map": cmd(
        "若存在事件结束后的待跳转地图，则立即执行跳转并清除该记录。",
        "Perform and clear any pending post-event map jump.",
        r=("实际触发了地图跳转时返回 true", "True if a pending map jump was executed"),
    ),
    "sora.event.is_jump_event_end_map": cmd(
        "检查是否存在事件结束后的待跳转地图。",
        "Check whether a post-event map jump is pending.",
        r=("存在待跳转地图时返回 true", "True if a post-event map jump is pending"),
    ),
    "sora.event.wait_talk_entry_charas_load": cmd(
        "挂起当前线程，直到当前对话组内的全部角色完成加载。",
        "Wait until all characters in the current talk group finish loading.",
    ),
    "sora.event.is_seamless_end": cmd(
        "检查当前事件是否处于无缝结束衔接模式。",
        "Check whether the current event is ending seamlessly without resetting state.",
        r=("处于无缝结束衔接模式时返回 true", "True if seamless-end state retention is active"),
    ),
    "sora.event.reset_talk_chr_flag_group": cmd(
        "按对话组编号批量清除同组全部角色的对话标志位。",
        "Clear talked-status flag bits for all characters belonging to a talk group.",
        {
            "group": ("对话组编号", "Talk group ID"),
            "bits": ("要清除的对话状态位掩码", "Talked flag bitmask to clear"),
        },
    ),

    # =========================================================================
    # Group 4: sora.fade (3 commands)
    # =========================================================================
    "sora.fade.fade_in": cmd(
        "启动画面淡入或淡出过渡效果（目标不透明度 0.0 为淡入显示，1.0 为淡出遮黑/白）。",
        "Start a screen fade transition (target alpha 0.0 fades in to clear, 1.0 fades out to solid).",
        {
            "duration": ("淡入/淡出过渡时长（秒）", "Fade duration in seconds"),
            "mode": ("淡入/淡出样式与颜色模式（如黑屏、白屏、截屏混合等）", "Fade style/color mode (e.g. black, white, capture blend)"),
            "alpha": ("目标不透明度（0.0 完全透明，1.0 完全覆盖）", "Target opacity (0.0 = fully clear, 1.0 = fully opaque)"),
            "index": ("淡入淡出图层索引", "Fade layer index"),
        },
    ),
    "sora.fade.fade_wait": cmd(
        "挂起当前线程，直到指定图层的画面淡入/淡出过渡完成。",
        "Wait until the fade transition on the specified layer completes.",
        {"index": ("要等待的淡入淡出图层索引", "Fade layer index to wait for")},
    ),
    "sora.fade.fade_wait_capture": cmd(
        "挂起当前线程，直到跨场景渐变用的画面捕获帧准备完毕。",
        "Wait until the screen capture target used for cross-fade blending is ready.",
    ),

    # =========================================================================
    # Group 5: sora.mes (14 commands)
    # =========================================================================
    "sora.mes.message": cmd(
        "在指定说话角色头顶弹出对话气泡显示消息，并记入对话履历。" + _MES_DOC_TAIL_ZH,
        "Display a speech bubble popup above a speaking character and record it in the message log." + _MES_DOC_TAIL_EN,
        {"speaker_id": ("说话角色 ID（sora.chara.NONE 表示无绑定角色）", "Speaker character ID (sora.chara.NONE for no speaker)")},
        v=_MES_VAR,
    ),
    "sora.mes.wait_prompt": cmd(
        "挂起当前线程，直到当前打开的对话窗口等待玩家确认并关闭。",
        "Wait until the active dialogue window finishes and closes.",
    ),
    "sora.mes.popup_close_wait": cmd(
        "挂起当前线程，直到指定角色的头顶对话气泡完全关闭。",
        "Wait until the specified character's speech bubble closes.",
        {"id": ("说话角色 ID（sora.chara.NONE 表示等待任意气泡）", "Speaker character ID (sora.chara.NONE waits for any open popup)")},
    ),
    "sora.mes.message_close": cmd(
        "关闭指定角色（或全部）的对话窗口、气泡或字幕。",
        "Close dialogue windows, speech bubbles, or subtitles for a character (or all).",
        {
            "chara_id": ("目标角色 ID（sora.chara.NONE 表示全部角色）", "Target character ID (sora.chara.NONE targets all)"),
            "mode": ("关闭模式与窗口类型过滤", "Close mode / window type selector"),
        },
    ),
    "sora.mes.popup_pos": cmd(
        "覆盖头顶对话气泡在屏幕上的显示偏移坐标。",
        "Override the screen position offset of speech bubble popups.",
        {
            "x": ("水平偏移（像素）", "Horizontal offset in pixels"),
            "y": ("垂直偏移（像素）", "Vertical offset in pixels"),
        },
    ),
    "sora.mes.popup_reset_pos": cmd(
        "恢复头顶对话气泡的默认显示位置。",
        "Reset speech bubble popup positioning to default.",
    ),
    "sora.mes.popup": cmd(
        "显示屏幕底部字幕消息，并按设置记入对话履历。" + _MES_DOC_TAIL_ZH,
        "Display a subtitle line for the specified speaker and record it in the message log." + _MES_DOC_TAIL_EN,
        {"speaker_id": ("说话角色 ID（sora.chara.NONE 表示旁白/无角色）", "Speaker character ID (sora.chara.NONE for narrator)")},
        v=_MES_VAR,
    ),
    "sora.mes.subtitle_close_wait": cmd(
        "挂起当前线程，直到指定角色的字幕显示结束并关闭。",
        "Wait until the specified character's subtitle closes.",
        {"id": ("说话角色 ID（sora.chara.NONE 表示任意字幕）", "Speaker character ID (sora.chara.NONE waits for any subtitle)")},
    ),
    "sora.mes.talk": cmd(
        "在主对话框中显示角色台词，并记入对话履历。" + _MES_DOC_TAIL_ZH,
        "Display a line of dialogue in the main message window and record it in the log." + _MES_DOC_TAIL_EN,
        {"speaker_id": ("说话角色 ID（sora.chara.NONE 表示旁白/无角色名）", "Speaker character ID (sora.chara.NONE for narrator)")},
        v=_MES_VAR,
    ),
    "sora.mes.close_wait": cmd(
        "挂起当前线程，直到指定角色的主对话窗口关闭。",
        "Wait until the main dialogue window for the specified character closes.",
        {"id": ("说话角色 ID（sora.chara.NONE 表示任意角色）", "Speaker character ID (sora.chara.NONE waits for any speaker)")},
    ),
    "sora.mes.coordinate": cmd(
        "设置主对话框的位置与最小尺寸，并可指定平滑过渡时间。",
        "Set the main dialogue window screen position and minimum size with optional transition.",
        {
            "x": ("目标窗口横坐标 X", "Target window X position"),
            "y": ("目标窗口纵坐标 Y", "Target window Y position"),
            "min_width": ("窗口最小宽度", "Minimum window width"),
            "min_height": ("窗口最小高度", "Minimum window height"),
            "duration": _CAM_DUR,
            "curve": _CAM_CURVE,
        },
    ),
    "sora.mes.reset_coordinate": cmd(
        "将主对话框的位置与最小尺寸恢复为默认布局。",
        "Reset the main dialogue window position and minimum size to default.",
    ),
    "sora.mes.set_auto": cmd(
        "强制开启或关闭对话文本的自动推进模式。",
        "Force auto-advance mode on or off for dialogue text.",
        {"enabled": ("自动推进开关（非 0 强制开启，0 恢复常规）", "Force auto-advance (non-zero = on, 0 = normal)")},
    ),
    "sora.mes.set_chr_text_color": cmd(
        "设置指定角色在对话框与履历中使用的台词配色预设。",
        "Set the dialogue and log text color preset for a character.",
        {
            "chara_id": ("目标角色 ID（支持 sora.chara.*）", "Target character ID (supports sora.chara.*)"),
            "preset": ("文字颜色预设编号", "Text color preset ID"),
        },
    ),

    # =========================================================================
    # Group 7: sora.pad (1 command)
    # =========================================================================
    "sora.pad.vibrate": cmd(
        "触发手柄左右马达震动，支持设置震动时长与淡入淡出。",
        "Trigger gamepad rumble on the left and right motors.",
        {
            "left_motor": ("左马达（低频重震）强度，范围 0.0~1.0", "Left (low-frequency) motor intensity (0.0 to 1.0)"),
            "right_motor": ("右马达（高频轻震）强度，范围 0.0~1.0", "Right (high-frequency) motor intensity (0.0 to 1.0)"),
            "attack": ("震动持续时长（秒）", "Vibration duration in seconds"),
            "sustain": ("震动淡入时长（秒）", "Fade-in duration in seconds"),
            "release": ("震动淡出时长（秒）", "Fade-out duration in seconds"),
        },
    ),

    # =========================================================================
    # Group 8: sora.movie (2 commands)
    # =========================================================================
    "sora.movie.play": cmd(
        "打开并播放指定的过场视频文件。",
        "Open and play a cutscene video file.",
        {
            "name": ("视频文件名（不含路径前缀）", "Movie file name"),
            "video": ("视频播放器通道编号（0 起）", "Video player slot index (0-based)"),
            "flags": ("播放选项标志位（位 0~1 为打开选项，位 2 置位时不开启全屏影片窗）", "Playback flags (bits 0-1 = open flags, bit 2 = skip movie window)"),
        },
    ),
    "sora.movie.wait": cmd(
        "挂起当前线程，直到指定通道的过场视频播放完成并关闭。",
        "Wait until the video on the specified player slot finishes and closes.",
        {"video": ("视频播放器通道编号（0 起）", "Video player slot index (0-based)")},
    ),

    # =========================================================================
    # Group 9: sora.trophy (1 command)
    # =========================================================================
    "sora.trophy.unlock": cmd(
        "解锁指定编号的游戏成就/奖杯。",
        "Unlock an achievement / trophy by ID.",
        {"trophy": ("成就/奖杯编号", "Trophy / achievement ID")},
    ),

    # =========================================================================
    # Group 10: sora.debug (3 commands)
    # =========================================================================
    "sora.debug.wait": cmd(
        "调试用暂停命令（发行版中为空操作）。",
        "Debug wait placeholder (no-op in release builds).",
    ),
    "sora.debug.set_anifunc_annotation": cmd(
        "为动画脚本函数附加调试标签说明（发行版中为空操作）。",
        "Attach a debug annotation label to an animation script function (no-op in release builds).",
        {
            "func_name": ("动画脚本函数名", "Animation function name"),
            "label": ("调试注释说明文本", "Debug annotation text"),
        },
    ),
    "sora.debug.aniflag_annotation": cmd(
        "为动画状态标志位附加调试标签说明（发行版中为空操作）。",
        "Attach a debug annotation label to an animation flag bit (no-op in release builds).",
        {
            "flag_bit": ("动画标志位编号", "Animation flag bit index"),
            "label": ("调试注释说明文本", "Debug annotation text"),
        },
    ),
}

_ALIASES = {
    "sora.sys.begin_async_16": "sora.sys.begin_async",
    "sora.sys.end_async_17": "sora.sys.end_async",
    "sora.sys.set_game_speed_18": "sora.sys.set_game_speed",
    "sora.sys.rand_47": "sora.sys.rand",
    "sora.sys.math_sin_20": "sora.sys.math_sin",
    "sora.sys.math_cos_21": "sora.sys.math_cos",
    "sora.sys.math_sqrt_23": "sora.sys.math_sqrt",
    "sora.sys.math_pow_24": "sora.sys.math_pow",
    "sora.sys.math_min_53": "sora.sys.math_min",
    "sora.sys.math_max_26": "sora.sys.math_max",
    "sora.sys.wait_i_27": "sora.sys.wait_i",
    "sora.sys.start_timer_56": "sora.sys.start_timer",
    "sora.sys.stop_timer_57": "sora.sys.stop_timer",
    "sora.sys.wait_timer_58": "sora.sys.wait_timer",
    "sora.sys.get_timer_59": "sora.sys.get_timer",
    "sora.sys.get_deltatime_32": "sora.sys.get_deltatime",
    "sora.sys.info_35": "sora.sys.info",
    "sora.sys.math_atan2_36": "sora.sys.math_atan2",
    "sora.sys.set_end_hook_function_42": "sora.sys.set_end_hook_function",
    "sora.sys.reset_end_hook_function_43": "sora.sys.reset_end_hook_function",
}

COMMANDS = expand_aliases(_RAW_COMMANDS, _ALIASES)
