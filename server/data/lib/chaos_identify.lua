-- Unidentified items (O1176), the rules. A Legendary, Divine or Unique drop is made WITHOUT its modifiers: the item carries
-- its rarity, its item level, its sockets and the mark `chaos_unid`, and the roll happens when it is identified. Nothing is
-- hidden on the item, so no window, packet or listing can show what it will be. A unique keeps its name and its marker (every
-- system still sees a unique) and gets its numbers when it is identified; its passive sleeps until then.
--   ChaosIdentify.is(item)                       unidentified
--   ChaosIdentify.wants(rarity)                  does a drop of this rarity come unidentified
--   ChaosIdentify.hide(item, rarity, level)      make a fresh gear item an unidentified one
--   ChaosIdentify.reveal(item)                   roll it (or give the unique its numbers); true when it was unidentified
--   ChaosDropUnique(item)                        ChaosMakeUnique for a drop
--   ChaosCrafting.dropItem(id, rarity, level)    ChaosCrafting.createItem for a drop
-- Loaded by data/lib/chaos_crafting.lua. Config: chaos_identify_config.lua. Lua 5.1 / LuaJIT and Lua 5.3 compatible.
ChaosIdentify = ChaosIdentify or {}
local I = ChaosIdentify
I.config = dofile("data/lib/chaos_identify_config.lua")
I.ATTR = "chaos_unid"
I.TEXT = "Unidentified"
I.HINT = "Unidentified: use a Scroll of Identify on it."

local function getCustom(item, key)
	return item:getCustomAttribute(key)
end

function I.is(item)
	local ok, v = pcall(getCustom, item, I.ATTR)
	return ok and v ~= nil and v ~= false and v ~= 0
end

function I.wants(rarity)
	return I.config.enabled and ChaosRarity.rank(rarity) >= I.config.minRank
end

function I.hide(item, rarity, level)
	local C, M = ChaosCrafting, ChaosItemMods
	item:setCustomAttribute("rarity", ChaosRarity.canon(rarity))
	item:setCustomAttribute(M.ILVL, level)
	item:setCustomAttribute("combatPowerLevel", level)
	item:setCustomAttribute(M.VERSION, M.config.modVersion)
	item:setCustomAttribute(I.ATTR, 1)
	C.rewriteDescription(item)
end

function ChaosDropUnique(item)
	local spec = item and ChaosUniqueSpecs and ChaosUniqueSpecs[item:getId()]
	if not spec or not I.wants(ChaosRarity.UNIQUE) then
		return ChaosMakeUnique(item)
	end
	item:setAttribute(ITEM_ATTRIBUTE_NAME, spec.name)
	if spec.article ~= "" then
		item:setAttribute(ITEM_ATTRIBUTE_ARTICLE, spec.article)
	end
	item:setAttribute(ITEM_ATTRIBUTE_DESCRIPTION, I.HINT)
	item:setCustomAttribute("chaos_unique", 1)
	if spec.set then
		item:setCustomAttribute("chaos_set", spec.set)
	end
	item:setCustomAttribute(I.ATTR, 1)
	return true
end

function I.reveal(item)
	if not item or not I.is(item) then
		return false
	end
	local C = ChaosCrafting
	local unique, rarity, level = C.isUnique(item), C.rarityOf(item), C.orbLevel(item)
	item:removeCustomAttribute(I.ATTR) -- first: the roll refuses an unidentified item
	if unique then
		ChaosMakeUnique(item)
		ChaosItemMods.sendUpdate(item)
	else
		C.forge(item, rarity, level)
	end
	return true
end

-- the unidentified items under these roots (containers are walked), the best rarity first
function I.find(roots)
	local list, queue, i = {}, {}, 1
	for _, r in ipairs(roots) do
		queue[#queue + 1] = r
	end
	while i <= #queue and i <= 4000 do
		local item = queue[i]
		i = i + 1
		if I.is(item) then
			list[#list + 1] = {item = item, n = i, rank = ChaosCrafting.isUnique(item) and 7 or ChaosRarity.rank(ChaosCrafting.rarityOf(item))}
		end
		if item:isContainer() then
			for _, inner in ipairs(item:getItems() or {}) do
				queue[#queue + 1] = inner
			end
		end
	end
	table.sort(list, function(a, b)
		if a.rank ~= b.rank then
			return a.rank > b.rank
		end
		return a.n < b.n
	end)
	local out = {}
	for k, e in ipairs(list) do
		out[k] = e.item
	end
	return out
end

return I
