-- Scheduled mini-events (O829): the pure part (no engine calls), shared by minievents.lua and tests/minievents_test.lua.
-- Numbers: minievents_config.lua. Overview: server/README.md "Scheduled mini-events (O829)".
--   clock      Brasilia time from the UTC clock and a fixed offset (no daylight saving), the day number, the slots of a day
--   schedule   the kind of a slot (the daily rotation), the events of a day, the next ones, the one at a time and its phase
--              (pending -> announce -> open -> running -> reward -> closed), the warnings due
--   places     the hunt band of an Ember Rush, the profession of a Gathering Race, the PvP rule of the free-for-all
--   book       who joined, the score of each act, the anti-AFK clock (active seconds), leave / rejoin (a disconnect)
--   rewards    ranking, eligibility, the reward of each by level band, the daily cap per character
--   payloads   the HUD (opcode 251 action "mini"), the upcoming-events window rows, the status file of chaos-ctl.sh
-- Lua 5.1 / LuaJIT and Lua 5.3.

if not (ChaosTimezone and ChaosTimezone.date) then -- the game clock on Brasilia time (O439)
	if not pcall(dofile, "data/scripts/chaos/timezone_core.lua") then dofile("server/data/scripts/chaos/timezone_core.lua") end
end

ChaosMiniEventsCore = ChaosMiniEventsCore or {}
local M = ChaosMiniEventsCore

local floor, max, min = math.floor, math.max, math.min

local function num(v, d)
	v = tonumber(v)
	if v == nil or v ~= v then
		return d or 0
	end
	return v
end

-- ===================================================================== clock (Brasilia, fixed offset)
-- the config's utcOffsetHours when set (a test), else the game clock of timezone_config.lua (ChaosTimezone.gameOffset)
local function offset(cfg)
	if type(cfg.utcOffsetHours) == "number" then
		return floor(cfg.utcOffsetHours * 3600)
	end
	return ChaosTimezone.gameOffset()
end
M.offset = offset

-- the Brasilia day number of unix time t (days since 1970-01-01 in Brasilia) and the seconds into that day
function M.day(cfg, t)
	local l = floor(num(t)) + offset(cfg)
	local d = floor(l / 86400)
	return d, l - d * 86400
end

-- the unix time of minute `minute` of Brasilia day d
function M.at(cfg, d, minute)
	return d * 86400 + floor(minute) * 60 - offset(cfg)
end

-- "08:30" -> 510 (minutes of the day), nil for a bad text
function M.minuteOf(text)
	local h, m = tostring(text or ""):match("^(%d%d?):(%d%d)$")
	h, m = tonumber(h), tonumber(m)
	if not h or h > 23 or m > 59 then
		return nil
	end
	return h * 60 + m
end

-- the slots of a day as sorted minutes (bad texts left out)
function M.slots(cfg)
	local out = {}
	for _, s in ipairs(cfg.slots or {}) do
		local m = M.minuteOf(s)
		if m then
			out[#out + 1] = m
		end
	end
	table.sort(out)
	return out
end

-- "Mon 08:30" in Brasilia time (English day names: the client window and the status file)
local WDAY = {"Thu", "Fri", "Sat", "Sun", "Mon", "Tue", "Wed"} -- 1970-01-01 was a Thursday
function M.label(cfg, t)
	local d, s = M.day(cfg, t)
	return string.format("%s %02d:%02d", WDAY[d % 7 + 1], floor(s / 3600), floor(s % 3600 / 60))
end

-- "08:30" of unix time t (Brasilia)
function M.hhmm(cfg, t)
	local _, s = M.day(cfg, t)
	return string.format("%02d:%02d", floor(s / 3600), floor(s % 3600 / 60))
end

-- ===================================================================== schedule
-- the kinds in turn; the arena games (O1349) are out while the arena is switched off
function M.rotation(cfg)
	local on = cfg.arena and cfg.arena.enabled
	local out = {}
	for _, kind in ipairs(cfg.rotation or {}) do
		local k = cfg.kinds[kind]
		if not (k and k.arena and not on) then
			out[#out + 1] = kind
		end
	end
	return out
end

function M.kindOf(cfg, d, i)
	local rot = M.rotation(cfg)
	local n = #(M.slots(cfg))
	if #rot == 0 or n == 0 then
		return nil
	end
	return rot[(d * n + i - 1) % #rot + 1]
end

-- the event of slot i of day d: {key, day, slot, kind, name, at, runAt, endsAt, closeAt, minutes}
function M.event(cfg, d, i, kindOverride)
	local slots = M.slots(cfg)
	local minute = slots[i]
	local kind = kindOverride or M.kindOf(cfg, d, i)
	local k = kind and cfg.kinds[kind]
	if not minute or not k then
		return nil
	end
	local at = M.at(cfg, d, minute)
	local runAt = at + num(cfg.openSeconds, 60)
	local endsAt = at + floor(num(k.minutes, 15) * 60)
	return {key = d * 100 + i, day = d, slot = i, kind = kind, name = k.name, at = at, runAt = min(runAt, endsAt),
		endsAt = endsAt, closeAt = endsAt + num(cfg.rewardSeconds, 10), minutes = k.minutes}
end

-- a staff start now (/minievent start KIND): the key of the next free slot is not taken; key = -t keeps it apart
function M.adhoc(cfg, kind, t)
	local k = cfg.kinds[kind]
	if not k then
		return nil
	end
	local d = M.day(cfg, t)
	local at = floor(t)
	local endsAt = at + floor(num(k.minutes, 15) * 60)
	return {key = -at, day = d, slot = 0, kind = kind, name = k.name, at = at, runAt = min(at + num(cfg.openSeconds, 60), endsAt),
		endsAt = endsAt, closeAt = endsAt + num(cfg.rewardSeconds, 10), minutes = k.minutes, staff = true}
end

function M.dayEvents(cfg, d)
	local out = {}
	for i = 1, #(M.slots(cfg)) do
		local ev = M.event(cfg, d, i)
		if ev then
			out[#out + 1] = ev
		end
	end
	return out
end

-- the events not closed yet at t (a running one first), at most n
function M.upcoming(cfg, t, n)
	n = n or 6
	local d = M.day(cfg, t)
	local out = {}
	for day = d - 1, d + 7 do
		for _, ev in ipairs(M.dayEvents(cfg, day)) do
			if ev.closeAt > t then
				out[#out + 1] = ev
				if #out >= n then
					return out
				end
			end
		end
	end
	return out
end

-- the phase of an event at t
function M.phase(cfg, ev, t)
	local warn = (cfg.warnMinutes or {10})[1] or 10
	if t < ev.at - warn * 60 then
		return "pending"
	elseif t < ev.at then
		return "announce"
	elseif t < ev.runAt then
		return "open"
	elseif t < ev.endsAt then
		return "running"
	elseif t < ev.closeAt then
		return "reward"
	end
	return "closed"
end

-- the event that is announced, open, running or rewarding at t, and its phase; nil when none
function M.current(cfg, t)
	for _, ev in ipairs(M.upcoming(cfg, t, 2)) do
		local ph = M.phase(cfg, ev, t)
		if ph ~= "pending" and ph ~= "closed" then
			return ev, ph
		end
	end
	return nil, nil
end

-- the warnings due at t (minutes, from the config) not in `done` (a set of "key:minutes"); marks them done
function M.warningsDue(cfg, ev, t, done)
	local out = {}
	for _, m in ipairs(cfg.warnMinutes or {}) do
		local id = ev.key .. ":" .. m
		if not done[id] and t >= ev.at - m * 60 and t < ev.at then
			done[id] = true
			out[#out + 1] = m
		end
	end
	return out
end

-- how often the rotation has gone round: one more each time the same kind runs again, so a list turned by it never stands still
function M.turn(cfg, ev)
	return floor((ev.day * #(M.slots(cfg)) + ev.slot - 1) / max(1, #(M.rotation(cfg))))
end

-- ===================================================================== places
function M.huntBand(cfg, ev)
	local list = cfg.huntBands or {}
	if #list == 0 then
		return nil
	end
	return list[M.turn(cfg, ev) % #list + 1]
end

function M.profession(cfg, ev)
	local list = (cfg.kinds.gathering or {}).professions or {}
	if #list == 0 then
		return nil
	end
	return list[M.turn(cfg, ev) % #list + 1]
end

-- true when the free-for-all counts a hit of a on b: both joined, both in a PvP place (names from ChaosBlessings.pvpPlace),
-- the same place, one the config allows. It never makes a fight possible: outside a PvP place the engine forbids it anyway.
function M.ffaCounts(cfg, aJoined, bJoined, aPlace, bPlace)
	if not (aJoined and bJoined) or not aPlace or aPlace ~= bPlace then
		return false
	end
	for _, p in ipairs((cfg.kinds.ffa or {}).places or {}) do
		if p == aPlace then
			return true
		end
	end
	return false
end

-- a hit of `dmg` on a creature with `health` left (shield included): the damage to let through and whether it was lethal
-- (then the participant is knocked out at 1 health instead of dying)
function M.catchLethal(health, dmg)
	health, dmg = floor(num(health)), floor(math.abs(num(dmg)))
	if dmg < health then
		return dmg, false
	end
	return max(0, health - 1), true
end

-- ===================================================================== book
function M.newBook(ev)
	return {key = ev and ev.key, entries = {}, order = 0, tickAt = nil}
end

-- p = {guid, name, level, staff}; a rejoin (after a disconnect) keeps the entry and its score
function M.join(book, p, t)
	local e = book.entries[p.guid]
	if e then
		e.offline = false
		e.level = p.level or e.level
		return e, false
	end
	book.order = book.order + 1
	e = {guid = p.guid, name = p.name, level = p.level or 0, staff = p.staff and true or false, score = 0, activeSec = 0,
		joinedAt = t, lastAct = nil, lastHit = nil, order = book.order, offline = false, kills = 0}
	book.entries[p.guid] = e
	return e, true
end

function M.leave(book, guid)
	local e = book.entries[guid]
	if e then
		e.offline = true
	end
	return e
end

-- an act worth `n` units of `what` (the kind's points): adds score, stamps the anti-AFK clock. A hit counts at most
-- once every hitGapSeconds. Returns the points added.
function M.credit(cfg, book, kind, guid, what, n, t)
	local e = book.entries[guid]
	local k = cfg.kinds[kind]
	if not e or not k or e.offline then
		return 0
	end
	if what == "hit" then
		if e.lastHit and t - e.lastHit < num(cfg.hitGapSeconds, 1) then
			e.lastAct = t
			return 0
		end
		e.lastHit = t
	end
	local per = num((k.points or {})[what])
	local pts = floor(per * num(n, 1) + 0.5)
	e.lastAct = t
	if what == "kill" then
		e.kills = e.kills + 1
	end
	if pts > 0 then
		e.score = e.score + pts
		e.at = t
	end
	return pts
end

-- idle: joined, and no act within afkSeconds (or none yet)
function M.idle(cfg, e, t)
	return not e.lastAct or t - e.lastAct > num(cfg.afkSeconds, 60)
end

-- the anti-AFK clock: every online participant who acted within afkSeconds gains the seconds since the last tick (at
-- most 5 a tick: a stalled server does not hand out time)
function M.tick(cfg, book, t)
	local dt = book.tickAt and min(5, max(0, t - book.tickAt)) or 0
	book.tickAt = t
	if dt <= 0 then
		return
	end
	for _, e in pairs(book.entries) do
		if not e.offline and not M.idle(cfg, e, t) then
			e.activeSec = e.activeSec + dt
		end
	end
end

-- the active seconds a reward needs for an event
function M.needActive(cfg, ev)
	local run = max(0, ev.endsAt - ev.runAt)
	return floor(min(num(cfg.minActiveSeconds, 180), run * num(cfg.minActiveShare, 0.25)))
end

-- the lowest level that takes part in a kind, and the lowest that sees its HUD
function M.minLevel(cfg, kind)
	return num((cfg.kinds[kind] or {}).minLevel or cfg.minLevel)
end

function M.hudLevel(cfg, kind)
	return min(num(cfg.minLevel), M.minLevel(cfg, kind))
end

-- score first, then who stayed in an arena game longer (`lasted`), then who got there first, then who joined first
function M.ranking(book)
	local list = {}
	for _, e in pairs(book.entries) do
		if not e.staff then
			list[#list + 1] = e
		end
	end
	table.sort(list, function(a, b)
		if a.score ~= b.score then
			return a.score > b.score
		end
		if (a.lasted or 0) ~= (b.lasted or 0) then
			return (a.lasted or 0) > (b.lasted or 0)
		end
		if (a.at or math.huge) ~= (b.at or math.huge) then
			return (a.at or math.huge) < (b.at or math.huge)
		end
		return a.order < b.order
	end)
	return list
end

-- the active seconds are in order; an arena game needs none: who stands still there is out soon
function M.active(cfg, ev, e)
	return (cfg.kinds[ev.kind] or {}).arena ~= nil or e.activeSec >= M.needActive(cfg, ev)
end

function M.eligible(cfg, ev, e)
	local k = cfg.kinds[ev.kind] or {}
	if k.reward == false or e.staff then
		return false
	end
	return e.score >= num(k.minScore, 1) and e.score > 0 and M.active(cfg, ev, e)
end

-- ===================================================================== rewards
-- linear between the points, flat beyond (hunt_gold_config.lua `hunting`)
function M.curve(points, level)
	if not points or #points == 0 then
		return 0
	end
	if level <= points[1][1] then
		return points[1][2]
	end
	for i = 2, #points do
		local a, b = points[i - 1], points[i]
		if level <= b[1] then
			return a[2] + (b[2] - a[2]) * (level - a[1]) / (b[1] - a[1])
		end
	end
	return points[#points][2]
end

function M.band(cfg, level)
	local best
	for _, b in ipairs(cfg.rewardBands or {}) do
		if level >= b.min and (not best or b.min > best.min) then
			best = b
		end
	end
	return best
end

-- what a character may still be given today: the count of rewarded events and the last event key from its storages
-- rec = {day, count, last}; returns ok, why ("cap" | "twice")
function M.capOk(cfg, rec, day, key)
	rec = rec or {}
	if key and rec.last == key then
		return false, "twice"
	end
	local count = rec.day == day and num(rec.count) or 0
	if count >= num(cfg.dailyRewards, 3) then
		return false, "cap"
	end
	return true
end

-- the gold of one reward: the curve at the floor of the player's band x hours x the kind's goldMult; below the first band
-- the kind's own minLevel is the floor. score: a kind with fullRounds pays its part of them (nil: all)
function M.gold(cfg, kind, level, share, rank, first, hunting, score)
	local band = M.band(cfg, level)
	local k = cfg.kinds[kind] or {}
	local from = band and band.min or (k.minLevel and level >= k.minLevel and k.minLevel)
	if not from then
		return 0
	end
	local gh = cfg.goldHours or {}
	local hours = num(gh.base) + num(gh.pool) * share + num((gh.top or {})[rank])
	if first and k.first then
		hours = hours + num(k.first.goldHours)
	end
	if k.fullRounds and score then
		hours = hours * min(1, score / k.fullRounds)
	end
	return floor(M.curve(hunting, from) * hours * num(k.goldMult, 1))
end

-- the rewards of an event: one row per ranked participant {guid, name, rank, share (0..1), score, gold, items, passXp,
-- ok, why}. caps: guid -> {day, count, last} (the storages; nil = nothing yet). why: "idle", "low", "cap", "twice".
function M.rewards(cfg, ev, book, hunting, caps, day)
	local ranked = M.ranking(book)
	local total = 0
	for _, e in ipairs(ranked) do
		if M.eligible(cfg, ev, e) then
			total = total + e.score
		end
	end
	local k = cfg.kinds[ev.kind] or {}
	local out = {}
	for rank, e in ipairs(ranked) do
		local row = {guid = e.guid, name = e.name, rank = rank, score = e.score, share = 0, gold = 0, items = {}, passXp = 0,
			ok = false, first = e.first and true or false}
		if not M.eligible(cfg, ev, e) then
			row.why = (k.reward == false) and "none" or (not M.active(cfg, ev, e) and "idle" or "low")
		else
			local ok, why = M.capOk(cfg, caps and caps[e.guid], day, ev.key)
			if not ok then
				row.why = why
			else
				row.ok = true
				row.share = total > 0 and e.score / total or 0
				row.gold = M.gold(cfg, ev.kind, e.level, row.share, rank, e.first, hunting, e.score)
				local band = M.band(cfg, e.level)
				for _, it in ipairs(band and band.items or {}) do
					row.items[#row.items + 1] = {id = it.id, count = it.count}
				end
				for _, it in ipairs((cfg.topItems or {})[rank] or {}) do
					row.items[#row.items + 1] = {id = it.id, count = it.count}
				end
				if e.first and k.first then
					for _, it in ipairs(k.first.items or {}) do
						row.items[#row.items + 1] = {id = it.id, count = it.count}
					end
				end
				row.passXp = num(cfg.passXp)
			end
		end
		out[#out + 1] = row
	end
	return out
end

-- the storage record after a reward on `day` of event `key`
function M.capAfter(rec, day, key)
	rec = rec or {}
	local count = rec.day == day and num(rec.count) or 0
	return {day = day, count = count + 1, last = key}
end

-- ===================================================================== payloads
-- the HUD of one player (opcode 251, action "mini"): {kind, name, phase, time (seconds to the next phase), text, score,
-- rank, idle, joined, top = [{name, score}], unit}
function M.hud(cfg, ev, phase, t, book, guid, extra)
	local ranked = book and M.ranking(book) or {}
	local top = {}
	for i = 1, min(#ranked, num(cfg.hudTop, 3)) do
		top[i] = {name = ranked[i].name, score = ranked[i].score}
	end
	local nextAt = ({announce = ev.at, open = ev.runAt, running = ev.endsAt, reward = ev.closeAt})[phase] or t
	local out = {kind = ev.kind, name = ev.name, phase = phase, time = max(0, nextAt - t), top = top, joined = false,
		unit = ev.kind == "gathering" and "gathered" or (ev.kind == "ffa" and "kills" or "points")}
	local arena = (cfg.kinds[ev.kind] or {}).arena
	if arena then
		out.unit, out.arena = "rounds", true -- joined only while the door is open (O1349)
	end
	local e = book and guid and book.entries[guid]
	if e then
		out.joined = true
		out.score = e.score
		out.idle = not arena and M.idle(cfg, e, t)
		for i, r in ipairs(ranked) do
			if r.guid == guid then
				out.rank = i
				break
			end
		end
	end
	for k2, v in pairs(extra or {}) do
		out[k2] = v
	end
	return out
end

-- the rows of the upcoming-events window (game_invasion "calendar"): {kind = "minievent", at, inSeconds, when, name}
function M.calendarRows(cfg, t, n)
	local out = {}
	for _, ev in ipairs(M.upcoming(cfg, t, n or 6)) do
		local ph = M.phase(cfg, ev, t)
		local live = ph == "open" or ph == "running" or ph == "reward"
		out[#out + 1] = {kind = "minievent", at = ev.at, inSeconds = live and 0 or max(0, ev.at - t),
			when = live and "now" or M.label(cfg, ev.at), name = ev.name}
	end
	return out
end

-- the status file of chaos-ctl.sh minievent-status: {at, now, running = {...} | nil, next = [{when, kind, name, at}]}
function M.status(cfg, t, running, book)
	local out = {at = floor(t), now = M.label(cfg, t), enabled = cfg.enabled and true or false, next = {}}
	if running then
		local n = 0
		for _ in pairs(book and book.entries or {}) do
			n = n + 1
		end
		out.running = {kind = running.ev.kind, name = running.ev.name, phase = running.phase, ends = M.hhmm(cfg, running.ev.endsAt),
			participants = n, staff = running.ev.staff and true or false}
	end
	for _, ev in ipairs(M.upcoming(cfg, t, 7)) do
		if not (running and running.ev.key == ev.key) and #out.next < 6 then
			out.next[#out.next + 1] = {when = M.label(cfg, ev.at), kind = ev.kind, name = ev.name, at = ev.at, key = ev.key}
		end
	end
	return out
end

return M
