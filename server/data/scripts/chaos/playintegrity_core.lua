-- Play Integrity, pure logic (no engine API; tests/playintegrity_test.lua). The engine glue is playintegrity.lua, the
-- numbers playintegrity_config.lua.
--
-- Flow per login of an Android release client (O828):
--   1. the module hello of game_chaosguard (opcode ChaosOpcodes.clientGuardHello, action "hello") says
--      data.platform = "android" and data.release = true: P.shouldAsk
--   2. the server sends {action = "integrity", data = {nonce = ...}} on the same opcode (P.start)
--   3. the client asks Google Play for a token (client base patch 0229, PlayIntegrity.java) and answers
--      {action = "integrity", data = {state = "ok", token = ...}} or {state = "unavailable" | "error", ...} (P.token)
--   4. the server writes the token to a file and the verifier (server/deploy/play_integrity_verify.py) writes the
--      decoded verdict next to it (P.judge reads it); no verifier = "unverified"
--   5. P.decide: "allow", or in mode "enforce" "refuse" (the client shows the message, the server logs the player out)
ChaosPlayIntegrity = ChaosPlayIntegrity or {}
local P = ChaosPlayIntegrity

P.watch = P.watch or {} -- player id -> {nonce, due, state, file}

P.NONCE_CHARS = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"
P.MAX_TOKEN = 6000 -- a token is a JWE of about 1-2 KB; one extended opcode carries up to 8192 bytes

function P.shouldAsk(msg, cfg)
	if not cfg.enabled or type(msg) ~= "table" or msg.action ~= "hello" or type(msg.data) ~= "table" then
		return false
	end
	if msg.data.platform ~= "android" then
		return false
	end
	return msg.data.release == true or not cfg.onlyRelease
end

-- a URL-safe base64 nonce of 43 characters (Google: 16-500) from 32 random bytes; bytes = a string of at least 32
function P.nonce(bytes)
	if type(bytes) ~= "string" or #bytes < 32 then
		return nil
	end
	local out = {}
	for i = 1, 43 do
		local b = bytes:byte((i - 1) % #bytes + 1)
		local idx = (b + i * 7) % 64 + 1
		out[i] = P.NONCE_CHARS:sub(idx, idx)
	end
	return table.concat(out)
end

function P.start(pid, now, nonce, cfg)
	P.watch[pid] = { nonce = nonce, due = now + cfg.tokenTimeout, state = "asked" }
	return { nonce = nonce }
end

local function validToken(t)
	return type(t) == "string" and #t >= 20 and #t <= P.MAX_TOKEN and t:find("^[%w%-_%.=]+$") ~= nil
end

-- the client's answer. Returns the next step: "verify" (a token to check), "unavailable", "error", or nil (ignored:
-- not asked, answered already, malformed)
function P.token(pid, msg, now)
	local w = P.watch[pid]
	if not w or w.state ~= "asked" or type(msg) ~= "table" or msg.action ~= "integrity" or type(msg.data) ~= "table" then
		return nil
	end
	local state = msg.data.state
	if state == "ok" and validToken(msg.data.token) then
		w.state = "verifying"
		w.token = msg.data.token
		w.due = now
		return "verify"
	elseif state == "unavailable" then
		w.state = "done"
		return "unavailable"
	end
	w.state = "done"
	return "error"
end

-- the token file the verifier reads (JSON text): never the player's name, account or IP
function P.tokenFile(w, cfg)
	return { token = w.token, nonce = w.nonce, package = cfg.packageName }
end

local function has(list, word)
	if type(list) ~= "table" then
		return false
	end
	for _, v in ipairs(list) do
		if v == word then
			return true
		end
	end
	return false
end

-- verdict: the verifier's file, decoded: {tokenPayloadExternal = {...}} or {error = "..."}; nil = none in time
-- returns ok (true / false / nil = unverified) and a short reason
function P.judge(verdict, nonce, nowMs, cfg)
	if verdict == nil then
		return nil, "unverified (no verdict)"
	end
	if type(verdict) ~= "table" then
		return nil, "unverified (bad verdict file)"
	end
	if verdict.error then
		return nil, "unverified (" .. tostring(verdict.error):sub(1, 60) .. ")"
	end
	local p = verdict.tokenPayloadExternal
	if type(p) ~= "table" then
		return nil, "unverified (no payload)"
	end
	local req = type(p.requestDetails) == "table" and p.requestDetails or {}
	if req.nonce ~= nonce then
		return false, "nonce mismatch"
	end
	if req.requestPackageName ~= cfg.packageName then
		return false, "another package"
	end
	local ts = tonumber(req.timestampMillis)
	if not ts or math.abs(nowMs - ts) > cfg.maxAgeSeconds * 1000 then
		return false, "stale token"
	end
	local app = type(p.appIntegrity) == "table" and p.appIntegrity or {}
	if cfg.requireApp and app.appRecognitionVerdict ~= "PLAY_RECOGNIZED" then
		return false, "app " .. tostring(app.appRecognitionVerdict or "unknown")
	end
	if app.packageName and app.packageName ~= cfg.packageName then
		return false, "another package"
	end
	local dev = type(p.deviceIntegrity) == "table" and p.deviceIntegrity or {}
	if cfg.requireDevice and not has(dev.deviceRecognitionVerdict, "MEETS_DEVICE_INTEGRITY") then
		return false, "device integrity"
	end
	local acc = type(p.accountDetails) == "table" and p.accountDetails or {}
	if cfg.requireLicensed and acc.appLicensingVerdict ~= "LICENSED" then
		return false, "not licensed"
	end
	return true, "ok"
end

-- outcome: "verified" (ok true), "failed" (ok false), "unverified", "unavailable", "error", "timeout"
-- returns "allow" or "refuse"
function P.decide(outcome, cfg)
	if cfg.mode ~= "enforce" then
		return "allow"
	end
	if outcome == "failed" then
		return "refuse"
	end
	if outcome == "unavailable" and cfg.refuseUnavailable then
		return "refuse"
	end
	-- an unverified token, an error or a timeout is Google's or our side, not the player's: let in, logged
	return "allow"
end

-- the reason when the client did not answer the nonce in time (once), else nil
function P.expire(pid, now)
	local w = P.watch[pid]
	if not w or w.state ~= "asked" or now < w.due then
		return nil
	end
	w.state = "done"
	return "timeout"
end

function P.finish(pid)
	local w = P.watch[pid]
	if w then
		w.state = "done"
		w.token = nil
	end
end

function P.logout(pid)
	P.watch[pid] = nil
end
