-- _mysticline.lua: the cast of the new spells of the Mystic line (O982 lot 3, docs/NOVAS_MAGIAS.md 8): Mystic, Elementalist,
-- Illusionist. Numbers: data/scripts/chaos/new_spells_mystic_config.lua (ChaosNewSpells.spells). Most attacks are the attack kit's cast
-- (AttackKit.cast); this file adds what the kit has no shape for: Weave Rupture's element (the caster's last Mystic line attack), the
-- four waves of Four Winds of the Weave, the hail spiral, the meteors of Cataclysm Rain, the copy of Mirror Needle, the two extra bolts
-- of Elemental Convergence, the slow of False Floor; and the auras, buffs, debuffs and heals of the line. Their effects on hits, mana
-- and healing: data/scripts/chaos/new_spells_mystic.lua (the same Lua state: ChaosMysticState is shared).
-- Every hit is AttackKit.hit (the magic school: level and magic level, the weapon growth of a caster) and every heal
-- ChaosSpell.healTarget (Weaver's Grace and the PvP rule through healing_rules.lua).
dofile('data/spells/scripts/chaos/_attackkit.lua')
if not (ChaosHealing and ChaosHealing.byNeed) then
	dofile('data/scripts/chaos/healing_rules_core.lua')
end
if not (ChaosClassAuras and ChaosClassAuras.control) then
	dofile('data/scripts/chaos/class_auras_core.lua')
end
if MysticLine then
	return
end

MysticLine = {}
local ML = MysticLine
local A = AttackKit
local S = ChaosSpellShapes
local N = ChaosNewSpells
local X = ChaosClassAuras

-- the state the revscript reads too: the last attack element of each caster (Weave Rupture), the cocoon shields
ChaosMysticState = ChaosMysticState or {last = {}, shield = {}}
local STATE = ChaosMysticState

local COMBAT = {
	physical = COMBAT_PHYSICALDAMAGE, holy = COMBAT_HOLYDAMAGE, earth = COMBAT_EARTHDAMAGE,
	energy = COMBAT_ENERGYDAMAGE, ice = COMBAT_ICEDAMAGE, death = COMBAT_DEATHDAMAGE, fire = COMBAT_FIREDAMAGE
}
local HIT = {
	earth = "CONST_ME_POISONAREA", energy = "CONST_ME_ENERGYHIT", ice = "CONST_ME_ICEATTACK", death = "CONST_ME_MORTAREA",
	fire = "CONST_ME_FIREATTACK", holy = "CONST_ME_HOLYDAMAGE", physical = "CONST_ME_HITAREA"
}
local SHOT = {
	fire = "CONST_ANI_FIRE", ice = "CONST_ANI_SMALLICE", energy = "CONST_ANI_ENERGY", earth = "CONST_ANI_POISON",
	death = "CONST_ANI_DEATH", holy = "CONST_ANI_SMALLHOLY", physical = "CONST_ANI_ARROW"
}
-- the elements Weave Rupture can take
ML.RUPTURE = {fire = true, ice = true, energy = true}

local function now()
	return (os.mtime and os.mtime()) or os.time() * 1000
end
ML.now = now

local function hitEffect(ctype)
	return _G[HIT[ctype] or ""] or CONST_ME_HITAREA
end

-- the new art at pos (client pair 121), else the fallback effect
function ML.fxAt(pos, nsfx, fx, fallback)
	local door = nsfx and A.newFx()
	if door and door.at(pos, nsfx) then
		return true
	end
	if fx then
		ChaosSpell.fx(pos, fx, fallback or CONST_ME_HITAREA)
	end
	return false
end

function ML.shoot(fromPos, toPos, nsshot, shot, ctype)
	local door = nsshot and A.newFx()
	if door and door.shoot(fromPos, toPos, nsshot) then
		return
	end
	if shot then
		ChaosSpell.vshoot(fromPos, toPos, shot, shot, _G[SHOT[ctype] or ""] or CONST_ANI_ENERGY)
	end
end

-- the element a caster's Mystic line attack had (Weave Rupture takes it)
function ML.note(player, ctype)
	if player and ML.RUPTURE[ctype] then
		STATE.last[player:getId()] = ctype
	end
end

function ML.lastElement(player)
	return STATE.last[player:getId()] or "fire"
end

-- the kit's cast of a new spell, and its element noted
function ML.cast(key, creature, variant)
	local done = A.cast(key, creature, variant)
	local player = creature and creature:getPlayer()
	if done and player then
		ML.note(player, A.spec(key).ctype)
	end
	return done
end

-- a target the spell may hit (the kit's rule), or the cast is cancelled
function ML.target(player, variant)
	local target = ChaosSpell.targetOf(variant)
	if not target or target == player then
		ChaosSpell.cancel(player, RETURNVALUE_YOUCANONLYUSEITONCREATURES)
		return nil
	end
	if not ChaosSpell.canAttack(player, target) then
		ChaosSpell.cancel(player, RETURNVALUE_YOUMAYNOTATTACKTHISPLAYER)
		return nil
	end
	return target
end

-- a copy of a spec with another element (and its art)
local function variantOf(spec, over)
	local v = {}
	for k, val in pairs(spec) do
		v[k] = val
	end
	for k, val in pairs(over or {}) do
		v[k] = val
	end
	return v
end
ML.variantOf = variantOf

-- every enemy on the tiles takes lo..hi x mult of `spec` (its element); the tiles get the spec's art
local function strike(playerId, spec, tiles, z, lo, hi, fxEach)
	local player = Creature(playerId)
	player = player and player:getPlayer()
	if not player or player:getHealth() <= 0 then
		return false
	end
	if fxEach then
		for _, t in ipairs(tiles) do
			ML.fxAt(Position(t[1], t[2], z), spec.nsfx, spec.fx, hitEffect(spec.ctype))
		end
	end
	for _, c in ipairs(A.shapeVictims(player, tiles, z)) do
		A.hit(player, c, spec, lo, hi, hitEffect(spec.ctype))
	end
	return true
end
ML.strike = strike

-- -------------------------------------------------------------------------------------------------------- Weave Rupture
-- a rune on the target's tile and round it; 1.2 s later a blast of radius 2 in the element of the caster's last Mystic line attack
function ML.rupture(creature, variant)
	local player = creature:getPlayer()
	local spec = A.spec("weave_rupture")
	if not player or not spec then
		return false
	end
	local target = ML.target(player, variant)
	if not target then
		return false
	end
	local el = ML.lastElement(player)
	local look = spec.elements[el] or spec.elements.fire
	local v = variantOf(spec, {ctype = el, fx = look.fx, nsfx = look.nsfx, warnFx = look.warnFx, nswarn = look.nswarn})
	local lo, hi = A.values(player, v)
	local tpos = target:getPosition()
	local tiles = S.disc(tpos.x, tpos.y, spec.radius)
	-- the rune: the new art once on the target tile (it covers the disc), else the fallback warning on every tile
	if not ML.fxAt(tpos, v.nswarn, nil) then
		for _, t in ipairs(tiles) do
			ML.fxAt(Position(t[1], t[2], tpos.z), nil, v.warnFx, hitEffect(v.ctype))
		end
	end
	addEvent(function(pid)
		local drawn = Creature(pid) and ML.fxAt(tpos, v.nsfx, nil)
		strike(pid, variantOf(v, {nsfx = false}), tiles, tpos.z, lo, hi, not drawn)
	end, spec.delayMs, player:getId())
	return true
end

-- ------------------------------------------------------------------------------------------- Four Winds of the Weave
-- the plus of `arm` round (cx, cy), three tiles wide, the centre left out
function ML.plusTiles(cx, cy, arm)
	local out = {}
	for dy = -arm, arm do
		for dx = -arm, arm do
			if (dx ~= 0 or dy ~= 0) and (math.abs(dx) <= 1 or math.abs(dy) <= 1) then
				out[#out + 1] = {cx + dx, cy + dy}
			end
		end
	end
	return out
end

function ML.fourWinds(creature, variant)
	local player = creature:getPlayer()
	local spec = A.spec("four_winds")
	if not player or not spec then
		return false
	end
	local pos = player:getPosition()
	local tiles = ML.plusTiles(pos.x, pos.y, spec.arm)
	local lo, hi = A.values(player, spec)
	local pid = player:getId()
	for i, ph in ipairs(spec.phases) do
		local w = spec.waves[i]
		local v = variantOf(spec, {ctype = w.ctype, fx = w.fx, nsfx = w.nsfx})
		local function wave()
			-- the art on the four arms only (the band's middle row), the hit on the whole band
			local arms = {}
			for d = 1, spec.arm do
				arms[#arms + 1] = {pos.x + d, pos.y}
				arms[#arms + 1] = {pos.x - d, pos.y}
				arms[#arms + 1] = {pos.x, pos.y + d}
				arms[#arms + 1] = {pos.x, pos.y - d}
			end
			for _, t in ipairs(arms) do
				ML.fxAt(Position(t[1], t[2], pos.z), v.nsfx, v.fx, hitEffect(v.ctype))
			end
			strike(pid, v, tiles, pos.z, lo * ph.mult, hi * ph.mult, false)
		end
		if ph.atMs <= 0 then
			wave()
		else
			addEvent(wave, ph.atMs)
		end
	end
	ML.note(player, spec.ctype)
	return true
end

-- ------------------------------------------------------------------------------------------------- Hailstorm Spiral
-- the tiles of the disc of radius r round (cx, cy) inside out, by ring then by angle: a spiral; split in `groups` steps
function ML.spiral(cx, cy, r, groups)
	local list = S.disc(cx, cy, r)
	table.sort(list, function(a, b)
		local ra = math.max(math.abs(a[1] - cx), math.abs(a[2] - cy))
		local rb = math.max(math.abs(b[1] - cx), math.abs(b[2] - cy))
		if ra ~= rb then
			return ra < rb
		end
		local aa = math.atan2 and math.atan2(a[2] - cy, a[1] - cx) or math.atan(a[2] - cy, a[1] - cx)
		local ab = math.atan2 and math.atan2(b[2] - cy, b[1] - cx) or math.atan(b[2] - cy, b[1] - cx)
		if aa ~= ab then
			return aa < ab
		end
		return a[1] * 1000 + a[2] < b[1] * 1000 + b[2]
	end)
	local steps = {}
	for i = 1, groups do
		steps[i] = {}
	end
	for i, t in ipairs(list) do
		local g = math.min(groups, math.floor((i - 1) * groups / #list) + 1)
		steps[g][#steps[g] + 1] = t
	end
	return steps
end

function ML.hailstorm(creature, variant)
	local player = creature:getPlayer()
	local spec = A.spec("hailstorm_spiral")
	if not player or not spec then
		return false
	end
	local target = ML.target(player, variant)
	if not target then
		return false
	end
	local tpos = target:getPosition()
	ML.shoot(player:getPosition(), tpos, spec.nsshot, spec.shot, spec.ctype)
	local lo, hi = A.values(player, spec)
	local pid = player:getId()
	for i, tiles in ipairs(ML.spiral(tpos.x, tpos.y, spec.radius, spec.drops)) do
		local at = (i - 1) * spec.dropMs
		if at <= 0 then
			strike(pid, spec, tiles, tpos.z, lo, hi, true)
		else
			addEvent(strike, at, pid, spec, tiles, tpos.z, lo, hi, true)
		end
	end
	ML.note(player, spec.ctype)
	return true
end

-- --------------------------------------------------------------------------------------------------- Cataclysm Rain
-- `drops` meteors on the disc of radius `radius` round the target, the first on the target; each warned warnMs before it lands, a
-- blast of radius `blast`
function ML.meteorTiles(cx, cy, radius, drops, rng)
	local out = {{cx, cy}}
	for _, t in ipairs(S.rain(cx, cy, radius, drops, rng)) do
		if #out >= drops then
			break
		end
		if t[1] ~= cx or t[2] ~= cy then
			out[#out + 1] = t
		end
	end
	return out
end

function ML.cataclysm(creature, variant)
	local player = creature:getPlayer()
	local spec = A.spec("cataclysm_rain")
	if not player or not spec then
		return false
	end
	local target = ML.target(player, variant)
	if not target then
		return false
	end
	local tpos = target:getPosition()
	local lo, hi = A.values(player, spec)
	local pid = player:getId()
	local z = tpos.z
	for i, c in ipairs(ML.meteorTiles(tpos.x, tpos.y, spec.radius, spec.drops, math.random)) do
		local at = (i - 1) * spec.dropMs
		local centre = Position(c[1], c[2], z)
		local function warn()
			ML.fxAt(centre, spec.nswarn, spec.warnFx, hitEffect(spec.ctype))
		end
		local function land()
			local p = Creature(pid)
			if not p then
				return
			end
			ML.shoot(Position(c[1] - 3, c[2] - 5, z), centre, spec.nsshot, spec.shot, spec.ctype)
			ML.fxAt(centre, spec.nsfx, spec.fx, CONST_ME_FIREAREA)
			strike(pid, spec, S.disc(c[1], c[2], spec.blast), z, lo, hi, false)
		end
		if at <= 0 then
			warn()
		else
			addEvent(warn, at)
		end
		addEvent(land, at + spec.warnMs)
	end
	ML.note(player, spec.ctype)
	return true
end

-- ---------------------------------------------------------------------------------------------------- Mirror Needle
-- the needle (the kit's single hit) and a copy of copy x it on the monster nearest the target within copyRange
function ML.mirrorNeedle(creature, variant)
	local player = creature:getPlayer()
	local target = player and ChaosSpell.targetOf(variant)
	if not ML.cast("mirror_needle", creature, variant) then
		return false
	end
	local spec = A.spec("mirror_needle")
	local okPos, tpos = pcall(function() return target and target:getPosition() end)
	if not okPos or not tpos then
		return true
	end
	local best, bestD
	for _, c in ipairs(ChaosSpell.spectators(tpos, spec.copyRange)) do
		if c ~= target and c ~= player and ChaosSpell.isEnemy(player, c) then
			local p = c:getPosition()
			local d = math.max(math.abs(p.x - tpos.x), math.abs(p.y - tpos.y))
			if p.z == tpos.z and d <= spec.copyRange and (not bestD or d < bestD) then
				best, bestD = c, d
			end
		end
	end
	if best then
		local lo, hi = A.values(player, spec)
		ML.shoot(tpos, best:getPosition(), spec.nsshot, spec.shot, spec.ctype)
		ML.fxAt(best:getPosition(), spec.nsfx, spec.fx, CONST_ME_ENERGYHIT)
		A.hit(player, best, spec, lo * spec.copy, hi * spec.copy, CONST_ME_ENERGYHIT)
	end
	return true
end

-- --------------------------------------------------------------------------------------------- Elemental Convergence
function ML.convergence(creature, variant)
	local player = creature:getPlayer()
	local target = player and ChaosSpell.targetOf(variant)
	local spec = A.spec("elemental_convergence")
	if player and target and target ~= player and spec then
		local pos, tpos = player:getPosition(), target:getPosition()
		local from = {Position(pos.x - 1, pos.y, pos.z), Position(pos.x + 1, pos.y, pos.z)}
		for i, b in ipairs(spec.bolts) do
			ML.shoot(from[i], tpos, b.nsshot, nil, spec.ctype)
		end
	end
	return ML.cast("elemental_convergence", creature, variant)
end

-- ------------------------------------------------------------------------------------------------------- False Floor
function ML.falseFloor(creature, variant)
	local player = creature:getPlayer()
	local target = player and ChaosSpell.targetOf(variant)
	if not ML.cast("false_floor", creature, variant) then
		return false
	end
	local spec = A.spec("false_floor")
	if target then
		local tpos = target:getPosition()
		for _, c in ipairs(A.shapeVictims(player, S.disc(tpos.x, tpos.y, spec.radius), tpos.z)) do
			ML.slow(c, spec.slow, spec.slowMs, player)
		end
	end
	return true
end

-- --------------------------------------------------------------------------------------------------- control helpers
local function isBoss(c)
	local ok, boss = pcall(function()
		return c:getType():isBoss()
	end)
	return ok and boss == true
end
ML.isBoss = isBoss

-- a slow under the debuff cap rules (class_auras_core.lua X.control: halved on a player); its debuff icon
function ML.slow(c, value, ms, player)
	local kind, v = X.control("slow", value, {player = c:isPlayer(), boss = isBoss(c)})
	if kind ~= "slow" or v <= 0 then
		return false
	end
	ChaosSpell.slow(c, ms, v)
	if ChaosDebuffIcons and ChaosDebuffIcons.markCreature then
		pcall(ChaosDebuffIcons.markCreature, c:getId(), "slow", ms, player and player:getId() or 0)
	end
	return true
end

-- ------------------------------------------------------------------------------------------------------------- supports
local function timer(creature, spellId, ms)
	ChaosSpell.buffTimer(creature, N.subOf(spellId), ms)
end

-- an aura: the caster holds its timer (new_spells_effects.lua covers the party round it every second); one new aura a caster
function ML.aura(key, creature)
	local player = creature:getPlayer()
	local spec = N.spells[key]
	if not player or not spec then
		return false
	end
	for _, other in ipairs(N.ofKind("aura")) do
		if other.id ~= spec.id then
			player:removeCondition(CONDITION_ATTRIBUTES, CONDITIONID_COMBAT, N.subOf(other.id))
		end
	end
	timer(player, spec.id, spec.durationMs)
	player:setStorageValue(N.STORAGE.auraSpell, spec.id)
	player:setStorageValue(N.STORAGE.auraUntil, os.time() + math.floor(spec.durationMs / 1000))
	ML.fxAt(player:getPosition(), spec.nsfx, nil)
	player:getPosition():sendMagicEffect(CONST_ME_MAGIC_BLUE)
	return true
end

-- a buff: the caster's timer; Muse's Grace (radius) also on the party members round it
function ML.buff(key, creature)
	local player = creature:getPlayer()
	local spec = N.spells[key]
	if not player or not spec then
		return false
	end
	local pos = player:getPosition()
	local list = spec.radius and ChaosSpell.alliesAround(player, pos, spec.radius, false) or {player}
	for _, c in ipairs(list) do
		if c:isPlayer() and c:getHealth() > 0 then
			timer(c, spec.id, spec.durationMs)
			ML.fxAt(c:getPosition(), spec.nsfx, nil)
		end
	end
	pos:sendMagicEffect(CONST_ME_MAGIC_GREEN)
	return true
end

-- a debuff on the monsters within `radius` of the caster's target (within 7 sqm), else of the caster: the timer lot 0 reads on the
-- hits, its icon; Brittle Frost also slows, Mind Fog also makes a common monster let go of its target for confuseMs
function ML.debuff(key, creature)
	local player = creature:getPlayer()
	local spec = N.spells[key]
	if not player or not spec then
		return false
	end
	local pos = player:getPosition()
	local centre = pos
	local t = player:getTarget()
	if t and t:getPosition().z == pos.z and math.max(math.abs(t:getPosition().x - pos.x), math.abs(t:getPosition().y - pos.y)) <= 7 then
		centre = t:getPosition()
	end
	local tiles = S.disc(centre.x, centre.y, spec.radius)
	for _, tl in ipairs(tiles) do
		ML.fxAt(Position(tl[1], tl[2], centre.z), spec.nsfx, spec.fx, CONST_ME_MAGIC_BLUE)
	end
	local n = 0
	for _, c in ipairs(A.shapeVictims(player, tiles, centre.z)) do
		if c:isMonster() then
			timer(c, spec.id, spec.durationMs)
			if X.addDebuff then
				X.addDebuff(c:getId(), spec.id, spec.axis, spec.value, now() + spec.durationMs, player:getId())
			end
			if ChaosDebuffIcons and ChaosDebuffIcons.markCreature then
				pcall(ChaosDebuffIcons.markCreature, c:getId(), spec.icon, spec.durationMs, player:getId())
			end
			if spec.axis == "slow" then
				ML.slow(c, spec.value, spec.durationMs, player)
			end
			if spec.confuseMs and not isBoss(c) then
				ChaosSpell.dropTarget(c, nil)
				if ChaosDebuffIcons and ChaosDebuffIcons.markCreature then
					pcall(ChaosDebuffIcons.markCreature, c:getId(), "confuse", spec.confuseMs, player:getId())
				end
			end
			n = n + 1
		end
	end
	return true
end

-- the heal of a heal spec for the caster: min, max
function ML.healValues(player, spec)
	return ChaosHealing.values(player:getLevel(), player:getMagicLevel(), spec)
end

-- Weave Mend: a self heal and spec.mana of the maximum mana
function ML.weaveMend(creature)
	local player = creature:getPlayer()
	local spec = N.spells.weave_mend
	if not player or not spec then
		return false
	end
	local lo, hi = ML.healValues(player, spec)
	ML.fxAt(player:getPosition(), spec.nsfx, nil)
	ChaosSpell.healTarget(player, player, lo, hi, CONST_ME_MAGIC_BLUE)
	player:addMana(math.floor(player:getMaxMana() * spec.mana))
	return true
end

-- Cinder Cocoon: ticks heals tickMs apart (the first at once) and a shield of spec.shield of the maximum health for shieldMs
function ML.cinderCocoon(creature)
	local player = creature:getPlayer()
	local spec = N.spells.cinder_cocoon
	if not player or not spec then
		return false
	end
	local lo, hi = ML.healValues(player, spec)
	local pid = player:getId()
	STATE.shield[pid] = {left = math.floor(player:getMaxHealth() * spec.shield), untilMs = now() + spec.shieldMs}
	local function tick()
		local p = Creature(pid)
		p = p and p:getPlayer()
		if p and p:getHealth() > 0 then
			ML.fxAt(p:getPosition(), spec.nsfx, nil)
			ChaosSpell.healTarget(p, p, lo, hi, CONST_ME_MAGIC_RED)
		end
	end
	tick()
	for i = 2, spec.ticks do
		addEvent(tick, (i - 1) * spec.tickMs)
	end
	return true
end

-- Prismatic Renewal: the `targets` most hurt of the caster and its party members within `range`
function ML.prismaticRenewal(creature)
	local player = creature:getPlayer()
	local spec = N.spells.prismatic_renewal
	if not player or not spec then
		return false
	end
	local cands = {}
	for _, c in ipairs(ChaosSpell.alliesAround(player, player:getPosition(), spec.range, false)) do
		if c:isPlayer() and c:getHealth() > 0 then
			cands[#cands + 1] = {id = c:getId(), health = c:getHealth(), maxHealth = c:getMaxHealth()}
		end
	end
	local lo, hi = ML.healValues(player, spec)
	local healed = 0
	for _, e in ipairs(ChaosHealing.byNeed(cands)) do
		if healed >= spec.targets then
			break
		end
		local c = Creature(e.id)
		if c then
			ML.fxAt(c:getPosition(), spec.nsfx, nil)
			ChaosSpell.healTarget(player, c, lo, hi, CONST_ME_MAGIC_GREEN)
			healed = healed + 1
		end
	end
	return healed > 0 or ChaosSpell.cancel(player)
end
