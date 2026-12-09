-- Trending builds without engine calls (O409; build_trends.lua, tests/build_trends_test.lua). Lua 5.1 / LuaJIT and 5.3.
--
--   K.isKeystoneFlag(key)                      a keystone's flag: "ks", "ar" or "rt" and a capital (passivetree_data.lua stats)
--   K.keystones(tree, nodes, variantKey)       the sorted keystone flags a tree takes (a node's variant for the class)
--   K.signature(flags)                         "ksBulwark+ksCleavingArc" ("" = no keystone): the build's bucket
--   K.group(chars, cfg)                        per class the builds of a snapshot, most played first (see there)
--   K.representative(members)                  the member whose tree is closest to the bucket's majority
--   K.classIndex(vocId)                        the full build code's class byte of a vocation (client buildcode.lua)
--   K.encodeFull(vocId, level, treeCode)       a full build code "CC1-..." of class, level and tree (no spells, no gear)
--   K.keystoneNames(flags, names)              "Bulwark, Cleaving Arc" ("" for none)
--   K.schemaSql(tbl)                           CREATE TABLE IF NOT EXISTS (sql/chaos_build_trends.sql)
--   O873 build diversity (a build = rotation + element + keystones):
--   K.rotation(states, forms, opts)            the build's rotation: its top ranked attack spells and their main element
--   K.buildKey(rotation, flags)                "r:12,40,77|e:fire|k:ksBulwark" (the diversity bucket)
--   K.coverage(counts, total, pct)             how many of the most played builds hold pct of the characters
--   K.diversity(chars)                         per class and on the ladder (class 0): builds, top share, builds for 50 / 80%
--   K.diversitySchemaSql(tbl)                  CREATE TABLE IF NOT EXISTS (sql/chaos_build_diversity.sql)
--
-- Privacy: a character's id and level go in, only counts, averages and one anonymous tree come out; a build with fewer
-- than cfg.minCount characters is never listed.

ChaosBuildTrendsCore = ChaosBuildTrendsCore or {}
local K = ChaosBuildTrendsCore

local floor = math.floor

-- the full build code's classes (client game_passivetree/buildcode.lua C.CLASSES; append only, never reorder):
-- index = the code's class byte, {class key, vocation id}
K.CLASSES = {
	{"warrior", 4}, {"juggernaut", 8}, {"berserker", 14},
	{"ranger", 3}, {"deadeye", 7}, {"beastmaster", 15},
	{"mystic", 1}, {"elementalist", 5}, {"illusionist", 10},
	{"thief", 11}, {"ninja", 12}, {"samurai", 13},
	{"monk", 17}, {"shadowfist", 18}, {"ironsage", 19},
	{"necromancer", 20}, {"lich", 21}, {"bonelord", 22},
	{"templar", 23}, {"inquisitor", 24}, {"sentinel", 25}
}

function K.isKeystoneFlag(key)
	return type(key) == "string" and (key:match("^ks%u") ~= nil or key:match("^ar%u") ~= nil or key:match("^rt%u") ~= nil)
end

-- the stats a keystone node gives the class: its variant for variantKey, else its own
local function nodeStats(node, variantKey)
	if not node then
		return nil
	end
	return (node.v and variantKey and node.v[variantKey]) or node.s
end

function K.keystones(tree, nodes, variantKey)
	local flags, seen = {}, {}
	for _, id in ipairs(nodes or {}) do
		local stats = nodeStats(tree.nodes[id], variantKey)
		for key in pairs(stats or {}) do
			if K.isKeystoneFlag(key) and not seen[key] then
				seen[key] = true
				flags[#flags + 1] = key
			end
		end
	end
	table.sort(flags)
	return flags
end

function K.signature(flags)
	return table.concat(flags or {}, "+")
end

function K.keystoneNames(flags, names)
	local out = {}
	for i, f in ipairs(flags or {}) do
		out[i] = (names or {})[f] or f
	end
	return table.concat(out, ", ")
end

-- members = {{id, level, nodes}}: the one with the highest sum over its nodes of (2 x taken by - members), i.e. the most
-- nodes most members took and the fewest nodes few took; ties: the higher level, then the lower id
function K.representative(members)
	local freq = {}
	for _, m in ipairs(members) do
		for _, id in ipairs(m.nodes or {}) do
			freq[id] = (freq[id] or 0) + 1
		end
	end
	local c = #members
	local best, bestScore
	for _, m in ipairs(members) do
		local score = 0
		for _, id in ipairs(m.nodes or {}) do
			score = score + 2 * freq[id] - c
		end
		local better = not best or score > bestScore
			or (score == bestScore and ((m.level or 0) > (best.level or 0)
				or ((m.level or 0) == (best.level or 0) and (m.id or 0) < (best.id or 0))))
		if better then
			best, bestScore = m, score
		end
	end
	return best
end

-- chars = {{id, class (the class tab key: base class id), level, nodes, flags, overCap (keystone cap, O447: counted in
-- the total, never listed)}} -> {[class] = {total, builds = {{signature,
-- flags, count, share (per mille of the class), level (average, rounded), rep (the representative member)}}}}; builds
-- sorted most played first (then the higher average level, then the signature); only cfg.top builds of at least
-- cfg.minCount characters
function K.group(chars, cfg)
	cfg = cfg or {}
	local byClass = {}
	for _, ch in ipairs(chars or {}) do
		local key = ch.class
		if key ~= nil then
			local cl = byClass[key]
			if not cl then
				cl = {total = 0, buckets = {}, order = {}}
				byClass[key] = cl
			end
			cl.total = cl.total + 1
			-- the keystone cap (O447): a tree over it (a beta character not yet refunded at login) is never listed as
			-- a build; it still counts in the class total
			if not ch.overCap then
				local sig = K.signature(ch.flags)
				local b = cl.buckets[sig]
				if not b then
					b = {signature = sig, flags = ch.flags or {}, members = {}, levelSum = 0}
					cl.buckets[sig] = b
					cl.order[#cl.order + 1] = sig
				end
				b.members[#b.members + 1] = ch
				b.levelSum = b.levelSum + (tonumber(ch.level) or 0)
			end
		end
	end
	local out = {}
	for key, cl in pairs(byClass) do
		local list = {}
		for _, sig in ipairs(cl.order) do
			local b = cl.buckets[sig]
			local count = #b.members
			if count >= (cfg.minCount or 3) then
				list[#list + 1] = {signature = sig, flags = b.flags, count = count,
					share = floor(count * 1000 / cl.total + 0.5), level = floor(b.levelSum / count + 0.5),
					rep = K.representative(b.members)}
			end
		end
		table.sort(list, function(a, b)
			if a.count ~= b.count then
				return a.count > b.count
			end
			if a.level ~= b.level then
				return a.level > b.level
			end
			return a.signature < b.signature
		end)
		while #list > (cfg.top or 5) do
			table.remove(list)
		end
		out[key] = {total = cl.total, builds = list}
	end
	return out
end

-- ---------------------------------------------------------------- the full build code (client buildcode.lua, format 1)
local ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"
local DECODE = {}
for i = 1, #ALPHABET do
	DECODE[ALPHABET:sub(i, i)] = i - 1
end
local MOD = 16777213

local function checksum(head, bytes)
	local h = 0
	for i = 1, #head do
		h = (h * 257 + head:byte(i)) % MOD
	end
	for i = 1, #bytes do
		h = (h * 257 + bytes[i]) % MOD
	end
	return h
end

local function toBase64(bytes)
	local out = {}
	for i = 1, #bytes, 3 do
		local a, b, c = bytes[i], bytes[i + 1], bytes[i + 2]
		local n = a * 65536 + (b or 0) * 256 + (c or 0)
		local chars = 2 + (b and 1 or 0) + (c and 1 or 0)
		for k = 1, chars do
			local index = floor(n / 64 ^ (4 - k)) % 64
			out[#out + 1] = ALPHABET:sub(index + 1, index + 1)
		end
	end
	return table.concat(out)
end

local function fromBase64(text)
	if #text % 4 == 1 then
		return nil
	end
	local bytes = {}
	for i = 1, #text, 4 do
		local chunk = text:sub(i, i + 3)
		local n = 0
		for k = 1, 4 do
			local ch = chunk:sub(k, k)
			local v = 0
			if ch ~= "" then
				v = DECODE[ch]
				if not v then
					return nil
				end
			end
			n = n * 64 + v
		end
		for k = 1, #chunk - 1 do
			bytes[#bytes + 1] = floor(n / 256 ^ (3 - k)) % 256
		end
	end
	return bytes
end

function K.classIndex(vocId)
	for i, c in ipairs(K.CLASSES) do
		if c[2] == vocId then
			return i
		end
	end
	return nil
end

local function push16(out, v)
	out[#out + 1] = floor(v / 256) % 256
	out[#out + 1] = v % 256
end

-- a full build code of class (vocation id; unknown = left out), level and the tree code; nil when the tree code is bad
function K.encodeFull(vocId, level, treeCode)
	local version, body = tostring(treeCode or ""):match("^CB(%d+)%-([%w_%-]+)$")
	local treeBytes = body and fromBase64(body)
	if not treeBytes or #treeBytes < 5 then
		return nil
	end
	local bytes = {}
	local index = K.classIndex(vocId)
	if index then
		bytes[#bytes + 1] = 1
		push16(bytes, 1)
		bytes[#bytes + 1] = index
	end
	level = floor(tonumber(level) or 0)
	if level >= 1 and level <= 65535 then
		bytes[#bytes + 1] = 2
		push16(bytes, 2)
		push16(bytes, level)
	end
	bytes[#bytes + 1] = 3
	push16(bytes, #treeBytes + 1)
	bytes[#bytes + 1] = tonumber(version)
	for _, b in ipairs(treeBytes) do
		bytes[#bytes + 1] = b
	end
	local head = "CC1"
	local h = checksum(head, bytes)
	bytes[#bytes + 1] = floor(h / 65536) % 256
	bytes[#bytes + 1] = floor(h / 256) % 256
	bytes[#bytes + 1] = h % 256
	return head .. "-" .. toBase64(bytes)
end

-- ---------------------------------------------------------------- SQL
function K.schemaSql(tbl)
	return string.format("CREATE TABLE IF NOT EXISTS `%s` (`snapshot` int unsigned NOT NULL, " ..
		"`class_base` smallint unsigned NOT NULL, `rank` tinyint unsigned NOT NULL, `class_name` varchar(32) NOT NULL " ..
		"DEFAULT '', `signature` varchar(255) NOT NULL DEFAULT '', `keystones` varchar(512) NOT NULL DEFAULT '', " ..
		"`count` int unsigned NOT NULL DEFAULT 0, `total` int unsigned NOT NULL DEFAULT 0, " ..
		"`share` smallint unsigned NOT NULL DEFAULT 0, `avg_level` int unsigned NOT NULL DEFAULT 0, " ..
		"`tree_code` varchar(600) NOT NULL DEFAULT '', `code` varchar(1000) NOT NULL DEFAULT '', " ..
		"PRIMARY KEY (`snapshot`, `class_base`, `rank`)) ENGINE=InnoDB DEFAULT CHARSET=utf8", tbl)
end

-- ---------------------------------------------------------------- build diversity (O873)
-- Owner 2026-12-05: "Quero que a nossa tenha muitas builds, uma diversidade legal." The keystone buckets above say which tree a
-- class plays; a build is more: the spells it casts and their element. Here a build is the rotation spell set (the character's
-- n highest ranked attack spells: the ranks of the spell upgrades are where a character puts its time), the element most of that
-- rotation deals (after a SHIFT / ASCEND Form) and the keystones. The page shows the share of the most played build per class
-- and on the ladder and how many builds make 50% and 80% of the characters (target: no build over 40% of its class).

-- the packed spell state (spell_ranks_core.lua P.pack): rank, Form I pick, Form II pick
local function unpack(v)
	v = floor(tonumber(v) or 0)
	if v < 0 then
		v = 0
	end
	return v % 32, floor(v / 32) % 4, floor(v / 128) % 4
end

-- the element a spell deals with its picks: the conversion of the last acting Form (chaos_spell_forms.lua M.conversion), else
-- its own; "weakest" (ASCEND:weakest) stays a word of its own
local function spellElement(entry, rank, f1, f2, opts)
	local el = entry.element or "physical"
	local r1, r2 = opts.rank1 or 10, opts.rank2 or 20
	local picks = {}
	if rank >= r1 and f1 >= 1 and entry[1] and entry[1][f1] then
		picks[#picks + 1] = entry[1][f1]
		if rank >= r2 and f2 >= 1 and entry[2] and entry[2][f2] then
			picks[#picks + 1] = entry[2][f2]
		end
	end
	for _, spec in ipairs(picks) do
		if spec.kind == "SHIFT" or spec.kind == "ASCEND" then
			el = spec.element or el
		end
	end
	return el
end

-- states = {[spell id] = packed storage value}, forms = ChaosSpellForms.table() ({[id] = {heal, element, [1], [2]}}),
-- opts = {n = 5, rank1, rank2} -> {ids = {sorted ids}, element = "fire" | "" (no ranked attack spell)}. Only attack spells
-- (a forms entry that is not a heal) with a rank above 0 count; the n highest ranks, ties by the lower id.
function K.rotation(states, forms, opts)
	opts = opts or {}
	local list = {}
	for id, v in pairs(states or {}) do
		local e = forms and forms[id]
		local rank, f1, f2 = unpack(v)
		if e and not e.heal and rank > 0 then
			list[#list + 1] = {id = id, rank = rank, element = spellElement(e, rank, f1, f2, opts)}
		end
	end
	table.sort(list, function(a, b)
		if a.rank ~= b.rank then
			return a.rank > b.rank
		end
		return a.id < b.id
	end)
	local ids, weight, n = {}, {}, opts.n or 5
	for i = 1, math.min(n, #list) do
		local s = list[i]
		ids[#ids + 1] = s.id
		weight[s.element] = (weight[s.element] or 0) + s.rank
	end
	table.sort(ids)
	local element, best = "", -1
	for el, w in pairs(weight) do
		if w > best or (w == best and el < element) then
			element, best = el, w
		end
	end
	return {ids = ids, element = element}
end

function K.buildKey(rotation, flags)
	rotation = rotation or {}
	local ids = {}
	for i, id in ipairs(rotation.ids or {}) do
		ids[i] = tostring(id)
	end
	return "r:" .. table.concat(ids, ",") .. "|e:" .. tostring(rotation.element or "") .. "|k:" .. K.signature(flags)
end

-- counts = {n, ...} (any order): the fewest builds, most played first, that hold at least pct percent of total
function K.coverage(counts, total, pct)
	local sorted = {}
	for i, c in ipairs(counts or {}) do
		sorted[i] = c
	end
	table.sort(sorted, function(a, b) return a > b end)
	total = tonumber(total) or 0
	if total <= 0 then
		return 0
	end
	local need, sum = total * pct / 100, 0
	for i, c in ipairs(sorted) do
		sum = sum + c
		if sum >= need - 1e-9 then
			return i
		end
	end
	return #sorted
end

-- chars = {{class (base class id), key (K.buildKey)}} -> {[class] = {total, builds (distinct), top (most played key), topCount,
-- topShare (per mille), n50, n80}}; class 0 is the ladder (every character, a build key is per class there too)
function K.diversity(chars)
	local by = {}
	local function add(class, key)
		local d = by[class]
		if not d then
			d = {total = 0, counts = {}, order = {}}
			by[class] = d
		end
		d.total = d.total + 1
		if not d.counts[key] then
			d.order[#d.order + 1] = key
		end
		d.counts[key] = (d.counts[key] or 0) + 1
	end
	for _, ch in ipairs(chars or {}) do
		if ch.class ~= nil and ch.key ~= nil then
			add(ch.class, ch.key)
			add(0, tostring(ch.class) .. "#" .. ch.key)
		end
	end
	local out = {}
	for class, d in pairs(by) do
		local list, top, topCount = {}, nil, 0
		for _, key in ipairs(d.order) do
			local c = d.counts[key]
			list[#list + 1] = c
			if c > topCount or (c == topCount and key < top) then
				top, topCount = key, c
			end
		end
		out[class] = {total = d.total, builds = #list, top = top, topCount = topCount,
			topShare = floor(topCount * 1000 / d.total + 0.5), n50 = K.coverage(list, d.total, 50), n80 = K.coverage(list, d.total, 80)}
	end
	return out
end

function K.diversitySchemaSql(tbl)
	return string.format("CREATE TABLE IF NOT EXISTS `%s` (`snapshot` int unsigned NOT NULL, " ..
		"`class_base` smallint unsigned NOT NULL, `class_name` varchar(32) NOT NULL DEFAULT '', " ..
		"`total` int unsigned NOT NULL DEFAULT 0, `builds` int unsigned NOT NULL DEFAULT 0, " ..
		"`top_share` smallint unsigned NOT NULL DEFAULT 0, `n50` int unsigned NOT NULL DEFAULT 0, " ..
		"`n80` int unsigned NOT NULL DEFAULT 0, PRIMARY KEY (`snapshot`, `class_base`)) ENGINE=InnoDB DEFAULT CHARSET=utf8", tbl)
end

return K
