-- Debuff icons under the monsters' health bars (O944): the pure rules, no engine call. Numbers: debuff_icons_config.lua;
-- engine glue: debuff_icons.lua; client: game_debufficons; tests: tests/debuff_icons_test.lua. server/README.md "Debuff
-- icons (O944)". Lua 5.1 / LuaJIT and 5.3.
--
-- A monster's debuffs come from three places, merged by kind (the later end wins, a known owner wins over none):
--   * engine conditions (cfg.conditions): fire, freezing, energy, poison, bleeding, cursed, paralyse, drown, dazzled, with the
--     time left of the condition (0 when the engine keeps no end, as a damage condition can);
--   * the status layer's marks (chaos_status_vfx.lua S.marks: stuns, chills, slows of the Chaos spells), cfg.statusMarks;
--   * marks of this file (K.mark): Chaos systems that know the owner and the stacks (the gear ailments of item_mods.lua).
-- The owner of a kind is the player of the mark, else the player whose damage over time tick of that kind last hit the
-- monster (K.noteOwner, from the healthchange event of monster_defence.lua), else the glue's fallback (the monster's most
-- recent attacker). The client draws a debuff of the watcher's own brighter than one of another player.
--
--   K.new(cfg)                                  -> state {cfg, idx, marks, owners, count}
--   K.mark(st, id, kind, ms, src, stacks, now)  -> true when kept
--   K.noteOwner(st, id, kind, src, now)
--   K.prune(st, now)                            -> monsters still in the book
--   K.forget(st, id)
--   K.collect(st, id, now, conds, statusMarks)  -> {{k = kind index, e = end ms or 0, s = stacks, src = id or 0}} by kind
--   K.view(st, entries, watcher, fallback)      -> the watcher's list: {k, e, s, m} (m 1 = its own), own first, capped
--   K.changes(st, known, visible, now)          -> flat {id, payload, id, payload ...} of what changed; payload is flat
--                                                  {k, ms left (0 unknown), stacks, own, ...} ({} = nothing any more)
--   K.batches(list, per)                        -> the flat list cut into lists of at most `per` monsters
--   K.hello(cfg, on)                            -> the answer to a client's hello

ChaosDebuffIcons = ChaosDebuffIcons or {}
local K = ChaosDebuffIcons

local floor, max, abs = math.floor, math.max, math.abs

function K.new(cfg)
	local idx = {}
	for i, name in ipairs(cfg.kinds or {}) do
		idx[name] = i
	end
	return {cfg = cfg, idx = idx, marks = {}, owners = {}, count = 0}
end

local function bookOf(st, tbl, id)
	local t = tbl[id]
	if t then
		return t
	end
	if st.count >= (st.cfg.maxBook or 4000) then
		return nil
	end
	t = {}
	tbl[id] = t
	st.count = st.count + 1
	return t
end

-- a debuff a Chaos system knows: `kind` on monster `id` for `ms`, owned by the player id `src` (0 or nil: unknown), with
-- `stacks` (nil or 0: none shown). A refresh keeps the later end and the newest owner and stacks.
function K.mark(st, id, kind, ms, src, stacks, now)
	if type(id) ~= "number" or not st.idx[kind] or type(ms) ~= "number" or ms <= 0 then
		return false
	end
	local t = bookOf(st, st.marks, id)
	if not t then
		return false
	end
	local untilMs = now + floor(ms)
	local m = t[kind]
	if not m then
		t[kind] = {u = untilMs, src = tonumber(src) or 0, s = tonumber(stacks) or 0}
	else
		m.u = max(m.u, untilMs)
		if tonumber(src) and src ~= 0 then
			m.src = src
		end
		m.s = tonumber(stacks) or m.s
	end
	return true
end

-- the player `src` dealt a damage over time tick of `kind` to monster `id` at `now`
function K.noteOwner(st, id, kind, src, now)
	if type(id) ~= "number" or not st.idx[kind] or type(src) ~= "number" or src == 0 then
		return false
	end
	local t = bookOf(st, st.owners, id)
	if not t then
		return false
	end
	local o = t[kind]
	if o then
		o.src, o.at = src, now
	else
		t[kind] = {src = src, at = now}
	end
	return true
end

local function empty(t)
	return next(t) == nil
end

-- drop every ended mark and every stale owner
function K.prune(st, now)
	local keep = st.cfg.sourceMs or 12000
	for _, tbl in ipairs({st.marks, st.owners}) do
		local ids = {}
		for id in pairs(tbl) do
			ids[#ids + 1] = id
		end
		for _, id in ipairs(ids) do
			local t = tbl[id]
			for kind, v in pairs(t) do
				if (v.u and v.u <= now) or (v.at and now - v.at > keep) then
					t[kind] = nil
				end
			end
			if empty(t) then
				tbl[id] = nil
				st.count = max(0, st.count - 1)
			end
		end
	end
	return st.count
end

function K.forget(st, id)
	for _, tbl in ipairs({st.marks, st.owners}) do
		if tbl[id] then
			tbl[id] = nil
			st.count = max(0, st.count - 1)
		end
	end
end

-- conds: {{kind, ticks left}} the glue read from the engine (ticks <= 0: no known end); statusMarks: the status layer's
-- {status -> until ms} of the monster or nil
function K.collect(st, id, now, conds, statusMarks)
	local by = {}
	local function put(kind, e, s, src)
		local k = st.idx[kind]
		if not k then
			return
		end
		local cur = by[k]
		if not cur then
			by[k] = {k = k, e = e, s = s or 0, src = src or 0}
			return
		end
		if e == 0 or (cur.e ~= 0 and e > cur.e) then
			cur.e = e -- no known end means it holds: the longest
		end
		if (s or 0) > cur.s then
			cur.s = s
		end
		if (src or 0) ~= 0 then
			cur.src = src
		end
	end
	for _, c in ipairs(conds or {}) do
		local ticks = tonumber(c[2]) or 0
		put(c[1], ticks > 0 and now + floor(ticks) or 0, 0, 0)
	end
	local map = st.cfg.statusMarks or {}
	for status, untilMs in pairs(statusMarks or {}) do
		if map[status] and type(untilMs) == "number" and untilMs > now then
			put(map[status], untilMs, 0, 0)
		end
	end
	local marks = st.marks[id]
	if marks then
		for kind, m in pairs(marks) do
			if m.u > now then
				put(kind, m.u, m.s, m.src)
			end
		end
	end
	local owners = st.owners[id]
	local keep = st.cfg.sourceMs or 12000
	local out = {}
	for k = 1, #(st.cfg.kinds or {}) do
		local d = by[k]
		if d then
			if d.src == 0 and owners then
				local o = owners[st.cfg.kinds[k]]
				if o and now - o.at <= keep then
					d.src = o.src
				end
			end
			out[#out + 1] = d
		end
	end
	return out
end

-- true when an entry has no owner (the glue then asks the engine for the fallback once per monster)
function K.needsFallback(entries)
	for _, d in ipairs(entries) do
		if d.src == 0 then
			return true
		end
	end
	return false
end

-- the watcher's list of one monster: {k, e, s, m}, the watcher's own first, then by kind, at most cfg.perCreature
function K.view(st, entries, watcher, fallback)
	local own, other = {}, {}
	for _, d in ipairs(entries) do
		local src = d.src ~= 0 and d.src or (fallback or 0)
		local row = {k = d.k, e = d.e, s = d.s, m = (src ~= 0 and src == watcher) and 1 or 0}
		if row.m == 1 then
			own[#own + 1] = row
		else
			other[#other + 1] = row
		end
	end
	local cap = st.cfg.perCreature or 8
	local out = {}
	for _, list in ipairs({own, other}) do
		for _, row in ipairs(list) do
			if #out < cap then
				out[#out + 1] = row
			end
		end
	end
	return out
end

local function sig(list)
	local parts = {}
	for i, r in ipairs(list) do
		parts[i] = r.k .. ":" .. r.s .. ":" .. r.m .. ":" .. (r.e == 0 and "0" or "1")
	end
	return table.concat(parts, ",")
end

local function endsMoved(old, list, slack)
	for i, r in ipairs(list) do
		local e = old[i]
		if r.e ~= 0 and (e == nil or abs(r.e - e) > slack) then
			return true
		end
	end
	return false
end

local function payload(list, now)
	local p = {}
	for _, r in ipairs(list) do
		p[#p + 1] = r.k
		p[#p + 1] = r.e == 0 and 0 or max(1, r.e - now)
		p[#p + 1] = r.s
		p[#p + 1] = r.m
	end
	return p
end

-- known: the watcher's {monster id -> {sig, ends}} of what it was told; visible: {monster id -> K.view list} now (an empty
-- list or a missing monster: nothing to show). Returns the flat {id, payload, ...} of the changes in id order and updates
-- `known`: a new set of kinds, stacks or owners, or an end that moved more than cfg.endSlackMs.
function K.changes(st, known, visible, now)
	local slack = st.cfg.endSlackMs or 1500
	local ids = {}
	for id, list in pairs(visible) do
		local k = known[id]
		if #list > 0 then
			if not k or k.sig ~= sig(list) or endsMoved(k.ends, list, slack) then
				ids[#ids + 1] = id
			end
		elseif k then
			ids[#ids + 1] = id
		end
	end
	for id in pairs(known) do
		if visible[id] == nil then
			ids[#ids + 1] = id
		end
	end
	table.sort(ids)
	local out = {}
	for _, id in ipairs(ids) do
		local list = visible[id] or {}
		out[#out + 1] = id
		out[#out + 1] = payload(list, now)
		if #list > 0 then
			local ends = {}
			for i, r in ipairs(list) do
				ends[i] = r.e
			end
			known[id] = {sig = sig(list), ends = ends}
		else
			known[id] = nil
		end
	end
	return out
end

function K.batches(list, per)
	per = (per or 40) * 2
	local out = {}
	for i = 1, #list, per do
		local part = {}
		for j = i, math.min(#list, i + per - 1) do
			part[#part + 1] = list[j]
		end
		out[#out + 1] = part
	end
	return out
end

function K.hello(cfg, on)
	if not on then
		return {on = 0}
	end
	local kinds = {}
	for i, k in ipairs(cfg.kinds or {}) do
		kinds[i] = k
	end
	return {on = 1, k = kinds}
end

-- the condition rows of the new spells' debuffs: {{sub id, {kind, ...}, spell id, duration ms}, ...}, one a spell (one condition
-- lookup each). The timer shows what it does: the kind of its `axis` (cfg.newSpellAxes); the spec's `icon` only when the axis has
-- none (a line's own extra, such as Mind Fog's 2 s confusion, is its own mark: _mysticline.lua); `taunt` adds the taunt kind. A spec
-- of no known kind adds nothing.
function K.newSpellRows(cfg, specs, subOf)
	local out = {}
	local idx = {}
	for i, k in ipairs(cfg.kinds or {}) do
		idx[k] = i
	end
	for _, spec in ipairs(specs or {}) do
		local kinds = {}
		local kind = (cfg.newSpellAxes or {})[spec.axis]
		if not (kind and idx[kind]) then
			kind = spec.icon
		end
		if kind and idx[kind] then
			kinds[#kinds + 1] = kind
		end
		if spec.taunt and idx.taunt then
			kinds[#kinds + 1] = "taunt"
		end
		if #kinds > 0 then
			out[#out + 1] = {subOf(spec.id), kinds, spec.id, spec.durationMs or 0}
		end
	end
	return out
end

-- a fresh timer of a cast: its time left is within `slackMs` of the spec's duration (an older timer of another caster is left alone)
function K.freshTimer(ticks, durationMs, slackMs)
	ticks = tonumber(ticks) or 0
	return durationMs > 0 and ticks > 0 and ticks >= durationMs - (slackMs or 1500)
end

-- the kind of a damage tick of combat type `ctype` (resolved through the globals G once)
function K.kindOfCombat(cfg, G, ctype)
	for name, kind in pairs(cfg.combat or {}) do
		if G[name] ~= nil and G[name] == ctype then
			return kind
		end
	end
	return nil
end

return K
