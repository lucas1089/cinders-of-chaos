-- Run from the server/ folder: luajit tests/tales_tracker_test.lua (CI runs luajit and lua5.3)
-- The side quests in the quest tracker (O1251, owner 2026-12-28): the rows (tales_tracker_core.lua) and the engine file
-- (tales_tracker.lua) on a mocked engine, and the quest monsters of the tales (tales_core.lua questMobs).
local n = 0
setmetatable(_G, {__index = function(t, k)
	if type(k) == "string" and k:match("^[A-Z_0-9]+$") then n = n + 1; rawset(t, k, n); return n end
end})
local function eq(a, b, m) if a ~= b then error((m or "") .. ": " .. tostring(a) .. " ~= " .. tostring(b), 2) end end
local function check(c, m) if not c then error(m, 2) end end

dofile("data/scripts/chaos/chaos_constants.lua")
dofile("data/scripts/chaos/i18n_core.lua")
dofile("data/scripts/chaos/tales_core.lua")
dofile("data/scripts/chaos/tales_tracker_core.lua")
local K, M = ChaosTalesTrackerCore, ChaosTalesCore

local function none() return 0 end
local function at(states) return function(t) return states[t.key] or 0 end end
local function find(kind)
	for _, t in ipairs(M.tales()) do
		for i, s in ipairs(t.steps) do if s.kind == kind then return t, i, s end end
	end
end

-- one row per tale in progress, with the count of a kill step
local kt, ki, ks = find("kill")
check(kt, "the config has a kill step")
local rows = K.rows(at({[kt.key] = ki}), function() return 3 end, 1, "en")
eq(#rows, 1, "one tale in progress"); eq(rows[1].key, kt.key); eq(rows[1].target, ks.count or 1)
eq(rows[1].progress, math.min(3, rows[1].target), "the kills counted"); eq(rows[1].state, "open")
check(rows[1].hint:find(M.t(kt.name, "en"), 1, true) and rows[1].hint:find(M.t(ks.text, "en"), 1, true), "the hint has the tale and the whole step")
eq(K.rows(at({[kt.key] = ki}), function() return 99999 end, 1, "en")[1].progress, rows[1].target, "the count is capped")
eq(K.short("Slay 40 undead (Ghoul, Skeleton)"), "Slay 40 undead", "the monster list goes to the hint")
eq(K.short("(all)"), "(all)", "never an empty line")

-- a visit step shows its place
local vt, vi, vs = find("visit")
if vt and type(vs.pos) == "table" then
	local w = K.rows(at({[vt.key] = vi}), none, 1, "en")[1].where
	check(w and w.k == "pos" and w.pos.x == vs.pos.x, "a visit step can be shown on the map")
end

-- every tale, every step, both languages: a line, a target, no format left in it
for _, t in ipairs(M.tales()) do
	for i in ipairs(t.steps) do
		for _, lang in ipairs({"en", "pt-BR"}) do
			local r = K.rows(at({[t.key] = i}), none, 1, lang)[1]
			check(r and r.title ~= "" and r.target >= 1, t.key .. " step " .. i)
			check(not r.hint:find("%%[sd]"), t.key .. " step " .. i .. ": " .. r.hint)
		end
	end
end
check(K.rows(at({[kt.key] = ki}), none, 1, "pt-BR")[1].hint ~= K.rows(at({[kt.key] = ki}), none, 1, "en")[1].hint, "pt-BR text")

-- nothing taken: the next chapter of the story once the level allows it; finished tales leave
rows = K.rows(none, none, 5000, "en")
eq(#rows, 1, "the story's next chapter is offered"); eq(rows[1].key, M.storyOffer(none, 5000).key)
eq(#K.rows(none, none, 0, "en"), 0, "below its level: no section")
local done = function() return M.cfg().done end
eq(#K.rows(done, none, 5000, "en"), 0, "every tale told: no section")
eq(#K.rows(function() return 1 end, none, 5000, "en"), math.min(K.MAX, #M.tales()), "a full list is capped")
M.cfg().enabled = false
eq(#K.rows(at({[kt.key] = ki}), none, 5000, "en"), 0, "switched off")
eq(#M.questMobs(at({[kt.key] = ki})), 0, "switched off: no quest monsters")
M.cfg().enabled = true

-- the quest monsters: the names of the open kill step, the elite's own name
local mobs = M.questMobs(at({[kt.key] = ki}))
eq(table.concat(mobs, ","), table.concat(ks.monsters, ","), "the monsters of the kill step")
for _, name in ipairs(mobs) do check(M.matches(ks, name, name), name .. " counts for the step") end
eq(#M.questMobs(none), 0, "no tale, no quest monster")
local et, ei, es = find("elite")
if et then eq(M.questMobs(at({[et.key] = ei}))[1], es.name, "the elite by its own name") end

-- the engine file
local events, globals, sent = {}, {}, {}
function CreatureEvent(name) local o = {}; function o:type() end; function o:register() events[name] = o end; return o end
function GlobalEvent(name) local o = {}; function o:interval() end; function o:register() globals[name] = o end; return o end
Chaos.send = function(_, op, action, data) sent[#sent + 1] = {op = op, action = action, data = data} end
Chaos.lang = function() return "en" end
local p = {store = {}, level = 0}
function p:getId() return 1 end
function p:getLevel() return self.level end
function p:getStorageValue(k) return self.store[k] or -1 end
function p:registerEvent() end
Game = {getPlayers = function() return {p} end}
dofile("data/scripts/chaos/tales_tracker.lua")
local A, sweep = ChaosTalesTracker, globals.ChaosTalesTrackerThink
events.ChaosTalesTrackerLogin.onLogin(p)
sweep.onThink(3000)
eq(#sent, 0, "nothing to show: nothing sent")
p.store[M.stateKey(kt)] = ki
sweep.onThink(3000)
eq(#sent, 1, "a tale was taken"); eq(sent[1].op, 178, "goals opcode"); eq(sent[1].action, "tales"); eq(#sent[1].data.rows, 1)
sweep.onThink(3000)
eq(#sent, 1, "unchanged: not sent again")
p.store[M.countKey(kt)] = 1
sweep.onThink(3000)
eq(#sent, 2, "a kill is sent"); eq(sent[2].data.rows[1].progress, 1)
A.sent[1] = nil -- what goals.lua does when the client asks for the tracker
sweep.onThink(3000)
eq(#sent, 3, "sent again on request")
p.store[M.stateKey(kt)] = 0
sweep.onThink(3000)
eq(#sent, 4, "gone: the section is hidden"); eq(#sent[4].data.rows, 0)
sweep.onThink(3000)
eq(#sent, 4, "hidden stays quiet")
local gsrc = io.open("data/scripts/chaos/goals.lua"):read("*a")
check(gsrc:find("ChaosTalesTracker.sent[player:getId()] = nil", 1, true), "goals.lua resets on tracker")
events.ChaosTalesTrackerLogout.onLogout(p)
eq(A.sent[1], nil, "logout clears")
print("tales_tracker_test ok")
