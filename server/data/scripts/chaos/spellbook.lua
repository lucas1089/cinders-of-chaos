-- Spellbook (client module game_spellbook, extended opcode ChaosOpcodes.spellbook = 219, JSON).
--
-- `!spells` (or `/spells`) opens a window on the client that lists every player spell of the server with its
-- data, a short description and its area of effect. The list is read from the running server's own files:
--   data/spells/spells.xml           <instant>/<rune>/<conjure> entries (monster and house spells are skipped)
--   data/spells/scripts/<script>     text-parsed for element, area (createCombatArea), kind and scaling
-- Parsing happens once (at startup when the spell library is already loaded, otherwise on first use) and is
-- cached; `/spells reload` (gamemasters) parses again. Nothing here runs a spell script: it only reads them.
--
-- server -> client (one JSON message per packet; the list is split so a packet stays under ~7 KB):
--   {"action":"open",   "data":{vocation, level, magicLevel, total, chunks, vocationNames:[{id, name}, ...]}}
--   {"action":"spells", "data":{index, spells:[spell, ...]}}       x chunks
--   {"action":"done",   "data":{total, sig}}
--   open also carries sig (signature of the list), learned [names of the learned needlearn spells] and unchanged
--   (true when the client's `have` is the current sig: then no spells chunks follow, chunks = 0)
--   spell = {name, words, level, maglevel, mana, manaPercent, soul, cooldown (ms), groupCooldown (ms), group,
--            type ("damage"|"heal"|"buff"|"summon"|"conjure"|"utility"), element, target
--            ("single"|"area"|"self"|"front"), center ("caster"|"target"), area (matrix: 1 hit, 2 centre,
--            3 centre + hit; "front" spells face north), range, description, scaling, vocations [ids], premium,
--            rune (server item id), runeClientId, id (spellid), needLearn}
-- client -> server:
--   {"action":"open", "data":{have, prefetch}}   (window opened from the menu; have = sig of the cached list, optional;
--                                               prefetch = true: the client's background fetch after login)
-- server -> client {"action":"show"}: a spellbook item was used; the client opens the window (and asks with open)

if not Chaos then
	dofile("data/scripts/chaos/chaos_constants.lua")
end
if not Chaos.t then
	dofile("data/scripts/chaos/i18n_core.lua")
end

local OPCODE = ChaosOpcodes.spellbook

ChaosSpellbook = ChaosSpellbook or {}
local Book = ChaosSpellbook

Book.spellsXml = Book.spellsXml or "data/spells/spells.xml"
Book.scriptsDir = Book.scriptsDir or "data/spells/scripts/"
Book.chunkBytes = Book.chunkBytes or 6500 -- JSON bytes of spells per packet (the packet limit is far higher)
Book.chunkDelay = Book.chunkDelay or 50 -- ms between chunk packets
Book.maxAreaSize = 21
Book.openCooldown = 2 -- seconds between two full sends to the same player

-- ------------------------------------------------------------------ small helpers
local function readFile(path)
	local ok, f = pcall(io.open, path, "r")
	if not ok or not f then
		return nil
	end
	local content = f:read("*a")
	f:close()
	return content
end

local ENTITIES = {amp = "&", lt = "<", gt = ">", quot = "\"", apos = "'"}

local function unescape(s)
	return (s:gsub("&(%a+);", function(e)
		return ENTITIES[e] or ("&" .. e .. ";")
	end))
end

local function truthy(v)
	if v == nil then
		return false
	end
	v = tostring(v):lower()
	return v == "1" or v == "true" or v == "yes"
end

local function num(v)
	return tonumber(v or "")
end

local function capitalize(s)
	return (s:gsub("^%l", string.upper))
end

-- Loads a table literal made only of digits, commas, braces and whitespace, in an empty environment.
local function loadMatrixLiteral(src)
	if type(src) ~= "string" or #src > 4000 or not src:match("^[%d%s,;{}]+$") then
		return nil
	end
	local chunk
	if setfenv and loadstring then
		chunk = loadstring("return " .. src)
		if chunk then
			setfenv(chunk, {})
		end
	else
		chunk = load("return " .. src, "area", "t", {})
	end
	if not chunk then
		return nil
	end
	local ok, value = pcall(chunk)
	if ok then
		return value
	end
	return nil
end

-- A valid area: array of rows, all the same width, cells 0..3, at most maxAreaSize x maxAreaSize.
local function normalizeMatrix(m)
	if type(m) ~= "table" or #m == 0 or #m > Book.maxAreaSize then
		return nil
	end
	local width = nil
	local out = {}
	for r = 1, #m do
		local row = m[r]
		if type(row) ~= "table" or #row == 0 or #row > Book.maxAreaSize then
			return nil
		end
		width = width or #row
		if #row ~= width then
			return nil
		end
		local copy = {}
		for c = 1, #row do
			local v = row[c]
			if type(v) ~= "number" or v < 0 or v > 3 or v ~= math.floor(v) then
				return nil
			end
			copy[c] = v
		end
		out[r] = copy
	end
	return out
end
Book.normalizeMatrix = normalizeMatrix

local function areaWeight(m)
	local n = 0
	for _, row in ipairs(m) do
		for _, v in ipairs(row) do
			if v == 1 or v == 3 then
				n = n + 1
			end
		end
	end
	return n
end
Book.areaWeight = areaWeight

-- substring of the balanced {...} that starts at `start` (which must point at "{")
local function balancedBraces(text, start)
	local depth = 0
	for i = start, math.min(#text, start + 4000) do
		local ch = text:sub(i, i)
		if ch == "{" then
			depth = depth + 1
		elseif ch == "}" then
			depth = depth - 1
			if depth == 0 then
				return text:sub(start, i)
			end
		end
	end
	return nil
end

-- ------------------------------------------------------------------ spells.xml
-- Returns an array of entries {tag, attrs = {lowercased name = value}, vocations = {names}} for the player spells.
function Book.parseXml(text)
	local list = {}
	if type(text) ~= "string" then
		return list
	end
	text = text:gsub("<!%-%-.-%-%->", "")
	local pos = 1
	while true do
		local s, e, tag, attrText, selfClose = text:find("<(%a+)(%s[^>]-)(/?)>", pos)
		if not s then
			break
		end
		pos = e + 1
		tag = tag:lower()
		if tag == "instant" or tag == "rune" or tag == "conjure" then
			local attrs = {}
			for k, v in attrText:gmatch("([%w_]+)%s*=%s*\"([^\"]*)\"") do
				attrs[k:lower()] = unescape(v)
			end
			for k, v in attrText:gmatch("([%w_]+)%s*=%s*'([^']*)'") do
				attrs[k:lower()] = unescape(v)
			end
			local vocations = {}
			if selfClose == "" then
				local closeS, closeE = text:find("</" .. tag .. "%s*>", pos)
				if closeS then
					local body = text:sub(pos, closeS - 1)
					for name in body:gmatch("<vocation[^>]-name%s*=%s*\"([^\"]*)\"") do
						vocations[#vocations + 1] = unescape(name)
					end
					pos = closeE + 1
				end
			end
			list[#list + 1] = {tag = tag, attrs = attrs, vocations = vocations}
		end
	end
	return list
end

-- monster spells (#words), house spells and entries without a name are not player spells
function Book.isPlayerSpell(entry)
	local a = entry.attrs
	if not a.name or a.name == "" then
		return false
	end
	if a.words and a.words:sub(1, 1) == "#" then
		return false
	end
	local script = (a.script or ""):lower()
	if script:find("^house/") or script:find("^monster/") then
		return false
	end
	return true
end

-- ------------------------------------------------------------------ spell scripts
local ELEMENTS = {
	PHYSICALDAMAGE = "physical", ENERGYDAMAGE = "energy", EARTHDAMAGE = "earth", FIREDAMAGE = "fire",
	ICEDAMAGE = "ice", HOLYDAMAGE = "holy", DEATHDAMAGE = "death", DROWNDAMAGE = "drown",
	LIFEDRAIN = "lifedrain", MANADRAIN = "manadrain", HEALING = "healing"
}

-- spell helpers that deal damage of an element without a COMBAT_ token in the spell script (pattern, element)
Book.HELPER_DAMAGE = {
	{"MonkSpell%.strike%s*%(", "physical"},
	{"TemplarSpell%.holyStrike%s*%(", "holy"},
	{"NecroSpell%.curse%s*%(", "death"}
}

local function elementOf(token)
	local e = ELEMENTS[token]
	if e then
		return e
	end
	local base = token:match("^(%u+)DAMAGE$")
	if base and base ~= "UNDEFINED" then
		return base:lower()
	end
	return nil
end

local function stripComments(src)
	src = src:gsub("%-%-%[(=*)%[.-%]%1%]", "")
	src = src:gsub("%-%-[^\n]*", "")
	return src
end

-- area matrix from one createCombatArea(...) argument
local function resolveArea(src, argStart)
	local rest = src:sub(argStart)
	local lead = rest:match("^%s*()")
	local first = rest:sub(lead, lead)
	if first == "{" then
		local literal = balancedBraces(rest, lead)
		return literal and normalizeMatrix(loadMatrixLiteral(literal))
	end
	local name = rest:match("^%s*([%a_][%w_]*)")
	if not name then
		return nil
	end
	local value = rawget(_G, name)
	if type(value) == "table" then
		return normalizeMatrix(value)
	end
	-- a local defined in the same script: `local arr = { ... }`
	local defStart = src:find("[^%w_]" .. name .. "%s*=%s*{")
	if defStart then
		local brace = src:find("{", defStart, true)
		local literal = brace and balancedBraces(src, brace)
		return literal and normalizeMatrix(loadMatrixLiteral(literal))
	end
	return nil
end

-- {area, areaNamed (bool)} for the largest createCombatArea() in the script
function Book.findArea(src)
	local best, bestWeight = nil, -1
	local pos = 1
	while true do
		local s, e = src:find("createCombatArea%s*%(", pos)
		if not s then
			break
		end
		pos = e + 1
		local ok, m = pcall(resolveArea, src, e + 1)
		if ok and m then
			local w = areaWeight(m)
			if w > bestWeight then
				best, bestWeight = m, w
			end
		end
	end
	return best
end

-- what a granted condition does (first one found in the script wins)
local CONDITION_TEXT = {
	HASTE = "Increases your speed.",
	INVISIBLE = "Makes you invisible.",
	MANASHIELD = "Damage drains your mana before your health.",
	LIGHT = "Creates light around you.",
	PARALYZE = "Slows the target down.",
	REGENERATION = "Regenerates health and mana over time.",
	ATTRIBUTES = "Temporarily raises your skills.",
	PACIFIED = "Prevents the target from attacking."
}

-- CONDITION_PARAM_ names of an ATTRIBUTES condition and what they raise (prefix match, first listed wins its word)
Book.STAT_PARAMS = {
	{"STAT_MAGICPOINTS", "magic level"}, {"SKILL_MELEE", "melee skills"}, {"SKILL_FIST", "melee skills"},
	{"SKILL_CLUB", "melee skills"}, {"SKILL_SWORD", "melee skills"}, {"SKILL_AXE", "melee skills"},
	{"SKILL_DISTANCE", "distance skill"}, {"SKILL_SHIELD", "shielding"}, {"STAT_MAXHITPOINTS", "maximum health"},
	{"STAT_MAXMANAPOINTS", "maximum mana"}
}

-- spells whose scripts show no condition or healing the description could be built from, by script file name
Book.FALLBACK_TEXT = {
	["levitate.lua"] = "Lets you move up or down one floor in the direction you face.",
	["find_person.lua"] = "Shows the direction and distance of a player you name.",
	["magic_rope.lua"] = "Takes you up to the floor above from a rope spot.",
	["challenge.lua"] = "Makes the monsters around you target you.",
	["chivalrous_challenge.lua"] = "Makes the monster you target attack you.",
	["cancel_invisibility.lua"] = "Reveals invisible creatures around you.",
	["creature_illusion.lua"] = "Gives you the look of a creature.",
	["recovery.lua"] = "Heals you over time."
}

-- names of the conditions a spell can remove
local CURE_NAME = {
	POISON = "poison", FIRE = "burning", ENERGY = "electrification", PARALYZE = "paralysis", CURSED = "curse",
	BLEEDING = "bleeding", DROWN = "drowning", FREEZING = "freezing", DAZZLED = "dazzle", INVISIBLE = "invisibility"
}

-- Everything the script text tells about the spell. Never throws (callers pcall anyway).
function Book.analyzeScript(src)
	local info = {elements = {}}
	if type(src) ~= "string" or src == "" then
		return info
	end
	-- Chaos spells: "-- <Name>: <description>" on the first line, continued by further comment lines
	local firstLine = src:match("^%s*%-%-([^\n]*)")
	if firstLine then
		local name, desc = firstLine:match("^%s*([^:]+):%s*(.+)$")
		if name and desc then
			local lines = {desc}
			local following = src:match("^%s*%-%-[^\n]*\n(.*)$") or ""
			for line in following:gmatch("([^\n]*)\n?") do
				if lines[#lines]:match("[%.!]%s*$") or #lines >= 3 then
					break
				end
				local more = line:match("^%s*%-%-%s*(.+)$")
				if not more or more:match("^%a+%.lua") then
					break
				end
				lines[#lines + 1] = more
			end
			info.header = name:match("^%s*(.-)%s*$")
			info.description = capitalize((table.concat(lines, " "):gsub("%s+$", "")))
		end
	end

	local code = stripComments(src)
	local seen = {}
	for token in code:gmatch("COMBAT_([%u_]+)") do
		local e = elementOf(token)
		if e and not seen[e] then
			seen[e] = true
			info.elements[#info.elements + 1] = e
		end
	end
	-- the class helpers that deal the damage themselves (no COMBAT_ token in the spell's own script)
	for _, h in ipairs(Book.HELPER_DAMAGE) do
		if code:find(h[1]) and not seen[h[2]] then
			seen[h[2]] = true
			info.elements[#info.elements + 1] = h[2]
		end
	end
	-- damage elements, the one set as COMBAT_PARAM_TYPE first
	info.damage = {}
	local primary = code:match("COMBAT_PARAM_TYPE%s*,%s*COMBAT_([%u_]+)")
	primary = primary and elementOf(primary)
	if primary and primary ~= "healing" then
		info.damage[1] = primary
	end
	for _, e in ipairs(info.elements) do
		if e ~= "healing" and e ~= primary then
			info.damage[#info.damage + 1] = e
		end
	end
	info.heals = seen.healing or code:find("healTarget%s*%(") ~= nil or code:find(":addHealth%s*%(") ~= nil

	info.area = Book.findArea(code)

	local itemId, count = code:match("conjureItem%s*%(%s*%d+%s*,%s*(%d+)%s*,?%s*(%d*)")
	if itemId then
		info.conjureItem = tonumber(itemId)
		info.conjureCount = tonumber(count) or 1
	end
	info.summon = code:find("createMonster%s*%(") ~= nil or code:find("summonCreature") ~= nil
		or code:find("addSummon%s*%(") ~= nil or code:find("[%w_]+%.raise%s*%(") ~= nil -- the Necromancer's minions

	if code:find("MonkSpell%.strike%s*%(") or code:find("MonkSpell%.values%s*%(") then
		info.scaling = "fist skill x fist attack (or a staff)"
	elseif code:find("TemplarSpell%.values%s*%(") then
		info.scaling = "skill x weapon attack, magic level"
	elseif code:find("[%w_]+%.values%s*%(%s*player%s*,") and code:find("_necro%.lua") then
		info.scaling = "magic level"
	elseif code:find("distanceAttack") then
		info.scaling = "distance skill x weapon attack"
	elseif code:find("CALLBACK_PARAM_SKILLVALUE") or code:find("skillValues%s*%(") then
		info.scaling = "skill x weapon attack"
	elseif code:find("CALLBACK_PARAM_LEVELMAGICVALUE") or code:find("mlValues%s*%(") then
		info.scaling = "magic level"
	elseif code:find(":getMagicLevel%s*%(") then
		-- a hand-made formula, as Bewitching Hex after O468 (patch_stock_spell_inputs.py); V18 saw it without "Scales"
		info.scaling = "magic level"
	end

	-- conditions the spell gives (Condition(...)) and conditions it removes (dispel / removeCondition)
	info.grants, info.cures = {}, {}
	local granted, cured = {}, {}
	for cond in code:gmatch("Condition%s*%(%s*CONDITION_([%u_]+)") do
		if not granted[cond] then
			granted[cond] = true
			info.grants[#info.grants + 1] = cond
		end
	end
	for cond in code:gmatch("createConditionObject%s*%(%s*CONDITION_([%u_]+)") do
		if not granted[cond] then
			granted[cond] = true
			info.grants[#info.grants + 1] = cond
		end
	end
	local function addCure(cond)
		if CURE_NAME[cond] and not cured[cond] then
			cured[cond] = true
			info.cures[#info.cures + 1] = CURE_NAME[cond]
		end
	end
	for cond in code:gmatch("COMBAT_PARAM_DISPEL%s*,%s*CONDITION_([%u_]+)") do
		addCure(cond)
	end
	for cond in code:gmatch("removeCondition%s*%(%s*CONDITION_([%u_]+)") do
		addCure(cond)
	end
	info.dispels = #info.cures > 0
	info.hasCondition = #info.grants > 0
	-- how long a granted condition lasts: the first literal CONDITION_PARAM_TICKS / setTicks of the script (a plain number
	-- or a product such as 6 * 60 * 1000); a value that comes from a config table is not read
	local ticks = code:match("CONDITION_PARAM_TICKS%s*,%s*([%d%s%*]-)%s*%)") or code:match("setTicks%s*%(%s*([%d%s%*]-)%s*%)")
	if ticks and ticks:match("^%d[%d%s%*]*$") and not ticks:match("%*%s*$") then
		local value = 1
		for factor in ticks:gmatch("%d+") do
			value = value * tonumber(factor)
		end
		if value >= 1000 then
			info.durationMs = value
		end
	end
	-- the stats an ATTRIBUTES condition raises
	info.stats = {}
	local statSeen = {}
	for _, row in ipairs(Book.STAT_PARAMS) do
		if code:find("CONDITION_PARAM_" .. row[1]) and not statSeen[row[2]] then
			statSeen[row[2]] = true
			info.stats[#info.stats + 1] = row[2]
		end
	end
	info.party = code:find("getParty%s*%(") ~= nil
	info.createsField = code:find("COMBAT_PARAM_CREATEITEM", 1, true) ~= nil
	return info
end

-- ------------------------------------------------------------------ classification and description
local ELEMENT_WORD = {lifedrain = "life drain", manadrain = "mana drain"}

local function elementWord(e)
	return ELEMENT_WORD[e] or e
end

local function joinList(list, max)
	local words = {}
	for i = 1, math.min(max or 2, #list) do
		words[i] = list[i]
	end
	if #words <= 1 then
		return words[1] or ""
	end
	local last = table.remove(words)
	return table.concat(words, ", ") .. " and " .. last
end

-- the tiles of a shape (spellbook_areas_config.lua row or attack_kit_config.lua spell) as an area matrix: 1 hit, 3 centre
-- and hit; a wave or line faces north with you in the bottom row. Second result: where the area is centred.
local function disc(radius)
	local m = {}
	for dy = -radius, radius do
		local row = {}
		for dx = -radius, radius do
			local inside = dx * dx + dy * dy <= radius * radius + radius
			row[#row + 1] = (dx == 0 and dy == 0) and 3 or (inside and 1 or 0)
		end
		m[#m + 1] = row
	end
	return m
end

function Book.shapeArea(spec)
	if type(spec) ~= "table" then
		return nil
	end
	local shape = spec.shape
	if shape == "circle" or shape == "around" then
		return disc(spec.radius or 1), shape == "circle" and "target" or "caster"
	elseif shape == "line" then
		local m = {}
		for i = 1, spec.length or 1 do
			m[i] = {1}
		end
		m[#m + 1] = {3}
		return m, "caster"
	elseif shape == "wave" then
		local depth, half = spec.depth or 2, spec.halfWidth or 1
		local m = {}
		for d = depth, 1, -1 do
			local w = math.min(half, d - 1)
			local row = {}
			for c = -half, half do
				row[#row + 1] = math.abs(c) <= w and 1 or 0
			end
			m[#m + 1] = row
		end
		local row = {}
		for c = -half, half do
			row[#row + 1] = c == 0 and 3 or 0
		end
		m[#m + 1] = row
		return m, "caster"
	end
	return nil
end

-- the attack kit row of a spell by name (attack_kit_config.lua), or nil
function Book.kitSpec(name)
	if ChaosAttackKit == nil then
		pcall(dofile, "data/scripts/chaos/attack_kit_config.lua")
	end
	if ChaosAttackKit and ChaosAttackKit.cfg then
		for _, s in pairs(ChaosAttackKit.cfg.spells) do
			if s.name == name then
				return s
			end
		end
	end
	return nil
end

-- the scaling text of an attack kit row, from its hit (l + P x p + ML x m + b): the same texts analyzeScript writes
function Book.kitScaling(kit)
	local p, m = tonumber(kit.pMax) or 0, tonumber(kit.mMax) or 0
	if p > 0 and m > 0 then
		return "skill x weapon attack, magic level"
	elseif m > 0 then
		return "magic level"
	elseif p <= 0 then
		return nil
	elseif kit.power == "monk" then
		return "fist skill x fist attack (or a staff)"
	elseif kit.power == "distance" then
		return "distance skill x weapon attack"
	end
	return "skill x weapon attack"
end

-- O1079: the area of a spell drawn tile by tile (shape "drawn", spell_shapes_core.lua): every tile a frame hits, the middle 3; a
-- spell that turns with the caster faces north here like a wave
function Book.drawnArea(spec)
	if not (ChaosSpellShapes and ChaosSpellShapes.drawn) then
		pcall(dofile, "data/scripts/chaos/spell_shapes_core.lua")
	end
	local S = ChaosSpellShapes
	if not S or type(spec.frames) ~= "table" then
		return nil
	end
	local set, left, right, top, bottom = {}, 0, 0, 0, 0
	for _, fr in ipairs(spec.frames) do
		for _, t in ipairs(not fr.warn and S.drawn(fr.rows) or {}) do
			set[t[1] .. ":" .. t[2]] = true
			left, right = math.min(left, t[1]), math.max(right, t[1])
			top, bottom = math.min(top, t[2]), math.max(bottom, t[2])
		end
	end
	local m = {}
	for y = top, bottom do
		local row = {}
		for x = left, right do
			row[#row + 1] = (x == 0 and y == 0) and 3 or (set[x .. ":" .. y] and 1 or 0)
		end
		m[#m + 1] = row
	end
	return m, spec.at == "self" and "caster" or "target"
end

-- the spec of a spell by name when it is drawn: an attack kit row or a new spell (new_spells_config.lua)
function Book.drawnSpec(name)
	local kit = Book.kitSpec(name)
	if kit then
		return kit.shape == "drawn" and kit or nil
	end
	if not (ChaosNewSpells and ChaosNewSpells.load) then
		pcall(dofile, "data/scripts/chaos/new_spells_config.lua")
	end
	if ChaosNewSpells and ChaosNewSpells.load and not next(ChaosNewSpells.spells or {}) then
		pcall(ChaosNewSpells.load)
	end
	for _, s in pairs(ChaosNewSpells and ChaosNewSpells.spells or {}) do
		if s.name == name then
			return s.shape == "drawn" and s or nil
		end
	end
	return nil
end

-- the area hint of a Chaos spell by name: its row of the areas config, else its attack kit shape
function Book.areaHint(name)
	if ChaosSpellbookAreas == nil then
		pcall(dofile, "data/scripts/chaos/spellbook_areas_config.lua")
	end
	local own = Book.drawnSpec(name)
	if own then
		local matrix, center = Book.drawnArea(own)
		if matrix and #matrix <= Book.maxAreaSize and #matrix[1] <= Book.maxAreaSize then
			return matrix, center, (own.turn or center == "target") and "drawn" or "around"
		end
	end
	local spec = (ChaosSpellbookAreas and ChaosSpellbookAreas[name]) or Book.kitSpec(name)
	if not spec then
		return nil
	end
	local matrix, center = Book.shapeArea(spec)
	if matrix and #matrix > Book.maxAreaSize then
		return nil
	end
	return matrix, center, spec.shape
end

-- type, target, center for a parsed entry + script info
function Book.classify(entry, info)
	local a = entry.attrs
	local script = (a.script or ""):lower()
	local needTarget = truthy(a.needtarget)
	local isRune = entry.tag == "rune"

	local kind
	if entry.tag == "conjure" or script:find("^conjuring/") or info.conjureItem then
		kind = "conjure"
	elseif info.summon or script:find("summon") then
		kind = "summon"
	elseif #info.damage > 0 or (a.group == "attack" and script:find("^chaos/")) then
		-- a Chaos attack spell is damage even when its script deals it through a helper the text scan does not know
		-- (ChaosSpell.weaponStrike and the like): it was typed Utility, which the Attack filter then dropped
		kind = "damage"
	elseif info.heals then
		kind = "heal"
	elseif info.hasCondition or info.dispels or a.group == "support" then
		kind = "buff"
	else
		kind = "utility"
	end

	local target, center
	if info.area then
		if truthy(a.direction) or (truthy(a.castertargetordirection) and not needTarget) then
			target, center = "front", "caster"
		elseif needTarget or (isRune and not truthy(a.selftarget)) then
			target, center = "area", "target"
		else
			target, center = "area", "caster"
		end
	elseif needTarget or truthy(a.castertargetordirection) or (isRune and not truthy(a.selftarget)) then
		target = "single"
	else
		target = "self"
	end
	if kind == "conjure" or kind == "summon" then
		target, center = "self", nil
	end
	return kind, target, center
end

local function areaShape(area)
	return (#area[1] == 1) and "beam" or "wave"
end

-- "33 s", "6 min" from a duration in ms
local function durationText(ms)
	if not ms or ms <= 0 then
		return nil
	end
	local sec = ms / 1000
	if sec >= 120 and sec % 60 == 0 then
		return string.format("%d min", sec / 60)
	end
	return (sec == math.floor(sec) and string.format("%d s", sec)) or string.format("%.1f s", sec)
end

-- short generated description of a stock spell
function Book.describe(spell, info, conjureName, lang)
	if lang and lang ~= "en" and ChaosI18n and ChaosI18n.text then
		return Book.describeIn(spell, info, conjureName, lang)
	end
	local kind, target = spell.type, spell.target
	local el = info.damage and info.damage[1] and elementWord(info.damage[1])
	if kind == "conjure" then
		if conjureName and conjureName ~= "" then
			local count = info.conjureCount or 1
			if count > 1 then
				return string.format("Conjures %d x '%s'.", count, conjureName)
			end
			return string.format("Conjures '%s'.", conjureName)
		end
		return "Conjures an item."
	elseif kind == "summon" then
		return "Summons a creature to fight for you."
	end
	if info.createsField then
		local what = el and (el .. " field") or "magic barrier"
		if spell.area and #spell.area > 1 and #spell.area[1] > 1 then
			return "Creates " .. what .. "s around the target."
		elseif spell.area then
			return "Creates a wall of " .. what .. "s."
		end
		return "Creates " .. (what:find("^[aeiou]") and "an " or "a ") .. what .. " on the target tile."
	end
	if kind == "damage" then
		if target == "single" then
			return string.format("Single-target %s damage.", el)
		elseif target == "front" then
			return capitalize(string.format("%s damage in front of you (%s).", el, areaShape(spell.area)))
		elseif target == "area" and spell.center == "caster" then
			return capitalize(string.format("%s damage around you.", el))
		elseif target == "area" then
			return string.format("Area %s damage at the target.", el)
		end
		return capitalize(string.format("%s damage.", el))
	elseif kind == "heal" then
		local text
		if target == "single" then
			text = "Heals the target"
		elseif target == "area" or target == "front" then
			text = "Heals you and allies around you"
		else
			text = "Heals you"
		end
		if #(info.cures or {}) > 0 then
			text = text .. " and cures " .. joinList(info.cures)
		end
		return text .. "."
	elseif kind == "buff" or kind == "utility" then
		local lasts = durationText(info.durationMs)
		for _, cond in ipairs(info.grants or {}) do
			if CONDITION_TEXT[cond] and not (cond == "PARALYZE" and target == "self") then
				local text = CONDITION_TEXT[cond]
				if cond == "ATTRIBUTES" and #(info.stats or {}) > 0 then
					text = string.format("Raises %s of %s.", joinList(info.stats), info.party and "you and your party members" or "you")
				elseif info.party and cond == "HASTE" then
					text = "Increases the speed of you and your party members."
				end
				if lasts then
					text = (text:gsub("%.$", "")) .. " for " .. lasts .. "."
				end
				return text
			end
		end
		local fallback = Book.FALLBACK_TEXT[(info.scriptFile or ""):match("([^/]+)$") or ""]
		if fallback then
			return fallback
		end
		if #(info.cures or {}) > 0 then
			if info.cures[1] == "invisibility" then
				return "Reveals invisible creatures around you."
			end
			return "Cures " .. joinList(info.cures) .. "."
		end
		return kind == "buff" and "Support spell." or "Utility spell."
	end
	return "Utility spell."
end

-- The same description in another language (server/README.md "Server texts in pt-BR (Chaos.t)"): every sentence is a key of
-- i18n_strings.lua; the element, area shape, condition, stat and cure words are keys with a "[kind] " prefix (their
-- translation carries the preposition: "fire" -> "de fogo"). A word without an entry stays English.
function Book.describeIn(spell, info, conjureName, lang)
	local function T(key, ...)
		return ChaosI18n.text(lang, key, ...)
	end
	local function word(kind, w)
		local key = "[" .. kind .. "] " .. w
		local out = T(key)
		return out ~= key and out or w
	end
	local function list(items, kind, max)
		local words = {}
		for i = 1, math.min(max or 2, #items) do
			words[i] = word(kind, items[i])
		end
		if #words <= 1 then
			return words[1] or ""
		end
		local last = table.remove(words)
		return table.concat(words, ", ") .. " " .. word("join", "and") .. " " .. last
	end
	local kind, target = spell.type, spell.target
	local el = info.damage and info.damage[1] and word("element", elementWord(info.damage[1]))
	if kind == "conjure" then
		if conjureName and conjureName ~= "" then
			local count = info.conjureCount or 1
			if count > 1 then
				return T("Conjures %d x '%s'.", count, conjureName)
			end
			return T("Conjures '%s'.", conjureName)
		end
		return T("Conjures an item.")
	elseif kind == "summon" then
		return T("Summons a creature to fight for you.")
	end
	if info.createsField then
		local multi = spell.area and #spell.area > 1 and #spell.area[1] > 1
		if el then
			if multi then
				return T("Creates %s fields around the target.", el)
			elseif spell.area then
				return T("Creates a wall of %s fields.", el)
			end
			return T("Creates a %s field on the target tile.", el)
		end
		if multi then
			return T("Creates magic barriers around the target.")
		elseif spell.area then
			return T("Creates a wall of magic barriers.")
		end
		return T("Creates a magic barrier on the target tile.")
	end
	if kind == "damage" then
		if target == "single" then
			return T("Single-target %s damage.", el)
		elseif target == "front" then
			return capitalize(T("%s damage in front of you (%s).", el, word("shape", areaShape(spell.area))))
		elseif target == "area" and spell.center == "caster" then
			return capitalize(T("%s damage around you.", el))
		elseif target == "area" then
			return T("Area %s damage at the target.", el)
		end
		return capitalize(T("%s damage.", el))
	elseif kind == "heal" then
		local base = target == "single" and "Heals the target" or ((target == "area" or target == "front") and "Heals you and allies around you" or "Heals you")
		if #(info.cures or {}) > 0 then
			return T(base .. " and cures %s.", list(info.cures, "cure"))
		end
		return T(base .. ".")
	elseif kind == "buff" or kind == "utility" then
		local lasts = durationText(info.durationMs)
		for _, cond in ipairs(info.grants or {}) do
			if CONDITION_TEXT[cond] and not (cond == "PARALYZE" and target == "self") then
				local text = T(CONDITION_TEXT[cond])
				if cond == "ATTRIBUTES" and #(info.stats or {}) > 0 then
					text = T("Raises %s of %s.", list(info.stats, "stat"),
						word("target", info.party and "you and your party members" or "you"))
				elseif info.party and cond == "HASTE" then
					text = T("Increases the speed of you and your party members.")
				end
				if lasts then
					text = T("%s for %s.", (text:gsub("%.$", "")), lasts)
				end
				return text
			end
		end
		local fallback = Book.FALLBACK_TEXT[(info.scriptFile or ""):match("([^/]+)$") or ""]
		if fallback then
			return T(fallback)
		end
		if #(info.cures or {}) > 0 then
			if info.cures[1] == "invisibility" then
				return T("Reveals invisible creatures around you.")
			end
			return T("Cures %s.", list(info.cures, "cure"))
		end
		return T(kind == "buff" and "Support spell." or "Utility spell.")
	end
	return T("Utility spell.")
end

-- ------------------------------------------------------------------ building the list
local vocationIds -- lowercased name -> id

local function loadVocations()
	local map = {}
	Book.vocationList = {}
	if Vocation == nil then
		return map
	end
	-- the ids of data/XML/vocations.xml when it can be read (Vocation(id) of a missing id, like the retired 2, 6 and 9
	-- of the class rework, prints an engine warning), else a scan
	local ids
	local f = io and io.open and io.open("data/XML/vocations.xml", "r")
	if f then
		local text = f:read("*a") or ""
		f:close()
		ids = {}
		for tag in text:gsub("<!%-%-.-%-%->", ""):gmatch("<vocation%s[^>]*>") do
			local id = tonumber(tag:match('%sid="(%d+)"'))
			if id then
				ids[#ids + 1] = id
			end
		end
		table.sort(ids)
		if #ids == 0 then
			ids = nil
		end
	end
	if not ids then
		ids = {}
		for id = 0, 30 do -- the class ids go up to 25 (Templar line)
			ids[#ids + 1] = id
		end
	end
	local misses = 0
	for _, id in ipairs(ids) do
		local ok, voc = pcall(Vocation, id)
		if ok and voc then
			misses = 0
			local okName, name = pcall(function()
				return voc:getName()
			end)
			if okName and type(name) == "string" and name ~= "" then
				map[name:lower()] = id
				Book.vocationList[#Book.vocationList + 1] = {id = id, name = name}
			end
		elseif id > 0 then
			misses = misses + 1
			if misses >= 2 then
				break
			end
		end
	end
	return map
end

local function itemName(id)
	if not id or ItemType == nil then
		return nil
	end
	local ok, name = pcall(function()
		return ItemType(id):getName()
	end)
	if ok and type(name) == "string" and name ~= "" then
		return name
	end
	return nil
end

local function itemClientId(id)
	if not id or ItemType == nil then
		return nil
	end
	local ok, cid = pcall(function()
		return ItemType(id):getClientId()
	end)
	if ok and tonumber(cid) and cid > 0 then
		return cid
	end
	return nil
end

-- what a generated description was made from, per spell (not part of the spell: the list is encoded as it is), to
-- write it again in another language
Book.descSource = setmetatable({}, {__mode = "k"})

-- One client spell from an XML entry; `scriptCache` maps script path -> analyzeScript result.
function Book.buildSpell(entry, scriptCache)
	local a = entry.attrs
	local info
	local script = a.script
	if script and script ~= "" then
		info = scriptCache and scriptCache[script]
		if not info then
			local ok, result = pcall(function()
				return Book.analyzeScript(readFile(Book.scriptsDir .. script) or "")
			end)
			info = ok and result or {elements = {}, damage = {}}
			if scriptCache then
				scriptCache[script] = info
			end
		end
	else
		info = {elements = {}, damage = {}}
	end
	info.damage = info.damage or {}
	info.elements = info.elements or {}
	info.scriptFile = script

	local spell = {
		name = a.name,
		words = a.words,
		level = num(a.level) or num(a.lvl) or 0,
		maglevel = num(a.magiclevel) or num(a.maglevel) or num(a.maglv) or 0,
		mana = num(a.mana) or 0,
		manaPercent = num(a.manapercent),
		soul = num(a.soul) or 0,
		cooldown = num(a.cooldown) or num(a.exhaustion) or 0,
		groupCooldown = num(a.groupcooldown),
		group = a.group or (entry.tag == "rune" and "attack" or nil),
		range = num(a.range),
		premium = truthy(a.premium),
		scaling = info.scaling,
		id = num(a.spellid), -- the spell id of the engine's cooldown packets (the client shows the cooldown left)
		needLearn = truthy(a.needlearn) or nil -- castable only once learned (the open header lists the learned ones)
	}
	local kind, target, center = Book.classify(entry, info)
	if kind == "damage" and not info.area and (script or ""):lower():find("^chaos/") then
		-- a scripted pack hit (no createCombatArea in the script): the area of the config shows it
		local matrix, hintCenter, shape = Book.areaHint(a.name)
		if matrix then
			info = setmetatable({area = matrix}, {__index = info}) -- the script's info is cached, keep it as it is
			if hintCenter == "target" then
				target, center = "area", "target"
			elseif shape == "around" then
				target, center = "area", "caster"
			else
				target, center = "front", "caster"
			end
		end
	end
	spell.type, spell.target, spell.center = kind, target, center
	if info.area and (target == "area" or target == "front") then
		spell.area = info.area
	end
	if kind == "heal" then
		spell.element = "healing"
	else
		spell.element = info.damage[1]
		-- an attack kit spell's script only calls AttackKit.cast: no COMBAT_ token to read, the kit row names the element
		-- (V18, 2026-11-26: Phantom Needles, Mirror Shards, Dreamrot, Crimson Covenant read "Element -" in the Spellbook)
		-- Their "Scales" row was missing too, as if the hit ignored the caster: the kit row's hit factors name it.
		if kind == "damage" and (not spell.element or not spell.scaling) then
			local kit = Book.kitSpec(a.name)
			if kit and not spell.element and type(kit.ctype) == "string" and kit.ctype ~= "" then
				spell.element = kit.ctype
			end
			if kit and not spell.scaling then
				spell.scaling = Book.kitScaling(kit)
			end
		end
	end
	if entry.tag == "rune" then
		spell.rune = num(a.id)
		spell.runeClientId = itemClientId(spell.rune)
	end

	local isChaos = (script or ""):lower():find("^chaos/") ~= nil
	if isChaos and info.description then
		spell.description = info.description
	else
		spell.description = Book.describe(spell, info, itemName(info.conjureItem))
		Book.descSource[spell] = {info = info, conjureName = itemName(info.conjureItem)}
	end

	vocationIds = vocationIds or loadVocations()
	local ids, seen = {}, {}
	for _, name in ipairs(entry.vocations) do
		local id = vocationIds[name:lower()]
		if id and not seen[id] then
			seen[id] = true
			ids[#ids + 1] = id
		end
	end
	table.sort(ids)
	spell.vocations = ids
	return spell
end

local function sortSpells(a, b)
	if a.level ~= b.level then
		return a.level < b.level
	end
	if a.name ~= b.name then
		return a.name < b.name
	end
	return (a.words or "") < (b.words or "")
end

-- Parses everything; returns the spell list (also cached in Book.spells).
function Book.load()
	vocationIds = loadVocations()
	local list = {}
	local ok, err = pcall(function()
		local entries = Book.parseXml(readFile(Book.spellsXml))
		local cache = {}
		for _, entry in ipairs(entries) do
			if Book.isPlayerSpell(entry) then
				local okSpell, spell = pcall(Book.buildSpell, entry, cache)
				if okSpell and spell then
					list[#list + 1] = spell
				end
			end
		end
		table.sort(list, sortSpells)
	end)
	if not ok then
		print("[Chaos spellbook] " .. tostring(err))
	end
	Book.spells = list
	return list
end

function Book.get()
	if not Book.spells or #Book.spells == 0 then
		Book.load()
	end
	return Book.spells
end

-- Splits `list` into arrays whose encoded size stays under `budget` bytes (one spell per chunk at least).
function Book.chunk(list, budget, encode)
	local chunks, current, size = {}, {}, 2
	for _, item in ipairs(list) do
		local len = #encode(item) + 1
		if #current > 0 and size + len > budget then
			chunks[#chunks + 1] = current
			current, size = {}, 2
		end
		current[#current + 1] = item
		size = size + len
	end
	if #current > 0 then
		chunks[#chunks + 1] = current
	end
	return chunks
end

-- ------------------------------------------------------------------ protocol
-- Text read from script files can carry control characters (CR from CRLF files, tabs, even NUL bytes). They break
-- the client's JSON parser, and a NUL cuts the extended opcode string short so the rest of the packet is misread.
local function clean(value)
	if type(value) == "string" then
		return (value:gsub("%c", " "):gsub("  +", " "))
	elseif type(value) == "table" then
		local out = {}
		for k, v in pairs(value) do
			out[k] = clean(v)
		end
		return out
	end
	return value
end
Book.clean = clean

-- 32-bit Adler checksum of a string (Lua 5.3 and LuaJIT, no bit library): the list signature the client caches
function Book.checksum(text)
	local a, b = 1, 0
	local n = #text
	for i = 1, n, 4096 do
		local bytes = {text:byte(i, math.min(n, i + 4095))}
		for j = 1, #bytes do
			a = (a + bytes[j]) % 65521
			b = (b + a) % 65521
		end
	end
	return string.format("%d-%04x%04x", n, b, a)
end

-- the packed list, the same for every viewer: a spell's mana cost is one fixed number at every level (owner 2026-10-21;
-- the display scale never touches mana, server/README.md "Fixed spell costs"); the cache starts over when Book.spells
-- is parsed again (`/spells reload`)
local packCache = {}

-- the list for a player reading `lang` (English: the parsed list as it is). Another language: the descriptions
-- (generated ones from their parts, the Chaos spells' own texts as keys) and the scaling text; the signature differs
-- with the texts, so a client that changes language fetches the list again
local function localized(list, base, lang)
	for i, spell in ipairs(list) do
		local orig = base[i]
		local src = orig and Book.descSource[orig]
		if src then
			spell.description = clean(Book.describe(orig, src.info, src.conjureName, lang))
		elseif type(orig and orig.description) == "string" then
			spell.description = clean(ChaosI18n.translate(lang, orig.description))
		end
		if type(orig and orig.scaling) == "string" then
			spell.scaling = ChaosI18n.text(lang, orig.scaling)
		end
	end
	return list
end

local function packedFor(player)
	local base = Book.get()
	local lang = player and Chaos.lang and Chaos.lang(player) or "en"
	if not (ChaosI18n and ChaosI18n.text) then
		lang = "en"
	end
	local cacheKey = lang == "en" and "all" or lang
	local hit = packCache[cacheKey]
	if hit and hit.source == base then
		return hit
	end
	local list = clean(base)
	if lang ~= "en" then
		list = localized(list, base, lang)
	end
	local chunks = Book.chunk(list, Book.chunkBytes, json.encode)
	local parts = {}
	for i, chunk in ipairs(chunks) do
		parts[i] = json.encode(chunk)
	end
	hit = {source = base, total = #list, chunks = chunks, sig = Book.checksum(table.concat(parts, "\n"))}
	packCache[cacheKey] = hit
	return hit
end

-- names of the spells that need learning which this player has learned
local function learnedNames(player, list)
	local out = {}
	for _, spell in ipairs(list) do
		if spell.needLearn and spell.name then
			local ok, has = pcall(function()
				return player:hasLearnedSpell(spell.name)
			end)
			if ok and has then
				out[#out + 1] = spell.name
			end
		end
	end
	return out
end

local lastOpen = {}
Book.clients = Book.clients or {} -- player id -> true: that client has the Spellbook window (it sent opcode 219)

-- `have`: the signature of the list the client already holds. When it is still the current one only the open header
-- (vocation, level, learned) and done go out, without the throttle; otherwise the whole list, at most once every
-- Book.openCooldown seconds. Book.sendList is the client's background fetch after login; Book.sendTo is the player
-- opening the window (the new-player tutorial hooks only that one).
function Book.sendList(player, have, quiet)
	local pid = player:getId()
	local packed = packedFor(player)
	local unchanged = type(have) == "string" and have == packed.sig
	if not unchanged then
		local now = os.time()
		if lastOpen[pid] and now - lastOpen[pid] < Book.openCooldown then
			return false
		end
		lastOpen[pid] = now
	end

	local chunks = packed.chunks
	local vocation = player:getVocation()
	Chaos.send(player, OPCODE, "open", {
		vocation = vocation and vocation:getId() or 0,
		level = player:getLevel(),
		magicLevel = player:getMagicLevel(),
		total = packed.total,
		chunks = unchanged and 0 or #chunks,
		sig = packed.sig,
		unchanged = unchanged or nil,
		learned = learnedNames(player, Book.spells or {}),
		vocationNames = Book.vocationList or {}
	})
	-- quiet (Book.refresh, a class change): the client updates the window but never opens it (O774)
	local refresh = quiet and true or nil
	if unchanged then
		Chaos.send(player, OPCODE, "done", {total = packed.total, sig = packed.sig, refresh = refresh})
		return true
	end
	-- one chunk per server tick: sent together they end up in a single ~80 KB packet, which the client misreads
	for i, chunk in ipairs(chunks) do
		addEvent(function()
			local p = Player(pid)
			if p then
				Chaos.send(p, OPCODE, "spells", {index = i, spells = chunk})
			end
		end, i * Book.chunkDelay)
	end
	addEvent(function()
		local p = Player(pid)
		if p then
			Chaos.send(p, OPCODE, "done", {total = packed.total, sig = packed.sig, refresh = refresh})
		end
	end, (#chunks + 1) * Book.chunkDelay)
	return true
end

function Book.sendTo(player, have)
	return Book.sendList(player, have)
end

-- A class change (class_spells.lua): the Spellbook window of that client learns the new vocation, level and learned
-- spells at once. The list itself does not depend on the character (the client filters it), so the client keeps its
-- cached list (header only, no throttle). Nothing is sent to a client that never opened the Spellbook.
-- O774: the answer carries refresh = true, so the client updates a shown window and never opens a closed one (seen in a
-- client: the Spellbook popped open after an ascension; docs/CLASSES.md: a class change refreshes the Spellbook).
function Book.refresh(player)
	if not player or not Book.clients[player:getId()] then
		return false
	end
	local packed = packedFor(player)
	return Book.sendList(player, packed and packed.sig, true)
end

-- The stock spellbook text, for a client without the Spellbook window: "Spells for Level n" and "words - name : mana".
function Book.spellText(player)
	local spells = {}
	local ok, list = pcall(function()
		return player:getInstantSpells()
	end)
	for _, spell in ipairs(ok and type(list) == "table" and list or {}) do
		if (spell.level or 0) ~= 0 then
			local mana = (spell.manapercent or 0) > 0 and (spell.manapercent .. "%") or tostring(spell.mana or 0)
			local words = (spell.params or 0) > 0 and (spell.words .. " para") or spell.words
			spells[#spells + 1] = {level = spell.level, words = words, name = spell.name, mana = mana}
		end
	end
	table.sort(spells, function(a, b)
		if a.level ~= b.level then
			return a.level < b.level
		end
		return (a.name or "") < (b.name or "")
	end)
	local text, prev = {}, nil
	for _, spell in ipairs(spells) do
		if spell.level ~= prev then
			text[#text + 1] = (prev and "\n" or "") .. (Chaos.t and Chaos.t(player, "Spells for Level %d", spell.level) or ("Spells for Level " .. spell.level)) .. "\n"
			prev = spell.level
		end
		text[#text + 1] = spell.words .. " - " .. spell.name .. " : " .. spell.mana .. "\n"
	end
	return table.concat(text)
end

-- Using a spellbook item (the stock spellbook script, hooked by tools/patch_base_spellbook.py, and the Chaos spellbooks
-- below): a client with the Spellbook window gets `show` and opens it (it then asks with `open`); returns false for a
-- client that never spoke opcode 219, which keeps the stock text window.
function Book.openWindow(player)
	if not player or not Book.clients[player:getId()] then
		return false
	end
	Chaos.send(player, OPCODE, "show", {})
	return true
end

-- the spellbooks of the Chaos item sets (gear sets of pair 28, themed sets of pair 24); the stock ids are the stock
-- script's (a second registration of an id is refused by the engine)
Book.STOCK_ITEM_IDS = {2175, 6120, 8900, 8901, 8902, 8903, 8904, 8918, 16112, 18401, 22422, 22423, 22424, 23771}

function Book.chaosItemIds()
	local stock, ids, seen = {}, {}, {}
	for _, id in ipairs(Book.STOCK_ITEM_IDS) do
		stock[id] = true
	end
	for _, path in ipairs({"data/lib/chaos_gear_sets_items.lua", "data/lib/chaos_theme_items.lua"}) do
		local ok, data = pcall(dofile, path)
		for _, piece in ipairs(ok and type(data) == "table" and type(data.pieces) == "table" and data.pieces or {}) do
			local id = tonumber(piece.id)
			if piece.kind == "spellbook" and id and not stock[id] and not seen[id] then
				seen[id] = true
				ids[#ids + 1] = id
			end
		end
	end
	table.sort(ids)
	return ids
end

-- parse at startup when the spell library (AREA_* tables) is already loaded; otherwise on first use
if rawget(_G, "AREA_CIRCLE3X3") and not Book.spells then
	Book.load()
end

local LoginEvent = CreatureEvent("ChaosSpellbookLogin")

function LoginEvent.onLogin(player)
	player:registerEvent("ChaosSpellbookExtended")
	return true
end

local LogoutEvent = CreatureEvent("ChaosSpellbookLogout")

function LogoutEvent.onLogout(player)
	lastOpen[player:getId()] = nil
	Book.clients[player:getId()] = nil
	return true
end

local ExtendedEvent = CreatureEvent("ChaosSpellbookExtended")

function ExtendedEvent.onExtendedOpcode(player, opcode, buffer)
	if opcode ~= OPCODE then
		return
	end
	Book.clients[player:getId()] = true
	local msg = Chaos.decode(buffer)
	if msg and msg.action == "open" then
		local data = type(msg.data) == "table" and msg.data or {}
		local have = type(data.have) == "string" and data.have:sub(1, 64) or nil
		if data.prefetch == true then
			Book.sendList(player, have) -- the background fetch after login: not the player opening the window
		else
			Book.sendTo(player, have)
		end
	end
end

local chaosBooks = Book.chaosItemIds()
if #chaosBooks > 0 and Action then
	local bookAction = Action()
	function bookAction.onUse(player, item, fromPosition, target, toPosition, isHotkey)
		if not Book.openWindow(player) then
			player:showTextDialog(item:getId(), Book.spellText(player))
		end
		return true
	end
	bookAction:id((table.unpack or unpack)(chaosBooks))
	bookAction:register()
end

LoginEvent:type("login")
LoginEvent:register()
LogoutEvent:type("logout")
LogoutEvent:register()
ExtendedEvent:type("extendedopcode")
ExtendedEvent:register()

local function onSpellsCommand(player, words, param)
	if param and param:lower():find("reload") and player:getGroup():getAccess() then
		local list = Book.load()
		player:sendTextMessage(MESSAGE_STATUS_CONSOLE_BLUE, string.format("Spellbook: %d spells parsed.", #list))
		return false
	end
	if not Book.sendTo(player) then
		player:sendCancelMessage(Chaos.t(player, "The spellbook is already opening."))
	end
	return false
end

-- staff only (players open the window from the menu)
local talk = TalkAction("/spells")
function talk.onSay(player, words, param)
	if not player:getGroup():getAccess() then
		return false -- players open it from the menu
	end
	return onSpellsCommand(player, words, param)
end
talk:separator(" ")
talk:register()
