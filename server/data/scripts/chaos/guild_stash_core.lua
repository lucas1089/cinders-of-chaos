-- Guild Stash window (O1006): the rules, without engine calls. Engine: guild_hall.lua (stash functions) and guild.lua
-- (the actions on ChaosOpcodes.guild = 252). Numbers: guild_config.lua `depot`. Tests: server/tests/guild_stash_test.lua.
-- Overview: server/README.md "Guild Stash window (O1006)".
--
-- Members, rules, contexts
--   member = {rank = 1 member | 2 vice-leader | 3 leader, guid}
--   rule   = {id, who = "rank" | "player", whoId (rank 1-2 or a player id), scope = "all" | "category" | "item",
--             scopeId (a category key or an item id; nil for "all"), tab (0 = all tabs, else 1..max), view, deposit,
--             withdraw (booleans), limit (withdrawals a day, -1 = unlimited)}
--   ctx    = {tab, itemId, category} for an item; {tab} for a whole tab (only "all" rules count there)
-- The most specific rule wins: player, item, category, tab, all tabs (S.specificity). The guild leader always has full
-- access; no rule names the leader. A rule that wins without View closes what it covers: a tab rule (scope "all", a tab)
-- without View closes that tab completely, whatever an item rule of the tab says. Deposit and withdraw need View.
-- Without a rule a member has the rank default of cfg.depot.defaults.
--
--   S.tabCount(bought, cfg)               free tabs + bought, at most cfg.depot.tabs.max
--   S.capacity(base, tabs, cfg)           entries of the whole stash: the depot capacity + tabs.slots per bought tab
--   S.defaultRule(rank, cfg)              the rank default as a rule {key = "d<rank>", source = "default"}
--   S.normRule(r, cfg, rankOf)            a clean rule or nil, reason (rankOf(guid) -> rank of a guild member or nil)
--   S.ruleKey(r)                          who, items and tab of a rule ("rank:1|category:weapons|0"): one rule each
--   S.specificity(r), S.matches(r, member, ctx)
--   S.resolve(rules, member, ctx, cfg)    {view, deposit, withdraw, limit, key, source, rule}
--   S.tabOpen(rules, member, tab, cfg)    a closed tab is not sent at all
--   S.itemPerm(rules, member, entry, cfg) the item's rule inside an open tab, all false in a closed one
--   S.remaining(limit, used)              nil = unlimited, else what is left today
--   S.newLeft(joinedAt, now, days)        seconds a new member still waits before the first withdrawal (0 = none)
--   S.canEditRules(member, settings)      the leader; vice-leaders when the guild allows them (member rules only)
--   S.isMemberRule(r, rankOf)             a rule of rank 1 or of a player of rank 1 (what a vice-leader may change)
--   S.mergeSave(editor, old, sent, rankOf, cfg, settings)   the rule list a Save writes, or nil, reason
--   S.normSettings(s, cfg)                {viceEdit, newDays}
--   S.withdrawError(info, cfg), S.depositError(info, cfg), S.pinError(info, cfg), S.buyTabError(info, cfg)
--   S.tabName(name, cfg)                  a clean tab name or "" (the client writes "Tab N")
--   S.categoryOf(classes, cfg)            the first class of the player stash's routing (stash_core.lua K.classify) or "other"
--   S.logSuffix(tab, ruleText)            " [tab 2; rule: ...]" for a stash log line
--   S.ruleText(r)                         a short English text of a rule for the log
--   S.view(input, cfg)                    the window payload (see the function)
-- Lua 5.1 / LuaJIT and Lua 5.3 compatible.

ChaosGuildStashCore = ChaosGuildStashCore or {}
local S = ChaosGuildStashCore

local floor = math.floor

local function int(v, default)
	v = tonumber(v)
	if not v or v ~= v or v == math.huge or v == -math.huge then
		return default
	end
	return floor(v)
end

local function D(cfg)
	return cfg.depot or {}
end

local function tabsCfg(cfg)
	local t = D(cfg).tabs or {}
	return int(t.free, 1) or 1, int(t.max, 8) or 8, int(t.slots, 50) or 50
end

local function categorySet(cfg)
	local set = {}
	for _, c in ipairs(D(cfg).categories or {}) do
		set[c.key] = true
	end
	return set
end

-- ---------------------------------------------------------------- tabs and room
function S.tabCount(bought, cfg)
	local free, max = tabsCfg(cfg)
	local n = free + math.max(0, int(bought, 0) or 0)
	if n > max then
		n = max
	end
	return n
end

function S.capacity(base, tabs, cfg)
	local free, _, slots = tabsCfg(cfg)
	return math.max(0, int(base, 0) or 0) + math.max(0, (int(tabs, free) or free) - free) * slots
end

-- ---------------------------------------------------------------- rules
function S.defaultRule(rank, cfg)
	local d = (D(cfg).defaults or {})[rank] or {}
	return {who = "rank", whoId = rank, scope = "all", tab = 0, view = d.view == true, deposit = d.deposit == true,
		withdraw = d.withdraw == true, limit = int(d.limit, -1) or -1, key = "d" .. tostring(rank), source = "default"}
end

local LEADER = {view = true, deposit = true, withdraw = true, limit = -1, key = "leader", source = "leader"}

-- r from the client or the database; rankOf(guid) gives the guild rank of a member (nil: not a member)
function S.normRule(r, cfg, rankOf)
	if type(r) ~= "table" then
		return nil, "That rule is not valid."
	end
	local _, maxTabs = tabsCfg(cfg)
	local limitMax = int((D(cfg).rules or {}).limitMax, 1000) or 1000
	local out = {id = int(r.id, nil)}
	out.who = r.who == "player" and "player" or (r.who == "rank" and "rank" or nil)
	if not out.who then
		return nil, "That rule is not valid."
	end
	out.whoId = int(r.whoId, nil)
	if not out.whoId or out.whoId < 1 then
		return nil, "That rule is not valid."
	end
	if out.who == "rank" then
		if out.whoId >= 3 then
			return nil, "The guild leader always has full access."
		end
		if out.whoId ~= 1 and out.whoId ~= 2 then
			return nil, "That rule is not valid."
		end
	elseif rankOf then
		local rank = rankOf(out.whoId)
		if not rank then
			return nil, "That player is not a member of the guild."
		end
		if rank >= 3 then
			return nil, "The guild leader always has full access."
		end
	end
	out.scope = (r.scope == "category" or r.scope == "item") and r.scope or (r.scope == "all" or r.scope == nil) and "all" or nil
	if not out.scope then
		return nil, "That rule is not valid."
	end
	if out.scope == "category" then
		if type(r.scopeId) ~= "string" or not categorySet(cfg)[r.scopeId] then
			return nil, "That category does not exist."
		end
		out.scopeId = r.scopeId
	elseif out.scope == "item" then
		out.scopeId = int(r.scopeId, nil)
		if not out.scopeId or out.scopeId < 1 or out.scopeId > 65535 then
			return nil, "That item does not exist."
		end
	end
	out.tab = int(r.tab, 0) or 0
	if out.tab < 0 or out.tab > maxTabs then
		return nil, "That tab does not exist."
	end
	out.view = r.view == true
	out.deposit = r.deposit == true
	out.withdraw = r.withdraw == true
	out.limit = int(r.limit, -1) or -1
	if out.limit < -1 then
		out.limit = -1
	end
	if out.limit > limitMax then
		out.limit = limitMax
	end
	return out
end

function S.ruleKey(r)
	return string.format("%s:%s|%s:%s|%d", r.who, tostring(r.whoId), r.scope, tostring(r.scopeId or ""), r.tab or 0)
end

-- player 8, item 4, category 2, a tab 1: "player, item, category, tab, all tabs"
function S.specificity(r)
	local s = 0
	if r.who == "player" then
		s = s + 8
	end
	if r.scope == "item" then
		s = s + 4
	elseif r.scope == "category" then
		s = s + 2
	end
	if (r.tab or 0) > 0 then
		s = s + 1
	end
	return s
end

function S.matches(r, member, ctx)
	if r.who == "rank" then
		if r.whoId ~= member.rank then
			return false
		end
	elseif r.whoId ~= member.guid then
		return false
	end
	if (r.tab or 0) > 0 and r.tab ~= ctx.tab then
		return false
	end
	if r.scope == "all" then
		return true
	end
	if ctx.itemId == nil then
		return false -- a whole tab: only "all" rules
	end
	if r.scope == "category" then
		return r.scopeId == ctx.category
	end
	return r.scopeId == ctx.itemId
end

local function permOf(r, key, source)
	local view = r.view == true
	return {view = view, deposit = view and r.deposit == true, withdraw = view and r.withdraw == true,
		limit = int(r.limit, -1) or -1, key = key, source = source, rule = r}
end

function S.resolve(rules, member, ctx, cfg)
	if (member.rank or 0) >= 3 then
		return LEADER
	end
	local best, bestScore
	for _, r in ipairs(rules or {}) do
		if S.matches(r, member, ctx) then
			local s = S.specificity(r)
			-- equal scores cannot happen for saved rules (one rule per S.ruleKey); the lower id wins if they do
			if not best or s > bestScore or (s == bestScore and (int(r.id, 0) or 0) < (int(best.id, 0) or 0)) then
				best, bestScore = r, s
			end
		end
	end
	if best then
		return permOf(best, "r" .. tostring(best.id or 0), "rule")
	end
	local d = S.defaultRule(member.rank or 1, cfg)
	return permOf(d, d.key, "default")
end

function S.tabOpen(rules, member, tab, cfg)
	return S.resolve(rules, member, {tab = tab}, cfg).view
end

local CLOSED = {view = false, deposit = false, withdraw = false, limit = 0, key = "closed", source = "closed"}

function S.itemPerm(rules, member, entry, cfg)
	if not S.tabOpen(rules, member, entry.tab, cfg) then
		return CLOSED
	end
	return S.resolve(rules, member, {tab = entry.tab, itemId = entry.itemId, category = entry.category}, cfg)
end

function S.remaining(limit, used)
	limit = int(limit, -1) or -1
	if limit < 0 then
		return nil
	end
	return math.max(0, limit - math.max(0, int(used, 0) or 0))
end

function S.newLeft(joinedAt, now, days)
	joinedAt, now, days = int(joinedAt, 0) or 0, int(now, 0) or 0, int(days, 0) or 0
	if joinedAt <= 0 or days <= 0 then
		return 0
	end
	return math.max(0, joinedAt + days * 86400 - now)
end

-- ---------------------------------------------------------------- who may change what
function S.canEditRules(member, settings)
	local rank = member and member.rank or 0
	return rank >= 3 or (rank == 2 and settings ~= nil and settings.viceEdit == true)
end

function S.isMemberRule(r, rankOf)
	if r.who == "rank" then
		return r.whoId == 1
	end
	local rank = rankOf and rankOf(r.whoId)
	return rank == 1
end

local function sameRule(a, b)
	return S.ruleKey(a) == S.ruleKey(b) and a.view == b.view and a.deposit == b.deposit and a.withdraw == b.withdraw
		and (int(a.limit, -1) or -1) == (int(b.limit, -1) or -1)
end

-- editor: the member who saves; old: the saved rules; sent: the list of the window; returns the full list to write
function S.mergeSave(editor, old, sent, rankOf, cfg, settings)
	if not S.canEditRules(editor, settings) then
		return nil, "Only the guild leader can change the stash permissions."
	end
	if type(sent) ~= "table" then
		return nil, "That rule is not valid."
	end
	local max = int((D(cfg).rules or {}).max, 60) or 60
	-- A missing or malformed list must never be treated as a request to clear permissions.
	for k in pairs(sent) do
		if type(k) ~= "number" or k < 1 or k > #sent or k % 1 ~= 0 then
			return nil, "That rule is not valid."
		end
	end
	local oldByKey = {}
	for _, r in ipairs(old or {}) do
		oldByKey[S.ruleKey(r)] = r
	end
	local list, seen = {}, {}
	for i = 1, #sent do
		local r, err = S.normRule(sent[i], cfg, rankOf)
		-- The window sends the full list. An unchanged, now inactive rule must not
		-- prevent editing other members. Never create or modify a departed player's rule.
		if not r and rankOf then
			local candidate = S.normRule(sent[i], cfg, nil)
			if candidate and candidate.who == "player" and not rankOf(candidate.whoId) then
				local prev = oldByKey[S.ruleKey(candidate)]
				if prev and sameRule(prev, candidate) then
					r = prev
				end
			end
		end
		if not r then
			return nil, err
		end
		local key = S.ruleKey(r)
		if seen[key] then
			return nil, "Two rules name the same who, items and tab."
		end
		seen[key] = true
		list[#list + 1] = r
	end
	if #list > max then
		return nil, string.format("At most %d stash rules.", max)
	end
	if (editor.rank or 0) < 3 then
		-- a vice-leader: every rule that is not a member rule must stay exactly as it was
		local keptOld, keptNew = {}, {}
		for _, r in ipairs(old or {}) do
			if not S.isMemberRule(r, rankOf) then
				keptOld[#keptOld + 1] = r
			end
		end
		for _, r in ipairs(list) do
			if not S.isMemberRule(r, rankOf) then
				keptNew[#keptNew + 1] = r
			end
		end
		local function sig(rs)
			local keys = {}
			for _, r in ipairs(rs) do
				keys[#keys + 1] = S.ruleKey(r) .. (r.view and "v" or "-") .. (r.deposit and "d" or "-") .. (r.withdraw and "w" or "-") .. tostring(r.limit)
			end
			table.sort(keys)
			return table.concat(keys, ";")
		end
		if sig(keptOld) ~= sig(keptNew) then
			return nil, "Vice-leaders may change only the rules of members."
		end
	end
	return list
end
S.sameRule = sameRule

function S.normSettings(s, cfg)
	local nd = D(cfg).newMemberDays or {}
	local max = int(nd.max, 30) or 30
	local days = int(type(s) == "table" and s.newDays or nil, int(nd.default, 0) or 0) or 0
	if days < 0 then
		days = 0
	end
	if days > max then
		days = max
	end
	return {viceEdit = type(s) == "table" and s.viceEdit == true or false, newDays = days}
end

-- ---------------------------------------------------------------- refusals
-- info = {member, active, exists, perm, used (today under perm.key), newLeft}
function S.withdrawError(info, cfg)
	if not info.member then
		return "Take items at the Guild Stash in your guild hall."
	end
	if not info.active then
		return "The Guild Stash is locked (no stash upgrade, or the rent is unpaid)."
	end
	if not info.exists then
		return "That item is no longer in the Guild Stash."
	end
	local perm = info.perm or CLOSED
	if not perm.view then
		return "That item is no longer in the Guild Stash."
	end
	if not perm.withdraw then
		return "Your stash rule does not let you take that item."
	end
	if (info.newLeft or 0) > 0 then
		local days = math.ceil(info.newLeft / 86400)
		return string.format("New members can take items from the Guild Stash after %d more day(s).", days)
	end
	local left = S.remaining(perm.limit, info.used)
	if left ~= nil and left <= 0 then
		return string.format("You took %d items today, the most your stash rule allows.", math.max(0, int(perm.limit, 0) or 0))
	end
	return nil
end

-- info = {tabExists, perm} (the item checks and the room are guild_core.lua C.depotPutError)
function S.depositError(info, cfg)
	if not info.tabExists then
		return "That tab does not exist."
	end
	local perm = info.perm or CLOSED
	if not perm.deposit then
		return "Your stash rule does not let you put that item into this tab."
	end
	return nil
end

-- info = {rank, exists, on (pin or unpin), pinned (pinned entries now)}
function S.pinError(info, cfg)
	if (info.rank or 0) < (int(D(cfg).pinRank, 2) or 2) then
		return "Only the guild leader and vice-leaders pin stash items."
	end
	if not info.exists then
		return "That item is no longer in the Guild Stash."
	end
	local max = int(D(cfg).pins, 8) or 8
	if info.on and (info.pinned or 0) >= max then
		return string.format("At most %d pinned items.", max)
	end
	return nil
end

-- info = {member (rank table), settings, owned (the stash upgrade), tabs (now)}
function S.buyTabError(info, cfg)
	if not info.member then
		return "You are not in a guild."
	end
	if not S.canEditRules(info.member, info.settings) then
		return "Only the guild leader (or a vice-leader the leader allows) buys Guild Stash tabs."
	end
	if not info.owned then
		return "Your guild hall has no Guild Stash yet (a hall upgrade)."
	end
	local _, max = tabsCfg(cfg)
	if (info.tabs or 0) >= max then
		return string.format("Your Guild Stash has all %d tabs.", max)
	end
	return nil
end

function S.tabName(name, cfg)
	if type(name) ~= "string" then
		return ""
	end
	local max = int((D(cfg).tabs or {}).nameMax, 20) or 20
	name = name:gsub("[%c]", ""):gsub("%s+", " "):gsub("^ ", ""):gsub(" $", "")
	name = name:gsub("[<>{}\\\"]", "")
	if #name > max then
		name = name:sub(1, max)
		-- no half UTF-8 letter at the end
		local last = name:byte(#name)
		while #name > 0 and last and last >= 128 do
			local lead = name:find("[\192-\255][\128-\191]*$")
			if not lead then
				break
			end
			local b = name:byte(lead)
			local need = b >= 240 and 4 or b >= 224 and 3 or 2
			if #name - lead + 1 < need then
				name = name:sub(1, lead - 1)
			end
			break
		end
		name = name:gsub(" $", "")
	end
	return name
end

function S.categoryOf(classes, cfg)
	local set = categorySet(cfg)
	for _, k in ipairs(classes or {}) do
		if set[k] then
			return k
		end
	end
	return "other"
end

-- ---------------------------------------------------------------- log
function S.ruleText(perm)
	if not perm or perm.source == "leader" then
		return "leader"
	end
	local r = perm.rule or {}
	if perm.source == "default" then
		return "rank default " .. tostring(r.whoId or "?")
	end
	local who = r.who == "player" and ("player " .. tostring(r.whoId)) or ("rank " .. tostring(r.whoId))
	local what = r.scope == "all" and "all items" or (r.scope .. " " .. tostring(r.scopeId))
	local tab = (r.tab or 0) > 0 and ("tab " .. r.tab) or "all tabs"
	return string.format("#%s %s, %s, %s", tostring(r.id or "?"), who, what, tab)
end

function S.logSuffix(tab, ruleText)
	local parts = {}
	if (int(tab, 0) or 0) > 0 then
		parts[#parts + 1] = "tab " .. int(tab, 0)
	end
	if ruleText and ruleText ~= "" then
		parts[#parts + 1] = "rule: " .. ruleText
	end
	if #parts == 0 then
		return ""
	end
	return " [" .. table.concat(parts, "; ") .. "]"
end

-- ---------------------------------------------------------------- the window
-- input = {guild = name, member, settings, rules, entries = {{id, itemId, clientId, name, count, tab, pinned, category}},
--          tabs (count), names = {[tab] = name}, base (the depot capacity), daily = {[key] = used today}, joinedAt, now,
--          active, owned, members = {{guid, name, rank}}, log = {lines}}
-- out = {guild, active, owned, role = {rank, edit, settings, buy, pin}, slots = {used, total}, tabs = {{n, name, count}},
--        maxTabs, freeTabs, items = {{id, c, n, k, t, p, g, w}}, pins, remaining (-1 unlimited), newLeft, rules (to
--        editors), defaults, settings, members (to editors), categories, log}
function S.view(input, cfg)
	local member = input.member or {rank = 1}
	local rules = input.rules or {}
	local free, max = tabsCfg(cfg)
	local tabs = S.tabCount((input.tabs or free) - free, cfg)
	local out = {guild = input.guild or "", active = input.active == true, owned = input.owned == true, maxTabs = max,
		freeTabs = free, ownedTabs = tabs, pinMax = int(D(cfg).pins, 8) or 8, newLeft = S.newLeft(input.joinedAt, input.now, (input.settings or {}).newDays)}
	if member.rank >= 3 then
		out.newLeft = 0
	end
	local edit = S.canEditRules(member, input.settings)
	out.role = {rank = member.rank, edit = edit, settings = member.rank >= 3, buy = edit,
		pin = member.rank >= (int(D(cfg).pinRank, 2) or 2)}
	local open, counts = {}, {}
	for t = 1, tabs do
		open[t] = S.tabOpen(rules, member, t, cfg)
		counts[t] = 0
	end
	local items, pins, used = {}, 0, 0
	for _, e in ipairs(input.entries or {}) do
		used = used + 1
		local t = (e.tab and e.tab >= 1 and e.tab <= tabs) and e.tab or 1
		if open[t] then
			local perm = S.itemPerm(rules, member, {tab = t, itemId = e.itemId, category = e.category}, cfg)
			if perm.view then
				counts[t] = counts[t] + 1
				items[#items + 1] = {id = e.id, i = e.itemId or 0, c = e.clientId or 0, n = e.name or "", k = e.count or 1, t = t,
					p = e.pinned and 1 or 0, g = e.category or "other", w = perm.withdraw and 1 or 0}
				if e.pinned then
					pins = pins + 1
				end
			end
		end
	end
	out.items, out.pins = items, pins
	out.slots = {used = used, total = S.capacity(input.base, tabs, cfg)}
	out.tabs = {}
	for t = 1, tabs do
		if open[t] then
			local perm = S.resolve(rules, member, {tab = t}, cfg)
			out.tabs[#out.tabs + 1] = {n = t, name = (input.names or {})[t] or "", count = counts[t], dep = perm.deposit and 1 or 0}
		end
	end
	local all = S.resolve(rules, member, {tab = 0}, cfg)
	local left = S.remaining(all.limit, (input.daily or {})[all.key])
	out.remaining = left == nil and -1 or left
	out.settings = S.normSettings(input.settings, cfg)
	out.defaults = {}
	for rank = 1, 2 do
		local d = S.defaultRule(rank, cfg)
		out.defaults[#out.defaults + 1] = {rank = rank, view = d.view, deposit = d.deposit, withdraw = d.withdraw, limit = d.limit}
	end
	local list = {}
	for _, r in ipairs(rules) do
		list[#list + 1] = {id = r.id, who = r.who, whoId = r.whoId, scope = r.scope, scopeId = r.scopeId, tab = r.tab,
			view = r.view, deposit = r.deposit, withdraw = r.withdraw, limit = r.limit}
	end
	out.rules = edit and list or {}
	out.members = edit and (input.members or {}) or {}
	out.categories = {}
	for _, c in ipairs(D(cfg).categories or {}) do
		out.categories[#out.categories + 1] = c.key
	end
	out.log = input.log or {}
	return out
end

return S
