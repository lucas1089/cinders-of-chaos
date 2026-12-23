-- Run from the server/ folder: luajit tests/attack_kit_test.lua && lua5.3 tests/attack_kit_test.lua (CI runs both)
-- The attack kit (owner 2026-10-23: every class has the same number of attack spells; docs/CLASSES.md "Attack spell
-- parity"): the 58 spells of attack_kit_config.lua against spells_chaos.xml and rotation_model.csv, the pure rules of
-- attack_kit_core.lua (damage, shapes) and the cast of _attackkit.lua on a mocked engine.
local n = 0
setmetatable(_G, {__index = function(t, k)
	if type(k) == "string" and k:match("^[A-Z_0-9]+$") then n = n + 1; rawset(t, k, n); return n end
end})
local checks, fails = 0, 0
local function eq(a, b, m)
	checks = checks + 1
	if a ~= b then
		fails = fails + 1
		print("FAIL " .. (m or "") .. ": " .. tostring(a) .. " ~= " .. tostring(b))
	end
end
local function near(a, b, tol, m)
	checks = checks + 1
	if math.abs(a - b) > tol * math.max(1, math.abs(b)) then
		fails = fails + 1
		print("FAIL " .. (m or "") .. ": " .. tostring(a) .. " vs " .. tostring(b))
	end
end
local function ok(c, m)
	checks = checks + 1
	if not c then
		fails = fails + 1
		print("FAIL " .. (m or ""))
	end
end

local realDofile = dofile
dofile("data/scripts/chaos/attack_kit_core.lua")
dofile("data/scripts/chaos/attack_kit_config.lua")
dofile("data/scripts/chaos/dot_config.lua")
dofile("data/scripts/chaos/dot_core.lua")
local K, cfg = ChaosAttackKitCore, ChaosAttackKit.cfg

local function readAll(path)
	local f = assert(io.open(path, "r"), path)
	local s = f:read("*a")
	f:close()
	return s
end

-- ------------------------------------------------------------------------------------------------- the config
local problems = K.validate(cfg)
eq(#problems, 0, "config problems: " .. table.concat(problems, "; "))
local keys = {}
for k in pairs(cfg.spells) do keys[#keys + 1] = k end
table.sort(keys)
eq(#keys, 58, "58 kit spells")
eq(#cfg.order, 58, "the order lists every spell")
local ordered = {}
for _, k in ipairs(cfg.order) do ordered[k] = true; ok(cfg.spells[k], "order key " .. k) end
for _, k in ipairs(keys) do ok(ordered[k], k .. " is in the order") end

-- every class line gets what it needs: the per-vocation kit counts
-- (+1 everywhere since the level 500 line quest spells, phase 2 of the line spell quests, and +1 again with the level 1200
-- ultimates, phase 3)
local COUNT = {Warrior = 5, Juggernaut = 5, Berserker = 4, Ranger = 5, Deadeye = 4, Beastmaster = 4, Illusionist = 6,
	Mystic = 3, Elementalist = 3, Thief = 8, Ninja = 6, Samurai = 7, Monk = 9, Shadowfist = 6, ["Iron Sage"] = 7,
	Necromancer = 9, Lich = 8, ["Bone Lord"] = 10, Templar = 10, Inquisitor = 9, Sentinel = 10}
do -- 138 class slots (O332: the Beastmaster has Pack Howl and Rending Pounce of its own, two kit slots fewer): the shortfall to 13 attack spells per class (docs/CLASSES.md "Attack spell parity")
	local total = 0
	for _, v in pairs(COUNT) do total = total + v end
	eq(total, 138, "the kit fills 138 class slots")
end
local byVoc = K.byVocation(cfg)
for voc, want in pairs(COUNT) do
	eq(byVoc[voc] and #byVoc[voc] or 0, want, voc .. " kit spells")
end
for voc in pairs(byVoc) do ok(COUNT[voc], voc .. " is a known vocation") end

-- the effect names exist (an unknown name quietly falls back to a stock effect at runtime)
do
	dofile("data/lib/chaos_fx.lua")
	dofile("data/lib/chaos_vfx.lua")
	dofile("data/lib/chaos_vfx_art.lua")
	dofile("data/lib/chaos_pack41_fx_ids.lua")
	dofile("data/lib/chaos_pair51_missile_ids.lua")
	PACK41 = ChaosVfxMissile
	local dirs = {"n", "ne", "e", "se", "s", "sw", "w", "nw"}
	for _, key in ipairs(keys) do
		local s = cfg.spells[key]
		if s.fx then ok(ChaosFx[s.fx] ~= nil, key .. ": ChaosFx has " .. s.fx) end
		if s.shot then
			ok(ChaosFxMissile[s.shot] ~= nil or ChaosVfxMissile[s.shot] ~= nil, key .. ": a missile named " .. s.shot)
		end
		if s.pshot then
			ok((s.pshot:match("^proj_") ~= nil or s.pshot:match("^p51_") ~= nil) and PACK41[s.pshot] ~= nil,
				key .. ": a pair 41 / 42 / 51 missile named " .. s.pshot)
		end
		for voc, name in pairs(s.pshotBy or {}) do
			ok(PACK41[name] ~= nil, key .. ": " .. voc .. " missile " .. name .. " exists")
		end
		if s.vfx then
			local found = ChaosVfx[s.vfx] ~= nil
			for _, d in ipairs(dirs) do
				if ChaosVfx[s.vfx .. "_" .. d] ~= nil then found = true end
			end
			ok(found, key .. ": ChaosVfx has " .. s.vfx)
			if s.vfx2 then ok(ChaosVfx[s.vfx2] ~= nil, key .. ": ChaosVfx has " .. s.vfx2) end
		end
		if s.hitFx then
			ok(s.hitFx:match("^CONST_ME_[A-Z_]+$") ~= nil, key .. ": hitFx " .. s.hitFx .. " is a magic effect constant")
		end
	end
end

-- an attack spell is never a Support "buff": each kit spell has its kind in the supports' override table
do
	local SC = dofile("data/lib/chaos_supports_config.lua")
	for _, key in ipairs(keys) do
		local s = cfg.spells[key]
		local want = (s.shape == "single" or s.shape == "dot") and "single" or "area"
		eq(SC.kindOverride[s.id], want, key .. ": the supports' kind of spell " .. s.id)
	end
end

-- ------------------------------------------------------------------------------- the XML (the server's list)
local xml = readAll("data/spells/chaos/spells_chaos.xml"):gsub("<!%-%-.-%-%->", "")
local inXml = {}
for tag, body in xml:gmatch("(<instant[^>]*>)(.-)</instant>") do
	local id = tonumber(tag:match('spellid="(%d+)"'))
	local vocs = {}
	for v in body:gmatch('<vocation name="([^"]+)"') do vocs[#vocs + 1] = v end
	table.sort(vocs)
	inXml[id] = {tag = tag, vocs = vocs}
end
for _, key in ipairs(keys) do
	local s = cfg.spells[key]
	local x = inXml[s.id]
	ok(x, key .. ": spellid " .. s.id .. " is in spells_chaos.xml")
	if x then
		local t = x.tag
		eq(t:match('group="([^"]+)"'), "attack", key .. " group")
		eq(t:match('name="([^"]+)"'), s.name, key .. " name")
		eq(t:match('words="([^"]+)"'), s.words, key .. " words")
		eq(tonumber(t:match('level="(%d+)"')), s.level, key .. " level")
		eq(tonumber(t:match('mana="(%d+)"')), s.mana, key .. " mana")
		eq(tonumber(t:match('groupcooldown="(%d+)"')), 2000, key .. " group cooldown")
		local cd = tonumber(t:match('%scooldown="(%d+)"'))
		-- 2, 4, 6 s, then one second a rung up to 13 s (O176, rotation_sim.py LADDER_COOLDOWNS)
		if s.quest == 3 then
			-- an ultimate has no rung: one fixed cooldown of 35 to 50 s (rotation_sim.py ULT_COOLDOWN)
			ok(cd and cd >= 35000 and cd <= 50000 and cd % 5000 == 0, key .. " ultimate cooldown 35 to 50 s")
		else
			ok(cd and cd >= 2000 and cd <= 13000 and cd % 1000 == 0 and (cd > 6000 or cd % 2000 == 0), key .. " cooldown on the ladder")
		end
		-- a line spell quest spell (quest = 1..3) is taught by its quest only
		eq(t:match('needlearn="(%d)"'), s.quest and "1" or "0", key .. " needlearn")
		if s.quest then
			eq(s.level, ({500, 800, 1200})[s.quest], key .. " quest level")
			if s.quest == 1 then eq(tonumber(t:match('%scooldown="(%d+)"')), 13000, key .. " quest 1 cooldown") end
		end
		if s.shape == "around" or (s.shape == "drawn" and s.at == "self") then -- drawn: O1079
			eq(t:match('selftarget="1"') ~= nil, true, key .. " is self-targeted")
			eq(t:match('needtarget') == nil, true, key .. " needs no target")
		else
			eq(t:match('needtarget="1"') ~= nil, true, key .. " needs a target")
			eq(tonumber(t:match('range="(%d+)"')), s.range, key .. " range")
		end
		local want = {}
		for _, v in ipairs(s.vocations) do want[#want + 1] = v end
		table.sort(want)
		eq(table.concat(x.vocs, ","), table.concat(want, ","), key .. " vocations")
		-- the script exists and calls the kit with this key
		local script = t:match('script="([^"]+)"')
		local f = io.open("data/spells/" .. script, "r")
		ok(f, key .. " script " .. tostring(script))
		if f then
			local src = f:read("*a")
			f:close()
			ok(src:find("AttackKit.cast('" .. key .. "'", 1, true), key .. " script casts its key")
			ok(src:match("^%-%- " .. s.name:gsub("%p", "%%%0") .. ": "), key .. " description comment")
		end
	end
end

-- ----------------------------------------------------------------------- the rotation model (balance numbers)
local function evaluator(expr)
	local env = {avg = function(a, b) return (a + b) / 2 end, math = math, OFFHAND = 1}
	local src = "return " .. expr
	local f
	if setfenv then
		f = assert(loadstring(src))
		setfenv(f, env)
	else
		f = assert(load(src, "expr", "t", env))
	end
	return function(level, ml, power)
		env.l, env.L, env.ML, env.P = level / 5, level, ml, power
		return f()
	end
end
local model = {}
for line in readAll("data/spells/rotation_model.csv"):gmatch("[^\r\n]+") do
	local words, name, expr, t5, flags = line:match('^(.-),([^,]-),"(.-)",(%d+),([^,]*),')
	if name then model[name] = {words = words, expr = expr, t5 = tonumber(t5), flags = flags} end
end
for _, key in ipairs(keys) do
	local s = cfg.spells[key]
	local row = model[s.name]
	ok(row, key .. " has a row in rotation_model.csv")
	if row then
		eq(row.words, s.words, key .. " model words")
		if s.chi then eq(row.flags, "chi1", key .. " builder flag") end
		if s.finisher then eq(row.flags:match("^chi"), "chi", key .. " finisher flag") end
		eq(row.flags:find("ultimate", 1, true) ~= nil, s.quest == 3, key .. " ultimate flag in the model")
		local f = evaluator(row.expr)
		for _, p in ipairs({{300, 100, 6050}, {600, 120, 12000}, {1000, 150, 20000}, {120, 40, 900}}) do
			near(f(p[1], p[2], p[3]), K.total(s, p[1], p[2], p[3]), 0.012, key .. " model vs core at level " .. p[1])
		end
	end
end

-- ---------------------------------------------------------------------------------------- the damage rules
do
	local s = {pMin = 0.1, pMax = 0.2, mMin = 2, mMax = 3, bMin = 10, bMax = 20, scale = 1, shape = "single"}
	local lo, hi = K.range(s, 100, 50, 1000)
	eq(lo, 20 + 100 + 100 + 10, "min of a hit")
	eq(hi, 20 + 200 + 150 + 20, "max of a hit")
	s.scale = 0.5
	lo, hi = K.range(s, 100, 50, 1000)
	eq(lo, 115, "scale halves the min")
	eq(hi, 195, "scale halves the max")
	s.shape, s.ticks = "dot", 5
	eq(K.total(s, 100, 50, 1000), 155 * 5, "a dot adds up its ticks")
	eq(K.average(s, 100, 50, 1000), 155, "average of a hit")
end

-- ----------------------------------------------------------------------------------------------- the shapes
do
	local o = {x = 100, y = 100, z = 7}
	eq(#K.tiles({shape = "circle", radius = 1}, o), 9, "circle 1 is the 3x3")
	eq(#K.tiles({shape = "circle", radius = 2}, o), 21, "circle 2 is the 5x5 without its corners")
	eq(#K.tiles({shape = "around", radius = 1}, o, nil, true), 8, "around 1 leaves the caster's tile")
	eq(#K.tiles({shape = "around", radius = 2}, o, nil, true), 20, "around 2 leaves the caster's tile")
	eq(#K.tiles({shape = "single"}, o), 1, "single")
	local line = K.tiles({shape = "line", length = 4}, o, 1) -- east
	eq(#line, 4, "line of 4")
	eq(line[4][1], 104, "the line ends 4 tiles east")
	eq(line[4][2], 100, "the line stays in its row")
	local diag = K.tiles({shape = "line", length = 3}, o, 5) -- southeast
	eq(diag[3][1] .. ":" .. diag[3][2], "103:103", "a diagonal line")
	local wave = K.tiles({shape = "wave", depth = 3, halfWidth = 2}, o, 0) -- north
	eq(#wave, 1 + 3 + 5, "a wave widens each row")
	local narrow = K.tiles({shape = "wave", depth = 2, halfWidth = 1}, o, 0)
	eq(#narrow, 1 + 3, "a short wave")
	ok(K.contains({shape = "wave", depth = 2, halfWidth = 1}, o, 0, {x = 99, y = 98}), "the wave reaches its far corner")
	ok(not K.contains({shape = "wave", depth = 2, halfWidth = 1}, o, 0, {x = 99, y = 99}), "the first row is one tile wide")
	ok(not K.contains({shape = "wave", depth = 2, halfWidth = 1}, o, 0, {x = 100, y = 102}), "a wave goes the other way not")
	local dw = K.tiles({shape = "wave", depth = 2, halfWidth = 1}, o, 5)
	ok(#dw >= 5, "a diagonal wave is a wedge")
	eq(K.dirTo(o, {x = 105, y = 100}), 1, "east")
	eq(K.dirTo(o, {x = 100, y = 95}), 0, "north")
	eq(K.dirTo(o, {x = 103, y = 103}), 5, "southeast")
	eq(K.dirTo(o, o), 2, "same tile")
	eq(K.distance(o, {x = 103, y = 98, z = 7}), 3, "distance")
	eq(K.distance(o, {x = 103, y = 98, z = 8}), nil, "another floor")
end

-- validation catches the usual mistakes
do
	local function bad(mutate, word)
		local copy = {spells = {}}
		for k, s in pairs(cfg.spells) do
			local c = {}
			for kk, vv in pairs(s) do c[kk] = vv end
			copy.spells[k] = c
		end
		mutate(copy.spells)
		local found = false
		for _, p in ipairs(K.validate(copy)) do if p:find(word, 1, true) then found = true end end
		ok(found, "validate finds " .. word)
	end
	bad(function(sp) sp.gorehook.shape = "cone" end, "unknown shape")
	bad(function(sp) sp.gorehook.id = sp.riftcleaver.id end, "also used by")
	bad(function(sp) sp.gorehook.vocations = {} end, "no vocations")
	bad(function(sp) sp.gorehook.pMin = 5 end, "above its max")
	bad(function(sp) sp.riftcleaver.length = 0 end, "needs a length")
	bad(function(sp) sp.gorehook.id = 300 end, "id must be")
	bad(function(sp) sp.hollowknuckle.finisher = true end, "either builds chi")
	bad(function(sp) sp.gorehook.chi = 1 end, "monk school")
end

-- ------------------------------------------------------------------------------------------ the cast (mocked)
local world, calls, cancels, chiLog, nextId, chains
local function reset()
	world, calls, cancels, chiLog, nextId, chains = {}, {}, {}, {}, 100, {}
end
reset()

local function creature(x, y, props)
	nextId = nextId + 1
	local c = {id = nextId, pos = {x = x, y = y, z = 7}, health = 1000, monster = true}
	for k, v in pairs(props or {}) do c[k] = v end
	function c:getId() return self.id end
	function c:getPosition() return Position(self.pos) end
	function c:getHealth() return self.health end
	function c:getMaxHealth() return self.maxHealth or 1000 end
	function c:isPlayer() return self.player == true end
	function c:getPlayer() return self.player and self or nil end
	world[c.id] = c
	return c
end
function Position(x, y, z)
	if type(x) == "table" then return {x = x.x, y = x.y, z = x.z} end
	return {x = x, y = y, z = z}
end
function Creature(id) return world[id] end

local function player(props)
	local p = creature(100, 100, {player = true, monster = false, level = 300, ml = 100, chi = 0})
	for k, v in pairs(props or {}) do p[k] = v end
	function p:getLevel() return self.level end
	function p:getMagicLevel() return self.ml end
	function p:getEffectiveSkillLevel() return 110 end
	return p
end

local shareMock = 1 -- the magic level share of a weapon spell (ChaosSpell.weaponShare, O468) the mock hands out
local casterMock = 1 -- the caster's weapon growth (ChaosSpell.casterShare, O472) the mock hands out
ChaosSpell = {
	weaponShare = function() return shareMock end,
	casterShare = function() return casterMock end,
	cancel = function(pl, msg) cancels[#cancels + 1] = msg; return false end,
	targetOf = function(v) return v and v.target end,
	canAttack = function(c, t) return t ~= c and t.health > 0 and not t.safe end,
	isEnemy = function(c, t) return t ~= c and t.monster == true and not t.summon end,
	spectators = function(pos, r)
		local out = {}
		for _, c in pairs(world) do
			if math.abs(c.pos.x - pos.x) <= r and math.abs(c.pos.y - pos.y) <= r then out[#out + 1] = c end
		end
		table.sort(out, function(a, b) return a.id < b.id end)
		return out
	end,
	meleeSkillLevel = function() return 110 end,
	meleeAttack = function() return 55 end,
	distanceAttack = function() return 60 end,
	bladePower = function() return 6050 end,
	shurikenPower = function() return 5000 end,
	fx = function(pos, name) calls[#calls + 1] = {kind = "fx", name = name} end,
	vfx = function(pos, name) calls[#calls + 1] = {kind = "vfx", name = name}; return true end,
	vfxDir = function() return false end,
	-- O523: the plain energy / ice hit of a single-target spell is a pack blast (the real one is in _common.lua)
	plainHit = function(pos, effect) calls[#calls + 1] = {kind = "plain", effect = effect}; return effect end,
	vshoot = function(a, b, name) calls[#calls + 1] = {kind = "shot", name = name} end,
	pshoot = function(a, b, pname, vname, name) calls[#calls + 1] = {kind = "shot", name = pname} end,
	pulse = function(casterId, count, interval, fn)
		for step = 1, count do
			local caster = Creature(casterId)
			if not caster or fn(caster, step) == false then return end
		end
	end,
	-- O474: the one engine of a scripted dot (the real one is tested in spell_paths_test.lua): the options it was given are
	-- kept, the ticks run at once, a dead host ends the chain (no neighbour in these scenes)
	dotChain = function(o)
		chains[#chains + 1] = o
		for step = 1, o.ticks do
			local caster, host = Creature(o.casterId), Creature(o.targetId)
			if not caster or not host or host.health <= 0 then return end
			o.deal(caster, host, step)
		end
	end,
	weaponStrike = function(caster, target, lo, hi, effect, origin)
		calls[#calls + 1] = {kind = "weapon", target = target, lo = lo, hi = hi, origin = origin}
		return true
	end
}
function doTargetCombat(caster, target, ctype, lo, hi, effect, origin)
	calls[#calls + 1] = {kind = "spell", target = target, ctype = ctype, lo = -lo, hi = -hi, origin = origin}
	return true
end
TemplarSpell = {
	power = function() return 6050 end,
	values = function(pl, a, b, c, d, e, f)
		local l = pl:getLevel() / 5
		return l + 6050 * a + pl.ml * c + e, l + 6050 * b + pl.ml * d + f
	end,
	holyStrike = function(pl, t, lo, hi) calls[#calls + 1] = {kind = "holy", target = t, lo = lo, hi = hi}; return true end
}
ChaosNecro = {
	values = function(pl, f)
		local l = pl:getLevel() / 5
		return math.floor((l + pl.ml * f.mlMin + f.baseMin) * f.scale), math.floor((l + pl.ml * f.mlMax + f.baseMax) * f.scale)
	end,
	damage = function(pl, t, ctype, lo, hi) calls[#calls + 1] = {kind = "necro", target = t, lo = lo, hi = hi}; return 50 end
}
NecroSpell = {
	dot = function(casterId, targetId, key, ticks, tickMs, lo, hi, ctype, effect, radius, firstMs)
		calls[#calls + 1] = {kind = "necrodot", target = Creature(targetId), ticks = ticks, lo = lo, hi = hi, tickMs = tickMs,
			radius = radius, firstMs = firstMs}
		return true
	end
}
ChaosMonk = {
	strikeValues = function(level, power, f, scale)
		local l = level / 5
		return (l + power * f[1] + f[2]) * scale, (l + power * f[3] + f[4]) * scale
	end,
	finisherScale = function(chi) return 0.3 + 0.14 * chi end,
	addChi = function(pl, amount) pl.chi = math.min(5, pl.chi + amount); chiLog[#chiLog + 1] = amount end
}
MonkSpell = {
	power = function() return 5225 end,
	finisher = function(pl)
		if pl.chi < 1 then return nil end
		local spent = pl.chi
		pl.chi = 0
		return spent
	end
}

dofile = function(path)
	if path:find("^data/spells/scripts/chaos/") then return end -- the spell helpers: mocked above
	return realDofile(path)
end
realDofile("data/spells/chaos/_attackkit.lua")
local A = AttackKit -- dofile stays mocked: the cast loads the school helpers on demand

local function calc(key, pl)
	local s = cfg.spells[key]
	return K.range(s, pl.level, pl.ml, ({melee = 6050, distance = 6600, magic = 0, blade = 6050, shuriken = 5000,
		monk = 5225, templar = 6050})[s.power])
end
local function hits(kind)
	local out = {}
	for _, c in ipairs(calls) do if c.kind == (kind or "spell") then out[#out + 1] = c end end
	return out
end

-- 418 is single-target for the whole line. Exercise its real spec and extras with a mocked holy hit.
do
	realDofile("data/scripts/chaos/new_spells_templar_config.lua")
	realDofile("data/spells/chaos/templar/_newspells.lua")
	reset()
	local p, t = player(), creature(103, 100)
	creature(102, 100)
	local heal, oldHeal = 0, ChaosSpell.healTarget
	ChaosSpell.healTarget = function(_, who, lo) if who == p then heal = lo end end
	ok(A.cast("gleamingstrike", p, {target = t}), "418 casts at range three")
	local h = hits("holy")
	ok(#h == 1 and h[1].target == t and h[1].lo > 0 and h[1].hi >= h[1].lo, "418 one positive holy hit on selected target")
	ok(heal > 0, "418 self heal after the strike")
	ChaosSpell.healTarget = oldHeal
end

-- a magic single target (Phantom Needles): ORIGIN_SPELL, the energy type, values from level and magic level
do
	reset()
	local p = player()
	local t = creature(103, 100)
	ok(A.cast("phantomneedles", p, {target = t}), "Phantom Needles casts")
	local h = hits()
	eq(#h, 1, "one hit")
	eq(h[1].target, t, "on the target")
	eq(h[1].origin, ORIGIN_SPELL, "a spell hit (the class factor applies)")
	eq(h[1].ctype, COMBAT_ENERGYDAMAGE, "energy damage")
	local lo, hi = calc("phantomneedles", p)
	eq(h[1].lo, math.floor(lo), "min of the hit")
	eq(h[1].hi, math.floor(hi), "max of the hit")
	eq(#hits("shot"), 1, "a missile flies")
end

-- a melee spell needs the target next to the caster (Gutting Slash is a weapon strike of the Thief line)
do
	reset()
	local p = player()
	local far = creature(103, 100)
	eq(A.cast("guttingslash", p, {target = far}), false, "too far")
	eq(cancels[#cancels], RETURNVALUE_TOOFARAWAY, "the cancel message")
	eq(#calls, 0, "nothing was hit")
	local near1 = creature(101, 101)
	ok(A.cast("guttingslash", p, {target = near1}), "next to the caster it casts")
	local w = hits("weapon")
	eq(#w, 1, "one weapon strike")
	eq(w[1].origin, ORIGIN_MELEE, "a melee weapon hit (stealth ambush, Poison Blades)")
	eq(#hits("shot"), 0, "a melee spell throws nothing")
	-- no target, own summon or safe player
	eq(A.cast("guttingslash", p, {}), false, "no target")
	local safe = creature(101, 100, {safe = true})
	eq(A.cast("guttingslash", p, {target = safe}), false, "a target that may not be attacked")
	eq(cancels[#cancels], RETURNVALUE_YOUMAYNOTATTACKTHISPLAYER, "the PvP message")
end

-- a circle at the target (Arrowstorm, radius 2) hits the monsters in it, never the caster's summon or a far one
do
	reset()
	local p = player()
	local t = creature(105, 100)
	local a = creature(106, 101)
	local b = creature(104, 99)
	local out = creature(108, 100)
	local pet = creature(105, 101, {summon = true})
	local corner = creature(107, 102) -- the cut corner of a radius 2 circle
	ok(A.cast("arrowstorm", p, {target = t}), "Arrowstorm casts")
	local seen = {}
	for _, h in ipairs(hits("weapon")) do seen[h.target.id] = true end
	for _, h in ipairs(hits()) do seen[h.target.id] = true end
	ok(seen[t.id] and seen[a.id] and seen[b.id], "the target and its neighbours are hit")
	ok(not seen[out.id], "a far monster is not")
	ok(not seen[pet.id], "a summon is not")
	ok(not seen[corner.id], "the corner of the circle is not")
	eq(#hits(), 3, "three hits")
end

-- a burst around the caster (Mirror Shards, radius 1) leaves the caster alone
do
	reset()
	local p = player()
	local a = creature(101, 100)
	local b = creature(99, 99)
	local out = creature(102, 100)
	ok(A.cast("mirrorshards", p, {}), "Mirror Shards casts without a target")
	local seen = {}
	for _, h in ipairs(hits()) do seen[h.target.id] = true end
	ok(seen[a.id] and seen[b.id], "the neighbours are hit")
	ok(not seen[out.id] and not seen[p.id], "not the far monster, not the caster")
end

-- a line (Rift Cleaver, 3 tiles) goes from the caster toward the target
do
	reset()
	local p = player()
	local t = creature(102, 100)
	local inLine = creature(103, 100)
	local beyond = creature(104, 100)
	local side = creature(103, 101)
	ok(A.cast("riftcleaver", p, {target = t}), "Rift Cleaver casts")
	local seen = {}
	for _, h in ipairs(hits()) do seen[h.target.id] = true end
	ok(seen[t.id] and seen[inLine.id], "the line hits the tiles in it")
	ok(not seen[beyond.id] and not seen[side.id], "not past its length or beside it")
end

-- a wave (Wraithwind, necro) goes through the Necromancer's own damage
do
	reset()
	local p = player()
	local t = creature(100, 98)
	local row2 = creature(100, 97)
	local wide = creature(101, 97)
	ok(A.cast("wraithwind", p, {target = t}), "Wraithwind casts")
	local h = hits("necro")
	ok(#h >= 2, "dealt as the caster through ChaosNecro.damage")
	eq(#hits(), 0, "not as a raw spell hit")
end

-- a damage over time (Gorehook, 5 ticks) hits once per tick; a dead host with no neighbour stops it (O474: with one the rest
-- moves on, tests/spell_paths_test.lua). The first tick is at once, the gap 400 ms, the jump radius 3 (dot_config.lua kit)
do
	reset()
	local p = player()
	local t = creature(101, 100)
	ok(A.cast("gorehook", p, {target = t}), "Gorehook casts")
	eq(#hits(), 5, "five ticks")
	eq(#chains, 1, "one chain on the shared engine")
	eq(chains[1].firstMs, 0, "the first tick at once")
	eq(chains[1].tickMs, ChaosDotConfig.kit.tickMs, "a tick every 400 ms")
	eq(chains[1].jumpRadius, ChaosDotConfig.jump.radius, "the rest moves on within 3 squares")
	eq(chains[1].registry, A.dots, "the kit's own registry: a recast replaces")
	-- against a player: the old gap, the old size, no jump (dot_config.lua pvp)
	reset()
	p = player()
	local foe = creature(101, 100, {player = true, monster = false})
	ok(A.cast("gorehook", p, {target = foe}), "Gorehook casts on a player")
	eq(chains[1].tickMs, 1000, "against a player the old 1 s gap")
	eq(chains[1].jumpRadius, 0, "and no jump")
	reset()
	p = player()
	t = creature(101, 100)
	ok(A.cast("martyrspyre", p, {target = t}), "Martyr's Pyre casts")
	eq(#hits("holy"), 5, "its five ticks are Templar holy strikes")
	reset()
	p = player()
	t = creature(101, 100)
	local oldHit = A.hit
	local ticks = 0
	A.hit = function(...) ticks = ticks + 1; if ticks == 2 then t.health = 0 end; return oldHit(...) end
	A.cast("gorehook", p, {target = t})
	A.hit = oldHit
	eq(ticks, 2, "the dot stops when the host dies")
	-- the necro line's dot is the line's own (Blightbrand)
	reset()
	p = player()
	t = creature(104, 100)
	ok(A.cast("blightbrand", p, {target = t}), "Blightbrand casts")
	local d = hits("necrodot")
	eq(#d, 1, "one dot")
	eq(d[1].ticks, 6, "six ticks")
	eq(d[1].tickMs, ChaosDotConfig.kit.tickMs, "a tick every 400 ms")
	eq(d[1].firstMs, 0, "the first at once")
	eq(d[1].radius, ChaosDotConfig.jump.radius, "the rest moves on within 3 squares")
	-- against a player: the old gap, first tick, size (x 1 / 1.25) and no jump
	reset()
	p = player()
	local foe = creature(104, 100, {player = true, monster = false})
	ok(A.cast("blightbrand", p, {target = foe}), "Blightbrand casts on a player")
	local pd = hits("necrodot")
	eq(pd[1].tickMs, 1000, "against a player the old gap")
	eq(pd[1].firstMs, 1000, "and the old first tick (a gap after the cast, the Necromancer line's)")
	eq(pd[1].radius, 0, "no jump")
	reset()
	p = player()
	t = creature(104, 100)
	A.cast("blightbrand", p, {target = t})
	local nd = hits("necrodot")[1]
	near(pd[1].lo, nd.lo / 1.25, 0.001, "and the size before the scale of 1.25")
end

-- the Templar line's strikes go through its holy strike
do
	reset()
	local p = player()
	local t = creature(101, 100)
	ok(A.cast("hallowedcut", p, {target = t}), "Hallowed Cut casts")
	local h = hits("holy")
	eq(#h, 1, "one holy strike")
	local s = cfg.spells.hallowedcut
	local lo = 60 + 6050 * s.pMin + 100 * s.mMin + s.bMin
	near(h[1].lo, lo * (s.scale or 1), 0.001, "Templar min")
end

-- the Monk line: a builder gives chi, a finisher spends it and needs some
do
	reset()
	local p = player()
	local t = creature(101, 100)
	ok(A.cast("hollowknuckle", p, {target = t}), "Hollow Knuckle casts")
	eq(p.chi, 1, "a builder gives its chi")
	eq(#hits(), 1, "and strikes")
	p.chi = 0
	reset()
	p = player()
	t = creature(101, 100)
	eq(A.cast("skysplitter", p, {target = t}), false, "a finisher without chi does nothing")
	eq(#hits(), 0, "no hit without chi")
	p.chi = 5
	ok(A.cast("skysplitter", p, {target = t}), "with 5 chi it casts")
	eq(p.chi, 0, "and spends all of it")
	local s = cfg.spells.skysplitter
	local h = hits()
	eq(#h, 1, "one strike")
	local base = 60 + 5225 * s.pMin + s.bMin
	near(h[1].lo, base * (s.scale or 1) * (0.3 + 0.14 * 5), 0.001, "a 5-chi finisher")
	-- the area builder
	reset()
	p = player()
	local a = creature(101, 101)
	ok(A.cast("quakingstomp", p, {}), "Quaking Stomp casts")
	eq(p.chi, cfg.spells.quakingstomp.chi, "the area builder gives chi too")
	eq(#hits(), 1, "hits the neighbour")
end

-- the level 1200 ultimates (line spell quests, quest = 3)
do
	-- Death Between Heartbeats: a critical hit on a target above half health, none at half or below
	local s = cfg.spells.deathbetweenheartbeats
	reset()
	local p = player()
	local t = creature(101, 100)
	ok(A.cast("deathbetweenheartbeats", p, {target = t}), "Death Between Heartbeats casts")
	local w = hits("weapon")
	eq(#w, 1, "one blade strike")
	local lo = K.range(s, p.level, p.ml, 6050)
	near(w[1].lo, lo * s.critAbove.mult, 0.001, "a target at full health takes the critical hit")
	reset()
	p = player()
	t = creature(101, 100, {maxHealth = 1000, health = 500})
	ok(A.cast("deathbetweenheartbeats", p, {target = t}), "casts on a target at half health")
	near(hits("weapon")[1].lo, lo, 0.001, "no critical hit at 50% health or below")
	reset()
	p = player()
	t = creature(101, 100, {maxHealth = 1000, health = 501})
	A.cast("deathbetweenheartbeats", p, {target = t})
	near(hits("weapon")[1].lo, lo * s.critAbove.mult, 0.001, "51% health is above the line")

	-- Hammer of Ember Dawn: the target takes `main` x the hit, the others within 2 sqm one hit
	local h = cfg.spells.hammerofemberdawn
	reset()
	p = player()
	t = creature(103, 100)
	local near1 = creature(104, 101)
	local far = creature(106, 100)
	ok(A.cast("hammerofemberdawn", p, {target = t}), "Hammer of Ember Dawn casts")
	local strikes = hits("holy")
	eq(#strikes, 2, "the target and its neighbour")
	local byTarget = {}
	for _, x in ipairs(strikes) do byTarget[x.target.id] = x end
	ok(byTarget[t.id] and byTarget[near1.id] and not byTarget[far.id], "a far monster is not hit")
	near(byTarget[t.id].lo, byTarget[near1.id].lo * h.main, 0.001, "the target takes the heavy hit")

	-- Heaven's Ninth Gate: a finisher, the hit grows with the chi spent
	local g = cfg.spells.heavensninthgate
	local function gate(chi)
		reset()
		local pl = player()
		pl.chi = chi
		local tg = creature(101, 100)
		local cast = A.cast("heavensninthgate", pl, {target = tg})
		return cast, hits()[1], pl
	end
	local cast0 = gate(0)
	eq(cast0, false, "no chi, no cast")
	local c2, h2 = gate(2)
	local c5, h5, p5 = gate(5)
	ok(c2 and c5, "casts with chi")
	eq(p5.chi, 0, "spends all of it")
	near(h5.lo / h2.lo, (0.3 + 0.14 * 5) / (0.3 + 0.14 * 2), 0.001, "5 chi hits harder than 2 chi in proportion")

	-- Dawnbreaker Shot: a line that pierces every enemy in it
	reset()
	p = player()
	t = creature(102, 100)
	local a = creature(105, 100)
	local b = creature(108, 100)
	local beyond = creature(109, 100)
	ok(A.cast("dawnbreakershot", p, {target = t}), "Dawnbreaker Shot casts")
	local seen = {}
	for _, x in ipairs(hits()) do seen[x.target.id] = true end
	ok(seen[t.id] and seen[a.id] and seen[b.id], "the arrow hits every enemy in the 8 tiles")
	ok(not seen[beyond.id], "not past the 8th tile")

	-- Judgment of Iron: around the caster, radius 3, needs no target
	reset()
	p = player()
	local inner = creature(103, 101)
	local outer = creature(105, 100)
	ok(A.cast("judgmentofiron", p, {}), "Judgment of Iron casts without a target")
	seen = {}
	for _, x in ipairs(hits()) do seen[x.target.id] = true end
	ok(seen[inner.id] and not seen[outer.id] and not seen[p.id], "radius 3, never the caster")

	-- O523: Eclipse of Ruin plays one crisp blue nova (pair 66, effect 4702), no second effect and no big one
	reset()
	p = player()
	t = creature(103, 100)
	A.cast("eclipseofruin", p, {target = t})
	local names, n = {}, 0
	for _, c in ipairs(calls) do if c.kind == "vfx" then names[c.name] = true; n = n + 1 end end
	ok(names.nova_radiant_blue and n == 1, "Eclipse of Ruin plays one effect, the blue nova")
	ok(cfg.spells.eclipseofruin.vfx2 == nil, "Eclipse of Ruin has no second effect")
	-- the plain hit of a single-target energy spell asks for the pack blast; an area spell does not
	reset()
	p = player()
	t = creature(103, 100)
	A.cast("phantomneedles", p, {target = t})
	local plain = 0
	for _, c in ipairs(calls) do if c.kind == "plain" then plain = plain + 1 end end
	eq(plain, 1, "Phantom Needles (single, energy): the plain hit goes through plainHit")
	reset()
	p = player()
	t = creature(103, 100)
	A.cast("prismaticrupture", p, {target = t})
	plain = 0
	for _, c in ipairs(calls) do if c.kind == "plain" then plain = plain + 1 end end
	eq(plain, 0, "Prismatic Rupture (a circle): one blast per target would bury the screen, no plainHit")
end

-- the class factor of a quest spell (quest_spell_scale_config.lua): one factor per class of the line, 1 for any other spell
do
	dofile("data/scripts/chaos/quest_spell_scale_config.lua")
	local F = ChaosQuestSpellScale
	local quest = {}
	for _, key in ipairs(keys) do
		local s = cfg.spells[key]
		if s.quest then
			quest[s.name] = s
			local row = F[s.name]
			ok(row ~= nil, key .. " has class factors")
			for _, v in ipairs(s.vocations) do
				local f = row and row[v]
				if type(f) == "table" then -- a curve {{level, factor}, ...} (class identity pass 2026-10-28)
					local good = #f >= 2
					for i, pt in ipairs(f) do
						good = good and pt[2] >= 0.1 and pt[2] <= 2 and (i == 1 or pt[1] > f[i - 1][1])
					end
					ok(good, key .. ": a factor curve for " .. v)
				else
					ok(f and f >= 0.1 and f <= 2, key .. ": a factor for " .. v)
				end
			end
			local n = 0
			for _ in pairs(row or {}) do n = n + 1 end
			eq(n, #s.vocations, key .. ": no factor for a class that lacks the spell")
		end
	end
	for name in pairs(F) do ok(quest[name], name .. " in the factor table is a quest spell") end
	-- the cast applies it: a Warrior (Keepfall 0.95) against a Juggernaut (0.89)
	local function keepfall(voc)
		reset()
		local pl = player()
		function pl:getVocation() return {getName = function() return voc end} end
		local tg = creature(103, 100)
		A.cast("keepfall", pl, {target = tg})
		return hits()[1], pl
	end
	local w, pw = keepfall("Warrior")
	local j = keepfall("Juggernaut")
	near(w.lo / j.lo, F["Keepfall"].Warrior / F["Keepfall"].Juggernaut, 0.01, "the hit follows the class factor")
	local lo = calc("keepfall", pw)
	near(w.lo, math.floor(lo * F["Keepfall"].Warrior), 1.5, "the hit is the kit hit times the class factor")
	-- a spell outside the quests ignores the table
	eq(A.classFactor(pw, cfg.spells.gorehook), 1, "other spells: factor 1")
	-- a factor curve: flat below the first point, linear between points, the last point's value above it
	local saved = F["Keepfall"].Warrior
	F["Keepfall"].Warrior = {{500, 0.4}, {1000, 0.9}}
	local function at(level)
		local pl = player({level = level})
		function pl:getVocation() return {getName = function() return "Warrior" end} end
		return A.classFactor(pl, cfg.spells.keepfall)
	end
	near(at(300), 0.4, 0.0001, "a curve: flat below the first point")
	near(at(750), 0.65, 0.0001, "a curve: linear between points")
	near(at(1500), 0.9, 0.0001, "a curve: the last point's value above it")
	F["Keepfall"].Warrior = saved
end

-- O468: a weapon spell of the kit is multiplied by the magic level share (ChaosSpell.weaponShare) once: the melee, distance,
-- monk schools and the "spell" school with a weapon power here; the blade and shuriken schools in ChaosSpell.weaponStrike, which
-- the kit hands the unscaled values; the magic, necro and templar schools read the magic level themselves
do
	local function total(key, share)
		reset()
		shareMock = share
		local p = player()
		p.chi = 5
		local t = creature(101, 100)
		A.cast(key, p, {target = t})
		local sum = 0
		for _, c in ipairs(calls) do
			if c.lo then sum = sum + math.abs(c.lo) + math.abs(c.hi or 0) end
		end
		shareMock = 1
		return sum
	end
	for _, key in ipairs({"riftcleaver", "sunspear", "hollowknuckle", "smokebomb", "gorehook"}) do
		local a, b = total(key, 1), total(key, 1.25)
		ok(a > 0, key .. " deals damage")
		near(b / a, 1.25, 0.002, key .. " takes the weapon share once")
	end
	for _, key in ipairs({"marrowbolt", "hallowedcut", "crescentcut", "razorrain"}) do
		local a, b = total(key, 1), total(key, 1.25)
		ok(a > 0, key .. " deals damage")
		near(b / a, 1, 0.0001, key .. " is not scaled by the kit (a caster or hybrid school, or the weapon strike does it)")
	end
end

-- O472: a caster spell of the kit (the magic school) takes the caster's weapon growth (ChaosSpell.casterShare) once and not the weapon
-- share; no other school takes it (the necro school inside ChaosNecro.values, the weapon schools have the attack, the templar school
-- reads the weapon)
do
	local function total(key, share, caster)
		reset()
		shareMock, casterMock = share, caster
		local p = player()
		p.chi = 5
		local t = creature(101, 100)
		A.cast(key, p, {target = t})
		local sum = 0
		for _, c in ipairs(calls) do
			if c.lo then sum = sum + math.abs(c.lo) + math.abs(c.hi or 0) end
		end
		shareMock, casterMock = 1, 1
		return sum
	end
	for _, key in ipairs({"phantomneedles"}) do
		local a, b = total(key, 1, 1), total(key, 1, 1.4)
		ok(a > 0, key .. " deals damage")
		near(b / a, 1.4, 0.002, key .. " takes the caster growth once")
		near(total(key, 1.25, 1) / a, 1, 0.0001, key .. " takes no weapon share")
	end
	for _, key in ipairs({"riftcleaver", "sunspear", "hallowedcut", "marrowbolt", "razorrain", "hollowknuckle"}) do
		local a, b = total(key, 1, 1), total(key, 1, 1.4)
		near(b / a, 1, 0.0001, key .. " takes no caster growth")
	end
end

-- every kit spell casts cleanly against a crowd, on a mocked engine
-- C4: Smoke Bomb's tileFx: the caster's class effect on every tile of the 3x3 cloud (the Ninja's ninja_smoke through
-- ChaosSpell.classFx, data/lib/chaos_class_fx.lua), nothing for a class without the swap, the skin wins
do
	local tiles = {}
	local oldVfx = Vfx
	Vfx = function(pos, name) tiles[#tiles + 1] = {x = pos.x, y = pos.y, name = name}; return true end
	ChaosSpell.classFx = function(name) return name == "smoke_tile" and "ninja_smoke" or nil end
	reset()
	local p = player()
	creature(101, 100)
	ok(A.cast("smokebomb", p, {}), "Smoke Bomb casts")
	eq(#tiles, 9, "the Ninja's smoke on each of the 9 tiles")
	local seen = {}
	for _, t in ipairs(tiles) do
		ok(t.name == "ninja_smoke", "the class effect")
		seen[t.x .. ":" .. t.y] = true
	end
	ok(seen["100:100"] and seen["99:99"] and seen["101:101"], "round the caster, its own tile too")
	ChaosSpell.skinned = function(kind, name) return kind == "fx" and name == "shadow_smoke" and "skin_smoke" or nil end
	tiles = {}
	reset()
	A.cast("smokebomb", player(), {})
	eq(#tiles, 0, "a cosmetic skin of the spell: no class tiles")
	ChaosSpell.skinned = nil
	ChaosSpell.classFx = function() return nil end
	tiles = {}
	reset()
	A.cast("smokebomb", player(), {})
	eq(#tiles, 0, "no class swap: no tiles")
	tiles = {}
	reset()
	A.cast("mirrorshards", player(), {})
	eq(#tiles, 0, "a spell without tileFx sends none")
	ChaosSpell.classFx = nil
	Vfx = oldVfx
end

for _, key in ipairs(keys) do
	reset()
	local p = player()
	p.chi = 5
	local t = creature(101, 100)
	for dx = -2, 6 do for dy = -2, 2 do if not (dx == 0 and dy == 0) and not (dx == 1 and dy == 0) then creature(100 + dx, 100 + dy) end end end
	local good, err = pcall(A.cast, key, p, {target = t})
	ok(good, key .. " casts without an error: " .. tostring(err))
	ok(#calls > 0, key .. " does something")
end

if fails > 0 then
	error("attack_kit_test: " .. fails .. " of " .. checks .. " checks failed")
end
print("attack_kit_test: " .. checks .. " checks passed")
