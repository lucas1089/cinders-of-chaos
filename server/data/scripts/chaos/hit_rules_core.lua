-- hit_rules_core.lua: what a monster takes of a hit the engine gives no damage event (ChaosHitRules; server/README.md
-- "Boss mechanics"). No engine calls. Test: server/tests/hit_rules_test.lua. Lua 5.1 / LuaJIT and Lua 5.3 compatible.
--
-- A scripted strike dealt with ORIGIN_NONE (the Bloodrage cleave, the axe cleave, the Samurai's counter) runs no
-- onHealthChange event of its target, so a boss that is immune while its adds live lost health to a cleave on the add
-- beside it. A system whose event lets a monster take less registers the same rule here, ChaosHitRules.rule(key, fn):
-- fn(target, attacker) returns the share of the hit the monster takes (0: none) or nil when it has no say. The strikes
-- ask ChaosHitRules.taken before they hit.

ChaosHitRules = ChaosHitRules or {}
local R = ChaosHitRules
R.rules = R.rules or {} -- key -> fn; a /reload replaces a key's rule

function R.rule(key, fn)
	R.rules[key] = fn
end

-- what is left of a hit of `amount` (positive) on `target`: x the share of every rule that has a say. A rule that fails
-- is skipped (R.lastError keeps the message).
function R.taken(target, attacker, amount)
	for key, fn in pairs(R.rules) do
		local ok, share = pcall(fn, target, attacker)
		if not ok then
			R.lastError = tostring(key) .. ": " .. tostring(share)
		elseif tonumber(share) then
			amount = amount * share
		end
	end
	return math.max(0, math.floor(amount))
end

return R
