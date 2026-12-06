-- Altar of Embers (O874; pt-BR "Altar das Brasas"): the season mechanic of a season whose season_config.lua entry says
-- `mechanic = "altar"`. Rules: altar_core.lua; numbers: altar_config.lua (enabled = false: off until the owner switches it
-- on); tests: tests/altar_test.lua; client: game_altar; overview: server/README.md "Altar of Embers (O874)".
--
--   the spawn   EventCallback onDropLoot: a kill of a season character of the running season, in a hunt (no instance of
--               Chaos.registerInstance, no place of pickups_config.lua `blocked`), not of a summon or a boss, may light an
--               altar: the ember ground pickup (ChaosPickups, owner only) next to the corpse. One per character per
--               spawn.cooldownSeconds (storage +0).
--   the touch   stepping on it: with fewer than offer.packMin monsters near it the altar stays cold (it stays on the
--               ground); else two deals are drawn and sent to the client (offer); the ember goes out.
--   the pick    client -> server pick {k}: the monsters near the altar (at most packMax) get hp% more health and are
--               the pack; a gold or rare deal pays in the corpse of the last of them (within packSeconds), an orb deal
--               starts its timed roll on the character's kills (storages +1, +2).
-- State in memory (offers, packs): a restart forgets them; the orb roll is in storages and survives a relog.
--
-- Protocol (JSON {action, data}) on ChaosOpcodes.altar (161):
--   server -> client  offer {c = [{k, hp, kind, m, n, ch, p}], s}   close {}
--   client -> server  pick {k}   skip {}
-- Lua 5.1 / LuaJIT compatible.

if not Chaos then
	dofile("data/scripts/chaos/chaos_constants.lua")
end
if not Chaos.t then
	dofile("data/scripts/chaos/i18n_core.lua")
end
ChaosAltarConfig = dofile("data/scripts/chaos/altar_config.lua")
dofile("data/scripts/chaos/altar_core.lua")
local HUNT = dofile("data/scripts/chaos/hunt_gold_config.lua").hunting

ChaosAltar = ChaosAltar or {}
local X = ChaosAltar
local K = ChaosAltarCore
X.pending = X.pending or {} -- player id -> {keys, pos, expires}
X.packs = X.packs or {} -- pack id -> pack (altar_core.lua A.newPack, plus pid)
X.markOf = X.markOf or {} -- monster id -> pack id
X.nextPack = X.nextPack or 0

local OPCODE = ChaosOpcodes.altar or 161

local function cfg()
	return ChaosAltarConfig
end

local function now()
	return os.time()
end

local function rand(a, b)
	return math.random(a, b)
end

local function msg(player, text, ...)
	player:sendTextMessage(MESSAGE_EVENT_ADVANCE or MESSAGE_INFO_DESCR, Chaos.t(player, text, ...))
end

local function slot(name)
	local st = cfg().storage
	return st.base + st[name]
end

-- the running season and the character's realm: true when the altar runs for it
function X.active(player)
	local S = rawget(_G, "ChaosSeason")
	if not S or not S.current or not S.realmOf then
		return false
	end
	local okS, season = pcall(S.current)
	local okR, realm = pcall(S.realmOf, player)
	return K.activeFor(cfg(), okS and season or nil, okR and realm or nil)
end

local function inInstance(player)
	if Chaos.inAnyInstance then
		local ok, key = pcall(Chaos.inAnyInstance, player)
		if ok and key then
			return true
		end
	end
	local P = rawget(_G, "ChaosPickups")
	return P ~= nil and P.blocked(player) ~= nil
end

local function isBoss(monster)
	local ok, mt = pcall(function() return monster:getType() end)
	if ok and mt then
		local okB, b = pcall(function() return mt:isBoss() end)
		return okB and b == true
	end
	return false
end

-- monsters near a position (same floor): {{id, dist}}, not summons, not already in a pack
local function packCandidates(pos)
	local r = cfg().offer.radius
	local out = {}
	local ok, list = pcall(Game.getSpectators, pos, false, false, r, r, r, r)
	for _, c in ipairs(ok and list or {}) do
		local m = c.getMonster and c:getMonster()
		if m and not m:getMaster() and m:getHealth() > 0 and not X.markOf[m:getId()] then
			local p = m:getPosition()
			if p.z == pos.z then
				out[#out + 1] = {id = m:getId(), dist = math.max(math.abs(p.x - pos.x), math.abs(p.y - pos.y))}
			end
		end
	end
	return out
end

local function send(player, action, data)
	Chaos.send(player, OPCODE, action, data or {})
end

-- ------------------------------------------------------------------ the touch
local function touch(player, entry)
	if not X.active(player) then
		return true -- the season ended or the switch went off: the ember just goes out
	end
	local pos = {x = entry.x, y = entry.y, z = entry.z}
	if not K.pickPack(cfg(), packCandidates(pos)) then
		msg(player, cfg().messages.cold)
		return false
	end
	local choices = K.draw(cfg(), rand)
	local keys = {}
	for _, c in ipairs(choices) do
		keys[#keys + 1] = c.key
	end
	X.pending[player:getId()] = {keys = keys, pos = pos, expires = now() + cfg().offer.seconds}
	send(player, "offer", K.offerPayload(cfg(), choices, player:getLevel(), HUNT))
	return true
end

-- ------------------------------------------------------------------ the pick
local function pick(player, key)
	local pid = player:getId()
	local pending = X.pending[pid]
	local ok = K.pickValid(pending, key, now())
	if not ok then
		X.pending[pid] = nil
		send(player, "close")
		return
	end
	local choice = K.choiceByKey(cfg(), key)
	local ids = K.pickPack(cfg(), packCandidates(pending.pos))
	if not choice or not ids then
		msg(player, cfg().messages.cold)
		return -- the offer stays until it runs out: the player may pull monsters in and pick again
	end
	X.pending[pid] = nil
	send(player, "close")
	for _, id in ipairs(ids) do
		local m = Monster(id)
		if m then
			local newMax, newHealth = K.empowered(m:getMaxHealth(), m:getHealth(), choice.hp)
			m:setMaxHealth(newMax)
			m:setHealth(newHealth)
			m:getPosition():sendMagicEffect(CONST_ME_HITBYFIRE or 1)
		end
	end
	local r = choice.reward
	if r.kind == "orbs" then
		player:setStorageValue(slot("orbUntil"), now() + r.minutes * 60)
		player:setStorageValue(slot("orbChance"), r.chance)
		msg(player, cfg().messages.orbs, r.minutes)
	end
	X.nextPack = X.nextPack + 1
	local pack = K.newPack(cfg(), player:getGuid(), choice, ids, now(), player:getLevel())
	pack.pid = pid
	X.packs[X.nextPack] = pack
	for _, id in ipairs(ids) do
		X.markOf[id] = X.nextPack
	end
	msg(player, cfg().messages.picked, #ids)
end

-- ------------------------------------------------------------------ the rewards
local function itemName(id)
	local ok, name = pcall(function() return ItemType(id):getName() end)
	return ok and name or tostring(id)
end

local function addOrb(corpse, player)
	local key = K.orbKey(cfg(), rand)
	local C = rawget(_G, "ChaosCrafting")
	local orb = C and C.orbByKey and C.orbByKey[key]
	if orb and corpse:addItem(orb.id, 1) then
		msg(player, cfg().messages.orbDrop, orb.name or itemName(orb.id))
		return true
	end
	return false
end

local function gearOf(monster)
	local out = {}
	local L = rawget(_G, "ChaosLoot")
	if not L or not L.isGearId then
		return out
	end
	local ok, loot = pcall(function() return monster:getType():getLoot() end)
	for _, e in ipairs(ok and loot or {}) do
		if e.itemId and L.isGearId(e.itemId) then
			out[#out + 1] = e.itemId
		end
	end
	return out
end

-- the item level of a normal gear drop of this monster for this owner (loot.lua L.dropLevel with the monster's tier:
-- the same level, rift / waystone / tower context included); without the loot layer, the same rule by hand
function X.rareItemLevel(monster, owner)
	local tier = "normal"
	local T = rawget(_G, "ChaosTierOf")
	if type(T) == "function" then
		local ok, t = pcall(T, monster)
		if ok and type(t) == "string" then
			tier = t
		end
	end
	local L, M = rawget(_G, "ChaosLoot"), rawget(_G, "ChaosItemMods")
	if L and L.dropLevel then
		local ok, lv = pcall(L.dropLevel, monster, owner, tier)
		if ok and tonumber(lv) and tonumber(lv) > 0 then
			return tonumber(lv)
		end
	end
	local level = 1
	if L and L.monsterLevel then
		pcall(function() level = L.monsterLevel(monster) end)
	else
		pcall(function() level = monster:getMonsterLevel() end)
	end
	if M and M.sourceLevel then
		return M.sourceLevel(K.itemLevelSource(level, tier))
	end
	return level
end

local function payRare(monster, corpse, player)
	local gear = gearOf(monster)
	local C, M = rawget(_G, "ChaosCrafting"), rawget(_G, "ChaosItemMods")
	local rarity = K.rarityId(cfg(), rawget(_G, "ChaosRarity"))
	if #gear > 0 and rarity and C and C.createItem then
		local id = gear[rand(1, #gear)]
		local ilvl = X.rareItemLevel(monster, player)
		local item = C.createItem(id, rarity, ilvl)
		if item then
			if C.shield then
				C.shield(item)
			end
			if corpse:addItemEx(item) == (RETURNVALUE_NOERROR or 0) then
				if M and M.afterDrop then
					M.afterDrop(corpse)
				end
				msg(player, cfg().messages.rare)
				return
			end
		end
	end
	addOrb(corpse, player) -- a monster without gear loot: a cheap orb instead
end

local function payPack(pack, monster, corpse)
	local player = Player(pack.pid)
	if not player or player:getGuid() ~= pack.guid then
		return
	end
	local choice = K.choiceByKey(cfg(), pack.key)
	if not choice then
		return
	end
	if choice.reward.kind == "gold" then
		local gold = K.gold(choice, player:getLevel(), HUNT)
		for _, c in ipairs(K.coins(gold)) do
			corpse:addItem(c.id, c.count)
		end
		msg(player, cfg().messages.gold, gold)
	elseif choice.reward.kind == "rare" then
		payRare(monster, corpse, player)
	end
end

local function dropPack(packId)
	local pack = X.packs[packId]
	if not pack then
		return
	end
	for id in pairs(pack.left) do
		X.markOf[id] = nil
	end
	X.packs[packId] = nil
end

-- one kill (EventCallback onDropLoot): the pack, the orb roll, the spawn
function X.onKill(monster, corpse)
	local id = monster:getId()
	local packId = X.markOf[id]
	if packId then
		X.markOf[id] = nil
		local pack = X.packs[packId]
		local res = K.packDeath(pack, id, now())
		if res == "pay" and corpse then
			payPack(pack, monster, corpse)
			dropPack(packId)
		elseif res == "lost" then
			local p = Player(pack.pid)
			if p then
				msg(p, cfg().messages.lost)
			end
			dropPack(packId)
		end
	end
	if monster:getMaster() or not corpse then
		return
	end
	local owner = Player(corpse:getCorpseOwner())
	if not owner or not X.active(owner) then
		return
	end
	if K.orbRoll(owner:getStorageValue(slot("orbUntil")), owner:getStorageValue(slot("orbChance")), now(), rand) then
		addOrb(corpse, owner)
	end
	local c = cfg()
	local hit = K.rollSpawn(c, {level = owner:getLevel(), monsterHealth = monster:getMaxHealth(), boss = isBoss(monster),
		instance = inInstance(owner), now = now(), last = owner:getStorageValue(slot("lastAltar"))}, rand)
	local P = rawget(_G, "ChaosPickups")
	if not hit or not P then
		return
	end
	local entry = P.drop({itemKey = "ember", kind = "altar", pos = corpse:getPosition(), ownerId = owner:getId(),
		ttlMs = c.spawn.ttlSeconds * 1000, ownerWindowMs = c.spawn.ownerWindowSeconds * 1000,
		onTake = function(player, e) return touch(player, e) end})
	if entry then
		owner:setStorageValue(slot("lastAltar"), now())
		msg(owner, c.messages.lit)
	end
end

local drop = EventCallback
drop.onDropLoot = function(self, corpse)
	local ok, err = pcall(X.onKill, self, corpse)
	if not ok then
		print("[Chaos altar] kill: " .. tostring(err))
	end
end
drop:register(8) -- after the loot layer and autoloot (with the globes), before corpse_empty.lua (9) watches the bag

-- ------------------------------------------------------------------ the look-out: packs and offers that ran out
local think = GlobalEvent("ChaosAltarThink")
function think.onThink(interval)
	local t = now()
	for packId, pack in pairs(X.packs) do
		if t > pack.expires then
			local p = Player(pack.pid)
			if p then
				msg(p, cfg().messages.ended)
			end
			dropPack(packId)
		end
	end
	for pid, pending in pairs(X.pending) do
		if t > pending.expires then
			X.pending[pid] = nil
			local p = Player(pid)
			if p then
				send(p, "close")
			end
		end
	end
	return true
end
think:interval(10000)
think:register()

-- ------------------------------------------------------------------ protocol, login, logout
local ext = CreatureEvent("ChaosAltarExtended")
function ext.onExtendedOpcode(player, opcode, buffer)
	if opcode ~= OPCODE then
		return
	end
	local m = Chaos.decode(buffer)
	if not m or type(m.data) ~= "table" then
		return
	end
	if m.action == "pick" and type(m.data.k) == "string" then
		pick(player, m.data.k)
	elseif m.action == "skip" then
		X.pending[player:getId()] = nil
	end
end
ext:type("extendedopcode")
ext:register()

local login = CreatureEvent("ChaosAltarLogin")
function login.onLogin(player)
	player:registerEvent("ChaosAltarExtended")
	player:registerEvent("ChaosAltarLogout")
	return true
end
login:type("login")
login:register()

local logout = CreatureEvent("ChaosAltarLogout")
function logout.onLogout(player)
	X.pending[player:getId()] = nil
	return true
end
logout:type("logout")
logout:register()
