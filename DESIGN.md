# `scp2lua` 设计文档

## 1. 目标与范围

### 1.1 目标

设计并实现独立、零外部依赖的 Python 3 工具 `scp2lua`，将 Falcom `#scp` 二进制脚本（`.dat`）无损、高可读地反编译为 Lua 5.4 明文脚本，并同步生成面向 VS Code（Lua Language Server / `sumneko.lua`）的完整 `---@meta` 自动补全声明与 Lua 运行时契约，为后续双后端脚本引擎（优先加载 `.lua`、缺失回退原版 `.dat`）奠定稳定契约。

### 1.2 范围（In Scope）

1. **二进制解析器（`scp_parser.py` & `pac_reader.py`）**：零依赖解析 FPAC（`.pac`）归档与 `#scp` 头部、函数表、默认参数表、`varout` 标志表、全局变量表、`Statement` 表、UTF-8 字符串池与全部 41 条指令（`0x00`–`0x28`）。
2. **命令注册表（`command_registry.py`）**：依据 28 个 `CommandGroup` 容量表与全部 `.dat` 中的 `keepName == 1` 封装函数（并支持可选 `--docs-json` 注入额外文档），生成规范化的分组命令表 `sora.<group>.<name>`（及含固定常量注入的特化别名）。
3. **6 阶段反编译流水线（`ir_builder.py`、`cfg_structurer.py`、`lua_codegen.py`）**：精确栈深传播、调用帧剥离、局部槽位具名化、多寄存器建模（`r0`–`r3`）、表达式折叠、CFG 控制流结构化（`if/elseif/else`、`while`、`and/or` + Lua 5.4 `goto` 无损兜底）、`varout` 引用盒与默认参数还原。
4. **Lua 5.4 运行时契约与 VS Code 自动补全（`sora_runtime.lua`、`meta_gen.py`）**：输出运行时辅助库契约、覆盖全部 28 个命令组的 `sora.meta.lua`（`---@meta`）与 `.luarc.json` 模板。
5. **CLI 与自动化验证套件（`cli.py`、`tests/`）**：支持单 `.dat` 转换、批量目录/PAC 转换、命令表刷新、全量静态与官方 `luac5.4` 语法回归，以及参考 `#scp` VM 与官方 `lua5.4` 的全量差分等价性测试。

### 1.3 非目标（Out of Scope）

- 不包含游戏二进制数据、解包脚本或引擎私有实现源码。
- 不实现反向 `lua2scp` 编译器。
- 不将批量导出的游戏 `.lua` 提交进 Git（导出输出目录 `scp/` 位于 `.gitignore` 中）。

---

## 2. `#scp` 虚拟机与脚本格式规格

以下规格整理自 `#scp` 二进制脚本格式与全量 `.dat` 静态分析：

### 2.1 文件格式与元数据

- **魔数与头（`0x14` 字节）**：`magic = 0x70637323 ("#scp")`、`functionTableOffset`、`functionCount`、`globalTableOffset`、`globalCount`。
- **函数项（`0x20` 字节）**：`codeOffset`、`parameterCount`、`keepName`、`reserved06`、`defaultCount`、`defaultsOffset`、`parameterFlagsOffset`、`statementCount`、`statementsOffset`、`nameHash`、`name`。
  - 默认参数对齐在参数表末尾：第 `parameterCount - defaultCount` 至 `parameterCount - 1` 个参数依次取 `defaults[0..defaultCount-1]`。
  - 参数标志：`flags[i] & 0x4` 表示该参数为输出引用参数（`varout`）。
  - `keepName != 0`：调用该函数时不覆盖 `Thread::functionName_`（Falcom 编译器用于命令包装函数与内联辅助函数；全游戏 50,577 个函数中有 27,393 个 `keepName == 1`）。
- **全局变量项（`0x08` 字节）**：`name`（字符串值）、`isString`（非 0 初值为 `""`，0 初值为 `0`）。全游戏 165 个文件含全局变量，共 499 个。
- **标识符现状**：全部 50,577 个函数名与 499 个全局变量名中，**0 个**与 Lua 5.4 保留字冲突或含非法字符（代码生成器仍保留保留字转义守卫）。

### 2.2 32 位 Tagged Value 与运算语义

- 高 2 位为类型标签（`0=Invalid/Raw`、`1=Int`、`2=Float`、`3=String`），低 30 位为载荷：
  - `Int`：30 位有符号整数（符号扩展）。
  - `Float`：IEEE-754 单精度浮点右移 2 位存储，还原时左移 2 位（丢弃尾数最低 2 bit）。
  - `String`：相对 `Program::data_` 的字节偏移（0 为 `""`）。
- **真值语义**：
  - `JumpIfTrue (0x0E)` / `JumpIfFalse (0x0F)`：`TypeOf(v) in {Int, Float} && ToInt(v) != 0`（字符串恒为假；浮点先向零截断为整数再判非零）。
  - `LogicalAnd (0x1D)` / `LogicalOr (0x1E)`：急求值二元指令（非短路），返回 `Int` 0/1；任一操作数为浮点时判 `FloatOrZero != 0.0f`，否则判 `IntOf != 0`。
- **算术与比较语义**：
  - `Add` / `Subtract` / `Multiply`：任一浮点走单精度浮点，全整数走 30 位有符号回绕运算。
  - `Divide`：任一浮点走浮点除法；全整数走 C 有符号向零截断整除。
  - `Modulo` / `BitAnd` / `BitOr` / `BitNot`：整数运算（浮点按向零截断转整）。
  - `Equal` / `NotEqual`：双字符串按字节序比较；任一浮点走浮点比较；其余按 `IntOrZero` 比较。

### 2.3 栈帧与调用约定（精确到字节偏移）

- **全指令集（`0x00`–`0x28`）**：全部 41 条指令均为定长，全部 2,727,477 条 `PushImmediate` 的 `size` 均为 `4`，`Debug (0x28)` 在发版脚本中出现 0 次。
- **关键 `sp` 增减顺序**：
  - `PushLocal (0x02)`、`PushDereference (0x03)`、`PushAddress (0x04)`：先读 `sp + offset`，再 `sp += 4`。
  - `StoreLocal (0x05)`、`StoreDereference (0x06)`：**先 `sp -= 4`**，再写 `sp + offset`（目标偏移相对减 4 后的新 `sp`）。
  - `Pop (0x01)`：`sp -= imm8`；`PopValues (0x27)`：`sp -= imm8 * 4`。
- **三类调用约定**：
  1. **`CallFunction (0x0C)`（同文件调用）**：
     - 调用方依次压入：`callerFuncIdx`（4B raw）、`returnPc`（4B raw）、`arg[N-1]` … `arg[0]`（逆序，`arg[0]` 在栈顶），然后 `CallFunction(fid)`。
     - 被调方在函数入口处 `sp = N * 4`（相对被调方参数基底），结束时由被调方执行 `Pop` 弹出全部局部变量与 `N` 个实参，再 `Return (0x0D)` 弹出 `returnPc` 与 `callerFuncIdx`。
     - 因此在调用方视角，`PUSH_IMM fid; PUSH_IMM retPc; PUSH args...; CALL_FN` 执行完后的净栈增量恒为 **0**。
  2. **`CallScript (0x22)`（跨文件调用）**：
     - 严格与 `PushFrame (0x25)` 1:1 配对（全游戏各 7,414 次）。
     - `PushFrame(retPc)` 压入 `fid(4B) + retPc(4B) + program*(8B) + ScriptFrameMarker(4B) = 20B`。注意：若 `PushFrame` 后仍有 `PushLocal` 取实参，其相对偏移必须计入这 **20 字节**。
     - 调用方随后逆序压入 `argc` 个实参并执行 `CallScript(script, func, argc)`；被调方返回时 `Return` 自动弹出 `ScriptFrame`（20B），调用方净栈增量同样为 **0**。
  3. **`GotoScript (0x23)`（跨文件尾跳转，540 次）**：
     - 逆序压入 `argc` 个实参后直接 `GotoScript`，清空当前线程栈并切换程序，**不返回原调用点**。
  4. **`Command (0x24)`（C++ 命令调用）**：
     - 逆序压入 `argc` 个实参，`Command(g, c, argc)` 期间实参留在栈顶，调用完成后由调用方紧跟 `Pop (argc * 4)` 清理参数；返回值写入 `registers_[0]`。
- **寄存器使用**：全游戏实际使用了 `r0`、`r1`、`r2`、`r3` 四个寄存器（`r0` 既作返回值又作表达式暂存，`r1`–`r3` 用于嵌套表达式暂存）。
- **`varout` 引用机制**：
  - `PushAddress (0x04)` 压入绝对栈字节偏移（带 `IntBits` 标签）。
  - `PushDereference (0x03)` / `StoreDereference (0x06)` 与 C++ `Thread::SetArgument` 均支持通过 `GlobalReferenceMask (0x0F000000)` 区分全局引用与局部栈槽引用。
  - 全游戏共 63 个 `varout` 函数；全引擎仅 8 个 C++ 命令调用 `Thread::SetArgument`。

### 2.4 命令包装函数实况

- 全游戏 789 个 `.dat` 中存在 **25,079 个**单 `CMD` 包装函数（覆盖 740 个 `(group, cmd)`），其中 **0 个**被外部文件通过 `CallScript` 直接调用。
- 存在 **21 个 `(group, cmd)` 对应多个包装名**，分为三类：
  1. **合法特化别名**（同一 `(g, c)` 注入不同固定常量参数）：如 `(4, 0)` 的 `fade_in` / `fade_out`、`(1, 101)` 的 `chr_allow_controll` / `chr_allow_attack_turn_rot` 等、`(13, 121)` 的 `btl_set_brave_gauge` / `btl_get_brave_gauge`、`(1, 188)` 的 `chr_start_eye_dart` / `chr_stop_eye_dart`。
  2. **恰好仅含 1 条内联 `CMD` 的普通业务函数**（`keepName == 0`）：如 `AniWait`、`TK_npc_setting_THOMAS`、`SOUND_PLAY_BGM`，绝不可误当作命令包装折叠掉。
  3. **过期脚本中组号错位的残留包装**：如 4 个旧文件中 `ui_create_cutin` 等落在 Group 23（实际 Group 23 为 `Quest`，`UI` 为 Group 22）。必须按 28 组容量与前缀归属表校验 `(group, cmd)` 合法性，错位包装不得污染规范命令字典。

---

## 3. 总体架构与模块设计

目录结构（纯 Python 3.10+ 标准库，无第三方依赖）：

```text
scp2lua/
├── README.md                  # 使用说明
├── DESIGN.md                  # 本设计文档
├── __init__.py
├── __main__.py                # `python3 -m scp2lua` 入口
├── cli.py                     # CLI：convert / batch / gen-registry / gen-meta
├── pac_reader.py              # 自包含 FPAC (.pac) 归档读取器
├── scp_parser.py              # #scp 二进制解析与 41 条指令反汇编
├── command_registry.py        # 28 组命令表与实机包装校验、语义标注与别名生成
├── ir_builder.py              # 精确栈深求解、帧剥离、槽位具名、表达式恢复、薄包装识别
├── cfg_structurer.py          # CFG 基本块、支配分析、if/elseif/else/while/and/or 与 goto 兜底
├── lua_codegen.py             # Lua 5.4 代码生成器（分组命名空间、sora.ref、语义辅助）
├── meta_gen.py                # 生成 sora.meta.lua (---@meta)、.luarc.json 与 sora_runtime.lua
├── data/
│   └── commands.json          # 自动生成的 28 组规范命令与特化别名注册表
├── runtime/
│   ├── sora_runtime.lua       # Lua 5.4 运行时契约（命令分发、ref、is_true、div、mod）
│   ├── sora.meta.lua          # VS Code LuaLS 自动补全声明文件
│   └── .luarc.json            # VS Code LuaLS 工作区配置模板
└── tests/
    ├── scp_vm.py              # 参考 #scp 字节码 VM
    ├── lua_checker.py         # Lua 5.4 词法/语法/作用域校验与内置解释器
    ├── lua54_runner.lua       # 官方 lua5.4 持久工作进程脚本
    ├── diff_verify.py         # ScpVm vs 官方 lua5.4 全量差分验证驱动
    └── test_scp2lua.py        # 单元测试 + 语义等价性 Trace 回归测试
```

---

## 4. 关键模块详细规格

### 4.1 权威命令注册表（`command_registry.py` & `data/commands.json`）

1. **28 个分组命名空间**（CommandGroup 0–27）：
   `0:sys`, `1:chr`, `2:camera`, `3:event`, `4:fade`, `5:mes`, `6:sound`, `7:pad`, `8:movie`, `9:trophy`, `10:debug`, `11:map`, `12:party`, `13:btl`, `14:effect`, `15:menu`, `16:item`, `17:savedata`, `18:portrait`, `19:screen`, `20:avoice`, `21:mapjump`, `22:ui`, `23:quest`, `24:chrstatus`, `25:shop`, `26:minigame`, `27:game`。
2. **数据来源优先级**：
   - 扫描全部 `.dat` 中 `keepName == 1` 且仅含单条 `CMD (g, c, argc)` 的严格薄包装函数，结合 28 组内置容量表与语义标注表 `COMMAND_SEMANTICS`。
   - 支持可选 `--docs-json <file>` 注入外部命令说明，保持工具本身完全独立。
   - **冲突与错位防御**：
     - 校验 `c < GROUP_CAPACITIES[g]` 且包装名与组语义一致（例如拒绝将 `ui_*` 注册到 Group 23 `quest`）。
     - 若某 `keepName == 1` 包装为**纯透传**（实参 1:1 映射给 `CMD`），裁剪冗余组名前缀后作为规范方法名（如 `effect_load` → `sora.effect.load`）。
     - 若某 `keepName == 1` 包装为**常量注入特化别名**（如 `fade_in` / `fade_out` 都调 `(4, 0)`，但固定注入不同参数），在所属组中登记为独立具名别名（如 `sora.fade.fade_in`、`sora.fade.fade_out`），记录其精确参数映射模板（每个 `CMD` 槽位是取第 `k` 个形参还是固定常量），供 `sora_runtime.lua` 自动转发到 `sora.cmd(g, c, ...)`。
     - 12 个无独立薄包装的内联变参命令（如 `(5,0)`、`mes_message`、`(5,6)` `mes_popup`、`(1,47)` `chr_play_animeclip` 等）在 `INLINE_CANONICAL_NAMES` 中赋予清晰规范名（如 `sora.mes.message`、`sora.mes.popup`、`sora.chr.play_anime`）。
     - 任何未命中规范表的 `(g, c)` 兜底生成 `sora.cmd(g, c, ...)`，确保 **100% 不丢失任何调用**。

### 4.2 精确栈深求解与 IR 构建（`ir_builder.py`）

1. **函数级控制流划分**：
   - 将跳转目标（`Jump`、`JumpIfTrue`、`JumpIfFalse`）及函数入口标记为基本块起点。
   - 忽略 `Return` / `GotoScript` / 无条件 `Jump` 之后不可达的死字节码。
2. **Worklist 栈深传播**：
   - 初始入口 `sp = paramCount * 4`（单位：字节）。
   - 识别 3 种完整调用模式并计算精确栈变化：
     - `CallFunction`：前导 `PUSH_IMM(tag=0, caller_fid)` + `PUSH_IMM(tag=0, ret_pc)`（共 `+8B`）+ 若干实参表达式（共 `+callee.paramCount * 4`）+ `CallFunction(fid)` → 净增量归零（弹出 `8 + callee.paramCount * 4`）。
     - `CallScript`：`PushFrame(ret_pc)`（`+20B`）+ `argc` 个实参表达式（`+argc * 4`）+ `CallScript(..., argc)` → 净增量归零（弹出 `20 + argc * 4`）。
     - `GotoScript`：`argc` 个实参表达式 + `GotoScript(..., argc)` → 终止基本块。
   - **严格 Fail-Closed 检查**：同一基本块入口若从不同前驱路径到达且 `sp` 不一致，立即抛出结构化错误（不静默生成错误槽位）。
3. **槽位具名与 `varout` 标注**：
   - 对每条 `PushLocal`/`PushDereference`/`PushAddress`：`slot = (sp_before + offset) // 4`。
   - 对每条 `StoreLocal`/`StoreDereference`：`slot = (sp_before - 4 + offset) // 4`。
   - `slot < paramCount` 映射为 `arg{slot}`（若该参数带 `varout` 标志则标记为引用参数）；`slot >= paramCount` 映射为局部槽位 `v{slot - paramCount}`。
   - 凡是被 `PushAddress` 取过地址的局部槽位 `vK`，升级为引用盒局部变量 `local vK = sora.ref(init)`，该槽位所有直接读写自动转为 `vK.v`，而 `PushAddress` 直接传递 `vK` 本身！
   - 凡是作为 `varout` 实参传入其他函数或 `SetArgument` 命令的局部槽位，统一通过引用盒透传，保证多层 `varout` 100% 语义等价。
4. **表达式恢复与寄存器折叠**：
   - 块内模拟符号求值栈，将算术/比较/位运算/一元运算折叠为表达式树。
   - `StoreRegister 0` 紧接 `Return` 折叠为 `return expr`。
   - `Call*` / `Command` 后紧接 `PushRegister 0` 折叠为表达式返回值；其余对 `r0`–`r3` 的读写显式保留为函数内局部寄存器变量 `local _r0, _r1, _r2, _r3`（仅在函数实际用到时声明）。
   - 跨基本块仍有栈上残留值（典型为短路求值）时，将跨块槽位具现为 `_s{slot}` 临时局部变量，再交由 CFG 阶段折叠。

### 4.3 控制流结构化（`cfg_structurer.py`）

按优先级依次应用可读性结构化规约，所有未规约边均由 Lua 5.4 原生 `goto ::L_xxxx::` 无损承载：

1. **短条件折叠**：识别 `if cond then ... else ... end` 产生的栈值合并（如 `a and b` / `a or b` / 三元赋值）与单分支 `if` / 双分支 `if-else` / 阶梯 `elseif`。
2. **自然循环识别**：基于支配树检测回边（`target <= pc`），还原 `while cond do ... end`、`break` 与 `continue`（经循环尾 `::continue_N::`）。
3. **无损兜底与 Lua 5.4 可见性守卫**：任何交叉跳转、多入口循环或复杂 `switch` 跳转表通过 `::L_0xXXXX::` 与 `goto L_0xXXXX` 承载；结构化完成后执行 Lua 5.4 §3.3.4 标签可见性定点检查（杜绝 `goto` 跳入内层代码块或跨 `local` 声明），并在必要时将冲突目标提升或退化为顶层平铺标签形式，保证 50,577 个函数 **100% 合法且语义等价**。

### 4.4 Lua 5.4 代码生成规范（`lua_codegen.py`）

- **模块形态**：顶层 `function`（运行时由引擎为每个脚本提供独立 `_ENV`，默认包含 `sora` 与可选 `globals` 表），文件头部包含标准来源注释与（若有）`globals = { ... }` 声明。
- **薄包装折叠策略**：
  - 仅当函数满足 `keepName == 1`、被确认注册进权威命令表（纯透传或特化别名）、且未被同文件外 `CallScript` 引用时，不重复输出到导出 `.lua` 中；其所有调用点统一改写为 `sora.<group>.<name>(...)`（实参由逆序还原为正常从左到右顺序）。
  - 所有普通业务函数（`keepName == 0`）全部保留，绝不误删。
- **默认参数**：对 `defaultCount > 0` 的函数，在函数体最前面生成 `if argK == nil then argK = <default> end`。
- **真值与精确运算**：
  - 已知返回布尔的比较表达式（`==`, `~=`, `<`, `<=`, `>`, `>=`）以及经 C++ 源码核实返回严格布尔值（`return_type == "bool"`，如 `sora.sys.flag` / `sora.chr.is_play_animeclip`）的命令（运行时封装直接返回原生 Lua `boolean`），直接裸写于 `if` / `while` 条件，在值上下文（赋值、返回、传参、算术）自动包 `sora.b2i(...)`；
  - 经 C++ 源码核实返回严格整数（`return_type == "int"`，如 `sora.chr.check_flag` / `sora.btl.check_hit`）的命令，条件表达式生成 `~= 0` / `== 0`；
  - 其余数值/动态返回值条件通过 `sora.is_true(expr)` 判定（严格遵循 `JumpIfTrue/False` 语义：字符串为假、浮点向零截断后判非 0、整数判非 0）；
  - 除法 `0x13` 发射 `sora.div(a, b)`（任一浮点走 `/`、双整数走向零截断整除），取模 `0x14` 发射 `sora.mod(a, b)`（C 向零余数），位运算直接使用 Lua 5.4 原生 `&`、`|`、`~`（并由 `sora.to_int30` 在必要处保持 30 位语义）；
  - `LogicalAnd (0x1D)` / `LogicalOr (0x1E)`：当且仅当右侧表达式只包含纯运算与经 C++ 源码核实的只读查询（`is_readonly == True`）时短路为原生 `and` / `or`；右侧含写状态/RNG/未知命令时调用 `sora.land(...)` / `sora.lor(...)` 保持急求值一致。
- **跨脚本调用**：
  - `CallScript(s, f, args...)` → `sora.call(s, f, args...)`
  - `GotoScript(s, f, args...)` → `return sora.goto_script(s, f, args...)`
- **浮点字面量**：从 30 位 `#scp` 浮点还原 32 位 `float` 后，常规范围优先使用最短精确回转定点表示（如 `200.0` 而非 `2e+02`），确保重新编码回 30 位浮点逐比特一致。
- **特殊角色 ID 符号化**：自动将 `0xFFFE` (`sora.chara.OWNER`)、`0xFFFF` (`sora.chara.NONE`)、`0xFFFD` (`sora.chara.PLAYER`)、`0xFFEC` (`sora.chara.BATTLE_ACTION_TARGET`) 等 24 个特殊角色哨兵常量在调用实参、默认参数、直接赋值与相等比较中符号化输出（屏蔽算术/位运算与 `flag`/`wait`/`rand` 参数位以防误替换）。
- **原版行号**：默认关闭，传入 `--emit-lines` 时输出 `-- @line N`。

### 4.5 运行时契约与 VS Code 自动补全（`sora_runtime.lua` & `meta_gen.py`）

- **`sora_runtime.lua`**：
  - 纯 Lua 5.4 参考运行时（既可给离线测试挂 Mock `sora.cmd` 跑真实 Lua 执行，也直接定义后续接入脚本引擎时的 `sora` 标准库接口）。
  - 提供：`sora.cmd(g, c, ...)`、全部 28 个 `sora.<group>` 表与规范方法/特化别名、`sora.call`、`sora.goto_script`、`sora.ref`、`sora.field_ref`、`sora.is_true`、`sora.b2i`、`sora.div`、`sora.mod`、`sora.land`、`sora.lor`、`sora.lnot`、`sora.band`、`sora.bor`、`sora.bnot`、`sora.chara` 特殊角色常量表。
- **`sora.meta.lua` + `.luarc.json`**：
  - 自动生成 `---@meta` 声明文件：包含 `---@class sora`、28 个 `---@class sora.<group>`、全部命令与特化别名的 `---@param`（含默认值 `?`）及 `---@return`，以及 `sora.chara` 常量枚举。
  - `.luarc.json` 预设 `runtime.version = "Lua 5.4"` 与 `workspace.library` 指向 `sora.meta.lua`，在 VS Code 打开任意导出或 Mod 目录即可直接触发全量补全与参数悬浮提示。

---

## 5. 验收标准与测试策略

1. **命令表覆盖验收**：`command_registry.py` 结合 28 组容量表与全部 `.dat` 封装函数，0 组号错位污染，成功生成 `data/commands.json`、`runtime/sora_runtime.lua`、`runtime/sora.meta.lua` 与 `runtime/.luarc.json`。
2. **全量反编译验收**：批量导出全部 789 个 `.dat`（50,577 个函数），要求：
   - **789 / 789** 文件解析与反编译成功，**0 异常、0 栈深冲突、0 未处理指令**；
   - **0 个** `keepName == 0` 业务函数被误折叠。
3. **Lua 5.4 语法全量验收**：全部导出 `.lua` + `sora_runtime.lua` + `sora.meta.lua` 全部通过内置校验与官方 `luac5.4 -p`（0 语法错误）。
4. **语义等价性差分验证**：
   - 在 `tests/` 实现参考 `#scp` VM 与官方 `lua5.4` 差分验证套件；
   - 覆盖基础单元测试（无游戏文件亦可独立通过）与全量可调用函数差分回归，比对副作用命令调用序列、跨脚本调用、`globals` 终态与返回值，要求 0 差异。
