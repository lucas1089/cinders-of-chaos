-- keystone_balance_config.lua: the limits and the assumptions of the keystone viability model (O873 item 3,
-- server/tools/keystone_model.py; server/README.md "Keystone viability model (O873)"). Pure data, read only by the model.
--
-- The question: is a build that takes one keystone still a real build of its class? The model takes the class's
-- no-keystone build at levels 500 and 1000 (class damage of class_dps_model.py, health, damage taken and healing of
-- survival_model.py's median build, the weapon / spell / minion parts of class_dps_measured.csv) and moves its parts by
-- what the keystone does, read from the keystone's own config (tools/keystone_numbers.lua). Computed, not measured;
-- where O452 measured a keystone in game the measured rows are used (`measured`).
--
-- Value of a build: D x S^w. D is the mean of the damage factor on one target and on a pack of five, S the survival
-- factor (pool over the damage taken net of the keystone's own healing, against the class build without it), w below.

local TOP = "over +10% and under +25%: the bottom-up rule touches the top only above +25% (O873 item 8)"

ChaosKeystoneBalanceConfig = {
	levels = {500, 1000},

	-- the band of the value against the class's build without the keystone (the plan of O873: -15%..+10%)
	band = {low = -0.15, high = 0.10},
	-- the owner's rule of 2026-11-09: a specialised build at most +40% over its class default, in its specialty
	-- (the best of: one target, five targets, survival)
	specialtyCap = 0.40,
	-- no exception reaches past this value (the season balance's top rule, O873 item 8) nor past the specialty cap
	topRule = 0.25,
	-- a hunting build is judged on clear speed first: 10% tougher counts as 5% faster (half the weight of damage)
	survivalWeight = 0.5,

	-- share of a class's damage done by its minions (not in class_dps_measured.csv, which holds the owner's own hits):
	-- Beastmaster wolves companion_model.py "share of damage: wolves tree" (59% at 500 by its 400 / 700 rows, 56% at 1000);
	-- Necromancer and Lich minion_model.py "minion share" (46% / 49%); Bone Lord 62% (data/spells/README.md "60-65%
	-- minions", the reason of ksGraveCovenant classMinionHit)
	minionShare = {
		beastmaster = {[500] = 0.59, [1000] = 0.56},
		necromancer = {[500] = 0.46, [1000] = 0.49},
		lich = {[500] = 0.46, [1000] = 0.49},
		bonelord = {[500] = 0.62, [1000] = 0.62},
	},

	-- the fight the model assumes (each with its reason)
	assume = {
		-- a weapon attack every 2 s (the attack speed of the stock weapons with the O426 cap far away): a 4 s bleed
		-- that a stronger one replaces delivers half its share before the next hit replaces it
		weaponIntervalMs = 2000,
		-- weapon hits on one target before it dies or the player turns: a boss / dummy fight and a hunt pack of five
		hitsPerTarget1 = 30, hitsPerTarget5 = 4,
		-- critical chance and multiplier of a typical build at 500-1000 (gear and tree, critical_config.lua base 1.5x)
		critChance = 0.10, critMulti = 1.5,
		-- enemies next to the crit target that a 1 sqm burst reaches in a pack of five, and the share of crits the
		-- 0.8 s cooldown lets through at a hit about every 0.5 s
		adjacent = 3, cascadeIcd = 0.7,
		-- share of the 5 target spell damage done by single target casts (a crit burst works from those)
		singleSpell5 = 0.3,
		-- share of the damage taken that is melee / ranged weapon damage (survival_model.py packs: about 70% physical)
		physicalTaken = 0.70,
		-- time below half health in a hunt (Immovable, Undying Rage)
		lowHealthTime = 0.30,
		-- Arcane Echo: share of the area casts outside the 3 s cooldown
		echoFree = 0.6,
		-- Overload: share of spell casts that follow a cast of another element (a two element rotation alternates often)
		overloadShare = 0.5,
		-- Hunter's Focus / Opening Shot use hitsPerTarget; Longshot: the distance a Ranger keeps in a hunt
		longshotSqm = 4,
		-- Hobbling Shot: share of hits on a hobbled target (25% chance, 3 s, a hit every 2 s)
		hobbled = 0.35,
		-- Momentum: movement speed above the base in a hunt (boots, haste; the lines with speed lanes)
		speedAbove = 30,
		-- Rampage: time with full stacks (kills keep it: a pack; a boss fight gives few kills)
		rampageUptime1 = 0.2, rampageUptime5 = 0.8,
		-- Living Shadow: time inside the 4 s window (a dodge or leaving Shadow Veil)
		shadowUptime = 0.35,
		-- Thief line: share of the damage that is poison, and of weapon hits on a poisoned target (Poison Blades)
		poisonShare = 0.25, poisonedHits = 0.7,
		-- Contagion Rite: a death puts the neighbours back at full poison; on a dying pack about one more poison share
		contagionGain = 1.0,
		-- Bone Lord: share of its minion damage done by the Bone Golem (Bone Colossus)
		golemShare = 0.35,
		-- Monk line (Scarred Discipline): time holding 3+ chi in a hunt
		chiUptime = 0.8,
		-- Templar line: the own defence aura's reduction (class_auras_config.lua, the median of the three)
		templarAura = 0.08,
		-- magic level of a Templar at 500 / 1000 (the O452 rig: 111 / 140)
		magicLevel500 = 111, magicLevel1000 = 140,
		-- Snarewright's Creed: share of the damage done by snares in a Ranger / Thief rotation that sets them
		snareShare = 0.20,
		-- a dying pack of five: a death's shatter / explosion of share x the monster's maximum health on the others takes
		-- share x (4 + 3 + 2 + 1) / 5 of the pack's health off. The perLevel caps (Lattice 12 x level, Corpse Detonation
		-- 15 x level) bind only on monsters over 240 / 125 x the player's level in health: no hunt monster of 500-1000
		deathsInPack = 10,
		-- Open Hand Creed on the classes O452 did not measure: the factor on the weapon part. The Warrior and the
		-- Juggernaut fight with the Templar's one-handed weapon (the mean of its measured +10..+21% on a weapon part of
		-- about 0.3: x1.15 hit for hit doubles that, held at 1.15); the Ninja and the Samurai the Thief's blade code
		-- (measured -8% / +10%: x1.0); the Ranger line gives up its bow and its range (x0.5, a melee keystone for a ranged
		-- class); the casters' wand hits and the fist hits are both small (x1.0)
		openHand = {warrior = 1.15, juggernaut = 1.15, ninja = 1.0, samurai = 1.0, ranger = 0.5, deadeye = 0.5,
			beastmaster = 0.5, mystic = 1.0, elementalist = 1.0, illusionist = 1.0, necromancer = 1.0, lich = 1.0,
			bonelord = 1.0},
	},

	-- the element shares of each class's own damage (the kits of docs/CLASSES.md and the rotations of rotation_sim.py,
	-- rounded): elemental (not physical), the favoured element (Attunement locks it), fire and holy (Sigil of Cinders),
	-- ice (Winter's Lattice) and fire and energy (Lattice's price)
	elements = {
		mystic = {elemental = 1.0, locked = 0.5, fireHoly = 0.15, ice = 0.45, fireEnergy = 0.55},
		elementalist = {elemental = 1.0, locked = 0.5, fireHoly = 0.05, ice = 0.45, fireEnergy = 0.5},
		illusionist = {elemental = 0.9, locked = 0.6, fireHoly = 0.1, ice = 0.2, fireEnergy = 0.4},
		necromancer = {elemental = 0.95, locked = 0.85, fireHoly = 0.0, ice = 0.1, fireEnergy = 0.05},
		lich = {elemental = 0.95, locked = 0.85, fireHoly = 0.0, ice = 0.2, fireEnergy = 0.05},
		bonelord = {elemental = 0.9, locked = 0.85, fireHoly = 0.0, ice = 0.05, fireEnergy = 0.05},
		templar = {elemental = 0.6, locked = 0.8, fireHoly = 0.6, ice = 0.0, fireEnergy = 0.1},
		inquisitor = {elemental = 0.65, locked = 0.8, fireHoly = 0.65, ice = 0.0, fireEnergy = 0.1},
		sentinel = {elemental = 0.5, locked = 0.8, fireHoly = 0.5, ice = 0.0, fireEnergy = 0.1},
	},

	-- keystones measured in game (data/spells/README.md "Weak keystones re-measured (O452)"): damage on one target (d1), five
	-- targets or the dying pack (d5) and the pool (s), as factors on the class default build; the model uses these rows
	-- instead of its formula for the named classes
	measured = {
		arAetherEdge = {
			shadowfist = {[500] = {d1 = 1.11, d5 = 1.11, s = 0.85}, [1000] = {d1 = 1.05, d5 = 1.05, s = 0.85}},
			inquisitor = {[500] = {d1 = 1.07, d5 = 1.07, s = 0.85}, [1000] = {d1 = 1.16, d5 = 1.16, s = 0.85}},
			templar = {[500] = {d1 = 1.03, d5 = 1.03, s = 0.85}, [1000] = {d1 = 1.08, d5 = 1.08, s = 0.85}},
			sentinel = {[500] = {d1 = 1.12, d5 = 1.12, s = 0.85}, [1000] = {d1 = 1.15, d5 = 1.15, s = 0.85}},
		},
		arOpenHand = {
			inquisitor = {[500] = {d1 = 1.13, d5 = 1.13, s = 1.0}, [1000] = {d1 = 1.18, d5 = 1.18, s = 1.0}},
			templar = {[500] = {d1 = 1.10, d5 = 1.10, s = 1.0}, [1000] = {d1 = 1.19, d5 = 1.19, s = 1.0}},
			sentinel = {[500] = {d1 = 1.15, d5 = 1.15, s = 1.0}, [1000] = {d1 = 1.21, d5 = 1.21, s = 1.0}},
			berserker = {[500] = {d1 = 0.49, d5 = 0.49, s = 1.0}, [1000] = {d1 = 0.44, d5 = 0.44, s = 1.0}},
			thief = {[500] = {d1 = 0.92, d5 = 0.92, s = 1.0}, [1000] = {d1 = 1.10, d5 = 1.10, s = 1.0}},
		},
		arWinterLattice = {
			elementalist = {[500] = {d1 = 0.86, d5 = 1.06, s = 1.0}, [1000] = {d1 = 0.92, d5 = 1.16, s = 1.0}},
		},
		-- Sigil of Cinders is not here since O873 moved its price (0.80 -> 0.85): the formula gave -18% at 0.80 against the
		-- measured -11% to -19% of the Elementalist, so the formula holds it
		-- the pool change of the rule since O452 (+11% to +17%, the mean of the class's rows at the level)
		arHollowVessel = {
			elementalist = {[500] = {d1 = 1.0, d5 = 1.0, s = 1.17}, [1000] = {d1 = 1.0, d5 = 1.0, s = 1.16}},
			shadowfist = {[500] = {d1 = 1.0, d5 = 1.0, s = 1.145}, [1000] = {d1 = 1.0, d5 = 1.0, s = 1.13}},
			inquisitor = {[500] = {d1 = 1.0, d5 = 1.0, s = 1.145}, [1000] = {d1 = 1.0, d5 = 1.0, s = 1.12}},
			templar = {[500] = {d1 = 1.0, d5 = 1.0, s = 1.16}, [1000] = {d1 = 1.0, d5 = 1.0, s = 1.11}},
			sentinel = {[500] = {d1 = 1.0, d5 = 1.0, s = 1.14}, [1000] = {d1 = 1.0, d5 = 1.0, s = 1.12}},
			lich = {[500] = {d1 = 1.0, d5 = 1.0, s = 1.17}, [1000] = {d1 = 1.0, d5 = 1.0, s = 1.16}},
			monk = {[500] = {d1 = 1.0, d5 = 1.0, s = 1.11}, [1000] = {d1 = 1.0, d5 = 1.0, s = 1.13}},
		},
	},

	-- keystones whose gain rides a class mechanic the model has no number for: the gain assumed and why
	assumed = {
		-- Hollow Vessel on a class O452 did not measure: the mean of its measured rows (+14%)
		arHollowVessel = {d1 = 1.0, d5 = 1.0, s = 1.14, why = "the mean pool change of the O452 rows"},
		-- Aether Edge on the Monk and the Iron Sage: the Shadowfist's rows (the same fist, the same shield sources)
		arAetherEdge = {d1 = 1.08, d5 = 1.08, s = 0.85, why = "the Shadowfist's measured rows, the same fist hit"},
		ksWayOfTheBlade = {d1 = 1.05, d5 = 1.05, s = 1.03, why = "Bushido stacks kept half after a hit, Counter Stance parries all"},
		ksHoardedSouls = {d1 = 1.06, d5 = 1.06, s = 1.0, why = "Soul Hoard +40% a free slot instead of +25%, one of the Lich's five"},
		ksHundredHands = {d1 = 1.06, d5 = 1.06, s = 1.0, why = "one more chi a second from focus crits: about one more chi spender in ten"},
		ksDivineVerdict = {d1 = 1.05, d5 = 1.03, s = 1.0, why = "Judgement's effect on one Radiant Strike in five"},
		arIronTithe = {d1 = 1.05, d5 = 1.05, s = 0.92, why = "own vigils x1.5 paid in maximum health instead of mana"},
	},

	-- keystones that work for the party: their own value is what they cost the holder (none, or the price), the party
	-- part is not a number of this model
	party = {
		ksSharedPhantasm = "marks the enemy for the other party members (+12% and a leech for them)",
		ksInspiringIllusion = "+8% for the other party members within 8 sqm",
		ksOvergrowth = "heals on others heal 10% again",
		ksFlowingMercy = "Kindled Breath heals a second party member",
		arVigils = "vigils give the party +20% more; the holder pays x0.90",
	},

	-- builds outside the band or over the cap, each with its reason (flag/class)
	exceptions = {
		-- the bottom-up rule of the season balance (O873 item 8, season_balance_report.py): the top is touched only above
		-- +25%. These are over +10% and under +25% in value, and under the owner's +40% in their specialty: the signature
		-- and line keystones that define a build (the minion line's Grave Covenant and Reaper's Toll, the Beastmaster's Pack
		-- Alpha, the Monk's finisher, the Templar's shield block); a nerf would move the class rows class_dps_model.py holds
		["arExecutioner/warrior"] = TOP, ["arExecutioner/juggernaut"] = TOP, ["arExecutioner/berserker"] = TOP,
		["arContagion/ninja"] = TOP, ["arContagion/samurai"] = TOP,
		["ksPackAlpha/beastmaster"] = TOP,
		["ksGraveCovenant/necromancer"] = TOP, ["ksGraveCovenant/lich"] = TOP,
		["ksReapersToll/necromancer"] = TOP, ["ksReapersToll/lich"] = TOP, ["ksReapersToll/bonelord"] = TOP,
		["ksBoneColossus/bonelord"] = TOP,
		["ksSeventhPalm/monk"] = TOP, ["ksSeventhPalm/shadowfist"] = TOP,
		["ksRadiantRebuke/templar"] = TOP, ["ksRadiantRebuke/inquisitor"] = TOP, ["ksRadiantRebuke/sentinel"] = TOP,
		-- measured in game (O452) and tuned there to the +8..+25% goal of that round, with the worst row with the unique
		-- at +35%
		["arOpenHand/templar"] = "O452 measured +10% to +21% and tuned it so (data/spells/README.md); under +25%",
		["arOpenHand/inquisitor"] = "O452 measured +10% to +18% and tuned it so (data/spells/README.md); under +25%",
		["arOpenHand/sentinel"] = "O452 measured +15% to +21% and tuned it so (data/spells/README.md); under +25%",
		-- a trap the tree keeps on purpose: no Recommended build takes it (passive_builds_test.lua roleAvoid)
		["arOpenHand/berserker"] = "measured -51% / -56% (O452): the Berserker gives up its two-hander; \"not wanted and not done\"",
	},
}
