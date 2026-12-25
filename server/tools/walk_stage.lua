-- The stage of the walk tour, the engine side (O1133, TEST ONLY: server/README.md "Walk tour (O1133)").
-- tools/ci/unity_live_check.sh with UL_WALKTOUR=1 copies this file to data/scripts/zz_walk_stage.lua of the run's own server before tfs starts. It
-- is never part of install_all.py and never in the repository's server data. It answers one line, `!walk ...`, for a "Tester Xxx" character with
-- the storage 7102900 = 1, nobody else.
--
--   !walk arena            builds the field (once) in an empty part of the map and puts the character on it: open lanes, stones, piles of twelve
--                          items on one tile (more things than a client keeps on a tile), and a staircase to a room one floor below
--   !walk to X Y Z         the character on that tile of the field (offsets), a teleport
--   !walk speed N          the walking speed of the character
--   !walk pack N           N rats round the character, 0 takes them all away
--   !walk shove on | off   while on, the server moves the character by itself every 0.7 to 2 s: a step to a free tile beside it (as a dash or a push
--                          does), a jump of up to 5 tiles, or another walking speed
--   !walk hold             the shoves stop and every rat stands still, so that a check compares things that do not move
--   !walk go               the rats walk again
--   !walk check N          the answer "[walk] check N X,Y,Z ID=X,Y,Z ...": where the server has the character and each rat near it
-- The character keeps full health. Pure numbers of the field: WalkStage.layout(), held by server/tests/walk_stage_test.lua.
WalkStage = {}
local W = WalkStage

W.AT = {x = 900, y = 900, z = 7}
W.WIDTH, W.HEIGHT = 46, 30
W.PILE = 12
W.STAIR = {x = 40, y = 15} -- the stairs ground above, the stone stairs below, on the same x and y
W.IDS = {grass = 4526, stone = 1285, gold = 2148, stairsDown = 411, stairsUp = 3687, floor = 407}
W.PILE_ITEMS = {2148, 2160, 2152, 2376, 2398, 2461, 2467, 2643, 2649, 2512, 2050, 2120}

-- every tile of the field: rows of {x, y, floor (0 the field, 1 the room below), kind}; kind = open | stone | pile | down | up
function W.layout()
	local out = {}
	for y = 0, W.HEIGHT - 1 do
		for x = 0, W.WIDTH - 1 do
			local kind = "open"
			local lane = y <= 3 or x <= 3 or x >= 34 -- open lanes for the straight walks, and the ground round the stairs
			local square = x >= 6 and x <= 15 and y >= 6 and y <= 15 -- open square for the diagonals
			if x == W.STAIR.x and y == W.STAIR.y then
				kind = "down"
			elseif not lane and not square then
				local h = (x * 73 + y * 151 + x * y * 31) % 101
				if h < 11 then
					kind = "stone"
				elseif h < 24 then
					kind = "pile"
				end
			end
			out[#out + 1] = {x = x, y = y, floor = 0, kind = kind}
		end
	end
	for y = W.STAIR.y, W.STAIR.y + 10 do
		for x = W.STAIR.x - 3, W.STAIR.x + 3 do
			local up = x == W.STAIR.x and y == W.STAIR.y
			if up or y > W.STAIR.y then
				out[#out + 1] = {x = x, y = y, floor = 1, kind = up and "up" or "open"}
			end
		end
	end
	return out
end

if not TalkAction then
	return -- the unit test reads the layout only
end

local built, rats, shoving = false, {}, {}

local function log(text)
	print("[walk] " .. text)
	io.flush()
end

local function answer(player, text)
	player:sendTextMessage(MESSAGE_STATUS_CONSOLE_BLUE, "[walk] " .. text)
end

local function at(x, y, floor)
	return Position(W.AT.x + x, W.AT.y + y, W.AT.z + (floor or 0))
end

local function build()
	if built then
		return true
	end
	for _, t in ipairs(W.layout()) do
		if Tile(at(t.x, t.y, t.floor)) then
			log(("the place of the field is not empty at %d,%d,%d"):format(t.x, t.y, t.floor))
			return false
		end
	end
	for _, t in ipairs(W.layout()) do
		local pos = at(t.x, t.y, t.floor)
		Game.createTile(pos, true)
		local ground = t.floor == 1 and W.IDS.floor or W.IDS.grass
		if t.kind == "down" then
			ground = W.IDS.stairsDown
		elseif t.kind == "up" and ItemType(W.IDS.stairsUp):isGroundTile() then
			ground = W.IDS.stairsUp
		end
		Game.createItem(ground, 1, pos)
		if t.kind == "up" and ground ~= W.IDS.stairsUp then
			Game.createItem(W.IDS.stairsUp, 1, pos)
		elseif t.kind == "stone" then
			Game.createItem(W.IDS.stone, 1, pos)
		elseif t.kind == "pile" then
			for i = 1, W.PILE do
				Game.createItem(W.PILE_ITEMS[i], 1, pos)
			end
		end
	end
	built = true
	log("field built")
	return true
end

local function free(pos)
	local tile = Tile(pos)
	return tile and tile:getGround() and not tile:hasFlag(TILESTATE_BLOCKSOLID) and not tile:hasFlag(TILESTATE_FLOORCHANGE)
		and #(tile:getCreatures() or {}) == 0
end

local function setSpeed(creature, speed)
	creature:changeSpeed(speed - creature:getSpeed())
end

local function eachRat(fn)
	for id in pairs(rats) do
		local m = Monster(id)
		if m then
			fn(m, id)
		else
			rats[id] = nil
		end
	end
end

local function shove(id)
	local player = Player(id)
	if not player or not shoving[id] then
		return
	end
	local pos, kind = player:getPosition(), math.random(4)
	if kind == 1 then
		local speeds = {220, 330, 450, 700, 900}
		setSpeed(player, speeds[math.random(#speeds)])
	else
		local reach = kind == 2 and 5 or 1
		for _ = 1, 12 do
			local to = Position(pos.x + math.random(-reach, reach), pos.y + math.random(-reach, reach), pos.z)
			if free(to) then
				player:teleportTo(to, kind ~= 2) -- true: shown as a step of the character
				break
			end
		end
	end
	addEvent(shove, math.random(700, 2000), id)
end

local acts = {}

function acts.arena(player)
	if build() then
		player:teleportTo(at(2, 2))
		answer(player, ("arena %d,%d,%d"):format(W.AT.x, W.AT.y, W.AT.z))
	else
		answer(player, "error the field could not be built")
	end
end

function acts.to(player, rest)
	local x, y, z = rest:match("^(%d+) (%d+) (%d+)$")
	if x then
		player:teleportTo(at(tonumber(x), tonumber(y), tonumber(z)))
	end
end

function acts.speed(player, rest)
	setSpeed(player, math.max(50, tonumber(rest) or 220))
end

function acts.pack(player, rest)
	eachRat(function(m)
		m:remove()
	end)
	rats = {}
	local pos, made = player:getPosition(), 0
	for _ = 1, 400 do
		if made >= (tonumber(rest) or 0) then
			break
		end
		local to = Position(pos.x + math.random(-6, 6), pos.y + math.random(-5, 5), pos.z)
		if free(to) then
			local m = Game.createMonster("Rat", to, false, true)
			if m then
				rats[m:getId()] = m:getSpeed()
				made = made + 1
			end
		end
	end
	answer(player, "pack " .. made)
end

function acts.shove(player, rest)
	local id = player:getId()
	local on = rest == "on"
	if on and not shoving[id] then
		shoving[id] = true
		addEvent(shove, 500, id)
	elseif not on then
		shoving[id] = nil
	end
end

function acts.hold(player)
	shoving[player:getId()] = nil
	eachRat(function(m)
		setSpeed(m, 0)
	end)
end

function acts.go()
	eachRat(function(m, id)
		setSpeed(m, rats[id])
	end)
end

function acts.check(player, rest)
	local p = player:getPosition()
	local parts = {("check %s %d,%d,%d"):format(rest, p.x, p.y, p.z)}
	eachRat(function(m, id)
		local q = m:getPosition()
		if q.z == p.z and math.abs(q.x - p.x) <= 7 and math.abs(q.y - p.y) <= 5 then
			parts[#parts + 1] = ("%u=%d,%d,%d"):format(id, q.x, q.y, q.z)
		end
	end)
	answer(player, table.concat(parts, " "))
	player:addHealth("healing", player:getMaxHealth())
end

local talk = TalkAction("!walk")
function talk.onSay(player, words, param)
	if player:getStorageValue(7102900) ~= 1 or not player:getName():match("^Tester %a+$") then
		return true
	end
	local what, rest = param:match("^(%S+)%s*(.*)$")
	if acts[what] then
		local ok, err = pcall(acts[what], player, rest)
		if not ok then
			log("error " .. tostring(err))
			answer(player, "error " .. what)
		end
	end
	return false
end
talk:separator(" ")
talk:register()
