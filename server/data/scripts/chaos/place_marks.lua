-- Place labels and interaction marks (O889, client game_placemarks; server/README.md "Place labels and marks (O889)").
-- The client draws the place names over the hunt teleports, their ways back, the hall's floor and quest labels, the
-- city portals and the fixed tile labels itself (a label widget on the tile, in the player's language, Options >
-- Interface "Place labels and marks"), plus a small mark over NPCs by what they do and over usable objects. This file
-- answers the client's hello with one list (place_marks_core.lua K.payload) and remembers which players draw the labels:
-- hunt_teleports.lua, cityportals_fx.lua and tile_labels.lua skip their orange text for them (ChaosPlaceMarks.drawsLabels).
-- An old client sends no hello and keeps the orange texts. The roulette levers and crafting tables come from the map scan
-- of the install step placemarks (config `find`, data/lib/chaos_place_marks_found.lua).
-- Assumed engine API (TFS 1.4): CreatureEvent extendedopcode / login / logout, ItemType(id):getClientId().
if not Chaos then
	dofile("data/scripts/chaos/chaos_constants.lua")
end
dofile("data/scripts/chaos/place_marks_core.lua")

ChaosPlaceMarks = ChaosPlaceMarks or {}
local X = ChaosPlaceMarks
local K = ChaosPlaceMarksCore
X.config = dofile("data/scripts/chaos/place_marks_config.lua")
local cfg = X.config
local OPCODE = ChaosOpcodes.placeMarks or cfg.opcode
X.clients = X.clients or {}  -- player id -> true while that client draws the labels
X.extra = X.extra or {}      -- points other scripts registered: {kind, pos}

for _, p in ipairs(K.validate(cfg)) do
	print("[place_marks] " .. p)
end

local function readConfig(path)
	local ok, t = pcall(dofile, path)
	return ok and type(t) == "table" and t or nil
end

-- the roulette levers and crafting tables the install step found on the map (config `find`, tools/gen_place_marks.py);
-- read once, the ids with no mark logged once
function X.found()
	if X.foundList then
		return X.foundList
	end
	local list, logs = K.foundPoints(cfg, cfg.find and readConfig(cfg.foundFile or "data/lib/chaos_place_marks_found.lua"))
	for _, l in ipairs(logs) do
		print("[place_marks] " .. l)
	end
	X.foundList = list
	return list
end

function X.drawsLabels(player)
	if not cfg.enabled or not player then
		return false
	end
	local ok, id = pcall(player.getId, player)
	return ok and X.clients[id] == true
end

-- another script names an object at a tile (a roulette, a forge): it is in the next list
function X.point(kind, pos)
	if type(kind) == "string" and type(pos) == "table" then
		X.extra[#X.extra + 1] = {kind = kind, pos = {x = pos.x, y = pos.y, z = pos.z}}
		X.cache = nil
	end
end

local function sourceList(name, fn)
	if not (cfg.sources or {})[name] then
		return {}
	end
	local ok, list = pcall(fn)
	if not ok then
		print("[place_marks] " .. name .. ": " .. tostring(list))
		return {}
	end
	return type(list) == "table" and list or {}
end

function X.build()
	local hunts = sourceList("hunts", function()
		return ChaosHuntTeleports and ChaosHuntTeleports.placeLabels and ChaosHuntTeleports.placeLabels() or {}
	end)
	local portals = sourceList("portals", function()
		return ChaosCityPortals and ChaosCityPortals.placeLabels and ChaosCityPortals.placeLabels() or {}
	end)
	local tiles = sourceList("tiles", function()
		local out = {}
		local list = ChaosTileLabels and ChaosTileLabels.list and ChaosTileLabels.list() or {}
		for _, l in ipairs(list) do
			out[#out + 1] = {pos = {x = l.x, y = l.y, z = l.z}, en = l.text, pt = l.text}
		end
		return out
	end)
	local campaign = sourceList("campaign", function()
		return ChaosCampaign and ChaosCampaign.placeLabels and ChaosCampaign.placeLabels() or {}
	end)
	local found = sourceList("found", function() return K.foundLabels(cfg, X.found()) end)
	local labels = K.labels(cfg, {hunts, portals, tiles, campaign, found})
	local ids = K.objectIds(cfg, readConfig("data/scripts/chaos/depot_config.lua"),
		readConfig("data/scripts/chaos/season_config.lua"))
	local objects = K.clientObjects(ids, function(id)
		local ok, cid = pcall(function()
			local it = ItemType(id)
			return it and it:getClientId()
		end)
		return ok and cid or nil
	end)
	local extra = {}
	for _, list in ipairs({X.found(), X.extra}) do
		for _, pt in ipairs(list) do
			extra[#extra + 1] = pt
		end
	end
	return K.payload(cfg, labels, objects, K.points(cfg, extra))
end

function X.payload()
	local now = os.time() * 1000
	if not X.cache or now - (X.cacheAt or 0) >= (cfg.cacheMs or 15000) then
		X.cache = X.build()
		X.cacheAt = now
	end
	return X.cache
end

function X.hello(player, data)
	local on = K.helloOn(data)
	X.clients[player:getId()] = on or nil
	if on then
		Chaos.send(player, OPCODE, "marks", X.payload())
	end
end

local ext = CreatureEvent("ChaosPlaceMarksExtended")
function ext.onExtendedOpcode(player, opcode, buffer)
	if opcode ~= OPCODE or not cfg.enabled then
		return
	end
	local msg = Chaos.decode(buffer)
	if msg and msg.action == "pz" and ChaosPzBorder then -- the edge of the protection zone (O1256, pz_border.lua)
		if Chaos.limited and Chaos.limited(player, "placemarks.pz", ChaosPzBorder.config.limitMs) then
			return
		end
		local ok, err = pcall(ChaosPzBorder.ask, player, msg.data)
		if not ok then
			print("[pz_border] " .. tostring(err))
		end
		return
	end
	if not msg or msg.action ~= "hello" then
		return
	end
	if Chaos.limited and Chaos.limited(player, "placemarks.hello", 1000) then
		return
	end
	local ok, err = pcall(X.hello, player, msg.data)
	if not ok then
		print("[place_marks] " .. tostring(err))
	end
end
ext:type("extendedopcode")
ext:register()

local login = CreatureEvent("ChaosPlaceMarksLogin")
function login.onLogin(player)
	player:registerEvent("ChaosPlaceMarksExtended")
	player:registerEvent("ChaosPlaceMarksLogout")
	X.clients[player:getId()] = nil
	return true
end
login:type("login")
login:register()

local logout = CreatureEvent("ChaosPlaceMarksLogout")
function logout.onLogout(player)
	X.clients[player:getId()] = nil
	return true
end
logout:type("logout")
logout:register()
