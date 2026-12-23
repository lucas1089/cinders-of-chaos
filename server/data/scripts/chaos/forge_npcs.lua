-- NPCs made in the Forge (O1082, forge_npcs_config.lua): this file only places them at startup, on their tile or beside a town's temple.
-- The talk is data/npc/scripts/forge_npc.lua. No opcode, no storage key, no table. An empty list does nothing.
-- Lua 5.1 / LuaJIT. Assumed engine API (TFS 1.4): GlobalEvent, addEvent, Tile, Town, Position, Game.getSpectators, configManager.
if not Chaos then
	dofile("data/scripts/chaos/chaos_constants.lua")
end
if not ChaosForgeNpcsCore then
	dofile("data/scripts/chaos/forge_npcs_core.lua")
end
if not ChaosNpcPlace then
	dofile("data/scripts/chaos/npc_place.lua")
end

ChaosForgeNpcs = ChaosForgeNpcs or {}
local M = ChaosForgeNpcs
M.cfg = dofile("data/scripts/chaos/forge_npcs_config.lua")

local function log(text)
	print("[Chaos forge npcs] " .. text)
end

-- the map the server runs, "" when the engine does not say
function M.mapName()
	local ok, name = pcall(function() return configManager.getString(configKeys.MAP_NAME) end)
	return ok and type(name) == "string" and name or ""
end

-- places one NPC; true, or false and why
function M.place(npc)
	local p = npc.place
	if p.map and p.map ~= M.mapName() then
		return false, "another map"
	end
	if p.town then
		local town = Town(p.town)
		local temple = town and town:getTemplePosition()
		if not temple then
			return false, "no town " .. p.town
		end
		return ChaosNpcPlace.place(npc.name, temple, M.cfg.offsets, {inView = true}) and true or false, "no free tile by the temple"
	end
	local pos = Position(p.x, p.y, p.z)
	local tile = Tile(pos)
	if not tile or not tile:getGround() then
		return false, string.format("no ground at %d,%d,%d", p.x, p.y, p.z)
	end
	for _, c in ipairs(Game.getSpectators(pos, false, false, 2, 2, 2, 2)) do -- a reload: it stands there already
		if c:isNpc() and c:getName():lower() == npc.name:lower() then
			return true
		end
	end
	return ChaosNpcPlace.create(npc.name, pos) and true or false, "the tile took no NPC"
end

function M.placeAll()
	local placed = 0
	for _, npc in ipairs(M.cfg.npcs) do
		local ran, ok, why = pcall(M.place, npc)
		if ran and ok then
			placed = placed + 1
		else
			log(npc.name .. " not placed: " .. tostring(ran and why or ok))
		end
	end
	return placed
end

local startup = GlobalEvent("ChaosForgeNpcsStartup")
function startup.onStartup()
	if not M.cfg.enabled or #M.cfg.npcs == 0 then
		return true
	end
	for _, p in ipairs(ChaosForgeNpcsCore.validate(M.cfg)) do
		log("config: " .. p)
	end
	addEvent(function()
		log(M.placeAll() .. " NPC(s) placed")
	end, M.cfg.delayMs)
	return true
end
startup:register()
