-- Run from the server/ folder: luajit tests/minievents_test.lua (and lua5.3; CI runs both)
-- Scheduled mini-events (O829, server/README.md "Scheduled mini-events (O829)"): minievents_core.lua on its own (the
-- rotation over whole Brasilia days with the fixed UTC-3 offset, the phases, the warnings, the book with the anti-AFK
-- clock, leave / rejoin after a disconnect, ranking, rewards by band, the daily cap, the PvP rule of the free-for-all,
-- the HUD, calendar and status payloads), the config against the systems it names (professions areas and keys, season
-- pass source, pt-BR texts), then minievents.lua on a mocked engine: the schedule's warnings and start, a join, a
-- disconnect and a rejoin mid-event, the free-for-all knock-out only between joined players in the PvP place, the
-- rewards with the daily cap, a pending reward at the next login, the staff command.

local checks, failures = 0, 0
local function check(cond, label)
	checks = checks + 1
	if not cond then
		failures = failures + 1
		print("FAIL " .. label)
	end
end
local function eq(a, b, label)
	check(a == b, label .. " (" .. tostring(a) .. " ~= " .. tostring(b) .. ")")
end

local cfg = dofile("data/scripts/chaos/minievents_config.lua")
local M = dofile("data/scripts/chaos/minievents_core.lua")
local HUNT = dofile("data/scripts/chaos/hunt_gold_config.lua").hunting

-- ---------------------------------------------------------------- clock and rotation
-- 2026-12-02 00:00 UTC = 2026-12-01 21:00 Brasilia (a Tuesday)
local T0 = 1796169600
local d, s = M.day(cfg, T0)
eq(s, 21 * 3600, "Brasilia is UTC-3: 00:00 UTC is 21:00")
eq(M.label(cfg, T0), "Tue 21:00", "label in Brasilia time")
eq(M.hhmm(cfg, T0 + 3 * 3600), "00:00", "midnight Brasilia at 03:00 UTC")
eq(M.day(cfg, T0 + 3 * 3600), d + 1, "the Brasilia day turns at 03:00 UTC")
-- no daylight saving: the same offset in January and in July
local jan, jul = 1767225600, 1782864000 -- 2026-01-01 and 2026-07-01 00:00 UTC
eq(select(2, M.day(cfg, jan)), 21 * 3600, "January: UTC-3")
eq(select(2, M.day(cfg, jul)), 21 * 3600, "July: UTC-3")
eq(M.minuteOf("08:30"), 510, "minuteOf")
eq(M.minuteOf("24:00"), nil, "minuteOf bad hour")
eq(M.minuteOf("x"), nil, "minuteOf bad text")

local slots = M.slots(cfg)
eq(#slots, 9, "nine slots a day")
eq(slots[1], 0, "00:00 first")
for i = 2, #slots do
	check(slots[i] - slots[i - 1] >= 60, "at least an hour apart (slot " .. i .. ")")
end
-- the quiet night: nothing starts from 01:00 to 07:59
for _, m in ipairs(slots) do
	check(m == 0 or m >= 480, "slot " .. m .. " outside the quiet night")
	eq(m % 60, 0, "on the full hour " .. m)
end

-- a full day: each slot's event at its Brasilia minute, the kinds in turn, every kind within a day, the same hour sees
-- every kind within 8 days
local evs = M.dayEvents(cfg, d)
eq(#evs, 9, "nine events a day")
local seen = {}
for i, ev in ipairs(evs) do
	local dd, ss = M.day(cfg, ev.at)
	eq(dd, d, "event " .. i .. " on its day")
	eq(ss, slots[i] * 60, "event " .. i .. " at its minute")
	eq(ev.kind, cfg.rotation[(d * 9 + i - 1) % 8 + 1], "rotation " .. i)
	eq(ev.key, d * 100 + i, "key " .. i)
	check(ev.at < ev.runAt and ev.runAt < ev.endsAt and ev.endsAt < ev.closeAt, "times in order " .. i)
	eq(ev.endsAt - ev.at, cfg.kinds[ev.kind].minutes * 60, "length " .. i)
	if cfg.kinds[ev.kind].arena then
		check(ev.minutes >= 5 and ev.minutes <= 10, "an arena game: 5-10 minutes " .. i)
	else
		check(ev.minutes >= 10 and ev.minutes <= 20, "10-20 minutes " .. i)
	end
	seen[ev.kind] = true
	if i > 1 then
		check(evs[i - 1].closeAt < ev.at - 10 * 60, "no overlap with the warning of the next " .. i)
	end
end
for _, k in ipairs(cfg.rotation) do
	check(seen[k], "kind " .. k .. " runs every day")
end
local hourKinds = {}
for dd = d, d + 7 do
	hourKinds[M.event(cfg, dd, 5).kind] = true
end
local nk = 0
for _ in pairs(hourKinds) do
	nk = nk + 1
end
eq(nk, 8, "one hour sees every kind within 8 days")
-- consecutive slots never repeat a kind, also across midnight
local prev
for dd = d, d + 2 do
	for _, ev in ipairs(M.dayEvents(cfg, dd)) do
		check(ev.kind ~= prev, "no kind twice in a row at " .. M.label(cfg, ev.at))
		prev = ev.kind
	end
end

-- upcoming: from 21:00 the next is 23:00 today, then 00:00 tomorrow, then 08:00
local up = M.upcoming(cfg, T0, 6)
eq(#up, 6, "six upcoming")
eq(M.label(cfg, up[1].at), "Tue 23:00", "next 23:00")
eq(M.label(cfg, up[2].at), "Wed 00:00", "then 00:00 (after midnight)")
eq(M.label(cfg, up[3].at), "Wed 08:00", "then 08:00 (after the quiet night)")

-- ---------------------------------------------------------------- phases and warnings
local ev = up[1]
eq(M.phase(cfg, ev, ev.at - 11 * 60), "pending", "pending")
eq(M.phase(cfg, ev, ev.at - 10 * 60), "announce", "announce at 10 minutes")
eq(M.phase(cfg, ev, ev.at), "open", "open")
eq(M.phase(cfg, ev, ev.runAt), "running", "running")
eq(M.phase(cfg, ev, ev.endsAt), "reward", "reward")
eq(M.phase(cfg, ev, ev.closeAt), "closed", "closed")
eq(select(2, M.current(cfg, ev.runAt + 5)), "running", "current running")
eq(M.current(cfg, ev.at - 30 * 60), nil, "nothing current 30 minutes before")
local done = {}
eq(#M.warningsDue(cfg, ev, ev.at - 11 * 60, done), 0, "no warning at 11 minutes")
local w = M.warningsDue(cfg, ev, ev.at - 10 * 60, done)
eq(#w, 1, "one warning at 10 minutes")
eq(w[1], 10, "the 10 minute warning")
eq(#M.warningsDue(cfg, ev, ev.at - 9 * 60, done), 0, "the 10 minute warning once")
w = M.warningsDue(cfg, ev, ev.at - 30, done)
eq(#w, 1, "the 1 minute warning")
eq(w[1], 1, "1 minute")
eq(#M.warningsDue(cfg, ev, ev.at + 1, done), 0, "no warning after the start")
-- a restart in the last minute: only the 1 minute warning is new... both are due before the start, each once
local late = {}
eq(#M.warningsDue(cfg, ev, ev.at - 20, late), 2, "late start: both warnings once")
eq(#M.warningsDue(cfg, ev, ev.at - 10, late), 0, "and not again")

local ad = M.adhoc(cfg, "ffa", T0 + 17)
eq(ad.staff, true, "staff start")
eq(ad.at, T0 + 17, "staff start now")
check(ad.key < 0, "staff key apart from the slots")
eq(M.adhoc(cfg, "nope", T0), nil, "unknown kind")

-- ---------------------------------------------------------------- places
local champ = M.event(cfg, d, 1, "champion")
check(M.huntBand(cfg, champ) ~= nil, "hunt band")
local bands = {}
local profs8, rushes = {}, 0
for dd = d, d + 8 do
	for _, e in ipairs(M.dayEvents(cfg, dd)) do
		if e.kind == "emberrush" and rushes < #cfg.huntBands then
			rushes = rushes + 1
			bands[M.huntBand(cfg, e).area] = true
		elseif e.kind == "gathering" then
			profs8[M.profession(cfg, e)] = true
		end
	end
end
for _, p in ipairs(cfg.kinds.gathering.professions) do
	check(profs8[p], "the race comes round to " .. p)
end
local nb = 0
for _ in pairs(bands) do
	nb = nb + 1
end
eq(nb, #cfg.huntBands, "the Ember Rush visits every band in as many runs as there are bands")
check(M.profession(cfg, champ) ~= nil, "profession")
-- PvP: only between two joined players, both in the same allowed PvP place
check(M.ffaCounts(cfg, true, true, "pvp zone", "pvp zone"), "both joined in the Marches")
check(not M.ffaCounts(cfg, true, false, "pvp zone", "pvp zone"), "one not joined")
check(not M.ffaCounts(cfg, true, true, nil, nil), "outside a PvP place: never")
check(not M.ffaCounts(cfg, true, true, "pvp zone", nil), "one outside")
check(not M.ffaCounts(cfg, true, true, "arena", "arena"), "a place the config does not name")
check(not M.ffaCounts(cfg, true, true, "battleground", "pvp zone"), "two places")
local through, lethal = M.catchLethal(500, 200)
eq(through, 200, "not lethal: all through")
eq(lethal, false, "not lethal")
through, lethal = M.catchLethal(500, 900)
eq(through, 499, "lethal: down to 1")
eq(lethal, true, "lethal")
through, lethal = M.catchLethal(500, 500)
eq(lethal, true, "exactly lethal")

-- ---------------------------------------------------------------- book: anti-AFK, disconnect
local rush = M.event(cfg, d, 1, "emberrush")
local book = M.newBook(rush)
local t = rush.runAt
local a, isNew = M.join(book, {guid = 1, name = "Ann", level = 300}, t)
eq(isNew, true, "join")
M.join(book, {guid = 2, name = "Bob", level = 40}, t)
M.join(book, {guid = 3, name = "Idle", level = 500}, t)
M.join(book, {guid = 9, name = "GM", level = 800, staff = true}, t)
local _, again = M.join(book, {guid = 1, name = "Ann", level = 300}, t)
eq(again, false, "a second join is no new entry")
check(M.idle(cfg, a, t), "idle before any act")
M.tick(cfg, book, t)
for step = 1, rush.endsAt - rush.runAt - 1 do
	local now = t + step
	M.credit(cfg, book, "emberrush", 1, "hit", 1, now) -- Ann hits every second
	if step % 30 == 0 then
		M.credit(cfg, book, "emberrush", 2, "hit", 1, now) -- Bob every 30 seconds
	end
	if step == 5 then
		M.credit(cfg, book, "emberrush", 3, "kill", 1, now) -- Idle: one kill, then nothing
		M.credit(cfg, book, "emberrush", 9, "kill", 5, now)
	end
	if step % 3 == 0 then
		M.credit(cfg, book, "emberrush", 1, "hit", 1, now) -- a second hit in the same second does not count
	end
	M.tick(cfg, book, now)
end
local endT = rush.endsAt - 1
eq(book.entries[1].score, endT - t, "one counted hit a second")
check(book.entries[2].activeSec > 600, "Bob acts every 30 s: active all along (" .. book.entries[2].activeSec .. ")")
check(book.entries[3].activeSec <= 66, "Idle: active only the minute after its kill (" .. book.entries[3].activeSec .. ")")
check(M.idle(cfg, book.entries[3], endT), "Idle is idle at the end")
check(not M.eligible(cfg, rush, book.entries[3]), "an AFK participant is not eligible")
check(M.eligible(cfg, rush, book.entries[1]), "Ann eligible")
check(M.eligible(cfg, rush, book.entries[2]), "Bob eligible")
check(not M.eligible(cfg, rush, book.entries[9]), "staff never")
-- the numbers of the config may move (Forge, O1150): the rule is what is held here
eq(M.needActive(cfg, rush), math.min(cfg.minActiveSeconds, math.floor((rush.endsAt - rush.runAt) * cfg.minActiveShare)),
	"needs a quarter of the running minutes")
-- a stalled server hands out at most 5 s a tick
local before = book.entries[1].activeSec
M.credit(cfg, book, "emberrush", 1, "hit", 1, endT + 60)
M.tick(cfg, book, endT + 60)
eq(book.entries[1].activeSec - before, 5, "a stall counts 5 s")

-- disconnect mid-event: no score, no active time while offline; a rejoin keeps the score
local b2 = M.newBook(rush)
M.join(b2, {guid = 5, name = "Dee", level = 200}, t)
M.tick(cfg, b2, t)
M.credit(cfg, b2, "emberrush", 5, "kill", 1, t + 1)
M.tick(cfg, b2, t + 2)
M.leave(b2, 5)
eq(b2.entries[5].offline, true, "offline")
eq(M.credit(cfg, b2, "emberrush", 5, "kill", 1, t + 3), 0, "no score while offline")
for i = 3, 40 do
	M.tick(cfg, b2, t + i)
end
eq(b2.entries[5].activeSec, 2, "no active time while offline")
local back, nw = M.join(b2, {guid = 5, name = "Dee", level = 201}, t + 41)
eq(nw, false, "a rejoin is the same entry")
eq(back.score, 10, "the score is kept")
eq(back.offline, false, "online again")
eq(back.level, 201, "level refreshed")
eq(M.credit(cfg, b2, "emberrush", 5, "kill", 1, t + 42), 10, "counts again")

-- ---------------------------------------------------------------- ranking and rewards
local rank = M.ranking(book)
eq(#rank, 3, "staff not ranked")
eq(rank[1].name, "Ann", "Ann first")
local rows = M.rewards(cfg, rush, book, HUNT, {}, d)
eq(#rows, 3, "a row each")
eq(rows[1].ok, true, "Ann rewarded")
eq(rows[3].ok, false, "Idle not")
eq(rows[3].why, "idle", "Idle: idle")
local total = rows[1].score + rows[2].score
check(math.abs(rows[1].share - rows[1].score / total) < 1e-9, "share of the rewarded scores")
check(rows[1].gold > rows[2].gold, "more score, more gold")
-- the gold of rank 1 at level 300 (band 150): curve(150) x (0.04 + 0.08 share + 0.04)
local want = math.floor(M.curve(HUNT, 150) * (0.04 + 0.08 * rows[1].share + 0.04))
eq(rows[1].gold, want, "rank 1 gold by its band's floor")
eq(rows[1].passXp, cfg.passXp, "pass XP")
check(#rows[1].items >= 2, "band items and the top item")
-- a level 40 player gets the band of 20
eq(M.band(cfg, 40).min, 20, "band 20")
eq(M.band(cfg, 19), nil, "below the minimum level: no band")
eq(M.band(cfg, 2500).min, 1300, "the top band")
-- the solo worst case stays under 1.5 hours of the curve at every level (gold_faucets_model.lua holds the hour rate)
for _, lv in ipairs({20, 100, 149, 150, 499, 500, 1299, 1300, 2500}) do
	for kind in pairs(cfg.kinds) do
		local g = M.gold(cfg, kind, lv, 1, 1, true, HUNT)
		check(g <= M.curve(HUNT, lv) * 0.3, "one event is at most 0.3 h of hunting gold (" .. kind .. " " .. lv .. ")")
	end
end
-- the arena games (O1349): off with their arena, the lowest level, the gold by rounds, no active seconds asked
do
	local off = {}
	for k, v in pairs(cfg) do
		off[k] = v
	end
	off.arena = {enabled = false}
	eq(#M.rotation(off), 5, "arena off: the five kinds of before")
	for _, kind in ipairs(M.rotation(off)) do
		check(cfg.kinds[kind].arena == nil, "arena off: no " .. kind)
	end
	eq(#M.rotation(cfg), 8, "arena on: all eight")
	eq(M.minLevel(cfg, "survival"), 8, "level 8 plays")
	eq(M.hudLevel(cfg, "survival"), 8, "and sees the HUD")
	eq(M.hudLevel(cfg, "ffa"), 20, "the free-for-all's HUD from 20 as before")
	check(M.gold(cfg, "survival", 8, 1, 1, false, HUNT) > 0, "level 8 gets its gold")
	eq(M.gold(cfg, "survival", 7, 1, 1, false, HUNT), 0, "level 7 none")
	eq(M.gold(cfg, "emberrush", 8, 1, 1, false, HUNT), 0, "level 8 none elsewhere")
	local full = M.gold(cfg, "firerain", 500, 0.5, 2, false, HUNT, 99)
	eq(M.gold(cfg, "firerain", 500, 0.5, 2, false, HUNT), full, "the full gold past fullRounds")
	local half = M.gold(cfg, "firerain", 500, 0.5, 2, false, HUNT, cfg.kinds.firerain.fullRounds / 2)
	check(math.abs(half - full / 2) <= 1, "half the rounds, half the gold")
	local g = M.event(cfg, d, 1, "safetiles")
	local b = M.newBook(g)
	M.join(b, {guid = 1, name = "Ann", level = 2000}, g.at)
	M.join(b, {guid = 2, name = "Bob", level = 8}, g.at)
	M.join(b, {guid = 3, name = "Cid", level = 300}, g.at)
	b.entries[1].score, b.entries[1].lasted = 5, 30000
	b.entries[2].score, b.entries[2].lasted = 5, 31000
	b.entries[3].score, b.entries[3].lasted = 2, 9000
	local r = M.rewards(cfg, g, b, HUNT, {}, d)
	eq(r[1].name, "Bob", "as many rounds: who stayed longer, at level 8 too")
	eq(r[1].ok and r[2].ok, true, "both rewarded without active seconds")
	eq(r[3].why, "low", "too few rounds")
	eq(#r[1].items, 1, "below the first band only the item of the place")
	local h = M.hud(cfg, g, "running", g.runAt, b, 2)
	eq(h.unit, "rounds", "hud unit")
	eq(h.arena, true, "hud arena")
	eq(h.idle, false, "never idle")
end
-- the surge pays nothing
local surge = M.event(cfg, d, 1, "surge")
local sb = M.newBook(surge)
M.join(sb, {guid = 1, name = "Ann", level = 300}, t)
sb.entries[1].score, sb.entries[1].activeSec = 50, 9999
eq(M.rewards(cfg, surge, sb, HUNT, {}, d)[1].ok, false, "surge: no reward")

-- the daily cap (three as shipped): so many a day, never the same event twice, a new day resets
eq((M.capOk(cfg, nil, d, rush.key)), true, "nothing yet")
local rec = nil
for i = 1, cfg.dailyRewards do
	check(M.capOk(cfg, rec, d, d * 100 + i), "reward " .. i .. " allowed")
	rec = M.capAfter(rec, d, d * 100 + i)
end
eq(rec.count, cfg.dailyRewards, "the cap reached")
local ok, why = M.capOk(cfg, rec, d, d * 100 + cfg.dailyRewards + 1)
eq(ok, false, "one more refused")
eq(why, "cap", "cap")
ok, why = M.capOk(cfg, {day = d, count = 1, last = d * 100 + 2}, d, d * 100 + 2)
eq(why, "twice", "the same event twice refused")
check(M.capOk(cfg, rec, d + 1, (d + 1) * 100 + 1), "a new Brasilia day resets")
eq(M.capAfter(rec, d + 1, 7).count, 1, "count from 1 on a new day")
local capped = M.rewards(cfg, rush, book, HUNT, {[1] = {day = d, count = cfg.dailyRewards, last = 0}}, d)
eq(capped[1].ok, false, "a capped player gets nothing")
eq(capped[1].why, "cap", "why cap")
eq(capped[2].ok, true, "the others still do")

-- champion: the first party's top reward on top
local ch = M.event(cfg, d, 2, "champion")
local cb = M.newBook(ch)
M.join(cb, {guid = 1, name = "Ann", level = 600}, t)
M.join(cb, {guid = 2, name = "Bob", level = 600}, t)
cb.entries[1].score, cb.entries[1].activeSec, cb.entries[1].first = 400, 9999, true
cb.entries[2].score, cb.entries[2].activeSec = 400, 9999
local cr = M.rewards(cfg, ch, cb, HUNT, {}, d)
local byName = {}
for _, r in ipairs(cr) do
	byName[r.name] = r
end
eq(byName.Ann.first, true, "Ann first")
check(byName.Ann.gold > byName.Bob.gold, "the first party's top reward")

-- ---------------------------------------------------------------- payloads
local hud = M.hud(cfg, rush, "running", t + 10, book, 1, {place = "Wolf Meadows"})
eq(hud.joined, true, "hud joined")
eq(hud.rank, 1, "hud rank")
eq(#hud.top, 3, "hud top 3")
eq(hud.place, "Wolf Meadows", "hud extra")
eq(hud.time, rush.endsAt - t - 10, "hud time to the end")
eq(M.hud(cfg, rush, "open", rush.at, nil, nil).joined, false, "hud not joined")
eq(M.hud(cfg, M.event(cfg, d, 1, "ffa"), "open", rush.at, nil, nil).unit, "kills", "ffa unit")
local cal = M.calendarRows(cfg, T0, 6)
eq(#cal, 6, "calendar rows")
eq(cal[1].kind, "minievent", "calendar kind")
eq(cal[1].when, "Tue 23:00", "calendar when")
eq(M.calendarRows(cfg, up[1].runAt, 2)[1].when, "now", "calendar now")
local st = M.status(cfg, T0, {ev = up[1], phase = "running"}, book)
eq(#st.next, 6, "status: six next")
eq(st.running.participants, 4, "status participants")
check(st.next[1].at > up[1].at, "status: the running one is not in next")

-- ---------------------------------------------------------------- the config against the systems it names
local prof = dofile("data/scripts/chaos/professions_config.lua")
local areas, profs = {}, {}
for _, ar in ipairs(prof.areas or {}) do
	areas[ar.key] = ar
end
for _, p in ipairs(prof.professions or {}) do
	profs[p.key] = true
end
for _, b in ipairs(cfg.huntBands) do
	check(areas[b.area] ~= nil, "hunt band area " .. b.area)
end
for _, p in ipairs(cfg.kinds.gathering.professions) do
	check(profs[p], "profession " .. p)
end
local pass = dofile("data/scripts/chaos/seasonpass_config.lua")
check(pass.sources.minievent ~= nil, "season pass source minievent")
local pt = dofile("data/scripts/chaos/i18n_strings.lua")["pt-BR"]
for key, k in pairs(cfg.kinds) do
	check(pt[k.name] ~= nil, "pt-BR name of " .. key)
	check(pt[k.text] ~= nil, "pt-BR text of " .. key)
end
check(pt[cfg.kinds.ffa.placeName] ~= nil, "pt-BR place of the free-for-all")
for _, k in ipairs(cfg.rotation) do
	check(cfg.kinds[k] ~= nil, "rotation kind " .. k)
end
local stores = {}
for _, v in pairs(cfg.storage) do
	check(v >= 7106620 and v <= 7106629, "storage in the block " .. v)
	check(not stores[v], "storage once " .. v)
	stores[v] = true
end

-- ================================================================ the engine on a mock
local clock = T0
os.time = function()
	return clock
end
local sent, broadcasts, effects = {}, {}, 0
local events, globals, talks = {}, {}, {}
local creatures, players = {}, {}
local nextId = 1000

function Position(x, y, z)
	local p = {x = x, y = y, z = z}
	function p:sendMagicEffect() effects = effects + 1 end
	return p
end
function CreatureEvent(name)
	local ev = {name = name}
	function ev:register() events[name] = self end
	function ev:type() end
	return ev
end
function GlobalEvent(name)
	local ev = {name = name}
	function ev:interval(ms) self.ms = ms end
	function ev:register() globals[name] = self end
	return ev
end
function TalkAction(...)
	local ev = {words = {...}}
	function ev:separator() end
	function ev:register() for _, w in ipairs(self.words) do talks[w] = self end end
	return ev
end
function addEvent(fn, ms, ...)
	fn(...)
end
MESSAGE_EVENT_ADVANCE, MESSAGE_INFO_DESCR, MESSAGE_STATUS_SMALL = 19, 22, 23
COMBAT_HEALING, COMBAT_PHYSICALDAMAGE = 128, 1
CONST_ME_TELEPORT, CONST_ME_POFF, CONST_ME_MAGIC_BLUE = 11, 3, 1
json = {
	encode = function(v)
		return "{}"
	end,
	decode = function(s)
		return {action = s:match('"action"%s*:%s*"([^"]*)"')}
	end
}

local bank = {}
local function newPlayer(guid, name, level, pvp)
	nextId = nextId + 1
	local p = {id = nextId, guid = guid, name = name, level = level, hp = 1000, maxHp = 1000, st = {}, msgs = {}, pvp = pvp,
		items = {}, pos = Position(100, 100, 7), group = 1}
	function p:getId() return self.id end
	function p:getGuid() return self.guid end
	function p:getName() return self.name end
	function p:getLevel() return self.level end
	function p:isPlayer() return true end
	function p:getMaster() return nil end
	function p:getHealth() return self.hp end
	function p:getMaxHealth() return self.maxHp end
	function p:addHealth(kind, n) self.hp = math.min(self.maxHp, self.hp + n) end
	function p:setHealth(n) self.hp = n end
	function p:getEnergyShield() return 0 end
	function p:getPosition() return self.pos end
	function p:getParty() return nil end
	function p:getGroup()
		local me = self
		return {getId = function() return me.group end, getAccess = function() return me.group >= 4 end}
	end
	function p:getStorageValue(k) return self.st[k] or -1 end
	function p:setStorageValue(k, v) self.st[k] = v end
	function p:sendTextMessage(t, text) self.msgs[#self.msgs + 1] = tostring(text) end
	function p:sendExtendedOpcode(op, buf) sent[#sent + 1] = {to = self.name, op = op, buf = buf} end
	function p:registerEvent() end
	function p:getBankBalance() return bank[self.guid] or 0 end
	function p:setBankBalance(v) bank[self.guid] = v end
	function p:addItem(id, n) self.items[id] = (self.items[id] or 0) + n return true end
	function p:getInbox() return nil end
	function p:showTextDialog(id, text) self.dialog = text end
	function p:sendCancelMessage(text) self.cancel = text end
	return p
end
local online = {}
Game = {
	getPlayers = function()
		local out = {}
		for _, p in pairs(online) do
			out[#out + 1] = p
		end
		table.sort(out, function(x, y) return x.guid < y.guid end)
		return out
	end,
	broadcastMessage = function(text) broadcasts[#broadcasts + 1] = tostring(text) end,
	createMonster = function() return nil end
}
function Player(x)
	if type(x) == "number" then
		for _, p in pairs(online) do
			if p.guid == x or p.id == x then
				return p
			end
		end
	elseif type(x) == "string" then
		for _, p in pairs(online) do
			if p.name == x then
				return p
			end
		end
	end
	return nil
end
function Creature(id)
	return creatures[id]
end
function ItemType(id)
	return {getName = function() return "item " .. id end}
end
function Tile() return nil end

dofile("data/scripts/chaos/chaos_constants.lua")
dofile("data/scripts/chaos/i18n_core.lua")
Chaos.professionsConfig = prof
Chaos.giveItem = function(player, id, n)
	player:addItem(id, n)
	return n
end
ChaosBlessings = {pvpPlace = function(player) return player.pvp end}
local passGiven = {}
ChaosSeasonPass = {progress = function(player, source, n) passGiven[#passGiven + 1] = {player:getName(), source} end}
-- the status file goes to a temporary file, never into data/ of the repository
local statusTmp = os.tmpname()
Chaos.miniEventsConfig = dofile("data/scripts/chaos/minievents_config.lua")
Chaos.miniEventsConfig.statusFile = statusTmp
dofile("data/scripts/chaos/minievents.lua")
local V = ChaosMiniEvents
local tick = globals.ChaosMiniEventSchedule
check(tick ~= nil, "schedule registered")
check(talks["!evento"] == nil and talks["!event"] == nil, "no player chat command (owner rule: only !bless)")
check(talks["/minievent"] ~= nil, "staff command registered")
check(events.ChaosMiniEventPlayer and events.ChaosMiniEventPrepareDeath and events.ChaosMiniEventOpcode ~= nil, "events registered")

-- the schedule: the warnings at 10 and 1 minutes, then the start, on the clock
local ann = newPlayer(1, "Ann", 300, "pvp zone")
local bob = newPlayer(2, "Bob", 300, "pvp zone")
local cid = newPlayer(3, "Cid", 300, "pvp zone") -- never joins
local low = newPlayer(4, "Low", 10, nil)
online = {ann, bob, cid, low}
-- force the next slot to the free-for-all
local nextEv = M.upcoming(cfg, clock, 1)[1]
talks["/minievent"]:onSay(newPlayer(99, "GM", 1, nil), "/minievent", "next ffa") -- group 1: refused
eq(V.nextKind, nil, "a player cannot use the staff command")
local gm = newPlayer(98, "Staff", 1, nil)
gm.group = 6
talks["/minievent"].onSay(gm, "/minievent", "next ffa")
eq(V.nextKind, "ffa", "staff: next ffa")
clock = nextEv.at - 10 * 60 - 1
tick.onThink(1000)
eq(#broadcasts, 0, "no warning 10:01 before")
clock = clock + 1
tick.onThink(1000)
eq(#broadcasts, 1, "the 10 minute warning")
check(broadcasts[1]:find("Arena Free%-for%-all in 10 minutes") ~= nil, "warning names the forced kind: " .. tostring(broadcasts[1]))
clock = nextEv.at - 60
tick.onThink(1000)
eq(#broadcasts, 2, "the 1 minute warning")
check(broadcasts[2]:find("in 1 minute!") ~= nil, "1 minute, singular")
clock = nextEv.at
tick.onThink(1000)
check(V.run ~= nil and V.run.ev.kind == "ffa", "started on time as the free-for-all")
eq(V.nextKind, nil, "the forced kind is used up")

-- joining: the HUD's Join button (opcode 251 "minijoin"), the level rule, twice is one entry
local join = events.ChaosMiniEventOpcode.onExtendedOpcode
local JOIN = '{"action":"minijoin","data":{}}'
join(ann, 251, JOIN)
join(bob, 251, JOIN)
join(bob, 251, JOIN)
join(low, 251, JOIN)
join(cid, 250, JOIN) -- another opcode: not this handler's
check(V.run.book.entries[1] and V.run.book.entries[2], "Ann and Bob joined")
eq(V.run.book.entries[4], nil, "level 10 refused")
check(low.msgs[#low.msgs]:find("level 150") ~= nil, "told the level: " .. tostring(low.msgs[#low.msgs]))

-- running: a hit between the joined counts, a lethal one knocks out instead of killing
clock = V.run.ev.runAt
tick.onThink(1000)
eq(V.run.phase, "running", "running")
local hit = events.ChaosMiniEventPlayer.onHealthChange
local pd = hit(bob, ann, -100, COMBAT_PHYSICALDAMAGE, 0, 0)
eq(pd, -100, "a normal hit goes through")
eq(V.run.book.entries[1].score, 1, "Ann's hit counts")
clock = clock + 2
pd = hit(bob, ann, -5000, COMBAT_PHYSICALDAMAGE, 0, 0)
eq(pd, 0, "a lethal hit is caught")
eq(bob.hp, bob.maxHp, "Bob knocked out and healed")
eq(V.run.book.entries[1].kills, 1, "a knock-out is a kill")
pd = hit(bob, ann, -100, COMBAT_PHYSICALDAMAGE, 0, 0)
eq(pd, 0, "a few safe seconds after a knock-out")
-- Cid did not join: his fight with Ann is the place's own, untouched and uncounted
local scoreBefore = V.run.book.entries[1].score
pd = hit(cid, ann, -5000, COMBAT_PHYSICALDAMAGE, 0, 0)
eq(pd, -5000, "not joined: nothing caught")
eq(V.run.book.entries[1].score, scoreBefore, "not joined: nothing counted")
-- outside the PvP place: nothing counts (the engine forbids the fight anyway)
ann.pvp = nil
clock = clock + 10
pd = hit(bob, ann, -5000, COMBAT_PHYSICALDAMAGE, 0, 0)
eq(pd, -5000, "outside the PvP place: the event does nothing")
eq(V.run.book.entries[1].score, scoreBefore, "outside: no score")
ann.pvp = "pvp zone"
-- the safety net: a death between the joined becomes a knock-out
bob.hp = 0
eq(events.ChaosMiniEventPrepareDeath.onPrepareDeath(bob, ann), false, "no death between the joined")
check(bob.hp >= 1, "alive")
eq(events.ChaosMiniEventPrepareDeath.onPrepareDeath(cid, ann), true, "a not joined death is the engine's")

-- disconnect mid-event: Bob logs out, the score stays, he comes back and goes on
local bobScore = V.run.book.entries[2].score
events.ChaosMiniEventLogout.onLogout(bob)
online = {ann, cid, low}
eq(V.run.book.entries[2].offline, true, "Bob offline")
clock = clock + 30
tick.onThink(1000)
online = {ann, bob, cid, low}
events.ChaosMiniEventLogin.onLogin(bob)
eq(V.run.book.entries[2].offline, false, "Bob back")
eq(V.run.book.entries[2].score, bobScore, "score kept over the disconnect")

-- keep both active through the event, then the rewards; Bob is offline at the end and gets his at the next login
local hitT = clock
while clock < V.run.ev.endsAt - 1 do
	clock = clock + 1
	if clock % 20 == 0 then
		hit(bob, ann, -10, COMBAT_PHYSICALDAMAGE, 0, 0)
		hit(ann, bob, -10, COMBAT_PHYSICALDAMAGE, 0, 0)
		hit(ann, bob, -10, COMBAT_PHYSICALDAMAGE, 0, 0)
	end
	tick.onThink(1000)
end
for _ = 1, 15 do
	hit(bob, ann, -10, COMBAT_PHYSICALDAMAGE, 0, 0)
	clock = clock + 1
end
local key = V.run and V.run.ev.key
events.ChaosMiniEventLogout.onLogout(bob)
online = {ann, cid, low}
clock = (V.run and V.run.ev.endsAt or clock) + 1
tick.onThink(1000)
eq(V.run, nil, "ended")
check((bank[1] or 0) > 0, "Ann paid to the bank (" .. tostring(bank[1]) .. ")")
eq(ann.st[cfg.storage.count], 1, "Ann's daily count")
eq(ann.st[cfg.storage.last], key, "Ann's last event")
check(ann.items[29856] ~= nil, "Ann's band orbs")
eq(passGiven[1] and passGiven[1][2], "minievent", "season pass source")
eq(bank[3], nil, "Cid never joined: nothing")
check(V.pending[2] ~= nil, "Bob's reward waits")
online = {ann, bob, cid, low}
events.ChaosMiniEventLogin.onLogin(bob)
check((bank[2] or 0) > 0, "Bob paid at the login")
eq(V.pending[2], nil, "nothing pending")
check(broadcasts[#broadcasts]:find("is over") ~= nil, "the end is announced: " .. broadcasts[#broadcasts])

-- the daily cap through the engine: a delivery past the cap the same day is refused
ann.st[cfg.storage.count] = cfg.dailyRewards
local paid = bank[1]
check(not V.deliver(ann, {key = 12345, gold = 100, items = {}, passXp = 60, rank = 1, share = 1, eventName = "Ember Rush"}),
	"one more refused")
eq(bank[1], paid, "no gold past the cap")

-- the staff start and stop; a busy world skips a slot
talks["/minievent"].onSay(gm, "/minievent", "start emberrush")
check(V.run and V.run.ev.staff, "staff start")
talks["/minievent"].onSay(gm, "/minievent", "stop")
eq(V.run, nil, "staff stop")
check(gm.dialog:find("stopped") ~= nil, "stop reply")
talks["/minievent"].onSay(gm, "/minievent", "")
check(gm.dialog:find("Usage") ~= nil, "status and usage")
ChaosInvasion = {state = {phase = "fighting"}}
local nxt
for _, ev in ipairs(M.upcoming(cfg, clock, 3)) do
	nxt = nxt or (ev.at > clock and ev) or nil -- the slot of the event above may still be open
end
clock = nxt.at
tick.onThink(1000)
eq(V.run, nil, "an invasion running: the slot is skipped")
check(V.done[nxt.key], "skipped slot marked")
check(broadcasts[#broadcasts]:find("skipped") ~= nil, "the skip is announced: " .. broadcasts[#broadcasts])
ChaosInvasion = nil
-- the calendar leaves the skipped slot out
for _, r in ipairs(V.calendar(clock)) do
	check(r.at ~= nxt.at, "skipped slot not in the calendar")
end
-- a surge doubles the profession experience while it runs
eq(V.profXpMult(), 1, "no surge: x1")
V.start(M.adhoc(cfg, "surge", clock))
eq(V.profXpMult(), 2, "surge: x2")
V.finish("stopped")

os.remove(statusTmp)
print(string.format("minievents_test: %d checks, %d failures", checks, failures))
if failures > 0 then
	os.exit(1)
end
