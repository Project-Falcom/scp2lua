-- Persistent real Lua 5.4 differential test worker for scp2lua/tests/diff_verify.py
-- Reads line-based JSON-free tab-delimited commands from stdin, executes decompiled Lua
-- scripts with sora_runtime.lua under a deterministic oracle, and prints trace + globals.

local runtime_path = arg[1]
local varout_spec_path = arg[2]
local sem_spec_path = arg[3]

local sora_factory = assert(loadfile(runtime_path))

-- Parse varout specs: lines of "group\tcmd\tidx1,idx2,..."
local varout_map = {}
if varout_spec_path and varout_spec_path ~= "" then
    local fh = io.open(varout_spec_path, "r")
    if fh then
        for line in fh:lines() do
            local g, c, idxs = line:match("^(%d+)\t(%d+)\t([%d,]+)$")
            if g then
                local key = tonumber(g) * 10000 + tonumber(c)
                local list = {}
                for num in idxs:gmatch("%d+") do
                    list[#list + 1] = tonumber(num) + 1 -- 1-based Lua index
                end
                varout_map[key] = list
            end
        end
        fh:close()
    end
end

-- Parse semantics specs: lines of "group\tcmd\treturn_type\tis_readonly"
local bool_map = {}
local readonly_map = {}
if sem_spec_path and sem_spec_path ~= "" then
    local fh = io.open(sem_spec_path, "r")
    if fh then
        for line in fh:lines() do
            local g, c, rtype, ro = line:match("^(%d+)\t(%d+)\t(%a+)\t([01])$")
            if g then
                local key = tonumber(g) * 10000 + tonumber(c)
                if rtype == "bool" then
                    bool_map[key] = true
                end
                if ro == "1" then
                    readonly_map[key] = true
                end
            end
        end
        fh:close()
    end
end

local function escape_field(s)
    s = tostring(s)
    return (s:gsub("([%%,\t\r\n|;=])", function(c)
        return string.format("%%%02X", string.byte(c))
    end))
end

local function unescape_field(s)
    return (s:gsub("%%(%x%x)", function(h)
        return string.char(tonumber(h, 16))
    end))
end

local function encode_val(v)
    local tv = type(v)
    if tv == "nil" then
        return "N"
    elseif tv == "boolean" then
        return v and "I:1" or "I:0"
    elseif tv == "number" then
        if math.type(v) == "integer" then
            return "I:" .. tostring(v)
        else
            if v ~= v then return "F:nan" end
            if v == math.huge then return "F:inf" end
            if v == -math.huge then return "F:-inf" end
            return string.format("F:%.9g", v)
        end
    elseif tv == "string" then
        return "S:" .. escape_field(v)
    elseif tv == "table" and v.__sora_ref then
        return "R"
    else
        return "U:" .. escape_field(tostring(v))
    end
end

local function decode_arg(tok)
    local tag = tok:sub(1, 2)
    local body = tok:sub(3)
    if tag == "I:" then
        return math.tointeger(tonumber(body))
    elseif tag == "F:" then
        return tonumber(body) + 0.0
    elseif tag == "S:" then
        return unescape_field(body)
    elseif tag == "N:" then
        return nil
    end
    return tonumber(tok) or 0
end

-- Deterministic oracle matching Python diff_verify.py bit-for-bit:
--   - Verified readonly commands use a pure hash of (seed, mut_count, g, c, args) so short-circuiting
--     never drifts LCG state, while polling loops with mutating bodies still advance mut_count cleanly.
--   - Mutating commands advance mut_count and stateful LCG identically in both VMs.
local function make_oracle(seed, max_cmds)
    local lcg = (seed * 2654435761 + 0x9E3779B9) & 0xFFFFFFFF
    local mut_count = 0
    local per_cmd_calls = {}
    local pool = { 0, 1, 2, 3, 4, 5, 6, 7, 8, -1, 0, 1 }

    local function next_u32()
        lcg = (lcg * 1664525 + 1013904223) & 0xFFFFFFFF
        return lcg
    end

    local function bump_mut()
        mut_count = mut_count + 1
    end

    local function pure_readonly_hash(g, c, args, is_bool)
        if g == 13 and c == 4 then -- btl_get_remain_target
            local rem = 3 - mut_count
            return rem > 0 and rem or 0
        end
        if seed == 0 then
            return 0
        elseif seed == 1 then
            return mut_count < 3 and 1 or 0
        end
        local h = ((seed * 2654435761) ~ (mut_count * 2246822519) ~ (g * 3266489917) ~ (c * 668265263)) & 0xFFFFFFFF
        for i = 1, #args do
            local v = args[i]
            local tv = type(v)
            local x = 0
            if tv == "boolean" then
                x = v and 1 or 0
            elseif tv == "number" then
                if math.type(v) == "integer" then
                    x = v & 0xFFFFFFFF
                elseif v == v and v > -1e9 and v < 1e9 then
                    x = math.floor(v * 16) & 0xFFFFFFFF
                end
            elseif tv == "string" then
                for j = 1, #v do
                    h = (((h ~ string.byte(v, j)) * 16777619) & 0xFFFFFFFF)
                end
            end
            h = ((((h ~ x) * 1664525) + 1013904223) & 0xFFFFFFFF)
        end
        h = ((((h ~ (h >> 16)) * 0x45D9F3B) & 0xFFFFFFFF))
        if mut_count >= 4 and (h & 1) == 0 then
            return 0
        end
        if is_bool then
            return h & 1
        end
        return pool[(h % #pool) + 1]
    end

    local function eval_cmd(g, c, args)
        local key = g * 10000 + c
        local is_bool = bool_map[key] == true
        if readonly_map[key] then
            return pure_readonly_hash(g, c, args, is_bool)
        end

        mut_count = mut_count + 1
        if mut_count > max_cmds then
            error("__MAX_CMDS__", 0)
        end
        per_cmd_calls[key] = (per_cmd_calls[key] or 0) + 1
        local ncall = per_cmd_calls[key]

        -- Write deterministic values into any known varout ref-box arguments
        local vidxs = varout_map[key]
        if vidxs then
            for _, lua_idx in ipairs(vidxs) do
                local box = args[lua_idx]
                if type(box) == "table" and box.__sora_ref then
                    local r = next_u32()
                    box.v = ((r % 201) - 100) * 0.25
                end
            end
        end

        -- Pure math commands match exact float math in both VMs
        if g == 0 then
            if c == 20 or c == 48 then -- math_sin
                return math.sin(tonumber(args[1]) or 0.0)
            elseif c == 21 or c == 49 then -- math_cos
                return math.cos(tonumber(args[1]) or 0.0)
            elseif c == 23 or c == 51 then -- math_sqrt
                local x = tonumber(args[1]) or 0.0
                return x > 0.0 and math.sqrt(x) or 0.0
            elseif c == 24 or c == 52 then -- math_pow
                return (tonumber(args[1]) or 0.0) ^ (tonumber(args[2]) or 1.0)
            elseif c == 25 or c == 53 then -- math_min
                local a, b = tonumber(args[1]) or 0, tonumber(args[2]) or 0
                return a < b and a or b
            elseif c == 26 or c == 54 then -- math_max
                local a, b = tonumber(args[1]) or 0, tonumber(args[2]) or 0
                return a > b and a or b
            elseif c == 39 then -- math_abs
                local a = tonumber(args[1]) or 0
                return a < 0 and -a or a
            elseif c == 32 or c == 60 then -- get_deltatime
                return 0.01666666753590107
            end
        end

        -- Deterministic seed-controlled return values
        if seed == 0 then
            return 0
        elseif seed == 1 then
            -- Return 1 for first 3 calls of a given (g,c), then 0 so polling while-loops exit cleanly
            return ncall <= 3 and 1 or 0
        else
            local r = next_u32()
            if ncall > 4 and (r & 1) == 0 then
                return 0
            end
            if is_bool then
                return r & 1
            end
            return pool[(r % #pool) + 1]
        end
    end

    return eval_cmd, bump_mut
end

local loaded_chunk = nil
local loaded_path = nil

for line in io.lines() do
    local parts = {}
    local start = 1
    while true do
        local pos = line:find("\t", start, true)
        if not pos then
            parts[#parts + 1] = line:sub(start)
            break
        end
        parts[#parts + 1] = line:sub(start, pos - 1)
        start = pos + 1
    end

    local op = parts[1]
    if op == "QUIT" then
        break
    elseif op == "LOAD" then
        local path = parts[2]
        local chunk, err = loadfile(path, "t")
        if not chunk then
            io.write("ERR\t" .. escape_field(err) .. "\n")
        else
            loaded_chunk = chunk
            loaded_path = path
            io.write("OK\n")
        end
        io.flush()
    elseif op == "RUN" then
        local fname = parts[2]
        local seed = tonumber(parts[3]) or 0
        local max_cmds = tonumber(parts[4]) or 200
        local max_steps = tonumber(parts[5]) or 80000
        local call_args = {}
        for i = 6, #parts do
            if parts[i] ~= "" then
                call_args[#call_args + 1] = decode_arg(parts[i])
            end
        end

        -- Fresh sora runtime & isolated script environment per run
        local sora = sora_factory()
        local trace = {}
        local eval_cmd, bump_mut = make_oracle(seed, max_cmds)

        function sora.cmd(g, c, ...)
            local argc = select("#", ...)
            local raw = {}
            local key = g * 10000 + c
            if readonly_map[key] then
                for i = 1, argc do
                    raw[i] = select(i, ...)
                end
                return eval_cmd(g, c, raw)
            end
            local rec = { "C", tostring(g), tostring(c) }
            for i = 1, argc do
                local v = select(i, ...)
                raw[i] = v
                rec[#rec + 1] = encode_val(v)
            end
            trace[#trace + 1] = table.concat(rec, ",")
            return eval_cmd(g, c, raw)
        end

        function sora.call(sname, fn, ...)
            bump_mut()
            local argc = select("#", ...)
            local rec = { "K", escape_field(sname), escape_field(fn) }
            for i = 1, argc do
                rec[#rec + 1] = encode_val(select(i, ...))
            end
            trace[#trace + 1] = table.concat(rec, ",")
            if seed == 0 then return 0 elseif seed == 1 then return 1 else return 0 end
        end

        function sora.goto_script(sname, fn, ...)
            bump_mut()
            local argc = select("#", ...)
            local rec = { "G", escape_field(sname), escape_field(fn) }
            for i = 1, argc do
                rec[#rec + 1] = encode_val(select(i, ...))
            end
            trace[#trace + 1] = table.concat(rec, ",")
            return nil
        end

        local env = {
            sora = sora,
            math = math,
            string = string,
            type = type,
            tostring = tostring,
            setmetatable = setmetatable,
            error = error,
        }

        -- Bind _ENV of pre-loaded chunk to fresh env via debug.setupvalue (upvalue 1 is always _ENV)
        debug.setupvalue(loaded_chunk, 1, env)
        local ok_init, err_init = pcall(loaded_chunk)
        if not ok_init then
            io.write("ERR\tinit:" .. escape_field(err_init) .. "\n")
            io.flush()
        else
            local target_fn = env[fname]
            if type(target_fn) ~= "function" then
                io.write("ERR\tmissing_fn:" .. escape_field(fname) .. "\n")
                io.flush()
            else
                local aborted = ""
                debug.sethook(function()
                    error("__STEP_LIMIT__", 0)
                end, "", max_steps)
                local ok_run, ret_val = pcall(target_fn, table.unpack(call_args, 1, #call_args))
                debug.sethook()
                if not ok_run then
                    local emsg = tostring(ret_val)
                    if emsg:find("__MAX_CMDS__", 1, true) then
                        aborted = "MAX_CMDS"
                    elseif emsg:find("__STEP_LIMIT__", 1, true) then
                        aborted = "STEP_LIMIT"
                    else
                        aborted = "ERR:" .. escape_field(emsg)
                    end
                    ret_val = nil
                end

                -- Collect sorted final globals
                local gpairs = {}
                if type(env.globals) == "table" then
                    local gkeys = {}
                    for k in pairs(env.globals) do
                        gkeys[#gkeys + 1] = tostring(k)
                    end
                    table.sort(gkeys)
                    for _, k in ipairs(gkeys) do
                        gpairs[#gpairs + 1] = k .. "=" .. encode_val(env.globals[k])
                    end
                end

                io.write(
                    "RES\t"
                        .. aborted
                        .. "\t"
                        .. encode_val(ret_val)
                        .. "\t"
                        .. table.concat(gpairs, ";")
                        .. "\t"
                        .. table.concat(trace, "|")
                        .. "\n"
                )
                io.flush()
            end
        end
    end
end
