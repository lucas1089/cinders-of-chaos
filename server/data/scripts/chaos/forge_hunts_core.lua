-- Hunts made whole in the Forge (O1086): what a row of forge_hunts_config.lua may say and the Archivist's tale made of it. No engine calls:
-- tales_config.lua, tests/forge_hunts_test.lua and the Forge (tools/forge/huntmaker.lua) read it. Lua 5.1 / LuaJIT and 5.3.
local M = {}
local FACTION = {vigil = true, compact = true, choir = true, circle = true}

-- what the Archivist's tales pay at a level: gold, xpLevels, rep (between two rows of the curve in proportion)
function M.worth(cfg, level)
	local c = cfg.curve
	if level <= c[1][1] then
		return c[1][2], c[1][3], c[1][4]
	end
	for i = 2, #c do
		local a, b = c[i - 1], c[i]
		if level <= b[1] then
			local f = (level - a[1]) / (b[1] - a[1])
			return math.floor(a[2] + (b[2] - a[2]) * f), a[3] + (b[3] - a[3]) * f, math.floor(a[4] + (b[4] - a[4]) * f)
		end
	end
	local z = c[#c]
	return z[2], z[3], z[4]
end

local function both(t)
	return type(t) == "table" and type(t.en) == "string" and t.en ~= "" and type(t.pt) == "string" and t.pt ~= ""
end

-- {{key, code, value}, ...}: what is wrong with the rows. zones: {[id] = {low, high, monsters = {lower name = true}}} of the campaign, when known
function M.faults(cfg, zones)
	local out, keys, slots, lords, last = {}, {}, {}, {}, cfg.slots.first - 1
	local function bad(h, code, v)
		out[#out + 1] = {tostring(h.key), code, tostring(v or "")}
	end
	for _, h in ipairs(cfg.hunts) do
		if type(h.key) ~= "string" or not h.key:match("^[a-z][a-z0-9_]+$") or keys[h.key] then
			bad(h, "key")
		end
		keys[h.key or ""] = true
		if type(h.slot) ~= "number" or h.slot < cfg.slots.first or h.slot > cfg.slots.last or slots[h.slot] or h.slot <= last then
			bad(h, "slot", h.slot)
		end
		slots[h.slot or 0], last = true, math.max(last, h.slot or 0)
		if not FACTION[h.faction] then
			bad(h, "faction", h.faction)
		end
		for _, k in ipairs({"name", "story", "outro"}) do
			if not both(h[k]) then
				bad(h, "text", k)
			end
		end
		if type(h.zoneName) ~= "string" or h.zoneName == "" then
			bad(h, "text", "zoneName")
		end
		local kill, lord, r = h.kill or {}, h.lord or {}, h.rewards or {}
		if type(kill.count) ~= "number" or kill.count < 10 or kill.count > 200 then
			bad(h, "count", kill.count)
		end
		if #(kill.monsters or {}) < 1 then
			bad(h, "monsters")
		end
		local ln = tostring(lord.name or "")
		if #ln < 3 or #ln > 40 or lords[ln:lower()] or ln:lower() == tostring(lord.monster or ""):lower() then
			bad(h, "lord", ln)
		end
		lords[ln:lower()] = true
		local gold, xp, rep = M.worth(cfg, h.level or 1)
		if type(r.gold) ~= "number" or r.gold < 0 or r.gold > gold * cfg.over then
			bad(h, "gold", math.floor(gold * cfg.over))
		end
		if type(r.xpLevels) ~= "number" or r.xpLevels < 0 or r.xpLevels > xp * cfg.over + 1e-9 then
			bad(h, "xp", string.format("%.2f", xp * cfg.over))
		end
		if type(r.rep) ~= "number" or r.rep < 0 or r.rep > rep * cfg.over then
			bad(h, "rep", math.floor(rep * cfg.over))
		end
		if type(h.level) ~= "number" or type(h.top) ~= "number" or h.top < h.level then
			bad(h, "level", h.level)
		elseif zones then
			local z = zones[h.zone]
			if not z then
				bad(h, "zone", h.zone)
			else
				if h.level < z.low or h.level > z.high then
					bad(h, "level", h.level)
				end
				for _, n in ipairs(z.monsters and kill.monsters or {}) do -- a story zone may leave its monsters to the generator
					if not z.monsters[n:lower()] then
						bad(h, "notthere", n)
					end
				end
			end
		end
	end
	if type(cfg.used) ~= "number" or cfg.used < last then
		out[#out + 1] = {"", "used", tostring(cfg.used)}
	end
	return out
end

-- the names of the monsters in a line: "A", "A or B", "A, B or C"
local function names(list, word)
	if #list < 2 then
		return list[1] or ""
	end
	return table.concat(list, ", ", 1, #list - 1) .. word .. list[#list]
end

-- the tale of a row (tales_config.lua `tales`), or nil while the running map has no such zone: the generator marks the lord's spot as the
-- place "tale.<key>.elite" (tools/world_campaign.py campaign_places), so a map without the hunt never offers its tale
-- the English name of a zone (O1064, data/lib/chaos_place_names.lua); the text of a pt-BR player keeps the world's own
local places
local function english(name)
	if not places then
		local ok, t = pcall(dofile, "data/lib/chaos_place_names.lua")
		places = ok and type(t) == "table" and t or {}
	end
	return places[name] or name
end

function M.tale(h, place)
	local at = place("tale." .. h.key .. ".elite", {})
	if type(at) ~= "table" or type(at.pos) ~= "table" or not at.campaignZone then
		return nil
	end
	local list = {}
	for i, n in ipairs(h.kill.monsters) do
		list[i] = n
	end
	return {
		key = h.key, slot = h.slot, minLevel = h.level, band = {h.level, h.top}, faction = h.faction, name = h.name, story = h.story,
		steps = {
			{kind = "kill", count = h.kill.count, monsters = list, text = {
				en = string.format("Slay %d creatures of %s: %s", h.kill.count, english(h.zoneName), names(list, " or ")),
				pt = string.format("Mate %d criaturas de %s: %s", h.kill.count, h.zoneName, names(list, " ou "))}},
			{kind = "elite", pos = at.pos, radius = 8, monster = h.lord.monster, name = h.lord.name, text = {
				en = string.format("Defeat %s at the marked spot in %s", h.lord.name, english(h.zoneName)),
				pt = string.format("Derrote %s no ponto marcado em %s", h.lord.name, h.zoneName)}},
			{kind = "report", text = {en = "Tell the Archivist how it ended", pt = "Conte à Arquivista como terminou"}}
		},
		rewards = {xpLevels = h.rewards.xpLevels, gold = h.rewards.gold, rep = h.rewards.rep}, outro = h.outro
	}
end

function M.tales(cfg, place)
	local out = {}
	for _, h in ipairs(cfg.hunts) do
		out[#out + 1] = M.tale(h, place)
	end
	return out
end

return M
