-- multiclient_core.lua: the pure parts of multiclient.lua (tests/multiclient_test.lua). No engine calls.
--   K.ipString(ip)                     the engine's IP number (Player:getIp(), first octet in the lowest byte) as a.b.c.d
--   K.ipNumber(text)                   a.b.c.d as the engine's IP number, or nil (tests only)
--   K.sha1(text)                       SHA-1 as 40 lowercase hex digits (the engine has none for Lua)
--   K.ipKey(ip, salt)                  SHA-1 of salt .. "|" .. a.b.c.d: the key an allowance is kept under, never the IP
--   K.keyId(key)                       its first 6 hex digits: the #id of /ipallow list and of the console mask
--   K.maskIp(ip, salt[, key])          "a.b.x.x#hhhhhh": the first two octets and that id, for console counts
--   K.loginLimit(allowUntil, now, mc)  how many characters the IP may have online
--   K.throttle(state, key, now, secs)  true at most once per key and secs; else counts the dropped line in state
--   K.prune(state, now, secs)          forgets the throttle entries that have nothing left to report
--   K.parse(param, mc)                 the /ipallow arguments: {cmd = "grant"|"list"|"revoke", who, hours, reason} or nil, why
-- Lua 5.1 / LuaJIT / 5.3 compatible.

ChaosMultiClientCore = ChaosMultiClientCore or {}
local K = ChaosMultiClientCore
local floor = math.floor
local W32 = 4294967296

function K.ipString(ip)
	ip = tonumber(ip)
	if not ip or ip <= 0 or ip ~= floor(ip) or ip >= W32 then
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

-- 32-bit operations: LuaJIT's bit library, else bit32, else the Lua 5.3 operators (loaded from text: LuaJIT cannot parse them)
local ops
local function bitOps()
	if ops then
		return ops
	end
	local B = rawget(_G, "bit")
	if B and B.rol then
		ops = {
			band = function(a, b) return B.band(a, b) % W32 end,
			bor = function(a, b) return B.bor(a, b) % W32 end,
			bxor = function(a, b) return B.bxor(a, b) % W32 end,
			bnot = function(a) return B.bnot(a) % W32 end,
			rol = function(a, n) return B.rol(a, n) % W32 end,
		}
		return ops
	end
	local B32 = rawget(_G, "bit32")
	if B32 then
		ops = {band = B32.band, bor = B32.bor, bxor = B32.bxor, bnot = B32.bnot, rol = B32.lrotate}
		return ops
	end
	ops = load([[return {
		band = function(a, b) return a & b end,
		bor = function(a, b) return a | b end,
		bxor = function(a, b) return a ~ b end,
		bnot = function(a) return ~a & 0xffffffff end,
		rol = function(a, n) return ((a << n) | (a >> (32 - n))) & 0xffffffff end,
	}]])()
	return ops
end

function K.sha1(text)
	local O = bitOps()
	local band, bor, bxor, bnot, rol = O.band, O.bor, O.bxor, O.bnot, O.rol
	local len = #text
	local bits = len * 8
	local tail = {}
	for i = 7, 0, -1 do
		tail[#tail + 1] = string.char(floor(bits / 256 ^ i) % 256)
	end
	local msg = text .. "\128" .. string.rep("\0", (55 - len) % 64) .. table.concat(tail)
	local h0, h1, h2, h3, h4 = 0x67452301, 0xEFCDAB89, 0x98BADCFE, 0x10325476, 0xC3D2E1F0
	local w = {}
	for block = 1, #msg, 64 do
		for t = 0, 15 do
			local a, b, c, d = msg:byte(block + t * 4, block + t * 4 + 3)
			w[t] = a * 16777216 + b * 65536 + c * 256 + d
		end
		for t = 16, 79 do
			w[t] = rol(bxor(bxor(w[t - 3], w[t - 8]), bxor(w[t - 14], w[t - 16])), 1)
		end
		local a, b, c, d, e = h0, h1, h2, h3, h4
		for t = 0, 79 do
			local f, k
			if t < 20 then
				f, k = bor(band(b, c), band(bnot(b), d)), 0x5A827999
			elseif t < 40 then
				f, k = bxor(bxor(b, c), d), 0x6ED9EBA1
			elseif t < 60 then
				f, k = bor(bor(band(b, c), band(b, d)), band(c, d)), 0x8F1BBCDC
			else
				f, k = bxor(bxor(b, c), d), 0xCA62C1D6
			end
			local temp = (rol(a, 5) + f + e + k + w[t]) % W32
			e, d, c, b, a = d, c, rol(b, 30), a, temp
		end
		h0, h1, h2, h3, h4 = (h0 + a) % W32, (h1 + b) % W32, (h2 + c) % W32, (h3 + d) % W32, (h4 + e) % W32
	end
	return string.format("%08x%08x%08x%08x%08x", h0, h1, h2, h3, h4)
end

-- Pseudonymous, not anonymous: with the salt, the 2^32 addresses can be hashed again and matched. The salt lives only in
-- the server's environment (CHAOS_MC_SALT), never in the database or its backups.
function K.ipKey(ip, salt)
	local text = K.ipString(ip)
	if not text then
		return nil
	end
	return K.sha1(tostring(salt or "") .. "|" .. text)
end

function K.keyId(key)
	return key and key:sub(1, 6) or nil
end

function K.maskIp(ip, salt, key)
	local text = K.ipString(ip)
	key = key or K.ipKey(ip, salt)
	if not text or not key then
		return "none"
	end
	local a, b = text:match("^(%d+)%.(%d+)")
	return string.format("%s.%s.x.x#%s", a, b, K.keyId(key))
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
