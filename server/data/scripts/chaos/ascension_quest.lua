-- ascension_quest.lua: the quest that replaces !ascend for players (docs/CLASSES.md "Ascension quest").
-- Settings: ascension_quest_config.lua (Chaos.ascensionQuest); pure rules: ascension_quest_core.lua; the NPC: the
-- Ascendant Oracle (data/npc/Ascendant Oracle.xml, data/npc/scripts/ascendant_oracle.lua), placed at startup (in the
-- main city: its stall in the hub, npc_booths_config.lua).
--
--   1 the Calling      talk to the Oracle at level 100 (Chaos.classes.ascension.minLevel) as a base class: it tells you
--                      the two paths of your class (Chaos.classes.ascension.choices, read at run time)
--   2 Proof of Strength kill rare / legendary monsters at your level (ChaosTierOf, monster_tiers.lua; the level of the
--                      monster from bounty_pool.lua or estimated from its experience and health)
--   3 the Trial        alone in a runtime-built room: a class-themed guardian (an existing look, health and damage scaled
--                      to levels 100-130) with mechanics per class ("stillness", "adds", "zones", "enrage"). A lethal hit
--                      is caught (no death, no experience or item loss); death, the time limit, leaving or logging out
--                      fail the attempt: retry after a cooldown
--   4 the Choice       back at the Oracle: one of the two ascended classes, then a confirmation (modal windows). The
--                      ascension itself is ChaosAscension.ascend (below): the class lock, then the vocation change of
--                      ascension.lua (ChaosClasses.applyVocation: health / mana / capacity, the vocation resent to the
--                      client, dual wield sync), a title, a toast and a broadcast
--
-- !ascend: players are sent to the Oracle (ascension.lua asks ChaosAscensionQuest.commandAllowed); staff keeps it, and a
-- migrated character's one free switch still works. Staff: /ascendset <player>, <ascended class> (restores a class,
-- e.g. a character demoted by the old login bug; the class lock still applies). !ascension shows a character's progress.
--
-- The NPC script runs in its own Lua state: it reads the storages and opens the modal windows; every answer arrives
-- here (CreatureEvent modalwindow) and is checked again.

if not Chaos then
	dofile("data/scripts/chaos/chaos_constants.lua")
end
if not Chaos.t then
	dofile("data/scripts/chaos/i18n_core.lua")
end

-- the type behind a shown name (chaos_constants.lua "Monster names"; a renamed rift monster or invader is still its type)
local function typeNameOf(creature)
	return Chaos.monsterTypeName and Chaos.monsterTypeName(creature) or creature:getName()
end
if not ChaosNpcPlace then
	dofile("data/scripts/chaos/npc_place.lua")
end
if not ChaosCommands then
	dofile("data/scripts/chaos/commands_ui_core.lua")
end
if not ChaosAscensionQuestCore or not ChaosAscensionQuestCore.sendConfirmModal then
	dofile("data/scripts/chaos/ascension_quest_core.lua")
end
if not ChaosClasses then
	dofile("data/scripts/chaos/classes.lua")
end
dofile("data/lib/chaos_dark_paint.lua")
if not ChaosArenaLook then
	dofile("data/scripts/chaos/arenalook_core.lua") -- wall pieces (wallPlacer, wallIds)
end

local Q = ChaosAscensionQuestCore
ChaosAscensionQuest = ChaosAscensionQuest or {}
local S = ChaosAscensionQuest
ChaosAscension = ChaosAscension or {}

S.trials = S.trials or {} -- player id -> trial
S.slotBusy = S.slotBusy or {} -- slot -> player id
S.built = S.built or {} -- slot -> true
S.bad = S.bad or {} -- slot -> reason
S.guardianOf = S.guardianOf or {} -- monster id -> player id (guardian and adds)

Chaos.registerInstance("ascension", {label = "an ascension trial", inside = function(player)
	return S.trials[player:getId()] ~= nil
end, at = function(pos)
	return Q.slotAt(pos) ~= nil
end, runs = function() -- /instances (instance_limits.lua)
	local out, ms = {}, os.mtime and os.mtime() or os.time() * 1000
	for pid, tr in pairs(S.trials) do
		local p = Player(pid)
		out[#out + 1] = {id = pid, what = string.format("%s, slot %d, %s", p and p:getName() or "?", tr.slot,
			tr.over and "ending" or tr.phase), left = tr.deadline and not tr.over and math.max(0, math.floor((tr.deadline - ms) / 1000))
			or nil, players = p and 1 or 0}
	end
	return out
end, close = function(id) -- ended without a cooldown ("Nothing is lost"), back to the Oracle
	if S.trials[id] and not S.trials[id].over and S.finish then
		S.finish(id, "error", "A gamemaster closed the Trial. Nothing is lost.")
		return true, "Ascension trial of player " .. id .. " closed."
	end
	return false, "No running ascension trial " .. tostring(id) .. "."
end})

local function C()
	return Q.cfg()
end
local function K()
	return C().storage
end
local function P(t)
	return Position(t.x, t.y, t.z)
end
local function log(text)
	print("[Chaos ascension quest] " .. text)
end
local function now()
	return os.time()
end
local function mnow()
	return os.mtime and os.mtime() or os.time() * 1000
end

local function getS(player, key)
	return player:getStorageValue(key)
end
local function stageOf(player)
	return Q.stage(getS(player, K().stage))
end
local function setStage(player, s)
	player:setStorageValue(K().stage, s)
end

local function vocName(id)
	local v = Vocation(id)
	return v and v:getName() or tostring(id)
end

local function isStaff(player)
	local g = player:getGroup()
	return g ~= nil and g:getAccess() and g:getId() >= (C().staffGroup or 4)
end

-- only the PvP lock counts: the fight condition of a hunt (or of the Trial itself) does not keep anyone from the Oracle
local function inCombat(player)
	return player:isPzLocked()
end

local function toast(player, message)
	if ChaosOpcodes and ChaosOpcodes.notifications and json then
		player:sendExtendedOpcode(ChaosOpcodes.notifications, json.encode({action = "ascension", message = message}))
	end
end

-- the Oracle within `range` tiles (the confirmations only count at the Oracle)
function S.oracleNear(player)
	local pos = player:getPosition()
	local r = C().npc.range or 6
	local name = C().npc.name:lower()
	for _, c in ipairs(Game.getSpectators(pos, false, false, r, r, r, r) or {}) do
		if c:isNpc() and c:getName():lower() == name then
			return c
		end
	end
	return nil
end

-- O415: the mark over the Oracle's head: the Calling to start ("new"), the Trial that waits once the proof is done and
-- the door is open, or the Choice ("ready"), a Calling that waits for the level ("locked", only with poi_config.lua
-- marks.locked). A character with no ascension (an ascended or lineless class) gets none.
function S.npcMarks(player)
	local name = C().npc.name
	local ok, code = Q.eligibility(player:getVocation():getId(), player:getLevel(), "en")
	if not ok then
		if code == "level" then
			local marks = ChaosPoi and ChaosPoi.cfg and ChaosPoi.cfg.marks or {}
			local stage = stageOf(player)
			if marks.locked == true and stage == Q.STAGE.NONE then
				return {{npc = name, mark = "locked"}}
			elseif stage > Q.STAGE.NONE and stage < Q.STAGE.DONE then
				return {{npc = name, mark = "progress"}} -- O1031: started, the level fell under it
			end
		end
		return {}
	end
	local stage = stageOf(player)
	if stage == Q.STAGE.NONE then
		return {{npc = name, mark = "new"}}
	elseif stage == Q.STAGE.PROOF then
		return {{npc = name, mark = "progress"}} -- O1031: the proof in the field (grey "?")
	elseif stage == Q.STAGE.TRIAL then
		if getS(player, K().cooldown) - now() <= 0 then
			return {{npc = name, mark = "ready"}}
		end
		return {{npc = name, mark = "progress"}} -- O1031: the door is shut after a failed trial
	elseif stage == Q.STAGE.CHOICE then
		return {{npc = name, mark = "ready"}}
	end
	return {}
end
ChaosPoi = ChaosPoi or {}
ChaosPoi.markSources = ChaosPoi.markSources or {}
ChaosPoi.markSources.ascension = S.npcMarks

-- ======================================================================== the ascension
-- ChaosAscension.ascend(player, word[, opts]): the Choice. word = an ascended class word of the character's line
-- (Chaos.classes.ascension.choices). opts.staff = true skips the quest rules (stage, level, the Oracle, combat) and
-- takes opts.vocId (any ascended id); the class lock is checked either way. Returns true, or false and the reason.
function ChaosAscension.ascend(player, word, opts)
	opts = opts or {}
	local voc = player:getVocation()
	local id, reason
	if opts.staff then
		id = opts.vocId or (Q.baseOf(voc:getId()) and Chaos.classes.ascension.choices[Q.baseOf(voc:getId())]
			and Chaos.classes.ascension.choices[Q.baseOf(voc:getId())][tostring(word or ""):lower()])
		if not id or not Q.isAscendedId(id) then
			return false, Chaos.t(player, "That is no ascended class.")
		end
	else
		local ok, _, text = Q.eligibility(voc:getId(), player:getLevel(), Chaos.lang(player))
		if not ok then
			return false, text
		end
		id, reason = Q.validateChoice(voc:getId(), word, stageOf(player), Chaos.lang(player))
		if not id then
			return false, reason
		end
	end
	-- the class lock (class_unlocks.lua), for staff too: the Monk, the Necromancer and the Templar need the account's
	-- unlock. Checked before the rest so a locked character learns why at once.
	if ChaosClassUnlocks and ChaosClassUnlocks.canUseVocation then
		local allowed, lockMessage = ChaosClassUnlocks.canUseVocation(player, id)
		if not allowed then
			return false, lockMessage or Chaos.t(player, "That class is locked. Unlock it in the store.")
		end
	end
	if not opts.staff then
		if inCombat(player) then
			return false, Chaos.t(player, "You cannot ascend in combat.")
		end
		if not S.oracleNear(player) then
			return false, Chaos.t(player, "Ascend before the %s.", C().npc.name)
		end
	end
	local newVoc = Vocation(id)
	if not newVoc then
		return false, Chaos.t(player, "That vocation does not exist on this server.")
	end
	if ChaosClasses.applyVocation then
		ChaosClasses.applyVocation(player, newVoc)
	else
		player:setVocation(newVoc)
	end
	player:setStorageValue(Chaos.classes.storage.ascended, now())
	setStage(player, Q.STAGE.DONE)
	player:save()
	local pos = player:getPosition()
	pos:sendMagicEffect(CONST_ME_HOLYAREA)
	pos:sendMagicEffect(CONST_ME_FIREWORK_YELLOW or CONST_ME_GROUNDSHAKER)
	player:sendTextMessage(MESSAGE_EVENT_ADVANCE, Chaos.t(player,
		"You have ascended: you are now %s. The choice is final; only the store's Vocation Change can undo it.",
		newVoc:getDescription()))
	toast(player, Chaos.t(player, "You have ascended: %s.", newVoc:getName()))
	if not opts.quiet and not Chaos.isTester(player) then -- O655: a tester's ascension is no news for the players
		Chaos.broadcast(MESSAGE_EVENT_ADVANCE, C().broadcast, player:getName(), newVoc:getName())
	end
	if ChaosNameplate and ChaosNameplate.refresh then
		pcall(ChaosNameplate.refresh, player)
	end
	return true
end

-- !ascend (ascension.lua): true when the old command may run, else the player is told to see the Oracle
function S.commandAllowed(player)
	if not C().enabled then
		return true
	end
	local free = player:getStorageValue(Chaos.classes.storage.freeSwitch)
	local ok, text = Q.commandGate(C().command, isStaff(player), free and free > 0, Chaos.lang(player))
	if not ok then
		player:sendTextMessage(MESSAGE_INFO_DESCR, text)
	end
	return ok
end

-- ======================================================================== Proof of Strength
local poolLevels
-- the hunting level of a monster (O284)
local function monsterLevel(monster)
	-- the level on the nameplate (engine getDisplayLevel, set by monster_levels.lua at the spawn: generated area point,
	-- waystone tier, rift, invasion, the engine's own roll, the hunt floor) is what the tracker's bar is judged against.
	-- The computed level below can differ from it (a rare Rootling Nutshell: pool level 473, shown 600 in Mossgrave Tangle).
	if monster.getDisplayLevel then
		local okD, shown = pcall(function() return monster:getDisplayLevel() end)
		if okD and tonumber(shown) and tonumber(shown) > 0 then
			return math.floor(tonumber(shown))
		end
	end
	if not poolLevels then
		poolLevels = {}
		local ok, pool = pcall(dofile, "data/scripts/chaos/bounty_pool.lua")
		if ok and type(pool) == "table" then
			for _, list in pairs(pool) do
				for _, e in ipairs(type(list) == "table" and list or {}) do
					if type(e) == "table" and e.name and e.level then
						poolLevels[e.name:lower()] = e.level
					end
				end
			end
		end
	end
	local lvl = poolLevels[typeNameOf(monster):lower()]
	if not lvl then
		local mt = monster:getType()
		lvl = mt and Q.estimateLevel(mt:experience(), mt:maxHealth()) or 0
	end
	local hunting = Chaos.monsterHuntingLevel(monster, Chaos.huntingLevel(lvl))
	-- a cursed chest monster is scaled to the opener's level (cursedchest.lua): that level counts, as the nameplate shows
	local CCh = ChaosCursedChest
	local scaled = CCh and CCh.levelOf and CCh.levelOf(monster)
	if tonumber(scaled) and tonumber(scaled) > hunting then
		hunting = tonumber(scaled)
	end
	return hunting
end

function S.creditProof(player, tier, level)
	if stageOf(player) ~= Q.STAGE.PROOF then
		return 0
	end
	local pts = Q.proofPoints(tier, level, player:getLevel())
	if pts <= 0 then
		return 0
	end
	local n, done = Q.addProof(getS(player, K().proof), pts)
	player:setStorageValue(K().proof, n)
	if done then
		setStage(player, Q.STAGE.TRIAL)
		player:sendTextMessage(MESSAGE_EVENT_ADVANCE,
			Chaos.t(player, "Proof of Strength: complete. Return to the %s and ask for the trial.", C().npc.name))
		toast(player, Chaos.t(player, "Proof of Strength complete: the Trial awaits."))
	else
		player:sendTextMessage(MESSAGE_STATUS_CONSOLE_ORANGE or MESSAGE_INFO_DESCR, Chaos.t(player,
			"Proof of Strength: %d / %d.", n, C().proof.needed))
	end
	return pts
end

-- onKill fires for the last hit and the most damage killer only (a summon resolves to its master, below). The first one
-- credits every player of the death (killers, every damager that is a party member of a killer within
-- proof.partyRange, as spellquest.lua); later ones of the same monster are ignored (creditedKills, 10 s).
local creditedKills = {}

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

function S.creditDeath(target, killer)
	local tier = ChaosTierOf and ChaosTierOf(target) or "normal"
	-- ChaosTierDeath clears the live state at the death; when it ran first the tier is in the dead record
	local dead = ChaosTierDead and ChaosTierDead[target:getId()]
	if dead and dead.tier and tier == "normal" then
		tier = dead.tier
	end
	if tier ~= "rare" and tier ~= "legendary" then
		return
	end
	local level = monsterLevel(target)
	local damagers = {}
	if target.getDamageMap then
		for id in pairs(target:getDamageMap() or {}) do
			local p = playerOf(Creature(id))
			if p then
				damagers[#damagers + 1] = p
			end
		end
	end
	-- credited: the killer, every player that dealt damage, and the party members of the killer within proof.partyRange
	-- (they need not have dealt damage); each once
	local range = C().proof.partyRange or 30
	local credited, seen = {}, {}
	local function add(p)
		local id = p and p:getId()
		if id and not seen[id] then
			seen[id] = true
			credited[#credited + 1] = p
		end
	end
	add(killer)
	for _, d in ipairs(damagers) do
		add(d)
	end
	local party = killer.getParty and killer:getParty()
	if party then
		local members = party:getMembers() or {}
		members[#members + 1] = party:getLeader()
		local kpos = killer:getPosition()
		for _, m in ipairs(members) do
			local mpos = m:getPosition()
			if mpos.z == kpos.z and math.abs(mpos.x - kpos.x) <= range and math.abs(mpos.y - kpos.y) <= range then
				add(m)
			end
		end
	end
	for _, p in ipairs(credited) do
		-- each player is judged by their own bar and stage
		local ok, err = pcall(S.creditProof, p, tier, level)
		if not ok then
			log("kill: " .. tostring(err))
		end
	end
end

local kill = CreatureEvent("ChaosAscensionKill")
function kill.onKill(player, target)
	if not player:isPlayer() or not target or not target:isMonster() or target:getMaster() then
		return true
	end
	local tid = target:getId()
	if creditedKills[tid] then
		return true
	end
	creditedKills[tid] = true
	addEvent(function(id) creditedKills[id] = nil end, 10000, tid)
	local ok, err = pcall(S.creditDeath, target, player)
	if not ok then
		log("kill: " .. tostring(err))
	end
	return true
end
kill:register()

-- ======================================================================== the Trial
local function groundId(tile)
	local g = tile:getGround()
	if type(g) == "number" then
		return g
	end
	return g and g:getId() or nil
end

local function placeItem(pos, id)
	local tile = Tile(pos)
	if tile and not tile:getItemById(id) then
		return Game.createItem(id, 1, pos)
	end
	return tile and tile:getItemById(id)
end

-- the dark tile set (ascension_quest_config.lua trial.dark): walls and lights switch to it and the room is painted
-- by ChaosDarkPaint when it is installed; otherwise the stock ids of the config are used unchanged
local function darkTrial()
	local t = C().trial
	if t.darkActive ~= nil then
		return t.darkActive
	end
	t.darkActive = false
	local d = t.dark
	if d and d.enabled and ChaosDarkPaint and ChaosDarkTiles and ChaosDarkPaint.ready(d.style) then
		local wall, basin = ChaosDarkTiles.id(d.wall), ChaosDarkTiles.id(d.basin)
		if wall and basin then
			t.wallId, t.basinId, t.darkActive = wall, basin, true
		end
	end
	return t.darkActive
end

-- builds a slot on first use (refused when a tile of the footprint exists and is not ours)
function S.buildSlot(slot)
	local dark = darkTrial()
	local L = Q.layout(slot)
	if S.built[slot] then
		return L
	end
	if S.bad[slot] then
		return nil, S.bad[slot]
	end
	if not Game.createTile then
		return nil, "Game.createTile is missing"
	end
	local t = C().trial
	for _, list in ipairs({L.floor, L.walls}) do
		for _, f in ipairs(list) do
			local tile = Tile(P(f))
			local gid = tile and groundId(tile)
			if tile and ((gid ~= t.groundId and not (dark and ChaosDarkPaint.isDark(gid))) or (tile.getHouse and tile:getHouse())) then
				S.bad[slot] = string.format("tile %d,%d,%d already exists in the map", f.x, f.y, f.z)
				log("slot " .. slot .. ": " .. S.bad[slot])
				return nil, S.bad[slot]
			end
		end
	end
	for _, list in ipairs({L.floor, L.walls}) do
		for _, f in ipairs(list) do
			local pos = P(f)
			local tile = Tile(pos) or Game.createTile(pos, true)
			if tile and not tile:getGround() then
				Game.createItem(t.groundId, 1, pos)
			end
		end
	end
	local wallAt = ChaosArenaLook.wallPlacer(t.wallId, L.walls) -- a piece per tile ("darkstone") or the dark wall
	for _, f in ipairs(L.walls) do
		placeItem(P(f), wallAt(f.x, f.y))
	end
	-- a 2x2 wall overhangs the floor row north of the south wall and the column west of the east wall: those basins
	-- stand one tile in
	local rect = {x1 = L.x1, y1 = L.y1, x2 = L.x2, y2 = L.y2}
	for _, f in ipairs(L.basins) do
		placeItem(P(ChaosArenaLook.fixtureSpot(f, {rect}, ChaosArenaLook.wallSizeOf(t.wallId))), t.basinId)
	end
	if dark then
		local walls = {}
		for _, f in ipairs(L.walls) do
			walls[f.x .. "," .. f.y] = true
		end
		local reserved = {L.center, L.playerStart, L.guardianStart}
		for _, b in ipairs(L.basins) do
			reserved[#reserved + 1] = b
			reserved[#reserved + 1] = ChaosArenaLook.fixtureSpot(b, {rect}, ChaosArenaLook.wallSizeOf(t.wallId)) -- where it stands
		end
		ChaosDarkPaint.apply(ChaosDarkPaint.plan(L.floor, t.dark.style, math.random, {walls = walls, reserved = reserved}), L.z)
	end
	S.built[slot] = true
	return L
end

-- monsters and loose items (corpses, fields) of the room
local function cleanSlot(L)
	local t = C().trial
	local keep = ChaosArenaLook.wallIds(t.wallId, {[t.groundId] = true, [t.basinId] = true})
	for _, f in ipairs(L.floor) do
		local tile = Tile(P(f))
		if tile then
			for _, c in ipairs(tile:getCreatures() or {}) do
				if c:isMonster() then
					S.guardianOf[c:getId()] = nil
					c:remove()
				end
			end
			for _, item in ipairs(tile:getItems() or {}) do
				local id = item:getId()
				if not keep[id] and not (t.darkActive and ChaosDarkPaint.isDark(id)) then
					item:remove()
				end
			end
		end
	end
end

local function freeSlot()
	for slot = 1, C().trial.grid.slots do
		if not S.slotBusy[slot] and not S.bad[slot] then
			return slot
		end
	end
	return nil
end

local function heal(player)
	Chaos.heal(player, player:getMaxHealth() - player:getHealth())
	player:addMana(player:getMaxMana() - player:getMana())
end

local function dropFight(player)
	player:removeCondition(CONDITION_INFIGHT)
end

local function eventsOn(player)
	player:registerEvent("ChaosAscensionHealth")
	player:registerEvent("ChaosAscensionPrepareDeath")
end

local function eventsOff(player)
	player:unregisterEvent("ChaosAscensionHealth")
	player:unregisterEvent("ChaosAscensionPrepareDeath")
end

local function removeMonsters(tr)
	for _, id in ipairs({tr.guardianId}) do
		local m = id and Monster(id)
		if m then
			m:remove()
		end
	end
	for id in pairs(tr.adds or {}) do
		local m = Monster(id)
		if m then
			m:remove()
		end
	end
	for id, pid in pairs(S.guardianOf) do
		if pid == tr.pid then
			S.guardianOf[id] = nil
		end
	end
end

-- end a trial: how = "won" | "death" | "time" | "left" | "logout" | "error"; text = a key or a deferred text (Chaos.t)
function S.finish(pid, how, text)
	local tr = S.trials[pid]
	if not tr or tr.over then
		return
	end
	tr.over = true
	local player = Player(pid)
	removeMonsters(tr)
	local t = C().trial
	if player then
		eventsOff(player)
		heal(player)
		dropFight(player)
		if how == "won" then
			setStage(player, Q.STAGE.CHOICE)
			player:setStorageValue(K().trialWon, now())
			player:sendTextMessage(MESSAGE_EVENT_ADVANCE, Chaos.t(player,
				"The %s falls. You have passed the Trial. The Oracle calls you back in %d seconds: make your choice.",
				tr.guardian.name, t.winExitSeconds))
			toast(player, Chaos.t(player, "Trial passed: return to the Oracle and make your choice."))
			player:getPosition():sendMagicEffect(CONST_ME_HOLYAREA)
		elseif how ~= "error" then
			player:setStorageValue(K().cooldown, now() + t.cooldownSeconds)
			local lang = Chaos.lang(player)
			player:sendTextMessage(MESSAGE_EVENT_ADVANCE, Chaos.t(player, "%s Nothing is lost. You may try again in %s.",
				Chaos.t(player, text or "You have failed the Trial."), Q.formatWait(t.cooldownSeconds, lang)))
			toast(player, Chaos.t(player, "Trial failed: try again in %s.", Q.formatWait(t.cooldownSeconds, lang)))
		else
			player:sendTextMessage(MESSAGE_EVENT_ADVANCE, Chaos.t(player, text or "The Trial could not begin. Nothing is lost."))
		end
	end
	local delay = (how == "won") and t.winExitSeconds * 1000 or 0
	local back = tr.back
	local slot = tr.slot
	addEvent(function()
		local p = Player(pid)
		if p and Q.slotAt(p:getPosition()) == slot then
			p:teleportTo(back)
			back:sendMagicEffect(CONST_ME_TELEPORT)
			dropFight(p)
		end
		S.trials[pid] = nil
		if S.slotBusy[slot] == pid then
			S.slotBusy[slot] = nil
		end
		cleanSlot(tr.L)
		if ChaosInstanceLimits then
			ChaosInstanceLimits.freed("ascension", "the ascension trial rooms")
		end
	end, delay)
end

local function dress(monster, look, name)
	if name and monster.rename then
		monster:rename(name, "the " .. name)
	end
	if look then
		local o = monster:getOutfit()
		for k, v in pairs(look) do
			o[k] = v
		end
		monster:setOutfit(o)
	end
end

-- Game.createMonster, with the level the Trial scaled the monster to shown after the name (monster_levels.lua reads
-- Chaos.spawnLevel in onSpawn). Without it the guardian showed the estimate of its type's experience and health: "[2]".
local function createScaled(typeName, pos, force, level)
	if Chaos.createMonsterNamed then
		return Chaos.createMonsterNamed(typeName, pos, force == nil and false or force, true, nil, level)
	end
	return Game.createMonster(typeName, pos, force == nil and false or force, true)
end

local function setHealth(monster, hp)
	monster:setMaxHealth(hp)
	local missing = hp - monster:getHealth()
	if missing > 0 then
		Chaos.heal(monster, missing)
	end
end

local function spawnGuardian(pid)
	local tr = S.trials[pid]
	local player = Player(pid)
	if not tr or tr.over or not player then
		return
	end
	local t = C().trial
	local m = createScaled(t.guardianMonster, P(tr.L.guardianStart), false, tr.scale.level)
	if not m then
		log("cannot create " .. t.guardianMonster .. " (is data/monster/monsters/chaos/ascension registered?)")
		S.finish(pid, "error", "The guardian did not answer the call. Nothing is lost; please tell the staff.")
		return
	end
	dress(m, tr.guardian.look, tr.guardian.name)
	setHealth(m, Chaos.scaleHealth(tr.scale.health, tr.scale.level)) -- O686 phase 3: x H at the level the Trial is scaled to (1 while off)
	m:registerEvent("ChaosAscensionGuardianDeath")
	S.guardianOf[m:getId()] = pid
	tr.guardianId = m:getId()
	m:getPosition():sendMagicEffect(CONST_ME_MORTAREA)
	if m.selectTarget then
		m:selectTarget(player)
	end
	tr.phase = "fight"
	tr.started = mnow()
	tr.deadline = tr.started + t.timeLimitSeconds * 1000
	tr.nextAdd = tr.started + t.addEvery
	tr.nextZone = tr.started + t.zoneEvery
	player:sendTextMessage(MESSAGE_EVENT_ADVANCE, Chaos.t(player, "The %s awakens. %s", tr.guardian.name,
		tr.guardian.hint and Chaos.t(player, tr.guardian.hint) or ""))
end

-- a share of the maximum health; a Hollow Vessel counts health + maximum energy shield (Chaos.percentBase)
local function hurt(tr, player, share, effect)
	local g = tr.guardianId and Monster(tr.guardianId)
	local dmg = math.max(1, math.floor(Chaos.percentBase(player) * share))
	if g and Chaos.shareHitAmount then
		dmg = Chaos.shareHitAmount(g, dmg) -- no engine monster level bonus on a share
	end
	-- a share of the max health already: not scaled again by the health event (doTargetCombat runs it at once)
	tr.raw = true
	pcall(doTargetCombat, g or 0, player, COMBAT_PHYSICALDAMAGE, -dmg, -dmg, effect or CONST_ME_GROUNDSHAKER, ORIGIN_SPELL)
	tr.raw = false
end
S.hurt = hurt -- tests
S.spawnGuardian = spawnGuardian -- tests

local function spawnAdds(tr, player)
	local t = C().trial
	local alive = 0
	for id in pairs(tr.adds) do
		if Monster(id) then
			alive = alive + 1
		else
			tr.adds[id] = nil
		end
	end
	local g = tr.guardianId and Monster(tr.guardianId)
	local at = g and g:getPosition() or P(tr.L.guardianStart)
	for _ = 1, math.min(t.addCount, t.addMax - alive) do
		local pos = Position(at.x + math.random(-2, 2), at.y + math.random(-2, 2), at.z)
		if not Q.inRoom(tr.L, pos) then
			pos = P(tr.L.center)
		end
		local m = createScaled(t.addMonster, pos, true, tr.scale.level)
		if m then
			dress(m, tr.guardian.add and tr.guardian.add.look, tr.guardian.add and tr.guardian.add.name)
			setHealth(m, Chaos.scaleHealth(tr.scale.addHealth, tr.scale.level)) -- O686 phase 3: x H (1 while off)
			tr.adds[m:getId()] = true
			S.guardianOf[m:getId()] = tr.pid
			m:getPosition():sendMagicEffect(CONST_ME_TELEPORT)
			if m.selectTarget then
				m:selectTarget(player)
			end
		end
	end
	player:sendTextMessage(MESSAGE_STATUS_CONSOLE_ORANGE or MESSAGE_INFO_DESCR, Chaos.t(player, "The %s calls for aid!", tr.guardian.name))
end
S.spawnAdds = spawnAdds

local function zones(tr, player)
	local t = C().trial
	local center = player:getPosition()
	local list = Q.zoneTiles({x = center.x, y = center.y, z = center.z}, t.zoneCount, t.zoneRadius, math.random)
	local marked = {}
	for _, z in ipairs(list) do
		if Q.inRoom(tr.L, z) then
			marked[#marked + 1] = P(z)
		end
	end
	-- the floor mark of game_telegraph (O549); the red sprite marks go only to the players that do not have the module
	local mark
	if ChaosTelegraph and #marked > 0 then
		local area = {}
		for _, pos in ipairs(marked) do
			area[#area + 1] = {x = pos.x, y = pos.y, z = pos.z}
		end
		tr.zoneSeq = (tr.zoneSeq or 0) + 1
		mark = ChaosTelegraph.open("tz:" .. tr.pid .. ":" .. tr.zoneSeq, area, {ms = t.zoneDelay, user = "trials"})
	end
	local function sprites(who)
		for _, pos in ipairs(marked) do
			if who then
				pos:sendMagicEffect(CONST_ME_MAGIC_RED or CONST_ME_FIREAREA, who)
			else
				pos:sendMagicEffect(CONST_ME_MAGIC_RED or CONST_ME_FIREAREA)
			end
		end
	end
	if mark and ChaosTelegraph then
		ChaosTelegraph.draw(mark, sprites)
	else
		sprites(nil)
	end
	local pid = tr.pid
	addEvent(function()
		local cur = S.trials[pid]
		local p = Player(pid)
		if cur ~= tr or tr.over or not p then
			return
		end
		local here = p:getPosition()
		for _, pos in ipairs(marked) do
			pos:sendMagicEffect(CONST_ME_FIREAREA)
			if pos.x == here.x and pos.y == here.y and pos.z == here.z then
				hurt(tr, p, t.zoneShare, CONST_ME_FIREAREA)
			end
		end
	end, t.zoneDelay)
end

local function tick(pid)
	local tr = S.trials[pid]
	if not tr or tr.over then
		return
	end
	local t = C().trial
	local player = Player(pid)
	if not player then
		S.finish(pid, "logout")
		return
	end
	local pos = player:getPosition()
	if not Q.inRoom(tr.L, pos) then
		S.finish(pid, "left", "You left the Trial.")
		return
	end
	local ms = mnow()
	if tr.phase == "fight" then
		if ms >= tr.deadline then
			S.finish(pid, "time", ChaosI18n.msg("Time is up: the %s still stands.", tr.guardian.name))
			return
		end
		local g = tr.guardianId and Monster(tr.guardianId)
		if g and g.getTarget and not g:getTarget() and g.selectTarget then
			g:selectTarget(player)
		end
		local left = math.floor((tr.deadline - ms) / 1000)
		if left > 0 and left % 30 == 0 and left ~= tr.lastAnnounce then
			tr.lastAnnounce = left
			player:sendTextMessage(MESSAGE_STATUS_CONSOLE_ORANGE or MESSAGE_INFO_DESCR, Chaos.t(player, "Trial: %d seconds left.", left))
		end
		if Q.hasMechanic(tr.guardian, "stillness") then
			local r = Q.stillness(tr.still, pos.x .. ":" .. pos.y, ms)
			if r == "warn" then
				pos:sendMagicEffect(CONST_ME_STONES or CONST_ME_POFF)
				player:sendTextMessage(MESSAGE_STATUS_CONSOLE_ORANGE or MESSAGE_INFO_DESCR, Chaos.t(player, "The ground trembles under you. Move!"))
			elseif r == "slam" then
				hurt(tr, player, t.stillShare, CONST_ME_GROUNDSHAKER)
			end
		end
		if Q.hasMechanic(tr.guardian, "adds") and ms >= tr.nextAdd then
			tr.nextAdd = ms + t.addEvery
			spawnAdds(tr, player)
		end
		if Q.hasMechanic(tr.guardian, "zones") and ms >= tr.nextZone then
			tr.nextZone = ms + t.zoneEvery
			zones(tr, player)
		end
	end
	addEvent(tick, t.tickMs, pid)
end

-- enter the Trial (from the modal window the Oracle opened): ok, reason
function S.enterTrial(player)
	local t = C().trial
	local voc = player:getVocation():getId()
	local ok, _, text = Q.eligibility(voc, player:getLevel(), Chaos.lang(player))
	if not ok then
		return false, text
	end
	local pid = player:getId()
	ok, text = Q.canEnterTrial(stageOf(player), now(), getS(player, K().cooldown), S.trials[pid] ~= nil, Chaos.lang(player))
	if not ok then
		return false, text
	end
	if inCombat(player) then
		return false, Chaos.t(player, "You cannot enter the Trial in combat.")
	end
	local cargo = Chaos.cargoBlock(player) -- O1353: a caravan cargo goes on foot
	if cargo then
		return false, cargo
	end
	local oracle = S.oracleNear(player)
	if not oracle then
		return false, Chaos.t(player, "The Trial is entered at the %s.", C().npc.name)
	end
	local running = 0
	for _ in pairs(S.trials) do
		running = running + 1
	end
	if ChaosTesters and ChaosTesters.soloRefusal and Chaos.isTester(player) then -- O655: a tester keeps `reserve` chambers free for the players
		local why = ChaosTesters.soloRefusal({player}, (C().trial.limits.maxRuns or C().trial.grid.slots) - running, C().trial.tester.reserve)
		if why then
			return false, Chaos.t(player, why)
		end
	end
	local IL = ChaosInstanceLimits
	local lim = C().trial.limits
	local slot = not (IL and IL.capped("ascension", running, lim)) and freeSlot() or nil
	if not slot then
		if IL then
			local lefts, ms = {}, os.mtime and os.mtime() or os.time() * 1000
			for _, tr in pairs(S.trials) do
				lefts[#lefts + 1] = tr.deadline and math.max(0, math.floor((tr.deadline - ms) / 1000)) or C().trial.timeLimitSeconds
			end
			return false, IL.busy(player, "ascension", "trial chambers", lefts, lim)
		end
		return false, Chaos.t(player, "Every trial chamber is in use. Try again in a moment.")
	end
	local L, err = S.buildSlot(slot)
	if not L then
		log("slot " .. slot .. ": " .. tostring(err))
		slot = freeSlot()
		L = slot and S.buildSlot(slot)
		if not L then
			return false, Chaos.t(player, "The trial chambers cannot be opened. Please tell the staff.")
		end
	end
	cleanSlot(L)
	local base = Q.baseOf(voc)
	local tr = {pid = pid, slot = slot, L = L, guardian = Q.guardianFor(base), scale = Q.trialScale(player:getLevel()),
		adds = {}, still = {}, phase = "countdown", back = player:getPosition()}
	S.trials[pid] = tr
	S.slotBusy[slot] = pid
	player:setStorageValue(K().attempts, math.max(0, getS(player, K().attempts)) + 1)
	player:getPosition():sendMagicEffect(CONST_ME_TELEPORT)
	player:teleportTo(P(L.playerStart))
	P(L.playerStart):sendMagicEffect(CONST_ME_TELEPORT)
	heal(player)
	eventsOn(player)
	player:sendTextMessage(MESSAGE_EVENT_ADVANCE, Chaos.t(player, "The Trial of Ascension: the %s comes in %d seconds. You have %d seconds to defeat it.",
		tr.guardian.name, t.countdownSeconds, t.timeLimitSeconds))
	addEvent(spawnGuardian, t.countdownSeconds * 1000, pid)
	addEvent(tick, t.tickMs, pid)
	return true
end

-- the guardian's death: the Trial is won
local gdeath = CreatureEvent("ChaosAscensionGuardianDeath")
function gdeath.onDeath(creature)
	local pid = S.guardianOf[creature:getId()]
	S.guardianOf[creature:getId()] = nil
	local tr = pid and S.trials[pid]
	if tr and not tr.over and tr.guardianId == creature:getId() then
		tr.guardianId = nil
		addEvent(S.finish, 0, pid, "won")
	end
	return true
end
gdeath:register()

-- what a hit of the Trial's guardian or an add is multiplied by (nil: not the Trial's, or a percent hit of the chamber)
local function trialHitMult(tr, attacker)
	if not attacker or not attacker:isMonster() or S.guardianOf[attacker:getId()] ~= tr.pid or tr.raw then
		return nil
	end
	if attacker:getId() == tr.guardianId then
		return Q.guardianMultiplier(tr.guardian, tr.scale, attacker:getHealth(), attacker:getMaxHealth())
	end
	return tr.scale.damage
end

-- the player's side: the guardian's hits scaled, a lethal hit caught (no death). A hit a mana shield took was scaled by
-- the mana event already (manashield.lua): the rest is left as it is.
local health = CreatureEvent("ChaosAscensionHealth")
function health.onHealthChange(creature, attacker, primaryDamage, primaryType, secondaryDamage, secondaryType, origin)
	if primaryType == COMBAT_HEALING then
		return primaryDamage, primaryType, secondaryDamage, secondaryType
	end
	local tr = S.trials[creature:getId()]
	if not tr or tr.over then
		return primaryDamage, primaryType, secondaryDamage, secondaryType
	end
	local sign = primaryDamage < 0 and -1 or 1
	local p, s = math.abs(primaryDamage), secondaryType == COMBAT_HEALING and 0 or math.abs(secondaryDamage)
	local mult = trialHitMult(tr, attacker)
	if mult and not (ChaosManaShield and ChaosManaShield.scaled(creature, attacker, "ascension")) then
		p, s = math.floor(p * mult + 0.5), math.floor(s * mult + 0.5)
	end
	-- the energy shield (engine patch 0015) takes its part after this event: a hit is lethal past health + shield
	local cp, cs, caught = Q.catchDamage(creature:getHealth() + (creature.getEnergyShield and creature:getEnergyShield() or 0), p, s)
	if caught then
		addEvent(S.finish, 0, tr.pid, "death", "You have fallen in the Trial. The Oracle pulls you back.")
	end
	return sign * cp, primaryType, secondaryType == COMBAT_HEALING and secondaryDamage or sign * cs, secondaryType
end
health:register()

-- the mana shield part of the hit (manashield.lua): the same factor
if not ChaosManaShield or not ChaosManaShield.provide then
	dofile("data/scripts/chaos/manashield_core.lua")
end
ChaosManaShield.provide("ascension", {
	hit = function(player, attacker, amount)
		local tr = S.trials[player:getId()]
		local mult = tr and not tr.over and trialHitMult(tr, attacker)
		return mult and math.floor(amount * mult + 0.5) or nil
	end
})

-- the safety net: whatever got past the health event
local prepare = CreatureEvent("ChaosAscensionPrepareDeath")
function prepare.onPrepareDeath(creature, killer)
	local tr = S.trials[creature:getId()]
	if not tr then
		return true
	end
	if creature:getHealth() < 1 then
		Chaos.heal(creature, 1)
	end
	addEvent(S.finish, 0, tr.pid, "death", "You have fallen in the Trial. The Oracle pulls you back.")
	return false
end
prepare:register()

-- ======================================================================== modal windows (the Oracle's questions)
local modal = CreatureEvent("ChaosAscensionModal")
function modal.onModalWindow(player, modalWindowId, buttonId, choiceId)
	local m = C().modal
	local voc = player:getVocation():getId()
	if modalWindowId == m.trial then
		if buttonId ~= 1 then
			return true
		end
		local ok, text = S.enterTrial(player)
		if not ok then
			player:sendTextMessage(MESSAGE_INFO_DESCR, text)
		end
	elseif modalWindowId == m.choice then
		if buttonId ~= 1 then
			return true
		end
		local list = Q.choicesOf(voc) or {}
		local c = list[choiceId]
		if not c then
			return true
		end
		local id, reason = Q.validateChoice(voc, c.word, stageOf(player), Chaos.lang(player))
		if not id then
			player:sendTextMessage(MESSAGE_INFO_DESCR, reason)
			return true
		end
		Q.sendConfirmModal(player, id, c.word, vocName(id), Chaos.lang(player))
	elseif modalWindowId > m.confirmBase and modalWindowId <= m.confirmBase + (m.confirmSpan or 39) then
		if buttonId ~= 1 then
			player:sendTextMessage(MESSAGE_INFO_DESCR, Chaos.t(player, "The Oracle waits. Say 'choice' when you are ready."))
			return true
		end
		local id = modalWindowId - m.confirmBase
		local word
		for _, c in ipairs(Q.choicesOf(voc) or {}) do
			if c.id == id then
				word = c.word
			end
		end
		if not word then
			player:sendTextMessage(MESSAGE_INFO_DESCR, Chaos.t(player, "That path is not yours to walk."))
			return true
		end
		local ok, text = ChaosAscension.ascend(player, word)
		if not ok then
			player:sendTextMessage(MESSAGE_INFO_DESCR, text)
		end
	end
	return true
end
modal:register()

-- ======================================================================== what a person sees (the tester bots, O655)
-- For the tester bots' `!tester ascend` (tools/tester_helper.lua checks that the asker is a tester). Reads only: the stage of the quest, the proof, the
-- trial (cooldown, chambers free), the two choices and whether the account may use them (the class lock), inside a trial the guardian and `guide`.
function S.probe(player)
	local pos = player:getPosition()
	local voc = player:getVocation():getId()
	local ok, code = Q.eligibility(voc, player:getLevel(), "en")
	local running = 0
	for _ in pairs(S.trials) do
		running = running + 1
	end
	local base = Q.baseOf(voc)
	local tile = Tile(pos)
	local out = {enabled = C().enabled and true or false, level = player:getLevel(), minLevel = Chaos.classes.ascension.minLevel,
		pos = {x = pos.x, y = pos.y, z = pos.z}, voc = voc, vocName = vocName(voc), base = base and vocName(base) or nil, eligible = ok and true or false,
		why = (not ok) and code or nil, ascended = Q.isAscendedId(voc) and true or false, stage = stageOf(player),
		proof = math.max(0, getS(player, K().proof)), needed = C().proof.needed, wait = math.max(0, getS(player, K().cooldown) - now()),
		attempts = math.max(0, getS(player, K().attempts)), oracle = S.oracleNear(player) and true or false,
		pz = tile ~= nil and tile:hasFlag(TILESTATE_PROTECTIONZONE) or false, inside = false, fight = inCombat(player),
		free = (C().trial.limits.maxRuns or C().trial.grid.slots) - running, reserve = C().trial.tester.reserve, tester = Chaos.isTester(player)}
	if ok and base then
		out.choices = {}
		for i, c in ipairs(Q.choicesOf(base) or {}) do
			local allowed, why = true, nil
			if ChaosClassUnlocks and ChaosClassUnlocks.canUseVocation then
				allowed, why = ChaosClassUnlocks.canUseVocation(player, c.id)
			end
			out.choices[#out.choices + 1] = {i = i, word = c.word, id = c.id, name = vocName(c.id), allowed = allowed and true or false,
				why = (not allowed) and tostring(why or ""):sub(1, 60) or nil}
		end
	end
	local tr = S.trials[player:getId()]
	if not tr or tr.over then
		return out
	end
	out.inside = true
	local g = tr.guardianId and Monster(tr.guardianId)
	local gpos = g and g:getPosition()
	local adds = 0
	for _ in pairs(tr.adds or {}) do
		adds = adds + 1
	end
	out.run = {state = tr.phase, boss = g and "alive" or nil, bossHp = g and math.floor(g:getHealth() * 100 / math.max(1, g:getMaxHealth())) or nil,
		bossPos = gpos and {x = gpos.x, y = gpos.y, z = gpos.z} or nil, left = tr.deadline and math.max(0, math.floor((tr.deadline - mnow()) / 1000)) or nil,
		adds = adds, players = 1, testers = Chaos.isTester(player) and 1 or 0, tester = Chaos.isTester(player), kind = tr.guardian.name}
	if tr.phase ~= "fight" or not gpos then
		out.guide = {mode = "wait", why = "the countdown runs"}
	elseif gpos.z == pos.z and math.max(math.abs(gpos.x - pos.x), math.abs(gpos.y - pos.y)) <= 5 then
		out.guide = {mode = "fight", goal = {x = gpos.x, y = gpos.y, z = gpos.z}, area = "boss", why = "in reach of the guardian"}
	else
		out.guide = {mode = "walk", goal = {x = gpos.x, y = gpos.y, z = gpos.z}, reach = {1, 5}, area = "boss", why = "to the guardian"}
	end
	return out
end

-- TEST ONLY (`!tester ascend proof`): the Proof of Strength through its own credit rule, as the kills of rare monsters at the bot's level would give it
-- (S.creditProof with a legendary monster of the bot's level, until the stage moves). A rare monster does not come when a check asks; the proof is the
-- one step of the quest a bot cannot make happen. A tester only (the helper checks), logged. -> true, or nil and the reason
function S.testerProof(player)
	if not Chaos.isTester(player) then
		return nil, "a tester only"
	end
	if stageOf(player) ~= Q.STAGE.PROOF then
		return nil, "the Proof of Strength is not open (stage " .. stageOf(player) .. ")"
	end
	for _ = 1, (C().proof.needed or 10) do
		S.creditProof(player, "legendary", player:getLevel())
		if stageOf(player) ~= Q.STAGE.PROOF then
			break
		end
	end
	log(string.format("%s: TEST ONLY proof credited (stage %d)", player:getName(), stageOf(player)))
	return stageOf(player) ~= Q.STAGE.PROOF or nil, "the proof did not complete"
end

-- TEST ONLY (`!tester ascend close`): the bot's own trial ends as if it left it (a failed attempt: the cooldown, nothing lost)
function S.testerClose(player)
	local tr = S.trials[player:getId()]
	if not tr or tr.over then
		return false
	end
	S.finish(player:getId(), "left", "You left the Trial.")
	return true
end

-- ======================================================================== login / logout
local login = CreatureEvent("ChaosAscensionLogin")
function login.onLogin(player)
	player:registerEvent("ChaosAscensionKill")
	player:registerEvent("ChaosAscensionModal")
	player:registerEvent("ChaosAscensionLogout")
	-- a character saved inside a trial room (a crash, a restart): back to its temple
	if Q.slotAt(player:getPosition()) and not S.trials[player:getId()] then
		local temple = player:getTown() and player:getTown():getTemplePosition()
		if temple then
			player:teleportTo(temple)
		end
	end
	return true
end
login:register()

local logout = CreatureEvent("ChaosAscensionLogout")
function logout.onLogout(player)
	local tr = S.trials[player:getId()]
	if tr and not tr.over then
		player:teleportTo(tr.back)
		S.finish(player:getId(), "logout", "You left the Trial.")
	end
	return true
end
logout:register()

-- ======================================================================== talkactions
local status = {} -- reached from the menu: Info & Services window (commands_ui.lua, id "ascension")
function status.onSay(player, words, param)
	local voc = player:getVocation():getId()
	local lang = Chaos.lang(player)
	local ok, code, text = Q.eligibility(voc, player:getLevel(), lang)
	if not ok and code == "level" then
		-- the NPC keeps its own line; the menu says the level plainly
		player:sendTextMessage(MESSAGE_INFO_DESCR, Chaos.t(player, "Ascension unlocks at level %d (you are level %d).",
			Chaos.classes.ascension.minLevel, player:getLevel()))
		return false
	elseif not ok then
		player:sendTextMessage(MESSAGE_INFO_DESCR, Chaos.t(player, "Ascension: %s", text))
		return false
	end
	local st = stageOf(player)
	local npc = C().npc.name
	local lines = {
		[0] = Chaos.t(player, "not begun. Speak with the %s in the teleport room's market.", npc),
		[1] = Chaos.t(player, "Proof of Strength, %d / %d (rare and legendary monsters of level %d+).",
			math.max(0, getS(player, K().proof)), C().proof.needed, Q.minHuntingLevel(player:getLevel())),
		[2] = Chaos.t(player, "the Trial. Ask the %s for the trial.", npc),
		[3] = Chaos.t(player, "the Choice. Tell the %s your choice.", npc),
		[4] = Chaos.t(player, "complete.")
	}
	local extra = ""
	local wait = getS(player, K().cooldown) - now()
	if st == 2 and wait > 0 then
		extra = Chaos.t(player, " You may try again in %s.", Q.formatWait(wait, lang))
	end
	player:sendTextMessage(MESSAGE_INFO_DESCR, Chaos.t(player, "Ascension: %s", lines[st] .. extra))
	return false
end
ChaosCommands.register("ascension", function(player, param) return status.onSay(player, "", param) end)

local set = TalkAction("/ascendset")
function set.onSay(player, words, param)
	if not isStaff(player) then
		return true
	end
	local name, id, err = Q.parseAscendSet(param)
	if not id then
		player:sendTextMessage(MESSAGE_INFO_DESCR, err)
		return false
	end
	local target = Player(name)
	if not target then
		player:sendTextMessage(MESSAGE_INFO_DESCR, Chaos.t(player, "Player %s is not online.", name))
		return false
	end
	local base = Q.baseOf(target:getVocation():getId())
	if base ~= Q.baseOf(id) then
		player:sendTextMessage(MESSAGE_INFO_DESCR, Chaos.t(player, "%s is %s; %s belongs to another line (use the store's Vocation Change).",
			target:getName(), target:getVocation():getName(), vocName(id)))
		return false
	end
	local ok, text = ChaosAscension.ascend(target, nil, {staff = true, vocId = id, quiet = true})
	if not ok then
		player:sendTextMessage(MESSAGE_INFO_DESCR, Chaos.t(player, "Not changed: %s", tostring(text)))
		return false
	end
	player:sendTextMessage(MESSAGE_INFO_DESCR, Chaos.t(player, "%s is now %s.", target:getName(), vocName(id)))
	log(string.format("%s set %s to %s", player:getName(), target:getName(), vocName(id)))
	return false
end
set:separator(" ")
set:register()

-- ======================================================================== startup: the Oracle, titles, tier skip
local function placeOracle(pos)
	local name = C().npc.name
	for _, c in ipairs(Game.getSpectators(pos, false, false, 8, 8, 8, 8) or {}) do
		if c:isNpc() and c:getName():lower() == name:lower() then
			return c
		end
	end
	return Game.createNpc(name, pos)
end

function S.placeOracles()
	local n = C().npc
	local placed = 0
	for _, p in ipairs(n.positions or {}) do
		if placeOracle(Position(p.x or p[1], p.y or p[2], p.z or p[3])) then
			placed = placed + 1
		end
	end
	if #(n.positions or {}) == 0 then
		for _, townId in ipairs(n.townIds or {}) do
			local town = Town(townId)
			local temple = town and town:getTemplePosition()
			-- npc_place.lua: the offsets first, then any reachable free tile, away from the other NPCs
			local okp, npc = pcall(function() return temple and ChaosNpcPlace.place(n.name, temple, n.offsets, n.place) end)
			if okp and npc then
				placed = placed + 1
			else
				log("could not place the " .. n.name .. " in town " .. tostring(townId)
					.. " (no free tile near the temple, or data/npc/" .. n.name .. ".xml is missing)")
			end
		end
	end
	return placed
end

function S.registerTitles()
	if not ChaosTitles or not ChaosTitles.register then
		return false
	end
	ChaosTitles.register("ascension", function(player)
		local v = player:getVocation()
		return Q.titleFor(v:getId(), v:getName(), player:getStorageValue(Chaos.classes.storage.ascended))
	end)
	return true
end

local function skipTiers()
	if ChaosTierConfig and ChaosTierConfig.skip then
		ChaosTierConfig.skip[C().trial.guardianMonster:lower()] = true
		ChaosTierConfig.skip[C().trial.addMonster:lower()] = true
	end
end

S.registerTitles()
skipTiers()

local startup = GlobalEvent("ChaosAscensionStartup")
function startup.onStartup()
	skipTiers()
	S.registerTitles()
	if C().enabled and C().npc.spawn then
		addEvent(function()
			local n = S.placeOracles()
			log(n .. " " .. C().npc.name .. " placed")
		end, 1000)
	end
	return true
end
startup:register()
