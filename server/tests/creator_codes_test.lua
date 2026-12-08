-- Run from the server/ folder: luajit tests/creator_codes_test.lua (and lua5.3; CI runs both)
-- Creator codes, pure logic (creator_codes_core.lua) with the real creator_codes_config.lua: code format, the share and
-- its caps, the donor's pick window, IPv4 and IPv6 /64 networks, and every decision (own account, same connection,
-- same payer, refund / chargeback, code off, hold, banned creator, monthly cap). The engine file and the SQL file are
-- checked to agree on the tables.
if not (ChaosTimezone and ChaosTimezone.date) then -- the game clock on Brasilia time (O439)
	dofile("data/scripts/chaos/timezone_core.lua")
end

dofile("data/scripts/chaos/creator_codes_core.lua")
local C = ChaosCreatorCore
local LAUNCH = dofile("data/scripts/chaos/launch_core.lua")
local function loadCfg(override)
	LAUNCH.override = override
	local c = dofile("data/scripts/chaos/creator_codes_config.lua")
	LAUNCH.override = nil
	return c
end
-- the shipped launch is "open" (O463): the window is tested with an example launch, the open state right after
local shipped = loadCfg(nil)
local cfg = loadCfg({launch = "2031-03-14 18:00"})

local n = 0
local function eq(a, b, m)
	n = n + 1
	if a ~= b then
		error((m or "") .. ": " .. tostring(a) .. " ~= " .. tostring(b), 2)
	end
end

-- ---------------------------------------------------------------- config
eq(cfg.enabled, true, "on")
eq(cfg.sharePct > 0 and cfg.sharePct <= 20, true, "share is a small placeholder %")
eq(cfg.holdDays >= 7, true, "a hold long enough for most chargebacks")
eq(cfg.adminGroup, 5, "codes are an administrator action (group 5+)")
eq(cfg.antiAbuse.selfUse and cfg.antiAbuse.sameIp and cfg.antiAbuse.samePayer, true, "every anti-abuse rule on")
for _, key in ipairs({"self", "sameIp", "samePayer", "reversed", "inactive", "banned", "nocode", "paid"}) do
	eq(type(cfg.messages[key]), "string", "message " .. key)
end

-- ---------------------------------------------------------------- codes
eq(C.normalize("ashen", cfg), "ASHEN", "upper case")
eq(C.normalize(" Ash-En 2 ", cfg), "ASHEN2", "spaces and dashes dropped")
eq(C.normalize("ab", cfg), nil, "too short")
eq(C.normalize(string.rep("A", 17), cfg), nil, "too long")
eq(C.normalize("ASH!", cfg), nil, "letters and digits only")
eq(C.normalize("'; DROP", cfg), nil, "no quotes")
eq(C.normalize(nil, cfg), nil, "nil")

-- ---------------------------------------------------------------- shares
eq(C.share(1000, 5, cfg), 50, "5% of 1000")
eq(C.share(199, 5, cfg), 9, "rounded down")
eq(C.share(100000, 5, cfg), cfg.orderCap, "capped per donation")
eq(C.share(-5, 5, cfg), 0, "never negative")
eq(C.pctOf({pct = 0}, cfg), cfg.sharePct, "default %")
eq(C.pctOf({pct = 8}, cfg), 8, "the code's own %")
-- launch window (owner 2026-10-29): 15% instead of 10% for 30 days from the launch (an example launch here)
eq(cfg.sharePct, 10, "base share 10")
eq(cfg.launchBonusPct, 15, "launch window share 15")
local first, last = C.bonusWindow(cfg)
local launch = ChaosTimezone.time({year = 2031, month = 3, day = 14, hour = 18, min = 0, sec = 0})
eq(first, launch, "the window opens at the launch")
eq(last, launch + 30 * 86400 - 1, "the window lasts 30 days")
eq(C.pctOf({pct = 0}, cfg, launch - 1), 10, "a second before the launch: base")
eq(C.pctOf({pct = 0}, cfg, launch), 15, "at the launch: bonus")
eq(C.pctOf({pct = 0}, cfg, last), 15, "last second of the window: bonus")
eq(C.pctOf({pct = 0}, cfg, last + 1), 10, "after the window: base")
eq(C.pctOf({pct = 0}, cfg), 10, "no time given: base")
eq(C.pctOf({pct = 8}, cfg, launch + 5), 8, "a code's own % keeps winning")
eq(C.share(1000, C.pctOf({pct = 0}, cfg, launch + 5), cfg), 150, "15% of 1000 in the window")
eq(C.share(1000, C.pctOf({pct = 0}, cfg, last + 1), cfg), 100, "10% of 1000 after it")
eq(C.share(100000, C.pctOf({pct = 0}, cfg, launch + 5), cfg), cfg.orderCap, "the order cap still applies")
eq(C.bonusWindow({launchBonusPct = 0, launchBonusStart = "2031-03-14 18:00", launchBonusDays = 30}), nil, "pct 0 switches it off")
eq(C.bonusWindow({launchBonusPct = 15, launchBonusStart = "soon", launchBonusDays = 30}), nil, "a bad date switches it off")
-- the launch is open (O463): the shipped config has no start, so there is no window and the bonus is off
eq(shipped.launchBonusStart, nil, "open: no launch bonus start")
eq(shipped.launchBonusPct, 15, "open: the % waits in the config")
eq(C.bonusWindow(shipped), nil, "open: no launch window")
local anyTime = ChaosTimezone.time({year = 2026, month = 11, day = 25, hour = 12, min = 0, sec = 0})
eq(C.pctOf({pct = 0}, shipped, anyTime), 10, "open: a donation earns the base % at any time")
eq(C.pctOf({pct = 0}, shipped, launch + 5), 10, "open: not even on the days of an example launch")
eq(C.pctOf({pct = 8}, shipped, anyTime), 8, "open: a code's own % still wins")

-- ---------------------------------------------------------------- the donor's pick window
local sup = {set_at = 1000, expires_at = 1000 + cfg.supportDays * 86400}
eq(C.supportCovers(sup, 1500), true, "inside")
eq(C.supportCovers(sup, 999), false, "a donation before the pick")
eq(C.supportCovers(sup, sup.expires_at + 1), false, "after it ran out")
eq(C.supportCovers(nil, 1500), false, "no pick")

-- ---------------------------------------------------------------- networks
eq(C.netKey("10.0.0.1"), "10.0.0.1", "IPv4 as is")
eq(C.netKey("2001:db8:aa:1:1111:2222:3333:4444"), "2001:db8:aa:1", "IPv6 /64")
eq(C.netKey("2001:DB8:AA:1::5"), "2001:db8:aa:1", "IPv6 compressed, upper case")
eq(C.netKey("2001:db8::1"), "2001:db8:0:0", "IPv6 :: in the prefix")
eq(C.netKey("::ffff:10.0.0.1"), "10.0.0.1", "IPv4-mapped")
eq(C.netKey(""), nil, "empty")
eq(C.netKey("0.0.0.0"), nil, "no address")
eq(C.sameNet("2001:db8:aa:1::5", "2001:db8:aa:1:ffff::9"), true, "one /64")
eq(C.sameNet("2001:db8:aa:1::5", "2001:db8:aa:2::5"), false, "two /64s")
eq(C.shareIp({"1.2.3.4", "2001:db8:aa:1::5"}, {"5.6.7.8", "2001:db8:aa:1::77"}), true, "lists share a /64")
eq(C.shareIp({"1.2.3.4"}, {"1.2.3.5"}), false, "IPv4 compared exactly")

-- ---------------------------------------------------------------- decisions
local now = 10000000
local use = {buyer = 10, creator = 20, share = 50, credited = now - (cfg.holdDays + 1) * 86400}
local function facts(over)
	local f = {codeExists = true, codeActive = true, creatorBanned = false, reversed = false, buyerIps = {"1.1.1.1"},
		creatorIps = {"2.2.2.2"}, buyerPayers = {"aa"}, creatorPayers = {"bb"}, paidThisMonth = 0}
	for k, v in pairs(over or {}) do
		f[k] = v
	end
	return f
end
local function decide(u, f)
	local s, r, a = C.decide(u, f, cfg, now)
	return s .. ":" .. r .. ":" .. a
end
eq(decide(use, facts()), "pay:ok:50", "paid after the hold")
eq(decide({buyer = 20, creator = 20, share = 50, credited = use.credited}, facts()), "void:self:0", "no self-use")
eq(decide(use, facts({buyerIps = {"2.2.2.2"}})), "void:sameIp:0", "same connection")
eq(decide(use, facts({buyerIps = {"2001:db8::1"}, creatorIps = {"2001:db8:0:0:9::1"}})), "void:sameIp:0", "same /64")
eq(decide(use, facts({buyerPayers = {"bb"}})), "void:samePayer:0", "same payer")
eq(decide(use, facts({reversed = true})), "void:reversed:0", "refund or chargeback")
eq(decide(use, facts({codeActive = false})), "void:inactive:0", "code switched off")
eq(decide(use, facts({codeExists = false})), "void:nocode:0", "code deleted")
eq(decide({buyer = 10, creator = 20, share = 0, credited = use.credited}, facts()), "void:zero:0", "nothing to pay")
eq(decide({buyer = 10, creator = 20, share = 50, credited = now - 86400}, facts()), "wait:hold:0", "inside the hold")
eq(decide(use, facts({creatorBanned = true})), "wait:banned:0", "banned creator waits")
eq(decide(use, facts({paidThisMonth = cfg.monthlyCap - 49})), "wait:cap:0", "over the month's cap: waits, never cut")
eq(decide(use, facts({paidThisMonth = cfg.monthlyCap - 50})), "pay:ok:50", "exactly at the cap")
-- the order matters: a refunded donation is void even inside the hold
eq(decide({buyer = 10, creator = 20, share = 50, credited = now}, facts({reversed = true})), "void:reversed:0", "void before hold")

-- ---------------------------------------------------------------- tables: engine, SQL file and config agree
local function read(path)
	local f = assert(io.open(path, "rb"))
	local text = f:read("*a")
	f:close()
	return text
end
local engine = read("data/scripts/chaos/creator_codes.lua")
local sql = read("sql/chaos_creator_codes.sql")
for _, t in pairs(cfg.tables) do
	eq(engine:find("CREATE TABLE IF NOT EXISTS `" .. t .. "`", 1, true) ~= nil, true, "engine creates " .. t)
	eq(sql:find("CREATE TABLE IF NOT EXISTS `" .. t .. "`", 1, true) ~= nil, true, "sql file creates " .. t)
end
eq(engine:find("chaos_shop_coins", 1, true) ~= nil, true, "paid into the store balance table")
eq(engine:find("shop_config", 1, true), nil, "the store's files are not touched")

print("creator_codes_test: " .. n .. " checks OK")
