-- Guild halls: a guild-owned instance built at runtime (Game.createTile, like the arena, siege and rift slots), one
-- slot per guild that owns a hall. The engine has no call to remove a tile, so built slots stay for the server's
-- lifetime and a slot is reused when it changes owner (its fixtures are rebuilt).
-- Settings: guild_config.lua `hall` / `depot`. Pure rules: guild_core.lua. Runtime of levels / bank / window: guild.lua.
--
--   buying     the leader, at guild level hall.level, for hall.cost gold from the guild bank or their own gold
--   entry      a forcefield next to every temple (action id aid.enter): members of a guild with a hall go to their hall,
--              everyone else is refused; the daily guild hall scroll (level perk) does the same. The exit forcefield
--              (aid.exit) leads to the player's temple. Players cannot attack players inside a hall.
--   upgrades   (leader and vice-leaders, gold from the guild bank) teleport hub (portals to hunting areas), training
--              room (exercise dummies + a damage dummy), crafting bench (opens the crafting window), Guild Stash,
--              trophy room (statues with the guild's records), decoration tiers (floor and walls change look)
--   rent       weekly, paid from the guild bank when due (once a minute check). A bank that is short gives graceHours;
--              after that the upgrades are locked (their fixtures disappear, the depot is closed) until the rent is
--              paid (!guild rent, the window, or the next automatic try after a deposit). Nothing is deleted.
--   depot      drop an item on the Guild Stash (the large trunk) inside your hall: it is stored in chaos_guild_depot
--              (item id, count and attributes) and the item is removed; take it back from the Guild window. Every put
--              and take is logged. A take deletes the row first (one conditional DELETE) and only then creates the
--              item, so two fast clicks cannot duplicate it.
-- Lua 5.1 / LuaJIT compatible.

if not (ChaosTimezone and ChaosTimezone.date) then -- the game clock on Brasilia time (O439)
	if not pcall(dofile, "data/scripts/chaos/timezone_core.lua") then dofile("server/data/scripts/chaos/timezone_core.lua") end
end

if not Chaos then
	dofile("data/scripts/chaos/chaos_constants.lua")
end
if not Chaos.t then
	dofile("data/scripts/chaos/i18n_core.lua")
end
dofile("data/scripts/chaos/guild_core.lua")
dofile("data/scripts/chaos/guild_stash_core.lua")
if not ChaosCityPortals then
	dofile("data/scripts/chaos/cityportals.lua")
end
if not Chaos.guildConfig then
	Chaos.guildConfig = dofile("data/scripts/chaos/guild_config.lua")
end
local cfg = Chaos.guildConfig
local H = cfg.hall
ChaosGuild = ChaosGuild or {}
local G = ChaosGuild
local C = ChaosGuildCore
local T = cfg.tables
local OPCODE = ChaosOpcodes.guild or 252

G.halls = G.halls or {} -- guildId -> {slot, boughtAt, paidUntil, upgrades = {key = tier}}
G.built = G.built or {} -- slot -> {gid, sig} (what is built in the slot now)
G.unusable = G.unusable or {} -- slot -> true (a map tile is in the way)
G.dummyOf = G.dummyOf or {} -- slot -> creature id of the damage dummy
G.lockTold = G.lockTold or {} -- guildId -> true once the members were told the upgrades are locked
G.graceTold = G.graceTold or {} -- guildId -> os.time of the last "rent is due" reminder (once an hour)

local function log(text)
	print("[Chaos guild] " .. text)
end

local function now()
	return os.time()
end

local function P(t)
	return Position(t.x, t.y, t.z)
end

-- ---------------------------------------------------------------- state
function G.loadHalls()
	G.halls = {}
	for _, r in ipairs(Chaos.select(string.format("SELECT `guild_id`, `slot`, `bought_at`, `paid_until` FROM `%s`", T.hall),
			{{"guild_id", "n"}, {"slot", "n"}, {"bought_at", "n"}, {"paid_until", "n"}})) do
		G.halls[r.guild_id] = {slot = r.slot, boughtAt = r.bought_at, paidUntil = r.paid_until, upgrades = {}}
	end
	for _, r in ipairs(Chaos.select(string.format("SELECT `guild_id`, `upgrade`, `tier` FROM `%s`", T.upgrades),
			{{"guild_id", "n"}, {"upgrade", "s"}, {"tier", "n"}})) do
		local h = G.halls[r.guild_id]
		if h then
			h.upgrades[r.upgrade] = r.tier
		end
	end
	G.hallsLoaded = true
end

function G.hallOf(gid)
	if not G.hallsLoaded then
		G.loadHalls()
	end
	return gid and G.halls[gid] or nil
end

function G.rentStateOf(gid)
	local h = G.hallOf(gid)
	if not h then
		return nil, 0
	end
	return C.rentState(h.paidUntil, now(), cfg)
end

function G.activeOf(gid)
	local h = G.hallOf(gid)
	if not h then
		return {}
	end
	return C.activeUpgrades(h.upgrades, (G.rentStateOf(gid)))
end

local function guildOfSlot(slot)
	for gid, h in pairs(G.halls) do
		if h.slot == slot then
			return gid, h
		end
	end
	return nil
end

-- ---------------------------------------------------------------- building
local function groundIdOf(tile)
	local g = tile:getGround()
	if type(g) == "number" then
		return g
	end
	return g and g:getId() or nil
end

if not ChaosArenaLook then
	dofile("data/scripts/chaos/arenalook_core.lua") -- wall pieces (wallPlacer, wallIds)
end
local OUR_GROUNDS, OUR_WALLS = {}, {}
for _, d in pairs(H.decor) do
	OUR_GROUNDS[d.ground] = true
	ChaosArenaLook.wallIds(d.wall, OUR_WALLS) -- a wall set ("darkstone", "marble", ...) gives every piece
end
ChaosArenaLook.wallIds(H.ids.wall, OUR_WALLS)
-- the single wall ids the tiers used before the wall sets (5648 was a cave rock piece): a hall that still has them
-- changes look to the pieces
for _, id in ipairs({5648, 1111, 1049, 1025}) do
	OUR_WALLS[id] = true
end

-- the piece of every wall tile of a slot for the wall value `wall` (a set name: from the neighbours; an id: that id)
local function wallPlacerOf(foot, wall)
	local list = {}
	for _, t in ipairs(foot) do
		if t.wall then
			list[#list + 1] = t
		end
	end
	return ChaosArenaLook.wallPlacer(wall, list)
end
-- decoration tiers with a `dark` pair use the dark tile set when it is installed (guild_config.lua); the stock ids
-- stay in OUR_GROUNDS / OUR_WALLS, so halls built before still change look
if not ChaosDarkTiles then
	dofile("data/lib/chaos_dark_tiles.lua")
end
for _, d in pairs(H.decor) do
	if d.dark and not d.stock then
		local g, w = ChaosDarkTiles.id(d.dark.ground), ChaosDarkTiles.id(d.dark.wall)
		if g and w then
			d.stock = {ground = d.ground, wall = d.wall}
			d.ground, d.wall = g, w
			OUR_GROUNDS[g] = true
			OUR_WALLS[w] = true
		end
	end
end

-- create the tiles of a slot once; false + reason when a map tile is in the way (the slot is marked unusable)
function G.buildSlot(slot)
	if G.unusable[slot] then
		return false, "slot unusable"
	end
	local foot = C.footprint(slot, cfg)
	for _, t in ipairs(foot) do
		local tile = Tile(P(t))
		if tile then
			local gid = groundIdOf(tile)
			if not OUR_GROUNDS[gid] or (tile.getHouse and tile:getHouse()) then
				G.unusable[slot] = true
				log(string.format("hall slot %d unusable: tile %d,%d,%d is in the map", slot, t.x, t.y, t.z))
				return false, "tile in the map"
			end
		end
	end
	local wallAt = wallPlacerOf(foot, H.ids.wall)
	for _, t in ipairs(foot) do
		local pos = P(t)
		local tile = Tile(pos) or Game.createTile(pos, true)
		if tile then
			if not tile:getGround() then
				Game.createItem(H.ids.ground, 1, pos)
			end
			if t.wall then
				local hasWall = false
				for id in pairs(OUR_WALLS) do
					if tile:getItemById(id) then
						hasWall = true
					end
				end
				if not hasWall then
					Game.createItem(wallAt(t.x, t.y), 1, pos)
				end
			end
		end
	end
	return true
end

-- every fixture item id (removed from a fixture position when that fixture is not wanted)
local FIXTURES = {[H.ids.portal] = true, [H.ids.basin] = true, [H.ids.flag] = true, [H.ids.bench] = true, [H.ids.depot] = true}
for _, id in ipairs(H.ids.dummies) do
	FIXTURES[id] = true
end
for _, id in ipairs(H.ids.trophies) do
	FIXTURES[id] = true
end

-- make the item at pos exactly `id` with action id `aid` (or nothing when id is nil); returns the item
local function fixture(pos, id, aid, description)
	local tile = Tile(P(pos))
	if not tile then
		return nil
	end
	local keep
	for _, item in ipairs(tile:getItems() or {}) do
		local iid = item:getId()
		if FIXTURES[iid] then
			if id and iid == id and not keep then
				keep = item
			else
				item:remove()
			end
		end
	end
	if id and not keep then
		keep = Game.createItem(id, 1, P(pos))
	end
	if keep then
		if aid then
			keep:setActionId(aid)
		end
		if description then
			keep:setAttribute(ITEM_ATTRIBUTE_DESCRIPTION, description)
		end
	end
	return keep
end

local function trophyTexts(gid)
	local s = G.statsOf(gid)
	local r = G.row(gid)
	local top = Chaos.select(string.format("SELECT p.`name`, SUM(c.`amount`) AS `n` FROM `%s` c JOIN `players` p ON p.`id` = c.`player_id` " ..
		"WHERE c.`guild_id` = %d GROUP BY c.`player_id` ORDER BY `n` DESC LIMIT 3", T.contrib, gid), {{"name", "s"}, {"n", "n"}})
	local names = {}
	for _, t in ipairs(top) do
		names[#names + 1] = string.format("%s (%s)", t.name, C.money(t.n))
	end
	return {
		-- the statue texts are translated when an item is looked at (itemdesc_i18n.lua): no plural suffixes
		string.format("Guild Siege wins: %d of %d.", s.siegeWins or 0, s.sieges or 0),
		string.format("World bosses: %d victories shared by the members.", s.worldboss or 0) ..
			((s.raidClears or 0) > 0 and string.format(" The Ashen Sepulchre: %d raid trophies.", s.raidClears) or ""),
		string.format("Records: highest rift tier %d, %d rifts sealed, %d bounties, %d invasions defended.", s.riftBest or 0,
			s.rift or 0, s.bounty or 0, s.invasion or 0),
		string.format("Guild level %d (%s GXP).", r.level, C.money(r.xp)) ..
			(#names > 0 and string.format(" Top contributors: %s.", table.concat(names, ", ")) or "")
	}
end

local function dummyMonsterName()
	for _, name in ipairs(H.dummyMonsters or {}) do
		if MonsterType(name) then
			return name
		end
	end
	return nil
end

local function setDecor(slot, tier)
	local d = H.decor[tier] or H.decor[0]
	local foot = C.footprint(slot, cfg)
	local wallAt = wallPlacerOf(foot, d.wall)
	for _, t in ipairs(foot) do
		local tile = Tile(P(t))
		if tile then
			local g = tile:getGround()
			if g and type(g) ~= "number" and g:getId() ~= d.ground and OUR_GROUNDS[g:getId()] then
				g:transform(d.ground)
			end
			if t.wall then
				local want = wallAt(t.x, t.y)
				for id in pairs(OUR_WALLS) do
					local w = tile:getItemById(id)
					if w and id ~= want then
						w:transform(want)
					end
				end
			end
		end
	end
end

-- (re)place the fixtures of a guild's hall for the upgrades that work now
function G.furnish(gid)
	local h = G.hallOf(gid)
	if not h then
		return false
	end
	local okBuild = G.buildSlot(h.slot)
	if not okBuild then
		return false
	end
	local L = C.layout(h.slot, cfg)
	local active = G.activeOf(gid)
	local A = H.aid
	setDecor(h.slot, active.decor or 0)
	fixture(L.exit, H.ids.portal, A.exit, "The way back to your temple.")
	-- every tier's wall is a 2x2 sprite: a corner basin with the wall to its south or east stands one tile in (the exit
	-- forcefield stays where it is, two steps from the arrival)
	local box = L.box
	local function onWall(x, y)
		return x == box.x1 or x == box.x2 or y == box.y1 or y == box.y2
	end
	for _, p in ipairs(L.basins) do
		fixture(ChaosArenaLook.clearOfWall(p, onWall, 2), H.ids.basin)
	end
	for _, p in ipairs(L.flags) do
		fixture(p, H.ids.flag, nil, "The banner of " .. G.nameOf(gid) .. ".")
	end
	for i, p in ipairs(L.hub) do
		local dest = H.hub[i]
		if active.hub and dest then
			fixture(p, H.ids.portal, A.hub, string.format("Teleport to %s (level %d+).", dest.name, dest.level or 0))
		else
			fixture(p, nil)
		end
	end
	for i, p in ipairs(L.dummies) do
		fixture(p, active.training and H.ids.dummies[(i - 1) % #H.ids.dummies + 1] or nil)
	end
	local cid = G.dummyOf[h.slot]
	local creature = cid and Creature(cid)
	local dname = dummyMonsterName()
	if active.training and dname then
		if not creature then
			local m = Game.createMonster(dname, P(L.dummyMonster), false, true)
			G.dummyOf[h.slot] = m and m:getId() or nil
		end
	elseif creature then
		creature:remove()
		G.dummyOf[h.slot] = nil
	end
	fixture(L.bench, active.crafting and H.ids.bench or nil, A.bench, "The guild's crafting bench. Use it to craft.")
	fixture(L.depot, active.depot and H.ids.depot or nil, A.depot,
		"The Guild Stash. Drop an item on it to store it for the guild; use it to see what is inside.")
	local texts = active.trophy and trophyTexts(gid) or {}
	for i, p in ipairs(L.trophies) do
		fixture(p, active.trophy and H.ids.trophies[i] or nil, A.trophy, texts[i])
	end
	G.built[h.slot] = {gid = gid, sig = G.signature(gid)}
	return true
end

-- what the furnished slot should look like (changes -> furnish again)
function G.signature(gid)
	local h = G.hallOf(gid)
	if not h then
		return ""
	end
	local active = G.activeOf(gid)
	local keys = {}
	for k, tier in pairs(active) do
		keys[#keys + 1] = k .. tier
	end
	table.sort(keys)
	return table.concat(keys, ",")
end

local function ensureFurnished(gid)
	local h = G.hallOf(gid)
	local b = h and G.built[h.slot]
	if not b or b.gid ~= gid or b.sig ~= G.signature(gid) then
		return G.furnish(gid)
	end
	return true
end

-- ---------------------------------------------------------------- entering and leaving
function G.inHall(pos)
	local slot = C.slotAt(pos, cfg)
	if not slot or not G.built[slot] then
		return nil
	end
	return slot, (guildOfSlot(slot))
end

-- send a member to their guild's hall (staffGid: a staff member to any guild's hall). false when there is none.
function G.enterHall(player, quiet, staffGid)
	local gid = staffGid or G.guildOf(player)
	local h = gid and G.hallOf(gid)
	if not h then
		return false
	end
	if not ensureFurnished(gid) then
		player:sendCancelMessage(Chaos.t(player, "The guild hall cannot be built right now. Tell a gamemaster."))
		return false
	end
	local L = C.layout(h.slot, cfg)
	player:getPosition():sendMagicEffect(CONST_ME_TELEPORT)
	player:teleportTo(P(L.arrival))
	P(L.arrival):sendMagicEffect(CONST_ME_TELEPORT)
	local state = G.rentStateOf(gid)
	player:sendTextMessage(MESSAGE_EVENT_ADVANCE, Chaos.t(player, "Welcome to the hall of %s.%s", G.nameOf(gid),
		state == "locked" and Chaos.t(player, " The rent is unpaid: the upgrades are locked.") or
		(state == "grace" and Chaos.t(player, " The rent is due: pay it before the upgrades lock.") or "")))
	return true
end

local function templeOf(player)
	if H.exitPosition then
		return P(H.exitPosition)
	end
	local town = player:getTown()
	return town and town:getTemplePosition() or player:getPosition()
end

local function pushBack(player, fromPosition, text)
	player:sendCancelMessage(Chaos.tx(player, text))
	player:teleportTo(fromPosition, true)
	fromPosition:sendMagicEffect(CONST_ME_POFF)
end

local enter = MoveEvent()
function enter.onStepIn(creature, item, position, fromPosition)
	local player = creature:getPlayer()
	if not player then
		return true
	end
	local gid = G.guildOf(player)
	if not gid then
		pushBack(player, fromPosition, "Only guild members may enter a guild hall.")
		return true
	end
	if not G.hallOf(gid) then
		pushBack(player, fromPosition, "Your guild owns no guild hall.")
		return true
	end
	if Chaos.cargoStep(player, fromPosition) then -- O1353
		return true
	end
	if not G.enterHall(player) then
		pushBack(player, fromPosition, "Your guild hall cannot be entered right now.")
	end
	return true
end
enter:type("stepin")
enter:aid(H.aid.enter)
enter:register()

local exit = MoveEvent()
function exit.onStepIn(creature, item, position, fromPosition)
	local player = creature:getPlayer()
	if not player then
		return true
	end
	local temple = templeOf(player)
	player:teleportTo(temple)
	temple:sendMagicEffect(CONST_ME_TELEPORT)
	return true
end
exit:type("stepin")
exit:aid(H.aid.exit)
exit:register()

-- the nearest free walkable tile around pos (within 3 tiles)
local function landing(pos)
	local p = C.landingSpot(pos, function(x, y, z)
		local tile = Tile(Position(x, y, z))
		return tile and tile:getGround() and not tile:hasProperty(CONST_PROP_BLOCKSOLID)
			and not tile:hasProperty(CONST_PROP_BLOCKPATH) and not tile:getTopCreature()
			and not (tile.getHouse and tile:getHouse())
	end)
	return p and Position(p.x, p.y, p.z)
end

local hub = MoveEvent()
function hub.onStepIn(creature, item, position, fromPosition)
	local player = creature:getPlayer()
	if not player then
		return true
	end
	local slot, gid = G.inHall(position)
	if not slot or not G.activeOf(gid).hub then
		pushBack(player, fromPosition, "The teleport hub is locked.")
		return true
	end
	local L = C.layout(slot, cfg)
	local index
	for i, p in ipairs(L.hub) do
		if p.x == position.x and p.y == position.y then
			index = i
		end
	end
	local dest = index and H.hub[index]
	local gate = C.hubGate(dest, player:getLevel())
	if gate and gate ~= "nowhere" then
		pushBack(player, fromPosition, gate)
		return true
	end
	if Chaos.cargoStep(player, fromPosition) then -- O1353
		return true
	end
	local to = dest and landing(dest.pos)
	if not to then
		pushBack(player, fromPosition, "This portal leads nowhere right now.")
		return true
	end
	player:teleportTo(to)
	to:sendMagicEffect(CONST_ME_TELEPORT)
	player:sendTextMessage(MESSAGE_INFO_DESCR, Chaos.t(player, "The guild portal takes you to %s.", dest.name))
	return true
end
hub:type("stepin")
hub:aid(H.aid.hub)
hub:register()

-- the way back from each hub destination (hall.hub[i].back): into the guild's hall, else to the temple
local hubBack = MoveEvent()
function hubBack.onStepIn(creature, item, position, fromPosition)
	local player = creature:getPlayer()
	if not player then
		return true
	end
	if Chaos.cargoStep(player, fromPosition) then -- O1353
		return true
	end
	local gid = G.guildOf(player)
	if gid and G.hallOf(gid) and G.enterHall(player) then
		return true
	end
	local temple = templeOf(player)
	player:teleportTo(temple)
	temple:sendMagicEffect(CONST_ME_TELEPORT)
	return true
end
hubBack:type("stepin")
hubBack:aid(H.aid.hubBack)
hubBack:register()

-- the forcefields of the ways back (runtime items, made at startup where missing)
function G.placeHubReturns()
	local made = 0
	if (Chaos.campaignActive and Chaos.campaignActive()) then
		return made -- the teleport hub's hunting areas are on the base map only
	end
	for _, d in ipairs(H.hub or {}) do
		if d.back and H.aid.hubBack then
			local pos = P(d.back)
			local tile = Tile(pos)
			local it = tile and tile:getItemById(H.ids.portal)
			if not tile or not tile:getGround() then
				log(string.format("no tile for the way back from %s at %d,%d,%d", d.name, d.back.x, d.back.y, d.back.z))
			elseif not (it and it:getActionId() == H.aid.hubBack) then
				it = Game.createItem(H.ids.portal, 1, pos)
				if it then
					it:setActionId(H.aid.hubBack)
					pcall(function() it:setAttribute(ITEM_ATTRIBUTE_DESCRIPTION, "Back to the guild hall (or your temple).") end)
					made = made + 1
				end
			end
		end
	end
	return made
end

-- the Guild Hall Portal of every town (runtime items; created at startup and checked once a minute): cityportals.lua
-- puts it in the portal gallery at Cinderhold's temple and on a fixed spot next to every other temple
-- (cityportals_config.lua), labelled and marked by cityportals_fx.lua. `portalPositions` (fixed tiles) still
-- replaces all of that when set.
function G.placePortals(say)
	G.portals = G.portals or {}
	local CP = ChaosCityPortals
	if H.portalPositions and #H.portalPositions > 0 then
		local made = 0
		for _, p in ipairs(H.portalPositions) do
			local pos = P(p)
			local tile = Tile(pos)
			local it = tile and tile:getItemById(H.ids.portal)
			if tile and not (it and it:getActionId() == H.aid.enter) then
				it = Game.createItem(H.ids.portal, 1, pos)
				if it then
					it:setActionId(H.aid.enter)
					made = made + 1
				end
			end
			if it then
				CP.register("guildhall", H.aid.enter, pos, p.town)
			end
		end
		return made
	end
	return (CP.place({kind = "guildhall", aid = H.aid.enter, item = H.ids.portal, offsets = H.portalOffsets,
		log = say and log or nil}))
end

-- ---------------------------------------------------------------- buying
local function rankOf(player)
	local gid, _, rank = G.guildOf(player)
	return gid, rank or 0
end

function G.buyHall(player, from)
	local gid, rank = rankOf(player)
	if ChaosRateLimit and not ChaosRateLimit.allow(player, "guild.money", 1000) then
		return false, "Slow down."
	end
	-- closed test mode (O592): the leader of a tester guild (G.guildOf gives a tester only its tester guild, and only with the
	-- switch on) gets the hall for nothing, at any guild level: the bots cannot earn 5,000,000 gold, and the guild boss needs a hall
	local free = gid ~= nil and Chaos.isTester(player)
	local blocked = not free and G.seasonBlocked(player)
	if blocked then
		return false, blocked
	end
	local r = gid and G.row(gid) or {}
	local money = Chaos.totalMoney(player)
	local err = C.hallBuyError({guildId = gid, rank = rank, level = gid and G.levelOf(gid) or 0, hasHall = gid and G.hallOf(gid) ~= nil,
		from = from, bank = r.bank or 0, money = money, free = free}, cfg)
	if err then
		return false, err
	end
	-- a slot first (nothing is charged when none can be built)
	local used = {}
	for _, h in pairs(G.halls) do
		used[h.slot] = true
	end
	local slot
	while true do
		slot = C.allocSlot(used, G.unusable, H.maxSlots)
		if not slot then
			return false, "No guild hall slot is free. Tell a gamemaster."
		end
		if G.buildSlot(slot) then
			break
		end
	end
	-- pay
	local paid
	if free then
		paid = true
	elseif from == "bank" then
		paid = G.spend(gid, H.cost)
	else
		paid = G.payFromPlayer(player, H.cost)
	end
	if not paid then
		return false, "Not enough gold."
	end
	local t = now()
	local period = (free and 3650 or H.rent.periodDays) * 86400 -- a tester hall never falls due
	local n = G.exec(string.format("INSERT IGNORE INTO `%s` (`guild_id`, `slot`, `bought_at`, `paid_until`) VALUES (%d, %d, %d, %d)",
		T.hall, gid, slot, t, t + period))
	if n ~= 1 then
		if not free and from == "bank" then
			G.credit(gid, H.cost)
		elseif not free then
			player:setBankBalance(player:getBankBalance() + H.cost)
		end
		G.logRow(gid, player, "refund", free and 0 or H.cost, 0, 0, "hall purchase failed")
		return false, "The purchase failed; the gold was returned."
	end
	G.halls[gid] = {slot = slot, boughtAt = t, paidUntil = t + period, upgrades = {}}
	G.built[slot] = nil
	if free then
		G.testerHalls = G.testerHalls or {}
		G.testerHalls[gid] = slot
	end
	G.logRow(gid, player, "hall", free and 0 or H.cost, 0, slot, string.format("bought the guild hall (slot %d, %s)", slot,
		free and "free for the testers" or (from == "bank" and "guild bank" or "own gold")))
	G.furnish(gid)
	G.tellGuild(gid, string.format("%s bought a guild hall for %s! Enter it through the portal in the main city.",
		player:getName(), G.nameOf(gid)))
	if free then
		return true, "Your guild owns a guild hall now (free for the test guilds)."
	end
	return true, string.format("Your guild owns a guild hall now. The first week's rent is paid; next rent: %s gold.",
		C.money(C.rentAmount({}, cfg)))
end

function G.buyUpgrade(player, key)
	local gid, rank = rankOf(player)
	if not gid then
		return false, "You are not in a guild."
	end
	if ChaosRateLimit and not ChaosRateLimit.allow(player, "guild.money", 1000) then
		return false, "Slow down."
	end
	local h = G.hallOf(gid)
	local info = {rank = rank, level = G.levelOf(gid), hasHall = h ~= nil, upgrades = h and h.upgrades or {},
		rentState = h and (G.rentStateOf(gid)) or nil, bank = G.row(gid).bank}
	local err, nextTier, tierNo = C.upgradeError(key, info, cfg)
	if err then
		return false, err
	end
	local def = C.upgradeDef(key, cfg)
	if not G.spend(gid, nextTier.cost) then
		return false, "The guild bank does not hold enough gold."
	end
	local n
	if tierNo == 1 then
		n = G.exec(string.format("INSERT IGNORE INTO `%s` (`guild_id`, `upgrade`, `tier`, `bought_at`) VALUES (%d, %s, 1, %d)",
			T.upgrades, gid, db.escapeString(key), now()))
	else
		n = G.exec(string.format("UPDATE `%s` SET `tier` = %d, `bought_at` = %d WHERE `guild_id` = %d AND `upgrade` = %s AND `tier` = %d",
			T.upgrades, tierNo, now(), gid, db.escapeString(key), tierNo - 1))
	end
	if n ~= 1 then
		G.credit(gid, nextTier.cost)
		G.logRow(gid, player, "refund", nextTier.cost, 0, 0, def.name .. " purchase failed")
		G.loadHalls()
		return false, "The upgrade failed; the gold went back to the guild bank."
	end
	h.upgrades[key] = tierNo
	G.logRow(gid, player, "upgrade", nextTier.cost, 0, tierNo, string.format("%s%s", def.name, #def.tiers > 1 and (" tier " .. tierNo) or ""))
	G.furnish(gid)
	G.tellGuild(gid, string.format("%s added %s%s to the guild hall.", player:getName(), def.name,
		#def.tiers > 1 and (" (tier " .. tierNo .. ")") or ""))
	return true, string.format("%s bought for %s gold. Weekly rent is now %s gold.", def.name, C.money(nextTier.cost),
		C.money(C.rentAmount(h.upgrades, cfg)))
end

-- ---------------------------------------------------------------- rent
-- pay one period from the guild bank; by = the player who paid (nil: automatic)
function G.payRent(gid, by)
	local h = G.hallOf(gid)
	if not h then
		return false, "Your guild has no guild hall."
	end
	local amount = C.rentAmount(h.upgrades, cfg)
	local old = h.paidUntil
	local newUntil = C.rentPaidUntil(old, now(), cfg)
	if not G.spend(gid, amount) then
		return false, string.format("The guild bank holds %s gold; the rent is %s.", C.money(G.row(gid).bank), C.money(amount))
	end
	local n = G.exec(string.format("UPDATE `%s` SET `paid_until` = %d WHERE `guild_id` = %d AND `paid_until` = %d", T.hall, newUntil, gid, old))
	if n ~= 1 then
		G.credit(gid, amount)
		G.logRow(gid, by, "refund", amount, 0, 0, "rent payment failed")
		G.loadHalls()
		return false, "The payment failed; the gold went back to the guild bank."
	end
	h.paidUntil = newUntil
	G.lockTold[gid] = nil
	G.logRow(gid, by or {guid = 0, name = "Guild bank"}, "rent", amount, 0, 0,
		"rent paid until " .. ChaosTimezone.date("%d.%m.%Y %H:%M", newUntil))
	ensureFurnished(gid)
	return true, string.format("Rent of %s gold paid; the hall is paid until %s.", C.money(amount), ChaosTimezone.date("%d.%m %H:%M", newUntil))
end

function G.payRentBy(player)
	local gid, rank = rankOf(player)
	if not gid then
		return false, "You are not in a guild."
	end
	if rank < H.upgradeRank then
		return false, "Only the guild leader or a vice-leader can pay the rent."
	end
	if ChaosRateLimit and not ChaosRateLimit.allow(player, "guild.money", 1000) then
		return false, "Slow down."
	end
	local h = G.hallOf(gid)
	if h and C.rentState(h.paidUntil, now(), cfg) == "paid" and h.paidUntil - now() > H.rent.periodDays * 86400 then
		return false, "The rent is already paid for more than a week ahead."
	end
	return G.payRent(gid, player)
end

-- staff test helper: due (paid_until = now, in grace), lock (past the grace time), paid (a week ahead)
function G.staffRent(gid, what)
	local h = G.hallOf(gid)
	if not h then
		return "That guild has no hall."
	end
	local t = now()
	local v = what == "lock" and (t - H.rent.graceHours * 3600 - 60) or (what == "due" and t - 60 or t + H.rent.periodDays * 86400)
	db.query(string.format("UPDATE `%s` SET `paid_until` = %d WHERE `guild_id` = %d", T.hall, v, gid))
	h.paidUntil = v
	G.logRow(gid, {guid = 0, name = "Staff"}, "rent", 0, 0, 0, "staff set the rent to " .. what)
	G.hallThink(true)
	return string.format("Rent of %s: %s (paid until %s).", G.nameOf(gid), (G.rentStateOf(gid)), ChaosTimezone.date("%d.%m %H:%M", v))
end

-- once a minute: automatic rent, locks, fixtures, players who do not belong in a hall
function G.hallThink(noPay)
	if not G.hallsLoaded then
		G.loadHalls()
	end
	G.placePortals()
	-- a tester hall whose guild the clean-up (tester_closed.py) removed: dropped here, its slot is free again (O592)
	for gid, slot in pairs(G.testerHalls or {}) do
		local rows = Chaos.select(string.format("SELECT COUNT(*) AS `n` FROM `%s` WHERE `guild_id` = %d", T.hall, gid), {{"n", "n"}})
		if rows[1] and rows[1].n == 0 then
			G.testerHalls[gid], G.halls[gid], G.built[slot] = nil, nil, nil
		end
	end
	for gid, h in pairs(G.halls) do
		local state = C.rentState(h.paidUntil, now(), cfg)
		if state ~= "paid" and not noPay then
			local ok = G.payRent(gid, nil)
			if ok then
				G.tellGuild(gid, "The guild hall's rent was paid from the guild bank.")
				state = "paid"
			end
		end
		if state == "locked" and not G.lockTold[gid] then
			G.lockTold[gid] = true
			G.tellGuild(gid, string.format("The guild hall's rent (%s gold) is unpaid: its upgrades are locked until it is paid (Social > Guild).",
				C.money(C.rentAmount(h.upgrades, cfg))))
		elseif state == "grace" and not noPay and now() - (G.graceTold[gid] or 0) >= 3600 then
			G.graceTold[gid] = now()
			G.tellGuild(gid, string.format("The guild hall's rent is due and the guild bank is short. The upgrades lock in %s.",
				C.durationText(h.paidUntil + H.rent.graceHours * 3600 - now())), MESSAGE_STATUS_SMALL)
		end
		local b = G.built[h.slot]
		if b and (b.gid ~= gid or b.sig ~= G.signature(gid)) then
			G.furnish(gid)
		end
	end
	for _, p in ipairs(Game.getPlayers()) do
		G.checkInside(p)
	end
end

-- a player inside a hall that is not their guild's goes to the temple
function G.checkInside(player)
	local slot, gid = G.inHall(player:getPosition())
	if not slot or player:getGroup():getAccess() then
		return
	end
	local own = G.guildOf(player)
	if not gid or own ~= gid then
		local temple = templeOf(player)
		player:teleportTo(temple)
		temple:sendMagicEffect(CONST_ME_TELEPORT)
		player:sendTextMessage(MESSAGE_EVENT_ADVANCE, Chaos.t(player, "You are not a member of this hall's guild."))
	end
end

function G.onLoginHall(player)
	G.checkInside(player)
	-- O1006: the new member wait of the Guild Stash counts from the first login seen in the guild
	local gid = G.guildOf(player)
	if gid and G.stashJoinedAt then
		G.stashJoinedAt(gid, player:getGuid())
	end
end

-- no player-versus-player inside the halls
local pvp = EventCallback
pvp.onTargetCombat = function(creature, target)
	if creature and target and creature:isPlayer() and target:isPlayer() and (G.inHall(target:getPosition()) or G.inHall(creature:getPosition())) then
		return RETURNVALUE_YOUMAYNOTATTACKTHISPLAYER
	end
	return RETURNVALUE_NOERROR
end
pvp:register(60)

-- ---------------------------------------------------------------- crafting bench, depot chest
local bench = Action()
function bench.onUse(player, item, fromPosition, target, toPosition, isHotkey)
	local slot, gid = G.inHall(item:getPosition())
	if not slot or not G.activeOf(gid).crafting then
		player:sendCancelMessage(Chaos.t(player, "The crafting bench is locked."))
		return true
	end
	Chaos.send(player, OPCODE, "openModule", {name = "game_crafting"})
	return true
end
bench:aid(H.aid.bench)
bench:register()

local depotUse = Action()
function depotUse.onUse(player, item, fromPosition, target, toPosition, isHotkey)
	-- O1006: the Guild Stash window (guild_stash_core.lua); it opens here only
	G.sendStash(player, true)
	return true
end
depotUse:aid(H.aid.depot)
depotUse:register()

-- attributes copied with a depot item
local STD = {
	{"ITEM_ATTRIBUTE_DESCRIPTION", "s"}, {"ITEM_ATTRIBUTE_TEXT", "s"}, {"ITEM_ATTRIBUTE_WRITER", "s"}, {"ITEM_ATTRIBUTE_DATE", "n"},
	{"ITEM_ATTRIBUTE_NAME", "s"}, {"ITEM_ATTRIBUTE_ARTICLE", "s"}, {"ITEM_ATTRIBUTE_PLURALNAME", "s"},
	{"ITEM_ATTRIBUTE_ACTIONID", "n"}, {"ITEM_ATTRIBUTE_ATTACK", "n"}, {"ITEM_ATTRIBUTE_DEFENSE", "n"},
	{"ITEM_ATTRIBUTE_EXTRADEFENSE", "n"}, {"ITEM_ATTRIBUTE_ARMOR", "n"}, {"ITEM_ATTRIBUTE_HITCHANCE", "n"},
	{"ITEM_ATTRIBUTE_SHOOTRANGE", "n"}, {"ITEM_ATTRIBUTE_CHARGES", "n"}, {"ITEM_ATTRIBUTE_DURATION", "n"},
	{"ITEM_ATTRIBUTE_ATTACK_SPEED", "n"}
}

local customKeys
local function depotCustomKeys()
	if customKeys then
		return customKeys
	end
	local seen, list = {}, {}
	local function add(k)
		if type(k) == "string" and not seen[k] then
			seen[k] = true
			list[#list + 1] = k
		end
	end
	for _, k in ipairs(cfg.depot.customKeys or {}) do
		add(k)
	end
	if ChaosCrafting then
		for _, v in pairs(ChaosCrafting) do
			if type(v) == "table" then
				for _, e in pairs(v) do
					if type(e) == "table" then
						for _, k in ipairs({e.key, e.key2}) do
							for _, prefix in ipairs(cfg.depot.customPrefixes or {}) do
								if type(k) == "string" and k:sub(1, #prefix) == prefix then
									add(k)
								end
							end
						end
					end
				end
			end
		end
	end
	-- the item level, every modifier and its tier mark (chaos_crafting.lua C.attributeKeys)
	if ChaosCrafting and ChaosCrafting.attributeKeys then
		for _, k in ipairs(ChaosCrafting.attributeKeys()) do
			add(k)
		end
	end
	if ChaosCharms and ChaosCharms.attributeKeys then
		for _, k in ipairs(ChaosCharms.attributeKeys()) do
			add(k)
		end
	end
	if ChaosItemCodec and ChaosItemCodec.customKeys then
		for _, k in ipairs(ChaosItemCodec.customKeys()) do
			add(k)
		end
	end
	customKeys = list
	return list
end

local function readAttrs(item)
	local list = {}
	for _, a in ipairs(STD) do
		local c = _G[a[1]]
		if c and item:hasAttribute(c) then
			local v = item:getAttribute(c)
			if v ~= nil and v ~= "" and v ~= 0 then
				list[#list + 1] = {"@" .. a[1], v}
			end
		end
	end
	for _, k in ipairs(depotCustomKeys()) do
		local v = item:getCustomAttribute(k)
		if v ~= nil then
			list[#list + 1] = {k, v}
		end
	end
	return list
end

local function writeAttrs(item, list)
	for _, a in ipairs(list) do
		local k, v = a[1], a[2]
		if k:sub(1, 1) == "@" then
			local c = _G[k:sub(2)]
			if c then
				item:setAttribute(c, v)
			end
		else
			item:setCustomAttribute(k, v)
		end
	end
end

-- ---------------------------------------------------------------- Guild Stash window (O1006)
-- The rules: guild_stash_core.lua (tests/guild_stash_test.lua); the engine glue on mocks: tests/guild_stash_engine_test.lua.
-- The window opens at the trunk only (the stash upgrade of the hall); every action checks that the player stands in the
-- own guild's hall. Entries keep their tab (`tab`, old rows are tab 1) and their pin (`pinned`); categories are read from
-- the item type (the player stash's classes). Withdrawals a day are counted per rule in chaos_guild_stash_daily (the
-- Brasilia day of Chaos.dayKey); a reserved count is given back when the take fails.
local SC = ChaosGuildStashCore
G.stashTabOf = G.stashTabOf or {} -- guid -> the tab the window shows (a drop on the trunk goes there)
G.stashCatCache = G.stashCatCache or {} -- item id -> category

local function inOwnHall(player, gid)
	local slot, hallGid = G.inHall(player:getPosition())
	return slot ~= nil and gid ~= nil and hallGid == gid
end
G.stashInOwnHall = inOwnHall

local function depotUsed(gid)
	local r = Chaos.select(string.format("SELECT COUNT(*) AS `n` FROM `%s` WHERE `guild_id` = %d", T.depot, gid), {{"n", "n"}})[1]
	return r and r.n or 0
end

function G.stashSettings(gid)
	local r = Chaos.select(string.format("SELECT `vice_edit`, `new_days` FROM `%s` WHERE `guild_id` = %d", T.stashSettings, gid),
		{{"vice_edit", "n"}, {"new_days", "n"}})[1]
	return SC.normSettings(r and {viceEdit = r.vice_edit == 1, newDays = r.new_days} or nil, cfg)
end

-- tab count, names {[tab] = name}
function G.stashTabs(gid)
	local bought, names = 0, {}
	for _, r in ipairs(Chaos.select(string.format("SELECT `tab`, `name` FROM `%s` WHERE `guild_id` = %d", T.stashTabs, gid),
			{{"tab", "n"}, {"name", "s"}})) do
		if r.tab >= 2 then
			bought = bought + 1
		end
		if r.name ~= "" then
			names[r.tab] = r.name
		end
	end
	return SC.tabCount(bought, cfg), names
end

function G.stashRules(gid)
	local list = {}
	for _, r in ipairs(Chaos.select(string.format("SELECT `id`, `who`, `who_id`, `scope`, `scope_id`, `tab`, `can_view`, `can_deposit`, " ..
			"`can_withdraw`, `daily_limit` FROM `%s` WHERE `guild_id` = %d ORDER BY `id`", T.stashRules, gid),
			{{"id", "n"}, {"who", "s"}, {"who_id", "n"}, {"scope", "s"}, {"scope_id", "s"}, {"tab", "n"}, {"can_view", "n"},
			{"can_deposit", "n"}, {"can_withdraw", "n"}, {"daily_limit", "n"}})) do
		local rule = SC.normRule({id = r.id, who = r.who, whoId = r.who_id, scope = r.scope,
			scopeId = r.scope == "item" and tonumber(r.scope_id) or r.scope_id, tab = r.tab, view = r.can_view == 1,
			deposit = r.can_deposit == 1, withdraw = r.can_withdraw == 1, limit = r.daily_limit}, cfg, nil)
		if rule then
			list[#list + 1] = rule
		end
	end
	return list
end

-- the members of a guild {guid -> rank} and the list for the window {{guid, name, rank}}
function G.stashMembers(gid, all)
	local ranks, list = {}, {}
	local limitSql = all and "" or string.format(" LIMIT %d", cfg.window.members or 60)
	for _, r in ipairs(Chaos.select(string.format("SELECT `m`.`player_id` AS `guid`, `p`.`name` AS `name`, `r`.`level` AS `rank` " ..
			"FROM `guild_membership` `m` JOIN `players` `p` ON `p`.`id` = `m`.`player_id` JOIN `guild_ranks` `r` ON `r`.`id` = `m`.`rank_id` " ..
			"WHERE `m`.`guild_id` = %d ORDER BY `p`.`name`%s", gid, limitSql),
			{{"guid", "n"}, {"name", "s"}, {"rank", "n"}})) do
		ranks[r.guid] = r.rank
		list[#list + 1] = {guid = r.guid, name = r.name, rank = r.rank}
	end
	return ranks, list
end

-- when this character was first seen in this guild (0: a member before O1006, recorded by the migration)
function G.stashJoinedAt(gid, guid)
	local r = Chaos.select(string.format("SELECT `guild_id`, `joined_at` FROM `%s` WHERE `player_id` = %d", T.stashMembers, guid),
		{{"guild_id", "n"}, {"joined_at", "n"}})[1]
	if r and r.guild_id == gid then
		return r.joined_at
	end
	-- first seen, or seen in another guild before: joins now
	db.query(string.format("INSERT INTO `%s` (`player_id`, `guild_id`, `joined_at`) VALUES (%d, %d, %d) " ..
		"ON DUPLICATE KEY UPDATE `guild_id` = VALUES(`guild_id`), `joined_at` = VALUES(`joined_at`)", T.stashMembers, guid, gid, now()))
	return now()
end

function G.stashDaily(gid, guid, day)
	local out = {}
	for _, r in ipairs(Chaos.select(string.format("SELECT `rule_key`, `count` FROM `%s` WHERE `guild_id` = %d AND `player_id` = %d AND `day` = %d",
			T.stashDaily, gid, guid, day), {{"rule_key", "s"}, {"count", "n"}})) do
		out[r.rule_key] = r.count
	end
	return out
end

-- one withdrawal under `key` reserved atomically; false when the limit is reached
local function reserveDaily(gid, guid, day, key, limit)
	if limit < 0 then
		db.query(string.format("INSERT INTO `%s` (`guild_id`, `player_id`, `day`, `rule_key`, `count`) VALUES (%d, %d, %d, %s, 1) " ..
			"ON DUPLICATE KEY UPDATE `count` = `count` + 1", T.stashDaily, gid, guid, day, db.escapeString(key)))
		return true
	end
	if limit == 0 then
		return false
	end
	-- 1 = inserted, 2 = raised, 0 = left as it was (at the limit)
	return G.exec(string.format("INSERT INTO `%s` (`guild_id`, `player_id`, `day`, `rule_key`, `count`) VALUES (%d, %d, %d, %s, 1) " ..
		"ON DUPLICATE KEY UPDATE `count` = IF(`count` < %d, `count` + 1, `count`)", T.stashDaily, gid, guid, day, db.escapeString(key), limit)) > 0
end

local function releaseDaily(gid, guid, day, key)
	db.query(string.format("UPDATE `%s` SET `count` = GREATEST(`count`, 1) - 1 WHERE `guild_id` = %d AND `player_id` = %d AND `day` = %d AND `rule_key` = %s",
		T.stashDaily, gid, guid, day, db.escapeString(key)))
end

function G.stashCategory(itemId)
	local c = G.stashCatCache[itemId]
	if c then
		return c
	end
	local classes
	if ChaosStash and ChaosStash.typeFacts and ChaosStashCore and ChaosStashCore.classify and Chaos.stashConfig then
		local okF, f = pcall(ChaosStash.typeFacts, itemId)
		if okF and f then
			local okC, list = pcall(ChaosStashCore.classify, Chaos.stashConfig, f)
			classes = okC and list or nil
		end
	end
	c = SC.categoryOf(classes, cfg)
	G.stashCatCache[itemId] = c
	return c
end

local function memberOf(player)
	local gid, rank = rankOf(player)
	if not gid then
		return nil
	end
	return gid, {rank = rank, guid = player:getGuid()}
end

-- the log row of the stash, with the tab and the rule (columns of O1006 when the migration added them)
function G.stashLog(gid, player, action, itemId, count, name, tab, ruleText)
	if G.logTabRule then
		db.query(string.format("INSERT INTO `%s` (`guild_id`, `at`, `player_id`, `player_name`, `action`, `amount`, `item_id`, `count`, `text`, `tab`, `rule`) " ..
			"VALUES (%d, %d, %d, %s, %s, 0, %d, %d, %s, %d, %s)", T.log, gid, now(), player:getGuid(), db.escapeString(player:getName()),
			db.escapeString(action), itemId or 0, count or 0, db.escapeString((name or ""):sub(1, 255)), tab or 0, db.escapeString((ruleText or ""):sub(1, 64))))
	else
		G.logRow(gid, player, action, 0, itemId, count, ((name or "") .. SC.logSuffix(tab, ruleText)):sub(1, 255))
	end
end

function G.stashLogLines(gid, player)
	local t = function(key, ...) return Chaos.t(player, key, ...) end
	local cols = G.logTabRule and ", `tab`, `rule`" or ""
	local spec = {{"at", "n"}, {"player_name", "s"}, {"action", "s"}, {"count", "n"}, {"text", "s"}}
	if G.logTabRule then
		spec[#spec + 1] = {"tab", "n"}
		spec[#spec + 1] = {"rule", "s"}
	end
	local out = {}
	for _, r in ipairs(Chaos.select(string.format("SELECT `at`, `player_name`, `action`, `count`, `text`%s FROM `%s` WHERE `guild_id` = %d " ..
			"AND `action` IN ('put', 'take', 'stashmove', 'stashpin', 'stashtab', 'stashperm') ORDER BY `id` DESC LIMIT %d",
			cols, T.log, gid, (cfg.depot.window or {}).logRows or 40), spec)) do
		local line
		if r.action == "put" or r.action == "take" then
			line = C.logLine({at = r.at, name = r.player_name ~= "" and r.player_name or "Guild", action = r.action, count = r.count, item = r.text}, t)
		else
			line = string.format("%s %s: %s", ChaosTimezone.date("%d.%m %H:%M", r.at), r.player_name, Chaos.tx(player, r.text))
		end
		out[#out + 1] = line .. SC.logSuffix(r.tab, r.rule)
	end
	return out
end

-- the whole context of one member's stash action
local function stashContext(player)
	local gid, member = memberOf(player)
	if not gid then
		return nil, "You are not in a guild."
	end
	local h = G.hallOf(gid)
	local ctx = {gid = gid, member = member, owned = h ~= nil and (h.upgrades.depot or 0) > 0, active = G.activeOf(gid).depot ~= nil,
		inHall = inOwnHall(player, gid), settings = G.stashSettings(gid), rules = G.stashRules(gid)}
	ctx.tabs, ctx.names = G.stashTabs(gid)
	ctx.base = C.depotCapacity(G.levelOf(gid), cfg)
	ctx.capacity = SC.capacity(ctx.base, ctx.tabs, cfg)
	ctx.day = Chaos.dayKey()
	return ctx
end
G.stashContext = stashContext

-- put an item into the Guild Stash; the player must stand in their own hall. tab: the tab (nil = the one the window shows)
function G.depotPut(player, item, tab)
	local blocked = G.seasonBlocked(player)
	if blocked then
		return false, blocked
	end
	local x, why = stashContext(player)
	if not x then
		return false, why
	end
	local gid = x.gid
	tab = Chaos.toInt(tab or G.stashTabOf[player:getGuid()] or 1, 1) or 1
	if tab > x.tabs then
		tab = 1
	end
	local it = ItemType(item:getId())
	local count = it:isStackable() and item:getCount() or 1
	local pouch = false
	if ChaosPouches and ChaosPouches.isPouch then
		local okP, isP = pcall(ChaosPouches.isPouch, item)
		pouch = okP and isP == true
	end
	local okS, isStore = pcall(function() return item:isStoreItem() end)
	local uniqueId = 0
	if ITEM_ATTRIBUTE_UNIQUEID and item:hasAttribute(ITEM_ATTRIBUTE_UNIQUEID) then
		uniqueId = tonumber(item:getAttribute(ITEM_ATTRIBUTE_UNIQUEID)) or 0
	end
	local decaying = ITEM_ATTRIBUTE_DECAYSTATE and item:hasAttribute(ITEM_ATTRIBUTE_DECAYSTATE)
		and (tonumber(item:getAttribute(ITEM_ATTRIBUTE_DECAYSTATE)) or 0) > 0 or false
	local err = C.depotPutError({member = x.inHall, active = x.active, used = depotUsed(gid), capacity = x.capacity,
		container = item:isContainer(), pickupable = it:isPickupable(), count = count,
		store = okS and isStore == true, storeBound = pouch or item:getCustomAttribute("chaos_storebound") ~= nil,
		locked = (ChaosCrafting and ChaosCrafting.customNumber and ChaosCrafting.customNumber(item, "chaos_locked") or 0) ~= 0,
		uniqueId = uniqueId, decaying = decaying}, cfg)
	local itemId = item:getId()
	local perm = SC.itemPerm(x.rules, x.member, {tab = tab, itemId = itemId, category = G.stashCategory(itemId)}, cfg)
	err = err or SC.depositError({tabExists = tab >= 1 and tab <= x.tabs, perm = perm}, cfg)
	if err then
		return false, err
	end
	local list = readAttrs(item)
	local attrs = C.encodeAttrs(list)
	local name = item:getName()
	-- the item leaves the character, the character is saved, and only then the depot row is written: a crash in
	-- between cannot leave the item in both places. A failed save or insert gives back a copy (same attributes).
	local function giveBack()
		local back = Game.createItem(itemId, count)
		if back then
			writeAttrs(back, list)
			player:addItemEx(back, true)
		end
	end
	if not item:remove() then
		return false, "The item could not be moved into the Guild Stash."
	end
	if not Chaos.saveCharacter(player) then
		giveBack()
		return false, "The Guild Stash is busy. Try again in a moment."
	end
	if not db.query(string.format("INSERT INTO `%s` (`guild_id`, `item_id`, `count`, `name`, `attrs`, `added_by`, `added_at`, `tab`) VALUES (%d, %d, %d, %s, %s, %d, %d, %d)",
			T.depot, gid, itemId, count, db.escapeString(name), db.escapeString(attrs), player:getGuid(), now(), tab)) then
		giveBack()
		return false, "The Guild Stash could not take it."
	end
	G.stashLog(gid, player, "put", it:getId(), count, name, tab, SC.ruleText(perm))
	return true, string.format("You put %d x %s into the Guild Stash.", count, name)
end

function G.depotTake(player, id)
	id = Chaos.toInt(id, 1)
	if not id then
		return false, "Take what?"
	end
	if ChaosRateLimit and not ChaosRateLimit.allow(player, "guild.depot", 500) then
		return false, "Slow down."
	end
	local blocked = G.seasonBlocked(player)
	if blocked then
		return false, blocked
	end
	local x, why = stashContext(player)
	if not x then
		return false, why
	end
	local gid, guid = x.gid, player:getGuid()
	local row = Chaos.select(string.format("SELECT `item_id`, `count`, `name`, `attrs`, `tab`, `pinned` FROM `%s` WHERE `id` = %d AND `guild_id` = %d", T.depot, id, gid),
		{{"item_id", "n"}, {"count", "n"}, {"name", "s"}, {"attrs", "s"}, {"tab", "n"}, {"pinned", "n"}})[1]
	local tab = row and ((row.tab >= 1 and row.tab <= x.tabs) and row.tab or 1) or 1
	local perm = row and SC.itemPerm(x.rules, x.member, {tab = tab, itemId = row.item_id, category = G.stashCategory(row.item_id)}, cfg)
	local used = row and (G.stashDaily(gid, guid, x.day)[perm.key] or 0) or 0
	local newLeft = x.member.rank >= 3 and 0 or SC.newLeft(G.stashJoinedAt(gid, guid), now(), x.settings.newDays)
	local err = SC.withdrawError({member = x.inHall, active = x.active, exists = row ~= nil, perm = perm, used = used, newLeft = newLeft}, cfg)
	if err then
		return false, err
	end
	-- the day's count is reserved first (one conditional write), then the row goes: a second click finds nothing
	if not reserveDaily(gid, guid, x.day, perm.key, perm.limit) then
		return false, string.format("You took %d items today, the most your stash rule allows.", math.max(0, perm.limit))
	end
	if G.exec(string.format("DELETE FROM `%s` WHERE `id` = %d AND `guild_id` = %d", T.depot, id, gid)) ~= 1 then
		releaseDaily(gid, guid, x.day, perm.key)
		return false, "That item is no longer in the Guild Stash."
	end
	local item = Game.createItem(row.item_id, row.count)
	if not item then
		releaseDaily(gid, guid, x.day, perm.key)
		G.logRow(gid, player, "error", 0, row.item_id, row.count, "could not create " .. row.name .. " (row deleted)")
		return false, "The item could not be created. Tell a gamemaster."
	end
	writeAttrs(item, C.decodeAttrs(row.attrs))
	local where = "backpack"
	if player:addItemEx(item, false) ~= RETURNVALUE_NOERROR then
		local inbox = player:getInbox()
		if inbox and inbox:addItemEx(item, INDEX_WHEREEVER or -1, FLAG_NOLIMIT) == RETURNVALUE_NOERROR then
			where = "inbox"
		else
			db.query(string.format("INSERT INTO `%s` (`id`, `guild_id`, `item_id`, `count`, `name`, `attrs`, `added_by`, `added_at`, `tab`, `pinned`) VALUES (%d, %d, %d, %d, %s, %s, %d, %d, %d, %d)",
				T.depot, id, gid, row.item_id, row.count, db.escapeString(row.name), db.escapeString(row.attrs), guid, now(), row.tab, row.pinned))
			item:remove()
			releaseDaily(gid, guid, x.day, perm.key)
			return false, "You have no room for it."
		end
	end
	-- the depot row is deleted already: persist the character now so a crash cannot lose the withdrawn item
	Chaos.saveCharacter(player)
	G.stashLog(gid, player, "take", row.item_id, row.count, row.name, tab, SC.ruleText(perm))
	return true, string.format("You took %d x %s from the Guild Stash (%s).", row.count, row.name, where)
end

-- the window's own checks for the actions below: in the own hall with a working stash
local function stashGate(player)
	local x, why = stashContext(player)
	if not x then
		return nil, why
	end
	if not x.inHall then
		return nil, "Use the Guild Stash at the large trunk in your guild hall."
	end
	if not x.active then
		return nil, "The Guild Stash is locked (no stash upgrade, or the rent is unpaid)."
	end
	return x
end

-- a dragged item onto the window (the client sends where it lies and which item it is)
function G.stashPutFrom(player, data)
	local x, why = stashGate(player)
	if not x then
		return false, why
	end
	local item = ChaosStash and ChaosStash.resolveItem and ChaosStash.resolveItem(player, data.pos)
	if not item or not item.isItem or not item:isItem() then
		return false, "Drag the item from your backpack onto the Guild Stash."
	end
	local want = Chaos.toInt(data.itemId, 1)
	if want and ItemType(item:getId()):getClientId() ~= want then
		return false, "That item moved. Drag it again."
	end
	if item:getTopParent() ~= player then
		return false, "Drag the item from your backpack onto the Guild Stash."
	end
	return G.depotPut(player, item, Chaos.toInt(data.tab, 1))
end

function G.stashSelect(player, tab)
	tab = Chaos.toInt(tab, 0)
	if tab then
		G.stashTabOf[player:getGuid()] = tab
	end
end

function G.stashPin(player, id, on)
	local x, why = stashGate(player)
	if not x then
		return false, why
	end
	id = Chaos.toInt(id, 1)
	local row = id and Chaos.select(string.format("SELECT `name`, `tab` FROM `%s` WHERE `id` = %d AND `guild_id` = %d", T.depot, id, x.gid),
		{{"name", "s"}, {"tab", "n"}})[1]
	local pinned = (Chaos.select(string.format("SELECT COUNT(*) AS `n` FROM `%s` WHERE `guild_id` = %d AND `pinned` = 1", T.depot, x.gid),
		{{"n", "n"}})[1] or {n = 0}).n
	local err = SC.pinError({rank = x.member.rank, exists = row ~= nil, on = on == true, pinned = pinned}, cfg)
	if err then
		return false, err
	end
	G.exec(string.format("UPDATE `%s` SET `pinned` = %d WHERE `id` = %d AND `guild_id` = %d", T.depot, on and 1 or 0, id, x.gid))
	G.stashLog(x.gid, player, "stashpin", 0, 0, string.format("%s %s", on and "pinned" or "unpinned", row.name), row.tab, nil)
	return true, on and string.format("%s is pinned.", row.name) or string.format("%s is no longer pinned.", row.name)
end

-- move an entry to another tab: the item must be one the member may take, the target a tab the member may put into
function G.stashMove(player, id, tab)
	local x, why = stashGate(player)
	if not x then
		return false, why
	end
	id, tab = Chaos.toInt(id, 1), Chaos.toInt(tab, 1)
	if not id or not tab or tab > x.tabs then
		return false, "That tab does not exist."
	end
	local row = Chaos.select(string.format("SELECT `item_id`, `name`, `count`, `tab` FROM `%s` WHERE `id` = %d AND `guild_id` = %d", T.depot, id, x.gid),
		{{"item_id", "n"}, {"name", "s"}, {"count", "n"}, {"tab", "n"}})[1]
	if not row then
		return false, "That item is no longer in the Guild Stash."
	end
	local cat = G.stashCategory(row.item_id)
	local fromTab = (row.tab >= 1 and row.tab <= x.tabs) and row.tab or 1
	local from = SC.itemPerm(x.rules, x.member, {tab = fromTab, itemId = row.item_id, category = cat}, cfg)
	local to = SC.itemPerm(x.rules, x.member, {tab = tab, itemId = row.item_id, category = cat}, cfg)
	local used = G.stashDaily(x.gid, player:getGuid(), x.day)[from.key] or 0
	local newLeft = x.member.rank >= 3 and 0 or SC.newLeft(G.stashJoinedAt(x.gid, player:getGuid()), now(), x.settings.newDays)
	local werr = SC.withdrawError({member = x.inHall, active = x.active, exists = true, perm = from, used = used, newLeft = newLeft}, cfg)
	if werr then
		return false, werr
	end
	if x.member.rank < 3 and from.limit >= 0 and (to.limit < 0 or to.limit > from.limit or to.key ~= from.key) then
		return false, "Your stash rule does not let you move that item to a tab with a different limit."
	end
	local err = SC.depositError({tabExists = true, perm = to}, cfg)
	if err then
		return false, err
	end
	G.exec(string.format("UPDATE `%s` SET `tab` = %d WHERE `id` = %d AND `guild_id` = %d", T.depot, tab, id, x.gid))
	G.stashLog(x.gid, player, "stashmove", row.item_id, row.count, string.format("moved %d x %s", row.count, row.name), tab, SC.ruleText(to))
	return true, string.format("%s moved to tab %d.", row.name, tab)
end

function G.stashRename(player, tab, name)
	local x, why = stashGate(player)
	if not x then
		return false, why
	end
	if not SC.canEditRules(x.member, x.settings) then
		return false, "Only the guild leader (or a vice-leader the leader allows) names the stash tabs."
	end
	tab = Chaos.toInt(tab, 1)
	if not tab or tab > x.tabs then
		return false, "That tab does not exist."
	end
	name = SC.tabName(name, cfg)
	db.query(string.format("INSERT INTO `%s` (`guild_id`, `tab`, `name`, `bought_at`, `bought_by`) VALUES (%d, %d, %s, 0, 0) " ..
		"ON DUPLICATE KEY UPDATE `name` = VALUES(`name`)", T.stashTabs, x.gid, tab, db.escapeString(name)))
	G.stashLog(x.gid, player, "stashtab", 0, 0, string.format("named tab %d %s", tab, name ~= "" and name or "(no name)"), tab, nil)
	return true, "The tab name is saved."
end

-- Daily withdrawals use "r" .. id. Match the saved identity on the server, ignoring any id sent by the window.
local function writeStashPerms(x, list, player, data)
	local oldByKey, keptIds = {}, {}
	for _, r in ipairs(x.rules) do
		local k = SC.ruleKey(r)
		if r.id and not oldByKey[k] then
			oldByKey[k] = r
		end
	end
	for _, r in ipairs(list) do
		local old = oldByKey[SC.ruleKey(r)]
		if old then
			keptIds[old.id] = true
			if not SC.sameRule(old, r) and not db.query(string.format("UPDATE `%s` SET `can_view` = %d, `can_deposit` = %d, `can_withdraw` = %d, `daily_limit` = %d, " ..
					"`set_by` = %d, `set_at` = %d WHERE `id` = %d AND `guild_id` = %d", T.stashRules, r.view and 1 or 0, r.deposit and 1 or 0,
					r.withdraw and 1 or 0, r.limit, player:getGuid(), now(), old.id, x.gid)) then
				return false
			end
		elseif not db.query(string.format("INSERT INTO `%s` (`guild_id`, `who`, `who_id`, `scope`, `scope_id`, `tab`, `can_view`, `can_deposit`, `can_withdraw`, " ..
				"`daily_limit`, `set_by`, `set_at`) VALUES (%d, %s, %d, %s, %s, %d, %d, %d, %d, %d, %d, %d)", T.stashRules, x.gid, db.escapeString(r.who),
				r.whoId, db.escapeString(r.scope), db.escapeString(tostring(r.scopeId or "")), r.tab, r.view and 1 or 0, r.deposit and 1 or 0,
				r.withdraw and 1 or 0, r.limit, player:getGuid(), now())) then
			return false
		end
	end
	for _, r in ipairs(x.rules) do
		if r.id and not keptIds[r.id] then
			if not db.query(string.format("DELETE FROM `%s` WHERE `id` = %d AND `guild_id` = %d", T.stashRules, r.id, x.gid)) then
				return false
			end
		end
	end
	if x.member.rank >= 3 and type(data.settings) == "table" then
		local s = SC.normSettings(data.settings, cfg)
		return db.query(string.format("INSERT INTO `%s` (`guild_id`, `vice_edit`, `new_days`) VALUES (%d, %d, %d) " ..
			"ON DUPLICATE KEY UPDATE `vice_edit` = VALUES(`vice_edit`), `new_days` = VALUES(`new_days`)", T.stashSettings, x.gid,
			s.viceEdit and 1 or 0, s.newDays))
	end
	return true
end

-- Save of the Permissions window: data = {rules = {...}, settings = {viceEdit, newDays}}
function G.stashSavePerms(player, data)
	local x, why = stashGate(player)
	if not x then
		return false, why
	end
	local ranks = G.stashMembers(x.gid, true)
	local function rankOfGuid(guid)
		return ranks[guid]
	end
	local list, err = SC.mergeSave(x.member, x.rules, data.rules, rankOfGuid, cfg, x.settings)
	if not list then
		return false, err
	end
	local failure = "The stash permissions could not be saved. Try again."
	if not db.query("START TRANSACTION") then
		return false, failure
	end
	local ok, saved = pcall(writeStashPerms, x, list, player, data)
	if not ok or not saved or not db.query("COMMIT") then
		db.query("ROLLBACK")
		return false, failure
	end
	G.stashLog(x.gid, player, "stashperm", 0, #list, string.format("saved %d stash rules", #list), 0, nil)
	return true, "The stash permissions are saved."
end

-- the window payload (nil, reason when the player may not open it)
function G.stashState(player)
	local x, why = stashGate(player)
	if not x then
		return nil, why
	end
	local guid = player:getGuid()
	local entries = {}
	for _, row in ipairs(Chaos.select(string.format("SELECT `id`, `item_id`, `count`, `name`, `tab`, `pinned` FROM `%s` WHERE `guild_id` = %d ORDER BY `id` LIMIT %d",
			T.depot, x.gid, (cfg.depot.window or {}).items or 600),
			{{"id", "n"}, {"item_id", "n"}, {"count", "n"}, {"name", "s"}, {"tab", "n"}, {"pinned", "n"}})) do
		local it = ItemType(row.item_id)
		entries[#entries + 1] = {id = row.id, itemId = row.item_id, clientId = it and it:getClientId() or 0, name = row.name,
			count = row.count, tab = row.tab, pinned = row.pinned == 1, category = G.stashCategory(row.item_id)}
	end
	local members = {}
	if SC.canEditRules(x.member, x.settings) then
		local _, list = G.stashMembers(x.gid)
		members = list
	end
	local view = SC.view({guild = G.nameOf(x.gid), member = x.member, settings = x.settings, rules = x.rules, entries = entries,
		tabs = x.tabs, names = x.names, base = x.base, daily = G.stashDaily(x.gid, guid, x.day),
		joinedAt = G.stashJoinedAt(x.gid, guid), now = now(), active = x.active, owned = x.owned, members = members,
		log = G.stashLogLines(x.gid, player)}, cfg)
	view.store = cfg.depot.storeCategory
	view.tab = G.stashTabOf[guid] or 0
	return view
end

function G.sendStash(player, open)
	local view, why = G.stashState(player)
	if not view then
		if open then
			player:sendCancelMessage(Chaos.t(player, why))
		end
		Chaos.send(player, OPCODE, "stashClose", {text = Chaos.tx(player, why or "")})
		return false
	end
	view.open = open and true or false
	Chaos.send(player, OPCODE, "stash", view)
	return true
end

-- the store offer (pact_config.lua store.storage, kind "service"): one more tab for the buyer's guild
G.stashTabService = {
	check = function(player)
		local gid, member = memberOf(player)
		local h = gid and G.hallOf(gid)
		local tabs = gid and (G.stashTabs(gid)) or 0
		local err = SC.buyTabError({member = member, settings = gid and G.stashSettings(gid) or nil,
			owned = h ~= nil and (h.upgrades.depot or 0) > 0, tabs = tabs}, cfg)
		return err and Chaos.t(player, err) or nil
	end,
	apply = function(player)
		local gid, member = memberOf(player)
		if not gid then
			return Chaos.t(player, "You are not in a guild.")
		end
		local h = G.hallOf(gid)
		local tabs = G.stashTabs(gid)
		local err = SC.buyTabError({member = member, settings = G.stashSettings(gid), owned = h ~= nil and (h.upgrades.depot or 0) > 0, tabs = tabs}, cfg)
		if err then
			return Chaos.t(player, err)
		end
		-- the next tab's row: the primary key refuses a second buyer of the same tab (the store refunds that one)
		local nextTab = tabs + 1
		local okRow = db.query(string.format("INSERT INTO `%s` (`guild_id`, `tab`, `name`, `bought_at`, `bought_by`) VALUES (%d, %d, '', %d, %d) " ..
			"ON DUPLICATE KEY UPDATE `bought_at` = IF(`bought_at` = 0, VALUES(`bought_at`), `bought_at`), `bought_by` = IF(`bought_by` = 0, VALUES(`bought_by`), `bought_by`)",
			T.stashTabs, gid, nextTab, now(), player:getGuid()))
		local check = Chaos.select(string.format("SELECT `bought_by` FROM `%s` WHERE `guild_id` = %d AND `tab` = %d", T.stashTabs, gid, nextTab), {{"bought_by", "n"}})[1]
		if not okRow or not check or check.bought_by ~= player:getGuid() then
			return Chaos.t(player, "Something went wrong. Your coins were refunded.")
		end
		G.stashLog(gid, player, "stashtab", 0, nextTab, string.format("bought tab %d", nextTab), nextTab, nil)
		G.tellGuild(gid, string.format("%s bought tab %d of the Guild Stash.", player:getName(), nextTab))
		player:sendTextMessage(MESSAGE_EVENT_ADVANCE or MESSAGE_INFO_DESCR, Chaos.t(player, "Your Guild Stash has tab %d now.", nextTab))
		return true
	end
}

function G.registerStashService()
	local S2 = ChaosShopServices
	if S2 and type(S2.services) == "table" then
		S2.services[cfg.depot.storeService] = G.stashTabService
		return true
	end
	return false
end
G.registerStashService() -- a /reload after the store is loaded

-- drop on the depot chest (on its tile, or into it)
local moved = EventCallback
moved.onItemMoved = function(player, item, count, fromPosition, toPosition, fromCylinder, toCylinder)
	if not item or not player then
		return
	end
	local target
	if toCylinder and toCylinder.isItem and toCylinder:isItem() and toCylinder:getActionId() == H.aid.depot then
		target = toCylinder
	elseif toPosition and toPosition.x ~= (CONTAINER_POSITION or 0xFFFF) then
		local tile = Tile(toPosition)
		local chest = tile and tile:getItemById(H.ids.depot)
		if chest and chest:getActionId() == H.aid.depot then
			target = chest
		end
	end
	if not target or item == target then
		return
	end
	local ok, text = G.depotPut(player, item)
	if ok then
		player:sendTextMessage(MESSAGE_INFO_DESCR, Chaos.tx(player, text))
		G.sendStash(player, false)
	else
		player:sendCancelMessage(Chaos.tx(player, text))
		-- back to the player (or it stays where it was dropped)
		if item:getTopParent() ~= player then
			item:moveTo(player)
		end
	end
end
moved:register(70)

-- ---------------------------------------------------------------- window data
function G.hallView(player, gid, rank, level)
	local h = G.hallOf(gid)
	local r = G.row(gid)
	local hall = {owned = h ~= nil, cost = H.cost, level = H.level, canBuy = false, reason = "", rank = rank,
		canManage = rank >= H.upgradeRank}
	if not h then
		local errBank = C.hallBuyError({guildId = gid, rank = rank, level = level, hasHall = false, from = "bank", bank = r.bank}, cfg)
		local money = Chaos.totalMoney(player)
		local errSelf = C.hallBuyError({guildId = gid, rank = rank, level = level, hasHall = false, from = "self", money = money}, cfg)
		hall.canBuyBank, hall.canBuySelf = errBank == nil, errSelf == nil
		hall.reason = Chaos.tx(player, errBank or "")
		hall.reasonSelf = Chaos.tx(player, errSelf or "")
		return hall, {active = false, items = {}, log = {}, used = 0, capacity = C.depotCapacity(level, cfg)}
	end
	local state, left = C.rentState(h.paidUntil, now(), cfg)
	hall.slot = h.slot
	hall.rentState = state
	hall.rentLeft = left
	hall.rent = C.rentAmount(h.upgrades, cfg)
	hall.paidUntil = ChaosTimezone.date("%d.%m %H:%M", h.paidUntil)
	hall.graceLeft = state == "grace" and (h.paidUntil + H.rent.graceHours * 3600 - now()) or 0
	hall.upgrades = C.upgradeView({rank = rank, level = level, hasHall = true, upgrades = h.upgrades, rentState = state, bank = r.bank}, cfg)
	local active = C.activeUpgrades(h.upgrades, state)
	for _, u in ipairs(hall.upgrades) do
		u.active = active[u.key] ~= nil
	end
	local hubs = {}
	for _, d in ipairs(H.hub) do
		hubs[#hubs + 1] = d.name
	end
	hall.hub = hubs
	-- O1006: the items are in the Guild Stash window (the trunk); the Guild window shows the room and the log
	local depot = {active = active.depot ~= nil, owned = (h.upgrades.depot or 0) > 0, items = {}, used = 0,
		capacity = C.depotCapacity(level, cfg), tabs = 1}
	if depot.owned then
		depot.tabs = G.stashTabs(gid)
		depot.capacity = ChaosGuildStashCore.capacity(depot.capacity, depot.tabs, cfg)
		depot.used = depotUsed(gid)
		depot.log = G.stashLogLines(gid, player)
	else
		depot.log = {}
	end
	return hall, depot
end

-- ---------------------------------------------------------------- startup
local startup = GlobalEvent("ChaosGuildHallStartup")
function startup.onStartup()
	G.loadHalls()
	local n = G.placePortals(true)
	local backs = G.placeHubReturns()
	if backs > 0 then
		log(string.format("%d way(s) back from the teleport hub's hunting areas placed", backs))
	end
	log(string.format("%d guild hall(s), %d entry portal(s) placed", (function()
		local c = 0
		for _ in pairs(G.halls) do
			c = c + 1
		end
		return c
	end)(), n))
	return true
end
startup:register()
