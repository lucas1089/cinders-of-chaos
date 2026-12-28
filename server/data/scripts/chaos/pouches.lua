-- Store pouches (README "Store pouches"): five containers sold in the store, each collecting its own kind of loot from
-- the corpses the character owns while the character carries it (in the backpack or a bag inside it).
--   Loot Bag      the loot its rules pick (default: the items on the autoloot list, gold, uniques); settings window
--                   (client game_pouches, extended opcode ChaosOpcodes.pouches)
--   Orbs Pouch      orbs, whetstones, rune shards and gems (no gems while a Gem Pouch is carried)
--   Gem Pouch       gems only
--   Rune Bag        support runes and magic runes (not rune shards); runes may be moved in by hand, nothing else
--   Rift Key Pouch  Rift Keys (with their tier and modifiers), Omen Keys and omen fragments
-- Rules: pouches_core.lua (tested by server/tests/pouches_test.lua). Tunables and item ids: pouches_config.lua; the
-- items are installed by server/tools/install_pouches.py.
--
-- onDropLoot (lower index first): 0 stock loot, 1 Chaos loot layer, 1.5 Echoing Spoils, 2 auto seller + rift key drop
-- + paragon gold, 2.4 hunt / achievements read, 2.45 pet fetch, 2.5 loot filter snapshot, 2.7 POUCHES, 3 base autoloot,
-- 3.5 Rarity Autoloot pickup, 4.5 loot filter finish. Priority (pouches_core.lua plan): gems go to the Gem Pouch, else orbs, rune shards and gems go
-- to the Orbs Pouch, Rift Keys and omen items to the Rift Key Pouch, always before the Loot Bag. A full (or too
-- heavy) specialist pouch passes the item to the Loot Bag only with its "overflow" rule (default on), then to the
-- backpack, else it stays in the corpse. The same order holds for click-to-loot in the loot channel (PO.stow). Orbs
-- and keys are never auto-sold (autosell.lua asks ChaosPouches.neverSell).
--
-- Store-bound: one of each kind per character (the store refuses a second while one is in the inventory, the inbox
-- or a depot); only the owner's pouch collects (custom attribute chaos_pouch_owner). Every pouch has the custom
-- attributes chaos_storebound = 1 and chaos_locked = cfg.bindLock (2: the item lock, engine patch 0009: NPCs do not
-- buy it, trash refuses it, the stock market does not list it; not 1, which the client draws grey; PO.rebind). The trade window refuses it (onTradeRequest / onTradeAccept), and
-- Player:onMoveItem (hook written by install_pouches.py) keeps it, and any container holding it, in the character's
-- inventory or depot: no ground, no mailbox, no house, no other player's container. Player market: ChaosPouches.isPouch.
-- Death: death_keep.lua (hook in the base droploot.lua) takes the pouch out of a dropping backpack before it drops (its
-- contents drop with the backpack) and parks it in the inbox, back in the backpack at the next login; this works with
-- no corpse too (a death on water). The corpse search below is the fallback for a server without that hook.
-- The retired Bottomless Loot Pouch unlock (storage 7100100): its owners get a Loot Bag for free once, at login.

if not ChaosRarity then
	dofile("data/lib/chaos_rarity.lua")
end

if not Chaos then
	dofile("data/scripts/chaos/chaos_constants.lua")
end
if not Chaos.t then
	dofile("data/scripts/chaos/i18n_core.lua")
end
dofile("data/scripts/chaos/pouches_core.lua")
dofile("data/scripts/chaos/pouches_config.lua")

ChaosPouches = ChaosPouches or {}
local PO = ChaosPouches
local P = ChaosPouchesCore
local OPCODE = ChaosOpcodes.pouches
local NOERR = RETURNVALUE_NOERROR or 0
local NOTPOSSIBLE = RETURNVALUE_NOTPOSSIBLE or 1
local CONTAINER_POS = CONTAINER_POSITION or 0xFFFF
local KIND_BIT = {loot = 1, orbs = 2, keys = 4, gems = 8, runes = 16}

local function cfg()
	return ChaosPouchesConfig
end

local function customAttr(item, key)
	local ok, v = pcall(function() return item:getCustomAttribute(key) end)
	if ok then
		return v
	end
	return nil
end

-- ---------------------------------------------------------------- items
function PO.kindOfId(id)
	return P.kindOfId(cfg(), id)
end

-- a store pouch (any copy of the three items, or anything marked store-bound); the player market asks this
function PO.isPouch(item)
	if not item then
		return false
	end
	local ok, id = pcall(function() return item:getId() end)
	if ok and PO.kindOfId(id) then
		return true
	end
	return customAttr(item, cfg().attr.storebound) ~= nil
end

-- the Loot Bag itself (any copy of the item)
function PO.isLootBag(item)
	if not item then
		return false
	end
	local ok, id = pcall(function() return item:getId() end)
	return ok and PO.kindOfId(id) == "loot"
end

-- the item is a pouch or a container with a pouch somewhere inside. Every nesting level is walked (a depth limit let a
-- pouch 9+ bags deep be traded or dropped); past HOLDS_BUDGET items the answer is true, so a huge pile is refused too.
local HOLDS_BUDGET = 4000
function PO.holdsPouch(item)
	if not item then
		return false
	end
	local queue, i = {item}, 1
	while queue[i] do
		if i > HOLDS_BUDGET then
			return true
		end
		local it = queue[i]
		i = i + 1
		if PO.isPouch(it) then
			return true
		end
		if it.isContainer and it:isContainer() then
			for _, inner in ipairs(it:getItems() or {}) do
				queue[#queue + 1] = inner
			end
		end
	end
	return false
end

-- a rune the Rune Bag takes (a support rune or a stock magic rune; not a rune shard, not the unscribed rune)
function PO.isRune(id)
	return P.isRuneId(cfg(), id, ChaosSupports and ChaosSupports.isRune or nil)
end

-- the Rune Bag this cylinder is (any copy of the item), else nil
function PO.isRuneBag(c)
	if not c then
		return false
	end
	local ok, id = pcall(function() return c:getId() end)
	return ok and PO.kindOfId(id) == "runes"
end

function PO.ownerOf(item)
	return tonumber(customAttr(item, cfg().attr.owner))
end

function PO.installed(kind)
	local k = cfg().kinds[kind]
	local it = k and ItemType(k.id)
	return it ~= nil and it:getId() ~= 0 and it:isContainer()
end

-- the weightless pouches (the Loot Bag, pouches_config.lua `weightless`): engine src-patch 0038 keeps their contents
-- out of the holder's weight and capacity. Registered at load and again at a login (idempotent); an engine without the
-- patch has no Game.setWeightlessContainer and the bag weighs as before.
PO.weightless = PO.weightless or {}
function PO.registerWeightless()
	if not (Game and Game.setWeightlessContainer) then
		return 0
	end
	local n = 0
	for kind, k in pairs(cfg().kinds) do
		if k.weightless and not PO.weightless[k.id] and PO.installed(kind) and Game.setWeightlessContainer(k.id) then
			PO.weightless[k.id] = true
			n = n + 1
		end
	end
	return n
end
pcall(PO.registerWeightless)

-- The Rune Bag in the purse (O509, owner 2026-11-11: "The rune bag stays in the purse."; engine src-patch 0092, README
-- "Using a rune from the bag"). The purse is outside the engine's inventory slots, so a search, count or removal by item
-- type never saw its contents. With the patch, Game.setRuneBagContainer(id) makes every such walk look into the Rune Bag that
-- lies directly in the purse, after the backpack. Registered at load and at every login (idempotent). The function existing
-- is the capability: without it (an engine built before the patch) nothing here changes and PO.runeBagEngine() is false, so
-- the client does not count what the hotkey could not use, and ChaosCombine keeps a stack there as "box".
PO.runeBagOk = PO.runeBagOk or false
function PO.registerRuneBag()
	if not (Game and Game.setRuneBagContainer) then
		return false
	end
	local k = cfg().kinds.runes
	if k and PO.installed("runes") and Game.setRuneBagContainer(k.id) then
		PO.runeBagOk = true
		if ChaosCombine then
			ChaosCombine.runeBagId = k.id
			ChaosCombine.runeBagEngine = true
		end
	end
	return PO.runeBagOk
end

function PO.runeBagEngine()
	return PO.runeBagOk == true
end
pcall(PO.registerRuneBag)

function PO.create(player, kind)
	local c = cfg()
	local item = Game.createItem(c.kinds[kind].id, 1)
	if not item then
		return nil
	end
	item:setCustomAttribute(c.attr.owner, player:getGuid())
	item:setCustomAttribute(c.attr.kind, kind)
	item:setCustomAttribute(c.attr.storebound, 1)
	item:setCustomAttribute(c.attr.lock, P.bindLock(c)) -- locked, but drawn in its colours (pouches_config.lua bindLock)
	return item
end

-- a new pouch for the character: backpack, else inbox. Returns "backpack", "inbox" or nil.
function PO.give(player, kind)
	local item = PO.create(player, kind)
	if not item then
		return nil
	end
	if player:addItemEx(item, false) == NOERR then
		return "backpack"
	end
	local inbox = player:getInbox()
	if inbox and inbox:addItemEx(item, INDEX_WHEREEVER or -1, FLAG_NOLIMIT or 1) == NOERR then
		return "inbox"
	end
	return nil
end

-- breadth first through the containers of `roots`; calls fn(item) for every item, stops when fn returns true
local function walk(roots, fn)
	local queue, i, seen = {}, 1, 0
	for _, r in ipairs(roots) do
		queue[#queue + 1] = r
	end
	while i <= #queue do
		local item = queue[i]
		i = i + 1
		if fn(item) then
			return true
		end
		if item:isContainer() and seen < cfg().scanLimit then
			seen = seen + 1
			for _, inner in ipairs(item:getItems() or {}) do
				queue[#queue + 1] = inner
			end
		end
	end
	return false
end

local function inventoryRoots(player)
	local roots = {}
	for slot = CONST_SLOT_FIRST or 1, CONST_SLOT_LAST or 10 do
		local item = player:getSlotItem(slot)
		if item then
			roots[#roots + 1] = item
		end
	end
	return roots
end

-- the purse (the engine's store inbox), or nil
local function purseOf(player)
	if not player.getStoreInbox then
		return nil
	end
	local ok, purse = pcall(function() return player:getStoreInbox() end)
	return ok and purse or nil
end

-- the pouches the character carries and owns: {[kind] = item}, the first one of each kind. The inventory first (its
-- bags, breadth first), then the purse one level deep (coordinator 2026-10-16: a pouch the store just delivered
-- collects at once, without moving it to the backpack; a pouch inside a bag in the purse does not). Weight rules
-- are the engine's as for any carried container (the purse counts in the inventory weight).
function PO.carried(player)
	local guid, found = player:getGuid(), {}
	local function take(item)
		local kind = PO.kindOfId(item:getId())
		if kind and not found[kind] and PO.ownerOf(item) == guid then
			found[kind] = item
		end
		return false
	end
	walk(inventoryRoots(player), take)
	local purse = purseOf(player)
	if purse then
		local ok, items = pcall(function() return purse:getItems() end)
		for _, item in ipairs(ok and items or {}) do
			take(item)
		end
	end
	return found
end

-- The Orbs Pouch in the purse (O719, owner 2026-11-22: the forge showed 0 for orbs that lay in the orb bag). A pouch the store
-- just delivered lies in the purse (the engine's store inbox), outside inventory slots 1-10, so player:getItemCount and
-- player:removeItem never walk it (only the Rune Bag has the engine patch 0092). These helpers add the stacks that lie
-- DIRECTLY in a pouch (orbs, rift keys, gems: O1168) that lies directly in the purse and the character owns. A pouch in the backpack or in a bag of it
-- is walked by the engine already and is not visited here: no double count. Count and removal read the same list.
local function purseOrbStacks(player, itemId)
	local out = {}
	local purse = purseOf(player)
	if not purse then
		return out
	end
	local pouchIds = {}
	for _, key in ipairs({"orbs", "keys", "gems"}) do
		local k = cfg().kinds[key]
		if k and k.id then
			pouchIds[k.id] = true
		end
	end
	local guid = player:getGuid()
	local ok, items = pcall(function() return purse:getItems() end)
	for _, pouch in ipairs(ok and items or {}) do
		local okI, id = pcall(function() return pouch:getId() end)
		if okI and pouchIds[id] and PO.ownerOf(pouch) == guid then
			local okC, inner = pcall(function() return pouch:getItems() end)
			for _, stack in ipairs(okC and inner or {}) do
				if stack:getId() == itemId then
					out[#out + 1] = stack
				end
			end
		end
	end
	return out
end

-- how many of itemId lie in the pouches of the purse (the part the engine count misses)
function PO.purseOrbCount(player, itemId)
	local n = 0
	for _, stack in ipairs(purseOrbStacks(player, itemId)) do
		n = n + (tonumber(stack:getCount()) or 1)
	end
	return n
end

-- what the character can spend of itemId: the engine count (inventory, bags, the pouch in them) plus the purse pouch
function PO.countOrbs(player, itemId)
	return player:getItemCount(itemId) + PO.purseOrbCount(player, itemId)
end

-- take n of itemId: the engine's walk first (as before), the rest from the purse pouch. false and nothing taken when the
-- total is short.
function PO.removeOrbs(player, itemId, n)
	n = tonumber(n) or 0
	if n < 1 then
		return true
	end
	local have = player:getItemCount(itemId)
	local fromEngine = math.min(have, n)
	local rest = n - fromEngine
	if rest > PO.purseOrbCount(player, itemId) then
		return false
	end
	if fromEngine > 0 and not player:removeItem(itemId, fromEngine) then
		return false
	end
	for _, stack in ipairs(purseOrbStacks(player, itemId)) do
		if rest < 1 then
			break
		end
		local c = tonumber(stack:getCount()) or 1
		local take = math.min(c, rest)
		stack:remove(take)
		rest = rest - take
	end
	return true
end

-- every place a character keeps things: inventory, the purse (store inbox), inbox, the depot chest of every town
local function storageRoots(player)
	local roots = inventoryRoots(player)
	local purse = purseOf(player)
	if purse then
		roots[#roots + 1] = purse
	end
	local inbox = player:getInbox()
	if inbox then
		roots[#roots + 1] = inbox
	end
	local okT, towns = pcall(Game.getTowns)
	for _, town in ipairs(okT and towns or {}) do
		local ok, chest = pcall(function() return player:getDepotChest(town:getId(), false) end)
		if ok and chest then
			roots[#roots + 1] = chest
		end
	end
	return roots
end

-- the kinds this character has anywhere (inventory, inbox, depots): {[kind] = true}
function PO.owned(player)
	local guid, found = player:getGuid(), {}
	walk(storageRoots(player), function(item)
		local kind = PO.kindOfId(item:getId())
		if kind and PO.ownerOf(item) == guid then
			found[kind] = true
		end
		return false
	end)
	return found
end

-- every pouch of the character with another lock value gets cfg.bindLock (sent again to the client, which stops
-- drawing it grey). Returns how many changed.
function PO.rebind(player)
	local c, n = cfg(), 0
	walk(storageRoots(player), function(item)
		if PO.kindOfId(item:getId()) and P.needsRebind(c, customAttr(item, c.attr.lock)) then
			item:setCustomAttribute(c.attr.lock, P.bindLock(c))
			if item.sendUpdate then
				pcall(item.sendUpdate, item)
			end
			n = n + 1
		end
		return false
	end)
	return n
end

-- ---------------------------------------------------------------- loot rules
function PO.rulesOf(player)
	return P.unpackRules(cfg(), player:getStorageValue(cfg().storage.lootRules))
end

local extraOrbs
local function sets()
	if not extraOrbs then
		extraOrbs = {}
		local lc = ChaosLootConfig
		for _, e in ipairs(lc and lc.currency and lc.currency.entries or {}) do
			if e.id then
				extraOrbs[#extraOrbs + 1] = e.id
			end
		end
		local fc = ChaosLootFilterConfig
		for _, id in ipairs(fc and fc.orbIds or {}) do
			extraOrbs[#extraOrbs + 1] = id
		end
	end
	return P.sets(cfg(), extraOrbs)
end

-- items the auto seller must never sell: everything the Orbs Pouch or the Rift Key Pouch collects, and every item that
-- lies in a Rune Bag (a rune on the sell list is still sold from a corpse, as before the bag; one in the bag never)
function PO.neverSell(id, item)
	local s, c = sets(), cfg()
	if s.orbs[id] or s.omens[id] then
		return true
	end
	if item and PO.isRuneBag(item.getParent and item:getParent() or nil) then
		return true
	end
	if c.orbGems and ChaosGems and ChaosGems.isGem and ChaosGems.isGem(id) then
		return true
	end
	if id == c.riftKey.itemId and (not item or item:getActionId() == c.riftKey.actionId) then
		return true
	end
	return false
end

local function autolootSet(player)
	local limit = player:isPremium() and Chaos.autoloot.premiumLimit or Chaos.autoloot.freeLimit
	if ChaosPact and ChaosPact.limit then
		limit = ChaosPact.limit(player, "lootRules") -- as lootfilter.lua and autoloot.lua (O868: 20 rules for everybody)
	end
	local set = {}
	for i = 1, limit do
		local id = player:getStorageValue(Chaos.storage.autolootBase + i)
		if id and id > 0 then
			set[id] = true
		end
	end
	return set
end

local function infoOf(item, list)
	local it = item:getType()
	local id = item:getId()
	local info = {id = id, actionId = item:getActionId(), count = item:getCount(), container = it:isContainer(),
		pouch = PO.kindOfId(id) ~= nil, onList = list[id] == true,
		gem = ChaosGems and ChaosGems.isGem and ChaosGems.isGem(id) or false, rune = PO.isRune(id)}
	if ChaosLootFilter and ChaosLootFilter.itemInfo then
		local ok, li = pcall(ChaosLootFilter.itemInfo, item)
		if ok and li then
			info.category, info.rarity, info.unique, info.card = li.category, li.rarity, li.unique, li.card
		end
	end
	if not info.category then
		info.rarity = ChaosRarity.canon(customAttr(item, "rarity"))
		info.unique = customAttr(item, "chaos_unique") ~= nil
		info.category = (info.unique or info.rarity > 0) and "equipment" or "other"
	end
	return info
end
PO.infoOf = infoOf

-- ---------------------------------------------------------------- Loot Bag order (rarest first)
-- The top level of the bag is sorted by rarity (uniques first) with moves to the front (pouches_core.lua sortPlan: only
-- the items ahead of an already sorted tail move, at most cfg.sort.maxMoves per call). Called when loot has entered the
-- bag (a kill, a click in the loot channel) and when the bag is opened, never on a timer. An item that cannot move is
-- left where it is.
local function rankOf(item)
	return P.rank(ChaosRarity.canon(customAttr(item, "rarity")), customAttr(item, "chaos_unique") ~= nil)
end

function PO.sortBag(bag)
	local sc = cfg().sort
	if not bag or (sc and sc.enabled == false) then
		return 0
	end
	local ok, items = pcall(function() return bag:getItems(false) end)
	if not ok or not items or #items < 2 then
		return 0
	end
	local ranks = {}
	for i, it in ipairs(items) do
		ranks[i] = rankOf(it)
	end
	local moved = 0
	for _, idx in ipairs(P.sortPlan(ranks, sc and sc.maxMoves or 120)) do
		local okM, res = pcall(function() return items[idx]:moveTo(bag, FLAG_NOLIMIT or 1) end)
		if okM and res then
			moved = moved + 1
		end
	end
	return moved
end

-- into the backpack and the bags inside it, capacity checked, never into an equipment slot (as the loot filter does)
local function intoBags(player, item)
	local bp = player:getSlotItem(CONST_SLOT_BACKPACK)
	if not bp or not bp:isContainer() then
		return false
	end
	local queue, i = {bp}, 1
	while i <= #queue and i <= 30 do
		local c = queue[i]
		i = i + 1
		if not PO.kindOfId(c:getId()) and item:moveTo(c, 0) then
			return true
		end
		for _, sub in ipairs(c:getItems() or {}) do
			if sub:isContainer() and not PO.kindOfId(sub:getId()) then
				queue[#queue + 1] = sub
			end
		end
	end
	return false
end

local function stillIn(item, container)
	local ok, parent = pcall(function() return item:getParent() end)
	if not ok or not parent then
		return false
	end
	local okC, cnt = pcall(function() return item:getCount() end)
	if not okC or (cnt or 0) <= 0 then
		return false
	end
	-- userdata of the same item compare equal (the engine's __eq)
	local okS, same = pcall(function() return parent == container end)
	return okS and same or false
end

local function isFull(pouch)
	local ok, full = pcall(function() return pouch:getSize() >= pouch:getCapacity() end)
	return ok and full
end

-- O1214: what the loot filter needs to ask PO.claims for the items of one corpse, read once per step; nil when the owner carries no
-- Loot Bag or never saved its rules
function PO.claimCtx(player, pouches)
	local saved = P.rulesSaved(player:getStorageValue(cfg().storage.lootRules))
	local pouch = saved and (pouches or PO.carried(player)).loot or nil
	if not pouch then
		return nil
	end
	return {pouch = pouch, saved = true, rules = PO.rulesOf(player), list = autolootSet(player)}
end

-- true when the owner's saved Loot Bag rules take this item and the bag has a free slot (pouches_core.lua claims)
function PO.claims(item, ctx)
	if not ctx then
		return false
	end
	ctx.full = isFull(ctx.pouch)
	return P.claims(infoOf(item, ctx.list), ctx, sets(), cfg())
end

-- puts one corpse item into the first pouch of the plan (pouches_core.lua plan) that has room. Returns "pouch", kind | nil
local function stowInto(pouches, kinds, item, container, notes)
	for _, kind in ipairs(kinds) do
		local pouch = pouches[kind]
		if pouch then
			if item:moveTo(pouch, 0) and not stillIn(item, container) then
				if kind == "loot" and notes.sortLater then
					notes.sortLater[pouch] = true
				elseif kind == "loot" then
					PO.sortBag(pouch)
				end
				return "pouch", kind
			end
			if isFull(pouch) then
				notes.full[kind] = true
			end
		end
	end
	return nil
end

-- click-to-loot of the loot channel (lootfilter.lua take): into the right pouch when one wants it. true when stowed.
function PO.stow(player, item)
	local pouches = PO.carried(player)
	if not next(pouches) then
		return false
	end
	local info = infoOf(item, autolootSet(player))
	local kinds = P.plan(info, PO.rulesOf(player), sets(), cfg(), pouches)
	local parent = item:getParent()
	-- the sort after it may move up to cfg.sort.maxMoves items: one container update for the client (engine patch 0054)
	local where = Chaos.containerBatch(player, stowInto, pouches, kinds, item, parent, {full = {}})
	return where == "pouch"
end

-- Organize (O1196, owner 2026-12-27: "organizar" sends the items of the normal bag to their pouches; who bought a pouch late had to
-- drag every orb): every item of the backpack and of the plain bags in it goes to the carried pouch of its kind. The Loot Bag takes
-- nothing (it is one-way), and what lies in a pouch stays there. Returns the line for the player.
local function tidy(player)
	local c, s = cfg(), sets()
	local pouches, any = PO.carried(player), false
	pouches.loot = nil
	any = next(pouches) ~= nil
	local moved, full = {}, {}
	local bp = player:getSlotItem(CONST_SLOT_BACKPACK)
	if any and bp and bp:isContainer() then
		local rules = PO.rulesOf(player)
		local jobs, queue, i = {}, {bp}, 1
		while queue[i] and i <= c.scanLimit do -- the list first: a move changes the bag that is read
			local bag = queue[i]
			i = i + 1
			for _, item in ipairs(bag:getItems() or {}) do
				if item:isContainer() then
					if not PO.kindOfId(item:getId()) then
						queue[#queue + 1] = item
					end
				else
					local kind = P.plan(infoOf(item, {}), rules, s, c, pouches)[1]
					if kind then
						jobs[#jobs + 1] = {item = item, kind = kind, bag = bag}
					end
				end
			end
		end
		for _, job in ipairs(jobs) do
			if stowInto(pouches, {job.kind}, job.item, job.bag, {full = full}) then
				moved[job.kind] = (moved[job.kind] or 0) + 1
			end
		end
	end
	return P.tidyText(c, moved, full, any, function(key, ...) return Chaos.t(player, key, ...) end)
end

function PO.tidy(player)
	local text
	Chaos.containerBurst(player, function() text = tidy(player) end) -- one update of each open bag, not one a move
	if text then
		player:sendTextMessage(MESSAGE_EVENT_ADVANCE or MESSAGE_INFO_DESCR, text)
	end
	return text
end

-- ---------------------------------------------------------------- onDropLoot (index cfg().dropIndex)
local lastFull = {} -- [guid .. kind] = os.time of the last "is full" note

local function rarityName(r)
	return ChaosRarity.name(r)
end

-- one row of the loot line (pouches_core.lua lootList), read before the move (a stack merged into a pouch is gone)
local function lootEntry(item, info)
	local okN, name = pcall(function() return item:getName() end)
	local okT, it = pcall(function() return item:getType() end)
	local plural
	if okT and it and it.getPluralName then
		local okP, pn = pcall(function() return it:getPluralName() end)
		plural = okP and pn or nil
	end
	local stackable = okT and it and it.isStackable and it:isStackable()
	local rarity = tonumber(info.rarity) or 0
	return {id = info.id, name = okN and name or nil, plural = plural, count = stackable and info.count or 1,
		rarity = rarity, rarityName = rarity > 0 and rarityName(rarity) or nil, unique = info.unique and true or false}
end

local function collect(monster, corpse)
	if not corpse:getType():isContainer() then
		return
	end
	local owner = Player(corpse:getCorpseOwner())
	if not owner then
		return
	end
	local pouches = PO.carried(owner)
	if not next(pouches) then
		return
	end
	local c = cfg()
	local rules, list, s = PO.rulesOf(owner), autolootSet(owner), sets()
	local claim = PO.claimCtx(owner, pouches) -- O1214
	local looted, backpack, left, overflow = {}, 0, 0, 0
	local notes = {full = {}, sortLater = {}}
	-- the stow and the sort of one kill are one container update for the client (Chaos.containerBatch, engine patch
	-- 0054): before, every item moved into an open Loot Bag and every sort move was its own packet and window refresh
	-- and the kills of one burst share one update (Chaos.containerBurst: 150 ms, one full packet per open window)
	Chaos.containerBurst(owner, function()
		for _, item in ipairs(corpse:getItems() or {}) do
			if not (ChaosLootFilter and ChaosLootFilter.allowsAutoLoot)
					or ChaosLootFilter.allowsAutoLoot(owner, item, corpse, claim) then
				local info = infoOf(item, list)
				-- O749: the best drops fly (loot_explosion.lua at 98), unless the player's saved Loot Bag rules take them (O1214)
				info.explode = ChaosLootExplosion ~= nil and ChaosLootExplosion.mustExplodeItem ~= nil
					and ChaosLootExplosion.mustExplodeItem(item, corpse) and not PO.claims(item, claim) or nil
				local kinds, spilled = P.plan(info, rules, s, c, pouches)
				if #kinds > 0 then
					-- rolled now: the engine's rarity pass only reaches items still in the corpse (loot.lua finalizeRarity)
					if info.category == "equipment" and ChaosLoot and ChaosLoot.finalizeRarity then
						item = ChaosLoot.finalizeRarity(item)
					end
					local entry = lootEntry(item, info)
					local where, kind = stowInto(pouches, kinds, item, corpse, notes)
					if where == "pouch" then
						looted[#looted + 1] = entry
						if spilled and kind == "loot" then
							overflow = overflow + info.count
						end
					elseif intoBags(owner, item) and not stillIn(item, corpse) then
						looted[#looted + 1] = entry
						backpack = backpack + 1
					else
						left = left + 1
					end
				end
			end
		end
		for bag in pairs(notes.sortLater) do -- once per kill, not once per item
			PO.sortBag(bag)
		end
	end)
	local now, guid = os.time(), owner:getGuid()
	for kind in pairs(notes.full) do
		local key = guid .. kind
		if now - (lastFull[key] or 0) < c.fullNoticeSeconds then
			notes.full[kind] = nil
		else
			lastFull[key] = now
		end
	end
	local text = P.summary(c, looted, backpack, left, notes.full, overflow, function(key, ...)
		return Chaos and Chaos.t and Chaos.t(owner, key, ...) or P.english(key, ...)
	end) -- the owner's language
	-- one loot line per kill (lootline.lua): the pouch part ends the kill's "Loot of ..." line; without it its own line
	if text and ChaosLootLine and ChaosLootLine.addPouch and ChaosLootLine.addPouch(monster, text) then
		return
	end
	if text then
		owner:sendTextMessage(MESSAGE_LOOT or MESSAGE_INFO_DESCR, text)
	end
end

local dropCb = EventCallback
dropCb.onDropLoot = function(self, corpse)
	local ok, err = pcall(collect, self, corpse)
	if not ok then
		print("[Chaos pouches] onDropLoot failed: " .. tostring(err))
	end
end
dropCb:register(cfg().dropIndex)

-- ---------------------------------------------------------------- moves, trade
local function isPlayerCyl(c)
	local ok, v = pcall(function() return c.isPlayer and c:isPlayer() end)
	return ok and v
end

-- the item lies in the purse (the store inbox, one level or deeper), judged from its parents
function PO.inPurse(player, item)
	local purse = purseOf and purseOf(player) or nil
	local ids = {}
	for _, id in ipairs(cfg().purseIds or {}) do
		ids[id] = true
	end
	local ok, c = pcall(function() return item:getParent() end)
	local n = 0
	while ok and c and type(c) ~= "boolean" and n < 30 do
		n = n + 1
		if isPlayerCyl(c) then
			return false
		end
		if purse then
			local okS, same = pcall(function() return c == purse end)
			if okS and same then
				return true
			end
		end
		local okI, id = pcall(function() return c:getId() end)
		if okI and ids[id] then
			return true
		end
		ok, c = pcall(function() return c:getParent() end)
	end
	return false
end

local function isItemCyl(c)
	local ok, v = pcall(function() return c.isItem and c:isItem() end)
	return ok and v
end

local function chainOf(player, toPosition, toCylinder)
	local depot = {}
	for _, id in ipairs(cfg().depotIds) do
		depot[id] = true
	end
	local purseSet = {}
	for _, id in ipairs(cfg().purseIds or {}) do
		purseSet[id] = true
		depot[id] = nil
	end
	local c = toCylinder
	if (not c or type(c) == "boolean") and toPosition.x == CONTAINER_POS then
		if toPosition.y < 0x40 then
			return {"self"}
		end
		c = player:getContainerById(toPosition.y - 0x40)
	end
	local out, n = {}, 0
	while c and type(c) ~= "boolean" and n < 30 do
		n = n + 1
		if isPlayerCyl(c) then
			out[#out + 1] = c:getId() == player:getId() and "self" or "player"
			break
		elseif isItemCyl(c) then
			local id = c:getId()
			out[#out + 1] = purseSet[id] and "purse" or depot[id] and "depot" or (PO.kindOfId(id) and "pouch") or "item"
			c = c:getParent()
		else
			out[#out + 1] = "tile"
			break
		end
	end
	if #out == 0 then
		out[1] = "tile"
	end
	return out
end

-- the Loot Bag this cylinder is, or lies in (any depth), else nil
function PO.lootBagOf(c)
	local n = 0
	while c and type(c) ~= "boolean" and n < 30 do
		n = n + 1
		if isPlayerCyl(c) or not isItemCyl(c) then
			return nil
		end
		if PO.isLootBag(c) then
			return c
		end
		local ok, parent = pcall(function() return c:getParent() end)
		if not ok then
			return nil
		end
		c = parent
	end
	return nil
end

-- where a moved item lands: the container of the target window, or the container item that lies in the target slot
-- (the engine descends into a bag dropped on: Container::queryDestination), or an inventory slot's container
local function destinationOf(player, toPosition, toCylinder)
	if toPosition.x ~= CONTAINER_POS then
		return toCylinder
	end
	if toPosition.y < 0x40 then
		local ok, slotItem = pcall(function() return player:getSlotItem(toPosition.y) end)
		if ok and slotItem and slotItem.isContainer and slotItem:isContainer() then
			return slotItem
		end
		return nil
	end
	local c = toCylinder
	if not c or type(c) == "boolean" then
		c = player:getContainerById(toPosition.y - 0x40)
	end
	if c and isItemCyl(c) and c.getItem then
		local ok, inSlot = pcall(function() return c:getItem(toPosition.z) end)
		if ok and inSlot and inSlot.isContainer and inSlot:isContainer() then
			return inSlot
		end
	end
	return c
end

-- the Loot Bag is one-way: a player's move of any item into it, at any depth, is refused (stack merges onto an item
-- inside it too: the destination container is the bag). A move inside the same bag is allowed. Autoloot, the sort and
-- the store delivery add by script and never reach this hook. The Rune Bag takes runes by hand (P.runeBagRefusal): any
-- other item moved into it is refused, a rune is not. Returns a RETURNVALUE.
function PO.checkOneWay(player, item, toPosition, toCylinder)
	local okD, dest = pcall(destinationOf, player, toPosition, toCylinder)
	if not okD or not dest then
		return NOERR
	end
	local why
	local bag = PO.lootBagOf(dest)
	if bag then
		local okP, parent = pcall(function() return item:getParent() end)
		local from = okP and PO.lootBagOf(parent) or nil
		why = P.lootBagInRefusal({intoLootBag = true, sameBag = from ~= nil and from == bag})
	elseif PO.isRuneBag(dest) then
		local okI, id = pcall(function() return item:getId() end)
		local isContainer = item.isContainer and item:isContainer() or false
		why = P.runeBagRefusal({intoRuneBag = true, rune = okI and not isContainer and PO.isRune(id)})
	end
	if why then
		player:sendTextMessage(MESSAGE_STATUS_WARNING or MESSAGE_INFO_DESCR, Chaos.t and Chaos.t(player, why) or why)
		return NOTPOSSIBLE
	end
	return NOERR
end

-- called first in Player:onMoveItem (data/events/scripts/player.lua, hook written by install_pouches.py); a script
-- callback could not refuse a move reliably (only the last onMoveItem callback's value counts). Returns a RETURNVALUE.
function PO.onMoveItem(player, item, count, fromPosition, toPosition, fromCylinder, toCylinder)
	if not item then
		return NOERR
	end
	if not PO.holdsPouch(item) then
		return PO.checkOneWay(player, item, toPosition, toCylinder)
	end
	local isContainer = item.isContainer and item:isContainer() or false
	local m = {holdsPouch = true, toGround = toPosition.x ~= CONTAINER_POS,
		trophy = not isContainer and customAttr(item, "chaos_nemesis_owner") ~= nil}
	if PO.isLootBag(item) then
		m.lootBag, m.inPurse = true, PO.inPurse(player, item)
	end
	if not m.toGround then
		m.chain = chainOf(player, toPosition, toCylinder)
	end
	local why = P.moveRefusal(m)
	if why then
		-- a warning line: the engine's own "Sorry, not possible." replaces a cancel message
		player:sendTextMessage(MESSAGE_STATUS_WARNING or MESSAGE_INFO_DESCR, Chaos.t and Chaos.t(player, why) or why)
		return NOTPOSSIBLE
	end
	return PO.checkOneWay(player, item, toPosition, toCylinder)
end

local trade = EventCallback
trade.onTradeRequest = function(player, target, item)
	if PO.isLootBag(item) and PO.inPurse(player, item) then
		player:sendCancelMessage(Chaos.t(player, P.LOOT_BAG_STAYS))
		return false
	end
	if PO.holdsPouch(item) then
		player:sendCancelMessage(Chaos.t(player, "Store items cannot be traded."))
		return false
	end
	return true
end
trade:register(1)

local accept = EventCallback
accept.onTradeAccept = function(player, target, item, targetItem)
	if PO.holdsPouch(item) or PO.holdsPouch(targetItem) then
		player:sendCancelMessage(Chaos.t(player, "Store items cannot be traded."))
		return false
	end
	return true
end
accept:register(1)

-- opening the Loot Bag sorts it first (rarest first), then the engine opens it as usual (false = default use)
if Action and cfg().kinds.loot then
	local openBag = Action()
	function openBag.onUse(player, item)
		pcall(Chaos.containerBatch, player, PO.sortBag, item)
		return false
	end
	openBag:id(cfg().kinds.loot.id)
	openBag:register()
end

-- ---------------------------------------------------------------- death
-- the engine dropped a backpack with a pouch into the corpse: the pouch leaves the corpse (its contents stay), and
-- the character gets it back empty at the next login (the character is saved and offline by now: a storage bit is
-- written to the database)
local function markRegrant(guid, bit)
	local key = cfg().storage.regrant
	db.query(string.format("INSERT INTO `player_storage` (`player_id`, `key`, `value`) VALUES (%d, %d, %d) " ..
		"ON DUPLICATE KEY UPDATE `value` = GREATEST(`value`, 0) | %d", guid, key, bit, bit))
end

function PO.afterDeath(guid, pos)
	local tile = Tile(Position(pos.x, pos.y, pos.z))
	if not tile then
		return
	end
	local found = {}
	for _, top in ipairs(tile:getItems() or {}) do
		if top:isContainer() then
			walk({top}, function(item)
				if PO.kindOfId(item:getId()) and PO.ownerOf(item) == guid then
					found[#found + 1] = {pouch = item, top = top}
				end
				return false
			end)
		end
	end
	for _, f in ipairs(found) do
		local kind = PO.kindOfId(f.pouch:getId())
		for _, inner in ipairs(f.pouch:getItems() or {}) do
			inner:moveTo(f.top) -- contents stay in the corpse (no limit: the corpse may grow past its size)
		end
		f.pouch:remove()
		local online = Player(guid)
		if online then
			PO.give(online, kind)
		else
			markRegrant(guid, KIND_BIT[kind])
		end
	end
end

local death = CreatureEvent("ChaosPouchDeath")
function death.onDeath(player, corpse, killer, mostDamageKiller, lastHitUnjustified, mostDamageUnjustified)
	local pos = corpse and corpse.getPosition and corpse:getPosition() or player:getPosition()
	local guid = player:getGuid()
	addEvent(function()
		local ok, err = pcall(PO.afterDeath, guid, {x = pos.x, y = pos.y, z = pos.z})
		if not ok then
			print("[Chaos pouches] death check failed: " .. tostring(err))
		end
	end, 0)
	return true
end
death:register()

-- ---------------------------------------------------------------- store
-- the character has this pouch, or gets it back at its next login (regrant): a store pack leaves it out (shop.lua)
function PO.has(player, kind)
	if not KIND_BIT[kind or ""] then
		return false
	end
	local bits = math.max(0, player:getStorageValue(cfg().storage.regrant))
	return PO.owned(player)[kind] ~= nil or math.floor(bits / KIND_BIT[kind]) % 2 == 1
end

function PO.storeCheck(player, kind)
	local k = cfg().kinds[kind or ""]
	if not k then
		return "This offer cannot be bought."
	end
	if not PO.installed(kind) then
		return "The " .. k.title .. " is not installed on this server yet."
	end
	if PO.owned(player)[kind] then
		return "You already have a " .. k.title .. " (backpack, purse, inbox or depot). One per character."
	end
	local bits = math.max(0, player:getStorageValue(cfg().storage.regrant))
	if math.floor(bits / KIND_BIT[kind]) % 2 == 1 then
		return "Your " .. k.title .. " comes back at your next login."
	end
	return nil
end

-- a bought pouch goes into the purse (store_delivery.lua: purse, else depot inbox, else backpack); it collects in the
-- purse and in the backpack (PO.carried), not in the depot inbox
function PO.storeGive(player, kind, why, receipt)
	local k = cfg().kinds[kind]
	local item = PO.create(player, kind)
	if not item then
		return "Something went wrong. Your coins were refunded."
	end
	local D = ChaosStoreDelivery or dofile("data/scripts/chaos/store_delivery.lua")
	local where, reason = D.place(player, item)
	if not where then
		pcall(function() item:remove() end)
		return "Something went wrong. Your coins were refunded."
	end
	if receipt and D.record then
		D.record(receipt, item, where, reason)
	end
	if where == "inbox" then
		player:sendTextMessage(MESSAGE_EVENT_ADVANCE, Chaos.t(player,
			"%s: your %s is in your %s. Move it to your backpack: it collects %s while you carry it.",
			Chaos.t(player, why or "Store"), k.title, Chaos.t(player, "depot inbox"), Chaos.t(player, k.collects)))
	else
		player:sendTextMessage(MESSAGE_EVENT_ADVANCE, Chaos.t(player,
			"%s: your %s is in your %s. It collects %s from now on, there or in your backpack.",
			Chaos.t(player, why or "Store"), k.title, Chaos.t(player, where), Chaos.t(player, k.collects)))
	end
	if kind == "loot" and not why and ChaosLootFilter and ChaosLootFilter.openWindow then
		local pid = player:getId()
		if addEvent then
			addEvent(function(cid)
				local p = Player(cid)
				if p and ChaosLootFilter and ChaosLootFilter.openWindow then
					ChaosLootFilter.openWindow(p)
				end
			end, 200, pid)
		else
			ChaosLootFilter.openWindow(player)
		end
	end
	return true
end

-- ---------------------------------------------------------------- tooltip (item_tooltip_core.lua)
-- returns the store line and the "collects" line of a pouch, or nil
function PO.tooltipLines(item)
	local kind = item and PO.kindOfId(item:getId())
	if not kind then
		return nil
	end
	return "Store item: cannot be traded", "Auto-collects " .. cfg().kinds[kind].collects .. " while you carry it."
end

-- ---------------------------------------------------------------- settings window (client game_pouches)
local function sendSettings(player, open)
	local c = cfg()
	local ids, titles = {}, {}
	for kind, k in pairs(c.kinds) do
		local it = ItemType(k.id)
		ids[kind] = it and it:getId() ~= 0 and it:getClientId() or 0
		titles[kind] = k.title
	end
	local rarities = ChaosRarity.storedNames()
	Chaos.send(player, OPCODE, "settings", {rules = PO.rulesOf(player),
		saved = P.rulesSaved(player:getStorageValue(c.storage.lootRules)), ids = ids, titles = titles,
		owned = open and PO.owned(player) or nil, rarities = rarities, rarityIds = ChaosRarity.storedIds(),
		open = open and true or false})
end
PO.sendSettings = sendSettings

-- ---------------------------------------------------------------- the Rune Bag in the purse (client count)
-- the stacks directly inside the Rune Bag(s) that lie directly in the purse: exactly what the engine walks (src-patch 0092)
local function purseRuneStacks(player)
	local out, has = {}, false
	local purse = purseOf(player)
	local k = cfg().kinds.runes
	if not (purse and k) then
		return out, has
	end
	local ok, items = pcall(function() return purse:getItems() end)
	for _, item in ipairs(ok and items or {}) do
		local okI, id = pcall(function() return item:getId() end)
		if okI and id == k.id then
			has = true
			local okC, inner = pcall(function() return item:getItems() end)
			for _, stack in ipairs(okC and inner or {}) do
				out[#out + 1] = {id = stack:getId(), count = stack:getCount()}
			end
		end
	end
	return out, has
end

local function clientIdOf(id)
	local it = ItemType(id)
	return it and it:getId() ~= 0 and it:getClientId() or 0
end

-- what the client adds to its own count of a magic rune: {engine, counts = {[client id] = n}, bag, poll (seconds)}.
-- Without the engine patch: engine = false and no counts, so the client counts nothing it cannot use.
function PO.runeBagState(player)
	local engine = PO.runeBagEngine()
	local counts, has = {}, false
	if engine then
		local stacks
		stacks, has = purseRuneStacks(player)
		counts = P.runeBagCounts(cfg(), stacks, clientIdOf)
	end
	return {engine = engine, counts = counts, bag = has, poll = (engine and has) and 2 or 15}
end

function PO.sendRuneBag(player)
	Chaos.send(player, OPCODE, "runebag", PO.runeBagState(player))
end

-- actions of the Auto Seller window, handled by autosell.lua (ChaosAutoSell.handleAction)
PO.AUTOSELL_ACTIONS = {as_open = true, as_sync = true, sell = true, asrar = true, aslist = true, aspause = true, asevery = true}

local ext = CreatureEvent("ChaosPouchesExtended")
function ext.onExtendedOpcode(player, opcode, buffer)
	if opcode ~= OPCODE then
		return
	end
	local msg = Chaos.decode(buffer)
	if not msg then
		return
	end
	if msg.action == "open" or msg.action == "sync" then
		if not ChaosRateLimit or ChaosRateLimit.allow(player, "pouches.open", 300) then
			sendSettings(player, msg.action == "open")
		end
	elseif msg.action == "runebag" then
		if not ChaosRateLimit or ChaosRateLimit.allow(player, "pouches.runebag", 400) then
			PO.sendRuneBag(player)
		end
	elseif msg.action == "tidy" then
		if not ChaosRateLimit or ChaosRateLimit.allow(player, "pouches.tidy", 1500) then
			PO.tidy(player)
		end
	elseif msg.action == "set" then
		if ChaosRateLimit and not ChaosRateLimit.allow(player, "pouches.set", 200) then
			return
		end
		local d = type(msg.data) == "table" and msg.data or {}
		local rules = P.sanitizeRules(cfg(), d.rules)
		player:setStorageValue(cfg().storage.lootRules, P.packRules(rules))
		sendSettings(player, false)
	elseif PO.AUTOSELL_ACTIONS[msg.action] then
		-- the Auto Seller window (client game_pouches autoseller.lua; Hunt > Auto Seller): autosell.lua validates and
		-- answers with the window state; selling the Loot Bag has its own 30 s cooldown there
		if ChaosAutoSell and ChaosAutoSell.handleAction
				and (not ChaosRateLimit or ChaosRateLimit.allow(player, "pouches.autosell", 250)) then
			local state = ChaosAutoSell.handleAction(player, msg.action, msg.data)
			if state then
				Chaos.send(player, OPCODE, "autoseller", state)
			end
		end
	end
end
ext:register()

-- ---------------------------------------------------------------- login: free pouches
local function setBits(player, key, bits)
	player:setStorageValue(key, bits > 0 and bits or 0)
end

local login = CreatureEvent("ChaosPouchesLogin")
function login.onLogin(player)
	player:registerEvent("ChaosPouchDeath")
	pcall(PO.registerWeightless)
	pcall(PO.registerRuneBag)
	player:registerEvent("ChaosPouchesExtended")
	local c = cfg()
	local okR, errR = pcall(PO.rebind, player)
	if not okR then
		print("[Chaos pouches] rebind failed: " .. tostring(errR))
	end
	local ok, err = pcall(function()
		-- former owners of the retired Bottomless Loot Pouch unlock: a Loot Bag, once
		if player:getStorageValue(c.legacyUnlock) > 0 and player:getStorageValue(c.storage.legacyGrant) < 1
				and PO.installed("loot") then
			if PO.owned(player).loot then
				player:setStorageValue(c.storage.legacyGrant, 1)
			elseif PO.storeGive(player, "loot", "The Bottomless Loot Pouch is retired, a free Loot Bag replaces it")
					== true then
				player:setStorageValue(c.storage.legacyGrant, 1)
			end
		end
		-- pouches lost with a dropped backpack
		local bits = math.max(0, player:getStorageValue(c.storage.regrant))
		if bits > 0 then
			local owned, back, where = PO.owned(player), {}, nil
			for _, kind in ipairs(c.order) do
				local bit = KIND_BIT[kind]
				if math.floor(bits / bit) % 2 == 1 and PO.installed(kind) then
					local w = not owned[kind] and PO.give(player, kind) or nil
					if owned[kind] or w then
						bits = bits - bit
					end
					if w then
						back[#back + 1] = c.kinds[kind].title
						where = (where == nil or where == w) and w or "backpack and inbox"
					end
				end
			end
			setBits(player, c.storage.regrant, bits)
			if #back > 0 then
				player:sendTextMessage(MESSAGE_EVENT_ADVANCE, Chaos.t(player, "Back after your death, empty: your %s (%s).",
					table.concat(back, ", "), Chaos.t(player, where)))
			end
		end
	end)
	if not ok then
		print("[Chaos pouches] login failed: " .. tostring(err))
	end
	return true
end
login:register()
