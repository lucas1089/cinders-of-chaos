-- Chaos theme: imports the shared Chaos* styles as early as possible so every
-- other module (client_chaos_topbar, game_*, ...) can use them in its .otui.
--
-- OTUI has no variables, so the palette is written once in styles.otui (header
-- comment) and mirrored here for Lua code that needs the same colours.

-- The interface skin (client/MANIFEST.md "Interface skins"): skin_core.lua is the logic, skin_boot.lua (run by init.lua at
-- start) has put the chosen skin's images in front of the client's own, ChaosSkinBoot says what it did.
local SkinCore = ChaosSkinCore or dofile('/modules/client_chaos_theme/skin_core.lua')
ChaosSkinCore = SkinCore

ChaosTheme = {
  -- the active skin's colours (classic: the table styles.otui is written with); modules that paint in Lua read these
  palette = {},
  imagePath = '/images/chaos/',
  skin = SkinCore.DEFAULT,
}
for k, v in pairs(SkinCore.PALETTES[SkinCore.DEFAULT]) do ChaosTheme.palette[k] = v end
-- This module is sandboxed, so the table above is local to it. The Interface skin row of Options (base patch 0159) reads the
-- global ChaosTheme, so the real global is set too; without it that row hides its button. Modules reach it as
-- modules.client_chaos_theme.ChaosTheme as well. Plain Lua tests have no _G split, so the guard is harmless there.
if rawget(_G, 'ChaosTheme') ~= ChaosTheme then _G.ChaosTheme = ChaosTheme end

-- the skin the images on screen belong to (what skin_boot.lua applied at start; classic when it did not run)
local function applyBootPalette()
  local boot = rawget(_G, 'ChaosSkinBoot')
  local id = boot and SkinCore.normalize(boot.skin) or SkinCore.DEFAULT
  ChaosTheme.skin = id
  for k, v in pairs(SkinCore.palette(id)) do ChaosTheme.palette[k] = v end
end
applyBootPalette()

-- Widget helpers some of our modules were written against; this engine does not ship them.
local function installWidgetHelpers()
  -- "[color=#rrggbb]text[/color]" markup -> the engine's coloured text {text, colour, text, colour, ...}
  if not UIWidget.parseColoredText then
    UIWidget.parseColoredText = function(self, text, defaultColor)
      defaultColor = defaultColor or '#ffffff'
      local parts, pos = {}, 1
      text = tostring(text or '')
      while true do
        local s, e, color, inner = text:find('%[color=(#?%x+)%](.-)%[/color%]', pos)
        if not s then break end
        if s > pos then
          parts[#parts + 1] = text:sub(pos, s - 1)
          parts[#parts + 1] = defaultColor
        end
        parts[#parts + 1] = inner
        parts[#parts + 1] = color
        pos = e + 1
      end
      if pos <= #text then
        parts[#parts + 1] = text:sub(pos)
        parts[#parts + 1] = defaultColor
      end
      if self.setColoredText then
        self:setColoredText(parts)
      else
        self:setText((text:gsub('%[/?color[^%]]*%]', '')))
      end
    end
  end

  -- rich tooltip (title + list of lines) -> plain multi-line tooltip
  if not UIWidget.setExtendedTooltip then
    UIWidget.setExtendedTooltip = function(self, title, texts, style)
      self.extendedTooltip = { title = title, texts = texts, style = style }
      local lines = { tostring(title or '') }
      if type(texts) == 'table' then
        for _, line in ipairs(texts) do
          lines[#lines + 1] = type(line) == 'table' and tostring(line.text or line[1] or '') or tostring(line)
        end
      elseif texts then
        lines[#lines + 1] = tostring(texts)
      end
      self:setTooltip(table.concat(lines, '\n'))
    end
    UIWidget.removeExtendedTooltip = function(self)
      self.extendedTooltip = nil
      self:removeTooltip()
    end
    UIWidget.getExtendedTooltip = function(self)
      return self.extendedTooltip
    end
  end
  -- the rich tooltip controller of the same family; the plain tooltip above needs no control
  if not rawget(_G, 'g_extendedtooltip') then
    local noop = function() end
    rawset(_G, 'g_extendedtooltip', { init = noop, terminate = noop, show = noop, hide = noop })
  end
end

-- ---------------------------------------------------------------- window ornaments
-- Styles with `&chaosOrnate: true` (the skinned Window in data/styles/10-windows.otui) get gold corner
-- pieces and a crest. They are phantom children added after the window's own children (next frame),
-- so `prev` anchors and child indexes of the window's own layout are not affected.
local SKIN = '/images/chaos/skin/'
local ORN_SIZE = 44      -- corner piece size; its gem sits at (14, 14)
local ORN_INSET = 8      -- how far the piece sticks out of the window
local CREST_W, CREST_H, CREST_UP = 84, 30, 17

local function addOrnament(win, id, image, w, h, hEdge, vEdge, mx, my)
  local o = g_ui.createWidget('UIWidget', win)
  o:setId(id)
  o:setImageSource(image)
  o:setSize({ width = w, height = h })
  o:setPhantom(true)
  o:setFocusable(false)
  -- anchoring to the parent uses its padding rect, so take the padding back out
  if hEdge == AnchorLeft then
    o:addAnchor(AnchorLeft, 'parent', AnchorLeft)
    o:setMarginLeft(mx - win:getPaddingLeft())
  elseif hEdge == AnchorRight then
    o:addAnchor(AnchorRight, 'parent', AnchorRight)
    o:setMarginRight(mx - win:getPaddingRight())
  else
    o:addAnchor(AnchorHorizontalCenter, 'parent', AnchorHorizontalCenter)
    o:setMarginLeft((win:getPaddingRight() - win:getPaddingLeft()))
  end
  if vEdge == AnchorTop then
    o:addAnchor(AnchorTop, 'parent', AnchorTop)
    o:setMarginTop(my - win:getPaddingTop())
  else
    o:addAnchor(AnchorBottom, 'parent', AnchorBottom)
    o:setMarginBottom(my - win:getPaddingBottom())
  end
  return o
end

-- how far each corner piece may stick out of a window at `rect` on a screen at `root` (rects {x, y, width, height}):
-- `inset` where there is room, less where the window sits against the screen edge. A window placed flush with the right
-- edge of a 960 x 540 screen (DAT Offset Studio, UI tour 2026-12-10) had its corner gems cut by the edge.
function ChaosTheme.ornamentOverhang(rect, root, inset)
  local function room(v) return math.max(0, math.min(inset, v)) end
  if type(rect) ~= 'table' or type(root) ~= 'table' or type(inset) ~= 'number' then
    return { left = inset, right = inset, top = inset, bottom = inset }
  end
  return {
    left = room(rect.x - root.x),
    right = room(root.x + root.width - (rect.x + rect.width)),
    top = room(rect.y - root.y),
    bottom = room(root.y + root.height - (rect.y + rect.height)),
  }
end

-- The height a window can have on this screen before client_chaos_screenfit makes it lower (its WindowFitLogic.targets:
-- MARGIN 4, CLEAR_MIN 460): between the menu bar and the hotbar when that keeps 480 rows (1280 x 720), else from the
-- menu bar to the screen bottom (960 x 540: 476). A desktop window of 960 x 540 does not take the $mobile rules (those
-- are a phone's, g_app.isMobile), so a module that has a compact layout picks it by this number (UI tour 2026-12-10:
-- the fixes written as $mobile rules never showed in the 960 x 540 stills). rootH the screen height, barBottom the menu
-- bar's bottom edge, hudTop the hotbar's top edge (nil when there is none).
ChaosTheme.ROOM_MARGIN = 4
ChaosTheme.ROOM_CLEAR_MIN = 460
function ChaosTheme.windowRoom(rootH, barBottom, hudTop)
  local function num(v) return type(v) == 'number' and v == v and v ~= math.huge and v ~= -math.huge end
  if not num(rootH) or rootH <= 0 then return nil end
  local m = ChaosTheme.ROOM_MARGIN
  local top = (num(barBottom) and barBottom > 0 and barBottom < rootH) and barBottom or 0
  if num(hudTop) and hudTop > top and hudTop < rootH then
    local clear = hudTop - top - 2 * m
    if clear >= ChaosTheme.ROOM_CLEAR_MIN then return clear end
  end
  return rootH - top - 2 * m
end

-- the room of the screen now (ChaosTheme.windowRoom); nil on a phone (its $mobile rules hold) or before the root exists
function ChaosTheme.screenRoom()
  local okm, mobile = pcall(function() return g_app and g_app.isMobile and g_app.isMobile() end)
  if okm and mobile == true then return nil end
  local root = g_ui and g_ui.getRootWidget and g_ui.getRootWidget()
  if not root then return nil end
  local function edge(id, bottom)
    local ok, w = pcall(function() return root:recursiveGetChildById(id) end)
    if not ok or not w or w:isDestroyed() or not w:isVisible() then return nil end
    local r = w:getRect()
    if not r or (r.height or 0) <= 0 then return nil end
    return bottom and (r.y + r.height) or r.y
  end
  return ChaosTheme.windowRoom(root:getHeight(), edge('chaosMenuBar', true), edge('chaosHotbar', false))
end

local CORNERS = { chaosOrnTL = { 'left', 'top' }, chaosOrnTR = { 'right', 'top' }, chaosOrnBL = { 'left', 'bottom' },
  chaosOrnBR = { 'right', 'bottom' } }

local function updateOrnaments(win)
  local crest = win:getChildById('chaosOrnCrest')
  if crest then
    crest:setVisible(win:getWidth() >= 170)
  end
  local small = win:getWidth() < 90 or win:getHeight() < 70
  local root = g_ui and g_ui.getRootWidget and g_ui.getRootWidget()
  local over = ChaosTheme.ornamentOverhang(win:getRect(), root and root:getRect(),
    tonumber(win.chaosOrnInset) or ORN_INSET)
  for id, sides in pairs(CORNERS) do
    local o = win:getChildById(id)
    if o then
      o:setVisible(not small)
      local h, v = sides[1], sides[2]
      if h == 'left' then o:setMarginLeft(-over.left - win:getPaddingLeft())
      else o:setMarginRight(-over.right - win:getPaddingRight()) end
      if v == 'top' then o:setMarginTop(-over.top - win:getPaddingTop())
      else o:setMarginBottom(-over.bottom - win:getPaddingBottom()) end
    end
  end
end

function ChaosTheme.decorateWindow(win)
  if not win or win:isDestroyed() or win.chaosDecorated then return end
  win.chaosDecorated = true
  local s, i = ORN_SIZE, -(tonumber(win.chaosOrnInset) or ORN_INSET)
  local crestUp = tonumber(win.chaosCrestUp) or CREST_UP
  addOrnament(win, 'chaosOrnTL', SKIN .. 'orn_corner_tl', s, s, AnchorLeft, AnchorTop, i, i)
  addOrnament(win, 'chaosOrnTR', SKIN .. 'orn_corner_tr', s, s, AnchorRight, AnchorTop, i, i)
  addOrnament(win, 'chaosOrnBL', SKIN .. 'orn_corner_bl', s, s, AnchorLeft, AnchorBottom, i, i)
  addOrnament(win, 'chaosOrnBR', SKIN .. 'orn_corner_br', s, s, AnchorRight, AnchorBottom, i, i)
  addOrnament(win, 'chaosOrnCrest', SKIN .. 'orn_crest', CREST_W, CREST_H, nil, AnchorTop, 0, -crestUp)
  connect(win, { onGeometryChange = updateOrnaments })
  updateOrnaments(win)
end

-- The Chaos bitmap fonts, made from SIL Open Font License fonts (client/fonts-src/, tools/make_ofl_fonts.sh; see
-- client/MANIFEST.md "OFL fonts"). They ship in data/fonts/chaos/. A role gives its font only when the client has it
-- loaded (a client assembled without them keeps its Verdana everywhere). They hold the glyphs 32..255 (cp1252: the
-- accented letters, the euro sign, dashes, curly quotes; the client draws text byte by byte), the display only space..~.
--   title     Cinzel Bold 15      every Chaos-skinned window title
--   splash    Cinzel Bold 20      the login "PRESS ANY KEY TO START" (upper case, ChaosLocaleCore.upper)
--   subtitle  Alegreya SC Bold 16 the Codex page title, the item on the crafting bench
--   heading   Alegreya SC Bold 14 Codex section headings, the NPC's name in the dialogue bubble
--   dialogue  IM Fell English 15  what NPCs say (game_npctalk)
--   body      Alegreya Sans Medium 13 (or 12): a trial body font for the Codex text, OFF unless the setting
--             'chaosBodyFont' names it (ChaosTheme.setBodyFont(true | 'chaos-body-12px' | false))
--   outline   Alegreya Sans Medium 11 with an antialiased 1 px dark border: text over the game picture
--   outlineSmall  the same font (the login scene's name plates; the 12 px size gave its atlas room to the splash)
--   display   Cinzel Bold 16 with the border and a shadow, glyphs space..~ only (ASCII captions: the login scene)
ChaosTheme.fonts = {
  title = { name = 'chaos-title-15px', titleDy = -3 }, -- titleDy: moves the title text (the font is taller)
  splash = { name = 'chaos-splash-20px' },
  subtitle = { name = 'chaos-subtitle-16px' },
  heading = { name = 'chaos-heading-14px' },
  dialogue = { name = 'chaos-dialogue-15px' },
  body = { name = 'chaos-body-13px', setting = 'chaosBodyFont', choices = { 'chaos-body-13px', 'chaos-body-12px' } },
  outline = { name = 'chaos-outline-11px' },
  outlineSmall = { name = 'chaos-outline-11px' },
  display = { name = 'chaos-display-16px' },
}

local function fontLoaded(name)
  return name and g_fonts and g_fonts.fontExists and g_fonts.fontExists(name) or false
end

-- the font name of a role, or `fallback` when that font is not loaded (or, for an optional role, not switched on)
function ChaosTheme.font(role, fallback)
  local f = ChaosTheme.fonts[role]
  if not f then return fallback end
  local name = f.name
  if f.setting then
    name = g_settings and g_settings.getString(f.setting) or ''
    local known = false
    for _, c in ipairs(f.choices or { f.name }) do
      if c == name then known = true end
    end
    if not known then return fallback end
  end
  if fontLoaded(name) then return name end
  return fallback
end

-- set the role's font on a widget when it exists (nothing changes otherwise)
function ChaosTheme.applyFont(widget, role)
  local name = widget and ChaosTheme.font(role)
  if name then widget:setFont(name) end
  return name ~= nil
end

-- Text cut to its widget (UI tour, Wardrobe Transmog: "Shields and Spellboo" ended at the rail's edge). elide: the text,
-- or the most of it that fits `room` px with "..." after it; measure(text) is the pixel width in the widget's font.
function ChaosTheme.elide(text, room, measure)
  text = tostring(text or '')
  room = tonumber(room) or 0
  if measure(text) <= room then return text end
  local dots = '...'
  if measure(dots) > room then return '' end
  for n = #text - 1, 1, -1 do
    local b = text:byte(n + 1)
    if not b or b < 0x80 or b >= 0xC0 then -- never cut inside a UTF-8 letter (pt-BR accents)
      local cut = text:sub(1, n):gsub('[%s,;:%-]+$', '')
      if cut ~= '' and measure(cut .. dots) <= room then return cut .. dots end
    end
  end
  return dots
end

-- fitText: the widget shows `text`, cut with "..." when it is wider than the widget's text room, and cut again when the
-- widget's width changes; the whole text goes to the tooltip of tipWidget (the widget itself by default; a phantom label
-- passes its row) while it is cut. The width comes from the widget's font (g_fonts), else from the widget's own
-- getTextSize. Returns the text shown.
function ChaosTheme.fitText(widget, text, tipWidget)
  if not widget then return nil end
  widget.chaosFitText = tostring(text or '')
  widget.chaosFitTip = tipWidget or widget
  local function apply(w)
    local full = w.chaosFitText or ''
    local room = w:getWidth()
    if w.getPaddingLeft then room = room - w:getPaddingLeft() - w:getPaddingRight() end
    local off = w.getTextOffset and w:getTextOffset()
    if type(off) == 'table' then room = room - (tonumber(off.x) or 0) end
    local measure
    local font = g_fonts and g_fonts.getFont and w.getFont and g_fonts.getFont(w:getFont()) or nil
    if font and font.calculateTextRectSize then
      measure = function(t) return font:calculateTextRectSize(t).width end
    elseif w.getTextSize then
      measure = function(t) w:setText(t) return w:getTextSize().width end
    end
    local shown = full
    if measure and room > 0 then shown = ChaosTheme.elide(full, room, measure) end
    w:setText(shown)
    local tip = w.chaosFitTip
    if tip and tip.setTooltip then tip:setTooltip(shown ~= full and full or '') end
    return shown
  end
  if not widget.chaosFitHooked then
    widget.chaosFitHooked = true
    local before = widget.onGeometryChange
    widget.onGeometryChange = function(self, old, new)
      if before then before(self, old, new) end
      if not old or not new or old.width ~= new.width then apply(self) end
    end
  end
  return apply(widget)
end

-- the trial body font: true (13 px), a font name of its choices, or false / nil (off, the default). Saved in
-- g_settings; the Codex uses it from the next page it shows.
function ChaosTheme.setBodyFont(choice)
  local f = ChaosTheme.fonts.body
  local name = ''
  if choice == true then
    name = f.name
  elseif type(choice) == 'string' then
    for _, c in ipairs(f.choices) do
      if c == choice then name = c end
    end
  end
  g_settings.set(f.setting, name)
  return name ~= '' and name or nil
end

local function onStyleApply(widget, styleName, styleNode)
  if not widget.chaosOrnate then
    -- the mini windows keep the title colour of their style (a gold of the classic palette): take the skin's
    if ChaosTheme.skin ~= SkinCore.DEFAULT and widget.getClassName and widget:getClassName() == 'UIMiniWindow' then
      widget:setColor(ChaosTheme.palette.miniTitle)
    end
    return
  end
  -- many window styles of the base modules move the title for the old 17 px title bar and paint it grey:
  -- keep it centred on the skin's title plate, in gold
  local ty = tonumber(widget.chaosTitleY)
  local titleFont = ChaosTheme.font('title')
  if titleFont then
    widget:setFont(titleFont)
    if ty then ty = ty + (ChaosTheme.fonts.title.titleDy or 0) end
  end
  if ty then
    local off = widget:getTextOffset()
    if off.y ~= ty then
      widget:setTextOffset({ x = off.x, y = ty })
    end
    widget:setColor(ChaosTheme.palette.title)
  end
  if not widget.chaosDecorated and not widget.chaosDecorPending then
    widget.chaosDecorPending = true
    addEvent(function()
      if not widget:isDestroyed() and widget.chaosOrnate then
        ChaosTheme.decorateWindow(widget)
      end
    end)
  end
end

local function decorateExisting(widget)
  for _, child in ipairs(widget:getChildren()) do
    if child.chaosOrnate then
      ChaosTheme.decorateWindow(child)
    end
    decorateExisting(child)
  end
end

-- ---------------------------------------------------------------- tooltips
-- corelib paints the tooltip label light grey with dark text after every display call; repaint it as a
-- dark gold-rimmed plate. Coloured (table) tooltips keep their own colours.
local tooltipWrapped = {}
local tooltipSetOrig = nil -- UIWidget.setTooltip before the wrap (V38)

local function skinTooltip()
  local label = rootWidget and rootWidget:getChildById('toolTip')
  if not label then return end
  label:setBackgroundColor('#00000000')
  label:setBorderWidth(0)
  label:setImageSource(SKIN .. 'tooltip')
  label:setImageBorder(4)
  label:setColor(ChaosTheme.palette.tooltipText)
  label:resize(label:getWidth() + 8, label:getHeight() + 4)
  label:setTextOffset({ x = 7, y = 4 })
end

local function wrapTooltip()
  if not g_tooltip then return end
  for _, name in ipairs({ 'display', 'displayText', 'parseColoreDisplay' }) do
    local orig = g_tooltip[name]
    if type(orig) == 'function' and not tooltipWrapped[name] then
      tooltipWrapped[name] = orig
      g_tooltip[name] = function(arg, ...)
        -- a plain text tooltip: long lines broken (ChaosAltHelp.tooltipText, V38); a coloured (table) one as it is.
        -- displayText gets the text, display gets the hovered widget: its widget.tooltip is wrapped in place (the
        -- corelib sets the label from widget.tooltip again while the tooltip shows, so a text wrapped for one call
        -- only came back as one long line, V38). Wrapping twice gives the same text.
        local wrap = ChaosAltHelp and ChaosAltHelp.tooltipText
        local r
        if wrap and type(arg) == 'string' then
          r = orig(wrap(arg), ...)
        else
          if wrap and name == 'display' and arg ~= nil and type(arg) ~= 'string' and type(arg.tooltip) == 'string' then
            local short = wrap(arg.tooltip)
            if short ~= arg.tooltip then arg.tooltip = short end
          end
          r = orig(arg, ...)
        end
        skinTooltip()
        return r
      end
    end
  end
  -- the corelib puts widget:getTooltip() on the label again every 100 ms (checkTooltip) and a module may set its text
  -- again while it shows (the Auto rotation list every 2 s): the text is wrapped where it is set as well
  if UIWidget and type(UIWidget.setTooltip) == 'function' and not tooltipSetOrig then
    tooltipSetOrig = UIWidget.setTooltip
    UIWidget.setTooltip = function(self, text, ...)
      local wrap = ChaosAltHelp and ChaosAltHelp.tooltipText
      if wrap and type(text) == 'string' then text = wrap(text) end
      return tooltipSetOrig(self, text, ...)
    end
  end
end

local function unwrapTooltip()
  if not g_tooltip then return end
  for name, orig in pairs(tooltipWrapped) do
    g_tooltip[name] = orig
  end
  tooltipWrapped = {}
  if tooltipSetOrig and UIWidget then
    UIWidget.setTooltip = tooltipSetOrig
    tooltipSetOrig = nil
  end
end

-- ---------------------------------------------------------------- popup menus
-- Hidden entries leave no empty separator lines. game_interface's item menu adds a separator for every menu hook
-- category (Report Player, Talk, Inspect Player, Transmog, Pouch settings, Where to find) before it checks the
-- category's conditions, so an item showed three empty lines in a row (live test winpkg-35). A separator is not added
-- at the top of a menu or right after another one, and trailing ones are removed when the menu is shown.
local popupWrapped = {}

local function lastChild(menu)
  local n = menu:getChildCount()
  return n > 0 and menu:getChildByIndex(n) or nil
end

local function isSeparator(w)
  return w ~= nil and w.chaosMenuSeparator == true
end

local function wrapPopupMenu()
  if not UIPopupMenu or popupWrapped.addSeparator then return end
  local addSeparator, display = UIPopupMenu.addSeparator, UIPopupMenu.display
  popupWrapped.addSeparator, popupWrapped.display = addSeparator, display
  UIPopupMenu.addSeparator = function(self, ...)
    local last = lastChild(self)
    if not last or isSeparator(last) then return end
    local r = addSeparator(self, ...)
    local sep = lastChild(self)
    if sep and sep ~= last then sep.chaosMenuSeparator = true end
    return r
  end
  UIPopupMenu.display = function(self, ...)
    local last = lastChild(self)
    while isSeparator(last) do
      -- the inverse of addSeparator's height step
      self:setHeight(self:getHeight() - (last:getHeight() + 4))
      last:destroy()
      last = lastChild(self)
    end
    return display(self, ...)
  end
end

local function unwrapPopupMenu()
  if not UIPopupMenu then return end
  for name, orig in pairs(popupWrapped) do
    UIPopupMenu[name] = orig
  end
  popupWrapped = {}
end
ChaosTheme.wrapPopupMenu, ChaosTheme.unwrapPopupMenu = wrapPopupMenu, unwrapPopupMenu -- chaos_theme_test.lua


-- ---------------------------------------------------------------- the choice of the skin (Options > Interface)
-- The choice is saved in g_settings 'chaos-skin' and applies at the next start (see skin_core.lua for why).
function ChaosTheme.selectedSkin()
  local v = g_settings and g_settings.getString and g_settings.getString(SkinCore.SETTING) or nil
  return SkinCore.normalize(v)
end

-- the window's text for a skin (tr() keys of pt_br.lua)
function ChaosTheme.skinName(id)
  id = SkinCore.normalize(id or ChaosTheme.selectedSkin())
  if id == 'forge' then return tr('Forge and Embers') end
  if id == 'abyss' then return tr('Abyssal Arcane') end
  return tr('Classic')
end

-- true when the saved choice is not the one on screen (the client has to restart)
function ChaosTheme.skinPending()
  return ChaosTheme.selectedSkin() ~= ChaosTheme.skin
end

function ChaosTheme.setSkin(id, quiet)
  id = SkinCore.normalize(id)
  local changed = id ~= ChaosTheme.selectedSkin()
  pcall(g_settings.set, SkinCore.SETTING, id)
  if changed and not quiet and displayInfoBox then
    displayInfoBox(tr('Interface skin'), tr('Interface skin: %s. It applies the next time the client starts.', ChaosTheme.skinName(id)))
  end
  return id
end

-- a menu with the skins under `widget` (Options > Interface); the widget shows the choice
function ChaosTheme.showSkinMenu(widget)
  local menu = g_ui.createWidget('PopupMenu')
  if menu.setGameMenu then menu:setGameMenu(g_game and g_game.isOnline and g_game.isOnline() or false) end
  local current = ChaosTheme.selectedSkin()
  for _, id in ipairs(SkinCore.SKINS) do
    local mark = id == current and '> ' or '   '
    menu:addOption(mark .. ChaosTheme.skinName(id), function()
      ChaosTheme.setSkin(id)
      if widget and not widget:isDestroyed() then widget:setText(ChaosTheme.skinName(id)) end
    end)
  end
  local pos = widget and widget.getPosition and widget:getPosition() or g_window.getMousePosition()
  if widget and widget.getHeight then pos = { x = pos.x, y = pos.y + widget:getHeight() } end
  menu:display(pos)
  return menu
end

-- the Options > Interface skin button (base patch 0159) hides itself when client_settings builds it before this module
-- loads; show it here with the saved choice
function ChaosTheme.fixSkinButton(root)
  local button = root and root.recursiveGetChildById and root:recursiveGetChildById('chaosSkinButton')
  if not button then return false end
  button:setText(ChaosTheme.skinName())
  button:show()
  return true
end

function init()
  applyBootPalette()
  wrapTooltip()
  wrapPopupMenu()
  g_ui.importStyle('styles')
  g_ui.importStyle('compat')
  g_ui.importStyle('chaos_kit') -- activity rewards extend the kit's slots
  g_ui.importStyle('dragon_crest')
  g_ui.importStyle('activity_stage')
  installWidgetHelpers()
  connect(UIWidget, { onStyleApply = onStyleApply })
  decorateExisting(rootWidget)
  ChaosTheme.fixSkinButton(rootWidget)
end

function terminate()
  disconnect(UIWidget, { onStyleApply = onStyleApply })
  unwrapTooltip()
  unwrapPopupMenu()
  if ChaosAltHelp then ChaosAltHelp.stop() end -- althelp.lua: the shared Alt poll
  _G.ChaosTheme = nil
  ChaosTheme = nil
end

-- Convenience: apply the chaos look to an existing widget tree at runtime.
-- Only changes image/colour properties; never touches layout.
function ChaosTheme.skinWindow(window)
  if not window then return end
  window:setImageSource(ChaosTheme.imagePath .. 'window')
  window:setImageBorder(18)
  window:setImageBorderTop(34)
  window:setColor(ChaosTheme.palette.gold)
end
