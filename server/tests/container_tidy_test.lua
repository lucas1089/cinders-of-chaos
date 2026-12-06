-- Run from the server/ folder: luajit tests/container_tidy_test.lua (and lua5.3; CI runs both)
-- Container tidy (O889; container_tidy_core.lua, container_tidy.lua): the peek is read only. It names the empty bags of
-- one of the player's open containers by absolute slot; a bad container id, another opcode or a container the player
-- has not open give nothing; no item is moved, added or removed by the server.
local failures, checks = 0, 0
local function check(cond, label)
	checks = checks + 1
	if not cond then
		failures = failures + 1
		io.write("FAIL " .. label .. "\n")
	end
end
local function eq(a, b, label)
	check(a == b, tostring(label) .. " (" .. tostring(a) .. " ~= " .. tostring(b) .. ")")
end

dofile("data/scripts/chaos/container_tidy_core.lua")
local K = ChaosContainerTidyCore
eq(K.parsePeek({cid = 3}), 3, "a container id"); eq(K.parsePeek({cid = 16}), nil, "above 15")
eq(K.parsePeek({cid = -1}), nil, "negative"); eq(K.parsePeek({cid = 1.5}), nil, "not whole"); eq(K.parsePeek(nil), nil, "no data")
eq(table.concat(K.emptyIndexes({{index = 4, container = true, size = 0}, {index = 1, container = true, size = 0},
	{index = 2, container = true, size = 3}, {index = 3, container = false, size = 0}}), ","), "1,4", "empty bags only, in order")

local keep = K.keepers({{index = 5, container = true, size = 2, cap = 20, onlyBags = true}, {index = 2, container = true, size = 1, cap = 8, onlyBags = true},
	{index = 3, container = true, size = 0, cap = 8, onlyBags = false}, {index = 4, container = true, size = 3, cap = 8, onlyBags = false}})
eq(#keep, 2, "two keepers"); eq(keep[1][1], 2, "in order"); eq(keep[1][2], 7, "free slots"); eq(keep[2][2], 18, "free slots of the second")

-- engine glue on a mocked player
local registry, sent = {}, {}
CreatureEvent = function(name)
	local e = {name = name}
	function e:type() end
	function e:register() registry[name] = self end
	return e
end
ChaosOpcodes = {containerTidy = 162}
Chaos = {
	send = function(p, op, action, data) sent[#sent + 1] = {op = op, action = action, data = data} end,
	decode = function(b) local cid = tonumber(b) return cid and {action = "peek", data = {cid = cid}} or nil end
}
local function item(isC, inside, kids)
	local it = {kids = kids or {}}
	function it:isContainer() return isC end
	function it:getSize() return inside end
	function it:getCapacity() return 8 end
	function it:getItem(i) return self.kids[i + 1] end
	function it:moveTo() error("the server must not move items") end
	function it:remove() error("the server must not remove items") end
	return it
end
local bag = {items = {item(false), item(true, 0), item(true, 2, {item(false), item(true, 0)}), item(true, 0), item(true, 2, {item(true, 0), item(true, 0)})}}
function bag:getSize() return #self.items end
function bag:getItem(i) return self.items[i + 1] end
local p = {events = {}}
function p:registerEvent(n) self.events[n] = true end
function p:getContainerById(cid) return cid == 2 and bag or nil end
dofile("data/scripts/chaos/container_tidy.lua")
registry.ChaosContainerTidyLogin.onLogin(p)
check(p.events.ChaosContainerTidyExtended, "event registered")
registry.ChaosContainerTidyExtended.onExtendedOpcode(p, 162, "2")
eq(#sent, 1, "one answer"); eq(sent[1].action, "bags", "bags"); eq(sent[1].data.cid, 2, "cid")
eq(table.concat(sent[1].data.e, ","), "1,3", "absolute slots of the empty bags")
eq(#sent[1].data.k, 1, "one bag holds only empty bags"); eq(sent[1].data.k[1][1], 4, "its slot"); eq(sent[1].data.k[1][2], 6, "its free slots")
registry.ChaosContainerTidyExtended.onExtendedOpcode(p, 162, "5")
eq(#sent, 1, "a container that is not open: nothing")
registry.ChaosContainerTidyExtended.onExtendedOpcode(p, 162, "x")
registry.ChaosContainerTidyExtended.onExtendedOpcode(p, 161, "2")
eq(#sent, 1, "bad data and another opcode: nothing")

print(string.format("container_tidy_test: %d checks, %d failures", checks, failures))
if failures > 0 then
	os.exit(1)
end
