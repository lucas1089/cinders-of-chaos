-- melee_slash_core.lua: the rules of the melee slashes (O878; numbers and sets: melee_slash_config.lua, engine glue:
-- melee_slash.lua, effects: data/lib/chaos_slash_fx.lua; tests: tests/melee_slash_test.lua). Pure Lua, no engine call.
-- Lua 5.1 / LuaJIT and 5.3 compatible.

ChaosMeleeSlashCore = ChaosMeleeSlashCore or {}
local C = ChaosMeleeSlashCore

if not C.config then
	C.config = dofile("data/scripts/chaos/melee_slash_config.lua")
end

-- the heading from the attacker to the target, n e s w: the larger of the two axes (east / west on a tie), east when both
-- stand on one tile
function C.heading(ax, ay, tx, ty)
	local dx, dy = (tx or 0) - (ax or 0), (ty or 0) - (ay or 0)
	if dx == 0 and dy == 0 then
		return "e"
	end
	if math.abs(dx) >= math.abs(dy) then
		return dx > 0 and "e" or "w"
	end
	return dy > 0 and "s" or "n"
end

-- the element the slash shows: the element part of the hit (a weapon element, a rarity element), else a non-physical
-- primary, else physical. Names: physical fire ice energy earth death holy (nil for anything else)
function C.element(primary, secondary)
	if secondary and secondary ~= "physical" then
		return secondary
	end
	return primary
end

-- the base name (no heading) for a hit, and the reason; nil and the reason when no slash goes out.
-- ctx: family ("sword", "axe", "club", "fist"), element (a name of C.element), vocId, crit (true on a critical hit),
-- daze (true when the hit dazed), turn (a counter for the set rotation, 0..)
function C.pick(cfg, ctx)
	cfg = cfg or C.config
	if not cfg.enabled then
		return nil, "off"
	end
	local el = ctx.element or "physical"
	if cfg.keep and cfg.keep[el] then
		return nil, "keep"
	end
	local function from(set)
		if type(set) == "string" then
			return set
		end
		if type(set) ~= "table" or #set == 0 then
			return nil
		end
		return set[((ctx.turn or 0) % #set) + 1]
	end
	if ctx.crit and cfg.crit and cfg.crit[el] then
		return cfg.crit[el], "crit"
	end
	if ctx.daze and ctx.family == "club" and cfg.daze then
		return cfg.daze, "daze"
	end
	if el ~= "physical" then
		local name = from(cfg.elements and cfg.elements[el])
		if name then
			return name, "element"
		end
		return nil, "no set"
	end
	local line = cfg.lines and ctx.vocId and cfg.lines[ctx.vocId]
	if line then
		if ctx.crit and cfg.crit and cfg.crit[line] then
			return cfg.crit[line], "crit"
		end
		local name = from(cfg.elements and cfg.elements[line])
		if name then
			return name, "line"
		end
	end
	local name = from(cfg.physical and cfg.physical[ctx.family or ""])
	if name then
		return name, "family"
	end
	return nil, "no set"
end

-- does a melee hit of this element get a slash (so the element sprite of before is not needed)
function C.covers(cfg, element)
	cfg = cfg or C.config
	if not cfg.enabled or not cfg.replaceImbue or not element or element == "physical" then
		return false
	end
	if cfg.keep and cfg.keep[element] then
		return false
	end
	local set = cfg.elements and cfg.elements[element]
	return type(set) == "table" and #set > 0
end

-- the rate book: one slash per attacker per minGapMs
function C.newState()
	return {last = {}, turn = {}, swept = 0}
end

function C.allow(state, cfg, attackerId, now)
	cfg = cfg or C.config
	local last = state.last[attackerId]
	if last and now - last < (cfg.minGapMs or 0) then
		return false
	end
	state.last[attackerId] = now
	return true
end

-- the turn of an attacker in its sets, counted up by each slash it sends
function C.nextTurn(state, attackerId)
	local t = state.turn[attackerId] or 0
	state.turn[attackerId] = t + 1
	return t
end

-- forget attackers that sent nothing for forgetMs (at most once every 10 s)
function C.sweep(state, cfg, now)
	cfg = cfg or C.config
	if now - (state.swept or 0) < 10000 then
		return 0
	end
	state.swept = now
	local n = 0
	for id, t in pairs(state.last) do
		if now - t > (cfg.forgetMs or 60000) then
			state.last[id] = nil
			state.turn[id] = nil
			n = n + 1
		end
	end
	return n
end

-- every base name the config can send (for the tests and the load check)
function C.names(cfg)
	cfg = cfg or C.config
	local out, seen = {}, {}
	local function add(v)
		if type(v) == "string" then
			if not seen[v] then
				seen[v] = true
				out[#out + 1] = v
			end
		elseif type(v) == "table" then
			for _, x in ipairs(v) do
				add(x)
			end
		end
	end
	for _, set in pairs(cfg.physical or {}) do add(set) end
	for _, set in pairs(cfg.elements or {}) do add(set) end
	for _, v in pairs(cfg.crit or {}) do add(v) end
	add(cfg.daze)
	table.sort(out)
	return out
end

return C
