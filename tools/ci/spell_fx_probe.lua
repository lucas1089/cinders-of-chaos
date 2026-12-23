-- Recording mock engine of tools/ci/check_spell_fx.py: runs one chaos spell script's onCastSpell against a permissive
-- mock of the engine and prints every effect it sends, with the real libraries of server/data/lib and
-- server/data/scripts/chaos (the swap layers: skins, the effects pass, pair 29, 36, class, pair 27).
-- usage (cwd = a folder with data/lib, data/scripts/chaos and data/spells/scripts/chaos linked in):
--   lua5.3 spell_fx_probe.lua VOCID SPELLID SCRIPT_REL_TO_SPELLS_SCRIPTS [CASTER_LEVEL] [TARGET_DX] [FORM_STATE] [WEAKEST] [PAIR] [rich|plain] [DIRECTION]
-- FORM_STATE (O686 phase 4): the packed state of the spell (rank + 32 x Form I pick + 128 x Form II pick, data/lib/chaos_spell_ranks.lua) stored
-- for the caster with the spell ranks switched on, so the cast runs with the Form of the pick: an element conversion swaps the effect
-- names (data/lib/chaos_spell_forms.lua) and the Form's own effects are sent after the cast (fxProbe). WEAKEST: the element the
-- target resists least, for ASCEND:weakest. The state is a spell's own, the caster holds no other.
-- O686 phase 7: a state of 512 or more is an awakened spell (rank 20, both Forms, bit 9): the signature effects of
-- data/spells/awakened.csv are sent after the Forms' (ChaosSpellAwakening.fxProbe).
-- O711: PAIR is the client pair the run pretends to have (config.lua chaosClientPair, default none): at 76 or more an awakened cast sends the
-- awakened look kit (data/lib/chaos_awakened_look.lua), so its effects are the kit ids 5354..5393 and its projectile 43 47 52 147..151.
-- At 77 or more a line or a wave also has its heading effects 5394..5441; the 10th argument is the direction the caster faces (0 north,
-- 1 east, 2 south, 3 west; default east), which picks the heading.
-- Output lines (tab separated):  ME id tx ty (abs pos minus target pos) cx cy (minus caster pos) delay via
--                                ANI id from_dx to_dx ...
--                                COMBAT effect distance cells w h
--                                CANCEL text   (a cancel puff that follows it is not a cast effect)
-- The Monk finisher is given chi (its cast needs a storage the mock does not hold). Nothing is written anywhere.
local vocId, spellId, script = tonumber(arg[1]), tonumber(arg[2]), arg[3]
local level = tonumber(arg[4]) or 300
local formState, weakestEl = tonumber(arg[6]), arg[7]
local probePair = tonumber(arg[8])
-- O711: an awakened run asked for with RICH (9th argument, the spells of RICH_PROBE in check_spell_fx.py) gets a richer mock, so the casts that need a timer, a corpse, a minion or a free tile run: a clock
-- that has passed the cast time (ChaosCasting polls os.mtime), a corpse on every tile, a skeleton of the caster, ground on every tile and the
-- effect of a doTargetCombat hit recorded. A plain or Form run is mocked as before.
local awake = formState ~= nil and formState >= 512 and arg[9] == "rich"
-- O1033: the libraries that read config.lua `chaosClientPair` at load (data/lib/chaos_new_spell_fx.lua and the other pair gates) follow
-- the run's PAIR: a probe-only io.open hands them a config.lua that holds just that line. Without PAIR the probe folder has no config.lua.
if probePair then
	local realOpen = io.open
	local CONFIG_TEXT = "chaosClientPair = " .. math.floor(probePair) .. "\n"
	io.open = function(path, mode, ...)
		if type(path) == "string" and (path == "config.lua" or path:match("/config%.lua$")) and (mode == nil or mode:match("^r")) then
			local pos = 1
			local f = {}
			function f.read(_, fmt)
				fmt = fmt or "l"
				if pos > #CONFIG_TEXT then return nil end
				if fmt == "*a" or fmt == "a" then
					local t = CONFIG_TEXT:sub(pos)
					pos = #CONFIG_TEXT + 1
					return t
				end
				local line = CONFIG_TEXT:match("([^\n]*)\n?", pos)
				pos = pos + #line + 1
				return line
			end
			function f.lines(self) return function() return self:read("l") end end
			function f.close() return true end
			return f
		end
		return realOpen(path, mode, ...)
	end
end
local probeDir = tonumber(arg[10]) -- the direction the caster faces (0 north 1 east 2 south 3 west), default east: the headings of the kit (O711, pair 77)
-- A fixed clock: the libraries read the wall clock (ChaosCasting nowMs = os.mtime or os.time() * 1000, the status fx, the buffs).
-- With the real os.time a second that ticks between two reads of one run changes what it sends (Glacial Doom: the cast effect sent
-- again at 100 ms, since its 1000 ms repeat looked due), so the output of a run hung on the moment it ran. Every run sees the same
-- instant; an awakened RICH run moves os.mtime with the scheduled delay (below). os.time with a date table still converts it.
local FIXED_SEC = 1700000000
do
	local realTime = os.time
	os.time = function(t) if t ~= nil then return realTime(t) end return FIXED_SEC end
	os.mtime = function() return FIXED_SEC * 1000 end
	os.clock = function() return 0 end
end
local STORE = {}
local out = {}
local pname = {}
local function rec(...) local t = {...}; for i = 1, select('#', ...) do t[i] = tostring(t[i]); if t[i]:match('^10%d%d$') and pname[tonumber(t[i])] then t[i] = pname[tonumber(t[i])] end end; out[#out + 1] = table.concat(t, "\t") end

------------------------------------------------------------------ Any proxy
local Any
local anyMT = {}
anyMT.__index = function(t, k) if type(k) == "number" then return nil end return Any end
anyMT.__call = function() return Any end
anyMT.__add = function() return 0 end
anyMT.__sub = function() return 0 end
anyMT.__mul = function() return 0 end
anyMT.__div = function() return 0 end
anyMT.__mod = function() return 0 end
anyMT.__unm = function() return 0 end
anyMT.__idiv = function() return 0 end
anyMT.__pow = function() return 0 end
anyMT.__concat = function(a, b) return (type(a) == "string" and a or "") .. (type(b) == "string" and b or "") end
anyMT.__len = function() return 0 end
anyMT.__lt = function() return false end
anyMT.__le = function() return false end
anyMT.__eq = function() return false end
anyMT.__tostring = function() return "any" end
Any = setmetatable({}, anyMT)

------------------------------------------------------------------ constants
-- the engine's ids (O1033): tools/ci/engine_consts.lua, generated from the base engine's const.h and luascript.cpp by
-- tools/ci/gen_engine_consts.py (held by engine_consts_test.py). Only the names the engine registers are set; any other
-- CONST_ME_* / CONST_ANI_* name is nil, as in a script on the server.
local PROBE_DIR = (arg and arg[0] or ""):match("^(.*)/[^/]*$") or "."
local ENGINE = dofile(PROBE_DIR .. "/engine_consts.lua")
for k, v in pairs(ENGINE.ME) do _G["CONST_ME_" .. k] = v end
for k, v in pairs(ENGINE.ANI) do _G["CONST_ANI_" .. k] = v end
-- and the names the server defines before every script (lib.lua -> chaos_unique_items.lua -> chaos_effect_compat.lua)
pcall(dofile, "data/lib/chaos_effect_compat.lua")
NORTH, EAST, SOUTH, WEST, SOUTHWEST, SOUTHEAST, NORTHWEST, NORTHEAST = 0, 1, 2, 3, 4, 5, 6, 7
local nextConst = 1000
-- area shapes of data/lib/core/constants (TFS 1.4): tile counts by name, a square or a circle of the radius named
local AREA_DIM = {CIRCLE1X1 = {3, 3, 5}, CIRCLE2X2 = {5, 5, 13}, CIRCLE3X3 = {7, 7, 37}, CIRCLE5X5 = {11, 11, 97}, CIRCLE6X6 = {13, 13, 129},
	SQUAREWAVE5 = {5, 5, 25}, SQUAREWAVE6 = {7, 7, 49}, WAVE4 = {5, 5, 12}, WAVE6 = {7, 7, 20}, WAVE8 = {9, 9, 32}, BEAM1 = {1, 1, 1},
	BEAM5 = {1, 5, 5}, BEAM7 = {1, 7, 7}, BEAM8 = {1, 8, 8}, WALL = {1, 3, 3}, CROSS1X1 = {3, 3, 5}, CROSS5X5 = {11, 11, 21}, CROSS6X6 = {13, 13, 25}}
setmetatable(_G, {__index = function(t, k)
	if type(k) ~= "string" then return nil end
	local a = k:match("^AREA_(.+)$")
	if a then
		local d = AREA_DIM[a] or {3, 3, 9}
		local v = {_area = true, w = d[1], h = d[2], cells = d[3], name = k}
		rawset(t, k, v)
		return v
	end
	if k:match("^CONST_ME_") or k:match("^CONST_ANI_") then
		return nil
	end
	if k:match("^[A-Z][A-Z_0-9]*$") then
		nextConst = nextConst + 1
		pname[nextConst] = k
		rawset(t, k, nextConst)
		return nextConst
	end
	return nil
end})
for _, n in ipairs({"Condition","Container","Outfit","Variant","Teleport","Party","Guild","House","Town","Group","Spell","NetworkMessage","ModalWindow","Waypoint","Item","ItemType","Tile","Vocation","DBResult","MonsterType","Loot","Mount","Resource"}) do rawset(_G, n, rawget(_G, n) or Any) end
-- the names of the combat parameters we care about get stable ids
COMBAT_PARAM_EFFECT = 7001; COMBAT_PARAM_DISTANCEEFFECT = 7002; COMBAT_PARAM_TYPE = 7003
VARIANT_NUMBER, VARIANT_POSITION, VARIANT_TARGETPOSITION, VARIANT_STRING = 1, 2, 3, 4

------------------------------------------------------------------ positions
local tileObj
local CASTER_POS, TARGET_POS = {x = 100, y = 100, z = 7}, {x = 100 + (tonumber(arg[5]) or 5), y = 100, z = 7}
local Pmt = {}
local function Position(x, y, z)
	if type(x) == "table" then x, y, z = x.x, x.y, x.z end
	return setmetatable({x = x or 0, y = y or 0, z = z or 7}, Pmt)
end
local function relT(p) return (p.x - TARGET_POS.x) .. "\t" .. (p.y - TARGET_POS.y) end
local function relC(p) return (p.x - CASTER_POS.x) .. "\t" .. (p.y - CASTER_POS.y) end
local delay = 0
local via = ""
-- O1033: what the server does to a send before the client sees it, set up below once the libraries are loaded:
-- fxAt (the send offset of data/lib/chaos_fx_send_offsets.lua, gated by the run's pair, as Position:sendMagicEffect of
-- chaos_constants.lua or the engine of src-patch 0060 adds it) and wireMissile (a missile above 255 only at the pair of
-- data/lib/chaos_wide_missiles.lua, else its one-byte fallback or nothing, as the engine of src-patch 0094 sends it)
local fxAt = function(p) return p end
local wireMissile = function(id) return id end
local function sendME(p, id, rel, viaName)
	local q = fxAt(p, id)
	if rel then
		rec("ME", id, relT(q), relC(q), delay, viaName)
	else
		rec("ME", id, (q.x - p.x) .. "\t" .. (q.y - p.y), "5\t0", delay, viaName)
	end
end
local function sendANI(from, to, id, viaName, plain)
	local w = wireMissile(id)
	if w == nil then
		rec("NOTE", "missile " .. tostring(id) .. " not sent: above 255 with no fallback below the pair of chaos_wide_missiles.lua")
		return
	end
	if plain then
		rec("ANI", w, "0\t0", "5\t0", "0\t0", delay, viaName)
	else
		rec("ANI", w, relC(from), relC(to), relT(to), delay, viaName)
	end
end
Pmt.__index = {
	sendMagicEffect = function(self, id) sendME(self, id, true, via) end,
	sendDistanceEffect = function(self, to, id) sendANI(self, to, id, via) end,
	getDistanceTo = function(a, b) return math.max(math.abs(a.x - b.x), math.abs(a.y - b.y)) end,
	isSightClear = function() return true end,
	getTile = function() return tileObj end,
	getNextPosition = function(self, dir, steps) return self end,
	isWalkable = function() return true end,
	toString = function(self) return self.x .. "," .. self.y end,
	getZ = function(self) return self.z end,
	getX = function(self) return self.x end,
	getY = function(self) return self.y end,
}
Pmt.__eq = function(a, b) return a.x == b.x and a.y == b.y and a.z == b.z end
Pmt.__add = function(a, b) return Position(a.x + (b.x or 0), a.y + (b.y or 0), a.z + (b.z or 0)) end
Pmt.__sub = function(a, b) return Position(a.x - (b.x or 0), a.y - (b.y or 0), a.z - (b.z or 0)) end
Pmt.__tostring = function(self) return self.x .. "," .. self.y end
_G.Position = Position

------------------------------------------------------------------ creatures
local SKELETON
local WOLF -- O982: a Beastmaster's companion, so the wolf spells of the Ranger line cast in the mock
local function makeCreature(id, pos, isPlayer)
	local c = {_id = id, _pos = pos}
	local voc = setmetatable({getId = function() return vocId end, getBase = function() return Any end, getName = function() return "voc" end}, {__index = function() return function() return Any end end})
	local methods = {
		getId = function() return id end, getName = function() return isPlayer and "Caster" or "Target" end,
		getPosition = function() return Position(pos) end,
		isPlayer = function() return isPlayer end, isMonster = function() return not isPlayer end, isCreature = function() return true end,
		isNpc = function() return false end, isItem = function() return false end, isTile = function() return false end,
		getLevel = function() return level end, getMagicLevel = function() return level end, getSkillLevel = function() return level end,
		getVocation = function() return voc end,
		getDirection = function() return probeDir or EAST end,
		getHealth = function() return 5000 end, getMaxHealth = function() return 10000 end,
		getMana = function() return 5000 end, getMaxMana = function() return 10000 end,
		getTarget = function() return not isPlayer and nil or nil end,
		getStorageValue = function(_, k) local v = STORE[k] if v == nil then return -1 end return v end,
		getSpeed = function() return 200 end, getBaseSpeed = function() return 200 end,
		getSex = function() return 1 end,
		getParty = function() return nil end, getGuild = function() return nil end,
		getMaster = function() return nil end, getSummons = function()
			if isPlayer and WOLF and vocId == 15 then return {WOLF} end
			return (isPlayer and awake and SKELETON) and {SKELETON} or {} end,
		getOutfit = function() return {lookType = 128} end,
		getSpectators = function() return {} end,
		getCondition = function() return nil end, hasCondition = function() return false end,
		isInGhostMode = function() return false end, isRemoved = function() return false end,
		getAccountId = function() return 1 end, getGuid = function() return 1 end,
		getItemCount = function() return 0 end, getSlotItem = function() return nil end,
		getCapacity = function() return 1000 end, getFreeCapacity = function() return 1000 end,
		getZone = function() return 0 end, getTile = function() return Any end,
		getSkull = function() return 0 end, getType = function() return Any end,
		canSee = function() return true end, canSeeCreature = function() return true end,
		sendCancelMessage = function(self, m) rec("CANCEL", tostring(m), (debug.traceback("",2):gsub("\n"," | "):sub(1,400))) end,
		say = function() return true end, sendTextMessage = function() return true end,
		getMaxSummons = function() return 5 end,
		getPlayer = function(self) if isPlayer then return self end return nil end,
		getMonster = function(self) if not isPlayer then return self end return nil end,
		getCreature = function(self) return self end,
		getHealthPercent = function() return 100 end,
		isPzLocked = function() return false end, isInPz = function() return false end,
		getPlayerBlocked = function() return false end, canAttack = function() return true end,
		isAttackable = function() return true end, isHostile = function() return true end,
		getFriendList = function() return {} end, getOnlinePlayers = function() return {} end,
		getStamina = function() return 2520 end, getExperience = function() return 1e6 end,
		getHealthMax = function() return 10000 end,
		getIp = function() return 1 end, getPremiumDays = function() return 100 end,
		getGroup = function() return setmetatable({getId = function() return 1 end, getAccess = function() return false end}, {__index = function() return function() return false end end}) end,
		getTown = function() return Any end,
		getFightingTargets = function() return {} end,
		getAttackedCreature = function() return nil end,
	}
	return setmetatable(c, {__index = function(t, k) if methods[k] then return methods[k] end return function() return Any end end,
		__eq = function(a, b) return rawequal(a, b) or (type(a) == "table" and type(b) == "table" and rawget(a, "_id") == rawget(b, "_id")) end})
end
if awake then
	SKELETON = makeCreature(3, {x = TARGET_POS.x - 1, y = TARGET_POS.y, z = 7}, false)
	rawset(SKELETON, "getName", function() return "Risen Skeleton" end)
	rawset(SKELETON, "remove", function() end)
end
WOLF = makeCreature(4, {x = TARGET_POS.x - 1, y = TARGET_POS.y + 1, z = 7}, false)
rawset(WOLF, "getName", function() return "War Wolf" end)
local caster = makeCreature(1, CASTER_POS, true)
local target = makeCreature(2, TARGET_POS, false)
function Player(id) if id == 1 or id == caster or (type(id) == "table" and id._id == 1) then return caster end return nil end
function Creature(id) if id == 2 or id == target then return target end if id == 1 or id == caster then return caster end if type(id) == "table" then return id end return nil end
function Monster(id) if id == 2 or id == target then return target end return nil end
function Npc() return nil end
local CORPSE = {getId = function() return 3059 end, isContainer = function() return false end, remove = function() end, isItem = function() return true end}
-- O982: a plain floor under every tile when check_spell_fx.py sets CHAOS_PROBE_GROUND (the dashes and leaps of GROUND_PROBE), so
-- they find a free landing tile (ChaosSpell.isFreeTile asks for ground); every other plain run has no ground, as before
local plainGround = os.getenv("CHAOS_PROBE_GROUND") == "1"
local FLOOR = {getId = function() return 406 end, isContainer = function() return false end, remove = function() end, isItem = function() return true end}
tileObj = setmetatable({hasFlag = function() return false end, getTopCreature = function() return nil end, getCreatures = function() return {} end,
	getItems = function() return awake and {CORPSE} or {} end, getGround = function() return awake and CORPSE or (plainGround and FLOOR or nil) end, isWalkable = function() return true end, getItemCount = function() return 0 end,
	getTopVisibleCreature = function() return nil end, getThingCount = function() return 0 end, getItemById = function() return nil end, queryAdd = function() return 0 end},
	{__index = function() return function() return nil end end})
function Tile() return tileObj end
function Item() return Any end
function ItemType() return Any end
function Vocation() return Any end

------------------------------------------------------------------ combat
local Cmt = {}
local function newCombat()
	return setmetatable({params = {}, area = nil, callbacks = {}}, Cmt)
end
Cmt.__index = {
	setParameter = function(self, k, v) self.params[k] = v end,
	getParameter = function(self, k) return self.params[k] end,
	setArea = function(self, a) self.area = a end,
	setCallback = function(self, k, v) end,
	setFormula = function() end, addCondition = function() end, setOrigin = function() end,
	setCondition = function() end,
	execute = function(self, creature, variant)
		local a = self.area
		local cells = a and (a.cells or 1) or 1
		local w, h = a and a.w or 1, a and a.h or 1
		local e = self.params[COMBAT_PARAM_EFFECT]
		local d = self.params[COMBAT_PARAM_DISTANCEEFFECT]
		rec("COMBAT", e or 0, d or 0, cells, w, h, a and a.name or "single", delay, via)
		-- the engine sends the impact effect on every tile of the area (centre only is shown here): one ME at the target
		if e and e ~= 0 and e ~= CONST_ME_NONE then sendME(Position(TARGET_POS), e, false, "combat_area_" .. cells) end
		if d and d ~= 0 and d ~= CONST_ANI_NONE then sendANI(nil, nil, d, "combat_distance", true) end
		return true
	end,
}
-- Combat is a callable table, as in the engine (the Forms wrap Combat.execute / setParameter, data/lib/chaos_spell_forms.lua)
_G.Combat = setmetatable(Cmt.__index, {__call = function() return newCombat() end})
function createCombatArea(t, ext)
	if type(t) == "table" and t._area then return t end
	local cells, h, w = 0, #t, 0
	for _, row in ipairs(t) do w = math.max(w, #row); for _, v in ipairs(row) do if v ~= 0 then cells = cells + 1 end end end
	return {_area = true, w = w, h = h, cells = cells, name = "custom"}
end
function doSendMagicEffect(pos, id) Position(pos):sendMagicEffect(id) end
function doSendDistanceShoot(from, to, id) Position(from):sendDistanceEffect(Position(to), id) end
function doAreaCombat() return true end
function doTargetCombat(cid, tgt, ctype, mn, mx, effect)
	-- an awakened run records the hit effect the engine would send on the target (a raw send of the script, or what the look left of it)
	if awake and type(effect) == "number" and effect ~= 0 and effect ~= CONST_ME_NONE then
		local at = type(tgt) == "table" and tgt._pos or TARGET_POS
		Position(at):sendMagicEffect(effect)
	end
	return true
end
function doAreaCombatHealth(cid, ct, pos, area, mn, mx, e)
	local c = (type(area) == "table" and area.cells) or 1
	rec("COMBAT", e or 0, 0, c, area and area.w or 1, area and area.h or 1, area and area.name or "single", delay, "doAreaCombatHealth")
	if e and e ~= 0 then sendME(Position(TARGET_POS), e, false, "combat_area_" .. c) end
	return true
end
doCombat = function() return true end

-- scheduling: run at once, remember the delay so a later effect is told apart
local depth = 0
function addEvent(fn, ms, ...)
	if depth > 6 or type(fn) ~= "function" then return 0 end
	local old = delay
	delay = delay + (tonumber(ms) or 0)
	depth = depth + 1
	pcall(fn, ...)
	depth = depth - 1
	delay = old
	return 1
end
function stopEvent() end
-- an awakened run: the clock of ChaosCasting runs a hundredfold with the scheduled delay, so a cast-time spell is done at its first poll
if awake then
	local t0 = 1700000000000
	os.mtime = function() return t0 + delay * 100 end
end
os.time = os.time
Game = setmetatable({}, {__index = function(t, k)
	return function() return nil end
end})
function Game.getSpectators() return {} end
function Game.createMonster() return nil end
function Game.getWorldTime() return 0 end

-- the cast context of data/spells/chaos/_supports.lua (not loaded: it wraps the engine's script loading)
ChaosSupportsSpell = {wrapped = 0, cast = function() return 1, spellId end, rawAddEvent = addEvent}
-- the real constants file (Chaos.classes, storages, opcodes); a permissive stand-in when it does not load
-- O711: Chaos.send (a message to the client, which some casts of a spell with ranks make) encodes with the engine's json: a stub, nothing is sent
json = json or {encode = function() return "{}" end, decode = function() return {} end}
local okc, errc = pcall(dofile, "data/scripts/chaos/chaos_constants.lua")
if not okc or type(rawget(_G, "Chaos")) ~= "table" then
	rec("NOTE", "chaos_constants did not load: " .. tostring(errc):sub(1, 120))
	Chaos = setmetatable({classes = {baseOf = setmetatable({}, {__index = function(t, k) return k end})}}, {__index = function(t, k) return Any end})
end
function playSound() end
function doPlaySound() end
-- the spell Forms (O686 phase 4): switched on for this one spell
if formState and formState > 0 then
	local okc2, cfg2 = pcall(dofile, "data/scripts/chaos/spell_ranks_config.lua")
	if okc2 and type(cfg2) == "table" then
		ChaosSpellRanksConfig = cfg2
		cfg2.enabled = true
		STORE[cfg2.storage.rankBase + spellId] = formState
		local okf = pcall(dofile, "data/lib/chaos_spell_forms.lua")
		-- O686 phase 7: the packed state may carry the awakened bit (512): the signature effects of the spell
		-- (data/lib/chaos_spell_awakening.lua)
		pcall(dofile, "data/lib/chaos_spell_awakening.lua")
		if okf and ChaosSpellForms and weakestEl and weakestEl ~= "" then
			ChaosSpellForms.resistOf = function() return function(el) return el == weakestEl and 0 or 50 end end
		end
	end
end

-- the client pair of the run: the kit gate (data/lib/chaos_awakened_fx.lua reads config.lua, which the probe folder does not have)
if probePair then
	local okk = pcall(dofile, "data/lib/chaos_awakened_fx.lua")
	if okk and rawget(_G, "ChaosAwakenedFx") then
		ChaosAwakenedFx.on = probePair >= ChaosAwakenedFx.PAIR
		ChaosAwakenedFx.headings = probePair >= (ChaosAwakenedFx.PAIR_HEADINGS or 77)
	end
end

-- O1033: the send offsets and the missile ids above 255 as the server applies them at the run's pair (none: no pair recorded,
-- so every gated offset row is dropped and no missile above 255 goes out but as its fallback)
if not rawget(_G, "ChaosFxSendOffsetCore") then pcall(dofile, "data/scripts/chaos/fx_send_offset_core.lua") end
if rawget(_G, "ChaosFxSendOffsetCore") then
	local Core = ChaosFxSendOffsetCore
	Core.pair = probePair
	Core.engine = false
	local offsets = Core.load(true)
	fxAt = function(p, id)
		if offsets and Core.luaShifts(id, offsets) then
			local x, y = Core.shift(p.x, p.y, id, offsets)
			return Position(x, y, p.z)
		end
		return p
	end
end
if not rawget(_G, "ChaosWideMissiles") then pcall(dofile, "data/lib/chaos_wide_missiles.lua") end
local missileFallback = {}
if rawget(_G, "ChaosWideMissiles") then
	ChaosWideMissiles.recorded = probePair or 0
	-- what the engine holds for a one-byte client right now: the table at startup, then every Game.setMissileFallback of a script
	-- (chaos_new_spell_fx.lua swaps rows round a send); 0 or nil takes the row away, and the send with it
	for id, fb in pairs(ChaosWideMissiles.FALLBACK) do missileFallback[id] = fb end
	Game.setMissileFallback = function(id, fb)
		missileFallback[id] = fb ~= 0 and fb or nil
		return true
	end
	wireMissile = function(id)
		if type(id) ~= "number" then return id end
		return ChaosWideMissiles.id(id)
	end
end

-- tools/ci/check_new_spell_hd.py plays its own scenes on this engine (more creatures, a clock, the server's missile table): from here on
-- the run is spell_fx_scene.lua's
if os.getenv("CHAOS_PROBE_HITS") == "1" then
	return assert(loadfile(PROBE_DIR .. "/spell_fx_scene.lua"))({vocId = vocId, script = script, level = level, STORE = STORE, wireMissile = wireMissile,
		missileFallback = missileFallback, old = spellId < 256 or spellId > 444})
end

------------------------------------------------------------------ run
local base = "data/spells/scripts/"
pcall(dofile, base .. "chaos/_monk.lua")
if rawget(_G, "MonkSpell") then MonkSpell.finisher = function() return 5 end end
local ok, err = pcall(dofile, base .. script)
if not ok then rec("LOADFAIL", tostring(err):sub(1, 160)) end
local f = rawget(_G, "onCastSpell")
if f then
	local variant = {number = 2, type = VARIANT_NUMBER}
	-- spells without a target: variant by position
	local ok2, res = xpcall(f, function(e) return debug.traceback(tostring(e), 2):sub(1, 220) end, caster, variant, false)
	rec("RESULT", tostring(ok2), tostring(res):gsub("\n", " | "):sub(1, 200))
	-- second run with a self variant (spells that need no target or fail on the first call)
	local fx1 = 0
	for _, l in ipairs(out) do if l:match('^ME') or l:match('^ANI') then fx1 = fx1 + 1 end end
	if fx1 == 0 then
		local ok3, res3 = xpcall(f, function(e) return debug.traceback(tostring(e), 2):sub(1, 220) end, caster, {number = 0, type = VARIANT_POSITION, x = 105, y = 100, z = 7}, false)
		rec("RESULT2", tostring(ok3), tostring(res3):gsub("\n", " | "):sub(1, 200))
	end
else
	rec("NOCAST")
end
if formState and formState > 0 and rawget(_G, "ChaosSpellForms") and ChaosSpellForms.fxProbe then
	local okp, errp = pcall(ChaosSpellForms.fxProbe, caster, spellId, Position(TARGET_POS))
	if not okp then rec("FORMFAIL", tostring(errp):sub(1, 160)) end
end
-- the awakened spell (bit 9 of FORM_STATE): the effects its signature sends after the Forms' own
if formState and formState >= 512 and rawget(_G, "ChaosSpellAwakening") and ChaosSpellAwakening.fxProbe then
	local oka, erra = pcall(function()
		if ChaosSpellAwakening.isAwakened(caster, spellId) then ChaosSpellAwakening.fxProbe(caster, spellId, Position(TARGET_POS)) end
	end)
	if not oka then rec("AWAKENFAIL", tostring(erra):sub(1, 160)) end
end
print(table.concat(out, "\n"))
