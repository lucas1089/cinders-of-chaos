-- World sounds (O888; client game_chaossound, extended opcode ChaosOpcodes.worldSound = 124; server/README.md "World
-- sounds (O888)"). The client plays a door, lever and container sound when it sees one used; it needs to know which
-- client item ids are doors (by material, open or closed), levers and chests / crates / drawers / coffins. The server
-- knows the item names: worldsound_core.lua sorts the item types once (the first login after a start) and every player
-- gets the list at login
--     items {v = 1, door = {wood = {o = {...}, c = {...}}, iron = ..., stone = ..., fence = ..., curtain = ...},
--            lever = {...}, chest = {...}, crate = {...}, drawer = {...}, coffin = {...}}
-- (client ids; over 8192 bytes it goes in parts through Chaos.send). A client asks again with `hello` (rate limited).
-- Nothing is sent when a door is used: the client sees the item change on the tile. No storage, no table.
-- Lua 5.1 / LuaJIT compatible.

if not Chaos then
	dofile("data/scripts/chaos/chaos_constants.lua")
end
if not ChaosWorldSoundCore or not ChaosWorldSoundCore.build then
	dofile("data/scripts/chaos/worldsound_core.lua")
end
ChaosWorldSoundConfig = dofile("data/scripts/chaos/worldsound_config.lua")

local W = ChaosWorldSoundCore
local OPCODE = (ChaosOpcodes and ChaosOpcodes.worldSound) or 124

local function cfg()
	return ChaosWorldSoundConfig
end

-- the facts of one item type, or nil when the id names no item
local function factsOf(id)
	local ok, it = pcall(ItemType, id)
	if not ok or not it or it:getId() == 0 then
		return nil
	end
	local name = it:getName()
	if not name or name == "" then
		return nil
	end
	local function flag(method)
		if not it[method] then
			return false
		end
		local okF, v = pcall(it[method], it)
		return okF and v == true
	end
	return {name = name, door = flag("isDoor"), blocking = flag("isBlocking"), container = flag("isContainer")}
end

-- the client message, made once
function W.message()
	if W.cached == nil then
		local msg, count = W.build(factsOf, cfg())
		W.cached = W.toClientIds(msg, function(id)
			local ok, c = pcall(function() return ItemType(id):getClientId() end)
			return ok and c or nil
		end)
		print("[ChaosWorldSound] " .. count .. " doors, levers and containers named for the client sounds")
	end
	return W.cached
end

function W.sendTo(player)
	return Chaos.send(player, OPCODE, "items", W.message())
end

local login = CreatureEvent("ChaosWorldSoundLogin")
function login.onLogin(player)
	player:registerEvent("ChaosWorldSoundExtended")
	if cfg().enabled ~= false then
		local id = player:getId()
		addEvent(function()
			local p = Player(id)
			if p then
				pcall(W.sendTo, p)
			end
		end, cfg().sendDelayMs or 1500)
	end
	return true
end
login:register()

local ext = CreatureEvent("ChaosWorldSoundExtended")
function ext.onExtendedOpcode(player, opcode, buffer)
	if opcode ~= OPCODE or cfg().enabled == false then
		return
	end
	local msg = Chaos.decode(buffer)
	if not msg or msg.action ~= "hello" then
		return
	end
	if ChaosRateLimit and not ChaosRateLimit.allow(player, "worldsound.hello", 10000) then
		return
	end
	pcall(W.sendTo, player)
end
ext:type("extendedopcode")
ext:register()
