-- The stage of the teaser films, the engine side (O1114, TEST ONLY: server/README.md "Teaser films (O1114)").
-- tools/ci/unity_live_check.sh with UL_FILM=1 copies this file to data/scripts/zz_film_stage.lua of the run's own server before tfs starts. It is
-- never part of install_all.py and never in the repository's server data. It answers one line, `!film ...`, for a "Tester Xxx" character with the
-- storage 7102900 = 1 (the ranger films) or a staff character (the places), nobody else.
--
--   !film ranger before | after   the take: the same place, the same pack, full health and mana. `before` empties the Ranger guard (O996,
--                                 Chaos.classes.guard.byVocation[3]) in this server's memory only, `after` puts back the value of the commit
--   !film fight [N]               the pack comes in, at the same tiles in every take; from here the health is written down every 250 ms.
--                                 Three before takes that end alive make the pack of the next takes one monster bigger, up to MAX_SIZE: the gear
--                                 of a run is drawn, and the film is about a pack the Ranger died to
--   !film leave                   the character logs out for real three seconds later: a client that closes leaves it in the world, and the rolled
--                                 bonuses of a piece the server put on count from the next login (or when a player moves the piece by hand)
--   !film report                  one line in the server log: the hits taken, the lowest health, the second of the death
--   !film place ZONE [boss]       the staff character at the zone's best view (most fires, light and buildings in sight, else its start), or in sight
--                                 of its act boss, who stands still; the answer names where to walk
-- The film shows the game as it is: no monster is changed, nothing is placed on the map, no damage or healing is touched besides the guard.

local ZONE, PACK = "bosque_afundado", {"Mange Hound", "Mange Hound", "Mange Hound"}
local OFFSETS = {{3, 0}, {-3, 0}, {0, 3}, {0, -3}, {3, 3}, {-3, -3}, {3, -3}, {-3, 3}, {4, 1}, {-4, -1}, {1, 4}, {-1, -4}}
local SIZE = 3 -- measured 2026-12-24 (server/README.md "Teaser films (O1114)"): the pack hits evenly, no single big hit decides the take
local MAX_SIZE = 6
local SAMPLE_MS = 250
local LOOK = 2078 -- the Ranger class look (class_redraw.csv ranger_m): the bots of the run wear none
local skillsWas
local guardWas, xpWas, take, spot, which
local size, lived = SIZE, 0

local function log(text)
	print("[film] " .. text)
	io.flush()
end

local function answer(player, text)
	player:sendTextMessage(MESSAGE_STATUS_CONSOLE_BLUE, "[film] " .. text)
end

local function zoneOf(id)
	local idx = ChaosCampaign and ChaosCampaign.idx
	for _, z in ipairs(idx and idx.zones or {}) do
		if z.id == id then
			return z
		end
	end
	for _, z in pairs(idx and idx.zoneById or {}) do
		if type(z) == "table" and z.id == id then
			return z
		end
	end
end

local function xyz(p)
	return p.x or p[1], p.y or p[2], p.z or p[3]
end

local function open(x, y, z)
	local tile = Tile(Position(x, y, z))
	return tile and tile:getGround() and not tile:hasFlag(TILESTATE_BLOCKSOLID) and not tile:hasFlag(TILESTATE_FLOORCHANGE)
		and not tile:hasFlag(TILESTATE_TELEPORT) and not tile:hasFlag(TILESTATE_PROTECTIONZONE)
end

-- the tile near the zone's start with the most open ground round it, so every monster of the pack has its place
local function arena(zone)
	local sx, sy, sz = xyz(zone.start)
	local best, bestN = nil, -1
	for dx = -40, 40, 4 do
		for dy = -40, 40, 4 do
			local x, y = sx + dx, sy + dy
			if open(x, y, sz) then
				local n = 0
				for ax = -6, 6 do
					for ay = -5, 5 do
						if open(x + ax, y + ay, sz) then
							n = n + 1
						end
					end
				end
				if n > bestN then
					best, bestN = Position(x, y, sz), n
				end
			end
		end
	end
	return best, bestN
end

local function clearMonsters(pos)
	for _, c in ipairs(Game.getSpectators(pos, false, false, 14, 14, 12, 12)) do
		if c:isMonster() and not c:getMaster() then
			c:remove()
		end
	end
end

local function cleanFloor(pos)
	for x = -9, 9 do
		for y = -7, 7 do
			local tile = Tile(Position(pos.x + x, pos.y + y, pos.z))
			for _, item in ipairs(tile and tile:getItems() or {}) do
				local kind = item:getType()
				if kind:isCorpse() or (kind:isMovable() and kind:isPickupable()) or kind:isMagicField() then
					item:remove()
				end
			end
		end
	end
end

-- the numbers of a take, once: at the death, or when the film asks for them
local function finish()
	log(("report: %.1f s, lost %d, healed %d, lowest %d%%, %s; health %%: %s"):format(take.ms / 1000, take.lost, take.healed,
		math.floor(100 * take.low / take.max), take.died and ("died at %.1f s"):format(take.died) or "alive", table.concat(take.line, " ")))
	if which == "before" and not take.died then
		lived = lived + 1
		if lived == 3 then
			size, lived = math.min(size + 1, MAX_SIZE), 0
		end
	end
	take = nil
end

local function sample(name, n)
	local player = Player(name)
	if not take or n ~= take.n then
		return
	end
	local hp = player and player:getHealth() or 0
	if hp < take.last then
		take.lost = take.lost + (take.last - hp)
	else
		take.healed = take.healed + (hp - take.last)
	end
	take.last, take.ms = hp, take.ms + SAMPLE_MS
	take.low = math.min(take.low, hp)
	take.line[#take.line + 1] = math.floor(100 * hp / take.max)
	if hp <= 0 then
		take.died = take.ms / 1000
		return finish()
	end
	addEvent(sample, SAMPLE_MS, name, n)
end

-- the pack in sight half a second in: a film without monsters is told in the log
local function count(name)
	local player, n, seen = Player(name), 0, {}
	for _, c in ipairs(player and Game.getSpectators(player:getPosition(), false, false, 9, 9, 7, 7) or {}) do
		if c:isMonster() then
			n = n + 1
			seen[n] = c:getName()
		end
	end
	log(("in sight: %d (%s)"):format(n, table.concat(seen, ", ")))
end

local acts = {}

-- what a death could take away: the two sides of the film must read the same here
local function strength(player)
	local worn = 0
	for slot = 1, 10 do
		if player:getSlotItem(slot) then
			worn = worn + 1
		end
	end
	return ("distance %d (own %d), magic %d (own %d), %d pieces worn"):format(player:getEffectiveSkillLevel(SKILL_DISTANCE),
		player:getSkillLevel(SKILL_DISTANCE), player:getMagicLevel(), player:getBaseMagicLevel(), worn)
end

-- the skill and magic levels of the first take, after a death took some; in small steps, since the server's rates multiply each of them
local function restoreSkills(player)
	local voc = player:getVocation()
	skillsWas = skillsWas or {distance = player:getSkillLevel(SKILL_DISTANCE), magic = player:getBaseMagicLevel()}
	for _ = 1, 4000 do
		local at = player:getSkillLevel(SKILL_DISTANCE)
		if at >= skillsWas.distance then
			break
		end
		player:addSkillTries(SKILL_DISTANCE, math.max(1, math.floor(voc:getRequiredSkillTries(SKILL_DISTANCE, at + 1) / 500)))
	end
	for _ = 1, 4000 do
		local at = player:getBaseMagicLevel()
		if at >= skillsWas.magic then
			break
		end
		player:addManaSpent(math.max(1, math.floor(voc:getRequiredManaSpent(at + 1) / 500)))
	end
end

function acts.leave(player)
	addEvent(function(name)
		local p = Player(name)
		if p then
			p:remove()
		end
	end, 3000, player:getName())
end

function acts.ranger(player, side)
	which = side
	local guard = Chaos.classes.guard
	guardWas = guardWas or guard.byVocation[3]
	guard.byVocation[3] = which == "before" and {{100, 0}} or guardWas
	if not spot then
		local zone = zoneOf(ZONE)
		if not zone then
			return answer(player, "no zone " .. ZONE)
		end
		local n
		spot, n = arena(zone)
		log(("arena %d,%d,%d with %d open tiles"):format(spot.x, spot.y, spot.z, n))
	end
	take = nil
	-- a death of the take before costs a level: every take starts with the experience of the first one
	xpWas = xpWas or player:getExperience()
	if player:getExperience() < xpWas then
		player:addExperience(xpWas - player:getExperience(), false)
	end
	restoreSkills(player)
	player:teleportTo(spot)
	local outfit = player:getOutfit()
	outfit.lookType, outfit.lookAddons = LOOK, 0
	player:setOutfit(outfit)
	clearMonsters(spot)
	cleanFloor(spot)
	player:addHealth("healing", player:getMaxHealth())
	player:addMana(player:getMaxMana())
	log(("take %s: guard %.2f at level %d, health %d, mana %d, %s"):format(which, ChaosClasses and ChaosClasses.guardReduction and
		ChaosClasses.guardReduction(3, player:getLevel()) or guard.byVocation[3][1][2], player:getLevel(), player:getMaxHealth(), player:getMaxMana(), strength(player)))
	answer(player, "ready " .. which)
end

function acts.fight(player, asked)
	if player:getPosition() ~= spot then
		log(("the player is not on the stage but at %d,%d,%d"):format(player:getPosition().x, player:getPosition().y, player:getPosition().z))
	end
	clearMonsters(spot)
	take = {n = os.time(), last = player:getHealth(), max = player:getMaxHealth(), low = player:getHealth(), lost = 0, healed = 0, ms = 0, line = {}}
	local made = {}
	for i = 1, tonumber(asked) or size do
		local name = PACK[(i - 1) % #PACK + 1]
		for k = 0, #OFFSETS - 1 do
			local o = OFFSETS[(i - 1 + k) % #OFFSETS + 1]
			local at = Position(spot.x + o[1], spot.y + o[2], spot.z)
			if open(at.x, at.y, at.z) and not Tile(at):getTopCreature() then
				local m = Game.createMonster(name, at, false, true)
				if m then
					m:setTarget(player)
					made[#made + 1] = ("%s@%d,%d"):format(name, o[1], o[2])
					break
				end
			end
		end
	end
	log("pack " .. table.concat(made, " ") .. "; " .. strength(player))
	addEvent(sample, SAMPLE_MS, player:getName(), take.n)
	for _, ms in ipairs({1, 500, 5000}) do
		addEvent(count, ms, player:getName())
	end
end

function acts.report()
	if take then
		finish()
	end
	if spot then
		clearMonsters(spot)
	end
end

-- what a view shows: fires and lights count most, walls and other blocking things a little
local function view(x, y, z)
	local n = 0
	for ax = -7, 7 do
		for ay = -5, 5 do
			local tile = Tile(Position(x + ax, y + ay, z))
			for _, item in ipairs(tile and tile:getItems() or {}) do
				local name = item:getName():lower()
				if name:find("fire") or name:find("flame") or name:find("torch") or name:find("brazier") or name:find("ember") then
					n = n + 5
				elseif name:find("wall") or name:find("ruin") or name:find("rubble") or name:find("house") then
					n = n + 1
				end
			end
		end
	end
	return n
end

function acts.place(player, param)
	local id, boss = param:match("^(%S+)%s*(%S*)")
	local zone = zoneOf(id)
	if not zone then
		return answer(player, "no zone " .. tostring(id))
	end
	if boss == "boss" then
		if not (zone.boss and zone.boss.at) then
			return answer(player, "no boss in " .. id)
		end
		local at = {xyz(zone.boss.at)}
		local name = zone.boss.name
		local who
		for _, c in ipairs(Game.getSpectators(Position(at[1], at[2], at[3]), false, false, 15, 15, 15, 15)) do
			if c:isMonster() then
				if c:getName() == name and not who then
					who = c
				else
					c:remove()
				end
			end
		end
		who = who or Game.createMonster(name, Position(at[1], at[2], at[3]), false, true)
		if not who then
			return answer(player, "no " .. name)
		end
		who:teleportTo(Position(at[1], at[2], at[3]))
		if who.setMovementBlocked then
			who:setMovementBlocked(true)
		end
		who:setDirection(DIRECTION_SOUTH)
		-- the view shows four tiles over the character and five under it, and the boss is three tiles tall: the character comes from the north and
		-- stops four tiles over the boss, who faces the camera
		for d = 4, 3, -1 do
			for far = 7, 3, -1 do
				if open(at[1], at[2] - d, at[3]) and open(at[1], at[2] - d - far, at[3]) then
					player:teleportTo(Position(at[1], at[2] - d - far, at[3]))
					if player:getPathTo(Position(at[1], at[2] - d, at[3]), 0, 0, true, true, 30) then
						log(("boss %s at %d,%d,%d, the walk ends %d tiles north of it"):format(name, at[1], at[2], at[3], d))
						return answer(player, ("go %d %d %d"):format(at[1], at[2] - d, at[3]))
					end
				end
			end
		end
		return answer(player, "no open way to the boss")
	end
	local b, floor = zone.copies[1].box, select(3, xyz(zone.start))
	local best, n
	for x = b[1] + 8, b[3] - 8, 3 do
		for y = b[2] + 6, b[4] - 6, 3 do
			if open(x, y, floor) then
				local v = view(x, y, floor)
				if not n or v > n then
					best, n = Position(x, y, floor), v
				end
			end
		end
	end
	-- walk in from ten to twenty tiles away, the way the engine finds
	player:teleportTo(best)
	local from
	for d = 18, 8, -2 do
		for _, o in ipairs({{0, 1}, {1, 1}, {-1, 1}, {1, 0}, {-1, 0}, {0, -1}, {1, -1}, {-1, -1}}) do
			local x, y = best.x + o[1] * d, best.y + o[2] * d
			if not from and open(x, y, best.z) then
				local path = player:getPathTo(Position(x, y, best.z), 0, 0, true, true, 30)
				if path and #path > 0 and #path <= d * 2 + 6 then
					from = Position(x, y, best.z)
				end
			end
		end
	end
	log(("place %s: view %d at %d,%d,%d, from %s"):format(id, n, best.x, best.y, best.z, from and (from.x .. "," .. from.y) or "the spot itself"))
	if from then
		player:teleportTo(from)
	end
	for _, at in ipairs({best, from or best}) do
		clearMonsters(at)
	end
	answer(player, ("go %d %d %d"):format(best.x, best.y, best.z))
end

-- the bots' setup leaves a character at a hunt of its level: it would die there before the first take
local safe = CreatureEvent("FilmStageLogin")
function safe.onLogin(player)
	if player:getStorageValue(7102900) == 1 and player:getName():match("^Tester %a+$") then
		player:teleportTo(player:getTown():getTemplePosition())
	end
	return true
end
safe:type("login")
safe:register()

local talk = TalkAction("!film")
function talk.onSay(player, words, param)
	local tester = player:getStorageValue(7102900) == 1 and player:getName():match("^Tester %a+$")
	if not tester and not player:getGroup():getAccess() then
		return true
	end
	local what, rest = param:match("^(%S+)%s*(.*)$")
	if acts[what] then
		local ok, err = pcall(acts[what], player, rest)
		if not ok then
			log("error " .. tostring(err))
			answer(player, "error")
		end
	end
	return false
end
talk:separator(" ")
talk:register()
