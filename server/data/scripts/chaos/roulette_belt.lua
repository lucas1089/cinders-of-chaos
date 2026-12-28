-- The belt of the roulettes (server/README.md "The roulettes' belt"). The five base lever scripts hand their lever over to
-- ChaosRoulette.pull (tools/patch_roulette.py); the draw is prizes_core.lua K.draw, the prize ChaosPrizes.rouletteReward.
-- Pure rules: prizes_core.lua. Tests: tests/roulette_belt_test.lua, tools/patch_roulette_test.py.
--
-- Why the base's own belt is gone. It moved real items over the strip and paid what lay on the winning tile at the end:
-- 100 crystal coins dropped there were paid as 23 million gold, every spin left 5 to 14 copies of the prize on the ground
-- for anyone, and a character standing on the strip stopped the spin for ever (the next pull kicked it).
-- Now:
--   * the prize is drawn when the lever is pulled and stands in the free spin storage until it is given: a logout, a
--     server save or an error in the middle of a spin gives the same prize at the next pull, without a token;
--   * the items on the strip are a picture. Each one carries the action id R.AID: Player:onMoveItem refuses to move it (and
--     refuses a drop on the strip), a use and a trade are refused, the ground labels skip it (groundloot.lua);
--   * only items with that action id are ever taken off the strip: no creature, no player's item, no decoration;
--   * every turn runs protected: an error clears the strip and frees the lever.
--
--   ChaosRouletteStrips[actionId] = positions     written by each base script when it loads
--   ChaosRoulette.pull(player, item, leverPos, config, win, label, name)   the lever's onUse; win = the winning tile's index
--   ChaosRoulette.onMoveItem(player, item, count, fromPosition, toPosition)   called first in Player:onMoveItem
--   ChaosRoulette.isShown(item)     an item of the picture
--
-- Lua 5.1 / LuaJIT compatible. Assumed engine API (TFS 1.4): Tile (getItems, getItemById, addItemEx), Game.createItem, Item
-- (getActionId, setActionId, setAttribute, transform, remove), Player (getItemCount, removeItem, getStorageValue,
-- setStorageValue, sendTextMessage, sendCancelMessage), Position (sendMagicEffect, sendDistanceEffect), addEvent.

if not Chaos then
	dofile("data/scripts/chaos/chaos_constants.lua")
end
if not ChaosPrizesCore or not ChaosPrizesCore.drawnPrize then
	dofile("data/scripts/chaos/prizes_core.lua")
end

ChaosRoulette = ChaosRoulette or {}
ChaosRouletteStrips = ChaosRouletteStrips or {}
local R = ChaosRoulette
local K = ChaosPrizesCore

R.AID = 47860 -- the action id of an item of the picture; also of the prizes on show in the hall of the roulettes; 47861 and 47862 are that hall's portals, 47863-47869 are free
R.belts = R.belts or {} -- [the script's action id] = the spin that runs there

local FIRST_DELAY = 100 -- ms, the base's
local GRACE = 15 -- seconds after its planned end that a spin still holds the lever

local function log(msg)
	print("[ChaosRoulette] " .. msg)
end

local function say(player, key, ...)
	player:sendTextMessage(MESSAGE_STATUS_SMALL, Chaos.t and Chaos.t(player, key, ...) or string.format(key, ...))
end

function R.isShown(item)
	return item ~= nil and item.getActionId ~= nil and item:getActionId() == R.AID
end

local function sameTile(a, b)
	return a.x == b.x and a.y == b.y and a.z == b.z
end

-- the action id of the roulette whose strip has this tile, nil for any other tile
local function stripOf(pos)
	for aid, strip in pairs(ChaosRouletteStrips) do
		for _, p in ipairs(strip) do
			if sameTile(p, pos) then
				return aid
			end
		end
	end
	return nil
end

-- ---------------------------------------------------------------- the picture
-- the strip and the tiles round it (a pet can push a chest off the strip), without the tiles of another roulette
local function tilesAround(aid, strip)
	local out, seen = {}, {}
	for _, p in ipairs(strip) do
		for dx = -1, 1 do
			for dy = -1, 1 do
				local pos = Position(p.x + dx, p.y + dy, p.z)
				local key = pos.x .. "," .. pos.y .. "," .. pos.z
				if not seen[key] then
					seen[key] = true
					local owner = stripOf(pos)
					if owner == nil or owner == aid then
						out[#out + 1] = pos
					end
				end
			end
		end
	end
	return out
end

local function clear(b)
	for _, pos in ipairs(b.around) do
		local tile = Tile(pos)
		local shown = {}
		for _, item in ipairs(tile and tile:getItems() or {}) do
			if R.isShown(item) then
				shown[#shown + 1] = item
			end
		end
		for _, item in ipairs(shown) do
			item:remove()
		end
	end
end

local function put(pos, drawn)
	local tile = Tile(pos)
	if not tile then
		return
	end
	local charges = ItemType(drawn.itemId):hasShowCharges()
	local item = Game.createItem(drawn.itemId, charges and 1 or drawn.count)
	if not item then
		return
	end
	if charges then
		item:setAttribute(ITEM_ATTRIBUTE_CHARGES or "charges", drawn.count)
	end
	item:setActionId(R.AID) -- before it lies on the tile
	tile:addItemEx(item, FLAG_NOLIMIT or 1)
end

local function show(b)
	clear(b)
	for slot, pos in ipairs(b.strip) do
		local n = K.beltItem(b.turn, slot)
		local drawn = n and b.row[n]
		if slot == b.win and b.turn == b.turns then
			drawn = b.prize
		end
		if drawn then
			put(pos, drawn)
		end
	end
end

-- ---------------------------------------------------------------- the spin
local function guarded(what, f, ...)
	local ok, err = pcall(f, ...)
	if not ok then
		log(what .. ": " .. tostring(err))
	end
	return ok
end

-- the end of a spin, also of one that went wrong: nothing stays on the strip, the lever is free
local function stop(b)
	if R.belts[b.aid] == b then
		R.belts[b.aid] = nil
	end
	guarded("clearing the strip of " .. b.aid, clear, b)
	guarded("the lever of " .. b.aid, function()
		local tile = Tile(b.leverPos)
		local lever = tile and tile:getItemById(b.config.lever.right)
		if lever then
			lever:transform(b.config.lever.left)
		end
	end)
end

local function sound(player, file)
	if player and playSound then
		playSound(player, file)
	end
end

local function effects(aid, serial)
	local b = R.belts[aid]
	if not b or b.serial ~= serial then
		return
	end
	local ok = guarded("the effects of " .. aid, function()
		local opts = b.config.rouletteOptions
		b.effect = b.effect + 1
		local effect = (opts.winEffects or {})[b.effect]
		if not effect then
			return stop(b)
		end
		if b.effect == 1 and b.win < #b.strip then
			-- the Boss Roulette wins in the middle of its strip: the effect flies there from the start
			b.strip[1]:sendDistanceEffect(b.strip[b.win], effect)
			b.strip[b.win]:sendDistanceEffect(b.strip[b.win], effect)
		else
			for _, pos in ipairs(b.strip) do
				pos:sendMagicEffect(effect)
			end
		end
		if b.effect == 2 then -- the prize on every tile
			clear(b)
			for _, pos in ipairs(b.strip) do
				put(pos, b.prize)
			end
		end
		addEvent(effects, opts.effectDelay or 200, aid, serial)
	end)
	if not ok then
		stop(b)
	end
end

local function turn(aid, serial)
	local b = R.belts[aid]
	if not b or b.serial ~= serial then
		return
	end
	local ok = guarded("the spin of " .. aid, function()
		local player = Player(b.playerId)
		if not player then
			return stop(b) -- logged out: the prize stands in the storage, the next pull is free and pays it
		end
		b.turn = b.turn + 1
		show(b)
		local delay = b.delays[b.turn]
		if delay then
			addEvent(turn, delay, aid, serial)
			return
		end
		effects(aid, serial)
		sound(player, "prize.ogg")
		ChaosPrizes.rouletteReward(b.playerId, b.config, b.strip[b.win], b.label, b.prize)
	end)
	if not ok then
		stop(b)
	end
end

function R.pull(player, item, leverPos, config, win, label, name)
	local aid = tonumber(config.actionId) or 0
	local running = R.belts[aid]
	if running and os.time() <= running.giveUp then
		say(player, K.TEXT_BUSY, Chaos.t and Chaos.t(player, name) or name)
		return true
	end
	if running then
		stop(running)
	end
	local opts, token, strip = config.rouletteOptions, config.playItem, config.roulettePositions
	local function noToken()
		say(player, K.TEXT_TOKEN, Chaos.t and Chaos.t(player, name) or name, token.count, ItemType(token.itemId):getName())
		return true
	end
	-- a spin that is owed (the storage from 1 up) needs no token and takes none
	local owed = tonumber(player:getStorageValue(opts.rouletteStorage)) or -1
	if owed < 1 and player:getItemCount(token.itemId) < token.count then
		return noToken()
	end
	local prize = K.owedDraw(config.prizePool, owed) or K.draw(config.prizePool, math.random)
	if not prize or not strip[win] then
		log("the " .. tostring(label) .. " roulette has no prize or no winning tile")
		return true
	end
	if owed < 1 and not player:removeItem(token.itemId, token.count) then
		return noToken()
	end
	player:setStorageValue(opts.rouletteStorage, K.owedValue(prize))

	local spinTime = math.random(opts.spinTime.min * 1000, opts.spinTime.max * 1000)
	local delays = K.spinDelays(spinTime, FIRST_DELAY, opts.spinSlowdownRamping)
	R.serial = (R.serial or 0) + 1
	local b = {aid = aid, serial = R.serial, playerId = player:getId(), config = config, strip = strip, win = win, label = label,
		leverPos = leverPos, prize = prize, delays = delays, turns = #delays + 1, turn = 0, effect = 0, row = {},
		around = tilesAround(aid, strip), giveUp = os.time() + math.ceil(spinTime / 1000) + GRACE}
	for n = 1, b.turns do
		b.row[n] = K.draw(config.prizePool, math.random)
	end
	local winner = K.beltItem(b.turns, win)
	if winner then
		b.row[winner] = prize
	end
	R.belts[aid] = b
	local ok = guarded("the start of " .. aid, function()
		item:transform(config.lever.right)
		clear(b)
		for _, pos in ipairs(strip) do
			pos:sendMagicEffect(CONST_ME_POFF)
		end
		sound(player, "roulette.ogg")
	end)
	if not ok then
		stop(b)
		return true
	end
	turn(aid, b.serial)
	return true
end

-- ---------------------------------------------------------------- nobody takes an item of the picture
-- called first in Player:onMoveItem (tools/patch_roulette.py). The engine reads a number there: `false`, which the base
-- scripts returned, is 0 = RETURNVALUE_NOERROR, so it allowed the move.
function R.onMoveItem(player, item, count, fromPosition, toPosition)
	if R.isShown(item) then
		return RETURNVALUE_NOTPOSSIBLE
	end
	if toPosition and toPosition.x ~= (CONTAINER_POSITION or 0xFFFF) and stripOf(toPosition) then
		return RETURNVALUE_NOTPOSSIBLE
	end
	return RETURNVALUE_NOERROR
end

if EventCallback then
	local trade = EventCallback
	trade.onTradeRequest = function(player, target, item)
		if R.isShown(item) then
			player:sendCancelMessage(RETURNVALUE_NOTPOSSIBLE)
			return false
		end
		return true
	end
	trade:register(1)
end

-- a use, an opened chest and a "use with" of an item of the picture do nothing
if Action then
	local use = Action()
	function use.onUse(player, item, fromPosition, target, toPosition, isHotkey)
		player:sendCancelMessage(RETURNVALUE_NOTPOSSIBLE)
		return true
	end
	use:aid(R.AID)
	use:register()
end

return R
