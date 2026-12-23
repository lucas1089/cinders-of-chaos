-- Run from the server/ folder: luajit tests/place_names_test.lua (or lua5.3; CI runs both)
-- Campaign place names in English (O1064; server/README.md "Campaign place names in English (O1064)"): every row of
-- data/lib/chaos_place_names.lua through the lookup (ChaosI18n.placeName / placeText / placeFields) and the helpers on Chaos
-- (t, tx, broadcast, placeNames): an English reader gets the English name, alone and inside a longer text; a pt-BR reader
-- gets exactly the text of before. tostring() of a deferred text keeps the names of the world. The files that send a name
-- outside Chaos.t pass it through Chaos.placeNames. That every place has a row: tools/gen_place_names_test.py.

local checks, failures = 0, 0
local function check(cond, label)
	checks = checks + 1
	if not cond then
		failures = failures + 1
		print("FAIL " .. label)
	end
end
local function eq(a, b, label)
	check(a == b, label .. " (" .. tostring(a) .. " ~= " .. tostring(b) .. ")")
end

local online, sent = {}, {}
local function newPlayer(id)
	local p = {id = id, storage = {}}
	function p:getId() return self.id end
	function p:getStorageValue(k) return self.storage[k] or -1 end
	function p:setStorageValue(k, v) self.storage[k] = v end
	function p:sendTextMessage(_, text) sent[self.id] = text end
	online[#online + 1] = p
	return p
end
Game = {getPlayers = function() return online end}

dofile("data/scripts/chaos/chaos_constants.lua")
eq(Chaos.placeNames({}, "Campos de Varn"), "Campos de Varn", "before i18n_core.lua: the name as it came")
dofile("data/scripts/chaos/i18n_core.lua")
local I = ChaosI18n
local names = dofile("data/lib/chaos_place_names.lua")

local en, pt = newPlayer(1), newPlayer(2)
Chaos.setLang(en, "en")
Chaos.setLang(pt, "pt-BR")

-- ---------------------------------------------------------------- every row
local n = 0
for name, english in pairs(names) do
	n = n + 1
	eq(I.placeName("en", name), english, "en, alone")
	eq(I.placeText("en", name), english, "en, as a text")
	eq(Chaos.t(en, "%s", name), english, "en, an argument")
	eq(Chaos.t(en, name), english, "en, a text of its own")
	eq(Chaos.tx(en, name), english, "en, a core's text")
	eq(I.placeText("en", english), english, "en, twice is once")
	for _, frame in ipairs({"%s (15-35)", "Troll (%s)", "near %s", "%s: 3 of 5", "a; %s; b", "%s."}) do
		local text = (frame:gsub("%%s", function() return name end))
		local shown = (frame:gsub("%%s", function() return english end))
		eq(I.placeText("en", text), shown, "en, inside a text")
		eq(Chaos.placeNames(en, text), shown, "en, Chaos.placeNames")
		eq(I.placeText("en", shown), shown, "en, inside a text, twice")
		-- pt-BR: the text of before
		eq(I.placeText("pt-BR", text), text, "pt-BR, inside a text")
		eq(Chaos.placeNames(pt, text), text, "pt-BR, Chaos.placeNames")
		eq(Chaos.t(pt, text), text, "pt-BR, a text of its own")
		eq(Chaos.tx(pt, text), text, "pt-BR, a core's text")
		eq(I.resolve(I.msg(text), "pt-BR"), text, "pt-BR, a deferred text")
	end
	eq(I.placeName("pt-BR", name), name, "pt-BR, alone")
	eq(Chaos.t(pt, "%s", name), name, "pt-BR, an argument")
	eq(Chaos.t(pt, name), name, "pt-BR, a text of its own")
	eq(tostring(I.msg("%s", name)), name, "tostring keeps the world's name")
	eq(tostring(I.msg(name)), name, "tostring keeps the world's name, a text of its own")
	-- a house keeps its name: the broker and the house list know it by that one
	eq(I.placeText("en", name .. ", House 3"), name .. ", House 3", "a house")
end
check(n >= 42, "the table has the campaign's places (" .. n .. ")")

-- ---------------------------------------------------------------- parts, edges, other values
eq(I.placeText("en", "Catedral de Ostenvale, Subúrbios de Ostenvale, Ostenvale"),
	"Ostenvale Cathedral, Ostenvale Suburbs, Ostenvale", "the longest name first")
eq(I.placeText("en", "Ato II, Ato I, Ato III"), "Act II, Act I, Act III", "a name that starts another")
for _, text in ipairs({"XAto I", "Ato IX", "Rios de Lavas", "éAto I"}) do
	eq(I.placeText("en", text), text, "a piece of a longer word stays")
end
eq(I.placeText("en", "campos de varn"), "campos de varn", "another spelling stays")
eq(I.placeText("en", ""), "", "an empty text")
eq(I.placeText("en", nil), nil, "nil")
eq(I.placeText("en", 7), 7, "a number")
eq(Chaos.t(en, "%d of %s", 3, "Troll"), "3 of Troll", "other arguments as before")

-- ---------------------------------------------------------------- payloads
local data = {n = "Campos de Varn", other = "Campos de Varn", lo = 15, rows = {{n = "O Mirante", a = "Ato I"}, {n = "Troll"}}}
eq(Chaos.placeNames(pt, data, {n = true, a = true}), data, "pt-BR: the very same table")
local out = Chaos.placeNames(en, data, {n = true, a = true})
eq(out.n, "Varn's Fields", "en: a named field")
eq(out.other, "Campos de Varn", "en: another field stays")
eq(out.lo, 15, "en: numbers stay")
eq(out.rows[1].n .. "|" .. out.rows[1].a .. "|" .. out.rows[2].n, "The Overlook|Act I|Troll", "en: the rows")
eq(data.n .. "|" .. data.rows[1].n, "Campos de Varn|O Mirante", "en: the given table is not changed")

-- ---------------------------------------------------------------- one line for everybody
local m = I.msg("%s, champions: %s.", "Ato I", I.msg("Troll (Campos de Varn), Rat (O Mirante)"))
eq(Chaos.t(en, m), "Act I, champions: Troll (Varn's Fields), Rat (The Overlook).", "a deferred text, en")
eq(Chaos.t(pt, m), "Ato I, champions: Troll (Campos de Varn), Rat (O Mirante).", "a deferred text, pt-BR")
local kept = tostring(m) -- an event keeps its line as a string and shows it to both later
eq(I.translate("pt-BR", kept), Chaos.t(pt, m), "a kept line, pt-BR")
eq(I.translate("en", kept), Chaos.t(en, m), "a kept line, en")
Chaos.broadcast(1, "%s falls!", "Campos de Varn")
eq(sent[1], "Varn's Fields falls!", "a broadcast, en")
eq(sent[2], "Campos de Varn falls!", "a broadcast, pt-BR")

-- ---------------------------------------------------------------- the files that send a name outside Chaos.t
for file, count in pairs({campaign = 4, poi = 4, invasion = 2, events_schedule = 1, map_marks = 1, professions = 1, bossspawns = 1,
		bestiary = 1, monster_inspect = 1, itemfinder = 1, loadouts = 1, minievents = 1, wandering_paths = 1, buffbar = 1, tales = 1}) do
	local fh = assert(io.open("data/scripts/chaos/" .. file .. ".lua"))
	local text = fh:read("*a")
	fh:close()
	local _, found = text:gsub("Chaos%.placeNames%(", "")
	eq(found, count, file .. ".lua: its fields go through Chaos.placeNames")
end

print(string.format("place_names_test: %d checks, %d failures", checks, failures))
if failures > 0 then
	os.exit(1)
end
