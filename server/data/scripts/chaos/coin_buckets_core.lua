-- Bought and earned Chaos Coins (O919, owner 2026-12-07; server/README.md "Bought and earned coins across seasons (O919)").
-- Pure logic and the SQL of the one door every coin credit goes through. No engine calls; tests/coin_buckets_test.lua.
--
-- An account's balance stays one number, chaos_shop_coins.coins (the total the players see, the store and every other
-- reader use it as before). Beside it, `bought` holds the part bought with real money (donation packs with their pack
-- bonus and first-donation bonus). Earned = coins - bought. The stored `bought` may run above `coins` after a spend made
-- by a plain `coins` - n (the website, an old query): the bought part that counts is always LEAST(bought, coins). That one
-- rule makes every spend take the earned coins first, without the spender knowing the buckets.
--   bought   never expires: carried whole across seasons
--   pass     (owner 2026-12-08) the coins the season pass premium track paid back: earned coins that never shrink at a
--            rollover, so the refund always covers the next pass. Column `pass`; the part that counts is
--            LEAST(pass, coins - bought part), so a spend takes them after the other earned coins and before bought ones
--   earned   everything else (events, referral and creator shares, staff grants, starter coins, market and bazaar
--            takings): at a season rollover earned = min(floor(earned * carry.earnedShare), carry.earnedCap)
--
-- The rules:
--   spend      earned first, then pass, then bought (B.spendSplit; the SQL needs no bucket: LEAST(bought, coins - n);
--              the pass part clamps itself by its LEAST rule). In a split a spend returns, pass coins count as earned
--   reversal   a refund or chargeback of a donation takes bought first, then earned, never below 0 (B.reversalSplit)
--   credit     every credit names its bucket (B.creditSql): "bought" (a credited donation), "earned", a split
--              {bought = b, earned = e} (the exact coins a spend just took, given back or passed on), "pass" (the season
--              pass premium track's coins back, owner 2026-12-08), or "refund" (own
--              coins coming back whose split was not kept: a market escrow, an offline gift, a retired unlock): bought up to
--              what the account ever paid net (B.refundSplit), the rest earned
--   rollover   B.rollover(earned, share, cap), once per account and season (chaos_shop_coins.rolled_season); the pass
--              part is kept whole (B.rollSql)
--   Every credit also writes the counted pass part back (LEAST(pass, coins - bought part)) before it adds, so a pass value
--   left high by a plain spend never takes in later earned coins.
--
--   B.split(coins, bought)                          bought part, earned part (bought clamped to the balance; earned
--                                                   holds the pass part)
--   B.split3(coins, bought, pass)                   bought part, pass part, the other earned coins
--   B.creditSplit(bucket, amount, coins, bought, paidNet)   {bought, earned} of a credit, or nil, why
--   B.applyCredit(row, amount, bucket, paidNet)     the new {coins, bought} (the SQL of B.creditSql does the same)
--   B.spendSplit(coins, bought, amount)             {bought, earned} taken, or nil when the balance is short
--   B.reversalSplit(coins, bought, amount)          take, {bought, earned}: bought first, at most the balance
--   B.rollover(earned, share, cap)                  new earned, removed
--   B.seasonsToRoll(ended, lastRolled)              ids of ended seasons (sorted) above lastRolled
--   B.warnDue(finish, now, days)                    true from `days` days before the finish until it
--   B.claimCreditSql(tbl, claims, account, ref)     a pending claim row and its earned coins in one statement (beta.lua)
--   B.creditSql(tbl, account, amount, bucket, paidNet) / B.spendSql / B.takeSql / B.reversalSql / B.rollSql / B.paidNetSql
-- Lua 5.1 / LuaJIT and Lua 5.3 compatible.

ChaosCoinBuckets = ChaosCoinBuckets or {}
local B = ChaosCoinBuckets

B.BUCKETS = {bought = true, earned = true, refund = true, pass = true}

local function int(v)
	v = tonumber(v) or 0
	if v ~= v then
		return 0
	end
	return v >= 0 and math.floor(v) or -math.floor(-v)
end

-- bought part, earned part of a balance
function B.split(coins, bought)
	coins, bought = math.max(0, int(coins)), math.max(0, int(bought))
	local b = math.min(bought, coins)
	return b, coins - b
end

-- bought part, pass part (owner 2026-12-08), the other earned coins
function B.split3(coins, bought, pass)
	local b, rest = B.split(coins, bought)
	local p = math.min(math.max(0, int(pass)), rest)
	return b, p, rest - p
end

-- the bought / earned parts of a refund of own coins whose split was not kept: protection back up to the account's net paid
function B.refundSplit(amount, coins, bought, paidNet)
	amount = math.max(0, int(amount))
	local b = B.split(coins, bought)
	local room = math.max(0, int(paidNet) - b)
	local back = math.min(amount, room)
	return {bought = back, earned = amount - back}
end

-- {bought, earned} of a credit of `amount` into the bucket; nil, why when the bucket is not one of the rules
function B.creditSplit(bucket, amount, coins, bought, paidNet)
	amount = int(amount)
	if amount < 0 then
		return nil, "a credit is not negative"
	end
	if bucket == "bought" then
		return {bought = amount, earned = 0}
	elseif bucket == "earned" then
		return {bought = 0, earned = amount}
	elseif bucket == "pass" then
		return {bought = 0, earned = 0, pass = amount}
	elseif bucket == "refund" then
		return B.refundSplit(amount, coins, bought, paidNet)
	elseif type(bucket) == "table" then
		local b, e = int(bucket.bought), int(bucket.earned)
		if b < 0 or e < 0 or b + e ~= amount then
			return nil, "the split does not add up to the amount"
		end
		return {bought = b, earned = e}
	end
	return nil, "no bucket"
end

function B.applyCredit(row, amount, bucket, paidNet)
	row = row or {}
	local coins, bought = math.max(0, int(row.coins)), math.max(0, int(row.bought))
	local s, why = B.creditSplit(bucket, amount, coins, bought, paidNet)
	if not s then
		return nil, why
	end
	local b, p = B.split3(coins, bought, row.pass)
	local add = s.pass or 0
	return {coins = coins + s.bought + s.earned + add, bought = b + s.bought, pass = p + add}
end

-- earned first, then bought; nil when the balance is short
function B.spendSplit(coins, bought, amount)
	amount = int(amount)
	local b, e = B.split(coins, bought)
	if amount < 0 or amount > b + e then
		return nil
	end
	local fromEarned = math.min(e, amount)
	return {earned = fromEarned, bought = amount - fromEarned}
end

-- a refund / chargeback take-back: bought first, then earned; never more than the balance
function B.reversalSplit(coins, bought, amount)
	local b, e = B.split(coins, bought)
	local take = math.max(0, math.min(int(amount), b + e))
	local fromBought = math.min(b, take)
	return take, {bought = fromBought, earned = take - fromBought}
end

-- the earned coins carried into the next season
function B.rollover(earned, share, cap)
	earned = math.max(0, int(earned))
	share = tonumber(share) or 0
	local keep = math.floor(earned * share + 1e-9)
	if cap ~= nil then
		keep = math.min(keep, math.max(0, int(cap)))
	end
	keep = math.max(0, math.min(keep, earned))
	return keep, earned - keep
end

-- ended = {{id, finish}} of the seasons whose finish has passed; the ids above lastRolled, oldest first
function B.seasonsToRoll(ended, lastRolled)
	local out = {}
	for _, s in ipairs(ended or {}) do
		local id = int(s.id or s)
		if id > int(lastRolled) then
			out[#out + 1] = id
		end
	end
	table.sort(out)
	return out
end

-- the warning before the rollover: true from `days` days before the season's finish until the finish
function B.warnDue(finish, now, days)
	finish, now = tonumber(finish), tonumber(now)
	if not finish or not now then
		return false
	end
	return now < finish and finish - now <= (tonumber(days) or 7) * 86400
end

-- ---------------------------------------------------------------- SQL (MariaDB). The `bought` assignment stands first:
-- MariaDB evaluates SET left to right, so it reads the balance before the change (as standard SQL does).
local BE = "LEAST(`bought`, `coins`)"
-- the counted pass part (owner 2026-12-08), read before the credit changes `bought` and `coins` (it stands first in SET)
local PE = "LEAST(`pass`, GREATEST(0, `coins` - LEAST(`bought`, `coins`)))"

-- the one door of a coin credit; nil, why for a credit with no bucket
function B.creditSql(tbl, account, amount, bucket, paidNet)
	account, amount = int(account), int(amount)
	if amount < 0 then
		return nil, "a credit is not negative: use B.takeSql"
	end
	local addBought, addPass = nil, 0
	if bucket == "bought" then
		addBought = tostring(amount)
	elseif bucket == "earned" then
		addBought = "0"
	elseif bucket == "pass" then
		addBought, addPass = "0", amount
	elseif bucket == "refund" then
		local paid = math.max(0, int(paidNet))
		-- new bought = LEAST(bought part + amount, GREATEST(bought part, paid net))
		local sql = string.format("INSERT INTO `%s` (`account_id`, `coins`, `bought`, `pass`) VALUES (%d, %d, %d, 0) ON DUPLICATE KEY " ..
			"UPDATE `pass` = %s, `bought` = LEAST(%s + %d, GREATEST(%s, %d)), `coins` = `coins` + %d", tbl, account, amount,
			math.min(amount, paid), PE, BE, amount, BE, paid, amount)
		return sql
	elseif type(bucket) == "table" then
		local s, why = B.creditSplit(bucket, amount)
		if not s then
			return nil, why
		end
		addBought = tostring(s.bought)
	else
		return nil, "no bucket"
	end
	return string.format("INSERT INTO `%s` (`account_id`, `coins`, `bought`, `pass`) VALUES (%d, %d, %s, %d) ON DUPLICATE KEY " ..
		"UPDATE `pass` = %s + %d, `bought` = %s + %s, `coins` = `coins` + %d", tbl, account, amount, addBought, addPass, PE, addPass,
		BE, addBought, amount)
end

-- a claim paid out as earned coins, in one statement over two tables (beta.lua; both InnoDB, so the coins and the claim's
-- state change together or not at all, a lost connection included). `claims` has account_id (its key), coins, state and
-- credit_ref. Only a 'pending' claim is paid: the same statement again, from anywhere, changes nothing. `ref` names the
-- attempt, so the caller can read back whether this credit was its own. The balance row must exist (B.creditSql of 0).
function B.claimCreditSql(tbl, claims, account, ref)
	local function own(expr)
		return (expr:gsub("`(%l+)`", "`" .. tbl .. "`.`%1`")) -- `coins` is a column of both tables
	end
	return string.format("UPDATE `%s` JOIN `%s` ON `%s`.`account_id` = `%s`.`account_id` SET %s = %s, %s = %s, %s = %s + `%s`.`coins`, " ..
		"`%s`.`state` = 'paid', `%s`.`credit_ref` = '%s' WHERE `%s`.`account_id` = %d AND `%s`.`state` = 'pending'",
		tbl, claims, claims, tbl, own("`pass`"), own(PE), own("`bought`"), own(BE), own("`coins`"), own("`coins`"), claims,
		claims, claims, tostring(ref):gsub("[^%w%-]", ""), claims, int(account), claims)
end

-- a spend: earned first (the bought part shrinks only below it); only when the balance holds it
function B.spendSql(tbl, account, amount)
	account, amount = int(account), int(amount)
	return string.format("UPDATE `%s` SET `bought` = LEAST(`bought`, `coins` - %d), `coins` = `coins` - %d WHERE `account_id` = %d " ..
		"AND `coins` >= %d", tbl, amount, amount, account, amount)
end

-- a spend that knows the split it took: only while the row is still what was read (coins, bought)
function B.spendExactSql(tbl, account, amount, coins, bought)
	account, amount = int(account), int(amount)
	return string.format("UPDATE `%s` SET `bought` = LEAST(`bought`, `coins` - %d), `coins` = `coins` - %d WHERE `account_id` = %d " ..
		"AND `coins` = %d AND `bought` = %d AND `coins` >= %d", tbl, amount, amount, account, int(coins), int(bought), amount)
end

-- a staff take-away (/coins with a negative amount): earned first, never below 0
function B.takeSql(tbl, account, amount)
	account, amount = int(account), math.abs(int(amount))
	return string.format("UPDATE `%s` SET `bought` = LEAST(`bought`, GREATEST(0, `coins` - %d)), `coins` = GREATEST(0, `coins` - %d) " ..
		"WHERE `account_id` = %d", tbl, amount, amount, account)
end

-- a refund / chargeback take-back of `take` coins (B.reversalSplit decides take): bought first
function B.reversalSql(tbl, account, take)
	account, take = int(account), int(take)
	return string.format("UPDATE `%s` SET `bought` = GREATEST(0, %s - %d), `coins` = `coins` - %d WHERE `account_id` = %d AND `coins` >= %d",
		tbl, BE, take, take, account, take)
end

-- the rollover of one account read as (coins, bought, pass): only while the row is unchanged and not rolled for this
-- season. The bought and the pass parts are kept whole (owner 2026-12-08), the other earned coins are cut
function B.rollSql(tbl, account, seasonId, coins, bought, share, cap, pass)
	local b, p, e = B.split3(coins, bought, pass)
	local keep = B.rollover(e, share, cap)
	return string.format("UPDATE `%s` SET `coins` = %d, `bought` = %d, `pass` = %d, `rolled_season` = %d WHERE `account_id` = %d AND " ..
		"`coins` = %d AND `bought` = %d AND `pass` = %d AND `rolled_season` < %d", tbl, b + p + keep, b, p, int(seasonId), int(account),
		int(coins), int(bought), math.max(0, int(pass)), int(seasonId)),
		{bought = b, pass = p, earned = e, kept = keep, removed = e - keep}
end

-- the coins of a credited order a refund or chargeback took off the paid net: the refunded share of the credited coins
-- (shop_payments_core.lua P.reversalCoins without the balance cap: a chargeback, a dispute, an unknown or a full amount is
-- all of it), or the reversal_coins logged when more. Not just reversal_coins: coins spent before the reversal could not
-- be taken back and must not count as bought (audit 2026-12-19). The same as launch_wipe.py reversed_coins_sql.
function B.reversedSql(p, o)
	local c = string.format("(%s.`coins` + %s.`bonus` + %s.`first_bonus`)", o, o, o)
	local r, a, k, v = p .. ".`reversal_cents`", p .. ".`amount_cents`", p .. ".`reversal_coins`", p .. ".`reversal`"
	local share = string.format("CASE WHEN %s IN ('charged_back', 'disputed') OR %s <= 0 OR %s <= 0 OR %s >= %s THEN %s " ..
		"ELSE CAST((%s * %s - (%s * %s) %% %s) / %s AS SIGNED) END", v, r, a, r, a, c, c, r, c, r, a, a)
	return string.format("CASE WHEN %s = '' OR %s >= %s THEN %s ELSE %s END", v, k, share, k, share)
end

-- what an account paid in coins net: the credited donation orders less what refunds and chargebacks took back
-- (payments nil: no chaos_coin_payments table, so nothing was taken back)
function B.paidNetSql(orders, payments, account)
	local back = payments and string.format(" - COALESCE((SELECT SUM(%s) FROM `%s` p JOIN `%s` o ON o.`id` = " ..
		"p.`order_id` WHERE o.`account_id` = %d AND o.`status` = 'credited'), 0)", B.reversedSql("p", "o"), payments, orders,
		int(account)) or ""
	return string.format("SELECT COALESCE((SELECT SUM(`coins` + `bonus` + `first_bonus`) FROM `%s` WHERE `account_id` = %d AND " ..
		"`status` = 'credited'), 0)%s AS `n`", orders, int(account), back)
end

return B
