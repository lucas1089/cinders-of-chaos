-- Client language, the pure part (no client API; locale_core_test.lua runs it with plain luajit and lua5.3).
-- client/MANIFEST.md "Localization".
--
-- Languages: 'en' (the keys themselves) and 'pt-BR' (pt_br.lua). tr(text, ...) looks the text up in the table of the
-- chosen language, else asks the base client's own tr (its locale files translate the base windows), else keeps the
-- English; with arguments the result is string.format(found, ...). The table's values are UTF-8 in pt_br.lua and
-- become cp1252 here (the client's fonts draw cp1252 bytes, client/MANIFEST.md "OFL fonts").
-- First run: pt-BR when the system's locale is Portuguese (LANG / LC_ALL / LC_MESSAGES / LANGUAGE, or the C locale
-- name: "pt_BR.UTF-8", "Portuguese_Brazil.1252"), else English.

ChaosLocaleCore = ChaosLocaleCore or {}
local L = ChaosLocaleCore

L.LANGS = { 'pt-BR', 'en' }
L.NAMES = { ['pt-BR'] = 'Portugu\234s (Brasil)', en = 'English' }
-- the base client's locale names (client_locales) that match ours, tried in order
L.BASE_NAMES = { ['pt-BR'] = { 'pt-BR', 'pt_BR', 'pt' }, en = { 'en', 'en-US' } }

function L.normalize(lang)
  if type(lang) ~= 'string' then return nil end
  local l = lang:lower():gsub('_', '-')
  if l == 'pt' or l:sub(1, 3) == 'pt-' or l:find('^portugu') then return 'pt-BR' end
  if l == 'en' or l:sub(1, 3) == 'en-' or l:find('^english') then return 'en' end
  return nil
end

-- the language for a first run from the system's locale names (env values, the C locale name); nil when none says
function L.fromSystem(names)
  for _, n in ipairs(names or {}) do
    if type(n) == 'string' and n ~= '' and n ~= 'C' and n ~= 'POSIX' then
      local first = n:match('^[^:]+') or n -- LANGUAGE is a list "pt_BR:en"
      local lang = L.normalize(first:match('^[^.@]+') or first)
      if lang then return lang end
    end
  end
  return nil
end

-- the saved choice, else the system's, else English
function L.choose(saved, systemNames)
  return L.normalize(saved) or L.fromSystem(systemNames) or 'en'
end

local HIGH = { [0x20AC] = 128, [0x201A] = 130, [0x0192] = 131, [0x201E] = 132, [0x2026] = 133, [0x2020] = 134,
  [0x2021] = 135, [0x02C6] = 136, [0x2030] = 137, [0x0160] = 138, [0x2039] = 139, [0x0152] = 140, [0x017D] = 142,
  [0x2018] = 145, [0x2019] = 146, [0x201C] = 147, [0x201D] = 148, [0x2022] = 149, [0x2013] = 150, [0x2014] = 151,
  [0x02DC] = 152, [0x2122] = 153, [0x0161] = 154, [0x203A] = 155, [0x0153] = 156, [0x017E] = 158, [0x0178] = 159 }

-- UTF-8 -> cp1252 (a character cp1252 lacks becomes '?'); a string that is not valid UTF-8 is returned as it is
function L.toCp1252(s)
  if type(s) ~= 'string' or not s:find('[\128-\255]') then return s end
  local out, i, n = {}, 1, #s
  while i <= n do
    local c = s:byte(i)
    if c < 128 then
      out[#out + 1] = string.char(c); i = i + 1
    else
      local extra = (c >= 0xC2 and c <= 0xDF) and 1 or (c >= 0xE0 and c <= 0xEF) and 2 or (c >= 0xF0 and c <= 0xF4) and 3 or nil
      if not extra or i + extra > n then return s end
      local cp = c % (extra == 1 and 32 or extra == 2 and 16 or 8)
      for k = 1, extra do
        local cc = s:byte(i + k)
        if cc < 128 or cc > 191 then return s end
        cp = cp * 64 + (cc - 128)
      end
      i = i + extra + 1
      if cp <= 255 then
        out[#out + 1] = string.char(cp)
      elseif cp ~= 0xFEFF then
        out[#out + 1] = string.char(HIGH[cp] or 63)
      end
    end
  end
  return table.concat(out)
end

-- upper case of a cp1252 string (string.upper only knows ASCII in the C locale: "come\231ar" kept its "\231"):
-- a-z, the accented 224..254 but the division sign 247, and \154 \156 \158 \255 (s/oe/z caron, y diaeresis)
local UPPER_HIGH = { [154] = 138, [156] = 140, [158] = 142, [255] = 159 }
function L.upper(s)
  if type(s) ~= 'string' then return s end
  return (s:gsub('[a-z\128-\255]', function(c)
    local b = c:byte()
    if b < 128 then return string.char(b - 32) end
    if b >= 224 and b <= 254 and b ~= 247 then return string.char(b - 32) end
    local u = UPPER_HIGH[b]
    return u and string.char(u) or c
  end))
end

-- a table {english = utf8} -> {english = cp1252}
function L.prepare(t)
  local out = {}
  for k, v in pairs(t or {}) do
    if type(k) == 'string' and type(v) == 'string' and v ~= '' then out[k] = L.toCp1252(v) end
  end
  return out
end

-- O1045: boss names (boss_names_data.lua, generated from server/data/monster/boss_names_pt.csv): {lower-case English
-- name = pt-BR utf8} -> {lower-case English name = pt-BR cp1252}
function L.prepareBossNames(t)
  local out = {}
  for k, v in pairs(t or {}) do
    if type(k) == 'string' and type(v) == 'string' and v ~= '' then out[k:lower()] = L.toCp1252(v) end
  end
  return out
end

-- the name a boss shows in `lang`: its pt-BR name for pt-BR (whole name, any case, with or without a leading article;
-- the level the server writes after a monster's name, "The Well Ghoul [15]", is kept), else the name as it came. Not a
-- boss of ours: the name as it came.
function L.bossName(names, name, lang)
  if type(name) ~= 'string' or name == '' or lang ~= 'pt-BR' or type(names) ~= 'table' then return name end
  local base, level = name:match('^(.-)( %[%d+%])$')
  base = base or name
  local low = base:lower()
  local shown = names[low] or names[(low:gsub('^the ', ''))] or names['the ' .. low]
  if not shown then return name end
  return shown .. (level or '')
end

local function format(pattern, ...)
  if select('#', ...) == 0 then return pattern end
  local ok, s = pcall(string.format, pattern, ...)
  return ok and s or nil
end

-- tr(text, ...) for a language table (nil: English) and the base client's tr (or nil)
function L.translate(table_, baseTr, text, ...)
  if type(text) ~= 'string' then
    if baseTr then
      local ok, s = pcall(baseTr, text, ...)
      if ok then return s end
    end
    return text
  end
  local found = table_ and table_[text]
  if found then
    local s = format(found, ...)
    if s then return s end
  end
  if baseTr then
    local ok, s = pcall(baseTr, text, ...)
    if ok and type(s) == 'string' then return s end
  end
  return format(text, ...) or text
end

-- ---------------------------------------------------------------- numbers (O506)
-- Brazilian Portuguese groups thousands with a point and writes decimals with a comma: 3.300 and 1,5%. English: 3,300 and 1.5.
-- The texts of the client are written in the English form (1,234,567 / 12.5); L.localize turns such a text into the form of the
-- language, and is the identity for English, so English stays as it was.
L.SEPARATORS = { en = { group = ',', decimal = '.' }, ['pt-BR'] = { group = '.', decimal = ',' } }

function L.separators(lang)
  return L.SEPARATORS[L.normalize(lang) or 'en'] or L.SEPARATORS.en
end

-- digits '1234567' -> '1,234,567' with the separator `sep` (a string of digits only; anything else is returned as it is)
local function groupDigits(digits, sep)
  local n = #digits
  if n <= 3 or digits:find('%D') then return digits end
  local first, parts = n % 3, {}
  if first > 0 then parts[1] = digits:sub(1, first) end
  for i = first + 1, n, 3 do parts[#parts + 1] = digits:sub(i, i + 2) end
  return table.concat(parts, sep)
end

-- true when `text` is wholly one number in the English form: digits, or digits grouped by commas in threes, then an optional
-- decimal part ('1234', '1,234,567', '-1,234.5', '12.25'); not '1,23', '1.2.3', '12 000', '1e5', '2026-10-08'
local function isEnglishNumber(text)
  local int = text:match('^-?([%d,]+)%.%d+$') or text:match('^-?([%d,]+)$')
  if not int then return false end
  if int:find('^%d+$') then return true end
  local plain = int:gsub(',', '')
  return plain ~= '' and int:find('^%d') ~= nil and groupDigits(plain, ',') == int
end

-- a number (or a text of digits: '1234', '-1234.5') written for `lang`: 1234567 -> '1.234.567' in pt-BR; 1.5 -> '1,5'. Anything
-- else (a text that is not a number, nil, a table, NaN, infinity) comes back as it is.
function L.formatNumber(value, lang)
  local text
  if type(value) == 'number' then
    if value ~= value or value == math.huge or value == -math.huge then return value end
    if value == math.floor(value) and math.abs(value) < 2 ^ 53 then
      text = string.format('%d', value)
    else
      text = string.format('%.14g', value)
      if text:find('[eEn]') then return value end
    end
  elseif type(value) == 'string' then
    text = value
  else
    return value
  end
  local sign, int, frac = text:match('^(-?)(%d+)(%.%d+)$')
  if not sign then sign, int = text:match('^(-?)(%d+)$') end
  if not sign then return value end
  local sep = L.separators(lang)
  return sign .. groupDigits(int, sep.group) .. (frac and (sep.decimal .. frac:sub(2)) or '')
end

-- an integer: the number rounded down, then formatNumber (a non-number comes back as it is)
function L.formatInteger(value, lang)
  local n = type(value) == 'number' and value or (type(value) == 'string' and value:find('^-?%d+%.?%d*$') and tonumber(value)) or nil
  if n == nil or n ~= n or n == math.huge or n == -math.huge then return value end
  return L.formatNumber(math.floor(n), lang)
end

-- a number text written in the English form (1,234,567 / -1,234.5 / 12.25 / 3300) for `lang`: the separators change places
-- ('1.234.567', '-1.234,5', '12,25', '3300'), nothing is grouped or rounded. English, and any text that is not wholly one such
-- number (words, ranges, times, ids, '1,23'), come back as they are.
function L.localize(text, lang)
  if type(text) ~= 'string' then return text end
  local sep = L.separators(lang)
  if sep == L.SEPARATORS.en or not isEnglishNumber(text) then return text end
  return (text:gsub('[,%.]', function(c) return c == ',' and sep.group or sep.decimal end))
end

-- An amount a player typed: '1500', '1,500', '1.500', '1.234.567', '5k', '2.5m', '2,5m', '2kk', '1b' -> a number, else nil
-- (also for ''). Groups of three digits are thousands with either sign. With a suffix, or where decimals are allowed
-- (`decimals`), one group could also be a decimal part: the language's own thousands sign decides ('1.500k' is 1,500,000 in
-- pt-BR and 1,500 in English). Without a suffix and without `decimals` a decimal part ('2.5') is refused, never cut.
local MULT = { [''] = 1, k = 1000, kk = 1000000, m = 1000000, b = 1000000000 }
function L.parseAmount(text, lang, decimals)
  if type(text) == 'number' then
    if text ~= text or text < 0 or text == math.huge then return nil end
    return text
  end
  local body, suffix = tostring(text or ''):lower():gsub('%s', ''):match('^([%d.,]+)(%a*)$')
  local mult = suffix and MULT[suffix]
  if not mult or not body:find('%d') then return nil end
  body = body:gsub('[.,]$', '') -- still typing: '1.'
  local dots, commas = select(2, body:gsub('%.', '')), select(2, body:gsub(',', ''))
  local int, frac = body, ''
  local last = body:match('.*([.,])')
  if last then
    local group -- the sign that groups the thousands, when there is one
    if dots > 0 and commas > 0 then
      group = last == '.' and ',' or '.' -- both: the last one is the decimal sign
      if (last == '.' and dots or commas) > 1 then return nil end
    elseif dots + commas > 1 then
      group = last
    elseif body:find('^[1-9]%d?%d?[.,]%d%d%d$') and
      ((mult == 1 and not decimals) or last == L.separators(lang).group) then
      group = last
    end
    if last ~= group then
      int, frac = body:match('^(.*)[.,](%d*)$')
    end
    if group then
      local first, rest = int:match('^(%d+)(.*)$')
      if not first or #first > 3 or rest:gsub('%' .. group .. '%d%d%d', '') ~= '' then return nil end
      int = int:gsub('%D', '')
    end
  end
  if frac ~= '' and mult == 1 and not decimals then return nil end
  if #int > 15 or #frac > 15 then return nil end
  local value = (tonumber(int) or 0) * mult
  if frac ~= '' then
    value = value + tonumber(frac) * mult / 10 ^ #frac
    local near = math.floor(value + 0.5)
    if math.abs(value - near) < 1e-9 * math.max(1, near) then value = near end -- 2.3m is 2,300,000 and not 2,299,999.9
  end
  return value
end

-- the hello for the server (opcode 157, server i18n.lua): the language of its texts
function L.hello(lang)
  return { action = 'hello', lang = L.normalize(lang) or 'en' }
end

-- ---------------------------------------------------------------- live switch (V37)
-- The texts a window took from tr() when it was built, swapped for the new language without a reload: a map
-- {old text = new text} of the plain entries (no % conversions). from / to: the languages, tbl: the prepared table of
-- the non-English language. A text that two keys share in the reverse direction is left out (not sure which one).
-- So is, in the reverse direction, a text that is also its own key ("Timers" is "Timers" and "Timer Helper") and a
-- one-letter text: "E" is "And" and also the key E on the hotbar, which became "AND" after a switch to English (2026-12-15).
-- The letters are counted as UTF-8 when the text is valid UTF-8 (a raw table), else as cp1252 bytes (a prepared one),
-- so "É" is one letter both ways. No utf8 library: LuaJIT has none.
function L.letters(s)
  local n, i, len = 0, 1, #s
  while i <= len do
    local c = s:byte(i)
    local size = c < 0x80 and 1 or c >= 0xF0 and c < 0xF5 and 4 or c >= 0xE0 and c < 0xF0 and 3 or c >= 0xC2 and c < 0xE0 and 2 or 0
    if size == 0 or i + size - 1 > len then return len end
    for j = i + 1, i + size - 1 do
      local b = s:byte(j)
      if b < 0x80 or b > 0xBF then return len end
    end
    n, i = n + 1, i + size
  end
  return n
end

function L.relabelMap(tbl, from, to)
  from, to = L.normalize(from), L.normalize(to)
  local map = {}
  if not from or not to or from == to or type(tbl) ~= 'table' then return map end
  local dup = {}
  for k, v in pairs(tbl) do
    if from ~= 'en' and type(k) == 'string' and type(v) == 'string' and (k == v or L.letters(v) <= 1) then
      dup[v] = true
    elseif type(k) == 'string' and type(v) == 'string' and not k:find('%', 1, true) and k ~= v then
      if from == 'en' then
        map[k] = v
      elseif map[v] ~= nil and map[v] ~= k then
        if map[v]:lower() == k:lower() then
          -- the same words in another case ('Apply Plan', 'Apply plan', V39: seen left in pt-BR after a switch back): one of
          -- them, the same one every time
          if k < map[v] then map[v] = k end
        else
          dup[v] = true
        end
      else
        map[v] = k
      end
    end
  end
  for v in pairs(dup) do map[v] = nil end
  return map
end

return L
