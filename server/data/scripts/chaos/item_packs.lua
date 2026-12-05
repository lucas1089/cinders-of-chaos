-- item_packs.lua: the item pack icons of client pair 100 in the monster loot and the pack tools (server/README.md "Pack items in
-- loot and uniques (O867)"). The items themselves (items.otb, items.xml, equip and weapon entries) are installed by
-- server/tools/install_item_packs.py; the gate, the rows and the rules are data/lib/chaos_item_packs.lua.
--
-- Only while ChaosItemPacks.PAIR100 is on (config.lua chaosClientPair >= 100):
--   * at startup every row of ChaosItemPacks.lootRows() (monster, item id, chance per 100000) is added to that monster type with
--     MonsterType:addLoot, as gear_sets.lua does, so no monster file changes. A missing monster or item is reported and skipped.
--     The chaos loot layer's rarity roll, smart loot, the Item Finder and the bestiary read MonsterType:getLoot(), so they see them.
--   * the pack tools that share a stock tool (rope, shovel, pick, machete, scythe, crowbar) call the stock tool function of the base
--     actions library (onUseRope ...); a base without that function leaves the tool a plain item.
-- The Cursed Chest pieces: cursedchest.lua asks ChaosItemPacks.rollChest. The uniques: loot.lua (pair = 100 entries).
ChaosItemPacks = ChaosItemPacks or dofile("data/lib/chaos_item_packs.lua")

ChaosItemPackLoot = ChaosItemPackLoot or {}

-- the rows of this server: hunt monsters and bosses of bounty_pool.lua, the boss sources of the equipment sets
function ChaosItemPackLoot.rows()
	local okPool, pool = pcall(dofile, "data/scripts/chaos/bounty_pool.lua")
	pool = okPool and pool or {}
	local G = ChaosGearSets
	if not G then
		local okG, g = pcall(dofile, "data/lib/chaos_gear_sets.lua")
		G = okG and g or nil
	end
	return ChaosItemPacks.lootRows(ChaosItemPacks.huntMonsters(pool),
		ChaosItemPacks.bosses(pool, ChaosItemPacks.gearSetBosses(G)))
end

-- adds the loot rows once per server run; returns added, skipped (0, 0 while the gate is shut)
function ChaosItemPackLoot.addAll(rows)
	if ChaosItemPackLoot.done or not ChaosItemPacks.PAIR100 then
		return 0, 0
	end
	local added, skipped, missing = 0, 0, {}
	for _, row in ipairs(rows or ChaosItemPackLoot.rows()) do
		local mon, id, chance = row[1], row[2], row[3]
		local mt = MonsterType(mon)
		local it = ItemType(id)
		if mt and it and it:getId() == id then
			local loot = Loot()
			loot:setId(id)
			loot:setChance(chance)
			loot:setMaxCount(1)
			if mt:addLoot(loot) then
				added = added + 1
			else
				skipped = skipped + 1
			end
		else
			skipped = skipped + 1
			local why = mt and ("no item " .. id) or "no such monster"
			if not missing[mon .. why] then
				missing[mon .. why] = true
				print(string.format("[Chaos item packs] loot of %s skipped: %s", mon, why))
			end
		end
	end
	ChaosItemPackLoot.done = true
	return added, skipped
end

local startup = GlobalEvent("ChaosItemPackLoot")
function startup.onStartup()
	if not ChaosItemPacks.PAIR100 then
		return true
	end
	local added, skipped = ChaosItemPackLoot.addAll()
	print(string.format("[Chaos item packs] %d loot rows added to the monster types (%d skipped)", added, skipped))
	return true
end
startup:register()

-- the pack tools: one action per stock tool function, registered only behind the gate
if ChaosItemPacks.PAIR100 and Action then
	for action, ids in pairs(ChaosItemPacks.tools()) do
		local fname = ChaosItemPacks.toolFunction[action]
		if fname then
			local a = Action()
			function a.onUse(player, item, fromPosition, target, toPosition, isHotkey)
				local f = rawget(_G, fname)
				if type(f) ~= "function" then
					return false
				end
				return f(player, item, fromPosition, target, toPosition, isHotkey)
			end
			for _, id in ipairs(ids) do
				a:id(id)
			end
			a:allowFarUse(false)
			a:register()
		end
	end
end
