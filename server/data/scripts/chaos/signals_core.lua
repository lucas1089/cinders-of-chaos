-- signals_core.lua: the rules of the typing sign and of the party marks (glue: signals.lua, numbers: signals_config.lua).
-- Pure Lua, no engine calls; tests/signals_test.lua. Lua 5.1 / LuaJIT and 5.3 compatible.
ChaosSignals = ChaosSignals or {}
local S = ChaosSignals

S.KINDS = {go = true, danger = true, help = true}

-- ---------------------------------------------------------------- typing
-- what a request does: state {id -> ms of the last "on" sent}; -> true (tell the others it is on), false (tell them it
-- is over) or nil (nothing to say: a repeat too soon, an end nobody heard the start of)
function S.typing(state, id, on, now, cfg)
	local was = state[id]
	if was and (now < was or now - was > cfg.maxMs) then
		was = nil
	end
	if on then
		if was and now - was < cfg.onMs then
			return nil
		end
		state[id] = now
		return true
	end
	state[id] = nil
	if was then
		return false
	end
	return nil
end

-- ---------------------------------------------------------------- marks
local function whole(v, lo, hi)
	if type(v) ~= "number" or v ~= v or v < lo or v > hi or v ~= math.floor(v) then
		return nil
	end
	return math.floor(v)
end

-- a client's mark {x, y, z, k} -> a clean one, or nil
function S.mark(data)
	if type(data) ~= "table" then
		return nil
	end
	local x, y, z = whole(data.x, 1, 65535), whole(data.y, 1, 65535), whole(data.z, 0, 15)
	if not x or not y or not z or not S.KINDS[data.k] then
		return nil
	end
	return {x = x, y = y, z = z, k = data.k}
end

-- may this player mark now? state {id -> {ms...}}, oldest first; an allowed mark is noted
function S.allowMark(state, id, now, cfg)
	local list, kept = state[id] or {}, {}
	for _, t in ipairs(list) do
		if t <= now and now - t < cfg.burstMs then
			kept[#kept + 1] = t
		end
	end
	state[id] = kept
	if #kept >= cfg.burst or (kept[#kept] and now - kept[#kept] < cfg.gapMs) then
		return false
	end
	kept[#kept + 1] = now
	return true
end

-- who gets the mark: the members of the sender's own scope (a battleground match keeps its marks inside the team, the same
-- scope the party markers use), the sender with them. members: {{id, scope}}
function S.receivers(sender, members)
	local out = {}
	for _, m in ipairs(members) do
		if (m.scope or "") == (sender.scope or "") then
			out[#out + 1] = m.id
		end
	end
	return out
end

return S
