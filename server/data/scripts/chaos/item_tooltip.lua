-- Rich item tooltips (client game_itemtooltip, extended opcode ChaosOpcodes.itemTooltip). The client hovers an item in
-- its inventory or an open container and asks for its tooltip; holding Ctrl it also asks for the equipped items the
-- tooltip names in `cmp` and shows them side by side with the differences. What a tooltip holds is built by
-- item_tooltip_core.lua (ChaosItemTooltip.build); see server/README.md "Item attributes and rich tooltips".
--
-- Protocol (JSON {action, data}):
--   client -> server  get {items = [{pos = {x, y, z, s}, iid, cid, n}]}  up to ChaosItemTooltip.config.maxItems items;
--                     cid = the client id of the hovered item, n = its count (stackables): T.matchIndex
--   server -> client  tips {items = [{pos, iid, cid, tip} | {pos, iid, cid, gone = true}]}
-- pos is the client's position of the item: {0xFFFF, slot, 0} for the inventory, {0xFFFF, 0x40 + container id, slot}
-- for an open container (slot on the current page), a map position with the stack position `s` for the ground. iid
-- is the item's per-item id from its client attributes as a decimal string (0 when it has none; a JSON number would lose
-- digits: ids reach 2^51): when it is set and the item found at pos
-- has another one, the answer is `gone` (the item moved). Nothing outside the player's own inventory, the containers
-- the engine has open for this player and visible map tiles next to the player is ever read.
-- Every request spends one token per item from a budget of ChaosItemTooltip.config.bucketSize, refilled at
-- bucketPerSecond; a request over the budget is dropped (the client asks again on the next hover).
-- An item of an NPC's shop (O1242) is in no container: the trade window asks on its own opcode, ChaosOpcodes.npcCurrency.
--   client -> server  tip {cid, name}        the look and the name of the card, as the shop packet gave them
--   server -> client  tip {cid, name, tip}   the tooltip of a new, plain copy; tip = false when the item is not known
-- It spends one token of the same budget.
-- Lua 5.1 / LuaJIT compatible.

if not Chaos then
	dofile("data/scripts/chaos/chaos_constants.lua")
end
if not ChaosCrafting then
	dofile("data/lib/chaos_crafting.lua")
end
if not ChaosItemTooltip then
	dofile("data/scripts/chaos/item_tooltip_core.lua")
end
if not ChaosWeaponBalance then
	dofile("data/scripts/chaos/weapon_balance_core.lua")
end
if not ChaosWeaponPower then
	dofile("data/scripts/chaos/weapon_power_core.lua")
end
if not ChaosWeaponDps then
	dofile("data/scripts/chaos/weapon_dps_core.lua")
end
if not ChaosMonk then
	dofile("data/scripts/chaos/monk_chi_core.lua") -- the fist weapons' DPS line (item_tooltip_core.lua T.fistDps)
end
if not ChaosWeaponFamilies then
	dofile("data/scripts/chaos/weapon_families_core.lua") -- the family line of a sword, axe or club (O454)
end
if not ChaosWeaponSkill then
	dofile("data/scripts/chaos/weapon_skill_core.lua")
end
-- the wands' and rods' weapons.xml damage (O353): the stock ones (chaos_base_wands.lua, from base_weapons.csv) and ours
-- (the generated item tables; the engine does not give weapons.xml numbers to Lua)
do
	local tables = {}
	for _, path in ipairs({"data/lib/chaos_base_wands.lua", "data/lib/chaos_gear_sets_items.lua",
			"data/lib/chaos_relic_sets_items.lua", "data/lib/chaos_weapons800.lua"}) do
		local ok, t = pcall(dofile, path)
		if ok and type(t) == "table" then
			tables[#tables + 1] = t
		end
	end
	ChaosWeaponDps.wands = ChaosWeaponDps.collectWands(tables)
end
if not ChaosArchery then
	dofile("data/lib/chaos_archery_core.lua")
end

local T = ChaosItemTooltip
local OPCODE = ChaosOpcodes.itemTooltip or 242
local SHOP_OPCODE = ChaosOpcodes.npcCurrency or 113
local budget = {} -- player id -> {tokens, at}

local function nowMs()
	return os.mtime and os.mtime() or os.time() * 1000
end

-- client id and count of an item (T.matchIndex)
local function infoOf(item)
	if not item then
		return nil
	end
	local it = ItemType(item:getId())
	return it and it:getClientId() or 0, item:getCount()
end

-- the item at pos that is what the client hovers: cid / n = its client id and (stackables) count, nil from an older
-- client (no check). A container whose items shifted since the client looked: the nearest matching slot.
local function itemAt(player, pos, cid, n)
	local p = T.decodePos(pos)
	if not p then
		return nil
	end
	local item
	if p.kind == "slot" then
		item = player:getSlotItem(p.slot)
	elseif p.kind == "container" then
		local container = player:getContainerById(p.cid) -- only containers the engine has open for this player
		if not container then
			return nil
		end
		local first = tonumber(player:getContainerIndex(p.cid)) or 0
		local size = container:getSize()
		local index = T.matchIndex(first + p.index, size, function(i) return infoOf(container:getItem(i)) end, cid, n)
		return index and container:getItem(index) or nil
	else
		local target = Position(p.x, p.y, p.z)
		if not T.mapAllowed(player:getPosition(), target, player:canSee(target)) then
			return nil
		end
		local tile = Tile(target)
		local thing = tile and tile:getThing(p.stackpos)
		item = thing and thing.isItem and thing:isItem() and thing or nil
	end
	if item and T.matchIndex(0, 1, function() return infoOf(item) end, cid, n) == nil then
		return nil -- another item than the one hovered: the client asks again after its next update
	end
	return item
end

local function equippedIds(player)
	local ids = {}
	for _, slot in ipairs(T.SLOTS) do
		local item = player:getSlotItem(slot)
		if item then
			ids[item:getId()] = true
		end
	end
	return ids
end

-- O479: the fixed words of a source row ("Any monster", "global drop") in the player's language; a copy, because the brief is
-- cached for everyone. A monster's name and what the table does not know stay as they are.
local function srcIn(player, b)
	if not (Chaos.lang and Chaos.tx and Chaos.lang(player) ~= "en" and type(b.s) == "table") then
		return b
	end
	local ok, copy = pcall(function()
		local list = {}
		for i, e in ipairs(b.s) do
			list[i] = {k = e.k, n = Chaos.tx(player, e.n), v = e.v and Chaos.tx(player, e.v) or nil}
		end
		return {s = list, e = b.e, u = b.u, t = b.t}
	end)
	return ok and copy or b
end

-- O875 "Items with story" (story_items.lua): the pt-BR name of a rule unique, the rare name and the market median key of
-- one tip; then the medians of every key of the answer with one read
local function storyDecorate(player, item, tip, wants, row)
	if ChaosStoryItems and ChaosStoryItems.decorate and type(tip) == "table" then
		local okS, want = pcall(ChaosStoryItems.decorate, player, item, tip)
		if okS and want then
			want.row = row -- the median goes on row.tip, the display scale copy made after this
			wants[#wants + 1] = want
		elseif not okS then
			print("[item_tooltip] " .. tostring(want))
		end
	end
end

local function storyMarket(player, wants)
	for _, w in ipairs(wants) do
		w.tip = type(w.row.tip) == "table" and w.row.tip or w.tip
	end
	if ChaosStoryItems and ChaosStoryItems.market then
		local okM, err = pcall(ChaosStoryItems.market, player, wants)
		if not okM then
			print("[item_tooltip] " .. tostring(err))
		end
	end
end

-- the texts of a built tooltip for one viewer: the player's language, a unique's passive as a block of its own. pos: where the
-- item is (nil: not in the game yet, as the items on the cards of slaughter.lua)
function T.viewTip(player, item, tip, pos)
	local voc = player:getVocation()
	-- a card: what it gives and how to use it, in the player's language (cards_core.lua K.description; the item
	-- type's own text is the English one tools/patch_badges.py installs)
	if ChaosCardsCore and type(tip) == "table" and ChaosCardsCore.isCard(item:getId()) then
		tip.desc = ChaosCardsCore.description(Chaos.lang and Chaos.lang(player) or nil, item:getId())
	end
	-- a sword's, axe's or club's family line in the player's language (weapon_families_core.lua F.note; the quiver's note
	-- has no translation and stays English)
	if type(tip) == "table" and type(tip.note) == "string" and Chaos.lang and Chaos.tx and Chaos.lang(player) ~= "en" then
		local okN, noteText = pcall(Chaos.tx, player, tip.note)
		if okN and type(noteText) == "string" then
			tip.note = noteText
		end
	end
	-- O475: the passive line of an OWNED copy is the one of the day it was made: put the current English line in its place
	-- (by the passive's id and name, whatever the stored numbers say), so the pt-BR line below and the block after it find it
	if type(tip) == "table" and type(tip.desc) == "string" and ChaosUniquePassivesCore and ChaosUniquePassivesConfig then
		local e0 = ChaosUniquePassivesCore.entry(ChaosUniquePassivesConfig, item:getId())
		if e0 then
			local okR, fresh = pcall(function()
				return (T.refreshPassive(tip.desc, ChaosUniquePassivesCore.text(ChaosUniquePassivesConfig, e0, "en"), e0.name))
			end)
			if okR and type(fresh) == "string" then
				tip.desc = fresh
			end
		end
	end
	-- a unique's passive line in the player's language (unique_passives_text.lua; the description holds the English one)
	if type(tip) == "table" and type(tip.desc) == "string" and ChaosUniquePassivesCore and ChaosUniquePassivesConfig
			and Chaos.lang and Chaos.lang(player) == "pt-BR" then
		local e = ChaosUniquePassivesCore.entry(ChaosUniquePassivesConfig, item:getId())
		if e then
			local en = ChaosUniquePassivesCore.text(ChaosUniquePassivesConfig, e, "en")
			local from, to = tip.desc:find(en, 1, true)
			if from then
				tip.desc = tip.desc:sub(1, from - 1) .. ChaosUniquePassivesCore.text(ChaosUniquePassivesConfig, e, "pt-BR")
					.. tip.desc:sub(to + 1)
			end
		end
	end
	-- the flavour text in the player's language: a unique's generated pt-BR text (ChaosUniqueDescPt, from
	-- unique_flavor_pt.tsv), else the sentences the pt-BR table knows (itemdesc_i18n_core.lua)
	if type(tip) == "table" and type(tip.desc) == "string" and Chaos.lang and Chaos.tx and Chaos.lang(player) ~= "en" then
		if not ChaosItemDescI18n then
			dofile("data/scripts/chaos/itemdesc_i18n_core.lua")
		end
		local spec = ChaosUniqueSpecs and ChaosUniqueSpecs[item:getId()]
		local ptd = spec and ChaosUniqueDescPt and ChaosUniqueDescPt[spec.description]
		local okD, text = pcall(function()
			return ptd or ChaosItemDescI18n.translate(tip.desc, function(t)
				return Chaos.tx(player, t)
			end, ChaosUniqueDescPt)
		end)
		if okD and type(text) == "string" then
			tip.desc = text
		end
	end
	-- a unique's passive as a block of its own (T.splitPassive): the client draws it in a colour of its own
	if type(tip) == "table" and type(tip.desc) == "string" and ChaosUniquePassivesCore and ChaosUniquePassivesConfig then
		local UC, UF = ChaosUniquePassivesCore, ChaosUniquePassivesConfig
		local e = UC.entry(UF, item:getId())
		if e then
			local okP, texts = pcall(function() return {UC.text(UF, e, "pt-BR"), UC.text(UF, e, "en")} end)
			tip.passive = okP and T.splitPassive(tip.desc, texts, e.name) or nil
			-- does the power work for the viewer, and while it is worn: does it count (O467; the same
			-- activeSet the passives use). Worn = the item sits in an inventory slot a passive counts.
			if tip.passive and voc and ChaosClasses and ChaosClasses.lineKey then
				local okF, text, warn = pcall(function()
					local p = pos and T.decodePos(pos)
					local UP = ChaosUniquePassives
					local worn = p and p.kind == "slot" and UP and UP.isPassiveSlot and UP.isPassiveSlot(p.slot) or false
					local ids = worn and UP.wornIds(player) or {}
					local info = UC.explain(UF, ids, ChaosClasses.lineKey(voc:getId()), item:getId(), worn)
					return UC.fitText(info, function(k, ...)
						return Chaos.t and Chaos.t(player, k, ...) or (select("#", ...) > 0 and k:format(...) or k)
					end, function(id)
						local spec = ChaosUniqueSpecs and ChaosUniqueSpecs[id]
						return spec and spec.name
					end)
				end)
				if okF and text then
					tip.passive.fit, tip.passive.warn = text, warn or nil
				end
			end
		end
	end
	return tip
end

-- one token per item from the player's budget; false: the request is dropped
local function allowed(player, n)
	local pid = player:getId()
	budget[pid] = budget[pid] or {}
	return T.allow(budget[pid], nowMs(), n)
end

-- what T.build needs to know about the viewer
local function viewerOf(player)
	local equipped = equippedIds(player)
	-- the viewer's worn set pieces (itemsets.lua): the set block of a piece's tooltip
	local setState = ChaosItemSets and ChaosItemSets.stateOf and ChaosItemSets.stateOf(player) or nil
	-- the viewer's attack speed inputs for "Your Attack Interval" on weapons (attack speed cap, engine patch 0011)
	local voc = player:getVocation()
	local wielder = {voc = voc and voc:getAttackSpeed() or 2000,
		dex = CHARSTAT_DEXTERITY and player.getCharacterStat and player:getCharacterStat(CHARSTAT_DEXTERITY) or 0,
		bonus = ChaosItemMods and ChaosItemMods.playerAttackSpeed and ChaosItemMods.playerAttackSpeed(player) or 0}
	-- and the inputs of the "Estimated DPS" line (weapon_dps_core.lua): level, best melee skill (one melee skill), distance skill
	local okSkill = pcall(function()
		local best = 0
		for _, sk in ipairs({SKILL_SWORD, SKILL_CLUB, SKILL_AXE}) do
			best = math.max(best, player:getEffectiveSkillLevel(sk))
		end
		wielder.melee, wielder.distance = best, player:getEffectiveSkillLevel(SKILL_DISTANCE)
		-- a Monk fist weapon's line (item_tooltip_core.lua T.fistDps): the fist skill and the vocation
		wielder.fist, wielder.vocId = player:getEffectiveSkillLevel(SKILL_FIST), voc and voc:getId() or 0
		wielder.magic = player:getMagicLevel()
		wielder.level = player:getLevel()
		-- O1100: the character's own damage factors, so the estimate is this character's and not a bare one's
		wielder.stance = player.getFightMode and player:getFightMode() or 1
		local factors = {}
		wielder.damageFactor = function(kind, combatType)
			local key = kind .. ":" .. tostring(combatType)
			if factors[key] == nil then
				local CS = ChaosCombatStats
				factors[key] = CS and (kind == "wand" and CS.wandFactor and CS.wandFactor(player)
					or kind ~= "wand" and CS.treeFactor and CS.treeFactor(player, kind, combatType)) or 1
			end
			return factors[key]
		end
	end)
	if not okSkill then
		wielder.level = nil
	end
	-- O471: is the viewer over a character cap of critical chance or damage (crit_cap.lua reads the engine's totals)
	local over
	if ChaosCritCap and ChaosCritCap.engineTotals and ChaosItemMods and ChaosItemMods.critTotals then
		local okC, c, a = pcall(ChaosCritCap.engineTotals, player)
		if okC and c then
			local t = ChaosItemMods.critTotals(c, a)
			over = {chance = t.chanceCapped or nil, amount = t.amountCapped or nil}
		end
	end
	return {equippedIds = equipped, wielder = wielder, setState = setState, over = over}
end

-- the tooltip of one item for the viewer into row.tip; false when it could not be built
local function tipInto(player, item, viewer, pos, wants, row)
	local attrs
	if item.getClientAttributes then
		local okA, a = pcall(item.getClientAttributes, item)
		attrs = okA and a or nil
	end
	local ok, tip = pcall(T.build, item, {equippedIds = viewer.equippedIds, attrs = attrs, wielder = viewer.wielder,
		setState = viewer.setState, over = viewer.over})
	if not ok then
		print("[item_tooltip] " .. tostring(tip))
		return false
	end
	T.viewTip(player, item, tip, pos)
	-- the Codex page of a unique or set piece: right-click > Open in Codex (T.codexId, O467)
	if type(tip) == "table" and type(tip.unique) == "table" then
		tip.codex = T.codexId(item:getId(), ChaosUniqueById, tip.unique.set)
	end
	-- the display scale of the item's level requirement (display_scale_core.lua DS.itemTip)
	storyDecorate(player, item, tip, wants, row) -- O875, before the display scale copy
	row.tip = (ChaosDisplayScale and ChaosDisplayScale.itemTip and ChaosDisplayScale.itemTip(tip) or tip)
	-- where it comes from (itemfinder.lua F.brief): the first two sources, the expected effort, a token price
	if ChaosItemFinder and ChaosItemFinder.brief and type(row.tip) == "table" then
		local okb, b = pcall(ChaosItemFinder.brief, item:getId())
		if okb and b then
			row.tip.src = srcIn(player, b)
		end
	end
	return true
end

local function answer(player, data)
	local list = type(data.items) == "table" and data.items or {}
	local n = math.min(#list, T.config.maxItems)
	if n == 0 or not allowed(player, n) then
		return
	end
	local viewer = viewerOf(player)
	local out, wants = {}, {}
	for i = 1, n do
		local req = type(list[i]) == "table" and list[i] or {}
		local iid = tonumber(req.iid) or 0
		local row = {pos = req.pos, iid = type(req.iid) == "string" and req.iid:sub(1, 20) or iid} -- echoed as sent
		row.cid = tonumber(req.cid) -- echoed: the client checks the answer against what it asked for
		local item = itemAt(player, req.pos, req.cid, req.n)
		if item and iid > 0 then
			local own = tonumber(ChaosCrafting.customNumber(item, "chaos_iid")) or 0
			if own ~= iid then
				item = nil
			end
		end
		if not item or not tipInto(player, item, viewer, req.pos, wants, row) then
			row.gone = true
		end
		out[#out + 1] = row
	end
	storyMarket(player, wants) -- O875
	Chaos.send(player, OPCODE, "tips", {items = out})
end

-- O1242: the tooltip of an item an NPC sells or buys: a new copy that is given to nobody
local function answerShop(player, data)
	if type(data.name) ~= "string" or #data.name > T.SHOP_NAME_MAX or not tonumber(data.cid) or not allowed(player, 1) then
		return
	end
	local row, wants = {cid = tonumber(data.cid), name = data.name}, {}
	local id = T.shopItemId(data.cid, data.name, ItemType, ItemType)
	if id then
		-- count 0: an empty vessel and full charges; a stackable item is one piece
		local item = Game.createItem(id, ItemType(id):isStackable() and 1 or 0)
		if item and tipInto(player, item, viewerOf(player), nil, wants, row) then
			storyMarket(player, wants)
		end
	end
	row.tip = row.tip or false
	Chaos.send(player, SHOP_OPCODE, "tip", row)
end

local ext = CreatureEvent("ChaosItemTooltipExtended")
function ext.onExtendedOpcode(player, opcode, buffer)
	if opcode ~= OPCODE then
		return
	end
	local msg = Chaos.decode(buffer)
	if msg and msg.action == "get" and type(msg.data) == "table" then
		answer(player, msg.data)
	end
end
ext:type("extendedopcode")
ext:register()

-- the shop's opcode needs a handler of its own: the dispatch files a handler under its upvalue OPCODE (chaos_constants.lua)
do
local OPCODE = SHOP_OPCODE
local shopExt = CreatureEvent("ChaosItemTooltipShop")
function shopExt.onExtendedOpcode(player, opcode, buffer)
	if opcode ~= OPCODE then
		return
	end
	local msg = Chaos.decode(buffer)
	if msg and msg.action == "tip" and type(msg.data) == "table" then
		answerShop(player, msg.data)
	end
end
shopExt:type("extendedopcode")
shopExt:register()
end

local login = CreatureEvent("ChaosItemTooltipLogin")
function login.onLogin(player)
	player:registerEvent("ChaosItemTooltipExtended")
	player:registerEvent("ChaosItemTooltipShop")
	player:registerEvent("ChaosItemTooltipLogout")
	return true
end
login:type("login")
login:register()

local logout = CreatureEvent("ChaosItemTooltipLogout")
function logout.onLogout(player)
	budget[player:getId()] = nil
	return true
end
logout:type("logout")
logout:register()
