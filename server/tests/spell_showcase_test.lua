-- Spell showcase pack (O692, TEST ONLY helper of the spells video): server/tools/spell_showcase_core.lua and spell_showcase.lua on a mocked
-- engine. Run from server/: luajit tests/spell_showcase_test.lua
local checks, fails = 0, 0
local function eq(a, b, what)
	checks = checks + 1
	if a ~= b then
		fails = fails + 1
		print("FAIL " .. what .. ": got " .. tostring(a) .. ", wanted " .. tostring(b))
	end
end

dofile("tools/spell_showcase_core.lua")
local C = ShowcaseCore
C.NEW = false -- exercise both modes independently of the invoking shell

-- the name rule
eq(C.isShowcase("Showcase Elementalist"), true, "a showcase name")
eq(C.isShowcase("Showcase"), false, "the prefix needs its space")
eq(C.isShowcase("Tester Aka"), false, "a tester is not a showcase character")
eq(C.isShowcase("Showcase Deadeye1"), false, "letters only")
eq(C.isShowcase(nil), false, "no name")
eq(C.isShowcase("Live Aldric A"), false, "a live check character is not one")

-- how many to make
eq(C.needed(0), C.MAX_PER_TICK, "an empty place: a few at a time")
eq(C.needed(C.WANT - 1), 1, "one missing")
eq(C.needed(C.WANT), 0, "full")
eq(C.needed(C.WANT + 3), 0, "more than wanted")
eq(C.needed("x"), C.MAX_PER_TICK, "junk counts as none")

-- the offsets: nearest first, none twice, never the character's own tile
local seen, first8 = {}, true
for i, o in ipairs(C.OFFSETS) do
	local key = o[1] .. "," .. o[2]
	eq(seen[key], nil, "offset " .. key .. " once")
	seen[key] = true
	eq(o[1] == 0 and o[2] == 0, false, "not the character's own tile")
	if i <= 8 and math.max(math.abs(o[1]), math.abs(o[2])) ~= 1 then first8 = false end
end
eq(first8, true, "the first eight are the ring next to the character")
local free = C.freeOffsets({["1,0"] = true})
eq(#free, #C.OFFSETS - 1, "an occupied offset is skipped")
eq(free[1][1] == 1 and free[1][2] == 0, false, "the first free offset is not the occupied one")

-- the engine file on a mock: a pack is made for a showcase character only, up to the wanted count, with the first monster name the server knows
local created, spectators, players = {}, {}, {}
local prepare
function TalkAction(name)
	assert(name == "!film")
	return {separator=function() end, register=function(self) prepare = self end}
end
local registered
function GlobalEvent(name)
	local o = {}
	function o:interval(ms) o.ms = ms end
	function o:register() registered = o end
	return o
end
function Position(x, y, z) return {x = x, y = y, z = z} end
local known = {Rotworm = true}
Game = {
	createMonster = function(name, pos, ext, force)
		if not known[name] then return nil end
		created[#created + 1] = {name = name, x = pos.x, y = pos.y, z = pos.z, force = force}
		return {}
	end,
	getSpectators = function() return spectators end,
	getPlayers = function() return players end,
}
local function player(name, x, y)
	return {getName = function() return name end, getPosition = function() return {x = x, y = y, z = 8} end}
end
local witness
ChaosSpellEvents = {set = function(kind, key, fn) if kind == "cast" then witness = fn end end}
dofile("tools/spell_showcase.lua")
ChaosSpellRanksConfig = {storage = {rankBase = 10}}
ChaosSpellRanksCore = dofile("data/scripts/chaos/spell_ranks_core.lua") or ChaosSpellRanksCore
local hero = player("Showcase Beastmaster", 1, 2)
hero.getStorageValue = function(_, key) assert(key == 311) return ChaosSpellRanksCore.pack(20, 2, 1, true) end
local function pet(name, hp)
	return {getName=function() return name end, getHealth=function() return hp end}
end
hero.getSummons = function() return {pet("Wolf",0), pet("War Wolf",1), pet("Rat",1)} end
local oldPrint, evidence = print
print = function(line) evidence = line end
witness(hero, "Wolf Lunge", 301)
print = oldPrint
eq(evidence, "[showcase cast] 301 1 20 2 1 1", "live companion and actual packed state")
eq(registered ~= nil and registered.ms, C.INTERVAL_MS, "the think event is registered at the interval")

players = {player("Showcase Deadeye", 100, 200), player("Tester Aka", 500, 500)}
registered.onThink(1500)
eq(#created, C.MAX_PER_TICK, "a showcase character with no monsters near gets a few")
eq(created[1].name, "Rotworm", "the first name the server knows is used (Troll is not known)")
eq(created[1].force, true, "made with force")
for _, m in ipairs(created) do
	eq(m.x >= 99 and m.x <= 101 and m.y >= 199 and m.y <= 201, true, "the first ones stand next to the character")
	eq(m.z, 8, "on its floor")
end
local tester = false
for _, m in ipairs(created) do if m.x > 400 then tester = true end end
eq(tester, false, "no pack for a tester")

-- a full pack: nothing is made; monsters standing on an offset are not covered again
created = {}
spectators = {}
for i = 1, C.WANT do
	spectators[i] = {isMonster = function() return true end, getMaster = function() end, getHealth = function() return 1 end, getPosition = function() return {x = 100 + i, y = 200, z = 8} end}
end
registered.onThink(1500)
eq(#created, 0, "a full pack: nothing is made")
-- a player in view is not a monster
spectators = {{isMonster = function() return false end, getPosition = function() return {x = 101, y = 200, z = 8} end}}
registered.onThink(1500)
eq(#created, C.MAX_PER_TICK, "a player does not count as a monster")

-- a server that knows no monster of the list: nothing is made, nothing raises
known = {}
created = {}
spectators = {}
registered.onThink(1500)
eq(#created, 0, "no known monster: none made")

-- Switch the mock to the disposable new-spell server.
C.NEW = true
dofile("data/scripts/chaos/new_spells_config.lua")
local chi = 0
ChaosMonk = {addChi=function(_,n) chi=chi+n end}
local caster = player("Showcase Templar", 100, 200)
local rat, floor, removed = nil, {}, 0
function Monster(id) if id == 17 then return rat end end
function Position(x,y,z)
	return {x=x,y=y,z=z, isSightClear=function() return true end,
		getDistance=function(self,p) return math.max(math.abs(x-p.x),math.abs(y-p.y)) end}
end
-- An object two floors up disqualifies the entire first candidate.
local center, tiles = nil, {["22000,22000,8"] = {}}
local function arrive(self,p)
	center = p
	self.getPosition = function() return p end
	return true
end
caster.getPosition = function() return Position(100,200,8) end
caster.teleportTo = arrive
local function key(p) return p.x .. "," .. p.y .. "," .. p.z end
Game.createTile = function(p)
	assert(not tiles[key(p)])
	local t = {getGround=function(self) return self.ground end}
	tiles[key(p)] = t
	return t
end
Game.createItem = function(id,n,p)
	assert(id == 407 and n == 1)
	tiles[key(p)].ground = id
	return true
end
function Tile(p)
	if not center then return tiles[key(p)] end
	assert(tiles[key(p)].ground == 407)
	return {getGround=function() return true end, hasFlag=function() return false end,
		getTopCreature=function() return p.x > center.x end, -- east blocked
		getItems=function() if p.x == center.x and p.y == center.y then return floor end end}
end
local function item(corpse, movable)
	return {getType=function() return {isCorpse=function() return corpse end,
		isMovable=function() return movable end, isPickupable=function() return movable end} end,
		remove=function(self) self.gone = true end}
end
floor = {item(true,false), item(false,true), item(false,false)}
Game.createMonster = function(name,p,extended,force)
	assert(name == "Rat" and not force and not rat)
	assert(p:getDistance(center) > 16 and Tile(p):getGround(), "spawn out of sight")
	rat = {teleportTo=function(_,at) p=at return true end,
		getId=function() return 17 end, getPosition=function() return p end,
		setMaxHealth=function(self,n) self.max=n end, setHealth=function(self,n) self.hp=n end,
		setMovementBlocked=function(self,v) self.blocked=v end,
		getSpeed=function() return 100 end, changeSpeed=function(self,n) self.speed=100+n end,
		remove=function() rat=nil end}
	return rat
end
players = {caster}
spectators = {{isMonster=function() return true end, getMaster=function() end, getId=function() return 42 end,
	remove=function() removed=removed+1 end}, {isMonster=function() return true end, getMaster=function() return hero end, getId=function() return 43 end, remove=function() removed=removed+1 end}}
registered.onThink(1500)
eq(center.x,22064,"skip occupied frame before building")
eq(removed,2,"only own Beastmaster wolves are exempt")
eq(floor[1].gone and floor[2].gone and not floor[3].gone,true,"clear corpse and drops only")
prepare.onSay(hero,"!film","423")
eq(rat ~= nil,true,"other classes cannot change the scene")
spectators = {}
for id,d in ipairs({2,1,3,3,3,2,2,2,2}) do
	prepare.onSay(caster,"!film",tostring(417+id))
	registered.onThink(1500)
	eq(rat and center.x-rat:getPosition().x or 0,d,"clear caster, west fallback for " .. (417+id))
	if d > 0 then
		eq(rat.hp == rat.max and rat.hp == 5000000 and rat.blocked and rat.speed == 0,true,"durable stationary target")
	end
end
local last = rat
prepare.onSay(caster,"!film","426")
eq(rat ~= last,true,"same id, clean variant")
hero.getPosition = caster.getPosition
local wolf = {isMonster=function() return true end, getId=function() return 44 end,
	getMaster=function() return hero end, getName=function() return "War Wolf" end,
	remove=function() error("lost own wolf") end}
spectators = {wolf}
prepare.onSay(hero,"!film","301")
eq(center.x-rat:getPosition().x,3,"wolf and one quarry")
spectators = {}
dofile("../client/overlay/modules/game_chaosspells/spelldata.lua")
local seen = 0
for _, spell in ipairs(ChaosSpellData) do
	if spell.id >= 256 and spell.id <= 444 then
		local name = ChaosNewSpells.classOf(spell.id):gsub(" ", "")
		local actor = player("Showcase " .. name,100,200)
		actor.getPosition = caster.getPosition
		local before = rat
		prepare.onSay(actor,"!film",tostring(spell.id))
		local d = rat:getPosition():getDistance(actor:getPosition())
		eq(before ~= rat and d > 0 and d <= (spell.needTarget and spell.range or 3),true,"single in range " .. spell.id)
		seen = seen + 1
	end
end
eq(seen,189,"all class blocks")
eq(chi,5,"finisher setup")
players = {}
registered.onThink(1500)
eq(rat,nil,"early logout leaves no dummy for another class")

print(string.format("spell_showcase_test: %d checks, %d failures", checks, fails))
if fails > 0 then
	os.exit(1)
end
