-- luajit seasonpowers_test.lua && lua5.3 seasonpowers_test.lua (CI runs it from the repo root)
local dir = (arg and arg[0] or ''):match('^(.*[/\\])') or './'
dofile(dir .. 'seasonpowers.lua')
local SP = SeasonPowers
local fails = 0
local function eq(a, b, what)
  if a ~= b then print('FAIL ' .. what .. ': ' .. tostring(a) .. ' ~= ' .. tostring(b)); fails = fails + 1 end
end

-- off: the server sends no powers field, or an empty list -> hidden
eq(SP.text(nil), nil, 'no state: hidden')
eq(SP.text({ season = { id = 1 } }), nil, 'no powers field (off): hidden')
eq(SP.text({ powers = {} }), nil, 'empty list: hidden')
eq(SP.text({ powers = 'junk' }), nil, 'not a list: hidden')
eq(SP.text({ powers = { {}, 'junk', { name = '' } } }), nil, 'rows without a name: hidden')

-- on: the rows as season_powers.lua windowRows sends them (pt-BR player)
local state = { powers = {
  { key = 'stormcall', name = 'Chamado da Tempestade', target = 'energy', targetName = 'energia', bonus = 6,
    text = 'As magias de energia causam 6% a mais de dano.' },
  { key = 'forgotten_arts', name = 'Artes Esquecidas', target = 'spells', targetName = 'magias escolhidas', bonus = 10.7,
    text = 'Bonebreaker causa 10% a mais.' },
  { key = 'bad', name = 'Bad', bonus = -3 },
} }
local rows = SP.rows(state)
eq(#rows, 3, 'three rows')
eq(rows[1].targetName, 'energia', 'target name kept')
eq(rows[2].bonus, 10, 'bonus a whole number')
eq(rows[3].bonus, 0, 'negative bonus is 0')
eq(rows[3].targetName, '', 'missing target name is empty')
eq(rows[3].text, '', 'missing text is empty')
eq(SP.line(rows[1]), 'Chamado da Tempestade (energia, +6%): As magias de energia causam 6% a mais de dano.', 'line')
local text = SP.text(state)
eq(text ~= nil, true, 'shown with powers')
eq(text:match('^[^\n]+'), 'Season powers:', 'heading first')
local n = 0
for _ in text:gmatch('\n') do n = n + 1 end
eq(n, 3, 'one line a power')

-- at most 6 rows
local many = { powers = {} }
for i = 1, 9 do many.powers[i] = { name = 'P' .. i, bonus = i } end
eq(#SP.rows(many), 6, 'at most six rows')

-- the client's tr is used when present
tr = function(s, ...) if s == 'Season powers:' then return 'Poderes da temporada:' end return string.format(s, ...) end
eq(SP.text(state):match('^[^\n]+'), 'Poderes da temporada:', 'tr used')
tr = nil

if fails > 0 then print(fails .. ' failure(s)') os.exit(1) end
print('seasonpowers_test: ok')
