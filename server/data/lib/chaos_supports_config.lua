-- Spell supports: every number (data/lib/chaos_supports.lua reads it; overview data/scripts/chaos/SUPPORTS.md).
-- Plain table, loaded with  ChaosSupportsConfig = dofile("data/lib/chaos_supports_config.lua"). It is read in two Lua
-- states: the scripts state (data/scripts/chaos/supports.lua: sockets, window, hit effects, drops) and the spell state
-- (data/spells/chaos/_supports.lua: cast context, mana refund, cooldown). Lua 5.1 / LuaJIT and 5.3.
--
-- Item ids: one server id per support and level, firstId + (type - 1) * 5 + (level - 1) = 32101..32200. They are new
-- items.otb nodes (server/tools/install_supports.py), copies of the stock rune stones named in `sprites` (stackable,
-- use-with) with a look of their own: client ids clientFirstId + (server id - firstId) = 38658..38757, the 100 rune
-- stones of pair 46 (client/MANIFEST.md "Support rune looks", client/tools/sprites/gen_support_runes_art.py). Ranges in use: gems 32001..32035, salvage 32051, art 33000..,
-- pack items 36000.., donor items 40000...

return {
	firstId = 32101,
	-- client id of the first rune's own look (pair 46); nil = the items keep the stock rune stones' looks (the fallback:
	-- set it to nil until the client is on pair 46 and run install_supports.py again, which turns the nodes back)
	clientFirstId = 38658,
	levels = 5,

	-- the five levels carry the item rarity names and colours (Common .. Mythic of the gear rarities)
	levelNames = {"Common", "Rare", "Epic", "Legendary", "Mythic"},
	levelColors = {"#c4cebc", "#1e963e", "#e32121", "#f6fa07", "#a30ff6"},

	-- stock rune stones (server ids) the items copy for their flags (client id = server id - 2656); index = `sprite` of a support
	sprites = {24685, 24686, 24687, 24689, 24690, 24693, 24694, 24695, 24696, 24698},

	-- what a spell is, for the compatibility rules (supports.lua works it out from data/spells/spells.xml with the
	-- spellbook parser: damage + single target = single, damage otherwise = area, heal = heal, the rest = buff).
	-- override: spell id -> kind, where the parse is wrong. none: spells that never get sockets.
	kinds = {"single", "area", "heal", "buff"},
	kindNames = {single = "single target", area = "area", heal = "healing", buff = "buff / utility"},
	-- (checked against the parse of every Chaos spell on a test server: the strikes that deal damage through a helper,
	-- ChaosSpell.weaponStrike / the Monk and Templar helpers, read as buffs)
	kindOverride = {
		[202] = "single", -- Forked Storm: one bolt that jumps
		[242] = "single", -- Shuriken Barrage: one target plus jumps
		[219] = "single", -- Hail of Dawn: every arrow on the target
		[185] = "area", -- Corpse Explosion: bursts around the target
		[186] = "buff", -- Bone Golem: a summon
		[182] = "single", -- Withering Curse
		[188] = "area", -- Bone Offering: a skeleton bursts
		[63] = "single", [64] = "single", [68] = "single", [69] = "single", [71] = "single", -- Monk strikes
		[189] = "single", [198] = "single", -- Radiant Smite, Judgement
		[236] = "single", [240] = "single", [244] = "single", -- Shuriken Toss, Shadow Step, Iaijutsu
		[73] = "area", [74] = "area", -- Blade Flurry, Iaido Sweep (weapon strikes on every monster hit)
		-- the pack tools (data/spells/chaos/_packtools.lua): Palm Shockwave, Shadow Ricochet, Iron Chain, Bone Shrapnel,
		-- Sanctified Ground, Shield Wave, Fan of Knives
		[194] = "area", [195] = "area", [196] = "area", [197] = "area", [137] = "area", [170] = "area", [136] = "area",
		-- the snares (data/spells/chaos/_snares.lua): a brand rune socketed in them picks their element
		[99] = "area", [100] = "area", [104] = "buff", -- Snare Trap, Seeker Mine, Detonate Mines
		-- the attack kit (owner 2026-10-23, data/spells/chaos/_attackkit.lua; the strikes are dealt by the shared cast, so
		-- the parse sees no damage call): single target and damage over time
		[2] = "single", [19] = "single", [23] = "single", [24] = "single", [43] = "single", [45] = "single",
		[57] = "single", [80] = "single", [82] = "single", [88] = "single", [90] = "single", [106] = "single",
		[113] = "single", [121] = "single", [127] = "single", [131] = "single", [138] = "single", [140] = "single",
		-- the attack kit: circles, bursts around the caster, waves and lines
		[39] = "area", [42] = "area", -- Rending Pounce (the wolves bite every monster around the target), Grave Nova (O468: sockets)
		[9] = "area", [22] = "area", [38] = "area", [56] = "area", [62] = "area", [84] = "area", [87] = "area",
		[89] = "area", [107] = "area", [112] = "area", [118] = "area", [119] = "area", [120] = "area", [122] = "area",
		[126] = "area", [128] = "area", [129] = "area", [139] = "area", [141] = "area",
		-- the attack kit (O254): seven support ids turned into attack spells
		[203] = "single", [134] = "area", [29] = "area", [241] = "area", [193] = "area", [67] = "area", [250] = "area",
		-- the level 500 line spell quest spells (attack_kit_config.lua, `quest = 1`): a circle, a line or a wave each
		[142] = "area", [149] = "area", [152] = "area", [155] = "area", [158] = "area", [172] = "area", [177] = "area",
		-- the level 1200 ultimates (`quest = 3`): Death Between Heartbeats and Heaven's Ninth Gate hit one target
		[148] = "area", [151] = "area", [154] = "area", [157] = "single", [160] = "area", [174] = "single", [237] = "area",
		-- the level 800 buffs (no damage; the parse would call them buffs too): Ironbound Oath, Unblinking Gaze, Veil of Whispers,
		-- Shroud of Knives, Dirge of the Legion, Lotus Stance, Mantle of Dawn
		[143] = "buff", [150] = "buff", [153] = "buff", [156] = "buff", [159] = "buff", [173] = "buff", [178] = "buff",
		-- Monk line (O982): strikes and the chain single, the line, rings, dash, burst, cone and ultimates area, the
		-- self and group heals heal, auras, buffs and debuffs buff
		[391] = "single", [394] = "single", [400] = "single", [409] = "single", [412] = "single",
		[392] = "area", [393] = "area", [395] = "area", [401] = "area", [402] = "area", [403] = "area", [404] = "area",
		[410] = "area", [411] = "area", [413] = "area",
		[399] = "heal", [408] = "heal", [417] = "heal",
		[396] = "buff", [397] = "buff", [398] = "buff", [405] = "buff", [406] = "buff", [407] = "buff", [414] = "buff",
		[415] = "buff", [416] = "buff",
		-- Mystic line (O982, data/spells/chaos/_mysticline.lua: the casts go through the shared code, the parse sees no damage
		-- or heal call): Ember Darts and Mirror Needle one target plus a jump or a copy, the other attacks areas; auras, buffs and
		-- debuffs buffs; the three heals heals
		[310] = "single", [328] = "single",
		[311] = "area", [312] = "area", [313] = "area", [314] = "area", [319] = "area", [320] = "area", [321] = "area",
		[322] = "area", [323] = "area", [329] = "area", [330] = "area", [331] = "area", [332] = "area",
		[315] = "buff", [316] = "buff", [317] = "buff", [324] = "buff", [325] = "buff", [326] = "buff", [333] = "buff",
		[334] = "buff", [335] = "buff",
		[318] = "heal", [327] = "heal", [336] = "heal",
		-- Necromancer line (O982): the scripts call _necro_new.lua, so the parse reads every one as a buff; the attacks and the
		-- heals by their shape (a chain or a delayed blast on one target is single), the auras, buffs and debuffs stay buffs
		[364] = "single", [365] = "single", [366] = "area", [367] = "area", [368] = "area", [372] = "heal",
		[373] = "single", [374] = "single", [375] = "area", [376] = "area", [377] = "area", [381] = "heal",
		[382] = "single", [383] = "area", [384] = "area", [385] = "area", [386] = "area", [390] = "heal",
		[369] = "buff", [370] = "buff", [371] = "buff", [378] = "buff", [379] = "buff", [380] = "buff",
		[387] = "buff", [388] = "buff", [389] = "buff",
		-- Thief line (O982, docs/NOVAS_MAGIAS.md 7): single target and chain single; zone, delay, cross, dash, wave, line and the
		-- ultimates area; the heals heal; the auras, buffs and debuffs buff
		[337] = "single", [338] = "area", [339] = "area", [340] = "area", [341] = "area", [342] = "buff", [343] = "buff",
		[344] = "buff", [345] = "heal",
		[346] = "area", [347] = "single", [348] = "area", [349] = "area", [350] = "area", [351] = "buff", [352] = "buff",
		[353] = "buff", [354] = "heal",
		[355] = "single", [356] = "area", [357] = "area", [358] = "area", [359] = "area", [360] = "buff", [361] = "buff",
		[362] = "buff", [363] = "heal",
		-- Templar line (O982): single 418 427 436; area (circle, line, wave, delayed, cross, phased) 419-422 428-431 437-440;
		-- heal 426 435 444; aura, buff, debuff 423-425 432-434 441-443
		[418] = "single", [427] = "single", [436] = "single",
		[419] = "area", [420] = "area", [421] = "area", [422] = "area", [428] = "area", [429] = "area", [430] = "area",
		[431] = "area", [437] = "area", [438] = "area", [439] = "area", [440] = "area",
		[426] = "heal", [435] = "heal", [444] = "heal",
		[423] = "buff", [424] = "buff", [425] = "buff", [432] = "buff", [433] = "buff", [434] = "buff", [441] = "buff",
		[442] = "buff", [443] = "buff",
		-- Warrior line (O982, docs/NOVAS_MAGIAS.md 7): single target and chain single, zone / cross / dash / wave / phased area,
		-- self heals heal, auras, buffs and debuffs buff
		[256] = "single", [257] = "area", [258] = "area", [259] = "area", [260] = "area",
		[261] = "buff", [262] = "buff", [263] = "buff", [264] = "heal",
		[265] = "single", [266] = "area", [267] = "area", [268] = "single", [269] = "area",
		[270] = "buff", [271] = "buff", [272] = "buff", [273] = "heal",
		[274] = "area", [275] = "area", [276] = "area", [277] = "area", [278] = "area",
		[279] = "buff", [280] = "buff", [281] = "buff", [282] = "heal",
		-- Ranger line (O982): the scripts call _new_spells_ranger.lua, so the parse reads every one as a buff; the attacks and the
		-- heals by their shape (a chain or an aimed shot on one target is single), the auras, buffs and debuffs stay buffs
		[283] = "single", [284] = "single", [285] = "area", [286] = "area", [287] = "area", [291] = "heal",
		[292] = "area", [293] = "single", [294] = "single", [295] = "area", [296] = "area", [300] = "heal",
		[301] = "area", [302] = "area", [303] = "area", [304] = "single", [305] = "area", [309] = "heal",
		[288] = "buff", [289] = "buff", [290] = "buff", [297] = "buff", [298] = "buff", [299] = "buff",
		[306] = "buff", [307] = "buff", [308] = "buff",
	},

	-- ------------------------------------------------------------------ the supports
	-- key, name (item: "<level name> <name> rune"), sprite (index into sprites), weight (drops), fits = spell kinds,
	-- group (one support of a group per spell), values per level (value2 where a support has two numbers),
	-- text = the effect, %1 = value, %2 = value2. icon = client/overlay/data/images/game/supports/<key>.png
	supports = {
		{key = "emberbrand", name = "Emberbrand", sprite = 1, weight = 6, fits = {"single", "area"}, group = "brand",
			element = "fire", values = {7, 10, 13, 16, 20},
			text = "%1%% of the spell's damage is added as extra fire damage"},
		{key = "rimebrand", name = "Rimebrand", sprite = 2, weight = 6, fits = {"single", "area"}, group = "brand",
			element = "ice", values = {7, 10, 13, 16, 20},
			text = "%1%% of the spell's damage is added as extra ice damage"},
		{key = "dawnbrand", name = "Dawnbrand", sprite = 3, weight = 6, fits = {"single", "area"}, group = "brand",
			element = "holy", values = {7, 10, 13, 16, 20},
			text = "%1%% of the spell's damage is added as extra holy damage"},
		{key = "gravebrand", name = "Gravebrand", sprite = 4, weight = 6, fits = {"single", "area"}, group = "brand",
			element = "death", values = {7, 10, 13, 16, 20},
			text = "%1%% of the spell's damage is added as extra death damage"},
		{key = "stormbrand", name = "Stormbrand", sprite = 5, weight = 6, fits = {"single", "area"}, group = "brand",
			element = "energy", values = {7, 10, 13, 16, 20},
			text = "%1%% of the spell's damage is added as extra energy damage"},
		{key = "quickening", name = "Quickening", sprite = 6, weight = 10, fits = {"single", "area", "heal", "buff"},
			values = {6, 9, 12, 15, 18},
			text = "Cooldown -%1%%"},
		{key = "thrift", name = "Thrift", sprite = 6, weight = 10, fits = {"single", "area", "heal", "buff"},
			values = {6, 9, 12, 15, 20},
			text = "Mana cost -%1%%, given back right after the cast"},
		{key = "keenedge", name = "Keen Edge", sprite = 7, weight = 9, fits = {"single", "area"},
			values = {2, 3, 5, 6, 8}, values2 = {50, 50, 50, 50, 50}, -- two thirds, like every crit chance (patch 0004)
			text = "+%1%% chance per hit to strike critically for +%2%% damage"},
		{key = "echo", name = "Echo", sprite = 8, weight = 7, fits = {"single", "area"},
			values = {15, 20, 25, 30, 35}, values2 = {50, 50, 50, 50, 50},
			text = "%1%% chance per cast that the spell's hits strike again 0.5 s later for %2%% damage"},
		{key = "fork", name = "Fork", sprite = 8, weight = 7, fits = {"single"},
			values = {1, 1, 2, 2, 3}, values2 = {35, 40, 45, 50, 55},
			text = "The hit forks to %1 more enemies within 3 sqm for %2%% of it"},
		{key = "breadth", name = "Breadth", sprite = 9, weight = 7, fits = {"area"},
			values = {1, 1, 1, 1, 2}, values2 = {35, 40, 45, 50, 55},
			text = "Enemies within %1 sqm of the hit ones that the spell missed take %2%% of the average hit (max 6)"},
		{key = "shatter", name = "Shatter", sprite = 9, weight = 7, fits = {"single"},
			values = {20, 25, 30, 35, 40},
			text = "Enemies next to the target take %1%% of the hit (max 4)"},
		{key = "deathburst", name = "Deathburst", sprite = 10, weight = 6, fits = {"single", "area"},
			values = {25, 30, 35, 40, 50},
			text = "A kill by the spell bursts the corpse: enemies within 2 sqm take %1%% of the killing hit (once per cast)"},
		{key = "surge", name = "Surge", sprite = 7, weight = 6, fits = {"single", "area"},
			values = {30, 35, 40, 50, 60},
			text = "A critical hit of the spell blasts the enemies next to the target for %1%% of it (once per cast)"},
		{key = "reprisal", name = "Reprisal", sprite = 10, weight = 6, fits = {"single", "area", "heal", "buff"},
			values = {40, 55, 70, 85, 100},
			text = "For 8 s after the cast, a monster's hit on you has a 25%% chance to strike it back for %1%% of the hit"},
		{key = "bloodthirst", name = "Bloodthirst", sprite = 4, weight = 8, fits = {"single", "area"},
			values = {2, 3, 4, 5, 6},
			text = "Heals you for %1%% of the spell's damage (at most 8%% of your max health per cast)"},
		{key = "siphon", name = "Siphon", sprite = 2, weight = 8, fits = {"single", "area"},
			values = {10, 15, 20, 25, 30},
			text = "Restores %1 mana per 1000 damage of the spell (at most 5%% of your max mana per cast)"},
		{key = "sunder", name = "Sunder", sprite = 1, weight = 7, fits = {"single", "area"},
			values = {5, 8, 11, 14, 18},
			text = "Ignores %1 points of a monster's resistance to the spell's element (never below 0)"},
		{key = "hex", name = "Hex", sprite = 3, weight = 7, fits = {"single", "area"},
			values = {3, 4, 5, 6, 8},
			text = "Monsters hit take +%1%% damage from everyone for 4 s (the strongest hex counts)"},
		{key = "mercy", name = "Mercy", sprite = 5, weight = 7, fits = {"heal"},
			values = {5, 8, 11, 14, 18},
			text = "The spell heals %1%% more"},
	},

	-- O471 (2026-11-10): the damage runes count at most this level's value in a hit. A Mythic rune (level 5) stays what it is, shows
	-- its own level and name, and counts as a Legendary one (level 4): Echo 30 (35), Hex 6 (8), Keen Edge 6 (8).
	-- The values of level 5 stay in `values` above (the Mythic row of the Codex shows the value that counts). Sunder is no entry
	-- here: its points count into the penetration total of 20 (ChaosItemMods.penLeft). Owned Mythic runes keep working.
	levelCeiling = {keenedge = 4, echo = 4, hex = 4},
	ceilingNote = "Counts as Legendary: the damage runes count at most their level 4 value.",

	-- O701 (2026-11-21, owner): the brands are 7 / 10 / 13 / 16 / 20 (was 20 .. 60, counting 50 at Mythic): no ceiling, Mythic counts 20,
	-- near the 12% of a Perfect gem and the 17.5% of Echo.
	-- caps on the summed value of one support key on one spell (with option 2, extra sources may add up)
	caps = {quickening = 30, thrift = 30, keenedge = 13, echo = 40, bloodthirst = 8, siphon = 40, sunder = 25,
		hex = 10, mercy = 25},

	-- the fixed numbers of the effects
	effect = {
		cooldownMinMs = 1000, -- Quickening never takes a cooldown below this
		echoDelay = 500, -- ms
		forkRange = 3,
		breadthMax = 6,
		shatterMax = 4,
		burstRadius = 2,
		reprisalWindow = 8, -- seconds after the cast
		reprisalChance = 25, -- percent per monster hit
		reprisalCooldown = 1000, -- ms between two strikes back
		reprisalMaxShare = 25, -- a strike back is at most this % of your max health
		bloodthirstMaxShare = 8, -- % of max health per cast
		siphonMaxShare = 5, -- % of max mana per cast
		hexDuration = 4000 -- ms
	},

	-- ------------------------------------------------------------------ sockets
	-- 1st socket: when the character may cast the spell. 2nd: character level >= spell level + second.add (at least
	-- second.min). 3rd: level >= spell level + third.add (at least third.min) and opened once per spell and character
	-- with third.orbs Orbs of Sockets (chaos_gems_config.lua socketOrb) at the support window.
	maxSockets = 3,
	second = {add = 60, min = 80},
	third = {add = 150, min = 200, orbs = 2},

	-- removing a rune at the window: "Remove" gives it back for this much gold by level (bank first, then the
	-- backpack), "Shatter" destroys it for free. The same numbers as the gems (chaos_gems_config.lua removeCost).
	removeCost = {2000, 6000, 20000, 60000, 200000},

	-- ------------------------------------------------------------------ storages (player)
	-- base + spell id * 4 + 0: 1 = the 3rd socket is opened; + 1..3: the rune (server id) in that socket.
	-- 7110000 - 7111999 reserved (spell ids 0 .. 499). The cast context keys sit just below.
	storageBase = 7110000,
	maxSpellId = 499,
	storageContext = 7109990, -- serial * 1000 + spell id while a spell's own hits run (spell state writes it)
	storageReprisal = 7109991, -- spell id of the last cast with Reprisal
	storageReprisalUntil = 7109992, -- os.time() until Reprisal answers hits

	-- which spells get sockets: instants with a spell id of their own (a spell id used twice gets none), not
	-- conjuring, not house spells. stockSpells = false limits it to the Chaos spells (scripts under chaos/).
	stockSpells = true,
	-- utility spells: no sockets (owner 2026-11-06). Runes already in them go back to the player at login, and an
	-- opened third socket gives its Orbs of Sockets back (supports.lua S.releaseUtility). Light, food, find person,
	-- haste, levitate, rope, invisibility, illusion, Town Portal, Flickerdash, Vigil of Haste, Warhorse Rush
	-- O468: 9 Rift Cleaver, 38 Mirror Shards, 39 Rending Pounce, 42 Grave Nova, 45 Gutting Slash and 134 Gale Volley are damage
	-- spells (they sat here from before the attack kit and the wolf spells took those ids) and have sockets now
	none = {6, 10, 11, 20, 44, 75, 76, 81, 93, 161, 232, 254},

	-- ------------------------------------------------------------------ drops (the Chaos loot layer, loot.lua)
	-- chance per kill in 1/10000 by monster tier x the loot layer's rate x item find (gems: 25/150/500/1500/3000)
	drop = {
		chance = {normal = 10, magic = 60, rare = 200, legendary = 700, boss = 1500},
		-- level weights by monster level: the gems' table (chaos_gems_config.lua drop.levelWeights)
		tierUp = {legendary = 25, boss = 40},
		-- drop chance x mult from this monster level up (the late hunts, owner request): first row whose level the
		-- monster reaches, from the top
		levelMult = {{800, 2.5}, {500, 2}}
	},
	-- rewards: like the gems' (count = runes per reward, a fraction is the chance of one more; weights = level 1..5)
	rewards = {
		rift = {base = 0.3, perTier = 0.1,
			tierWeights = {{3, {60, 35, 5, 0, 0}}, {6, {30, 45, 20, 5, 0}}, {10, {10, 35, 35, 17, 3}},
				{999, {0, 20, 40, 30, 10}}}},
		bounty = {chance = {hunt = 10, elite = 20, boss = 50}, count = 1}, -- band weights: the gems' bounty table
		worldboss = {count = 1, countShare = 1, weights = {0, 15, 45, 30, 10}}
	}
}
