-- Cutscenes (client game_cutscenes; server/README.md "Cutscenes (O1061)"). ChaosCutscene.play(player, id) sends the scene of
-- cutscene_config.lua on extended opcode 133 and holds the player while the client plays it: no step (speed taken down),
-- no damage, no healing from others, no attacks of its own. The scene ends when the client says done (not before its length), on a skip (if
-- the scene allows it, after skipAfterMs), on logout, or on the server's own clock (length + graceMs), whichever comes
-- first; then the speed comes back and the scene is marked seen (storage +0, a bit per scene index).
-- Wire: server -> client `play {id, len, skip, steps}` / `stop {id}`; client -> server `skip {}` / `done {}`.
-- Staff: /cutscene list, /cutscene ID [player name]. Pure part: cutscene_core.lua.
-- Assumed engine API (TFS 1.4): CreatureEvent extendedopcode / login / logout / healthchange / manachange, TalkAction,
-- addEvent, Player:changeSpeed / getSpeed / getStorageValue / setStorageValue, Player(name), os.mtime.
if not Chaos then
	dofile("data/scripts/chaos/chaos_constants.lua")
end
dofile("data/scripts/chaos/cutscene_core.lua")

ChaosCutscene = ChaosCutscene or {}
local X = ChaosCutscene
local C = ChaosCutsceneCore
X.config = dofile("data/scripts/chaos/cutscene_config.lua")
local cfg = X.config
local OPCODE = ChaosOpcodes.cutscene or cfg.opcode
local STORAGE = Chaos.storage.cutscene or cfg.storage
X.sessions = X.sessions or {} -- player id -> {session, speed, len}

for _, p in ipairs(C.validate(cfg)) do
	print("[cutscene] " .. p)
end

local function nowMs()
	return os.mtime and os.mtime() or os.time() * 1000
end

local function langOf(player)
	return ChaosI18n and ChaosI18n.langOf and ChaosI18n.langOf(player) or "en"
end

function X.active(player)
	return player ~= nil and X.sessions[player:getId()] ~= nil
end

function X.finish(player, why)
	if not player then
		return false
	end
	local pid = player:getId()
	local s = X.sessions[pid]
	if not s then
		return false
	end
	X.sessions[pid] = nil
	if s.speed and s.speed ~= 0 then
		pcall(player.changeSpeed, player, s.speed)
	end
	local mask = player:getStorageValue(STORAGE)
	player:setStorageValue(STORAGE, C.markSeen(mask, s.session.index))
	player:setStorageValue(STORAGE + 1, os.time())
	if why ~= "logout" then
		Chaos.send(player, OPCODE, "stop", {id = s.session.id})
	end
	if type(s.onEnd) == "function" then
		pcall(s.onEnd, player, why)
	end
	return true
end

-- play the scene `id` for the player; opts = {force = true (staff: replay a once scene, play in a fight), onEnd = fn}
function X.play(player, id, opts)
	opts = opts or {}
	if not player then
		return false, "unknown"
	end
	local s = C.find(cfg, id)
	local ok, why = C.canStart(cfg, s, {busy = X.active(player), fight = Chaos.inCombat and Chaos.inCombat(player),
		seenMask = player:getStorageValue(STORAGE), force = opts.force})
	if not ok then
		return false, why
	end
	local now = nowMs()
	local sess = C.session(cfg, s, now)
	local speed = tonumber(player:getSpeed()) or 0
	if speed > 0 then
		pcall(player.changeSpeed, player, -speed)
	end
	local len = C.length(s)
	X.sessions[player:getId()] = {session = sess, speed = speed, len = len, onEnd = opts.onEnd}
	Chaos.send(player, OPCODE, "play", C.wire(s, langOf(player)))
	local pid = player:getId()
	addEvent(function()
		local p = Player(pid)
		local cur = X.sessions[pid]
		if p and cur and cur.session == sess then
			X.finish(p, "clock")
		end
	end, sess.ends - now)
	return true
end

local ext = CreatureEvent("ChaosCutsceneExtended")
function ext.onExtendedOpcode(player, opcode, buffer)
	if opcode ~= OPCODE then
		return
	end
	local s = X.sessions[player:getId()]
	if not s then
		return
	end
	local msg = Chaos.decode(buffer)
	if not msg then
		return
	end
	local now = nowMs()
	if msg.action == "skip" and C.skipCounts(cfg, s.session, now) then
		X.finish(player, "skip")
	elseif msg.action == "done" and C.doneCounts(s.session, now, s.len) then
		X.finish(player, "done")
	end
end
ext:type("extendedopcode")
ext:register()

-- no damage and no healing from others while a scene plays
local health = CreatureEvent("ChaosCutsceneHealth")
function health.onHealthChange(creature, attacker, primaryDamage, primaryType, secondaryDamage, secondaryType, origin)
	if creature and creature:isPlayer() and X.sessions[creature:getId()] and attacker ~= creature then
		return 0, primaryType, 0, secondaryType
	end
	return primaryDamage, primaryType, secondaryDamage, secondaryType
end
health:type("healthchange")
health:register()

local mana = CreatureEvent("ChaosCutsceneMana")
function mana.onManaChange(creature, attacker, primaryDamage, primaryType, secondaryDamage, secondaryType, origin)
	if creature and creature:isPlayer() and X.sessions[creature:getId()] and attacker ~= creature then
		return 0, primaryType, 0, secondaryType
	end
	return primaryDamage, primaryType, secondaryDamage, secondaryType
end
mana:type("manachange")
mana:register()

-- and no attacks from the player (or a summon of theirs) while it plays: the hold works both ways
local guard = EventCallback
guard.onTargetCombat = function(creature, target)
	if not creature or creature == target then
		return RETURNVALUE_NOERROR
	end
	local p = creature
	if not p:isPlayer() then
		p = creature.getMaster and creature:getMaster() or nil
	end
	if p and p:isPlayer() and X.sessions[p:getId()] then
		return RETURNVALUE_NOTPOSSIBLE
	end
	return RETURNVALUE_NOERROR
end
guard:register()

local login = CreatureEvent("ChaosCutsceneLogin")
function login.onLogin(player)
	player:registerEvent("ChaosCutsceneExtended")
	player:registerEvent("ChaosCutsceneHealth")
	player:registerEvent("ChaosCutsceneMana")
	player:registerEvent("ChaosCutsceneLogout")
	return true
end
login:type("login")
login:register()

local logout = CreatureEvent("ChaosCutsceneLogout")
function logout.onLogout(player)
	X.finish(player, "logout")
	return true
end
logout:type("logout")
logout:register()

local REASONS = {off = "cutscenes are off", unknown = "no such scene", busy = "a scene is already playing",
	fight = "the player is in a fight", seen = "the player has seen it"}

local talk = TalkAction("/cutscene")
function talk.onSay(player, words, param)
	if not Chaos.staffCommand(player, words, param) then
		return true
	end
	local id, who = tostring(param or ""):match("^%s*(%S*)%s*(.-)%s*$")
	local text
	if id == "" or id == "list" then
		local names = {}
		for _, s in ipairs(cfg.scenes) do
			names[#names + 1] = s.id .. " (" .. math.floor(C.length(s) / 100) / 10 .. " s)"
		end
		text = "scenes: " .. table.concat(names, ", ")
	else
		local target = player
		if who and who ~= "" then
			target = Player(who)
		end
		if not target then
			text = "no player " .. who
		else
			local ok, why = X.play(target, id, {force = true})
			text = ok and ("playing " .. id .. " for " .. target:getName()) or (REASONS[why] or tostring(why))
		end
	end
	player:sendTextMessage(MESSAGE_INFO_DESCR, "[cutscene] " .. text)
	return false
end
talk:separator(" ")
talk:register()
