-- Text helpers of the spell supports window that need no client API (tested by supportstext_test.lua).
--   SupportsText.shorten(text, fits)       the longest start of `text`, cut at a word and ended with "...", for
--                                          which fits(candidate) is true (text itself when it fits); second
--                                          result: true when it was shortened
--   SupportsText.wrap(text, width, indent) `text` broken into lines of at most `width` characters at spaces;
--                                          lines after the first start with `indent`
--   SupportsText.freeLine(free, spellName, modText)  O451: the window's line for the free support of the spell modifier
--                                          mastery the player holds on the spell (the server's spell.free), or nil;
--                                          modText is the mastery's own sentence (game_passivetree treespellmods.lua)
local function tr(s, ...) local g = (rawget(_G, 'tr') or (rawget(_G, 'ChaosLocale') or {}).tr) if g then return g(s, ...) end if select('#', ...) > 0 then return string.format(s, ...) end return s end -- i18n (client_chaos_locale)

SupportsText = {}

local ELLIPSIS = '...'

function SupportsText.shorten(text, fits)
  text = tostring(text or '')
  if text == '' or fits(text) then return text, false end
  -- cut points: the end of every word (trailing spaces and punctuation that would sit before "..." dropped)
  local cuts = {}
  for pos in text:gmatch('%S+()') do
    if pos <= #text then cuts[#cuts + 1] = pos - 1 end
  end
  local function at(n)
    return (text:sub(1, n):gsub('[%s,;:%.%(]+$', '')) .. ELLIPSIS
  end
  -- binary search: the candidate grows with the cut, so "fits" turns from true to false once
  local lo, hi, best = 1, #cuts, nil
  while lo <= hi do
    local mid = math.floor((lo + hi) / 2)
    if fits(at(cuts[mid])) then
      best, lo = mid, mid + 1
    else
      hi = mid - 1
    end
  end
  if best then return at(cuts[best]), true end
  -- not even the first word fits: cut it by characters
  lo, hi = 1, math.min(#text, cuts[1] or #text)
  local chars
  while lo <= hi do
    local mid = math.floor((lo + hi) / 2)
    if fits(at(mid)) then
      chars, lo = mid, mid + 1
    else
      hi = mid - 1
    end
  end
  return chars and at(chars) or ELLIPSIS, true
end

function SupportsText.wrap(text, width, indent)
  text = tostring(text or '')
  indent = indent or ''
  width = math.max(tonumber(width) or 60, 4)
  local lines, line = {}, ''
  for word in text:gmatch('%S+') do
    local limit = #lines == 0 and width or width - #indent
    if line == '' then
      line = word
    elseif #line + 1 + #word <= limit then
      line = line .. ' ' .. word
    else
      lines[#lines + 1] = line
      line = word
    end
  end
  if line ~= '' or #lines == 0 then lines[#lines + 1] = line end
  return table.concat(lines, '\n' .. indent)
end

function SupportsText.freeLine(free, spellName, modText)
  if type(free) ~= 'table' or not tonumber(free.choice) then return nil end
  local body = modText
  if type(body) ~= 'string' or body == '' then
    body = tr('%s: a reduced %s rune, free.', tostring(spellName or ''), tostring(free.supportName or free.support or ''))
  end
  local line = tr('Tree mastery %s: %s', tostring(free.name or ''), body)
  if free.active == false then
    line = line .. ' ' .. tr('A stronger socketed rune of the same support counts instead.')
  end
  return line
end

-- The window's sizes by the room the screen leaves (ChaosTheme.screenRoom; UI tour 2026-12-10). A desktop window of
-- 960 x 540 never takes the $mobile rules (a phone's), and client_chaos_screenfit squashed the socket panel to 248, so
-- the third socket row was cut and the runes title lay over it, at 1280 x 720 too. The window now picks a layout whose
-- height fits the room: full (the style), medium (the rune text and the answer one line lower, the answer beside the
-- Combine button) or short (the phone's sizes: sockets of 56 with their buttons side by side, one row of runes).
-- window = the window's height; the rest are the heights of the parts (spellsupports.otui ids).
SupportsText.LAYOUTS = {
  full = { name = 'full', window = 616, details = 296, info = 28, free = 28, freeTop = 2, socket = 64, text = 42,
    buttons = { 104, 52 }, button = 104, runesFrame = 100, runeInfo = 40, result = 40, resultBeside = false },
  medium = { name = 'medium', window = 556, details = 296, info = 28, free = 28, freeTop = 2, socket = 64, text = 42,
    buttons = { 104, 52 }, button = 104, runesFrame = 100, runeInfo = 28, result = 28, resultBeside = true },
  short = { name = 'short', window = 460, details = 248, info = 14, free = 14, freeTop = 0, socket = 56, text = 30,
    buttons = { 232, 32 }, button = 112, runesFrame = 52, runeInfo = 28, result = 28, resultBeside = true },
}
-- the header without the O451 free line: the free label keeps one pixel (the client gives a label of height 0 the height
-- of its text again, 14 px, which pushed the third socket over the panel's edge onto the runes title: UI tour
-- 2026-12-22) and the info label takes the rest, so the separator stays where it is
SupportsText.NO_FREE = 1
function SupportsText.infoAlone(info, free)
  return info + free - SupportsText.NO_FREE
end
-- the height the socket panel's content needs in a layout (spellsupports.otui details: padding 4 each side, name 16,
-- the gaps 2, the separator 1 between gaps of 4, three sockets 4 apart)
function SupportsText.detailsHeight(l)
  return 4 + 16 + 2 + l.info + l.freeTop + l.free + 4 + 1 + 4 + 3 * l.socket + 2 * 4 + 4
end
SupportsText.FRAME = 63 -- the window's title and frame (51 + 12)
-- a socket's text: three lines of verdana-11px-rounded are 42 px (a 16 px glyph, then 13 px a line), two 29; the card
-- pads 3 (SupportSocket). At 40 / 28 the fit test kept a line less: "...or drag a..." (UI tour 2026-12-10)
SupportsText.GLYPH, SupportsText.LINE, SupportsText.SOCKET_PAD = 16, 13, 3
function SupportsText.textLines(h)
  h = tonumber(h) or 0
  if h < SupportsText.GLYPH then return 0 end
  return 1 + math.floor((h - SupportsText.GLYPH) / SupportsText.LINE)
end

-- the characters of a socket's text line in the short layout: the buttons side by side leave the text 192 px, and
-- verdana-11px-rounded draws about 6.7 px a character (28 shown; 27 kept as a margin). At two lines the locked third
-- socket's "Opens with 2 Orbs of Sockets (you have 0). Needs level 200." was cut at "Needs level..." (UI tour
-- 2026-12-10, sixth review): the level comes first now, in one sentence that keeps to two lines in both languages.
SupportsText.TEXT_CHARS = 27
function SupportsText.lockedText(level, need, have)
  return tr('Needs level %d and %d Orbs of Sockets (you have %d).', tonumber(level) or 0, tonumber(need) or 2,
    tonumber(have) or 0)
end

-- the right column's height under the frame for a layout: details, runes title 6 + 16, runes frame 4 + h, rune text
-- 4 + h, then the Combine row (the answer above the button, or beside it: 4 + its height)
function SupportsText.columnHeight(l)
  local bottom = l.resultBeside and (4 + l.result) or (4 + l.result + 4 + 24)
  return l.details + 22 + 4 + l.runesFrame + 4 + l.runeInfo + bottom
end

function SupportsText.layoutFor(room)
  local L = SupportsText.LAYOUTS
  if type(room) ~= 'number' or room ~= room or room <= 0 or room >= L.full.window then return L.full end
  if room >= L.medium.window then return L.medium end
  return L.short
end

return SupportsText
