-- Shared cast of the attack kit (the 37 attack spells that give every class line the same count; owner 2026-10-23,
-- docs/CLASSES.md "Attack spell parity"). Each kit spell script is three lines:
--   dofile('data/spells/scripts/chaos/_attackkit.lua')
--   function onCastSpell(creature, variant, isHotkey) return AttackKit.cast('<key>', creature, variant) end
-- Numbers: data/scripts/chaos/attack_kit_config.lua (checked against spells_chaos.xml and rotation_model.csv by
-- tests/attack_kit_test.lua). Rules (damage, shapes): data/scripts/chaos/attack_kit_core.lua.
--
-- The hit is dealt the way the class's own spells deal it: the Templar line through TemplarSpell.holyStrike (the
-- Judgement events see it), the Necromancer line through ChaosNecro.damage (Soul Hoard, curses), the Monk line through
-- the strike formula (Pressure Points, chi), the Thief line's blade and shuriken spells as weapon strikes (stealth
-- ambush, Poison Blades), everything else as ORIGIN_SPELL damage (the class spell factor applies).
dofile('data/spells/scripts/chaos/_common.lua')
if not ChaosAttackKitCore then
	dofile('data/scripts/chaos/attack_kit_core.lua')
end
if not (ChaosAttackKit and ChaosAttackKit.cfg) then
	dofile('data/scripts/chaos/attack_kit_config.lua')
end
-- O982: the shapes of the new spells and their registry (new_spells_config.lua loads the lots' configs)
if not ChaosSpellShapes then
	dofile('data/scripts/chaos/spell_shapes_core.lua')
end
if not (ChaosNewSpells and ChaosNewSpells.load) then
	dofile('data/scripts/chaos/new_spells_config.lua')
	ChaosNewSpells.load()
end
if AttackKit then
	return
end

AttackKit = {}
local A = AttackKit
local K = ChaosAttackKitCore
A.dots = {}

local COMBAT = {
	physical = COMBAT_PHYSICALDAMAGE, holy = COMBAT_HOLYDAMAGE, earth = COMBAT_EARTHDAMAGE,
	energy = COMBAT_ENERGYDAMAGE, ice = COMBAT_ICEDAMAGE, death = COMBAT_DEATHDAMAGE, fire = COMBAT_FIREDAMAGE
}
local DEFAULT_HIT = {
	physical = "CONST_ME_HITAREA", holy = "CONST_ME_HOLYDAMAGE", earth = "CONST_ME_POISONAREA",
	energy = "CONST_ME_ENERGYHIT", ice = "CONST_ME_ICEATTACK", death = "CONST_ME_MORTAREA", fire = "CONST_ME_FIREATTACK"
}
local SHOT_FALLBACK = {
	physical = "CONST_ANI_ARROW", holy = "CONST_ANI_SMALLHOLY", earth = "CONST_ANI_POISON", energy = "CONST_ANI_ENERGY",
	ice = "CONST_ANI_SMALLICE", death = "CONST_ANI_DEATH", fire = "CONST_ANI_FIRE"
}

local function const(name, default)
	return (name and _G[name]) or (default and _G[default]) or CONST_ME_HITAREA
end

-- the spec of a kit spell, or of a new spell of O982 (ChaosNewSpells.spells, written by the line lots)
function A.spec(key)
	return ChaosAttackKit.cfg.spells[key] or (ChaosNewSpells and ChaosNewSpells.spells[key])
end

-- ------------------------------------------------------------------------------------ class helpers on demand
local function loadSchool(spec)
	if spec.school == "templar" then
		dofile('data/spells/scripts/chaos/_templar.lua')
	elseif spec.school == "necro" then
		dofile('data/spells/scripts/chaos/_necro.lua')
	elseif spec.school == "monk" then
		dofile('data/spells/scripts/chaos/_monk.lua')
	end
end

-- skill x attack (or 0 for a magic spell) of the spell's power term
function A.power(player, spec)
	local p = spec.power
	if p == "melee" then
		return ChaosSpell.meleeSkillLevel(player) * ChaosSpell.meleeAttack(player)
	elseif p == "distance" then
		return player:getEffectiveSkillLevel(SKILL_DISTANCE) * ChaosSpell.distanceAttack(player)
	elseif p == "blade" then
		return ChaosSpell.bladePower(player)
	elseif p == "shuriken" then
		return ChaosSpell.shurikenPower(player)
	elseif p == "monk" then
		return MonkSpell.power(player)
	end
	return 0
end

-- The class factor of a line spell quest spell (quest_spell_scale_config.lua): the spell is shared by the base class and both
-- ascensions, whose best sets differ, so each class has its own factor that puts the gain of the spell in bounds (rotation_sim.py
-- --quest). 1 for every other spell and for a class the table does not list.
function A.classFactor(player, spec)
	if not spec.quest then
		return 1
	end
	if not ChaosQuestSpellScale then
		pcall(dofile, 'data/scripts/chaos/quest_spell_scale_config.lua')
	end
	local row = ChaosQuestSpellScale and ChaosQuestSpellScale[spec.name]
	local okVoc, voc = pcall(function() return player:getVocation():getName() end)
	local f = row and okVoc and row[voc]
	if type(f) == "table" then
		-- a curve {{level, factor}, ...}: flat below the first point, linear between, the last point's value above it
		local okLv, level = pcall(function() return player:getLevel() end)
		level = okLv and tonumber(level) or 0
		if level <= f[1][1] then
			return f[1][2]
		end
		for i = 2, #f do
			if level <= f[i][1] then
				local a, b = f[i - 1], f[i]
				return a[2] + (b[2] - a[2]) * (level - a[1]) / (b[1] - a[1])
			end
		end
		return f[#f][2]
	end
	return f or 1
end

-- positive min, max of one hit (one tick of a DoT) for the caster; `chiScale` is the finisher scale of a Monk finisher
function A.values(player, spec, chiScale)
	local lo, hi = A.rawValues(player, spec, chiScale)
	local k = A.classFactor(player, spec)
	return lo * k, hi * k
end

-- O468: a weapon spell of the kit also reads the magic level (ChaosSpellScaling, spell_scaling_config.lua mlShare): the schools
-- below, and the "spell" school when its power is a weapon's. Not the blade and shuriken schools (ChaosSpell.weaponStrike does
-- it when it deals the strike), the templar and necro schools nor the magic school: they read the magic level already.
local WEAPON_SHARE = {melee = true, distance = true, monk = true, spell = true}
function A.weaponShare(player, spec)
	if WEAPON_SHARE[spec.school] and spec.power ~= "magic" then
		return ChaosSpell.weaponShare(player)
	end
	return 1
end

-- O472: a caster spell of the kit (the magic school: it reads the magic level only) takes the caster's weapon growth, W(level) x the wand
-- of the hands (ChaosSpell.casterShare). The necro school takes it inside ChaosNecro.values (necro_lib.lua spellFactor), the
-- templar school reads the weapon already.
function A.casterShare(player, spec)
	if spec.school == "magic" then
		return ChaosSpell.casterShare(player)
	end
	return 1
end

function A.rawValues(player, spec, chiScale)
	local lo, hi = A.baseValues(player, spec, chiScale)
	local k = A.weaponShare(player, spec) * A.casterShare(player, spec)
	return lo * k, hi * k
end

function A.baseValues(player, spec, chiScale)
	local scale = spec.scale or 1
	if spec.school == "templar" then
		local lo, hi = TemplarSpell.values(player, spec.pMin, spec.pMax, spec.mMin, spec.mMax, spec.bMin, spec.bMax)
		return lo * scale, hi * scale
	elseif spec.school == "necro" then
		return ChaosNecro.values(player, {mlMin = spec.mMin, mlMax = spec.mMax, baseMin = spec.bMin, baseMax = spec.bMax,
			scale = scale})
	elseif spec.school == "monk" then
		return ChaosMonk.strikeValues(player:getLevel(), MonkSpell.power(player),
			{spec.pMin, spec.bMin, spec.pMax, spec.bMax}, scale * (chiScale or 1))
	end
	return K.range(spec, player:getLevel(), player:getMagicLevel(), A.power(player, spec))
end

-- ------------------------------------------------------------------------------------------------- the hit
function A.hit(player, target, spec, lo, hi, effect)
	if spec.school == "templar" then
		return TemplarSpell.holyStrike(player, target, lo, hi, effect)
	elseif spec.school == "necro" then
		return ChaosNecro.damage(player, target, COMBAT[spec.ctype], lo, hi, effect) > 0
	elseif spec.school == "blade" then
		return ChaosSpell.weaponStrike(player, target, lo, hi, effect, ORIGIN_MELEE)
	elseif spec.school == "shuriken" then
		return ChaosSpell.weaponStrike(player, target, lo, hi, effect, ORIGIN_RANGED)
	end
	if not ChaosSpell.canAttack(player, target) then
		return false
	end
	if spec.shape == "single" and not spec.hitFx then -- O523: the plain energy / ice hit of a single-target spell is a pack blast
		effect = ChaosSpell.plainHit(target:getPosition(), effect)
	end
	return doTargetCombat(player, target, COMBAT[spec.ctype], -math.floor(lo), -math.floor(hi), effect, ORIGIN_SPELL)
end

-- the creatures of a shape the caster may hit: monsters (never the caster's summons) and the players PvP allows
local function victims(player, spec, origin, dir, skipCentre, extra)
	local set = K.tileSet(spec, origin, dir, skipCentre)
	local radius = math.max(spec.radius or 0, spec.length or 0, spec.depth or 0, 1) + 1
	local list, seen = {}, {}
	for _, c in ipairs(ChaosSpell.spectators(origin, radius)) do
		local p = c:getPosition()
		if p.z == origin.z and set[p.x .. ":" .. p.y] and c ~= player then
			if ChaosSpell.isEnemy(player, c) or (c:isPlayer() and ChaosSpell.canAttack(player, c)) then
				list[#list + 1] = c
				seen[c:getId()] = true
			end
		end
	end
	if extra and not seen[extra:getId()] and ChaosSpell.canAttack(player, extra) then
		local p = extra:getPosition()
		if set[p.x .. ":" .. p.y] then
			list[#list + 1] = extra
		end
	end
	return list
end

-- ---------------------------------------------------------------------------------------------- the effects
-- O982: the art of the new spells drawn by code in client pair 121 (data/lib/chaos_new_spell_fx.lua). A new spell names it in
-- nsfx (the effect on a hit tile), nsshot (its missile) and nswarn (the warning of a delayed blast); below pair 121 the door
-- answers false and the spell draws its fx / shot / warnFx as before.
local function newFx()
	if ChaosNewSpellFx == nil then
		ChaosNewSpellFx = false
		pcall(dofile, 'data/lib/chaos_new_spell_fx.lua')
	end
	return ChaosNewSpellFx or nil
end
A.newFx = newFx

-- O1079: an effect or a projectile of the Forge's own lots (data/lib/chaos_forge_fx.lua, its key in fofx / foshot) comes first,
-- from the client pair that has it; below that pair the spell draws what it drew before
local function forgeFx()
	if ChaosForgeFx == nil then
		ChaosForgeFx = false
		pcall(dofile, 'data/lib/chaos_forge_fx.lua')
	end
	return ChaosForgeFx or nil
end

local function shot(player, spec, toPos, fromPos)
	fromPos = fromPos or player:getPosition()
	local own = spec.foshot and forgeFx()
	if own and own.shoot(fromPos, toPos, spec.foshot) then
		return
	end
	local door = spec.nsshot and newFx()
	if door and door.shoot(fromPos, toPos, spec.nsshot) then
		return
	end
	local pname = spec.pshot -- a pair 41 / 42 / 51 missile (O239, O520), by class where pshotBy names the class
	if spec.pshotBy then
		local okVoc, voc = pcall(function() return player:getVocation():getName() end)
		pname = okVoc and spec.pshotBy[voc] or pname
	end
	if pname then
		ChaosSpell.pshoot(fromPos, toPos, pname, spec.shot, spec.shot, const(SHOT_FALLBACK[spec.ctype], "CONST_ANI_ARROW"))
	elseif spec.shot then
		ChaosSpell.vshoot(fromPos, toPos, spec.shot, spec.shot, const(SHOT_FALLBACK[spec.ctype], "CONST_ANI_ARROW"))
	end
end

-- C4: spec.tileFx names an effect the caster's class may send on every tile of the shape (ChaosSpell.classFx, data/lib/
-- chaos_class_fx.lua swaps: the Ninja's smoke on each tile of Smoke Bomb). Nothing for a class without a swap, with the
-- switch off or outside a cast; a cosmetic skin of the spell wins (the tiles stay plain).
local function tileBurst(origin, spec, dir)
	local cls = spec.tileFx and ChaosSpell.classFx and ChaosSpell.classFx(spec.tileFx)
	if not cls or not Vfx or (ChaosSpell.skinned and spec.fx and ChaosSpell.skinned("fx", spec.fx)) then
		return
	end
	for _, t in ipairs(K.tiles(spec, origin, dir, false)) do
		Vfx(Position(t[1], t[2], origin.z), cls)
	end
end

local function burst(pos, spec, dir, fxOnly)
	local fallback = const(DEFAULT_HIT[spec.ctype])
	local own = spec.fofx and forgeFx()
	local door = spec.nsfx and newFx()
	if own and own.at(pos, spec.fofx) then
		-- the Forge's own effect (O1079)
	elseif door and door.at(pos, spec.nsfx) then
		-- the pair 121 art of a new spell (O982)
	elseif spec.fx then
		ChaosSpell.fx(pos, spec.fx, fallback)
	end
	if fxOnly then
		return
	end
	if spec.vfx and not ChaosSpell.vfx(pos, spec.vfx) and dir then
		ChaosSpell.vfxDir(pos, spec.vfx, dir)
	end
end

-- O607: a line spell with a pack beam (data/lib/chaos_area_fx.lua, client pair 73) draws the beam from the caster's tile toward
-- the target in place of an effect on every tile of the line; the tiles that are hit do not change. A cosmetic skin of the
-- spell's effect wins: then, and below pair 73, the line is drawn as before. True when the beam was drawn; the second result
-- (O609) the tiles its art covers when the caster's view cut it short of the line.
local function beam(spec, pos, dir)
	if spec.shape ~= "line" then
		return false
	end
	if ChaosAreaFx == nil then
		ChaosAreaFx = false
		pcall(dofile, 'data/lib/chaos_area_fx.lua')
	end
	local B = ChaosAreaFx
	if not B or not B.beams[spec.id] or not B.live() then
		return false
	end
	local skinned = ChaosSpell.skinned
	if skinned and ((spec.fx and skinned("fx", spec.fx)) or (spec.vfx and skinned("vfx", spec.vfx))) then
		return false
	end
	-- O1039 (owner 2026-12-16 "use o efeito de despertada"): an awakened cast (client pair 76, data/lib/chaos_awakened_look.lua)
	-- draws the awakened kit line, not the pack beam: the line goes tile by tile and its first send becomes the kit effect
	local AL = rawget(_G, "ChaosAwakenedLook")
	if AL and AL.cast and AL.cast() then
		return false
	end
	return B.sendBeam(pos, spec.id, dir, spec.length)
end

-- the second effect of an ultimate (vfx2) at the target tile (the caster's own tile for a self-centred one)
local function burst2(pos, spec)
	if spec.vfx2 then
		ChaosSpell.vfx(pos, spec.vfx2)
	end
end

-- Death Between Heartbeats: a hit on a target above critAbove.hp percent health is a critical hit (x critAbove.mult)
local function critMult(player, target, spec)
	local c = spec.critAbove
	if not c then
		return 1
	end
	local max = target:getMaxHealth()
	if max and max > 0 and target:getHealth() * 100 > max * c.hp then
		if ChaosCombatFx and ChaosCombatFx.crit then
			ChaosCombatFx.crit(target:getPosition(), player:getId())
		end
		return c.mult
	end
	return 1
end

-- ------------------------------------------------------------------------------------------- damage over time
-- O474: the first tick at once, then every spec.tickMs (attack_kit_config.lua, ChaosDotConfig.kit), on ChaosSpell.dotChain: when
-- the host dies the rest moves on to the nearest living monster within 3 squares (spec.jumpRadius: a spell's own reach). Against a PLAYER the old gap, first tick and
-- size (ChaosDotConfig.pvp.kit) and no jump.
local function startDot(player, target, key, spec, lo, hi, effect)
	local D = ChaosDot
	local tickMs, firstMs = spec.tickMs, 0
	local radius = D and D.cfg().jump and (spec.jumpRadius or D.cfg().jump.radius) or 0
	if D and target:isPlayer() then
		local old = D.pvpKit(key)
		if old then
			local first = old.firstMs
			if spec.school == "necro" then
				first = D.pvpNecro(key).firstMs -- the Necromancer line's dots first ticked a gap after the cast
			end
			tickMs, firstMs, lo, hi = old.tickMs or tickMs, first or 0, lo * old.mult, hi * old.mult
		end
		radius = 0
	end
	if spec.school == "necro" then
		return NecroSpell.dot(player:getId(), target:getId(), key, spec.ticks, tickMs, lo, hi, COMBAT[spec.ctype], effect, radius,
			firstMs)
	end
	ChaosSpell.dotChain({
		casterId = player:getId(), targetId = target:getId(), key = key, registry = A.dots, ticks = spec.ticks, tickMs = tickMs,
		firstMs = firstMs, jumpRadius = radius, ctype = COMBAT[spec.ctype],
		deal = function(caster, host)
			A.hit(caster, host, spec, lo, hi, effect)
		end,
	})
	return true
end

-- ---------------------------------------------------------------------------------------------------- the cast
local function targetOrCancel(player, variant, spec)
	local target = ChaosSpell.targetOf(variant)
	if not target or target == player then
		ChaosSpell.cancel(player, RETURNVALUE_YOUCANONLYUSEITONCREATURES)
		return nil
	end
	if spec.melee and K.distance(player:getPosition(), target:getPosition()) ~= 1 then
		ChaosSpell.cancel(player, RETURNVALUE_TOOFARAWAY)
		return nil
	end
	if not ChaosSpell.canAttack(player, target) then
		ChaosSpell.cancel(player, RETURNVALUE_YOUMAYNOTATTACKTHISPLAYER)
		return nil
	end
	return target
end

-- Match the visual impact to the flight, without rescheduling combat or
-- keeping references to engine objects across events.
local function landing(key, x, y, z, dir)
	local spec = A.spec(key)
	local pos = Position(x, y, z)
	burst(pos, spec, dir)
	if spec.shape == "single" then burst2(pos, spec) end
end

-- Resolve only on arrival. Never retain live engine objects across events.
local function arrive(pid, tid, key, x, y, z, lo, hi, effect, copy)
	local caster = Creature(pid)
	local player = caster and caster:getPlayer()
	local target = Creature(tid)
	local spec = A.spec(key)
	if not player or not spec or player:getHealth() <= 0 or player:getPosition().z ~= z then return end
	local pos = Position(x, y, z)
	if key ~= "static_orb" then
		burst(pos, spec, nil)
		burst2(pos, spec)
	end
	if not target or target:getHealth() <= 0 or (K.distance(pos, target:getPosition()) or 2) > 1
		or not ChaosSpell.canAttack(player, target) then return end
	A.hit(player, target, spec, lo, hi, effect)
	if key == "mirror_needle" and not copy then
		MysticLine.needleCopy(player, tid, pos, spec, lo, hi)
	elseif key == "venomdart" then
		local survivor = Creature(tid)
		if survivor and survivor:getHealth() > 0 then NewThief.poison(player, survivor, spec, lo, hi) end
	end
end

function A.scheduleArrival(ms, player, victim, key, pos, lo, hi, effect, copy)
	addEvent(arrive, ms, player:getId(), victim:getId(), key, pos.x, pos.y, pos.z, lo, hi, effect, copy == true)
end

function A.cast(key, creature, variant)
	local player = creature:getPlayer()
	local spec = A.spec(key)
	if not player or not spec then
		return false
	end
	loadSchool(spec)
	local effect = const(spec.hitFx, DEFAULT_HIT[spec.ctype])
	local pos = player:getPosition()
	if ChaosSpellShapes.SHAPES[spec.shape] then
		return A.castShape(key, player, variant, spec, effect)
	end

	-- a self-centred burst: no target needed
	if spec.shape == "around" then
		local chiScale
		if spec.finisher then
			local spent = MonkSpell.finisher(player)
			if not spent then
				return false
			end
			chiScale = ChaosMonk.finisherScale(spent)
		end
		local lo, hi = A.values(player, spec, chiScale)
		burst(pos, spec, nil)
		burst2(pos, spec)
		tileBurst(pos, spec)
		for _, c in ipairs(victims(player, spec, pos, nil, true)) do
			A.hit(player, c, spec, lo, hi, effect)
		end
		if spec.chi then
			ChaosMonk.addChi(player, spec.chi)
		end
		return true
	end

	local target = targetOrCancel(player, variant, spec)
	if not target then
		return false
	end
	local tpos = target:getPosition()
	local chiScale
	if spec.finisher then
		local spent = MonkSpell.finisher(player)
		if not spent then
			return false
		end
		chiScale = ChaosMonk.finisherScale(spent)
	end
	local lo, hi = A.values(player, spec, chiScale)
	local dir = K.dirTo(pos, tpos)
	if not spec.melee then
		shot(player, spec, tpos)
	end

	if key == "mirror_needle" or key == "venomdart" then
		A.scheduleArrival(ChaosSpellShapes.flightMs(pos, tpos), player, target, key, tpos, lo, hi, effect)
		return true
	end
	if spec.shape == "single" then
		if key == "anvil_toss" or key == "skeletal_volley" then
			addEvent(landing, key == "anvil_toss" and 600 or 520, key, tpos.x, tpos.y, tpos.z, dir)
		else
			burst(tpos, spec, dir)
			burst2(tpos, spec)
		end
		local m = critMult(player, target, spec)
		A.hit(player, target, spec, lo * m, hi * m, effect)
	elseif spec.shape == "dot" then
		burst(tpos, spec, dir)
		startDot(player, target, key, spec, lo, hi, effect)
	elseif spec.shape == "circle" then
		burst(tpos, spec, dir)
		burst2(tpos, spec)
		for _, c in ipairs(victims(player, spec, tpos, nil, false, target)) do
			-- spec.main: the target at the centre takes a heavier hit than the rest of the circle (Hammer of Ember Dawn)
			local m = (spec.main and c == target) and spec.main or 1
			A.hit(player, c, spec, lo * m, hi * m, effect)
		end
	else -- wave, line: from the caster toward the target
		local drawn, reach = beam(spec, pos, dir)
		-- The moving blades and the animated electric sphere carry their own effects.
		if (key == "kunaifan" or key == "static_orb") and newFx() and newFx().ON and not newFx().converted() then
			drawn = true
		end
		-- O993: a new spell whose art is a heading set of the purchased cones or waves sends it once from the caster's tile,
		-- in the heading of the cast, in place of an effect on every tile
		local door = not drawn and spec.nsfx and newFx()
		if door and door.headed and door.headed(spec.nsfx) and door.at(pos, spec.nsfx, nil, dir) then
			drawn, reach = true, nil
			local t1 = K.tiles(spec, pos, dir)[1]
			if t1 and spec.vfx then
				local p1 = Position(t1[1], t1[2], pos.z)
				if not ChaosSpell.vfx(p1, spec.vfx) then
					ChaosSpell.vfxDir(p1, spec.vfx, dir)
				end
			end
		end
		if not drawn then
			local first = true
			for _, t in ipairs(K.tiles(spec, pos, dir)) do
				local p = Position(t[1], t[2], pos.z)
				burst(p, spec, dir, not first)
				first = false
			end
		elseif reach then
			-- O609: the beam's art stops at the caster's view (7 tiles south): the tiles past it get the line's own tile
			-- effect, seen by every player who sees that tile (each of them also drew the beam)
			for i, t in ipairs(K.tiles(spec, pos, dir)) do
				if i > reach then
					burst(Position(t[1], t[2], pos.z), spec, dir, true)
				end
			end
		end
		burst2(tpos, spec)
		if key == "static_orb" then
			-- The missile travels linearly. Project each wave victim onto that segment.
			local dx, dy = tpos.x - pos.x, tpos.y - pos.y
			local length2 = math.max(1, dx * dx + dy * dy)
			local flight = ChaosSpellShapes.flightMs(pos, tpos)
			for _, c in ipairs(victims(player, spec, pos, dir, false)) do
				local cp = c:getPosition()
				local u = ((cp.x - pos.x) * dx + (cp.y - pos.y) * dy) / length2
				local ms = math.max(1, math.ceil(flight * math.min(1, u)))
				A.scheduleArrival(ms, player, c, key, cp, lo, hi, effect)
			end
		else
			for _, c in ipairs(victims(player, spec, pos, dir, false)) do
				A.hit(player, c, spec, lo, hi, effect)
			end
		end
	end
	if spec.chi then
		ChaosMonk.addChi(player, spec.chi)
	end
	return true
end

-- ------------------------------------------------------------------------------------- the shapes of O982 (lot 0)
-- The new spells' shapes (spell_shapes_core.lua): a chain that jumps, a zone that pulses, a blast after a warning, a cross or an
-- X, a rain on random tiles, a dash or a leap, a beam that bends, a phased ultimate. The steps come from S.timeline and are dealt
-- at their times by addEvent; a step finds its creatures when it lands (a monster that walked in is hit, one that walked out is
-- not), the caster must still be there. The hit is A.hit: the school, the class factor and the weapon share as for the kit.
local S = ChaosSpellShapes
local SELF_SHAPES = {dash = true}

local function shapeVictims(player, tiles, z, already)
	local set = S.tileSet(tiles)
	local cx, cy, r = 0, 0, 1
	for _, t in ipairs(tiles) do
		cx, cy = cx + t[1], cy + t[2]
	end
	cx, cy = math.floor(cx / math.max(#tiles, 1) + 0.5), math.floor(cy / math.max(#tiles, 1) + 0.5)
	for _, t in ipairs(tiles) do
		r = math.max(r, math.abs(t[1] - cx), math.abs(t[2] - cy))
	end
	local list = {}
	for _, c in ipairs(ChaosSpell.spectators(Position(cx, cy, z), r + 1)) do
		local p = c:getPosition()
		if p.z == z and set[p.x .. ":" .. p.y] and c ~= player and not (already and already[c:getId()]) then
			if ChaosSpell.isEnemy(player, c) or (c:isPlayer() and ChaosSpell.canAttack(player, c)) then
				list[#list + 1] = c
			end
		end
	end
	return list
end
A.shapeVictims = shapeVictims

-- deal one step of a timeline (now): the warning or the hit on every enemy of its tiles
function A.shapeStep(playerId, key, step, z, lo, hi, effect)
	local player = Creature(playerId)
	player = player and player:getPlayer()
	local spec = A.spec(key)
	if not player or not spec or player:getHealth() <= 0 then
		return false
	end
	-- O1060: a Vol. 5 effect that lasts the whole spell goes out on its first step only (once), or on the step's middle tile
	-- only (centre: one scatter or pool, not one a tile); every other name is sent on every tile of every step as before
	local door = not step.warn and spec.nsfx and newFx()
	local plan = door and door.plan and door.plan(spec.nsfx)
	local tiles = step.tiles
	if plan and plan.once and (step.atMs or 0) > 0 then
		tiles = {}
	elseif plan and plan.centre and #tiles > 0 then
		tiles = {S.centre(tiles)}
	end
	for _, t in ipairs(tiles) do
		local p = Position(t[1], t[2], z)
		if step.warn then
			local door = spec.nswarn and newFx()
			if not (door and door.at(p, spec.nswarn)) then
				-- a warnFx that names an engine effect (CONST_ME_MORTAREA) is sent as it is, a registry name through the fx
				-- layers; either way the fallback is the hit effect of the spell's element, not the physical puff (O982)
				ChaosSpell.fx(p, spec.warnFx, const(spec.warnFx, DEFAULT_HIT[spec.ctype]))
			end
		else
			burst(p, spec, nil, true)
		end
	end
	if step.warn then
		return true
	end
	if spec.vfx and step.tiles[1] then
		ChaosSpell.vfx(Position(step.tiles[1][1], step.tiles[1][2], z), spec.vfx)
	end
	for _, c in ipairs(shapeVictims(player, step.tiles, z)) do
		A.hit(player, c, spec, lo * step.mult, hi * step.mult, effect)
	end
	return true
end

local SEQUENTIAL = {colossus_rebound = true, dawn_ricochet = true, ember_darts = true, bone_chain = true}

-- Only one leg in flight. Keep ids, numbers and the original
-- chain order across events, never engine objects. The return is visual only.
local function rebound(key, playerId, order, index, x, y, z, lo, hi, effect)
	local caster = Creature(playerId)
	local player = caster and caster:getPlayer()
	if not player or player:getHealth() <= 0 or player:getPosition().z ~= z then
		return
	end
	local spec = A.spec(key)
	local impact = Position(x, y, z)
	local link = order[index]
	local target = Creature(link[1])
	-- Recheck permission and allow a normal step during flight, never a teleport across the map.
	if target and (K.distance(impact, target:getPosition()) or 2) <= 1 and ChaosSpell.canAttack(player, target) then
		burst(impact, spec, nil)
		A.hit(player, target, spec, lo * link[2], hi * link[2], effect)
	end
	local nextLink = order[index + 1]
	local enemy = nextLink and Creature(nextLink[1])
	if enemy and ChaosSpell.canAttack(player, enemy) and (ChaosSpell.isEnemy(player, enemy) or enemy:isPlayer()) then
		local to = enemy:getPosition()
		local distance = K.distance(impact, to)
		if distance and distance <= spec.jumpRadius then
			shot(player, spec, to, impact)
			addEvent(rebound, S.flightMs(impact, to), key, playerId, order, index + 1, to.x, to.y, z, lo, hi, effect)
			return
		end
	end
	if key == "colossus_rebound" then
		shot(player, spec, player:getPosition(), impact)
	end
end

function A.castShape(key, player, variant, spec, effect)
	local pos = player:getPosition()
	local target
	if spec.shape == "chain" or spec.shape == "bend" or (spec.at ~= "self" and not SELF_SHAPES[spec.shape]) then
		target = targetOrCancel(player, variant, spec)
		if not target then
			return false
		end
	elseif spec.shape == "dash" then
		if CONDITION_ROOT and player.getCondition and player:getCondition(CONDITION_ROOT) then
			return ChaosSpell.cancel(player)
		end
		target = ChaosSpell.targetOf(variant)
		if target == player or (target and not ChaosSpell.canAttack(player, target)) then
			target = nil
		end
	end
	local tpos = target and target:getPosition() or nil
	local dir = tpos and S.dirTo(pos, tpos) or (player.getDirection and player:getDirection()) or 2
	local lo, hi = A.values(player, spec)
	if tpos and spec.shape ~= "dash" then
		shot(player, spec, tpos)
	end

	if spec.shape == "chain" then
		local list = {}
		local reach = spec.jumpRadius * spec.jumps + 1
		for _, c in ipairs(ChaosSpell.spectators(tpos, reach)) do
			local p = c:getPosition()
			if c ~= player and c ~= target and (ChaosSpell.isEnemy(player, c) or (c:isPlayer() and ChaosSpell.canAttack(player, c))) then
				list[#list + 1] = {id = c:getId(), x = p.x, y = p.y, z = p.z}
			end
		end
		local prev = tpos
		local order = S.chainOrder({id = target:getId(), x = tpos.x, y = tpos.y, z = tpos.z}, list, spec.jumps,
			spec.jumpRadius, spec.falloff)
		if SEQUENTIAL[key] then
			addEvent(rebound, S.flightMs(pos, tpos), key, player:getId(), order, 1, tpos.x, tpos.y, tpos.z, lo, hi, effect)
			return true
		end
		for i, h in ipairs(order) do
			local c = Creature(h[1])
			if c then
				local cpos = c:getPosition()
				if key == "hawk_dive" then
					if i > 1 then shot(player, spec, cpos, prev) end
					addEvent(landing, 600, key, cpos.x, cpos.y, cpos.z)
				elseif i > 1 and spec.shot then
					ChaosSpell.vshoot(prev, cpos, spec.shot, spec.shot, const(SHOT_FALLBACK[spec.ctype], "CONST_ANI_ARROW"))
				end
				if key ~= "hawk_dive" then burst(cpos, spec, nil) end
				A.hit(player, c, spec, lo * h[2], hi * h[2], effect)
				prev = cpos
			end
		end
		return true
	end

	local steps = S.timeline(spec, {
		origin = pos, target = tpos, dir = dir, rng = math.random,
		blocked = function(x, y)
			return not ChaosSpell.isFreeTile(Position(x, y, pos.z))
		end,
		stop = spec.shape == "dash" and function(x, y)
			local p = Position(x, y, pos.z)
			if pos.isSightClear and not pos:isSightClear(p, true) then
				return true
			end
			if Tile then
				local tile = Tile(p)
				if not tile or not tile:getGround() then
					return true
				end
				if (tile:hasFlag(TILESTATE_BLOCKSOLID) and not tile:getTopCreature())
					or (TILESTATE_BLOCKPROJECTILE and tile:hasFlag(TILESTATE_BLOCKPROJECTILE)) then
					return true
				end
			end
			return false
		end or nil,
	})
	if #steps == 0 then
		return ChaosSpell.noRoom(player)
	end
	if steps[1].land then
		local dest = Position(steps[1].land[1], steps[1].land[2], pos.z)
		if pos.isSightClear and not pos:isSightClear(dest, true) then
			return ChaosSpell.noRoom(player)
		end
		player:teleportTo(dest)
	end
	local id = player:getId()
	for _, step in ipairs(steps) do
		if step.atMs <= 0 then
			A.shapeStep(id, key, step, pos.z, lo, hi, effect)
		else
			addEvent(A.shapeStep, step.atMs, id, key, step, pos.z, lo, hi, effect)
		end
	end
	return true
end
