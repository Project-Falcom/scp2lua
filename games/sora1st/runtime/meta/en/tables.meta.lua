---@meta
-- Placeholder game table ID definitions (no game data bundled).
-- Run `python3 -m tools.scp2lua gen-tables --game-dir <GAME_DIR> --runtime-dir <RUNTIME_DIR>`
-- to generate local runtime/id/*.lua and populate meta/<lang>/tables.meta.lua (ZH / ZW / KR).

---Item IDs (t_item.tbl)
---@alias sora.item_id integer

---Skill / Craft / Arts IDs (t_skill.tbl)
---@alias sora.skill_id integer

---Quest IDs (t_quest.tbl)
---@alias sora.quest_id integer

---Character / NPC IDs (t_name.tbl)
---@alias sora.chara_name_id integer

---BGM track IDs (t_bgm.tbl)
---@alias sora.bgm_id integer

---Multi-locale read-only name-to-ID lookup tables
---@class sora.id
---@field item table<string, integer> Item IDs (t_item.tbl)
---@field skill table<string, integer> Skill / Craft / Arts IDs (t_skill.tbl)
---@field quest table<string, integer> Quest IDs (t_quest.tbl)
---@field chara table<string, integer> Character / NPC IDs (t_name.tbl)
---@field bgm table<string, integer> BGM track IDs (t_bgm.tbl)
sora.id = {}
