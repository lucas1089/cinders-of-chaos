-- Forge, achievements, titles and tales (O1161). Run from the server folder: feats.lua FOLDER_OF_THIS_FILE (-) reads the files; with "given" the
-- achievements come from the input instead. Prints one JSON: {problems, cats, list, retired, titles = {{text, from, id?}, ...}, tales}.
local J = dofile(arg[1] .. "/jsonout.lua")
local D = "data/scripts/chaos/"
dofile(D .. "chaos_constants.lua")
dofile(D .. "achievements_core.lua")
local K = ChaosAchievementsCore
local data
if arg[2] == "given" then
	data = assert((loadstring or load)(io.read("*a"), "achievements_data.lua"))()
else
	data = dofile(D .. "achievements_data.lua")
end
local index = K.build(data)
local list, titles = {}, {}
for _, a in ipairs(data.list) do
	local kind, name = K.watchOf(a)
	local r, kept = a.reward or {}, {}
	for k, v in pairs(r) do
		if k ~= "gold" and k ~= "items" then kept[#kept + 1] = k end
	end
	table.sort(kept)
	list[#list + 1] = {id = a.id, cat = a.cat, name = a.name, desc = a.desc, points = a.points, stat = a.stat, target = a.all and #a.all or a.target, all = a.all, hidden = a.hidden, title = a.title,
		watch = kind and {kind = kind, name = a.watch[kind], key = name} or nil, gold = r.gold, items = r.items, kept = kept}
	if a.title then titles[#titles + 1] = {text = a.title, from = "achievement", id = a.id, name = a.name} end
end

local function read(name)
	local ok, t = pcall(dofile, D .. name .. ".lua")
	return ok and type(t) == "table" and t or {}
end
local function put(text, from)
	if type(text) == "string" then titles[#titles + 1] = {text = text, from = from} end
end
-- the rows of a table in a fixed order, whatever its keys are
local function rows(t)
	local keys, out = {}, {}
	for k in pairs(type(t) == "table" and t or {}) do keys[#keys + 1] = k end
	table.sort(keys, function(a, b)
		if type(a) == type(b) then return a < b end
		return tostring(a) < tostring(b)
	end)
	for i, k in ipairs(keys) do out[i] = t[k] end
	return out
end
-- every {kind = "title"} below a table
local function kinds(t, from, deep)
	if type(t) ~= "table" or (deep or 0) > 9 then return end
	if t.kind == "title" then return put(t.title or t.name or t.text, from) end
	for _, v in ipairs(rows(t)) do kinds(v, from, (deep or 0) + 1) end
end
for _, c in ipairs(rows(data.categoryRewards)) do put(c.title, "category") end
for _, t in ipairs(rows((read("battleground_config").season or {}).tiers)) do put(t.title, "pvpseason") end
for _, t in ipairs(rows(read("daily_config").milestones)) do put(t.title, "streak") end
for _, t in ipairs(rows(read("leaderboard_config").boards)) do put(t.title, "leaderboard") end
for _, t in ipairs(rows(read("records_config").categories)) do put(t.title, "records") end
for _, f in ipairs(rows(read("factions_config").factions)) do for _, t in ipairs(rows(f.titles)) do put(t, "faction") end end
for _, t in ipairs(rows(read("soulalbum_config").titles)) do put(type(t) == "table" and (t.title or t.text or t.name) or t, "soulalbum") end
for _, t in ipairs(rows(read("descent_config").titles)) do put(type(t) == "table" and (t.title or t.text or t.name) or t, "descent") end
put(((read("community_config").goal or {}).rewards or {}).title, "community")
put(((read("mainquest_config").boss or {}).reward or {}).title, "mainquest")
put(((read("pvpzone_config").contest or {}).warden or {}).title, "marches")
put((read("aniversario_config").boss or {}).title, "anniversary")
put(read("siege_config").title, "siege")
for _, q in ipairs({{"collection_config", "collection"}, {"mentor_config", "mentor"}, {"season_config", "season"}, {"season_journey_config", "journey"}, {"seasonpass_config", "pass"}}) do kinds(read(q[1]), q[2]) end

local tales, camp = {}, read("tales_campaign_config")
local function tale(t, from)
	local name = ((camp.tales or {})[t.key] or {}).name or t.name
	local steps = {}
	for i, s in ipairs(t.steps or {}) do steps[i] = s.kind end
	tales[#tales + 1] = {key = t.key, name = {en = name.en, pt = name.pt}, level = t.minLevel or t.level, requires = t.requires, saga = t.saga, steps = steps, from = from}
end
for _, t in ipairs(read("tales_config").tales or {}) do tale(t, "base") end
for _, t in ipairs(camp.high or {}) do tale(t, "reaches") end
for _, t in ipairs(read("forge_hunts_config").hunts or {}) do
	if t.key and t.name then tale(t, "forge") end
end
print(J.json({problems = index.problems, cats = data.categories, list = list, retired = rows(data.retired), titles = titles, tales = tales, most = 24}))
