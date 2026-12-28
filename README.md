# scp2lua

Falcom `#scp` binary script (`.dat`) to Lua 5.4 decompiler, runtime contract, and VS Code Lua Language Server (`---@meta`) generator.

- Pure Python 3.10+ standard library (zero external dependencies)
- Built-in FPAC (`.pac`) archive reader (standard 16-byte and large 32-byte entry tables)
- Structured Lua 5.4 output with boolean & read-only short-circuit optimization
- Per-game profile layout (`games/<game_id>/`) supporting multiple titles independently (`sora1st`, future `sora2nd`, etc.)
- Multi-language VS Code LuaLS autocomplete metadata (`games/<game_id>/runtime/meta/<lang>/sora.meta.lua` + `.luarc.json`)
- Official `luac5.4` & `lua5.4` differential verification suite

## Usage

Run from the parent directory containing `scp2lua` (or with `PYTHONPATH` pointing to it):

```bash
# Convert a single .dat script
python3 -m scp2lua convert --game sora1st path/to/script.dat -o output.lua

# Batch convert all scripts directly from a game directory (.pac archives)
export SORA1ST_GAME_DIR="/path/to/game"
python3 -m scp2lua batch --game sora1st -o ./scp

# Batch convert from an extracted .dat directory
python3 -m scp2lua batch --game sora1st --dat-dir /path/to/extracted_dats -o ./scp

# Rebuild command registry, runtime contract, and per-locale VS Code meta
python3 -m scp2lua gen-registry --game sora1st --game-dir /path/to/game

# Regenerate runtime contract and validate signatures + all i18n bundles
python3 -m scp2lua gen-meta --game sora1st --default-lang en --validate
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
  "workspace.maxPreload": 2000
}
```

Switch language at any time by changing `"runtime/meta/zh-CN"` to `"runtime/meta/en"` and saving `.luarc.json`. Open the root `sora_ext/` folder as your VS Code workspace (or place a `.luarc.json` pointing to `../../runtime/meta/<lang>` inside an individual mod subfolder).

## Tests

```bash
# Run standalone unit tests (no game files required)
python3 -m unittest -v scp2lua.tests.test_scp2lua

# Run full game syntax, official luac5.4, and lua5.4 differential tests
SORA1ST_GAME_DIR="/path/to/game" python3 -m unittest -v scp2lua.tests.test_scp2lua
SORA1ST_GAME_DIR="/path/to/game" python3 -m scp2lua.tests.diff_verify --all-funcs
```

See [DESIGN.md](DESIGN.md) for the `#scp` format overview and decompiler architecture.
