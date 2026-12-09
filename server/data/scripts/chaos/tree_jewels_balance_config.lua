-- Tree jewel balance limits (O949): what tools/tree_jewels_model.py --check holds tree_jewels_config.lua to.
-- Plain table, no engine calls. server/README.md "Tree jewels (O949)".
--
-- The model takes every Auto build of a class (passive_builds_data.lua, kind "role") at levels 500 and 1000, cut to the
-- tree points of the level (tools/tree_jewels_numbers.lua), and gives it the best loadout of `maxActive` Flawless jewels
-- (any kinds, repeats allowed). The sockets cost points: the loadout is held against the build with every point, while
-- the jewelled build has maxActive points fewer (`short`). value = damage x survival ^ survivalWeight, as the keystone
-- model (keystone_balance_config.lua).
--   damage    strength / intelligence by the class's primary stat (1 + charStat / 230), dexterity for a class that lists
--             it (1 / (1 - charStat / 100)), attack speed raw % under maxAttackSpeed, incrementPhysical (strength
--             classes) or multiIncrement (the others) through the damage pool's soft cap (damage_pool_config.lua)
--   survival  vitality (1 + charStat %), absorbPhysical and absorbAllElements under maxAbsorb (half the hits each),
--             spirit and incrementHealth through the healing share `healShare`
return {
	levels = {500, 1000},
	survivalWeight = 0.5,
	healShare = 0.25, -- the part of survival that healing (spirit, incrementHealth) moves: a quarter

	-- the best loadout against the build with every point: a jewel is worth more than the point it costs, never a build
	maxValueGain = 0.06, -- at most +6% value for any build of any class
	minValueGain = 0.01, -- the median class's best loadout at level 1000 at least +1%: worth the socket
	maxDamageGain = 0.06, -- at most +6% damage
	maxSurvivalGain = 0.10, -- at most +10% survival
	-- one jewel's stats sum to at most the points of a plain notable (the median notable gives 8, section_keystones_test)
	maxJewelPoints = 4,
	-- every class's best damage gain applied to class_dps_model.py, the class band holds (BAND there)
	classBand = true,
	-- the pity: n derived from p, ramp and maxShift by chase_pity_core.lua (K.deriveN)
	pityDerived = true
}
