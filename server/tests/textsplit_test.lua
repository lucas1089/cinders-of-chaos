-- Run from the server/ folder: luajit tests/textsplit_test.lua (and lua5.3; mock engine API, CI runs it)
-- Long text messages split (O821, data/scripts/chaos/textsplit_core.lua, textsplit.lua): the walking run of 2026-11-30
-- logged "network message too big, not sent: opcode 0xb4, 2 bytes written before it overflowed, to player Tester Ady":
-- a text message over the engine's 8192-byte string limit was dropped whole. The rule (at a line break, a space, else
-- a UTF-8 boundary; every piece at most 8000 bytes; joined they are the text again), then the wrapper on a mocked Player: a short message
-- passes untouched with its extra arguments, a long one goes out in pieces of the same type, the log names the caller once.
local checks, failures = 0, 0
local function check(v, m)
	checks = checks + 1
	if not v then
		failures = failures + 1
		print("FAIL " .. tostring(m))
	end
end
local function eq(a, b, m) check(a == b, tostring(m) .. ": " .. tostring(a) .. " ~= " .. tostring(b)) end

local K = dofile("data/scripts/chaos/textsplit_core.lua")

-- ---------------------------------------------------------------- the rule
eq(#K.split("hello"), 1, "a short text is one piece")
eq(K.split("hello")[1], "hello", "unchanged")
eq(K.split(nil)[1], "", "nil is an empty text")
eq(#K.split(string.rep("a", K.max)), 1, "exactly the max: one piece")

local lines = {}
for i = 1, 400 do
	lines[#lines + 1] = string.format("line %03d: %s", i, string.rep("x", 40))
end
local text = table.concat(lines, "\n")
check(#text > K.limit, "the sample is over the engine limit: " .. #text)
local parts = K.split(text)
check(#parts >= 3, "several pieces: " .. #parts)
local ok = true
for _, p in ipairs(parts) do
	ok = ok and #p <= K.max and #p > 0
end
check(ok, "every piece within the max and not empty")
eq(table.concat(parts), text, "cut after line breaks: joined again, nothing lost")
check(parts[1]:sub(-1) == "\n", "the break stays at the end of its piece")
check(parts[2]:sub(1, 5) == "line ", "a piece starts at a line")

local words = string.rep("word ", 3000)
local wp = K.split(words)
eq(table.concat(wp), words, "no line break: cut after spaces, nothing lost")

local blob = string.rep("z", 20000)
local bp = K.split(blob)
eq(table.concat(bp), blob, "no break at all: hard cuts, nothing lost")
eq(#bp[1], K.max, "a hard cut at the max")

-- UTF-8: "ção" bytes never cut in the middle
local utf = string.rep("ç", 9000) -- 2 bytes each, no space
local up = K.split(utf)
local whole = true
for _, p in ipairs(up) do
	local first = p:byte(1)
	whole = whole and not (first >= 128 and first < 192) and #p % 2 == 0
end
check(whole, "a UTF-8 character is never cut")
eq(table.concat(up), utf, "UTF-8: nothing lost")
eq(#K.split(blob, 100000)[1], K.limit, "a max above the engine limit is held at the limit")

-- ---------------------------------------------------------------- the wrapper on a mocked engine
local sent = {}
Player = {}
function Player.sendTextMessage(self, mode, text, ...)
	sent[#sent + 1] = {mode = mode, text = text, n = select("#", ...), a = (...)}
	return true
end
local raw = Player.sendTextMessage
local printed = {}
local realPrint = print
print = function(s) printed[#printed + 1] = s end
dofile("data/scripts/chaos/textsplit.lua")
check(Player.sendTextMessage ~= raw, "the method is wrapped")
local wrapped = Player.sendTextMessage
dofile("data/scripts/chaos/textsplit.lua")
check(Player.sendTextMessage == wrapped, "a /reload wraps it once")

local me = {getName = function() return "Tester Ady" end}
eq(Player.sendTextMessage(me, 22, "short", "pos", 5), true, "a short message: the engine's result")
eq(#sent, 1, "one message")
eq(sent[1].text, "short", "unchanged")
eq(sent[1].n, 2, "its extra arguments pass")

sent = {}
local function longSender()
	local r = Player.sendTextMessage(me, 22, text, "pos")
	return r
end
eq(longSender(), true, "a long message: the first piece's result")
print = realPrint
eq(#sent, #parts, "one message a piece")
local same = true
for i, s in ipairs(sent) do
	same = same and s.mode == 22 and s.text == parts[i]
end
check(same, "the pieces in order, the same type")
eq(sent[1].a, "pos", "the extra arguments ride on the first piece")
eq(sent[2].n, 0, "not on the next ones")
eq(#printed, 1, "one log line")
check(printed[1] and printed[1]:find("Tester Ady", 1, true) and printed[1]:find("textsplit_test.lua", 1, true),
	"the log names the player and the calling line: " .. tostring(printed[1]))
print = function(s) printed[#printed + 1] = s end
longSender()
print = realPrint
eq(#printed, 1, "the same caller is logged once")

print(string.format("textsplit_test: %d checks, %d failures", checks, failures))
os.exit(failures == 0 and 0 or 1)
