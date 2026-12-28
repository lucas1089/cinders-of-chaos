-- luajit optionssearch_test.lua (CI runs every client *_test.lua from the repo root, under LuaJIT and Lua 5.3)
-- The search of the Settings window (O1256): the entries of a page's rows and the match of a query.
local n, failed = 0, 0
local function eq(a, b, m)
  n = n + 1
  if a ~= b then failed = failed + 1 print('FAIL ' .. (m or '') .. ': ' .. tostring(a) .. ' ~= ' .. tostring(b)) end
end

local dir = (arg and arg[0] and arg[0]:match('^(.*[/\\])')) or ''
dofile(dir .. 'optionsmirror.lua')
dofile(dir .. 'optionssearch.lua')
dofile(dir .. '../game_helpsearch/helpcore.lua')
local M, S, fold = OptionsMirror, OptionsSearch, HelpCore.fold

eq(S.name('  Luz ambiente:  '), 'Luz ambiente', 'no colon, no spaces round it')
eq(S.name('two\nlines'), 'two lines', 'one line')
eq(S.path('Gráficos', 'Efeitos'), 'Gráficos > Efeitos', 'page and section')
eq(S.path('Gráficos', 'Gráficos'), 'Gráficos', 'a section named as its page is said once')
eq(S.path('Som', nil), 'Som', 'a page with no sections')

-- the rows of a page as OptionsMirror.plan gives them
local light, vsync, mode, reset = {}, {}, {}, {}
local rows = M.plan({
  { kind = 'label', text = 'Tela' },
  { kind = 'label', text = 'Luz ambiente: 60%' }, { kind = 'range', widget = light, min = 0, max = 100 },
  { kind = 'check', widget = vsync, text = 'Sincronização vertical', tip = 'Evita cortes na imagem.' },
  { kind = 'label', text = 'Modo de tela' }, { kind = 'select', widget = mode, options = { 'Janela', 'Tela cheia' } },
  { kind = 'button', widget = reset, text = 'Restaurar' },
  { kind = 'label', text = '100%' },
  { kind = 'para', text = 'Um parágrafo sobre a tela.' },
})
local list = S.entries(rows, { key = 'graphics', page = 'Gráficos', section = 'Gráficos', source = 'graphics' })
eq(#list, 5, 'caption, slider, check, combo box, button; no bare value, no paragraph')
eq(list[2].widget, light, 'a field leads to its control')
eq(list[2].source, 'graphics', 'the base page of the entry')
for _, e in ipairs(S.entries(M.plan({ { kind = 'check', widget = {}, text = 'Tocar música da região' } }),
  { key = 'sound', page = 'Som' })) do list[#list + 1] = e end

local function first(q)
  local hits, total = S.find(list, q, fold)
  return hits[1] and hits[1].name, total
end
eq(first('luz'), 'Luz ambiente: 60%', 'by its first word')
eq(first('SINCRONIZACAO'), 'Sincronização vertical', 'without case or accents')
eq(first('sincronização'), 'Sincronização vertical', 'with the accents typed')
eq(first('sincroniza\231\227o'), 'Sincronização vertical', 'typed in the client\'s one-byte code page')
eq(first('vertical'), 'Sincronização vertical', 'by a later word')
eq(first('ambiente luz'), 'Luz ambiente: 60%', 'words in any order')
eq(first('musica'), 'Tocar música da região', 'an option of another page')
eq(first('som regiao'), 'Tocar música da região', 'the page name helps a word of the name')
eq(first('cheia'), 'Modo de tela', 'by a choice of the combo box')
eq(first('cortes'), 'Sincronização vertical', 'by the tooltip')
eq(first('luz vertical'), nil, 'every word must match the same option')
eq(first('100%.'), nil, 'the query is plain text, not a pattern')
eq(first('  '), nil, 'only spaces')

-- the name comes before the caption, the caption's own match before a tooltip
local hits, total = S.find(list, 'tela', fold)
eq(total, 2, 'two entries say it')
eq(hits[1].name, 'Tela', 'a caption that starts with it')
eq(hits[2].name, 'Modo de tela', 'then the option')
hits = S.find({
  { key = 'a', name = 'Other', path = 'A', more = 'light' }, { key = 'a', name = 'Light', path = 'A', more = '', weak = true },
  { key = 'a', name = 'Light of the map', path = 'A', more = '' }, { key = 'a', name = 'Ambient light', path = 'A', more = '' },
}, 'light')
eq(hits[1].name, 'Light of the map', 'an option before a caption of the same match')
eq(hits[2].name, 'Light', 'the caption')
eq(hits[3].name, 'Ambient light', 'a later word')
eq(hits[4].name, 'Other', 'the tooltip last')

-- the same option twice is one result; a long list is cut and says how many there are
local many = { { key = 'a', name = 'Bar 1', path = 'A', more = '' } }
for i = 1, 60 do many[#many + 1] = { key = 'a', name = 'Bar ' .. i, path = 'A', more = '' } end
hits, total = S.find(many, 'bar')
eq(#hits, S.MAX_RESULTS, 'at most MAX_RESULTS')
eq(total, 60, 'all that matched, once each')

eq(S.active('a'), false, 'one letter is not a search yet')
eq(S.active(' a '), false, 'spaces do not count')
eq(S.active('hp'), true, 'two letters')
eq(S.active(nil), false, 'no text')

print('optionssearch_test: ' .. n .. ' checks, ' .. failed .. ' failed')
if failed > 0 then os.exit(1) end
