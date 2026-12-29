-- Loot filter, loot channel, loot beams and loot rays (client game_lootfilter, extended opcode ChaosOpcodes.lootfilter).
-- Rules and packing: lootfilter_core.lua (tested by server/tests/lootfilter_test.lua). Tunables: lootfilter_config.lua.
--
-- client -> server  {"action":"open"}                         settings + open the window
--                   {"action":"sync"}                         settings only (the client asks when the game starts)
--                   {"action":"set","data":{settings}}         save (sanitized) settings
--                   {"action":"preset","data":{"name":"endgame"}}   (leveling, endgame, strict, all; "hunter" = endgame)
--                   {"action":"export"}                       O869: the filter code -> code {code}
--                   {"action":"import","data":{"code":"LF1-..."}}   O869: apply a code (display rules + routes), answer settings
--                   {"action":"peek","data":{"cid":N}}         rarity data of an open container (client container id)
--                   {"action":"take","data":{"k":kill,"n":entry,"id":clientId,"one":bool}}   click to loot
--                   {"action":"sound","data":{"s":{rules = {rule = sound id}, vol, mute, hunt}}}   rule sounds (saved)
--                   {"action":"reset","data":{"scope":"session"|"total"|"all","rule":key or nil}}   rule counters
-- server -> client  settings {s (with s.routes, O869), unlocked (always true since O869), presets, samples, open, snd, rules, sounds,
--                   counts = {session, total}}
--                   code {code}   (answer to export)
--                   counts {session, total}   (after a reset)
--                   peek {cid, corpse, items = [{i (0-based index), id (client id), r, u, o, g, x}]}
--                   kill {k, m (monster), look (its outfit as the client's UICreature takes it: type, auxType, head, body, legs,
--                         feet, addons, shader; F.look), p (corpse position), items = [{n, id, c, r, u, o, g, x, nm, left}] (empty for
--                         an empty corpse), drops = [{text, color, rank}],
--                         hits = {rule = items} and counts = {session, total} when a rule matched (the client plays the sound)}
--                   (x = the item's Chaos modifiers as one line, item_mods.lua; absent when it has none)
--                   update {k, left = [remaining count per entry]}      decay {k}      msg {text} (a refused click)
--                   beam {k, p, i = [{r, u, o, st, pw, g, t}]}   the items still in the corpse that may beam (only Legendary, Divine, set, unique: O677); i = [] ends it
--                         (to the owner and the party at the kill; the client game_lootbeams draws the pillar)
--
-- onDropLoot (lower index first), the lean loot chain of O869 (server/README.md "Lean loot chain (O869)"): 0 stock loot, 1 Chaos loot
-- layer, 2.5 SNAPSHOT (one action per item, F.decide: "sell" sold now, "hide" / "show" / "explode" held back), 2.6 gold to the bank,
-- 2.7 store pouches (pouches.lua), 3 base autoloot list, 3.5 AUTOLOOT PICKUP ("loot" into the backpack), 4.5 FINISH (held items back
-- into the corpse, loot row, rare-drop lines, rays), 98 loot explosion ("explode" only), 99 empty bag. Every step runs in pcall and
-- returns nothing, so the chain never stops.

if not Chaos then
	dofile("data/scripts/chaos/chaos_constants.lua")
end
if not Chaos.t then
	dofile("data/scripts/chaos/i18n_core.lua")
end
dofile("data/scripts/chaos/lootfilter_core.lua")
dofile("data/scripts/chaos/lootfilter_config.lua")
if not ChaosFx then
	pcall(dofile, "data/lib/chaos_fx.lua") -- effect ids of the loot rays (generated, see README_FX.md)
end
if not ChaosPack27Fx then
	pcall(dofile, "data/lib/chaos_pack27_fx.lua") -- pair 27 trial loot beams (switch off: the rays stay)
end

local F = ChaosLootFilter
local OPCODE = ChaosOpcodes.lootfilter
local ST = Chaos.storage
local HOLD_BAG = 1987 -- bag; holds the items kept back from the base autoloot for the length of one onDropLoot chain

local function cfg()
	return ChaosLootFilterConfig
end

-- state survives /reload scripts
ChaosLootFilterState = ChaosLootFilterState or {kills = {}, byGuid = {}, nextId = 1, tick = 0, event = nil}
local state = ChaosLootFilterState
state.session = state.session or {} -- guid -> rule counters since login (or the last session reset)

-- ---------------------------------------------------------------- settings
local function settingsOf(player)
	local s = F.unpack(player:getStorageValue(ST.lootFilter))
	s.routes = F.unpackRoutes(player:getStorageValue(cfg().routeStorage)) -- O869: the action of every item row
	return s
end
ChaosLootFilter.settingsOf = settingsOf

-- O869 (owner 2026-12-05): the whole rule set is free for everyone. The Rarity Autoloot store unlock
-- (Chaos.storage.shopRarityAutoloot) gates nothing any more; `unlocked` stays in the settings message (always true) for a
-- client that still reads it.
local function unlocked()
	return true
end

-- ---------------------------------------------------------------- rule counters and sounds
local function soundOf(player)
	return F.unpackSound(player:getStorageValue(cfg().soundStorage))
end

local function totalsOf(player)
	local out = {}
	for i, r in ipairs(F.RULES) do
		out[r.key] = math.max(0, player:getStorageValue(cfg().totalStorageBase + i - 1))
	end
	return out
end

local function sessionOf(player)
	local guid = player:getGuid()
	state.session[guid] = state.session[guid] or F.counts(nil)
	return state.session[guid]
end

local function countsOf(player)
	return {session = F.counts(sessionOf(player)), total = F.counts(totalsOf(player))}
end

-- a kill's rule hits into the session and the saved totals; returns the counters
local function addHits(player, hits)
	F.addCounts(sessionOf(player), hits)
	local totals = F.addCounts(totalsOf(player), hits)
	for i, r in ipairs(F.RULES) do
		if (hits[r.key] or 0) > 0 then
			player:setStorageValue(cfg().totalStorageBase + i - 1, totals[r.key])
		end
	end
	return countsOf(player)
end

local function resetCounts(player, scope, rule)
	local plan = F.resetPlan(scope, rule)
	if not plan then
		return false
	end
	local session = sessionOf(player)
	for _, key in ipairs(plan.rules) do
		if plan.session then
			session[key] = 0
		end
		if plan.total then
			for i, r in ipairs(F.RULES) do
				if r.key == key then
					player:setStorageValue(cfg().totalStorageBase + i - 1, 0)
				end
			end
		end
	end
	return true
end

local function sendSettings(player, open)
	local presets = {}
	for _, p in ipairs(F.PRESETS) do
		presets[#presets + 1] = {key = p.key, name = Chaos.t(player, p.name), desc = Chaos.t(player, p.desc)}
	end
	-- example items for the preview row of the window (client ids)
	local function cid(id)
		local it = ItemType(id)
		return it and it:getId() ~= 0 and it:getClientId() or 0
	end
	local samples = {gear = cid(2392), unique = cid(ChaosUniqueItems and ChaosUniqueItems[1] and ChaosUniqueItems[1].id or 2400),
		orb = cid(29856), coin = cid(2152), supply = cid(7618), other = cid(2229)}
	local rules, sounds = {}, {}
	for _, r in ipairs(F.RULES) do
		rules[#rules + 1] = {key = r.key, name = Chaos.t(player, r.name)}
	end
	for i, x in ipairs(F.SOUNDS) do
		sounds[#sounds + 1] = {id = i, key = x.key, name = Chaos.t(player, x.name)}
	end
	Chaos.send(player, OPCODE, "settings", {s = settingsOf(player), unlocked = unlocked(player), presets = presets,
		samples = samples, open = open and true or false, snd = soundOf(player), rules = rules, sounds = sounds,
		counts = countsOf(player)})
end

function F.openWindow(player)
	if player then
		sendSettings(player, true)
	end
end

local function saveSettings(player, s)
	player:setStorageValue(ST.lootFilter, F.pack(s))
	player:setStorageValue(cfg().routeStorage, F.packRoutes(s.routes))
end

-- ---------------------------------------------------------------- item info
local function customAttr(item, key)
	local ok, v = pcall(function() return item:getCustomAttribute(key) end)
	if ok then
		return v
	end
	return nil
end

local orbSet, coinSet, materialSet
local function sets()
	if not orbSet then
		orbSet, coinSet, materialSet = {}, {}, {}
		for _, id in ipairs(cfg().orbIds or {}) do
			orbSet[id] = true
		end
		-- O869: the Orbs Pouch's ids (whetstones, the rune shard) are orbs for the routes too; the Rift Key Pouch's omen items,
		-- the Rift Key and the profession materials are crafting materials (gems are, by ChaosGems.isGem)
		local pc = ChaosPouchesConfig
		for _, id in ipairs(pc and pc.orbIds or {}) do
			orbSet[id] = true
		end
		for _, id in ipairs(pc and pc.omenIds or {}) do
			materialSet[id] = true
		end
		if pc and pc.riftKey and pc.riftKey.itemId then
			materialSet[pc.riftKey.itemId] = true
		end
		local okP, prof = pcall(dofile, "data/scripts/chaos/professions_config.lua")
		for _, m in ipairs(okP and type(prof) == "table" and prof.materials or {}) do
			if m.id then
				materialSet[m.id] = true
			end
		end
		-- O1195: the essences and socket runes, the tree jewels and the vault keys go with the materials
		local okC, craft = pcall(dofile, "data/lib/chaos_craftlayer_config.lua")
		if okC and type(craft) == "table" then
			for i = 0, #craft.essences.families * #craft.essences.tiers - 1 do
				materialSet[craft.firstEssence + i] = true
			end
			for i = 0, #craft.runes.list - 1 do
				materialSet[craft.firstRune + i] = true
			end
		end
		local okJ, jewels = pcall(dofile, "data/scripts/chaos/tree_jewels_config.lua")
		if okJ and type(jewels) == "table" then
			for i = 0, #jewels.kinds * #jewels.grades - 1 do
				materialSet[jewels.firstItem + i] = true
			end
		end
		local okK, vault = pcall(dofile, "data/scripts/chaos/vaultkeys_config.lua")
		for _, k in ipairs(okK and type(vault) == "table" and vault.keys or {}) do
			materialSet[k.id] = true
		end
		local lc = ChaosLootConfig
		for _, e in ipairs(lc and lc.currency and lc.currency.entries or {}) do
			if e.id then
				orbSet[e.id] = true
			end
		end
		for _, id in ipairs(cfg().coinIds or {}) do
			coinSet[id] = true
		end
	end
	return orbSet, coinSet
end

local function hasBit(value, b)
	return math.floor((value or 0) / b) % 2 == 1
end

local GEAR_SLOTS = {1, 2, 8, 64, 128, 256} -- SLOTP_HEAD, NECKLACE, ARMOR, LEGS, FEET, RING

local function categoryOf(itemType, info)
	local orbs, coins = sets()
	if orbs[info.id] or coins[info.id] or info.orb then
		return "currency"
	end
	if info.unique or info.rarity > 0 then
		return "equipment"
	end
	if itemType:isRune() or itemType:getAmmoType() ~= 0 or itemType:isFluidContainer() then
		return "supplies"
	end
	local weapon = itemType:getWeaponType()
	if (weapon ~= 0 and weapon ~= WEAPON_AMMO) or itemType:getArmor() > 0 then
		return "equipment"
	end
	-- a quiver (data/lib/chaos_archery_core.lua) is off-hand equipment
	if ChaosItemMods and ChaosItemMods.kindOfType and ChaosItemMods.kindOfType(itemType) == "quiver" then
		return "equipment"
	end
	local slots = itemType:getSlotPosition()
	for _, b in ipairs(GEAR_SLOTS) do
		if hasBit(slots, b) then
			return "equipment"
		end
	end
	local lname = (info.name or ""):lower()
	for _, w in ipairs(cfg().supplyWords or {}) do
		if lname:find("%f[%a]" .. w .. "s?%f[%A]") then
			return "supplies"
		end
	end
	return "other"
end

local function itemInfo(item)
	local itemType = item:getType()
	local id = item:getId()
	local info = {
		id = id,
		clientId = itemType:getClientId(),
		count = item:getCount(),
		name = item:getName(),
		rarity = F.id(customAttr(item, "rarity")), -- a stored id; an old id (6 .. 15) counts as the rarity it became
		unique = customAttr(item, "chaos_unique") ~= nil
	}
	-- a set piece (O677): the set key of ChaosItemSets (the chaos_set attribute, or an open set's base id), else the attribute alone
	local okSet, setKey = pcall(function()
		if ChaosItemSets and ChaosItemSets.setKeyOf then
			return ChaosItemSets.setKeyOf(item)
		end
		return customAttr(item, "chaos_set")
	end)
	info.set = (okSet and setKey ~= nil and setKey ~= false and setKey ~= "") or nil
	local orbs = sets()
	local lname = (info.name or ""):lower()
	info.orb = orbs[id] or (not info.unique and info.rarity == 0 and itemType:isStackable()
		and (lname:find("%f[%a]orb$") or lname:find("^orb of ")) and true) or false
	info.category = categoryOf(itemType, info)
	-- O869: the route row facts (lootfilter_core.lua F.routeRow): a coin, a crafting material / gem / key
	local _, coins = sets()
	info.gold = coins[id] or nil
	info.material = (not info.orb and (materialSet[id] or (ChaosGems and ChaosGems.isGem and ChaosGems.isGem(id)))) and true or nil
	-- O749: a card (cards_core.lua) always flies (loot_explosion_config.lua alwaysExplode); it glows, beams in the Legendary colour and
	-- plays the power sound, as a legendary power does
	if ChaosCardsCore and ChaosCardsCore.isCard and ChaosCardsCore.isCard(id) then
		info.card = true
		info.power = true
	end
	-- item level and every modifier with its tier ("Item Level 57; Sword +2 (T3); Fire +3% (T5)",
	-- data/lib/chaos_crafting.lua), shown in the tooltip; the best tier feeds the filter's tier rule
	if ChaosCrafting and info.category == "equipment" then
		local ok, text, best, level = pcall(function()
			local C = ChaosCrafting
			local parts, top = {}, 0
			local lv = C.levelOf(item)
			if lv > 0 then
				parts[1] = "Item Level " .. lv
			end
			local power = false
			for _, m in ipairs(C.readMods(item)) do
				parts[#parts + 1] = C.modTierText(m)
				if not info.unique and m.tier > top then
					top = m.tier
				end
				power = power or m.power
			end
			info.power = power and not info.unique or nil -- a legendary power always glows
			return table.concat(parts, "; "), top, lv
		end)
		info.mods = ok and text ~= "" and text or nil
		info.bestTier = ok and best or 0
		info.level = ok and level or 0
		-- sockets and gems ("Sockets 1/2: Flawless Ruby (Fire Damage +9%), empty", data/lib/chaos_gems.lua)
		local okG, gems = pcall(function() return ChaosGems and ChaosGems.summary(item) or "" end)
		if okG and gems ~= "" then
			info.mods = info.mods and (info.mods .. "; " .. gems) or gems
		end
	end
	return info
end
ChaosLootFilter.itemInfo = itemInfo

local function wire(info, extra)
	local t = {id = info.clientId, c = info.count, r = info.rarity, u = info.unique and 1 or 0, o = info.orb and 1 or 0,
		g = info.category, x = info.mods, t = (info.bestTier or 0) > 0 and info.bestTier or nil,
		il = (info.level or 0) > 0 and info.level or nil,
		-- O869: the route row facts the client's mirror needs (game_lootfilter LootFilterLogic.routeRow)
		m = info.material and 1 or nil, gd = info.gold and 1 or nil, st = info.set and 1 or nil, cd = info.card and 1 or nil}
	for k, v in pairs(extra or {}) do
		t[k] = v
	end
	return t
end

-- ---------------------------------------------------------------- corpse helpers
local function autolootSet(player)
	local limit = player:isPremium() and Chaos.autoloot.premiumLimit or Chaos.autoloot.freeLimit
	if ChaosPact and ChaosPact.limit then
		limit = ChaosPact.limit(player, "lootRules") -- Chaos Pact loot rules (pact.lua)
	end
	local set = {}
	for i = 1, limit do
		local id = player:getStorageValue(ST.autolootBase + i)
		if id and id > 0 then
			set[id] = true
		end
	end
	return set
end

-- into the backpack (and the bags inside it, breadth first) with capacity checks. Never into an equipment slot:
-- the engine's own "anywhere" would put a looted armor on an empty armor slot and equip its stats.
local function intoBags(player, item)
	local bp = player:getSlotItem(CONST_SLOT_BACKPACK)
	if bp and bp:isContainer() then
		local queue, i = {bp}, 1
		while i <= #queue and i <= 30 do
			local c = queue[i]
			i = i + 1
			if item:moveTo(c, 0) then
				return true
			end
			for _, sub in ipairs(c:getItems()) do
				if sub:isContainer() then
					queue[#queue + 1] = sub
				end
			end
		end
	end
	return false
end

local function canLoot(player, corpse)
	local owner = corpse:getCorpseOwner()
	if owner == 0 or owner == player:getId() then
		return true
	end
	local party = player:getParty()
	if not party then
		return false
	end
	local leader = party:getLeader()
	if leader and leader:getId() == owner then
		return true
	end
	for _, member in ipairs(party:getMembers() or {}) do
		if member:getId() == owner then
			return true
		end
	end
	return false
end

ChaosLootFilter.canLoot = canLoot -- also the ground labels' rule for showing what a corpse holds (groundloot.lua)

local function findBag(kill)
	local tile = Tile(kill.pos)
	if not tile then
		return nil
	end
	for _, item in ipairs(tile:getItems() or {}) do
		if item:isContainer() and tonumber(customAttr(item, cfg().corpseAttribute)) == kill.id then
			return item
		end
	end
	return nil
end

-- The loot of an exploded kill (O669, loot_explosion.lua): what is still in the bag and the loose items of the kill on their
-- tiles (they carry the kill id in `lf_loot`), as an object that answers like a corpse: getItems, getCorpseOwner. Nil when
-- nothing of the kill is left anywhere.
local function groundOf(kill)
	local bag = findBag(kill)
	local items = {}
	if bag then
		for _, item in ipairs(bag:getItems()) do
			items[#items + 1] = item
		end
	end
	for _, p in ipairs(kill.tiles or {}) do
		local tile = Tile(Position(p.x, p.y, p.z))
		for _, item in ipairs(tile and tile:getItems() or {}) do
			if tonumber(customAttr(item, "lf_loot")) == kill.id then
				items[#items + 1] = item
			end
		end
	end
	if #items == 0 and not bag then
		return nil
	end
	return {
		ground = true,
		getItems = function() return items end,
		getCorpseOwner = function() return kill.ownerId end,
	}
end

local function findCorpse(kill)
	if kill.exploded then
		return groundOf(kill)
	end
	return findBag(kill)
end

local function presentOf(corpse)
	local present = {}
	for _, item in ipairs(corpse:getItems()) do
		local sig = F.signature(itemInfo(item))
		present[sig] = (present[sig] or 0) + item:getCount()
	end
	return present
end

local function sameList(a, b)
	if #a ~= #b then
		return false
	end
	for i = 1, #a do
		if a[i] ~= b[i] then
			return false
		end
	end
	return true
end

-- ---------------------------------------------------------------- loot beams (client game_lootbeams)
-- beam {k, p = [x, y, z], i = [{r, u, o, st, pw, g, t}]}: the items still in the corpse that may beam (only Legendary, Divine, set, unique: O677) (F.beamItems); the
-- client draws the pillar of the best one its loot filter makes glow. i = [] ends the beam (looted, decayed, dropped
-- from the history). Sent to the owner and the party members at the kill (the players allowed to loot it).
local function beamViewerIds(owner)
	local ids, seen = {owner:getId()}, {[owner:getId()] = true}
	local party = owner:getParty()
	if party then
		local members = {party:getLeader()}
		for _, p in ipairs(party:getMembers() or {}) do
			members[#members + 1] = p
		end
		for _, p in ipairs(members) do
			if p and not seen[p:getId()] then
				seen[p:getId()] = true
				ids[#ids + 1] = p:getId()
			end
		end
	end
	return ids
end

local function sendBeamData(kill, items)
	local data = {k = kill.id, p = {kill.pos.x, kill.pos.y, kill.pos.z}, i = items}
	for _, id in ipairs(kill.beamTo or {}) do
		local p = Player(id)
		if p then
			Chaos.send(p, OPCODE, "beam", data)
		end
	end
end

local function sendBeam(kill)
	local c = cfg()
	if not c.beams or kill.exploded then
		return -- an exploded kill's items beam where they lie: the client draws those from the ground rows (O669)
	end
	local list = F.beamItems(kill.entries, kill.left, c)
	local sig = table.concat(list, ",")
	if sig == (kill.beamSig or "") then
		return -- nothing that may beam left or arrived: the client already draws the right one
	end
	kill.beamSig = sig
	if not kill.beamTo then
		local owner = Player(kill.ownerId)
		if not owner or #list == 0 then
			return
		end
		kill.beamTo = beamViewerIds(owner)
	end
	local items = {}
	for _, i in ipairs(list) do
		local info = kill.entries[i].info
		items[#items + 1] = {r = info.rarity, u = info.unique and 1 or 0, o = info.orb and 1 or 0, st = info.set and 1 or nil,
			pw = info.power and 1 or nil, g = info.category, t = (info.bestTier or 0) > 0 and info.bestTier or nil}
	end
	sendBeamData(kill, items)
	if #items == 0 then
		kill.beamTo = nil
	end
end

local function beamOff(kill)
	if kill.beamTo then
		sendBeamData(kill, {})
		kill.beamTo, kill.beamSig = nil, ""
	end
end

local function stopTracking(kill)
	beamOff(kill)
	state.kills[kill.id] = nil
	local list = state.byGuid[kill.guid]
	if list then
		for i, id in ipairs(list) do
			if id == kill.id then
				table.remove(list, i)
				break
			end
		end
	end
end

-- Re-reads the corpse; sends "update" when something left it and "decay" when the corpse is gone.
local function refresh(kill)
	local player = Player(kill.ownerId)
	local corpse = findCorpse(kill)
	if not corpse then
		stopTracking(kill)
		if player then
			Chaos.send(player, OPCODE, "decay", {k = kill.id})
		end
		return nil
	end
	-- nothing taken or changed since the last check: skip the itemInfo of every item (F.fingerprint)
	local list = {}
	for i, item in ipairs(corpse:getItems()) do
		list[i] = {item:getId(), item:getCount()}
	end
	local fp = F.fingerprint(list)
	if fp == kill.fp then
		return corpse
	end
	kill.fp = fp
	local left = F.reconcile(kill.entries, presentOf(corpse))
	if not sameList(left, kill.left) then
		kill.left = left
		if player then
			Chaos.send(player, OPCODE, "update", {k = kill.id, left = left})
		end
		sendBeam(kill)
	end
	local any = false
	for _, n in ipairs(left) do
		if n > 0 then
			any = true
			break
		end
	end
	if not any then
		stopTracking(kill) -- nothing left to grey later
	end
	return corpse
end

-- ---------------------------------------------------------------- rays + decay timer
local function rayViewers(kill, owner)
	local list = {owner}
	if cfg().rayVisibleTo == "all" then
		return nil
	end
	local party = owner:getParty()
	if party then
		local seen = {[owner:getId()] = true}
		local leader = party:getLeader()
		for _, p in ipairs({leader}) do
			if p and not seen[p:getId()] then
				seen[p:getId()] = true
				list[#list + 1] = p
			end
		end
		for _, p in ipairs(party:getMembers() or {}) do
			if not seen[p:getId()] then
				seen[p:getId()] = true
				list[#list + 1] = p
			end
		end
	end
	return list
end

local function emitRay(kill, owner)
	local effect, best = nil, -1 -- one beam per corpse: a unique wins, else the highest rarity still inside
	for i, e in ipairs(kill.entries) do
		if e.ray and (kill.left[i] or 0) > 0 then
			local rank = e.info.unique and 100 or e.info.rarity
			if rank > best then
				effect, best = e.ray, rank
			end
		end
	end
	if not effect then
		kill.rayUntil = nil
		return
	end
	local id = ChaosFx and ChaosFx[effect]
	local pos = Position(kill.pos.x, kill.pos.y, kill.pos.z)
	-- pair 27 trial (data/lib/chaos_pack27_fx.lua, switch off): the pack beam of this rarity, sent at its offset tile
	local beam = ChaosPack27Fx and ChaosPack27Fx.ray and ChaosPack27Fx.ray(effect)
	if beam then
		id = beam.id
		pos = Position(kill.pos.x + beam.dx, kill.pos.y + beam.dy, kill.pos.z)
	end
	if not id then
		return
	end
	local viewers = rayViewers(kill, owner)
	if not viewers then
		pos:sendMagicEffect(id)
		return
	end
	for _, p in ipairs(viewers) do
		local pp = p:getPosition()
		if pp.z == pos.z and math.abs(pp.x - pos.x) <= 9 and math.abs(pp.y - pos.y) <= 7 then
			pos:sendMagicEffect(id, p)
		end
	end
end

local sweep
local function ensureTimer()
	if not state.event then
		state.event = addEvent(sweep, cfg().sweepMs)
	end
end

sweep = function()
	state.event = nil
	state.tick = state.tick + 1
	local now = os.time()
	local every = cfg().decayCheckEvery
	local ids = {}
	for id in pairs(state.kills) do
		ids[#ids + 1] = id
	end
	for _, id in ipairs(ids) do
		local kill = state.kills[id]
		if kill then
			local owner = Player(kill.ownerId)
			if not owner then
				stopTracking(kill)
			else
				local rays = kill.rayUntil and now <= kill.rayUntil
				if F.decayDue(id, state.tick, every, rays) then
					local ok, err = pcall(refresh, kill)
					if not ok then
						print("[Chaos lootfilter] refresh failed: " .. tostring(err))
						stopTracking(kill)
					elseif rays and state.kills[id] then
						emitRay(kill, owner)
					end
				end
			end
		end
	end
	if next(state.kills) then
		ensureTimer()
	end
end

-- ---------------------------------------------------------------- onDropLoot steps
local current -- the drop in progress (one onDropLoot chain; all steps run in the same dispatcher task)

-- tier shader names by id (data/XML/shaders.xml, read once; the engine's Lua has no lookup by id)
local shaderNames
local function shaders()
	if not shaderNames then
		shaderNames = {}
		local f = io.open("data/XML/shaders.xml", "r")
		if f then
			shaderNames = F.parseShaders(f:read("*a"))
			f:close()
		end
	end
	return shaderNames
end

-- the monster's look as it died (rift looks, tier shaders), else its type's
local function lookOf(monster)
	local ok, look = pcall(function()
		local mt = monster:getType()
		return F.look(monster:getOutfit(), shaders(), mt and mt:getOutfit() or nil)
	end)
	return ok and look or nil
end

-- O869 (the lean loot chain): the facts F.decide needs for one corpse, read once per step. claim (O1214) = ChaosPouches.claimCtx,
-- only at the steps before the Loot Bag collects; what is still there later was not taken and keeps the filter's action
local function decisionCtx(owner, corpse, claim)
	local LX, AS = ChaosLootExplosion, ChaosAutoSell
	return {
		claim = claim,
		explodes = LX ~= nil and LX.explodesFor ~= nil and LX.explodesFor(corpse) == true,
		lootList = autolootSet(owner),
		sellList = (AS and AS.listSet) and AS.listSet(owner) or {},
	}
end

-- the one action of an item of this corpse (lootfilter_core.lua F.decide): "hide" | "show" | "loot" | "explode" | "sell". An item
-- the explosion's own rule names (loot_explosion_config.lua alwaysExplode) explodes wherever the explosion runs; a "sell" that no
-- NPC takes (or a locked, named, store-bound or protected item) is looted instead. O1214: an item that must fly or is only shown is
-- looted when the player's saved Loot Bag rules take it; a row set to Hide, Explode or Sell keeps its action.
local function decideItem(item, info, s, c, corpse)
	local LX = ChaosLootExplosion
	local function claimed()
		return c.claim ~= nil and ChaosPouches ~= nil and ChaosPouches.claims ~= nil and ChaosPouches.claims(item, c.claim)
	end
	if LX ~= nil and LX.mustExplodeItem ~= nil and LX.mustExplodeItem(item, corpse) then
		return claimed() and "loot" or "explode"
	end
	local a = F.decide(info, s.routes, {onLootList = c.lootList[info.id] == true, onSellList = c.sellList[info.id] == true,
		explodes = c.explodes})
	if a == "sell" then
		local AS = ChaosAutoSell
		if not (AS and AS.sellable and AS.sellable(item)) then
			return "loot"
		end
	elseif a == "show" and claimed() then
		return "loot"
	end
	return a
end
F.decideItem = decideItem

-- loot_explosion.lua asks it for every item left in a loot bag at 98: does the owner's filter send it to the ground?
function F.flies(item, corpse)
	local owner = Player(corpse:getCorpseOwner())
	if not owner then
		return true -- nobody owns it: the explosion does not run anyway
	end
	return decideItem(item, itemInfo(item), settingsOf(owner), decisionCtx(owner, corpse), corpse) == "explode"
end

-- pouches.lua (2.7) asks it before moving any corpse item: only items whose loot filter decision is "loot" may be
-- autolooted into a pouch, even if the hold bag step could not move the item out of the corpse.
function F.allowsAutoLoot(owner, item, corpse, claim)
	if not owner or not item or not corpse then
		return true
	end
	return decideItem(item, itemInfo(item), settingsOf(owner), decisionCtx(owner, corpse, claim), corpse) == "loot"
end

-- 2.5: one action per item. "sell" is sold now (the gold to the bank: autosell.lua A.sellItems); "hide", "show" and "explode" are
-- held back from every auto step of the chain (the pouches 2.7, the base autoloot list 3, the autoloot pickup 3.5) and put back at
-- 4.5; "loot" stays for the auto steps. What nobody takes stays in the bag (the fallback); "explode" flies at 98.
local function snapshot(monster, corpse)
	current = nil
	if not corpse:getType():isContainer() then
		return
	end
	local owner = Player(corpse:getCorpseOwner())
	if not owner then
		return
	end
	local s = settingsOf(owner)
	local c = decisionCtx(owner, corpse, ChaosPouches and ChaosPouches.claimCtx and ChaosPouches.claimCtx(owner) or nil)
	local entries, keep, sell = {}, {}, {}
	for _, item in ipairs(corpse:getItems()) do
		local info = itemInfo(item)
		entries[#entries + 1] = info
		local a = decideItem(item, info, s, c, corpse)
		if a == "sell" then
			sell[#sell + 1] = item
		elseif a ~= "loot" then
			keep[#keep + 1] = item
		end
	end
	if #sell > 0 and ChaosAutoSell and ChaosAutoSell.sellItems then
		ChaosAutoSell.sellItems(owner, sell) -- an item that did not sell stays: the pickup (3.5) loots it
	end
	local pos = corpse:getPosition()
	current = {ownerId = owner:getId(), pos = {x = pos.x, y = pos.y, z = pos.z}, corpseId = corpse:getId(),
		monster = monster:getName(), look = lookOf(monster), entries = entries, s = s}
	if #keep > 0 then
		-- the bag lies on the corpse tile for the rest of this chain only; if a later callback raised an error the
		-- items would stay in that bag on the ground instead of vanishing
		-- one more bag when one is full (a bag holds 8 items)
		current.bags = {}
		local bag
		for _, item in ipairs(keep) do
			if not bag or bag:getSize() >= bag:getCapacity() then
				bag = Game.createItem(HOLD_BAG, 1, pos)
				if not bag then
					break
				end
				current.bags[#current.bags + 1] = bag
			end
			item:moveTo(bag, FLAG_NOLIMIT or 1)
		end
	end
end

-- 3.5: the autoloot. Every "loot" item the pouches (2.7) and the base autoloot list (3) left goes into the backpack; no room or
-- capacity: it stays in the bag (the fallback, nothing is lost)
local function pickup(monster, corpse)
	if not current then
		return
	end
	local owner = Player(current.ownerId)
	if not owner then
		return
	end
	local c = decisionCtx(owner, corpse)
	local taken, failed = {}, 0
	for _, item in ipairs(corpse:getItems()) do
		local info = itemInfo(item)
		if decideItem(item, info, current.s, c, corpse) == "loot" then
			local gear = info.category == "equipment"
			local label = F.label(info)
			-- rolled now: the engine's rarity pass only reaches items still in the corpse (loot.lua finalizeRarity)
			if gear and ChaosLoot and ChaosLoot.finalizeRarity then
				item = ChaosLoot.finalizeRarity(item)
			end
			if intoBags(owner, item) then
				if gear then
					taken[#taken + 1] = label -- the gear is named; potions and materials would fill the chat every kill
				end
			else
				failed = failed + 1
			end
		end
	end
	if #taken > 0 then
		owner:sendTextMessage(MESSAGE_INFO_DESCR, Chaos.t(owner, "Autoloot: %s.", table.concat(taken, ", ")))
	end
	if failed > 0 then
		owner:sendTextMessage(MESSAGE_INFO_DESCR, Chaos.t(owner, "Autoloot: no room or capacity, left in the loot bag."))
	end
end

local function finish(monster, corpse)
	local drop = current
	current = nil
	if not drop then
		return
	end
	for _, bag in ipairs(drop.bags or {}) do
		for _, item in ipairs(bag:getItems()) do
			item:moveTo(corpse, FLAG_NOLIMIT or 1)
		end
		bag:remove()
	end
	local owner = Player(drop.ownerId)
	if not owner then
		return
	end
	local c = cfg()
	local id = state.nextId
	state.nextId = id + 1
	if #drop.entries == 0 then
		-- an empty corpse: a row with the monster only, nothing to track
		Chaos.send(owner, OPCODE, "kill", {k = id, m = drop.monster, look = drop.look, p = drop.pos, items = {}, drops = {}})
		return
	end
	corpse:setCustomAttribute(c.corpseAttribute, id)

	local kill = {id = id, guid = owner:getGuid(), ownerId = drop.ownerId, pos = drop.pos, entries = {}, left = {}}
	local rows, drops = {}, {}
	local hasRay = false
	for i, info in ipairs(drop.entries) do
		local ray = F.rayEffect(info, c)
		hasRay = hasRay or ray ~= nil
		kill.entries[i] = {sig = F.signature(info), count = info.count, info = info, ray = ray}
		local line = F.dropLine(info, drop.s, Chaos.lang(owner))
		if line then
			drops[#drops + 1] = {text = line, color = F.color(info) or "#ffffff", rank = info.unique and 100 or info.rarity}
		end
	end
	kill.left = F.reconcile(kill.entries, presentOf(corpse))
	for i, e in ipairs(kill.entries) do
		rows[i] = wire(e.info, {n = i, nm = e.info.name, left = kill.left[i]})
	end

	state.kills[id] = kill
	local list = state.byGuid[kill.guid] or {}
	state.byGuid[kill.guid] = list
	list[#list + 1] = id
	while #list > c.historySize do
		local old = state.kills[table.remove(list, 1)]
		if old then
			beamOff(old)
			state.kills[old.id] = nil
		end
	end
	if hasRay and c.rayEffects then
		kill.rayUntil = os.time() + c.rayDurationS
		emitRay(kill, owner)
	end
	sendBeam(kill)
	-- the rule counters (everything the kill dropped, also what the autoloot already took)
	local hits = F.countHits(drop.entries, drop.s)
	local counts = next(hits) and addHits(owner, hits) or nil
	Chaos.send(owner, OPCODE, "kill", {k = id, m = drop.monster, look = drop.look, p = drop.pos, items = rows, drops = drops,
		hits = counts and hits or nil, counts = counts})
	ensureTimer()
end

local function step(name, fn, index)
	local cb = EventCallback
	cb.onDropLoot = function(self, corpse)
		local ok, err = pcall(fn, self, corpse)
		if not ok then
			print("[Chaos lootfilter] " .. name .. " failed: " .. tostring(err))
		end
	end
	cb:register(index)
end

-- ---------------------------------------------------------------- the hint of the first corpse with loot left (O1309)
F.HINT = "Some loot stayed on the corpse. Open it to take it, or choose what to pick up in Hunt > Loot > Loot Filter."

local function isBoss(creature)
	local ok, v = pcall(function()
		local mt = creature:getType()
		return mt:isBoss() or (mt.isRewardBoss ~= nil and mt:isRewardBoss())
	end)
	return ok and v == true
end

local function bossNear(pos, range)
	for _, c in ipairs(Game.getSpectators(pos, false, false, range.x, range.x, range.y, range.y) or {}) do
		if c:isMonster() and isBoss(c) then
			return true
		end
	end
	return false
end

-- an item the owner can take out of this corpse now: it can be picked up, it does not fly to the ground, and it is not too heavy
local function canTake(owner, item, s, c, corpse)
	return item:getType():isPickupable() and item:getWeight() <= owner:getFreeCapacity()
		and decideItem(item, itemInfo(item), s, c, corpse) ~= "explode"
end

-- once a character. The mark is read first and nothing else once it is there
local function hint(monster, corpse)
	local h = cfg().hint
	if not (h and h.enabled) then
		return
	end
	local owner = Player(corpse:getCorpseOwner())
	if not owner or owner:getStorageValue(h.storage) > 0 or not corpse:getType():isContainer() then
		return
	end
	if owner:getStorageValue(ST.lootFilter) >= 0 or owner:getStorageValue(cfg().routeStorage) >= 0 then
		owner:setStorageValue(h.storage, 2) -- it found the filter by itself
		return
	end
	local s, c, left = settingsOf(owner), decisionCtx(owner, corpse), false
	for _, item in ipairs(corpse:getItems()) do
		if canTake(owner, item, s, c, corpse) then
			left = true
			break
		end
	end
	local pos = corpse:getPosition()
	if not left or isBoss(monster) or Chaos.inAnyInstance(owner) or Chaos.instanceAt(pos) or bossNear(pos, h.bossRange) then
		return
	end
	owner:setStorageValue(h.storage, 1) -- before the message: an error in it never makes it come again
	local text = Chaos.t(owner, F.HINT)
	owner:sendTextMessage(MESSAGE_INFO_DESCR, text)
	if ChaosNotify and ChaosNotify.send then
		ChaosNotify.send(owner, nil, text, "loothint")
	end
end

step("snapshot", snapshot, cfg().snapshotIndex)
step("pickup", pickup, cfg().pickupIndex)
step("finish", finish, cfg().finishIndex)
if cfg().hint then
	step("hint", hint, cfg().hint.index)
end

-- items taken out of (or put into) a tracked corpse by hand, by another script or by another party member
local moved = EventCallback
moved.onItemMoved = function(player, item, count, fromPosition, toPosition, fromCylinder, toCylinder)
	-- a loose item of an exploded kill picked up by hand (its kill id is still on it unless it was released first)
	local lootKill = item and tonumber(customAttr(item, "lf_loot"))
	if lootKill and state.kills[lootKill] then
		pcall(refresh, state.kills[lootKill])
	end
	for _, cyl in ipairs({fromCylinder, toCylinder}) do
		if cyl and cyl.isContainer and cyl:isContainer() then
			local id = tonumber(customAttr(cyl, cfg().corpseAttribute))
			local kill = id and state.kills[id]
			if kill then
				pcall(refresh, kill)
			end
		end
	end
end
moved:register(11)

-- O669 (loot_explosion.lua): the kill id of a bag, the explosion of a kill's loot onto the tiles around it, a re-read of a kill
-- after something of it was taken by script, the backpack placement
function F.killOf(corpse)
	return tonumber(customAttr(corpse, cfg().corpseAttribute))
end

function F.onExploded(id, origin, tiles)
	local kill = state.kills[id]
	if not kill then
		return
	end
	local seen, list = {}, {}
	local function add(p)
		local k = p.x .. "," .. p.y .. "," .. p.z
		if not seen[k] then
			seen[k] = true
			list[#list + 1] = {x = p.x, y = p.y, z = p.z}
		end
	end
	add(origin)
	for _, p in ipairs(tiles) do
		add(p)
	end
	kill.exploded, kill.tiles, kill.fp = true, list, nil
	beamOff(kill)
end

function F.touchKill(id)
	local kill = state.kills[id]
	if kill then
		refresh(kill)
	end
end

F.intoBags = intoBags

-- ---------------------------------------------------------------- click to loot
local function reply(player, text)
	text = Chaos.tx(player, text)
	player:sendCancelMessage(text)
	Chaos.send(player, OPCODE, "msg", {text = text}) -- shown by the client next to the loot channel
end

local function take(player, data)
	local c = cfg()
	local kill = state.kills[Chaos.toInt(data.k, 1) or 0]
	if not kill or kill.guid ~= player:getGuid() then
		Chaos.send(player, OPCODE, "decay", {k = Chaos.toInt(data.k) or 0}) -- echoed: never inf
		return reply(player, "That loot is gone.")
	end
	local n = Chaos.toInt(data.n, 1, #kill.entries)
	local entry = n and kill.entries[n]
	if not entry or Chaos.toInt(data.id, 1) ~= entry.info.clientId then
		return reply(player, "That item is not in this corpse.")
	end
	local corpse = refresh(kill)
	if not corpse then
		return reply(player, "The corpse is gone.")
	end
	if not canLoot(player, corpse) then
		return reply(player, "You are not the owner.")
	end
	-- in clear sight, like groundloot.lua: no looting through a wall
	local me = player:getPosition()
	local okSight, sight = pcall(function() return me:isSightClear(Position(kill.pos.x, kill.pos.y, kill.pos.z), true) end)
	if not F.inReach(me, kill.pos, c.reach, okSight and sight == true) then
		return reply(player, "The corpse is too far away.")
	end
	local left = kill.left[n] or 0
	if left <= 0 then
		return reply(player, "Already looted.")
	end
	local item
	for _, it in ipairs(corpse:getItems()) do
		if F.signature(itemInfo(it)) == entry.sig then
			item = it
			break
		end
	end
	if not item then
		refresh(kill)
		return reply(player, "Already looted.")
	end
	local want = data.one and 1 or math.min(left, item:getCount())
	local moving = item
	if item:getType():isStackable() and want < item:getCount() then
		moving = item:split(want)
		if not moving then
			return reply(player, "Sorry, not possible.")
		end
	end
	-- a loose item of an exploded kill (O669) leaves its ground attributes before the move (it stacks with its like), and gets
	-- them back when it does not fit
	local LE = ChaosLootExplosion
	local raw, lootKill
	if corpse.ground and LE and LE.release then
		raw, lootKill = customAttr(moving, LE.ATTR), customAttr(moving, LE.KILL_ATTR)
		LE.release(moving)
	end
	-- a carried store pouch that collects this kind of item first (pouches.lua), else the backpack
	local ok = (ChaosPouches and ChaosPouches.stow and ChaosPouches.stow(player, moving)) or intoBags(player, moving)
	if not ok then
		if raw ~= nil then
			moving:setCustomAttribute(LE.ATTR, raw)
			if lootKill ~= nil then
				moving:setCustomAttribute(LE.KILL_ATTR, lootKill)
			end
		end
		if moving ~= item then
			if corpse.ground then
				moving:moveTo(item:getPosition()) -- the split part goes back onto its stack
			else
				moving:moveTo(corpse) -- the split part goes back onto its stack
			end
		end
		reply(player, "You do not have enough capacity or room.")
	end
	refresh(kill)
	if state.kills[kill.id] then
		ensureTimer()
	end
end

-- ---------------------------------------------------------------- peek (container highlight data)
local MAX_PEEK = 250

local function peek(player, data)
	local cid = Chaos.toInt(data.cid, 0, 255)
	local container = cid and player:getContainerById(cid)
	if not container then
		return
	end
	local isCorpse = container:getCorpseOwner() ~= 0 or container:getType():isCorpse()
	local rows = {}
	for i, item in ipairs(container:getItems()) do
		if i > MAX_PEEK then
			break
		end
		rows[#rows + 1] = wire(itemInfo(item), {i = i - 1})
	end
	Chaos.send(player, OPCODE, "peek", {cid = cid, corpse = isCorpse, items = rows})
end

-- ---------------------------------------------------------------- events
local LoginEvent = CreatureEvent("ChaosLootFilterLogin")
function LoginEvent.onLogin(player)
	state.session[player:getGuid()] = nil -- a new session of the rule counters
	player:registerEvent("ChaosLootFilterExtended")
	player:registerEvent("ChaosLootFilterLogout")
	addEvent(function(cid)
		local p = Player(cid)
		if p then
			sendSettings(p, false)
		end
	end, 1500, player:getId())
	return true
end
LoginEvent:type("login")
LoginEvent:register()

local LogoutEvent = CreatureEvent("ChaosLootFilterLogout")
function LogoutEvent.onLogout(player)
	local guid = player:getGuid()
	for _, id in ipairs(state.byGuid[guid] or {}) do
		local kill = state.kills[id]
		if kill then
			pcall(beamOff, kill) -- the party members' beams of these corpses end too
		end
		state.kills[id] = nil
	end
	state.byGuid[guid] = nil
	state.session[guid] = nil
	return true
end
LogoutEvent:type("logout")
LogoutEvent:register()

local ExtendedEvent = CreatureEvent("ChaosLootFilterExtended")
function ExtendedEvent.onExtendedOpcode(player, opcode, buffer)
	if opcode ~= OPCODE then
		return
	end
	local msg = Chaos.decode(buffer)
	if not msg then
		return
	end
	local data = type(msg.data) == "table" and msg.data or {}
	local ok, err = pcall(function()
		if msg.action == "open" then
			sendSettings(player, true)
		elseif msg.action == "sync" then
			sendSettings(player, false)
		elseif msg.action == "set" then
			saveSettings(player, F.sanitize(data.s or data))
			sendSettings(player, false)
		elseif msg.action == "preset" then
			local s = F.applyPreset(data.name)
			if s then
				local old = settingsOf(player)
				s.icons, s.notify = old.icons, old.notify -- presets change the rules, not the display options
				saveSettings(player, s)
			end
			sendSettings(player, false)
		elseif msg.action == "export" then
			-- O869: the filter as a short code (display rules + routes), to paste in a chat or a guide
			Chaos.send(player, OPCODE, "code", {code = F.encodeCode(settingsOf(player))})
		elseif msg.action == "import" then
			if ChaosRateLimit and not ChaosRateLimit.allow(player, "lootfilter.import", 500) then
				return
			end
			local s, why = F.decodeCode(type(data.code) == "string" and data.code:sub(1, 200) or nil)
			if not s then
				reply(player, why)
			else
				local old = settingsOf(player)
				s.icons, s.notify = old.icons, old.notify -- a code changes the rules, not the display options
				saveSettings(player, s)
				reply(player, "Loot filter code imported.")
			end
			sendSettings(player, false)
		elseif msg.action == "sound" then
			player:setStorageValue(cfg().soundStorage, F.packSound(data.s or data))
			sendSettings(player, false)
		elseif msg.action == "reset" then
			if resetCounts(player, data.scope, data.rule) then
				Chaos.send(player, OPCODE, "counts", countsOf(player))
			end
		elseif msg.action == "peek" then
			peek(player, data)
		elseif msg.action == "take" then
			take(player, data)
		end
	end)
	if not ok then
		print("[Chaos lootfilter] opcode failed: " .. tostring(err))
	end
end
ExtendedEvent:type("extendedopcode")
ExtendedEvent:register()

