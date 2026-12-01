-- Run from the server/ folder: luajit tests/playintegrity_test.lua (and lua5.3; CI runs both)
-- Play Integrity for the Android client (O828): the core rules (who is asked, the nonce, the token, the verdict, the
-- decision), then playintegrity.lua on a mocked engine (hello -> nonce, token -> file and verifier, verdict -> log or
-- logout, the switch off, the client guard's hello still due).
dofile("data/scripts/chaos/chaos_constants.lua")
dofile("data/scripts/chaos/playintegrity_config.lua")
dofile("data/scripts/chaos/playintegrity_core.lua")
local P = ChaosPlayIntegrity

local checks = 0
local function eq(a, b, m)
	checks = checks + 1
	if a ~= b then
		error((m or "") .. ": " .. tostring(a) .. " ~= " .. tostring(b), 2)
	end
end

local function copy(t)
	local o = {}
	for k, v in pairs(t) do
		o[k] = v
	end
	return o
end

-- ---------------------------------------------------------------- the defaults: off, log, no verifier
eq(Chaos.playIntegrity.enabled, false, "off by default")
eq(Chaos.playIntegrity.mode, "log", "log mode by default")
eq(Chaos.playIntegrity.verifier, "", "no verifier by default")

local cfg = copy(Chaos.playIntegrity)
cfg.enabled = true

-- ---------------------------------------------------------------- who is asked
local function hello(platform, release)
	return { action = "hello", data = { build = 9, modules = 80, platform = platform, release = release } }
end
eq(P.shouldAsk(hello("android", true), cfg), true, "android release")
eq(P.shouldAsk(hello("android", false), cfg), false, "android dev build")
eq(P.shouldAsk(hello("windows", true), cfg), false, "windows")
eq(P.shouldAsk(hello(nil, nil), cfg), false, "an older client")
eq(P.shouldAsk({ action = "integrity", data = {} }, cfg), false, "not a hello")
eq(P.shouldAsk(nil, cfg), false, "nil")
local all = copy(cfg)
all.onlyRelease = false
eq(P.shouldAsk(hello("android", false), all), true, "onlyRelease false asks every android client")
eq(P.shouldAsk(hello("android", true), Chaos.playIntegrity), false, "the switch off asks nobody")

-- ---------------------------------------------------------------- the nonce
local bytes = string.rep("\1\200\33\77", 8)
local n = P.nonce(bytes)
eq(#n, 43, "43 characters")
eq(n:find("^[%w%-_]+$") ~= nil, true, "URL-safe base64 characters")
eq(P.nonce(bytes), n, "deterministic from its bytes")
eq(P.nonce(string.rep("\2", 32)) ~= n, true, "other bytes, other nonce")
eq(P.nonce("short"), nil, "too few bytes")

-- ---------------------------------------------------------------- the token
local TOKEN = string.rep("eyJhbGciOi", 30) .. ".abc_-="
eq(P.start(1, 100, n, cfg).nonce, n, "start sends the nonce")
eq(P.token(1, { action = "integrity", data = { state = "ok", token = TOKEN } }, 101), "verify", "a token")
eq(P.token(1, { action = "integrity", data = { state = "ok", token = TOKEN } }, 102), nil, "a second token is ignored")
eq(P.tokenFile(P.watch[1], cfg).nonce, n, "the file has the nonce")
eq(P.tokenFile(P.watch[1], cfg).token, TOKEN, "the file has the token")
eq(P.tokenFile(P.watch[1], cfg).name, nil, "no name in the file")
P.start(2, 100, n, cfg)
eq(P.token(2, { action = "integrity", data = { state = "unavailable" } }, 101), "unavailable", "no library in the APK")
P.start(3, 100, n, cfg)
eq(P.token(3, { action = "integrity", data = { state = "ok", token = "bad token with spaces and enough" } }, 101), "error", "bad token")
P.start(4, 100, n, cfg)
eq(P.token(4, { action = "integrity", data = { state = "ok", token = string.rep("a", P.MAX_TOKEN + 1) } }, 101), "error", "too long")
eq(P.token(99, { action = "integrity", data = { state = "ok", token = TOKEN } }, 101), nil, "not asked")
P.start(5, 100, n, cfg)
eq(P.expire(5, 100 + cfg.tokenTimeout - 1), nil, "not due")
eq(P.expire(5, 100 + cfg.tokenTimeout), "timeout", "due")
eq(P.expire(5, 200), nil, "once")
P.logout(5)
eq(P.watch[5], nil, "logout")

-- ---------------------------------------------------------------- the verdict
local NOW = 1700000000000
local function payload(over)
	local p = {
		requestDetails = { requestPackageName = cfg.packageName, nonce = n, timestampMillis = tostring(NOW - 2000) },
		appIntegrity = { appRecognitionVerdict = "PLAY_RECOGNIZED", packageName = cfg.packageName },
		deviceIntegrity = { deviceRecognitionVerdict = { "MEETS_DEVICE_INTEGRITY" } },
		accountDetails = { appLicensingVerdict = "UNEVALUATED" },
	}
	for k, v in pairs(over or {}) do
		p[k] = v
	end
	return { tokenPayloadExternal = p }
end
local ok, why = P.judge(payload(), n, NOW, cfg)
eq(ok, true, "good device")
eq(why, "ok", "good reason")
ok, why = P.judge(payload({ deviceIntegrity = { deviceRecognitionVerdict = { "MEETS_BASIC_INTEGRITY" } } }), n, NOW, cfg)
eq(ok, false, "basic only: a rooted or uncertified device")
eq(why, "device integrity", "device reason")
eq((P.judge(payload({ deviceIntegrity = {} }), n, NOW, cfg)), false, "no device verdict")
ok, why = P.judge(payload({ appIntegrity = { appRecognitionVerdict = "UNRECOGNIZED_VERSION" } }), n, NOW, cfg)
eq(ok, false, "a rebuilt APK")
eq(why, "app UNRECOGNIZED_VERSION", "app reason")
eq((P.judge(payload(), "another-nonce", NOW, cfg)), false, "replayed token")
eq(select(2, P.judge(payload(), n, NOW + cfg.maxAgeSeconds * 1000 + 3000, cfg)), "stale token", "stale")
eq(select(2, P.judge(payload({ requestDetails = { requestPackageName = "x.y", nonce = n, timestampMillis = NOW } }), n, NOW, cfg)),
	"another package", "another package")
local lic = copy(cfg)
lic.requireLicensed = true
eq(select(2, P.judge(payload(), n, NOW, lic)), "not licensed", "licensing when asked for")
eq((P.judge(payload({ accountDetails = { appLicensingVerdict = "LICENSED" } }), n, NOW, lic)), true, "licensed")
local loose = copy(cfg)
loose.requireDevice = false
eq((P.judge(payload({ deviceIntegrity = {} }), n, NOW, loose)), true, "device not required")
eq((P.judge(nil, n, NOW, cfg)), nil, "no verdict: unverified")
eq((P.judge({ error = "no credentials" }, n, NOW, cfg)), nil, "verifier error: unverified")
eq(select(2, P.judge({ error = "no credentials" }, n, NOW, cfg)), "unverified (no credentials)", "error reason")
eq((P.judge("bad", n, NOW, cfg)), nil, "bad file: unverified")

-- ---------------------------------------------------------------- the decision
for _, o in ipairs({ "verified", "failed", "unverified", "unavailable", "error", "timeout" }) do
	eq(P.decide(o, cfg), "allow", "log mode lets " .. o .. " in")
end
local enf = copy(cfg)
enf.mode = "enforce"
eq(P.decide("failed", enf), "refuse", "enforce: a failing device")
eq(P.decide("verified", enf), "allow", "enforce: a good device")
for _, o in ipairs({ "unverified", "error", "timeout", "unavailable" }) do
	eq(P.decide(o, enf), "allow", "enforce lets " .. o .. " in (not the player's fault)")
end
enf.refuseUnavailable = true
eq(P.decide("unavailable", enf), "refuse", "refuseUnavailable")

-- ---------------------------------------------------------------- playintegrity.lua on a mocked engine
P.watch = {}
local events, timers, sent, executed, removed, printed = {}, {}, {}, {}, {}, {}
local files = {}
CreatureEvent = function(name)
	local e = { name = name }
	function e:type(t) self.t = t end
	function e:register() events[self.name] = self end
	return e
end
addEvent = function(fn, ms, ...)
	timers[#timers + 1] = { fn = fn, ms = ms, args = { ... } }
end
local players = {}
Player = function(id) return players[id] end
local function newPlayer(id)
	local p = { id = id, registered = {} }
	function p:getId() return self.id end
	function p:getName() return "Tester " .. self.id end
	function p:registerEvent(n) self.registered[n] = true end
	function p:sendExtendedOpcode(op, buf) sent[#sent + 1] = { id = self.id, op = op, msg = json.decode(buf) } end
	function p:remove() removed[self.id] = true end
	players[id] = p
	return p
end
local realOpen, realRemove, realExecute, realPrint = io.open, os.remove, os.execute, print
io.open = function(path, mode)
	if path == "/dev/urandom" then
		return { read = function() return string.rep("\9", 32) end, close = function() end }
	end
	if path:find("^data/") then
		if mode and mode:find("[wa]") then
			local buf = (mode:find("a") and files[path]) or ""
			return { write = function(_, s) buf = buf .. s end, close = function() files[path] = buf end }
		end
		if files[path] == nil then
			return nil
		end
		local text = files[path]
		return { read = function() return text end, close = function() end }
	end
	return realOpen(path, mode)
end
os.remove = function(path) files[path] = nil end
os.execute = function(cmd) executed[#executed + 1] = cmd return true end
print = function(s) printed[#printed + 1] = s end

-- the engine's JSON library is not here: encode hands out a key, decode gives the table back (round trip by identity)
local store, serial = {}, 0
json = {
	encode = function(t)
		serial = serial + 1
		local k = "#json" .. serial
		store[k] = t
		return k
	end,
	decode = function(s)
		if store[s] == nil then
			error("not JSON")
		end
		return store[s]
	end,
}
local ok2, err = pcall(function()
	dofile("data/scripts/chaos/playintegrity.lua")
	local cfgL = Chaos.playIntegrity -- the table the glue reads: switched on here, as the owner would in the config file
	cfgL.enabled = true
	cfgL.mode = "enforce"
	cfgL.verifier = "python3 -I /srv/chaos/server/deploy/play_integrity_verify.py one"
	local OP = ChaosOpcodes.clientGuardHello
	local p = newPlayer(7)
	events.ChaosPlayIntegrityLogin.onLogin(p)
	eq(p.registered.ChaosPlayIntegrity, true, "registered at login while on")
	local h = events.ChaosPlayIntegrity.onExtendedOpcode
	h(p, OP, json.encode(hello("windows", true)))
	eq(#sent, 0, "a windows client is not asked")
	h(p, OP, json.encode(hello("android", true)))
	eq(#sent, 1, "nonce sent")
	eq(sent[1].msg.action, "integrity", "on the guard opcode, action integrity")
	local nonce = sent[1].msg.data.nonce
	eq(#nonce, 43, "the nonce")
	h(p, OP, json.encode(hello("android", true)))
	eq(#sent, 1, "one nonce per login")
	h(p, OP, json.encode({ action = "integrity", data = { state = "ok", token = TOKEN } }))
	local path
	for k in pairs(files) do
		if k:find("^data/chaos_playintegrity/7%-") then path = k end
	end
	eq(path ~= nil, true, "token file written")
	local tf = json.decode(files[path])
	eq(tf.token, TOKEN, "the token file has the token")
	eq(tf.nonce, nonce, "and the nonce")
	eq(tf.name, nil, "no name in the token file")
	eq(executed[#executed]:find(cfgL.verifier .. " '" .. path .. "'", 1, true) ~= nil, true, "verifier run on the file")
	eq(executed[#executed]:sub(-1), "&", "in the background")
	-- the verifier answers: a rooted device
	local bad = payload({ deviceIntegrity = { deviceRecognitionVerdict = { "MEETS_BASIC_INTEGRITY" } } })
	bad.tokenPayloadExternal.requestDetails.nonce = nonce
	bad.tokenPayloadExternal.requestDetails.timestampMillis = os.time() * 1000
	files[path .. ".verdict"] = json.encode(bad)
	local poll = timers[#timers]
	poll.fn((table.unpack or unpack)(poll.args))
	eq(files[path], nil, "token file removed")
	eq(files[path .. ".verdict"], nil, "verdict file removed")
	eq(sent[#sent].msg.action, "integrityResult", "the client is told")
	eq(sent[#sent].msg.data.result, "refused", "refused")
	eq(files["data/logs/playintegrity.log"]:find("Tester 7 failed: device integrity", 1, true) ~= nil, true, "logged")
	local kick = timers[#timers]
	eq(kick.ms, cfgL.kickDelay * 1000, "logged out after the delay")
	kick.fn((table.unpack or unpack)(kick.args))
	eq(removed[7], true, "logged out")

	-- a good device in enforce: let in
	local q = newPlayer(8)
	h(q, OP, json.encode(hello("android", true)))
	local nonce8 = sent[#sent].msg.data.nonce
	h(q, OP, json.encode({ action = "integrity", data = { state = "ok", token = TOKEN } }))
	local path8
	for k in pairs(files) do
		if k:find("^data/chaos_playintegrity/8%-") then path8 = k end
	end
	local good = payload()
	good.tokenPayloadExternal.requestDetails.nonce = nonce8
	good.tokenPayloadExternal.requestDetails.timestampMillis = os.time() * 1000
	files[path8 .. ".verdict"] = json.encode(good)
	local before = #sent
	local poll8 = timers[#timers]
	poll8.fn((table.unpack or unpack)(poll8.args))
	eq(#sent, before, "a good device gets no message")
	eq(removed[8], nil, "stays")
	eq(files["data/logs/playintegrity.log"]:find("Tester 8 verified: ok", 1, true) ~= nil, true, "logged verified")

	-- no verdict in time: unverified, let in
	local r = newPlayer(9)
	h(r, OP, json.encode(hello("android", true)))
	h(r, OP, json.encode({ action = "integrity", data = { state = "ok", token = TOKEN } }))
	local t = timers[#timers]
	t.args[4] = 0 -- the last poll
	t.fn((table.unpack or unpack)(t.args))
	eq(removed[9], nil, "no verdict: stays")
	eq(files["data/logs/playintegrity.log"]:find("Tester 9 unverified", 1, true) ~= nil, true, "logged unverified")

	-- the client's error text is cleaned before the log
	local s = newPlayer(10)
	h(s, OP, json.encode(hello("android", true)))
	h(s, OP, json.encode({ action = "integrity", data = { state = "error", error = "boom\n$(rm -rf /)" } }))
	eq(files["data/logs/playintegrity.log"]:find("$(", 1, true), nil, "no shell characters in the log")
	eq(files["data/logs/playintegrity.log"]:find("Tester 10 error: boomrm -rf ", 1, true) ~= nil, true, "error logged, cleaned")

	-- no verifier configured: unverified at once, nothing run
	cfgL.verifier = ""
	local runs = #executed
	local u = newPlayer(11)
	h(u, OP, json.encode(hello("android", true)))
	h(u, OP, json.encode({ action = "integrity", data = { state = "ok", token = TOKEN } }))
	eq(#executed, runs, "nothing run without a verifier")
	eq(files["data/logs/playintegrity.log"]:find("Tester 11 unverified: no verifier configured", 1, true) ~= nil, true, "logged")

	-- the switch off: nothing registered, nothing sent
	cfgL.enabled = false
	local v = newPlayer(12)
	events.ChaosPlayIntegrityLogin.onLogin(v)
	eq(v.registered.ChaosPlayIntegrity, nil, "off: not registered")
	local n0 = #sent
	h(v, OP, json.encode(hello("android", true)))
	eq(#sent, n0, "off: nothing sent")
end)
io.open, os.remove, os.execute, print = realOpen, realRemove, realExecute, realPrint
if not ok2 then
	error(err, 0)
end
print("playintegrity_test: " .. checks .. " checks OK")
