-- Play Integrity for the official Android client, engine glue (O828; rules playintegrity_core.lua, numbers
-- playintegrity_config.lua; server/README.md "Raising the cost of a memory dump (O828)"). Off until
-- Chaos.playIntegrity.enabled is true. Rides on the client guard's opcode (ChaosOpcodes.clientGuardHello): the hello
-- says platform and release build, the server answers with a nonce, the client with a Google Play token. The token goes
-- to a file the verifier (server/deploy/play_integrity_verify.py) reads; its verdict decides. Every outcome is logged to
-- data/logs/playintegrity.log; only mode "enforce" logs a failing device out (the client shows the pt-BR message).
if not (ChaosTimezone and ChaosTimezone.date) then -- the game clock on Brasilia time (O439)
	if not pcall(dofile, "data/scripts/chaos/timezone_core.lua") then dofile("server/data/scripts/chaos/timezone_core.lua") end
end

if not Chaos then
	dofile("data/scripts/chaos/chaos_constants.lua")
end
dofile("data/scripts/chaos/playintegrity_config.lua")
dofile("data/scripts/chaos/playintegrity_core.lua")

local P = ChaosPlayIntegrity
local cfg = Chaos.playIntegrity
local OPCODE = ChaosOpcodes.clientGuardHello

local function log(player, outcome, reason)
	local line = string.format("%s %s %s: %s", ChaosTimezone.date("%Y-%m-%d %H:%M:%S"), player and player:getName() or "?",
		outcome, reason or "")
	print("[PlayIntegrity] " .. line)
	local f = io.open("data/logs/playintegrity.log", "a")
	if f then
		f:write(line .. "\n")
		f:close()
	end
end

local function randomBytes()
	local f = io.open("/dev/urandom", "rb")
	if f then
		local b = f:read(32)
		f:close()
		if b and #b == 32 then
			return b
		end
	end
	local t = {}
	for i = 1, 32 do
		t[i] = string.char(math.random(0, 255))
	end
	return table.concat(t)
end

local function conclude(pid, outcome, reason)
	local player = Player(pid)
	P.finish(pid)
	if not player then
		return
	end
	log(player, outcome, reason)
	if P.decide(outcome, cfg) == "refuse" then
		Chaos.send(player, OPCODE, "integrityResult", { result = "refused" })
		addEvent(function(id)
			local p = Player(id)
			if p then
				p:remove()
			end
		end, cfg.kickDelay * 1000, pid)
	end
end

local function readVerdict(path)
	local f = io.open(path, "r")
	if not f then
		return nil, false
	end
	local text = f:read("*a")
	f:close()
	return Chaos.decode(text) or "bad", true
end

local function poll(pid, path, nonce, left)
	local verdict, found = readVerdict(path .. ".verdict")
	if not found and left > 0 then
		addEvent(poll, 1000, pid, path, nonce, left - 1)
		return
	end
	os.remove(path)
	os.remove(path .. ".verdict")
	local ok, reason = P.judge(verdict, nonce, os.time() * 1000, cfg)
	conclude(pid, ok == true and "verified" or ok == false and "failed" or "unverified", reason)
end

local spoolReady = false
local function verify(player, pid)
	local w = P.watch[pid]
	if cfg.verifier == "" or not os.execute then
		conclude(pid, "unverified", "no verifier configured")
		return
	end
	if not spoolReady then
		os.execute("mkdir -p '" .. cfg.spoolDir .. "'")
		spoolReady = true
	end
	-- the path is digits and nonce characters only (letters, digits, - and _): nothing from the player reaches the shell
	local path = string.format("%s/%d-%s.json", cfg.spoolDir, pid, w.nonce:sub(1, 16))
	local f = io.open(path, "w")
	if not f then
		conclude(pid, "unverified", "spool folder not writable")
		return
	end
	f:write(json.encode(P.tokenFile(w, cfg)))
	f:close()
	os.execute(string.format("%s '%s' >/dev/null 2>&1 &", cfg.verifier, path))
	addEvent(poll, 1000, pid, path, w.nonce, cfg.verdictTimeout)
end

local function expire(pid)
	if P.expire(pid, os.time()) then
		conclude(pid, "timeout", "no token within " .. cfg.tokenTimeout .. " s")
	end
end

local login = CreatureEvent("ChaosPlayIntegrityLogin")
function login.onLogin(player)
	if cfg.enabled then
		player:registerEvent("ChaosPlayIntegrity")
	end
	return true
end
login:type("login")
login:register()

local msgs = CreatureEvent("ChaosPlayIntegrity")
function msgs.onExtendedOpcode(player, opcode, buffer)
	if opcode ~= OPCODE then
		return
	end
	local msg = Chaos.decode(buffer)
	if not cfg.enabled or type(msg) ~= "table" then
		return
	end
	local pid = player:getId()
	if msg.action == "hello" then
		if not P.watch[pid] and P.shouldAsk(msg, cfg) then
			local nonce = P.nonce(randomBytes())
			Chaos.send(player, OPCODE, "integrity", P.start(pid, os.time(), nonce, cfg))
			addEvent(expire, cfg.tokenTimeout * 1000 + 250, pid)
		end
	elseif msg.action == "integrity" then
		local step = P.token(pid, msg, os.time())
		if step == "verify" then
			verify(player, pid)
		elseif step then
			-- the client's error text, letters, digits and a few signs only (it goes to the log)
			local why = type(msg.data) == "table" and tostring(msg.data.error or "") or ""
			conclude(pid, step, why:gsub("[^%w %.:_%-]", ""):sub(1, 80))
		end
	end
end
msgs:type("extendedopcode")
msgs:register()

local logout = CreatureEvent("ChaosPlayIntegrityLogout")
function logout.onLogout(player)
	P.logout(player:getId())
	return true
end
logout:type("logout")
logout:register()
