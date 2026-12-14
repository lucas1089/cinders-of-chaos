-- Pure logic of the Guild Stash window (O1006; tested by guildstashview_test.lua, no client calls).
-- The server (guild_hall.lua G.stashState, guild_stash_core.lua S.view) sends the payload of action "stash":
--   {guild, active, owned, maxTabs, freeTabs, pinMax, newLeft, role {rank, edit, settings, buy, pin},
--    items {id, i, c, n, k, t, p, g, w}, pins, slots {used, total}, tabs {n, name, count, dep}, remaining (-1 unlimited),
--    settings {viceEdit, newDays}, defaults {rank, view, deposit, withdraw, limit}, rules, members {guid, name, rank},
--    categories {key}, log, store, tab}
-- items: id the stash entry, i the server item id, c the client id, n the name, k the count, t the tab, p pinned 1 / 0,
-- g the category, w 1 when this character may take it.
local function tr(s, ...) local g = (rawget(_G, 'tr') or (rawget(_G, 'ChaosLocale') or {}).tr) if g then return g(s, ...) end if select('#', ...) > 0 then return string.format(s, ...) end return s end -- i18n (client_chaos_locale)
GuildStashView = {}
local V = GuildStashView

-- category key -> English name (guild_config.lua depot.categories, the same words)
V.CATEGORY_NAMES = {
  supplies = 'Supplies', weapons = 'Weapons', armor = 'Armor', jewels = 'Jewellery', orbs = 'Orbs', gems = 'Gems',
  keys = 'Keys', materials = 'Materials', products = 'Creature Products', cosmetics = 'Collectibles', other = 'Other',
}

-- no guild has more tabs than this (guild_config.lua depot.tabs.max is 8): a bad payload draws no endless column
V.TAB_CAP = 16

V.SORTS = {
  { key = 'name', text = 'Name A-Z' },
  { key = 'namedesc', text = 'Name Z-A' },
  { key = 'most', text = 'Most first' },
  { key = 'fewest', text = 'Fewest first' },
  { key = 'newest', text = 'Newest first' },
}

V.SHOWS = {
  { key = 'all', text = 'All items' },
  { key = 'take', text = 'Items I can take' },
  { key = 'pinned', text = 'Pinned items' },
}

local function list(value)
  local out = {}
  if type(value) == 'table' then
    for _, v in ipairs(value) do
      if type(v) == 'table' then out[#out + 1] = v end
    end
  end
  return out
end
V.list = list

local function num(v, d)
  v = tonumber(v)
  if not v or v ~= v then return d end
  return math.floor(v)
end

function V.catName(key)
  return tr(V.CATEGORY_NAMES[key] or 'Other')
end

-- lower case, the accents of pt-BR letters folded, so a search finds "pocao" in "Poção" and the other way round
local FOLD = {
  ['á'] = 'a', ['à'] = 'a', ['â'] = 'a', ['ã'] = 'a', ['é'] = 'e', ['ê'] = 'e', ['í'] = 'i', ['ó'] = 'o', ['ô'] = 'o',
  ['õ'] = 'o', ['ú'] = 'u', ['ü'] = 'u', ['ç'] = 'c', ['Á'] = 'a', ['À'] = 'a', ['Â'] = 'a', ['Ã'] = 'a', ['É'] = 'e',
  ['Ê'] = 'e', ['Í'] = 'i', ['Ó'] = 'o', ['Ô'] = 'o', ['Õ'] = 'o', ['Ú'] = 'u', ['Ü'] = 'u', ['Ç'] = 'c',
}
function V.fold(s)
  s = tostring(s or ''):lower()
  return (s:gsub('[\195][\128-\191]', function(c) return FOLD[c] or c end))
end

function V.trim(s)
  return (tostring(s or ''):gsub('^%s+', ''):gsub('%s+$', ''))
end

-- the item list of the payload, cleaned (every field a number or a string)
function V.items(view)
  local out = {}
  for _, it in ipairs(list(view and view.items)) do
    out[#out + 1] = {
      id = num(it.id, 0), i = num(it.i, 0), c = num(it.c, 0), n = tostring(it.n or '?'), k = math.max(1, num(it.k, 1)),
      t = math.max(1, num(it.t, 1)), p = num(it.p, 0) == 1, g = type(it.g) == 'string' and it.g or 'other', w = num(it.w, 0) == 1,
    }
  end
  return out
end

-- the category filter: All (N), then every category of the config with its count (a category with nothing still shows)
function V.categoryOptions(items, categories, tab)
  local counts, all = {}, 0
  for _, it in ipairs(items) do
    if not tab or tab == 0 or it.t == tab then
      counts[it.g] = (counts[it.g] or 0) + 1
      all = all + 1
    end
  end
  local out = { { key = 'all', count = all, text = tr('All (%d)', all) } }
  local seen = {}
  local keys = {}
  for _, k in ipairs(type(categories) == 'table' and categories or {}) do
    if type(k) == 'string' and not seen[k] then seen[k] = true keys[#keys + 1] = k end
  end
  for k in pairs(counts) do
    if not seen[k] then seen[k] = true keys[#keys + 1] = k end
  end
  for _, k in ipairs(keys) do
    local c = counts[k] or 0
    out[#out + 1] = { key = k, count = c, text = tr('%s (%d)', V.catName(k), c) }
  end
  return out
end

-- the items the grid shows: opts {tab (0 all), text, cat ('all'), show ('all' | 'take' | 'pinned'), sort}
function V.visible(items, opts)
  opts = opts or {}
  local tab = num(opts.tab, 0)
  local text = V.fold(V.trim(opts.text))
  local cat = opts.cat or 'all'
  local show = opts.show or 'all'
  local out = {}
  for _, it in ipairs(items) do
    local ok = (tab == 0 or it.t == tab) and (cat == 'all' or it.g == cat)
    if ok and show == 'take' then ok = it.w end
    if ok and show == 'pinned' then ok = it.p end
    if ok and text ~= '' then ok = V.fold(it.n):find(text, 1, true) ~= nil end
    if ok then out[#out + 1] = it end
  end
  V.sort(out, opts.sort)
  return out
end

function V.sort(items, mode)
  mode = mode or 'name'
  local function byName(a, b)
    local x, y = V.fold(a.n), V.fold(b.n)
    if x ~= y then return x < y end
    return a.id < b.id
  end
  if mode == 'namedesc' then
    table.sort(items, function(a, b)
      local x, y = V.fold(a.n), V.fold(b.n)
      if x ~= y then return x > y end
      return a.id < b.id
    end)
  elseif mode == 'most' then
    table.sort(items, function(a, b) if a.k ~= b.k then return a.k > b.k end return byName(a, b) end)
  elseif mode == 'fewest' then
    table.sort(items, function(a, b) if a.k ~= b.k then return a.k < b.k end return byName(a, b) end)
  elseif mode == 'newest' then
    table.sort(items, function(a, b) return a.id > b.id end)
  else
    table.sort(items, byName)
  end
  return items
end

-- the Pinned row: the pinned items the character sees, by name, at most pinMax
function V.pinned(items, pinMax)
  local out = {}
  for _, it in ipairs(items) do
    if it.p then out[#out + 1] = it end
  end
  V.sort(out, 'name')
  local max = math.max(0, num(pinMax, 8))
  while #out > max do table.remove(out) end
  return out
end

function V.tabOf(view, n)
  for _, t in ipairs(list(view and view.tabs)) do
    if num(t.n, 0) == n then return t end
  end
  return nil
end

function V.tabName(t)
  local name = V.trim(t and t.name)
  if name ~= '' then return name end
  return tr('Tab %d', num(t and t.n, 1))
end

-- the caption over the grid: "Tab 1: Supplies (94)" or "All tabs (120)"
function V.tabTitle(view, tab, items)
  if not tab or tab == 0 then
    return tr('All tabs (%d)', #items)
  end
  local t = V.tabOf(view, tab)
  local count = num(t and t.count, 0)
  local name = V.trim(t and t.name)
  if name ~= '' then return tr('Tab %d: %s (%d)', tab, name, count) end
  return tr('Tab %d (%d)', tab, count)
end

-- the right column: All, each tab the character sees, "+" while a tab can be bought, the locked places after it
-- (ownedTabs: every tab the guild has, some may be closed to this character)
function V.tabButtons(view)
  local out = { { kind = 'all' } }
  local have = math.max(1, num(view and view.freeTabs, 1), num(view and view.ownedTabs, 0))
  for _, t in ipairs(list(view and view.tabs)) do
    out[#out + 1] = { kind = 'tab', n = num(t.n, 1), name = V.tabName(t), count = num(t.count, 0) }
    have = math.max(have, num(t.n, 1))
  end
  have = math.min(have, V.TAB_CAP)
  local max = math.min(V.TAB_CAP, math.max(have, num(view and view.maxTabs, 8)))
  if have < max then
    out[#out + 1] = { kind = 'buy' }
    for n = have + 2, max do out[#out + 1] = { kind = 'locked', n = n } end
  end
  return out
end

function V.slotsText(slots)
  slots = type(slots) == 'table' and slots or {}
  return tr('Slots: %d / %d', num(slots.used, 0), num(slots.total, 0))
end

function V.remainingText(n)
  n = num(n, -1)
  if n < 0 then return tr('Remaining daily withdrawals: Unlimited') end
  return tr('Remaining daily withdrawals: %d', n)
end

function V.roleText(role)
  role = type(role) == 'table' and role or {}
  local rank = num(role.rank, 1)
  if rank >= 3 then return tr('Guild leader: full access') end
  if rank == 2 then
    if role.edit then return tr('Vice-leader: edits member rules') end
    return tr('Vice-leader')
  end
  return tr('Member')
end

function V.newText(view)
  local left = num(view and view.newLeft, 0)
  if left > 0 then return tr('New member: you can take items in %d day(s).', left) end
  return ''
end

function V.title(view)
  local g = V.trim(view and view.guild)
  if g == '' then return tr('Guild Stash') end
  return tr('Guild Stash - %s', g)
end

-- the menu of an item: what this character can do with it
function V.itemActions(view, it)
  local acts = {}
  if not it then return acts end
  local active = view and view.active == true
  if it.w and active then acts[#acts + 1] = { key = 'take', text = tr('Take') } end
  local role = type(view and view.role) == 'table' and view.role or {}
  if role.pin and active then
    acts[#acts + 1] = { key = it.p and 'unpin' or 'pin', text = it.p and tr('Unpin') or tr('Pin') }
  end
  if it.w and active then
    for _, t in ipairs(list(view.tabs)) do
      local n = num(t.n, 1)
      if n ~= it.t and num(t.dep, 0) == 1 then
        acts[#acts + 1] = { key = 'move', tab = n, text = tr('Move to %s', V.tabName(t)) }
      end
    end
  end
  return acts
end

-- the stashPut payload of a dragged item (pos is where it lies: a container slot, an equipment slot)
function V.putData(pos, stackpos, clientId, tab)
  pos = type(pos) == 'table' and pos or {}
  return { pos = { x = num(pos.x, 0), y = num(pos.y, 0), z = num(pos.z, 0), stackpos = num(stackpos, 0) }, itemId = num(clientId, 0),
    tab = math.max(1, num(tab, 1)) }
end

-- ------------------------------------------------------------ permissions

local RANKS = { [1] = 'Member', [2] = 'Vice-leader' }
function V.rankName(rank) return tr(RANKS[num(rank, 1)] or 'Member') end

-- the rules of the payload, cleaned (the editor works on a copy)
function V.rules(view)
  local out = {}
  for _, r in ipairs(list(view and view.rules)) do
    out[#out + 1] = {
      who = r.who == 'player' and 'player' or 'rank', whoId = num(r.whoId, 1),
      scope = (r.scope == 'category' or r.scope == 'item') and r.scope or 'all',
      scopeId = r.scope == 'category' and tostring(r.scopeId or '') or (r.scope == 'item' and num(r.scopeId, 0) or nil),
      tab = math.max(0, num(r.tab, 0)), view = r.view == true, deposit = r.deposit == true, withdraw = r.withdraw == true,
      limit = num(r.limit, -1),
    }
  end
  return out
end

function V.memberOnPage(members, guid)
  for _, m in ipairs(list(members)) do
    if num(m.guid, 0) == num(guid, 0) then return m end
  end
end

function V.memberName(members, guid)
  local m = V.memberOnPage(members, guid)
  return m and tostring(m.name or '?') or '#' .. tostring(guid)
end

function V.whoText(r, members)
  if r.default then return tr('Default: %s', V.rankName(r.whoId)) end
  if r.who == 'player' then return tr('Player: %s', V.memberName(members, r.whoId)) end
  return tr('Rank: %s', V.rankName(r.whoId))
end

function V.itemName(items, id)
  for _, it in ipairs(items or {}) do
    if it.i == id then return it.n end
  end
  return tr('item %d', id)
end

function V.appliesText(r, items)
  if r.scope == 'category' then return tr('Category: %s', V.catName(r.scopeId)) end
  if r.scope == 'item' then return tr('Item: %s', V.itemName(items, num(r.scopeId, 0))) end
  return tr('All items')
end

function V.accessText(r, view)
  local tab = num(r.tab, 0)
  if tab == 0 then return tr('All tabs') end
  local t = V.tabOf(view, tab) or { n = tab }
  return V.tabName(t)
end

function V.limitText(limit)
  limit = num(limit, -1)
  if limit < 0 then return tr('Unlimited') end
  return tostring(limit)
end

-- the daily limit box: empty, "-", "unlimited" / "ilimitado" are unlimited (-1); else a whole number 0..max
function V.parseLimit(text, max)
  local s = V.fold(V.trim(text))
  if s == '' or s == '-' or s == 'unlimited' or s == 'ilimitado' or s == V.fold(tr('Unlimited')) then return -1 end
  if not s:match('^%d+$') then return nil end
  local n = tonumber(s)
  max = num(max, 1000)
  if n > max then n = max end
  return n
end

-- the new-member days box: empty is 0; else a whole number 0..max
function V.parseDays(text, max)
  local s = V.trim(text)
  if s == '' then return 0 end
  if not s:match('^%d+$') then return nil end
  local n = tonumber(s)
  max = num(max, 30)
  if n > max then n = max end
  return n
end

-- who choices of a new rule or of the who box: the two ranks, or the members who are not the leader;
-- a vice-leader (editorRank < 3) may only pick member (rank 1) targets
function V.whoOptions(kind, members, editorRank)
  local out = {}
  local viceOnly = editorRank ~= nil and num(editorRank, 3) < 3
  if kind == 'player' then
    for _, m in ipairs(list(members)) do
      local rank = num(m.rank, 1)
      if (viceOnly and rank == 1) or (not viceOnly and rank < 3) then
        out[#out + 1] = { whoId = num(m.guid, 0), text = tr('Player: %s', tostring(m.name or '?')) }
      end
    end
  else
    out[#out + 1] = { whoId = 1, text = tr('Rank: %s', V.rankName(1)) }
    if not viceOnly then
      out[#out + 1] = { whoId = 2, text = tr('Rank: %s', V.rankName(2)) }
    end
  end
  return out
end

-- the Applies to choices: All items, every category, every item kind in the stash (once, by name)
function V.scopeOptions(categories, items)
  local out = { { scope = 'all', text = tr('All items') } }
  for _, k in ipairs(type(categories) == 'table' and categories or {}) do
    if type(k) == 'string' then out[#out + 1] = { scope = 'category', scopeId = k, text = tr('Category: %s', V.catName(k)) } end
  end
  local seen, kinds = {}, {}
  for _, it in ipairs(items or {}) do
    if it.i > 0 and not seen[it.i] then seen[it.i] = true kinds[#kinds + 1] = it end
  end
  table.sort(kinds, function(a, b) return V.fold(a.n) < V.fold(b.n) end)
  for _, it in ipairs(kinds) do out[#out + 1] = { scope = 'item', scopeId = it.i, text = tr('Item: %s', it.n) } end
  return out
end

-- the Access choices: All tabs, then every tab of the guild (bought or free, open to this editor or not)
function V.accessOptions(view)
  local out = { { tab = 0, text = tr('All tabs') } }
  local n = 0
  for _, t in ipairs(list(view and view.tabs)) do n = math.max(n, num(t.n, 0)) end
  n = math.min(V.TAB_CAP, math.max(n, num(view and view.ownedTabs, 0), num(view and view.freeTabs, 1)))
  for t = 1, n do
    out[#out + 1] = { tab = t, text = V.tabName(V.tabOf(view, t) or { n = t }) }
  end
  return out
end

function V.newRule(kind, whoId)
  return { who = kind == 'player' and 'player' or 'rank', whoId = num(whoId, 1), scope = 'all', tab = 0, view = true, deposit = true,
    withdraw = false, limit = -1 }
end

local function key(r)
  return string.format('%s:%d|%s:%s|%d', r.who, num(r.whoId, 0), r.scope, tostring(r.scopeId or ''), num(r.tab, 0))
end
V.ruleKey = key

-- may this editor change the rule? a vice-leader only the rules of members (a rank 1 rule or a player of rank 1)
function V.canEditRule(view, r)
  local role = type(view and view.role) == 'table' and view.role or {}
  if not role.edit then return false end
  if num(role.rank, 1) >= 3 then return true end
  if r.who == 'rank' then return num(r.whoId, 0) == 1 end
  local m = V.memberOnPage(view.members, r.whoId)
  return m ~= nil and num(m.rank, 1) == 1
end

-- the stashPerms payload, or nil and the reason the client sees before it sends (the server checks it again)
function V.permsPayload(rules, settings, max)
  local out, seen = {}, {}
  for _, r in ipairs(rules) do
    local k = key(r)
    if seen[k] then return nil, tr('Two rules name the same who, items and tab.') end
    seen[k] = true
    out[#out + 1] = { who = r.who, whoId = num(r.whoId, 1), scope = r.scope, scopeId = r.scopeId, tab = num(r.tab, 0),
      view = r.view == true, deposit = r.deposit == true, withdraw = r.withdraw == true, limit = num(r.limit, -1) }
  end
  max = num(max, 60)
  if #out > max then return nil, tr('At most %d stash rules.', max) end
  settings = type(settings) == 'table' and settings or {}
  return { rules = out, settings = { viceEdit = settings.viceEdit == true, newDays = math.max(0, num(settings.newDays, 0)) } }
end

-- the rows of the Permissions window: the two defaults (read only), then the guild's rules
function V.permRows(view, rules)
  local out = {}
  for _, d in ipairs(list(view and view.defaults)) do
    out[#out + 1] = { default = true, who = 'rank', whoId = num(d.rank, 1), scope = 'all', tab = 0, view = d.view == true,
      deposit = d.deposit == true, withdraw = d.withdraw == true, limit = num(d.limit, -1) }
  end
  for i, r in ipairs(rules or {}) do
    local row = {}
    for k, v in pairs(r) do row[k] = v end
    row.index = i
    out[#out + 1] = row
  end
  return out
end

return V
