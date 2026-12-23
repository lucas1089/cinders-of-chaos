-- vaultkeys.lua: the keys of client pairs 108 and 113 open Cursed Chests (O1104; numbers vaultkeys_config.lua, rules vaultkeys_core.lua,
-- server/README.md "Vault keys"). The bonus is given by cursedchest.lua (CC.useKey, CC.giveLoot). No storage key, no opcode.
-- Assumed engine API (TFS 1.4): Action, GlobalEvent, MonsterType.
if not Chaos then
	dofile("data/scripts/chaos/chaos_constants.lua")
end
if not Chaos.t then
	dofile("data/scripts/chaos/i18n_core.lua")
end
ChaosItemPacks = ChaosItemPacks or dofile("data/lib/chaos_item_packs.lua")
local cfg = dofile("data/scripts/chaos/vaultkeys_config.lua")
local K = dofile("data/scripts/chaos/vaultkeys_core.lua")
local keys = K.byId(cfg)
local MonsterLoot = dofile("data/lib/chaos_monster_loot.lua")

if cfg.enabled and (ChaosItemPacks.recorded or 0) >= cfg.pair then
	local use = Action()
	function use.onUse(player, item, fromPosition, target, toPosition, isHotkey)
		local key = keys[item:getId()]
		if not key or not ChaosCursedChest or not ChaosCursedChest.useKey then
			return false
		end
		ChaosCursedChest.useKey(player, item, key, cfg.radius)
		return true
	end
	for id in pairs(keys) do
		use:id(id)
	end
	use:register()

	local startup = GlobalEvent("ChaosVaultKeyLoot")
	function startup.onStartup()
		local added, skipped = MonsterLoot.add("vault keys",
			K.lootRows(cfg, ChaosItemPacks.huntMonsters(dofile("data/scripts/chaos/bounty_pool.lua"))))
		print(string.format("[Chaos vault keys] %d loot rows added (%d skipped)", added, skipped))
		return true
	end
	startup:register()
end
