-- Long text messages split, the engine side (O821; server/README.md "Long text messages split"; rule textsplit_core.lua).
-- Player.sendTextMessage is wrapped once: a text over ChaosTextSplitCore.max bytes goes out as several messages of the
-- same type (the position and the damage numbers of a combat message ride on the first one only), and the server log
-- names the caller once a source, so the long message can be shortened where it is made. Every other call passes as it
-- was. The walking run of 2026-11-30 lost one such message to a tester ("network message too big, not sent: opcode
-- 0xb4"). Lua 5.1 / LuaJIT and Lua 5.3 compatible.

if not ChaosTextSplitCore then
	dofile("data/scripts/chaos/textsplit_core.lua")
end

ChaosTextSplit = ChaosTextSplit or {}
local X = ChaosTextSplit
local K = ChaosTextSplitCore

X.orig = X.orig or {}
X.logged = X.logged or {}

-- the script line that sent the message: level 1 is caller, 2 X.send, 3 the wrapper, 4 its caller
local function caller()
	local i = debug and debug.getinfo and debug.getinfo(4, "Sl")
	return i and (tostring(i.short_src) .. ":" .. tostring(i.currentline)) or "?"
end

function X.send(orig, self, mode, text, ...)
	if type(text) ~= "string" or #text <= K.max then
		return orig(self, mode, text, ...)
	end
	local parts = K.split(text)
	local where = caller()
	if not X.logged[where] then
		X.logged[where] = true
		local okN, name = pcall(function() return self:getName() end)
		print(string.format("[chaos textsplit] a text message of %d bytes to %s split in %d (from %s)", #text,
			okN and tostring(name) or "?", #parts, where))
	end
	local result = orig(self, mode, parts[1], ...)
	for i = 2, #parts do
		orig(self, mode, parts[i])
	end
	return result
end

if Player and not X.orig.send then
	X.orig.send = Player.sendTextMessage
	Player.sendTextMessage = function(self, mode, text, ...)
		local r = X.send(X.orig.send, self, mode, text, ...) -- not a tail call: caller() counts this frame
		return r
	end
end
