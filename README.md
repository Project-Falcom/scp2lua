# scp2lua

Falcom `#scp` binary script (`.dat`) to Lua 5.4 decompiler, runtime contract, and VS Code Lua Language Server (`---@meta`) generator.

- Pure Python 3.10+ standard library (zero external dependencies)
- Built-in FPAC (`.pac`) archive reader (standard 16-byte and large 32-byte entry tables)
- Structured Lua 5.4 output with boolean & read-only short-circuit optimization
- Full VS Code autocomplete metadata (`runtime/sora.meta.lua` + `runtime/.luarc.json`)
- Official `luac5.4` & `lua5.4` differential verification suite

## Usage

Run from the parent directory containing `scp2lua` (or with `PYTHONPATH` pointing to it):

```bash
# Convert a single .dat script
python3 -m scp2lua convert path/to/script.dat -o output.lua

# Batch convert all scripts directly from a game directory (.pac archives)
export SORA1ST_GAME_DIR="/path/to/game"
python3 -m scp2lua batch -o ./scp

# Batch convert from an extracted .dat directory
python3 -m scp2lua batch --dat-dir /path/to/extracted_dats -o ./scp

# Rebuild command registry, runtime contract, and VS Code meta
python3 -m scp2lua gen-registry --game-dir /path/to/game

# Regenerate runtime contract and VS Code meta from data/commands.json
python3 -m scp2lua gen-meta
```

## VS Code Autocomplete

Install the [Lua Language Server (`sumneko.lua`)](https://marketplace.visualstudio.com/items?itemName=sumneko.lua) extension and add `runtime/` to `Lua.workspace.library` (or open a workspace using `runtime/.luarc.json`).

## Tests

```bash
# Run standalone unit tests (no game files required)
python3 -m unittest -v scp2lua.tests.test_scp2lua

# Run full game syntax, official luac5.4, and lua5.4 differential tests
SORA1ST_GAME_DIR="/path/to/game" python3 -m unittest -v scp2lua.tests.test_scp2lua
SORA1ST_GAME_DIR="/path/to/game" python3 -m scp2lua.tests.diff_verify --all-funcs
```

See [DESIGN.md](DESIGN.md) for the `#scp` format overview and decompiler architecture.
