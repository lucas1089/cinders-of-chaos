-- Run from the server/ folder: luajit tests/coin_buckets_test.lua (and lua5.3; CI runs both)
-- Bought and earned Chaos Coins (O919, coin_buckets_core.lua): the split of a balance, the credit of every bucket (bought,
-- earned, refund, a spend's split), the spend order (earned first), the reversal order (bought first, never below 0), the
-- rollover maths and its cap, once per account and season, the seasons due, the warning window, the SQL of the door
-- applied to a mocked table (tests/fixtures/coin_sql_mock.lua, MariaDB's left-to-right SET) agreeing with the Lua rule,
-- and the numbers of season_config.lua carry (owner 2026-12-07). The season pass coins back (bucket "pass", owner
-- 2026-12-08): never cut at a rollover, spent after the other earned coins, a stale pass value never takes in a credit.
local fails, checks = 0, 0
local function eq(a, b, m)
	checks = checks + 1
	if a ~= b then
		fails = fails + 1
		print("FAIL " .. (m or "") .. ": " .. tostring(a) .. " ~= " .. tostring(b))
	end
end
local function ok(v, m) eq(not not v, true, m) end

dofile("data/scripts/chaos/coin_buckets_core.lua")
local B = ChaosCoinBuckets
local M = dofile("tests/fixtures/coin_sql_mock.lua")
local T = "chaos_shop_coins"

-- ---------------------------------------------------------------- the split
local b, e = B.split(1000, 300)
eq(b, 300, "bought part"); eq(e, 700, "earned part")
b, e = B.split(200, 500)
eq(b, 200, "a stored bought above the balance counts as the balance"); eq(e, 0, "nothing earned")
b, e = B.split(0, 0)
eq(b + e, 0, "an empty account")

-- ---------------------------------------------------------------- credits
local s = B.creditSplit("bought", 975)
eq(s.bought, 975, "a donation is bought"); eq(s.earned, 0, "nothing earned")
s = B.creditSplit("earned", 50)
eq(s.bought, 0, "a reward is earned"); eq(s.earned, 50, "earned 50")
s = B.creditSplit({bought = 30, earned = 20}, 50)
eq(s.bought, 30, "a split keeps its bought part"); eq(s.earned, 20, "and its earned part")
eq(B.creditSplit({bought = 30, earned = 10}, 50), nil, "a split that does not add up is refused")
eq(B.creditSplit(nil, 50), nil, "no bucket is refused")
eq(B.creditSplit("free", 50), nil, "an unknown bucket is refused")
eq(B.creditSplit("earned", -5), nil, "a credit is not negative")
-- refund: own coins back, bought up to the paid net
s = B.creditSplit("refund", 500, 900, 600, 1000)
eq(s.bought, 400, "refund: bought up to the paid net (1000 - 600)"); eq(s.earned, 100, "the rest earned")
s = B.creditSplit("refund", 500, 900, 600, 0)
eq(s.bought, 0, "refund of an account that never donated: earned")
s = B.creditSplit("refund", 500, 100, 600, 2000)
eq(s.bought, 500, "refund: the bought part counts clamped to the balance (100), room 1900")

local row = B.applyCredit({coins = 100, bought = 40}, 60, "bought")
eq(row.coins, 160, "credit: total"); eq(row.bought, 100, "credit: bought grows")
row = B.applyCredit({coins = 100, bought = 400}, 60, "earned")
eq(row.coins, 160, "earned credit total"); eq(row.bought, 100, "the stale bought is clamped before the credit (earned stays earned)")

-- ---------------------------------------------------------------- spend: earned first
s = B.spendSplit(1000, 300, 500)
eq(s.earned, 500, "spend: earned first"); eq(s.bought, 0, "no bought touched")
s = B.spendSplit(1000, 300, 900)
eq(s.earned, 700, "spend: all the earned"); eq(s.bought, 200, "then bought")
eq(B.spendSplit(1000, 300, 1001), nil, "a spend above the balance is refused")
eq(B.spendSplit(1000, 300, -1), nil, "a negative spend is refused")

-- ---------------------------------------------------------------- reversal: bought first, never below 0
local take
take, s = B.reversalSplit(1000, 300, 500)
eq(take, 500, "reversal takes 500"); eq(s.bought, 300, "bought first"); eq(s.earned, 200, "then earned")
take, s = B.reversalSplit(400, 300, 5800)
eq(take, 400, "reversal never takes more than the balance"); eq(s.bought, 300, "all bought"); eq(s.earned, 100, "all earned")
take = B.reversalSplit(0, 0, 100)
eq(take, 0, "nothing to take")

-- ---------------------------------------------------------------- rollover maths
local keep, removed = B.rollover(1000, 0.25, 500)
eq(keep, 250, "25% of 1000"); eq(removed, 750, "750 removed")
keep, removed = B.rollover(5000, 0.25, 500)
eq(keep, 500, "capped at 500"); eq(removed, 4500, "4500 removed")
keep = B.rollover(3, 0.25, 500)
eq(keep, 0, "floor(0.75) = 0")
keep = B.rollover(2001, 0.25, 500)
eq(keep, 500, "2001 -> 500 (500.25 floored, at the cap)")
keep = B.rollover(1999, 0.25, 500)
eq(keep, 499, "1999 -> 499")
keep = B.rollover(0, 0.25, 500)
eq(keep, 0, "nothing earned")

-- ---------------------------------------------------------------- the config (owner 2026-12-07)
local scfg = dofile("data/scripts/chaos/season_config.lua")
eq(scfg.carry.earnedShare, 0.25, "carry.earnedShare 0.25")
eq(scfg.carry.earnedCap, 500, "carry.earnedCap 500")
eq(scfg.carry.warnDays, 7, "warn 7 days before")
local f = io.open("data/scripts/chaos/season_config.lua", "rb")
local text = f:read("*a"); f:close()
ok(text:find("earnedShare = 0.25, -- owner 2026-12-07", 1, true), "the share says who chose it")

-- ---------------------------------------------------------------- seasons due, warning window
local due = B.seasonsToRoll({{id = 2, finish = 20}, {id = 1, finish = 10}, {id = 3, finish = 30}}, 1)
eq(#due, 2, "seasons above the last rolled"); eq(due[1], 2, "oldest first"); eq(due[2], 3, "then the next")
eq(#B.seasonsToRoll({{id = 1, finish = 10}}, 1), 0, "a season rolled already is not rolled again")
local day = 86400
ok(B.warnDue(100 * day, 94 * day, 7), "six days before: warn")
ok(B.warnDue(100 * day, 93 * day, 7), "exactly seven days before: warn")
ok(not B.warnDue(100 * day, 92 * day, 7), "eight days before: not yet")
ok(not B.warnDue(100 * day, 100 * day, 7), "at the finish: the rollover itself")
ok(not B.warnDue(nil, 1, 7), "no finish: no warning")

-- ---------------------------------------------------------------- the SQL on a mocked table agrees with the Lua rule
local DB = {}
local function q(sql) ok(M.apply(DB, sql), "the mock reads: " .. sql) end
q(B.creditSql(T, 1, 1000, "bought"))
eq(DB.coins[1], 1000, "a new row"); eq(DB.bought[1], 1000, "bought")
q(B.creditSql(T, 1, 400, "earned"))
eq(DB.coins[1], 1400, "earned on top"); eq(DB.bought[1], 1000, "bought unchanged")
q(B.spendSql(T, 1, 300))
eq(DB.coins[1], 1100, "spend 300"); eq(DB.bought[1], 1000, "earned first: bought untouched")
q(B.spendSql(T, 1, 300))
eq(DB.coins[1], 800, "spend 300 more"); eq(DB.bought[1], 800, "100 earned, then 200 of the bought")
q(B.spendSql(T, 1, 5000))
eq(DB.rowCount, 0, "a spend above the balance changes nothing"); eq(DB.coins[1], 800, "balance kept")
-- a plain spend of another process (the website): the stored bought stays above, the next credit clamps it first
DB.coins[1] = 500
q(B.creditSql(T, 1, 100, "earned"))
eq(DB.coins[1], 600, "credit after a plain spend"); eq(DB.bought[1], 500, "bought = the 500 left, the 100 earned")
q(B.creditSql(T, 1, 50, {bought = 30, earned = 20}))
eq(DB.coins[1], 650, "a split credit"); eq(DB.bought[1], 530, "its bought part")
q(B.creditSql(T, 1, 200, "refund", 600))
eq(DB.coins[1], 850, "a refund credit"); eq(DB.bought[1], 600, "bought up to the paid net 600")
-- the exact spend holds the row as read
q(B.spendExactSql(T, 1, 100, 999, 600))
eq(DB.rowCount, 0, "the row changed since the read: no spend")
q(B.spendExactSql(T, 1, 100, 850, 600))
eq(DB.rowCount, 1, "the row as read: spent"); eq(DB.coins[1], 750, "750 left"); eq(DB.bought[1], 600, "earned first")
-- reversal: bought first
q(B.reversalSql(T, 1, 700))
eq(DB.coins[1], 50, "700 taken back"); eq(DB.bought[1], 0, "bought first: 600 bought, then 100 earned")
q(B.reversalSql(T, 1, 100))
eq(DB.rowCount, 0, "never below 0"); eq(DB.coins[1], 50, "kept")
-- staff take-away: earned first, floor 0
DB.coins[2], DB.bought[2] = 300, 200
q(B.takeSql(T, 2, 150))
eq(DB.coins[2], 150, "staff take"); eq(DB.bought[2], 150, "earned first: 100 earned, then 50 bought")
q(B.takeSql(T, 2, 999))
eq(DB.coins[2], 0, "never below 0"); eq(DB.bought[2], 0, "nothing bought left")
eq(B.creditSql(T, 1, 5), nil, "creditSql refuses a credit with no bucket")
eq(B.creditSql(T, 1, -5, "earned"), nil, "creditSql refuses a negative credit")

-- ---------------------------------------------------------------- rollover on the table: once per account and season
DB = {coins = {[10] = 3000, [11] = 1000, [12] = 400, [13] = 0}, bought = {[10] = 1000, [11] = 1000, [12] = 900}, rolled = {}}
local function rollAll(seasonId)
	local lines = {}
	for _, r in ipairs(M.select(DB, "SELECT `account_id`, `coins`, `bought` FROM `chaos_shop_coins` WHERE `rolled_season` < " .. seasonId)) do
		local sql, n = B.rollSql(T, r.account_id, seasonId, r.coins, r.bought, 0.25, 500, r.pass)
		M.apply(DB, sql)
		if DB.rowCount == 1 and n.earned > 0 then
			lines[#lines + 1] = n
		end
	end
	return lines
end
local lines = rollAll(1)
eq(DB.coins[10], 1500, "2000 earned -> 500 (the cap), 1000 bought kept")
eq(DB.bought[10], 1000, "bought untouched")
eq(DB.coins[11], 1000, "all bought: nothing removed")
eq(DB.coins[12], 400, "bought stored above the balance: all 400 count as bought, nothing removed")
eq(DB.bought[12], 400, "the stored bought is clamped")
eq(DB.coins[13], 0, "an empty account stays empty")
eq(#lines, 1, "one account lost coins")
eq(DB.rolled[10], 1, "the account is marked for season 1")
DB.coins[10] = DB.coins[10] + 200 -- earned after the rollover
lines = rollAll(1)
eq(#lines, 0, "the same season again: nothing (once per account and season)")
eq(DB.coins[10], 1700, "nothing taken twice")
lines = rollAll(2)
eq(DB.coins[10], 1000 + 175, "season 2: 700 earned -> 175")
-- a row changed between the read and the rollover is not rolled (the next pass reads it again)
DB.coins[20], DB.bought[20] = 800, 0
local sql = B.rollSql(T, 20, 3, 700, 0, 0.25, 500)
M.apply(DB, sql)
eq(DB.rowCount, 0, "a row changed since the read is left for the next pass"); eq(DB.coins[20], 800, "untouched")

-- ---------------------------------------------------------------- season pass coins back (owner 2026-12-08)
local bb, pp, ee = B.split3(1000, 300, 600)
eq(bb, 300, "split3: bought"); eq(pp, 600, "split3: pass"); eq(ee, 100, "split3: the other earned coins")
bb, pp, ee = B.split3(500, 300, 600)
eq(pp, 200, "split3: the pass part is clamped to what the bought part leaves"); eq(ee, 0, "nothing else earned")
local cs = B.creditSplit("pass", 50)
eq(cs.pass, 50, "creditSplit pass"); eq(cs.bought + cs.earned, 0, "neither bought nor plain earned")
local ac = B.applyCredit({coins = 100, bought = 0, pass = 0}, 50, "pass")
eq(ac.coins, 150, "applyCredit pass: coins"); eq(ac.pass, 50, "applyCredit pass: the pass part"); eq(ac.bought, 0, "no bought")
DB = {}
q(B.creditSql(T, 30, 600, "pass"))
eq(DB.coins[30], 600, "a new row of pass coins"); eq(DB.pass[30], 600, "all pass"); eq(DB.bought[30], 0, "none bought")
-- a season end with 600 pass coins unspent keeps 600
lines = rollAll(5)
eq(DB.coins[30], 600, "season end: 600 pass coins unspent keep 600"); eq(DB.pass[30], 600, "the pass part kept")
eq(#lines, 0, "nothing cut, no rollover line")
-- other earned coins are still cut to 25%, at most 500
q(B.creditSql(T, 30, 400, "earned"))
q(B.creditSql(T, 31, 3000, "earned"))
q(B.creditSql(T, 31, 600, "pass"))
q(B.creditSql(T, 31, 1000, "bought"))
lines = rollAll(6)
eq(DB.coins[30], 600 + 100, "400 other earned -> 100, the 600 pass coins whole")
eq(DB.pass[30], 600, "pass kept")
eq(DB.coins[31], 1000 + 600 + 500, "3000 other earned -> 500 (the cap), 600 pass and 1000 bought whole")
eq(DB.bought[31], 1000, "bought kept"); eq(DB.pass[31], 600, "pass kept")
eq(#lines, 2, "two accounts lost coins")
-- spend order: other earned, then pass, then bought
q(B.spendSql(T, 31, 500))
eq(B.split3(DB.coins[31], DB.bought[31], DB.pass[31]), 1000, "the other earned first: bought whole")
eq(select(2, B.split3(DB.coins[31], DB.bought[31], DB.pass[31])), 600, "the other earned first: pass whole")
q(B.spendSql(T, 31, 400))
eq(select(2, B.split3(DB.coins[31], DB.bought[31], DB.pass[31])), 200, "then pass: 400 of the 600")
eq(DB.bought[31], 1000, "bought still whole")
-- a stale pass value (600 stored, 200 count) never takes in later earned coins
q(B.creditSql(T, 31, 300, "earned"))
eq(DB.pass[31], 200, "the credit writes the counted pass part back first")
lines = rollAll(7)
eq(DB.coins[31], 1000 + 200 + 75, "300 earned after the spend -> 75, pass 200 and bought 1000 whole")
-- a reversal takes bought first; the pass part then counts what is left over the bought part
DB.coins[32], DB.bought[32], DB.pass[32] = 800, 500, 300
q(B.reversalSql(T, 32, 600))
eq(DB.coins[32], 200, "600 taken back"); eq(DB.bought[32], 0, "bought first")
eq(select(2, B.split3(DB.coins[32], DB.bought[32], DB.pass[32])), 200, "then the pass part")

-- ---------------------------------------------------------------- the paid net query names both tables
local pq = B.paidNetSql("chaos_coin_orders", "chaos_coin_payments", 7)
ok(pq:find("`status` = 'credited'", 1, true) and pq:find("reversal_coins", 1, true), "paid net: credited orders less reversals")
ok(not B.paidNetSql("chaos_coin_orders", nil, 7):find("reversal_coins", 1, true), "no payments table: no reversals")
-- audit P0 2026-12-19: the refunded share of the credited coins, not only what the balance still held (reversal_coins);
-- launch_wipe_test.py runs this SQL on SQLite with spent balances and holds it equal to the wipe's and the installer's
for _, need in ipairs({"IN ('charged_back', 'disputed')", "(o.`coins` + o.`bonus` + o.`first_bonus`) * p.`reversal_cents`",
		"o.`account_id` = 7 AND o.`status` = 'credited'", B.reversedSql("p", "o")}) do
	ok(pq:find(need, 1, true), "paid net takes the refunded share off: " .. need)
end

if fails > 0 then
	print(string.format("coin_buckets_test: %d of %d checks FAILED", fails, checks))
	os.exit(1)
end
print(string.format("coin_buckets_test: %d checks ok", checks))
