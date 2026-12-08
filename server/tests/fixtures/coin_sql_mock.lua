-- A mocked chaos_shop_coins for the tests (O919): applies the SQL of coin_buckets_core.lua (and the plain forms older mocks
-- knew) to state.coins[account] / state.bought[account] / state.pass[account] / state.rolled[account], with MariaDB's rule
-- (SET left to right). The pass column (owner 2026-12-08) is written by the credits and the rollover only.
-- Returns true when it handled the query; sets state.rowCount (1 when the row changed, 0 when the WHERE matched nothing).
--   local M = dofile("tests/fixtures/coin_sql_mock.lua")
--   if M.apply(DB, q) then return true end
local M = {}

local function n(v) return tonumber(v) end

local function passPart(st, a)
	local c, b = st.coins[a] or 0, st.bought[a] or 0
	return math.min(st.pass[a] or 0, math.max(0, c - math.min(b, c)))
end

function M.apply(st, q)
	st.coins, st.bought, st.rolled, st.pass = st.coins or {}, st.bought or {}, st.rolled or {}, st.pass or {}
	local C, B, R, PS = st.coins, st.bought, st.rolled, st.pass
	local PE = "LEAST%(`pass`, GREATEST%(0, `coins` %- LEAST%(`bought`, `coins`%)%)%)"
	if not q:find("`chaos_shop_coins`", 1, true) then
		return false
	end
	-- a credit (creditSql): fixed bucket, a split
	local a, amt, b0, p0, addP, addB, add = q:match("^INSERT INTO `chaos_shop_coins` %(`account_id`, `coins`, `bought`, `pass`%) VALUES " ..
		"%((%d+), (%d+), (%d+), (%d+)%) ON DUPLICATE KEY UPDATE `pass` = " .. PE .. " %+ (%d+), `bought` = LEAST%(`bought`, `coins`%) %+ (%d+), " ..
		"`coins` = `coins` %+ (%d+)$")
	if a then
		a = n(a)
		if C[a] == nil then
			C[a], B[a], PS[a] = n(amt), n(b0), n(p0)
		else
			PS[a] = passPart(st, a) + n(addP)
			B[a] = math.min(B[a] or 0, C[a]) + n(addB)
			C[a] = C[a] + n(add)
		end
		st.rowCount = 1
		return true
	end
	-- a refund credit: bought up to the paid net
	local a2, amt2, b2, x, paid, add2 = q:match("^INSERT INTO `chaos_shop_coins` %(`account_id`, `coins`, `bought`, `pass`%) VALUES " ..
		"%((%d+), (%d+), (%d+), 0%) ON DUPLICATE KEY UPDATE `pass` = " .. PE .. ", `bought` = LEAST%(LEAST%(`bought`, `coins`%) %+ (%d+), " ..
		"GREATEST%(LEAST%(`bought`, `coins`%), (%d+)%)%), `coins` = `coins` %+ (%d+)$")
	if a2 then
		a2 = n(a2)
		if C[a2] == nil then
			C[a2], B[a2], PS[a2] = n(amt2), n(b2), 0
		else
			PS[a2] = passPart(st, a2)
			local be = math.min(B[a2] or 0, C[a2])
			B[a2] = math.min(be + n(x), math.max(be, n(paid)))
			C[a2] = C[a2] + n(add2)
		end
		st.rowCount = 1
		return true
	end
	-- a spend held to the row as read (spendExactSql), or plain (spendSql)
	local s1, s2, acc, rest = q:match("^UPDATE `chaos_shop_coins` SET `bought` = LEAST%(`bought`, `coins` %- (%d+)%), `coins` = `coins` %- (%d+) " ..
		"WHERE `account_id` = (%d+)(.*)$")
	if s1 then
		acc = n(acc)
		local amount = n(s1)
		local wc, wb = rest:match("`coins` = (%d+) AND `bought` = (%d+)")
		local c, bb = C[acc], B[acc] or 0
		if c == nil or c < amount or (wc and (n(wc) ~= c or n(wb) ~= bb)) then
			st.rowCount = 0
			return true
		end
		B[acc] = math.min(bb, c - amount)
		C[acc] = c - amount
		st.rowCount = 1
		return true
	end
	-- a staff take-away (takeSql)
	local t1, accT = q:match("^UPDATE `chaos_shop_coins` SET `bought` = LEAST%(`bought`, GREATEST%(0, `coins` %- (%d+)%)%), " ..
		"`coins` = GREATEST%(0, `coins` %- %d+%) WHERE `account_id` = (%d+)$")
	if t1 then
		accT = n(accT)
		if C[accT] == nil then
			st.rowCount = 0
			return true
		end
		local c = math.max(0, C[accT] - n(t1))
		B[accT] = math.min(B[accT] or 0, c)
		C[accT] = c
		st.rowCount = 1
		return true
	end
	-- a refund / chargeback take-back (reversalSql): bought first
	local r1, accR = q:match("^UPDATE `chaos_shop_coins` SET `bought` = GREATEST%(0, LEAST%(`bought`, `coins`%) %- (%d+)%), `coins` = `coins` %- %d+ " ..
		"WHERE `account_id` = (%d+)")
	if r1 then
		accR = n(accR)
		local take, c = n(r1), C[accR]
		if c == nil or c < take then
			st.rowCount = 0
			return true
		end
		B[accR] = math.max(0, math.min(B[accR] or 0, c) - take)
		C[accR] = c - take
		st.rowCount = 1
		return true
	end
	-- a rollover (rollSql)
	local nc, nb, np, sid, accS, wc, wb, wp = q:match("^UPDATE `chaos_shop_coins` SET `coins` = (%d+), `bought` = (%d+), `pass` = (%d+), " ..
		"`rolled_season` = (%d+) WHERE `account_id` = (%d+) AND `coins` = (%d+) AND `bought` = (%d+) AND `pass` = (%d+)")
	if nc then
		accS = n(accS)
		if C[accS] ~= n(wc) or (B[accS] or 0) ~= n(wb) or (PS[accS] or 0) ~= n(wp) or (R[accS] or 0) >= n(sid) then
			st.rowCount = 0
			return true
		end
		C[accS], B[accS], PS[accS], R[accS] = n(nc), n(nb), n(np), n(sid)
		st.rowCount = 1
		return true
	end
	return false
end

-- the SELECTs shop.lua makes of the table: {coins, bought} of one account, the rows due for a rollover
function M.select(st, q)
	st.coins, st.bought, st.rolled, st.pass = st.coins or {}, st.bought or {}, st.rolled or {}, st.pass or {}
	if q:find("SELECT `coins`, `bought`", 1, true) and q:find("FROM `chaos_shop_coins` WHERE `account_id`", 1, true) then
		local acc = n(q:match("`account_id` = (%d+)"))
		return st.coins[acc] and {{coins = st.coins[acc], bought = st.bought[acc] or 0, pass = st.pass[acc] or 0}} or {}
	end
	local sid = q:match("FROM `chaos_shop_coins` WHERE `rolled_season` < (%d+)")
	if sid then
		local out = {}
		for acc, c in pairs(st.coins) do
			if (st.rolled[acc] or 0) < n(sid) then
				out[#out + 1] = {account_id = acc, coins = c, bought = st.bought[acc] or 0, pass = st.pass[acc] or 0}
			end
		end
		table.sort(out, function(x, y) return x.account_id < y.account_id end)
		return out
	end
	return nil
end

return M
