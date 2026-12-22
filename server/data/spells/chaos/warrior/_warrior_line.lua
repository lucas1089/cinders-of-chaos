-- _warrior_line.lua: the helpers of the new spells of the Warrior line (O982 lot 1, docs/NOVAS_MAGIAS.md 8). The numbers are
-- data/scripts/chaos/new_spells_warrior_config.lua; the cast of an attack is AttackKit.cast (data/spells/chaos/_attackkit.lua). Here:
--   WarriorLine.pre[key](player, target, spec)   a factor on the hit of a spell (Blood Arc at low life, Unbreakable Siege)
--   WarriorLine.post[key](player, target, spec)  what a hit also does (pull, push, stun, taunt, bleed)
-- both through one wrap of AttackKit.hit, so a hit dealt later (a phase, a pulse, a chain jump) runs them too. Then the moves: a
-- monster pulled or pushed a tile at a time onto free tiles, never a player nor a boss; a stun holds no player and slows a boss
-- (ChaosNewSpells.BOSS_ROOT_SLOW). The timers of buffs, auras, debuffs: a condition of sub id ChaosNewSpells.subOf(id).
dofile('data/spells/scripts/chaos/_attackkit.lua')
if WarriorLine then
	return
end

WarriorLine = {pre = {}, post = {}}
local W = WarriorLine
local N = ChaosNewSpells
local A = AttackKit

W.spec = function(key)
	return N.spells[key]
end

-- ------------------------------------------------------------------------------------------------ the hit wrap
local rawHit = A.hit
A.hit = function(player, target, spec, lo, hi, effect)
	local key = spec and spec.key
	local pre = key and W.pre[key]
	if pre then
		local ok, m = pcall(pre, player, target, spec)
		if ok and tonumber(m) and m > 0 then
			lo, hi = lo * m, hi * m
		end
	end
	local r = rawHit(player, target, spec, lo, hi, effect)
	local post = key and W.post[key]
	if post and r ~= false and target then
		local ok, err = pcall(post, player, target, spec, lo, hi)
		if not ok then
			print("[WarriorLine] " .. key .. ": " .. tostring(err))
		end
	end
	return r
end

-- ------------------------------------------------------------------------------------------------ who may be moved or held
function W.isBoss(c)
	local ok, b = pcall(function()
		return c:getType():isBoss()
	end)
	return ok and b == true
end

-- a monster that is not a boss, not a summon of a player and still alive
function W.movable(c)
	if not c or not c:isMonster() or c:getHealth() <= 0 or W.isBoss(c) then
		return false
	end
	local master = c:getMaster()
	return not (master and master:isPlayer())
end

local function sign(v)
	return v > 0 and 1 or (v < 0 and -1 or 0)
end

-- move a creature up to `steps` tiles, one at a time toward (dir 1) or away from (dir -1) a point, onto free tiles only
function W.shift(c, from, steps, dir)
	if not W.movable(c) then
		return 0
	end
	local moved = 0
	for _ = 1, steps do
		local p = c:getPosition()
		local dx, dy = sign(from.x - p.x) * dir, sign(from.y - p.y) * dir
		if dx == 0 and dy == 0 then
			break
		end
		local nxt = Position(p.x + dx, p.y + dy, p.z)
		if dir > 0 and nxt.x == from.x and nxt.y == from.y then
			break -- a pull stops beside the caster
		end
		if not ChaosSpell.isFreeTile(nxt) then
			break
		end
		c:teleportTo(nxt, true)
		moved = moved + 1
	end
	return moved
end

-- a stun: a monster held (speed to nothing) for ms; a boss slowed instead; a player nothing
function W.stun(c, ms)
	if not c or c:isPlayer() then
		return
	end
	if W.isBoss(c) then
		ChaosSpell.slow(c, ms, N.BOSS_ROOT_SLOW or 0.30)
	else
		ChaosSpell.slow(c, ms, 1)
	end
end

-- ------------------------------------------------------------------------------------------------ timers
function W.timer(creature, spec, ms)
	local c = Condition(CONDITION_ATTRIBUTES, CONDITIONID_COMBAT)
	c:setParameter(CONDITION_PARAM_SUBID, N.subOf(spec.id))
	c:setParameter(CONDITION_PARAM_TICKS, ms or spec.durationMs)
	creature:addCondition(c)
	return c
end

function W.hasTimer(creature, spec)
	return creature:getCondition(CONDITION_ATTRIBUTES, CONDITIONID_COMBAT, N.subOf(spec.id)) ~= nil
end

-- the art of pair 121 by name, else the effect below it
function W.fx(pos, spec, fallbackName, fallbackConst)
	local door = A.newFx and A.newFx()
	if door and spec.nsfx and door.at(pos, spec.nsfx) then
		return
	end
	ChaosSpell.fx(pos, fallbackName, fallbackConst)
end

-- ------------------------------------------------------------------------------------------------ heals
-- a heal of the line: share x the maximum health + level / 5 + the magic level x healMl (it reads level and magic level), x bonus
function W.healAmount(player, spec, share)
	return player:getMaxHealth() * (share or spec.healShare) + player:getLevel() / 5 + player:getMagicLevel() * (spec.healMl or 0)
end

function W.heal(player, amount, effect)
	ChaosSpell.healTarget(player, player, amount * 0.95, amount * 1.05, effect)
end

-- ------------------------------------------------------------------------------------------------ supports round the caster
-- the debuff of a spec on every enemy round the caster: the timer the engine side reads (new_spells_effects.lua), then `extra`
function W.debuffAround(player, spec, extra)
	local pos = player:getPosition()
	local n = 0
	for _, c in ipairs(ChaosSpell.enemiesAround(player, pos, spec.radius)) do
		ChaosSpell.debuffTimer(player, c, spec)
		if extra then
			extra(c)
		end
		W.fx(c:getPosition(), spec, "blood_rune", CONST_ME_SOUND_RED)
		n = n + 1
	end
	return n
end

return W
