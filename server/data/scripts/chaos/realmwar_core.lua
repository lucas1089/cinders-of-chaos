-- Realm War: the pure logic (no engine calls). realmwar.lua is the engine side, realmwar_config.lua the numbers;
-- tests: server/tests/realmwar_test.lua; model: server/tools/realm_war_model.py; design docs/GUERRA_DOS_REINOS.md (O864).
-- Lua 5.1 / LuaJIT and Lua 5.3 compatible.
--
--   K.validate(cfg)                         list of problems (empty = fine)
--   K.day(t, cfg) / K.week(t, cfg)          war day and week (YYYYMMDD; the week of its Monday), start at cfg.dayHour
--   K.nextWeek(t, cfg) / K.freezeAt(t, cfg) unix time of the next week turn / of the score freeze (Sunday 22:00)
--   K.frozen(t, cfg)                        the score is frozen (between the freeze and the week turn)
--   K.weekIndex(cfg, week) / K.season(cfg, week)   weeks since cfg.epoch, the war season (1, 2, ...)
--   K.zoneById(cfg, id) / K.zoneAt(cfg, pos)       a zone; the zone whose box holds a position (nil without boxes)
--   K.sideRow(cfg, accountId, realm)        the key of a side row: one per account (and per season realm)
--   K.chooseSide(cfg, rec, side, ctx)       first choice now, a change queued for the week turn (paid then)
--   K.applyPending(cfg, rec, season, paid)  the week turn: a queued change applies when the tokens were paid
--   K.newEntry() / K.roll(e, week, day)     a character's week; roll starts a new day / week
--   K.dr(cfg, dayAct, amount) / K.drMult    daily falloff of activity points
--   K.killPoints(cfg, tier) / K.contentPoints(cfg, kind, level)   raw points of a source
--   K.gain(cfg, e, amount, o)               every point: falloff, weekly cap, multi-client rule, zone
--   K.score(cfg, totals, lastLoser)         the week's score: points / active players, the loser bonus
--   K.result(score)                         the week's winner ("" = a draw)
--   K.barNow(cfg, start, zp, active, lastLoser, hold)  a zone's bar; K.owner(cfg, prev, bar) the flip with hysteresis
--   K.bossSide(bar, cfg) / K.bossName(cfg, side) / K.bossShare(cfg, n)   which realm boss stands (sky, hell or chaos);
--                                           its name; points of each participant
--   K.hash(...) / K.rng(seed) / K.contracts(cfg, guid, week)  the 3 weekly contracts, deterministic
--   K.matchContract(c, ev) / K.advance(e, slot, c, n)
--   K.rewardKind(cfg, winner, side, points) / K.chest(cfg, kind, goldPerHour) / K.huntGold(curve, level)
--   K.seasonAwards(cfg, rec)                frame, title and wings of a war season
--   K.seasonEnd(cfg, season)                unix time of a war season's last week turn (Monday dayHour)
--   K.seasonResults(cfg, weeks, mine, current)   the awards of every finished season of a character (O864 phase 5)
--   K.seasonTitles(cfg, results)            the ChaosTitles rows of those awards (title or frame title, plate frame)
--   K.seasonExclusives(cfg, results)        the exclusives (exclusives_config.lua source "realmwar") they unlock
--   K.fieldEntry(cfg, ctx)                  may a character queue for the Frontier Field: side or nil, why
--   K.top(rows, n)                          top list without testers
--   K.payload(cfg, ctx)                     the window's state (realmwar.lua fills ctx)

if not (ChaosTimezone and ChaosTimezone.date) then -- the game clock on Brasilia time (O439)
	if not pcall(dofile, "data/scripts/chaos/timezone_core.lua") then dofile("server/data/scripts/chaos/timezone_core.lua") end
end

ChaosRealmWarCore = ChaosRealmWarCore or {}
local K = ChaosRealmWarCore

local floor, max, min = math.floor, math.max, math.min

local function T(lang, key, ...)
	if ChaosI18n and ChaosI18n.text then
		return ChaosI18n.text(lang, key, ...)
	end
	if select("#", ...) == 0 then
		return key
	end
	return string.format(key, ...)
end
K.T = T

local function clamp(v, lo, hi)
	return max(lo, min(hi, v))
end

K.SIDES = {sky = true, hell = true}

function K.other(side)
	return side == "sky" and "hell" or (side == "hell" and "sky" or "")
end

-- ---------------------------------------------------------------- checks
function K.validate(cfg)
	local out = {}
	local function bad(fmt, ...)
		out[#out + 1] = string.format(fmt, ...)
	end
	if cfg.opcode ~= 158 then
		bad("opcode %s, the reserved one is 158", tostring(cfg.opcode))
	end
	if type(cfg.minLevel) ~= "number" or cfg.minLevel < 1 then
		bad("minLevel")
	end
	for _, s in ipairs({"sky", "hell"}) do
		local d = cfg.sides[s]
		if not d or not d.name or not d.boss then
			bad("side %s incomplete", s)
		end
	end
	if #cfg.zones ~= 9 then
		bad("%d zones, the design has 9", #cfg.zones)
	end
	local prevHi, bosses = nil, 0
	for i, z in ipairs(cfg.zones) do
		if z.id ~= i then
			bad("zone %d has id %s", i, tostring(z.id))
		end
		if not z.name or not z.key then
			bad("zone %d has no name", i)
		end
		if type(z.lvl) ~= "table" or z.lvl[1] >= z.lvl[2] then
			bad("zone %d level range", i)
		elseif prevHi and z.lvl[1] < prevHi then
			bad("zone %d starts below zone %d (west to east the levels rise)", i, i - 1)
		end
		prevHi = z.lvl and z.lvl[1]
		if z.boss then
			bosses = bosses + 1
		end
		if z.box and (#z.box < 5 or z.box[1] > z.box[3] or z.box[2] > z.box[4] or (z.box[6] or z.box[5]) < z.box[5]) then
			bad("zone %d box", i)
		end
	end
	if cfg.zones[1] and cfg.zones[1].lvl[1] < cfg.minLevel then
		bad("the first zone is below the war level")
	end
	if bosses < 1 then
		bad("no zone has a realm boss")
	end
	local b = cfg.bar
	if not (b.min == -100 and b.max == 100 and b.flipAt > 0 and b.flipAt < b.max and b.nearFlip < b.flipAt) then
		bad("bar numbers")
	end
	if b.ref <= 0 or b.gain <= 0 or b.maxWeek <= 0 then
		bad("bar gain / ref / maxWeek")
	end
	local ch = cfg.boss.chaos
	if ch and not (cfg.boss.monsters.chaos and ch.within >= 0 and ch.within < b.nearFlip) then
		bad("boss.chaos: a monster in boss.monsters.chaos and 0 <= within < bar.nearFlip")
	end
	local last = cfg.daily.bands[#cfg.daily.bands]
	if last.upTo then
		bad("the last daily band has no end")
	end
	local prev = 0
	for i, band in ipairs(cfg.daily.bands) do
		if band.upTo and band.upTo <= prev then
			bad("daily band %d", i)
		end
		if band.mult < 0 or band.mult > 1 then
			bad("daily band %d multiplier", i)
		end
		prev = band.upTo or prev
	end
	for _, k in ipairs({"rift", "greater", "descent", "waystone"}) do
		local p = cfg.points[k]
		if not p or p.lo > p.hi or p.from >= p.to then
			bad("points.%s range", k)
		end
	end
	if cfg.contracts.perWeek ~= 3 then
		bad("the design has 3 contracts a week")
	end
	for _, kw in ipairs(cfg.contracts.kinds) do
		if not cfg.contracts[kw[1]] or kw[2] <= 0 then
			bad("contract kind %s", tostring(kw[1]))
		end
	end
	if cfg.change.tokens <= 0 or cfg.change.perSeason < 1 then
		bad("side change cost")
	end
	if not (cfg.rewards.victory.tokens > cfg.rewards.consolation.tokens) then
		bad("the victory chest is not bigger than the consolation chest")
	end
	if cfg.loserBonus < 0 or cfg.loserBonus > 0.25 then
		bad("loserBonus")
	end
	local se = cfg.rewards.season or {}
	for _, s in ipairs({"sky", "hell"}) do
		if type((se.titles or {})[s]) ~= "string" or #se.titles[s] > 24 then
			bad("season title of %s (a name plate title, 24 characters at most)", s)
		end
		if type((se.exclusives or {})[s]) ~= "string" then
			bad("season wings exclusive of %s", s)
		end
	end
	for _, f in ipairs(se.frames or {}) do
		if type((se.plates or {})[f.key]) ~= "string" then
			bad("season frame %s has no name plate frame", tostring(f.key))
		end
		local t = (se.frameTitles or {})[f.key]
		if type(t) ~= "string" or #t > 24 then
			bad("season frame %s title (24 characters at most)", tostring(f.key))
		end
	end
	if type(cfg.field) ~= "table" or (cfg.field.size or 0) < (cfg.field.minSize or 1) then
		bad("field.size below field.minSize")
	end
	return out
end

-- ---------------------------------------------------------------- time (server local time: Brasilia, O439)
local function dayKeyOf(t)
	return tonumber(ChaosTimezone.date("%Y%m%d", t))
end

function K.day(t, cfg)
	return dayKeyOf(t - (cfg.dayHour or 0) * 3600)
end

function K.week(t, cfg)
	local d = ChaosTimezone.date("*t", t - (cfg.dayHour or 0) * 3600)
	local back = (d.wday + 5) % 7 -- wday 1 = Sunday: Monday -> 0, Sunday -> 6
	return dayKeyOf(ChaosTimezone.time({year = d.year, month = d.month, day = d.day - back, hour = 12}))
end

function K.nextWeek(t, cfg)
	local d = ChaosTimezone.date("*t", t - (cfg.dayHour or 0) * 3600)
	local back = (d.wday + 5) % 7
	return ChaosTimezone.time({year = d.year, month = d.month, day = d.day - back + 7, hour = cfg.dayHour or 0, min = 0, sec = 0})
end

function K.freezeAt(t, cfg)
	return K.nextWeek(t, cfg) - (cfg.freezeHours or 0) * 3600
end

function K.frozen(t, cfg)
	return t >= K.freezeAt(t, cfg)
end

local function timeOfKey(key)
	key = tonumber(key) or 0
	return ChaosTimezone.time({year = floor(key / 10000), month = floor(key / 100) % 100, day = key % 100, hour = 12})
end

-- the week key of the week before `week`
function K.prevWeek(week)
	return dayKeyOf(timeOfKey(week) - 7 * 86400)
end

function K.weekIndex(cfg, week)
	local days = floor((timeOfKey(week) - timeOfKey(cfg.epoch)) / 86400 + 0.5)
	return floor(days / 7)
end

function K.season(cfg, week)
	local i = K.weekIndex(cfg, week)
	if i < 0 then
		return 1
	end
	return floor(i / cfg.seasonWeeks) + 1
end

-- the week of the season (1 .. seasonWeeks)
function K.seasonWeek(cfg, week)
	local i = max(0, K.weekIndex(cfg, week))
	return i % cfg.seasonWeeks + 1
end

-- ---------------------------------------------------------------- zones
function K.zoneById(cfg, id)
	id = tonumber(id)
	return id and cfg.zones[id] or nil
end

function K.zoneAt(cfg, pos)
	if type(pos) ~= "table" and type(pos) ~= "userdata" then
		return nil
	end
	local x, y, z = tonumber(pos.x), tonumber(pos.y), tonumber(pos.z)
	if not (x and y and z) then
		return nil
	end
	for _, zone in ipairs(cfg.zones) do
		local b = zone.box
		if b and x >= b[1] and x <= b[3] and y >= b[2] and y <= b[4] and z >= b[5] and z <= (b[6] or b[5]) then
			return zone
		end
	end
	return nil
end

-- ---------------------------------------------------------------- sides
-- the key of a side row: an account (or, accountWide = false, the character) and the season realm (0 = standard)
function K.sideRow(cfg, accountId, realm, guid)
	local who = cfg.accountWide and tonumber(accountId) or tonumber(guid)
	local r = cfg.seasonCharactersOwnSide and (tonumber(realm) or 0) or 0
	return {owner = who or 0, realm = r}
end

function K.newSide()
	return {side = "", season = 0, used = 0, pending = ""}
end

-- the changes left this season
function K.changesLeft(cfg, rec, season)
	local used = (rec.season == season) and (rec.used or 0) or 0
	return max(0, cfg.change.perSeason - used)
end

-- ctx = {level, season, confirm, tokens}. Returns {ok, action = "set" | "queued" | "cancel", why, cost}
-- why: "side" (unknown), "level", "same", "season", "tokens", "confirm"
function K.chooseSide(cfg, rec, side, ctx)
	ctx = ctx or {}
	if not K.SIDES[side] then
		return {ok = false, why = "side"}
	end
	if (tonumber(ctx.level) or 0) < cfg.minLevel then
		return {ok = false, why = "level"}
	end
	if rec.side == "" or rec.side == nil then
		rec.side = side
		rec.pending = ""
		return {ok = true, action = "set"}
	end
	if rec.side == side then
		if rec.pending ~= "" and rec.pending ~= nil then
			rec.pending = ""
			return {ok = true, action = "cancel"}
		end
		return {ok = false, why = "same"}
	end
	if K.changesLeft(cfg, rec, ctx.season) <= 0 then
		return {ok = false, why = "season"}
	end
	local cost = cfg.change.tokens
	if (tonumber(ctx.tokens) or 0) < cost then
		return {ok = false, why = "tokens", cost = cost}
	end
	if not ctx.confirm then
		return {ok = false, why = "confirm", cost = cost}
	end
	rec.pending = side
	return {ok = true, action = "queued", cost = cost}
end

-- the week turn: `paid` = the tokens were taken. Returns "applied" | "failed" | nil (nothing queued)
function K.applyPending(cfg, rec, season, paid)
	if not K.SIDES[rec.pending or ""] then
		rec.pending = ""
		return nil
	end
	if not paid then
		rec.pending = ""
		return "failed"
	end
	local used = (rec.season == season) and (rec.used or 0) or 0
	rec.side = rec.pending
	rec.pending = ""
	rec.season = season
	rec.used = used + 1
	return "applied"
end

-- ---------------------------------------------------------------- a character's week
function K.newEntry()
	return {week = 0, day = 0, dayAct = 0, points = 0, capPts = 0, carry = 0, zones = {}, fieldWins = 0,
		prog = {0, 0, 0}, done = {false, false, false}}
end

-- a new day resets the daily falloff, a new week everything
function K.roll(e, week, day)
	if week and e.week ~= week then
		e.week = week
		e.points, e.capPts, e.carry, e.zones, e.fieldWins = 0, 0, 0, {}, 0
		e.prog, e.done = {0, 0, 0}, {false, false, false}
		e.dayAct, e.day = 0, day or 0
	end
	if day and e.day ~= day then
		e.day = day
		e.dayAct = 0
	end
	return e
end

function K.dr(cfg, dayAct, amount)
	local out, pos, left = 0, dayAct, amount
	for _, b in ipairs(cfg.daily.bands) do
		if left <= 0 then
			break
		end
		local room = b.upTo and max(0, b.upTo - pos) or left
		local take = min(left, room)
		if take > 0 then
			out = out + take * b.mult
			pos = pos + take
			left = left - take
		end
	end
	return out
end

function K.drMult(cfg, dayAct)
	for _, b in ipairs(cfg.daily.bands) do
		if not b.upTo or dayAct < b.upTo then
			return b.mult
		end
	end
	return 0
end

function K.killPoints(cfg, tier)
	local p = cfg.points.kill
	return p[tier or "normal"] or p.normal
end

-- points of a finished content of `kind` (rift / greater / descent / waystone) by its level (tier, depth)
function K.contentPoints(cfg, kind, level)
	local p = cfg.points[kind]
	if type(p) == "number" then
		return p
	end
	if type(p) ~= "table" then
		return 0
	end
	local x = tonumber(level) or p.from
	local f = clamp((x - p.from) / (p.to - p.from), 0, 1)
	return floor(p.lo + (p.hi - p.lo) * f + 0.5)
end

-- every point. o = {week, day, kind = "activity" | "contract" | "field" | "boss", zone, multiClient, frozen}.
-- Returns {gained, capped, zone, why}. Activity points: daily falloff, weekly cap. Contract, field and realm boss points
-- skip both (field wins have their own count, K.fieldOk; a realm boss its respawn). A multi-client character earns
-- contract points only
function K.gain(cfg, e, amount, o)
	o = o or {}
	local res = {gained = 0, zone = tonumber(o.zone)}
	if type(amount) ~= "number" or amount <= 0 or amount ~= amount then
		res.why = "amount"
		return res
	end
	if o.frozen then
		res.why = "frozen"
		return res
	end
	K.roll(e, o.week, o.day)
	local kind = o.kind or "activity"
	local whole
	if o.multiClient and not cfg.multiClientPoints and kind ~= "contract" then
		res.why = "multiclient"
		return res
	end
	if kind == "activity" then
		local value = K.dr(cfg, e.dayAct, amount) + (e.carry or 0)
		e.dayAct = e.dayAct + amount
		whole = floor(value + 1e-9)
		e.carry = value - whole
		local room = max(0, cfg.weekCap - e.capPts)
		local got = min(whole, room)
		res.capped = got < whole
		whole = got
		e.capPts = e.capPts + whole
	else
		whole = floor(amount + 1e-9)
	end
	if whole > 0 then
		e.points = e.points + whole
		if res.zone and cfg.zones[res.zone] then
			e.zones[res.zone] = (e.zones[res.zone] or 0) + whole
		end
	end
	res.gained = whole
	return res
end

function K.fieldOk(cfg, e)
	return (e.fieldWins or 0) < cfg.fieldWinsPerWeek
end

-- ---------------------------------------------------------------- score and bars
-- totals = {sky = {points, active}, hell = {points, active}}; lastLoser = the side that lost last week ("" none)
function K.score(cfg, totals, lastLoser)
	local out = {}
	for _, s in ipairs({"sky", "hell"}) do
		local t = totals[s] or {}
		local pts, act = tonumber(t.points) or 0, tonumber(t.active) or 0
		local bonus = (s == lastLoser) and cfg.loserBonus or 0
		local avg = act > 0 and pts / act * (1 + bonus) or 0
		out[s] = {points = pts, active = act, avg = floor(avg * 10 + 0.5) / 10, raw = avg,
			bonus = floor(bonus * 100 + 0.5)}
	end
	out.leader = (out.sky.raw > out.hell.raw) and "sky" or ((out.hell.raw > out.sky.raw) and "hell" or "")
	return out
end

function K.result(score)
	return score.leader or ""
end

-- a side's zone points per active player, x the loser bonus
local function perCapita(cfg, pts, act, side, lastLoser)
	local a = max(1, tonumber(act) or 0)
	return (tonumber(pts) or 0) / a * ((side == lastLoser) and (1 + cfg.loserBonus) or 1)
end

function K.barMove(cfg, s, h)
	local b = cfg.bar
	local move = b.gain * (s - h) / max(s + h, b.ref)
	return clamp(move, -b.maxWeek, b.maxWeek)
end

-- the live bar of a zone: start = the bar at the week's start; zp = {sky, hell} zone points this week; active =
-- {sky, hell} active players of the week; hold = {sky, hell} boss hold points (per capita already)
function K.barNow(cfg, start, zp, active, lastLoser, hold)
	zp, active, hold = zp or {}, active or {}, hold or {}
	local s = perCapita(cfg, zp.sky, active.sky, "sky", lastLoser) + (tonumber(hold.sky) or 0)
	local h = perCapita(cfg, zp.hell, active.hell, "hell", lastLoser) + (tonumber(hold.hell) or 0)
	local bar = (tonumber(start) or 0) + K.barMove(cfg, s, h)
	return floor(clamp(bar, cfg.bar.min, cfg.bar.max) + 0.5)
end

-- the zone's owner after the bar: past +-flipAt it flips; inside, the old owner stays (hysteresis)
function K.owner(cfg, prev, bar)
	if bar >= cfg.bar.flipAt then
		return "sky"
	elseif bar <= -cfg.bar.flipAt then
		return "hell"
	end
	return prev or ""
end

-- "nearFlip" when the bar is within reach of a flip to the side not owning it
function K.nearFlip(cfg, owner, bar)
	if bar >= cfg.bar.nearFlip and bar < cfg.bar.flipAt and owner ~= "sky" then
		return "sky"
	elseif bar <= -cfg.bar.nearFlip and bar > -cfg.bar.flipAt and owner ~= "hell" then
		return "hell"
	end
	return nil
end

-- the realm boss that stands in a boss zone: "chaos" (the Chaos Angel) while the bar is within cfg.boss.chaos.within of
-- 0, else the side losing the bar (nil at 0 without the chaos rule)
function K.bossSide(bar, cfg)
	local ch = cfg and cfg.boss and cfg.boss.chaos
	if ch and cfg.boss.monsters.chaos and math.abs(bar) <= ch.within then
		return "chaos"
	end
	if bar > 0 then
		return "hell"
	elseif bar < 0 then
		return "sky"
	end
	return nil
end

-- the English name of the realm boss of `side` ("sky", "hell" or "chaos")
function K.bossName(cfg, side)
	local s = cfg.sides[side]
	return (s and s.boss) or cfg.boss.monsters[side]
end

function K.bossShare(cfg, n)
	n = max(1, tonumber(n) or 1)
	local full = cfg.boss.fullShares
	if n <= full then
		return cfg.points.realmBoss
	end
	return floor(cfg.points.realmBoss * full / n)
end

-- ---------------------------------------------------------------- contracts
function K.hash(...)
	local h = 7
	for i = 1, select("#", ...) do
		local s = tostring((select(i, ...)))
		for j = 1, #s do
			h = (h * 31 + s:byte(j)) % 2147483647
		end
		h = (h * 31 + 17) % 2147483647
	end
	return h > 0 and h or 1
end

function K.rng(seed)
	local s = seed % 2147483647
	if s <= 0 then
		s = s + 2147483646
	end
	return function(a, b)
		s = (s * 16807) % 2147483647
		if not a then
			return s / 2147483647
		end
		return a + s % (b - a + 1)
	end
end

local SOURCE_TEXT = {rift = "rifts", greater = "Greater Rifts", descent = "Ember Descents",
	waystone = "waystones of tier XVI or more"}

function K.contractLabel(cfg, c, lang)
	local z = cfg.zones[c.zone]
	local zname = T(lang, z and z.name or "?")
	if c.kind == "kill" then
		return T(lang, "Slay %d monsters in %s", c.need, zname)
	elseif c.kind == "source" then
		return T(lang, "Finish %d %s for %s", c.need, T(lang, SOURCE_TEXT[c.src] or c.src), zname)
	end
	return T(lang, "Take part in a realm boss kill in %s", zname)
end

local function bossZones(cfg)
	local list = {}
	for _, z in ipairs(cfg.zones) do
		if z.boss then
			list[#list + 1] = z.id
		end
	end
	return list
end

function K.contracts(cfg, guid, week)
	local cc = cfg.contracts
	local out, totalW = {}, 0
	for _, kw in ipairs(cc.kinds) do
		totalW = totalW + kw[2]
	end
	local bz = bossZones(cfg)
	local usedZone = {}
	for slot = 1, cc.perWeek do
		local r = K.rng(K.hash("realmwar", guid, week, slot))
		local pick, roll = cc.kinds[1][1], r(1, totalW)
		for _, kw in ipairs(cc.kinds) do
			roll = roll - kw[2]
			if roll <= 0 then
				pick = kw[1]
				break
			end
		end
		if pick == "boss" and #bz == 0 then
			pick = "kill"
		end
		local c = {slot = slot, kind = pick, points = cfg.points.contract}
		if pick == "boss" then
			c.zone = bz[r(1, #bz)]
			c.need = cc.boss.count
		else
			local zone = r(1, #cfg.zones)
			for _ = 1, #cfg.zones do
				if not usedZone[zone] then
					break
				end
				zone = zone % #cfg.zones + 1
			end
			c.zone = zone
			if pick == "kill" then
				local lo, hi, step = cc.kill.count[1], cc.kill.count[2], cc.kill.step
				c.need = lo + r(0, floor((hi - lo) / step)) * step
			else
				c.src = cc.source.list[r(1, #cc.source.list)]
				c.need = r(cc.source.count[1], cc.source.count[2])
			end
		end
		usedZone[c.zone] = true
		out[#out + 1] = c
	end
	return out
end

-- ev = {kind = "kill", zone} | {kind = "source", src} | {kind = "boss", zone}
function K.matchContract(c, ev)
	if not ev or c.kind ~= ev.kind then
		return false
	end
	if c.kind == "source" then
		return c.src == ev.src
	end
	return c.zone == tonumber(ev.zone)
end

-- progress of slot by n; true when it was finished by this call
function K.advance(e, slot, c, n)
	if e.done[slot] then
		return false
	end
	e.prog[slot] = min(c.need, (e.prog[slot] or 0) + (n or 1))
	if e.prog[slot] >= c.need then
		e.done[slot] = true
		return true
	end
	return false
end

-- ---------------------------------------------------------------- rewards
function K.rewardKind(cfg, winner, side, points)
	if not K.SIDES[side or ""] or (tonumber(points) or 0) < cfg.rewards.qualify then
		return nil
	end
	if winner == side then
		return "victory"
	end
	return "consolation"
end

function K.huntGold(curve, level)
	level = tonumber(level) or 0
	if level <= curve[1][1] then
		return curve[1][2]
	end
	for i = 2, #curve do
		local a, b = curve[i - 1], curve[i]
		if level <= b[1] then
			return a[2] + (b[2] - a[2]) * (level - a[1]) / (b[1] - a[1])
		end
	end
	return curve[#curve][2]
end

function K.chest(cfg, kind, goldPerHour)
	local c = cfg.rewards[kind]
	if not c then
		return nil
	end
	local orbs = {}
	for _, o in ipairs(c.orbs or {}) do
		orbs[#orbs + 1] = {id = o[1], n = o[2]}
	end
	return {kind = kind, tokens = c.tokens, gold = floor((tonumber(goldPerHour) or 0) * c.goldHours / 1000 + 0.5) * 1000,
		orbs = orbs}
end

-- rec = {won = {sky, hell}, joined = weeks qualified, weeks = weeks of the season so far, side}
function K.seasonAwards(cfg, rec)
	local s = cfg.rewards.season
	local weeks = max(1, tonumber(rec.weeks) or 1)
	local share = (tonumber(rec.joined) or 0) / weeks
	local out = {frame = "", title = "", wings = ""}
	for _, f in ipairs(s.frames) do
		if share >= f.share then
			out.frame = f.key
			break
		end
	end
	local won = rec.won or {}
	local ws, wh = tonumber(won.sky) or 0, tonumber(won.hell) or 0
	local best = ws > wh and "sky" or (wh > ws and "hell" or "")
	if best ~= "" and rec.side == best and share >= s.titleShare then
		out.title = s.titles[best]
		out.wings = s.wings[best]
	end
	out.best = best
	return out
end

-- unix time of the week turn that ends war season `season` (Monday cfg.dayHour after its last week)
function K.seasonEnd(cfg, season)
	local d = ChaosTimezone.date("*t", timeOfKey(cfg.epoch))
	return ChaosTimezone.time({year = d.year, month = d.month, day = d.day + 7 * cfg.seasonWeeks * (tonumber(season) or 1),
		hour = cfg.dayHour or 0, min = 0, sec = 0})
end

-- the awards of the finished war seasons (season < current) of one character.
-- weeks = settled weeks {{week, season, winner}}; mine = the character's weeks {{week, side, reward}} (reward ~= "": it
-- qualified that week). The side of a season is the side of the character's last qualified week in it (else its last
-- week). Returns a list by season: {season, side, title, wings, frame, best, joined, weeks}
function K.seasonResults(cfg, weeks, mine, current)
	current = tonumber(current) or 1
	local seasons, order = {}, {}
	for _, w in ipairs(weeks or {}) do
		local sn = tonumber(w.season) or K.season(cfg, w.week)
		if sn < current then
			local r = seasons[sn]
			if not r then
				r = {won = {sky = 0, hell = 0}, weeks = 0, joined = 0, set = {}, lastQ = 0, last = 0}
				seasons[sn] = r
				order[#order + 1] = sn
			end
			r.weeks = r.weeks + 1
			if r.won[w.winner or ""] then
				r.won[w.winner] = r.won[w.winner] + 1
			end
			r.set[tonumber(w.week) or 0] = true
		end
	end
	for _, m in ipairs(mine or {}) do
		local wk = tonumber(m.week) or 0
		local r = seasons[K.season(cfg, wk)]
		if r and r.set[wk] and K.SIDES[m.side or ""] then
			if wk >= r.last then
				r.last, r.lastSide = wk, m.side
			end
			if (m.reward or "") ~= "" then
				r.joined = r.joined + 1
				if wk >= r.lastQ then
					r.lastQ, r.side = wk, m.side
				end
			end
		end
	end
	table.sort(order)
	local out = {}
	for _, sn in ipairs(order) do
		local r = seasons[sn]
		local side = r.side or r.lastSide
		if side then
			local a = K.seasonAwards(cfg, {won = r.won, joined = r.joined, weeks = r.weeks, side = side})
			if a.frame ~= "" or a.title ~= "" then
				out[#out + 1] = {season = sn, side = side, title = a.title, wings = a.wings, frame = a.frame, best = a.best,
					joined = r.joined, weeks = r.weeks}
			end
		end
	end
	return out
end

-- the name plate titles of the season results: the side's title (with the frame's plate) when earned, else the frame's
-- own title. {key, text, frame, color, at}
function K.seasonTitles(cfg, results)
	local se = cfg.rewards.season
	local out = {}
	for _, r in ipairs(results or {}) do
		local text = r.title ~= "" and r.title or (se.frameTitles or {})[r.frame]
		if text and text ~= "" then
			out[#out + 1] = {key = "realmwar:" .. tostring(r.season), text = text, frame = (se.plates or {})[r.frame],
				color = r.title ~= "" and (se.colors or {})[r.side] or nil, at = K.seasonEnd(cfg, r.season)}
		end
	end
	return out
end

-- the exclusives the season results unlock (keys of exclusives_config.lua, source "realmwar"), each once
function K.seasonExclusives(cfg, results)
	local se = cfg.rewards.season
	local out, seen = {}, {}
	for _, r in ipairs(results or {}) do
		local key = r.wings ~= "" and (se.exclusives or {})[r.wings] or nil
		if key and not seen[key] then
			seen[key] = true
			out[#out + 1] = key
		end
	end
	return out
end

-- the Frontier Field queue (O864 phase 6): ctx = {on, level, side, tester, closed}. Returns side or nil, why:
-- "off" (the war is off), "level", "side" (no side yet), "tester" (a tester outside the closed test mode)
function K.fieldEntry(cfg, ctx)
	if not ctx.on then
		return nil, "off"
	end
	if (tonumber(ctx.level) or 0) < cfg.minLevel then
		return nil, "level"
	end
	if not K.SIDES[ctx.side or ""] then
		return nil, "side"
	end
	if ctx.tester and not ctx.closed then
		return nil, "tester"
	end
	return ctx.side
end

-- rows = {{name, points, side, tester}}: the top n without testers, by points then name
function K.top(rows, n)
	local list = {}
	for _, r in ipairs(rows or {}) do
		if not r.tester and (tonumber(r.points) or 0) > 0 then
			list[#list + 1] = r
		end
	end
	table.sort(list, function(a, b)
		if a.points ~= b.points then
			return a.points > b.points
		end
		return tostring(a.name) < tostring(b.name)
	end)
	local out = {}
	for i = 1, min(n or 10, #list) do
		local r = list[i]
		out[i] = {rank = i, name = r.name, side = r.side or "", points = r.points}
	end
	return out
end

-- ---------------------------------------------------------------- the window
local WHY = {level = "the level", season = "once a season", tokens = "not enough Conquest Tokens", side = "no side yet"}

-- ctx: lang, now, level, season (bool), side record `rec`, entry `e`, tokens, warSeason, score, last {week, winner},
-- zones = {[id] = {bar, owner, boss = {side, alive, respawnAt}}}, support, multiClient, contracts, buff = {until},
-- pending = list of chests, seasonRec
function K.payload(cfg, ctx)
	local lang, now = ctx.lang, ctx.now
	local rec = ctx.rec or K.newSide()
	local e = ctx.e or K.newEntry()
	local level = tonumber(ctx.level) or 0
	local side = rec.side or ""
	local data = {now = now, week = K.week(now, cfg), freezeAt = K.freezeAt(now, cfg), weekEndAt = K.nextWeek(now, cfg),
		frozen = K.frozen(now, cfg), minLevel = cfg.minLevel, level = level, canJoin = level >= cfg.minLevel,
		season = ctx.season and true or false, side = side}
	local left = K.changesLeft(cfg, rec, ctx.warSeason)
	local why = ""
	if level < cfg.minLevel then
		why = "level"
	elseif side == "" then
		why = "side"
	elseif left <= 0 then
		why = "season"
	elseif (tonumber(ctx.tokens) or 0) < cfg.change.tokens then
		why = "tokens"
	end
	data.change = {cost = cfg.change.tokens, tokens = tonumber(ctx.tokens) or 0, used = left <= 0, pending = rec.pending or "",
		ok = why == "", why = why ~= "" and T(lang, WHY[why]) or ""}
	local sc = ctx.score or K.score(cfg, {}, "")
	data.score = {sky = {points = sc.sky.points, active = sc.sky.active, avg = sc.sky.avg, bonus = sc.sky.bonus},
		hell = {points = sc.hell.points, active = sc.hell.active, avg = sc.hell.avg, bonus = sc.hell.bonus}, leader = sc.leader}
	data.last = {week = ctx.last and ctx.last.week or 0, winner = ctx.last and ctx.last.winner or ""}
	data.zones = {}
	for _, z in ipairs(cfg.zones) do
		local zs = (ctx.zones or {})[z.id] or {}
		local row = {id = z.id, name = T(lang, z.name), bar = zs.bar or 0, owner = zs.owner or "", lvl = {z.lvl[1], z.lvl[2]}}
		if z.boss and zs.boss and zs.boss.side then
			row.boss = {name = T(lang, K.bossName(cfg, zs.boss.side)), side = zs.boss.side, alive = zs.boss.alive and true or false,
				respawnAt = zs.boss.respawnAt or 0}
		end
		data.zones[#data.zones + 1] = row
	end
	data.support = tonumber(ctx.support) or 0
	local zp = {}
	for id, v in pairs(e.zones or {}) do
		zp[tostring(id)] = v
	end
	data.me = {points = e.points or 0, cap = cfg.weekCap, today = e.dayAct or 0, dayMult = K.drMult(cfg, e.dayAct or 0),
		qualify = cfg.rewards.qualify, zonePoints = zp, multiClient = ctx.multiClient and true or false}
	data.contracts = {}
	if side ~= "" and level >= cfg.minLevel then
		for _, c in ipairs(ctx.contracts or {}) do
			data.contracts[#data.contracts + 1] = {slot = c.slot, zone = c.zone, kind = c.kind, label = K.contractLabel(cfg, c, lang),
				need = c.need, have = (e.prog or {})[c.slot] or 0, done = (e.done or {})[c.slot] and true or false, points = c.points}
		end
	end
	local buff = ctx.buff or {}
	data.rewards = {buff = {active = (tonumber(buff["until"]) or 0) > now, ["until"] = tonumber(buff["until"]) or 0,
		xp = floor(cfg.rewards.buff.xp * 100 + 0.5), loot = floor(cfg.rewards.buff.loot * 100 + 0.5)},
		pending = ctx.pending or {}}
	local sr = ctx.seasonRec or {won = {sky = 0, hell = 0}, joined = 0, weeks = 0, side = side}
	local aw = K.seasonAwards(cfg, sr)
	data.rewards.season = {won = {sky = (sr.won or {}).sky or 0, hell = (sr.won or {}).hell or 0}, joined = sr.joined or 0,
		weeks = sr.weeks or 0, frame = aw.frame, title = aw.title ~= "" and T(lang, aw.title) or ""}
	return data
end
