-- The whole map explored in the beta (O1219, owner 2026-12-28 "somente para o beta, deixe o mapa inteiro revelado pra
-- todos os jogadores"). While beta_config.lua has `enabled` and `revealMap`, a client that says hello hears which file
-- holds the installed world as an explored minimap; it downloads the file from the site once and shows it in place of its
-- own (client game_revealmap). Off, or with no file made yet, it hears on = false and keeps its own explored map.
-- Only the picture of the map: discovering waypoints, gates and quests are untouched.
-- The file and data/chaos_revealmap.json are made by chaos-ctl.sh revealmap-build (tools/gen_revealed_map.py), which every
-- server update and world install run. Pure logic: revealmap_core.lua (tests/revealmap_test.lua); overview:
-- server/README.md "Map revealed in the beta (O1219)". Lua 5.1 / LuaJIT compatible.
--   client -> server  hello                               (at every login)
--   server -> client  state {on, name?, sha256?, size?}

if not Chaos then
	dofile("data/scripts/chaos/chaos_constants.lua")
end
dofile("data/scripts/chaos/revealmap_core.lua")

ChaosRevealMap = ChaosRevealMap or {}
local X = ChaosRevealMap
local K = ChaosRevealMapCore
local OPCODE = ChaosOpcodes.revealMap or 142 -- a /reload over older constants has no such key yet
X.readAt, X.file = nil, nil

local function now()
	return os.time() * 1000
end

local function readPointer()
	local f = io.open(K.POINTER, "r")
	if not f then
		return nil
	end
	local text = f:read("*a")
	f:close()
	local ok, t = pcall(json.decode, text)
	local p = ok and K.pointer(t) or nil
	if not p then
		print("[Chaos revealmap] " .. K.POINTER .. " is not a pointer of gen_revealed_map.py: the map stays as each player explored it")
	end
	return p
end

function X.state()
	if K.enabled(Chaos.beta) and K.due(X.readAt, now()) then
		X.readAt, X.file = now(), readPointer()
	end
	return K.payload(Chaos.beta, X.file)
end

function X.send(player)
	return Chaos.send(player, OPCODE, "state", X.state())
end

if CreatureEvent then
	local login = CreatureEvent("ChaosRevealMapLogin")
	function login.onLogin(player)
		player:registerEvent("ChaosRevealMapExtended")
		return true
	end
	login:register()

	local ext = CreatureEvent("ChaosRevealMapExtended")
	function ext.onExtendedOpcode(player, opcode, buffer)
		if opcode ~= OPCODE then
			return
		end
		local m = Chaos.decode(buffer)
		if not m or m.action ~= "hello" then
			return
		end
		if Chaos.limited and Chaos.limited(player, "revealmap.hello", 1000) then
			return
		end
		X.send(player)
	end
	ext:type("extendedopcode")
	ext:register()
end
