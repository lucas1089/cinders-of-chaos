-- A text message over the engine's string limit split into messages that fit (O821; server/README.md "Long text
-- messages split"). NetworkMessage::addString refuses a string over 8192 bytes; with src-patch 0013 the whole 0xb4
-- message is dropped ("network message too big, not sent: opcode 0xb4, 2 bytes written before it overflowed"), so the
-- player saw nothing. The rule: a text of at most `max` bytes passes as it is; a longer one is cut at the last line
-- break, else the last space, within `max` bytes, else at `max` bytes backed off to the start of a UTF-8 character.
-- The break stays at the end of its piece, so the pieces joined are the text again (a tester bot joins a long helper
-- answer that way: tester_core.helper_join). Pure; Lua 5.1 / LuaJIT and Lua 5.3 compatible.

ChaosTextSplitCore = ChaosTextSplitCore or {}
local K = ChaosTextSplitCore

K.limit = 8192 -- NetworkMessage::addString
K.max = 8000 -- a piece: below the limit, room to spare

local function isContinuation(b)
	return b and b >= 128 and b < 192
end

-- the byte position where the first piece of `text` (more than `max` bytes) ends: a line break or a space ends it
local function cut(text, max)
	local head = text:sub(1, max)
	local nl = head:match(".*()\n")
	if nl and nl > 1 then
		return nl
	end
	local sp = head:match(".*() ")
	if sp and sp > 1 then
		return sp
	end
	local e = max
	while e > 1 and isContinuation(text:byte(e + 1)) do
		e = e - 1
	end
	return e
end

-- {pieces} of `text`, each at most `max` bytes (K.max by default); a short text is one piece, unchanged
function K.split(text, max)
	text = tostring(text or "")
	max = math.max(16, math.min(tonumber(max) or K.max, K.limit))
	if #text <= max then
		return {text}
	end
	local out = {}
	while #text > max do
		local e = cut(text, max)
		out[#out + 1] = text:sub(1, e)
		text = text:sub(e + 1)
	end
	if text ~= "" then
		out[#out + 1] = text
	end
	return out
end

return K
