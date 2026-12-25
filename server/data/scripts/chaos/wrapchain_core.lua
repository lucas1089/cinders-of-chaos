-- wrapchain_core.lua: hook a public function of another script once, even when several of our scripts hook the same
-- function and the hooks are installed again every minute (after a /reload of the wrapped script). Used by records,
-- season, season_journey, guild, mentor, telemetry, discord, chronicle and memorial; tests: server/tests/telemetry_test.lua,
-- server/tests/wrapchain_test.lua and server/tests/season_journey_test.lua (records + journey). Lua 5.1 / LuaJIT and Lua 5.3.
--
--   ChaosWrapChain.wrap(tbl, name, flag, after, log, opts) -> true when it hooked now (or put the hooks back on top)
--     tbl[name] keeps running as before; after(results, ...) runs behind it, guarded by pcall (results.n, results[i]).
--     One dispatcher per tbl[name] runs every flag's hook once per call, in the order they were added. A second call
--     with a flag already there adds nothing, its functions take the place of the old ones (the hooking script was
--     loaded again). When tbl[name] is no longer our dispatcher (a /reload of the wrapped script, or a wrapper of some
--     other script put on top), a new dispatcher goes on top with the same hooks and the old one only passes calls
--     through, so no hook ever runs twice.
--     after may change results[i]: the caller gets the changed value.
--     opts.outer: this hook skips calls made while another call of the same function is running (nested calls).
--     opts.before(...): runs before tbl[name], guarded too; its result is ignored.
--   ChaosWrapChain.has(fn, flag) -> true when fn is a live dispatcher with that flag
--   ChaosWrapChain.holds(fn, mine) -> true when `mine` still runs under the dispatchers on top of fn: a script that puts a
--     plain function of its own around the same function (to refuse a call) asks this before it wraps again
--   ChaosWrapChain.refresh() -> how many hooked functions were defined again and got their hooks back (wrapchain.lua
--     runs it at the end of every script load and once a minute)
-- Never remember "already wrapped" in a flag on the wrapped module's table: a script reload keeps that table and defines
-- the function again, so the hook is lost and the flag says it is there (tests/wrapchain_test.lua looks for such flags).

ChaosWrapChain = ChaosWrapChain or {}
local W = ChaosWrapChain
W.made = W.made or setmetatable({}, {__mode = "k"}) -- dispatcher -> its state
W.reg = W.reg or setmetatable({}, {__mode = "k"}) -- tbl -> {name -> live state}

local unpack = unpack or table.unpack

local function pack(...)
	return {n = select("#", ...), ...}
end

function W.has(fn, flag)
	local st = W.made[fn]
	return st ~= nil and not st.retired and st.hooks[flag] ~= nil
end

function W.holds(fn, mine)
	while fn ~= nil and fn ~= mine do
		local st = W.made[fn]
		fn = st and st.inner or nil
	end
	return fn ~= nil
end

local function guarded(name, flag, h, fn, ...)
	local ok, err = pcall(fn, ...)
	if not ok and h.log then
		h.log(tostring(name) .. " hook " .. tostring(flag) .. ": " .. tostring(err))
	end
end

local function newDispatcher(tbl, name, inner, hooks, order)
	local st = {hooks = hooks, order = order, depth = 0, inner = inner}
	local dispatcher = function(...)
		if st.retired then
			return inner(...)
		end
		for _, flag in ipairs(st.order) do
			local h = st.hooks[flag]
			if h and h.before and not (h.outer and st.depth > 0) then
				guarded(name, flag, h, h.before, ...)
			end
		end
		st.depth = st.depth + 1
		local res = pack(pcall(inner, ...))
		st.depth = st.depth - 1
		if not res[1] then
			error(res[2], 0)
		end
		local out = {n = res.n - 1}
		for i = 2, res.n do
			out[i - 1] = res[i]
		end
		for _, flag in ipairs(st.order) do
			local h = st.hooks[flag]
			if h and not (h.outer and st.depth > 0) then
				guarded(name, flag, h, h.after, out, ...)
			end
		end
		return unpack(out, 1, out.n)
	end
	st.dispatcher = dispatcher
	W.made[dispatcher] = st
	return st
end

-- the live dispatcher of tbl[name] on top of whatever is there now; second result: true when it was not on top
local function onTop(tbl, name)
	local byName = W.reg[tbl]
	if not byName then
		byName = {}
		W.reg[tbl] = byName
	end
	local st = byName[name]
	if st and not st.retired and tbl[name] == st.dispatcher then
		return st, false
	end
	local hooks, order = {}, {}
	if st then
		st.retired = true -- a reload or another wrapper on top: the old dispatcher only passes calls through
		hooks, order = st.hooks, st.order
	end
	st = newDispatcher(tbl, name, tbl[name], hooks, order)
	byName[name] = st
	tbl[name] = st.dispatcher
	return st, true
end

function W.wrap(tbl, name, flag, after, log, opts)
	if type(tbl) ~= "table" or type(tbl[name]) ~= "function" or type(after) ~= "function" then
		return false
	end
	local st, changed = onTop(tbl, name)
	if not st.hooks[flag] then
		st.order[#st.order + 1] = flag
		changed = true
	end
	st.hooks[flag] = {after = after, log = log, outer = opts and opts.outer or false, before = opts and opts.before or nil}
	return changed
end

function W.refresh()
	local todo = {}
	for tbl, byName in pairs(W.reg) do
		for name, st in pairs(byName) do
			if type(tbl[name]) == "function" and tbl[name] ~= st.dispatcher then
				todo[#todo + 1] = {tbl, name}
			end
		end
	end
	for _, t in ipairs(todo) do
		onTop(t[1], t[2])
	end
	return #todo
end

return W
