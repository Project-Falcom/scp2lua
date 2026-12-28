"""Batch D curated i18n docs: btl(13) — all 105 battle commands."""

from __future__ import annotations

from . import cmd

_CID = ("目标角色 ID（支持 sora.chara.*）", "Target character ID (supports sora.chara.*)")
_TID = ("目标角色或战斗目标 ID（支持 sora.chara.*）", "Target character or battle target ID (supports sora.chara.*)")
_DUR = ("插值过渡时长（秒，0 为立即生效）", "Transition duration in seconds (0 = immediate)")
_CURVE = ("缓动曲线类型（0 为线性，其余为缓入/缓出曲线）", "Easing curve type (0 = linear, others = ease-in/out)")


def _ai_skill_params() -> dict:
    p = {
        "skill_id": ("AI 技能编号", "AI skill ID"),
        "effect_flags_str": ("技能特效/类型标记字符串", "Skill effect/type flags string"),
        "kind": ("技能类别（物理、魔法、辅助等）", "Skill category (physical, arts, support, etc.)"),
        "element": ("技能属性编号（地、水、火、风、时、空、幻等）", "Elemental affinity ID"),
        "flags_str": ("技能属性标志字符串", "Skill attribute flags string"),
        "range_type": ("作用范围形状类型（单体、圆形、直线、扇形、全体等）", "Area-of-effect shape type (single, circle, line, fan, all)"),
        "range_distance": ("最大施放射程距离", "Maximum cast range distance"),
        "range_radius": ("范围半径或扇形宽度参数", "Area radius or fan width parameter"),
        "radius": ("次级范围/碰撞半径参数", "Secondary radius parameter"),
    }
    for idx in range(1, 6):
        p[f"eff{idx}_type"] = (f"附加效果 {idx} 的类型编号", f"Effect slot {idx} type ID")
        p[f"eff{idx}_val1"] = (f"附加效果 {idx} 的主数值/概率参数 1", f"Effect slot {idx} parameter 1 (potency / rate)")
        p[f"eff{idx}_val2"] = (f"附加效果 {idx} 的回合/幅度参数 2", f"Effect slot {idx} parameter 2 (duration / amount)")
        p[f"eff{idx}_val3"] = (f"附加效果 {idx} 的扩展参数 3", f"Effect slot {idx} parameter 3 (extra)")
    p.update(
        {
            "stun_power": ("破防/眩晕累积威力", "Stun / break buildup power"),
            "cast_time": ("驱动吟唱延迟（AT 值）", "Cast time delay (AT)"),
            "delay": ("行动后硬直延迟（AT 值）", "Post-action recovery delay (AT)"),
            "cost": ("施放消耗（EP / CP）", "EP / CP cost"),
            "anim_name": ("施放动作脚本函数名", "Action animation function name"),
            "skill_name": ("技能显示名称", "Skill display name"),
            "description": ("技能说明文本", "Skill description text"),
        }
    )
    return p


COMMANDS = {
    "sora.btl.damage": cmd(
        "将施放者当前技能的伤害、治疗与异常效果结算到目标角色集合上。",
        "Apply the caster's current skill damage, healing, and status effects to target characters.",
        {
            "targets": ("受击目标集合或角色 ID（支持 sora.chara.BATTLE_TARGETS 等）", "Target character or target set ID (supports sora.chara.BATTLE_TARGETS)"),
            "source_id": ("施放技能的攻击方角色 ID", "Attacking / casting character ID"),
            "record_flags": ("伤害记录与演出选项标志位（如连击统计、多段收尾等）", "Hit recording and presentation flags"),
            "scale": ("本次命中伤害倍率百分比（100 为标准倍率，差值作为倍率加成）", "Damage percentage multiplier (100 = 100% baseline)"),
        },
    ),
    "sora.btl.damage_0": cmd(
        "同 sora.btl.damage。使用默认标志与标准 100% 倍率的两参数便捷重载。",
        "Alias of sora.btl.damage. 2-argument overload using default flags and 100% damage scale.",
        {
            "targets": ("受击目标集合或角色 ID", "Target character or target set ID"),
            "source_id": ("施放技能的攻击方角色 ID", "Attacking / casting character ID"),
        },
    ),
    "sora.btl.damage_0_2": cmd(
        "同 sora.btl.damage。使用标准 100% 倍率的三参数便捷重载。",
        "Alias of sora.btl.damage. 3-argument overload using standard 100% damage scale.",
        {
            "targets": ("受击目标集合或角色 ID", "Target character or target set ID"),
            "source_id": ("施放技能的攻击方角色 ID", "Attacking / casting character ID"),
            "record_flags": ("伤害记录与演出选项标志位", "Hit recording and presentation flags"),
        },
    ),
    "sora.btl.damage_anime": cmd(
        "触发指定角色播放受击动作动画，并可附带受击伤害力度系数。",
        "Trigger a hit-reaction animation on a battle character.",
        {
            "chara_id": _CID,
            "multiplier": ("受击反馈倍率或受击动作级别参数", "Hit-reaction intensity / scale parameter"),
        },
    ),
    "sora.btl.damage_knockdown": cmd(
        "触发指定角色的击飞倒地受击演出，并设置倒地硬直时长。",
        "Trigger a knockdown hit reaction on a battle character with recovery duration.",
        {
            "chara_id": _CID,
            "duration": ("倒地持续时长（秒）", "Knockdown duration in seconds"),
            "multiplier": ("击飞力度或受击系数参数", "Knockdown intensity / scale parameter"),
        },
    ),
    "sora.btl.sort_target": cmd(
        "按指定排序规则重新排列角色当前的战斗目标列表（如按距离远近）。",
        "Sort a character's active battle target list using the specified ordering mode.",
        {
            "chara_id": _CID,
            "sort_mode": ("目标列表排序方式编号（如按距离由近到远等）", "Target list sort mode ID (e.g. nearest first)"),
        },
    ),
    "sora.btl.get_remain_target": cmd(
        "获取角色当前动作目标列表中尚未遍历处理的剩余目标数量。",
        "Get the number of unprocessed targets remaining in a character's action target list.",
        {"chara_id": _CID},
        r=("尚未处理的目标数量（无目标时返回 0）", "Number of remaining unprocessed targets (0 if none)"),
    ),
    "sora.btl.next_target": cmd(
        "将角色当前动作目标列表的游标推进到下一个目标。",
        "Advance the cursor of a character's action target list to the next target.",
        {"chara_id": _CID},
    ),
    "sora.btl.is_target": cmd(
        "检查指定对象角色是否位于施法者的当前动作目标列表中。",
        "Check whether a character is included in the caster's current action target list.",
        {
            "chara_id": ("施法者角色 ID", "Caster character ID"),
            "chara_id_2": ("待检查的目标角色 ID", "Candidate target character ID"),
        },
        r=("目标在动作目标列表中时返回 true", "True if the candidate is in the action target list"),
    ),
    "sora.btl.skill_begin": cmd(
        "宣告角色开始执行技能演出段，初始化战斗演出状态。",
        "Begin a character's battle skill presentation sequence.",
        {
            "chara_id": _CID,
            "flags": ("技能开场控制标志位", "Skill-begin behavior flags"),
        },
    ),
    "sora.btl.skill_end": cmd(
        "宣告角色技能演出段结束，收尾状态并准备切回回合流程。",
        "End a character's battle skill presentation sequence.",
        {
            "chara_id": _CID,
            "flags": ("技能收尾控制标志位", "Skill-end behavior flags"),
        },
    ),
    "sora.btl.set_charge_attack_gauge": cmd(
        "平滑调整快捷战斗蓄力攻击量表（范围 0~200）的当前数值。",
        "Smoothly set the field-action charge attack gauge value (clamped to 0-200).",
        {"value": ("目标蓄力量表数值（0~200）", "Target charge gauge value (0-200)")},
        r=("固定返回 0", "Always returns 0"),
    ),
    "sora.btl.wait_fattack_hold": cmd(
        "挂起当前线程，等待玩家在快捷战斗中松开蓄力攻击按键或蓄力达到时长阈值。",
        "Wait until the player releases the field-attack hold input or reaches the hold duration threshold.",
        {
            "chara_id": _CID,
            "threshold": ("最大蓄力等待时长阈值（秒）", "Maximum hold duration threshold in seconds"),
        },
        r=("实际蓄力持续时长（秒）", "Actual hold duration in seconds"),
    ),
    "sora.btl.check_hit": cmd(
        "检查攻击方在当前动作中是否已命中目标角色（读取命中记录表）。",
        "Check whether the attacker has landed a hit on a target character during the current action.",
        {
            "chara_id": ("攻击方角色 ID", "Attacker character ID"),
            "target_id": ("受击目标角色 ID", "Target character ID"),
        },
        r=("命中状态结果（非 0 表示已命中）", "Hit check result (non-zero if hit)"),
    ),
    "sora.btl.reset_check_hit": cmd(
        "清空指定战斗角色当前动作的命中判定记录表，以便多段攻击重新判定。",
        "Clear a battle character's hit record table so multi-hit attacks can register new hits.",
        {"chara_id": _CID},
    ),
    "sora.btl.monster_create": cmd(
        "在战斗场地中动态召唤/生成一名魔兽战斗单位。",
        "Spawn a monster combatant in the battle arena.",
        {
            "chara_id": ("分配给新魔兽的角色 ID", "Character ID to assign to the monster"),
            "status_name": ("魔兽状态表条目名", "Monster status table key"),
            "area_name": ("所属魔兽刷新区域名称（空串表示当前战斗区域）", "Monster spawn area name (empty = current area)"),
        },
        r=("生成后的战斗角色编号或状态码", "Created monster character ID or status code"),
    ),
    "sora.btl.monster_dead_release": cmd(
        "清理并释放已阵亡的魔兽角色实体与战斗资源。",
        "Release defeated monster actors and clean up their battle resources.",
    ),
    "sora.btl.start": cmd(
        "启动一场指定配置的指令战斗，可附加自定义战斗流程脚本与标志。",
        "Start a scripted command battle using the specified battle table entry.",
        {
            "name": ("战斗配置表条目名", "Battle setup table key"),
            "script_name": ("战斗演出或事件脚本名（空字符串使用默认）", "Custom battle script name (empty = default)"),
            "flags": ("开战条件与规则标志位（如必胜、禁止逃跑、优势开战等）", "Battle rules and trigger flags (e.g. no-escape, advantage)"),
        },
    ),
    "sora.btl.arrange_chr": cmd(
        "按指定阵型模式重新排列参战角色的战斗站位与间距。",
        "Reposition battle characters according to an arrangement mode and spacing.",
        {
            "chara_id": ("主体参考角色 ID", "Primary reference character ID"),
            "mode": ("站位排列模式编号", "Formation arrangement mode ID"),
            "target_id": ("对峙目标角色 ID", "Opposing target character ID"),
            "center_target": ("阵型中心参考角色或目标 ID", "Center anchor target ID"),
            "spacing": ("角色之间的站位间距", "Spacing between characters"),
            "flags": ("排列行为选项标志位", "Arrangement option flags"),
        },
        r=("排列结果数值", "Arrangement result value"),
    ),
    "sora.btl.skill_pre_end": cmd(
        "提前标记技能核心结算已完成，允许镜头或界面提前衔接后续阶段。",
        "Signal early completion of a skill's main sequence before final teardown.",
        {
            "chara_id": _CID,
            "flags": ("提前收尾选项标志位", "Pre-end option flags"),
        },
    ),
    "sora.btl.scraft_space_load": cmd(
        "加载 S 战技专用独立演出空间场景（scene/<名称>），若已有旧空间则先卸载。",
        "Load a dedicated S-Craft background space scene (scene/<name>), unloading any prior one.",
        {"name": ("S 战技演出空间场景名", "S-Craft space scene name")},
    ),
    "sora.btl.scraft_space": cmd(
        "切入或退出已加载的 S 战技独立演出空间（非 0 切入，0 退回原战场）。",
        "Enter or exit the loaded S-Craft dedicated space (non-zero enters, 0 returns to battle map).",
        {"scene_id": ("切换开关（非 0 进入 S 战技空间，0 退出恢复主场景）", "Toggle switch (non-zero = enter S-Craft space, 0 = exit)")},
    ),
    "sora.btl.move_to_skill": cmd(
        "命令角色向技能目标移动到可施放距离处，可指定移动动画函数与停步间距。",
        "Move a battle character into skill range of a target with optional custom approach animation.",
        {
            "chara_id": _CID,
            "target_id": _TID,
            "speed": ("接近移动速度", "Approach movement speed"),
            "func_name": ("接近过程中播放的动画脚本函数名（空串使用默认奔跑）", "Approach animation function name (empty = default run)"),
            "stop_distance": ("停步距离目标的间距", "Stopping distance from target"),
        },
        r=("移动结果状态码（非 0 表示成功接近）", "Approach result status code (non-zero on success)"),
    ),
    "sora.btl.get_chr_info": cmd(
        "查询战斗角色当前的战斗属性与状态信息（如 HP、EP、CP、站位、异常数、仇恨等）。",
        "Query a battle-specific property of a combatant (HP, EP, CP, stance, status count, etc.).",
        {
            "chara_id": _CID,
            "kind": ("战斗角色属性查询编号", "Battle character property query ID"),
        },
        r=("查询到的整数或浮点战斗属性值", "Queried integer or floating-point battle property"),
    ),
    "sora.btl.get_sys_info": cmd(
        "查询当前战斗全局系统信息（如战斗类型、当前回合数、敌我存活数、优势状态等）。",
        "Query global battle system state (battle type, turn count, alive counts, advantage state, etc.).",
        {"kind": ("战斗全局信息查询编号", "Battle system query ID")},
        r=("查询到的战斗系统整数值", "Queried battle system integer value"),
    ),
    "sora.btl.is_battle": cmd(
        "检查当前战斗模式是否匹配指定状态位（位 0 指令回合制战斗、位 1 地图快捷战斗）。",
        "Check whether the active combat mode matches the given bitmask (bit 0 = command turn battle, bit 1 = field action).",
        {"bits": ("待检测的战斗模式位掩码（1 指令战斗、2 快捷战斗）", "Combat mode bitmask (1 = turn-based battle, 2 = field action)")},
        r=("当前战斗模式满足掩码条件时返回 true", "True if the active combat mode matches the bitmask"),
    ),
    "sora.btl.get_collision_distance": cmd(
        "从角色指定高度沿给定俯仰与偏航方向发射地形射线，返回到最近障碍物的距离。",
        "Cast a terrain ray from a character at the specified height and direction, returning distance to the nearest obstacle.",
        {
            "chara_id": _CID,
            "height": ("射线起点的高度偏移", "Ray origin height offset"),
            "pitch": ("射线俯仰角（度）", "Ray pitch angle in degrees"),
            "yaw": ("相对角色的射线偏航角（度）", "Ray yaw angle relative to character in degrees"),
            "unused_flag": ("保留未使用选项参数", "Unused reserved option parameter"),
        },
        r=("到最近碰撞障碍的距离", "Distance to the nearest obstacle hit"),
    ),
    "sora.btl.set_pre_pos": cmd(
        "将角色当前的场景坐标同步记录为战斗基准坐标。",
        "Save a character's current world position as its battle pre-action anchor position.",
        {"chara_id": _CID},
    ),
    "sora.btl.set_pre_rot": cmd(
        "将角色当前的旋转朝向同步记录为战斗记录基准朝向。",
        "Save a character's current rotation as its battle pre-action anchor rotation.",
        {"chara_id": _CID},
    ),
    "sora.btl.ai_skill": cmd(
        "在敌人 AI 初始化脚本中登记一条自定义战技/技能定义（含范围、多达 5 组效果与延迟消耗）。",
        "Register an AI skill definition (AoE shape, up to 5 effects, stun, delay, cost, animation) in an enemy AI script.",
        _ai_skill_params(),
    ),
    "sora.btl.ai_algo": cmd(
        "在敌人 AI 初始化脚本中登记一条行动决策规则（权重、次数限制、触发条件与选敌策略）。",
        "Register an AI decision rule (probability, use cap, trigger condition, target selector) in an enemy AI script.",
        {
            "action_id": ("要执行的行动或技能编号", "Action or skill ID to execute"),
            "flags_str": ("AI 规则标志字符串", "AI rule flags string"),
            "probability": ("权重或触发概率值", "Selection weight / probability"),
            "max_uses": ("最大使用次数限制（0 表示不限）", "Maximum use count limit (0 = unlimited)"),
            "cond_type": ("触发条件类型编号（如 HP 比例、回合数、己方人数等）", "Trigger condition type ID (HP ratio, turn count, etc.)"),
            "cond_param0": ("触发条件参数 1", "Condition parameter 1"),
            "cond_param1": ("触发条件参数 2", "Condition parameter 2"),
            "target_mode": ("目标筛选策略编号（如随机、最低 HP、最近等）", "Target selection strategy ID"),
            "target_param": ("目标筛选附加参数", "Target selection parameter"),
            "unk_param": ("附加规则参数", "Additional rule parameter"),
        },
    ),
    "sora.btl.ai_summon": cmd(
        "在敌人 AI 初始化脚本中登记可召唤的增援魔兽条目。",
        "Register a summonable reinforcement monster entry in an enemy AI script.",
        {
            "summon_kind": ("召唤槽位或召唤分类编号", "Summon category / slot ID"),
            "monster_name": ("被召唤魔兽的状态表条目名", "Monster status table key to summon"),
            "unk_param": ("召唤附加参数", "Additional summon parameter"),
            "summon_flags": ("召唤行为标志位", "Summon behavior flags"),
        },
    ),
    "sora.btl.die": cmd(
        "立即令指定角色陷入无法战斗状态（可选择静默归零 HP 或播放阵亡演出）。",
        "Knock out a battle character immediately (either silently or with full knockout handling).",
        {
            "chara_id": _CID,
            "silent": ("是否静默阵亡（非 0 清状态置 HP 为 0 不播演出，0 走常规阵亡流程）", "Silent KO flag (non-zero = silent state clear + 0 HP, 0 = normal KO)"),
        },
    ),
    "sora.btl.escape": cmd(
        "标记指定战斗角色已从战斗中撤退脱离。",
        "Mark a battle character as escaped/withdrawn from combat.",
        {"chara_id": _CID},
    ),
    "sora.btl.chr_create": cmd(
        "在战斗环境中动态创建一名战斗角色并加载模型与战斗状态。",
        "Spawn a battle character actor with its model and combat status data.",
        {
            "chara_id": ("要分配的角色 ID", "Character ID to assign"),
            "model": ("角色模型资源名", "Model asset name"),
            "status_name": ("角色/魔兽状态表条目名", "Status table key"),
            "state_flags": ("初始角色状态标志位", "Initial character state flag bits"),
        },
    ),
    "sora.btl.chr_create_clone": cmd(
        "在战斗中以已有角色为母体生成一名分身/幻影战斗角色。",
        "Spawn a battle clone actor based on an existing parent character.",
        {
            "parent_id": ("母体源角色 ID", "Parent source character ID"),
            "clone_id": ("分配给分身的角色 ID", "Character ID for the clone"),
            "state_flags": ("分身初始状态标志位", "Initial state flag bits for the clone"),
            "allow_create": ("不存在时是否允许新建标志", "Allow creation option flag"),
        },
    ),
    "sora.btl.chr_release": cmd(
        "从当前战斗中移除并释放指定的动态战斗角色。",
        "Remove and release a dynamic character from the current battle.",
        {"chara_id": _CID},
    ),
    "sora.btl.get_slope_angle_to_chr": cmd(
        "计算从角色指向目标角色的高低坡度仰俯角（度）。",
        "Compute the vertical elevation/slope pitch angle in degrees from a character to a target.",
        {
            "chara_id": ("起点角色 ID", "Origin character ID"),
            "target": _TID,
        },
        r=("两点之间的仰俯坡度角（度）", "Vertical slope angle in degrees"),
    ),
    "sora.btl.slope_camera_to_chr": cmd(
        "根据两名角色之间的高低落差自动俯仰调整战斗镜头角度。",
        "Pitch the battle camera to follow the elevation slope between two characters.",
        {
            "chara_id": ("参考起点角色 ID", "Origin character ID"),
            "target": _TID,
            "duration": _DUR,
            "curve": _CURVE,
            "invert": ("是否反转坡度倾斜方向（非 0 反转）", "Invert pitch direction (non-zero = invert)"),
        },
    ),
    "sora.btl.chr_keep_distance_from_target": cmd(
        "调整角色站位以与当前战斗目标拉开或保持至少指定距离。",
        "Reposition a character to maintain at least the specified distance from its current target.",
        {
            "chara_id": _CID,
            "distance": ("期望保持的最小距离", "Minimum desired distance from target"),
        },
    ),
    "sora.btl.chr_keep_distance_from_wall": cmd(
        "探测角色指定方向的前方墙体距离，并在贴墙过近时自动退让以防镜头穿墙。",
        "Check wall clearance along a direction and push the character back to avoid clipping.",
        {
            "chara_id": _CID,
            "angle": ("相对角色朝向的探测方向角（度）", "Probe direction yaw relative to character in degrees"),
            "distance": ("期望保持的最小离墙安全距离", "Minimum wall clearance distance"),
        },
    ),
    "sora.btl.chr_find_position_to_put": cmd(
        "在目标角色周围的环形区域内搜索一个无障碍、不与其他角色重叠的空位并安置角色。",
        "Search an annular area around a target for a clear, unoccupied spot and place the character there.",
        {
            "chara_id": ("待安置的角色 ID", "Character ID to place"),
            "target": ("搜索中心参考目标角色 ID", "Center anchor target character ID"),
            "start_radius": ("搜索起始内圈半径", "Inner search radius"),
            "max_radius": ("搜索最大外圈半径", "Outer maximum search radius"),
            "mode": ("空位搜索策略模式编号", "Spot search mode ID"),
            "occupancy_radius": ("空位所需的最小占位半径", "Required clearance radius"),
        },
        r=("找到合适空位返回 1，否则返回 0", "1 if a valid placement spot was found, otherwise 0"),
    ),
    "sora.btl.move_skill_space": cmd(
        "将当前战斗切换进入技能专用临时演出空间。",
        "Enter the temporary battle skill presentation space.",
    ),
    "sora.btl.reset_move_skill_space": cmd(
        "退出技能专用临时演出空间并恢复原战场场景。",
        "Leave the temporary battle skill space and restore the main battle arena.",
    ),
    "sora.btl.set_field_monster_specular": cmd(
        "平滑调整地图魔兽的高光/警戒发光色（如蓄力红光预警）。",
        "Interpolate a field monster's specular/glow RGB color (e.g. attack-telegraph flash).",
        {
            "chara_id": _CID,
            "index": ("高光色槽位索引", "Specular slot index"),
            "x": ("红色分量", "Red component"),
            "y": ("绿色分量", "Green component"),
            "z": ("蓝色分量", "Blue component"),
            "duration": _DUR,
            "curve": _CURVE,
        },
    ),
    "sora.btl.set_field_monster_omen_turn": cmd(
        "配置地图魔兽攻击前摇预警阶段面向玩家的追踪转向时间窗与强度。",
        "Configure a field monster's attack-omen tracking turn window and strength.",
        {
            "chara_id": _CID,
            "turn_start_time": ("开始追踪转向的时间点（秒）", "Tracking turn start time in seconds"),
            "turn_end_time": ("结束追踪转向的时间点（秒）", "Tracking turn end time in seconds"),
            "turn_strength": ("转向追踪强度系数", "Turn tracking strength"),
        },
    ),
    "sora.btl.absorb": cmd(
        "对指定角色施加引力牵引/聚怪位移，将其拉向中心目标方向。",
        "Pull a battle character toward a center anchor point (gravity/vortex gather effect).",
        {
            "chara_id": ("受牵引移动的角色 ID", "Character ID to pull"),
            "center_target": ("牵引中心参考目标 ID", "Center anchor target ID"),
            "speed": ("牵引移动速度", "Pull movement speed"),
            "duration": ("牵引持续时长（秒）", "Pull duration in seconds"),
            "angle0": ("扇形/偏移角参数 1（度）", "Angular offset parameter 1 in degrees"),
            "angle1": ("扇形/偏移角参数 2（度）", "Angular offset parameter 2 in degrees"),
            "flags": ("牵引行为选项标志位", "Pull behavior flags"),
        },
    ),
    "sora.btl.set_condition": cmd(
        "为战斗角色附加或刷新指定异常状态、增益或 AI 条件标记。",
        "Apply or update a status ailment, buff, or AI condition entry on a battle character.",
        {
            "chara_id": _CID,
            "key": ("状态或 AI 条件编号", "Status or AI condition ID"),
            "value": ("状态层数或数值", "Condition value / stack level"),
            "turns": ("持续回合数", "Duration in turns"),
            "rate": ("触发概率百分比", "Application probability percentage"),
            "effect_value": ("附加效果强度值", "Effect magnitude value"),
            "unk18": ("扩展效果参数", "Extended effect parameter"),
            "flags": ("状态施加选项标志位", "Condition application flags"),
        },
    ),
    "sora.btl.check_condition": cmd(
        "查询战斗角色当前身上的 AI 状态表或指定状态键对应的数值。",
        "Query the current value of a status / AI condition key on a battle character.",
        {
            "chara_id": _CID,
            "condition_key": ("待查询的状态或 AI 条件编号", "Condition key ID to query"),
            "unused_opt": ("保留未使用选项参数", "Unused reserved option parameter"),
        },
        r=("该状态键对应的当前数值（未持有或非回合战斗时返回 0）", "Current value of the condition key (0 if absent)"),
    ),
    "sora.btl.chr_set_at_delay": cmd(
        "直接设置指定战斗角色的行动顺序延迟值（AT 延迟）。",
        "Set a battle character's AT (action turn) delay value.",
        {
            "chara_id": _CID,
            "value": ("目标 AT 延迟数值", "Target AT delay value"),
        },
    ),
    "sora.btl.set_targets": cmd(
        "保留的战斗目标设置命令（当前引擎版本中为空操作）。",
        "Reserved battle target setup command (no-op in this engine).",
        {
            "chara_id": _CID,
            "unused_name": ("保留未使用名称参数", "Unused reserved name parameter"),
            "unused_opt": ("保留未使用选项参数", "Unused reserved option parameter"),
        },
    ),
    "sora.btl.change_sub_skill": cmd(
        "切换战斗角色当前正在执行的子技能分段（用于连段、追击或变形技）。",
        "Switch a battle character's active sub-skill phase (for multi-part or follow-up skills).",
        {
            "chara_id": _CID,
            "kind": ("子技能编号或种类", "Sub-skill index or kind"),
            "use_targets": ("是否沿用或重算当前目标列表标志", "Target retention / refresh option"),
        },
    ),
    "sora.btl.chr_list_init": cmd(
        "按过滤条件初始化角色内部的战斗角色遍历列表。",
        "Initialize a combatant's internal filtered battle-character iteration list.",
        {
            "chara_id": _CID,
            "filter": ("角色筛选过滤条件掩码（如敌方、我方、存活等）", "Character filter bitmask (allies, enemies, alive, etc.)"),
        },
    ),
    "sora.btl.chr_list_reset": cmd(
        "将角色内部战斗角色遍历列表的游标重置回开头（索引 0）。",
        "Reset the iteration cursor of a combatant's battle-character list to index 0.",
        {"chara_id": _CID},
    ),
    "sora.btl.chr_list_next": cmd(
        "将角色内部战斗角色遍历列表的游标前进一位。",
        "Advance the cursor of a combatant's battle-character list by one.",
        {"chara_id": _CID},
    ),
    "sora.btl.chr_list_get_remain": cmd(
        "获取角色内部战斗角色遍历列表中尚未遍历的剩余人数。",
        "Get the number of remaining entries in a combatant's battle-character list.",
        {"chara_id": _CID},
        r=("列表中剩余未遍历的角色数量", "Number of remaining characters in the list"),
    ),
    "sora.btl.chr_add_disable_skill": cmd(
        "将指定技能编号加入战斗角色的禁用技能列表（AI 与指令不可选用）。",
        "Add a skill ID to a battle character's disabled-skill list.",
        {
            "chara_id": _CID,
            "value": ("要禁用的技能编号", "Skill ID to disable"),
        },
    ),
    "sora.btl.chr_is_hostile": cmd(
        "判断两名角色在战斗中是否属于敌对阵营。",
        "Check whether two characters belong to opposing factions in battle.",
        {
            "chara_id": ("第一名角色 ID", "First character ID"),
            "chara_id_2": ("第二名角色 ID", "Second character ID"),
        },
        r=("双方互为敌对阵营时返回 true", "True if the two characters are hostile to each other"),
    ),
    "sora.btl.chr_is_need_weak_motion": cmd(
        "检查友方角色是否生命值危急（HP ≤ 20%）且具备虚弱待机动作。",
        "Check whether an allied character is at critical HP (<= 20%) and has a weak-stance animation.",
        {"chara_id": _CID},
        r=("需要切换虚弱待机动作时返回 true", "True if the character should play its weak idle animation"),
    ),
    "sora.btl.chr_set_flag": cmd(
        "为指定战斗角色的战斗状态属性对象置位标志位。",
        "Set battle-object state flag bits on a combatant.",
        {
            "chara_id": _CID,
            "bits": ("要置位的战斗角色标志位掩码", "Battle character flag bitmask to set"),
        },
    ),
    "sora.btl.chr_reset_flag": cmd(
        "清除指定战斗角色的战斗状态属性对象标志位。",
        "Clear battle-object state flag bits on a combatant.",
        {
            "chara_id": _CID,
            "bits": ("要清除的战斗角色标志位掩码", "Battle character flag bitmask to clear"),
        },
    ),
    "sora.btl.chr_check_flag": cmd(
        "检测指定战斗角色的战斗状态属性对象是否包含指定标志位。",
        "Check whether any of the specified battle-object flag bits are set on a combatant.",
        {
            "chara_id": _CID,
            "bits": ("待检测的战斗角色标志位掩码", "Battle character flag bitmask to test"),
        },
        r=("任一目标标志位已置位时返回 true", "True if any masked battle flag bit is set"),
    ),
    "sora.btl.play_voice": cmd(
        "按战斗语音情景类别播放指定角色的战斗台词语音（如开战、暴击、受击、胜利）。",
        "Play a contextual battle voice clip for a character (start, crit, hit, victory, etc.).",
        {
            "chara_id": _CID,
            "kind": ("战斗语音情景类别编号", "Battle voice category ID"),
        },
    ),
    "sora.btl.has_voice": cmd(
        "查询指定角色是否配置了对应情景类别的战斗语音。",
        "Check whether a character has a battle voice clip registered for the given category.",
        {
            "chara_id": _CID,
            "kind": ("战斗语音情景类别编号", "Battle voice category ID"),
        },
        r=("存在对应类别语音返回非 0，否则返回 0", "Non-zero if a matching voice exists, otherwise 0"),
    ),
    "sora.btl.result_wait_close": cmd(
        "挂起当前线程，直到战斗结算界面展示完毕并关闭。",
        "Wait until the post-battle results screen closes.",
    ),
    "sora.btl.arrange_chr_in_skill_space": cmd(
        "在技能演出空间内按指定间距重新摆放施法者与目标角色的站位。",
        "Position the caster and targets with specified spacing inside the skill presentation space.",
        {
            "chara_id": ("施法者角色 ID", "Caster character ID"),
            "spacing": ("施法者与目标之间的基准距离", "Distance between caster and targets"),
            "target_spacing": ("多个目标彼此之间的间隔距离", "Spacing between multiple targets"),
        },
    ),
    "sora.btl.set_ui_alpha": cmd(
        "平滑淡入或淡出战斗界面的 HUD 不透明度（常用于战技特写演出）。",
        "Interpolate the opacity of the battle HUD (commonly faded out during skill cinematics).",
        {
            "condition": ("界面透明度分组或生效条件编号", "HUD element group / condition selector"),
            "value": ("目标不透明度（0.0 全透明隐藏，1.0 完全显示）", "Target HUD opacity (0.0 = hidden, 1.0 = visible)"),
            "duration": _DUR,
            "curve": _CURVE,
        },
    ),
    "sora.btl.unlock_enemy_note_flag": cmd(
        "将指定名称的魔兽登记到当前存档的战斗手册（怪物图鉴）中。",
        "Register a monster entry in the save data's enemy notebook (bestiary).",
        {"name": ("魔兽图鉴条目名称", "Monster bestiary entry name")},
    ),
    "sora.btl.check_flag": cmd(
        "检测战斗管理器的全局战斗状态标志位是否置位。",
        "Check whether any of the specified global battle manager flags are set.",
        {"bits": ("待检测的战斗全局标志位掩码", "Global battle flag bitmask to test")},
        r=("任一目标标志位已置位时返回 true", "True if any masked global battle flag is set"),
    ),
    "sora.btl.skip_set_allow": cmd(
        "允许或禁止玩家跳过当前正在播放的战技/S 战技演出动画。",
        "Enable or disable player skipping for the active skill / S-Craft animation.",
        {"allow": ("跳过开关（非 0 允许跳过，0 禁止跳过）", "Allow-skip switch (non-zero = allow, 0 = disallow)")},
    ),
    "sora.btl.skip_is_running": cmd(
        "检查当前战斗动作是否正处于快速跳过执行过程中。",
        "Check whether battle action skipping is currently in progress.",
        r=("正在执行动作跳过时返回 true", "True if action skipping is active"),
    ),
    "sora.btl.check_play_damage_voice": cmd(
        "检查角色的受击语音冷却是否已结束；若已就绪则立即刷新冷却并返回 true。",
        "Check if a character's damage-voice cooldown has expired; if ready, starts a new cooldown and returns true.",
        {
            "chara_id": _CID,
            "duration": ("触发后设置的语音冷却时长（秒）", "Cooldown duration to set on trigger in seconds"),
        },
        r=("允许播放受击语音时返回 true，仍在冷却中返回 false", "True if damage voice may play, false if on cooldown"),
    ),
    "sora.btl.sbreak": cmd(
        "让指定角色立即触发 S-Break 插队抢占下一行动顺位。",
        "Trigger an S-Break for a character, inserting them at the front of the turn order.",
        {"chara_id": _CID},
    ),
    "sora.btl.chr_look_controller_set_enable": cmd(
        "开启或关闭指定战斗角色的自动注视目标控制器。",
        "Enable or disable a battle character's automatic target look-at controller.",
        {
            "chara_id": _CID,
            "value": ("启用开关（非 0 开启，0 关闭）", "Enable switch (non-zero = on, 0 = off)"),
        },
    ),
    "sora.btl.force_end": cmd(
        "以指定结算结果模式强制结束当前指令战斗（如强制胜利、强制撤退或剧情中断）。",
        "Force-end the current command battle with the specified result mode (victory, retreat, abort).",
        {"mode": ("强制结束模式（1 胜利、2 战败/撤退、5 特殊中断、0 清除）", "Forced battle end mode (1/2 = result mode, 5 = special abort, 0 = clear)")},
    ),
    "sora.btl.result_will_open": cmd(
        "检查当前战斗结束后是否将弹出战斗结算画面。",
        "Check whether the battle results screen is scheduled to open.",
        r=("将打开结算界面时返回 true", "True if the battle results screen will be shown"),
    ),
    "sora.btl.clear_hp_stopper": cmd(
        "清除指定战斗角色身上的 HP Stopper 锁血保护。",
        "Clear any HP stopper (minimum HP lock) on a battle character.",
        {"chara_id": _CID},
    ),
    "sora.btl.register_hp_stopper": cmd(
        "为指定战斗角色设置固定数值的 HP Stopper 锁血下限（触及时可置位系统标志位）。",
        "Register a fixed-value HP floor on a battle character (optionally setting a flag when reached).",
        {
            "chara_id": _CID,
            "value": ("最低保留 HP 绝对值", "Minimum HP absolute value"),
            "flag_id": ("触及 HP Stopper 时置位的系统标志位（0 表示不置位）", "System flag ID to set when the stopper triggers (0 = none)"),
        },
    ),
    "sora.btl.register_hp_stopper_ratio": cmd(
        "按最大 HP 百分比为指定战斗角色设置 HP Stopper 锁血下限（触及时可置位系统标志位）。",
        "Register a percentage-based HP floor on a battle character (optionally setting a flag when reached).",
        {
            "chara_id": _CID,
            "value": ("最低保留 HP 百分比（如 50 表示 50%）", "Minimum HP percentage (e.g. 50 = 50%)"),
            "flag_id": ("触及 HP Stopper 时置位的系统标志位（0 表示不置位）", "System flag ID to set when the stopper triggers (0 = none)"),
        },
    ),
    "sora.btl.set_map_color": cmd(
        "按亮度混合模式平滑调整战斗期间地图背景的整体染色（常用于必杀技暗化背景）。",
        "Interpolate the luminance-based background map color tint during battle (e.g. darkening for skills).",
        {
            "red": ("红色分量（1.0 为原色）", "Red component (1.0 = neutral)"),
            "green": ("绿色分量（1.0 为原色）", "Green component (1.0 = neutral)"),
            "blue": ("蓝色分量（1.0 为原色）", "Blue component (1.0 = neutral)"),
            "alpha": ("混合强度分量", "Blend alpha component"),
            "duration": _DUR,
            "curve": _CURVE,
        },
    ),
    "sora.btl.check_latest_battle_enemy": cmd(
        "检查最近一场战斗的敌方阵容中是否包含指定名称的魔兽。",
        "Check whether a specific enemy name appeared in the most recent battle's result record.",
        {"name": ("待检查的魔兽条目名称", "Monster entry name to check")},
        r=("最近一次战斗包含该敌人时返回 true", "True if the enemy was present in the latest battle"),
    ),
    "sora.btl.wait_damage_end": cmd(
        "挂起当前线程，直到画面上所有正在跳动的伤害/治疗数字弹窗全部播放完毕。",
        "Wait until all active floating damage/heal number popups finish playing.",
    ),
    "sora.btl.clear_damage": cmd(
        "立即清除当前挂起的伤害结算队列与飘字状态。",
        "Clear pending battle damage resolution state.",
    ),
    "sora.btl.check_support_ability": cmd(
        "检查指定角色是否持有或触发了目标支援技能/连携被动效果。",
        "Check whether a character has or triggered a specific support/link ability.",
        {
            "chara_id": _CID,
            "ability_id": ("支援技能编号", "Support ability ID"),
        },
        r=("触发/持有状态结果（非 0 表示生效）", "Non-zero if the support ability is active/triggered"),
    ),
    "sora.btl.show_support_ability_name": cmd(
        "在战斗界面弹出显示指定角色触发的支援技能/被动效果横幅名称。",
        "Display the battle UI banner for a character's triggered support ability.",
        {
            "chara_id": _CID,
            "ability_id": ("支援技能编号", "Support ability ID"),
        },
    ),
    "sora.btl.get_continuous_support_ability": cmd(
        "查询当前是否处于连续触发的支援技能链中（预留接口，当前固定返回 0）。",
        "Query continuous support ability chain state (reserved; currently returns 0).",
        r=("当前连续支援状态值（固定返回 0）", "Continuous support state (returns 0)"),
    ),
    "sora.btl.get_support_ability_activate_count": cmd(
        "查询指定角色某类支援技能在本场战斗中已累计触发的次数。",
        "Get how many times a character has activated a given support ability key in the current battle.",
        {
            "chara_id": _CID,
            "key": ("支援技能键值编号", "Support ability key ID"),
        },
        r=("累计触发次数（未触发时返回 0）", "Activation count (0 if never triggered)"),
    ),
    "sora.btl.chr_keep_distance_from_chr": cmd(
        "将角色调整到相对另一名目标角色指定距离与扇面角度的站位点。",
        "Position a character at a target distance and relative yaw/spread around another character.",
        {
            "chara_id": ("待调整站位的角色 ID", "Character ID to reposition"),
            "target_id": ("中心参考目标角色 ID", "Reference target character ID"),
            "distance": ("期望保持的站位距离", "Desired separation distance"),
            "yaw": ("相对中心基准的偏航角（度）", "Base relative yaw angle in degrees"),
            "spread": ("横向散开角度偏移（度）", "Angular spread offset in degrees"),
        },
    ),
    "sora.btl.open_brave_attack_cutin": cmd(
        "打开勇气攻击/追击联携切入演出界面，并等待玩家选定攻击方式。",
        "Open the Brave Attack cut-in selection UI and wait until a follow-up type is chosen.",
    ),
    "sora.btl.show_drop_sepith": cmd(
        "从指定受击角色身上弹出并飞散暂存的七耀石掉落演出（伴随落地音效）。",
        "Scatter any buffered dropped sepith crystals from a battle character with sound effects.",
        {"chara_id": _CID},
    ),
    "sora.btl.wait": cmd(
        "挂起当前线程，直到当前的指令回合制战斗彻底结束。",
        "Wait until the active turn-based command battle finishes.",
    ),
    "sora.btl.result_open": cmd(
        "主动开启并展示战斗结算界面。",
        "Open and display the battle results screen.",
    ),
    "sora.btl.show_skill_name": cmd(
        "在战斗界面顶部弹出显示角色正在施放的战技/魔法名称横幅。",
        "Display the battle UI banner for a character's skill or arts name.",
        {
            "chara_id": _CID,
            "skill_id": ("战技或魔法编号（0 时使用角色当前行动技能）", "Skill or arts ID (0 = active skill)"),
        },
    ),
    "sora.btl.get_brave_gauge": cmd(
        "获取当前队伍的 Brave Gauge (BP) 数值（范围 0~500）。",
        "Get the current Brave Points (BP) gauge value (0-500).",
        r=("当前 Brave Gauge 数值（0~500）", "Current Brave gauge points (0-500)"),
    ),
    "sora.btl.set_brave_gauge": cmd(
        "直接设置当前队伍的 Brave Gauge (BP) 数值（自动夹限至 0~500）。",
        "Set the current Brave Points (BP) gauge value (clamped to 0-500).",
        {"value": ("目标 Brave Gauge 数值（0~500）", "Target Brave gauge points (0-500)")},
        r=("固定返回 0", "Always returns 0"),
    ),
    "sora.btl.set_overdrive_point": cmd(
        "直接设置指定角色的 Overdrive 能量槽数值（范围 0~100）。",
        "Set a character's Overdrive gauge value (clamped to 0-100).",
        {
            "chara_id": _CID,
            "value": ("目标 Overdrive 数值（0~100）", "Target Overdrive gauge value (0-100)"),
        },
        r=("固定返回 0", "Always returns 0"),
    ),
    "sora.btl.give_at_bonus": cmd(
        "为指定战斗角色当前或下一回合赋予指定的 AT 行动奖励效果。",
        "Grant a specific AT turn bonus to a battle character.",
        {
            "chara_id": _CID,
            "bonus_id": ("AT 奖励类型编号（如暴击、回复、零驱动等）", "AT bonus type ID (critical, heal, zero arts, etc.)"),
            "unused_opt": ("保留未使用选项参数", "Unused reserved option parameter"),
        },
    ),
    "sora.btl.chr_set_support_ability": cmd(
        "为角色登记即将触发的支援/援护技能及其关联对象。",
        "Register an active support or cover ability and its linked target for a battle character.",
        {
            "chara_id": ("发动支援的角色 ID", "Supporting character ID"),
            "ability_id": ("支援技能编号", "Support ability ID"),
            "target_id": ("支援/援护的目标角色 ID", "Target character ID being supported"),
            "force_protect": ("是否强制触发援护挡伤（非 0 强制）", "Force cover/protect trigger (non-zero = force)"),
        },
    ),
    "sora.btl.get_area_pos": cmd(
        "按名称查找地图魔兽刷新区域的中心坐标与朝向偏航角，并通过输出参数写回。",
        "Look up a field monster spawn area's world position and facing yaw into output references.",
        {
            "area_name": ("地图魔兽区域名称", "Monster spawn area name"),
            "out_x": ("输出区域世界坐标 X", "Output world X coordinate"),
            "out_y": ("输出区域世界坐标 Y", "Output world Y coordinate"),
            "out_z": ("输出区域世界坐标 Z", "Output world Z coordinate"),
            "out_yaw": ("输出区域朝向偏航角（度）", "Output facing yaw in degrees"),
        },
    ),
    "sora.btl.reserve_at": cmd(
        "向 AT 行动条的预设行动序列中追加一个强制排队的角色编号。",
        "Append a character ID to the AT turn bar's preset action order queue.",
        {"value": ("要预排入行动顺位的角色 ID", "Character ID to queue in the preset AT order")},
    ),
    "sora.btl.ai_move_pos": cmd(
        "为指定战斗角色的 AI 写入下次行动的目标移动世界坐标。",
        "Set the target world position for a battle character's AI movement.",
        {
            "chara_id": _CID,
            "x": ("AI 目标世界坐标 X", "AI target world X coordinate"),
            "y": ("AI 目标世界坐标 Y", "AI target world Y coordinate"),
            "z": ("AI 目标世界坐标 Z", "AI target world Z coordinate"),
        },
    ),
    "sora.btl.reserve_damage_ratio": cmd(
        "为角色下一次伤害结算预设强制伤害量或修正值。",
        "Queue a forced damage amount override for a character's next hit resolution.",
        {
            "chara_id": _CID,
            "amount": ("预设的强制伤害数值", "Forced damage amount value"),
        },
    ),
    "sora.btl.chr_register_scraft_space": cmd(
        "将指定角色注册加入到当前已加载的 S 战技独立演出空间场景中。",
        "Register a character into the currently loaded S-Craft dedicated space scene.",
        {"chara_id": _CID},
    ),
    "sora.btl.high_light_ui": cmd(
        "在战斗教学或引导中弹出高亮提示框与按键指引，可配置是否等待确认关闭。",
        "Highlight a battle UI element with a tutorial button guide overlay.",
        {
            "mode": ("要高亮引导的界面区域或教学编号", "UI highlight / tutorial guide ID"),
            "dismiss_on_decide": ("是否等待玩家按下确认键关闭（非 0 等待确认）", "Wait for confirm input to dismiss (non-zero = wait)"),
        },
    ),
    "sora.btl.camera_rotate_for_attack": cmd(
        "将战斗镜头平滑旋转至适合展现指定角色发动攻击的正面/斜侧机位。",
        "Smoothly rotate the battle camera to an attack-framing angle for the specified character.",
        {
            "chara_id": _CID,
            "duration": _DUR,
        },
    ),
}
