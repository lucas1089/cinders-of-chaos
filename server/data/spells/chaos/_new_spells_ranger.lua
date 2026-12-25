-- Shared cast of the new spells of the Ranger line (O982 lot 2, docs/NOVAS_MAGIAS.md 8): the parts the attack kit does not do by
-- itself. Specs: data/scripts/chaos/new_spells_ranger_config.lua. Each spell script is two lines:
--   dofile('data/spells/scripts/chaos/_new_spells_ranger.lua')
--   function onCastSpell(creature, variant, isHotkey) return RangerNew.cast('<key>', creature, variant) end
-- A key without its own cast below goes to the attack kit (AttackKit.cast). What the line adds:
--   * the Deadeye's marks: a spec with mark = true leaves one on its target (at most maxMarks, 10 s); Mark Detonation consumes
--     them for +perMark each
--   * Split Arrow splits in two behind the target (a short cone, split x the hit); Sunflare Trap bursts when an enemy steps on it or
--     after delayMs; Heartseeker aims 1 s (+fullHealth on a target at full health); Execution Bolt's three phases (+lowBonus under
--     lowHealth of the target's health); Thorned Net's pulses slow; the six runs of the Wild Hunt
--   * the wolf spells (Wolf Lunge, Alpha's Call) deal the mauls of Chaos.classes.companion.spells like _wolves.lua, x the wolf
--     bonus of the line (Pack Bond, Feral Fury): RangerNew.wolfBonus, also put on ChaosClasses.wolfFactor so every wolf hit has it
--   * the supports: the aura timer on the caster (new_spells_effects.lua covers the party), the buffs, the debuffs (root, slow,
--     the timer the core reads), the heals
-- Every damage and heal reads the caster's level and magic level (the kit values, ChaosSpell.mlHealValues).
dofile('data/spells/scripts/chaos/_attackkit.lua')
ChaosSpell.loadClasses()
if not ChaosClassAuras then
	dofile('data/scripts/chaos/class_auras_core.lua')
end
if RangerNew then
	return
end

RangerNew = {}
local R = RangerNew
local A = AttackKit
local N = ChaosNewSpells
local X = ChaosClassAuras
local S = ChaosSpellShapes
local K = ChaosAttackKitCore
R.marks = {}            -- target id -> {n, untilMs}
R.MARK_MS = 10000

local function now()
	return (os.mtime and os.mtime()) or os.time() * 1000
end

local function spec(key)
	return N.spells[key]
end

local function fx(pos, spec_, name)
	local door = name and A.newFx()
	if door and door.at(pos, name) then
		return true
	end
	if spec_ and spec_.fx then
		ChaosSpell.fx(pos, spec_.fx, CONST_ME_HITAREA)
	end
	return false
end

local function shoot(from, to, spec_, name)
	local door = name and A.newFx()
	if door and door.shoot(from, to, name) then
		return
	end
	ChaosSpell.shoot(from, to, spec_ and spec_.shot or "arrow", CONST_ANI_ARROW)
end

local function timer(creature, id, ticks, params)
	local c = Condition(CONDITION_ATTRIBUTES, CONDITIONID_COMBAT)
	c:setParameter(CONDITION_PARAM_SUBID, N.subOf(id))
	c:setParameter(CONDITION_PARAM_TICKS, ticks)
	for k, v in pairs(params or {}) do
		c:setParameter(k, v)
	end
	creature:addCondition(c)
end

local function isBoss(c)
	if not c:isMonster() then
		return false
	end
	local ok, b = pcall(function()
		local mt = c:getType()
		return mt and mt.isBoss and mt:isBoss()
	end)
	return ok and b or false
end

local function hitAll(player, s, list, lo, hi, effect, mult)
	for _, c in ipairs(list) do
		A.hit(player, c, s, lo * (mult or 1), hi * (mult or 1), effect)
	end
end

local function hitEffect(s)
	local name = s.hitFx
	if name and _G[name] then
		return _G[name]
	end
	local d = {physical = CONST_ME_HITAREA, holy = CONST_ME_HOLYDAMAGE, earth = CONST_ME_POISONAREA, energy = CONST_ME_ENERGYHIT}
	return d[s.ctype] or CONST_ME_HITAREA
end

-- the target of a needtarget cast, or nil after the refusal
local function target(player, variant)
	local t = ChaosSpell.targetOf(variant)
	if not t or t == player then
		ChaosSpell.cancel(player, RETURNVALUE_YOUCANONLYUSEITONCREATURES)
		return nil
	end
	if not ChaosSpell.canAttack(player, t) then
		ChaosSpell.cancel(player, RETURNVALUE_YOUMAYNOTATTACKTHISPLAYER)
		return nil
	end
	return t
end

-- ---------------------------------------------------------------------------------------------------- the marks
function R.addMark(target_, t)
	if not target_ then
		return 0
	end
	local s = spec("mark_detonation")
	local id = target_:getId()
	local m = R.marks[id]
	t = t or now()
	if not m or m.untilMs <= t then
		m = {n = 0}
	end
	m.n = math.min((s and s.maxMarks) or 3, m.n + 1)
	m.untilMs = t + R.MARK_MS
	R.marks[id] = m
	return m.n
end

function R.takeMarks(target_, t)
	local id = target_:getId()
	local m = R.marks[id]
	R.marks[id] = nil
	if not m or m.untilMs <= (t or now()) then
		return 0
	end
	return m.n
end

-- ---------------------------------------------------------------------------------------------------- wolf bonus
-- Pack Bond (a carrier condition on everyone its aura covers, new_spells_ranger.lua) and Feral Fury (the caster's buff timer)
function R.wolfBonus(player)
	if not player or not player.getCondition then
		return 1
	end
	local f = 1
	local bond, fury = spec("pack_bond"), spec("feral_fury")
	if bond and player:getCondition(CONDITION_ATTRIBUTES, CONDITIONID_DEFAULT, N.subOf(bond.id)) then
		f = f * (1 + bond.wolfBonus)
	end
	if fury and player:getCondition(CONDITION_ATTRIBUTES, CONDITIONID_COMBAT, N.subOf(fury.id)) then
		f = f * (1 + fury.wolfBonus)
	end
	return f
end

-- every wolf hit (bites, the wolf spells of _wolves.lua) reads ChaosClasses.wolfFactor: the line's bonus joins it once
-- (ChaosWrapChain with the flag of data/scripts/chaos/new_spells_ranger.lua, which does the same)
if not (ChaosWrapChain and ChaosWrapChain.wrap) then
	dofile("data/scripts/chaos/wrapchain_core.lua")
end
ChaosWrapChain.wrap(ChaosClasses, "wolfFactor", "rangernew", function(res, player)
	res[1] = res[1] * R.wolfBonus(player)
end, function(e) print("[RangerNew] " .. e) end)

-- ---------------------------------------------------------------------------------------------------- the attacks
local CAST = {}

-- Split Arrow: the kit's hit, then two splinters fly on behind the target (a cone of depth splitLength) at split x the hit
CAST.split_arrow = function(player, variant, s)
	local t = ChaosSpell.targetOf(variant)
	local tpos = t and t ~= player and t:getPosition() or nil
	if not A.cast("split_arrow", player, variant) then
		return false
	end
	if not tpos then
		return true
	end
	local dir = K.dirTo(player:getPosition(), tpos)
	local lo, hi = A.values(player, s)
	local tiles = K.tiles({shape = "wave", depth = s.splitLength, halfWidth = 1}, tpos, dir)
	local seen = {[t:getId()] = true}
	for _, c in ipairs(A.shapeVictims(player, tiles, tpos.z, seen)) do
		shoot(tpos, c:getPosition(), s, s.nsshot)
		A.hit(player, c, s, lo * s.split, hi * s.split, hitEffect(s))
	end
	return true
end

-- Sunflare Trap: the sun on the target's tile; it opens when an enemy stands on that tile (checked every triggerMs) or after delayMs
function R.trapCheck(playerId, key, x, y, z, left, lo, hi)
	local player = Creature(playerId)
	player = player and player:getPlayer()
	local s = spec(key)
	if not player or not s or player:getHealth() <= 0 then
		return false
	end
	local centre = Position(x, y, z)
	local stepped = #A.shapeVictims(player, {{x, y}}, z) > 0
	if not stepped and left > 0 then
		addEvent(R.trapCheck, s.triggerMs, playerId, key, x, y, z, left - s.triggerMs, lo, hi)
		return true
	end
	fx(centre, s, s.nsfx)
	hitAll(player, s, A.shapeVictims(player, S.disc(x, y, s.radius), z), lo, hi, hitEffect(s))
	return true
end

CAST.sunflare_trap = function(player, variant, s)
	local t = target(player, variant)
	if not t then
		return false
	end
	local p = t:getPosition()
	local lo, hi = A.values(player, s)
	if not fx(p, nil, s.nswarn) then
		ChaosSpell.fx(p, s.warnFx, CONST_ME_HOLYAREA)
	end
	-- the first look at once: a monster on the tile opens it now
	return R.trapCheck(player:getId(), "sunflare_trap", p.x, p.y, p.z, s.delayMs, lo, hi)
end

-- Mark Detonation: the marks on the target burst, +perMark each
CAST.mark_detonation = function(player, variant, s)
	local t = target(player, variant)
	if not t then
		return false
	end
	local lo, hi = A.values(player, s)
	local n = R.takeMarks(t)
	local m = 1 + s.perMark * n
	shoot(player:getPosition(), t:getPosition(), s, s.nsshot)
	fx(t:getPosition(), s, s.nsfx)
	A.hit(player, t, s, lo * m, hi * m, hitEffect(s))
	return true
end

-- Heartseeker: the red reticle on the target for delayMs, then the long bolt; +fullHealth on a target at full health
function R.heartseekerShot(playerId, targetId, lo, hi)
	local player = Creature(playerId)
	player = player and player:getPlayer()
	local t = Creature(targetId)
	local s = spec("heartseeker")
	if not player or not t or not s or player:getHealth() <= 0 then
		return false
	end
	local p, tp = player:getPosition(), t:getPosition()
	if p.z ~= tp.z or math.max(math.abs(p.x - tp.x), math.abs(p.y - tp.y)) > s.range then
		return false
	end
	local m = 1
	if t:getHealth() >= t:getMaxHealth() then
		m = 1 + s.fullHealth
	end
	shoot(p, tp, s, s.nsshot)
	fx(tp, s, s.nsfx)
	A.hit(player, t, s, lo * m, hi * m, hitEffect(s))
	R.addMark(t)
	return true
end

CAST.heartseeker = function(player, variant, s)
	local t = target(player, variant)
	if not t then
		return false
	end
	local lo, hi = A.values(player, s)
	if not fx(t:getPosition(), nil, s.nswarn) then
		ChaosSpell.fx(t:getPosition(), s.warnFx, CONST_ME_REDSMOKE)
	end
	addEvent(R.heartseekerShot, s.delayMs, player:getId(), t:getId(), lo, hi)
	return true
end

-- Crossfire: the kit's cross on the target, and the two bolts come in from its flanks
CAST.crossfire = function(player, variant, s)
	local t = ChaosSpell.targetOf(variant)
	if not A.cast("crossfire", player, variant) then
		return false
	end
	if t and t ~= player then
		local tp, p = t:getPosition(), player:getPosition()
		local dir = K.dirTo(p, tp)
		local side = K.STEP[(dir == 0 or dir == 2) and 1 or 0] or {1, 0}
		for _, sgn in ipairs({1, -1}) do
			shoot(Position(tp.x + side[1] * 3 * sgn, tp.y + side[2] * 3 * sgn, tp.z), tp, s, s.nsshot)
		end
		R.addMark(t)
	end
	return true
end

-- Execution Bolt: the phases of its timeline (aim, silence, burst), each enemy below lowHealth of its health takes +lowBonus
function R.phaseStep(playerId, key, step, z, lo, hi)
	local player = Creature(playerId)
	player = player and player:getPlayer()
	local s = spec(key)
	if not player or not s or player:getHealth() <= 0 then
		return false
	end
	local c0 = step.tiles[1]
	if c0 then
		fx(Position(c0[1], c0[2], z), s, s.nsfx)
	end
	for _, c in ipairs(A.shapeVictims(player, step.tiles, z)) do
		local m = step.mult
		if s.lowHealth and c:getHealth() < c:getMaxHealth() * s.lowHealth then
			m = m * (1 + s.lowBonus)
		end
		A.hit(player, c, s, lo * m, hi * m, hitEffect(s))
	end
	return true
end

CAST.execution_bolt = function(player, variant, s)
	local t = target(player, variant)
	if not t then
		return false
	end
	local p, tp = player:getPosition(), t:getPosition()
	local lo, hi = A.values(player, s)
	shoot(p, tp, s, s.nsshot)
	local steps = S.timeline(s, {origin = p, target = tp, dir = S.dirTo(p, tp)})
	for _, step in ipairs(steps) do
		if step.atMs <= 0 then
			R.phaseStep(player:getId(), "execution_bolt", step, tp.z, lo, hi)
		else
			addEvent(R.phaseStep, step.atMs, player:getId(), "execution_bolt", step, tp.z, lo, hi)
		end
	end
	return true
end

-- the kit casts that leave a mark on the target (Bolt Through)
local function markedKit(key)
	return function(player, variant, s)
		local t = ChaosSpell.targetOf(variant)
		if not A.cast(key, player, variant) then
			return false
		end
		if t and t ~= player then
			R.addMark(t)
		end
		return true
	end
end
CAST.bolt_through = markedKit("bolt_through")

-- Thorned Net: the zone's pulses (the thorns once on the centre), each pulse slows what it hits
function R.netPulse(playerId, step, z, lo, hi)
	local player = Creature(playerId)
	player = player and player:getPlayer()
	local s = spec("thorned_net")
	if not player or not s or player:getHealth() <= 0 then
		return false
	end
	local c0 = step.tiles[math.floor(#step.tiles / 2) + 1]
	fx(Position(c0[1], c0[2], z), s, s.nsfx)
	for _, c in ipairs(A.shapeVictims(player, step.tiles, z)) do
		if A.hit(player, c, s, lo, hi, hitEffect(s)) then
			local kind, v = X.control("slow", s.slow, {player = c:isPlayer(), boss = isBoss(c)})
			if kind == "slow" and v > 0 then
				ChaosSpell.slow(c, s.slowMs, v)
			end
		end
	end
	return true
end

CAST.thorned_net = function(player, variant, s)
	local t = target(player, variant)
	if not t then
		return false
	end
	local tp = t:getPosition()
	local lo, hi = A.values(player, s)
	for _, step in ipairs(S.timeline(s, {origin = player:getPosition(), target = tp})) do
		if step.atMs <= 0 then
			R.netPulse(player:getId(), step, tp.z, lo, hi)
		else
			addEvent(R.netPulse, step.atMs, player:getId(), step, tp.z, lo, hi)
		end
	end
	return true
end

-- Wild Hunt: six spectral wolves run the line of `length` toward the target, one every runMs
function R.huntRun(playerId, x, y, z, dir, lo, hi, first)
	local player = Creature(playerId)
	player = player and player:getPlayer()
	local s = spec("wild_hunt")
	if not player or not s or player:getHealth() <= 0 then
		return false
	end
	local tiles = K.tiles(s, {x = x, y = y}, dir)
	for i, t in ipairs(tiles) do
		if i % 2 == (first and 1 or 0) then
			fx(Position(t[1], t[2], z), s, s.nsfx)
		end
	end
	hitAll(player, s, A.shapeVictims(player, tiles, z), lo, hi, hitEffect(s))
	return true
end

CAST.wild_hunt = function(player, variant, s)
	local t = target(player, variant)
	if not t then
		return false
	end
	local p = player:getPosition()
	local dir = K.dirTo(p, t:getPosition())
	local lo, hi = A.values(player, s)
	for i = 0, s.runs - 1 do
		if i == 0 then
			R.huntRun(player:getId(), p.x, p.y, p.z, dir, lo, hi, true)
		else
			addEvent(R.huntRun, i * s.runMs, player:getId(), p.x, p.y, p.z, dir, lo, hi, i % 2 == 0)
		end
	end
	return true
end

-- ------------------------------------------------------------------------------------------------ the wolf spells
local function loadWolves()
	if not Wolves then
		dofile('data/spells/scripts/chaos/_wolves.lua')
	end
	return Wolves
end

local function leap(pack, t)
	local tpos = t:getPosition()
	for _, w in ipairs(pack) do
		local wpos = w:getPosition()
		if wpos.z ~= tpos.z or math.max(math.abs(wpos.x - tpos.x), math.abs(wpos.y - tpos.y)) > 1 then
			local spots = ChaosSpell.freeAround(tpos, wpos)
			if spots[1] then
				ChaosSpell.shoot(wpos, spots[1].pos, "shadow_bolt", CONST_ANI_WHIRLWINDCLUB)
				w:teleportTo(spots[1].pos, true)
			end
		end
		w:setTarget(t)
	end
end

local function wolfCast(player, variant, s)
	local W = loadWolves()
	local t, why = W.target(player, variant)
	if not t then
		return nil, ChaosSpell.cancel(player, why)
	end
	local pack = W.pack(player)
	if #pack == 0 then
		return nil, ChaosSpell.cancel(player, "You have no companion out. Call it with Wild Bond.")
	end
	leap(pack, t)
	local lo, hi = ChaosClasses.maulValuesFor(player, s.maul) -- with the wolf factor (Pack Alpha, the Trials, the line's bonus)
	return {t = t, pack = pack, lo = lo, hi = hi}
end

-- Wolf Lunge: the pack leaps at the target and every wolf mauls what stands within radius of it
CAST.wolf_lunge = function(player, variant, s)
	local c, refused = wolfCast(player, variant, s)
	if not c then
		return refused
	end
	local victims = Wolves.victims(player, c.t, s.radius)
	for _ = 1, #c.pack do
		for _, v in ipairs(victims) do
			ChaosSpell.damageTarget(player, v, COMBAT_PHYSICALDAMAGE, c.lo, c.hi, CONST_ME_DRAWBLOOD)
		end
	end
	fx(c.t:getPosition(), s, s.nsfx)
	return true
end

-- Alpha's Call: every wolf howls a cone ahead of it toward the target
CAST.alphas_call = function(player, variant, s)
	local c, refused = wolfCast(player, variant, s)
	if not c then
		return refused
	end
	local tp = c.t:getPosition()
	for _, w in ipairs(c.pack) do
		local wp = w:getPosition()
		local dir = K.dirTo(wp, tp)
		local tiles = K.tiles({shape = "wave", depth = s.depth, halfWidth = s.halfWidth}, wp, dir)
		local ahead = K.STEP[dir] or {0, 1}
		fx(Position(wp.x + ahead[1], wp.y + ahead[2], wp.z), s, s.nsfx)
		local hit = false
		for _, v in ipairs(A.shapeVictims(player, tiles, wp.z)) do
			ChaosSpell.damageTarget(player, v, COMBAT_PHYSICALDAMAGE, c.lo, c.hi, CONST_ME_DRAWBLOOD)
			hit = hit or v == c.t
		end
		if not hit then -- a wolf that could not stand in line still howls at the quarry
			ChaosSpell.damageTarget(player, c.t, COMBAT_PHYSICALDAMAGE, c.lo, c.hi, CONST_ME_DRAWBLOOD)
		end
	end
	return true
end

-- ---------------------------------------------------------------------------------------------------- the supports
local function aura(player, variant, s)
	timer(player, s.id, s.durationMs)
	fx(player:getPosition(), nil, s.nsfx)
	return true
end
CAST.hunters_vigil = aura
CAST.sight_of_the_hunt = aura
CAST.pack_bond = aura

CAST.quiver_of_dawn = function(player, variant, s)
	timer(player, s.id, s.durationMs, {[CONDITION_PARAM_BUFF_SPELL] = true})
	fx(player:getPosition(), nil, s.nsfx)
	return true
end

CAST.dead_calm = function(player, variant, s)
	timer(player, s.id, s.durationMs, {[CONDITION_PARAM_SPECIALSKILL_CRITICALHITCHANCE] = s.critPoints,
		[CONDITION_PARAM_BUFF_SPELL] = true})
	fx(player:getPosition(), nil, s.nsfx)
	return true
end

CAST.feral_fury = function(player, variant, s)
	timer(player, s.id, s.durationMs, {[CONDITION_PARAM_BUFF_SPELL] = true})
	fx(player:getPosition(), nil, s.nsfx)
	for _, w in ipairs(loadWolves().pack(player)) do
		local h = Condition(CONDITION_HASTE)
		h:setParameter(CONDITION_PARAM_SUBID, N.subOf(s.id))
		h:setParameter(CONDITION_PARAM_TICKS, s.durationMs)
		h:setFormula(s.wolfSpeed, 0, s.wolfSpeed, 0)
		w:addCondition(h)
		fx(w:getPosition(), nil, s.nsfx)
	end
	return true
end

-- a debuff: the core's timer on the target (new_spells_effects.lua reads the axis on the next hit) and the control it carries
local function debuffTarget(player, variant, s)
	local t = target(player, variant)
	if not t then
		return nil
	end
	if s.shot or s.nsshot then
		shoot(player:getPosition(), t:getPosition(), s, s.nsshot)
	end
	ChaosSpell.debuffTimer(player, t, s)
	fx(t:getPosition(), nil, s.nsfx)
	return t
end

function R.slowLater(targetId, ms, value)
	local t = Creature(targetId)
	if t and t:getHealth() > 0 then
		ChaosSpell.slow(t, ms, value)
	end
end

CAST.pinning_shot = function(player, variant, s)
	local t = debuffTarget(player, variant, s)
	if not t then
		return false
	end
	local who = {player = t:isPlayer(), boss = isBoss(t)}
	local kind, v = X.control("root", 0.95, who)
	if kind == "root" then
		ChaosSpell.slow(t, s.root, 0.95)
	elseif kind == "slow" then
		ChaosSpell.slow(t, s.root, v)
	end
	local _, after = X.control("slow", s.value, who)
	if after > 0 then
		addEvent(R.slowLater, s.root, t:getId(), s.durationMs - s.root, after)
	end
	return true
end

CAST.expose_weakness = function(player, variant, s)
	local t = debuffTarget(player, variant, s)
	if not t then
		return false
	end
	R.addMark(t)
	return true
end

CAST.hunters_scent = function(player, variant, s)
	local t = debuffTarget(player, variant, s)
	if not t then
		return false
	end
	local _, v = X.control("slow", s.value, {player = t:isPlayer(), boss = isBoss(t)})
	if v > 0 then
		ChaosSpell.slow(t, s.durationMs, v)
	end
	for _, w in ipairs(loadWolves().pack(player)) do
		w:setTarget(t)
	end
	return true
end

-- ------------------------------------------------------------------------------------------------------- the heals
CAST.sunlit_salve = function(player, variant, s)
	local lo, hi = ChaosSpell.mlHealValues(player, s.mlMin, s.mlMax, s.bMin, s.bMax)
	fx(player:getPosition(), nil, s.nsfx)
	for _, ally in ipairs(ChaosSpell.alliesAround(player, player:getPosition(), s.radius, false)) do
		ChaosSpell.healTarget(player, ally, lo, hi, CONST_ME_MAGIC_BLUE)
	end
	return true
end

function R.tourniquetTick(playerId, lo, hi)
	local player = Creature(playerId)
	player = player and player:getPlayer()
	if not player or player:getHealth() <= 0 then
		return false
	end
	ChaosSpell.healTarget(player, player, lo, hi, CONST_ME_MAGIC_GREEN)
	return true
end

-- Field Tourniquet: stops the bleeding at once and heals in ticks over ticks x tickMs
CAST.field_tourniquet = function(player, variant, s)
	player:removeCondition(CONDITION_BLEEDING)
	local lo, hi = ChaosSpell.mlHealValues(player, s.mlMin, s.mlMax, s.bMin, s.bMax)
	local extra = player:getMaxHealth() * s.pct
	lo, hi = lo + extra, hi + extra
	fx(player:getPosition(), nil, s.nsfx)
	for i = 0, s.ticks - 1 do
		if i == 0 then
			R.tourniquetTick(player:getId(), lo, hi)
		else
			addEvent(R.tourniquetTick, i * s.tickMs, player:getId(), lo, hi)
		end
	end
	return true
end

-- Den Rest: pct of your health (and level x perLevel + magic level x perMl), wolfPct of each wolf's
CAST.den_rest = function(player, variant, s)
	local base = player:getMaxHealth() * s.pct + player:getLevel() * s.perLevel + player:getMagicLevel() * s.perMl
	fx(player:getPosition(), nil, s.nsfx)
	ChaosSpell.healTarget(player, player, base * 0.95, base * 1.05, CONST_ME_MAGIC_GREEN)
	for _, w in ipairs(loadWolves().pack(player)) do
		local h = math.floor(w:getMaxHealth() * s.wolfPct)
		if h > 0 then
			ChaosSpell.healTarget(player, w, h, h, CONST_ME_MAGIC_GREEN)
			fx(w:getPosition(), nil, s.nsfx)
		end
	end
	return true
end

-- --------------------------------------------------------------------------------------------------------- the door
function R.cast(key, creature, variant)
	local player = creature:getPlayer()
	local s = spec(key)
	if not player or not s then
		return false
	end
	local f = CAST[key]
	if f then
		return f(player, variant, s)
	end
	return A.cast(key, player, variant)
end
