-- Chaos unique items: global ChaosUniqueItems consumed by data/scripts/chaos/loot.lua (contract: LOOT.md).
-- Each unique is a normal copy of a base item that gets its own name, description and stats as item attributes when
-- it is created (ChaosMakeUnique below, data in chaos_unique_specs.lua generated from data/items/chaos_items.xml).
-- items.xml is NOT changed: stock monsters, shops and scripts find items by their stock names.
-- chance = per 10000 per kill BEFORE the tier multiplier in loot_config.lua (magic x1, rare x2, legendary x4, boss x6;
-- normal-tier kills never drop uniques). So chance 8 on a legendary monster = 32 per 10000 = 0.32%.
-- The boss-only entries also list the five world bosses (worldboss.lua): corpse drop through loot.lua, and the same
-- pool is used for the world boss participation reward (Chaos.worldBoss.reward.uniqueChance).
-- season = <id>: a season unique (season_config.lua): during that season it drops only for that season's characters,
-- before it for nobody, after it for everyone (season.lua ChaosSeason.uniqueBlocked, asked by loot.lua).
-- Edit freely, it is plain Lua.
-- effect names the base scripts use and the engine lacks (chaos_effect_compat.lua): before any other script

-- the text in the player's language (Chaos.t, i18n_core.lua); English where the helper is not loaded (unit tests)
local function tr(player, key, ...)
	if Chaos and Chaos.t then
		return Chaos.t(player, key, ...)
	end
	if select("#", ...) > 0 then
		return string.format(key, ...)
	end
	return key
end
dofile("data/lib/chaos_effect_compat.lua")

ChaosUniqueItems = {
	{ name = "Nightfang Katana", id = 2412, minTier = "magic", chance = 4, level = 60, slot = "sword",
	  bossOnly = false, monsters = {"Phantom Shade", "Shadowgeist", "Nightdweller", "Abyssal Shadowfiend", "Lost Soul", "Nightstalker", "Death Mage", "Lich", "Vampire", "Banshee", "Ghoul", "Grim Reaper", "Undead Dragon", "Demon Skeleton", "Betrayed Wraith", "Blightwalker"} },
	{ name = "Lichfang Staff", id = 3961, minTier = "magic", chance = 4, level = 70, slot = "club",
	  bossOnly = false, monsters = {"Warlock", "Lich", "Dark Torturer", "Infernalist", "Necromancer", "Priestess", "Death Mage", "Vampire", "Banshee", "Ghoul", "Grim Reaper", "Undead Dragon", "Demon Skeleton", "Betrayed Wraith", "Blightwalker"} },
	{ name = "Bonelord's Gaze", id = 3972, minTier = "magic", chance = 4, level = 60, slot = "head",
	  bossOnly = false, monsters = {"Bonelord", "Elder Bonelord", "Skeleton Warrior", "Demon Skeleton", "Lich", "Undead Gladiator", "Crypt Shambler", "Warlock", "Dark Torturer", "Infernalist", "Necromancer", "Priestess", "Death Mage"} },
	{ name = "Gallowsbolt Crossbow", id = 8849, minTier = "magic", chance = 4, level = 60, slot = "distance",
	  bossOnly = false, monsters = {"Bonelord", "Elder Bonelord", "Skeleton Warrior", "Demon Skeleton", "Lich", "Undead Gladiator", "Crypt Shambler", "Juggernaut", "Behemoth", "Minotaur", "Orc Warlord", "Destroyer", "Dragon Lord", "Hand of Cursed Fate"} },
	{ name = "Pall of Skulls", id = 10296, minTier = "magic", chance = 4, level = 60, slot = "body",
	  bossOnly = false, monsters = {"Bonelord", "Elder Bonelord", "Skeleton Warrior", "Demon Skeleton", "Lich", "Undead Gladiator", "Crypt Shambler", "Vampire", "Banshee", "Ghoul", "Grim Reaper", "Undead Dragon", "Betrayed Wraith", "Blightwalker"} },
	{ name = "Carrion Scarab Amulet", id = 11374, minTier = "magic", chance = 6, level = 50, slot = "necklace",
	  bossOnly = false, monsters = {"Lich", "Vampire", "Banshee", "Ghoul", "Grim Reaper", "Undead Dragon", "Demon Skeleton", "Betrayed Wraith", "Blightwalker", "Bonelord", "Elder Bonelord", "Skeleton Warrior", "Undead Gladiator", "Crypt Shambler"} },
	{ name = "Hellspear of the Damned", id = 19390, minTier = "magic", chance = 6, level = 50, slot = "distance",
	  bossOnly = false, monsters = {"Demon", "Hellhound", "Fire Devil", "Hellfire Fighter", "Diabolic Imp", "Hellspawn", "Defiler", "Destroyer", "Massive Fire Elemental", "Dragon Lord", "Blazebringer"} },
	{ name = "Hornbinder Ring", id = 21693, minTier = "magic", chance = 6, level = 60, slot = "ring",
	  bossOnly = false, monsters = {"Juggernaut", "Behemoth", "Minotaur", "Orc Warlord", "Destroyer", "Dragon Lord", "Hand of Cursed Fate", "Demon", "Hellhound", "Fire Devil", "Hellfire Fighter", "Diabolic Imp", "Hellspawn", "Defiler"} },
	{ name = "Widowmaker", id = 22690, minTier = "magic", chance = 6, level = 40, slot = "sword", season = 1,
	  bossOnly = false, monsters = {"Phantom Shade", "Shadowgeist", "Nightdweller", "Abyssal Shadowfiend", "Lost Soul", "Nightstalker", "Death Mage", "Bonelord", "Elder Bonelord", "Skeleton Warrior", "Demon Skeleton", "Lich", "Undead Gladiator", "Crypt Shambler"} },
	{ name = "Ring of the Last Ember", id = 41640, minTier = "rare", chance = 5, level = 70, slot = "ring",
	  bossOnly = false, monsters = {"Hellfire Fighter", "Fire Devil", "Massive Fire Elemental", "Hellhound", "Dragon Lord", "Blazebringer", "Phantom Shade", "Shadowgeist", "Nightdweller", "Abyssal Shadowfiend", "Lost Soul", "Nightstalker", "Death Mage"} },
	{ name = "Executioner's Reckoning", id = 2440, minTier = "rare", chance = 5, level = 80, slot = "axe",
	  bossOnly = false, monsters = {"Juggernaut", "Behemoth", "Minotaur", "Orc Warlord", "Destroyer", "Dragon Lord", "Hand of Cursed Fate", "Demon", "Hellhound", "Fire Devil", "Hellfire Fighter", "Diabolic Imp", "Hellspawn", "Defiler"} },
	{ name = "Hornsworn Helm", id = 2496, minTier = "rare", chance = 5, level = 70, slot = "head",
	  bossOnly = false, monsters = {"Demon", "Hellhound", "Fire Devil", "Hellfire Fighter", "Diabolic Imp", "Hellspawn", "Defiler", "Destroyer", "Juggernaut", "Behemoth", "Minotaur", "Orc Warlord", "Dragon Lord", "Hand of Cursed Fate"}, set = "embers" },
	{ name = "Emberwarden", id = 3975, minTier = "rare", chance = 5, level = 90, slot = "shield",
	  bossOnly = false, monsters = {"Hellfire Fighter", "Fire Devil", "Massive Fire Elemental", "Hellhound", "Dragon Lord", "Blazebringer", "Demon", "Diabolic Imp", "Hellspawn", "Defiler", "Destroyer"}, set = "embers" },
	{ name = "Bonegrinder", id = 7379, minTier = "rare", chance = 6, level = 90, slot = "club",
	  bossOnly = false, monsters = {"Bonelord", "Elder Bonelord", "Skeleton Warrior", "Demon Skeleton", "Lich", "Undead Gladiator", "Crypt Shambler", "Juggernaut", "Behemoth", "Minotaur", "Orc Warlord", "Destroyer", "Dragon Lord", "Hand of Cursed Fate"} },
	{ name = "Cindermail Coat", id = 8892, minTier = "rare", chance = 5, level = 80, slot = "body",
	  bossOnly = false, monsters = {"Hellfire Fighter", "Fire Devil", "Massive Fire Elemental", "Hellhound", "Dragon Lord", "Blazebringer", "Demon", "Diabolic Imp", "Hellspawn", "Defiler", "Destroyer"}, set = "embers" },
	{ name = "Heart of Cinders", id = 41641, minTier = "rare", chance = 5, level = 80, slot = "necklace",
	  bossOnly = false, monsters = {"Hellfire Fighter", "Fire Devil", "Massive Fire Elemental", "Hellhound", "Dragon Lord", "Blazebringer", "Demon", "Diabolic Imp", "Hellspawn", "Defiler", "Destroyer"} },
	{ name = "Heartbleed Pendant", id = 41642, minTier = "rare", chance = 5, level = 90, slot = "necklace",
	  bossOnly = false, monsters = {"Demon", "Hellhound", "Fire Devil", "Hellfire Fighter", "Diabolic Imp", "Hellspawn", "Defiler", "Destroyer", "Lich", "Vampire", "Banshee", "Ghoul", "Grim Reaper", "Undead Dragon", "Demon Skeleton", "Betrayed Wraith", "Blightwalker"} },
	{ name = "Cinderclaw Band", id = 10314, minTier = "rare", chance = 5, level = 80, slot = "ring",
	  bossOnly = false, monsters = {"Hellfire Fighter", "Fire Devil", "Massive Fire Elemental", "Hellhound", "Dragon Lord", "Blazebringer", "Demon", "Diabolic Imp", "Hellspawn", "Defiler", "Destroyer"}, set = "embers" },
	{ name = "Widow's Last Vow", id = 10510, minTier = "rare", chance = 4, level = 90, slot = "ring",
	  bossOnly = false, monsters = {"Lich", "Vampire", "Banshee", "Ghoul", "Grim Reaper", "Undead Dragon", "Demon Skeleton", "Betrayed Wraith", "Blightwalker", "Phantom Shade", "Shadowgeist", "Nightdweller", "Abyssal Shadowfiend", "Lost Soul", "Nightstalker", "Death Mage"} },
	{ name = "Bloodmoon Edge", id = 11395, minTier = "rare", chance = 6, level = 90, slot = "sword",
	  bossOnly = false, monsters = {"Demon", "Hellhound", "Fire Devil", "Hellfire Fighter", "Diabolic Imp", "Hellspawn", "Defiler", "Destroyer", "Juggernaut", "Behemoth", "Minotaur", "Orc Warlord", "Dragon Lord", "Hand of Cursed Fate"} },
	{ name = "Gorecleaver", id = 11426, minTier = "rare", chance = 5, level = 70, slot = "sword",
	  bossOnly = false, monsters = {"Juggernaut", "Behemoth", "Minotaur", "Orc Warlord", "Destroyer", "Dragon Lord", "Hand of Cursed Fate", "Lich", "Vampire", "Banshee", "Ghoul", "Grim Reaper", "Undead Dragon", "Demon Skeleton", "Betrayed Wraith", "Blightwalker"} },
	{ name = "Riftcaller", id = 13760, minTier = "rare", chance = 5, level = 80, slot = "wand", season = 1,
	  bossOnly = false, monsters = {"Warlock", "Lich", "Dark Torturer", "Infernalist", "Necromancer", "Priestess", "Death Mage", "Phantom Shade", "Shadowgeist", "Nightdweller", "Abyssal Shadowfiend", "Lost Soul", "Nightstalker"} },
	{ name = "Hellspite Arbalest", id = 16111, minTier = "rare", chance = 5, level = 100, slot = "distance", season = 1,
	  bossOnly = false, monsters = {"Demon", "Hellhound", "Fire Devil", "Hellfire Fighter", "Diabolic Imp", "Hellspawn", "Defiler", "Destroyer", "Massive Fire Elemental", "Dragon Lord", "Blazebringer"} },
	{ name = "Tome of Whispers", id = 22474, minTier = "rare", chance = 4, level = 100, slot = "shield",
	  bossOnly = false, monsters = {"Warlock", "Lich", "Dark Torturer", "Infernalist", "Necromancer", "Priestess", "Death Mage", "Phantom Shade", "Shadowgeist", "Nightdweller", "Abyssal Shadowfiend", "Lost Soul", "Nightstalker"} },
	{ name = "Gorehammer", id = 23590, minTier = "rare", chance = 5, level = 100, slot = "club",
	  bossOnly = false, monsters = {"Juggernaut", "Behemoth", "Minotaur", "Orc Warlord", "Destroyer", "Dragon Lord", "Hand of Cursed Fate", "Demon", "Hellhound", "Fire Devil", "Hellfire Fighter", "Diabolic Imp", "Hellspawn", "Defiler"} },
	{ name = "Shroud of the Hollow Wood", id = 27228, minTier = "rare", chance = 4, level = 90, slot = "body",
	  bossOnly = false, monsters = {"Phantom Shade", "Shadowgeist", "Nightdweller", "Abyssal Shadowfiend", "Lost Soul", "Nightstalker", "Death Mage", "Warlock", "Lich", "Dark Torturer", "Infernalist", "Necromancer", "Priestess"} },
	{ name = "Mortis Cowl", id = 27231, minTier = "rare", chance = 5, level = 100, slot = "head", season = 1,
	  bossOnly = false, monsters = {"Phantom Shade", "Shadowgeist", "Nightdweller", "Abyssal Shadowfiend", "Lost Soul", "Nightstalker", "Death Mage", "Lich", "Vampire", "Banshee", "Ghoul", "Grim Reaper", "Undead Dragon", "Demon Skeleton", "Betrayed Wraith", "Blightwalker"} },
	{ name = "Maw Treads", id = 27288, minTier = "rare", chance = 5, level = 70, slot = "feet",
	  bossOnly = false, monsters = {"Demon", "Hellhound", "Fire Devil", "Hellfire Fighter", "Diabolic Imp", "Hellspawn", "Defiler", "Destroyer", "Bonelord", "Elder Bonelord", "Skeleton Warrior", "Demon Skeleton", "Lich", "Undead Gladiator", "Crypt Shambler"} },
	{ name = "Wraithplate", id = 27295, minTier = "rare", chance = 5, level = 100, slot = "body",
	  bossOnly = false, monsters = {"Phantom Shade", "Shadowgeist", "Nightdweller", "Abyssal Shadowfiend", "Lost Soul", "Nightstalker", "Death Mage", "Lich", "Vampire", "Banshee", "Ghoul", "Grim Reaper", "Undead Dragon", "Demon Skeleton", "Betrayed Wraith", "Blightwalker"} },
	{ name = "Bloodstep Boots", id = 27647, minTier = "rare", chance = 5, level = 80, slot = "feet",
	  bossOnly = false, monsters = {"Hellfire Fighter", "Fire Devil", "Massive Fire Elemental", "Hellhound", "Dragon Lord", "Blazebringer", "Juggernaut", "Behemoth", "Minotaur", "Orc Warlord", "Destroyer", "Hand of Cursed Fate"}, set = "embers" },
	{ name = "Emberveil Greaves", id = 27692, minTier = "rare", chance = 5, level = 80, slot = "legs",
	  bossOnly = false, monsters = {"Hellfire Fighter", "Fire Devil", "Massive Fire Elemental", "Hellhound", "Dragon Lord", "Blazebringer", "Demon", "Diabolic Imp", "Hellspawn", "Defiler", "Destroyer"}, set = "embers" },
	{ name = "Nightshade Leggings", id = 27693, minTier = "rare", chance = 5, level = 90, slot = "legs",
	  bossOnly = false, monsters = {"Phantom Shade", "Shadowgeist", "Nightdweller", "Abyssal Shadowfiend", "Lost Soul", "Nightstalker", "Death Mage", "Warlock", "Lich", "Dark Torturer", "Infernalist", "Necromancer", "Priestess"} },
	{ name = "Crown of Cinders", id = 7462, minTier = "legendary", chance = 8, level = 100, slot = "head",
	  bossOnly = false, monsters = {"Hellfire Fighter", "Fire Devil", "Massive Fire Elemental", "Hellhound", "Dragon Lord", "Blazebringer", "Juggernaut", "Behemoth", "Minotaur", "Orc Warlord", "Destroyer", "Hand of Cursed Fate"} },
	{ name = "Soulreaper", id = 8209, minTier = "legendary", chance = 9, level = 120, slot = "sword",
	  bossOnly = false, monsters = {"Demon", "Hellhound", "Fire Devil", "Hellfire Fighter", "Diabolic Imp", "Hellspawn", "Defiler", "Destroyer", "Lich", "Vampire", "Banshee", "Ghoul", "Grim Reaper", "Undead Dragon", "Demon Skeleton", "Betrayed Wraith", "Blightwalker"} },
	{ name = "Harvester of Sorrows", id = 10301, minTier = "legendary", chance = 8, level = 100, slot = "sword",
	  bossOnly = false, monsters = {"Lich", "Vampire", "Banshee", "Ghoul", "Grim Reaper", "Undead Dragon", "Demon Skeleton", "Betrayed Wraith", "Blightwalker", "Phantom Shade", "Shadowgeist", "Nightdweller", "Abyssal Shadowfiend", "Lost Soul", "Nightstalker", "Death Mage"} },
	{ name = "Obsidian Aegis", id = 10318, minTier = "legendary", chance = 8, level = 110, slot = "shield",
	  bossOnly = false, monsters = {"Demon", "Hellhound", "Fire Devil", "Hellfire Fighter", "Diabolic Imp", "Hellspawn", "Defiler", "Destroyer", "Juggernaut", "Behemoth", "Minotaur", "Orc Warlord", "Dragon Lord", "Hand of Cursed Fate"} },
	{ name = "Tear of the Void", id = 24851, minTier = "legendary", chance = 7, level = 100, slot = "necklace",
	  bossOnly = false, monsters = {"Phantom Shade", "Shadowgeist", "Nightdweller", "Abyssal Shadowfiend", "Lost Soul", "Nightstalker", "Death Mage", "Warlock", "Lich", "Dark Torturer", "Infernalist", "Necromancer", "Priestess"} },
	{ name = "Mawmaker", id = 25418, minTier = "legendary", chance = 8, level = 110, slot = "club",
	  bossOnly = false, monsters = {"Demon", "Hellhound", "Fire Devil", "Hellfire Fighter", "Diabolic Imp", "Hellspawn", "Defiler", "Destroyer", "Juggernaut", "Behemoth", "Minotaur", "Orc Warlord", "Dragon Lord", "Hand of Cursed Fate"} },
	{ name = "Voidwalker Boots", id = 26133, minTier = "legendary", chance = 7, level = 100, slot = "feet",
	  bossOnly = false, monsters = {"Phantom Shade", "Shadowgeist", "Nightdweller", "Abyssal Shadowfiend", "Lost Soul", "Nightstalker", "Death Mage", "Demon", "Hellhound", "Fire Devil", "Hellfire Fighter", "Diabolic Imp", "Hellspawn", "Defiler", "Destroyer"} },
	{ name = "Doomtide Longbow", id = 27230, minTier = "legendary", chance = 8, level = 110, slot = "distance",
	  bossOnly = false, monsters = {"Lich", "Vampire", "Banshee", "Ghoul", "Grim Reaper", "Undead Dragon", "Demon Skeleton", "Betrayed Wraith", "Blightwalker", "Phantom Shade", "Shadowgeist", "Nightdweller", "Abyssal Shadowfiend", "Lost Soul", "Nightstalker", "Death Mage"} },
	{ name = "Mortis Shroud", id = 27232, minTier = "legendary", chance = 7, level = 110, slot = "body",
	  bossOnly = false, monsters = {"Warlock", "Lich", "Dark Torturer", "Infernalist", "Necromancer", "Priestess", "Death Mage", "Vampire", "Banshee", "Ghoul", "Grim Reaper", "Undead Dragon", "Demon Skeleton", "Betrayed Wraith", "Blightwalker"} },
	{ name = "Voidscale Legguards", id = 28020, minTier = "legendary", chance = 7, level = 130, slot = "legs",
	  bossOnly = false, monsters = {"Demon", "Hellhound", "Fire Devil", "Hellfire Fighter", "Diabolic Imp", "Hellspawn", "Defiler", "Destroyer", "Bonelord", "Elder Bonelord", "Skeleton Warrior", "Demon Skeleton", "Lich", "Undead Gladiator", "Crypt Shambler"} },
	{ name = "Soulshackle Scepter", id = 29571, minTier = "legendary", chance = 7, level = 120, slot = "wand",
	  bossOnly = false, monsters = {"Warlock", "Lich", "Dark Torturer", "Infernalist", "Necromancer", "Priestess", "Death Mage", "Vampire", "Banshee", "Ghoul", "Grim Reaper", "Undead Dragon", "Demon Skeleton", "Betrayed Wraith", "Blightwalker"} },
	-- the Monk's legendary fist weapon: its base item (36659, "pyre saint's grasp") is a fist weapon of its own
	-- (server/tools/install_fist_weapons.py); it is in no shop and no loot table, so it is only ever found as this unique
	{ name = "Grasp of the Pyre Saint", id = 36659, minTier = "legendary", chance = 8, level = 650, slot = "fist",
	  bossOnly = false, monsters = {"Inferno Juggernaut", "Nightflare Dreadknight", "Orclops Ravager", "Grindmaw the Mauler", "Royal Man", "Grove Keeper", "Garack", "Dreamgorger"} },
	{ name = "Cinderbrand Axe", id = 8925, minTier = "boss", chance = 20, level = 130, slot = "axe",
	  bossOnly = true, monsters = {"Moloveth", "Vharagoth", "Morgashal", "Vhalkareth", "Ghorzuul", "Ashvoran", "The Spawnmother",
	    "Kaelgor the Infernal Warlord", "Skaldra the Rime Queen", "The Rotmother", "Nyxareth the Void Archon", "Vharok the Blood Colossus"} },
	{ name = "Fangs of the Ninth Circle", id = 24790, minTier = "boss", chance = 20, level = 120, slot = "necklace",
	  bossOnly = true, monsters = {"Moloveth", "Vharagoth", "Morgashal", "Vhalkareth", "Ghorzuul", "Ashvoran", "The Spawnmother",
	    "Kaelgor the Infernal Warlord", "Skaldra the Rime Queen", "The Rotmother", "Nyxareth the Void Archon", "Vharok the Blood Colossus"} },
	{ name = "Visage of the Pale King", id = 27675, minTier = "boss", chance = 20, level = 120, slot = "head",
	  bossOnly = true, monsters = {"Moloveth", "Vharagoth", "Morgashal", "Vhalkareth", "Ghorzuul", "Ashvoran", "The Spawnmother",
	    "Kaelgor the Infernal Warlord", "Skaldra the Rime Queen", "The Rotmother", "Nyxareth the Void Archon", "Vharok the Blood Colossus"} },
	{ name = "Duskweaver Wand", id = 29866, minTier = "boss", chance = 20, level = 140, slot = "wand",
	  bossOnly = true, monsters = {"Moloveth", "Vharagoth", "Morgashal", "Vhalkareth", "Ghorzuul", "Ashvoran", "The Spawnmother",
	    "Kaelgor the Infernal Warlord", "Skaldra the Rime Queen", "The Rotmother", "Nyxareth the Void Archon", "Vharok the Blood Colossus"} },
	{ name = "Veil of the Wraith", id = 29868, minTier = "boss", chance = 20, level = 120, slot = "ring",
	  bossOnly = true, monsters = {"Moloveth", "Vharagoth", "Morgashal", "Vhalkareth", "Ghorzuul", "Ashvoran", "The Spawnmother",
	    "Kaelgor the Infernal Warlord", "Skaldra the Rime Queen", "The Rotmother", "Nyxareth the Void Archon", "Vharok the Blood Colossus"} },
	-- the build archetype uniques (docs/BUILDS.md): each strengthens one archetype keystone (archetypes.lua reads the
	-- spec's `archetype` on the worn copy); Knuckles of the Unbound and Stormcaller Recurve also work without it
	{ name = "Pyreheart Mantle", id = 8881, minTier = "legendary", chance = 7, level = 150, slot = "body",
	  bossOnly = false, monsters = {"Hellfire Fighter", "Fire Devil", "Massive Fire Elemental", "Hellhound", "Dragon Lord", "Blazebringer", "Demon", "Diabolic Imp", "Hellspawn", "Defiler", "Destroyer"} },
	{ name = "Vein of the Unsated", id = 27652, minTier = "rare", chance = 5, level = 180, slot = "necklace",
	  bossOnly = false, monsters = {"Lich", "Vampire", "Banshee", "Ghoul", "Grim Reaper", "Undead Dragon", "Demon Skeleton", "Betrayed Wraith", "Blightwalker", "Juggernaut", "Behemoth", "Minotaur", "Orc Warlord", "Destroyer"} },
	{ name = "Spitethorn Bulwark", id = 15413, minTier = "legendary", chance = 7, level = 130, slot = "shield",
	  bossOnly = false, monsters = {"Juggernaut", "Behemoth", "Minotaur", "Orc Warlord", "Destroyer", "Dragon Lord", "Hand of Cursed Fate", "Demon", "Hellhound", "Fire Devil", "Hellfire Fighter"} },
	{ name = "Knuckles of the Unbound", id = 28023, minTier = "legendary", chance = 7, level = 400, slot = "ring",
	  bossOnly = false, monsters = {"Inferno Juggernaut", "Nightflare Dreadknight", "Orclops Ravager", "Grindmaw the Mauler", "Royal Man", "Grove Keeper", "Garack", "Dreamgorger"} },
	{ name = "Rotbloom Phial", id = 21691, minTier = "rare", chance = 5, level = 150, slot = "necklace",
	  bossOnly = false, monsters = {"Phantom Shade", "Shadowgeist", "Nightdweller", "Abyssal Shadowfiend", "Lost Soul", "Nightstalker", "Death Mage", "Bonelord", "Elder Bonelord", "Crypt Shambler"} },
	{ name = "Splintered Instant", id = 28049, minTier = "legendary", chance = 7, level = 400, slot = "ring",
	  bossOnly = false, monsters = {"Inferno Juggernaut", "Nightflare Dreadknight", "Orclops Ravager", "Grindmaw the Mauler", "Royal Man", "Grove Keeper", "Garack", "Dreamgorger"} },
	{ name = "Stormcaller Recurve", id = 8858, minTier = "rare", chance = 5, level = 70, slot = "distance",
	  bossOnly = false, monsters = {"Juggernaut", "Behemoth", "Minotaur", "Orc Warlord", "Destroyer", "Dragon Lord", "Hand of Cursed Fate", "Demon", "Hellhound", "Fire Devil", "Hellfire Fighter"} },
	{ name = "Shard of the Long Winter", id = 26756, minTier = "rare", chance = 5, level = 100, slot = "wand",
	  bossOnly = false, monsters = {"Warlock", "Lich", "Dark Torturer", "Infernalist", "Necromancer", "Priestess", "Death Mage", "Phantom Shade", "Shadowgeist", "Nightdweller"} },
	{ name = "Effigy Carver's Idol", id = 22423, minTier = "rare", chance = 5, level = 120, slot = "shield",
	  bossOnly = false, monsters = {"Warlock", "Lich", "Dark Torturer", "Infernalist", "Necromancer", "Priestess", "Death Mage", "Phantom Shade", "Shadowgeist", "Nightdweller"} },
	{ name = "Brand of the Ashen Choir", id = 18403, minTier = "rare", chance = 5, level = 150, slot = "head",
	  bossOnly = false, monsters = {"Hellfire Fighter", "Fire Devil", "Massive Fire Elemental", "Hellhound", "Dragon Lord", "Blazebringer", "Demon", "Diabolic Imp", "Hellspawn", "Defiler", "Destroyer"} },
	{ name = "Aetherbound Plate", id = 2466, minTier = "rare", chance = 5, level = 120, slot = "body",
	  bossOnly = false, monsters = {"Phantom Shade", "Shadowgeist", "Nightdweller", "Abyssal Shadowfiend", "Lost Soul", "Nightstalker", "Death Mage", "Bonelord", "Elder Bonelord", "Crypt Shambler"} },
	{ name = "Reliquary Censer", id = 27251, minTier = "legendary", chance = 7, level = 220, slot = "necklace",
	  bossOnly = false, monsters = {"Lich", "Vampire", "Banshee", "Ghoul", "Grim Reaper", "Undead Dragon", "Demon Skeleton", "Betrayed Wraith", "Blightwalker", "Juggernaut", "Behemoth", "Minotaur", "Orc Warlord", "Destroyer"} },
	-- the second round (2026-10-12): snares, vigils, Hollow Vessel; the snare and diadem uniques work without a keystone
	{ name = "Snarewalker Greaves", id = 28115, minTier = "rare", chance = 5, level = 120, slot = "feet",
	  bossOnly = false, monsters = {"Phantom Shade", "Shadowgeist", "Nightdweller", "Abyssal Shadowfiend", "Lost Soul", "Nightstalker", "Death Mage", "Bonelord", "Elder Bonelord", "Crypt Shambler"} },
	{ name = "Fusewright's Charm", id = 7890, minTier = "rare", chance = 5, level = 150, slot = "necklace",
	  bossOnly = false, monsters = {"Hellfire Fighter", "Fire Devil", "Massive Fire Elemental", "Hellhound", "Dragon Lord", "Blazebringer", "Demon", "Diabolic Imp", "Hellspawn", "Defiler", "Destroyer"} },
	{ name = "Choirmaster's Circlet", id = 27667, minTier = "legendary", chance = 7, level = 200, slot = "head",
	  bossOnly = false, monsters = {"Warlock", "Lich", "Dark Torturer", "Infernalist", "Necromancer", "Priestess", "Death Mage", "Phantom Shade", "Shadowgeist", "Nightdweller"} },
	{ name = "Oathkeeper's Standard", id = 15453, minTier = "legendary", chance = 7, level = 180, slot = "shield",
	  bossOnly = false, monsters = {"Juggernaut", "Behemoth", "Minotaur", "Orc Warlord", "Destroyer", "Dragon Lord", "Hand of Cursed Fate", "Demon", "Hellhound", "Fire Devil", "Hellfire Fighter"} },
	{ name = "Hollowglass Diadem", id = 27668, minTier = "legendary", chance = 7, level = 250, slot = "head",
	  bossOnly = false, monsters = {"Lich", "Vampire", "Banshee", "Ghoul", "Grim Reaper", "Undead Dragon", "Demon Skeleton", "Betrayed Wraith", "Blightwalker", "Juggernaut", "Behemoth", "Minotaur", "Orc Warlord", "Destroyer"} },
	{ name = "Stillheart Robe", id = 27390, minTier = "legendary", chance = 7, level = 300, slot = "body",
	  bossOnly = false, monsters = {"Inferno Juggernaut", "Nightflare Dreadknight", "Orclops Ravager", "Grindmaw the Mauler", "Royal Man", "Grove Keeper", "Garack", "Dreamgorger"} },
	-- leveling uniques (2026-10-23): low monsters, magic and better, higher odds than the rest (server/README.md
	-- "Leveling and endgame uniques"); equipLevel holds each copy to its level (chaos_unique_equip.lua)
	{ name = "Ashen Pilgrim's Blade", id = 10292, minTier = "magic", chance = 25, level = 12, slot = "sword",
	  bossOnly = false, monsters = {"Troll", "Orc", "Spider", "Wolf", "Skeleton", "Poison Spider", "Frost Troll", "Wasp", "Orc Spearman", "Dwarf", "Minotaur", "Orc Warrior", "Scorpion", "Larva", "Gutworm", "Dwarf Soldier"} },
	{ name = "Hatchet of the First Winter", id = 8601, minTier = "magic", chance = 25, level = 15, slot = "axe",
	  bossOnly = false, monsters = {"Troll", "Orc", "Spider", "Wolf", "Skeleton", "Poison Spider", "Frost Troll", "Wasp", "Orc Spearman", "Dwarf", "Minotaur", "Orc Warrior", "Scorpion", "Larva", "Gutworm", "Dwarf Soldier"} },
	{ name = "Tallow-Bell Mace", id = 10302, minTier = "magic", chance = 25, level = 15, slot = "club",
	  bossOnly = false, monsters = {"Troll", "Orc", "Spider", "Wolf", "Skeleton", "Poison Spider", "Frost Troll", "Wasp", "Orc Spearman", "Dwarf", "Minotaur", "Orc Warrior", "Scorpion", "Larva", "Gutworm", "Dwarf Soldier"} },
	{ name = "Fenwatch Longbow", id = 7438, minTier = "magic", chance = 25, level = 12, slot = "distance",
	  bossOnly = false, monsters = {"Troll", "Orc", "Spider", "Wolf", "Skeleton", "Poison Spider", "Frost Troll", "Wasp", "Orc Spearman", "Dwarf", "Minotaur", "Orc Warrior", "Scorpion", "Larva", "Gutworm", "Dwarf Soldier"} },
	{ name = "Cinder-Wick Wand", id = 23719, minTier = "magic", chance = 25, level = 10, slot = "wand",
	  bossOnly = false, monsters = {"Troll", "Orc", "Spider", "Wolf", "Skeleton", "Poison Spider", "Frost Troll", "Wasp", "Orc Spearman", "Dwarf", "Minotaur", "Orc Warrior", "Scorpion", "Larva", "Gutworm", "Dwarf Soldier"} },
	{ name = "Hood of the Roaming Pyre", id = 10291, minTier = "magic", chance = 25, level = 20, slot = "head",
	  bossOnly = false, monsters = {"Troll", "Orc", "Spider", "Wolf", "Skeleton", "Poison Spider", "Frost Troll", "Wasp", "Orc Spearman", "Dwarf", "Minotaur", "Orc Warrior", "Scorpion", "Larva", "Gutworm", "Dwarf Soldier"} },
	{ name = "Pathfinder's Treads", id = 25412, minTier = "magic", chance = 25, level = 20, slot = "feet",
	  bossOnly = false, monsters = {"Troll", "Orc", "Spider", "Wolf", "Skeleton", "Poison Spider", "Frost Troll", "Wasp", "Orc Spearman", "Dwarf", "Minotaur", "Orc Warrior", "Scorpion", "Larva", "Gutworm", "Dwarf Soldier"} },
	{ name = "Band of the Second Dawn", id = 10502, minTier = "magic", chance = 25, level = 25, slot = "ring",
	  bossOnly = false, monsters = {"Ghoul", "Scarab", "Ghost", "Tarantula", "Demon Skeleton", "Mummy", "Crypt Shambler", "Vampire", "Dwarf Guard", "Gargoyle", "Cyclops", "Fire Elemental", "Bonelord", "Orc Berserker", "Zombie", "Dragon Hatchling"} },
	{ name = "Moth-Lantern Pendant", id = 11393, minTier = "magic", chance = 25, level = 30, slot = "necklace",
	  bossOnly = false, monsters = {"Ghoul", "Scarab", "Ghost", "Tarantula", "Demon Skeleton", "Mummy", "Crypt Shambler", "Vampire", "Dwarf Guard", "Gargoyle", "Cyclops", "Fire Elemental", "Bonelord", "Orc Berserker", "Zombie", "Dragon Hatchling"} },
	{ name = "Gutter-Saint's Mail", id = 21692, minTier = "magic", chance = 25, level = 35, slot = "body",
	  bossOnly = false, monsters = {"Ghoul", "Scarab", "Ghost", "Tarantula", "Demon Skeleton", "Mummy", "Crypt Shambler", "Vampire", "Dwarf Guard", "Gargoyle", "Cyclops", "Fire Elemental", "Bonelord", "Orc Berserker", "Zombie", "Dragon Hatchling"} },
	{ name = "Wanderer's Leggings", id = 2648, minTier = "magic", chance = 25, level = 18, slot = "legs",
	  bossOnly = false, monsters = {"Troll", "Orc", "Spider", "Wolf", "Skeleton", "Poison Spider", "Frost Troll", "Wasp", "Orc Spearman", "Dwarf", "Minotaur", "Orc Warrior", "Scorpion", "Larva", "Gutworm", "Dwarf Soldier"} },
	{ name = "Lantern-Ward Buckler", id = 10294, minTier = "magic", chance = 25, level = 25, slot = "shield",
	  bossOnly = false, monsters = {"Ghoul", "Scarab", "Ghost", "Tarantula", "Demon Skeleton", "Mummy", "Crypt Shambler", "Vampire", "Dwarf Guard", "Gargoyle", "Cyclops", "Fire Elemental", "Bonelord", "Orc Berserker", "Zombie", "Dragon Hatchling"} },
	-- the Monk's leveling uniques (owner 2026-10-23, server/README.md "Fist weapons"): fist weapon bases of their own
	{ name = "Vigil-Knot Wraps", id = 40009, minTier = "magic", chance = 25, level = 14, slot = "fist",
	  bossOnly = false, monsters = {"Troll", "Orc", "Spider", "Wolf", "Skeleton", "Poison Spider", "Frost Troll", "Wasp", "Orc Spearman", "Dwarf", "Minotaur", "Orc Warrior", "Scorpion", "Larva", "Gutworm", "Dwarf Soldier"} },
	{ name = "Chapel-Iron Knuckles", id = 40010, minTier = "magic", chance = 25, level = 26, slot = "fist",
	  bossOnly = false, monsters = {"Ghoul", "Scarab", "Ghost", "Tarantula", "Demon Skeleton", "Mummy", "Crypt Shambler", "Vampire", "Dwarf Guard", "Gargoyle", "Cyclops", "Fire Elemental", "Bonelord", "Orc Berserker", "Zombie", "Dragon Hatchling"} },
	-- endgame uniques (2026-10-23): the waystone bosses of the band (x6) and the band's waystone monsters (rare and up);
	-- minMonsterLevel keeps them to waystone-level kills
	{ name = "Ashfall Verdict", id = 8931, minTier = "rare", chance = 6, level = 1300, slot = "sword", minMonsterLevel = 1000,
	  bossOnly = false, monsters = {"Vorgrun of the Jade Fangs", "Fractalis the Shardmaw", "Armorcoil", "Blazefang", "Gorgulith", "Nexlurith", "Voidwagner", "Aegis Sentinel", "Flarevein Wyrm", "Gloomstinger", "Pyroquill", "Toxic Mauler"} },
	{ name = "Wyrmgrave Cleaver", id = 25881, minTier = "rare", chance = 6, level = 1500, slot = "axe", minMonsterLevel = 1000,
	  bossOnly = false, monsters = {"Vorgrun of the Jade Fangs", "Fractalis the Shardmaw", "Armorcoil", "Blazefang", "Gorgulith", "Nexlurith", "Voidwagner", "Aegis Sentinel", "Flarevein Wyrm", "Gloomstinger", "Pyroquill", "Toxic Mauler"} },
	{ name = "Maul of the Sunken Choir", id = 14334, minTier = "rare", chance = 6, level = 1800, slot = "club", minMonsterLevel = 1000,
	  bossOnly = false, monsters = {"Frostreaver the Glacialblade", "Rhazgor the Crimson Slayer", "Ashfang Wrym", "Bloodspark Adept", "Glacial Hellcharger", "Nightfang Widow", "Shadowcrystal Widow", "Bloodshade Reaper", "Duskhorn Drake", "Nightflare Dreadknight", "Shadowvein Wrym", "Umbral Arcanist"} },
	{ name = "Stormherald's Recurve", id = 22417, minTier = "rare", chance = 6, level = 1600, slot = "distance", minMonsterLevel = 1000,
	  bossOnly = false, monsters = {"Frostreaver the Glacialblade", "Rhazgor the Crimson Slayer", "Ashfang Wrym", "Bloodspark Adept", "Glacial Hellcharger", "Nightfang Widow", "Shadowcrystal Widow", "Bloodshade Reaper", "Duskhorn Drake", "Nightflare Dreadknight", "Shadowvein Wrym", "Umbral Arcanist"} },
	{ name = "Diadem of the Ninth Pyre", id = 24744, minTier = "rare", chance = 6, level = 1400, slot = "head", minMonsterLevel = 1000,
	  bossOnly = false, monsters = {"Vorgrun of the Jade Fangs", "Fractalis the Shardmaw", "Armorcoil", "Blazefang", "Gorgulith", "Nexlurith", "Voidwagner", "Aegis Sentinel", "Flarevein Wyrm", "Gloomstinger", "Pyroquill", "Toxic Mauler"} },
	{ name = "Vestments of the Hollow Choir", id = 2656, minTier = "rare", chance = 6, level = 2000, slot = "body", minMonsterLevel = 1000,
	  bossOnly = false, monsters = {"Frostreaver the Glacialblade", "Rhazgor the Crimson Slayer", "Ashfang Wrym", "Bloodspark Adept", "Glacial Hellcharger", "Nightfang Widow", "Shadowcrystal Widow", "Bloodshade Reaper", "Duskhorn Drake", "Nightflare Dreadknight", "Shadowvein Wrym", "Umbral Arcanist"} },
	{ name = "Bastion of the Last Dawn", id = 2472, minTier = "rare", chance = 6, level = 2200, slot = "body", minMonsterLevel = 1000,
	  bossOnly = false, monsters = {"Morgrath the Umbral Archmage", "Nyxdrath the Midnight Terror", "Hellmaw Brute", "Mirethorn Hexer", "Mossfang Drake", "Plague Warbringer", "Viridscale Wrym", "Embermaw Archon", "Inferno Juggernaut", "Pitlord Incarnate", "Stormvein Wrym", "Waterglow Conjurer"} },
	{ name = "Greaves of the Endless Road", id = 2646, minTier = "rare", chance = 6, level = 1200, slot = "feet", minMonsterLevel = 1000,
	  bossOnly = false, monsters = {"Vorgrun of the Jade Fangs", "Fractalis the Shardmaw", "Armorcoil", "Blazefang", "Gorgulith", "Nexlurith", "Voidwagner", "Aegis Sentinel", "Flarevein Wyrm", "Gloomstinger", "Pyroquill", "Toxic Mauler"} },
	{ name = "Legguards of Unmaking", id = 2495, minTier = "rare", chance = 6, level = 1700, slot = "legs", minMonsterLevel = 1000,
	  bossOnly = false, monsters = {"Frostreaver the Glacialblade", "Rhazgor the Crimson Slayer", "Ashfang Wrym", "Bloodspark Adept", "Glacial Hellcharger", "Nightfang Widow", "Shadowcrystal Widow", "Bloodshade Reaper", "Duskhorn Drake", "Nightflare Dreadknight", "Shadowvein Wrym", "Umbral Arcanist"} },
	{ name = "Band of the Severed Star", id = 22516, minTier = "rare", chance = 6, level = 1900, slot = "ring", minMonsterLevel = 1000,
	  bossOnly = false, monsters = {"Frostreaver the Glacialblade", "Rhazgor the Crimson Slayer", "Ashfang Wrym", "Bloodspark Adept", "Glacial Hellcharger", "Nightfang Widow", "Shadowcrystal Widow", "Bloodshade Reaper", "Duskhorn Drake", "Nightflare Dreadknight", "Shadowvein Wrym", "Umbral Arcanist"} },
	{ name = "Rampart of Grey Tides", id = 6391, minTier = "rare", chance = 6, level = 1500, slot = "shield", minMonsterLevel = 1000,
	  bossOnly = false, monsters = {"Vorgrun of the Jade Fangs", "Fractalis the Shardmaw", "Armorcoil", "Blazefang", "Gorgulith", "Nexlurith", "Voidwagner", "Aegis Sentinel", "Flarevein Wyrm", "Gloomstinger", "Pyroquill", "Toxic Mauler"} },
	{ name = "Choirless Pendant", id = 22691, minTier = "boss", chance = 8, level = 2400, slot = "necklace",
	  bossOnly = true, monsters = {"Morgrath the Umbral Archmage", "Nyxdrath the Midnight Terror", "Ysgrath the Cinderheart"} },
	-- the Monk's endgame uniques (same bands as the others): fist weapon bases of their own
	{ name = "Gravewind Talons", id = 40011, minTier = "rare", chance = 6, level = 1400, slot = "fist", minMonsterLevel = 1000,
	  bossOnly = false, monsters = {"Vorgrun of the Jade Fangs", "Fractalis the Shardmaw", "Armorcoil", "Blazefang", "Gorgulith", "Nexlurith", "Voidwagner", "Aegis Sentinel", "Flarevein Wyrm", "Gloomstinger", "Pyroquill", "Toxic Mauler"} },
	{ name = "Dawnless Gauntlets", id = 40012, minTier = "rare", chance = 6, level = 2000, slot = "fist", minMonsterLevel = 1000,
	  bossOnly = false, monsters = {"Frostreaver the Glacialblade", "Rhazgor the Crimson Slayer", "Ashfang Wrym", "Bloodspark Adept", "Glacial Hellcharger", "Nightfang Widow", "Shadowcrystal Widow", "Bloodshade Reaper", "Duskhorn Drake", "Nightflare Dreadknight", "Shadowvein Wrym", "Umbral Arcanist"} },
	-- Thief daggers (2026-10-23, owner: more daggers for the Thieves): one dagger-sprite base each, so a Thief has a
	-- dagger to find in every band (server/README.md "Thief daggers"); the base dagger 2379 is the shop dagger of level 1
	{ name = "Cutpurse's Sliver", id = 2403, minTier = "magic", chance = 25, level = 10, slot = "sword",
	  bossOnly = false, monsters = {"Troll", "Orc", "Spider", "Wolf", "Skeleton", "Poison Spider", "Frost Troll", "Wasp", "Orc Spearman", "Dwarf", "Minotaur", "Orc Warrior", "Scorpion", "Larva", "Gutworm", "Dwarf Soldier"} },
	{ name = "Moonlit Shiv", id = 2402, minTier = "magic", chance = 25, level = 28, slot = "sword",
	  bossOnly = false, monsters = {"Ghoul", "Scarab", "Ghost", "Tarantula", "Demon Skeleton", "Mummy", "Crypt Shambler", "Vampire", "Dwarf Guard", "Gargoyle", "Cyclops", "Fire Elemental", "Bonelord", "Orc Berserker", "Zombie", "Dragon Hatchling"} },
	{ name = "Gravewhisper Stiletto", id = 2404, minTier = "rare", chance = 6, level = 600, slot = "sword",
	  bossOnly = false, monsters = {"Inferno Juggernaut", "Nightflare Dreadknight", "Orclops Ravager", "Grindmaw the Mauler", "Royal Man", "Grove Keeper", "Garack", "Dreamgorger"} },
	{ name = "Nightbloom Stiletto", id = 2411, minTier = "rare", chance = 6, level = 1250, slot = "sword", minMonsterLevel = 1000,
	  bossOnly = false, monsters = {"Vorgrun of the Jade Fangs", "Fractalis the Shardmaw", "Armorcoil", "Blazefang", "Gorgulith", "Nexlurith", "Voidwagner", "Aegis Sentinel", "Flarevein Wyrm", "Gloomstinger", "Pyroquill", "Toxic Mauler"} },
	{ name = "Misericorde of the Pale Vow", id = 7408, minTier = "rare", chance = 6, level = 1900, slot = "sword", minMonsterLevel = 1000,
	  bossOnly = false, monsters = {"Frostreaver the Glacialblade", "Rhazgor the Crimson Slayer", "Ashfang Wrym", "Bloodspark Adept", "Glacial Hellcharger", "Nightfang Widow", "Shadowcrystal Widow", "Bloodshade Reaper", "Duskhorn Drake", "Nightflare Dreadknight", "Shadowvein Wrym", "Umbral Arcanist"} },
	-- weapon coverage uniques (2026-10-23): a leveling bow for the Beastmaster and endgame weapons the audit found missing
	-- (tools/weapon_coverage.lua); the same rules as the other leveling and endgame uniques
	{ name = "Hoarfen Bow", id = 13873, minTier = "magic", chance = 25, level = 40, slot = "distance",
	  bossOnly = false, monsters = {"Ghoul", "Scarab", "Ghost", "Tarantula", "Demon Skeleton", "Mummy", "Crypt Shambler", "Vampire", "Dwarf Guard", "Gargoyle", "Cyclops", "Fire Elemental", "Bonelord", "Orc Berserker", "Zombie", "Dragon Hatchling"} },
	{ name = "Hollow Throne Claymore", id = 25880, minTier = "rare", chance = 6, level = 1550, slot = "sword", minMonsterLevel = 1000,
	  bossOnly = false, monsters = {"Frostreaver the Glacialblade", "Rhazgor the Crimson Slayer", "Ashfang Wrym", "Bloodspark Adept", "Glacial Hellcharger", "Nightfang Widow", "Shadowcrystal Widow", "Bloodshade Reaper", "Duskhorn Drake", "Nightflare Dreadknight", "Shadowvein Wrym", "Umbral Arcanist"} },
	{ name = "Emberhowl Greataxe", id = 25882, minTier = "rare", chance = 6, level = 1950, slot = "axe", minMonsterLevel = 1000,
	  bossOnly = false, monsters = {"Frostreaver the Glacialblade", "Rhazgor the Crimson Slayer", "Ashfang Wrym", "Bloodspark Adept", "Glacial Hellcharger", "Nightfang Widow", "Shadowcrystal Widow", "Bloodshade Reaper", "Duskhorn Drake", "Nightflare Dreadknight", "Shadowvein Wrym", "Umbral Arcanist"} },
	{ name = "Bellringer of the Last Vigil", id = 25884, minTier = "rare", chance = 6, level = 2200, slot = "club", minMonsterLevel = 1000,
	  bossOnly = false, monsters = {"Morgrath the Umbral Archmage", "Nyxdrath the Midnight Terror", "Hellmaw Brute", "Mirethorn Hexer", "Mossfang Drake", "Plague Warbringer", "Viridscale Wrym", "Embermaw Archon", "Inferno Juggernaut", "Pitlord Incarnate", "Stormvein Wrym", "Waterglow Conjurer"} },
	{ name = "Gravetide Arbalest", id = 25886, minTier = "rare", chance = 6, level = 1800, slot = "distance", minMonsterLevel = 1000,
	  bossOnly = false, monsters = {"Frostreaver the Glacialblade", "Rhazgor the Crimson Slayer", "Ashfang Wrym", "Bloodspark Adept", "Glacial Hellcharger", "Nightfang Widow", "Shadowcrystal Widow", "Bloodshade Reaper", "Duskhorn Drake", "Nightflare Dreadknight", "Shadowvein Wrym", "Umbral Arcanist"} },
	{ name = "Wake-Heron Longbow", id = 25885, minTier = "rare", chance = 6, level = 2100, slot = "distance", minMonsterLevel = 1000,
	  bossOnly = false, monsters = {"Morgrath the Umbral Archmage", "Nyxdrath the Midnight Terror", "Hellmaw Brute", "Mirethorn Hexer", "Mossfang Drake", "Plague Warbringer", "Viridscale Wrym", "Embermaw Archon", "Inferno Juggernaut", "Pitlord Incarnate", "Stormvein Wrym", "Waterglow Conjurer"} },
	{ name = "Moonlit Gallows Bow", id = 26765, minTier = "rare", chance = 6, level = 900, slot = "distance", minMonsterLevel = 800,
	  bossOnly = false, monsters = {"Vorgrun of the Jade Fangs", "Fractalis the Shardmaw", "Armorcoil", "Blazefang", "Gorgulith", "Nexlurith", "Voidwagner", "Aegis Sentinel", "Flarevein Wyrm", "Gloomstinger", "Pyroquill", "Toxic Mauler"} },
	-- the Ascended uniques (uber.lua, server/README.md "Ascended Omens and the Cinderheart"): ascended = true keeps them
	-- out of the Omen chest pool (rift.lua); corpse drops of the listed bosses (x6 boss tier) and the spoils' unique rolls
	{ name = "Sanguine Crescent", id = 2408, minTier = "boss", chance = 10, level = 1000, slot = "sword",
	  bossOnly = true, ascended = true, monsters = {"Ascended Sangrith", "Ysgrath the Cinderheart"} },
	{ name = "Hollow Crown of Morvane", id = 2493, minTier = "boss", chance = 10, level = 1000, slot = "head",
	  bossOnly = true, ascended = true, monsters = {"Ascended Morvane", "Ysgrath the Cinderheart"} },
	{ name = "Eye of the Unbroken Storm", id = 2171, minTier = "boss", chance = 10, level = 1000, slot = "necklace",
	  bossOnly = true, ascended = true, monsters = {"Ascended Thalcyra", "Ysgrath the Cinderheart"} },
	{ name = "Cinderheart Signet", id = 2123, minTier = "boss", chance = 8, level = 1000, slot = "ring",
	  bossOnly = true, ascended = true, monsters = {"Ysgrath the Cinderheart"} },
	-- the pinnacle uniques (O667, pinnacle.lua, server/README.md "Pinnacle bosses (O667)"): one for each Ascended boss of the Keeper of the
	-- Pinnacle. The fight rolls them for every player at the kill (pinnacle_config.lua unique: a chance and a bad-luck count); the
	-- corpse of the boss has no loot of its own, so the entry's own chance is the small extra roll of the corpse owner. bossOnly keeps them
	-- out of every other pool; pinnacle = true marks them (the Conquest vendor sells one a character has seen, as every boss unique).
	{ name = "Signet of the Drowned Crown", id = 2216, minTier = "boss", chance = 1, level = 2000, slot = "ring",
	  bossOnly = true, pinnacle = true, monsters = {"Ascended Malgrath"} },
	{ name = "Seventh Hex Amulet", id = 2196, minTier = "boss", chance = 1, level = 2300, slot = "necklace",
	  bossOnly = true, pinnacle = true, monsters = {"Ascended Vhoss"} },
	{ name = "Helm of the Unthawed", id = 5461, minTier = "boss", chance = 1, level = 2400, slot = "head",
	  bossOnly = true, pinnacle = true, monsters = {"Ascended Talath"} },
	{ name = "Ring of the Last Verdict", id = 7708, minTier = "boss", chance = 1, level = 2500, slot = "ring",
	  bossOnly = true, pinnacle = true, monsters = {"Ascended Varkhul"} },
	-- Gear coverage round (server/README.md "Gear coverage", tools/gear_coverage.lua): the gaps of the slot audit. Quivers
	-- for the Ranger line at every band, the first and the last spellbook, one ring, two amulets and the top-band helmets,
	-- armor and legs. Normal-tier kills never drop uniques, the chance is the usual one before the tier multiplier.
	{ name = "Fletcher's First Sheath", id = 28693, minTier = "magic", chance = 30, level = 6, slot = "shield",
	  bossOnly = false, monsters = {"Wolf", "Troll", "Goblin", "Orc", "Bear", "Skeleton", "Elf", "Dwarf", "Bandit", "Orc Spearman", "Goblin Scavenger", "Winter Wolf"} },
	{ name = "Hollow-Reed Quiver", id = 27651, minTier = "magic", chance = 30, level = 14, slot = "shield",
	  bossOnly = false, monsters = {"Orc Warrior", "Minotaur", "Minotaur Archer", "Elf Scout", "Amazon", "Poacher", "Hunter", "Wild Warrior", "Gang Member", "Dwarf Soldier", "Troll Champion", "War Wolf"} },
	{ name = "Gravewind Quiver", id = 27694, minTier = "magic", chance = 30, level = 38, slot = "shield",
	  bossOnly = false, monsters = {"Hunter", "Cyclops", "Gargoyle", "Mummy", "Orc Berserker", "Dark Magician", "Vampire", "Ghost", "Witch", "Crypt Shambler", "Fire Devil", "Elf Arcanist"} },
	{ name = "Quiver of Shattered Skies", id = 27696, minTier = "rare", chance = 12, level = 750, slot = "shield",
	  bossOnly = false, monsters = {"Frosted Dragon", "Infernal Demon", "Scalebreaker", "Cleftfiend", "Mould Phantom", "Vibrant Phantom", "Courage Leech", "Cloak Of Terror", "Dreamgorger", "Swamp Snapper", "Wandering Pillar", "Garack"} },
	{ name = "Ember-Lashed Quiver", id = 27663, minTier = "rare", chance = 12, level = 900, slot = "shield",
	  bossOnly = false, monsters = {"Azure Dragon", "Golden Lord", "Many Faces", "Tomb Guardian", "Frost Hydra", "Blazebringer", "Bony Sea Devil", "Armored Giant", "Velomire", "Warpdread", "Axebringer Fiend", "Hazardous Phantom"} },
	{ name = "Nightglass Quiver", id = 27686, minTier = "rare", chance = 12, level = 1200, slot = "shield",
	  bossOnly = false, monsters = {"Pyrrhaxis", "Voidwagner", "Hellmaw Brute", "Nightfang Widow", "Bloodshade Reaper", "Dybuk", "Hodag", "Lochtag", "Malvaroth", "Snallygaster", "Gloomstinger", "Oznik"} },
	{ name = "Quiver of the Last Volley", id = 27676, minTier = "legendary", chance = 6, level = 1600, slot = "shield",
	  bossOnly = false, monsters = {"Embermaw Archon", "Flarevein Wyrm", "Glacial Hellcharger", "Inferno Juggernaut", "Nightflare Dreadknight", "Plague Warbringer", "Pyrrhaxis Master", "Aegis Sentinel", "Stonebark Titan", "Charged Mechanic Goblin"} },
	{ name = "Hollow Sun Quiver", id = 28379, minTier = "legendary", chance = 6, level = 1900, slot = "shield",
	  bossOnly = false, monsters = {"Embermaw Archon", "Flarevein Wyrm", "Glacial Hellcharger", "Inferno Juggernaut", "Nightflare Dreadknight", "Plague Warbringer", "Pyrrhaxis Master", "Aegis Sentinel", "Stonebark Titan", "Vhalkareth Mortal Shell"} },
	-- gear beyond level 1000 (2026-10-24): the quiver gaps of the finer bands 1300-1700 and 1700-2400+. minMonsterLevel: any
	-- monster hunted at that level or more can drop them (the hunts of the teleport hall are not on these lists)
	{ name = "Sleeve of Ashen Gales", id = 27695, minTier = "rare", chance = 12, level = 1400, slot = "shield", minMonsterLevel = 1400,
	  bossOnly = false, monsters = {"Pyrrhaxis Master", "Aegis Sentinel", "Stonebark Titan", "Plague Warbringer", "Nightflare Dreadknight", "Inferno Juggernaut", "Glacial Hellcharger", "Flarevein Wyrm"} },
	{ name = "Quiver of Fallen Constellations", id = 28050, minTier = "legendary", chance = 6, level = 2100, slot = "shield", minMonsterLevel = 2100,
	  bossOnly = false, monsters = {"Embermaw Archon", "Flarevein Wyrm", "Glacial Hellcharger", "Inferno Juggernaut", "Nightflare Dreadknight", "Plague Warbringer", "Pyrrhaxis Master", "Aegis Sentinel", "Stonebark Titan", "Vhalkareth Mortal Shell"} },
	{ name = "Primer of Small Fires", id = 8900, minTier = "magic", chance = 30, level = 12, slot = "shield",
	  bossOnly = false, monsters = {"Goblin", "Orc", "Dwarf", "Skeleton", "Elf", "Troll", "Minotaur", "Orc Spearman", "Dark Apprentice", "Crazed Dwarf", "Larva", "Swampling"} },
	{ name = "Codex of the Unwritten End", id = 29572, minTier = "legendary", chance = 6, level = 1650, slot = "shield",
	  bossOnly = false, monsters = {"Embermaw Archon", "Flarevein Wyrm", "Glacial Hellcharger", "Inferno Juggernaut", "Nightflare Dreadknight", "Plague Warbringer", "Pyrrhaxis Master", "Aegis Sentinel", "Stonebark Titan", "Vhalkareth Mortal Shell"} },
	{ name = "Cinder Knuckle Band", id = 26185, minTier = "magic", chance = 30, level = 30, slot = "ring",
	  bossOnly = false, monsters = {"Barbarian Headsplitter", "Gladiator", "Valkyrie", "Stalker", "Assassin", "Ghoul", "Pirate Skeleton", "Scar Tribe Shaman", "Dark Apprentice", "Gazer", "Tortoise", "Firestarter"} },
	{ name = "Pilgrim's Reliquary", id = 26198, minTier = "rare", chance = 12, level = 450, slot = "necklace",
	  bossOnly = false, monsters = {"Alpha Demon", "Hellflayer", "Skullshade", "Deathrattle", "Guardian of Tales", "Arcwarden of Tales", "Ruby Archer", "Butcher Ogre", "Skullcrusher Demon", "Demon of the Depths", "Frost Larva", "Azure Guard"} },
	{ name = "Emberwake Locket", id = 28690, minTier = "rare", chance = 12, level = 600, slot = "necklace",
	  bossOnly = false, monsters = {"Bonelich", "Tombwraith", "Cinderclaw", "Scaledrake", "Grave Sentinel", "Frost Behemoth", "Archon", "Bonecleaver", "Sapphire Warrior", "Seraphiel", "Blackblade", "Wraith Archer"} },
	{ name = "Crown of Ten Thousand Cinders", id = 15408, minTier = "legendary", chance = 6, level = 1550, slot = "head",
	  bossOnly = false, monsters = {"Embermaw Archon", "Flarevein Wyrm", "Glacial Hellcharger", "Inferno Juggernaut", "Nightflare Dreadknight", "Plague Warbringer", "Pyrrhaxis Master", "Aegis Sentinel", "Stonebark Titan", "Vhalkareth Mortal Shell"} },
	{ name = "Veil of the Quiet Throne", id = 27196, minTier = "legendary", chance = 6, level = 1800, slot = "head",
	  bossOnly = false, monsters = {"Embermaw Archon", "Flarevein Wyrm", "Glacial Hellcharger", "Inferno Juggernaut", "Nightflare Dreadknight", "Plague Warbringer", "Pyrrhaxis Master", "Aegis Sentinel", "Stonebark Titan", "Vhalkareth Mortal Shell"} },
	{ name = "Pyre-Sworn Cuirass", id = 25174, minTier = "legendary", chance = 6, level = 1600, slot = "body",
	  bossOnly = false, monsters = {"Embermaw Archon", "Flarevein Wyrm", "Glacial Hellcharger", "Inferno Juggernaut", "Nightflare Dreadknight", "Plague Warbringer", "Pyrrhaxis Master", "Aegis Sentinel", "Stonebark Titan", "Vhalkareth Mortal Shell"} },
	{ name = "Greaves of the Final Ash", id = 28708, minTier = "legendary", chance = 6, level = 1650, slot = "legs",
	  bossOnly = false, monsters = {"Embermaw Archon", "Flarevein Wyrm", "Glacial Hellcharger", "Inferno Juggernaut", "Nightflare Dreadknight", "Plague Warbringer", "Pyrrhaxis Master", "Aegis Sentinel", "Stonebark Titan", "Vhalkareth Mortal Shell"} },
	-- build uniques for the thin bands, levels 430-880 (O443, 2026-11-09): Necromancer, Thief and Mystic lines
	{ name = "Dustroad Treads", id = 27687, minTier = "rare", chance = 2, level = 430, slot = "feet",
	  bossOnly = false, monsters = {"Gallows Fledgling", "Armored Giant", "Velomire", "Fire Man", "Demibeast", "Helm Hunter", "Bloodfang Reaver", "Saltkin Raider", "Many Faces", "Hazardous Phantom"} },
	{ name = "Cowl of Hollow Echoes", id = 12630, minTier = "rare", chance = 1, level = 470, slot = "head",
	  bossOnly = false, monsters = {"Umbral Arcanist", "Bloodspark Adept", "Mirethorn Hexer", "Waterglow Conjurer", "Mystic Baguemage", "Spellreaper Pyrarch", "Sineater Pyrarch", "Hexwhisker Cat", "Barrow Haunt", "Thornhex Crone"} },
	{ name = "Dry Powder Breeches", id = 27645, minTier = "rare", chance = 1, level = 480, slot = "legs",
	  bossOnly = false, monsters = {"Babayaga", "Brinebrute Pyrarch", "Duskhorn Drake", "Pyroquill", "Blazefang", "Gorgulith", "Armorcoil", "Hexwhisker Cat", "Toxic Mauler"} },
	{ name = "Ossuary Warden's Amulet", id = 14333, minTier = "rare", chance = 1, level = 520, slot = "necklace",
	  bossOnly = false, monsters = {"Bloodshade Reaper", "Dybuk", "Malvaroth", "Lamenting Shade", "Barrowbone Reaver", "Barrow Haunt", "Barrowbone Archer", "Hodag", "Lochtag", "Oznik"} },
	{ name = "Plaguerunner's Cowl", id = 26774, minTier = "rare", chance = 1, level = 540, slot = "head",
	  bossOnly = false, monsters = {"Nightfang Widow", "Shadowcrystal Widow", "Hellmaw Brute", "Hodag", "Lochtag", "Shadowvein Wrym", "Mossfang Drake", "Gloomstinger", "Mirethorn Hexer"} },
	{ name = "Lectern of the Open Page", id = 25411, minTier = "rare", chance = 8, level = 720, slot = "shield",
	  bossOnly = false, monsters = {"Mercenary Ranger", "Elite Spider", "Thornveil Wraith", "Cursed Ape", "Gallows Oak", "Shroud Brood"} },
	{ name = "Tidewrack Mantle", id = 15489, minTier = "rare", chance = 8, level = 740, slot = "body",
	  bossOnly = false, monsters = {"Cursed Ape", "Gallows Oak", "Ironbound Troll", "Shroud Brood", "Webbound Crawler", "Black Stag", "Blight Hound"} },
	{ name = "Signet of Last Rites", id = 7697, minTier = "rare", chance = 8, level = 760, slot = "ring",
	  bossOnly = false, monsters = {"Shroud Brood", "Webbound Crawler", "Black Stag", "Blight Hound", "Thornveil Wraith", "Gallows Oak"} },
	{ name = "Hem of the Last Word", id = 8872, minTier = "rare", chance = 8, level = 780, slot = "body",
	  bossOnly = false, monsters = {"Captain Bloodbeard", "Ironmask Taskmaster", "Blight Hound", "Black Stag", "Ironbound Troll"} },
	{ name = "Cutthroat's Locket", id = 25423, minTier = "rare", chance = 8, level = 820, slot = "necklace",
	  bossOnly = false, monsters = {"Dark Sorcerer", "Rootbound Pilgrim", "Captain Bloodbeard", "Ironmask Taskmaster", "Ironmask Bannerman", "Caged Convict"} },
	{ name = "Cupbearer's Greaves", id = 26804, minTier = "rare", chance = 8, level = 840, slot = "legs",
	  bossOnly = false, monsters = {"Dark Sorcerer", "Gashrunner", "Ironhook Corsair", "Ironmask Brander", "Rootbound Pilgrim"} },
	{ name = "Gravemother's Shawl", id = 26762, minTier = "rare", chance = 8, level = 860, slot = "body",
	  bossOnly = false, monsters = {"Caged Convict", "Ironmask Bannerman", "Scourgejaw", "Gashrunner", "Ironmask Brander", "Ironhook Corsair", "Chained Runt"} },
	{ name = "Lidbound Bulwark", id = 6433, minTier = "rare", chance = 8, level = 880, slot = "shield",
	  bossOnly = false, monsters = {"Chained Runt", "Stormy Seadevil", "Scourgejaw", "Caged Convict", "Ironmask Bannerman", "Gashrunner", "Ironhook Corsair"} },
	-- BEGIN pack uniques of pair 100 (server/tools/item_packs_gear.py, O867; do not edit by hand)
	{ name = "Crown of the First Archmage", id = 49499, minTier = "boss", chance = 10, level = 1750, slot = "wand", pair = 100,
	  bossOnly = true, monsters = {"Azhkarrath the Chained Wyrm", "Forgewarden Kharzun", "Ossivane the Gravecage", "Ul'thazmor", "Vaelith the Fallen Seraph"} },
	{ name = "Chronomancer's Lost Hour", id = 49502, minTier = "boss", chance = 10, level = 680, slot = "wand", pair = 100,
	  bossOnly = true, monsters = {"Apocalypse", "Malvorn the Hollow King", "Vhalkareth Mortal Shell", "Vharzul the Verdant Eye"} },
	{ name = "Stormherald Rod", id = 49529, minTier = "boss", chance = 10, level = 2275, slot = "wand", pair = 100,
	  bossOnly = true, monsters = {"Azhkarrath the Chained Wyrm", "Forgewarden Kharzun", "Ul'thazmor", "Vaelith the Fallen Seraph"} },
	{ name = "Staff of the Hollow Between", id = 49533, minTier = "boss", chance = 10, level = 1345, slot = "wand", pair = 100,
	  bossOnly = true, monsters = {"Azhkarrath the Chained Wyrm", "Forgewarden Kharzun", "Ossivane the Gravecage", "Vaelith the Fallen Seraph"} },
	{ name = "Tail of the Falling Star", id = 49548, minTier = "boss", chance = 10, level = 280, slot = "sword", pair = 100,
	  bossOnly = true, monsters = {"Apocalypse", "Asmorel", "Ghorzuul", "Hollow Rider", "Kharnoth", "Maldrith", "Morgashal", "Morvatan", "Obliterath", "Sludgebrass Fairy", "Velgoroth"} },
	{ name = "Brand of the Unbanked Fire", id = 49557, minTier = "boss", chance = 10, level = 2050, slot = "sword", pair = 100,
	  bossOnly = true, monsters = {"Azhkarrath the Chained Wyrm", "Forgewarden Kharzun", "Ul'thazmor", "Vaelith the Fallen Seraph"} },
	{ name = "Last Edge of Winter", id = 49560, minTier = "boss", chance = 10, level = 885, slot = "sword", pair = 100,
	  bossOnly = true, monsters = {"Forgewarden Kharzun", "Malvorn the Hollow King", "Ossivane the Gravecage", "Vhalkareth Mortal Shell", "Vharzul the Verdant Eye"} },
	{ name = "Vigil of the Last Knight", id = 49566, minTier = "boss", chance = 10, level = 795, slot = "sword", pair = 100,
	  bossOnly = true, monsters = {"Malvorn the Hollow King", "Ossivane the Gravecage", "Vhalkareth Mortal Shell", "Vharzul the Verdant Eye"} },
	{ name = "Greensworn Colossus Blade", id = 49568, minTier = "boss", chance = 10, level = 2400, slot = "sword", pair = 100,
	  bossOnly = true, monsters = {"Azhkarrath the Chained Wyrm", "Ul'thazmor", "Vaelith the Fallen Seraph"} },
	{ name = "Nightshade Communion", id = 49571, minTier = "boss", chance = 10, level = 1495, slot = "sword", pair = 100,
	  bossOnly = true, monsters = {"Azhkarrath the Chained Wyrm", "Forgewarden Kharzun", "Ossivane the Gravecage", "Vaelith the Fallen Seraph"} },
	{ name = "Oathbreaker's Due", id = 49573, minTier = "boss", chance = 10, level = 1945, slot = "sword", pair = 100,
	  bossOnly = true, monsters = {"Azhkarrath the Chained Wyrm", "Forgewarden Kharzun", "Ul'thazmor", "Vaelith the Fallen Seraph"} },
	{ name = "Runeblade of the Ninth Seal", id = 49581, minTier = "boss", chance = 10, level = 380, slot = "sword", pair = 100,
	  bossOnly = true, monsters = {"Apocalypse", "Asmorel", "Ghorzuul", "Hollow Rider", "Kharnoth", "Maldrith", "Morgashal", "Morvatan", "Obliterath", "Sludgebrass Fairy", "Velgoroth"} },
	{ name = "Abyss-Stalker's Bow", id = 49589, minTier = "boss", chance = 10, level = 2160, slot = "distance", pair = 100,
	  bossOnly = true, monsters = {"Azhkarrath the Chained Wyrm", "Forgewarden Kharzun", "Ul'thazmor", "Vaelith the Fallen Seraph"} },
	{ name = "Wyrmsinew Longbow", id = 49594, minTier = "boss", chance = 10, level = 1275, slot = "distance", pair = 100,
	  bossOnly = true, monsters = {"Forgewarden Kharzun", "Ossivane the Gravecage", "Vaelith the Fallen Seraph"} },
	{ name = "Crescent of the Dark Noon", id = 49596, minTier = "boss", chance = 10, level = 400, slot = "distance", pair = 100,
	  bossOnly = true, monsters = {"Apocalypse", "Asmorel", "Ghorzuul", "Hollow Rider", "Kharnoth", "Maldrith", "Morgashal", "Morvatan", "Obliterath", "Sludgebrass Fairy", "Velgoroth"} },
	{ name = "Hungering Void Axe", id = 49626, minTier = "boss", chance = 10, level = 550, slot = "axe", pair = 100,
	  bossOnly = true, monsters = {"Apocalypse", "Hollow Rider", "Malvorn the Hollow King", "Sludgebrass Fairy", "Vhalkareth Mortal Shell", "Vharzul the Verdant Eye"} },
	{ name = "Eclipse Reaper", id = 49630, minTier = "boss", chance = 10, level = 520, slot = "axe", pair = 100,
	  bossOnly = true, monsters = {"Apocalypse", "Hollow Rider", "Malvorn the Hollow King", "Sludgebrass Fairy", "Vhalkareth Mortal Shell", "Vharzul the Verdant Eye"} },
	{ name = "Hellhorn Headsman", id = 49638, minTier = "boss", chance = 10, level = 445, slot = "axe", pair = 100,
	  bossOnly = true, monsters = {"Apocalypse", "Hollow Rider", "Malvorn the Hollow King", "Obliterath", "Sludgebrass Fairy", "Vharzul the Verdant Eye"} },
	{ name = "Molten Crescent", id = 49643, minTier = "boss", chance = 10, level = 1845, slot = "axe", pair = 100,
	  bossOnly = true, monsters = {"Azhkarrath the Chained Wyrm", "Forgewarden Kharzun", "Ul'thazmor", "Vaelith the Fallen Seraph"} },
	{ name = "Lich-King's Arbalest", id = 49660, minTier = "boss", chance = 10, level = 1210, slot = "distance", pair = 100,
	  bossOnly = true, monsters = {"Forgewarden Kharzun", "Ossivane the Gravecage", "Vaelith the Fallen Seraph", "Vhalkareth Mortal Shell"} },
	{ name = "Tyrant's Decree", id = 49664, minTier = "boss", chance = 10, level = 310, slot = "distance", pair = 100,
	  bossOnly = true, monsters = {"Apocalypse", "Asmorel", "Ghorzuul", "Hollow Rider", "Kharnoth", "Maldrith", "Morgashal", "Morvatan", "Obliterath", "Sludgebrass Fairy", "Velgoroth"} },
	{ name = "Almanac of Ten Storms", id = 49708, minTier = "boss", chance = 10, level = 250, slot = "shield", pair = 100,
	  bossOnly = true, monsters = {"Asmorel", "Ghorzuul", "Hollow Rider", "Kharnoth", "Maldrith", "Morgashal", "Morvatan", "Obliterath", "Sludgebrass Fairy", "Velgoroth"} },
	{ name = "Liturgy of the Noon Sun", id = 49709, minTier = "boss", chance = 10, level = 345, slot = "shield", pair = 100,
	  bossOnly = true, monsters = {"Apocalypse", "Asmorel", "Ghorzuul", "Hollow Rider", "Kharnoth", "Maldrith", "Morgashal", "Morvatan", "Obliterath", "Sludgebrass Fairy", "Velgoroth"} },
	{ name = "Glacier's Patience", id = 49724, minTier = "boss", chance = 10, level = 1420, slot = "club", pair = 100,
	  bossOnly = true, monsters = {"Azhkarrath the Chained Wyrm", "Forgewarden Kharzun", "Ossivane the Gravecage", "Vaelith the Fallen Seraph"} },
	{ name = "Skyfall Maul of Ruin", id = 49729, minTier = "boss", chance = 10, level = 1575, slot = "club", pair = 100,
	  bossOnly = true, monsters = {"Azhkarrath the Chained Wyrm", "Forgewarden Kharzun", "Ossivane the Gravecage", "Ul'thazmor", "Vaelith the Fallen Seraph"} },
	{ name = "Maul of Captive Souls", id = 49742, minTier = "boss", chance = 10, level = 840, slot = "club", pair = 100,
	  bossOnly = true, monsters = {"Malvorn the Hollow King", "Ossivane the Gravecage", "Vhalkareth Mortal Shell", "Vharzul the Verdant Eye"} },
	{ name = "Thundercall Mace", id = 49744, minTier = "boss", chance = 10, level = 360, slot = "club", pair = 100,
	  bossOnly = true, monsters = {"Apocalypse", "Asmorel", "Ghorzuul", "Hollow Rider", "Kharnoth", "Maldrith", "Morgashal", "Morvatan", "Obliterath", "Sludgebrass Fairy", "Velgoroth"} },
	{ name = "Eclipse Aegis", id = 49791, minTier = "boss", chance = 10, level = 755, slot = "body", pair = 100,
	  bossOnly = true, monsters = {"Malvorn the Hollow King", "Ossivane the Gravecage", "Vhalkareth Mortal Shell", "Vharzul the Verdant Eye"} },
	{ name = "Hellforged Carapace", id = 49796, minTier = "boss", chance = 10, level = 1660, slot = "body", pair = 100,
	  bossOnly = true, monsters = {"Azhkarrath the Chained Wyrm", "Forgewarden Kharzun", "Ossivane the Gravecage", "Ul'thazmor", "Vaelith the Fallen Seraph"} },
	{ name = "Monsoon Vestments", id = 49800, minTier = "boss", chance = 10, level = 645, slot = "body", pair = 100,
	  bossOnly = true, monsters = {"Apocalypse", "Hollow Rider", "Malvorn the Hollow King", "Vhalkareth Mortal Shell", "Vharzul the Verdant Eye"} },
	{ name = "Gravewalker Wraps", id = 49828, minTier = "boss", chance = 10, level = 580, slot = "legs", pair = 100,
	  bossOnly = true, monsters = {"Apocalypse", "Hollow Rider", "Malvorn the Hollow King", "Vhalkareth Mortal Shell", "Vharzul the Verdant Eye"} },
	{ name = "Greaves of the Blood Knight", id = 49833, minTier = "boss", chance = 10, level = 715, slot = "legs", pair = 100,
	  bossOnly = true, monsters = {"Malvorn the Hollow King", "Ossivane the Gravecage", "Vhalkareth Mortal Shell", "Vharzul the Verdant Eye"} },
	{ name = "Bulwark of the Dark Lord", id = 49839, minTier = "boss", chance = 10, level = 1150, slot = "shield", pair = 100,
	  bossOnly = true, monsters = {"Forgewarden Kharzun", "Ossivane the Gravecage", "Vaelith the Fallen Seraph", "Vhalkareth Mortal Shell", "Vharzul the Verdant Eye"} },
	{ name = "Kraken's Embrace", id = 49845, minTier = "boss", chance = 10, level = 295, slot = "shield", pair = 100,
	  bossOnly = true, monsters = {"Apocalypse", "Asmorel", "Ghorzuul", "Hollow Rider", "Kharnoth", "Maldrith", "Morgashal", "Morvatan", "Obliterath", "Sludgebrass Fairy", "Velgoroth"} },
	{ name = "Strides of the Gale", id = 49892, minTier = "boss", chance = 10, level = 1035, slot = "feet", pair = 100,
	  bossOnly = true, monsters = {"Forgewarden Kharzun", "Malvorn the Hollow King", "Ossivane the Gravecage", "Vhalkareth Mortal Shell", "Vharzul the Verdant Eye"} },
	{ name = "Wyrmhide Treads", id = 49897, minTier = "boss", chance = 10, level = 930, slot = "feet", pair = 100,
	  bossOnly = true, monsters = {"Forgewarden Kharzun", "Malvorn the Hollow King", "Ossivane the Gravecage", "Vhalkareth Mortal Shell", "Vharzul the Verdant Eye"} },
	{ name = "Circlet of the Seventh Sky", id = 49903, minTier = "boss", chance = 10, level = 610, slot = "head", pair = 100,
	  bossOnly = true, monsters = {"Apocalypse", "Hollow Rider", "Malvorn the Hollow King", "Vhalkareth Mortal Shell", "Vharzul the Verdant Eye"} },
	{ name = "Heart of the Wandering Comet", id = 49933, minTier = "boss", chance = 10, level = 325, slot = "necklace", pair = 100,
	  bossOnly = true, monsters = {"Apocalypse", "Asmorel", "Ghorzuul", "Hollow Rider", "Kharnoth", "Maldrith", "Morgashal", "Morvatan", "Obliterath", "Sludgebrass Fairy", "Velgoroth"} },
	{ name = "Rimeheart Pendant", id = 49949, minTier = "boss", chance = 10, level = 495, slot = "necklace", pair = 100,
	  bossOnly = true, monsters = {"Apocalypse", "Hollow Rider", "Malvorn the Hollow King", "Sludgebrass Fairy", "Vhalkareth Mortal Shell", "Vharzul the Verdant Eye"} },
	{ name = "Anchor of the Drifting Soul", id = 49953, minTier = "boss", chance = 10, level = 980, slot = "necklace", pair = 100,
	  bossOnly = true, monsters = {"Forgewarden Kharzun", "Malvorn the Hollow King", "Ossivane the Gravecage", "Vhalkareth Mortal Shell", "Vharzul the Verdant Eye"} },
	{ name = "Hearthless Ember Ring", id = 49975, minTier = "boss", chance = 10, level = 1090, slot = "ring", pair = 100,
	  bossOnly = true, monsters = {"Forgewarden Kharzun", "Ossivane the Gravecage", "Vaelith the Fallen Seraph", "Vhalkareth Mortal Shell", "Vharzul the Verdant Eye"} },
	{ name = "Ring of the Unspoken Oath", id = 49981, minTier = "boss", chance = 10, level = 265, slot = "ring", pair = 100,
	  bossOnly = true, monsters = {"Apocalypse", "Asmorel", "Ghorzuul", "Hollow Rider", "Kharnoth", "Maldrith", "Morgashal", "Morvatan", "Obliterath", "Sludgebrass Fairy", "Velgoroth"} },
	{ name = "Eye of the Tempest", id = 49995, minTier = "boss", chance = 10, level = 470, slot = "ring", pair = 100,
	  bossOnly = true, monsters = {"Apocalypse", "Hollow Rider", "Malvorn the Hollow King", "Obliterath", "Sludgebrass Fairy", "Vharzul the Verdant Eye"} },
	{ name = "Helm of the Drowned Cathedral", id = 50002, minTier = "boss", chance = 10, level = 425, slot = "head", pair = 100,
	  bossOnly = true, monsters = {"Apocalypse", "Hollow Rider", "Malvorn the Hollow King", "Obliterath", "Sludgebrass Fairy"} },
	{ name = "Staff of the Ninth Furnace", id = 49505, minTier = "boss", chance = 10, level = 975, slot = "wand", pair = 100,
	  bossOnly = true, monsters = {"Forgewarden Kharzun", "Malvorn the Hollow King", "Ossivane the Gravecage", "Vhalkareth Mortal Shell", "Vharzul the Verdant Eye"} },
	{ name = "Sceptre of the Deep Vein", id = 49508, minTier = "boss", chance = 10, level = 460, slot = "wand", pair = 100,
	  bossOnly = true, monsters = {"Apocalypse", "Hollow Rider", "Malvorn the Hollow King", "Obliterath", "Sludgebrass Fairy", "Vharzul the Verdant Eye"} },
	{ name = "Staff of the Long Winter", id = 49511, minTier = "boss", chance = 10, level = 535, slot = "wand", pair = 100,
	  bossOnly = true, monsters = {"Apocalypse", "Hollow Rider", "Malvorn the Hollow King", "Sludgebrass Fairy", "Vhalkareth Mortal Shell", "Vharzul the Verdant Eye"} },
	{ name = "Staff of the Ninefold Grave", id = 49515, minTier = "boss", chance = 10, level = 1135, slot = "wand", pair = 100,
	  bossOnly = true, monsters = {"Forgewarden Kharzun", "Ossivane the Gravecage", "Vaelith the Fallen Seraph", "Vhalkareth Mortal Shell", "Vharzul the Verdant Eye"} },
	{ name = "Orrery of the Bright Wanderer", id = 49517, minTier = "boss", chance = 10, level = 620, slot = "wand", pair = 100,
	  bossOnly = true, monsters = {"Apocalypse", "Hollow Rider", "Malvorn the Hollow King", "Vhalkareth Mortal Shell", "Vharzul the Verdant Eye"} },
	{ name = "Geodeheart Blade", id = 49561, minTier = "boss", chance = 10, level = 390, slot = "sword", pair = 100,
	  bossOnly = true, monsters = {"Apocalypse", "Asmorel", "Ghorzuul", "Hollow Rider", "Kharnoth", "Maldrith", "Morgashal", "Morvatan", "Obliterath", "Sludgebrass Fairy", "Velgoroth"} },
	{ name = "Mirrorflash Edge", id = 49569, minTier = "boss", chance = 10, level = 630, slot = "sword", pair = 100,
	  bossOnly = true, monsters = {"Apocalypse", "Hollow Rider", "Malvorn the Hollow King", "Vhalkareth Mortal Shell", "Vharzul the Verdant Eye"} },
	{ name = "Blade of the Unbroken Vigil", id = 49576, minTier = "boss", chance = 10, level = 715, slot = "sword", pair = 100,
	  bossOnly = true, monsters = {"Malvorn the Hollow King", "Ossivane the Gravecage", "Vhalkareth Mortal Shell", "Vharzul the Verdant Eye"} },
	{ name = "Axe of the Pyre Oath", id = 49627, minTier = "boss", chance = 10, level = 1210, slot = "axe", pair = 100,
	  bossOnly = true, monsters = {"Forgewarden Kharzun", "Ossivane the Gravecage", "Vaelith the Fallen Seraph", "Vhalkareth Mortal Shell"} },
	{ name = "Hag-Bitten Hatchet", id = 49648, minTier = "boss", chance = 10, level = 485, slot = "axe", pair = 100,
	  bossOnly = true, monsters = {"Apocalypse", "Hollow Rider", "Malvorn the Hollow King", "Obliterath", "Sludgebrass Fairy", "Vhalkareth Mortal Shell", "Vharzul the Verdant Eye"} },
	{ name = "Rootbound Arbalest", id = 49650, minTier = "boss", chance = 10, level = 875, slot = "distance", pair = 100,
	  bossOnly = true, monsters = {"Forgewarden Kharzun", "Malvorn the Hollow King", "Ossivane the Gravecage", "Vhalkareth Mortal Shell", "Vharzul the Verdant Eye"} },
	{ name = "Dawnwarden Arbalest", id = 49653, minTier = "boss", chance = 10, level = 625, slot = "distance", pair = 100,
	  bossOnly = true, monsters = {"Apocalypse", "Hollow Rider", "Malvorn the Hollow King", "Vhalkareth Mortal Shell", "Vharzul the Verdant Eye"} },
	{ name = "Stormlatch Arbalest", id = 49659, minTier = "boss", chance = 10, level = 450, slot = "distance", pair = 100,
	  bossOnly = true, monsters = {"Apocalypse", "Hollow Rider", "Malvorn the Hollow King", "Obliterath", "Sludgebrass Fairy", "Vharzul the Verdant Eye"} },
	{ name = "Ledger of the Unburied", id = 49692, minTier = "boss", chance = 10, level = 435, slot = "shield", pair = 100,
	  bossOnly = true, monsters = {"Apocalypse", "Hollow Rider", "Malvorn the Hollow King", "Obliterath", "Sludgebrass Fairy"} },
	{ name = "Atlas of the Frozen Dead", id = 49702, minTier = "boss", chance = 10, level = 765, slot = "shield", pair = 100,
	  bossOnly = true, monsters = {"Malvorn the Hollow King", "Ossivane the Gravecage", "Vhalkareth Mortal Shell", "Vharzul the Verdant Eye"} },
	{ name = "Heart of the Kiln Warden", id = 49737, minTier = "boss", chance = 10, level = 485, slot = "club", pair = 100,
	  bossOnly = true, monsters = {"Apocalypse", "Hollow Rider", "Malvorn the Hollow King", "Obliterath", "Sludgebrass Fairy", "Vhalkareth Mortal Shell", "Vharzul the Verdant Eye"} },
	{ name = "Cuirass of the Burning Step", id = 49784, minTier = "boss", chance = 10, level = 705, slot = "body", pair = 100,
	  bossOnly = true, monsters = {"Malvorn the Hollow King", "Ossivane the Gravecage", "Vhalkareth Mortal Shell", "Vharzul the Verdant Eye"} },
	-- END pack uniques of pair 100
	-- O875 "Items with story" (server/README.md "Items with story (O875)"): the rule uniques, corpse drops of the twelve
	-- dungeon bosses (boss tier x6); bossOnly keeps them out of the leveling pace (tools/unique_pace_model.lua)
	{ name = "Shroud of the Merciful Pyre", id = 23535, minTier = "boss", chance = 12, level = 180, slot = "body",
	  bossOnly = true, story = true, monsters = {"Moloveth", "Vharagoth", "Morgashal", "Vhalkareth", "Ghorzuul", "Ashvoran", "The Spawnmother",
	    "Kaelgor the Infernal Warlord", "Skaldra the Rime Queen", "The Rotmother", "Nyxareth the Void Archon", "Vharok the Blood Colossus"} },
	{ name = "Rimewake Treads", id = 26132, minTier = "boss", chance = 12, level = 220, slot = "feet",
	  bossOnly = true, story = true, monsters = {"Moloveth", "Vharagoth", "Morgashal", "Vhalkareth", "Ghorzuul", "Ashvoran", "The Spawnmother",
	    "Kaelgor the Infernal Warlord", "Skaldra the Rime Queen", "The Rotmother", "Nyxareth the Void Archon", "Vharok the Blood Colossus"} },
	{ name = "Censer of the Hollow Legion", id = 26184, minTier = "boss", chance = 12, level = 260, slot = "necklace",
	  bossOnly = true, story = true, monsters = {"Moloveth", "Vharagoth", "Morgashal", "Vhalkareth", "Ghorzuul", "Ashvoran", "The Spawnmother",
	    "Kaelgor the Infernal Warlord", "Skaldra the Rime Queen", "The Rotmother", "Nyxareth the Void Archon", "Vharok the Blood Colossus"} },
	{ name = "Ring of the Inverted Thirst", id = 13877, minTier = "boss", chance = 12, level = 300, slot = "ring",
	  bossOnly = true, story = true, monsters = {"Moloveth", "Vharagoth", "Morgashal", "Vhalkareth", "Ghorzuul", "Ashvoran", "The Spawnmother",
	    "Kaelgor the Infernal Warlord", "Skaldra the Rime Queen", "The Rotmother", "Nyxareth the Void Archon", "Vharok the Blood Colossus"} },
	{ name = "Gravespill Cuirass", id = 23537, minTier = "boss", chance = 12, level = 340, slot = "body",
	  bossOnly = true, story = true, monsters = {"Moloveth", "Vharagoth", "Morgashal", "Vhalkareth", "Ghorzuul", "Ashvoran", "The Spawnmother",
	    "Kaelgor the Infernal Warlord", "Skaldra the Rime Queen", "The Rotmother", "Nyxareth the Void Archon", "Vharok the Blood Colossus"} },
	{ name = "Treads of the Twice-Told", id = 9933, minTier = "boss", chance = 12, level = 400, slot = "feet",
	  bossOnly = true, story = true, monsters = {"Moloveth", "Vharagoth", "Morgashal", "Vhalkareth", "Ghorzuul", "Ashvoran", "The Spawnmother",
	    "Kaelgor the Infernal Warlord", "Skaldra the Rime Queen", "The Rotmother", "Nyxareth the Void Archon", "Vharok the Blood Colossus"} },
	{ name = "Amulet of the Burning Dead", id = 23554, minTier = "boss", chance = 12, level = 450, slot = "necklace",
	  bossOnly = true, story = true, monsters = {"Moloveth", "Vharagoth", "Morgashal", "Vhalkareth", "Ghorzuul", "Ashvoran", "The Spawnmother",
	    "Kaelgor the Infernal Warlord", "Skaldra the Rime Queen", "The Rotmother", "Nyxareth the Void Archon", "Vharok the Blood Colossus"} },
	{ name = "Helm of the Second Grave", id = 24261, minTier = "boss", chance = 12, level = 520, slot = "head",
	  bossOnly = true, story = true, monsters = {"Moloveth", "Vharagoth", "Morgashal", "Vhalkareth", "Ghorzuul", "Ashvoran", "The Spawnmother",
	    "Kaelgor the Infernal Warlord", "Skaldra the Rime Queen", "The Rotmother", "Nyxareth the Void Archon", "Vharok the Blood Colossus"} },
	{ name = "Chalice-Heart Pendant", id = 11329, minTier = "boss", chance = 12, level = 600, slot = "necklace",
	  bossOnly = true, story = true, monsters = {"Moloveth", "Vharagoth", "Morgashal", "Vhalkareth", "Ghorzuul", "Ashvoran", "The Spawnmother",
	    "Kaelgor the Infernal Warlord", "Skaldra the Rime Queen", "The Rotmother", "Nyxareth the Void Archon", "Vharok the Blood Colossus"} },
	{ name = "Legplates of the Patient Wound", id = 9928, minTier = "boss", chance = 12, level = 700, slot = "legs",
	  bossOnly = true, story = true, monsters = {"Moloveth", "Vharagoth", "Morgashal", "Vhalkareth", "Ghorzuul", "Ashvoran", "The Spawnmother",
	    "Kaelgor the Infernal Warlord", "Skaldra the Rime Queen", "The Rotmother", "Nyxareth the Void Archon", "Vharok the Blood Colossus"} },
	{ name = "Oathbound Greaves", id = 27286, minTier = "boss", chance = 12, level = 850, slot = "legs",
	  bossOnly = true, story = true, monsters = {"Moloveth", "Vharagoth", "Morgashal", "Vhalkareth", "Ghorzuul", "Ashvoran", "The Spawnmother",
	    "Kaelgor the Infernal Warlord", "Skaldra the Rime Queen", "The Rotmother", "Nyxareth the Void Archon", "Vharok the Blood Colossus"} },
	{ name = "Ring of the Frozen Pyre", id = 10309, minTier = "boss", chance = 12, level = 1000, slot = "ring",
	  bossOnly = true, story = true, monsters = {"Moloveth", "Vharagoth", "Morgashal", "Vhalkareth", "Ghorzuul", "Ashvoran", "The Spawnmother",
	    "Kaelgor the Infernal Warlord", "Skaldra the Rime Queen", "The Rotmother", "Nyxareth the Void Archon", "Vharok the Blood Colossus"} },
	-- BEGIN uniques of the Slaughtering Grounds (O1177): only its curses bring them (slaughter_config.lua gift)
	{ name = "Butcher's Tally", id = 49979, minTier = "boss", chance = 1, level = 120, slot = "ring", pair = 100, grounds = true,
	  bossOnly = true, monsters = {"Slaughtering Grounds"} },
	{ name = "Fourgate Treads", id = 51886, minTier = "boss", chance = 1, level = 250, slot = "feet", pair = 113, grounds = true,
	  bossOnly = true, monsters = {"Slaughtering Grounds"} },
	{ name = "Collar of the Locked Haul", id = 49954, minTier = "boss", chance = 1, level = 400, slot = "necklace", pair = 100, grounds = true,
	  bossOnly = true, monsters = {"Slaughtering Grounds"} },
	{ name = "Tenth Wave Signet", id = 49970, minTier = "boss", chance = 1, level = 650, slot = "ring", pair = 100, grounds = true,
	  bossOnly = true, monsters = {"Slaughtering Grounds"} },
	{ name = "Slaughterfloor Striders", id = 49872, minTier = "boss", chance = 1, level = 900, slot = "feet", pair = 100, grounds = true,
	  bossOnly = true, monsters = {"Slaughtering Grounds"} },
	{ name = "Cursebearer's Choker", id = 49936, minTier = "boss", chance = 1, level = 1300, slot = "necklace", pair = 100, grounds = true,
	  bossOnly = true, monsters = {"Slaughtering Grounds"} },
	{ name = "Ring of the Third Choice", id = 49971, minTier = "boss", chance = 1, level = 1800, slot = "ring", pair = 100, grounds = true,
	  bossOnly = true, monsters = {"Slaughtering Grounds"} },
	{ name = "Last to Leave", id = 49960, minTier = "boss", chance = 1, level = 2300, slot = "necklace", pair = 100, grounds = true,
	  bossOnly = true, monsters = {"Slaughtering Grounds"} },
	-- END uniques of the Slaughtering Grounds (O1177): only its curses bring them (slaughter_config.lua gift)
}

-- name (and lower-case name) -> entry
ChaosUniqueByName = {}
-- server id -> entry
ChaosUniqueById = {}
for _, e in ipairs(ChaosUniqueItems) do
	ChaosUniqueByName[e.name] = e
	ChaosUniqueByName[e.name:lower()] = e
	ChaosUniqueById[e.id] = e
end

if not ChaosUniqueSpecs then
	dofile('data/lib/chaos_unique_specs.lua')
end

-- Turn a freshly created base item into its unique: name, article, description, attack/defense/armor... as item
-- attributes, skills/critical/leech/absorbs as the custom attributes the stock rarity scripts apply on equip.
-- Returns true when the item id has a unique spec.
function ChaosMakeUnique(item)
	local spec = item and ChaosUniqueSpecs[item:getId()]
	if not spec then
		return false
	end
	item:setAttribute(ITEM_ATTRIBUTE_NAME, spec.name)
	if spec.article ~= "" then
		item:setAttribute(ITEM_ATTRIBUTE_ARTICLE, spec.article)
	end
	item:setAttribute(ITEM_ATTRIBUTE_DESCRIPTION, spec.description)
	for key, value in pairs(spec.attributes) do
		item:setAttribute(key, value)
	end
	for key, value in pairs(spec.custom) do
		item:setCustomAttribute(key, value)
	end
	-- built-in Chaos modifiers and legendary powers (spec.mods, attribute `mods` of chaos_items.xml): stored as T8
	-- modifiers, read and capped like rolled ones (chaos_item_mods.lua); no orb touches a unique (chaos_crafting.lua)
	if spec.mods then
		if not ChaosItemMods then
			dofile("data/lib/chaos_item_mods.lua")
		end
		for _, m in ipairs(spec.mods) do
			ChaosItemMods.set(item, m[1], m[2], 8)
		end
	end
	item:setCustomAttribute("chaos_unique", 1)
	if ChaosIdentify and ChaosIdentify.is(item) then -- O1176: whoever writes the numbers identifies it
		item:removeCustomAttribute(ChaosIdentify.ATTR)
	end
	if spec.set then
		item:setCustomAttribute("chaos_set", spec.set) -- a set piece (chaos_item_sets.lua)
	end
	return true
end

-- The uniques with an equip rule of their own (spec `equip`): data/lib/chaos_unique_equip.lua, called from the movement
-- script tools/install_unique_equip.py writes (server/README.md "Unique equip rules").
if not ChaosUniqueEquip then
	dofile('data/lib/chaos_unique_equip.lua')
end

-- Give one unique to a player (admin/quest/reward helper). Accepts the name (case-insensitive) or the server id.
-- Returns the Item, or nil + reason. Falls back to dropping on the floor if the backpack is full.
function ChaosGiveUnique(player, name)
	local e = type(name) == "number" and ChaosUniqueById[name] or ChaosUniqueByName[tostring(name)] or ChaosUniqueByName[tostring(name):lower()]
	if not e then
		return nil, "unknown unique: " .. tostring(name)
	end
	if not player or not player.addItem then
		return nil, "no player"
	end
	local item = player:addItem(e.id, 1, true)
	if not item then
		return nil, "could not create " .. e.name
	end
	ChaosMakeUnique(item)
	if player.sendTextMessage then
		player:sendTextMessage(MESSAGE_EVENT_ADVANCE or MESSAGE_INFO_DESCR, tr(player, "You received %s.", e.name))
	end
	return item
end

-- ---------------------------------------------------------------------------
-- Item sets: data/lib/chaos_item_sets.lua (the sets, bonuses and sources: chaos_item_sets_config.lua; the game side:
-- data/scripts/chaos/itemsets.lua). Every set piece is a unique; the pieces with monster or world boss drops are
-- added to ChaosUniqueItems here (set = key), the raid, Descent, rift and dungeon pieces drop through their own rolls.
-- ChaosSets[key] = the set ({key, name, pieces = [{id, name, slot, hands, level}], bonuses, sources, ...}).
-- ---------------------------------------------------------------------------
dofile("data/lib/chaos_item_sets.lua")
ChaosItemSets.register(ChaosUniqueItems, ChaosUniqueByName, ChaosUniqueById)
ChaosSets = ChaosItemSets.byKey
