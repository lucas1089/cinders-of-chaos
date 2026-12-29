-- Run from the server/ folder: luajit tests/slaughter_test.lua (and lua5.3; CI runs both)
-- Slaughtering Grounds (O1177, slaughter_config.lua, slaughter_core.lua, slaughter.lua): the config, the opcode, the
-- waves (level, floor, count, gates, bosses, every wave harder), the curses (cards, caps, offers), the experience, the
-- share after a fall, the ladders; then slaughter.lua on a mocked engine: a group enters, waves come from four gates, the
-- loot is swept into the locked bags, the rest, a curse, a stop, a fall, a logout, the clocks, the pay and the results.
local n = 0
setmetatable(_G, {__index = function(t, k)
	if type(k) == "string" and k:match("^[A-Z_0-9]+$") then n = n + 1; rawset(t, k, n); return n end
end})
dofile("data/scripts/chaos/chaos_constants.lua")
dofile("data/scripts/chaos/i18n_core.lua")
dofile("data/scripts/chaos/infinitytower_balance_core.lua")
ChaosTowerBalance = dofile("data/scripts/chaos/infinitytower_balance_config.lua")
local B, BC = ChaosTowerBalanceCore, ChaosTowerBalance
local cfg = dofile("data/scripts/chaos/slaughter_config.lua")
local S = dofile("data/scripts/chaos/slaughter_core.lua")

local checks, fails = 0, 0
local function ok(cond, what)
	checks = checks + 1
	if not cond then
		fails = fails + 1
		print("FAIL " .. what)
	end
end
local function eq(a, b, what)
	ok(a == b, what .. ": " .. tostring(a) .. " ~= " .. tostring(b))
end
local function lcg(seed)
	return function(a, b)
		seed = (seed * 16807) % 2147483647
		local lo, hi = b and a or 1, b or a
		return lo + seed % (hi - lo + 1)
	end
end

-- ------------------------------------------------------------------ the rules
eq(ChaosOpcodes.slaughter, 135, "opcode")
for name, op in pairs(ChaosOpcodes) do
	ok(name == "slaughter" or op ~= 135, "opcode 135 also used by " .. name)
end
for _, op in ipairs({1, 67, 73, 89, 91, 92, 99, 106, 107, 136, 181, 201, 202, 144, 145, 146, 210, 212, 213, 230, 246}) do
	ok(op ~= 135, "135 is a reserved opcode")
end
eq(cfg.bossEvery, 10, "a boss every ten waves (owner 2026-12-26)")
eq(cfg.restEvery, 5, "a stop or a curse every five waves (owner 2026-12-26)")
eq(cfg.keepStop, 1.0, "a stop keeps all")
eq(cfg.keepFall, 0.5, "a fall keeps half")
eq(cfg.maxPlayers, 4, "groups of up to four")
eq(cfg.offerCount, 3, "one of three curses")
eq(#cfg.rarities, 4, "four rarities")
ok(math.floor(cfg.inner / 2) <= 11, "a gate is inside the range in which the engine keeps a monster awake")

local none = S.mods(cfg, {})
for _, level in ipairs({100, 300, 800, 1500, 2500}) do
	local lastHp, lastBoss = 0, 0
	for wave = 1, 60 do
		local p = S.plan(cfg, B, BC, level, wave, 1, none, lcg(wave * 17 + 3))
		local gates, m = {}, nil
		for _, s in ipairs(p.spawns) do
			if s.boss then
				ok(s.health > lastBoss, string.format("level %d wave %d: the boss is tougher than the one before", level, wave))
				lastBoss = s.health
				ok(s.damage > 0 and s.health < 2000000000 * 3, "a sane boss")
			else
				gates[s.gate], m = (gates[s.gate] or 0) + 1, s
			end
		end
		eq(p.boss, wave % 10 == 0, "boss waves")
		ok(gates[1] and gates[2] and gates[3] and gates[4], string.format("level %d wave %d: monsters at the four gates", level, wave))
		ok(m.health > lastHp, string.format("level %d wave %d: tougher than the wave before (%d, %d)", level, wave, m.health, lastHp))
		lastHp = m.health
	end
	local solo, four = S.plan(cfg, B, BC, level, 10, 1, none, lcg(5)), S.plan(cfg, B, BC, level, 10, 4, none, lcg(5))
	ok(four.spawns[1].health > solo.spawns[1].health * 2, "a group's boss has more health")
	ok(#S.plan(cfg, B, BC, level, 3, 4, none, lcg(5)).spawns > #S.plan(cfg, B, BC, level, 3, 1, none, lcg(5)).spawns, "a group meets more monsters")
end
for _, l in ipairs({1, 100, 101, 540, 2200, 2213, 9000}) do
	local f = S.floorOf(B, BC, l)
	ok(f == 1 or B.level(BC, f) <= l, "the floor is not above the level " .. l)
	ok(B.level(BC, f + 1) > l or f == 1 and l <= 100, "nor is the next one under it " .. l)
end

-- curses
local seen = {}
for _, c in ipairs(cfg.curses) do
	ok(not seen[c.key], "one curse a key")
	seen[c.key] = true
	ok(c.side == "monster" or c.side == "player", "side of " .. c.key)
	for r = 1, 4 do
		local card = S.card(cfg, c, r)
		ok(card.xp > 0 and card.loot > 0, "every curse pays")
		if r > 1 then
			local low = S.card(cfg, c, r - 1)
			ok(card.value > low.value and card.xp > low.xp and card.loot > low.loot, c.key .. ": a rarer curse is heavier and pays more")
		end
		local m = S.mods(cfg, {{key = c.key, rarity = r}})
		eq(m[c.kind], card.value, c.key .. " counts")
	end
end
local all = {}
for _, c in ipairs(cfg.curses) do
	for _ = 1, 5 do
		all[#all + 1] = {key = c.key, rarity = 4}
	end
end
local top = S.mods(cfg, all)
eq(top.xp, cfg.maxXp, "experience cap")
eq(top.loot, cfg.maxLoot, "loot cap")
eq(top.healing, cfg.kindCap.healing, "healing cap")
eq(top.dealt, cfg.kindCap.dealt, "damage cap")
local plain = S.plan(cfg, B, BC, 800, 7, 1, none, lcg(9))
local hard = S.plan(cfg, B, BC, 800, 7, 1, S.mods(cfg, {{key = "horde", rarity = 4}, {key = "vigor", rarity = 2}, {key = "frailty", rarity = 3}}), lcg(9))
ok(#hard.spawns > #plain.spawns, "the horde is bigger")
ok(hard.spawns[1].health > plain.spawns[1].health * 1.17, "vigor")
ok(hard.spawns[1].damage > plain.spawns[1].damage * 1.14, "frailty")
local rng, byRarity = lcg(11), {{0, 0, 0, 0}, {0, 0, 0, 0}}
for i = 1, 4000 do
	local late = i % 2 + 1
	local o = S.offer(cfg, late == 1 and 1 or 9, rng)
	eq(#o, 3, "three cards")
	ok(o[1].key ~= o[2].key and o[1].key ~= o[3].key and o[2].key ~= o[3].key, "three kinds")
	byRarity[late][o[1].rarity] = byRarity[late][o[1].rarity] + 1
end
ok(byRarity[1][4] < byRarity[2][4], "later rests offer more legendary curses")
ok(byRarity[1][1] > byRarity[1][2] and byRarity[1][2] > byRarity[1][3], "a common curse is the usual one at first")

-- the gifts: an item on every card
eq(#cfg.gift.odds, #cfg.rarities, "odds for every rarity")
for r, row in ipairs(cfg.gift.odds) do
	eq(row.rare + row.legendary + row.set + row.unique, 100, "the odds of rarity " .. r .. " add up")
	ok(r == 1 or row.unique > cfg.gift.odds[r - 1].unique and row.rare < cfg.gift.odds[r - 1].rare, "a rarer curse has the better item")
end
local pool = {gear = {{id = 1}, {id = 2}, {id = 3}, {id = 4}}, set = {{id = 11}}, unique = {{id = 21}, {id = 22}}, own = {{id = 31}}}
local kinds, ids = {}, {}
rng = lcg(23)
for _ = 1, 20000 do
	local k, e = S.gift(cfg, 4, pool, nil, rng)
	kinds[k], ids[e.id] = (kinds[k] or 0) + 1, (ids[e.id] or 0) + 1
end
ok(math.abs(kinds.unique / 200 - 10) < 1 and math.abs(kinds.set / 200 - 24) < 1.5 and not kinds.rare, "the odds of a legendary curse")
ok(math.abs(ids[31] / kinds.unique - 0.5) < 0.05, "half of the uniques are the grounds' own")
local used = {}
for _ = 1, 4 do
	local _, e = S.gift(cfg, 1, {gear = pool.gear}, used, rng)
	ok(e, "a piece while one is left")
end
eq(S.gift(cfg, 1, {gear = pool.gear}, used, rng), nil, "never the same item on two cards")
eq((S.gift({gift = {odds = {{rare = 0, legendary = 0, set = 0, unique = 100}}, own = 50}}, 1, {gear = pool.gear}, nil, rng)), "legendary", "without a unique or a set piece: the next lower kind")
-- the pace: a unique for every 25 rests at first and never more often than every 10 (a rest is about 50 monsters)
for rest, row in ipairs(cfg.weights) do
	local none1, total = 0, 0
	for _, w in ipairs(row) do total = total + w end
	for r, w in ipairs(row) do none1 = none1 + w / total * (1 - cfg.gift.odds[r].unique / 100) end
	local any = 1 - none1 ^ cfg.offerCount
	ok(any > 0.01 and any < 0.10, string.format("rest %d: a unique on one of the cards %.1f%%", rest, any * 100))
end

-- experience: never more than hunting before curses, and waiting pays nothing
eq(S.xp(cfg, 6000, 10, false, none), 800, "ten seconds")
eq(S.xp(cfg, 6000, 500, false, none), S.xp(cfg, 6000, cfg.xpSeconds, false, none), "waiting pays nothing")
ok(S.xp(cfg, 6000, 60, true, none) > S.xp(cfg, 6000, 60, false, none), "a boss wave counts longer")
ok(S.xp(cfg, 6000, 60, true, none) <= 6000, "at most a hunt")

-- the share after a fall
local bag = {}
for i = 1, 40 do
	bag[i] = {id = i, n = i % 2 == 0 and 11 or 1, c = "plain", r = 0}
end
local kept, gold = S.share(bag, 1001, 1, lcg(3))
ok(kept == bag and gold == 1001, "a stop keeps everything")
kept, gold = S.share(bag, 1001, 0.5, lcg(3))
eq(gold, 500, "half of the gold")
local singles, stacks = 0, 0
for _, e in ipairs(kept) do
	if e.n == 1 then
		singles = singles + 1
	else
		stacks = stacks + 1
		ok(e.n == 5 or e.n == 6, "half of a stack")
	end
end
eq(singles, 10, "half of the single pieces")
eq(stacks, 20, "every stack")
eq(bag[2].n, 11, "the bag itself is not changed")

-- ladders
local rows = {{name = "A", wave = 12, time = 500, run = "r1"}, {name = "B", wave = 12, time = 500, run = "r1"}, {name = "C", wave = 15, time = 900, run = "r2"},
	{name = "D", wave = 12, time = 400, run = "r3"}, {name = "E", wave = 0, time = 0, run = ""}}
local board = S.board(rows, "wave", 10)
eq(#board, 3, "a group is one line, no result none")
eq(board[1].name .. board[2].name .. board[3].name, "CDA", "more waves first, then the shorter time")
board = S.board({{name = "A", wave = 20, time = 900}, {name = "B", wave = 20, time = 700}, {name = "C", wave = 20, time = 0}}, "time", 1)
eq(#board, 1, "limit and no zero time")
eq(board[1].name, "B", "the shortest time")

-- ------------------------------------------------------------------ the engine file on a mocked game
local registry, clock, queue = {}, 1000000, {}
os.time = function() return clock end
local function factory()
	return function(name) local o = {name = name}; function o:register() registry[name] = o end function o:type() end return o end
end
CreatureEvent, GlobalEvent = factory(), factory()
function addEvent(fn, ms, ...) queue[#queue + 1] = {fn = fn, at = clock * 1000 + ms, args = {n = select("#", ...), ...}, i = #queue} return #queue end
local function advance(seconds)
	local limit = (clock + seconds) * 1000
	while true do
		local at
		for i, e in ipairs(queue) do
			if e.at <= limit and (not at or e.at < queue[at].at) then at = i end
		end
		if not at then break end
		local e = table.remove(queue, at)
		clock = math.max(clock, math.floor(e.at / 1000))
		e.fn((table.unpack or unpack)(e.args, 1, e.args.n))
	end
	clock = limit / 1000
end
local PM = {__index = {getDistance = function(a, b) return math.max(math.abs(a.x - b.x), math.abs(a.y - b.y)) end, sendMagicEffect = function() end}}
Position = function(x, y, z) return setmetatable({x = x, y = y, z = z}, PM) end
local tiles, monsters, players, nextId = {}, {}, {}, 5000
local function key(p) return p.x .. ":" .. p.y .. ":" .. p.z end
local function newTile()
	local t = {items = {}}
	function t:getGround() return self.ground end
	function t:getItemById(id) for _, i in ipairs(self.items) do if i.id == id then return i end end end
	function t:getItems() local o = {} for i, v in ipairs(self.items) do o[i] = v end return o end
	function t:getCreatures() local o = {} for _, m in pairs(monsters) do if m.tile == self then o[#o + 1] = m end end return o end
	return t
end
Game = {}
function Game.createTile(p) tiles[key(p)] = tiles[key(p)] or newTile() return tiles[key(p)] end
function Tile(p) return tiles[key(p)] end
function Game.createItem(id, _, p)
	local t = p and tiles[key(p)]
	if t then
		local item = {id = id}
		function item:remove() if t.ground == self then t.ground = nil end for i, v in ipairs(t.items) do if v == self then table.remove(t.items, i) end end end
		if t.ground then t.items[#t.items + 1] = item else t.ground = item end
	end
	return true
end
local spawnedAt = {}
Chaos.createMonsterNamed = function(name, p, _, _, _, level)
	nextId = nextId + 1
	local m = {id = nextId, name = name, level = level, tile = tiles[key(p)], pos = p, events = {}, speed = 200}
	function m:getId() return self.id end function m:isMonster() return true end function m:registerEvent(e) self.events[e] = true end
	function m:getPosition() return self.pos end function m:getTarget() return self.target end function m:selectTarget(t) self.target = t end
	function m:getBaseSpeed() return 200 end function m:changeSpeed(d) self.speed = self.speed + d end function m:remove() monsters[self.id] = nil end
	monsters[m.id] = m
	spawnedAt[#spawnedAt + 1] = p
	return m
end
function Monster(id) return monsters[id] end
function Player(id) return players[id] end
local dressed, released = {}, {}
ChaosTowerRun = {dress = function(m, s, f) dressed[m:getId()] = {spawn = s, floor = f} end, release = function(id) released[id] = true end}
EventCallback = {register = function(self, index) registry.drop, registry.dropIndex = self.onDropLoot, index end}
ItemType = function(id) return {getName = function() return "item " .. id end, getClientId = function() return id end} end
Chaos.giveItem = function(p, id, c) p.got[id] = (p.got[id] or 0) + c return c end
Chaos.heal = function(p) p.healed = (p.healed or 0) + 1 end
Chaos.t = function(_, text, ...) return select("#", ...) > 0 and string.format(text, ...) or text end
local sent = {}
json = {encode = function(t) return t end, decode = function(t) return t end}
Chaos.sendChunked = function(p, op, t) eq(op, 135, "sent on the opcode") sent[p.id] = sent[p.id] or {} sent[p.id][t.action] = t.data end
Chaos.decode = function(t) return t end
ChaosItemPrices = {sellPrice = function(item) return item.price or 0 end}
ChaosAutoSell = {sellable = function(item) return (item.price or 0) > 0 end}
ChaosItemCodec = {isPlain = function(i) return not i.attr.rarity and not i.attr.chaos_unique end, encode = function(i) return "attrs", i.id .. "/" .. (i.attr.rarity or 0) end,
	decode = function(id, _, _, d) return {made = id, data = d} end}
ChaosRiftConfig = {}
-- the gifts: one unique, one of the grounds, one of a later season, one set piece and two bases a Warrior may wear
ChaosLoot = {uniqueList = function() return {{id = 9001, name = "Own Ring", level = 700, grounds = true, bossOnly = true}, {id = 9002, name = "Old Blade", level = 790},
	{id = 9003, name = "Boss Only", level = 790, bossOnly = true}, {id = 9004, name = "Too Low", level = 100}, {id = 9005, name = "Not Yet", level = 810, grounds = true, bossOnly = true},
	{id = 9006, name = "Set Helm", level = 600, set = "embers"}, {id = 9007, name = "Mystic Hood", level = 700}, {id = 9008, name = "Next Season", level = 700, season = 2}} end}
ChaosSeason = {uniqueBlocked = function() return true end}
ChaosUniqueSpecs = {[9007] = {equip = {level = 700, vocations = {"Mystic"}}}}
dofile("data/lib/chaos_unique_equip.lua")
Chaos.gambleConfig = {stock = {order = {"ring", "helmet"}}}
ChaosGambleCore = {candidates = function(_, slot) return slot == "ring" and {{id = 8001, lv = 780}, {id = 8002, lv = 700}} or {{id = 8003, lv = 700}} end,
	setCandidates = function(_, slot) return slot == "helmet" and {{id = 8101, lv = 500}, {id = 8102, lv = 40}} or {} end}
ChaosGamble = {canUseFor = function() return function() return true end end, setEntries = function() return {} end, rules = function() return {[9002] = {level = 100, vocs = {warrior = true}}} end, kindOf = function() end}
local function gem(id, attr)
	local i = {id = id, attr = attr}
	function i:getName() return "gift " .. id end function i:getCustomAttribute(k) return self.attr[k] end
	return i
end
do
	local tileItem = Game.createItem
	function Game.createItem(id, c, p) if p then return tileItem(id, c, p) end return gem(id, {}) end
end
function ChaosMakeUnique(i) i.attr.chaos_unique = 1 return true end
local ilvls = {}
ChaosCrafting = {createItem = function(id, r, l) ilvls[#ilvls + 1] = l return gem(id, {rarity = r}) end}
ChaosItemMods = {sourceLevel = function(s) return math.min(150, math.floor(s.monsterLevel / 10)) end}
ChaosItemTooltip = {build = function(i) return {name = "tip " .. i.id} end}
ChaosRiftCore = {expRatePerMinute = function() return 6000 end}
ChaosTower = {currentSeason = function() return 3 end}
-- the two tables
local best, pending, pid = {}, {}, 0
db = {escapeString = function(s) return s end}
local lastItems
function db.query(sql)
	if type(sql) ~= "string" then return true end
	if sql:find("^INSERT INTO `chaos_slaughter_pending`") then
		local p, w, k, g = sql:match("VALUES %((%d+), (%d+), (%d+), (%d+)")
		pid = pid + 1
		pending[#pending + 1] = {id = pid, player_id = tonumber(p), wave = tonumber(w), keep = tonumber(k), gold = tonumber(g), items = lastItems,
			created_at = tonumber((sql:match("ITEMS, (%d+)")) or sql:match(", (%d+)%)$")), held = sql:find("`held`", 1, true) and 1 or 0}
	elseif sql:find("^UPDATE `chaos_slaughter_pending`") then -- the copy of a rest: written again, turned into the pay, or released
		local p = tonumber(sql:match("WHERE `player_id` = (%d+) AND `held` = 1$"))
		for _, r in ipairs(pending) do
			if r.player_id == p and r.held == 1 then
				for _, k in ipairs({"wave", "keep", "gold", "created_at", "held"}) do r[k] = tonumber(sql:match("`" .. k .. "` = (%d+)[, ].*WHERE")) or r[k] end
				if sql:find("ITEMS", 1, true) then r.items = lastItems end
			end
		end
	elseif sql:find("^DELETE FROM `chaos_slaughter_pending` WHERE `player_id`") then
		local p = tonumber(sql:match("`player_id` = (%d+) AND `held` = 1$"))
		for i = #pending, 1, -1 do if pending[i].player_id == p and pending[i].held == 1 then table.remove(pending, i) end end
	elseif sql:find("^DELETE FROM `chaos_slaughter_pending`") then
		local id = tonumber(sql:match("`id` = (%d+)"))
		for i, r in ipairs(pending) do if r.id == id then table.remove(pending, i) break end end
	elseif sql:find("^INSERT IGNORE") then
		local se, p, m = sql:match("VALUES %((%d+), (%d+), (%d+)%)")
		eq(se, "3", "the tower's season")
		best[p .. ":" .. m] = best[p .. ":" .. m] or {player_id = tonumber(p), wave = 0, wave_time = 0, mark_time = 0, runs = 0}
	elseif sql:find("^UPDATE `chaos_slaughter`") then
		local p, m = sql:match("`player_id` = (%d+) AND `mode` = (%d+)")
		local r = best[p .. ":" .. m]
		r.runs = r.runs + 1
		r.wave = tonumber(sql:match("`wave` = (%d+)")) or r.wave
		r.wave_time = tonumber(sql:match("`wave_time` = (%d+)")) or r.wave_time
		r.wave_team = sql:match("`wave_team` = ([^`]-),? ?`") or sql:match("`wave_team` = (.-) WHERE") or r.wave_team
		r.mark_time = tonumber(sql:match("`mark_time` = (%d+)")) or r.mark_time
	end
	return true
end
-- the encoded items reach the row as the table itself (json is the identity here; string.format needs a text)
local realEncode = json.encode
json.encode = function(t) if t.action == nil then lastItems = {} for i, e in ipairs(t) do lastItems[i] = {id = e.id, n = e.n, c = e.c, d = e.d} end return "ITEMS" end return realEncode(t) end
Chaos.select = function(sql)
	local out = {}
	if sql:find("chaos_slaughter_pending", 1, true) then
		local p = tonumber(sql:match("`player_id` = (%d+)"))
		for _, r in ipairs(pending) do if r.player_id == p and (r.held or 0) == 0 then out[#out + 1] = r end end
	elseif sql:find("`player_id` = (%d+) AND `mode` = (%d+)") then
		local p, m = sql:match("`player_id` = (%d+) AND `mode` = (%d+)")
		out[1] = best[p .. ":" .. m]
	end
	return out
end
Chaos.instances, Chaos.instanceOrder = {}, {}
Chaos.isMultiClient, Chaos.mcReport, Chaos.mcGroupNote, ChaosTesters, ChaosInstanceLimits, ChaosAntibot = nil, nil, nil, nil, nil, nil
Chaos.isTester = function(p) return p.tester end

local function newPlayer(id, name, level)
	local p = {id = id, name = name, level = level, pos = Position(100 + id, 100, 7), hp = 100, bank = 0, exp = 0, got = {}, made = {}, events = {}, msgs = {}}
	function p:getId() return self.id end function p:getGuid() return self.id end function p:getName() return self.name end
	function p:getVocation() return {getName = function() return "Warrior" end, getId = function() return 1 end} end
	function p:getLevel() return self.level end function p:getParty() return self.party end function p:getPosition() return self.pos end
	function p:teleportTo(q) self.pos = q end function p:registerEvent(e) self.events[e] = true end function p:unregisterEvent(e) self.events[e] = nil end
	function p:sendTextMessage(_, t) self.msgs[#self.msgs + 1] = t end function p:sendCancelMessage(t) self.cancel = t end function p:getCondition() return self.fight end
	function p:getHealth() return self.hp end function p:getMaxHealth() return 100 end function p:getMaxMana() return 50 end function p:addMana() end
	function p:getBankBalance() return self.bank end function p:setBankBalance(v) self.bank = v end function p:addExperience(v) self.exp = self.exp + v end
	function p:addItemEx(i) self.made[#self.made + 1] = i return RETURNVALUE_NOERROR end function p:getInbox() end function p:sendExtendedOpcode() end
	p.st = {}
	function p:getStorageValue(k) return self.st[k] or -1 end function p:setStorageValue(k, v) self.st[k] = v end
	function p:save() return true end
	function p:getTown() return {getTemplePosition = function() return Position(1, 1, 7) end} end
	players[id] = p
	return p
end
local function partyOf(leader, ...)
	local members = {...}
	local party = {getLeader = function() return leader end, getMembers = function() return members end}
	leader.party = party
	for _, m in ipairs(members) do m.party = party end
end
local function newItem(id, count, attr, price)
	local i = {id = id, n = count, attr = attr or {}, price = price}
	function i:getId() return self.id end function i:getCount() return self.n end function i:getCustomAttribute(k) return self.attr[k] end
	function i:getType() return {isStackable = function() return self.id < 100 or self.id == 2148 or self.id == 2160 end} end
	return i
end
local function newCorpse(items)
	local c = {items = items}
	function c:getSize() return #self.items end function c:getItem(i) return self.items[i + 1] end
	for _, i in ipairs(items) do i.remove = function(self) for k, v in ipairs(c.items) do if v == self then table.remove(c.items, k) end end end end
	return c
end

dofile("data/scripts/chaos/slaughter.lua")
local X = ChaosSlaughter
local conf = ChaosSlaughterConfig
registry.ChaosSlaughterStartup.onStartup()

-- the SQL file and the statements the script runs are the same
do
	local text = io.open("sql/chaos_slaughter.sql"):read("*a"):gsub("%-%-[^\n]*\n", ""):gsub("%s+", " ")
	for _, sql in ipairs(X.tables) do
		ok(text:find((sql:gsub("%s+", " ")), 1, true) ~= nil, "sql/chaos_slaughter.sql holds " .. sql:sub(1, 60))
	end
	eq(#X.tables, 3, "two tables and the column of the copies")
end

local function ask(p, action, data) registry.ChaosSlaughterExtended.onExtendedOpcode(p, 135, {action = action, data = data}) end
local function kill(m, items, keepAlive)
	registry.ChaosSlaughterMonster.onDeath(m)
	registry.drop(m, newCorpse(items or {}))
	if not keepAlive then monsters[m.id] = nil end
end
local function living() local o = {} for _, m in pairs(monsters) do o[#o + 1] = m end table.sort(o, function(a, b) return a.id < b.id end) return o end
local function clearWave(items) for _, m in ipairs(living()) do kill(m, items and items() or nil) end advance(1) end

ok(registry.dropIndex > 1.7 and registry.dropIndex < 2, "the sweep runs after the loot layer and before any autoloot")

local a, b, low = newPlayer(1, "Ada", 800), newPlayer(2, "Bo", 700), newPlayer(3, "Cy", 50)
partyOf(a, b, low)
ask(b, "enter")
eq(X.isInside(b), false, "only the leader starts")
ask(a, "enter")
eq(X.isInside(a), false, "a member under the level stops the group")
ok(a.cancel:find("Cy", 1, true) ~= nil, "and is named")
partyOf(a, b)
local home = a.pos
ask(a, "enter")
ok(X.isInside(a) and X.isInside(b), "the group is inside")
ok(X.inArena(a.pos) and X.inArena(b.pos), "in the arena")
eq(sent[1].hud.st, "wait", "the gates are closed")
ask(a, "enter")
eq(X.active(), 1, "no second run")
advance(conf.startDelay)
local run = X.live.runOf[1]
eq(run.wave, 1, "wave 1")
eq(run.level, 800, "the highest level of the group")
local gates = {}
for _, p in ipairs(spawnedAt) do gates[p.x .. ":" .. p.y] = true end
local sides = {}
for _, p in ipairs(spawnedAt) do
	local dx, dy = p.x - conf.arenaBase.x, p.y - conf.arenaBase.y
	sides[dy == 1 and "n" or dy == conf.inner and "s" or dx == 1 and "w" or dx == conf.inner and "e" or "?"] = true
end
ok(sides.n and sides.s and sides.w and sides.e and not sides["?"], "from the four gates")
advance(1)
for _, m in ipairs(living()) do ok(m.target ~= nil, "every monster walks to a player") ok(dressed[m.id] ~= nil, "made a tower monster") end

-- the loot is locked
local first = living()
kill(first[1], {newItem(2160, 2), newItem(50, 4), newItem(500, 1, {rarity = 1}, 300), newItem(501, 1, {rarity = 5}), newItem(502, 1, {}, 40)})
eq(a.bank + b.bank, 0, "no gold in a bank")
local e1 = run.players[1]
eq(e1.gold, 20000 + 300 + 40, "coins and what is sold are the bag's gold")
eq(#e1.bag, 2, "a stack and the Legendary piece")
kill(first[2], {newItem(50, 3)})
eq(run.players[2].bag[1].n, 3, "the next corpse is the next player's")
kill(first[3], {newItem(50, 3)})
eq(e1.bag[1].id == 50 and e1.bag[1].n or e1.bag[2].n, 7, "copies of a plain thing are one line")
kill(first[1], nil, true)
eq(run.total - run.remaining, 3, "a monster counts once")
clearWave()
eq(run.cleared, 1, "wave 1 cleared")
ok(a.exp > 0 and b.exp == a.exp, "both get the experience of the wave")
for w = 2, 5 do
	advance(conf.nextDelay)
	eq(run.wave, w, "wave " .. w)
	clearWave()
end
eq(run.state, "rest", "a rest after five waves")
eq(a.healed, 1, "healed at the rest")
eq(#sent[1].rest.offers, 3, "three curses")
eq(sent[1].rest.lead, true, "the leader chooses")
eq(sent[2].rest.lead, false, "the other one does not")
eq(sent[1].rest.best[1].r, 5, "the best piece first")
local gifts, mineIds = {}, {}
for i = 1, 3 do
	local g = sent[1].rest.offers[i].item
	ok(g and g.id > 0 and #g.name > 0 and g.tip and g.tip.name == "tip " .. g.id, "card " .. i .. " shows its item with the whole tooltip")
	ok(not mineIds[g.id], "three different items")
	gifts[i], mineIds[g.id] = g, true
	ok(sent[2].rest.offers[i].item, "the other player has one of his own")
end
local poolA = X.giftPool(a)
local function list(l) local o = {} for i, e in ipairs(l) do o[i] = e.id end table.sort(o) return table.concat(o, ",") end
eq(list(poolA.own), "9001", "the grounds' own uniques of the level")
eq(list(poolA.unique), "9002", "no boss unique, none of another season, class or level")
eq(list(poolA.set), "8101,9006", "set pieces of both kinds, none far below the level")
eq(list(poolA.gear), "8001,8002,8003", "the bases of the Gambler")
local bagBefore, bagB = #run.players[1].bag, #run.players[2].bag
ask(b, "take", {i = 1})
eq(#run.taken, 0, "only the leader takes a curse")
ask(a, "take", {i = 9})
eq(#run.taken, 0, "no such card")
ask(a, "take", {i = 2})
eq(#run.taken, 1, "one curse taken")
eq(run.taken[1].key, sent[1].rest.offers[2].k, "the chosen one")
ok(run.mods.xp > 0 and run.mods.loot > 0, "and it pays")
eq(#run.players[1].bag, bagBefore + 1, "the item of the card is locked in")
eq(run.players[1].bag[bagBefore + 1].id, gifts[2].id, "the one that was shown")
eq(run.players[1].bag[bagBefore + 1].r, gifts[2].r, "with its rarity")
eq(#run.players[2].bag, bagB + 1, "each player gets his own")
eq(run.players[1].gifts, nil, "the other two are gone")
ask(a, "take", {i = 1})
eq(#run.taken, 1, "once a rest")
for w = 6, 10 do advance(conf.nextDelay) eq(run.wave, w, "wave " .. w) if w == 10 then ok(dressed[living()[1].id].spawn.boss, "a boss at wave 10") end clearWave() end
eq(run.state, "rest", "the second rest")

-- one stops, the other goes on
ask(b, "stop")
eq(X.isInside(b), false, "Bo is out")
eq(b.pos.x, 102, "where he came in")
eq(sent[2].done.keep, 100, "with everything")
eq(b.got[50], nil, "the bag is on its way")
advance(3)
eq(b.got[50], 3, "and given")
eq(#pending, 1, "the row is gone, Ada's copy stays")
eq(best["2:1"].wave, 10, "his result on the group ladder")
ok(best["2:1"].wave_team:find("Ada, Bo", 1, true) ~= nil, "with the team")
ok(X.isInside(a) and run.state == "rest", "Ada still chooses")
ask(a, "take", {i = 1})
advance(conf.nextDelay)
-- a fall: half of it, the engine moves the dead
kill(living()[1], {newItem(2160, 1)})
local bagGold = run.players[1].gold
a.hp = 0
registry.ChaosSlaughterDeath.onDeath(a)
eq(X.active(), 0, "the run is over")
eq(#living(), 0, "the arena is empty")
eq(X.inArena(a.pos), true, "a dead character is not moved by the script")
eq(pending[1].gold, math.floor(bagGold / 2), "half of the gold")
advance(3)
eq(a.bank, 0, "nothing is given to a dead character")
a.hp, a.pos = 100, home
registry.ChaosSlaughterLogin.onLogin(a)
advance(3)
eq(a.bank, math.floor(bagGold / 2), "given at the next login")
eq(best["1:1"].wave, 10, "the cleared waves count")

-- solo: nobody answers at a rest
a.party = nil
a.bank = 0
ask(a, "enter")
run = X.live.runOf[1]
advance(conf.startDelay)
kill(living()[1], {newItem(2160, 1)})
clearWave()
for _ = 2, 5 do advance(conf.nextDelay) clearWave() end
advance(conf.restTime)
eq(X.isInside(a), false, "no answer is a stop")
advance(3)
eq(a.bank, 10000, "with all the gold")
eq(best["1:0"].wave, 5, "the solo ladder")

-- a wave out of time is a fall; a second result only when it is better
ask(a, "enter")
advance(conf.startDelay)
kill(living()[1], {newItem(2160, 1)})
a.bank = 0
clearWave()
advance(conf.nextDelay)
advance(conf.waveTime)
eq(X.isInside(a), false, "out of time")
advance(3)
eq(a.bank, 5000, "half")
eq(best["1:0"].wave, 5, "a worse run does not replace the best")
eq(best["1:0"].runs, 2, "but counts")

-- the Leave button in a wave and a logout: a fall; a fight or another instance refuses the entry
ask(a, "enter")
advance(conf.startDelay)
ask(a, "leave")
eq(sent[1].done.how, "fall", "leaving in a wave")
a.fight = true
ask(a, "enter")
eq(X.isInside(a), false, "not from a fight")
a.fight = nil
Chaos.registerInstance("other", {label = "x", inside = function() return true end})
ask(a, "enter")
eq(X.isInside(a), false, "not from another instance")
Chaos.instances.other = nil
Chaos.registerInstance("other", {label = "x"})
ask(a, "enter")
registry.ChaosSlaughterLogout.onLogout(a)
eq(X.active(), 0, "a logout ends the run")

-- the curses on heals and hits
ask(a, "enter")
run = X.live.runOf[1]
run.mods.healing, run.mods.dealt, run.mods.speed = 25, 10, 20
advance(conf.startDelay)
local m = living()[1]
eq(m.speed, 240, "swiftness")
ok(m.events.ChaosSlaughterWeakness, "weakness on the monsters")
local d = registry.ChaosSlaughterHealing.onHealthChange(a, nil, 200, COMBAT_HEALING, 0, 0)
eq(d, 150, "healing cut")
eq((registry.ChaosSlaughterHealing.onHealthChange(a, nil, 200, COMBAT_FIREDAMAGE, 0, 0)), 200, "hits on the player are not")
eq((registry.ChaosSlaughterWeakness.onHealthChange(m, a, 200, COMBAT_FIREDAMAGE, 0, 0)), 180, "weaker hits")

-- a tester is on no ladder; a clean shutdown keeps the bag for the next login
local t = newPlayer(9, "Tester Zed", 800)
t.tester = true
ask(t, "enter")
advance(conf.startDelay)
clearWave()
kill(living()[1] or {id = 0, getId = function() return 0 end}, {})
run.players[1].gold = 777
registry.ChaosSlaughterShutdown.onShutdown()
eq(X.active(), 0, "every run ends")
eq(best["9:0"], nil, "no result of a tester")
local waiting = 0
for _, r in ipairs(pending) do if r.player_id == 1 then waiting = waiting + r.gold end end
eq(waiting, 777, "all of it waits")

-- O1253: the server falls at any point of the pay. What the database holds then (the character's last save, the waiting rows) is what the
-- next login finds: the pay is there once, whole, never lost and never twice
do
	local realQuery, realDecode = db.query, ChaosItemCodec.decode
	local function fresh(id) -- a character with its saved state: one save is one transaction
		local p = newPlayer(id, "Fay", 800)
		p.disk = {bank = 0, got = {}, made = 0, st = {}}
		return p
	end
	local function copy(t) local o = {} for k, v in pairs(t) do o[k] = v end return o end
	local step, fallAt, fell -- fell: also for a fall inside player:save(), which Chaos.saveCharacter catches
	local function point() step = step + 1 if step == fallAt then fell = true error("the server falls") end end
	local function arm(p, saveWorks)
		for _, name in ipairs({"setStorageValue", "setBankBalance", "addItemEx", "sendTextMessage"}) do
			local f = p[name]
			p[name] = function(...) point() local r = f(...) point() return r end
		end
		p.save = function(self)
			point()
			if not saveWorks() then return false end
			self.disk = {bank = self.bank, got = copy(self.got), made = #self.made, st = copy(self.st)}
			point()
			return true
		end
	end
	local function relog(old)
		local p = fresh(old.id)
		p.disk, p.bank, p.got, p.st = old.disk, old.disk.bank, copy(old.disk.got), copy(old.disk.st)
		for _ = 1, old.disk.made do p.made[#p.made + 1] = {} end
		return p
	end
	db.query = function(sql) point() local r = realQuery(sql) point() return r end
	ChaosItemCodec.decode = function(id, n) return {id = id, n = n} end
	local function rows()
		for i = #pending, 1, -1 do table.remove(pending, i) end
		pending[1] = {id = 41, player_id = 50, wave = 5, keep = 100, gold = 1000, created_at = 700, items = {{c = "blob", id = 2400, n = 1}, {c = "blob", id = 2401, n = 1}}}
		pending[2] = {id = 42, player_id = 50, wave = 9, keep = 50, gold = 30, created_at = 900, items = {{c = "blob", id = 2402, n = 1}}}
	end
	local points = 0
	fallAt = 1
	while true do
		rows()
		step, fell = 0, false
		local p = fresh(50)
		arm(p, function() return true end)
		pcall(X.deliver, p)
		if not fell then break end
		points = points + 1
		local at = fallAt
		fallAt = nil
		p = relog(p) -- the next login
		arm(p, function() return true end)
		X.deliver(p)
		eq(p.disk.bank, 1030, "a fall at point " .. at .. ": the gold once")
		eq(p.disk.made, 3, "a fall at point " .. at .. ": every item once")
		eq(#pending, 0, "a fall at point " .. at .. ": no row is left")
		X.deliver(p)
		eq(p.bank, 1030, "and nothing more later")
		fallAt = at + 1
	end
	ok(points == 30, "the server fell at every step of the pay: " .. points)
	-- a save that fails: the row stays, the items are not given again, the next try settles it; a fall before that loses nothing
	fallAt = nil
	rows()
	local works = false
	local p = fresh(50)
	arm(p, function() return works end)
	X.deliver(p)
	eq(#pending, 2, "not saved: both rows stay")
	eq(p.bank, 1000, "the second waits")
	X.deliver(p)
	eq(p.bank, 1000, "the first is not given again")
	local after = relog(p)
	arm(after, function() return true end)
	X.deliver(after)
	eq(after.disk.bank, 1030, "a fall after a failed save: the gold once")
	eq(after.disk.made, 3, "a fall after a failed save: every item once")
	works = true
	rows()
	X.deliver(p)
	eq(p.disk.bank, 1030, "the save works again: the gold once")
	eq(p.disk.made, 3, "the save works again: every item once")
	eq(#pending, 0, "the save works again: no row is left")
	-- a row number used again (an emptied table) is another pay
	pending[1] = {id = 42, player_id = 50, wave = 1, keep = 100, gold = 5, created_at = 901, items = {}}
	X.deliver(p)
	eq(p.disk.bank, 1035, "the same number at another time is given")
	db.query, ChaosItemCodec.decode = realQuery, realDecode
	players[50] = nil
end

-- O1255: the locked loot is copied at every rest. The server falls before and after every statement of a run (a solo of 11 waves that ends in
-- each way a run can end): the next login pays the last copy whole, or the run's own pay once it is written, one of the two and once
do
	local realQuery, realSelect = db.query, Chaos.select
	local step, fallAt, down = 0, nil, false
	local function dead() if down then error("the server is down") end end
	local function point() dead() step = step + 1 if step == fallAt then down = true error("the server falls") end end
	Chaos.select = function(sql) dead() return realSelect(sql) end
	local ends = {
		stop = {keep = 1, fn = function(p) ask(p, "stop") end, rest = true},
		["no answer"] = {keep = 1, fn = function() advance(conf.restTime) end, rest = true},
		["leave at a rest"] = {keep = 1, fn = function(p) ask(p, "leave") end, rest = true},
		["leave in a wave"] = {keep = 0.5, fn = function(p) ask(p, "leave") end},
		death = {keep = 0.5, fn = function(p) p.hp = 0 registry.ChaosSlaughterDeath.onDeath(p) p.hp = 100 end},
		logout = {keep = 0.5, fn = function(p) registry.ChaosSlaughterLogout.onLogout(p) end},
		["out of time"] = {keep = 0.5, fn = function() advance(conf.waveTime) end},
		shutdown = {keep = 1, fn = function() registry.ChaosSlaughterShutdown.onShutdown() end},
	}
	local falls, copies = 0, 0
	for name, e in pairs(ends) do
		fallAt = 1
		while true do
			for i = #pending, 1, -1 do table.remove(pending, i) end
			step, down, queue = 0, false, {}
			local p = newPlayer(60, "Gil", 800)
			local copied, paid = 0, nil -- what the database must hold
			db.query = function(sql)
				local mine = type(sql) == "string" and sql:find("chaos_slaughter_pending", 1, true)
				if mine then point() end
				local r = realQuery(sql)
				if mine then
					local gold = tonumber(sql:match("`gold` = (%d+)") or sql:match("VALUES %(%d+, %d+, %d+, (%d+)"))
					if gold then if sql:find("`held` = 0", 1, true) then paid = gold else copied = gold copies = copies + 1 end end
					point()
				end
				return r
			end
			local gold = 0
			local alive = pcall(function()
				ask(p, "enter")
				advance(conf.startDelay)
				for w = 1, e.rest and 10 or 11 do
					if w > 1 then if X.live.runOf[60].state == "rest" then ask(p, "take", {i = 1}) end advance(conf.nextDelay) end
					local bag = X.live.runOf[60].players[60]
					bag.gold, gold = bag.gold + 1000, bag.gold + 1000
					if w <= 10 then clearWave() end
					if down then error("down") end
				end
				e.fn(p)
				if down then error("down") end
			end)
			if alive and not down then
				eq(paid, math.floor(gold * e.keep), name .. ": the usual share of the whole bag")
				local held = 0
				for _, r in ipairs(pending) do held = held + (r.held or 0) end
				eq(held, 0, name .. ": no copy is left")
				eq(#pending, 1, name .. ": one pay")
				break
			end
			falls = falls + 1
			-- the new process: no run, no timer; the character comes back from the database
			X.live.runs, X.live.runOf, X.live.monsterRun, queue, monsters = {}, {}, {}, {}, {}
			local at = name .. ", fall " .. fallAt
			fallAt, down, db.query = fallAt + 1, false, realQuery
			local want = paid or copied
			local q = newPlayer(60, "Gil", 800)
			registry.ChaosSlaughterLogin.onLogin(q)
			advance(3)
			eq(q.bank, want, at .. ": the last copy whole, or the pay")
			eq(#pending, 0, at .. ": no row is left")
			registry.ChaosSlaughterLogin.onLogin(q)
			advance(3)
			eq(q.bank, want, at .. ": once")
		end
	end
	ok(falls >= 8 * 6 and copies > 0, "the server fell around every statement: " .. falls)
	-- a refused statement: at a rest the older copy stays; at the end the copy is paid at the next login, not lost and not twice
	for i = #pending, 1, -1 do table.remove(pending, i) end
	queue, db.query, fallAt, down = {}, realQuery, nil, false
	local p = newPlayer(61, "Hal", 800)
	ask(p, "enter")
	advance(conf.startDelay)
	for w = 1, 5 do if w > 1 then advance(conf.nextDelay) end X.live.runOf[61].players[61].gold = w * 100 clearWave() end
	eq(pending[1].gold, 500, "the copy of wave 5")
	eq(pending[1].held, 1, "held")
	X.deliver(p)
	eq(p.bank, 0, "a held copy is not paid while the run goes on")
	db.query = function(sql) return not sql:find("chaos_slaughter_pending", 1, true) and realQuery(sql) end
	ask(p, "stop")
	db.query = realQuery
	advance(3)
	eq(p.bank, 0, "the end was not written")
	ask(p, "enter")
	eq(pending[1].held, 0, "a new run frees the old copy")
	ask(p, "leave")
	advance(3)
	eq(p.bank, 500, "and it is paid once")
	eq(#pending, 0, "nothing is left")
	db.query, Chaos.select = realQuery, realSelect
	players[60], players[61] = nil, nil
end

-- a slot is built again for the next run, and the window has its data
ask(b, "query")
eq(sent[2].info.mark, conf.markWave, "the window")
do -- O1278: the uniques only the grounds bring, by level, whatever the character's level; no gift, no list
	local r = sent[2].info.rewardItems
	eq(#r, 2, "the grounds' own uniques, no other")
	eq(r[1].clientId .. r[1].name .. "/" .. r[2].clientId .. r[2].name, "9001Own Ring/9005Not Yet", "by level")
	local real, realType = conf.gift.enabled, ItemType
	conf.gift.enabled = false
	eq(X.rewardItems(b), nil, "no items on the cards: no list")
	conf.gift.enabled = real
	ItemType = function(id) return {getId = function() return id == 9001 and 0 or id end, getName = function() return "" end, getClientId = function() return id end} end
	eq(#X.rewardItems(b), 1, "an item the server does not know is left out")
	ItemType = realType
	local _, list = io.open("data/lib/chaos_unique_items.lua"):read("*a"):gsub("grounds = true,", "")
	eq(list, 8, "the real list has eight of them")
end
eq(#Chaos.instances.slaughter.runs(), 0, "/instances")

-- every text has its pt-BR
do
	local pt = io.open("data/scripts/chaos/i18n_strings.lua"):read("*a")
	local src = io.open("data/scripts/chaos/slaughter.lua"):read("*a")
	local texts = 0
	for text in src:gmatch('Chaos%.t%([%w]+, "([^"]+)"') do
		texts = texts + 1
		ok(pt:find('["' .. text .. '"]', 1, true) ~= nil, "pt-BR of: " .. text)
	end
	for text in src:gmatch('say%(%w+, "([^"]+)"') do
		texts = texts + 1
		ok(pt:find('["' .. text .. '"]', 1, true) ~= nil, "pt-BR of: " .. text)
	end
	ok(texts > 15, "the texts were found")
end
local readme = io.open("README.md"):read("*a")
ok(readme:find("Slaughtering Grounds (O1177)", 1, true) ~= nil, "README section")

print(string.format("slaughter_test: %d checks, %d failed", checks, fails))
if fails > 0 then os.exit(1) end
