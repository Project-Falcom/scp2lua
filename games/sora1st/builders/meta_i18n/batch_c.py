"""Batch C curated i18n docs: sound(6), map(11), party(12), effect(14)."""

from __future__ import annotations

from . import cmd

_CID = ("目标角色 ID（支持 sora.chara.*）", "Target character ID (supports sora.chara.*)")
_TID = ("目标角色或战斗目标 ID（支持 sora.chara.*）", "Target character or battle target ID (supports sora.chara.*)")
_DUR = ("插值过渡时长（秒，0 为立即生效）", "Transition duration in seconds (0 = immediate)")
_CURVE = ("缓动曲线类型（0 为线性，其余为缓入/缓出曲线）", "Easing curve type (0 = linear, others = ease-in/out)")
_LAYER = ("动画层索引", "Animation layer index")
_PARTY_IDX = ("队伍编号（-1 为当前活动队伍，0~3 为指定编队槽）", "Party index (-1 = active party, 0-3 = specific party slot)")
_EFF_OWNER = ("特效所属对象 ID（支持 sora.chara.*，sora.chara.NONE 表示地图全局特效）", "Effect owner ID (supports sora.chara.*, sora.chara.NONE = field map)")
_OBJ_NAME = ("地图物体名称（空字符串表示当前脚本所属物体）", "Map object name (empty string = thread's owning object)")

COMMANDS = {
    # =========================================================================
    # Group 6: sora.sound (36 commands)
    # =========================================================================
    "sora.sound.begin_setup_voice": cmd(
        "重置混音器声部拓扑，开始配置新的 DSP 音频路由与效果器链。",
        "Reset the audio mixer voice graph to begin configuring DSP routing and effects.",
    ),
    "sora.sound.end_setup_voice": cmd(
        "提交并启用当前配置的混音器声部拓扑。",
        "Finalize and apply the configured audio mixer voice graph.",
    ),
    "sora.sound.create_voice": cmd(
        "在混音器中创建一个 Submix 或效果器声部节点。",
        "Create a submix or effect voice node in the audio mixer.",
        {
            "index": ("混音器声部编号", "Mixer voice index"),
            "type": ("声部类型编号", "Voice type ID"),
            "side_chain": ("Side-chain 输入源声部编号（无侧链传 -1）", "Side-chain source voice index (-1 if none)"),
            "name": ("声部调试名称", "Voice debug label"),
        },
    ),
    "sora.sound.set_output_voice": cmd(
        "将源混音器声部的指定发送通道连接到目标声部的输入通道。",
        "Connect a send slot of a source mixer voice to an input slot of a target voice.",
        {
            "source_index": ("源声部编号", "Source voice index"),
            "send_index": ("源声部发送通道索引", "Source send slot index"),
            "volume": ("发送增益音量（线性倍率）", "Send gain level"),
            "target_index": ("目标声部编号", "Target voice index"),
            "input_index": ("目标声部输入通道索引", "Target input slot index"),
        },
    ),
    "sora.sound.set_output_mastermix_voice": cmd(
        "将指定混音器声部的发送通道连接到 Master Mix 主输出。",
        "Route a mixer voice send slot directly to the master output mix.",
        {
            "index": ("源声部编号", "Source voice index"),
            "send_index": ("发送通道索引", "Send slot index"),
            "volume": ("发送增益音量（线性倍率）", "Send gain level"),
            "input_index": ("主输出输入通道索引", "Master input slot index"),
        },
    ),
    "sora.sound.set_filter": cmd(
        "为混音器声部配置滤波器（如低通、高通、带通）并平滑过渡。",
        "Configure and interpolate an audio filter (low-pass, high-pass, etc.) on a mixer voice.",
        {
            "voice_index": ("混音器声部编号", "Mixer voice index"),
            "filter_index": ("声部内的滤波器槽位索引", "Filter slot index on the voice"),
            "filter_type": ("滤波器类型编号（低通、高通、带通等）", "Filter type ID (low-pass, high-pass, band-pass, etc.)"),
            "frequency": ("截止/中心频率（赫兹）", "Cutoff or center frequency in Hz"),
            "q_factor": ("品质因数 Q 值（控制共振峰锐度）", "Q factor (resonance sharpness)"),
            "duration": _DUR,
        },
    ),
    "sora.sound.mute_filter": cmd(
        "平滑关闭（旁通）混音器声部上指定槽位的滤波器。",
        "Smoothly bypass and disable a filter slot on a mixer voice.",
        {
            "voice_index": ("混音器声部编号", "Mixer voice index"),
            "filter_index": ("滤波器槽位索引", "Filter slot index"),
            "duration": _DUR,
        },
    ),
    "sora.sound.set_reverb_preset": cmd(
        "为指定混音器声部应用预置的 Reverb 混响环境参数。",
        "Apply a built-in reverb environment preset to a mixer voice.",
        {
            "index": ("混音器声部编号", "Mixer voice index"),
            "preset": ("Reverb 预设编号", "Reverb preset ID"),
        },
    ),
    "sora.sound.mute_reverb": cmd(
        "关闭指定混音器声部上的 Reverb 效果器。",
        "Disable the reverb effect on a mixer voice.",
        {"handle": ("混音器声部编号", "Mixer voice index")},
    ),
    "sora.sound.set_delay": cmd(
        "为指定混音器声部配置 Delay 延迟效果器的时间与反馈量。",
        "Configure the echo delay time and feedback amount on a mixer voice.",
        {
            "index": ("混音器声部编号", "Mixer voice index"),
            "delay": ("Delay 延迟时间", "Delay time"),
            "feedback": ("回声反馈衰减系数", "Feedback gain factor"),
        },
    ),
    "sora.sound.mute_delay": cmd(
        "关闭指定混音器声部上的 Delay 效果器。",
        "Disable the delay effect on a mixer voice.",
        {"handle": ("混音器声部编号", "Mixer voice index")},
    ),
    "sora.sound.set_compressor": cmd(
        "为混音器声部配置 Compressor 压缩器（支持 Side-chain 闪避压限）。",
        "Configure a dynamic range compressor (with optional side-chain ducking) on a mixer voice.",
        {
            "voice_index": ("混音器声部编号", "Mixer voice index"),
            "threshold": ("压缩触发阈值（分贝）", "Compression threshold in dB"),
            "ratio": ("压缩比率", "Compression ratio"),
            "attack": ("起音响应时间", "Attack time"),
            "release": ("释放恢复时间", "Release time"),
            "gain": ("输出补偿增益（分贝）", "Makeup output gain in dB"),
            "mode": ("Compressor 检测模式", "Compressor mode"),
            "side_chain": ("Side-chain 输入声部编号（无侧链传 -1）", "Side-chain source voice index (-1 = none)"),
            "duration": _DUR,
        },
    ),
    "sora.sound.mute_compressor": cmd(
        "关闭指定混音器声部上的 Compressor 效果器。",
        "Disable the compressor effect on a mixer voice.",
        {"handle": ("混音器声部编号", "Mixer voice index")},
    ),
    "sora.sound.set_voice_volume": cmd(
        "平滑调整指定混音器声部的整体输出音量。",
        "Interpolate the overall volume of a mixer voice.",
        {
            "index": ("混音器声部编号", "Mixer voice index"),
            "volume": ("目标音量（0.0 静音，1.0 正常音量）", "Target volume (0.0 = silent, 1.0 = normal)"),
            "duration": _DUR,
        },
    ),
    "sora.sound.set_voice_output_volume": cmd(
        "平滑调整混音器声部某一发送通道的输出增益。",
        "Interpolate the output gain of a specific send slot on a mixer voice.",
        {
            "index": ("混音器声部编号", "Mixer voice index"),
            "send_index": ("发送通道索引", "Send slot index"),
            "volume": ("目标发送音量", "Target send volume"),
            "duration": _DUR,
        },
    ),
    "sora.sound.play_se": cmd(
        "播放一条二维（非空间化）音效（SE）。",
        "Play a 2D (non-positional) sound effect (SE).",
        {
            "se_id": ("音效资源编号（SE ID）", "Sound effect ID"),
            "volume_offset": ("音量偏移（分贝或相对增益）", "Volume offset"),
            "attack": ("淡入起音时长（秒）", "Fade-in attack duration in seconds"),
            "pan": ("左右声像偏移（-1.0 极左，0.0 居中，1.0 极右）", "Stereo pan (-1.0 = left, 0.0 = center, 1.0 = right)"),
            "pitch": ("音高/播放倍率（1.0 为原音高）", "Pitch multiplier (1.0 = normal)"),
            "channel": ("目标混音通道编号（-1 使用默认通道）", "Target mixer channel (-1 = default)"),
            "input_index": ("混音输入槽位索引", "Mixer input slot index"),
            "group_id": ("音效分组编号（便于按组批量停止）", "SE group ID (for group stop control)"),
        },
    ),
    "sora.sound.play_se3D": cmd(
        "在指定角色（或其骨骼节点）所处位置播放三维空间音效（3D SE）。",
        "Play a 3D spatialized sound effect at a character's (or bone node's) world position.",
        {
            "se_id": ("音效资源编号（SE ID）", "Sound effect ID"),
            "chara_id": ("发声角色 ID（sora.chara.NONE 时直接使用偏移作为世界坐标）", "Emitter character ID (sora.chara.NONE uses offset as world coordinates)"),
            "volume_offset": ("音量偏移", "Volume offset"),
            "attack": ("淡入起音时长（秒）", "Fade-in attack duration in seconds"),
            "pan": ("声像附加偏移", "Additional pan offset"),
            "pitch": ("音高倍率（1.0 为原音高）", "Pitch multiplier (1.0 = normal)"),
            "node_name": ("发声骨骼节点名（空字符串使用角色基准位置）", "Emitter bone node name (empty = character origin)"),
            "max_distance": ("最大衰减听距（0 使用音效表默认值）", "Maximum attenuation distance (0 = table default)"),
            "offset_x": ("位置偏移 X（角色为 sora.chara.NONE 时为世界坐标 X）", "Position offset X (world X if chara_id is NONE)"),
            "offset_y": ("位置偏移 Y（角色为 sora.chara.NONE 时为世界坐标 Y）", "Position offset Y (world Y if chara_id is NONE)"),
            "offset_z": ("位置偏移 Z（角色为 sora.chara.NONE 时为世界坐标 Z）", "Position offset Z (world Z if chara_id is NONE)"),
            "channel": ("目标混音通道编号（-1 使用默认通道）", "Target mixer channel (-1 = default)"),
            "input_index": ("混音输入槽位索引", "Mixer input slot index"),
            "group_id": ("音效分组编号", "SE group ID"),
        },
    ),
    "sora.sound.stop_se": cmd(
        "按音效编号淡出并停止正在播放的音效。",
        "Fade out and stop playing sound effects matching the given SE ID.",
        {
            "se_id": ("要停止的音效编号", "Sound effect ID to stop"),
            "fade_time": ("淡出停止时长（秒，0 为立即停止）", "Fade-out duration in seconds (0 = immediate)"),
        },
    ),
    "sora.sound.stop_se_target": cmd(
        "按音效分组或混音通道批量淡出停止音效。",
        "Fade out and stop sound effects by group ID and channel.",
        {
            "group": ("音效分组编号", "SE group ID"),
            "channel_index": ("混音通道索引", "Mixer channel index"),
            "duration": ("淡出停止时长（秒）", "Fade-out duration in seconds"),
        },
    ),
    "sora.sound.set_se_volume": cmd(
        "平滑调整指定音效编号当前所有播放实例的音量。",
        "Interpolate the volume of active instances of a sound effect ID.",
        {
            "se_id": ("音效资源编号", "Sound effect ID"),
            "volume": ("目标音量（0.0~1.0）", "Target volume (0.0 to 1.0)"),
            "duration": _DUR,
        },
    ),
    "sora.sound.set_voice_flag": cmd(
        "为指定混音器声部置位控制标志位。",
        "Set control flag bits on a mixer voice.",
        {
            "index": ("混音器声部编号", "Mixer voice index"),
            "bits": ("要置位的声部标志位掩码", "Voice flag bitmask to set"),
        },
    ),
    "sora.sound.reset_voice_flag": cmd(
        "清除指定混音器声部的控制标志位。",
        "Clear control flag bits on a mixer voice.",
        {
            "index": ("混音器声部编号", "Mixer voice index"),
            "bits": ("要清除的声部标志位掩码", "Voice flag bitmask to clear"),
        },
    ),
    "sora.sound.play_se_map_obj": cmd(
        "在指定地图物体（或其模型节点）的位置播放三维空间音效（3D SE）。",
        "Play a 3D spatialized sound effect at a field map object's (or node's) position.",
        {
            "se_id": ("音效资源编号（SE ID）", "Sound effect ID"),
            "object_name": _OBJ_NAME,
            "x": ("相对节点/物体的局部偏移 X", "Local position offset X"),
            "y": ("相对节点/物体的局部偏移 Y", "Local position offset Y"),
            "z": ("相对节点/物体的局部偏移 Z", "Local position offset Z"),
            "node_name": ("地图物体上的发声节点名（空串使用根节点）", "Emitter node name on the map object (empty = root)"),
            "max_distance": ("最大衰减听距（0 使用默认值）", "Maximum attenuation distance (0 = default)"),
            "volume_offset": ("音量偏移", "Volume offset"),
            "attack": ("淡入起音时长（秒）", "Fade-in attack duration in seconds"),
            "pan": ("声像偏移", "Pan offset"),
            "pitch": ("音高倍率（1.0 为原音高）", "Pitch multiplier (1.0 = normal)"),
            "channel": ("目标混音通道编号（-1 使用默认通道）", "Target mixer channel (-1 = default)"),
            "input_index": ("混音输入槽位索引", "Mixer input slot index"),
            "group": ("音效分组编号", "SE group ID"),
        },
    ),
    "sora.sound.play_bgm": cmd(
        "在指定 BGM 轨上淡入播放背景音乐。",
        "Play background music (BGM) on a BGM track with fade-in.",
        {
            "bgm_id": ("BGM 曲目编号", "BGM track ID"),
            "fade_time": ("淡入时长（秒）", "Fade-in duration in seconds"),
            "line": ("BGM 播放轨道编号（0 为主轨，1 为副轨/叠加轨）", "BGM playback line index (0 = main, 1 = secondary)"),
            "volume_offset": ("音量偏移", "Volume offset"),
            "start_sample": ("起始采样偏移位置（0 从头播放）", "Start sample offset (0 = beginning)"),
            "channel": ("目标混音通道编号（-1 使用默认）", "Target mixer channel (-1 = default)"),
        },
    ),
    "sora.sound.stop_bgm": cmd(
        "淡出并停止指定轨道上正在播放的背景音乐。",
        "Fade out and stop background music on the specified BGM line.",
        {
            "fade_time": ("淡出时长（秒）", "Fade-out duration in seconds"),
            "line": ("BGM 播放轨道编号", "BGM playback line index"),
        },
    ),
    "sora.sound.wait_stop_bgm": cmd(
        "挂起当前线程，直到指定轨道上的 BGM 完全停止播放。",
        "Wait until the specified BGM line has completely stopped.",
        {"line": ("BGM 播放轨道编号", "BGM playback line index")},
    ),
    "sora.sound.play_voice": cmd(
        "为指定角色播放一条二维角色语音。",
        "Play a 2D voice line for a character.",
        {
            "chara_id": _CID,
            "voice_id": ("语音编号", "Voice clip ID"),
            "volume_offset": ("音量偏移", "Volume offset"),
            "pan": ("声像偏移（-1.0 左，0.0 居中，1.0 右）", "Stereo pan (-1.0 = left, 0.0 = center, 1.0 = right)"),
            "pitch": ("音高倍率（1.0 为原音高）", "Pitch multiplier (1.0 = normal)"),
            "channel": ("目标混音通道编号（-1 使用默认）", "Target mixer channel (-1 = default)"),
            "input_index": ("混音输入槽位索引", "Mixer input slot index"),
        },
    ),
    "sora.sound.play_voice3D": cmd(
        "在指定角色所处位置播放三维空间角色语音。",
        "Play a 3D spatialized voice line originating from a character's position.",
        {
            "chara_id": _CID,
            "voice_id": ("语音编号", "Voice clip ID"),
            "offset_x": ("发声位置偏移 X", "Emitter offset X"),
            "offset_y": ("发声位置偏移 Y", "Emitter offset Y"),
            "offset_z": ("发声位置偏移 Z", "Emitter offset Z"),
            "max_distance": ("最大听距（0 使用默认值）", "Maximum hearing distance (0 = default)"),
            "volume_offset": ("音量偏移", "Volume offset"),
            "pan": ("声像偏移", "Pan offset"),
            "pitch": ("音高倍率（1.0 为原音高）", "Pitch multiplier (1.0 = normal)"),
            "channel": ("目标混音通道编号（-1 使用默认）", "Target mixer channel (-1 = default)"),
            "input_index": ("混音输入槽位索引", "Mixer input slot index"),
        },
    ),
    "sora.sound.play_voice_ext": cmd(
        "从多个候选语音编号中随机抽取一条为指定角色播放。",
        "Randomly pick and play one voice ID from the provided candidate list for a character.",
        {"chara_id": _CID},
        v=(
            "1 个或多个候选 voice_id 整数列表，引擎从中均匀随机抽取 1 条为目标角色播放",
            "One or more candidate integer voice IDs; one is selected uniformly at random and played for the character",
        ),
    ),
    "sora.sound.play_voice_cond": cmd(
        "在指定角色位置（带最大听距限制）随机抽取候选语音播放简化版 3D 语音。",
        "Randomly select and play a simplified 3D voice line at a character's offset within max distance.",
        {
            "chara_id": _CID,
            "x": ("发声位置偏移 X", "Emitter offset X"),
            "y": ("发声位置偏移 Y", "Emitter offset Y"),
            "z": ("发声位置偏移 Z", "Emitter offset Z"),
            "max_distance": ("最大衰减听距", "Maximum hearing distance"),
        },
        v=(
            "1 个或多个候选 voice_id 整数列表，引擎随机抽取 1 条在指定偏移处播放 3D 语音（音量偏移 0、音高 1.0）",
            "One or more candidate integer voice IDs; one is randomly chosen and played in 3D at the given offset (default volume/pitch)",
        ),
    ),
    "sora.sound.wait_voice": cmd(
        "挂起当前线程，直到指定角色的语音播放结束。",
        "Wait until a character's voice playback finishes.",
        {
            "chara_id": _CID,
            "voice_id": ("语音编号（0 或 -1 等待该角色任意语音）", "Voice ID (0 or -1 waits for any voice on the character)"),
        },
    ),
    "sora.sound.set_env_se_actor_enable": cmd(
        "按名称开启或停用地图中的 Env SE 环境音发声体。",
        "Enable or disable a named field ambient sound (Env SE) emitter.",
        {
            "name": ("Env SE 发声体名称", "Ambient SE emitter name"),
            "enabled": ("启用开关（非 0 开启，0 停用）", "Enable switch (non-zero = on, 0 = off)"),
        },
    ),
    "sora.sound.play_bgm_table": cmd(
        "将当前地图的默认 BGM 切换为曲目表中的指定曲目。",
        "Change the active field map's background music to the specified table entry.",
        {"bgm_id": ("曲目表中的 BGM 编号", "BGM table entry ID")},
    ),
    "sora.sound.play_battle_bgmset": cmd(
        "播放战斗用 BGM 组合（同时协调普通/优势/指令战斗等多轨道切换）。",
        "Play a battle BGM set across configured BGM lines with fade transition.",
        {
            "battle_id": ("战斗 BGM 组合编号", "Battle BGM set ID"),
            "fade_time": ("淡入切换时长（秒）", "Fade duration in seconds"),
            "line1": ("主 BGM 轨道编号", "Primary BGM line index"),
            "line2": ("副 BGM 轨道编号", "Secondary BGM line index"),
        },
    ),
    "sora.sound.is_play_bgm": cmd(
        "检查指定轨道上是否正在播放目标 BGM（bgm_id 为 0 时检查轨道是否在播任意曲目）。",
        "Check whether a BGM track is currently playing on the specified line.",
        {
            "bgm_id": ("要检查的 BGM 编号（-1 或 0 检查任意曲目）", "BGM ID to check (0 or -1 checks any track)"),
            "line": ("BGM 播放轨道编号", "BGM line index"),
        },
        r=("正在播放对应 BGM 时返回 true", "True if the specified BGM is playing"),
    ),
    "sora.sound.is_play_voice": cmd(
        "检查指定角色当前是否正在播放目标语音。",
        "Check whether a character is currently playing a voice clip.",
        {
            "chara_id": _CID,
            "voice_id": ("语音编号（-1 或 0 检查该角色任意语音）", "Voice ID (-1 or 0 checks any voice on the character)"),
        },
        r=("正在播放语音时返回 true", "True if the voice is currently playing"),
    ),

    # =========================================================================
    # Group 11: sora.map (69 commands)
    # =========================================================================
    "sora.map.load_npc_table": cmd(
        "卸载当前 NPC 配置表并重新加载指定名称的 NPC 布局表（table/<名称>.tbl）。",
        "Unload the current NPC table and load a new NPC placement table (table/<name>.tbl).",
        {"name": ("NPC 表文件名（不含目录与扩展名）", "NPC table name (without folder or extension)")},
    ),
    "sora.map.load_mons_table": cmd(
        "卸载追加的魔兽配置表并加载指定名称的地图魔兽配置表（table/<名称>.tbl）。",
        "Unload extra monster tables and load a field monster table (table/<name>.tbl).",
        {"name": ("魔兽配置表文件名（不含目录与扩展名）", "Monster table name (without folder or extension)")},
    ),
    "sora.map.event_box_set_enable": cmd(
        "启用或禁用指定名称的地图事件触发盒，并同步刷新碰撞体。",
        "Enable or disable a named field map event trigger box and refresh its collider.",
        {
            "name": ("地图事件盒名称", "Map event box name"),
            "enabled": ("启用开关（非 0 启用，0 禁用）", "Enable switch (non-zero = enabled, 0 = disabled)"),
        },
    ),
    "sora.map.camera_get_default_fov": cmd(
        "获取当前地图场景默认配置的相机垂直视野角（度）。",
        "Get the default camera vertical FOV (in degrees) configured for the current map.",
        r=("当前场景默认相机 FOV（度）", "Default map camera vertical FOV in degrees"),
    ),
    "sora.map.get_map_place_id": cmd(
        "获取当前场景主地图对应的地点表 ID。",
        "Get the place table ID of the current map scene.",
        r=("主地图地点 ID（未找到时返回 0）", "Map scene place ID (0 if none)"),
    ),
    "sora.map.get_current_place_id": cmd(
        "获取玩家当前所在子区域（地点判定）的地点表 ID。",
        "Get the place table ID of the player's current location zone.",
        r=("当前所在地点 ID（无匹配时返回 0）", "Current zone place ID (0 if none)"),
    ),
    "sora.map.change_env": cmd(
        "请求切换地图场景的环境光照/天气预设方案（在地图空闲时生效）。",
        "Request switching the field map's lighting and weather environment preset.",
        {"environment": ("目标环境预设编号", "Target environment preset ID")},
    ),
    "sora.map.get_env_id": cmd(
        "获取当前地图场景生效中的环境预设编号。",
        "Get the currently active environment preset ID on the map.",
        r=("当前环境预设编号（无环境时返回 0）", "Active environment preset ID (0 if none)"),
    ),
    "sora.map.reset_env": cmd(
        "在指定时长内将地图环境混合平滑过渡回场景基准环境。",
        "Smoothly blend the field environment back toward its baseline over the given duration.",
        {"duration": ("环境平滑过渡时长（秒）", "Environment blend duration in seconds")},
    ),
    "sora.map.set_wind_force": cmd(
        "平滑覆盖地图全局风力强度（传入负值则恢复环境默认风力）。",
        "Smoothly override the global field wind force (negative restores environment default).",
        {
            "force": ("目标风力强度（负值恢复环境预设值）", "Target wind force (negative restores default)"),
            "duration": _DUR,
        },
    ),
    "sora.map.set_color": cmd(
        "平滑调整地图场景渲染器的整体色调乘算颜色（RGBA）。",
        "Interpolate the overall RGBA color tint multiplier of the field map renderer.",
        {
            "red": ("红色乘数（1.0 为原色）", "Red multiplier (1.0 = neutral)"),
            "green": ("绿色乘数（1.0 为原色）", "Green multiplier (1.0 = neutral)"),
            "blue": ("蓝色乘数（1.0 为原色）", "Blue multiplier (1.0 = neutral)"),
            "alpha": ("透明度/强度分量", "Alpha / blend factor"),
            "duration": _DUR,
            "curve": _CURVE,
        },
    ),
    "sora.map.set_visible": cmd(
        "开启或关闭整个地图地形场景模型的渲染绘制。",
        "Show or hide the field map geometry rendering.",
        {"enabled": ("渲染开关（非 0 显示地图，0 隐藏地图）", "Visibility switch (non-zero = draw map, 0 = hide)")},
    ),
    "sora.map.check_name": cmd(
        "检查当前加载的地图名称是否与指定字符串一致。",
        "Check whether the currently loaded map name matches the given string.",
        {"name": ("待比对的地图代号（如 \"mp0000\"）", "Map name to compare (e.g. \"mp0000\")")},
        r=("地图名称一致时返回 1，否则返回 0", "1 if the current map name matches, otherwise 0"),
    ),
    "sora.map.get_frame_count": cmd(
        "获取当前场景运行时间折算后的总帧数（按 30 FPS 向下取整）。",
        "Get the current scene elapsed time converted to integer frames at 30 FPS.",
        r=("当前场景累计帧数（30 FPS 基准）", "Elapsed scene frame count (30 FPS basis)"),
    ),
    "sora.map.get_frame_duration_time": cmd(
        "计算当前场景时间与给定过去帧时刻之间的时间差（秒）。",
        "Compute the elapsed time in seconds since a previous scene frame count (30 FPS basis).",
        {"frames": ("起始参考帧数（30 FPS 基准）", "Reference frame count (30 FPS basis)")},
        r=("从参考帧到当前时刻经过的秒数", "Elapsed seconds since the reference frame"),
    ),
    "sora.map.obj_check_asset_name": cmd(
        "检查指定地图物体当前使用的模型资源路径是否与目标路径一致。",
        "Check whether a field map object uses the specified model asset path.",
        {
            "name": _OBJ_NAME,
            "model": ("待比对的模型资源路径", "Model asset path to compare"),
        },
        r=("模型路径匹配时返回 true", "True if the map object's model path matches"),
    ),
    "sora.map.play_obj_anime": cmd(
        "通过脚本动画函数播放指定地图物体的预设动画，并记录物体状态变更。",
        "Play a scripted animation function on a map object and record the state change.",
        {
            "object_name": _OBJ_NAME,
            "anim_name": ("地图物体动画脚本函数名", "Map object animation function name"),
        },
        v=(
            "可选参数 `[a0[, a1[, flags]]]`：依次传入地图物体动画脚本函数；省略的项沿用脚本函数默认值",
            "Optional `[a0[, a1[, flags]]]` forwarded to the map object animation function; omitted arguments use declared defaults",
        ),
    ),
    "sora.map.obj_play_animeclip": cmd(
        "在指定地图物体的动画控制器上播放骨骼动画片段，并记录物体状态。",
        "Play a skeletal animation clip on a map object's animation controller.",
        {
            "name": _OBJ_NAME,
            "anim_name": ("动画片段名", "Animation clip name"),
            "fade_time": ("淡入混合时长（秒）", "Cross-fade blend duration in seconds"),
            "flags": ("播放循环与选项标志位", "Playback loop and option flags"),
            "layer": _LAYER,
        },
    ),
    "sora.map.obj_wait_animeclip": cmd(
        "挂起当前线程，直到指定地图物体该层的动画播放停止。",
        "Wait until a map object's animation layer finishes playing.",
        {
            "name": _OBJ_NAME,
            "layer": _LAYER,
        },
    ),
    "sora.map.obj_wait_animeclip_loop": cmd(
        "挂起当前线程，直到指定地图物体该层的循环动画完成一次周期。",
        "Wait until a looping animation on a map object completes one loop cycle.",
        {
            "name": _OBJ_NAME,
            "layer": _LAYER,
        },
    ),
    "sora.map.obj_set_alpha": cmd(
        "平滑调整指定地图物体的不透明度，并记录状态变更。",
        "Interpolate the opacity of a map object and record the operation.",
        {
            "name": _OBJ_NAME,
            "alpha": ("目标不透明度（0.0 全透明，1.0 不透明）", "Target opacity (0.0 = invisible, 1.0 = opaque)"),
            "duration": _DUR,
            "curve": _CURVE,
        },
    ),
    "sora.map.npc_arrange": cmd(
        "按当前标志位与进度条件重新刷新并摆放地图上的全部 NPC。",
        "Re-evaluate conditions and rearrange all NPCs on the current map.",
    ),
    "sora.map.mons_arrange": cmd(
        "重新刷新地图上所有魔兽刷新区域的敌怪配置。",
        "Refresh all field monster spawn areas on the current map.",
    ),
    "sora.map.obj_set_flag": cmd(
        "为指定地图物体置位物体状态标志位（如隐藏、禁用碰撞等）并记录变更。",
        "Set state flag bits on a map object (e.g. visibility, collision) and record the change.",
        {
            "name": _OBJ_NAME,
            "flags": ("要置位的地图物体标志位掩码", "Map object flag bitmask to set"),
        },
    ),
    "sora.map.obj_reset_flag": cmd(
        "清除指定地图物体的状态标志位并记录变更。",
        "Clear state flag bits on a map object and record the change.",
        {
            "name": _OBJ_NAME,
            "flags": ("要清除的地图物体标志位掩码", "Map object flag bitmask to clear"),
        },
    ),
    "sora.map.obj_set_pos": cmd(
        "立即移动指定地图物体到新的世界坐标并记录变更。",
        "Set the world-space position of a map object and record the change.",
        {
            "name": _OBJ_NAME,
            "x": ("世界坐标 X", "World X coordinate"),
            "y": ("世界坐标 Y", "World Y coordinate"),
            "z": ("世界坐标 Z", "World Z coordinate"),
        },
    ),
    "sora.map.obj_set_rot": cmd(
        "立即设置指定地图物体的三轴欧拉旋转角（度）并记录变更。",
        "Set the Euler rotation (in degrees) of a map object and record the change.",
        {
            "name": _OBJ_NAME,
            "x": ("绕 X 轴旋转角（度）", "X rotation angle in degrees"),
            "y": ("绕 Y 轴旋转角（度）", "Y rotation angle in degrees"),
            "z": ("绕 Z 轴旋转角（度）", "Z rotation angle in degrees"),
        },
    ),
    "sora.map.set_place_check_mode": cmd(
        "设置地图区域地点判定的参考对象模式。",
        "Set which reference target is used for current-place zone detection.",
        {
            "mode": ("地点判定模式（如 0 玩家、1 相机、2 指定角色）", "Place detection mode (e.g. 0 = player, 1 = camera, 2 = specific character)"),
            "chara_id": ("当 mode 为 2 时作为判定基准的角色 ID", "Reference character ID when mode is 2"),
        },
    ),
    "sora.map.obj_tbox_get": cmd(
        "触发开启指定宝箱并获取宝箱内奖励道具（含弹窗等待流程）。",
        "Open a treasure chest and grant its contents (blocks until reward flow finishes).",
        {"object_name": ("宝箱物体名称（空字符串使用玩家当前交互对象）", "Treasure chest object name (empty = player's active target)")},
    ),
    "sora.map.group_reset_noload": cmd(
        "请求将地图场景树中指定名称的节点分组设为显示（加载）状态。",
        "Request showing (loading) a named scene-tree group in the field map.",
        {"name": ("地图场景分组名称", "Map scene group name")},
    ),
    "sora.map.group_set_noload": cmd(
        "请求将地图场景树中指定名称的节点分组设为隐藏（不加载）状态。",
        "Request hiding (skipping load of) a named scene-tree group in the field map.",
        {"name": ("地图场景分组名称", "Map scene group name")},
    ),
    "sora.map.apply_noload_groups": cmd(
        "立即提交并等待全部地图场景分组的显隐/加载切换请求生效。",
        "Apply all pending map group show/hide requests and wait until complete.",
    ),
    "sora.map.set_heal_obj": cmd(
        "配置地图回复装置的可用状态与关联标志位，并重建其交互注视点。",
        "Configure a field recovery/healing device's state and flags, refreshing its interaction point.",
        {
            "object_name": _OBJ_NAME,
            "heal_mode": ("回复装置工作状态或种类参数", "Healing device mode / state parameter"),
            "param_a": ("关联状态标志位参数", "Associated flag parameter"),
            "param_b": ("附加行为选项参数", "Additional option parameter"),
        },
    ),
    "sora.map.set_particle_fog_enable": cmd(
        "开启或关闭地图中指定名称的 Particle Fog 渲染。",
        "Enable or disable a named particle-fog emitter in the field map.",
        {
            "name": ("Particle Fog 物体名称", "Particle fog object name"),
            "enabled": ("启用开关（非 0 开启，0 关闭）", "Enable switch (non-zero = on, 0 = off)"),
        },
    ),
    "sora.map.set_particle_fog_alpha": cmd(
        "平滑调整地图中指定 Particle Fog 的不透明度。",
        "Interpolate the opacity of a named particle-fog object in the field map.",
        {
            "name": ("Particle Fog 物体名称", "Particle fog object name"),
            "alpha": ("目标不透明度（0.0~1.0）", "Target opacity (0.0 to 1.0)"),
            "duration": _DUR,
            "curve": _CURVE,
        },
    ),
    "sora.map.set_shadow_color": cmd(
        "平滑覆盖地图环境的阴影/环境附加色（RGB）。",
        "Interpolate the field environment's shadow/ambient color override (RGB).",
        {
            "red": ("红色分量", "Red component"),
            "green": ("绿色分量", "Green component"),
            "blue": ("蓝色分量", "Blue component"),
            "duration": _DUR,
            "curve": _CURVE,
        },
    ),
    "sora.map.set_fog_param": cmd(
        "平滑覆盖当前地图的距离雾与高度雾参数。",
        "Interpolate distance and height fog parameters for the current field map.",
        {
            "red": ("雾颜色红色分量", "Fog color red component"),
            "green": ("雾颜色绿色分量", "Fog color green component"),
            "blue": ("雾颜色蓝色分量", "Fog color blue component"),
            "near_distance": ("雾效起始距离", "Fog near start distance"),
            "far_distance": ("雾效最浓结束距离", "Fog far end distance"),
            "intensity": ("雾效最大浓度（0.0~1.0）", "Maximum fog intensity (0.0 to 1.0)"),
            "height_min": ("高度雾起始高度下限", "Height fog lower Y bound"),
            "height_max": ("高度雾衰减高度上限", "Height fog upper Y bound"),
            "duration": _DUR,
            "curve": _CURVE,
        },
    ),
    "sora.map.reset_fog_param": cmd(
        "将地图雾效参数平滑恢复为当前环境预设的默认值。",
        "Smoothly reset map fog parameters back to the environment preset default.",
        {
            "duration": _DUR,
            "curve": _CURVE,
        },
    ),
    "sora.map.set_atmosphere_param": cmd(
        "平滑覆盖地图大气散射/远景空气透视的起止距离与强度。",
        "Interpolate the map's atmospheric haze start distance, end distance, and intensity.",
        {
            "fade_start": ("大气淡出起始距离", "Atmosphere fade start distance"),
            "fade_end": ("大气淡出结束距离", "Atmosphere fade end distance"),
            "intensity": ("大气散射强度", "Atmosphere intensity"),
            "duration": _DUR,
            "curve": _CURVE,
            "unused_flag": ("保留未使用参数", "Unused reserved parameter"),
        },
    ),
    "sora.map.obj_set_door_state": cmd(
        "直接切换地图门类物体的开关状态（0 关闭待机、1 正向打开、2 反向打开）。",
        "Set the state of a field door object (0 = closed idle, 1 = open side 1, 2 = open side 2).",
        {
            "name": _OBJ_NAME,
            "mode": ("门状态模式（0 关闭、1 打开方向 1、2 打开方向 2）", "Door state mode (0 = closed, 1 = open 1, 2 = open 2)"),
        },
    ),
    "sora.map.set_minimap_node_enable": cmd(
        "控制指定地点小地图上某个独立图层部件的显示或隐藏。",
        "Show or hide a specific UI part on the minimap of a place ID.",
        {
            "key": ("地点 ID", "Place ID"),
            "node_name": ("小地图部件节点编号", "Minimap part node index"),
            "visible": ("显示开关（非 0 显示，0 隐藏）", "Visibility switch (non-zero = show, 0 = hide)"),
        },
    ),
    "sora.map.open_minimap_node": cmd(
        "在存档中标记指定地点的小地图探索节点为已解锁，并显示对应区域。",
        "Mark a minimap exploration node as unlocked in save data and reveal its map part.",
        {
            "key": ("地点 ID", "Place ID"),
            "node_name": ("小地图探索节点编号", "Minimap node index"),
        },
    ),
    "sora.map.is_minimap_node_open": cmd(
        "查询指定地点的小地图探索节点是否已在存档中解锁。",
        "Check whether a minimap exploration node is marked unlocked in save data.",
        {
            "key": ("地点 ID", "Place ID"),
            "node_name": ("小地图探索节点编号", "Minimap node index"),
        },
        r=("节点已解锁返回 1，否则返回 0", "1 if the minimap node is unlocked, otherwise 0"),
    ),
    "sora.map.set_lookpoint_enable": cmd(
        "启用或隐藏指定名称的地图 LookPoint 调查点并更新碰撞体。",
        "Enable or disable a named field interaction look-point and update its collider.",
        {
            "name": ("LookPoint 名称", "Look-point name"),
            "enabled": ("启用开关（非 0 可调查，0 隐藏禁用）", "Enable switch (non-zero = active, 0 = hidden)"),
        },
    ),
    "sora.map.obj_play_effect": cmd(
        "在指定地图物体上播放特效实例并记录操作。",
        "Play a VFX instance on a map object and record the operation.",
        {
            "name": _OBJ_NAME,
            "slot": ("特效资源槽位编号", "Effect asset slot ID"),
            "id": ("播放后的特效实例编号", "Effect instance ID"),
            "flags": ("特效播放选项标志位", "Effect playback flags"),
            "start_time": ("起始播放时间偏移（秒）", "Playback start time offset in seconds"),
        },
    ),
    "sora.map.obj_stop_effect": cmd(
        "停止指定地图物体上正在播放的特效实例。",
        "Stop a playing VFX instance on a map object.",
        {
            "name": _OBJ_NAME,
            "id": ("要停止的特效实例编号", "Effect instance ID to stop"),
            "mode": ("停止方式（0 平滑自然结束，非 0 立即销毁等）", "Stop mode (0 = graceful stop, non-zero = immediate/kill)"),
        },
    ),
    "sora.map.obj_attach_effect": cmd(
        "将特效挂接到指定地图物体的模型节点上并设置局部变换。",
        "Attach a VFX instance to a map object node with local transform offsets.",
        {
            "object_name": _OBJ_NAME,
            "effect_id": ("特效实例编号", "Effect instance ID"),
            "offset_x": ("局部平移偏移 X", "Local position offset X"),
            "offset_y": ("局部平移偏移 Y", "Local position offset Y"),
            "offset_z": ("局部平移偏移 Z", "Local position offset Z"),
            "rot_x": ("局部旋转角 X（度）", "Local rotation X in degrees"),
            "rot_y": ("局部旋转角 Y（度）", "Local rotation Y in degrees"),
            "rot_z": ("局部旋转角 Z（度）", "Local rotation Z in degrees"),
            "scale_x": ("局部缩放 X", "Local scale X"),
            "scale_y": ("局部缩放 Y", "Local scale Y"),
            "scale_z": ("局部缩放 Z", "Local scale Z"),
            "node_name": ("地图物体上的挂接节点名（空串使用根节点）", "Node name on the map object (empty = root)"),
            "flags": ("挂接变换标志位", "Attachment transform flags"),
        },
    ),
    "sora.map.effect_set_enable": cmd(
        "启用或停用地图中预先摆放的静态环境特效物体。",
        "Enable or disable a pre-placed field VFX object by name.",
        {
            "name": ("地图特效物体名称", "Map VFX object name"),
            "enabled": ("启用开关（非 0 开启，0 停用）", "Enable switch (non-zero = on, 0 = off)"),
        },
    ),
    "sora.map.wait_delay_load": cmd(
        "挂起当前线程，直到地图场景的延迟流式资源全部加载完成。",
        "Wait until all deferred/lazy field map assets finish loading.",
        {
            "unused_0": ("保留未使用参数 1", "Unused reserved parameter 1"),
            "unused_1": ("保留未使用参数 2", "Unused reserved parameter 2"),
        },
    ),
    "sora.map.set_entry_name_disable": cmd(
        "控制指定地图出入口事件盒是否在小地图上隐藏入口地名标签。",
        "Show or hide the destination name label on the minimap for a map entry box.",
        {
            "name": ("地图出入口事件盒名称", "Map entry event box name"),
            "enabled": ("隐藏开关（非 0 隐藏标签，0 正常显示）", "Hide label switch (non-zero = hide, 0 = show)"),
        },
    ),
    "sora.map.obj_set_animeclip_frame": cmd(
        "将指定地图物体动画层的播放进度跳转到指定帧（30 FPS 基准）。",
        "Seek a map object's animation layer to a specific frame (30 FPS basis).",
        {
            "name": _OBJ_NAME,
            "frame": ("目标帧位置（30 FPS 基准）", "Target frame number (30 FPS basis)"),
            "layer": _LAYER,
        },
    ),
    "sora.map.load_script": cmd(
        "向当前地图动态追加加载一份附加地图脚本程序。",
        "Load and register an additional script module into the current field map.",
        {"script_name": ("附加地图脚本名", "Additional map script name")},
    ),
    "sora.map.setup_break_object": cmd(
        "按配置表重新初始化地图上的全部可破坏物体（如木箱、结晶柱）。",
        "Re-initialize all destructible field objects from the break-object table.",
    ),
    "sora.map.setup_fishing_spots": cmd(
        "刷新并初始化当前地图上的全部钓鱼点状态。",
        "Initialize and refresh all fishing spots on the current field map.",
    ),
    "sora.map.obj_get_animeclip_frame_length": cmd(
        "获取指定地图物体该层当前动画的总帧数（30 FPS 基准）。",
        "Get the total frame length of a map object's animation layer (30 FPS basis).",
        {
            "name": _OBJ_NAME,
            "layer": _LAYER,
        },
        r=("动画总帧数（无动画控制器时返回 0.0）", "Total clip length in frames (0.0 if none)"),
    ),
    "sora.map.exec_warp": cmd(
        "将玩家角色传送并摆放到当前地图入口对应的初始位置与朝向。",
        "Place the player character at the active map entry spawn position and orientation.",
    ),
    "sora.map.obj_set_animeclip_speed": cmd(
        "设置指定地图物体该层动画的播放速度倍率。",
        "Set the playback speed multiplier for a map object's animation layer.",
        {
            "name": _OBJ_NAME,
            "speed": ("动画播放倍率（1.0 为原速）", "Playback speed multiplier (1.0 = normal)"),
            "layer": _LAYER,
        },
    ),
    "sora.map.clear_object_operation_records": cmd(
        "清空脚本记录的地图物体状态操作历史（防止切场景或重置时重放旧改动）。",
        "Clear recorded script state-change operations for field map objects.",
    ),
    "sora.map.get_event_box_index": cmd(
        "按名称查找地图事件盒对应的索引号（名称为空时匹配当前脚本函数名）。",
        "Look up a map event box index by name (empty string uses the current function name).",
        {"name": ("事件盒名称（空字符串使用当前函数名）", "Event box name (empty uses current function name)")},
        r=("事件盒索引（未找到时返回 -1）", "Event box index (-1 if not found)"),
    ),
    "sora.map.add_wind_field": cmd(
        "以指定角色（或战斗目标）的位置和朝向为基准，在地图中添加一个局部动态风场源。",
        "Spawn a localized dynamic wind field anchored to a character's position and orientation.",
        {
            "target": _TID,
            "type": ("风场形态类型（如径向爆发、定向吹拂、涡旋等）", "Wind field shape type (radial, directional, vortex, etc.)"),
            "offset_x": ("相对目标的局部偏移 X", "Target-local offset X"),
            "offset_y": ("相对目标的局部偏移 Y", "Target-local offset Y"),
            "offset_z": ("相对目标的局部偏移 Z", "Target-local offset Z"),
            "radius": ("风场有效作用半径", "Effective wind radius"),
            "falloff": ("距离衰减指数", "Distance falloff exponent"),
            "strength": ("风力峰值强度", "Peak wind strength"),
            "frequency": ("风力脉动频率", "Gust oscillation frequency"),
            "speed": ("风波传播速度", "Wave propagation speed"),
            "lift": ("垂直抬升风分量", "Vertical lift component"),
            "fade_in": ("风力淡入时长（秒）", "Fade-in duration in seconds"),
            "sustain": ("风力维持时长（秒）", "Sustain duration in seconds"),
            "fade_out": ("风力淡出时长（秒）", "Fade-out duration in seconds"),
            "flags": ("风场行为标志位", "Wind field behavior flags"),
        },
    ),
    "sora.map.clear_wind_field": cmd(
        "淡出并清除指定分组或全部动态风场源。",
        "Fade out and remove active dynamic wind fields.",
        {
            "group": ("风场分组或过滤编号", "Wind field group / filter ID"),
            "duration": ("风力淡出时长（秒）", "Fade-out duration in seconds"),
        },
    ),
    "sora.map.set_rain_count_scale": cmd(
        "调整地图降雨粒子数量倍率（传负值则恢复环境默认雨量）。",
        "Set the rainfall particle density multiplier (negative restores environment default).",
        {
            "scale": ("雨量密度倍率（负值恢复默认）", "Rain density scale (negative restores default)"),
            "unused_duration": ("保留未使用过渡时长参数", "Unused transition duration parameter"),
            "unused_curve": ("保留未使用曲线参数", "Unused easing curve parameter"),
        },
    ),
    "sora.map.get_place_flag": cmd(
        "查询地点表中指定地点 ID 对应的属性标志位。",
        "Get the attribute flag bits defined for a place ID in the place table.",
        {"id": ("地点 ID", "Place ID")},
        r=("地点属性标志位（未找到时返回 0）", "Place attribute flags (0 if not found)"),
    ),
    "sora.map.obj_tbox_open": cmd(
        "将指定宝箱物体切换为打开外观状态（不触发领奖弹窗）。",
        "Visually open a treasure chest object without triggering the reward prompt.",
        {"object_name": ("宝箱物体名称（空字符串使用玩家当前交互对象）", "Treasure chest object name (empty = player's active target)")},
    ),
    "sora.map.obj_tbox_close": cmd(
        "将指定宝箱物体切换为关闭外观状态。",
        "Visually close a treasure chest object.",
        {"object_name": ("宝箱物体名称（空字符串使用玩家当前交互对象）", "Treasure chest object name (empty = player's active target)")},
    ),
    "sora.map.obj_get_pos": cmd(
        "获取指定地图物体的世界坐标，并通过输出参数写回。",
        "Read a map object's world-space position into output references.",
        {
            "object_name": _OBJ_NAME,
            "out_x": ("输出世界坐标 X", "Output world X coordinate"),
            "out_y": ("输出世界坐标 Y", "Output world Y coordinate"),
            "out_z": ("输出世界坐标 Z", "Output world Z coordinate"),
        },
    ),
    "sora.map.obj_get_rot": cmd(
        "获取指定地图物体的水平偏航角（度）。",
        "Get the horizontal yaw angle (in degrees) of a map object.",
        {"name": _OBJ_NAME},
        r=("地图物体水平偏航角（度）", "Map object yaw angle in degrees"),
    ),
    "sora.map.set_dynamic_light_intensity": cmd(
        "平滑调整地图中指定动态点光源/聚光灯的亮度倍率。",
        "Interpolate the intensity multiplier of a named dynamic light in the field map.",
        {
            "name": ("地图动态光源名称", "Field dynamic light name"),
            "value": ("目标亮度倍率（1.0 为原亮度，0.0 熄灭）", "Target intensity multiplier (1.0 = normal, 0.0 = off)"),
            "duration": _DUR,
            "curve": _CURVE,
        },
    ),
    "sora.map.wait_shadowmap_render": cmd(
        "挂起当前线程，直到地图 ShadowMap 前三层分割的渲染进度达到下限。",
        "Wait until the first three cascades of the map shadow map reach the given build progress thresholds.",
        {
            "progress_a": ("阴影分割 0 的最低完成进度（0.0~1.0）", "Minimum progress threshold for shadow cascade 0 (0.0 to 1.0)"),
            "progress_b": ("阴影分割 1 的最低完成进度（0.0~1.0）", "Minimum progress threshold for shadow cascade 1 (0.0 to 1.0)"),
            "progress_c": ("阴影分割 2 的最低完成进度（0.0~1.0）", "Minimum progress threshold for shadow cascade 2 (0.0 to 1.0)"),
        },
    ),
    "sora.map.field_item_arrange": cmd(
        "重新刷新地图上所有可拾取道具光点的显示与状态。",
        "Refresh all collectible field item pickups on the current map.",
    ),
    "sora.map.obj_door_open_if_chr_overlap": cmd(
        "若指定角色当前正与某扇门重叠加压，则自动将该门置为打开状态以避免卡模。",
        "Open a field door automatically if the specified character overlaps with it.",
        {
            "name": _OBJ_NAME,
            "chara_id": _CID,
        },
    ),

    # =========================================================================
    # Group 12: sora.party (19 commands)
    # =========================================================================
    "sora.party.clear": cmd(
        "清空指定队伍的全部成员并恢复默认人数上限。",
        "Clear all members from a party and restore its default member limit.",
        {"party_index": _PARTY_IDX},
    ),
    "sora.party.join": cmd(
        "将指定角色加入队伍编成（可附带锁定参战、同行者等成员标志）。",
        "Add a character to a party with optional member flags.",
        {
            "chara_id": ("要加入队伍的角色 ID", "Character ID to add"),
            "party_index": _PARTY_IDX,
            "flags": ("队伍成员属性标志位（如不可离队、同行者、固定参战等）", "Party member attribute flags (e.g. locked, guest, forced)"),
        },
    ),
    "sora.party.separate": cmd(
        "将指定角色从队伍编成中移出，并在需要时自动重选队长。",
        "Remove a character from a party and reassign the leader if necessary.",
        {
            "chara_id": ("要移出的角色 ID", "Character ID to remove"),
            "party_index": _PARTY_IDX,
        },
    ),
    "sora.party.set_leader": cmd(
        "将指定角色设为队伍的当前领队（地图操作角色）。",
        "Set the specified character as the party leader (field controlled character).",
        {
            "chara_id": ("要设为队长的角色 ID", "Character ID to promote to leader"),
            "party_index": _PARTY_IDX,
        },
    ),
    "sora.party.change": cmd(
        "切换当前处于活动状态的队伍编成槽位（用于多路分队剧情）。",
        "Switch the active party slot (used in split-party story segments).",
        {"index": ("目标队伍槽位编号（0~3）", "Target party slot index (0-3)")},
    ),
    "sora.party.is_join": cmd(
        "检查指定角色当前是否在目标队伍的编成名单中。",
        "Check whether a character is currently a member of the specified party.",
        {
            "chara_id": ("待检查的角色 ID", "Character ID to check"),
            "party_index": _PARTY_IDX,
        },
        r=("角色在队伍中时返回 true", "True if the character is in the party"),
    ),
    "sora.party.apply_charas": cmd(
        "按当前队伍编成重建并刷新地图中的队伍角色实体与战斗界面头像。",
        "Rebuild field party character actors and battle HUD rosters from the current party lineup.",
        {"mode": ("重建方式标志（含立即标志时同步刷新，否则通过地图状态异步重建并等待）", "Rebuild mode flags (immediate vs. async field state apply)"),
        },
    ),
    "sora.party.get_chrid": cmd(
        "按队列顺位索引查询队伍成员的角色 ID（越界时返回 65535）。",
        "Get the character ID at a given party slot index (returns 65535 if empty/out of range).",
        {
            "member_index": ("成员顺位索引（0 起）", "Member slot index (0-based)"),
            "party_index": _PARTY_IDX,
        },
        r=("对应位置成员的角色 ID（无成员时返回 65535）", "Character ID at that slot, or 65535 if none"),
    ),
    "sora.party.get_chr_count": cmd(
        "获取指定队伍当前的成员总人数。",
        "Get the total number of members in the specified party.",
        {"party_index": _PARTY_IDX},
        r=("队伍当前成员人数", "Number of members in the party"),
    ),
    "sora.party.get_chr_index": cmd(
        "查找指定角色在队伍编成中的顺位索引（不在队中时返回 -1）。",
        "Find a character's 0-based index in the specified party (-1 if not present).",
        {
            "chara_id": ("要查找的角色 ID", "Character ID to find"),
            "party_index": _PARTY_IDX,
        },
        r=("成员顺位索引（不在队伍中返回 -1）", "0-based member index, or -1 if not found"),
    ),
    "sora.party.is_attacker": cmd(
        "检查指定角色当前是否位于前排参战阵容（而非后备席位）。",
        "Check whether a character is currently in the front-line battle lineup.",
        {
            "chara_id": ("待检查的角色 ID", "Character ID to check"),
            "party_index": _PARTY_IDX,
        },
        r=("处于前排参战阵容时返回 true", "True if the character is in the front-line battle party"),
    ),
    "sora.party.is_leader": cmd(
        "检查指定角色是否为指定队伍的当前队长。",
        "Check whether a character is the current leader of the specified party.",
        {
            "chara_id": ("待检查的角色 ID", "Character ID to check"),
            "party_index": _PARTY_IDX,
        },
        r=("是当前队长时返回 true", "True if the character is the party leader"),
    ),
    "sora.party.insert": cmd(
        "将角色插入或移动到队伍编成的指定顺位位置。",
        "Insert or move a character to a specific index in the party lineup.",
        {
            "chara_id": ("目标角色 ID", "Character ID to insert or move"),
            "position": ("目标顺位索引（0 起）", "Target lineup position (0-based)"),
            "party_index": _PARTY_IDX,
            "flags": ("成员属性标志位", "Party member attribute flags"),
        },
    ),
    "sora.party.set_no_playable": cmd(
        "设置队伍成员是否处于不可操作/隐藏（仅随行或暂离界面）状态。",
        "Mark a party member as non-playable / hidden in party control.",
        {
            "chara_id": ("目标角色 ID", "Target character ID"),
            "hidden": ("不可操作开关（非 0 设为不可操作，0 恢复可操作）", "Non-playable switch (non-zero = non-playable, 0 = playable)"),
            "party_index": _PARTY_IDX,
        },
    ),
    "sora.party.check_flag": cmd(
        "按位掩码检测指定队伍成员的属性标志位。",
        "Test a party member's attribute flags against a bitmask.",
        {
            "chara_id": ("目标角色 ID", "Target character ID"),
            "flag_mask": ("要检测的成员属性标志位掩码", "Member flag bitmask to test"),
            "party_index": _PARTY_IDX,
        },
        r=("按位与结果（非 0 表示对应标志已置位）", "Bitwise AND result (non-zero if any masked bit is set)"),
    ),
    "sora.party.apply_party_out_gf": cmd(
        "根据当前队伍编成同步更新各角色的离队状态全局标志位。",
        "Synchronize global character absence flags based on the specified party's current membership.",
        {"party_index": _PARTY_IDX},
    ),
    "sora.party.sort": cmd(
        "按系统预设的角色排序规则重新整理指定队伍的成员顺序。",
        "Sort the specified party's members according to the canonical character order.",
        {"party_index": _PARTY_IDX},
    ),
    "sora.party.copy": cmd(
        "将源队伍的完整编成复制覆盖到目标队伍槽位中。",
        "Copy the entire lineup from a source party slot into a target party slot.",
        {
            "target_party": ("接收复制的目标队伍编号", "Destination party slot index"),
            "source_party": ("作为来源的源队伍编号", "Source party slot index"),
        },
    ),

    # =========================================================================
    # Group 14: sora.effect (30 commands)
    # =========================================================================
    "sora.effect.load": cmd(
        "将指定特效资源异步加载到角色或地图的特效资源槽位中。",
        "Load a VFX asset into a character or field effect slot.",
        {
            "owner": _EFF_OWNER,
            "id": ("目标特效资源槽位编号", "Effect resource slot ID"),
            "name": ("特效资源名称", "VFX asset name"),
            "mode": ("槽位占用处理模式（0 常规、1 强制覆盖、2 等待空闲）", "Slot conflict mode (0 = normal, 1 = force replace, 2 = wait until free)"),
        },
    ),
    "sora.effect.release": cmd(
        "停止并释放指定特效资源槽位中加载的特效资源。",
        "Stop and release a loaded VFX resource slot.",
        {
            "owner": _EFF_OWNER,
            "id": ("要释放的特效资源槽位编号", "Effect resource slot ID to release"),
            "mode": ("释放与停止选项模式", "Release / stop mode"),
        },
    ),
    "sora.effect.play": cmd(
        "从已加载的特效资源槽位生成一个特效播放实例。",
        "Spawn and play a VFX instance from a loaded effect slot.",
        {
            "owner": _EFF_OWNER,
            "slot": ("已加载的特效资源槽位编号", "Loaded effect resource slot ID"),
            "id": ("分配给该播放实例的实例编号", "Effect instance ID to assign"),
            "flags": ("播放选项标志位（如循环、跟随缩放等）", "Playback option flags"),
            "start_time": ("起始时间偏移（秒，0 从头播放）", "Start time offset in seconds (0 = beginning)"),
            "layer": ("渲染图层编号（-1 自动沿用角色离屏视图或主场景层）", "Render layer index (-1 = auto from owner)"),
        },
    ),
    "sora.effect.stop": cmd(
        "停止正在播放的特效实例（支持延迟触发与平滑收尾/立即销毁）。",
        "Stop a playing VFX instance immediately or after an optional delay.",
        {
            "owner": _EFF_OWNER,
            "id": ("要停止的特效实例编号", "Effect instance ID to stop"),
            "mode": ("停止模式（0 停止发射自然淡出，非 0 立即清除等）", "Stop mode (0 = stop emission naturally, non-zero = immediate kill)"),
            "delay": ("停止前的延迟时间（秒，0 为立即）", "Delay before stopping in seconds (0 = immediate)"),
        },
    ),
    "sora.effect.set_transform": cmd(
        "直接设置特效实例在世界空间中的位置、欧拉旋转（度）与缩放。",
        "Set the world-space position, Euler rotation (degrees), and scale of a VFX instance.",
        {
            "owner_id": _EFF_OWNER,
            "effect_id": ("特效实例编号", "Effect instance ID"),
            "x": ("世界坐标 X", "World X coordinate"),
            "y": ("世界坐标 Y", "World Y coordinate"),
            "z": ("世界坐标 Z", "World Z coordinate"),
            "rot_x": ("世界旋转 X（度）", "World rotation X in degrees"),
            "rot_y": ("世界旋转 Y（度）", "World rotation Y in degrees"),
            "rot_z": ("世界旋转 Z（度）", "World rotation Z in degrees"),
            "scale_x": ("缩放 X", "Scale X"),
            "scale_y": ("缩放 Y", "Scale Y"),
            "scale_z": ("缩放 Z", "Scale Z"),
        },
    ),
    "sora.effect.set_transform_chr": cmd(
        "以指定角色（或其骨骼节点）当前姿态为基准放置特效（一次性对齐，不持续跟随）。",
        "Position a VFX instance relative to a character (or bone node) without ongoing follow.",
        {
            "owner_id": _EFF_OWNER,
            "effect_id": ("特效实例编号", "Effect instance ID"),
            "target_id": _TID,
            "offset_x": ("相对目标的偏移 X", "Offset X relative to target"),
            "offset_y": ("相对目标的偏移 Y", "Offset Y relative to target"),
            "offset_z": ("相对目标的偏移 Z", "Offset Z relative to target"),
            "rot_x": ("相对旋转 X（度）", "Relative rotation X in degrees"),
            "rot_y": ("相对旋转 Y（度）", "Relative rotation Y in degrees"),
            "rot_z": ("相对旋转 Z（度）", "Relative rotation Z in degrees"),
            "scale_x": ("缩放 X", "Scale X"),
            "scale_y": ("缩放 Y", "Scale Y"),
            "scale_z": ("缩放 Z", "Scale Z"),
            "node_name": ("目标角色上的骨骼节点名（空串使用角色原点）", "Bone node name on target (empty = actor origin)"),
            "flags": ("继承目标旋转/缩放的变换标志位", "Transform inheritance flags"),
        },
    ),
    "sora.effect.set_transform_equip": cmd(
        "以指定角色附加物（如武器）的当前姿态为基准放置特效（一次性对齐）。",
        "Position a VFX instance relative to a character's attachment/weapon without ongoing follow.",
        {
            "owner_id": _EFF_OWNER,
            "effect_id": ("特效实例编号", "Effect instance ID"),
            "target_id": _TID,
            "attach_id": ("角色附加物槽位编号", "Character attachment slot ID"),
            "offset_x": ("相对附加物的偏移 X", "Offset X"),
            "offset_y": ("相对附加物的偏移 Y", "Offset Y"),
            "offset_z": ("相对附加物的偏移 Z", "Offset Z"),
            "rot_x": ("相对旋转 X（度）", "Relative rotation X in degrees"),
            "rot_y": ("相对旋转 Y（度）", "Relative rotation Y in degrees"),
            "rot_z": ("相对旋转 Z（度）", "Relative rotation Z in degrees"),
            "scale_x": ("缩放 X", "Scale X"),
            "scale_y": ("缩放 Y", "Scale Y"),
            "scale_z": ("缩放 Z", "Scale Z"),
            "node_name": ("附加物模型上的节点名（空串使用根节点）", "Node name on the attachment model (empty = root)"),
            "flags": ("继承旋转/缩放的变换标志位", "Transform inheritance flags"),
        },
    ),
    "sora.effect.attach_chr": cmd(
        "将特效持续绑定挂接到指定角色（或其骨骼节点）上随角色运动。",
        "Attach a VFX instance to continuously follow a character or one of its bone nodes.",
        {
            "owner_id": _EFF_OWNER,
            "effect_id": ("特效实例编号", "Effect instance ID"),
            "target_id": _TID,
            "offset_x": ("相对节点的偏移 X", "Local offset X"),
            "offset_y": ("相对节点的偏移 Y", "Local offset Y"),
            "offset_z": ("相对节点的偏移 Z", "Local offset Z"),
            "rot_x": ("相对旋转 X（度）", "Local rotation X in degrees"),
            "rot_y": ("相对旋转 Y（度）", "Local rotation Y in degrees"),
            "rot_z": ("相对旋转 Z（度）", "Local rotation Z in degrees"),
            "scale_x": ("缩放 X", "Scale X"),
            "scale_y": ("缩放 Y", "Scale Y"),
            "scale_z": ("缩放 Z", "Scale Z"),
            "node_name": ("目标角色上的骨骼节点名（空串使用角色根节点）", "Bone node name on target (empty = root)"),
            "flags": ("绑定继承选项标志位", "Attachment inheritance flags"),
        },
    ),
    "sora.effect.attach_equip": cmd(
        "将特效持续绑定挂接到指定角色附加物（如武器）的节点上随其运动。",
        "Attach a VFX instance to continuously follow a character's attachment/weapon node.",
        {
            "owner_id": _EFF_OWNER,
            "effect_id": ("特效实例编号", "Effect instance ID"),
            "target_id": _TID,
            "attach_id": ("角色附加物槽位编号", "Character attachment slot ID"),
            "offset_x": ("相对节点的偏移 X", "Local offset X"),
            "offset_y": ("相对节点的偏移 Y", "Local offset Y"),
            "offset_z": ("相对节点的偏移 Z", "Local offset Z"),
            "rot_x": ("相对旋转 X（度）", "Local rotation X in degrees"),
            "rot_y": ("相对旋转 Y（度）", "Local rotation Y in degrees"),
            "rot_z": ("相对旋转 Z（度）", "Local rotation Z in degrees"),
            "scale_x": ("缩放 X", "Scale X"),
            "scale_y": ("缩放 Y", "Scale Y"),
            "scale_z": ("缩放 Z", "Scale Z"),
            "node_name": ("附加物模型上的节点名（空串使用根节点）", "Node name on attachment (empty = root)"),
            "flags": ("绑定继承选项标志位", "Attachment inheritance flags"),
        },
    ),
    "sora.effect.attach_maya_scene_node": cmd(
        "将特效绑定到 Maya 过场动画场景的指定节点上随过场运动。",
        "Attach a VFX instance to follow a node inside a Maya cutscene scene player.",
        {
            "owner_id": _EFF_OWNER,
            "effect_id": ("特效实例编号", "Effect instance ID"),
            "node_name": ("Maya 场景中的目标节点名", "Target node name in the Maya scene"),
            "offset_x": ("局部偏移 X", "Local offset X"),
            "offset_y": ("局部偏移 Y", "Local offset Y"),
            "offset_z": ("局部偏移 Z", "Local offset Z"),
            "rot_x": ("局部旋转 X（度）", "Local rotation X in degrees"),
            "rot_y": ("局部旋转 Y（度）", "Local rotation Y in degrees"),
            "rot_z": ("局部旋转 Z（度）", "Local rotation Z in degrees"),
            "scale_x": ("缩放 X", "Scale X"),
            "scale_y": ("缩放 Y", "Scale Y"),
            "scale_z": ("缩放 Z", "Scale Z"),
            "flags": ("绑定继承选项标志位", "Attachment inheritance flags"),
            "player_index": ("Maya 场景播放器编号", "Maya scene player index"),
        },
    ),
    "sora.effect.set_transform_chr_close_collision": cmd(
        "从发起角色（或其武器节点）出发，将特效贴合放置到目标角色碰撞体表面的最近命中点。",
        "Snap a VFX instance onto the closest point on a target character's collider surface from a source character/weapon.",
        {
            "owner_id": ("发起侧角色 ID（同时作为特效所有者）", "Source character ID (also the effect owner)"),
            "effect_id": ("特效实例编号", "Effect instance ID"),
            "target_id": ("受击侧目标角色 ID", "Target character ID whose collider is snapped to"),
            "offset_x": ("发起侧参考点偏移 X", "Source reference offset X"),
            "offset_y": ("发起侧参考点偏移 Y", "Source reference offset Y"),
            "offset_z": ("发起侧参考点偏移 Z", "Source reference offset Z"),
            "rot_x": ("特效旋转 X（度）", "Effect rotation X in degrees"),
            "rot_y": ("特效旋转 Y（度）", "Effect rotation Y in degrees"),
            "rot_z": ("特效旋转 Z（度）", "Effect rotation Z in degrees"),
            "scale_x": ("缩放 X", "Scale X"),
            "scale_y": ("缩放 Y", "Scale Y"),
            "scale_z": ("缩放 Z", "Scale Z"),
            "node_name": ("发起侧参考骨骼节点名（空串使用根节点）", "Source reference bone node name (empty = root)"),
            "attach_id": ("发起侧参考附加物槽位编号（-1 表示直接用角色模型）", "Source attachment slot ID (-1 = use character model directly)"),
        },
    ),
    "sora.effect.set_transform_chr_sphere": cmd(
        "在两名角色的连线之间按指定距离定位特效，并可自动调整朝向对准目标。",
        "Place a VFX instance along the line between two characters at a specified offset and orientation.",
        {
            "chara_a_id": ("起始参考角色 A（同时作为特效所有者）", "Origin character A ID (also effect owner)"),
            "effect_id": ("特效实例编号", "Effect instance ID"),
            "chara_b_id": ("指向参考角色 B", "Target character B ID"),
            "offset_a_x": ("角色 A 端参考点偏移 X", "Character A reference offset X"),
            "offset_a_y": ("角色 A 端参考点偏移 Y", "Character A reference offset Y"),
            "offset_a_z": ("角色 A 端参考点偏移 Z", "Character A reference offset Z"),
            "rot_x": ("附加旋转 X（度）", "Additional rotation X in degrees"),
            "rot_y": ("附加旋转 Y（度）", "Additional rotation Y in degrees"),
            "rot_z": ("附加旋转 Z（度）", "Additional rotation Z in degrees"),
            "scale_x": ("缩放 X", "Scale X"),
            "scale_y": ("缩放 Y", "Scale Y"),
            "scale_z": ("缩放 Z", "Scale Z"),
            "node_a_name": ("角色 A 端骨骼节点名（空串使用根节点）", "Bone node name on character A (empty = root)"),
            "attach_a_id": ("角色 A 端附加物槽位编号（-1 使用角色自身）", "Attachment slot ID on character A (-1 = character model)"),
            "offset_b_x": ("角色 B 端参考点偏移 X", "Character B reference offset X"),
            "offset_b_y": ("角色 B 端参考点偏移 Y", "Character B reference offset Y"),
            "offset_b_z": ("角色 B 端参考点偏移 Z", "Character B reference offset Z"),
            "distance": ("沿 A→B 连线偏移的距离或插值比例", "Distance or ratio along the line from A to B"),
            "node_b_name": ("角色 B 端骨骼节点名（空串使用根节点）", "Bone node name on character B (empty = root)"),
            "flags": ("定位与朝向对齐标志位", "Placement and orientation flags"),
        },
    ),
    "sora.effect.play_fattack": cmd(
        "播放带地图快捷战斗攻击判定信息的技能特效（附带命中与眩晕特效）。",
        "Play a field-action attack VFX carrying skill hit/stun metadata.",
        {
            "chara_id": _CID,
            "slot": ("特效资源槽位编号", "Effect resource slot ID"),
            "skill_id": ("关联攻击技能编号", "Associated attack skill ID"),
            "hit_effect_id": ("常规命中时触发的特效编号", "VFX ID triggered on normal hit"),
            "stun_effect_id": ("打出破防/眩晕时触发的特效编号", "VFX ID triggered on stun/break hit"),
            "name": ("附加节点或碰撞体标识名", "Associated node or collider name"),
            "effect_scale": ("命中判定与特效缩放倍率", "Effect and hitbox scale multiplier"),
            "x": ("偏移坐标 X", "Offset X"),
            "y": ("偏移坐标 Y", "Offset Y"),
            "z": ("偏移坐标 Z", "Offset Z"),
            "id": ("分配给该技能特效实例的编号", "Effect instance ID to assign"),
        },
    ),
    "sora.effect.move_to_chr_parabolic": cmd(
        "让特效沿抛物线轨迹飞向目标角色（或其骨骼节点/碰撞体最近点）。",
        "Launch a VFX instance along a parabolic arc toward a target character (or node/collider).",
        {
            "owner_id": _EFF_OWNER,
            "effect_id": ("特效实例编号", "Effect instance ID"),
            "target_id": _TID,
            "height": ("抛物线弧顶相对高度", "Parabolic arc apex height"),
            "gravity": ("重力加速度（必须大于 0）", "Gravity acceleration (must be > 0)"),
            "offset_x": ("目标落点偏移 X", "Target offset X"),
            "offset_y": ("目标落点偏移 Y", "Target offset Y"),
            "offset_z": ("目标落点偏移 Z", "Target offset Z"),
            "node_name": ("目标骨骼节点名（空串使用角色中心）", "Target bone node name (empty = actor center)"),
            "flags": ("轨迹选项标志位（如贴合碰撞体、锁定玩家接触物体等）", "Trajectory flags (e.g. snap to collider, target touched object)"),
        },
    ),
    "sora.effect.move_to_chr_homing": cmd(
        "让特效以可调转向速率制导追踪飞向目标角色（常用于魔法弹与远程战技）。",
        "Launch a VFX instance along a homing missile trajectory toward a target character.",
        {
            "owner_id": _EFF_OWNER,
            "effect_id": ("特效实例编号", "Effect instance ID"),
            "target_id": _TID,
            "speed": ("初始飞行速度", "Initial flight speed"),
            "acceleration": ("飞行加速度", "Flight acceleration"),
            "roll": ("初始发射滚转角（度）", "Initial launch roll angle in degrees"),
            "pitch": ("初始发射仰角（度）", "Initial launch pitch angle in degrees"),
            "turn_rate": ("追踪最大转向角速度（度/秒）", "Maximum homing turn rate in degrees/sec"),
            "delay": ("开始启用制导追踪的延迟时间（秒）", "Delay before homing steering activates in seconds"),
            "end_time": ("停止制导追踪的时间点（秒）", "Time to stop homing steering in seconds"),
            "offset_x": ("目标命中点偏移 X", "Target aim offset X"),
            "offset_y": ("目标命中点偏移 Y", "Target aim offset Y"),
            "offset_z": ("目标命中点偏移 Z", "Target aim offset Z"),
            "node_name": ("目标骨骼节点名（空串使用角色中心）", "Target bone node name (empty = actor center)"),
            "flags": ("制导选项标志位", "Homing behavior flags"),
        },
    ),
    "sora.effect.move_to_chr_revolve_homing": cmd(
        "让特效沿带弯曲偏转的曲线弧道在指定时长内飞抵目标角色。",
        "Move a VFX instance along a curved revolving arc to reach a target character in a fixed duration.",
        {
            "owner_id": _EFF_OWNER,
            "effect_id": ("特效实例编号", "Effect instance ID"),
            "target_id": _TID,
            "duration": ("全程飞行时长（秒）", "Total flight duration in seconds"),
            "euler_x": ("发射弧线俯仰偏角 X（度）", "Launch arc pitch angle X in degrees"),
            "euler_y": ("发射弧线水平偏角 Y（度）", "Launch arc yaw angle Y in degrees"),
            "roll": ("轨道滚转角（度）", "Trajectory roll angle in degrees"),
            "curve": _CURVE,
            "offset_x": ("目标命中点偏移 X", "Target aim offset X"),
            "offset_y": ("目标命中点偏移 Y", "Target aim offset Y"),
            "offset_z": ("目标命中点偏移 Z", "Target aim offset Z"),
            "node_name": ("目标骨骼节点名（空串使用角色中心）", "Target bone node name (empty = actor center)"),
            "flags": ("曲线轨迹选项标志位", "Curved trajectory flags"),
        },
    ),
    "sora.effect.wait_move": cmd(
        "挂起当前线程，直到指定特效实例的抛物/追踪/曲线飞行到达终点。",
        "Wait until a VFX instance finishes its active projectile/homing movement.",
        {
            "owner": _EFF_OWNER,
            "id": ("特效实例编号", "Effect instance ID"),
        },
    ),
    "sora.effect.set_color": cmd(
        "平滑调整特效实例的 RGB 乘算色彩。",
        "Interpolate the RGB color tint multiplier of a VFX instance.",
        {
            "owner_id": _EFF_OWNER,
            "effect_id": ("特效实例编号", "Effect instance ID"),
            "red": ("红色分量（1.0 为原色）", "Red multiplier (1.0 = neutral)"),
            "green": ("绿色分量（1.0 为原色）", "Green multiplier (1.0 = neutral)"),
            "blue": ("蓝色分量（1.0 为原色）", "Blue multiplier (1.0 = neutral)"),
            "duration": _DUR,
            "curve": _CURVE,
        },
    ),
    "sora.effect.set_alpha": cmd(
        "平滑调整特效实例的整体不透明度。",
        "Interpolate the overall opacity of a VFX instance.",
        {
            "owner": _EFF_OWNER,
            "id": ("特效实例编号", "Effect instance ID"),
            "value": ("目标不透明度（0.0 全透明，1.0 不透明）", "Target opacity (0.0 = invisible, 1.0 = opaque)"),
            "duration": _DUR,
            "curve": _CURVE,
        },
    ),
    "sora.effect.set_specular": cmd(
        "平滑调整特效实例的高光/自发光附加色（RGB）。",
        "Interpolate the additive/specular RGB color of a VFX instance.",
        {
            "owner_id": _EFF_OWNER,
            "effect_id": ("特效实例编号", "Effect instance ID"),
            "red": ("高光红色分量", "Specular red component"),
            "green": ("高光绿色分量", "Specular green component"),
            "blue": ("高光蓝色分量", "Specular blue component"),
            "duration": _DUR,
            "curve": _CURVE,
        },
    ),
    "sora.effect.set_hsv": cmd(
        "平滑调整特效实例的色相、饱和度与明度（HSV）偏移。",
        "Interpolate the hue, saturation, and value (HSV) color adjustment of a VFX instance.",
        {
            "owner_id": _EFF_OWNER,
            "effect_id": ("特效实例编号", "Effect instance ID"),
            "hue": ("色相偏移", "Hue shift"),
            "saturation": ("饱和度倍率", "Saturation multiplier"),
            "value": ("明度倍率", "Value (brightness) multiplier"),
            "duration": _DUR,
            "curve": _CURVE,
        },
    ),
    "sora.effect.is_play": cmd(
        "检查指定特效实例当前是否仍在播放中。",
        "Check whether a VFX instance is still playing.",
        {
            "owner": _EFF_OWNER,
            "id": ("特效实例编号", "Effect instance ID"),
        },
        r=("特效仍在播放时返回 true", "True if the effect instance is still active"),
    ),
    "sora.effect.is_loaded": cmd(
        "检查指定特效资源槽位是否已完成资源加载。",
        "Check whether a VFX resource slot has finished loading.",
        {
            "owner": _EFF_OWNER,
            "id": ("特效资源槽位编号", "Effect resource slot ID"),
        },
        r=("已加载完成时返回 1，否则返回 0", "1 if the effect slot is loaded, otherwise 0"),
    ),
    "sora.effect.play_foot_step": cmd(
        "在角色脚部播放与当前地面材质匹配的脚步尘土/水花特效。",
        "Play a terrain-appropriate footstep VFX (dust, splash, etc.) for a character.",
        {
            "chara_id": _CID,
            "id": ("特效实例编号", "Effect instance ID"),
            "kind": ("脚步类型编号（如行走、奔跑、落地）", "Footstep kind ID (walk, run, landing, etc.)"),
        },
    ),
    "sora.effect.adjust_pitch_by_chr": cmd(
        "根据目标角色中心高度自动俯仰倾斜特效（限制在上下仰角范围内）。",
        "Tilt a VFX instance's pitch toward a target character's center within clamped angle limits.",
        {
            "owner_id": ("发射侧角色 ID（同时作为特效所有者）", "Owner character ID"),
            "effect_id": ("特效实例编号", "Effect instance ID"),
            "target_id": _TID,
            "lower_angle": ("允许的最小俯角下限（度）", "Minimum downward pitch angle in degrees"),
            "upper_angle": ("允许的最大仰角上限（度）", "Maximum upward pitch angle in degrees"),
        },
    ),
    "sora.effect.detach": cmd(
        "解除特效实例与角色、附加物、骨骼节点或父特效的跟随绑定。",
        "Detach a VFX instance from its parent character, attachment, bone node, or parent effect.",
        {
            "owner": _EFF_OWNER,
            "id": ("特效实例编号", "Effect instance ID"),
        },
    ),
    "sora.effect.adjust_pitch_by_breack_obj": cmd(
        "根据玩家当前接触的可破坏地图物体中心高度自动俯仰倾斜特效。",
        "Tilt a player's VFX pitch toward the bounding center of their currently contacted destructible map object.",
        {
            "chara_id": _CID,
            "id": ("特效实例编号", "Effect instance ID"),
            "lower": ("允许的最小俯角下限（度）", "Minimum downward pitch angle in degrees"),
            "upper": ("允许的最大仰角上限（度）", "Maximum upward pitch angle in degrees"),
        },
    ),
    "sora.effect.set_speed": cmd(
        "平滑调整特效实例的播放速率倍率。",
        "Interpolate the playback speed multiplier of a VFX instance.",
        {
            "owner": _EFF_OWNER,
            "id": ("特效实例编号", "Effect instance ID"),
            "value": ("目标播放速度倍率（1.0 为原速，0.0 为暂停）", "Target playback rate (1.0 = normal, 0.0 = paused)"),
            "duration": _DUR,
            "curve": _CURVE,
        },
    ),
    "sora.effect.load_auto": cmd(
        "在地图全局特效控制器中自动分配空闲槽位并加载指定特效资源，返回分配到的槽位编号。",
        "Automatically allocate a free field VFX slot, load the named effect, and return its slot ID.",
        {"name": ("特效资源名称", "VFX asset name")},
        r=("自动分配到的特效资源槽位编号", "Allocated effect resource slot ID"),
    ),
}
