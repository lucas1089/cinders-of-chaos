-- Cinders Forge, the player's journey (O1158): every level where something new opens, read from the server's own configs of the tree this runs
-- in. Run from a server/ folder: journey.lua FOLDER_OF_THIS_FILE NAMES (the *_config names, commas between). Prints one JSON: {events = {{level, kind, pt, en, file, off?, voc?}, ...},
-- vocations = {...}, unnamed = {configs with a minLevel and no row in SYSTEMS}, missing = {rows of SYSTEMS that found nothing}}.
local J = dofile(arg[1] .. "/jsonout.lua")
local DIR, NAMES = "data/scripts/chaos/", {}
for name in arg[2]:gmatch("[^,]+") do NAMES[#NAMES + 1] = name end
local events, unnamed, missing = {}, {}, {}

local function read(name)
	local seen = {}
	for k in pairs(_G) do seen[k] = true end
	local ok, r = pcall(dofile, DIR .. name .. ".lua")
	if not ok then return nil end
	if type(r) == "table" then return r end
	for k, v in pairs(_G) do
		if not seen[k] and type(v) == "table" and k:match("Config$") then return v end
	end
end
local function add(level, kind, pt, en, file, off, more)
	level = tonumber(level)
	if not level then return end
	local e = {level = math.max(1, math.floor(level)), kind = kind, pt = pt, en = en or pt, file = file}
	if off then e.off = true end
	for k, v in pairs(more or {}) do e[k] = v end
	events[#events + 1] = e
end

-- a system opens at `minLevel` of its config, else where the third value says
local SYSTEMS = {
	arena_config = {"Arena", "Arena"}, atlas_config = {"Atlas de waystones", "Waystone atlas"}, battleground_config = {"Campo de batalha", "Battleground"},
	bazaar_config = {"Bazar de personagens", "Character Bazaar"}, build_trends_config = {"Builds em alta", "Build trends"}, charms_config = {"Charms do bestiário", "Bestiary charms"},
	conquest_config = {"Conquest Tokens", "Conquest Tokens"}, descent_config = {"Ember Descent", "Ember Descent"}, slaughter_config = {"Campos do Massacre", "Slaughtering Grounds"}, emberatlas_config = {"Ember Atlas", "Ember Atlas"}, factions_config = {"Facções", "Factions"},
	gamble_config = {"Apostador", "Gambler"}, guildboss_config = {"Chefe de guilda", "Guild boss"}, guildwar_config = {"Guerra de guildas", "Guild wars"}, hideout_config = {"Refúgio", "Hideout"},
	invasion_config = {"Invasões", "Invasions"}, loadouts_config = {"Conjuntos salvos", "Loadouts"}, market_config = {"Mercado", "Market"}, minievents_config = {"Mini-eventos", "Mini-events"},
	orbexchange_config = {"Troca de orbes", "Orb Exchange"}, pets_config = {"Mascotes", "Pets"}, professions_config = {"Profissões", "Professions"}, pvpzone_config = {"Zona de PvP", "PvP zone"},
	raid_config = {"Raide do Ashen Sepulchre", "Ashen Sepulchre raid"}, rarityforge_config = {"Forja de raridade", "Rarity Forge"}, realmwar_config = {"Guerra dos Reinos", "Realm War"}, seasonpass_config = {"Passe da temporada", "Season pass"},
	siege_config = {"Cerco", "Siege"}, spell_ranks_config = {"Postos de magia", "Spell ranks"}, transmog_config = {"Transmutação", "Transmog"}, wandering_paths_config = {"Caminhos errantes", "Wandering paths"},
	waystone_atlas_config = {"Fim de jogo das waystones", "Waystone endgame"},
	nemesis_config = {"Nêmesis", "Nemesis"}, ashrite_config = {"Rito das Cinzas", "Ashen Rite"}
}
local QUIET = {trainer_meter_config = true} -- a tool, nothing a player waits for
-- the first number named minLevel, two tables deep at most
local function deep(t, depth)
	if type(t) ~= "table" then return nil end
	if type(t.minLevel) == "number" then return t.minLevel end
	if depth == 0 then return nil end
	local best
	for _, v in pairs(t) do
		local n = deep(v, depth - 1)
		if n and (not best or n < best) then best = n end
	end
	return best
end
local found = {}
for _, name in ipairs(NAMES) do
	local c = (name:match("^new_spells") or name:match("^clientguard")) and nil or read(name)
	local row = SYSTEMS[name]
	if row and c then
		found[name] = true
		add(c.minLevel or deep(c, 2), "system", row[1], row[2], name, c.enabled == false)
	elseif c and type(c.minLevel) == "number" and not QUIET[name] then
		unnamed[#unnamed + 1] = name
	end
end
for name in pairs(SYSTEMS) do
	if not found[name] then missing[#missing + 1] = name end
end

local function each(list) return ipairs(type(list) == "table" and list or {}) end
local function part(what, fn)
	local ok = pcall(fn)
	if not ok then missing[#missing + 1] = what end
end
part("trials_config", function()
	local c, n = read("trials_config"), 0
	for _, list in pairs(c) do
		for _, t in each(list) do
			if type(t) == "table" and t.name and t.minLevel then n = n + 1; add(t.minLevel, "boss", "Provação: " .. t.name, "Trial: " .. t.name, "trials_config") end
		end
	end
	assert(n > 0)
end)
part("pinnacle_config", function()
	local n = 0
	local function go(t, d)
		for _, v in pairs(t) do
			if type(v) == "table" then
				if v.minLevel and v.refLevel and v.name then n = n + 1; add(v.minLevel, "boss", v.name, v.name, "pinnacle_config") elseif d > 0 then go(v, d - 1) end
			end
		end
	end
	go(read("pinnacle_config"), 2)
	assert(n > 0)
end)
part("uber_config", function()
	local n = 0
	local function go(t, d, key)
		for k, v in pairs(t) do
			if type(v) == "table" then
				if v.minLevel and (v.name or v.title) then n = n + 1; add(v.minLevel, "boss", v.name or v.title, nil, "uber_config") elseif d > 0 then go(v, d - 1, k) end
			end
		end
	end
	go(read("uber_config"), 2)
	assert(n > 0)
end)
part("pocketboss_config", function()
	local low = deep(read("pocketboss_config"), 2)
	add(low, "boss", "Chefes de bolso", "Pocket bosses", "pocketboss_config")
	assert(low)
end)
part("rift_config", function()
	local levels = read("rift_config").warn.levels
	for tier, level in each(levels) do
		add(level, "content", "Rift de nível " .. tier .. " sozinho", "Rift tier " .. tier .. " alone", "rift_config")
	end
	assert(#levels > 0)
end)
part("waystone_tiers_config", function()
	local n = 0
	for _, t in each(read("waystone_tiers_config").tiers) do
		n = n + 1
		add(t.level, "content", "Waystone de nível " .. n, "Waystone tier " .. n, "waystone_tiers_config")
	end
	assert(n > 0)
end)
part("areagen_config", function()
	local n = 0
	local function go(t, d)
		for _, v in pairs(t) do
			if type(v) == "table" then
				if type(v.dungeon) == "table" and v.dungeon.level then n = n + 1; add(v.dungeon.level, "content", "Masmorra: " .. (v.dungeon.title or v.name), "Dungeon: " .. (v.dungeon.title or v.name), "areagen_config") end
				if d > 0 then go(v, d - 1) end
			end
		end
	end
	go(read("areagen_config"), 2)
	assert(n > 0)
end)
part("tales_config", function()
	local n, here = 0, read("tales_campaign_config") or {}
	for _, t in each(read("tales_config").tales) do
		n = n + 1
		local name = ((here.tales or {})[t.key] or {}).name or t.name -- the campaign tells some of them under another name
		add(t.minLevel, "story", "Conto: " .. t.name.pt, "Tale: " .. t.name.en, "tales_config", false, {world = "base"})
		add(t.minLevel, "story", "Conto: " .. name.pt, "Tale: " .. name.en, "tales_config", false, {world = "campaign"})
	end
	for _, t in each(here.high) do add(t.minLevel, "story", "Conto: " .. t.name.pt, "Tale: " .. t.name.en, "tales_campaign_config", false, {world = "campaign"}) end
	assert(n > 0)
end)
part("mainquest_config", function()
	local c, steps, first = read("mainquest_config"), 0, {}
	for _, s in each(c.steps) do
		steps = steps + 1
		if s.ch and (not first[s.ch] or s.level < first[s.ch]) then first[s.ch] = s.level end
	end
	for ch, level in pairs(first) do add(level, "story", "História principal, capítulo " .. ch, "Main story, chapter " .. ch, "mainquest_config") end
	assert(steps > 0)
end)
part("goals_config", function()
	local c = read("goals_config")
	for _, h in each(c.hunts) do add(h.level[1], "hunt", h.name, h.name, "goals_config", false, {to = h.level[2], id = h.id, world = "base"}) end
	for _, g in each(c.goals) do
		if g.stat == "level" then
			if g.target then add(g.target, "mark", g.title.pt, g.title.en, "goals_config") end
		else
			add(g.level, "goal", g.title.pt, g.title.en, "goals_config")
		end
	end
	assert(#c.hunts > 0)
end)

local vocations = {}
part("progression_model", function()
	ChaosProgressionLib = true
	local M = dofile("tools/progression_model.lua")
	local KIND = {spell = {"Magia: %s", "Spell: %s"}, form1 = {"%s: Forma I", "%s: Form I"}, form2 = {"%s: Forma II", "%s: Form II"}, awaken = {"%s: despertar", "%s: awakening"}, slot = {"Espaço de magia desperta", "Awakened spell slot"}, socket = {"%s: encaixe de suporte", "%s: support socket"}}
	for voc, list in pairs((M.milestones())) do
		vocations[#vocations + 1] = voc
		for _, m in ipairs(list) do
			local k = KIND[m.kind] or KIND[tostring(m.kind):match("^%a+")] or {"%s", "%s"}
			add(m.level, "spell", (k[1]:gsub("%%s", function() return m.name or "" end)), (k[2]:gsub("%%s", function() return m.name or "" end)), "spell_milestones_config", false, {voc = voc})
		end
	end
	table.sort(vocations)
end)
table.sort(events, function(a, b)
	if a.level ~= b.level then return a.level < b.level end
	if a.kind ~= b.kind then return a.kind < b.kind end
	if a.pt ~= b.pt then return a.pt < b.pt end
	return (a.voc or a.world or "") < (b.voc or b.world or "")
end)
table.sort(unnamed)
table.sort(missing)
print(J.json({events = events, vocations = vocations, unnamed = unnamed, missing = missing}))
