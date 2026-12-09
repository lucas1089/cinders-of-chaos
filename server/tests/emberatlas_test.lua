-- Run from the server/ folder: luajit tests/emberatlas_test.lua (and lua5.3; CI runs both)
-- Ember Atlas (O871 phase 3, docs/ENDGAME_ATLAS.md section 2): the tree of emberatlas_config.lua (five regions, two
-- keystones a branch, a junction between neighbour branches, the layout, the costs against the points), the sites of
-- emberatlas_core.lua (Descent, Tower and Pocket grids from their records, Rift and Waystone carried over), the effects
-- of one region (centre everywhere, a branch in its region, a junction in its two, caps, the keystone of the region only),
-- sanitize, the payloads in English and pt-BR, the opcode and storage block, and emberatlas.lua on a mocked engine (off:
-- silent; on: hello, open, alloc, refund, the free first reset, then a paid one).

local checks, failures = 0, 0
local function ok(cond, label)
	checks = checks + 1
	if not cond then
		failures = failures + 1
		print("FAIL " .. label)
	end
end
local function eq(a, b, label)
	ok(a == b, label .. " (" .. tostring(a) .. " ~= " .. tostring(b) .. ")")
end

dofile("data/scripts/chaos/emberatlas_core.lua")
local E = ChaosEmberAtlasCore
local cfg = dofile("data/scripts/chaos/emberatlas_config.lua")

-- ------------------------------------------------------------------ the config
eq(cfg.enabled, false, "ships off")
eq(#cfg.regions, 5, "five regions")
local keys = {}
for _, r in ipairs(cfg.regions) do
	keys[#keys + 1] = r.key
end
eq(table.concat(keys, ","), "rift,waystone,descent,tower,pocket", "regions in ring order")

local idx = E.index(cfg)
local kinds, byRegion = {}, {}
for _, n in ipairs(idx.list) do
	kinds[n.kind] = (kinds[n.kind] or 0) + 1
	ok(type(n.name) == "string" and n.name ~= "", "node " .. n.id .. " has a name")
	ok(type(n.pt) == "string" and n.pt ~= "", "node " .. n.id .. " has a pt-BR name")
	ok(type(n.regions) == "table" and #n.regions >= 1, "node " .. n.id .. " counts somewhere")
	for _, s in ipairs(n.stats or {}) do
		ok(cfg.caps[s.stat] ~= nil, "node " .. n.id .. " stat " .. tostring(s.stat) .. " has a cap")
		ok(cfg.statText[s.stat] and cfg.statText[s.stat][1] and cfg.statText[s.stat][2], "stat text en + pt: " .. tostring(s.stat))
	end
	if n.kind == "keystone" then
		local ks = cfg.keystones[n.keystone]
		ok(ks ~= nil, "keystone " .. n.id .. " has its fields")
		eq(ks and ks.region, n.regions[1], "keystone " .. n.id .. " acts in its branch's region")
		ok(n.text and n.text[1] and n.text[2], "keystone " .. n.id .. " has text in both languages")
		byRegion[n.regions[1]] = (byRegion[n.regions[1]] or 0) + 1
	end
end
eq(kinds.start, 1, "one start")
eq(kinds.keystone, 10, "ten keystones")
eq(kinds.junction, 5, "five junctions")
for _, r in ipairs(cfg.regions) do
	eq(byRegion[r.key], 2, "two keystones in " .. r.key)
end
local ksKeys = 0
for _ in pairs(cfg.keystones) do
	ksKeys = ksKeys + 1
end
eq(ksKeys, 10, "every keystone key is on a node")
eq(#idx.list, 1 + 5 + 5 + 5 * 14 + 5, "86 nodes")

-- junctions: between a region and the next one, linked from both branches, counting in both
for i = 1, 5 do
	local j = idx.byId[600 + i]
	local a, b = cfg.regions[i].key, cfg.regions[i % 5 + 1].key
	ok(j ~= nil, "junction " .. i)
	eq(j.regions[1] .. "-" .. j.regions[2], a .. "-" .. b, "junction " .. i .. " regions")
	ok(idx.adj[j.id][i * 100 + 8] and idx.adj[j.id][(i % 5 + 1) * 100 + 5], "junction " .. i .. " links both branches")
end
local pin = {}
for _, n in ipairs(idx.list) do
	if n.pinnacle then
		pin[#pin + 1] = n.pinnacle
	end
end
eq(table.concat(pin, ","), "malgrath,vhoss,talath,varkhul", "the four Pinnacle bosses sit at junctions")
local pc = dofile("data/scripts/chaos/pinnacle_config.lua")
local pkeys = {}
for _, b in ipairs(pc.bosses) do
	pkeys[b.key] = true
end
for _, k in ipairs(pin) do
	ok(pkeys[k], "pinnacle key exists: " .. k)
end

-- layout: no two nodes crowd, no link through a node, everything reachable
local probs = E.layoutProblems(cfg, 55, 18)
eq(#probs, 0, "layout: " .. table.concat(probs, "; "))

-- costs against points: nobody holds everything (docs/ENDGAME_ATLAS.md 2.2)
eq(E.treeCost(cfg), 275, "the tree costs 275")
local sitesMax = E.points(cfg, {riftMax = 96, waystoneMax = 75})
eq(sitesMax.max, 226, "the sites give 226 with the old grids")
ok(sitesMax.max < E.treeCost(cfg), "more tree than points")
local ratio = sitesMax.max / E.treeCost(cfg)
ok(ratio > 0.7 and ratio < 0.95, "points about 0.8 of the tree: " .. ratio)

-- ------------------------------------------------------------------ sites
do
	local none = E.points(cfg, {})
	eq(none.earned, 0, "no facts, no points")
	eq(none.byRegion.descent.max, 20, "descent grid 20")
	eq(none.byRegion.tower.max, 20, "tower grid 20")
	eq(none.byRegion.pocket.max, 15, "pocket grid 15")
	local p = E.points(cfg, {descent = {best = 9, clear = 0}, tower = {best = 23}, pocket = {bosses = 3, kills = 30},
		rift = 10, riftMax = 96, waystone = 999, waystoneMax = 75})
	eq(p.byRegion.descent.earned, 8 + 2, "depth 1-8 one each, depth 9 two")
	eq(p.byRegion.tower.earned, 4, "floors 5, 10, 15, 20")
	eq(p.byRegion.pocket.earned, 3 + 2, "three bosses, kills 10 / 25")
	eq(p.byRegion.rift.earned, 10, "rift carried")
	eq(p.byRegion.waystone.earned, 75, "waystone capped at its grid")
	eq(p.earned, 10 + 4 + 5 + 10 + 75, "total")
	local full = E.points(cfg, {descent = {best = 12, clear = 1}, tower = {best = 400}, pocket = {bosses = 30, kills = 9999}})
	eq(full.byRegion.descent.earned + full.byRegion.tower.earned + full.byRegion.pocket.earned, 55, "full new grids")
	local d = E.doneCells(cfg, {descent = {best = 12, clear = 1}})
	ok(d.d12 and d.dclear, "cells d12 and dclear")
	eq(E.points(cfg, {rift = -5, riftMax = 96}).earned, 0, "negative clamps to 0")
end

-- ------------------------------------------------------------------ tree rules
do
	local alloc = {}
	ok(E.canAllocate(cfg, alloc, 2, 10), "a spoke next to the start")
	local okFar, why = E.canAllocate(cfg, alloc, 101, 10)
	ok(not okFar and why == "path", "a gate needs its spoke")
	alloc[2] = true
	ok(E.canAllocate(cfg, alloc, 101, 10), "gate after the spoke")
	local okPts, whyPts = E.canAllocate(cfg, alloc, 101, 1)
	ok(not okPts and whyPts == "points", "a small node costs 2")
	-- walk to both rift keystones; only one at a time
	for _, id in ipairs({101, 102, 109, 110, 111, 112}) do
		alloc[id] = true
	end
	ok(E.canAllocate(cfg, alloc, 113, 99), "keystone reachable from the trunk")
	alloc[113] = true
	local okKs, whyKs = E.canAllocate(cfg, alloc, 114, 99)
	ok(not okKs and whyKs == "keystone", "one keystone over the whole tree")
	-- a keystone of another region is refused too
	eq(E.keystoneHeld(cfg, alloc).id, 113, "the keystone held")
	-- refunding a bridge is refused, a leaf is fine
	ok(not E.canRefund(cfg, alloc, 101), "bridge refused")
	ok(E.canRefund(cfg, alloc, 113), "leaf refunded")
	eq(E.spent(cfg, alloc), 2 + 2 + 4 + 2 + 2 + 4 + 2 + 6, "spent")
	-- sanitize: over budget drops the far nodes, unknown ids drop, two keystones keep the first
	local loaded = {[2] = true, [101] = true, [102] = true, [9999] = true}
	local clean, changed = E.sanitize(cfg, loaded, 8)
	ok(changed and not clean[9999], "unknown id dropped")
	eq(E.spent(cfg, clean), 8, "fits the budget")
	local small = E.sanitize(cfg, {[2] = true, [101] = true, [102] = true}, 4)
	ok(small[2] and small[101] and not small[102], "farthest node goes first")
	-- the junction: from the rift's next-side notable
	local j = {[2] = true, [101] = true, [102] = true, [106] = true, [107] = true, [108] = true}
	ok(E.canAllocate(cfg, j, 601, 99), "junction from the rift side")
	local j2 = {[3] = true, [201] = true, [202] = true, [203] = true, [204] = true, [205] = true}
	ok(E.canAllocate(cfg, j2, 601, 99), "junction from the waystone side")
	ok(not E.canAllocate(cfg, {[2] = true}, 601, 99), "junction not from the centre")
end

-- ------------------------------------------------------------------ effects
do
	local fx0 = E.effects(cfg, {}, "rift")
	eq(fx0.density, 0, "nothing allocated, nothing given")
	eq(fx0.keystone, nil, "no keystone")
	local alloc = {[2] = true, [101] = true, [102] = true, [106] = true, [107] = true, [108] = true, [601] = true}
	local rift = E.effects(cfg, alloc, "rift")
	-- spoke 2 density 3, gate density 4, attunement density 5 + elite 5, 106/107 omenKey 5 + 5, 108 omenKey 10 + elite 6,
	-- junction 601 elite 6 + keyChance 3
	eq(rift.density, 3 + 4 + 5, "rift density")
	eq(rift.elite, 5 + 6 + 6, "rift elite with the junction")
	eq(rift.omenKey, 20, "omen key")
	eq(rift.keyChance, 3, "junction key chance")
	local way = E.effects(cfg, alloc, "waystone")
	eq(way.density, 3, "only the centre spoke counts in the waystones")
	eq(way.elite, 6, "the junction counts in the waystones too")
	eq(way.omenKey, 0, "rift branch nodes stay in the rift")
	local desc = E.effects(cfg, alloc, "descent")
	eq(desc.elite, 0, "the junction does not count in a third region")
	-- caps
	local many = {}
	for _, n in ipairs(idx.list) do
		if n.kind ~= "keystone" and n.kind ~= "start" then
			many[n.id] = true
		end
	end
	for _, r in ipairs(cfg.regions) do
		local fx = E.effects(cfg, many, r.key)
		for k, cap in pairs(cfg.caps) do
			ok(fx[k] <= cap, r.key .. " " .. k .. " capped")
		end
	end
	local capped = 0
	for k, cap in pairs(cfg.caps) do
		if E.effects(cfg, many, "rift")[k] == cap then
			capped = capped + 1
		end
	end
	ok(capped >= 1, "a full rift tree meets a cap")
	-- the keystone acts in its own region only
	local ks = {[2] = true, [101] = true, [102] = true, [109] = true, [110] = true, [111] = true, [112] = true, [113] = true}
	local rfx = E.effects(cfg, ks, "rift")
	eq(rfx.keystone, "lone_cinder", "keystone in the rift")
	eq(rfx.oneLife, true, "its fields pass on")
	eq(rfx.rewardMult, 60, "reward")
	eq(rfx.region, nil, "no region field in the effects")
	eq(E.effects(cfg, ks, "tower").keystone, nil, "not in the tower")
end

-- ------------------------------------------------------------------ text and payloads
do
	local n = idx.byId[601]
	local en = E.nodeLines(cfg, n, "en", {malgrath = "Ascended Malgrath"})
	ok(en[#en - 1] == "Counts in Rifts and in Waystone Ladder.", "junction line: " .. tostring(en[#en - 1]))
	eq(en[#en], "Pinnacle junction: Ascended Malgrath", "pinnacle line")
	local pt = E.nodeLines(cfg, n, "pt-BR", {malgrath = "Ascended Malgrath"})
	eq(pt[#pt - 1], "Vale em Fendas e em Escada das Pedras-Guia.", "junction line pt-BR")
	eq(pt[1], "+6% de monstros mágicos, raros e lendários", "stat pt-BR")
	eq(E.nodeLines(cfg, idx.byId[2], "en")[2], "Counts in every region.", "centre line")
	eq(E.nodeLines(cfg, idx.byId[101], "pt-BR")[2], "Vale em Fendas.", "branch line pt-BR")
	local tree = E.treePayload(cfg, "pt-BR", {})
	eq(#tree.nodes, #idx.list, "every node in the tree")
	eq(tree.nodes[1].n, "Coração das Brasas", "names in pt-BR")
	eq(tree.cost, 275, "tree cost in the payload")
	eq(#tree.regions, 5, "regions in the payload")
	local treeEn = E.treePayload(cfg, "en", {})
	eq(treeEn.regions[2].n, "Waystone Ladder", "region names in English")
	local st = {alloc = {[2] = true, [101] = true}, freeUsed = 0, first = true}
	local pts = E.points(cfg, {rift = 30, riftMax = 96, waystoneMax = 75})
	local sp = E.statePayload(cfg, st, pts, "en")
	eq(sp.earned, 30, "earned")
	eq(sp.spent, 4, "spent")
	eq(sp.points, 26, "points left")
	eq(table.concat(sp.alloc, ","), "2,101", "alloc sorted")
	eq(sp.reset.free, true, "the first reset is free")
	eq(sp.reset.gold, 0, "free: no gold")
	eq(sp.first, true, "first open flag")
	eq(sp.totals[1].region, "rift", "totals start with the rift")
	ok(#sp.totals == 5, "the centre spoke counts in every region: " .. #sp.totals)
	st.freeUsed = 1
	local paid = E.statePayload(cfg, st, pts, "pt-BR")
	eq(paid.reset.free, false, "then paid")
	eq(paid.reset.gold, math.floor(250000 * 2 * 0.8), "paid reset gold")
	eq(paid.orb, "Orbe da Convulsão", "orb name pt-BR")
end

-- ------------------------------------------------------------------ opcode and storage
do
	_G.Chaos = nil
	_G.ChaosOpcodes = nil
	dofile("data/scripts/chaos/chaos_constants.lua")
	eq(ChaosOpcodes.emberAtlas, 184, "opcode 184")
	eq(ChaosOpcodes.emberAtlas, cfg.opcode, "config opcode")
	eq(Chaos.storage.emberAtlas, cfg.storage, "storage block")
	eq(Chaos.tables.emberAtlas, cfg.table, "table")
	local seen = {}
	for name, v in pairs(ChaosOpcodes) do
		if v == 184 then
			ok(name == "emberAtlas", "no other ChaosOpcodes is 184: " .. name)
		end
		seen[v] = true
	end
	for _, ref in ipairs({1, 67, 73, 89, 91, 92, 99, 106, 107, 136, 181, 201, 202, 140, 144, 145, 146, 210, 212, 213, 230, 246}) do
		ok(ref ~= 184, "not a reference / base client opcode")
	end
	for k, v in pairs(Chaos.storage) do
		if type(v) == "number" and k ~= "emberAtlas" then
			ok(v < cfg.storage or v > cfg.storage + 9, "storage block free of " .. k)
		end
	end
end

-- ------------------------------------------------------------------ emberatlas.lua on a mocked engine
do
	local rows = {}
	local sent = {}
	local events = {}
	local facts = {descent = {best_depth = 9, best_clear = 0}, tower = {b = 23}, pocket = {n = 3, k = 30}}
	_G.db = {
		query = function(q)
			local id, nodes = q:match("VALUES %((%d+), '([^']*)'")
			if id then
				rows[tonumber(id)] = nodes
			end
			return true
		end,
		storeQuery = function(q)
			local id = tonumber(q:match("`player_id` = (%d+)"))
			if id and rows[id] then
				return id
			end
			return false
		end,
		escapeString = function(s)
			return "'" .. s .. "'"
		end
	}
	_G.result = {getString = function(rid) return rows[rid] end, free = function() end}
	_G.json = {encode = function(t) return t end}
	local function ctor(name)
		local ev = {}
		function ev.type() end
		function ev.register() end
		events[name] = ev
		return ev
	end
	_G.CreatureEvent = ctor
	_G.MESSAGE_INFO_DESCR = 2
	local function mkPlayer(guid, cid)
		local p = {guid = guid, cid = cid, gold = 1000000, orbs = 3, msgs = {}, level = 500, st = {}}
		function p:getLevel() return self.level end
		function p:getGuid() return self.guid end
		function p:getId() return self.cid end
		function p:getItemCount() return self.orbs end
		function p:removeItem(_, n) self.orbs = self.orbs - n return true end
		function p:sendTextMessage(_, text) self.msgs[#self.msgs + 1] = text end
		function p:registerEvent() end
		function p:getStorageValue(k) return self.st[k] or -1 end
		function p:setStorageValue(k, v) self.st[k] = v end
		return p
	end
	Chaos.send = function(player, op, action, data)
		sent[#sent + 1] = {op = op, action = action, data = data}
	end
	Chaos.sendChunked = function(player, op, payload)
		sent[#sent + 1] = {op = op, action = payload.action, data = payload.data}
	end
	Chaos.decode = function(b) return b end
	Chaos.limited = function() return false end
	Chaos.lang = function() return "en" end
	Chaos.t = function(_, s, ...) return select("#", ...) > 0 and string.format(s, ...) or s end
	Chaos.tx = function(_, s) return s end
	Chaos.pay = function(player, n)
		if player.gold < n then
			return false
		end
		player.gold = player.gold - n
		return true
	end
	Chaos.select = function(q)
		if q:find("descent") then
			return {facts.descent}
		elseif q:find("tower") then
			return {facts.tower}
		elseif q:find("pocketboss") then
			return {facts.pocket}
		end
		return {}
	end
	-- the old atlases: 10 rift points, 5 waystone points
	ChaosAtlas = {get = function() return {done = {}} end}
	ChaosAtlasConfig = {}
	ChaosRiftConfig = {}
	local A = ChaosAtlasCore
	local oldEarned, oldMax = A.earned, A.maxPoints
	A.earned = function() return 10 end
	A.maxPoints = function() return 96 end
	ChaosWaystoneAtlasCore = {earned = function() return 5 end, maxPoints = function() return 75 end}
	ChaosWaystoneAtlas = {get = function() return {done = {}} end, config = {}, tiersConfig = function() return {} end}

	ChaosEmberAtlasConfig = cfg
	dofile("data/scripts/chaos/emberatlas.lua")
	local X = ChaosEmberAtlas
	local p = mkPlayer(500, 9001)
	local ext = events.ChaosEmberAtlasExtended
	-- off: silent
	events.ChaosEmberAtlasLogin.onLogin(p)
	eq(#sent, 0, "off: no hello")
	ext.onExtendedOpcode(p, 184, {action = "open"})
	eq(#sent, 0, "off: open answers nothing")
	eq(next(X.effects(p, "rift")), nil, "off: no effects")
	-- on
	cfg.enabled = true
	events.ChaosEmberAtlasLogin.onLogin(p)
	eq(sent[#sent].action, "hello", "hello at login")
	ext.onExtendedOpcode(p, 184, {action = "open"})
	eq(sent[#sent - 1].action, "tree", "tree first")
	local s = sent[#sent].data
	eq(sent[#sent].action, "state", "then the state")
	-- 10 rift + 5 waystone + descent 10 + tower 4 + pocket 5
	eq(s.earned, 34, "points from every region")
	eq(s.first, true, "first open")
	eq(p.st[cfg.storage], 1, "first open stored")
	ext.onExtendedOpcode(p, 184, {action = "open"})
	eq(sent[#sent].data.first, false, "second open is not the first")
	eq(sent[#sent - 1].action, "state", "no second tree")
	-- allocate along the rift branch
	for _, id in ipairs({2, 101, 102}) do
		ext.onExtendedOpcode(p, 184, {action = "alloc", data = {id = id}})
	end
	eq(rows[500], "2,101,102", "saved")
	eq(sent[#sent].data.points, 34 - 8, "spent 8")
	ext.onExtendedOpcode(p, 184, {action = "alloc", data = {id = 501}})
	ok(sent[#sent].data.msg and sent[#sent].data.msg:find("not connected"), "far node refused")
	eq(X.effects(p, "rift").density, 12, "effects through the engine file")
	-- refund a leaf with gold
	ext.onExtendedOpcode(p, 184, {action = "refund", data = {id = 101, pay = "gold"}})
	ok(sent[#sent].data.msg:find("depend"), "bridge refused")
	ext.onExtendedOpcode(p, 184, {action = "refund", data = {id = 102, pay = "gold"}})
	eq(p.gold, 750000, "250k paid")
	eq(rows[500], "2,101", "refund saved")
	-- the first reset is free, the next one costs
	ext.onExtendedOpcode(p, 184, {action = "reset", data = {pay = "gold"}})
	eq(rows[500], "", "reset")
	eq(p.gold, 750000, "the first reset is free")
	eq(p.st[cfg.storage + 1], 1, "free reset used")
	ext.onExtendedOpcode(p, 184, {action = "alloc", data = {id = 2}})
	ext.onExtendedOpcode(p, 184, {action = "reset", data = {pay = "orb"}})
	eq(p.orbs, 2, "the second reset costs an orb")
	-- below the level
	local young = mkPlayer(501, 9002)
	young.level = cfg.minLevel - 1
	local before = #sent
	events.ChaosEmberAtlasLogin.onLogin(young)
	ext.onExtendedOpcode(young, 184, {action = "open"})
	eq(#sent, before, "below the level: nothing sent")
	ok(young.msgs[1] and young.msgs[1]:find(tostring(cfg.minLevel)), "names the level")
	-- a relog reloads and sanitizes against fewer points
	rows[500] = "2,101,102,109,110,111"
	facts.descent = {best_depth = 0, best_clear = 0}
	facts.tower = {b = 0}
	facts.pocket = {n = 0, k = 0}
	A.earned = function() return 0 end
	ChaosWaystoneAtlasCore.earned = function() return 0 end
	events.ChaosEmberAtlasLogout.onLogout(p)
	events.ChaosEmberAtlasLogin.onLogin(p)
	ext.onExtendedOpcode(p, 184, {action = "open"})
	eq(sent[#sent].data.spent, 0, "no points: the allocation is cleared")
	eq(rows[500], "", "and saved")
	A.earned, A.maxPoints = oldEarned, oldMax
	cfg.enabled = false
end

print(string.format("emberatlas_test: %d checks, %d failures", checks, failures))
if failures > 0 then
	os.exit(1)
end
