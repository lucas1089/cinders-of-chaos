-- Christmas decor of Cinderhold, the engine side (O792; pure logic xmas_decor_core.lua, numbers and rows
-- xmas_decor_config.lua, items data/lib/chaos_xmas_decor_ids.lua; tests tests/xmas_decor_test.lua; server/README.md
-- "Christmas decor (O792)"). The 658 Christmas items of client pair 93 dress the city's temple, depot, teleport hall
-- entrance and streets while the window is open (1 Dec - 6 Jan, Brasilia time) and go when it shuts.
--   startup  places the rows when the decor is wanted
--   tick     every cfg.tickSeconds: places or takes away the decor when the wanted state changed (the window, the forced
--            state, the config switch)
--   place    each row's item on its tile (Game.createItem), after the tile is checked again: the tile is there, not a
--            house, no teleport or floor change; a floor piece: ground, nothing blocking, no creature on its footprint;
--            a wall piece: something blocking (the wall) on the tile; a row whose item already stands there counts;
--            a refused row is skipped (counted in the status) and tried again at the next placing
--   remove   only the row's own item id on the row's tile (nothing else of the tile is touched)
--   staff    /natal [status | on | off | auto] (status group 4, the rest group 5) and the admin panel's
--            Events > Christmas decor (the admin app's remote panel commands run the same action)
-- Runtime items are not saved with the map: a restart outside the window leaves the city plain. Nothing is placed while
-- config.lua chaosClientPair is below cfg.pair (93): the older clients have no such items.
-- Lua 5.1 / LuaJIT compatible.

if not (Chaos and Chaos.keepValue) then
	dofile("data/scripts/chaos/chaos_constants.lua")
end
if not ChaosXmasDecorCore then
	dofile("data/scripts/chaos/xmas_decor_core.lua")
end

ChaosXmasDecor = ChaosXmasDecor or {}
local X = ChaosXmasDecor
local D = ChaosXmasDecorCore
local cfg = dofile("data/scripts/chaos/xmas_decor_config.lua")
local okIds, ids = pcall(dofile, "data/lib/chaos_xmas_decor_ids.lua")
X.cfg = cfg

local function log(text)
	print("[xmas] " .. text)
end

local function recordedPair()
	local f = io.open("config.lua", "r")
	if not f then
		return nil
	end
	local text = f:read("*a")
	f:close()
	local v = text:match("^%s*chaosClientPair%s*=%s*(%d+)") or text:match("\n%s*chaosClientPair%s*=%s*(%d+)")
	return v and tonumber(v) or nil
end

X.pairOk = (recordedPair() or 0) >= (cfg.pair or 93)
X.rows, X.problems = {}, {}
if okIds and type(ids) == "table" then
	X.rows, X.problems = D.parseRows(cfg, ids)
else
	X.problems = {"data/lib/chaos_xmas_decor_ids.lua: " .. tostring(ids)}
end
X.placed = X.placed or false
X.count, X.skipped = X.count or 0, X.skipped or 0

local function force()
	return Chaos.keptValue(cfg.globalStorage.force, cfg.keptAs.force)
end

local function flag(tile, name)
	local f = _G[name]
	if f == nil then
		return false
	end
	local ok, v = pcall(function() return tile:hasFlag(f) end)
	return ok and v or false
end

local function tileFor(p)
	local ok, t = pcall(Tile, Position(p.x, p.y, p.z))
	return ok and t or nil
end

local function hasOwn(tile, id)
	local ok, it = pcall(function() return tile:getItemById(id) end)
	return ok and it or nil
end

-- why a row cannot go on the map now, or nil
local function refused(row)
	local wall = row.item.kind == "wall"
	for _, p in ipairs(row.tiles) do
		local tile = tileFor(p)
		if not tile then
			return "no tile"
		end
		if tile:getHouse() or flag(tile, "TILESTATE_HOUSE") then
			return "a house tile"
		end
		if flag(tile, "TILESTATE_TELEPORT") or flag(tile, "TILESTATE_FLOORCHANGE") then
			return "a teleport or floor change"
		end
		if wall then
			if not flag(tile, "TILESTATE_BLOCKSOLID") then
				return "no wall"
			end
		else
			if not tile:getGround() then
				return "no ground"
			end
			if flag(tile, "TILESTATE_BLOCKSOLID") then
				return "something blocking"
			end
			local ok, n = pcall(function() return tile:getCreatureCount() end)
			if ok and (n or 0) > 0 then
				return "a creature on it"
			end
		end
	end
	return nil
end

-- O1038: on a campaign map the rows of the old city name tiles that are not there: the campaign rows round its temples
function X.activeRows()
	local CC = rawget(_G, "ChaosCampaign")
	local on = CC and CC.active and pcall(CC.active) and CC.active() == true
	if not on then
		return X.rows
	end
	if not X.campRows then
		local temples = {}
		for _, c in ipairs(CC.idx and CC.idx.cities or {}) do
			if c.temple then
				temples[#temples + 1] = c.temple
			end
		end
		-- the event's own tree goes first (O1168): without it nobody can take the daily gift, so a small piece gives way
		local okE, event = pcall(dofile, "data/scripts/chaos/xmas_event_config.lua")
		local rows, problems = D.campaignRows(cfg, okIds and ids or {}, temples, okE and type(event) == "table" and event.tree or nil)
		for _, p in ipairs(problems) do
			log("campaign rows: " .. p)
		end
		X.campRows = rows
	end
	return X.campRows
end

function X.place()
	local n, skipped = 0, 0
	for _, row in ipairs(X.activeRows()) do
		local tile = tileFor(row)
		if tile and hasOwn(tile, row.id) then
			n = n + 1
		elseif refused(row) then
			skipped = skipped + 1
			if row.zone == "tree" then
				log(string.format("the event tree cannot stand at %d, %d, %d (%s): nobody can take the daily gift", row.x, row.y, row.z,
					tostring(refused(row))))
			end
		else
			local ok, item = pcall(Game.createItem, row.id, 1, Position(row.x, row.y, row.z))
			if ok and item then
				n = n + 1
			else
				skipped = skipped + 1
			end
		end
	end
	X.placed, X.count, X.skipped = true, n, skipped
	return n, skipped
end

function X.remove()
	local n = 0
	for _, row in ipairs(X.activeRows()) do
		local tile = tileFor(row)
		local item = tile and hasOwn(tile, row.id)
		while item do
			pcall(function() item:remove() end)
			n = n + 1
			item = hasOwn(tile, row.id)
		end
	end
	X.placed, X.count, X.skipped = false, 0, 0
	return n
end

function X.tick(first)
	local want = D.wanted(cfg, os.time(), force(), X.pairOk)
	local step = D.step(X.placed, want)
	if first and not want then
		-- a reload while the decor stood: take away what is still on the tiles
		step = "remove"
	end
	if step == "place" then
		local n, s = X.place()
		log(string.format("placed %d items, %d rows skipped", n, s))
	elseif step == "remove" then
		local n = X.remove()
		if n > 0 or not first then
			log(string.format("removed %d items", n))
		end
	end
end

function X.status()
	return D.status(cfg, os.time(), force(), X.pairOk, X.placed, X.count, X.skipped)
end

function X.setForce(text)
	local v = D.forceOf(text)
	if not v then
		return nil, "use: /natal status | on | off | auto"
	end
	Chaos.keepValue(cfg.globalStorage.force, cfg.keptAs.force, v)
	X.tick(false)
	return X.status()
end

local startup = GlobalEvent("ChaosXmasDecorStartup")
function startup.onStartup()
	for _, p in ipairs(X.problems) do
		log("xmas_decor_config.lua: " .. p)
	end
	if not X.pairOk then
		log("config.lua chaosClientPair is below " .. (cfg.pair or 93) .. ": the Christmas decor stays away")
		return true
	end
	local ok, err = pcall(X.tick, true)
	if not ok then
		log("startup failed: " .. tostring(err))
	end
	log(X.status())
	return true
end
startup:register()

local ticker = GlobalEvent("ChaosXmasDecorTick")
function ticker.onThink(interval)
	if X.pairOk then
		pcall(X.tick, false)
	end
	return true
end
ticker:interval((cfg.tickSeconds or 300) * 1000)
ticker:register()

local function groupOf(player)
	local ok, g = pcall(function() return player:getGroup():getId() end)
	return ok and g or 0
end

local talk = TalkAction("/natal")
function talk.onSay(player, words, param)
	if groupOf(player) < (cfg.staffGroup or 4) then
		return true
	end
	local cmd = (tostring(param or ""):match("^%s*(%S*)") or ""):lower()
	local text
	if cmd == "" or cmd == "status" then
		text = X.status()
	elseif groupOf(player) < (cfg.switchGroup or 5) then
		text = "Ligar ou desligar a decoração de Natal precisa do grupo " .. (cfg.switchGroup or 5) .. "."
	else
		local s, why = X.setForce(cmd)
		text = s or why
	end
	player:sendTextMessage(MESSAGE_INFO_DESCR, "[natal] " .. text)
	return false
end
talk:separator(" ")
talk:register()

-- the admin panel (Events > Christmas decor; the admin app's "panel" remote commands run it too)
ChaosAdminPending = ChaosAdminPending or {}
ChaosAdminPending["events.xmas"] = {id = "events.xmas", category = "events", name = "Christmas decor",
	description = "Decoração de Natal de Cinderhold: o estado, ou forçar ligada / desligada (auto: a janela decide).",
	minGroup = 5, confirm = true,
	params = {{name = "mode", label = "Mode", type = "select", options = {{value = "status", label = "Status"},
		{value = "on", label = "Ligar agora"}, {value = "off", label = "Desligar agora"},
		{value = "auto", label = "A janela decide"}}}},
	handler = function(actor, p)
		if p.mode == "status" then
			return true, X.status()
		end
		local s, why = X.setForce(p.mode)
		if not s then
			return false, why
		end
		return true, s
	end}

return X
