-- The start level of every NPC a quest, tale, faction or service config names (O1030): the lowest character level
-- whose content that NPC gives or takes. Read by tools/world_campaign.py (which campaign city holds the NPC's stall)
-- and tools/campaign_audit.py (`npcs`: every NPC exists on the world and its city's level is at most this one).
-- usage (from server/): luajit tools/npc_levels.lua   ->  one line a NPC: name<TAB>level<TAB>source
-- Lua 5.1 / LuaJIT and Lua 5.3.
local D = "data/scripts/chaos/"
local out, order = {}, {}

local function add(name, level, source)
	if type(name) ~= "string" or name == "" then
		return
	end
	level = math.max(1, math.floor(tonumber(level) or 1))
	local o = out[name]
	if not o then
		out[name] = {level = level, source = source}
		order[#order + 1] = name
	elseif level < o.level then
		o.level, o.source = level, source
	end
end

local function load(f)
	local ok, t = pcall(dofile, D .. f)
	if not ok or type(t) ~= "table" then
		error("npc_levels: " .. f .. " does not load: " .. tostring(t))
	end
	return t
end

local function minOf(list, key, dflt)
	local m
	for _, e in ipairs(list or {}) do
		local v = tonumber(e[key])
		if v and (not m or v < m) then
			m = v
		end
	end
	return m or dflt
end

-- the tales: the Archivist gives every tale; a faction's NPC holds the faction's tales and every talk step names its NPC
local tales = load("tales_config.lua")
local fac = load("factions_config.lua")
local facNpc = {}
for _, f in ipairs(fac.factions or {}) do
	if f.npc and f.npc.name then
		facNpc[f.key] = f.npc.name
	end
end
add(tales.npc and tales.npc.name, minOf(tales.tales, "minLevel", 1), "tales_config.lua")
for _, t in ipairs(tales.tales or {}) do
	if t.faction and facNpc[t.faction] then
		add(facNpc[t.faction], t.minLevel, "tales_config.lua " .. t.key)
	end
	for _, s in ipairs(t.steps or {}) do
		if type(s) == "table" and s.kind == "talk" and s.npc then
			add(s.npc, t.minLevel, "tales_config.lua " .. t.key)
		end
	end
end
-- a faction NPC with no tale talks from level 1 (its contracts follow the character's level)
for _, f in ipairs(fac.factions or {}) do
	add(f.npc and f.npc.name, out[f.npc and f.npc.name or ""] and out[f.npc.name].level or 1, "factions_config.lua")
end

local sq = load("spellquest_config.lua")
add(sq.npc and sq.npc.name, minOf(sq.quests, "level", 1), "spellquest_config.lua")
local tr = load("trials_config.lua")
add(tr.npc and tr.npc.name, minOf(tr.tiers, "minLevel", 1), "trials_config.lua")
local cm = load("candlemarks_config.lua")
add(cm.npc and cm.npc.name, cm.minLevel or 1, "candlemarks_config.lua")
local cq = load("conquest_config.lua")
add(cq.npc and cq.npc.name, cq.minLevel or 1, "conquest_config.lua")
local pn = load("pinnacle_config.lua")
add(pn.npc and pn.npc.name, minOf(pn.bosses, "minLevel", 1), "pinnacle_config.lua")
local aq = load("ascension_quest_config.lua")
local cons = io.open(D .. "chaos_constants.lua", "r")
local text = cons and cons:read("*a") or ""
if cons then
	cons:close()
end
add(aq.npc and aq.npc.name, tonumber(text:match("ascension%s*=%s*{%s*minLevel%s*=%s*(%d+)")) or 1, "chaos_constants.lua ascension")
for _, n in pairs(load("service_npcs_config.lua").npcs or {}) do
	add(n.name, 1, "service_npcs_config.lua")
end
local ip = load("item_prices_config.lua")
add(ip.npc and ip.npc.name, 1, "item_prices_config.lua")
local pr = load("professions_config.lua")
add(pr.broker and pr.broker.npc, 1, "professions_config.lua")
local gb = load("gamble_config.lua")
add(gb.npc and gb.npc.name, 1, "gamble_config.lua")
local ap = load("apothecary_config.lua")
add(type(ap.npc) == "string" and ap.npc or (ap.npc and ap.npc.name), 1, "apothecary_config.lua")
local inv = load("invasion_config.lua")
local m = inv.worldEvents and inv.worldEvents.merchant
add(m and (m.npc or m.name), 1, "invasion_config.lua worldEvents.merchant")

table.sort(order)
for _, name in ipairs(order) do
	print(name .. "\t" .. out[name].level .. "\t" .. out[name].source)
end
