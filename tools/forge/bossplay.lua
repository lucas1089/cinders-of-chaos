-- bossplay.lua: what the boss editor of the Forge (core/bosses_store.py, O1080) asks the server's own rules. Run from server/:
--   lua ../tools/forge/bossplay.lua names           the effect names a hit may use, the stock effects, the damage by level
--   lua ../tools/forge/bossplay.lua fight SPEC.lua  SPEC.lua returns {profile, players, level, seed, tier}: problems, balance and one whole
--                                                   fight, step by step, by boss_mechanics_core.lua (nothing of the fight is copied here)
-- Plain Lua 5.1 / LuaJIT / 5.3; prints one JSON text.

local function text(v)
	return '"' .. tostring(v):gsub('[%c"\\]', function(c) return string.format("\\u%04x", c:byte()) end) .. '"'
end
local function json(v)
	if type(v) == "table" then
		local out = {}
		if #v > 0 or next(v) == nil then
			for i, x in ipairs(v) do out[i] = json(x) end
			return "[" .. table.concat(out, ",") .. "]"
		end
		local keys = {}
		for k in pairs(v) do keys[#keys + 1] = tostring(k) end
		table.sort(keys)
		for i, k in ipairs(keys) do out[i] = text(k) .. ":" .. json(v[k]) end
		return "{" .. table.concat(out, ",") .. "}"
	elseif type(v) == "number" then
		return v == math.floor(v) and math.abs(v) < 1e15 and string.format("%d", v) or string.format("%.6g", v)
	elseif type(v) == "string" then
		return text(v)
	end
	return tostring(v)
end

if arg[1] == "names" then
	Position = Position or function() return {} end
	for _, n in ipairs({"chaos_fx", "chaos_vfx", "chaos_vfx_art", "chaos_pack_fx_ids", "chaos_big_fx_ids"}) do
		pcall(dofile, "data/lib/" .. n .. ".lua")
	end
	local out = {hit = {}, stock = {}, dps = {}}
	for _, src in ipairs({ChaosVfx or {}, {}}) do
		for name, v in pairs(src) do
			local e = type(v) == "table" and (v.id and v or v.e) or (type(v) == "number" and {id = v})
			if type(name) == "string" and e and type(e.id) == "number" then
				out.hit[name] = {e.id, e.dx or 0, e.dy or 0}
			end
		end
	end
	local ok, got = pcall(dofile, "../tools/ci/engine_consts.lua")
	for name, id in pairs(ok and got.ME or {}) do out.stock["CONST_ME_" .. name] = id end
	-- the typical damage on one boss at every 50 levels, for the reference of a new boss
	local D = dofile("data/scripts/chaos/dungeons_difficulty.lua")
	for lv = 50, 2500, 50 do out.dps[#out.dps + 1] = math.floor(D.dps(lv) + 0.5) end
	print(json(out))
	return
end

pcall(dofile, "data/lib/chaos_speed.lua")
dofile("data/scripts/chaos/boss_mechanics_core.lua")
local G = ChaosBossMechCore
local cfg = dofile("data/scripts/chaos/boss_mechanics_config.lua")
local given = assert(loadfile(arg[2]))()
local p = given.profile
p.fair = p.fair or {}
for k, v in pairs(cfg.fair) do if p.fair[k] == nil then p.fair[k] = v end end
local out = {problems = {}, notes = {}, events = {}, line = {}}
local function bad(where, code, a) out.problems[#out.problems + 1] = {where, code, a} end

-- ------------------------------------------------------------------ the rules of tests/boss_mechanics_test.lua
local shapes = {}
for _, k in ipairs(G.SHAPES) do shapes[k] = true end
if not p.label then bad("", "label") end
if p.size ~= 1 and p.size ~= 2 and p.size ~= 4 then bad("", "size") end
local n = #(p.telegraphs or {}) + #(p.adds or {}) + #(p.timed or {}) + (p.debuff and 1 or 0) + (p.softEnrage and 1 or 0)
if n < 2 and not (p.ownTelegraphs and n >= 1) then bad("", "few") end
local keys = {}
local function key(where, t)
	if type(t.key) ~= "string" then bad(where, "key") elseif keys[t.key] then bad(where, "twice", t.key) else keys[t.key] = true end
end
local solo = p.ref and p.ref.solo
for i, t in ipairs(p.telegraphs or {}) do
	local w = "telegraphs/" .. i
	key(w, t)
	if not shapes[t.kind] then bad(w, "shape") end
	if not (t.share and t.share > 0 and t.share <= 0.6) then bad(w, "share") end
	if not (t.label and t.tip) then bad(w, "words") end
end
for i, a in ipairs(p.adds or {}) do
	local w = "adds/" .. i
	if not ({immune = 1, shield = 1, empower = 1, heal = 1})[a.mode] then bad(w, "mode") end
	if not (a.at and a.at > 0 and a.at < 1) then bad(w, "at") end
	if not (a.type and a.name and a.text and a.tip) then bad(w, "words") end
	if solo and p.ref then
		local s = G.addsHealth(a, 1) * G.addsCount(a, 1) / p.ref.dps
		if s > 45 then bad(w, "slowadds", math.floor(s)) end
	end
end
for i, m in ipairs(p.timed or {}) do
	local w = "timed/" .. i
	key(w, m)
	if not ({channel = 1, soak = 1, los = 1})[m.kind] then bad(w, "shape") end
	if not (m.text and m.tip and m.label) then bad(w, "words") elseif not m.text:find("%%s") then bad(w, "boss") end
	if solo and m.kind == "soak" and not m.groupOnly then
		if (m.min or 1) > 1 then bad(w, "sololone") elseif G.soakShare(m, 1) > 0.6 then bad(w, "solosoak") end
	elseif solo and m.kind == "channel" and G.totemHealth(m, 1) / p.ref.dps > 0.6 * (m.channelMs or 8000) / 1000 then
		bad(w, "solototem", math.floor(G.totemHealth(m, 1) / p.ref.dps + 0.5))
	end
end
local before = 1
for i, ph in ipairs(p.phases or {}) do
	if not (ph.at and ph.at > 0 and ph.at < before) then bad("phases/" .. i, "order") else before = ph.at end
end
for _, list in ipairs({"telegraphs", "timed", "adds"}) do
	for i, m in ipairs(p[list] or {}) do
		for _, q in ipairs(m.phases or {}) do
			if q < 1 or q > #(p.phases or {}) + 1 then bad(list .. "/" .. i, "nophase", q) end
		end
	end
end
if #out.problems > 0 then print(json(out)) return end

-- ------------------------------------------------------------------ the kill time
local base = p.ref or {health = 300000, dps = 2180, uptime = 0.8, players = 1}
if not p.ref then out.notes[#out.notes + 1] = "noref" end
local players = math.max(1, given.players or base.players or 1)
local ref = G.refFor(base, players)
if players ~= (base.players or 1) and given.scale ~= false then ref.health = base.health * players / (base.players or 1) end
ref.tier = given.tier or base.tier
local b = G.balance(p, ref)
local own = {}
for k, v in pairs(base) do own[k] = v end
local plan = G.balance(p, own)
local tol = base.weakDps and 0.12 or 0.05
out.balance = {base = b.base, with = b.with, final = b.final, factor = b.hpMult, down = b.downShare, fixed = b.fixed, health = ref.health, dps = ref.dps,
	limit = base.limit, keeps = plan.final <= plan.base * 1.05 and plan.final >= plan.base * (1 - tol), planBase = plan.base, planFinal = plan.final,
	inside = not base.limit or plan.final < base.limit}

-- ------------------------------------------------------------------ one fight
local seed = given.seed or 7
local function rand(a, c)
	if not c then a, c = 1, a end
	seed = (seed * 16807) % 2147483647
	return a + seed % (c - a + 1)
end
local boss = {x = 0, y = 0, z = 7}
local radius = p.radius or 8
local grid = G.boxGrid(boss, radius, function() return true end)
local size = p.size or 1
local body = G.bodySet(boss, size)
local straight, diag = G.stepCosts(p.fair)
local spots = {{0, 2}, {2, 1}, {-3, 1}, {2, -3}, {-3, -3}, {4, 2}, {-5, 0}, {0, 5}, {4, -4}, {-5, 4}}
local who = {}
for i = 1, players do
	local s = spots[(i - 1) % #spots + 1]
	who[i] = {x = s[1], y = s[2] + (i > #spots and 1 or 0), z = 7, home = s}
end
local st = G.newFight(p, {now = 0, solo = solo and players == 1, players = players, tier = ref.tier})
if p.ownTelegraphs then st.p = setmetatable({telegraphs = {}}, {__index = p}) end
st.rand = rand
G.presence(st, 0, players, 15000)
local maxHealth, hp = ref.health * b.hpMult, ref.health * b.hpMult
local step = cfg.tickMs or 250
local own1 = ref.dps * (ref.uptime or 0.75) / 1000 * step
local heal = (ref.heal or 0) / 1000 * step
local adds, channel, walkUntil, healAt = nil, nil, 0, 0
local stop = math.min((base.limit or 1800) * 1000, 3600000)
local function pack(list)
	local o = {}
	for i, t in ipairs(list) do o[i] = {t.x, t.y} end
	return o
end
local function put(e) if #out.events < 700 then out.events[#out.events + 1] = e end return e end
local taken, now, landing = 0, 0, {}
while now <= stop and hp > 0 do
	local live = 0
	if adds then for _, h in ipairs(adds.hp) do if h > 0 then live = live + 1 end end end
	for _, a in ipairs(G.update(st, now, hp / maxHealth, live)) do
		if a.kind == "warn" then
			put({t = now, kind = "warn", text = a.text})
		elseif a.kind == "phase" then
			put({t = now, kind = "phase", n = a.phase, element = a.spec.element})
		elseif a.kind == "softEnrage" then
			put({t = now, kind = "enrage"})
		elseif a.kind == "adds" then
			adds = {hp = {}, row = a.phase, spec = a.spec}
			for i = 1, G.addsCount(a.spec, players) do adds.hp[i] = G.addsHealth(a.spec, players) end
			adds.ev = put({t = now, kind = "adds", i = a.phase, count = #adds.hp, health = adds.hp[1], mode = a.spec.mode})
			live = #adds.hp
		elseif a.kind == "telegraph" then
			local target = who[rand(1, players)]
			local tel = G.planTelegraph(st, a.spec, {grid = grid, boss = boss, size = size, target = target, players = who, rand = rand}, now, a.warnMs)
			local index
			for i, t in ipairs(p.telegraphs) do if t == a.spec then index = i end end
			local budget, out1, got = G.budget(tel.warnMs - (tel.lockAt - now), p.fair), 0, 0
			local e = put({t = now, kind = "telegraph", i = index, warn = a.warnMs, tiles = pack(tel.tiles), share = tel.share, pulses = tel.pulses, from = {}, to = {}})
			if tel.passes then -- shots that walk: the tiles they cover at each step
				e.steps, e.travel, e.stepMs = {}, tel.info.travel, ChaosShotCore.stepMs(a.spec.stepMs)
				for _, lane in ipairs(tel.info.lanes) do
					for s, at in ipairs((ChaosShotCore.path(lane, function(x, y) return grid.set[G.key(x, y)] ~= nil end))) do
						e.steps[s] = e.steps[s] or {}
						for _, t in ipairs(at.bar) do e.steps[s][#e.steps[s] + 1] = {t.x, t.y} end
					end
				end
			end
			for i, w in ipairs(who) do
				e.from[i] = {w.x, w.y}
				if tel.set[G.key(w.x, w.y)] then
					got = got + 1
					local safe = G.safeSpot(grid, setmetatable({}, {__index = function(_, k) return tel.set[k] or body[k] end}), w, budget, straight, diag)
					if safe then out1 = out1 + 1 w.x, w.y = safe.x, safe.y else taken = taken + 1 end
				end
				e.to[i] = {w.x, w.y}
			end
			e.marked, e.escaped = got, out1
			landing[#landing + 1] = now + a.warnMs + (tel.info.travel or 0) + 700
			walkUntil = got > 0 and now + 1200 or walkUntil
		elseif a.kind == "channel" then
			channel = {hp = G.totemHealth(a.spec, players), endAt = now + a.warnMs}
			channel.ev = put({t = now, kind = "channel", i = a.spec._i, warn = a.warnMs, health = channel.hp, share = a.spec.share})
		elseif a.kind == "soak" then
			local c = {x = rand(1, 2) == 1 and rand(3, 5) or -rand(3, 5), y = rand(-3, 3), z = 7}
			local tiles = G.shape({kind = "circle", radius = a.spec.radius or 2, at = "target"}, {grid = grid, target = c})
			local inside = (a.spec.min or 1) <= players and math.min(players, #tiles) or 0
			put({t = now, kind = "soak", i = a.spec._i, warn = a.warnMs, tiles = pack(tiles), at = {c.x, c.y}, inside = inside, share = (G.soakShare(a.spec, players))})
			walkUntil = now + 1500
		elseif a.kind == "los" then
			local stones = G.pillarSpots(grid, boss, a.spec.pillars)
			local e = put({t = now, kind = "los", i = a.spec._i, warn = a.warnMs, pillars = pack(stones), share = a.spec.share})
			local tiles = G.blastTiles(grid, boss, G.tileSet(stones))
			e.tiles = pack(tiles)
			walkUntil = now + a.warnMs
		end
	end
	for i = #landing, 1, -1 do
		if landing[i] <= now then
			table.remove(landing, i)
			if #landing == 0 then for _, w in ipairs(who) do w.x, w.y = w.home[1], w.home[2] end end
		end
	end
	-- the typical group: the totem first, then the adds, then the boss
	local hit = own1
	if channel then
		if now < walkUntil then hit = 0 end
		channel.hp = channel.hp - hit
		hit = 0
		if channel.hp <= 0 then
			channel.ev.stopped = now
			channel = nil
		elseif now >= channel.endAt then
			channel.ev.stopped = false
			channel = nil
		end
	elseif live > 0 then
		for i, h in ipairs(adds.hp) do
			if h > 0 then
				adds.hp[i] = h - own1
				break
			end
		end
		hit = hit * (adds.spec.mode == "immune" and 0 or 1) * (1 - (adds.spec.cost or 0.5)) * G.damageTakenMult(st, live)
		live = 0
		for _, h in ipairs(adds.hp) do if h > 0 then live = live + 1 end end
		if live == 0 then adds.ev.done = now + step end
		if now >= healAt then
			hp = math.min(maxHealth, hp + G.addsHeal(st, live, maxHealth))
			healAt = now + 5000
		end
	elseif now < walkUntil then
		hit = 0
	end
	hp = math.min(maxHealth, hp - hit + heal)
	if now % 1000 == 0 then out.line[#out.line + 1] = {now, math.max(0, hp / maxHealth), G.damageDealtMult(st, now, live)} end
	now = now + step
end
out.ended, out.killed, out.taken = now, hp <= 0, taken
out.radius, out.size, out.players, out.maxHealth = radius, size, players, maxHealth
out.homes = pack(who)
for i, w in ipairs(who) do out.homes[i] = {w.home[1], w.home[2]} end
print(json(out))
