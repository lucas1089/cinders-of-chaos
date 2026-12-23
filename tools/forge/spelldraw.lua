-- spelldraw.lua: what the spell editor of the Forge (core/spelldraw_store.py, O1079) asks the server's own rules. Run from server/:
--   lua ../tools/forge/spelldraw.lua names            the effect and projectile names a spell may use, with their ids
--   lua ../tools/forge/spelldraw.lua look SPEC.lua    SPEC.lua returns {spec = .., dist = .., dir = ..}: problems, steps and hits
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
		return v == math.floor(v) and string.format("%d", v) or string.format("%.6g", v)
	elseif type(v) == "string" then
		return text(v)
	end
	return tostring(v)
end

local mode = arg[1]
if mode == "names" then
	-- a data file that sends at load must not stop the list
	Position = Position or function() return {} end
	for _, n in ipairs({"chaos_fx", "chaos_vfx", "chaos_vfx_art", "chaos_pack41_fx_ids", "chaos_pair51_missile_ids", "chaos_pair67_missile_ids",
		"chaos_new_spell_fx_ids", "chaos_new_spell_pack_ids", "chaos_forge_fx_ids"}) do
		pcall(dofile, "data/lib/" .. n .. ".lua")
	end
	local out = {ns = {}, nsm = {}, fo = {}, fom = {}, fx = {}, vfx = {}, shot = {}}
	local function put(list, src)
		for name, v in pairs(src or {}) do
			local id = type(v) == "table" and (v.id or (v.e and v.e.id)) or v
			if type(id) == "number" and type(name) == "string" then
				list[name] = {id, type(v) == "table" and (v.dx or (v.e and v.e.dx)) or 0, type(v) == "table" and (v.dy or (v.e and v.e.dy)) or 0}
			end
		end
	end
	local own, pack = ChaosNewSpellFxIds or {}, ChaosNewSpellPackIds or {}
	put(out.ns, own.effects) put(out.ns, pack.effects) put(out.ns, pack.heads)
	put(out.nsm, own.missiles) put(out.nsm, pack.missiles)
	put(out.fo, ChaosForgeFxIds and ChaosForgeFxIds.effects) put(out.fom, ChaosForgeFxIds and ChaosForgeFxIds.missiles)
	put(out.fx, ChaosFx) put(out.vfx, ChaosVfx) put(out.shot, ChaosVfxMissile) put(out.shot, ChaosFxMissile)
	print(json(out))
	return
end

dofile("data/scripts/chaos/attack_kit_core.lua")
dofile("data/scripts/chaos/spell_shapes_core.lua")
local K, S = ChaosAttackKitCore, ChaosSpellShapes
local given = assert(loadfile(arg[2]))()
local spec = given.spec
local out = {problems = {}}
if S.SHAPES[spec.shape] then
	out.problems = S.validate(spec, "forma")
elseif not K.SHAPES[spec.shape] then
	out.problems = {"shape " .. tostring(spec.shape)}
else
	-- the kit's own rules, with the fields a new spell keeps elsewhere filled in
	local one = {}
	for k, v in pairs(spec) do one[k] = v end
	one.id, one.words, one.name, one.vocations, one.level, one.mana = 1, "w", "n", {"v"}, 1, 1
	one.school, one.power = one.school or "magic", one.power or "magic"
	for _, k in ipairs({"pMin", "pMax", "mMin", "mMax", "bMin", "bMax"}) do one[k] = one[k] or 0 end
	-- three new spells hold a min base above the max one on purpose (the levels make up for it): only the kit forbids it
	if given.new and one.bMin > one.bMax then one.bMin = one.bMax end
	out.problems = K.validate({spells = {forma = one}})
end
if #out.problems == 0 then
	local o, t = {x = 0, y = 0, z = 7}, {x = given.dist, y = 0, z = 7}
	local dir = given.dir or 1
	if dir == 0 then t = {x = 0, y = -given.dist, z = 7} elseif dir == 2 then t = {x = 0, y = given.dist, z = 7} elseif dir == 3 then t = {x = -given.dist, y = 0, z = 7} end
	local steps
	local selfish = spec.at == "self" or spec.shape == "around" or spec.shape == "dash"
	if spec.shape == "chain" then
		steps = {}
	elseif S.SHAPES[spec.shape] then
		local n = 0
		steps = S.timeline(spec, {origin = o, target = spec.at ~= "self" and t or nil, dir = dir, rng = function(k) n = n * 7 + 3; n = n % 1009; return n % k + 1 end})
	else
		local at = spec.shape == "circle" and t or (spec.shape == "single" or spec.shape == "dot") and t or o
		steps = {{atMs = 0, tiles = K.tiles(spec, at, dir, spec.shape == "around"), mult = 1}}
		if spec.shape == "dot" then
			for i = 2, spec.ticks do steps[i] = {atMs = (i - 1) * spec.tickMs, tiles = steps[1].tiles, mult = 1} end
		end
	end
	-- the hits of one cast on one enemy standing still where it takes the most, and on a pack of five: the target and the four beside
	-- it, or five round a caster who is the middle; a rain is counted by its mean
	local sum, most = {}, 0
	for _, s in ipairs(steps) do
		if not s.warn then
			for _, q in ipairs(s.tiles) do
				local k = q[1] .. ":" .. q[2]
				sum[k] = (sum[k] or 0) + s.mult
				if sum[k] > most then most = sum[k] end
			end
		end
	end
	local one, five = S.SHAPES[spec.shape] and S.hitsOnCentre(spec) or (spec.shape == "dot" and spec.ticks or 1), 0
	-- round the caster nobody stands on the centre: the enemy stands where the drawing hits the most
	if one <= 0 or spec.shape == "drawn" and spec.at == "self" then one = most end
	if spec.shape == "chain" then
		local m = 1
		for i = 0, math.min(4, spec.jumps) do five = five + m; m = m * spec.falloff end
	elseif spec.shape == "rain" then
		for _, q in ipairs({{0, 0}, {1, 0}, {-1, 0}, {0, 1}, {0, -1}}) do
			if q[1] * q[1] + q[2] * q[2] <= spec.radius * spec.radius + spec.radius then five = five + one end
		end
	elseif spec.shape == "drawn" and spec.turn then
		-- it is aimed: the pack stands where it takes the most
		for _, s in ipairs(steps) do
			for _, c in ipairs(s.tiles) do
				local n = 0
				for _, q in ipairs({{0, 0}, {1, 0}, {-1, 0}, {0, 1}, {0, -1}}) do n = n + (sum[(c[1] + q[1]) .. ":" .. (c[2] + q[2])] or 0) end
				five = math.max(five, n)
			end
		end
	else
		local pack = selfish and {{1, 0}, {0, 1}, {0, -1}, {1, 1}, {1, -1}} or {{t.x, t.y}, {t.x + 1, t.y}, {t.x - 1, t.y}, {t.x, t.y + 1}, {t.x, t.y - 1}}
		if selfish then
			for _, q in ipairs(pack) do q[1], q[2] = S.turned(q[2], -q[1], dir) end
		end
		for _, q in ipairs(pack) do five = five + (sum[q[1] .. ":" .. q[2]] or 0) end
	end
	out.one, out.five, out.steps = one, one > 0 and math.max(1, math.min(5, five / one)) or 1, steps
end
print(json(out))
