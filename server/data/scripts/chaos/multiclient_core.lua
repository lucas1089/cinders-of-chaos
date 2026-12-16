-- multiclient_core.lua: the pure parts of multiclient.lua (tests/multiclient_test.lua). No engine calls.
--   K.ipString(ip)                     the engine's IP number (Player:getIp(), first octet in the lowest byte) as a.b.c.d
--   K.ipNumber(text)                   a.b.c.d as the engine's IP number, or nil (tests and the database only)
--   K.ipId(ip, salt)                   a salted 24-bit hash as 6 hex digits: tells one connection from another
--   K.maskIp(ip, salt)                 "a.b.x.x#hhhhhh": the first two octets and that hash, for console counts
--   K.loginLimit(allowUntil, now, mc)  how many characters the IP may have online
--   K.throttle(state, key, now, secs)  true at most once per key and secs; else counts the dropped line in state
--   K.prune(state, now, secs)          forgets the throttle entries that have nothing left to report
--   K.parse(param, mc)                 the /ipallow arguments: {cmd = "grant"|"list"|"revoke", who, hours, reason} or nil, why
-- Lua 5.1 / LuaJIT / 5.3 compatible.

ChaosMultiClientCore = ChaosMultiClientCore or {}
local K = ChaosMultiClientCore
local floor = math.floor

function K.ipString(ip)
	ip = tonumber(ip)
	if not ip or ip <= 0 or ip ~= floor(ip) or ip >= 4294967296 then
		return nil
	end
	return string.format("%d.%d.%d.%d", ip % 256, floor(ip / 256) % 256, floor(ip / 65536) % 256, floor(ip / 16777216) % 256)
end

function K.ipNumber(text)
	if type(text) ~= "string" then
		return nil
	end
	local a, b, c, d = text:match("^%s*(%d+)%.(%d+)%.(%d+)%.(%d+)%s*$")
	a, b, c, d = tonumber(a), tonumber(b), tonumber(c), tonumber(d)
	if not a or a > 255 or b > 255 or c > 255 or d > 255 then
		return nil
	end
	local n = a + b * 256 + c * 65536 + d * 16777216
	return n > 0 and n or nil
end

-- Not a secret store: with the salt kept on the server, the hash tells one address of the same /16 from another
-- across restarts, so refusals can be counted per connection without printing the address.
function K.ipId(ip, salt)
	local text = K.ipString(ip)
	if not text then
		return nil
	end
	local h = 5381
	local s = tostring(salt or "") .. "|" .. text
	for i = 1, #s do
		h = (h * 33 + s:byte(i)) % 4294967296
	end
	return string.format("%06x", h % 16777216)
end

function K.maskIp(ip, salt)
	local id = K.ipId(ip, salt)
	if not id then
		return "none"
	end
	local a, b = K.ipString(ip):match("^(%d+)%.(%d+)")
	return string.format("%s.%s.x.x#%s", a, b, id)
end

function K.loginLimit(allowUntil, now, mc)
	if (tonumber(allowUntil) or 0) > (tonumber(now) or 0) then
		return mc.allowMaxPerIp
	end
	return mc.maxPerIp
end

-- state[key] = {at, dropped}. A line that passes reports how many were dropped since the last one.
function K.throttle(state, key, now, secs)
	local s = state[key]
	if s and now - s.at < secs then
		s.dropped = s.dropped + 1
		return false, 0
	end
	local dropped = s and s.dropped or 0
	state[key] = {at = now, dropped = 0}
	return true, dropped
end

-- an entry that dropped lines waits for the next line of its key to report them, an hour at most
function K.prune(state, now, secs)
	for key, s in pairs(state) do
		if now - s.at >= 3600 or (now - s.at >= secs and s.dropped == 0) then
			state[key] = nil
		end
	end
end

-- Staff name a character, never an address: the IP stays out of the chat. revoke also takes the #id the list shows.
-- A grant needs a reason: it is what the next staff member reads in the list.
function K.parse(param, mc)
	param = tostring(param or ""):gsub("^%s+", ""):gsub("%s+$", "")
	local word, rest = param:match("^(%S+)%s*(.*)$")
	word = word and word:lower()
	if word == "list" and rest == "" then
		return {cmd = "list"}
	end
	if word == "revoke" then
		if rest == "" then return nil, "usage" end
		return {cmd = "revoke", who = rest}
	end
	local who, hours, reason = param:match("^([^,]+),%s*([^,]+)%s*,?%s*(.*)$")
	if not who then
		return nil, "usage"
	end
	who = who:gsub("%s+$", "")
	hours = tonumber(hours)
	if not hours or hours ~= floor(hours) or hours < 1 or hours > mc.allowMaxHours then
		return nil, "hours"
	end
	reason = reason:gsub("%s+$", "")
	if reason == "" then
		return nil, "reason"
	end
	return {cmd = "grant", who = who, hours = hours, reason = reason:sub(1, 120)}
end

return K
