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
	-- the mana a mana shield class pays for the boss's damage, against what the zone's potions give back (owner 2026-12-18 after the live
	-- runs AC4 / AC6, where a level 70 Mystic died to Grael). Per boss: at each player level of `levels` (the levels a player reaches the boss
	-- at), each class of `classes` (the Mystic line, whose shield takes the damage) must last the fight: the boss's damage a second at most
	-- `drinksPerMinute` potions of `potion` (the mean of its roll) plus the class's mana spread over the fight x `margin`.
	--   potion           Grael: the strong mana potion, 115-185 mana (level 50), the best below level 80 (the great one is level 80)
	--   drinksPerMinute  25, about the live pace (AC7: 23)
	--   margin           1.25: the mana lasts a quarter longer than the fight
	--   killScale        the live kill over the model's solo kill (boss_length_model one_target); the fight = model kill x killScale +
	--                    phaseSeconds. Grael, live run AC7 (owhey be676b2e8, 2026-12-18, the 370 file): level 70 Mystic, the two Tithe
	--                    Coffers 11 s each (phaseSeconds 22), Grael 100% -> 1% in 87 s against the model's 171 s: 87 / 171 = 0.51
	--   liveScale        the live drain over the model's sustained damage (plain attacks every turn, marks at marksTaken, no miss). AC7:
	--                    mana at least 10% of about 2,160 over 109 s with 23 potions a minute (57.5 mana a second) -> about 75 mana a second
	--                    live, the model 163.0: 75 / 163 = 0.46. AC4 / AC6 saw about 125 a second with the bot walking back with Grael
	--                    behind it (a bot fault, fixed): not the fight
	--   report           true: printed by --sustain, never a failure of --check (the other act bosses, no live number yet: killScale and
	--                    liveScale 1, each at levels about 36% and 60% into its zone with the best mana potion of that level)
	sustain = {
		grael = {levels = {65, 70}, classes = {"mystic", "elementalist", "illusionist"}, potion = {115, 185}, drinksPerMinute = 25,
			margin = 1.25, phaseSeconds = 22, killScale = 0.51, liveScale = 0.46},
		velkara = {report = true, levels = {155, 165}, classes = {"mystic", "elementalist", "illusionist"}, potion = {425, 575},
			drinksPerMinute = 25, margin = 1.25, phaseSeconds = 20},
		ithrael = {report = true, levels = {228, 232}, classes = {"mystic", "elementalist", "illusionist"}, potion = {575, 775},
			drinksPerMinute = 25, margin = 1.25, phaseSeconds = 20},
		malchior = {report = true, levels = {290, 294}, classes = {"mystic", "elementalist", "illusionist"}, potion = {575, 775},
			drinksPerMinute = 25, margin = 1.25, phaseSeconds = 20},
		thraxas = {report = true, levels = {352, 357}, classes = {"mystic", "elementalist", "illusionist"}, potion = {575, 775},
			drinksPerMinute = 25, margin = 1.25, phaseSeconds = 20},
		caelith = {report = true, levels = {397, 398}, classes = {"mystic", "elementalist", "illusionist"}, potion = {575, 775},
			drinksPerMinute = 25, margin = 1.25, phaseSeconds = 20}
	}
}
