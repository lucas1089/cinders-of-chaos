-- Player signals (O1117; server/README.md "Typing sign and party marks (O1117)"), extended opcode ChaosOpcodes.mapMarkers = 153:
-- a sign over the head of a player who writes in the local chat, and the marks a party puts on the map.
--
-- Protocol (JSON {action, data}; partymarkers.lua, poi.lua and radar.lua share the opcode, client game_mapmarkers owns it):
--   client -> server  typing {on = true|false}       (the client repeats `on` while the player writes; no text is sent)
--   server -> client  typing {i = creature id, on}   to the players who see the writer
--   client -> server  ping {x, y, z, k = go|danger|help}
--   server -> client  ping {i, n, x, y, z, k}        to the party, the sender too
-- Rules in signals_core.lua (tests/signals_test.lua), numbers in signals_config.lua. Nothing is stored. A player in ghost mode
-- shows neither. Lua 5.1 / LuaJIT compatible.

if not Chaos then
	dofile("data/scripts/chaos/chaos_constants.lua")
end
dofile("data/scripts/chaos/signals_core.lua")

local S = ChaosSignals
S.cfg = dofile("data/scripts/chaos/signals_config.lua")
local cfg = S.cfg
local OPCODE = ChaosOpcodes.mapMarkers or 153
S.typingOn = S.typingOn or {}
S.marks = S.marks or {}

local function clockMs()
	return os.mtime and os.mtime() or os.time() * 1000
end

local function scopeOf(id)
	local B = ChaosBattleground
	local m = B and B.matchOf and B.matchOf[id]
	local e = m and m.players and m.players[id]
	return e and ("bg:" .. tostring(m.id) .. ":" .. tostring(e.team)) or nil
end

local function onTyping(player, data)
	if not cfg.typing.enabled or type(data.on) ~= "boolean" then
		return
	end
	local id = player:getId()
	local on = data.on and not player:isInGhostMode()
	local tell = S.typing(S.typingOn, id, on, clockMs(), cfg.typing)
	if tell == nil then
		return
	end
	local rx, ry = cfg.typing.rangeX, cfg.typing.rangeY
	for _, other in ipairs(Game.getSpectators(player:getPosition(), false, true, rx, rx, ry, ry) or {}) do
		if other:getId() ~= id then
			Chaos.send(other, OPCODE, "typing", {i = id, on = tell})
		end
	end
end

local function onPing(player, data)
	local mark = cfg.ping.enabled and S.mark(data) or nil
	local party = mark and not player:isInGhostMode() and player:getParty()
	local leader = party and party:getLeader()
	if not leader then
		return
	end
	local id = player:getId()
	if not S.allowMark(S.marks, id, clockMs(), cfg.ping) then
		return
	end
	local members = {{id = leader:getId(), scope = scopeOf(leader:getId())}}
	for _, m in ipairs(party:getMembers() or {}) do
		members[#members + 1] = {id = m:getId(), scope = scopeOf(m:getId())}
	end
	mark.i, mark.n = id, player:getName()
	for _, to in ipairs(S.receivers({id = id, scope = scopeOf(id)}, members)) do
		local p = Player(to)
		if p then
			Chaos.send(p, OPCODE, "ping", mark)
		end
	end
end

local login = CreatureEvent("ChaosSignalsLogin")
function login.onLogin(player)
	player:registerEvent("ChaosSignalsExtended")
	player:registerEvent("ChaosSignalsLogout")
	return true
end
login:type("login")
login:register()

local logout = CreatureEvent("ChaosSignalsLogout")
function logout.onLogout(player)
	local id = player:getId()
	S.typingOn[id], S.marks[id] = nil, nil
	return true
end
logout:type("logout")
logout:register()

local ext = CreatureEvent("ChaosSignalsExtended")
function ext.onExtendedOpcode(player, opcode, buffer)
	if opcode ~= OPCODE then
		return
	end
	local msg = Chaos.decode(buffer)
	if not msg or (msg.action ~= "typing" and msg.action ~= "ping") then
		return
	end
	local data = type(msg.data) == "table" and msg.data or {}
	if msg.action == "typing" then
		onTyping(player, data)
	elseif msg.action == "ping" then
		onPing(player, data)
	end
end
ext:type("extendedopcode")
ext:register()
