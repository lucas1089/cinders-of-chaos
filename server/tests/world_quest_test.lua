-- Run from the server/ folder: luajit tests/world_quest_test.lua (and lua5.3; CI runs both)
-- The quest chests of a generated world (O860, server/tools/world_gen.py; tools/areaplan/world/lua/world_quest.lua,
-- written to <out>/scripts/chaos_world/<world>_quests.lua with its QUESTS table filled): the reward once per character
-- (its storage of block 7103200-7103209), refused when too heavy, the texts in English and pt-BR, one Action per
-- action id of block 47100-47109.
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

local PATH = "tools/areaplan/world/lua/world_quest.lua"
local f = assert(io.open(PATH, "r"))
local src = f:read("*a")
f:close()
check(src:find("local QUESTS = {} -- @QUESTS@", 1, true) ~= nil, "the template has the placeholder world_gen.py fills")

-- a filled copy, as world_gen.py writes it
local filled = src:gsub("local QUESTS = {} %-%- @QUESTS@", function()
	return "local QUESTS = {[47100] = {name = \"The Rootbound Cache\", storage = 7103200, gold = 1500, experience = 5000, "
		.. "items = {{id = 7618, count = 10}, {id = 2120, count = 1}}, message = {en = \"Yours now.\", pt = \"Agora é seu.\"}}, "
		.. "[47101] = {name = \"The Fallen Reliquary\", storage = 7103201, gold = 0, experience = 0, items = {}, message = {}}}"
end, 1)

-- the engine
local actions = {}
local CONST = 0
setmetatable(_G, {__index = function(tbl, k)
	if type(k) == "string" and k:match("^[A-Z_0-9]+$") then
		CONST = CONST + 1
		rawset(tbl, k, CONST)
		return CONST
	end
end})
Action = function()
	local a = {}
	function a:aid(id) self.id = id end
	function a:register() actions[self.id] = self end
	return a
end
ItemType = function(id)
	return {getWeight = function(_, n) return (id == 2120 and 1800 or 180) * (n or 1) end}
end
local function mkPlayer(cap, pt)
	local p = {storage = {[7101830] = pt and 1 or -1}, items = {}, gold = 0, exp = 0, msgs = {}}
	function p:getStorageValue(k) return self.storage[k] or -1 end
	function p:setStorageValue(k, v) self.storage[k] = v end
	function p:getFreeCapacity() return cap end
	function p:addItem(id, n) self.items[#self.items + 1] = {id, n} end
	function p:addMoney(n) self.gold = self.gold + n end
	function p:addExperience(n, send) self.exp = self.exp + n; self.sent = send end
	function p:sendTextMessage(_t, m) self.msgs[#self.msgs + 1] = m end
	return p
end

local loadstring_ = loadstring or load
assert(loadstring_(filled, "=quests"))()
local Q = ChaosWorldQuest
eq(Q.ACTION_BLOCK[1], 47100, "the action id block")
eq(Q.STORAGE_BLOCK[2], 7103209, "the storage block")
check(actions[47100] and actions[47101], "one Action per quest row")

local p = mkPlayer(100000, true)
actions[47100].onUse(p)
eq(p.storage[7103200], 1, "the storage is set")
check(#p.items == 2 and p.items[1][1] == 7618 and p.items[1][2] == 10, "the items given")
check(p.gold == 1500 and p.exp == 5000 and p.sent == true, "the gold and the experience")
eq(p.msgs[1], "Agora é seu.", "the message in pt-BR")
actions[47100].onUse(p)
check(#p.items == 2 and p.gold == 1500, "a second use gives nothing")
eq(p.msgs[2], "O baú está vazio.", "and says the chest is empty")

local light = mkPlayer(100, false)
actions[47100].onUse(light)
check(#light.items == 0 and light.storage[7103200] == nil, "too heavy: nothing given, nothing marked")
eq(light.msgs[1], "The reward is too heavy for you.", "and says so")

local q2 = mkPlayer(100, false)
actions[47101].onUse(q2)
eq(q2.msgs[1], "You found a reward.", "a row without a message: the plain text")
eq(q2.storage[7103201], 1, "each continent its own storage")
actions[47100].onUse(q2)
check(q2.storage[7103200] == nil, "one quest's storage does not open another")

print(string.format("world_quest_test: %d checks, %d failures", checks, failures))
os.exit(failures == 0 and 0 or 1)
