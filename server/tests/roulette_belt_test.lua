-- Run from the server/ folder: luajit tests/roulette_belt_test.lua (and lua5.3; CI runs both)
-- The belt of the roulettes (data/scripts/chaos/roulette_belt.lua, README "The roulettes' belt"): the real glue, the real
-- prizes.lua and the real pools of the four configs on a small tile world with addEvent. The prize is the server's draw
-- (coins dropped on the winning tile are not paid), nothing stays on the strip, a creature on the strip is left alone, a
-- logout or an error in the middle frees the lever and keeps the prize, no item of the belt is moved, used or traded.

unpack = unpack or table.unpack
local checks, failures = 0, 0
local function ok(cond, label)
	checks = checks + 1
	if not cond then
		failures = failures + 1
		io.stderr:write("FAIL " .. label .. "\n")
	end
end
local function eq(a, b, label)
	ok(a == b, label .. " (" .. tostring(a) .. " ~= " .. tostring(b) .. ")")
end

-- ---------------------------------------------------------------- the rules (prizes_core.lua)
local K = dofile("data/scripts/chaos/prizes_core.lua")
do
	local pool = {{itemId = 10, count = {1, 3}, chance = 5000}, {itemId = 20, count = {5, 5}, chance = 2500},
		{itemId = 10, count = {7, 9}, chance = 800}, {itemId = 30, chance = 0}}
	-- the draw follows K.odds
	local n, seen = 40000, {0, 0, 0, 0}
	math.randomseed(20261224)
	for _ = 1, n do
		local d = K.draw(pool, math.random)
		seen[d.index] = seen[d.index] + 1
		local e = pool[d.index]
		local c = e.count
		if d.itemId ~= e.itemId or d.count < c[1] or d.count > c[2] then
			ok(false, "a draw outside its entry: " .. d.itemId .. " x" .. d.count)
			break
		end
	end
	for i, p in ipairs(K.odds(pool)) do
		ok(math.abs(seen[i] / n - p) < 0.01, string.format("entry %d: %.3f drawn, %.3f by K.odds", i, seen[i] / n, p))
	end
	eq(K.draw({}, math.random), nil, "an empty pool draws nothing")
	eq(K.draw({{itemId = 1, chance = 0}}, math.random), nil, "a pool that can never hit draws nothing (no endless loop)")

	-- what a draw may pay
	local w = K.drawnPrize(pool, {itemId = 10, count = 2})
	eq(w.id, 10, "a drawn item") eq(w.count, 2, "its count")
	eq(K.drawnPrize(pool, {itemId = 2160, count = 100}), nil, "an item the pool does not hold")
	eq(K.drawnPrize(pool, nil), nil, "no draw") eq(K.drawnPrize(nil, {itemId = 10}), nil, "no pool")
	eq(K.drawnPrize(pool, {itemId = 20, count = 100}).count, 5, "a count above the pool's is held to it")
	eq(K.drawnPrize(pool, {itemId = 20, count = 1}).count, 5, "a count below it too")
	eq(K.drawnPrize(pool, {itemId = 10, count = 100}).count, 9, "two entries of one item: the highest of them")
	w = K.drawnPrize(pool, {itemId = 20, count = 5}, true)
	eq(w.count, 1, "an item with charges is one item") eq(w.charges, 5, "with the count as its charges")

	-- the storage of a spin that is owed
	local v = K.owedValue({itemId = 10, count = 2, index = 1})
	ok(v >= 1, "an owed spin counts as a free one (the base asks for 1 or more)")
	local d = K.owedDraw(pool, v)
	eq(d and d.itemId, 10, "the owed prize is read back") eq(d and d.count, 2, "with its count")
	eq(K.owedDraw(pool, 1), nil, "the base's plain 1 holds no prize")
	eq(K.owedDraw(pool, -1), nil, "nothing owed")
	eq(K.owedDraw(pool, K.owedValue({itemId = 9, count = 1, index = 9})), nil, "an entry the pool lost: a new draw")
	eq(K.owedDraw(pool, K.owedValue({itemId = 20, count = 1, index = 2})), nil, "a count the entry does not give: a new draw")

	-- the turns: the base's loop, 9 s from 100 ms with 3 ms more each time
	local delays = K.spinDelays(9000, 100, 3)
	eq(delays[1], 103, "the first delay") eq(delays[2], 106, "3 ms more each turn")
	local base, left, delay = 0, 9000, 100
	while left > 0 do
		delay = delay + 3
		base, left = base + 1, left - (delay - 3)
	end
	eq(#delays, base, "as many turns as the base's loop")
	eq(K.beltItem(5, 1), 5, "the newest item is on the first tile") eq(K.beltItem(5, 5), 1, "the first one four tiles on")
	eq(K.beltItem(3, 5), nil, "the row is not that far yet")
end

-- ---------------------------------------------------------------- a tile world
MESSAGE_INFO_DESCR, MESSAGE_EVENT_ADVANCE, MESSAGE_STATUS_SMALL = 22, 19, 17
RETURNVALUE_NOERROR, RETURNVALUE_NOTPOSSIBLE = 0, 1
CONST_SLOT_BACKPACK, INDEX_WHEREEVER, FLAG_NOLIMIT, FLAG_IGNOREAUTOSTACK = 3, -1, 1, 32
ITEM_ATTRIBUTE_CHARGES, CONST_ME_POFF, CONTAINER_POSITION = 4, 3, 0xFFFF
local COINS = {[2160] = 10000, [2152] = 100, [2148] = 1}
function ItemType(id)
	return {isStackable = function() return COINS[id] ~= nil or id >= 24000 end, hasShowCharges = function() return false end,
		getName = function() return "item " .. id end, getId = function() return id end}
end
local world, NOW, queue = {}, 0, {}
local PM = {__index = {}}
function PM.__index.sendMagicEffect(p, e) if p.broken then error("no effect here") end end
function PM.__index.sendDistanceEffect() end
function Position(x, y, z) return setmetatable({x = x, y = y, z = z}, PM) end
local function cell(p)
	local key = p.x .. "," .. p.y .. "," .. p.z
	world[key] = world[key] or {items = {}, creatures = {}}
	return world[key]
end
local function newItem(id, count)
	local it = {id = id, count = count or 1, aid = 0}
	function it:getId() return self.id end
	function it:getCount() return self.count end
	function it:getActionId() return self.aid end
	function it:setActionId(a) self.aid = a end
	function it:isItem() return true end
	function it:isContainer() return false end
	function it:setAttribute() end
	function it:transform(to) self.id = to end
	function it:remove()
		for i, v in ipairs(self.on or {}) do
			if v == self then table.remove(self.on, i) break end
		end
		self.on, self.gone = nil, true
		return true
	end
	return it
end
local function lay(p, item)
	local list = cell(p).items
	table.insert(list, 1, item)
	item.on = list
	return item
end
function Tile(p)
	local c = cell(p)
	return {
		getItems = function() local t = {} for i, v in ipairs(c.items) do t[i] = v end return t end,
		getItemById = function(_, id) for _, i in ipairs(c.items) do if i.id == id then return i end end end,
		addItemEx = function(_, item) lay(p, item) return RETURNVALUE_NOERROR end,
		-- the base read this one: a creature hides the items
		getTopVisibleThing = function() return c.creatures[1] or c.items[1] end,
		getGround = function() return newItem(406) end,
	}
end
Game = {createItem = function(id, count, p) local it = newItem(id, count) return p and lay(p, it) or it end,
	broadcastMessage = function() end}
function addEvent(f, ms, ...) queue[#queue + 1] = {at = NOW + ms, n = #queue, f = f, a = {...}} end
-- runs the events up to a time (all of them without one); an error in one is a failure of the test
local function run(untilMs)
	while true do
		local best
		for i, e in ipairs(queue) do if not best or e.at < queue[best].at then best = i end end
		if not best or (untilMs and queue[best].at > untilMs) then
			NOW = untilMs or NOW
			return
		end
		local e = table.remove(queue, best)
		NOW = e.at
		local fine, err = pcall(e.f, unpack(e.a))
		ok(fine, "an event raised an error: " .. tostring(err))
	end
end
local clock = os.time
os.time = function(t) return t and clock(t) or 1800000000 + math.floor(NOW / 1000) end

local players = {}
function Player(id) return players[id] end
local function newPlayer(id, tokens)
	local p = {id = id, msgs = {}, st = {}, tokens = tokens or 0, bag = {}}
	local bp = {isContainer = function() return true end, getItems = function() return {} end,
		addItemEx = function(_, item) p.bag[#p.bag + 1] = item return 0 end}
	function p:getId() return self.id end
	function p:getName() return "Spinner" end
	function p:getLevel() return 500 end
	function p:getSlotItem() return bp end
	function p:getItemCount() return self.tokens end
	function p:removeItem(_, n) if self.tokens < n then return false end self.tokens = self.tokens - n return true end
	function p:getStorageValue(k) return self.st[k] or -1 end
	function p:setStorageValue(k, v) self.st[k] = v end
	function p:sendTextMessage(_, m) self.msgs[#self.msgs + 1] = m end
	function p:sendCancelMessage(m) self.cancel = m end
	function p:remove() error("a character was kicked") end
	players[id] = p
	return p
end

local useAid, useAction, tradeCb
function Action()
	useAction = {aid = function(_, a) useAid = a end, register = function() end}
	return useAction
end
EventCallback = setmetatable({}, {__index = function() return function() end end,
	__newindex = function(_, k, v) if k == "onTradeRequest" then tradeCb = v end end})

local realPrint, logged = print, {}
print = function(m) logged[#logged + 1] = tostring(m) end
dofile("data/scripts/chaos/chaos_constants.lua")
dofile("data/scripts/chaos/i18n_core.lua")
Chaos.broadcast = function() end
dofile("data/scripts/chaos/prizes.lua")
dofile("data/scripts/chaos/roulette_belt.lua")
local R = ChaosRoulette

-- a base script's config table, with the pool of our config as tools/patch_roulette.py writes it
local function script(file, aid, y, tiles, levers, need)
	local cfg = dofile("data/scripts/chaos/" .. file .. ".lua")
	local c = {actionId = aid, lever = {left = levers[1], right = levers[2]}, playItem = {itemId = cfg.token, count = need},
		rouletteOptions = {rareItemChance_broadcastThreshold = 120, winEffects = {84, 223, 223, 223, 223}, effectDelay = 201,
			spinTime = {min = 9, max = 9}, spinSlowdownRamping = 3, rouletteStorage = 48000 + aid % 100},
		prizePool = {}, roulettePositions = {}}
	for i, e in ipairs(cfg.pool) do
		c.prizePool[i] = {itemId = e.id, count = e.count, chance = e.chance}
	end
	for i = 1, tiles do
		c.roulettePositions[i] = Position(100 + i, y, 7)
	end
	ChaosRouletteStrips[aid] = c.roulettePositions
	c.at = Position(100, y, 7)
	c.item = lay(c.at, newItem(levers[1]))
	return c
end
local BOSS = script("boss_roulette_config", 18562, 100, 14, {9825, 9826}, 1)
local SCRIPTS = {
	{BOSS, 7, "boss", "Boss Roulette"},
	{script("roulette_exercise_config", 18563, 120, 12, {9825, 9826}, 1), 12, "exercise", "Exercise Roulette"},
	{script("roulette_premium_config", 18564, 140, 12, {9825, 9826}, 1), 12, "premium", "Premium Roulette"},
	{script("roulette_crystal_config", 18565, 160, 5, {1945, 1946}, 15), 5, "crystal", "Crystal Roulette"},
	{script("roulette_crystal_config", 18566, 180, 5, {1945, 1946}, 15), 5, "crystal", "Crystal Roulette"},
}
local function pull(p, s) return R.pull(p, s[1].item, s[1].at, s[1], s[2], s[3], s[4]) end
local function onStrip(c)
	local out = {}
	for _, pos in ipairs(c.roulettePositions) do
		for _, i in ipairs(cell(pos).items) do out[#out + 1] = i end
	end
	return out
end
local function gold(p)
	local n = 0
	for _, i in ipairs(p.bag) do n = n + (COINS[i.id] or 0) * i.count end
	return n
end
-- the prize the server drew for a running spin
local function drawn(c) return R.belts[c.actionId].prize end
-- a pull whose prize is an item (not gold, a unique chest or a class chest, which bossPrize turns into something else)
local function plain(c, id)
	for _, e in ipairs(ChaosRoulettePools[c.actionId].pool) do
		if e.id == id then return e.kind ~= "gold" and e.kind ~= "unique" and e.kind ~= "chest" end
	end
end

-- ---------------------------------------------------------------- every roulette: the drawn prize, a clean strip, a free lever
for n, s in ipairs(SCRIPTS) do
	local c = s[1]
	local paid = 0
	for round = 1, 12 do
		math.randomseed(1000 * n + round)
		local p = newPlayer(n * 100 + round, c.playItem.count)
		eq(pull(p, s), true, s[3] .. ": the lever answers")
		eq(c.item.id, c.lever.right, s[3] .. ": the lever is down during the spin")
		eq(p.tokens, 0, s[3] .. ": the token is taken")
		local prize = drawn(c)
		ok(p.st[c.rouletteOptions.rouletteStorage] >= 1, s[3] .. ": the spin is owed until it is paid")
		-- the last turn: the winning tile shows the prize that is paid
		local total = 0
		for _, d in ipairs(R.belts[c.actionId].delays) do total = total + d end
		run(NOW + total)
		local top = cell(c.roulettePositions[s[2]]).items[1]
		eq(top and top.id, prize.itemId, s[3] .. ": the winning tile shows the drawn prize")
		eq(top and top.count, prize.count, s[3] .. ": and its count")
		run()
		if plain(c, prize.itemId) then
			paid = paid + 1
			local got = 0
			for _, i in ipairs(p.bag) do
				eq(i.id, prize.itemId, s[3] .. ": only the drawn prize is paid")
				eq(i.aid, 0, s[3] .. ": the paid item is not one of the belt")
				got = got + i.count
			end
			eq(got, prize.count, s[3] .. ": its count is paid")
		else
			ok(#p.bag > 0, s[3] .. ": a prize that is worked out is paid")
		end
		eq(p.st[c.rouletteOptions.rouletteStorage], -1, s[3] .. ": the spin is used")
		eq(#onStrip(c), 0, s[3] .. ": nothing stays on the strip")
		eq(c.item.id, c.lever.left, s[3] .. ": the lever is free")
		eq(R.belts[c.actionId], nil, s[3] .. ": no spin is left")
	end
	ok(paid > 0, s[3] .. ": the rounds had plain prizes")
end

-- ---------------------------------------------------------------- the hall of the roulettes (O1216): the lever in the middle of the strip
-- owner 2026-12-28: "coloque ela na parte mais escura": the items pass the lever by, a spin leaves it and the prizes on show alone
for n, s in ipairs(SCRIPTS) do
	local old = s[1]
	local c, y, half = {}, 300 + 20 * n, math.floor((#old.roulettePositions + 1) / 2)
	for k, v in pairs(old) do c[k] = v end
	c.roulettePositions = {}
	for x = 1, 2 * half + 1 do
		if x ~= half + 1 then c.roulettePositions[#c.roulettePositions + 1] = Position(100 + x, y, 8) end
	end
	ChaosRouletteStrips[c.actionId] = c.roulettePositions
	c.at = Position(100 + half + 1, y, 8)
	c.item = lay(c.at, newItem(c.lever.left))
	local shown = {}
	for x = 0, 2 * half + 2 do
		local item = newItem(2160, 5)
		item:setActionId(R.AID)
		shown[#shown + 1] = lay(Position(100 + x, y - 2, 8), item)
	end
	local win = s[3] == "boss" and 7 or #c.roulettePositions
	local p = newPlayer(9000 + n, c.playItem.count)
	math.randomseed(50 + n)
	R.pull(p, c.item, c.at, c, win, s[3], s[4])
	local prize, busy, passed = drawn(c), 0, {}
	for _, d in ipairs(R.belts[c.actionId].delays) do
		run(NOW + d)
		if #cell(c.at).items ~= 1 then busy = busy + 1 end
		for i, pos in ipairs(c.roulettePositions) do passed[i] = passed[i] or #cell(pos).items > 0 end
	end
	local all = true
	for i = 1, #c.roulettePositions do all = all and passed[i] end
	ok(all, s[3] .. " in the hall: the items run over both sides of the lever")
	eq(busy, 0, s[3] .. " in the hall: no item ever lies on the lever")
	local top = cell(c.roulettePositions[win]).items[1]
	eq(top and top.id, prize.itemId, s[3] .. " in the hall: the winning tile shows the drawn prize")
	run()
	eq(#onStrip(c), 0, s[3] .. " in the hall: nothing stays on the strip")
	ok(#p.bag > 0, s[3] .. " in the hall: the prize is paid")
	ok(cell(c.at).items[1] == c.item and c.item.id == c.lever.left, s[3] .. " in the hall: the lever stands and is free")
	local gone = 0
	for _, i in ipairs(shown) do if i.gone then gone = gone + 1 end end
	eq(gone, 0, s[3] .. " in the hall: the prizes on show stay")
	ChaosRouletteStrips[c.actionId] = old.roulettePositions
end

local boss = SCRIPTS[1]
local STORE = BOSS.rouletteOptions.rouletteStorage

-- ---------------------------------------------------------------- items of players on the strip
do
	math.randomseed(7)
	local p = newPlayer(1, 1)
	pull(p, boss)
	local prize = drawn(BOSS)
	local foreign = {}
	-- 100 crystal coins on every tile of the strip at every turn, as fast as anyone can
	for step = 1, 90 do
		run(NOW + 100)
		if step == 1 or step % 20 == 0 then
			for _, pos in ipairs(BOSS.roulettePositions) do foreign[#foreign + 1] = lay(pos, newItem(2160, 100)) end
		end
	end
	run()
	local entry = K.entryOf(ChaosBossRouletteConfig, prize.itemId)
	local most = entry.kind == "gold" and K.goldFor(ChaosBossRouletteConfig, prize.count, 500) or 0
	eq(gold(p), most, "coins on the winning tile are not the prize")
	for _, i in ipairs(foreign) do ok(not i.gone, "a player's item on the strip is never taken") end
	eq(#onStrip(BOSS), #foreign, "only the player's items are left on the strip")
	for _, i in ipairs(foreign) do i:remove() end
end

-- ---------------------------------------------------------------- a creature on the strip
do
	math.randomseed(8)
	local p = newPlayer(2, 2)
	pull(p, boss)
	run(NOW + 3000)
	for _, slot in ipairs({4, 7}) do
		cell(BOSS.roulettePositions[slot]).creatures[1] = newPlayer(900 + slot) -- p:remove raises an error
		cell(BOSS.roulettePositions[slot]).creatures[1].isItem = function() return false end
	end
	run()
	ok(#p.bag > 0, "a character on the winning tile does not stop the prize")
	eq(BOSS.item.id, BOSS.lever.left, "nor the lever")
	p.bag = {}
	pull(p, boss)
	run()
	ok(#p.bag > 0, "the next pull works and kicks nobody")
	for _, slot in ipairs({4, 7}) do cell(BOSS.roulettePositions[slot]).creatures = {} end
end

-- ---------------------------------------------------------------- a logout in the middle
do
	math.randomseed(9)
	local p = newPlayer(3, 3)
	pull(p, boss)
	local prize = drawn(BOSS)
	run(NOW + 8800)
	players[3] = nil
	run()
	eq(BOSS.item.id, BOSS.lever.left, "a logout frees the lever") eq(#onStrip(BOSS), 0, "and clears the strip")
	eq(#p.bag, 0, "nothing was given")
	ok(p.st[STORE] >= 1, "the next spin is free")
	-- the character comes back (a new creature id): the same prize, so a logout is no way to draw again
	players[3], players[31] = nil, p
	p.id = 31
	local tokens = p.tokens
	pull(p, boss)
	eq(p.tokens, tokens, "an owed spin takes no token")
	eq(drawn(BOSS).itemId, prize.itemId, "the owed spin pays what was drawn before the logout")
	eq(drawn(BOSS).count, prize.count, "and its count")
	run()
	ok(#p.bag > 0, "it is paid") eq(p.st[STORE], -1, "once")
	-- the base's own free spin (a plain 1 in the storage) still works, also without a token
	p.tokens, p.bag, p.st[STORE] = 0, {}, 1
	pull(p, boss)
	run()
	ok(#p.bag > 0, "a free spin of before the update")
	eq(p.st[STORE], -1, "is used")
end

-- ---------------------------------------------------------------- an error in the middle
do
	math.randomseed(10)
	local p = newPlayer(4, 1)
	pull(p, boss)
	run(NOW + 2000)
	local create = Game.createItem
	Game.createItem = function() error("broken") end
	run()
	eq(BOSS.item.id, BOSS.lever.left, "an error frees the lever") eq(#onStrip(BOSS), 0, "and clears the strip")
	eq(#p.bag, 0, "nothing was given") ok(p.st[STORE] >= 1, "the spin is owed")
	Game.createItem = create
	pull(p, boss)
	run()
	ok(#p.bag > 0, "the next pull pays it, without a token")

	-- the lever is gone (a staff member moved it): the spin still ends
	p = newPlayer(5, 1)
	pull(p, boss)
	BOSS.item:remove()
	run()
	ok(#p.bag > 0, "a missing lever does not stop the prize") eq(#onStrip(BOSS), 0, "nor the end")
	BOSS.item = lay(BOSS.at, newItem(BOSS.lever.left))

	-- an error in the first effect, after the last turn
	p = newPlayer(6, 1)
	pull(p, boss)
	run(NOW + 500)
	BOSS.roulettePositions[7].broken = true
	run()
	BOSS.roulettePositions[7].broken = nil
	eq(BOSS.item.id, BOSS.lever.left, "an error in the effects frees the lever") eq(#onStrip(BOSS), 0, "and clears the strip")
	eq(p.st[STORE], -1, "the prize was given") ok(#p.bag > 0, "once")

	-- an error while the prize is given never makes the spin free again
	p = newPlayer(7, 1)
	pull(p, boss)
	local give = ChaosPrizes.give
	ChaosPrizes.give = function(...) give(...) error("after the give") end
	run()
	ChaosPrizes.give = give
	ok(#p.bag > 0, "the prize was given before the error") eq(p.st[STORE], -1, "it is not owed a second time")
	eq(BOSS.item.id, BOSS.lever.left, "and the lever is free")
end

-- ---------------------------------------------------------------- the messages, two pulls at once
do
	local p, q = newPlayer(8, 0), newPlayer(9, 1)
	pull(p, boss)
	eq(p.msgs[1], "Boss Roulette requires 1 item 28033 to use.", "a pull without a token is refused")
	eq(R.belts[18562], nil, "and nothing turns") eq(BOSS.item.id, BOSS.lever.left, "the lever stays")
	pull(q, boss)
	local serial = R.belts[18562].serial
	p.tokens = 1
	-- a second lever with the same action id (left up) cannot start a second belt
	R.pull(p, newItem(BOSS.lever.left), Position(90, 90, 7), BOSS, 7, "boss", "Boss Roulette")
	eq(p.msgs[2], "Boss Roulette is currently in progress. Please wait.", "a second pull waits")
	eq(p.tokens, 1, "and keeps its token") eq(R.belts[18562].serial, serial, "the running spin goes on")
	-- another roulette turns at the same time
	local r = newPlayer(10, 1)
	pull(r, SCRIPTS[2])
	run()
	ok(#q.bag > 0 and #r.bag > 0, "two roulettes turn side by side")
	-- a lever left down with no spin behind it (a script reload) is no dead end
	BOSS.item.id = BOSS.lever.right
	p.tokens = 1
	pull(p, boss)
	run()
	ok(#p.bag > 0, "a lever stuck down works again")
	-- a belt whose events were lost gives way after its time
	pull(newPlayer(11, 1), boss)
	queue = {}
	NOW = NOW + 60000
	p.tokens, p.bag = 1, {}
	pull(p, boss)
	run()
	ok(#p.bag > 0, "a belt that never ended gives way") eq(#onStrip(BOSS), 0, "and its items are gone")
end

-- ---------------------------------------------------------------- nobody takes an item of the belt
do
	math.randomseed(12)
	local p = newPlayer(12, 1)
	pull(p, boss)
	run(NOW + 4000)
	local shown = onStrip(BOSS)
	ok(#shown == 14, "the strip is full in the middle of a spin (" .. #shown .. ")")
	for _, i in ipairs(shown) do eq(i.aid, R.AID, "every item of the belt carries the action id") end
	local away, bag = Position(50, 50, 7), {x = CONTAINER_POSITION, y = 3, z = 0}
	-- the engine reads the answer with lua_tonumber: it has to be a number above 0
	local ret = R.onMoveItem(p, shown[1], 1, BOSS.roulettePositions[1], bag)
	eq(type(ret), "number", "a number, not false (the engine reads false as allowed)") ok(ret ~= 0, "into the backpack: refused")
	ok(R.onMoveItem(p, shown[1], 1, BOSS.roulettePositions[1], away) ~= 0, "onto another tile: refused")
	ok(R.onMoveItem(p, newItem(2160, 100), 100, bag, BOSS.roulettePositions[7]) ~= 0, "a drop on the strip: refused")
	eq(R.onMoveItem(p, newItem(2160, 100), 100, bag, away), 0, "a drop anywhere else: allowed")
	eq(R.onMoveItem(p, newItem(2160, 100), 100, BOSS.roulettePositions[7], bag), 0, "a player's own item off the strip: allowed")
	eq(tradeCb(p, newPlayer(13), shown[1]), false, "a trade: refused") eq(tradeCb(p, players[13], newItem(2160)), true, "other trades")
	eq(useAid, R.AID, "a use of the action id is caught") eq(useAction.onUse(p, shown[1]), true, "and ends there")

	-- a pet pushes a chest of the belt one tile off the strip: it goes with the others
	local item = shown[1]
	item:remove()
	item.gone = nil
	lay(Position(105, 101, 7), item)
	run()
	ok(item.gone, "an item pushed off the strip is taken away too")
	eq(#cell(Position(105, 101, 7)).items, 0, "nothing beside the strip")

	-- the tiles of another strip next to it are not touched
	ChaosRouletteStrips[99999] = {Position(103, 99, 7)}
	local other = lay(Position(103, 99, 7), newItem(24691))
	other.aid = R.AID
	p.tokens = 1
	pull(p, boss)
	run()
	ok(not other.gone, "the belt of a roulette beside it stays")
	other:remove()
	ChaosRouletteStrips[99999] = nil
end

print = realPrint
os.time = clock
print(string.format("roulette_belt_test: %d checks, %d failures", checks, failures))
if failures > 0 then
	os.exit(1)
end
