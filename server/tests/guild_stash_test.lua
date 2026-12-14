-- Run from the server/ folder: luajit tests/guild_stash_test.lua (and lua5.3; CI runs both)
-- Guild Stash window (O1006): the pure rules of guild_stash_core.lua with the real guild_config.lua: tabs and room, the
-- rank defaults, rule cleaning, the most specific rule wins (player, item, category, tab, all tabs), a tab rule without
-- View closes the tab, the leader's full access, daily limits, the new member wait, who may edit (the leader, vice-leaders
-- on member rules when allowed), the Save merge, refusals and the window payload.
if not (ChaosTimezone and ChaosTimezone.date) then
	dofile("data/scripts/chaos/timezone_core.lua")
end
dofile("data/scripts/chaos/guild_core.lua")
dofile("data/scripts/chaos/guild_stash_core.lua")
local S = ChaosGuildStashCore
local C = ChaosGuildCore
local cfg = dofile("data/scripts/chaos/guild_config.lua")

local checks = 0
local function eq(a, b, m)
	checks = checks + 1
	if a ~= b then
		error((m or "") .. ": " .. tostring(a) .. " ~= " .. tostring(b), 2)
	end
end
local function ok(v, m)
	eq(not not v, true, m)
end

-- ---------------------------------------------------------------- config
local D = cfg.depot
eq(D.tabs.free, 1, "one free tab (owner)")
ok(D.tabs.max >= 2 and D.tabs.max <= 12, "a sane tab cap")
eq(D.defaults[1].limit, D.takePerDay, "the member default limit is takePerDay")
eq(D.defaults[2].limit, -1, "vice-leaders: no daily limit by default (as before O1006)")
eq(D.defaults[3], nil, "no default row for the leader: full access")
local catKeys = {}
for _, c in ipairs(D.categories) do
	ok(type(c.key) == "string" and type(c.name) == "string", "category " .. tostring(c.key))
	ok(not catKeys[c.key], "category once: " .. c.key)
	catKeys[c.key] = true
end
ok(catKeys.other, "an other category")
-- the categories are the player stash's routing classes
local stashCfg = dofile("data/scripts/chaos/stash_config.lua")
for _, a in ipairs(stashCfg.affinities) do
	ok(catKeys[a.key], "the stash class " .. a.key .. " is a guild stash category")
end
eq(cfg.tables.stashRules, "chaos_guild_stash_rules", "rules table")

-- ---------------------------------------------------------------- tabs and room
eq(S.tabCount(0, cfg), 1, "no tab bought: 1")
eq(S.tabCount(3, cfg), 4, "three bought")
eq(S.tabCount(99, cfg), D.tabs.max, "capped")
eq(S.tabCount(-5, cfg), 1, "never below the free tabs")
eq(S.capacity(30, 1, cfg), 30, "one tab: the depot capacity")
eq(S.capacity(30, 3, cfg), 30 + 2 * D.tabs.slots, "two bought tabs")
eq(S.capacity(C.depotCapacity(20, cfg), D.tabs.max, cfg), 90 + (D.tabs.max - 1) * D.tabs.slots, "the most room")
ok(S.capacity(C.depotCapacity(20, cfg), D.tabs.max, cfg) <= D.window.items, "the window reads every entry of the most room")

-- ---------------------------------------------------------------- rule cleaning
local members = {[100] = 1, [200] = 2, [300] = 3, [101] = 1}
local function rankOf(g) return members[g] end
local function rule(t)
	local r = {id = t.id, who = t.who or "rank", whoId = t.whoId or 1, scope = t.scope or "all", scopeId = t.scopeId,
		tab = t.tab or 0, view = t.view ~= false, deposit = t.deposit ~= false, withdraw = t.withdraw ~= false, limit = t.limit or -1}
	return assert(S.normRule(r, cfg, rankOf))
end
local r, err = S.normRule({who = "rank", whoId = 3, scope = "all"}, cfg, rankOf)
eq(r, nil, "no rule for the leader rank")
ok(err:find("leader"), "the leader reason")
r, err = S.normRule({who = "player", whoId = 300}, cfg, rankOf)
ok(err and err:find("leader"), "no rule for the leader as a player")
r, err = S.normRule({who = "player", whoId = 999}, cfg, rankOf)
ok(err and err:find("not a member"), "a player outside the guild")
r, err = S.normRule({who = "rank", whoId = 1, scope = "category", scopeId = "nope"}, cfg, rankOf)
ok(err and err:find("category"), "unknown category")
r, err = S.normRule({who = "rank", whoId = 1, scope = "item", scopeId = 0}, cfg, rankOf)
ok(err and err:find("item"), "item id 0")
r, err = S.normRule({who = "rank", whoId = 1, tab = D.tabs.max + 1}, cfg, rankOf)
ok(err and err:find("tab"), "tab above the cap")
eq((S.normRule({who = "x", whoId = 1}, cfg, rankOf)), nil, "unknown who")
eq((S.normRule("x", cfg, rankOf)), nil, "not a table")
eq((S.normRule({who = "rank", whoId = 1.5e300}, cfg, rankOf)), nil, "huge rank")
r = S.normRule({who = "rank", whoId = 1, limit = 1e9, view = "yes"}, cfg, rankOf)
eq(r.limit, D.rules.limitMax, "limit capped")
eq(r.view, false, "only true is true")
eq(r.scope, "all", "scope defaults to all")
eq(S.normRule({who = "rank", whoId = 1, limit = -7}, cfg, rankOf).limit, -1, "below -1 is unlimited")

-- ---------------------------------------------------------------- resolution
local m1 = {rank = 1, guid = 100}
local m1b = {rank = 1, guid = 101}
local v2 = {rank = 2, guid = 200}
local lead = {rank = 3, guid = 300}
local sword = {tab = 1, itemId = 2400, category = "weapons"}
local potion = {tab = 2, itemId = 7618, category = "supplies"}

local p = S.resolve({}, m1, sword, cfg)
eq(p.source, "default", "no rules: rank default")
eq(p.limit, D.takePerDay, "member default limit")
eq(p.key, "d1", "default key")
ok(p.view and p.deposit and p.withdraw, "member default: all three")
eq(S.resolve({}, v2, sword, cfg).limit, -1, "vice default unlimited")
local closedAll = {rule({id = 1, whoId = 1, view = false})}
p = S.resolve(closedAll, lead, sword, cfg)
eq(p.source, "leader", "the leader ignores rules")
ok(p.withdraw and p.limit == -1, "full access")

-- most specific wins: player > item > category > tab > all tabs
local rules = {
	rule({id = 1, whoId = 1, withdraw = false}),                                   -- rank 1, all, all tabs: no withdraw
	rule({id = 2, whoId = 1, tab = 2, limit = 5}),                                 -- rank 1, tab 2: withdraw 5
	rule({id = 3, whoId = 1, scope = "category", scopeId = "weapons", limit = 3}), -- rank 1, weapons
	rule({id = 4, whoId = 1, scope = "item", scopeId = 2400, withdraw = false}),   -- rank 1, the sword: no
	rule({id = 5, who = "player", whoId = 101, scope = "all", limit = 50}),        -- one member: all
}
eq(S.resolve(rules, m1, {tab = 1, itemId = 2401, category = "armor"}, cfg).key, "r1", "only the all-tabs rule")
eq(S.resolve(rules, m1, {tab = 1, itemId = 2401, category = "armor"}, cfg).withdraw, false, "no withdraw")
eq(S.resolve(rules, m1, {tab = 2, itemId = 2401, category = "armor"}, cfg).key, "r2", "the tab beats all tabs")
eq(S.resolve(rules, m1, {tab = 2, itemId = 2402, category = "weapons"}, cfg).key, "r3", "the category beats the tab")
eq(S.resolve(rules, m1, {tab = 2, itemId = 2400, category = "weapons"}, cfg).key, "r4", "the item beats the category")
eq(S.resolve(rules, m1b, {tab = 2, itemId = 2400, category = "weapons"}, cfg).key, "r5", "a player rule beats an item rule")
eq(S.resolve(rules, v2, sword, cfg).source, "default", "rank 1 rules leave vice-leaders alone")
-- a player rule of an item beats a player rule of all
local pr = {rule({id = 7, who = "player", whoId = 100}), rule({id = 8, who = "player", whoId = 100, scope = "item", scopeId = 2400, view = false})}
eq(S.resolve(pr, m1, sword, cfg).key, "r8", "player item over player all")
eq(S.resolve(pr, m1, sword, cfg).view, false, "hidden item")
eq(S.resolve(pr, m1, potion, cfg).key, "r7", "player all for another item")
-- deposit / withdraw need view
local noView = {rule({id = 9, whoId = 1, view = false, deposit = true, withdraw = true})}
p = S.resolve(noView, m1, sword, cfg)
ok(not p.deposit and not p.withdraw, "no view: no deposit, no withdraw")
-- equal specificity (never saved): the lower id wins
local twin = {rule({id = 12, whoId = 1, limit = 2}), rule({id = 11, whoId = 1, limit = 9})}
eq(S.resolve(twin, m1, sword, cfg).key, "r11", "lower id on a tie")

-- a tab rule without View closes the tab completely
local tabClosed = {
	rule({id = 20, whoId = 1, tab = 3, view = false}),
	rule({id = 21, whoId = 1, tab = 3, scope = "item", scopeId = 2400, view = true}),
}
eq(S.tabOpen(tabClosed, m1, 3, cfg), false, "tab 3 closed")
eq(S.tabOpen(tabClosed, m1, 1, cfg), true, "tab 1 open")
eq(S.itemPerm(tabClosed, m1, {tab = 3, itemId = 2400, category = "weapons"}, cfg).view, false, "the item rule cannot open a closed tab")
eq(S.itemPerm(tabClosed, m1, {tab = 1, itemId = 2400, category = "weapons"}, cfg).view, true, "elsewhere the item shows")
-- an item rule without view hides one item, the tab stays open
local oneHidden = {rule({id = 22, whoId = 1, scope = "item", scopeId = 2400, view = false})}
eq(S.tabOpen(oneHidden, m1, 1, cfg), true, "an item rule does not close the tab")
eq(S.itemPerm(oneHidden, m1, sword, cfg).view, false, "but hides the item")
-- a category rule does not count for a whole tab
eq(S.resolve({rule({id = 23, whoId = 1, scope = "category", scopeId = "weapons", view = false})}, m1, {tab = 1}, cfg).source,
	"default", "a tab is asked with all-rules only")
-- a tab rule with View opens a tab an all-tabs rule closed
local openOne = {rule({id = 24, whoId = 1, view = false}), rule({id = 25, whoId = 1, tab = 2})}
eq(S.tabOpen(openOne, m1, 1, cfg), false, "all tabs closed")
eq(S.tabOpen(openOne, m1, 2, cfg), true, "but tab 2 open")

-- ---------------------------------------------------------------- limits and the new member wait
eq(S.remaining(-1, 99), nil, "unlimited")
eq(S.remaining(20, 5), 15, "15 left")
eq(S.remaining(20, 25), 0, "never below 0")
eq(S.remaining(0, 0), 0, "a zero limit")
local day = 86400
eq(S.newLeft(0, 1000, 7), 0, "joined before the record (0): no wait")
eq(S.newLeft(1000, 1000 + day, 0), 0, "no wait set")
eq(S.newLeft(1000, 1000 + day, 3), 2 * day, "two days left")
eq(S.newLeft(1000, 1000 + 4 * day, 3), 0, "waited")

local function wErr(over)
	local info = {member = true, active = true, exists = true, perm = S.resolve({}, m1, sword, cfg), used = 0, newLeft = 0}
	for k, v in pairs(over or {}) do info[k] = v end
	return S.withdrawError(info, cfg)
end
eq(wErr(), nil, "a member takes")
ok(wErr({member = false}):find("guild hall"), "outside the hall")
ok(wErr({active = false}):find("locked"), "locked")
ok(wErr({exists = false}):find("no longer"), "second click")
ok(wErr({used = D.takePerDay}):find("today"), "daily limit")
eq(wErr({used = D.takePerDay - 1}), nil, "one left")
ok(wErr({newLeft = 1}):find("1 more day"), "a new member waits (rounded up)")
ok(wErr({newLeft = 2 * day + 5}):find("3 more day"), "three days")
ok(wErr({perm = S.resolve(noView, m1, sword, cfg)}):find("no longer"), "a hidden item reads as gone")
ok(wErr({perm = S.resolve(closedAll, m1, sword, cfg)}):find("no longer"), "closed")
ok(wErr({perm = S.resolve({rule({id = 1, whoId = 1, withdraw = false})}, m1, sword, cfg)}):find("does not let"), "no withdraw")
eq(wErr({perm = S.resolve({}, lead, sword, cfg), used = 999}), nil, "the leader has no limit")

eq(S.depositError({tabExists = true, perm = S.resolve({}, m1, sword, cfg)}, cfg), nil, "deposit")
ok(S.depositError({tabExists = false, perm = S.resolve({}, m1, sword, cfg)}, cfg):find("tab"), "no such tab")
ok(S.depositError({tabExists = true, perm = S.resolve({rule({id = 1, whoId = 1, deposit = false})}, m1, sword, cfg)}, cfg):find("does not let"), "no deposit")

-- ---------------------------------------------------------------- pins, tabs, names
eq(S.pinError({rank = 2, exists = true, on = true, pinned = 0}, cfg), nil, "a vice-leader pins")
ok(S.pinError({rank = 1, exists = true, on = true, pinned = 0}, cfg):find("vice"), "a member does not")
ok(S.pinError({rank = 3, exists = true, on = true, pinned = D.pins}, cfg):find("At most"), "pin cap")
eq(S.pinError({rank = 3, exists = true, on = false, pinned = D.pins}, cfg), nil, "unpin at the cap")
ok(S.pinError({rank = 3, exists = false, on = true, pinned = 0}, cfg):find("no longer"), "gone")

local function buy(over)
	local info = {member = lead, settings = {viceEdit = false}, owned = true, tabs = 1}
	for k, v in pairs(over or {}) do info[k] = v end
	return S.buyTabError(info, cfg)
end
eq(buy(), nil, "the leader buys")
ok(buy({member = v2}):find("leader"), "a vice-leader without edit rights does not")
eq(buy({member = v2, settings = {viceEdit = true}}), nil, "a vice-leader with edit rights does")
ok(buy({member = m1, settings = {viceEdit = true}}):find("leader"), "a member never")
ok(buy({owned = false}):find("no Guild Stash"), "no stash upgrade")
ok(buy({tabs = D.tabs.max}):find("all"), "at the cap")
ok(buy({member = false}):find("not in a guild"), "no guild")

eq(S.tabName("  Supplies  ", cfg), "Supplies", "trimmed")
eq(S.tabName("a\nb\tc", cfg), "abc", "control characters out")
eq(S.tabName("<b>x</b>", cfg), "bx/b", "markup characters out")
eq(#S.tabName(string.rep("x", 50), cfg), D.tabs.nameMax, "cut to nameMax")
eq(S.tabName(nil, cfg), "", "nil")
local accented = S.tabName(string.rep("a", D.tabs.nameMax - 1) .. "\195\167\195\163o", cfg) -- ...açã: no half letter at the end
eq(accented, string.rep("a", D.tabs.nameMax - 1), "a cut UTF-8 letter goes whole")
eq(S.tabName("Poções", cfg), "Poções", "pt-BR letters stay")

eq(S.categoryOf({"weapons", "armor"}, cfg), "weapons", "first class")
eq(S.categoryOf({"nope"}, cfg), "other", "unknown")
eq(S.categoryOf(nil, cfg), "other", "none")

-- ---------------------------------------------------------------- editing
eq(S.canEditRules(lead, nil), true, "the leader edits")
eq(S.canEditRules(v2, {viceEdit = false}), false, "vice-leaders only when allowed")
eq(S.canEditRules(v2, {viceEdit = true}), true, "allowed")
eq(S.canEditRules(m1, {viceEdit = true}), false, "members never")
eq(S.isMemberRule(rule({whoId = 1}), rankOf), true, "rank 1")
eq(S.isMemberRule(rule({whoId = 2}), rankOf), false, "rank 2")
eq(S.isMemberRule(rule({who = "player", whoId = 100}), rankOf), true, "a member player")
eq(S.isMemberRule(rule({who = "player", whoId = 200}), rankOf), false, "a vice-leader player")

local old = {rule({id = 1, whoId = 1, limit = 10}), rule({id = 2, whoId = 2, tab = 2, view = false})}
local list, e = S.mergeSave(m1, old, {}, rankOf, cfg, {viceEdit = true})
ok(not list and e:find("leader"), "a member cannot save")
list = S.mergeSave(lead, old, {{who = "rank", whoId = 1, limit = 3}}, rankOf, cfg, {})
eq(#list, 1, "the leader replaces everything")
eq(list[1].limit, 3, "new limit")
list, e = S.mergeSave(lead, old, {{who = "rank", whoId = 1}, {who = "rank", whoId = 1}}, rankOf, cfg, {})
ok(not list and e:find("same"), "duplicate who / items / tab")
list, e = S.mergeSave(lead, old, {{who = "rank", whoId = 3}}, rankOf, cfg, {})
ok(not list and e:find("leader"), "a leader rule refused")
local many = {}
for i = 1, D.rules.max + 1 do many[i] = {who = "rank", whoId = 1, scope = "item", scopeId = i} end
list, e = S.mergeSave(lead, {}, many, rankOf, cfg, {})
ok(not list and e:find("At most"), "rule cap")
-- a vice-leader with edit rights: member rules only
list = S.mergeSave(v2, old, {{who = "rank", whoId = 1, limit = 4}, {who = "rank", whoId = 2, tab = 2, view = false, deposit = true, withdraw = true},
	{who = "player", whoId = 100, scope = "category", scopeId = "gems"}}, rankOf, cfg, {viceEdit = true})
ok(list and #list == 3, "a vice-leader changes member rules")
list, e = S.mergeSave(v2, old, {{who = "rank", whoId = 1, limit = 4}}, rankOf, cfg, {viceEdit = true})
ok(not list and e:find("only the rules of members"), "a vice-leader cannot drop the rank 2 rule")
list, e = S.mergeSave(v2, old, {{who = "rank", whoId = 1}, {who = "rank", whoId = 2, tab = 2, view = true}}, rankOf, cfg, {viceEdit = true})
ok(not list and e:find("only the rules of members"), "nor change it")
list, e = S.mergeSave(v2, old, {{who = "rank", whoId = 1}, {who = "rank", whoId = 2, tab = 2, view = false, deposit = true, withdraw = true},
	{who = "player", whoId = 200}}, rankOf, cfg, {viceEdit = true})
ok(not list and e:find("only the rules of members"), "nor add a rule for a vice-leader player")
list, e = S.mergeSave(v2, old, {}, rankOf, cfg, {viceEdit = false})
ok(not list and e:find("leader"), "a vice-leader without the right")
-- a departed member's rule in old: untouched stays valid so vice-leaders can save member rules; changing or adding fails
local oldDep = {old[1], old[2], assert(S.normRule({id = 3, who = "player", whoId = 999, view = true, deposit = false, withdraw = false, limit = 1}, cfg, nil))}
list, e = S.mergeSave(v2, oldDep, {{who = "rank", whoId = 1, limit = 5}, {who = "rank", whoId = 2, tab = 2, view = false, deposit = true, withdraw = true},
	{who = "player", whoId = 999, view = true, deposit = false, withdraw = false, limit = 1}}, rankOf, cfg, {viceEdit = true})
ok(list and #list == 3, "vice-leader saves when a departed member rule stays untouched: " .. tostring(e))
list, e = S.mergeSave(v2, oldDep, {{who = "rank", whoId = 1, limit = 5}, {who = "rank", whoId = 2, tab = 2, view = false, deposit = true, withdraw = true},
	{who = "player", whoId = 999, view = true, deposit = true, withdraw = false, limit = 1}}, rankOf, cfg, {viceEdit = true})
ok(not list and e:find("not a member"), "editing a departed member's rule still fails")
list, e = S.mergeSave(lead, oldDep, {{who = "rank", whoId = 1, limit = 5}, {who = "player", whoId = 888, view = true}}, rankOf, cfg, {})
ok(not list and e:find("not a member"), "adding a new rule for a non-member still fails")
list = S.mergeSave(lead, oldDep, {{who = "rank", whoId = 1, limit = 5}}, rankOf, cfg, {})
ok(list and #list == 1, "the leader can drop a departed member's rule")

local st = S.normSettings({viceEdit = true, newDays = 99}, cfg)
eq(st.viceEdit, true, "vice edit")
eq(st.newDays, D.newMemberDays.max, "days capped")
eq(S.normSettings({newDays = -3}, cfg).newDays, 0, "no negative days")
eq(S.normSettings(nil, cfg).newDays, D.newMemberDays.default, "default days")
eq(S.normSettings("x", cfg).viceEdit, false, "garbage")

-- ---------------------------------------------------------------- log
ok(S.ruleText(S.resolve({}, m1, sword, cfg)):find("rank default 1"), "default text")
eq(S.ruleText(S.resolve({}, lead, sword, cfg)), "leader", "leader text")
ok(S.ruleText(S.resolve(rules, m1, {tab = 2, itemId = 2402, category = "weapons"}, cfg)):find("#3 rank 1, category weapons, all tabs"), "rule text")
eq(S.logSuffix(2, "leader"), " [tab 2; rule: leader]", "suffix")
eq(S.logSuffix(0, nil), "", "no suffix")

-- ---------------------------------------------------------------- the window
local entries = {
	{id = 1, itemId = 2400, clientId = 3264, name = "sword", count = 1, tab = 1, pinned = true, category = "weapons"},
	{id = 2, itemId = 7618, clientId = 266, name = "health potion", count = 100, tab = 2, pinned = false, category = "supplies"},
	{id = 3, itemId = 2472, clientId = 3366, name = "armor", count = 1, tab = 3, pinned = false, category = "armor"},
	{id = 4, itemId = 2401, clientId = 3265, name = "club", count = 1, tab = 9, pinned = false, category = "weapons"}, -- a tab no longer there
}
local input = {guild = "Embers", member = m1, settings = {viceEdit = false, newDays = 2}, rules = tabClosed, entries = entries,
	tabs = 3, names = {[2] = "Supplies"}, base = 30, daily = {d1 = 4}, joinedAt = 1000, now = 1000 + day, active = true, owned = true,
	members = {{guid = 100, name = "A", rank = 1}}}
local v = S.view(input, cfg)
eq(v.guild, "Embers", "name")
eq(#v.tabs, 2, "tab 3 is closed for members: not sent")
eq(v.tabs[2].name, "Supplies", "tab name")
eq(v.slots.used, 4, "every entry uses room, hidden or not")
eq(v.slots.total, 30 + 2 * D.tabs.slots, "room of three tabs")
eq(v.ownedTabs, 3, "every tab the guild has (a closed one too)")
eq(v.items[1].i ~= nil, true, "the server item id for an item rule")
eq(#v.items, 3, "the armor of the closed tab is not sent")
eq(v.items[3].t, 1, "an entry of a missing tab shows in tab 1")
eq(v.items[1].p, 1, "pinned")
eq(v.pins, 1, "one pin")
eq(v.remaining, D.takePerDay - 4, "remaining today")
eq(v.newLeft, day, "one day to wait")
eq(v.role.edit, false, "a member does not edit")
eq(#v.rules, 0, "rules go to editors only")
eq(#v.members, 0, "members go to editors only")
eq(#v.defaults, 2, "two rank defaults")
input.member = lead
v = S.view(input, cfg)
eq(#v.tabs, 3, "the leader sees every tab")
eq(#v.items, 4, "and every item")
eq(v.remaining, -1, "Unlimited")
eq(v.newLeft, 0, "the leader never waits")
ok(v.role.edit and v.role.settings and v.role.buy and v.role.pin, "the leader may do everything")
eq(#v.rules, 2, "rules for the editor")
eq(v.tabs[1].dep, 1, "deposit flag of a tab")
input.member = v2
input.settings = {viceEdit = true}
v = S.view(input, cfg)
ok(v.role.edit and not v.role.settings, "a vice-leader with the right edits rules, not settings")

print(string.format("guild_stash_test: %d checks passed", checks))
