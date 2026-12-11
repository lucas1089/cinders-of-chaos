-- hunt_hitcap_config.lua (O831): the hit cap of common hunt monsters on players. Plain table, loaded with dofile
-- (hunt_hitcap.lua, tools/survival_numbers.lua for tools/onehit_model.py). Lua 5.1 / LuaJIT and Lua 5.3 compatible.
-- server/README.md "One hit of a hunt monster (O831)".
--
-- One hit of a common hunt monster on a player takes at most `share` x the player's pool (hitcap_core.lua H.pool: the maximum
-- health, plus the maximum mana while a mana shield is up). The rule, the pool, the mana shield bookkeeping and the events are
-- the rift guardian's (O478: rift.lua ChaosRiftHitCapHealth / Mana, RF.capLast): this is one more source of ChaosHitCap, the
-- smallest share wins. A hit is only cut, never raised.
--
-- Who is a common hunt monster (hunt_hitcap_core.lua K.share): a monster the pack layer paces (pace.lua: natural map spawns,
-- generated areas and dungeons, base dungeon monsters and their ambush copies), or a summon of one, of a rank in `ranks`
-- (share) or in `eliteRanks` (eliteShare, O970). Never: a boss (the pace layer never paces one, and the boss tier is checked
-- again), the Nemesis (its own source, nemesis_config.lua hitCap), a rift guardian or any monster of the instanced modes
-- (rifts, Descent, tower, invasions, arena, battleground, raid, world and guild bosses, Ascended Omens, pinnacle: never
-- paced), a player or a player's summon (PvP).
return {
	-- false: no hunt cap (the other sources stay)
	enabled = true,
	-- the most of the pool one hit takes. 0.60: the share of the rift guardian (rift_config.lua guardian.hitCap) and of the
	-- Nemesis (nemesis_config.lua hitCap), so no common monster hits harder for its size than those two; under the 0.70 of the
	-- model's rule (onehit_balance_config.lua `limit`). The reason and the numbers: onehit_balance_config.lua
	share = 0.60,
	-- the monster ranks the cap covers (monster_tiers.lua ChaosTiers; a monster without a tier is "normal")
	ranks = {normal = true, magic = true},
	-- O970: the elite ranks of a paced hunt monster take at most eliteShare of the pool. Live tester run 2026-12-11: a rare or
	-- legendary Slagborer Queen (rank x1.50 / x1.70, Brutal x1.4, Berserker x1.5 below half health) hit a level 994 Mystic
	-- for up to 3.6 x a normal queen's biggest roll, 74-86% of 4,710 health, and nothing cut it. 0.70: the model's rule
	-- (onehit_balance_config.lua `limit`) now holds for every hunt rank, and an elite still hits harder than the 0.60 of a
	-- normal or magic one, so two elite hits kill where two common ones do not. The Nemesis is not here: its own source
	eliteRanks = {rare = true, legendary = true},
	eliteShare = 0.70,
	-- O831 needs the cap events on every player, not only inside a rift: hunt_hitcap.lua calls ChaosRift.capLast at the login
	-- and again `relogMs` later (after every login event that registers a health event of its own)
	relogMs = 1000
}
