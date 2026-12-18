-- campaign_boss_balance_config.lua (O989, owner 2026-12-12 "Sim"): the limits of tools/campaign_boss_model.py (the hits of the act bosses
-- of the campaign against the median class at the boss's level, one player) and the reason of each. Plain data, no engine calls
-- (tools/campaign_boss_numbers.lua reads it). Lua 5.1 / LuaJIT and Lua 5.3. server/README.md "Act bosses of the campaign (O966)".
-- The trigger: live run O981 c, Caelith (level 400) killed a level 500 Mystic tester in about 20 s, one hit 57% of its health. The model
-- found why no check saw it: survival_model.monster_dps puts the pack pace (pace_config.lua damage, 0.6 at level 400) and the tier mean on
-- every monster, and pace.lua never paces a boss; an act boss hit 1.0-1.6 x what the hunt models assumed.
return {
	-- the share of the marked attacks a player still takes after moving (the telegraphs are dodgeable): the pinnacle model's assumption
	-- (pinnacle_balance_config.lua marksTaken)
	marksTaken = 0.35,
	-- the cap of one hit of an act boss on a player (campaign_bosses_config.lua hitCap; hitcap_core.lua, the rift.lua cap events). The
	-- numbers of the pinnacle bosses (O690, pinnacle_balance_config.lua hitCap), for the same reasons:
	--   share      0.40 of the pool for every plain hit (melee and spells of the file, after the boss's own multipliers): a character of full
	--              health takes `survives` = 2 of them in a row with `left` = 20% of the pool standing; no plain hit is a one-shot. After the
	--              O989 file change the median class's biggest roll is 24% of its health, so the cap cuts only the tail of the frailest
	--              classes (the Mystic, the Elementalist, the Illusionist: 46-60% of their health before it)
	--   telegraph  0.60 for the marked attacks (boss_mechanics.lua's scripted hit of a share of the health): the biggest share the act
	--              boss profiles design is 0.55 (Caelith's Faceless Rite), so a solo fight is never cut by it; it is still a ceiling
	--   telegraphMax  the marked cap is above the plain one and at most this
	hitCap = {
		share = 0.40, telegraph = 0.60,
		survives = 2, left = 0.20,
		telegraphMax = 0.65
	},
	limits = {
		-- the median class's biggest plain roll at the boss's level, at the boss's worst multiplier, as a share of its maximum health,
		-- before the cap. 0.25: four of the boss's biggest hits for the median class, so a solo player who stood in a mark (0.30-0.55)
		-- still has a hit and a potion before it falls; the file is lightened, not only cut (the cap is for the frail tail)
		medianHit = 0.25,
		-- the median class's biggest plain hit and the boss's biggest marked hit in the same moment leave at least 15% of its health
		medianPair = 0.85,
		-- seconds the median class (and the class that dies first) lives under the boss with no heal at all, the marks at marksTaken. Floors
		-- a little under the O989 state (median 14-24 s, first to die 8.6-14.7 s): a change that makes an act boss burst harder fails here
		medianSeconds = 12,
		weakestSeconds = 8,
		-- damage over healing of the median class: under 1 a solo player that heals keeps up with the boss (the marks are the danger)
		pressure = {0.0, 1.00},
		-- the damage the cap leaves (E[min(roll, cap)] / E[roll]): the mean over the 21 classes and the hardest hit class. A cap that
		-- takes more is doing the file's work: lighten the file instead
		retention = {mean = 0.95, worst = 0.75},
		-- the solo kill seconds of the median class (boss_length_model.py CAMPAIGN_SECONDS, 120-180 s), no widening
		killTol = 0.0,
		-- the slowest solo fight the multipliers are read at: twice the top of the planned window (360 s); the soft enrage of a profile is
		-- taken as far as that (Malchior: from 240 s, +8% a minute: x1.16)
		slowKill = 2.0
	},
	-- the mana a mana shield class pays for the boss's damage, against what the potion of the zone gives back (owner 2026-12-18, live runs
	-- AC4 / AC6: a level 70 Mystic of about 2,160 mana lost about 125 mana a second to Grael under its shield, more than the potions it drank
	-- gave back, and died; it won from level 79). Per boss: at each player level of `levels` (the levels a player reaches the boss at, below
	-- the zone's top), each class of `classes` (the Mystic line, whose shield takes the damage) must last the solo kill: the boss's damage a
	-- second (the model's sustained damage, plain and marked) at most `drinksPerMinute` potions of the zone's mana potion (`potion`, the
	-- mean of its roll) plus the class's mana spread over the kill x `margin`. The kill: the median class's solo seconds at that player
	-- level (boss_length_model.py one_target) plus `phaseSeconds` (the Tithe Coffers at 50%: two adds of about 10 s each alone).
	--   potion           the strong mana potion, 115-185 mana (level 50): the best a level 65-70 character may drink (the great one is level 80)
	--   drinksPerMinute  25, the pace the live runs measured; a person also casts, so this is no worst case of the drinking
	--   margin           1.25: the mana lasts a quarter longer than the kill, for the misses, the walk to the coffers and a slower build
	sustain = {
		grael = {levels = {65, 70}, classes = {"mystic", "elementalist", "illusionist"}, potion = {115, 185}, drinksPerMinute = 25,
			margin = 1.25, phaseSeconds = 20}
	}
}
