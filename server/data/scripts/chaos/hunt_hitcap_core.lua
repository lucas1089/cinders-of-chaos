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
--   tier            its rank of monster_tiers.lua ("normal" without one): cfg.ranks take cfg.share, cfg.eliteRanks
--                   cfg.eliteShare (O970), any other rank (nemesis, boss) nil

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
	local tier = f.tier or "normal"
	local share
	if (cfg.ranks or {})[tier] == true then
		share = tonumber(cfg.share)
	elseif (cfg.eliteRanks or {})[tier] == true then
		share = tonumber(cfg.eliteShare) -- O970: rare and legendary hunt monsters, a larger share than the common ranks
	else
		return nil
	end
	if not share or share <= 0 then
		return nil
	end
	return share
end

return K
