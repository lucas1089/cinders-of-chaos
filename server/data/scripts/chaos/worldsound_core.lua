-- World sounds (O888; client game_chaossound; server/README.md "World sounds (O888)"): which items are doors (by
-- material, open or closed), levers and containers of a sound kind. Pure logic: the engine file worldsound.lua hands in
-- the item type facts, the tests a table. Lua 5.1 / LuaJIT / 5.3.
ChaosWorldSoundCore = ChaosWorldSoundCore or {}
local W = ChaosWorldSoundCore

W.VERSION = 1
W.MATERIALS = {"wood", "iron", "stone", "fence", "curtain"}
W.CONTAINERS = {"chest", "crate", "drawer", "coffin"}

local function has(name, words)
	for _, w in ipairs(words) do
		if name:find(w, 1, true) then
			return true
		end
	end
	return false
end

-- the material of a door from its name (lower case); words in worldsound_config.lua `doorWords`, tried in the order of
-- `doorOrder`; a door no word names is wood (the stock "door", "gate of expertise", "quest door" are wooden)
function W.doorMaterial(name, cfg)
	name = tostring(name or ""):lower()
	if cfg.woodFirst and has(name, cfg.woodFirst) then
		return "wood"
	end
	for _, mat in ipairs(cfg.doorOrder) do
		if has(name, cfg.doorWords[mat]) then
			return mat
		end
	end
	return "wood"
end

-- the sound kind of a container from its name; nil for a bag, a backpack or anything not named
function W.containerKind(name, cfg)
	name = tostring(name or ""):lower()
	if has(name, cfg.notContainer) then
		return nil
	end
	for _, k in ipairs(W.CONTAINERS) do
		if has(name, cfg.containerWords[k]) then
			return k
		end
	end
	return nil
end

-- the kind of one item. facts: {name, door = bool, blocking = bool, container = bool}. Returns
-- "door", material, open | "lever" | "container", kind | nil
function W.classify(facts, cfg)
	if type(facts) ~= "table" or not facts.name or facts.name == "" then
		return nil
	end
	local name = tostring(facts.name):lower()
	if facts.door then
		return "door", W.doorMaterial(name, cfg), not facts.blocking
	end
	if has(name, cfg.leverWords) then
		return "lever"
	end
	if facts.container then
		local k = W.containerKind(name, cfg)
		if k then
			return "container", k
		end
	end
	return nil
end

-- the message for the client: every item id from 100 to cfg.maxId. factsOf(id) -> facts or nil (no such item).
-- {v = 1, door = {wood = {o = {...}, c = {...}}, ...}, lever = {...}, chest = {...}, crate = {...}, drawer = {...}, coffin = {...}}
function W.build(factsOf, cfg)
	local msg = {v = W.VERSION, door = {}, lever = {}}
	for _, mat in ipairs(W.MATERIALS) do
		msg.door[mat] = {o = {}, c = {}}
	end
	for _, k in ipairs(W.CONTAINERS) do
		msg[k] = {}
	end
	local count = 0
	for id = cfg.minId or 100, cfg.maxId do
		local facts = factsOf(id)
		if facts then
			local kind, a, b = W.classify(facts, cfg)
			if kind == "door" then
				local list = msg.door[a][b and "o" or "c"]
				list[#list + 1] = id
				count = count + 1
			elseif kind == "lever" then
				msg.lever[#msg.lever + 1] = id
				count = count + 1
			elseif kind == "container" then
				msg[a][#msg[a] + 1] = id
				count = count + 1
			end
		end
	end
	return msg, count
end

-- The client sees client item ids (thing:getId() there). toClient(id) -> client id (ItemType:getClientId):
-- the server ids of a message as client ids, sorted (an item without a client id is left out).
function W.toClientIds(msg, toClient)
	local function map(list)
		local out, seen = {}, {}
		for _, id in ipairs(list) do
			local c = tonumber(toClient(id))
			if c and c > 0 and not seen[c] then
				seen[c] = true
				out[#out + 1] = c
			end
		end
		table.sort(out)
		return out
	end
	local res = {v = msg.v, door = {}, lever = map(msg.lever)}
	for mat, d in pairs(msg.door) do
		res.door[mat] = {o = map(d.o), c = map(d.c)}
	end
	for _, k in ipairs(W.CONTAINERS) do
		res[k] = map(msg[k] or {})
	end
	return res
end

-- ---------------------------------------------------------------- monster sound families (O891)
-- The families the client has sounds for (game_chaossound soundlogic.lua S.FAMILIES; gen_monster_families.py FAMILIES).
W.FAMILIES = {"undead", "ghost", "beast", "insect", "demon", "dragon", "fire", "ice", "earth", "energy", "humanoid",
	"golem", "slime"}
W.FAMILIES_VERSION = 1

-- The client message of the family table (monstersound_families.lua: family -> names in lower case):
--     families {v = 1, f = {undead = {"rat", ...}, ...}}
-- Only the known families and string names go out, sorted; returns msg, count of names.
function W.familiesMessage(tbl)
	local f, count = {}, 0
	for _, fam in ipairs(W.FAMILIES) do
		local list = {}
		for _, name in ipairs(type(tbl) == "table" and type(tbl[fam]) == "table" and tbl[fam] or {}) do
			if type(name) == "string" and name ~= "" then
				list[#list + 1] = name:lower()
			end
		end
		table.sort(list)
		count = count + #list
		f[fam] = list
	end
	return {v = W.FAMILIES_VERSION, f = f}, count
end
