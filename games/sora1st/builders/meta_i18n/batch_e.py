"""Batch E curated i18n docs: menu(15), item(16), savedata(17), portrait(18), screen(19),
avoice(20), mapjump(21), ui(22), quest(23), chrstatus(24), shop(25), game(27)."""

from __future__ import annotations

from . import cmd

_CID = ("目标角色 ID（支持 sora.chara.*）", "Target character ID (supports sora.chara.*)")
_DUR = ("插值过渡时长（秒，0 为立即生效）", "Transition duration in seconds (0 = immediate)")
_CURVE = ("缓动曲线类型（0 为线性，其余为缓入/缓出曲线）", "Easing curve type (0 = linear, others = ease-in/out)")
_MSLOT = ("菜单槽位编号", "Menu slot index")
_PID = ("立绘槽位编号", "Portrait slot ID")

COMMANDS = {
    # =========================================================================
    # Group 15: sora.menu (11 commands)
    # =========================================================================
    "sora.menu.create": cmd(
        "创建一个可交互的选项菜单实例并配置外观样式与可见行数。",
        "Create an interactive choice menu slot with style, visible rows, and font size.",
        {
            "slot": _MSLOT,
            "kind": ("菜单外观种类编号", "Menu style kind ID"),
            "visible_count": ("单页最大可见选项行数", "Maximum visible item rows per page"),
            "font_size": ("选项文字字号大小", "Item label font size"),
        },
    ),
    "sora.menu.additem": cmd(
        "向指定选项菜单追加一个可选项条目及其返回值。",
        "Append a selectable entry and its return value to a choice menu.",
        {
            "slot": _MSLOT,
            "text": ("选项显示文本", "Choice label text"),
            "value": ("选中该条目时返回的整数值", "Integer value returned when selected"),
        },
    ),
    "sora.menu.open": cmd(
        "在指定屏幕坐标处打开并显示已配置的选项菜单。",
        "Open and display a prepared choice menu at the given screen coordinates.",
        {
            "slot": _MSLOT,
            "x": ("菜单窗口屏幕横坐标 X", "Menu screen X position"),
            "y": ("菜单窗口屏幕纵坐标 Y", "Menu screen Y position"),
            "mode": ("打开与取消行为模式（如是否允许按取消键关闭）", "Open/cancel behavior mode (e.g. allow cancel)"),
            "script": ("附加交互回调脚本名（无回调传空字符串）", "Optional callback script name (empty if none)"),
        },
    ),
    "sora.menu.close": cmd(
        "关闭并销毁指定槽位的选项菜单。",
        "Close and release the choice menu in the specified slot.",
        {"slot": _MSLOT},
    ),
    "sora.menu.wait": cmd(
        "挂起当前线程，直到玩家在指定选项菜单中做出确认或取消选择，并返回所选项对应的值。",
        "Wait until the player confirms or cancels a choice menu, returning the selected item value.",
        {"slot": _MSLOT},
        r=("玩家选中条目对应的整数值（取消时返回菜单取消值）", "Selected item integer value (or cancel value)"),
    ),
    "sora.menu.is_canceled": cmd(
        "检查指定选项菜单上次操作是否由玩家按取消键关闭。",
        "Check whether the choice menu was dismissed by pressing cancel.",
        {"slot": _MSLOT},
        r=("玩家按取消键关闭菜单时返回 true", "True if the menu was canceled"),
    ),
    "sora.menu.disable_item": cmd(
        "禁用选项菜单中对应返回值的条目（不可选中）。",
        "Disable a choice menu item by its value so it cannot be selected.",
        {
            "slot": _MSLOT,
            "value": ("要禁用的条目返回值", "Item value to disable"),
        },
    ),
    "sora.menu.grayout_item": cmd(
        "将选项菜单中对应返回值的条目置灰显示（常用于提示条件未满足）。",
        "Gray out a choice menu item by its value.",
        {
            "slot": _MSLOT,
            "value": ("要置灰显示的条目返回值", "Item value to gray out"),
        },
    ),
    "sora.menu.set_cursor_pos": cmd(
        "设置选项菜单当前的光标默认选中位置。",
        "Set the initial or current cursor selection index of a choice menu.",
        {
            "slot": _MSLOT,
            "selected": ("目标选中索引或条目值", "Target cursor index or item value"),
        },
    ),
    "sora.menu.get_cursor_pos": cmd(
        "获取选项菜单当前光标所在的选中位置索引。",
        "Get the current cursor index of a choice menu.",
        {"slot": _MSLOT},
        r=("当前光标所在的索引位置", "Current cursor index"),
    ),
    "sora.menu.enable_update": cmd(
        "允许指定选项菜单在非阻塞状态下响应输入刷新。",
        "Enable per-frame input update for a choice menu slot.",
        {"slot": _MSLOT},
    ),

    # =========================================================================
    # Group 16: sora.item (9 commands)
    # =========================================================================
    "sora.item.add": cmd(
        "向玩家背包增加指定数量的道具（可选弹出获得提示通知）。",
        "Add a quantity of an item to the player's inventory, optionally showing an acquisition toast.",
        {
            "id": ("道具编号", "Item ID"),
            "count": ("增加的数量", "Quantity to add"),
            "notify": ("是否弹出右侧道具获得提示（非 0 显示通知，0 静默增加）", "Show UI acquisition notification (non-zero = show, 0 = silent)"),
        },
    ),
    "sora.item.sub": cmd(
        "从玩家背包扣除指定数量的道具。",
        "Remove a quantity of an item from the player's inventory.",
        {
            "id": ("道具编号", "Item ID"),
            "count": ("扣除的数量", "Quantity to remove"),
        },
    ),
    "sora.item.count_get": cmd(
        "查询玩家背包中当前持有的指定道具数量。",
        "Get the current inventory count of an item.",
        {"id": ("道具编号", "Item ID")},
        r=("当前持有的该道具数量", "Current held quantity of the item"),
    ),
    "sora.item.gold_add": cmd(
        "增加玩家当前持有的米拉。",
        "Add mira (currency) to the player's wallet.",
        {"amount": ("增加的米拉数额", "Amount of mira to add")},
    ),
    "sora.item.gold_sub": cmd(
        "扣除玩家当前持有的米拉（最低扣至 0）。",
        "Subtract mira (currency) from the player's wallet (clamped at 0).",
        {"amount": ("扣除的米拉数额", "Amount of mira to subtract")},
    ),
    "sora.item.gold_get": cmd(
        "获取玩家当前持有的米拉总额。",
        "Get the player's current mira balance.",
        r=("当前持有的米拉数量", "Current mira balance"),
    ),
    "sora.item.set_used": cmd(
        "将指定道具在存档图鉴中标记为已获得/已记录状态。",
        "Mark an item as obtained/recorded in save data item flags.",
        {"id": ("道具编号", "Item ID")},
    ),
    "sora.item.is_eat": cmd(
        "检查指定道具是否为料理配方且已被玩家习得/品尝记录。",
        "Check whether an item is a cooking recipe that has already been obtained/eaten.",
        {"id": ("道具编号", "Item ID")},
        r=("是已习得料理配方返回 1，否则返回 0", "1 if it is an obtained recipe, otherwise 0"),
    ),
    "sora.item.is_food": cmd(
        "检查指定道具是否属于料理配方类道具。",
        "Check whether an item is a cooking recipe item.",
        {"id": ("道具编号", "Item ID")},
        r=("属于料理配方返回 1，否则返回 0", "1 if the item is a cooking recipe, otherwise 0"),
    ),

    # =========================================================================
    # Group 17: sora.savedata (4 commands)
    # =========================================================================
    "sora.savedata.auto_save": cmd(
        "请求触发一次后台自动存档。",
        "Request an automatic save to the autosave slot.",
    ),
    "sora.savedata.open_menu": cmd(
        "打开手动存档界面并挂起等待，直到玩家完成存档或关闭界面。",
        "Open the save menu for the specified slot/mode and wait until it closes.",
        {"slot": ("目标存档槽位或存档模式编号", "Target save slot or mode ID")},
    ),
    "sora.savedata.capture_thumbnail": cmd(
        "立即截取当前游戏画面作为存档缩略图缓存。",
        "Capture the current game frame as the save-data thumbnail image.",
    ),
    "sora.savedata.auto_chapter_save": cmd(
        "触发章节节点专用备份存档，并挂起等待存档写入完成。",
        "Perform a chapter backup save to the special chapter slot and wait until complete.",
        {"chapter_id": ("章节备份存档序号（0~8）", "Chapter backup save index (0-8)")},
    ),

    # =========================================================================
    # Group 18: sora.portrait (10 commands)
    # =========================================================================
    "sora.portrait.create": cmd(
        "在指定立绘槽位加载一张 2D 插画/立绘贴图并设置初始位置与尺寸。",
        "Load a 2D portrait/illustration texture into a slot with initial position and size.",
        {
            "portrait_id": _PID,
            "path": ("立绘图片资源路径", "Portrait texture asset path"),
            "x": ("初始屏幕坐标 X", "Initial screen X position"),
            "y": ("初始屏幕坐标 Y", "Initial screen Y position"),
            "width": ("显示宽度", "Display width"),
            "height": ("显示高度", "Display height"),
            "centered": ("锚点对齐方式（非 0 以图片中心对齐，0 以左上角对齐）", "Anchor alignment (non-zero = center, 0 = top-left)"),
        },
    ),
    "sora.portrait.release": cmd(
        "卸载并释放指定槽位的 2D 立绘贴图资源。",
        "Release and destroy a loaded 2D portrait slot.",
        {"id": _PID},
    ),
    "sora.portrait.show": cmd(
        "将指定槽位的 2D 立绘设为可见显示状态。",
        "Make the specified 2D portrait visible.",
        {"id": _PID},
    ),
    "sora.portrait.hide": cmd(
        "隐藏指定槽位的 2D 立绘（保留资源不释放）。",
        "Hide the specified 2D portrait without releasing it.",
        {"id": _PID},
    ),
    "sora.portrait.set_color": cmd(
        "平滑调整指定 2D 立绘的 RGB 乘算色调。",
        "Interpolate the RGB color tint multiplier of a 2D portrait.",
        {
            "portrait_id": _PID,
            "red": ("红色乘数（1.0 为原色）", "Red multiplier (1.0 = neutral)"),
            "green": ("绿色乘数（1.0 为原色）", "Green multiplier (1.0 = neutral)"),
            "blue": ("蓝色乘数（1.0 为原色）", "Blue multiplier (1.0 = neutral)"),
            "duration": _DUR,
            "curve": _CURVE,
        },
    ),
    "sora.portrait.set_alpha": cmd(
        "平滑调整指定 2D 立绘的不透明度。",
        "Interpolate the opacity of a 2D portrait.",
        {
            "id": _PID,
            "alpha": ("目标不透明度（0.0 全透明，1.0 不透明）", "Target opacity (0.0 = invisible, 1.0 = opaque)"),
            "duration": _DUR,
            "curve": _CURVE,
        },
    ),
    "sora.portrait.set_top_most": cmd(
        "将指定 2D 立绘的绘制层级提到同层立绘最前方。",
        "Bring the specified 2D portrait to the front of its draw layer.",
        {"id": _PID},
    ),
    "sora.portrait.set_pos": cmd(
        "将指定 2D 立绘平滑移动到新的屏幕坐标位置。",
        "Interpolate the screen position of a 2D portrait.",
        {
            "id": _PID,
            "x": ("目标屏幕坐标 X", "Target screen X position"),
            "y": ("目标屏幕坐标 Y", "Target screen Y position"),
            "duration": _DUR,
            "curve": _CURVE,
        },
    ),
    "sora.portrait.set_scale": cmd(
        "平滑调整指定 2D 立绘的水平与垂直缩放比例。",
        "Interpolate the horizontal and vertical scale of a 2D portrait.",
        {
            "id": _PID,
            "x": ("水平缩放倍率（1.0 为原尺寸）", "Horizontal scale multiplier (1.0 = original)"),
            "y": ("垂直缩放倍率（1.0 为原尺寸）", "Vertical scale multiplier (1.0 = original)"),
            "duration": _DUR,
            "curve": _CURVE,
        },
    ),
    "sora.portrait.set_render_layer": cmd(
        "切换指定 2D 立绘所属的 UI 渲染层前后顺序（如对话框下方或上方）。",
        "Set the UI render layer order for a 2D portrait (e.g. behind or above dialogue boxes).",
        {
            "id": _PID,
            "kind": ("渲染层类型编号", "Render layer kind ID"),
        },
    ),

    # =========================================================================
    # Group 19: sora.screen (24 commands)
    # =========================================================================
    "sora.screen.blur_set_default": cmd(
        "将屏幕动态模糊平滑恢复为默认状态。",
        "Smoothly reset screen motion blur back to default.",
        {"duration": _DUR},
    ),
    "sora.screen.blur_set_camera": cmd(
        "开启基于相机运动的屏幕动态模糊效果，并配置深度范围与淡入淡出包络。",
        "Enable camera-driven motion blur with depth limits and fade envelope.",
        {
            "strength": ("模糊采样强度", "Blur sample strength"),
            "intensity": ("模糊混合不透明度", "Blur blend intensity"),
            "depth_start": ("模糊生效起始深度", "Near depth start"),
            "depth_end": ("模糊生效结束深度", "Far depth end"),
            "unused_mode": ("保留未使用模式参数", "Unused reserved mode parameter"),
            "fade_in": ("淡入时长（秒）", "Fade-in duration in seconds"),
            "sustain": ("持续维持时长（秒）", "Sustain duration in seconds"),
            "fade_out": ("淡出时长（秒）", "Fade-out duration in seconds"),
        },
    ),
    "sora.screen.blur_set_radial": cmd(
        "开启以屏幕或世界坐标点为中心的径向放射模糊（常用于爆发、冲击特写）。",
        "Enable radial zoom blur centered on a screen or world point (for impacts/bursts).",
        {
            "target_x": ("径向中心 X（屏幕归一化坐标或世界坐标）", "Radial center X (screen or world space)"),
            "target_y": ("径向中心 Y", "Radial center Y"),
            "target_z": ("径向中心 Z（世界坐标模式生效）", "Radial center Z (used in world space)"),
            "world_space": ("坐标空间（非 0 使用世界坐标，0 使用屏幕坐标）", "Coordinate space (non-zero = world, 0 = screen)"),
            "strength": ("放射模糊拉伸强度", "Radial blur stretch strength"),
            "intensity": ("模糊混合强度", "Blur blend intensity"),
            "radial_radius": ("中心清晰保护半径", "Clear center protection radius"),
            "radial_exp": ("径向边缘衰减指数", "Radial falloff exponent"),
            "fade_in": ("淡入时长（秒）", "Fade-in duration in seconds"),
            "sustain": ("持续维持时长（秒）", "Sustain duration in seconds"),
            "fade_out": ("淡出时长（秒）", "Fade-out duration in seconds"),
            "depth_start": ("生效起始深度", "Near depth start"),
            "depth_end": ("生效结束深度", "Far depth end"),
            "overlay_pass": ("是否叠加在后期通道之上（非 0 开启）", "Overlay pass flag (non-zero = overlay)"),
        },
    ),
    "sora.screen.blur_attach_chr": cmd(
        "开启中心点跟随指定角色（或其骨骼节点）移动的径向放射模糊。",
        "Enable radial blur whose focal center tracks a character or one of its bone nodes.",
        {
            "chara_id": _CID,
            "name": ("追踪的骨骼节点名（空串使用角色中心）", "Tracked bone node name (empty = actor center)"),
            "x": ("相对追踪节点的偏移 X", "Offset X relative to node"),
            "y": ("相对追踪节点的偏移 Y", "Offset Y relative to node"),
            "z": ("相对追踪节点的偏移 Z", "Offset Z relative to node"),
            "strength": ("放射模糊拉伸强度", "Radial blur stretch strength"),
            "intensity": ("模糊混合强度", "Blur blend intensity"),
            "radial_radius": ("中心清晰保护半径", "Clear center radius"),
            "radial_exp": ("径向边缘衰减指数", "Radial falloff exponent"),
            "fade_in": ("淡入时长（秒）", "Fade-in duration in seconds"),
            "hold": ("持续维持时长（秒）", "Hold duration in seconds"),
            "fade_out": ("淡出时长（秒）", "Fade-out duration in seconds"),
            "depth_start": ("生效起始深度", "Near depth start"),
            "depth_end": ("生效结束深度", "Far depth end"),
        },
    ),
    "sora.screen.blur_end": cmd(
        "在指定时长内淡出并关闭当前屏幕动态/径向模糊效果。",
        "Fade out and end any active screen motion or radial blur.",
        {"duration": _DUR},
    ),
    "sora.screen.dof_set_enable": cmd(
        "开启或关闭镜头 DOF 景深虚化后处理效果。",
        "Enable or disable camera Depth of Field (DOF) post-processing.",
        {"enabled": ("DOF 开关（非 0 开启，0 关闭）", "DOF enable switch (non-zero = on, 0 = off)")},
    ),
    "sora.screen.dof_set_blur_level": cmd(
        "平滑调整 DOF 焦外虚化的模糊程度。",
        "Interpolate the out-of-focus blur level of Depth of Field (DOF).",
        {
            "target": ("目标 DOF 虚化强度", "Target DOF blur level"),
            "duration": _DUR,
            "curve": _CURVE,
        },
    ),
    "sora.screen.dof_set_focus_camera_look": cmd(
        "将 DOF 对焦距离平滑切换为自动跟随相机注视点。",
        "Set Depth of Field (DOF) focus to track the camera's look-at point.",
        {
            "duration": _DUR,
            "curve": _CURVE,
        },
    ),
    "sora.screen.dof_set_focus_chr": cmd(
        "将 DOF 焦点对准指定角色（或其骨骼节点），可选择是否持续追焦。",
        "Focus Depth of Field (DOF) on a character (or bone node), optionally tracking continuously.",
        {
            "chara_id": _CID,
            "node_name": ("对焦骨骼节点名（空串使用角色中心）", "Focus bone node name (empty = actor center)"),
            "offset_x": ("相对节点偏移 X", "Local offset X"),
            "offset_y": ("相对节点偏移 Y", "Local offset Y"),
            "offset_z": ("相对节点偏移 Z", "Local offset Z"),
            "follow": ("是否持续追踪角色移动（非 0 持续追焦，0 仅当前对焦）", "Continuous focus tracking (non-zero = follow, 0 = one-shot)"),
            "duration": _DUR,
            "curve": _CURVE,
        },
    ),
    "sora.screen.dof_set_focus_pos": cmd(
        "将 DOF 焦点平滑对准指定的世界空间坐标点。",
        "Focus Depth of Field (DOF) on a fixed world-space position.",
        {
            "x": ("焦点世界坐标 X", "Focus world X coordinate"),
            "y": ("焦点世界坐标 Y", "Focus world Y coordinate"),
            "z": ("焦点世界坐标 Z", "Focus world Z coordinate"),
            "duration": _DUR,
            "curve": _CURVE,
        },
    ),
    "sora.screen.dof_set_focus_range": cmd(
        "平滑设置 DOF 清晰合焦区间的近端与远端范围宽度。",
        "Interpolate the sharp focus band near/far range of Depth of Field (DOF).",
        {
            "start": ("近端清晰区间偏移", "Near focus range margin"),
            "end_val": ("远端清晰区间偏移", "Far focus range margin"),
            "duration": _DUR,
            "curve": _CURVE,
        },
    ),
    "sora.screen.monotone_set_intensity": cmd(
        "平滑调整画面单色/回忆滤镜的混合强度（0.0 原色，1.0 完全单色）。",
        "Interpolate the monotone / flashback screen filter intensity (0.0 = normal, 1.0 = full monotone).",
        {
            "target": ("目标单色滤镜强度（0.0~1.0）", "Target monotone intensity (0.0 to 1.0)"),
            "duration": _DUR,
            "curve": _CURVE,
        },
    ),
    "sora.screen.monotone_set_mul_color": cmd(
        "设置画面单色滤镜的乘算染色（如怀旧棕褐色调 RGB）。",
        "Set the multiplicative RGB tint color of the monotone screen filter (e.g. sepia).",
        {
            "red": ("红色分量", "Red component"),
            "green": ("绿色分量", "Green component"),
            "blue": ("蓝色分量", "Blue component"),
        },
    ),
    "sora.screen.monotone_set_add_color": cmd(
        "设置画面单色滤镜的叠加增亮颜色（RGB）。",
        "Set the additive RGB tint color of the monotone screen filter.",
        {
            "red": ("红色分量", "Red component"),
            "green": ("绿色分量", "Green component"),
            "blue": ("蓝色分量", "Blue component"),
        },
    ),
    "sora.screen.negaposi_set_intensity": cmd(
        "平滑调整画面反相（负片/色相反转）后处理滤镜的强度。",
        "Interpolate the negative/inverted-color post-process filter intensity.",
        {
            "target": ("目标反相滤镜强度（0.0~1.0）", "Target negative filter intensity (0.0 to 1.0)"),
            "duration": _DUR,
            "curve": _CURVE,
        },
    ),
    "sora.screen.map_mask_set_intensity": cmd(
        "平滑调整地图背景遮罩（压暗背景以突出前景角色）的混合强度。",
        "Interpolate the map background mask intensity (dims scenery behind foreground characters).",
        {
            "target": ("目标背景遮罩强度（0.0~1.0）", "Target map mask intensity (0.0 to 1.0)"),
            "duration": _DUR,
            "curve": _CURVE,
        },
    ),
    "sora.screen.map_mask_set_color": cmd(
        "设置地图背景遮罩的填充颜色（RGB）。",
        "Set the RGB fill color of the map background mask.",
        {
            "red": ("红色分量", "Red component"),
            "green": ("绿色分量", "Green component"),
            "blue": ("蓝色分量", "Blue component"),
        },
    ),
    "sora.screen.pause_filter_on": cmd(
        "开启画面暂停/回忆定格模糊滤镜。",
        "Enable the pause/freeze screen blur filter.",
        {
            "duration": _DUR,
            "curve": _CURVE,
        },
    ),
    "sora.screen.pause_filter_off": cmd(
        "淡出并关闭画面暂停/定格模糊滤镜。",
        "Fade out and disable the pause/freeze screen blur filter.",
        {"duration": _DUR},
    ),
    "sora.screen.dof_set_near_fade_exp": cmd(
        "平滑调整 DOF 近景虚化的过渡衰减指数。",
        "Interpolate the near-field blur falloff exponent of Depth of Field (DOF).",
        {
            "value": ("近景虚化衰减指数", "Near blur falloff exponent"),
            "duration": _DUR,
            "curve": _CURVE,
        },
    ),
    "sora.screen.dof_set_far_fade_exp": cmd(
        "平滑调整 DOF 远景虚化的过渡衰减指数。",
        "Interpolate the far-field blur falloff exponent of Depth of Field (DOF).",
        {
            "value": ("远景虚化衰减指数", "Far blur falloff exponent"),
            "duration": _DUR,
            "curve": _CURVE,
        },
    ),
    "sora.screen.blur_set_line": cmd(
        "开启沿指定角度定向拉伸的线性动态模糊（常用于高速斩击、疾驰演出）。",
        "Enable directional linear motion blur at a specified angle (for high-speed slashes/dashes).",
        {
            "target_x": ("参考点坐标 X", "Reference point X"),
            "target_y": ("参考点坐标 Y", "Reference point Y"),
            "target_z": ("参考点坐标 Z", "Reference point Z"),
            "angle": ("模糊方向角度（度）", "Blur streak direction angle in degrees"),
            "strength": ("模糊拉伸强度", "Blur stretch strength"),
            "intensity": ("模糊混合强度", "Blur blend intensity"),
            "fade_in": ("淡入时长（秒）", "Fade-in duration in seconds"),
            "sustain": ("持续维持时长（秒）", "Sustain duration in seconds"),
            "fade_out": ("淡出时长（秒）", "Fade-out duration in seconds"),
            "depth_start": ("生效起始深度", "Near depth start"),
            "depth_end": ("生效结束深度", "Far depth end"),
        },
    ),
    "sora.screen.is_pause_filter_active": cmd(
        "检查当前是否已启用屏幕暂停/定格滤镜。",
        "Check whether the screen pause filter is currently active.",
        r=("暂停滤镜处于激活状态时返回 true", "True if the pause screen filter is active"),
    ),
    "sora.screen.set_ui_vfx_low_resolution": cmd(
        "切换 UI 特效渲染是否使用低分辨率缓冲模式（性能优化或风格控制）。",
        "Toggle low-resolution rendering mode for UI VFX.",
        {"enabled": ("低分辨率模式开关（非 0 开启，0 关闭）", "Low-resolution mode switch (non-zero = on, 0 = off)")},
    ),

    # =========================================================================
    # Group 20: sora.avoice (5 commands)
    # =========================================================================
    "sora.avoice.play": cmd(
        "请求播放指定编号的地图 Active Voice 对话。",
        "Request playback of a specific field Active Voice dialogue by ID.",
        {
            "avoice_id": ("Active Voice 条目编号", "Active Voice entry ID"),
            "unused_opt": ("是否检查触发标志位等附加选项", "Flag check / playback option"),
        },
    ),
    "sora.avoice.wait": cmd(
        "挂起当前线程，直到指定编号（或任意）Active Voice 在播放队列中结束。",
        "Wait until the specified Active Voice ID (or any, if 0) finishes playing.",
        {"avoice_id": ("要等待的 Active Voice 编号（0 表示等待队列全部播完）", "Active Voice ID to wait for (0 = wait for all queued)")},
    ),
    "sora.avoice.play_general": cmd(
        "按情景类别自动挑选并触发一条通用 Active Voice（如开箱、发现地点、天气变化）。",
        "Trigger a contextual generic Active Voice by category (e.g. chest, discovery, idle).",
        {
            "kind": ("通用 Active Voice 情景类别编号", "Generic Active Voice category ID"),
            "options": ("触发条件选项参数", "Trigger option flags"),
        },
        r=("成功受理播放请求时返回 true", "True if an Active Voice request was accepted"),
    ),
    "sora.avoice.clear": cmd(
        "立即中止当前播放并清空所有排队中的 Active Voice。",
        "Stop and clear all playing and queued Active Voice lines.",
    ),
    "sora.avoice.is_play": cmd(
        "检查指定编号的 Active Voice 当前是否仍在播放或排队中。",
        "Check whether an Active Voice ID is currently playing or queued.",
        {"avoice_id": ("待查询的 Active Voice 编号（0 检查是否有任意 Active Voice）", "Active Voice ID to check (0 = any active voice)")},
        r=("仍在播放或排队中时返回 true", "True if the Active Voice is playing or queued"),
    ),

    # =========================================================================
    # Group 21: sora.mapjump (9 commands)
    # =========================================================================
    "sora.mapjump.register_spot_by_region": cmd(
        "按大区编号批量解锁该区域内的全部快速移动传送点。",
        "Unlock all fast-travel spots belonging to a region ID.",
        {"region_id": ("区域（大区）编号", "Region ID")},
    ),
    "sora.mapjump.unregister_spot": cmd(
        "取消已解锁的指定快速移动传送点。",
        "Unregister (lock) a fast-travel spot by ID.",
        {"spot_id": ("传送点编号", "Fast-travel spot ID")},
    ),
    "sora.mapjump.set_grayout": cmd(
        "将指定快速移动传送点设为临时不可用（置灰状态）。",
        "Temporarily gray out (disable) a fast-travel spot.",
        {"spot_id": ("传送点编号", "Fast-travel spot ID")},
    ),
    "sora.mapjump.set_grayout_by_region": cmd(
        "按大区编号批量将该区域内的全部传送点设为置灰不可用状态。",
        "Gray out (disable) all fast-travel spots belonging to a region ID.",
        {"region_id": ("区域（大区）编号", "Region ID")},
    ),
    "sora.mapjump.reset_grayout": cmd(
        "解除指定快速移动传送点的置灰不可用状态。",
        "Clear the grayed-out state of a fast-travel spot.",
        {"spot_id": ("传送点编号", "Fast-travel spot ID")},
    ),
    "sora.mapjump.reset_grayout_by_area": cmd(
        "按片区编号批量解除该片区内全部传送点的置灰不可用状态。",
        "Clear the grayed-out state of all fast-travel spots in an area ID.",
        {"area_id": ("片区编号", "Area ID")},
    ),
    "sora.mapjump.select_map": cmd(
        "在快速移动地图界面中预先高亮选中指定传送点。",
        "Pre-select a fast-travel spot in the map jump UI.",
        {"spot_id": ("传送点编号", "Fast-travel spot ID")},
    ),
    "sora.mapjump.register_notify": cmd(
        "在界面上弹出新快速移动传送点已解锁的通知提示。",
        "Display the UI notification for newly unlocked fast-travel spots.",
    ),
    "sora.mapjump.reset_states": cmd(
        "重置快速移动系统的临时禁用与界面状态。",
        "Reset temporary fast-travel restriction and UI states.",
    ),

    # =========================================================================
    # Group 22: sora.ui (20 commands)
    # =========================================================================
    "sora.ui.open_cinema_frame": cmd(
        "打开剧情演出用的 Cinema Frame（上下电影黑边）。",
        "Open top and bottom cinema letterbox bars for cutscenes.",
    ),
    "sora.ui.close_cinema_frame": cmd(
        "收起并关闭 Cinema Frame（上下电影黑边）。",
        "Close the cinema letterbox bars.",
    ),
    "sora.ui.wait_button": cmd(
        "在屏幕指定位置显示按键继续图标，挂起等待玩家按下确认或关闭键后淡出并播音效。",
        "Show a continue prompt at screen coordinates, wait for player input, then play SE and fade out.",
        {
            "x": ("提示图标屏幕坐标 X", "Prompt icon screen X"),
            "y": ("提示图标屏幕坐标 Y", "Prompt icon screen Y"),
            "show_icon": ("是否显示按键提示图标（非 0 显示，0 隐藏仅等按键）", "Show prompt icon (non-zero = show, 0 = hidden wait)"),
            "se_id": ("玩家按键确认后播放的音效编号", "Sound effect ID played on confirm"),
            "text": ("提示附加文字（空串使用默认提示）", "Optional prompt label text (empty = default)"),
        },
    ),
    "sora.ui.create_cutin": cmd(
        "创建一个离屏渲染 Cutin 窗口（如通信画中画、切入特写窗）。",
        "Create an offscreen-rendered cut-in view window (e.g. comms inset or close-up).",
        {
            "id": ("Cutin 窗口槽位编号", "Cut-in window slot ID"),
            "size": ("Cutin 缓冲尺寸规格编号", "Render buffer size preset ID"),
            "offscreen_id": ("绑定的离屏渲染视图编号", "Offscreen renderer view index"),
        },
    ),
    "sora.ui.set_cutin_vertex": cmd(
        "平滑调整 Cutin 窗口四个顶点之一的屏幕坐标（支持梯形/斜切分镜）。",
        "Interpolate the screen coordinates of one corner vertex of a cut-in window (supports skewed panels).",
        {
            "id": ("Cutin 窗口槽位编号", "Cut-in window slot ID"),
            "corner": ("顶点索引（0~3 对应四个角）", "Corner vertex index (0-3)"),
            "x": ("目标顶点屏幕坐标 X", "Target corner screen X"),
            "y": ("目标顶点屏幕坐标 Y", "Target corner screen Y"),
            "duration": _DUR,
            "curve": _CURVE,
        },
    ),
    "sora.ui.cutin_add_chr": cmd(
        "将指定角色加入到 Cutin 窗口的离屏渲染角色列表中。",
        "Add a character actor to be rendered inside a cut-in window's offscreen view.",
        {
            "id": ("Cutin 窗口槽位编号", "Cut-in window slot ID"),
            "chara_id": _CID,
        },
    ),
    "sora.ui.open_cutin": cmd(
        "以指定过渡时长打开并展示 Cutin 窗口。",
        "Open and animate a cut-in window into view.",
        {
            "id": ("Cutin 窗口槽位编号", "Cut-in window slot ID"),
            "seconds": ("展开动画时长（秒）", "Open transition duration in seconds"),
        },
    ),
    "sora.ui.close_cutin": cmd(
        "以指定过渡时长收起并关闭 Cutin 窗口。",
        "Close and animate a cut-in window out of view.",
        {
            "id": ("Cutin 窗口槽位编号", "Cut-in window slot ID"),
            "seconds": ("收起动画时长（秒）", "Close transition duration in seconds"),
        },
    ),
    "sora.ui.move_cutin": cmd(
        "平滑平移整个 Cutin 窗口到新的屏幕坐标位置。",
        "Interpolate the overall screen position of a cut-in window.",
        {
            "id": ("Cutin 窗口槽位编号", "Cut-in window slot ID"),
            "x": ("目标屏幕坐标 X", "Target screen X"),
            "y": ("目标屏幕坐标 Y", "Target screen Y"),
            "duration": _DUR,
            "curve": _CURVE,
        },
    ),
    "sora.ui.show_help": cmd(
        "弹出显示指定的图文教学/帮助窗口。",
        "Display a tutorial / help popup window by ID.",
        {
            "id": ("帮助教学条目编号", "Help / tutorial entry ID"),
            "battle_help": ("是否为战斗专用教学样式（非 0 战斗样式，0 常规样式）", "Battle-help style flag (non-zero = battle style, 0 = standard)"),
            "x": ("窗口位置偏移 X", "Window X offset"),
            "y": ("窗口位置偏移 Y", "Window Y offset"),
        },
    ),
    "sora.ui.set_cutin_back_color": cmd(
        "设置 Cutin 窗口离屏渲染缓冲区的背景清屏颜色与透明度开关。",
        "Set the background clear RGB color and transparency flag of a cut-in window.",
        {
            "cutin_id": ("Cutin 窗口槽位编号", "Cut-in window slot ID"),
            "red": ("背景红色分量（0.0~1.0）", "Background red (0.0 to 1.0)"),
            "green": ("背景绿色分量（0.0~1.0）", "Background green (0.0 to 1.0)"),
            "blue": ("背景蓝色分量（0.0~1.0）", "Background blue (0.0 to 1.0)"),
            "transparent": ("背景透明开关（非 0 透明背景，0 不透明纯色背景）", "Transparent background flag (non-zero = transparent, 0 = opaque)"),
        },
    ),
    "sora.ui.set_cutin_alpha": cmd(
        "平滑调整 Cutin 窗口的整体不透明度。",
        "Interpolate the overall opacity of a cut-in window.",
        {
            "cutin_id": ("Cutin 窗口槽位编号", "Cut-in window slot ID"),
            "alpha": ("目标不透明度（0.0 全透明，1.0 不透明）", "Target opacity (0.0 = invisible, 1.0 = opaque)"),
            "duration": _DUR,
            "curve": _CURVE,
        },
    ),
    "sora.ui.is_help_unlock": cmd(
        "查询指定编号的帮助教学条目是否已在存档中解锁。",
        "Check whether a help / tutorial entry is already unlocked in save data.",
        {"id": ("帮助教学条目编号", "Help / tutorial entry ID")},
        r=("已解锁返回 1，未解锁返回 0", "1 if unlocked, otherwise 0"),
    ),
    "sora.ui.help_unlock": cmd(
        "在存档中解锁指定编号的帮助教学条目（可选弹出解锁提示横幅）。",
        "Unlock a help / tutorial entry in save data, optionally announcing it.",
        {
            "id": ("帮助教学条目编号", "Help / tutorial entry ID"),
            "announce": ("是否弹出新教学解锁提示（非 0 显示提示）", "Show unlock notification banner (non-zero = show)"),
        },
    ),
    "sora.ui.show_realtime_help": cmd(
        "在画面角落显示不打断操作的实时悬浮教学提示。",
        "Show a non-blocking real-time tutorial hint overlay.",
        {"id": ("实时教学提示条目编号", "Real-time help hint ID")},
    ),
    "sora.ui.close_realtime_help": cmd(
        "关闭当前正在显示的实时悬浮教学提示。",
        "Close the currently visible real-time tutorial hint overlay.",
    ),
    "sora.ui.mapname_effect": cmd(
        "播放区域地名展示演出横幅（带文字与持续时长）。",
        "Play a location/map-name banner visual effect.",
        {
            "name": ("要展示的地名纹理或标识名称", "Map name visual asset or label key"),
            "x": ("显示位置偏移 X", "Display X offset"),
            "y": ("显示位置偏移 Y", "Display Y offset"),
            "duration": ("展示持续时长（秒）", "Display duration in seconds"),
        },
    ),
    "sora.ui.mapname_effect_wait": cmd(
        "挂起当前线程，直到当前的地名展示横幅演出播放完毕。",
        "Wait until the active map-name banner effect finishes.",
    ),
    "sora.ui.set_cutin_dynamic_resolution": cmd(
        "配置 Cutin 窗口离屏渲染的分辨率缩放比例与渲染预算。",
        "Configure the offscreen render resolution scale and budget for a cut-in window.",
        {
            "id": ("Cutin 窗口槽位编号", "Cut-in window slot ID"),
            "scale": ("渲染分辨率缩放倍率", "Render resolution scale multiplier"),
            "budget": ("动态分辨率调节预算参数", "Dynamic resolution budget parameter"),
        },
    ),
    "sora.ui.show_tips": cmd(
        "在画面上弹出一条定时自动消失的 Tips 提示横幅。",
        "Display a timed gameplay tip banner on screen.",
        {
            "id": ("Tips 条目编号", "Tip entry ID"),
            "seconds": ("显示持续时长（秒）", "Display duration in seconds"),
        },
    ),

    # =========================================================================
    # Group 23: sora.quest (12 commands)
    # =========================================================================
    "sora.quest.set_flag": cmd(
        "为指定游击士任务追加一条已完成的阶段步骤记录（更新手册文字）。",
        "Record a completed progress step on a Bracer quest (updates quest notebook log).",
        {
            "index": ("任务编号", "Quest ID"),
            "step": ("要追加的步骤序号（0~31）", "Step index to record (0-31)"),
        },
    ),
    "sora.quest.set_state": cmd(
        "为指定游击士任务置位状态标志位（如接取、进行中、已完成等）。",
        "Set state flag bits on a quest (e.g. accepted, active, completed).",
        {
            "index": ("任务编号（传 9998 表示批量作用于全部标题任务）", "Quest ID (9998 applies to all title quests)"),
            "flags": ("要置位的任务状态标志位掩码", "Quest state flag bitmask to set"),
        },
    ),
    "sora.quest.set_add_bp": cmd(
        "为指定游击士任务追加额外的奖励 BP（游击士点数）加成。",
        "Add bonus Bracer Points (BP) to a quest's completion reward.",
        {
            "index": ("任务编号", "Quest ID"),
            "amount": ("追加的奖励 BP 数值", "Bonus BP amount to add"),
        },
    ),
    "sora.quest.check_state": cmd(
        "检测指定任务的状态标志位是否包含目标位掩码。",
        "Test whether a quest's state flags match the specified bitmask.",
        {
            "index": ("任务编号", "Quest ID"),
            "bits": ("待检测的任务状态标志位掩码", "Quest state flag bitmask to test"),
        },
        r=("任一目标状态位已置位返回 1，否则返回 0", "1 if any masked quest state flag is set, otherwise 0"),
    ),
    "sora.quest.open_report": cmd(
        "打开游击士协会任务报告结算界面（可显式列出要结算的任务，不传则自动收集已完成任务）。",
        "Open the Bracer Guild quest report screen (for listed quest IDs, or all completed quests if omitted).",
        {"voice_param": ("结算演出使用的语音参数编号", "Report voice parameter ID")},
        v=(
            "0 个或多个指定结算的 quest_id 整数列表；传入时仅结算这些任务（并自动置为进行中状态），全部省略时自动收集所有已完成的可报告任务",
            "Zero or more integer quest IDs to report explicitly; if omitted, all completed reportable quests are collected automatically",
        ),
    ),
    "sora.quest.report_wait_close": cmd(
        "挂起当前线程，直到游击士任务报告结算界面关闭并返回结算结果。",
        "Wait until the quest report UI closes and return its result code.",
        r=("任务报告界面的返回结果值", "Quest report result value"),
    ),
    "sora.quest.check_open": cmd(
        "打开游击士协会委托告示板界面。",
        "Open the Bracer Guild quest notice board UI.",
    ),
    "sora.quest.check_wait_close": cmd(
        "挂起当前线程，直到委托告示板界面关闭。",
        "Wait until the quest notice board UI closes.",
    ),
    "sora.quest.get_add_bp": cmd(
        "查询指定任务当前已累计的额外奖励 BP 数值。",
        "Get the accumulated bonus BP currently recorded for a quest.",
        {"index": ("任务编号", "Quest ID")},
        r=("已累计的额外奖励 BP 数值", "Accumulated bonus BP value"),
    ),
    "sora.quest.get_report_voiceid": cmd(
        "根据结算结果类别与模式查询任务报告时应播放的评价语音编号。",
        "Select the appropriate voice ID for a quest report based on category and mode.",
        {
            "id": ("基础语音组编号", "Base report voice ID"),
            "kind": ("任务评价或阶位类别编号", "Report evaluation category ID"),
            "mode": ("语音挑选模式", "Voice selection mode"),
        },
        r=("选中的报告语音编号", "Selected report voice ID"),
    ),
    "sora.quest.check_reportable": cmd(
        "检查玩家当前是否存在至少一个已完成且待向协会报告的任务。",
        "Check whether any completed quests are ready to report at the guild.",
        r=("存在可报告任务返回非 0，否则返回 0", "Non-zero if reportable quests exist, otherwise 0"),
    ),
    "sora.quest.end_management": cmd(
        "刷新并同步全部任务的期限、自动失败与状态更新。",
        "Run quest manager state refresh and expiration updates.",
    ),

    # =========================================================================
    # Group 24: sora.chrstatus (16 commands)
    # =========================================================================
    "sora.chrstatus.set": cmd(
        "修改指定角色（或全队/全部存档角色）的存档属性数值（如等级、HP、EP、CP、经验值等）。",
        "Set a saved character stat value (level, HP, EP, CP, EXP, etc.) for a character or party.",
        {
            "chara_id": ("目标角色 ID（支持队伍槽号、全队与全部角色特殊值）", "Target character ID (supports party slots and party/all constants)"),
            "kind": ("要修改的属性种类编号（如等级、HP、EP、CP 等）", "Stat kind ID (level, HP, EP, CP, etc.)"),
            "value": ("要写入的目标数值或模式值", "Target stat value"),
        },
    ),
    "sora.chrstatus.clear_craft": cmd(
        "清空指定角色已习得的全部战技列表。",
        "Clear all learned crafts from a character's saved status.",
        {"chara_id": _CID},
    ),
    "sora.chrstatus.add_craft": cmd(
        "让指定角色习得一条新的战技或 S 战技。",
        "Teach a craft or S-Craft to a character.",
        {
            "chara_id": _CID,
            "craft_id": ("战技编号", "Craft skill ID"),
        },
        r=("成功添加战技时返回 true", "True if the craft was added"),
    ),
    "sora.chrstatus.full_craft": cmd(
        "按角色当前等级自动补全其应已习得的全部战技。",
        "Grant a character all crafts unlocked up to their current level.",
        {"chara_id": _CID},
    ),
    "sora.chrstatus.check_arts": cmd(
        "检查指定角色当前是否已装配并可用指定的导力魔法。",
        "Check whether a character currently has access to a specific orbment art.",
        {
            "chara_id": _CID,
            "item_id": ("魔法编号", "Arts skill ID"),
        },
        r=("角色拥有该魔法时返回 true", "True if the character has the art"),
    ),
    "sora.chrstatus.set_equip": cmd(
        "为指定角色穿戴装备到对应装备栏位（可选不消耗背包库存）。",
        "Equip an item into a character's equipment slot (optionally without consuming inventory).",
        {
            "chara_id": _CID,
            "slot": ("装备栏位编号（武器、防具、鞋、饰品等）", "Equipment slot index (weapon, armor, boots, accessory)"),
            "id": ("装备道具编号", "Equipment item ID"),
            "free": ("是否免费赠送装上（非 0 不扣背包，0 从背包取用）", "Grant free flag (non-zero = do not consume inventory, 0 = use inventory)"),
        },
    ),
    "sora.chrstatus.reset_equip": cmd(
        "卸下指定角色某个装备栏位上的装备。",
        "Unequip the item from a character's equipment slot.",
        {
            "chara_id": _CID,
            "slot": ("装备栏位编号", "Equipment slot index"),
        },
    ),
    "sora.chrstatus.check_equip": cmd(
        "检查指定角色身上是否正装备着指定道具编号的装备。",
        "Check whether a character currently has a specific item equipped.",
        {
            "chara_id": _CID,
            "value": ("装备道具编号", "Equipment item ID to check"),
        },
        r=("已装备该道具时返回 true", "True if the item is equipped"),
    ),
    "sora.chrstatus.set_quartz": cmd(
        "为指定角色的战术导力器孔位镶嵌结晶回路（可选不消耗背包库存）。",
        "Install a quartz into a character's orbment slot (optionally without consuming inventory).",
        {
            "chara_id": _CID,
            "slot": ("导力器结晶孔索引（0 起）", "Orbment quartz slot index (0-based)"),
            "id": ("结晶回路道具编号", "Quartz item ID"),
            "free": ("是否免费镶嵌（非 0 不扣背包，0 从背包取用）", "Grant free flag (non-zero = do not consume inventory, 0 = use inventory)"),
        },
    ),
    "sora.chrstatus.reset_quartz": cmd(
        "拆下指定角色战术导力器某孔位中的结晶回路。",
        "Remove the quartz from a character's orbment slot.",
        {
            "chara_id": _CID,
            "slot": ("导力器结晶孔索引（0 起）", "Orbment quartz slot index (0-based)"),
        },
    ),
    "sora.chrstatus.check_quartz": cmd(
        "检查指定角色的战术导力器中是否镶嵌了指定编号的结晶回路。",
        "Check whether a character's orbment currently has a specific quartz installed.",
        {
            "chara_id": _CID,
            "value": ("结晶回路道具编号", "Quartz item ID to check"),
        },
        r=("已镶嵌该结晶回路时返回 true", "True if the quartz is installed"),
    ),
    "sora.chrstatus.set_quartz_slot_level": cmd(
        "设置指定角色单个导力器结晶孔的开封等级状态。",
        "Set the unlock level state of an individual orbment slot on a character.",
        {
            "chara_id": _CID,
            "slot": ("导力器结晶孔索引（0 起）", "Orbment slot index (0-based)"),
            "state": ("目标开封等级（0 未开封、1 及以上为已开封等级）", "Target slot unlock level (0 = locked, 1+ = unlocked tier)"),
            "force": ("是否允许降级覆盖已有更高等级（非 0 强制覆盖）", "Force overwrite even if lowering level (non-zero = force)"),
        },
    ),
    "sora.chrstatus.get_quartz_slot_level": cmd(
        "查询指定角色单个导力器结晶孔当前的开封等级。",
        "Get the current unlock level of an individual orbment slot on a character.",
        {
            "chara_id": ("目标角色 ID（不换算队伍槽位）", "Target character ID (direct ID, not party slot)"),
            "index": ("导力器结晶孔索引（0~5）", "Orbment slot index (0-5)"),
        },
        r=("该结晶孔的开封等级（越界或角色不存在时返回 0）", "Slot unlock level (0 if out of range or missing)"),
    ),
    "sora.chrstatus.set_quartz_slot_level_table": cmd(
        "按角色默认配置表批量初始化导力器各结晶孔的开封状态。",
        "Apply the default orbment slot unlock table to a character.",
        {
            "chara_id": _CID,
            "force": ("是否强制覆盖现有孔位等级（非 0 强制覆盖）", "Force overwrite existing slot levels (non-zero = force)"),
        },
    ),
    "sora.chrstatus.get": cmd(
        "读取指定角色的存档能力与状态数值（如等级、HP、EP、CP、经验值等）。",
        "Get a saved character stat value (level, HP, EP, CP, EXP, etc.).",
        {
            "chara_id": _CID,
            "kind": ("要查询的属性种类编号", "Stat kind ID to query"),
        },
        r=("查询到的角色属性整数值", "Queried integer stat value"),
    ),
    "sora.chrstatus.set_sbreak_craft": cmd(
        "设置指定角色按下 S-Break 时默认发动的 S 战技。",
        "Set the default S-Craft bound to a character's S-Break.",
        {
            "chara_id": _CID,
            "skill_id": ("目标 S 战技编号", "Target S-Craft skill ID"),
        },
    ),

    # =========================================================================
    # Group 25: sora.shop (10 commands)
    # =========================================================================
    "sora.shop.execute": cmd(
        "以当前对话角色为店主启动指定商店流程与商店脚本线程。",
        "Launch a shop session by shop ID with the active speaker as shopkeeper.",
        {
            "shop_id": ("商店表编号", "Shop table ID"),
            "slot": ("运行商店脚本的线程槽编号", "Thread slot index for shop execution"),
            "use_layer4": ("商店模式标志（非 0 使用模式 4，0 使用常规模式 1）", "Shop mode flag (non-zero = mode 4, 0 = standard mode 1)"),
        },
    ),
    "sora.shop.open": cmd(
        "打开商店交互菜单界面并挂起等待，直到菜单进入关闭流程。",
        "Open the shop menu UI and wait until it begins closing.",
    ),
    "sora.shop.close": cmd(
        "关闭当前商店菜单并恢复道具获得记录图层。",
        "Close the active shop menu and restore the item-log UI layer.",
    ),
    "sora.shop.wait_close": cmd(
        "挂起当前线程，直到商店菜单动画完全收起关闭。",
        "Wait until the shop menu is completely closed.",
    ),
    "sora.shop.apply_camera": cmd(
        "关闭地图相机碰撞并将镜头立即切换至商店表配置的专属机位。",
        "Disable field camera collision and snap the camera to the shop's configured viewpoint.",
        {"unused_opt": ("保留未使用选项参数", "Unused reserved option parameter")},
    ),
    "sora.shop.change_voice": cmd(
        "覆盖当前商店在玩家离开关店时播放的店主告别语音。",
        "Override the shopkeeper's closing/farewell voice ID for the active shop.",
        {
            "unused_opt": ("保留未使用选项参数", "Unused reserved option parameter"),
            "voice_id": ("关店告别语音编号", "Closing farewell voice ID"),
        },
    ),
    "sora.shop.get_flag": cmd(
        "查询商店表中指定商店编号对应的属性标志位。",
        "Get the attribute flag bits defined for a shop ID in the shop table.",
        {"shop_id": ("商店表编号", "Shop table ID")},
        r=("商店属性标志位（未找到时返回 0）", "Shop attribute flags (0 if not found)"),
    ),
    "sora.shop.get_guest_chara": cmd(
        "获取当前商店界面关联的第三店员/客座角色 ID（无则返回 65535）。",
        "Get the guest/assistant character ID registered for the active shop (65535 if none).",
        r=("关联角色 ID（无则返回 65535）", "Associated character ID, or 65535 if none"),
    ),
    "sora.shop.get_action": cmd(
        "获取玩家在本次光顾商店期间执行过的操作标志位（如是否购买、出售、改造等）。",
        "Get the bitmask of actions performed by the player during the current shop visit.",
        r=("商店操作行为标志位掩码（商店未打开时返回 0）", "Shop action bitmask (0 if shop menu is absent)"),
    ),
    "sora.shop.set_action": cmd(
        "向当前商店的操作行为标志位中手动追加指定状态位。",
        "Set additional action flag bits on the active shop menu.",
        {"bits": ("要置位的商店行为标志位掩码", "Shop action flag bitmask to set")},
    ),

    # =========================================================================
    # Group 27: sora.game (12 commands)
    # =========================================================================
    "sora.game.return_to_title": cmd(
        "保存通关计数并请求返回游戏标题界面，同时停止当前脚本线程。",
        "Save clear-count metadata, return to the title screen, and stop the current thread.",
    ),
    "sora.game.end_uds_activity": cmd(
        "结束平台 UDS Activity 追踪（主机平台兼容接口，当前版本为空操作）。",
        "End a platform UDS activity card (console compatibility stub; no-op here).",
        {"activity_id": ("UDS Activity 标识字符串", "Platform activity identifier string")},
    ),
    "sora.game.start_uds_activity": cmd(
        "开始平台 UDS Activity 追踪（主机平台兼容接口，当前版本为空操作）。",
        "Start a platform UDS activity card (console compatibility stub; no-op here).",
        {"activity_id": ("UDS Activity 标识字符串", "Platform activity identifier string")},
    ),
    "sora.game.change_high_speed_mode_disable": cmd(
        "若当前正处于高速加速模式，则立即将其关闭退出。",
        "Turn off High-Speed Mode if it is currently active.",
    ),
    "sora.game.update_achieve": cmd(
        "触发检查并更新指定编号游戏实绩（成就）的达成状态。",
        "Evaluate and update completion status for a specific achievement ID.",
        {"id": ("实绩/成就编号", "Achievement ID")},
    ),
    "sora.game.set_achieve_trophy_check_enable": cmd(
        "开启或暂停全局实绩与成就/奖杯的自动解锁检测。",
        "Enable or disable automatic achievement/trophy unlock checking.",
        {"enabled": ("检测开关（非 0 允许解锁检测，0 暂缓检测）", "Enable switch (non-zero = enabled, 0 = paused)")},
    ),
    "sora.game.set_pause": cmd(
        "设置或解除游戏核心更新的脚本暂停状态（UI 层 0）。",
        "Set or clear script-driven game pause state on UI layer 0.",
        {"paused": ("暂停标志（非 0 暂停，0 恢复运行）", "Pause flags (non-zero = pause, 0 = resume)")},
    ),
    "sora.game.open_note_menu": cmd(
        "打开游戏手册菜单（如战斗手册、料理手册、游击士手册）并等待玩家关闭。",
        "Open a notebook menu (bestiary, recipes, bracer notebook, etc.) and wait until closed.",
        {
            "key": ("手册打开类别/模式编号", "Notebook menu mode ID"),
            "page": ("默认打开的页签或条目索引", "Initial tab or page index"),
        },
    ),
    "sora.game.get_note_action": cmd(
        "获取玩家在手册菜单中执行过的操作标志位。",
        "Get the action flag bitmask recorded during the last notebook menu session.",
        r=("手册操作标志位掩码（未打开时返回 0）", "Notebook action flags (0 if closed)"),
    ),
    "sora.game.update_tips_unlock": cmd(
        "扫描全部 Tips 表的解锁条件，将已满足条件的条目置为已解锁。",
        "Scan the tips table and unlock every tip whose prerequisite flag is satisfied.",
    ),
    "sora.game.set_foot_print_chr": cmd(
        "设置地图脚印特效系统当前追踪生成脚印的角色 ID。",
        "Set the character ID tracked by the field footprint system.",
        {"chara_id": _CID},
    ),
    "sora.game.set_high_speed_mode_input_disable": cmd(
        "禁用或恢复玩家通过按键切换高速模式的输入（禁用时同时关闭已开启的高速模式）。",
        "Disable or re-enable player input for toggling High-Speed Mode (also turns it off when disabled).",
        {"active": ("禁用开关（非 0 禁用高速模式按键并退出高速，0 恢复允许）", "Disable switch (non-zero = disable input & turn off, 0 = allow)")},
    ),
}
