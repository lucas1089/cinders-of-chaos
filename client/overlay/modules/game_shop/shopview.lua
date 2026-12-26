-- Pure helpers of the store's new layout (O556): the side rail, the chips of a group, the home page, the offer card
-- states, the details pane plan and the filter of the search results. No client API; shopview_test.lua runs it under
-- LuaJIT and Lua 5.3. The server's protocol is unchanged: the categories (with `parent`, `size`, `endsIn`), the groups
-- and the pages are what shop.lua of the server sends; everything here is read from them.
ShopView = {}
local V = ShopView

V.HOME = 'home' -- the key of the rail entry of the home page

-- ---------------------------------------------------------------- the side rail
-- The rail has one entry per top node of the tree (ShopTree.build): a parent (Cosmetics, Consumables ...) is one entry,
-- its subcategories become the chips inside the page; a top category is an entry of its own. `Home` stands first when
-- the home page has something to show (V.homeSections).
-- -> {{key, kind = 'home' | 'group' | 'leaf', name, size, data, index (leaf), endsIn (leaf)}}
function V.rail(nodes, withHome)
  local out = {}
  if withHome then out[#out + 1] = { key = V.HOME, kind = 'home', name = 'Home' } end
  for _, n in ipairs(nodes or {}) do
    if n.kind == 'group' then
      out[#out + 1] = { key = 'g:' .. n.name, kind = 'group', name = n.name, size = n.size, data = n.data }
    else
      out[#out + 1] = { key = 'c:' .. tostring(n.index), kind = 'leaf', name = n.name, size = n.size, data = n.data,
        index = n.index, endsIn = tonumber(n.data and n.data.endsIn) }
    end
  end
  return out
end

-- the key of the rail entry that holds category `index` (its group's, or its own); nil when unknown
function V.railKeyOf(nodes, index)
  for _, n in ipairs(nodes or {}) do
    if n.kind == 'leaf' and n.index == index then return 'c:' .. tostring(index) end
    for _, c in ipairs(n.children or {}) do
      if c.index == index then return 'g:' .. n.name end
    end
  end
  return nil
end

-- the entry of a rail key, or nil
function V.entry(rail, key)
  for _, e in ipairs(rail or {}) do
    if e.key == key then return e end
  end
  return nil
end

-- the category a rail entry opens: a leaf's own, a group's first subcategory (or `keep` when it is inside the group)
function V.indexFor(nodes, entry, keep)
  if not entry then return nil end
  if entry.kind == 'leaf' then return entry.index end
  for _, n in ipairs(nodes or {}) do
    if n.kind == 'group' and n.name == entry.name then
      for _, c in ipairs(n.children) do
        if c.index == keep then return keep end
      end
      return n.children[1] and n.children[1].index or nil
    end
  end
  return nil
end

-- ---------------------------------------------------------------- the chips of a group
-- the subcategories of a group as chips: {index, name, size, text}; a top category has none. `maxChars` is what fits
-- a chip: "Wings (21)", the name alone clipped when too long
function V.chips(nodes, groupName, maxChars)
  local out = {}
  for _, n in ipairs(nodes or {}) do
    if n.kind == 'group' and n.name == groupName then
      for _, c in ipairs(n.children) do
        out[#out + 1] = { index = c.index, name = c.name, size = c.size, text = V.chipText(c.name, c.size, maxChars) }
      end
    end
  end
  return out
end

-- "Wings (21)", or the name alone clipped to maxChars when the count does not fit
function V.chipText(name, size, maxChars)
  name = tostring(name or '')
  local text = tonumber(size) and string.format('%s (%d)', name, tonumber(size)) or name
  if not maxChars or #text <= maxChars then return text end
  return V.clip(name, maxChars)
end

-- a text cut to `max` characters with "..." (never longer than max); the text itself when it fits
function V.clip(text, max)
  text = tostring(text or '')
  max = tonumber(max) or 0
  if #text <= max then return text end
  if max <= 3 then return text:sub(1, math.max(0, max)) end
  -- never cut inside a UTF-8 sequence
  local cut = max - 3
  while cut > 0 do
    local b = text:byte(cut + 1)
    if not b or b < 0x80 or b >= 0xC0 then break end
    cut = cut - 1
  end
  return (text:sub(1, cut):gsub('%s+$', '')) .. '...'
end

-- the longest start of `text` (whole words, "..." after a cut) for which fits(candidate) is true; the text itself when it
-- fits, '' when not even one word does. The details pane cut a long description mid-line under the buttons (Verdant
-- Ascent, seen in a client 2026-11-27, V42); shop.lua asks fits() of the label's wrapped height, the tooltip keeps all
function V.fitWords(text, fits)
  text = tostring(text or '')
  if fits(text) then return text end
  local ends = {}
  for pos in text:gmatch('()%s+') do ends[#ends + 1] = pos - 1 end
  for i = #ends, 1, -1 do
    local candidate = (text:sub(1, ends[i]):gsub('[%s%.,;:>-]+$', '')) .. '...'
    if fits(candidate) then return candidate end
  end
  return ''
end

-- ---------------------------------------------------------------- the home page
-- Which categories the home page shows, in this order: the packs (O1175: their `hero` offers as big cards), the weekly rotation (the category the server gives `endsIn`:
-- the highlighted strip with the timer), the starter packs (while one is for sale), the bundles. Each is
-- {key = 'packs' | 'weekly' | 'starter' | 'bundles', index, name, size, endsIn}. Only top categories count. No server data says
-- what is popular, so the home page is these four and nothing guessed.
function V.homeSections(nodes)
  local found = {}
  for _, n in ipairs(nodes or {}) do
    if n.kind == 'leaf' then
      local lname = n.name:lower()
      local ends = tonumber(n.data and n.data.endsIn)
      if ends and not found.weekly then
        found.weekly = n
      elseif lname == 'value packs' and not found.packs then
        found.packs = n
      elseif lname == 'starter' and not found.starter then
        found.starter = n
      elseif lname == 'bundles' and not found.bundles then
        found.bundles = n
      end
    end
  end
  local out = {}
  for _, key in ipairs({ 'packs', 'weekly', 'starter', 'bundles' }) do
    local n = found[key]
    if n then
      out[#out + 1] = { key = key, index = n.index, name = n.name, size = n.size, endsIn = tonumber(n.data and n.data.endsIn) }
    end
  end
  return out
end

-- Asking for the pages of the home page. The server answers one get_page every 100 ms per character (server shop.lua,
-- ratelimit.lua "shop.get_page") and drops a quicker one without a word: the three pages asked at once came back as
-- one, and the Bundles strip stayed empty under its "See all (6)" (seen in a client 2026-11-27, V40). The pages go out
-- V.HOME_GAP_MS apart (V.homeDelay); a page that has not come V.HOME_RETRY_MS after the last one went out is asked again
-- (V.homeMissing), V.HOME_TRIES rounds in all.
V.HOME_GAP_MS = 150
V.HOME_RETRY_MS = 500
V.HOME_TRIES = 3

-- the delay of the i-th request of a round (the first goes at once)
function V.homeDelay(i, gap)
  return math.max(0, (tonumber(i) or 1) - 1) * (tonumber(gap) or V.HOME_GAP_MS)
end

-- the category indexes of `sections` (V.homeSections) whose first page has not come yet (`arrived[index]` true when
-- it came), in the order of the sections
function V.homeMissing(sections, arrived)
  local out = {}
  arrived = arrived or {}
  for _, s in ipairs(sections or {}) do
    if s.index and not arrived[s.index] then out[#out + 1] = s.index end
  end
  return out
end

-- how many cards a home section shows: the weekly strip all (up to 2 rows), the others one row
function V.homeLimit(key, columns)
  columns = math.max(1, tonumber(columns) or 1)
  if key == 'weekly' or key == 'packs' then return columns * 2 end
  return columns
end

-- the cards of a section: the first `limit` offers of its page, and how many more the category holds
-- -> offers, more (the count of the rest, 0 when none; the category size when it is known)
function V.homePick(offers, limit, size)
  local out = {}
  for i, o in ipairs(offers or {}) do
    if i > limit then break end
    out[#out + 1] = o
  end
  local total = tonumber(size) or #(offers or {})
  return out, math.max(0, total - #out)
end

-- the offers of the packs section: the big cards (`hero`, at most `most`) and the others, both in their order
function V.heroes(offers, most)
  local big, rest = {}, {}
  for i, o in ipairs(offers or {}) do
    local to = type(o) == 'table' and o.hero and #big < (most or 2) and big or rest
    to[#to + 1] = { offer = i, data = o }
  end
  return big, rest
end

-- what a pack saves: its struck price less its price, nil when it saves nothing
function V.saving(data)
  local cost, old = tonumber(data and data.cost), tonumber(data and data.oldCost)
  if not cost or not old or old <= cost then return nil end
  return old - cost
end

-- the parts of a pack as a tooltip: one line a part, its name and what it costs alone
function V.partText(part, translate, number)
  local cost = tonumber(part and part.cost)
  local name = translate(tostring(part and part.title or ''))
  return cost and string.format('%s: %s', name, number(cost)) or name
end

-- columns of a grid of cells `cell` wide with `gap` between, in `width` pixels (at least 1)
function V.columns(width, cell, gap)
  width, cell, gap = tonumber(width) or 0, tonumber(cell) or 1, tonumber(gap) or 0
  return math.max(1, math.floor((width + gap) / (cell + gap)))
end

-- the cards of a grid `width` pixels wide share the room that is left: the columns of V.columns, each cell widened to
-- fill the row, never under `cell` nor over `maxCell`. The cards stood at the left with an empty strip on the right
-- (owner 2026-12-18). -> cell width, columns
function V.cellWidth(width, cell, gap, maxCell)
  width, cell, gap = tonumber(width) or 0, tonumber(cell) or 1, tonumber(gap) or 0
  local cols = V.columns(width, cell, gap)
  local w = math.floor((width + gap) / cols) - gap
  if w < cell then w = cell end
  if tonumber(maxCell) and w > maxCell then w = maxCell end
  return w, cols
end

-- the width of a window `width` wide on a screen `screenW` wide: its own, or the screen less `margin` on each side when
-- narrower, never under `minW`. At 800 x 600 the 860 px Store ran past the right edge with its X (owner 2026-12-18).
function V.fitWidth(width, screenW, margin, minW)
  width, screenW = tonumber(width), tonumber(screenW)
  if not width or not screenW or screenW <= 0 then return width end
  local room = screenW - 2 * (tonumber(margin) or 0)
  if width <= room then return width end
  return math.max(tonumber(minW) or 0, room)
end

-- the chip area: the height of the rows (at most maxRows) and whether more rows wait behind a scroll bar
function V.chipsArea(count, columns, cellH, gap, maxRows)
  if count <= 0 then return { height = 0, overflow = false } end
  columns = math.max(1, tonumber(columns) or 1)
  local rows = math.ceil(count / columns)
  local shown = math.min(rows, math.max(1, tonumber(maxRows) or rows))
  return { height = shown * cellH + (shown - 1) * gap, overflow = rows > shown }
end

-- the scroll of the chips area (px) that brings the chip at `pos` (1-based) into the `maxRows` rows it shows: 0 while
-- it is in the first rows, else its row on the last line shown. The chips are made again on every pick, which put the
-- area back on top: a chip of the third row (Cosmetics > Rare Loot Effects) went out of sight once picked (seen in a
-- client 2026-11-27, V40).
function V.chipScroll(pos, columns, cellH, gap, maxRows)
  pos = tonumber(pos)
  if not pos or pos < 1 then return 0 end
  columns = math.max(1, tonumber(columns) or 1)
  maxRows = math.max(1, tonumber(maxRows) or 1)
  local row = math.floor((pos - 1) / columns)
  if row < maxRows then return 0 end
  return (row - maxRows + 1) * (cellH + gap)
end

-- the height of a grid of `count` cards in `columns` columns
function V.gridHeight(count, columns, cellH, gap)
  if count <= 0 then return 0 end
  local rows = math.ceil(count / math.max(1, columns))
  return rows * cellH + (rows - 1) * gap
end

-- ---------------------------------------------------------------- the offer cards
-- the kind of a tag the server sends: 'new', 'sale' ("Sale -20%", "Launch sale -20%"), 'featured' or 'other'
function V.tagKind(tag)
  local t = tostring(tag or ''):lower()
  if t == 'new' then return 'new' end
  if t == 'featured' then return 'featured' end
  if t:find('%-%d+%%') or t:find('sale', 1, true) then return 'sale' end
  return 'other'
end

-- the percentage of a sale tag ("Sale -20%" -> 20), nil without one
function V.salePercent(tags)
  for _, t in ipairs(type(tags) == 'table' and tags or {}) do
    if V.tagKind(t) == 'sale' then
      local p = tostring(t):match('%-(%d+)%%')
      if p then return tonumber(p) end
    end
  end
  return nil
end

-- a tag as it is read: New, Featured, "Launch sale -20%" (the name through `translate`, the percentage kept), or any
-- other tag through `translate`
function V.tagLabel(tag, translate)
  translate = translate or function(k) return k end
  local kind = V.tagKind(tag)
  if kind == 'new' then return translate('New') end
  if kind == 'featured' then return translate('Featured') end
  local name, pct = tostring(tag or ''):match('^(.-)%s*%-(%d+)%%$')
  if name then
    if name == '' then name = 'Sale' end
    return translate(name) .. ' -' .. pct .. '%'
  end
  return translate(tostring(tag or ''))
end

-- what a card shows of an offer and the balance:
--   owned       the server says so (the card is dimmed, Buy off)
--   affordable  the balance covers the price (unknown balance counts as yes)
--   missing     coins short (0 when affordable)
--   badge       the chip: 'owned' | 'sale' | 'new' | 'featured' | 'other' | nil, badgeText for sale ("-20%") and other
--   priceKind   'owned' | 'poor' | 'sale' | 'normal'
function V.cardState(data, points)
  data = type(data) == 'table' and data or {}
  local cost = tonumber(data.cost)
  local balance = tonumber(points)
  local owned = data.owned == true
  local affordable = true
  local missing = 0
  if cost and balance and cost > balance then affordable = false; missing = cost - balance end
  local kinds, other = {}, nil
  for _, t in ipairs(type(data.tags) == 'table' and data.tags or {}) do
    if type(t) == 'string' then
      local k = V.tagKind(t)
      kinds[k] = true
      if k == 'other' and not other then other = t end
    end
  end
  local oldCost = tonumber(data.oldCost)
  local onSale = oldCost ~= nil and cost ~= nil and oldCost > cost
  local pct = V.salePercent(data.tags)
  if not pct and onSale and oldCost > 0 then pct = math.floor((oldCost - cost) * 100 / oldCost + 0.5) end
  local badge, badgeText
  if owned then badge = 'owned'
  elseif onSale or kinds.sale then
    badge = 'sale'
    badgeText = pct and ('-' .. pct .. '%') or nil
  elseif kinds.new then badge = 'new'
  elseif kinds.featured then badge = 'featured'
  elseif other then badge, badgeText = 'other', other end
  local priceKind = 'normal'
  if owned then priceKind = 'owned'
  elseif not affordable then priceKind = 'poor'
  elseif onSale then priceKind = 'sale' end
  return { owned = owned, affordable = affordable, missing = missing, badge = badge, badgeText = badgeText,
    priceKind = priceKind, onSale = onSale }
end

-- the sub line of a card: "x100" for a pack of items, else nothing. Only `amount` counts, the items the buyer gets (server
-- shop.lua, offers of kind item); `count` is how many the picture is drawn with: a service or unlock such as World
-- Experience is drawn as a pile of 100 and is one purchase (owner 2026-11-22: "itens na store aparecem com x100")
function V.subLine(data)
  local n = tonumber(type(data) == 'table' and data.amount)
  if n and n > 1 and data.type == 'item' then return 'x' .. math.floor(n) end
  return ''
end

-- the date of a history line ("Bought on 2026-11-14 12:30 for 40 Chaos Coins." -> "2026-11-14 12:30"), nil without one
function V.historyDate(description)
  return tostring(description or ''):match('(%d%d%d%d%-%d%d%-%d%d %d%d:%d%d)')
end

-- ---------------------------------------------------------------- the details pane
-- What the pane offers for a picked card.
--   sel         where the server has the offer (nil: a history line, no buttons)
--   hasLook     the look preview shows it (the preview column opens)
--   tryPlan     TryOn.plan(...) of the offer ({show = bool}); nil without one
-- -> {buy = bool (enabled), showBuy, gift = bool (shown), giftEnabled, try = bool (shown), note = key, missing}
--   note: nil | 'owned' | 'poor' | 'history'
function V.detailPlan(data, points, sel, hasLook, tryPlan)
  local st = V.cardState(data, points)
  local plan = { showBuy = sel ~= nil, buy = false, gift = false, giftEnabled = false, try = false, note = nil,
    missing = st.missing, hasLook = hasLook == true, state = st }
  if not sel then
    plan.note = 'history'
    return plan
  end
  plan.buy = not st.owned and st.affordable
  plan.gift = type(data) == 'table' and data.gift == true
  plan.giftEnabled = plan.gift and st.affordable
  plan.try = type(tryPlan) == 'table' and tryPlan.show == true
  if st.owned then plan.note = 'owned'
  elseif not st.affordable then plan.note = 'poor' end
  return plan
end

-- Where the note line and the text of the details pane end (owner 2026-11-22: "texto nao aparece por completo": the text was
-- clipped after two and a half lines with empty space above BUY). The note sat on the Try on row and kept its 28 px even
-- with no text, and the row kept its place with no button on it, so the text label stopped well above BUY. Now the note
-- (28 px, none when empty) sits on the top-most button shown, and the text label takes everything above it.
-- -> {anchor = 'tryButton' | 'giftButton' | 'buyButton' | 'parent', noteHeight, noteMargin}
function V.detailLayout(plan, noteText)
  local anchor = 'parent'
  if plan and plan.try then anchor = 'tryButton'
  elseif plan and plan.gift then anchor = 'giftButton'
  elseif plan and plan.showBuy then anchor = 'buyButton' end
  local has = noteText ~= nil and noteText ~= ''
  return { anchor = anchor, noteHeight = has and 28 or 0, noteMargin = (has or anchor == 'parent') and 4 or 0 }
end

-- ---------------------------------------------------------------- the search results
-- the top group of a result: its path's first name ("Cosmetics" of {"Cosmetics", "Wings"}), the category itself for a top one
local function groupOf(offer)
  local path = type(offer) == 'table' and offer.path
  if type(path) == 'table' and type(path[1]) == 'string' then return path[1] end
  return ''
end
V.resultGroup = groupOf

-- the filter chips of a result list: {{name = nil (all) | group, count}}, All first, then the groups in the order they
-- first appear; empty when everything is in one group (nothing to filter)
function V.resultGroups(offers)
  local order, counts = {}, {}
  for _, o in ipairs(offers or {}) do
    local g = groupOf(o)
    if not counts[g] then counts[g] = 0; order[#order + 1] = g end
    counts[g] = counts[g] + 1
  end
  if #order < 2 then return {} end
  local out = { { name = nil, count = #(offers or {}) } }
  for _, g in ipairs(order) do out[#out + 1] = { name = g, count = counts[g] } end
  return out
end

-- the results of one group (all when group is nil)
function V.filterResults(offers, group)
  if group == nil then return offers or {} end
  local out = {}
  for _, o in ipairs(offers or {}) do
    if groupOf(o) == group then out[#out + 1] = o end
  end
  return out
end

-- ---------------------------------------------------------------- paging
-- "2 / 5" (nothing for one page)
function V.pageText(page, pages)
  pages = tonumber(pages) or 1
  if pages <= 1 then return '' end
  return string.format('%d / %d', math.max(1, math.min(tonumber(page) or 1, pages)), pages)
end

-- the struck old price of a card and its chip share one line (shop.otui ShopCard: the price at 66 px, the 46 px chip from
-- 118 px). Seen in a client (2026-11-27, V31): "1.35k 1.69k" and "2.5k 3.2k" ran under the "-20%" chip, which cut
-- them to "1." and "3.2". The old price shows only when both fit beside the chip (about 8 px a price character, 6 px an
-- old price character, 5 px between); the details pane still shows it. No chip: it always shows.
V.CARD_PRICE_ROOM = 50
function V.oldPriceFits(priceText, oldText, chip)
  if not chip then return true end
  return 8 * #tostring(priceText or '') + 5 + 6 * #tostring(oldText or '') <= V.CARD_PRICE_ROOM
end

-- The same rule by the drawn widths (UI tour review 2026-12-08: "270 300" beside "-10%" on a 166 px card showed "270 30":
-- the estimate above said it fits). cardW: the card's width; priceW, oldW: the auto-sized labels' widths. The price starts
-- CARD_PRICE_LEFT px in (the title margin, the coin and its gap), the chip takes CARD_CHIP_RIGHT px at the right (48 px,
-- its 8 px margin, 4 px clear). A card not laid out yet (width 0) falls back to the text estimate.
V.CARD_PRICE_LEFT = 69
V.CARD_CHIP_RIGHT = 60
function V.oldPriceFitsPx(cardW, priceW, oldW, chip, priceText, oldText)
  if not chip then return true end
  cardW, priceW, oldW = tonumber(cardW) or 0, tonumber(priceW) or 0, tonumber(oldW) or 0
  -- a width not laid out yet (0, or a label still as wide as its card) falls back to the character rule
  if cardW <= 0 or priceW <= 0 or oldW <= 0 or priceW >= cardW or oldW >= cardW then
    return V.oldPriceFits(priceText, oldText, chip)
  end
  return priceW + 5 + oldW <= cardW - V.CARD_PRICE_LEFT - V.CARD_CHIP_RIGHT
end

-- The tooltip of the balance (O919): the total, then the bought coins (they never expire) and the earned coins (a share of them,
-- up to a cap, carries into the next season; the rest goes at the season end), then the season pass coins back when there
-- are any (owner 2026-12-08: never cut at a season end). An old server sends no split: the total only.
-- translate is tr (it formats like string.format), fmt groups the thousands (comma_value: ChaosLocale's grouping).
function V.coinTooltip(data, translate, fmt)
  fmt = fmt or tostring
  local lines = { translate('Chaos Coins:') .. ' ' .. fmt(data.points or 0) }
  if data.bought ~= nil and data.earned ~= nil then
    lines[#lines + 1] = translate('Bought: %s (never expire)', fmt(data.bought))
    lines[#lines + 1] = translate('Earned: %s (%s%% up to %s carry into the next season)', fmt(data.earned),
      tostring(data.carryPct or 25), fmt(data.carryCap or 500))
    if (tonumber(data.pass) or 0) > 0 then
      lines[#lines + 1] = translate('Season pass: %s (kept whole at the season end)', fmt(data.pass))
    end
  end
  return table.concat(lines, '\n')
end
