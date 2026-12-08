-- Item fusion allowlist (item_fusion_config.lua; patch_base_fusion_allowlist.py; server/README.md "Item fusion allowlist (O310)").
-- Plain table, loaded by the base script scripts/customs/item_fusion/item_fusion.lua with
--     dofile("data/scripts/chaos/item_fusion_config.lua")
-- Lua 5.1 / LuaJIT and Lua 5.3 compatible.
--
-- Owner decision 2026-10-29: limit item fusion (opcode 67) to a list of ids. Without it the server fused any 3 identical
-- items a player held, cheap equipment too, for an Upgrade Rune v1-v4.
--
-- How the list was chosen: the base script names the items its fusion is designed for in its clientToServerMapping
-- table (194 equipment pieces: late-game weapons, armor, shields, boots, spellbooks, rods). The base client has no
-- fusion window in its modules to read an offer list from, so that table is the only statement of intent and the
-- narrowest sensible set. The keys are CLIENT ids, as the client sends them in "clientId". Not listed, so refused:
-- every other item, and the server-side ids the table maps to (a client naming one of those is refused too).
-- The Upgrade and Rarity Remover branch of the base script (non-equipment input) is unreachable with this list:
-- every id here is equipment.
-- To allow another item, add its client id here (and, if its server id differs, the base mapping), then restart.
-- The boss trophies 60301-60342 (O932, trophies.lua) are not on this list on purpose: three of a grade fuse into the next
-- grade in the Trophies tab of the hideout, with the same plain-copy rule (item_fusion_core.lua ChaosItemFusion.take).
return {
	clientIds = {
		[3079] = true, -- Boots of Haste
		[3281] = true, -- Giant Sword
		[3296] = true, -- Warlord Sword
		[3302] = true, -- Dragon Lance
		[3313] = true, -- Obsidian Lance
		[3318] = true, -- Knight Axe
		[3320] = true, -- Fire Axe
		[3334] = true, -- Pharaoh Sword
		[3335] = true, -- Twin Axe
		[3339] = true, -- Djin Blade
		[3360] = true, -- Golden Armor
		[3364] = true, -- Golden Legs
		[3366] = true, -- Magic Plate Armor
		[3369] = true, -- Warrior Helmet
		[3370] = true, -- Knight Armor
		[3371] = true, -- Knight Legs
		[3381] = true, -- Crown Armor
		[3382] = true, -- Crown Legs
		[3385] = true, -- Crown Helmet
		[3386] = true, -- Dragon Scale Mail
		[3391] = true, -- Crusader Helmet
		[3392] = true, -- Royal Helmet
		[3414] = true, -- Mastermind Shield
		[3416] = true, -- Dragon Shield
		[3418] = true, -- Bonelord Shield
		[3419] = true, -- Crown Shield
		[3420] = true, -- Demon Shield
		[3422] = true, -- Great Shield
		[3428] = true, -- Tower Shield
		[3434] = true, -- Vampire Shield
		[3436] = true, -- Medusa Shield
		[3554] = true, -- Steel Boots
		[3555] = true, -- Golden Boots
		[3567] = true, -- Blue Robe
		[5741] = true, -- Skull helmet
		[6553] = true, -- Ruthless Axe
		[7382] = true, -- Demonrage Sword
		[7383] = true, -- Relic Sword
		[7384] = true, -- Mustic Blade
		[7386] = true, -- Mercenary Sword
		[7388] = true, -- Vile Axe
		[7389] = true, -- Heroic Axe
		[7390] = true, -- Justice Seeker
		[7391] = true, -- Thaian Sword
		[7392] = true, -- Orcish Maul
		[7402] = true, -- Dragon Slayer
		[7403] = true, -- Berserker
		[7404] = true, -- Assassin Dagger
		[7405] = true, -- Havoc Blade
		[7406] = true, -- Blacksteel Sword
		[7407] = true, -- Haunted Blade
		[7408] = true, -- Wyvern Fang
		[7409] = true, -- Northern Star
		[7411] = true, -- Ornamented Axe
		[7412] = true, -- Butchers Axe
		[7413] = true, -- Titan Axe
		[7414] = true, -- Abyss Hammer
		[7415] = true, -- Cranial Basher
		[7416] = true, -- Bloody Edge
		[7417] = true, -- Runed Sword
		[7418] = true, -- Nightmare Blade
		[7419] = true, -- Dreaded cleaver
		[7420] = true, -- Reaper's Axe
		[7421] = true, -- Onyx Flail
		[7422] = true, -- Jade Hammer
		[7423] = true, -- Skullcrusher
		[7424] = true, -- Lunar Staff
		[7426] = true, -- Amber Staff
		[7427] = true, -- Chaos Mace
		[7428] = true, -- Bonebreaker
		[7429] = true, -- Blessed Sceptre
		[7430] = true, -- Dragonbone Staff
		[7431] = true, -- Demonbone
		[7433] = true, -- Ravenwing
		[7434] = true, -- Royal Axe
		[7435] = true, -- Impaler
		[7436] = true, -- Angelic Axe
		[7437] = true, -- Sapphire Hammer
		[7438] = true, -- Elvish Bow
		[7451] = true, -- Shadow Sceptre
		[7452] = true, -- Spiked Squelcher
		[7454] = true, -- Glorious Axe
		[7455] = true, -- Mythril Axe
		[7456] = true, -- Noble Axe
		[811] = true, -- Terra Mantle
		[812] = true, -- Terra Legs
		[813] = true, -- Terra Boots
		[818] = true, -- Magma Boots
		[819] = true, -- Glacier Shoes
		[820] = true, -- Lightning Boots
		[821] = true, -- Magma Legs
		[822] = true, -- Lightning Pants
		[823] = true, -- Glacier Kilt
		[824] = true, -- Glacier Robe
		[825] = true, -- Lightning Robe
		[826] = true, -- Magma Coat
		[827] = true, -- Magma Monocle
		[828] = true, -- Lightning Headband
		[829] = true, -- Glacier Mask
		[830] = true, -- Terra Hood
		[8026] = true, -- Warsinger Bow
		[8027] = true, -- Composite Bow
		[8029] = true, -- Silkweaver bow
		[8037] = true, -- Dark Lords cape
		[8038] = true, -- Robe of the ice queen
		[8039] = true, -- Dragon robe
		[8040] = true, -- Velvet mantle
		[8041] = true, -- Greenwood Coat
		[8043] = true, -- Focus cape
		[8049] = true, -- Lavos Armor
		[8050] = true, -- Crystalline Armor
		[8051] = true, -- Voltage Armor
		[8052] = true, -- Swamplair Armor
		[8053] = true, -- Fireborn giant armor
		[8054] = true, -- Earthborn giant armor
		[8055] = true, -- Windborn colossus armor
		[8056] = true, -- Oceanborn leviathan armor
		[8057] = true, -- Divine Plate
		[8058] = true, -- Molten Plate
		[8059] = true, -- Frozen Plate
		[8060] = true, -- Master Archers Armor
		[8061] = true, -- Skullcracker Armor
		[8062] = true, -- Robe of the underworld
		[8063] = true, -- Paladin armor
		[8072] = true, -- Spellbook of enlightenment
		[8073] = true, -- Spellbook of warding
		[8074] = true, -- Spellbook of mind control
		[8075] = true, -- Spellbook of lost souls
		[8098] = true, -- Demonwing Axe
		[8099] = true, -- Dark trinity mace
		[8100] = true, -- Obsidian truncheon
		[8101] = true, -- The Stomper
		[8862] = true, -- Yalahari Armor
		[8863] = true, -- Yalahari Legs
		[8864] = true, -- Yalahari Mask
		[10200] = true, -- Crystal Boots
		[10201] = true, -- Dragon Scale Boots
		[10323] = true, -- Guardian Boots
		[10384] = true, -- Zaoan Armor
		[10385] = true, -- Zaoan Helmet
		[10386] = true, -- Zaoan Shoes
		[10387] = true, -- Zaoan Legs
		[10388] = true, -- Drakinata
		[10389] = true, -- Sai
		[10390] = true, -- Zaoan Sword
		[10391] = true, -- Drachaku
		[10392] = true, -- Twin Hooks
		[10438] = true, -- Spellweavers robe
		[10439] = true, -- Zaoan robe
		[11651] = true, -- Elite Draken mail
		[11657] = true, -- Twiceslicer
		[11686] = true, -- Royal draken mail
		[11687] = true, -- Royal Scale Robe
		[11688] = true, -- Shield of Corruption
		[11689] = true, -- Elite draken helmet
		[11693] = true, -- Blade of Corruption
		[12731] = true, -- Shimmer Sword
		[12733] = true, -- Shimmer Bow
		[13991] = true, -- Deepling Axe
		[13993] = true, -- Ornate Chestplate
		[13994] = true, -- Depth Lorica
		[13995] = true, -- Depth Galea
		[13996] = true, -- Depth Ocrea
		[13997] = true, -- Depth Calcei
		[13999] = true, -- Ornate Legs
		[14000] = true, -- Ornate Shield
		[14001] = true, -- Ornate Mace
		[14040] = true, -- Warriors Axe
		[14042] = true, -- Warriors Shield
		[14043] = true, -- Guardian Axe
		[14086] = true, -- Calopteryx Cape
		[14087] = true, -- Grasshopper Legs
		[14088] = true, -- Carapace Shield
		[14089] = true, -- Hive Scythe
		[14246] = true, -- Hive Bow
		[14247] = true, -- Ornate Crossbow
		[14250] = true, -- Deepling Squelcher
		[14769] = true, -- Spellbook of ancient arcana
		[16107] = true, -- Spellbook of vigilance
		[16160] = true, -- Crystalline Sword
		[16161] = true, -- Crystalline Axe
		[16162] = true, -- Mycological mace
		[16163] = true, -- Crystal Crossbow
		[16164] = true, -- Mycological Bow
		[19358] = true, -- Albino Plate
		[21981] = true, -- Oriental Shoes
		[22726] = true, -- Rift Shield
		[22727] = true, -- Rift Lance
		[22866] = true, -- Rift Bow
		[22867] = true, -- Rift Crossbow
		[8094] = true, -- Wand of Vodoo
		[3071] = true, -- Wand of Inferno
		[8082] = true, -- Underworld Rod
		[8084] = true, -- Springsprout Rod
	},
}
