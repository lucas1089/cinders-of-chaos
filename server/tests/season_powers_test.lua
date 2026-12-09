-- Run from the server/ folder: luajit tests/season_powers_test.lua (and lua5.3; CI runs both). No engine.
-- The seasonal powers (O873 item 10, season_powers_core.lua): the shipped config (on since 2026-12-09, whole, season 1 has
-- its powers),
-- the rules with the system switched on in a copy, and the engine glue on a mocked season system.
local checks, failures = 0, 0
local function check(cond, label)
	checks = checks + 1
	if not cond then
		failures = failures + 1
		print("FAIL " .. label)
	end
end
local function eq(a, b, label) check(a == b, label .. ": " .. tostring(a) .. " ~= " .. tostring(b)) end
local function near(a, b, label) check(math.abs(a - b) < 1e-9, label .. ": " .. tostring(a) .. " ~= " .. tostring(b)) end

dofile("data/scripts/chaos/season_powers_core.lua")
local P, cfg = ChaosSeasonPowersCore, ChaosSeasonPowersConfig

-- ------------------------------------------------------------------------------------------------ the shipped config
eq(cfg.enabled, true, "the powers are on (owner 2026-12-09: season 1 list approved)")
eq(#P.check(cfg), 0, "config problems: " .. table.concat(P.check(cfg), "; "))
check(#(cfg.seasons[1] or {}) >= 1, "season 1 has powers")
for _, p in ipairs(cfg.seasons[1]) do
	check(p.text:find(tostring(p.bonus) .. "%%") ~= nil, p.key .. ": the English text says its bonus")
	check(p.text_pt:find(tostring(p.bonus) .. "%%") ~= nil, p.key .. ": the pt-BR text says its bonus")
end
eq(#P.powers(1, cfg), 3, "season 1: three powers")
near(P.factor(1, "energy", nil, true, cfg), 1.06, "season 1: Stormcall on an energy spell")
local off = {}
for k, v in pairs(cfg) do off[k] = v end
off.enabled = false
eq(#P.powers(1, off), 0, "off: no power")
eq(P.factor(1, "energy", nil, true, off), 1, "off: factor 1")

-- ------------------------------------------------------------------------------------------------ on (a copy)
local on = {cap = 10, classCap = 8, maxPowers = 3, enabled = true, seasons = {
	[2] = {
		{key = "a", kind = "element", target = "energy", bonus = 6, name = "A", name_pt = "A pt", text = "t", text_pt = "t pt"},
		{key = "b", kind = "spells", spells = {61, 106}, bonus = 10, name = "B", name_pt = "B pt", text = "t", text_pt = "t pt"},
		{key = "c", kind = "element", target = "fire", bonus = 25, name = "C", name_pt = "C pt", text = "t", text_pt = "t pt"},
	},
}}
eq(#P.powers(2, on), 3, "on: season 2 has 3 powers")
eq(#P.powers(0, on), 0, "a standard character has none")
eq(#P.powers(9, on), 0, "a season without powers has none")
near(P.factor(2, "energy", 1, true, on), 1.06, "an energy hit +6%")
near(P.factor(2, "ice", 61, true, on), 1.10, "a listed spell +10%")
near(P.factor(2, "energy", 106, true, on), 1.06 * 1.10, "element and spell multiply")
near(P.factor(2, "fire", 1, true, on), 1.10, "a bonus over cap is clamped")
eq(P.factor(2, "energy", 1, false, on), 1, "a heal gets nothing")
eq(P.factor(0, "energy", 1, true, on), 1, "a standard character gets nothing")
eq(P.factor(2, nil, nil, true, on), 1, "no element and no spell: nothing")
local list = P.list(2, true, on)
eq(list[1].name, "A pt", "pt-BR list name")
eq(P.list(2, false, on)[2].name, "B", "English list name")
check(#P.check(on) >= 1, "check finds the bonus over cap")
local bad = {cap = 10, maxPowers = 1, seasons = {[1] = {
	{key = "x", kind = "element", target = "wind", bonus = 0},
	{key = "x", kind = "spells", spells = {}, bonus = 5, name = "n", name_pt = "n", text = "t", text_pt = "t"},
	{key = "y", kind = "aura", bonus = 5},
}}}
check(#P.check(bad) >= 6, "check finds every problem: " .. #P.check(bad))

-- ------------------------------------------------------------------------------------------------ engine glue (mocked)
COMBAT_HEALING, COMBAT_ENERGYDAMAGE, COMBAT_FIREDAMAGE = 128, 4, 8
local realm = 2
ChaosSeason = {realmOf = function() return realm end}
dofile("data/scripts/chaos/season_powers.lua")
local M = ChaosSeasonPowers
P.cfg = on
local player = {}
near(M.hitFactor(player, 1, COMBAT_ENERGYDAMAGE), 1.06, "glue: energy hit of a season character")
eq(M.hitFactor(player, 1, COMBAT_HEALING), 1, "glue: a heal")
eq(M.hitFactor(player, 1, COMBAT_ENERGYDAMAGE, true), 1, "glue: a hit on a player gets no power (PvE only)")
near(M.hitFactor(player, 1, COMBAT_ENERGYDAMAGE, false), 1.06, "glue: a hit on a monster does")
realm = 0
eq(M.hitFactor(player, 1, COMBAT_ENERGYDAMAGE), 1, "glue: a standard character")
ChaosSeason = {realmOf = function() error("db down") end}
eq(M.seasonOf(player), 0, "glue: a failing season lookup is no season")
P.cfg = off
realm = 2
ChaosSeason = {realmOf = function() return realm end}
eq(M.hitFactor(player, 1, COMBAT_ENERGYDAMAGE), 1, "glue: off config gives nothing")
P.cfg = cfg
realm = 1
near(M.hitFactor(player, 1, COMBAT_ENERGYDAMAGE), 1.06, "glue: shipped config is on (season 1)")
realm = 2

-- ------------------------------------------------------------------------------------------------ the Season window list
-- the rows: target, its name in the language, the bonus that applies (clamped to cap)
local rows = P.list(2, false, on)
eq(rows[1].target, "energy", "row target element")
eq(rows[1].targetName, "energy", "row target name English")
eq(rows[1].bonus, 6, "row bonus")
eq(rows[2].target, "spells", "row target of a spells power")
eq(rows[2].targetName, "chosen spells", "spells target name English")
eq(rows[3].bonus, 10, "row bonus clamped to cap")
local rowsPt = P.list(2, true, on)
eq(rowsPt[1].targetName, "energia", "row target name pt-BR")
eq(rowsPt[2].targetName, "magias escolhidas", "spells target name pt-BR")
eq(rowsPt[1].text, "t pt", "row text pt-BR")
eq(#P.list(1, true, cfg), 3, "shipped config: three rows of season 1")
eq(#P.list(1, true, off), 0, "off: no rows")
-- the glue: nil while off, nil for no season or a season without powers, the language of the player
P.cfg = off
eq(M.windowRows(player, 1), nil, "window: off config sends nothing")
P.cfg = on
local lang = "pt-BR"
Chaos = {lang = function() return lang end}
local w = M.windowRows(player, 2)
eq(w and #w, 3, "window: three rows when on")
eq(w and w[1].name, "A pt", "window: pt-BR player gets pt-BR")
lang = "en"
eq(M.windowRows(player, 2)[1].name, "A", "window: English player gets English")
eq(M.windowRows(player, 9), nil, "window: a season without powers sends nothing")
eq(M.windowRows(player, 0), nil, "window: no season sends nothing")
eq(M.windowRows(player, nil), nil, "window: nil season sends nothing")
Chaos = nil
eq(M.windowRows(player, 2)[1].name, "A", "window: no language system falls back to English")
P.cfg = cfg

print(string.format("season_powers_test: %d checks, %d failures", checks, failures))
os.exit(failures == 0 and 0 or 1)
