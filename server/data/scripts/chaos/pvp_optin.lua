-- PvP by choice (O986, owner 2026-12-11, beta rule): a player attacks or is attacked by a player only when BOTH turned
-- their PvP on (default off). The PvP places keep their own rules and work whatever the switch says: the arena, the
-- battleground, the guild siege, the Scorched Marches and its duels, any PvP-zone tile (ChaosBlessings.pvpPlace) with
-- both players inside, and two guilds at war with each other (ChaosGuildWar.atWar). Party and guild mates, secure mode, protectionLevel (config.lua, 50), skulls
-- and frags stay the engine's and the base server's rules: the switch only takes attacks away.
-- Settings: pvp_optin_config.lua (enabled = false gives the open world back). Pure logic: pvp_optin_core.lua.
-- Tests: tests/pvp_optin_test.lua (the core, then this file on a mocked engine). Overview: server/README.md
-- "PvP by choice (O986)".
--
--   switch     the client button (game_pvpswitch) or Info & Services > Services > PvP (command id "pvp", no chat
--              command: owner rule) anywhere; the change waits `delay` seconds
--              (10) and a fight in that time cancels it; not during a fight; off not with a white, red or black skull
--              nor while protection-zone locked; on not below protectionLevel; one change a `cooldown` (60 s)
--   stored     storage 7103330 (1 on), 7103331 the time of the last change; the waiting change lives in memory (a
--              logout drops it)
--   marker     the name plate (nameplate.lua) carries a 6th field "p" for a player whose PvP is on: the client draws
--              the name in red and [PvP] on the title line (game_nameplate)
--   guard      EventCallback onTargetCombat (melee, distance, runes, the engine's spells; area spells ask per target),
--              and ChaosSpell.canAttack (data/spells/chaos/_common.lua: the damage the Chaos spells deal themselves)
--              asks ChaosPvpOptIn.allows; the spell scripts run in another Lua state, so where that global is missing it
--              reads the flags and the mirror (storage 7103332, refreshed every second: in a PvP place, the guild at war;
--              7103333 - 7103335 the guilds it is at war with)
-- Protocol (JSON {action, data} on ChaosOpcodes.pvpOptIn = 105):
--   client -> server  hello | set {on = true / false}
--   server -> client  state {e, on, p?, left?, cd?} (e 0 = the switch is off on this server: everyone is open)
-- Lua 5.1 / LuaJIT compatible.

if not Chaos then
	dofile("data/scripts/chaos/chaos_constants.lua")
end
if not Chaos.t then
	dofile("data/scripts/chaos/i18n_core.lua")
end
Chaos.pvpOptInConfig = dofile("data/scripts/chaos/pvp_optin_config.lua")
dofile("data/scripts/chaos/pvp_optin_core.lua")

ChaosPvpOptIn = ChaosPvpOptIn or {}
local X = ChaosPvpOptIn
local K = ChaosPvpOptInCore
local OPCODE = ChaosOpcodes.pvpOptIn or 105

local function cfg()
	return Chaos.pvpOptInConfig
end

local function now()
	return os.time()
end

X.pending = X.pending or {} -- creature id -> {want, at}
X.notice = X.notice or {} -- creature id -> os.time() of the last refusal explained

local function playerOf(creature)
	if not creature then
		return nil
	end
	if creature:isPlayer() then
		return creature
	end
	local master = creature:getMaster()
	return master and master:isPlayer() and master or nil
end

local function protectionLevel()
	local ok, v = pcall(function()
		return configManager.getNumber(configKeys.PROTECTION_LEVEL)
	end)
	return ok and tonumber(v) or 0
end

-- a no-pvp world (the F4 contingency) has no PvP by choice: no toggle, no mark, the engine's rule and the arena alone
function X.enabled()
	if WORLD_TYPE_NO_PVP and Game and Game.getWorldType and Game.getWorldType() == WORLD_TYPE_NO_PVP then
		return false
	end
	return cfg().enabled ~= false
end

function X.isOn(player)
	return K.isOn(player:getStorageValue(cfg().storage.flag))
end

-- the name plate's mark: only while the rule is on (an open world needs no mark)
function X.shows(player)
	return X.enabled() and X.isOn(player)
end

local function stateOf(player)
	return {on = X.isOn(player), changedAt = math.max(0, tonumber(player:getStorageValue(cfg().storage.changedAt)) or 0),
		pending = X.pending[player:getId()]}
end

local function pvpSkull(player)
	local ok, s = pcall(function()
		return player:getSkull()
	end)
	if not ok then
		return false
	end
	return (SKULL_WHITE and s == SKULL_WHITE) or (SKULL_RED and s == SKULL_RED) or (SKULL_BLACK and s == SKULL_BLACK) or false
end

local function ctxOf(player)
	-- any id: the engine's in-fight condition of a fight is CONDITIONID_DEFAULT, and getCondition without an id asks
	-- CONDITIONID_COMBAT only (live run O986 b: a bot in a fight turned its PvP on, a fight never cancelled a waiting change)
	local inFight = player:hasCondition(CONDITION_INFIGHT) and true or false
	local okPz, pz = pcall(function()
		return player:isPzLocked()
	end)
	return {level = player:getLevel(), protectionLevel = protectionLevel(), inFight = inFight, pzLocked = okPz and pz or false,
		pvpSkull = pvpSkull(player)}
end

-- the PvP place a player stands in (blessings.lua names them), else a PvP-zone tile, else nil
function X.place(player)
	local B = rawget(_G, "ChaosBlessings")
	if B and B.pvpPlace then
		local ok, place = pcall(B.pvpPlace, player)
		if ok and place then
			return place
		end
	end
	local ok, zone = pcall(function()
		local tile = Tile(player:getPosition())
		return TILESTATE_PVPZONE and tile and tile:hasFlag(TILESTATE_PVPZONE)
	end)
	return ok and zone and "pvp zone" or nil
end

function X.atWar(a, b)
	local W = rawget(_G, "ChaosGuildWar")
	if not (W and W.atWar) then
		return false
	end
	local ok, war = pcall(W.atWar, a, b)
	return ok and war and true or false
end

-- nil when the switch lets a hit through, else the refusal key ("self_off" / "target_off")
function X.blocks(attacker, target)
	if not X.enabled() or not attacker or not target or attacker:getId() == target:getId() then
		return nil
	end
	return K.blocks(cfg(), {attackerOn = X.isOn(attacker), targetOn = X.isOn(target),
		place = X.place(attacker) and X.place(target), atWar = X.atWar(attacker, target)})
end

-- ChaosSpell.canAttack: false when the switch refuses, true otherwise (the other rules still apply there)
function X.allows(attacker, target)
	return X.blocks(attacker, target) == nil
end

-- storage +2 and the rival guilds +3.. for the spell scripts (another Lua state: they see the flags and this mirror, not
-- the places or the wars)
function X.mirror(player)
	local W = rawget(_G, "ChaosGuildWar")
	local war, ids = false, {}
	if W and W.guildAtWar then
		local ok, v = pcall(W.guildAtWar, player)
		war = ok and v or false
	end
	if W and W.rivalsOf then
		local ok, v = pcall(W.rivalsOf, player)
		ids = ok and type(v) == "table" and v or {}
	end
	local st = cfg().storage
	local v = K.mirror(X.place(player) ~= nil, war)
	if player:getStorageValue(st.mirror) ~= v then
		player:setStorageValue(st.mirror, v)
	end
	local slots = st.rivals or {}
	for i, gid in ipairs(K.rivals(ids, #slots)) do
		if player:getStorageValue(slots[i]) ~= gid then
			player:setStorageValue(slots[i], gid)
		end
	end
	return v
end

function X.mirrorAll()
	for _, player in ipairs(Game.getPlayers()) do
		pcall(X.mirror, player)
	end
end

-- ---------------------------------------------------------------- the client
function X.sendState(player)
	if player then
		Chaos.send(player, OPCODE, "state", K.payload(cfg(), stateOf(player), now()))
	end
end

local function say(player, key, arg)
	local text = cfg().messages[key]
	if not text then
		return
	end
	if arg ~= nil then
		player:sendTextMessage(MESSAGE_INFO_DESCR, Chaos.t(player, text, arg))
	else
		player:sendTextMessage(MESSAGE_INFO_DESCR, Chaos.t(player, text))
	end
end

local function refreshPlate(player)
	if ChaosNameplate and ChaosNameplate.refresh then
		pcall(ChaosNameplate.refresh, player)
	end
end

local function store(player, st)
	player:setStorageValue(cfg().storage.flag, st.on and 1 or 0)
	player:setStorageValue(cfg().storage.changedAt, st.changedAt or 0)
end

-- the player asks for on (true) or off (false); -> ok, key
function X.ask(player, want)
	if not X.enabled() then
		say(player, "disabled", protectionLevel())
		X.sendState(player)
		return false, "disabled"
	end
	local st = stateOf(player)
	local ok, key, arg = K.request(cfg(), st, want, now(), ctxOf(player))
	X.pending[player:getId()] = st.pending
	if ok and st.pending and st.pending.at <= now() then
		X.update(player) -- no delay: at once
	else
		say(player, key, arg)
	end
	X.sendState(player)
	return ok, key
end

-- one pending change of one player; -> the tick's key
function X.update(player)
	local st = stateOf(player)
	if not st.pending then
		return nil
	end
	local key = K.tick(cfg(), st, now(), ctxOf(player))
	X.pending[player:getId()] = st.pending
	if key == "applied_on" or key == "applied_off" then
		store(player, st)
		refreshPlate(player)
	end
	if key then
		say(player, key)
		X.sendState(player)
	end
	return key
end

function X.tick()
	for cid in pairs(X.pending) do
		local player = Player(cid)
		if player then
			X.update(player)
		else
			X.pending[cid] = nil
		end
	end
end

function X.command(player, param)
	local cmd = K.parseCommand(param)
	if cmd == "on" then
		X.ask(player, true)
	elseif cmd == "off" then
		X.ask(player, false)
	elseif not X.enabled() then
		say(player, "disabled", protectionLevel())
	else
		say(player, X.isOn(player) and "status_on" or "status_off")
		X.sendState(player)
	end
	return false
end

-- ---------------------------------------------------------------- engine events
-- the guard's rule for one attack (the engine callback below; the tester helper's `optin probe` asks it too): RETURNVALUE_NOERROR or
-- RETURNVALUE_YOUMAYNOTATTACKTHISPLAYER, and the refusal key; `quiet` sends no notice
function X.guard(creature, target, quiet)
	-- A summoned defender shares the switch and PvP exceptions of its owner.
	target = playerOf(target)
	if not target then
		return RETURNVALUE_NOERROR
	end
	local attacker = playerOf(creature)
	if not attacker or attacker:getId() == target:getId() then
		return RETURNVALUE_NOERROR
	end
	local why = X.blocks(attacker, target)
	if not why then
		return RETURNVALUE_NOERROR
	end
	local id, t = attacker:getId(), now()
	if not quiet and (X.notice[id] or 0) + (cfg().noticeSeconds or 2) <= t then
		X.notice[id] = t
		attacker:sendTextMessage(MESSAGE_STATUS_SMALL, Chaos.t(attacker, cfg().messages[why]))
	end
	return RETURNVALUE_YOUMAYNOTATTACKTHISPLAYER, why
end

-- TEST ONLY (the tester helper's `optin reset`, closed test mode): the flag off, no cooldown, no waiting change
function X.reset(player)
	X.pending[player:getId()] = nil
	store(player, {on = false, changedAt = 0})
	refreshPlate(player)
	X.mirror(player)
	X.sendState(player)
end

if EventCallback then
	local guard = EventCallback
	guard.onTargetCombat = function(creature, target)
		return (X.guard(creature, target))
	end
	guard:register()
end

if CreatureEvent then
	local ext = CreatureEvent("ChaosPvpOptInExtended")
	function ext.onExtendedOpcode(player, opcode, buffer)
		if opcode ~= OPCODE then
			return
		end
		local m = Chaos.decode(buffer)
		if not m then
			return
		end
		if Chaos.limited and Chaos.limited(player, "pvpoptin." .. tostring(m.action), 500) then
			return
		end
		local d = type(m.data) == "table" and m.data or {}
		if m.action == "hello" then
			X.sendState(player)
		elseif m.action == "set" and type(d.on) == "boolean" then
			X.ask(player, d.on)
		end
	end
	ext:type("extendedopcode")
	ext:register()

	local logout = CreatureEvent("ChaosPvpOptInLogout")
	function logout.onLogout(player)
		X.pending[player:getId()] = nil
		X.notice[player:getId()] = nil
		return true
	end
	logout:type("logout")
	logout:register()

	local login = CreatureEvent("ChaosPvpOptInLogin")
	function login.onLogin(player)
		player:registerEvent("ChaosPvpOptInExtended")
		player:registerEvent("ChaosPvpOptInLogout")
		X.pending[player:getId()] = nil
		if X.enabled() then
			pcall(X.mirror, player)
		end
		return true
	end
	login:type("login")
	login:register()
end

-- the fallback of the button: Info & Services > Services > PvP (commands_ui.lua runs it and shows the answer)
if not ChaosCommands then
	dofile("data/scripts/chaos/commands_ui_core.lua")
end
ChaosCommands.register(cfg().command or "pvp", function(player, param)
	return X.command(player, param)
end)

if GlobalEvent then
	local think = GlobalEvent("ChaosPvpOptInThink")
	function think.onThink(interval)
		if next(X.pending) then
			X.tick()
		end
		if X.enabled() then
			X.mirrorAll()
		end
		return true
	end
	think:interval(cfg().tickMs or 1000)
	think:register()
end
