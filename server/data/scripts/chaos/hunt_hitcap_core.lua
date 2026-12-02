-- Hunt hit cap, pure logic (O831). Tests: server/tests/hunt_hitcap_test.lua. Numbers: hunt_hitcap_config.lua.
-- Lua 5.1 / LuaJIT and Lua 5.3 compatible. No engine calls.
--
-- K.share(cfg, facts): the share of the pool one hit may take, or nil when this source does not cap the hit. facts (gathered by
-- hunt_hitcap.lua from the engine):
--   victimPlayer    the victim is a player
--   attackerMonster the attacker is a monster
--   masterPlayer    the attacker is the summon of a player (PvP side: never capped here)
--   paced           the monster (or the monster that summoned it) is paced by pace.lua: a common hunt monster
--   boss            the monster (or its master) is a boss
--   tier            its rank of monster_tiers.lua ("normal" without one)

ChaosHuntHitCap = ChaosHuntHitCap or {}
local K = ChaosHuntHitCap

function K.share(cfg, f)
	if not (cfg and cfg.enabled) or type(f) ~= "table" then
		return nil
	end
	if not f.victimPlayer or not f.attackerMonster or f.masterPlayer then
		return nil
	end
	if not f.paced or f.boss then
		return nil
	end
	local ranks = cfg.ranks or {}
	if ranks[f.tier or "normal"] ~= true then
		return nil
	end
	local share = tonumber(cfg.share)
	if not share or share <= 0 then
		return nil
	end
	return share
end

return K
