# scp2lua

Falcom `#scp` binary script (`.dat`) to Lua 5.4 decompiler, runtime contract, and VS Code Lua Language Server (`---@meta`) generator.

- Pure Python 3.10+ standard library (zero external dependencies)
- Built-in FPAC (`.pac`) archive reader (standard 16-byte and large 32-byte entry tables) and FDK `.tbl` data table reader
- Structured Lua 5.4 output with lossless engine enum / bitmask / `mes_code` folding, inline item-name comments, and multi-line short-circuit wrapping
- Per-game profile layout (`games/<game_id>/`) supporting multiple titles independently (`sora1st`, future `sora2nd`, `sora3rd`, etc.)
- Multi-language VS Code LuaLS autocomplete metadata (`games/<game_id>/runtime/meta/<lang>/sora.meta.lua` + `.luarc.json`)
- Local multi-locale ID lookup table exporter (`gen-tables` -> `sora.id.{item,skill,quest,chara,bgm}`)
- Official `luac5.4` & `lua5.4` differential verification suite

## Usage

Run from the parent directory containing `scp2lua` (or with `PYTHONPATH` pointing to it):

```bash
# Convert a single .dat script (pass --game-dir to enable inline item-name comments from t_item.tbl)
python3 -m scp2lua convert --game sora1st --game-dir /path/to/game path/to/script.dat -o output.lua

# Batch convert all scripts directly from a game directory (.pac archives)
export SORA1ST_GAME_DIR="/path/to/game"
python3 -m scp2lua batch --game sora1st -o ./scp

# Batch convert from an extracted .dat directory
python3 -m scp2lua batch --game sora1st --dat-dir /path/to/extracted_dats -o ./scp

# Rebuild command registry, runtime contract, and per-locale VS Code meta
python3 -m scp2lua gen-registry --game sora1st --game-dir /path/to/game

# Regenerate runtime contract and validate signatures + all i18n bundles
python3 -m scp2lua gen-meta --game sora1st --default-lang en --validate

# Extract local multi-locale (ZH / ZW / KR) ID tables for `sora.id.*` runtime lookup & VS Code autocomplete
python3 -m scp2lua gen-tables --game sora1st --game-dir /path/to/game --runtime-dir /path/to/game/sora_ext/runtime
```

## Decompiled Lua Samples

### 1. Boolean Flag Queries & Multi-line Short-Circuit Logic

```lua
function GetNowLoadingType()
    if sora.sys.flag(10121) and not sora.sys.flag(11001)
        or sora.sys.flag(12043) and not sora.sys.flag(12047)
        or sora.sys.flag(12093) and not sora.sys.flag(12095)
        or sora.sys.flag(13064) and not sora.sys.flag(13066)
        or sora.sys.flag(13072) and not sora.sys.flag(13073)
        or sora.sys.flag(13074) and not sora.sys.flag(13076)
        or sora.sys.flag(14190) and not sora.sys.flag(14194) then
        return 1
    else
        return 0
    end
end
```

### 2. `varout` Reference Parameters, Bitwise Flags & Cross-Script Calls

```lua
function AniBtlConditionDeath(arg0, arg1)
    local v0 = sora.ref(0)
    local v1 = sora.ref(0)
    local v2 = sora.ref(0)

    AniBtlAriaEndHook()

    if sora.is_true(arg1) then
        v2.v = 0
        v1.v = 0
        v0.v = 0
        sora.chr.get_joint_pos(arg0, "Center_Point", v0, v1, v2, 0)
        sora.effect.play(sora.chara.NONE, 275, -2, 128, 0.0, -1)
        sora.effect.attach_chr(sora.chara.NONE, -2, arg0, v0.v, v1.v, v2.v, 0, 0, 0, 1.5, 1.5, 1.5, "", 3 | 256)
        sora.call("sound_ani", "SeBattleConditionDeath", arg1)
    end
end
```

### 3. Default Arguments, Early Returns & Structured `while` Loops

```lua
function TargetsSetAround(arg0, arg1, arg2, arg3, arg4)
    if arg0 == nil then arg0 = 0 end
    if arg1 == nil then arg1 = 3 end
    if arg2 == nil then arg2 = 0 end
    if arg3 == nil then arg3 = 0 end
    if arg4 == nil then arg4 = 0 end

    local v4, v5, v6, v7

    sora.btl.sort_target(arg0, 0)
    local v0 = sora.btl.get_remain_target(arg0)

    if v0 == 0 then
        return
    end

    if v0 == 1 then
        sora.chr.set_pos(sora.chara.BATTLE_ACTION_TARGET, arg2, arg3, arg4, 0)

        return
    end

    local v1 = 0.017453 * sora.div(360, v0)
    local v2 = 3.141592
    local v3 = 0

    while v3 < v0 do
        v4 = v1 * v3
        v5 = sora.sys.math_cos(v4) * arg1 + arg2
        v6 = arg3
        v7 = sora.sys.math_sin(v4) * arg1 + arg4
        sora.chr.set_pos(sora.chara.BATTLE_ACTION_TARGET, v5, v6, v7, 0)
        v3 = v3 + 1
        sora.btl.next_target(arg0)
    end
end
```

## VS Code Autocomplete & i18n

Install the [Lua Language Server (`sumneko.lua`)](https://marketplace.visualstudio.com/items?itemName=sumneko.lua) extension. Each game profile provides per-locale static definition files under `games/<game_id>/runtime/meta/<lang>/sora.meta.lua` (e.g., `en` and `zh-CN`).

Point `workspace.library` in `.luarc.json` to **one** locale directory (never the parent `runtime/` directory, to avoid duplicate definitions):

```json
{
  "runtime.version": "Lua 5.4",
  "diagnostics.globals": ["sora", "globals"],
  "workspace.ignoreDir": [".vscode", "runtime/meta"],
  "workspace.library": ["runtime/meta/zh-CN"],
  "workspace.preloadFileSize": 2000,
  "workspace.maxPreload": 2000,
  "completion.maxSuggestCount": 5000
}
```

Switch language at any time by changing `"runtime/meta/zh-CN"` to `"runtime/meta/en"` and saving `.luarc.json`. Open the root `sora_ext/` folder as your VS Code workspace (or place a `.luarc.json` pointing to `../../runtime/meta/<lang>` inside an individual mod subfolder).

## Local Multi-Locale ID Tables (`sora.id`)

Decompiled vanilla scripts keep numeric IDs with inline `-- <name>` comments so they remain cross-locale safe. For hand-written or edited mod scripts, run `gen-tables` against your local game directory:

```bash
python3 -m scp2lua gen-tables --game sora1st --game-dir /path/to/game --runtime-dir /path/to/game/sora_ext/runtime
```

This reads all present `table_<lang>.pac` archives (and loose `table_<lang>/*.tbl` overrides) locally without committing any game data into the repository, and generates:

- `runtime/id/{item,skill,quest,chara,bgm}.lua`: read-only Lua tables mounted on `sora.id.*` at engine startup, merging all detected locales (`ZH` / `ZW` / `KR`) into the same table (duplicate names keep the lowest ID on the bare key and emit `#<id>` disambiguated keys for every colliding ID).
- `runtime/meta/<lang>/tables.meta.lua`: LuaLS annotations for `sora.id.*` so typing `sora.id.item["` in VS Code autocompletes by localized name and hovers the numeric ID + multi-locale summary.
- `runtime/tables_audio_ref.txt`: searchable plain-text reference for SE (`t_se.tbl`) and Voice (`t_voice.tbl`) IDs (kept outside `meta/` so LuaLS stays fast).

Example in a mod script:

```lua
sora.item.add(sora.id.item["回复药"], 1, 0) -- same numeric ID whether keyed in ZH, ZW, or KR
sora.btl.show_skill_name(sora.id.skill["风之领域"])
sora.mes.message(sora.id.chara["伊莉莎"], "<#E_0#M_0#B_0>", "Hello!")
```

Re-run `gen-tables` whenever game tables or table mods change; no engine rebuild is required.

## Curated Metadata & Script Function Builders

All `sora1st` metadata JSON files (`enums.json`, `signatures.json`, `i18n/{en,zh-CN}.json`, `script_functions.json`) are assembled and validated by self-contained scripts under `games/sora1st/builders/`:

```bash
# Rebuild enums.json, signature enum/table bindings, and i18n/{en,zh-CN}.json
python3 games/sora1st/builders/build_i18n.py

# Rebuild games/sora1st/script_functions.json (pass --vanilla-dir to cross-check against decompiled scripts)
python3 games/sora1st/builders/build_script_funcs.py

# Regenerate sora_runtime.lua and runtime/meta/<lang>/sora.meta.lua with full schema validation
python3 -m scp2lua gen-meta --game sora1st --default-lang zh-CN --validate
```

`games/sora1st/script_functions.json` restores verified parameter names (and call-site enum / `t_item.tbl` comment folding) for common system scripts, engine callbacks, and animation template libraries, matched strictly by `(script_dir, func_name, param_count)` with `"*"` wildcard fallback. Slots without verified semantics remain `null` (`argN`).

## Tests

```bash
# Run standalone unit tests (no game files required)
python3 -m unittest -v scp2lua.tests.test_scp2lua

# Run full game syntax, official luac5.4, and lua5.4 differential tests
SORA1ST_GAME_DIR="/path/to/game" python3 -m unittest -v scp2lua.tests.test_scp2lua
SORA1ST_GAME_DIR="/path/to/game" python3 -m scp2lua.tests.diff_verify --all-funcs
```

See [DESIGN.md](DESIGN.md) for the `#scp` format overview and decompiler architecture.
