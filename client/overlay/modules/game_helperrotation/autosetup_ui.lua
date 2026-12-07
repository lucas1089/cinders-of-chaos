-- The helper's "Auto setup" button, beside Helper Status at the bottom of the helper window (the choice is
-- autosetup.lua; client/MANIFEST.md "Helper Auto setup"). One click: healing (class heals, the best potions), tools
-- (eat food, haste kept up), the shooter (the class rotation, as Auto rotation, and the targeting: every monster, Auto
-- Target and the shooter on, chase and Follow Friend off, paused in protection zones), the timers (the class's fight buffs,
-- staggered so their first casts do not collide) and the Support spells tab (game_helpersupport: shields, summons, a
-- vigil), for the character's class and level, only with spells it can cast and potions it may drink. Where the player has set
-- something of their own, one question for the whole setup: Replace / Add / Cancel. Undo (in the result box and on
-- the button's right-click) puts every tab back as it was. The helper itself is not changed: its tables and
-- functions are used (modules.game_helper: _Helper.getHelperConfig, getShooterProfile, Timer, saveSettings,
-- onLoadHelperData, timerPanel).
ChaosAutoSetupUI = ChaosAutoSetupUI or {}
local W = ChaosAutoSetupUI
local A, S, U = ChaosAutoRotation, ChaosAutoSetup, ChaosAutoRotationUI

W.BUTTON_ID = 'chaosAutoSetupButton'
W.undo = nil
local SETTINGS_NODE = 'chaos_helper_autosetup' -- [character] = { timerWords = { words, ... } } (rules it wrote)
local box = nil

local function support() return ChaosHelperSupportUI end

local function helper()
  local m = modules.game_helper
  return m and m._Helper, m
end

local function closeBox()
  if box then box:destroy() box = nil end
end

local function charName()
  local p = g_game.getLocalPlayer()
  return p and p:getName()
end

-- the timer rules Auto setup wrote are remembered by their words (the helper's save keeps only its own fields)
local function ownWords()
  local node = g_settings.getNode(SETTINGS_NODE)
  local e = type(node) == 'table' and charName() and node[charName()] or nil
  local set = {}
  -- config.otml can be edited by hand: strings only, a capped list (ChaosHelperConfig.autosetupWords)
  for _, w in ipairs(ChaosHelperConfig.autosetupWords(e)) do set[w:lower()] = true end
  return set
end

local function rememberWords(rules)
  local name = charName()
  if not name then return end
  local node = g_settings.getNode(SETTINGS_NODE)
  if type(node) ~= 'table' then node = {} end
  local words = {}
  for _, r in ipairs(rules) do if r.chaosAutoSetup then words[#words + 1] = r.value end end
  node[name] = { timerWords = words }
  g_settings.setNode(SETTINGS_NODE, node)
  if g_settings.save then g_settings.save() end
end

local function timerRules(H)
  local mine = ownWords()
  local out = {}
  for _, r in ipairs(H.Timer and H.Timer.getRules() or {}) do
    local c = {}
    for k, v in pairs(r) do c[k] = v end
    if c.type == 'words' and mine[tostring(c.value):lower()] then c.chaosAutoSetup = true end
    out[#out + 1] = c
  end
  return out
end

local function copySlots(slots)
  local out = {}
  for i, s in ipairs(slots or {}) do
    out[i] = {}
    for k, v in pairs(s) do out[i][k] = v end
  end
  return out
end

local function writeSlots(target, slots)
  for i, s in ipairs(slots) do
    if target[i] then
      target[i].id = s.id
      target[i].percent = s.percent
    end
  end
end

local function setTimers(H, rules)
  if not H.Timer then return end
  H.Timer.clearRules()
  for _, r in ipairs(rules) do
    local _, rule = H.Timer.addRule(r)
    if rule then
      rule.enabled = r.enabled ~= false
      rule.chaosAutoSetup = r.chaosAutoSetup
    end
  end
end

-- redraw the helper's tabs from its config (the loader also reloads the timers from helperConfig.timerConfig)
local function refresh(H, M, cfg)
  if H.Timer and H.Timer.saveConfig then cfg.timerConfig = H.Timer.saveConfig() end
  if M.onLoadHelperData then
    H._suppressMessages = true
    pcall(M.onLoadHelperData)
    H._suppressMessages = false
  end
  local tp = M.timerPanel
  if tp then
    if tp.rebuildRulesList then pcall(tp.rebuildRulesList) end
    if tp.syncEnableTimer then pcall(tp.syncEnableTimer) end
  end
  U.refreshShooter()
  U.save()
end

-- the Combat tab after its targeting changed (Auto setup or Undo): the loader in refresh redraws the Auto Target and
-- shooter boxes from the config
local function syncTargeting(H, M, cfg)
  U.save()
end

-- the first casts of the rules Auto setup wrote go out STAGGER ms apart (the first at once): the support spells share
-- one group cooldown on the server and a timer rule does not wait for an answer, so rules that fell due together would
-- lose all but one cast for a whole cooldown. The loader drops lastExecuted, so this runs after the refresh.
local function stagger(H, rules)
  if not (H.Timer and H.Timer.getRules and H.Timer.cooldownToMs and g_clock) then return end
  local now = g_clock.millis()
  local step = ChaosHelperSupport and ChaosHelperSupport.TIMER_STAGGER_MS or 2500
  local n = 0
  for _, planned in ipairs(rules) do
    if planned.chaosAutoSetup then
      for _, live in ipairs(H.Timer.getRules()) do
        if live.type == 'words' and tostring(live.value):lower() == tostring(planned.value):lower() then
          if n > 0 then live.lastExecuted = now - H.Timer.cooldownToMs(live.cooldown, live.unit) + n * step end
          n = n + 1
          break
        end
      end
    end
  end
end

local function snapshot(H, cfg, profile)
  local sup = support()
  return {
    support = sup and sup.slots(), supportOn = sup and sup.enabled(),
    spells = copySlots(cfg.spells), potions = copySlots(cfg.potions), haste = copySlots(cfg.haste),
    autoEatFood = cfg.autoEatFood, rules = profile and A.copyRules(profile.rules), marker = profile and profile[A.MARKER],
    profile = profile, timers = timerRules(H), timerOn = H.Timer and H.Timer.isEnabled and H.Timer.isEnabled(),
    targeting = S.targetingOf(cfg),
  }
end

function W.undoSetup()
  local u = W.undo
  local H, M = helper()
  local cfg = H and H.getHelperConfig and H.getHelperConfig()
  if not u or not cfg then return false end
  writeSlots(cfg.spells, u.spells)
  writeSlots(cfg.potions, u.potions)
  for i, h in ipairs(u.haste) do if cfg.haste[i] then cfg.haste[i].id, cfg.haste[i].enabled = h.id, h.enabled end end
  cfg.autoEatFood = u.autoEatFood
  if u.profile then
    u.profile.rules = u.rules
    u.profile[A.MARKER] = u.marker
  end
  setTimers(H, u.timers)
  rememberWords(u.timers)
  if u.support and support() then support().setSlots(u.support, u.supportOn) end
  if H.Timer and H.Timer.isEnabled and H.Timer.isEnabled() ~= u.timerOn then H.Timer.toggle() end
  S.applyTargeting(cfg, u.targeting)
  W.undo = nil
  refresh(H, M, cfg)
  syncTargeting(H, M, cfg)
  return true
end

local function apply(ctx, mode)
  local H, M, cfg, plan, profile = ctx.H, ctx.M, ctx.cfg, ctx.plan, ctx.profile
  W.undo = snapshot(H, cfg, profile)
  -- healing
  writeSlots(cfg.spells, S.mergeSlots(cfg.spells, plan.healing.spells, mode, #cfg.spells))
  writeSlots(cfg.potions, S.mergeSlots(cfg.potions, plan.healing.potions, mode, #cfg.potions))
  -- tools
  cfg.autoEatFood = true
  if cfg.haste and cfg.haste[1] then
    cfg.haste[1].id = S.mergeHaste(cfg.haste[1].id, plan.tools.haste, mode)
    if (tonumber(cfg.haste[1].id) or 0) ~= 0 then cfg.haste[1].enabled = true end
  end
  -- shooter
  if profile and plan.rotation then
    U.applyRotation(profile, plan.rotation, (mode == 'add' and A.isCustom(profile.rules, profile[A.MARKER])) and 'add'
      or 'replace')
  end
  -- the shooter's targeting (Auto Target, Magic Shooter, every monster)
  S.applyTargeting(cfg, plan.targeting)
  -- timers
  local rules = S.mergeTimers(timerRules(H), plan.timers, mode)
  setTimers(H, rules)
  rememberWords(rules)
  if #rules > 0 and H.Timer and H.Timer.isEnabled and not H.Timer.isEnabled() then H.Timer.toggle() end
  refresh(H, M, cfg)
  syncTargeting(H, M, cfg)
  stagger(H, rules)
  -- support spells
  local sup = support()
  if sup then
    sup.setSlots(ChaosHelperSupport.mergeSlots(sup.slots(), plan.support, mode), true)
  end

  local lines = { tr('Auto setup done for %s, level %d.'):format(ctx.className, ctx.level) }
  lines[#lines + 1] = tr('Healing: %d spells, %d potions.'):format(#plan.healing.spells, #plan.healing.potions)
  lines[#lines + 1] = plan.tools.haste and tr('Tools: eat food, haste %s.'):format(U.nameOf(plan.tools.haste))
    or tr('Tools: eat food.')
  lines[#lines + 1] = plan.rotation and tr('Shooter: %d attack spells.'):format(#plan.rotation.ids)
    or tr('Shooter: no attack spell at this level yet.')
  if plan.rotation and A.variantLine(plan.rotation) then lines[#lines + 1] = A.variantLine(plan.rotation) end
  lines[#lines + 1] = tr('Targeting: every monster, Auto Target and Magic Shooter on.')
  lines[#lines + 1] = tr('Timers: %d buffs.'):format(#plan.timers)
  if support() then lines[#lines + 1] = tr('Support spells: %d.'):format(#plan.support) end
  -- O761: the main quest's first step (set up the Helper) is done: game_goals tells the server (mqHelper, opcode 178)
  local goals = modules.game_goals
  if goals and type(goals.helperSetUp) == 'function' then pcall(goals.helperSetUp) end
  closeBox()
  local ok = function() closeBox() end
  local undo = function() closeBox() W.undoSetup() end
  box = displayGeneralBox(tr('Auto setup'), table.concat(lines, '\n'), { { text = tr('Ok'), callback = ok },
    { text = tr('Undo'), callback = undo }, anchor = AnchorHorizontalCenter }, ok, ok)
end

local TAB_NAMES = { healing = 'Healing', tools = 'Tools', shooter = 'Shooter', timers = 'Timers', support = 'Support spells' }

function W.run(waited)
  -- the Everfull the character carries is known from the server's `held` message: when it has not come yet, ask and run again
  local EH = ChaosEverfullHeld
  if not waited and EH and EH.received and not EH.received() and EH.ask and g_game.isOnline() and scheduleEvent then
    EH.ask()
    scheduleEvent(function() W.run(true) end, 600)
    return true
  end
  local H, M = helper()
  local player = g_game.getLocalPlayer()
  local cfg = H and H.getHelperConfig and H.getHelperConfig()
  if not (H and M and player and cfg and cfg.spells and cfg.potions) then return false end
  local voc, level = player:getVocation(), player:getLevel()
  if not S.lineOf(voc) then
    displayInfoBox(tr('Auto setup'), tr('Auto setup has no recommendations for this class.'))
    return false
  end
  local canCast = U.canCastFor(player)
  local has = function(id)
    local ok, n = pcall(player.getInventoryCount, player, id, 0)
    return ok and (tonumber(n) or 0) > 0
  end
  local plan = S.plan({ vocId = voc, level = level, canCast = canCast, has = has, held = ChaosEverfullHeld and ChaosEverfullHeld.get() or nil,
    heals = A.heals(voc, level, canCast), rotation = (A.select(voc, level, canCast, { topUp = true, variant = U.getVariant() })),
    support = support() and support().plan() })
  local profile = H.getShooterProfile and H.getShooterProfile()
  local c = A.classOf(voc)
  local ctx = { H = H, M = M, cfg = cfg, plan = plan, profile = profile, level = level,
    className = c and c.name or tostring(voc) }
  local cur = { spells = cfg.spells, potions = cfg.potions, haste = cfg.haste and cfg.haste[1] and cfg.haste[1].id,
    rotationCustom = profile and A.isCustom(profile.rules, profile[A.MARKER]), timers = timerRules(H),
    support = support() and support().slots() or {} }
  local tabs = S.ownTabs(cur, plan)
  if #tabs == 0 then
    apply(ctx, 'replace')
    return true
  end
  local names = {}
  for _, t in ipairs(tabs) do names[#names + 1] = tr(TAB_NAMES[t]) end
  closeBox()
  local add = function() closeBox() apply(ctx, 'add') end
  local replace = function() closeBox() apply(ctx, 'replace') end
  local cancel = function() closeBox() end
  box = displayGeneralBox(tr('Auto setup'),
    tr('You have your own settings in: %s.\nAdd the recommended ones to yours, or replace yours?\n(Undo puts everything back.)')
      :format(table.concat(names, ', ')),
    { { text = tr('Add'), callback = add }, { text = tr('Replace'), callback = replace },
      { text = tr('Cancel'), callback = cancel }, anchor = AnchorHorizontalCenter }, add, cancel)
  return true
end

-- The rotation variant choice (O446): a small drop-down left of the button and one line with the price, in the same top row
-- (no window growth). The choice is kept per character (ChaosAutoRotationUI.getVariant) and read by the next Auto setup or Auto
-- rotation click; a level or class with no variant uses the default (ChaosAutoRotation.select).
W.VARIANT_ID = 'chaosAutoVariant'
W.HINT_ID = 'chaosAutoVariantHint'

local function variantWidgets()
  local root = g_ui.getRootWidget()
  return root and root:recursiveGetChildById(W.VARIANT_ID), root and root:recursiveGetChildById(W.HINT_ID)
end

-- redraws the choice for the character's class and level: the options (default and what the class has), the selection, the
-- price line and the tip. Cheap: the poll calls it every 2 s.
function W.refreshVariant()
  local combo, hint = variantWidgets()
  local player = g_game.getLocalPlayer()
  if not (combo and hint and player) then return end
  local voc, level = player:getVocation(), player:getLevel()
  local names = A.variantNames(voc)
  local chosen = U.getVariant()
  local listed = chosen == A.VARIANT_DEFAULT
  for _, n in ipairs(names) do listed = listed or n == chosen end
  if not listed then -- the class changed: a choice it does not have goes back to the default
    chosen = A.VARIANT_DEFAULT
    U.setVariant(chosen)
  end
  local sig = tostring(voc) .. ':' .. table.concat(names, ',')
  if combo.chaosSig ~= sig then
    combo.chaosSig = sig
    combo.chaosBusy = true
    if combo.clearOptions then combo:clearOptions() end
    combo:addOption(A.variantTitle(A.VARIANT_DEFAULT), A.VARIANT_DEFAULT, true)
    for _, n in ipairs(names) do combo:addOption(A.variantTitle(n), n, true) end
    combo.chaosBusy = false
  end
  combo.chaosBusy = true
  combo:setCurrentOptionByData(chosen, true)
  combo.chaosBusy = false
  local show = #names > 0
  combo:setVisible(show)
  hint:setVisible(show)
  hint:setText(A.variantHint(chosen, A.variantFor(voc, level, chosen)))
  local tip = A.variantTip(chosen)
  combo:setTooltip(tip)
  hint:setTooltip(tip)
end

local function addVariantChoice(parent, button)
  if variantWidgets() then return end
  local combo = g_ui.createWidget('ChaosKitComboBox', parent)
  combo:setId(W.VARIANT_ID)
  combo:setWidth(110)
  combo:setHeight(24)
  combo:addAnchor(AnchorVerticalCenter, 'parent', AnchorVerticalCenter)
  combo:addAnchor(AnchorRight, button:getId(), AnchorLeft)
  combo:setMarginRight(6)
  combo.onOptionChange = function(self, text, data)
    if self.chaosBusy then return end
    U.setVariant(data)
    W.refreshVariant()
  end
  local hint = g_ui.createWidget('ChaosHelperHint', parent)
  hint:setId(W.HINT_ID)
  hint:setTextAlign(AlignRight)
  hint:addAnchor(AnchorVerticalCenter, 'parent', AnchorVerticalCenter)
  hint:addAnchor(AnchorRight, W.VARIANT_ID, AnchorLeft)
  hint:addAnchor(AnchorLeft, 'parent', AnchorLeft)
  hint:setMarginRight(8)
  W.refreshVariant()
end

-- the button, in the helper window's top row (autoSetupHost)
function W.addButton()
  local root = g_ui.getRootWidget()
  local win = root and root:recursiveGetChildById('helperWindow')
  local parent = win and win:recursiveGetChildById('autoSetupHost')
  if not parent then return false end
  local have = parent:getChildById(W.BUTTON_ID)
  if have then
    addVariantChoice(parent, have)
    W.refreshVariant()
    return true
  end
  local b = g_ui.createWidget('ChaosKitButton', parent)
  b:setId(W.BUTTON_ID)
  b:setText(tr('Auto setup'))
  b:setTooltip(tr('Set up healing, tools, shooter, timers and support spells for your class and level in one click\n' ..
    '(only spells you can cast and potions you may drink). Right-click: undo the last Auto setup.'))
  b:setHeight(24)
  b:setTextHorizontalAutoResize(true)
  b:addAnchor(AnchorVerticalCenter, 'parent', AnchorVerticalCenter)
  b:addAnchor(AnchorRight, 'parent', AnchorRight)
  b.onClick = function() W.run() end
  b.onMouseRelease = function(self, pos, button)
    if button == MouseRightButton then
      if not W.undoSetup() then displayInfoBox(tr('Auto setup'), tr('Nothing to undo.')) end
      return true
    end
  end
  addVariantChoice(parent, b)
  return true
end

function W.terminate()
  closeBox()
  local root = g_ui.getRootWidget()
  for _, id in ipairs({ W.HINT_ID, W.VARIANT_ID, W.BUTTON_ID }) do
    local b = root and root:recursiveGetChildById(id)
    if b then b:destroy() end
  end
end
