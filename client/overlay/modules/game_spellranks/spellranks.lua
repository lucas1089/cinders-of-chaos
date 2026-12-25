-- Spell ranks and Forms in the Spellbook (O686 phase 5). Server: spell_ranks.lua / spell_forms.lua, extended opcode 168; the
-- rules and the message shapes are ranklogic.lua (tested), the Forms are forms_data.lua (generated, phase 4).
-- Behind the server's switch (spell_ranks_config.lua `enabled`): while the server sends no state, or state.on is false, every
-- function here answers "nothing" and the Spellbook shows nothing new (no bars, no Upgrades button, no hub badge).
--
-- What the Spellbook (game_spellbook) uses:
--   isOn()                      the switch
--   rowInfo(spellId)            {rank, percent, tip} for the thin bar and the rank number of a row, nil when off / no rank
--   canShowTab(spell)           the Upgrades button shows for this spell
--   fill(panel, spell)          draws the Upgrades tab into the SpellUpgrades widget of the details panel
--   ask(force)                  asks the server for the state (on opening the Spellbook), at most every few seconds
-- The hub menu's Spellbook card shows getPickableCount() (client_chaos_topbar CARD_POINTS): the spells with a Form to pick.
-- Awakening (phase 7): the Upgrades tab has a second view of the spell, switched by a button next to the rank: the Seals, the three slots with
-- their costs, the awakened name with the sentences of its signature effect, and the Awaken button with its confirm box (awakelogic.lua,
-- awakened_data.lua; server spell_awakening.lua). awakenedName(spellId) is what the Spellbook shows as the spell's name while it is awakened.
-- Combos (phase 6): the server's `combo {id, n, x, y, z}` becomes a short label over the target (the engine's static text, in the
-- colour of the combo) and one of two chimes (sounds/combo_a.ogg for an element reaction, combo_b.ogg for a signature combo, from
-- tools/gen_combo_sounds.py). The rules and the throttle are combologic.lua (tested). A rank-up arrives as a `rank` message, so the
-- timer below only asks again now and then, as a fallback.

-- a ChaosKit token (client_chaos_theme kit_tokens.lua), the hex when the theme is not loaded (UI revamp batch 2)
local function kit(name, hex) local K = rawget(_G, 'ChaosKit'); return (K and K.color and K.color(name, hex)) or hex end
local L = ChaosRankLogic
local CL = ChaosComboLogic
local AL = ChaosAwakeLogic
local OPCODE = L.OPCODE

local ASK_GAP = 5          -- seconds between two asks from the client (the server allows one per 2 s)
local POLL_SECONDS = 300   -- while the switch is on: a fallback only, the server pushes a `rank` message at every rank-up (phase 6)
local START_DELAY = 6000   -- ms after login before the first ask

local awake                -- AL.cleanState of the last `awakened` (the Seals and the slots), nil before it
local view = 'forms'      -- the Upgrades tab shows the Forms or the Awakening of the spell
local onAwakenClick       -- a click on the Awaken button (below)
local state                -- L.cleanState of the last `state`, nil before it (or the switch is off)
local picks = {}           -- spell id -> {f1, f2}
local lastPick             -- {spell, tier, at}: the last pick of this session (its free change window)
local panel                -- the SpellUpgrades widget filled last
local shownSpell           -- its spell
local shownId
local message              -- {text, good, id} of the last pick answer, shown under the spell it was for
local askedAt = -100
local pollEvent, startEvent
local lastBadge = -1
local onPickClick      -- a click on a Form button (below)
local comboGate = CL.newGate()
local soundWarned = false

local GOLD, DIM, GOOD, BAD = kit('accent', '#ec8233'), kit('text.muted', '#9b8c77'), kit('success', '#5fb35a'), kit('danger.text', '#f07a66')
local CELL_ON, CELL_OFF = kit('accent', '#ec8233'), kit('surface.inset', '#0c0a08')

-- ---------------------------------------------------------------- small helpers
local function now() return os.time() end

local function clock() return g_clock and g_clock.seconds and g_clock.seconds() or 0 end

-- 1234567 as the language writes it (ChaosLocale: 1.234.567 in pt-BR)
local function gold(n)
  n = math.floor(tonumber(n) or 0)
  local c = rawget(_G, 'ChaosLocale')
  if c and c.int then return c.int(n) end
  return tostring(n)
end

-- a decimal as the language writes it: 0.9 -> "0,9" in pt-BR
local function decimal(v, fmt)
  local text = string.format(fmt or '%.4g', v)
  local c = rawget(_G, 'ChaosLocale')
  if c and c.localize then return c.localize(text) end
  return text
end

local function send(action, data)
  local protocol = g_game.getProtocolGame()
  if not protocol then return false end
  protocol:sendExtendedOpcode(OPCODE, json.encode({ action = action, data = data }))
  return true
end

local function playerLevel()
  local p = g_game.getLocalPlayer and g_game.getLocalPlayer()
  return p and p.getLevel and p:getLevel() or 0
end

local function rules()
  return L.pickRules(ChaosFormsData)
end

-- ---------------------------------------------------------------- what the Spellbook and the hub ask
function isOn()
  return L.isOn(state)
end

-- O752: the level of a spell from the Spellbook's list (nil when the list has not come yet: then no level gate is counted)
local function learnOf(id)
  local book = modules and modules.game_spellbook
  if book and book.spellLevel then
    local ok, v = pcall(book.spellLevel, id)
    if ok then return v end
  end
  return nil
end

function getPickableCount()
  return L.pickableCount(state, picks, ChaosFormsData, playerLevel(), learnOf)
end

-- O752: the next spell path milestone of the character's class: short, long text (nil when none is known)
function nextMilestone()
  if not L.isOn(state) then return nil end
  return L.milestoneText(state.ms, playerLevel(), tr)
end

function canShowTab(spell)
  local id = spell and tonumber(spell.id)
  return id ~= nil and L.isOn(state) and L.isRankable(state, ChaosFormsData, id)
end

-- the row of the Spellbook: {rank, percent, tip}
function rowInfo(spellId)
  local e = L.rankEntry(state, spellId)
  if not e or e.rank <= 0 and e.into <= 0 then return nil end
  local tip
  if e.rank >= L.MAX_RANK then
    tip = tr('Rank %d of %d (top rank)', e.rank, L.MAX_RANK)
  else
    tip = tr('Rank %d of %d: %s of %s SP to the next rank', e.rank, L.MAX_RANK, decimal(e.into, '%.2f'), decimal(e.cost, '%.2f'))
  end
  return { rank = e.rank, percent = L.rowPercent(e), tip = tip }
end

-- is the game's language pt-BR (the awakened names are in the data in both languages)
local function isPt()
  local c = rawget(_G, 'ChaosLocale')
  return c ~= nil and c.lang == 'pt-BR'
end

-- the name the Spellbook shows for a spell while it is awakened (nil when it is not, or while the switch is off)
function awakenedName(spellId)
  if not L.isOn(state) then return nil end
  return AL.shownName(ChaosAwakenedData, awake, spellId, isPt())
end

local function refreshBadge()
  local n = getPickableCount()
  if n == lastBadge then return end
  lastBadge = n
  local top = modules and modules.client_chaos_topbar
  if top and top.ChaosTopBar and top.ChaosTopBar.refresh then pcall(top.ChaosTopBar.refresh) end
end

-- ---------------------------------------------------------------- combos (phase 6)
-- the label over the target: the engine's static text (a script cannot make an animated text: the engine binds no AnimatedText.create),
-- taken off the map after CL.LABEL_MS. The text goes in as a message: the engine joins a second text on a tile by the first message of
-- each, and one made with setText has none. false when the client has no such text (the label is skipped, the chime still plays)
local labels = {}   -- 'x,y,z' -> the label shown there
local function drawLabel(c, text)
  if not (StaticText and StaticText.create and g_map and g_map.addThing) then return false end
  local ok, err = pcall(function()
    local key = c.pos.x .. ',' .. c.pos.y .. ',' .. c.pos.z
    local t = StaticText.create()
    t:addColoredMessage('', MessageModes and MessageModes.MonsterSay or 44, { text, CL.hex(c.color) })
    if labels[key] then g_map.removeThing(labels[key]) end
    labels[key] = t
    g_map.addThing(t, c.pos, -1)
    scheduleEvent(function()
      if labels[key] ~= t then return end
      labels[key] = nil
      pcall(g_map.removeThing, t)
    end, CL.LABEL_MS)
  end)
  if not ok and g_logger then g_logger.warning('[spellranks] combo label: ' .. tostring(err)) end
  return ok
end

-- one of the two chimes on the Effect channel (as the loot filter plays its rule sounds; needs base patch 0032, else silence)
local function playCombo(file)
  if not g_sounds then
    if not soundWarned and g_logger then
      soundWarned = true
      g_logger.warning('[spellranks] this client has no sound support (g_sounds): combo chimes are not played')
    end
    return false
  end
  if g_resources and g_resources.fileExists then
    local ok, there = pcall(g_resources.fileExists, file)
    if ok and not there then return false end
  end
  -- O1036: through game_chaossound (the game volume and the spells switch of its Sound page; two chimes sound together);
  -- without it g_sounds.play at the Effect channel's gain (never the channel's play: it cuts the sound before)
  local snd = modules and modules.game_chaossound
  if snd and type(snd.playOther) == 'function' then
    local ok, played = pcall(snd.playOther, file, 1.0, { group = 'spells', volume = true, ms = 1500, key = 'combo' })
    return ok and played == true
  end
  local gain = 1.0
  local channel = g_sounds.getChannel and SoundChannels and g_sounds.getChannel(SoundChannels.Effect)
  if channel and channel.getGain then
    local okg, cg = pcall(channel.getGain, channel)
    if okg and type(cg) == 'number' then gain = math.max(0, math.min(1, cg)) end
  end
  local ok = pcall(g_sounds.play, file, 0, gain)
  return ok
end

-- a `combo` message: label and chime. The server only sends it while the switch is on, so no state is needed. true when it showed.
function showCombo(data)
  local c = CL.clean(data)
  if not c then return false end
  local ms = g_clock and g_clock.millis and g_clock.millis() or 0
  if not CL.allow(comboGate, c, ms) then return false end
  drawLabel(c, CL.labelText(c, tr))
  playCombo(c.sound)
  return true
end

-- ---------------------------------------------------------------- the Upgrades tab
local FORM_ONLY = { 'effects', 'sep1', 'form1Title', 'form1a', 'form1b', 'form1aText', 'form1bText', 'form2Title', 'form2a', 'form2b',
  'form2aText', 'form2bText' }
-- O873: the element Form (Form I pick 3 of an attack spell), a small button on the Form I title row; shown only when the spell has it
local ELEMENT_ID = 'form1c'
local AWAKE_ONLY = { 'awakeTitle', 'awakeSeals', 'awakeSlots', 'awakeText', 'awakeDo' }
local FORM_IDS = {
  { 'form1a', 'form1b', 'form1aText', 'form1bText', 'form1Title' },
  { 'form2a', 'form2b', 'form2aText', 'form2bText', 'form2Title' },
}
local COMMON_IDS = { 'rankTitle', 'spText', 'rankBar', 'strip', 'note', 'message' }

local function effectParts(t)
  local parts = {}
  if t.power > 0 then parts[#parts + 1] = tr('+%s%% power', decimal(t.power)) end
  if t.cooldown > 0 then parts[#parts + 1] = tr('-%s%% cooldown', decimal(t.cooldown)) end
  if t.mana > 0 then parts[#parts + 1] = tr('-%s%% mana cost', decimal(t.mana)) end
  return table.concat(parts, ', ')
end

local function buildCells(p)
  if p.cellsBuilt then return end
  p.cellsBuilt = true
  for i = 1, L.MAX_RANK do
    local c = g_ui.createWidget('SpellRankCell', p.strip)
    if i > 1 then c:setMarginLeft(1) end
  end
end

local function setFormButton(btn, text, tooltip, picked, usable)
  btn:setText(picked and ('> ' .. text) or text)
  btn:setColor(picked and GOOD or kit('text.primary', '#f0e4d0'))
  btn:setTooltip(tooltip)
  btn:setEnabled(usable)
end

-- what the Awakening view of a spell says when it cannot be awakened yet (the server decides again, awakelogic.lua A.check)
local function awakeWhy(code, chk)
  if code == 'off' then return tr('Spell upgrades are not on yet.') end
  if code == 'spell' then return tr('This spell cannot be awakened.') end
  if code == 'unknown' then return tr('You do not know this spell.') end
  if code == 'rank' then return tr('The spell needs rank %d to awaken.', AL.MAX_RANK) end
  if code == 'forms' then return tr('Pick both Forms of the spell first.') end
  if code == 'already' then return tr('This spell is awakened.') end
  if code == 'slot' then return tr('All three slots are taken.') end
  if code == 'slotlevel' then return tr('Awakening slot %d opens at level %d.', chk and chk.slot or 0, chk and chk.level or 0) end
  if code == 'level' then return tr('This spell can be awakened from level %d.', chk and chk.level or 0) end
  if code == 'seals' then
    return tr('Not enough Seals: %d more.', chk and chk.need or 0)
  end
  return tr('The server did not accept that awakening.')
end

-- the Awakening view of the tab: the name, the Seals, the slots, the signature and the button
local function renderAwake(p, id, rank, pk, entry)
  local data = ChaosAwakenedData
  local pt = isPt()
  local name = AL.nameOf(data, id, pt)
  local slot = AL.slotOf(awake, id)
  p.awakeTitle:setText(slot and tr('Awakened: %s', name) or tr('Awakens as: %s', name))
  p.awakeTitle:setColor(slot and GOOD or GOLD)
  local s = awake.seals
  p.awakeSeals:setText(tr('Seals: %d', s))
  p.awakeSeals:setTooltip(tr('Seals come from cleared waystone maps of tier XVI to XXV (one more for the first clear of a tier), from Greater Rift runs that end at tier 16 or higher (one more when the run climbs) and from Ascended boss kills (2 for each member of the party).'))
  local lines = {}
  for i = 1, AL.MAX_SLOTS do
    local held = awake.slots[i]
    if held == -1 then
      lines[#lines + 1] = tr('Slot %d: %s', i, tr('Unavailable'))
    elseif held > 0 then
      lines[#lines + 1] = tr('Slot %d: %s', i, AL.nameOf(data, held, pt) or '?')
    else
      local c = awake.costs[i]
      lines[#lines + 1] = tr('Slot %d: free, %d Seals', i, c)
    end
  end
  p.awakeSlots:setText(table.concat(lines, '\n'))
  local parts = AL.sentences(entry, tr, decimal)
  parts[#parts + 1] = tr('An awakened spell hits or heals %s%% more. In PvP the signature effect is off and the bonus is halved.',
    decimal((awake.bonus or 0.1) * 100))
  p.awakeText:setText(table.concat(parts, ' '))
  p.awakeText:setTooltip(table.concat(parts, '\n'))
  local learn = shownSpell and tonumber(shownSpell.level) or nil
  local gates = state and state.ms and { level = playerLevel(), slot = state.ms.sl, spell = learn and L.awakenGate(state.ms, learn) or 0 } or nil
  local chk = AL.check(awake, data, id, rank, pk.f1, pk.f2, gates)
  p.awakeDo:setText(tr('Awaken'))
  p.awakeDo:setEnabled(chk.ok)
  p.awakeDo:setTooltip(chk.ok and tr('Awaken this spell: %d Seals', chk.cost)
    or awakeWhy(chk.why, chk))
  p.awakeDo.onClick = function() onAwakenClick(chk) end
  p.note:setText(tr('Awakened spells: %d of %d. A spell awakens at rank %d with both Forms picked.', awake.held, AL.MAX_SLOTS, AL.MAX_RANK))
end

local function render()
  local p = panel
  if not p or not shownId then return end
  local data = ChaosFormsData
  local id = shownId
  local rankable = L.isOn(state) and L.isRankable(state, data, id)
  local aEntry = AL.entry(ChaosAwakenedData, id)
  local showAwake = rankable and view == 'awake' and aEntry ~= nil and AL.isOn(awake)
  for _, w in ipairs(COMMON_IDS) do p[w]:setVisible(rankable) end
  for _, w in ipairs(FORM_ONLY) do p[w]:setVisible(rankable and not showAwake) end
  if p[ELEMENT_ID] then p[ELEMENT_ID]:setVisible(false) end
  for _, w in ipairs(AWAKE_ONLY) do p[w]:setVisible(showAwake) end
  p.awakeTab:setVisible(rankable and aEntry ~= nil and AL.isOn(awake))
  p.awakeTab:setText(showAwake and tr('Forms') or tr('Awakening'))
  p.awakeTab:setTooltip(showAwake and tr('Back to the Forms of this spell') or tr('Seals, slots and the awakened form of this spell'))
  p.emptyText:setVisible(not rankable)
  if not rankable then
    p.emptyText:setText(L.isOn(state) and tr('This spell has no upgrades.') or tr('Spell upgrades are not on yet.'))
    return
  end
  buildCells(p)

  local forms = L.formsFor(data, id)
  local e = L.rankEntry(state, id)
  local rank = e and e.rank or 0
  local isHeal = (forms and forms.heal) or (shownSpell and shownSpell.type == 'heal') or false
  local pk = picks[id] or { f1 = 0, f2 = 0 }
  local rl = rules()

  -- rank, SP, bar, strip
  local sp = tr('Spell Points (SP) come from the experience of the monsters this spell hurt or healed against. A new character of an account starts at half the best rank of the account on this spell, up to rank 10.')
  p.rankTitle:setText(tr('Rank %d of %d', rank, L.MAX_RANK))
  p.rankTitle:setTooltip(sp)
  p.spText:setTooltip(sp)
  if not e then
    p.spText:setText(tr('No SP yet'))
  elseif rank >= L.MAX_RANK then
    p.spText:setText(tr('Top rank'))
  else
    p.spText:setText(tr('%s / %s SP', decimal(e.into, '%.2f'), decimal(e.cost, '%.2f')))
  end
  p.rankBar:setPercent(e and (L.fraction(e) * 100) or 0)
  p.rankBar:setTooltip(e and rank < L.MAX_RANK and tr('%s SP to rank %d', decimal(L.spToGo(e), '%.2f'), rank + 1) or '')
  for i, c in ipairs(p.strip:getChildren()) do
    c:setBackgroundColor(i <= rank and CELL_ON or CELL_OFF)
    c:setBorderColor((i == rl.rank1 or i == rl.rank2) and kit('accent', '#ec8233') or kit('border.subtle', '#2f2821'))
  end

  -- what the ranks give
  local nowText = effectParts(L.totals(rank, isHeal))
  local line1 = rank > 0 and tr('Now: %s', nowText) or tr('No bonus yet.')
  local line2 = rank < L.MAX_RANK and tr('Rank %d adds: %s', rank + 1, effectParts(L.gives(rank + 1, isHeal))) or tr('Top rank reached.')
  p.effects:setText(line1 .. '\n' .. line2)

  -- the Forms
  for tier = 1, 2 do
    local ids = FORM_IDS[tier]
    local a, b, ta, tb, title = p[ids[1]], p[ids[2]], p[ids[3]], p[ids[4]], p[ids[5]]
    local learn = shownSpell and tonumber(shownSpell.level) or nil
    local gate = learn and L.formGate(state.ms, tier, learn) or 0
    local st = L.tierState(rl, rank, pk.f1, pk.f2, tier, gate, playerLevel())
    local usable = not st.locked and not st.needForm1 and not st.levelLocked
    if tier == 1 then
      title:setText(st.locked and tr('Form I: opens at rank %d', st.rankNeeded)
        or (st.levelLocked and tr('Form I: opens at level %d', st.levelNeeded) or tr('Form I')))
    else
      title:setText(st.locked and tr('Form II: opens at rank %d', st.rankNeeded)
        or (st.needForm1 and tr('Form II: pick a Form I first')
        or (st.levelLocked and tr('Form II: opens at level %d', st.levelNeeded) or tr('Form II'))))
    end
    if st.levelNeeded > 0 then
      title:setTooltip(tr('This Form tier opens at rank %d and level %d.', st.rankNeeded, st.levelNeeded))
    end
    title:setColor(usable and GOLD or DIM)
    local row = forms and forms.tiers[tier]
    for pick, pair in ipairs({ { a, ta }, { b, tb } }) do
      local f = row and row[pick]
      local btn, label = pair[1], pair[2]
      if f then
        local name, text = tr(f.name), tr(f.text)
        setFormButton(btn, name, name .. '\n' .. text, st.picked == pick, usable)
        btn.onClick = function() onPickClick(tier, pick) end
        label:setText(text)
        label:setTooltip(text)
        label:setColor(usable and kit('text.secondary', '#b5a68e') or kit('text.disabled', '#5e5348'))
      else
        btn:setText('-'); btn:setEnabled(false); label:setText(''); label:setTooltip('')
      end
    end
    -- O873: the third Form I, the element Form; its sentence is the tooltip (no room for a text under it)
    local third, ebtn = tier == 1 and row and row[3], tier == 1 and p[ELEMENT_ID]
    if third and ebtn then
      local name, text = tr(third.name), tr(third.text)
      ebtn:setVisible(not showAwake)
      setFormButton(ebtn, name, name .. '\n' .. text .. '\n' .. tr('The element Form: a third Form I that changes the element of the spell.'), st.picked == 3, usable)
      ebtn.onClick = function() onPickClick(1, 3) end
    end
  end

  -- the price and the free window
  local lines = {}
  local anyPick = pk.f1 > 0 or pk.f2 > 0
  local left = L.windowLeft(rl, id, lastPick and lastPick.tier or 0, lastPick, now())
  if left then
    lines[#lines + 1] = tr('A change of the Form you just picked is free for %d more minutes.', math.ceil(left / 60))
  end
  if anyPick then
    lines[#lines + 1] = tr('Changing a Form costs %s gold, from the bank first. Right after a pick it is free for %d minutes.', gold(L.price(rl, playerLevel())), math.floor(rl.freeSeconds / 60))
  else
    lines[#lines + 1] = tr('The first pick of a Form is free. A later change costs gold.')
  end
  p.note:setText(table.concat(lines, ' '))

  if showAwake then renderAwake(p, id, rank, pk, aEntry) end

  if message and message.id == id then
    p.message:setText(message.text)
    p.message:setColor(message.good and GOOD or BAD)
  else
    p.message:setText('')
  end
end

-- the texts of every answer of a pick (the key words of the server's `why`, ranklogic.lua WHY_FAIL / WHY_OK)
local function whyText(code, res)
  local rl = rules()
  if code == 'off' then return tr('Spell upgrades are not on yet.') end
  if code == 'spell' then return tr('This spell has no Forms.') end
  if code == 'rank' then
    local tier = res and res.tier == 2 and rl.rank2 or rl.rank1
    return tr('The spell needs rank %d for this Form.', tier)
  end
  if code == 'form1' then return tr('Pick a Form I first.') end
  if code == 'level' then return tr('This Form opens at level %d.', res and res.need or 0) end
  if code == 'gold' then return tr('You need %s gold, in the bank and your backpack together.', gold(res and res.price or 0)) end
  if code == 'tier' or code == 'pick' then return tr('That Form does not exist.') end
  if code == 'first' then return tr('Form chosen.') end
  if code == 'same' then return tr('That Form is already chosen.') end
  if code == 'window' then return tr('Form changed. Free: you changed it right after a pick.') end
  if code == 'paid' then return tr('Form changed for %s gold.', gold(res and res.price or 0)) end
  return tr('The server did not accept that pick.')
end

local function say(id, text, good)
  message = { id = id, text = text, good = good }
end

local function sendPick(id, tier, pick)
  if not send('pick', { spell = id, tier = tier, pick = pick }) then
    say(id, tr('Not connected.'), false)
    render()
  end
end

-- a click on a Form button
onPickClick = function(tier, pick)
  local id = shownId
  if not id then return end
  local pk = picks[id] or { f1 = 0, f2 = 0 }
  local rank = L.rank(state, id)
  local rl = rules()
  local learn = shownSpell and tonumber(shownSpell.level) or nil
  local gate = learn and state and L.formGate(state.ms, tier, learn) or 0
  local q = L.quote(rl, id, tier, pick, rank, pk.f1, pk.f2, playerLevel(), lastPick, now(), gate)
  if q.kind == 'locked' then
    say(id, tr('The spell needs rank %d for this Form.', tier == 2 and rl.rank2 or rl.rank1), false)
    render()
  elseif q.kind == 'form1' then
    say(id, tr('Pick a Form I first.'), false)
    render()
  elseif q.kind == 'same' then
    say(id, tr('That Form is already chosen.'), false)
    render()
  elseif q.kind == 'level' then
    say(id, tr('This Form opens at level %d.', q.level or 0), false)
    render()
  elseif q.kind == 'paid' then
    local box
    local function close() if box then box:destroy() box = nil end end
    local function yes() close() sendPick(id, tier, pick) end
    if displayGeneralBox then
      box = displayGeneralBox(tr('Change Form'),
        tr('Change this Form for %s gold? The gold is taken from your bank first, then from the coins you carry.', gold(q.price)),
        { { text = tr('Change'), callback = yes }, { text = tr('Cancel'), callback = close }, anchor = AnchorHorizontalCenter }, yes, close)
    else
      yes()
    end
  else
    sendPick(id, tier, pick)
  end
end

-- a click on the Awaken button: the confirm box, then the request
onAwakenClick = function(chk)
  local id = shownId
  if not id or not chk or not chk.ok then return end
  local data = ChaosAwakenedData
  local name = AL.nameOf(data, id, isPt()) or '?'
  local spellName = shownSpell and shownSpell.name or name
  local function yes()
    if not send('awaken', { spell = id, slot = chk.slot }) then
      say(id, tr('Not connected.'), false)
      render()
    end
  end
  local box
  local function close() if box then box:destroy() box = nil end end
  local function go() close() yes() end
  if displayGeneralBox then
    box = displayGeneralBox(tr('Awaken spell'),
      tr('Awaken %s as %s? It costs %d Seals and takes slot %d. The Seals are not returned if the spell goes dormant.',
        spellName, name, chk.cost, chk.slot),
      { { text = tr('Awaken'), callback = go }, { text = tr('Cancel'), callback = close }, anchor = AnchorHorizontalCenter }, go, close)
  else
    yes()
  end
end

-- the view button of the tab: the Forms or the Awakening of the spell
function toggleView()
  view = view == 'awake' and 'forms' or 'awake'
  render()
end

-- the Spellbook draws the tab for this spell
function fill(p, spell)
  panel, shownSpell = p, spell
  p.awakeTab.onClick = toggleView
  local id = spell and tonumber(spell.id)
  if id ~= shownId then message = nil end
  shownId = id
  render()
end

-- ---------------------------------------------------------------- protocol
function ask(force)
  if not g_game.isOnline() then return end
  local t = clock()
  if not force and t - askedAt < ASK_GAP then return end
  askedAt = t
  send('open', {})
end

local function onExtendedOpcode(protocol, opcode, buffer)
  local msg = buffer
  if type(buffer) == 'string' then
    local ok, decoded = pcall(json.decode, buffer)
    if not ok then return end
    msg = decoded
  end
  if type(msg) ~= 'table' then return end
  local data = type(msg.data) == 'table' and msg.data or {}
  if msg.action == 'state' then
    state = L.cleanState(data)
    if state and not state.on then state = nil end
    render()
    refreshBadge()
    local book = modules and modules.game_spellbook
    if book and book.onRanksChanged then pcall(book.onRanksChanged) end
  elseif msg.action == 'forms' then
    picks = L.cleanForms(data)
    render()
    refreshBadge()
  elseif msg.action == 'rank' then
    if state and L.applyRank(state.ranks, data) > 0 then
      render()
      refreshBadge()
      local book = modules and modules.game_spellbook
      if book and book.onRanksChanged then pcall(book.onRanksChanged) end
    end
  elseif msg.action == 'awakened' then
    awake = AL.cleanState(data)
    render()
    local book = modules and modules.game_spellbook
    if book and book.onRanksChanged then pcall(book.onRanksChanged) end
  elseif msg.action == 'awaken' then
    local res = AL.cleanAnswer(data)
    if not res then return end
    local code, good = AL.whyCode(res)
    if good then
      local name = AL.nameOf(ChaosAwakenedData, res.spell, isPt()) or (isPt() and res.namePt or res.name)
      say(res.spell, tr('Awakened: %s', name), true)
    else
      say(res.spell, awakeWhy(code, res), false)
    end
    render()
  elseif msg.action == 'combo' then
    showCombo(data)
  elseif msg.action == 'pick' then
    local res = L.cleanPick(data)
    if not res then return end
    local code, good = L.whyCode(res)
    if code == 'off' then
      state = nil
      refreshBadge()
    end
    if good then
      L.applyPick(picks, res)
      if code ~= 'same' and code ~= 'window' then
        lastPick = { spell = res.spell, tier = res.tier, at = now() }
      end
    end
    say(res.spell, whyText(code, res), good)
    render()
    refreshBadge()
  end
end

-- ---------------------------------------------------------------- start and end
local function poll()
  pollEvent = nil
  if g_game.isOnline() and L.isOn(state) then ask(false) end
  if g_game.isOnline() then pollEvent = scheduleEvent(poll, POLL_SECONDS * 1000) end
end

local function onGameStart()
  if startEvent then removeEvent(startEvent) end
  startEvent = scheduleEvent(function()
    startEvent = nil
    if g_game.isOnline() then ask(true) end
  end, START_DELAY)
  if pollEvent then removeEvent(pollEvent) end
  pollEvent = scheduleEvent(poll, POLL_SECONDS * 1000)
end

local function onGameEnd()
  state, picks, lastPick, message, panel, shownSpell, shownId = nil, {}, nil, nil, nil, nil, nil
  awake, view = nil, 'forms'
  askedAt, lastBadge = -100, -1
  comboGate = CL.newGate()
  if startEvent then removeEvent(startEvent); startEvent = nil end
  if pollEvent then removeEvent(pollEvent); pollEvent = nil end
end

function init()
  g_ui.importStyle('spellupgrades')
  ProtocolGame.registerExtendedJSONOpcode(OPCODE, onExtendedOpcode)
  connect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
  if g_game.isOnline() then onGameStart() end
end

function terminate()
  disconnect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
  pcall(ProtocolGame.unregisterExtendedJSONOpcode, OPCODE)
  onGameEnd()
end
