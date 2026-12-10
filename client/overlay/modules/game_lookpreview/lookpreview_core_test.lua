-- luajit client/overlay/modules/game_lookpreview/lookpreview_core_test.lua (and lua5.3), from the repo root
dofile('client/overlay/modules/game_lookpreview/lookpreview_core.lua')
dofile('client/overlay/modules/client_chaos_charselect/charselect_core.lua')
local P = LookPreviewCore
local C = CharSelectCore

local n = 0
local function eq(a, b, m)
  n = n + 1
  if a ~= b then error((m or '') .. ': ' .. tostring(a) .. ' ~= ' .. tostring(b), 2) end
end

local own = { type = 2161, head = 10, body = 20, legs = 30, feet = 40, addons = 3, mount = 0, wings = 5, aura = 0,
  shader = 'chaos_ember_glow' }

-- bases
local b = P.base('own', own)
eq(b.type, 2161, 'own look') eq(b.wings, 5, 'own wings kept') eq(b.shader, 'chaos_ember_glow', 'own shader')
b.type = 1
eq(own.type, 2161, 'the base is a copy')
local s = P.base('simple', own)
eq(s.type, P.NEUTRAL.type, 'simple look') eq(s.addons, 0, 'no addons') eq(s.wings, nil, 'no wings') eq(s.shader, '', 'no shader')
eq(P.base('own', nil).type, P.NEUTRAL.type, 'no player: the plain figure')
eq(P.base('own', { type = 0 }).type, P.NEUTRAL.type, 'an empty outfit: the plain figure')

-- compose
local o, line, note = P.compose('own', own, { kind = 'wings', look = 7 })
eq(o.wings, 7, 'wings') eq(o.type, 2161, 'on the own look') eq(line, nil, 'no outline') eq(note, nil, 'no note')
o = P.compose('simple', own, { kind = 'aura', look = 9 })
eq(o.aura, 9, 'aura') eq(o.type, 128, 'on the plain figure') eq(o.wings, nil, 'own wings not on the plain figure')
o = P.compose('own', own, { kind = 'mount', look = 368 })
eq(o.mount, 368, 'mount')
o = P.compose('own', own, { kind = 'shader', shader = 'chaos_frost_rime' })
eq(o.shader, 'chaos_frost_rime', 'shader')
o = P.compose('own', own, { kind = 'shader' })
eq(o.shader, '', 'no shader')
o = P.compose('own', own, { kind = 'outfit', look = 2170, addons = 1 })
eq(o.type, 2170, 'outfit') eq(o.addons, 1, 'its addons') eq(o.head, 10, 'own colours kept')
o = P.compose('simple', own, { kind = 'addons', look = 2170 })
eq(o.type, 2170, 'addons look') eq(o.addons, 3, 'all addons') eq(o.head, P.NEUTRAL.head, 'grey on the plain figure')
o, line = P.compose('own', own, { kind = 'outline', art = 'ember', pulse = true })
eq(o.type, 2161, 'outline keeps the look') eq(line.art, 'ember', 'outline art') eq(line.pulse, true, 'pulse')
o, line = P.compose('own', own, { kind = 'outline', art = '' })
eq(line, nil, 'no art, no outline')
o = P.compose('simple', own, { kind = 'subject', look = 294 })
eq(o.type, 294, 'a pet alone') eq(o.wings, nil, 'nothing else')
local whole = { type = 2175, head = 1, mount = 400, wings = 3, aura = 4, shader = 'x' }
o = P.compose('own', own, { kind = 'look', outfit = whole })
eq(o.type, 2175, 'whole outfit') eq(o.mount, 400, 'its mount')
o = P.compose('simple', own, { kind = 'look', outfit = whole })
eq(o.type, 128, 'plain figure') eq(o.mount, 400, 'with its mount') eq(o.aura, 4, 'aura') eq(o.shader, 'x', 'shader')
o = P.compose('own', own, nil)
eq(o.type, 2161, 'nothing picked: as worn')
o, line, note = P.compose('own', own, { kind = 'footprint' })
eq(note, P.UNSHOWN.footprint, 'footprints get a note') eq(o.type, 2161, 'and the character')
o, line, note = P.compose('own', own, { kind = 'shader', shader = 'nope' }, function(name) return name ~= 'nope' end)
eq(o.shader, '', 'an unknown shader is left off') eq(note, P.UNKNOWN_SHADER, 'and said')
o, line, note = P.compose('own', own, { kind = 'wings', look = 2 }, function() return true end)
eq(o.shader, 'chaos_ember_glow', 'a known shader stays') eq(note, nil, 'no note')
eq(P.showable({ kind = 'footprint' }), false, 'footprints are not drawn on a creature')
eq(P.showable({ kind = 'wings' }), true, 'wings are') eq(P.showable(nil), true, 'nothing is')
eq(P.hasWearer({ kind = 'subject' }), false, 'a pet has no wearer') eq(P.hasWearer({ kind = 'aura' }), true, 'aura')

-- every note is a tr() key of pt_br.lua (run-time keys)
local f = assert(io.open('client/overlay/modules/client_chaos_locale/pt_br.lua', 'rb'))
local pt = f:read('*a') f:close()
local notes = { unknownShader = P.UNKNOWN_SHADER, noOutline = P.NO_OUTLINE }
for k, text in pairs(P.UNSHOWN) do notes[k] = text end
for k, text in pairs(notes) do
  local quoted = '["' .. text .. '"]'
  eq(pt:find(quoted, 1, true) ~= nil, true, 'pt-BR for the note of ' .. k)
end

-- store offers (server shop.lua clientOffer)
local opt = P.fromShopOffer({ type = 'outfit', kind = 'mount', outfit = { type = 1236 } })
eq(opt.kind, 'mount', 'mount by kind') eq(opt.look, 1236, 'mount id')
opt = P.fromShopOffer({ type = 'outfit', outfit = { type = 128, wings = 12, head = 1 } })
eq(opt.kind, 'wings', 'wings by field') eq(opt.look, 12, 'wings id')
opt = P.fromShopOffer({ type = 'outfit', outfit = { type = 128, aura = 33, head = 1 } })
eq(opt.kind, 'aura', 'aura by field')
opt = P.fromShopOffer({ type = 'outfit', outfit = { type = 128, shader = 'red_energizer', head = 1 } })
eq(opt.kind, 'shader', 'shader by field') eq(opt.shader, 'red_energizer', 'shader name')
opt = P.fromShopOffer({ type = 'outfit', outfit = { type = 909, head = 2, addons = 3 } })
eq(opt.kind, 'outfit', 'coloured look') eq(opt.addons, 3, 'addons')
opt = P.fromShopOffer({ type = 'outfit', outfit = { type = 294 } })
eq(opt.kind, 'subject', 'a bare look is drawn alone')
opt = P.fromShopOffer({ type = 'outfit', kind = 'addons', outfit = { type = 129, head = 1, addons = 3 } })
eq(opt.kind, 'addons', 'addons by kind')
eq(P.fromShopOffer({ type = 'item', item = 2160 }), nil, 'items have no look')

-- Cosmetics rows
opt = P.fromCosmeticRow({ kind = 'outline', id = 4, art = 'storm', pulse = true })
eq(opt.kind, 'outline', 'outline row') eq(opt.pulse, true, 'pulse')
eq(P.fromCosmeticRow({ kind = 'outline', id = 0 }), nil, 'the Default row: no outline')
eq(P.fromCosmeticRow({ kind = 'footprint', id = 2, art = 'ash' }).kind, 'footprint', 'footprint row')
eq(P.fromCosmeticRow({ kind = 'spellskin', id = 2 }), nil, 'spell skins are not on the character')
opt = P.fromCosmeticRow({ collection = true, kind = 'wings', look = 2140 })
eq(opt.kind, 'wings', 'collection wings') eq(opt.look, 2140, 'id')
opt = P.fromCosmeticRow({ collection = true, kind = 'addons', look = 2130 })
eq(opt.kind, 'outfit', 'collection addons') eq(opt.addons, 3, 'all addons')
opt = P.fromCosmeticRow({ collection = true, kind = 'shader', shader = 'ember_pixent' })
eq(opt.shader, 'ember_pixent', 'collection shader')
eq(P.fromCosmeticRow({ collection = true, kind = 'item', item = 3 }), nil, 'an item')
-- a head piece / cape of client pair 83 (O747): a worn option, the figure keeps its outfit, the engine draws the piece
opt = P.fromCosmeticRow({ kind = 'head', id = 1001, look = 3590 })
eq(opt.kind .. ' ' .. opt.slot .. ' ' .. opt.look, 'wear head 3590', 'head row')
eq(P.wearOf(opt).head .. ' ' .. P.wearOf(opt).cape, '3590 0', 'the head look, no cape')
eq(P.wearOf(P.fromCosmeticRow({ kind = 'cape', id = 1101, look = 3656 })).cape, 3656, 'the cape look')
eq(P.fromCosmeticRow({ kind = 'head', id = 0 }), nil, 'the Default row: nothing worn')
eq(P.fromCosmeticRow({ kind = 'cape', id = 3 }), nil, 'no look: nothing')
eq(P.wearOf({ kind = 'wear', slot = 'hat', look = 5 }), nil, 'an unknown slot')
eq(P.wearOf({ kind = 'outline', art = 'x' }), nil, 'not a worn piece')
eq(P.fromStoreLook({ kind = 'wear', slot = 'cape', look = 3700 }).look, 3700, 'the store look of a cape')
eq(P.fromStoreLook({ kind = 'wear', slot = 'cape', look = -1 }), nil, 'a bad store look')
do
  local o, outline, note = P.composeRaw('own', { type = 128, wings = 0 }, { kind = 'wear', slot = 'head', look = 3590 })
  eq(o.type == 128 and outline == nil and note == nil, true, 'the figure keeps its outfit, no note')
end

-- Outfit window buttons
eq(P.fromOutfitButton('outfitCheck', { type = 130, addons = 2 }).look, 130, 'outfit button')
eq(P.fromOutfitButton('mountCheck', { type = 368 }).kind, 'mount', 'mount button')
eq(P.fromOutfitButton('shaderCheck', { type = 1, shader = 'x' }).shader, 'x', 'shader button')
eq(P.fromOutfitButton('auraCheck', { type = 1, aura = 44 }).look, 44, 'aura button')
eq(P.fromOutfitButton('familiarCheck', { type = 1 }), nil, 'familiars: no option')

-- the Outfit window's state
local shown = { type = 130, addons = 1, mount = 0, aura = 7 }
local ownO, optO, last = P.outfitWindowState('outfitCheck', shown, nil, nil)
eq(ownO, shown, 'outfit row: the shown look') eq(optO.kind, 'outfit', 'as an outfit') eq(last, shown, 'remembered')
ownO, optO, last = P.outfitWindowState('mountCheck', { type = 368 }, { type = 400 }, shown)
eq(ownO, shown, 'mount row: the remembered look rides') eq(optO.look, 400, 'the focused mount') eq(last, shown, 'kept')
ownO, optO = P.outfitWindowState('mountCheck', { type = 368 }, nil, { type = 130, mount = 368 })
eq(optO.look, 368, 'no focused button: the worn mount')
ownO, optO = P.outfitWindowState('auraCheck', shown, nil, nil)
eq(optO.kind, 'look', 'aura row: the whole outfit') eq(optO.outfit.aura, 7, 'with its aura')
eq(P.outfitWindowState('outfitCheck', nil, nil, shown), shown, 'nothing shown: the remembered look')

-- keys
eq(P.key({ type = 1, shader = 'a' }) == P.key({ type = 1, shader = 'a' }), true, 'same key')
eq(P.key({ type = 1 }) == P.key({ type = 1, wings = 2 }), false, 'wings change the key')

-- turning
eq(P.turn(2, 1), 3, 'south -> west') eq(P.turn(3, 1), 0, 'west -> north') eq(P.turn(0, -1), 3, 'north <- west')
eq(P.turn(1, -5), 0, 'many steps')

-- the list cards' figure
dofile('client/overlay/modules/client_chaos_charselect/outfit_anchors.lua')
local small = C.figure(CharSelectAnchors or {}, { type = 128 })
local big = { fx = 0, fy = 20, top = -60, left = -32, right = 32 }
eq(P.fitFigure(P.FALLBACK, true).top, P.FALLBACK.top - P.RIDER, 'a rider above the mount')
eq(P.fitFigure(nil, false).fy, P.FALLBACK.fy, 'fallback figure')

-- ---------------------------------------------------------------- the box of a look, always 2x and centred
local function anchors(id) return P.anchorFrom(CharSelectAnchors[id]) end
-- the dat of pair 30 (things-1098, dat 8156792438dabee3aa768663d57a1619): size and displacement, no sprites
local DAT = { [128] = { w = 2, h = 2, dx = 8, dy = 8, pz = 2 }, [1221] = { w = 2, h = 2, dx = 8, dy = 8, pz = 2 },
  [1213] = { w = 2, h = 2, dx = 3, dy = 3, pz = 2 }, [1338] = { w = 3, h = 3, pz = 1 },
  [2163] = { w = 2, h = 2, dx = 8, dy = 8, pz = 1 }, [937] = { w = 3, h = 3, pz = 1 },
  [1561] = { w = 3, h = 4, dx = 65504, dy = 65504, pz = 2 } }
local function info(id) return DAT[id] end
eq(P.signed(65504), -32, 'a negative displacement as the engine reads it') eq(P.signed(8), 8, 'positive')
-- Prince of Lands (1221): the anchors' pixel bounds, bottom from its frame. The old layout put its feet (x 17), not
-- its picture (x -12..24, centre 6), under the middle and drew it at 4x: 11 sprite px (44 px) left and cut.
local pb = P.lookBox({ type = 1221, addons = 3 }, anchors, info, 6)
eq(pb.left .. ',' .. pb.top .. ',' .. pb.right .. ',' .. pb.bottom, '-12,-12,24,24', 'Prince of Lands box')
for _, look in ipairs({ { type = 1221, addons = 3 }, { type = 1213, addons = 3 }, { type = 128 }, { type = 128, mount = 1338 },
    { type = 9999 } }) do  -- wings never move the figure (below); the drawn wings of pair 73 are not symmetric about it, so no wings look here
  local bx = P.lookBox(look, anchors, info, 6)
  local Lb = P.layout(bx, 200, 300)
  eq(Lb.scale, 2, 'every look at 2x: ' .. look.type) eq(Lb.size, 128, 'creature rect 2T')
  local cx = Lb.x + ((bx.left + bx.right) / 2 + 32) * Lb.scale
  local cy = Lb.y + ((bx.top + bx.bottom) / 2 + 32) * Lb.scale
  eq(math.abs(cx - 100) <= 1 and math.abs(cy - 150) <= 1, true, 'the drawn box centred: ' .. look.type .. ' ' .. cx .. ',' .. cy)
end
-- the figure stays put (O564, owner: "some effects in the preview lift the character", Gale Ring, a wide gust ring): an aura,
-- wings or a cape never move the figure, only the figure's own box (body with its mount) is centred; the stage clips the rest
DAT[2490] = { w = 4, h = 4, dx = 0, dy = 0, layers = 1, px = 1, py = 1, pz = 1, phases = 1 } -- a wide ring
for _, look in ipairs({ { type = 128 }, { type = 1221, addons = 3 }, { type = 128, mount = 1338 }, { type = 2163 } }) do
  local alone = P.lookBox(look, anchors, info, 6)
  local ringed = P.lookBox({ type = look.type, addons = look.addons, mount = look.mount, aura = 2490 }, anchors, info, 6)
  eq(ringed.right > alone.right or ringed.bottom > alone.bottom or ringed.left < alone.left or ringed.top < alone.top, true,
    'the ring is part of the whole box: ' .. look.type)
  local A, B = P.layout(alone, 200, 300), P.layout(ringed, 200, 300)
  eq(A.x .. ',' .. A.y .. ',' .. A.feetX .. ',' .. A.feetY, B.x .. ',' .. B.y .. ',' .. B.feetX .. ',' .. B.feetY,
    'an aura does not move the figure: ' .. look.type)
  local sa, sb = P.shadowRect(A, alone), P.shadowRect(B, ringed)
  eq(sa, sb, 'nor its shadow: ' .. look.type)
  local wingsOn = P.lookBox({ type = look.type, addons = look.addons, mount = look.mount, wings = 937 }, anchors, info, 6)
  local C2 = P.layout(wingsOn, 200, 300)
  local cb = wingsOn.core
  eq(math.abs(C2.x + ((cb.left + cb.right) / 2 + 32) * C2.scale - 100) <= 1 and math.abs(C2.y + ((cb.top + cb.bottom) / 2 + 32) * C2.scale - 150) <= 1,
    true, 'wings: the figure is what is centred: ' .. look.type)
  -- a taller stage / a short one: still the figure's centre, never the ring's
  local S1 = P.layout(ringed, 120, 90)
  eq(S1.x + ((ringed.core.left + ringed.core.right) / 2 + 32) * S1.scale, 60, 'a small stage: the figure centred, the ring clipped: ' .. look.type)
end
-- a box without a core (an older table, the fallback) is centred whole, as before
local nc = P.layout({ left = 0, top = 0, right = 32, bottom = 32, fx = 16, fy = 30 }, 200, 300)
eq(nc.x + (16 + 32) * 2, 100, 'no core: the whole box')
-- Astral Fire (1213): its anchors (wide: a torch held out left)
local ab = P.lookBox({ type = 1213, addons = 3 }, anchors, info, 6)
eq(ab.left .. ',' .. ab.right, '-32,26', 'Astral Fire box (pair 73: -35,23 before O618 drew it again)')
-- a look the anchors do not know: from its sprite tiles. A 2x2 look with 8,8 whose art is in the bottom-right tile
-- only (yPattern 0) and its addon 1 (yPattern 1) also in the top-right tile: sprites in ThingType order
local tiles = { w = 2, h = 2, dx = 8, dy = 8, layers = 1, px = 1, py = 2, pz = 1, phases = 1,
  sprites = { 5, 0, 0, 0,   6, 0, 7, 0 } }
local tb = P.thingBox(tiles, 0, 0)
eq(tb.left .. ',' .. tb.top .. ',' .. tb.right .. ',' .. tb.bottom, '-8,-8,24,24', 'tiles: the bottom-right tile')
tb = P.thingBox(tiles, 0, 1)
eq(tb.top, -40, 'with addon 1 the tile above counts') eq(tb.left, -8, 'not the empty left column')
tb = P.thingBox({ w = 2, h = 2, dx = 8, dy = 8 }, 0, 0)
eq(tb.left .. ',' .. tb.top, '-40,-40', 'no sprites: the whole frame')
eq(P.thingBox(nil), nil, 'no info')
-- a two-layer aura (a pair 33 head accessory: layer 0 behind, layer 1 in front): the front layer's tiles count too
local head = { w = 2, h = 2, dx = 24, dy = 24, layers = 2, px = 4, py = 1, pz = 1, phases = 1, sprites = {} }
for i = 1, 32 do head.sprites[i] = 0 end
-- south (x 2): layer 0 only in the bottom-right tile, layer 1 in the top-left tile
head.sprites[17] = 11 -- ((x 2 * 2 layers + 0) * 2 + hh 0) * 2 + ww 0, 1-based
head.sprites[24] = 12 -- ((x 2 * 2 layers + 1) * 2 + hh 1) * 2 + ww 1, 1-based
tb = P.thingBox(head, 0, 0)
eq(tb.left .. ',' .. tb.top, '-24,-24', 'layer 0 only: the bottom-right tile')
tb = P.thingBox(head, 0, 0, true)
eq(tb.left .. ',' .. tb.top .. ',' .. tb.right .. ',' .. tb.bottom, '-56,-56,8,8', 'every layer: the front tile too')
local hb = P.lookBox({ type = 128, aura = 2477 }, function(id) return id == 2477 and { fx = 0, fy = 0, top = -20,
  left = -20, right = -10 } or anchors(id) end, function(id) return id == 2477 and head or info(id) end, 0)
eq(hb.left <= -56 + 16 and hb.top <= -56 + 16, true, 'a two-layer aura: its tiles (both layers), centred (w-1)*16')
local nb = P.lookBox({ type = 3000 }, function() return nil end, function() return tiles end, 0)
eq(nb.left .. ',' .. nb.right, '-8,24', 'no anchor: the tiles') eq(nb.fy, 19, 'feet a little above the bottom')
eq(P.lookBox({ type = 3000 }, nil, nil, 0).left, P.FALLBACK_BOX.left, 'nothing known: the stock look')
-- the anchors count every addon: without addons the worn tiles cut the box down (stock 128: -13,-22 -> -8,-8)
local cut = P.lookBox({ type = 3000, addons = 0 }, function() return anchors(128) end, function() return tiles end, 0)
eq(cut.left .. ',' .. cut.top .. ',' .. cut.right, '-8,-8,24', 'addons not worn: cut to the tiles')
cut = P.lookBox({ type = 3000, addons = 1 }, function() return anchors(128) end, function() return tiles end, 0)
eq(cut.top, anchors(128).top, 'addon 1 worn: the anchors\' top')
-- wings: the body 6 px up and left of the wings (GameWingOffset), both in the box
local wb = P.lookBox({ type = 128, wings = 937 }, anchors, info, 6)
local w937 = anchors(937)
eq(wb.left, math.min(w937.left, -8 - 6), 'wings reach left') eq(wb.fx, anchors(128).fx - 6, 'feet lifted with the body')
-- base patch 0193: the wings shifted onto the body's torso move their box, the body's and the feet do not
local ws = P.lookBox({ type = 128, wings = 937 }, anchors, info, 6, 5)
eq(ws.left, math.min(w937.left + 5, -8 - 6), 'wings shifted: their box moves') eq(ws.fx, wb.fx, 'wings shifted: feet stay')
eq(P.lookBox({ type = 128, wings = 937 }, anchors, info, 6, 0).left, wb.left, 'no shift: as before')
-- base patch 0200 (O564): the head piece shifted onto this body's head moves its own box only (the body and the feet stay)
local hs0 = P.lookBox({ type = 128, aura = 2477 }, function(id) return id == 2477 and { fx = 0, fy = 0, top = -20,
  left = -20, right = -10 } or anchors(id) end, function(id) return id == 2477 and head or info(id) end, 0)
local hs1 = P.lookBox({ type = 128, aura = 2477 }, function(id) return id == 2477 and { fx = 0, fy = 0, top = -20,
  left = -20, right = -10 } or anchors(id) end, function(id) return id == 2477 and head or info(id) end, 0, 0, { x = -9, y = 7 })
eq(hs1.left, math.min(hs0.left - 9, hs0.left), 'a head piece shifted left') eq(hs1.bottom >= hs0.bottom, true, 'and down')
eq(hs1.fx, hs0.fx, 'the feet stay') eq(hs1.core.left, hs0.core.left, 'the figure stays')
-- a mount: its own box and the rider seated on it
local mb = P.lookBox({ type = 128, mount = 1338 }, anchors, info, 0)
local m1338 = anchors(1338)
eq(mb.left .. ',' .. mb.top, m1338.left .. ',' .. m1338.top, 'the big mount holds the rider')
eq(mb.fy, m1338.fy, 'feet: the mount\'s')
-- a rider without the mounted pattern: the engine draws no mount, the box is the standing look
local rb = P.lookBox({ type = 2163, mount = 1338 }, anchors, info, 0)
eq(rb.top > m1338.top, true, 'no mount drawn under a look without the mounted pattern')
-- a mount with a negative displacement: drawn by its own displacement only (no extra shift)
local nm = P.lookBox({ type = 128, mount = 1561 }, function() return nil end, info, 0)
local t1561 = P.thingBox(DAT[1561], 0, 0)
eq(nm.left, math.min(t1561.left, -40), 'negative mount: no extra shift')
-- the shadow under the feet: centred on them, wider for a mount
local Ls = P.layout(pb, 200, 300)
local sx, sy, sw, sh = P.shadowRect(Ls, pb)
eq(sx + sw / 2 - Ls.feetX <= 1, true, 'shadow centred on the feet') eq(sw, P.SHADOW_MIN * 2 + 0, 'a person: the small shadow')
local _, _, mw = P.shadowRect(P.layout(mb, 200, 300), mb)
eq(mw > sw, true, 'a mount: a wider shadow')

-- a rider without the mounted pattern rides as the plain figure (the note says why)
o, line, note = P.compose('own', { type = 2163, head = 3, addons = 3 }, { kind = 'mount', look = 1338 }, nil,
  function(t) return t ~= 2163 end)
eq(o.type, P.NEUTRAL.type, 'plain figure rides') eq(o.mount, 1338, 'the mount kept') eq(o.head, 3, 'own colours')
eq(note, P.NO_RIDE, 'and the note')
o, line, note = P.compose('own', own, { kind = 'mount', look = 1338 }, nil, function() return true end)
eq(o.type, 2161, 'a look that can ride keeps its look') eq(note, nil, 'no note')
o = P.compose('own', { type = 2163 }, { kind = 'wings', look = 937 }, nil, function() return false end)
eq(o.type, 2163, 'no mount: the look is kept')

-- the fallback figure stands on the same feet as the character select's fallback for a 2x2 look
local fb = C.anchorOf(nil, 1, { w = 2, h = 2, dx = 8, dy = 8 })
eq(P.FALLBACK.fx, fb.fx, 'fallback feet x as charselect') eq(P.FALLBACK.fy, fb.fy, 'fallback feet y as charselect')
eq(C.NUDGE_X, 0, 'no nudge: the panel and the select both stand the feet on the point')

-- placement agrees with the character select
for _, fig in ipairs({ P.FALLBACK, big, small }) do
  local x1, y1, s1 = P.placeRect(fig, 128, 92, 200)
  local x2, y2, s2 = C.placeRect(fig, 128, 92, 200)
  eq(x1, x2, 'x as charselect') eq(y1, y2, 'y as charselect') eq(s1, s2, 'size as charselect')
end
local L = P.layout(P.FALLBACK_BOX, 184, 300)
local fx, fy = C.feetOf(P.FALLBACK_BOX, L.x, L.y, L.size)
eq(math.abs(fx - L.feetX) <= 1, true, 'feet x where the layout says') eq(math.abs(fy - L.feetY) <= 1, true, 'feet y')
eq(L.y + (P.FALLBACK_BOX.top + 32) * L.scale >= 0, true, 'the head inside the stage')

-- docking
local fixes = P.dockFixes({ a = { x = 10, width = 50 }, b = { x = 300, width = 60 }, c = { x = 0, width = 400 },
  closeButton = { x = 380, width = 14 } }, { a = { x = 10, width = 50 }, b = { x = 500, width = 60 },
  c = { x = 0, width = 600 }, closeButton = { x = 580, width = 14 } })
eq(fixes.a, nil, 'left anchored: untouched') eq(fixes.b, 200, 'right anchored: moved back')
eq(fixes.c, 200, 'stretched: shrunk back') eq(fixes.closeButton, nil, 'title bar button stays at the edge')
eq(next(P.dockFixes({ a = { x = 1, width = 2 } }, { a = { x = 1, width = 2 } })), nil, 'nothing moved')

-- list cards
local card = P.cardLayout(P.FALLBACK, 108, 78)
eq(card.scale, 1.5, 'a player look fills a 108 x 78 card at 1.5x')
eq((P.FALLBACK.fy - P.FALLBACK.top) * card.scale <= 78, true, 'the body fits the height')
eq(card.size, 96, 'creature rect 2T')
local feetX = card.x + (P.FALLBACK.fx + 32) * card.scale
local midX = card.x + ((P.FALLBACK.left + P.FALLBACK.right) / 2 + 32) * card.scale
eq(math.abs(midX - 54) <= 1, true, 'the body is centred across the card: ' .. midX)
eq(feetX > 0, true, 'feet inside')
local big = P.cardLayout({ fx = 40, fy = 50, top = -60, left = -20, right = 80, hover = 0 }, 108, 78)
eq(big.scale, 1, 'a large mount falls back to 1x')

-- ---------------------------------------------------------------- the effect stage
o, line, note = P.compose('own', own, { kind = 'footprint', art = 'ash' })
eq(note, nil, 'a footprint with art: the stage draws it, no note')
eq(P.fromCosmeticRow({ kind = 'footprint', id = 2, art = 'ash' }).art, 'ash', 'footprint art')
-- a 2 x 2 effect of 3 frames, one layer, no patterns: sprites in ThingType order (phase, ..., h, w)
local info = { w = 2, h = 2, layers = 1, px = 1, py = 1, pz = 1, phases = 3, dispX = 8, dispY = 8,
  sprites = { 0, 0, 0, 11,   -- frame 0: only (w 1, h 1) = the top-left tile
              21, 22, 23, 24, -- frame 1: full
              31, 0, 0, 0 } }  -- frame 2: the bottom-right tile
eq(P.spriteAt(info, 1, 1, 0, 0, 0, 0, 0), 11, 'sprite index of frame 0, tile (1, 1)')
eq(P.spriteAt(info, 0, 0, 0, 0, 0, 0, 2), 31, 'frame 2 bottom-right')
eq(P.spriteAt(info, 0, 0, 0, 0, 0, 0, 4), 21, 'the phase wraps')
eq(#P.frameTiles(info, 0), 1, 'empty tiles skipped')
eq(#P.frameTiles(info, 1), 4, 'full frame')
eq(P.bestPhase(info), 1, 'the fullest frame is the icon')
local x0, y0, x1, y1 = P.tileBox(info, 0)
eq(x0 .. y0 .. x1 .. y1, '0000', 'frame 0: the top-left tile only')
x0, y0, x1, y1 = P.tileBox(info, 2)
eq(x0 .. y0 .. x1 .. y1, '1111', 'frame 2: the bottom-right tile only')
eq(P.tileBox({ w = 1, h = 1, phases = 1, sprites = { 0 } }, 0), nil, 'an empty frame has no box')
local icon = P.iconLayout(info, 32)
eq(icon.tile, 16, 'two tiles in 32 px: 16 px each')
eq(#icon.tiles, 4, 'every tile drawn')
local single = P.iconLayout({ w = 3, h = 3, layers = 1, px = 1, py = 1, pz = 1, phases = 1,
  sprites = { 0, 0, 0, 0, 7, 0, 0, 0, 0 } }, 32)
eq(single.tile, 32, 'a 3 x 3 effect with one used tile: that tile fills the icon (cropped)')
eq(single.tiles[1].x .. ',' .. single.tiles[1].y, '0,0', 'at the corner')
-- main effect: the longest non-missile skin effect
local play = { { a = { id = 388 }, b = { id = 406, ms = 840 } }, { a = { id = 524, ms = 600, dx = 1, dy = 1 }, b = { id = 526, ms = 900, dx = 1, dy = 1 } },
  { a = { id = 122, m = 1 }, b = { id = 121, m = 1 } } }
eq(P.mainEffect(play).id, 526, 'main effect')
eq(P.mainEffect({ { b = { id = 121, m = 1 } } }).id, 121, 'a missile when nothing else')
eq(P.mainEffect({}), nil, 'nothing to show')
-- the loop
eq(P.fxDuration({ id = 1, ms = 600 }, 12), 600, 'the server length')
eq(P.fxDuration({ id = 1 }, 12), 12 * P.FRAME_MS, 'frames x frame length')
eq(P.fxDuration({ id = 1, m = 1 }, 2), P.MISSILE_MS, 'missile flight')
local tl = P.timeline(play, 'b', function() return 10 end)
eq(#tl.items, 3, 'three skin steps')
eq(tl.items[2].start, 840 + P.FX_GAP, 'one after the other')
eq(tl.total, 840 + 900 + P.MISSILE_MS + 2 * P.FX_GAP + P.FX_PAUSE, 'loop length with the pause')
local both = P.timeline(play, 'both', function() return 10 end)
eq(#both.items, 6, 'compare: stock then skin')
eq(both.items[1].side .. both.items[4].side, 'ab', 'stock first')
eq(P.timeline({ { b = { id = 468 } } }, 'a').total, 0, 'a kill effect has no stock side')
eq(#P.activeAt(tl, 10), 1, 'the first step plays')
eq(P.activeAt(tl, 10)[1].item.spec.id, 406, 'its effect')
eq(#P.activeAt(tl, 840 + 10), 0, 'the gap')
eq(#P.activeAt(tl, tl.total - 10), 0, 'the pause')
eq(P.activeAt(tl, tl.total + 10)[1].item.spec.id, 406, 'loops')
eq(#P.activeAt({ items = {}, total = 0 }, 5), 0, 'nothing to play')
eq(P.phaseAt(0, 600, 12), 0, 'first frame') eq(P.phaseAt(599, 600, 12), 11, 'last frame')
eq(P.phaseAt(5000, 600, 12), 11, 'held') eq(P.phaseAt(10, 0, 12), 0, 'no length')
-- missiles
local px, py = P.missilePattern(2, 1)
eq(px .. py, '22', 'down-right: south-east pattern')
px, py = P.missilePattern(0, -3)
eq(px .. py, '10', 'up: north')
px, py = P.missilePattern(-1, 0)
eq(px .. py, '01', 'left: west')
local ax, ay = P.itemPlace({ item = { spec = { id = 121, m = 1 } }, frac = 0 })
eq(ax .. ',' .. ay, P.MISSILE_FROM[1] .. ',' .. P.MISSILE_FROM[2], 'a missile starts away')
ax, ay = P.itemPlace({ item = { spec = { id = 121, m = 1 } }, frac = 1 })
eq(ax .. ',' .. ay, '0,0', 'and lands on the creature')
ax, ay = P.itemPlace({ item = { spec = { id = 526, dx = 1, dy = 1 } }, frac = 0.5 })
eq(ax .. ',' .. ay, '1,1', 'an effect on its offset tile')
-- extent and layout (one creature on the tile, the stock look's box: -0.25..0.75 tiles)
local sizes = { [406] = { 1, 1 }, [388] = { 2, 2 }, [524] = { 4, 4 }, [526] = { 4, 4 }, [121] = { 1, 1 }, [122] = { 1, 1 } }
local function sizeOf(sp) return sizes[sp.id][1], sizes[sp.id][2] end
local ex0, ey0, ex1, ey1 = P.fxExtent(play, sizeOf)
eq(string.format('%g,%g,%g,%g', ex0, ey0, ex1, ey1), '-2,-2,2,2', 'a 4 x 4 effect at (1, 1) covers -2..2')
local FL = P.fxLayout(200, 240, ex0, ey0, ex1, ey1)
eq(FL.scale, 1.5, '4 tiles in 200 px: 1.5x')
eq(FL.T, 48, 'tile 48 px')
eq(FL.tileX, math.floor((200 - 4 * 48) / 2 + 2 * 48 + 0.5), 'creature tile column')
eq(FL.size, 96, 'creature rect 2T')
eq(FL.x, FL.tileX - 48, 'creature rect left')
local FL2 = P.fxLayout(188, 240, -0.25, -0.25, 0.75, 0.75)
eq(FL2.scale, P.SCALE, 'never larger than the look\'s own zoom')
eq(FL2.tileX - 0.25 * FL2.T, (188 - FL2.T) / 2, 'one creature: centred')
local tx, ty = P.tilePixel(FL, 1, 1, 3, 3, 8, 8)
eq(tx, FL.tileX + (1 - 3) * 48 - 12, 'tile x with displacement')
eq(ty, FL.tileY + (1 - 3) * 48 - 12, 'tile y with displacement')
local rx, ry, rs = P.creatureRect(FL, { x = 2, y = 0 })
eq(rx .. ',' .. ry .. ',' .. rs, (FL.tileX + 48) .. ',' .. (FL.tileY - 48) .. ',96', 'a creature two tiles east')

-- ---------------------------------------------------------------- the scenes
-- spell skins: the player on (0, 0) facing east, the troll two tiles east
local sc = P.sceneOf({ kind = 'effects', play = play })
eq(sc.kill, false, 'a spell scene') eq(sc.caster.x .. sc.target.x, '0' .. P.TARGET_AT, 'caster and target')
eq(P.hasWearer({ kind = 'effects', play = play }), true, 'a spell skin has its player')
eq(P.hasWearer({ kind = 'effects', play = play, killfx = true }), false, 'a kill effect is on the troll')
eq(P.landsOn({ id = 1, m = 1 }, true, sc), 'missile', 'a missile flies')
eq(P.landsOn({ id = 1, n = 'vfx_aura_burst_violet' }, false, sc), 'caster', 'a war cry around the player')
eq(P.landsOn({ id = 1, n = 'fx_chain_lightning' }, false, sc), 'target', 'lightning on the troll')
eq(P.landsOn({ id = 1, n = 'fx_summon_vortex' }, true, sc), 'target', 'with a missile: the impact on the troll')
eq(P.landsOn({ id = 1, n = 'vfx_aura_burst_violet' }, false, P.sceneOf({ killfx = true })), 'target', 'kill: on the troll')
local stl = P.timeline(play, 'b', function() return 10 end, sc)
eq(stl.lead, 0, 'a spell starts at once') eq(stl.items[1].at, 'target', 'a row with a missile: its effects on the troll')
eq(stl.items[3].at, 'missile', 'its missile')
-- the missile flies from the player to the troll, pattern east
local mx, my, mpx, mpy = P.itemPlace({ item = stl.items[3], frac = 0 }, sc)
eq(mx .. ',' .. my, '0,0', 'from the player') eq(mpx .. mpy, '21', 'east pattern')
mx, my = P.itemPlace({ item = stl.items[3], frac = 1 }, sc)
eq(mx .. ',' .. my, P.TARGET_AT .. ',0', 'to the troll')
mx, my = P.itemPlace({ item = { spec = { id = 526, dx = 1, dy = 1 }, at = 'target' }, frac = 0.5 }, sc)
eq(mx .. ',' .. my, (P.TARGET_AT + 1) .. ',1', 'an impact on the troll, with its offset')
mx, my = P.itemPlace({ item = { spec = { id = 5 }, at = 'caster' }, frac = 0.5 }, sc)
eq(mx .. ',' .. my, '0,0', 'a war cry on the player')
-- the extent holds both creatures; the scene is centred
local boxes = { caster = P.FALLBACK_BOX, target = P.FALLBACK_BOX }
local sx0, sy0, sx1, sy1 = P.fxExtent({ { b = { id = 121, m = 1 } } }, sizeOf, sc, boxes)
eq(string.format('%g,%g', sx0, sx1), string.format('-0.25,%g', P.TARGET_AT + 1), 'from the player to the troll (the missile\'s tile on it)')
local SL = P.fxLayout(240, 240, sx0, sy0, sx1, sy1)
local left = SL.tileX + sx0 * SL.T
local right = SL.tileX + sx1 * SL.T
eq(math.abs(left - (240 - right)) <= 1, true, 'the scene centred across the stage')
-- kill effects: the troll alone, standing, then fading with the effect, standing again on the next loop
local ks = P.sceneOf({ kind = 'effects', play = { { b = { id = 468 } } }, killfx = true })
eq(ks.kill, true, 'a kill scene') eq(ks.caster, nil, 'no player')
local ktl = P.timeline({ { b = { id = 468, ms = 800 } } }, 'b', nil, ks)
eq(ktl.lead, P.KILL_LEAD, 'the troll stands first') eq(ktl.items[1].start, P.KILL_LEAD, 'the effect after the lead')
eq(ktl.items[1].at, 'target', 'on the troll') eq(ktl.total, P.KILL_LEAD + 800 + P.FX_PAUSE, 'loop length')
eq(P.targetAlpha(ktl, 10), 1, 'standing') eq(P.targetAlpha(ktl, P.KILL_LEAD + P.FADE_MS / 2), 0.5, 'fading')
eq(P.targetAlpha(ktl, P.KILL_LEAD + 700), 0, 'gone') eq(P.targetAlpha(ktl, ktl.total + 5), 1, 'back on the next loop')
eq(P.targetAlpha(stl, 500), 1, 'a spell scene: the troll stays')
eq(#P.activeAt(ktl, 10), 0, 'nothing plays during the lead')
mx, my = P.itemPlace({ item = ktl.items[1], frac = 0 }, ks)
eq(mx .. ',' .. my, '0,0', 'the kill effect on the troll\'s tile')
-- footprints and rows
eq(P.fromPlayRow({ kind = 'killfx', play = { { b = { id = 468 } } } }).killfx, true, 'kill effect row')
eq(P.fromPlayRow({ kind = 'spellskin', play = {} }), nil, 'nothing to play')
eq(P.fromPlayRow({ kind = 'rarefx', play = { { b = { id = 468 } } } }).killfx, nil, 'rare-loot effect row: not the kill animation (O564)')
eq(P.fromPlayRow({ kind = 'rarefx', play = { { b = { id = 468 } } } }).lootfx, true, 'rare-loot effect row: over a loot bag')
eq(P.fromPlayRow({ kind = 'killfx', play = { { b = { id = 468 } } } }).lootfx, nil, 'a kill effect has no bag')
eq(P.fromPlayRow({ kind = 'levelfx', play = { { b = { id = 468 } } } }).killfx, nil, 'level-up effect row: on the figure')
-- the rare-loot scene (O564): the figure stands, a loot bag lies beside it, every step plays on the bag's tile
local lo = P.sceneOf(P.fromPlayRow({ kind = 'rarefx', play = { { b = { id = 468, n = 'vfx_aura_burst_gold' } } } }))
eq(lo.loot, true, 'a loot scene') eq(lo.kill, false, 'no dying troll') eq(lo.caster.x, 0, 'the figure on (0, 0)')
eq(lo.target.x, P.LOOT_AT, 'the bag beside it') eq(lo.target.y, 0, 'on its row')
eq(P.landsOn({ id = 1, n = 'vfx_war_cry' }, false, lo), 'target', 'even a nova plays on the bag')
local ltl = P.timeline({ { b = { id = 468, ms = 600 } } }, 'b', nil, lo)
eq(ltl.lead, 0, 'no lead: the effect plays at once') eq(ltl.items[1].at, 'target', 'on the bag') eq(ltl.total > 600, true, 'it loops after a pause')
eq(P.hasWearer(P.fromPlayRow({ kind = 'rarefx', play = { { b = { id = 468 } } } })), true, 'the figure is worn')
local lx, ly = P.itemPlace({ item = ltl.items[1], frac = 0 }, lo)
eq(lx .. ',' .. ly, P.LOOT_AT .. ',0', 'the effect on the bag tile')
local fx0, fy0, fx1, fy1 = P.fxExtent({ { b = { id = 468 } } }, nil, lo, { target = P.LOOT_BOX, caster = P.FALLBACK_BOX })
eq(fx1 >= P.LOOT_AT + 1, true, 'the scene covers the bag')
local sk = P.fromStoreLook({ kind = 'effects', play = { { b = { id = 5 } } }, lootfx = true })
eq(sk.lootfx, true, 'a store offer carries lootfx') eq(sk.killfx, nil, 'and no kill animation')
eq(P.showable({ kind = 'effects' }), true, 'effects are shown')
-- the effect footprint's scene (O649): the figure stands on its tile and the effect plays under it on the same tile, no troll, no bag
local fo = P.fromPlayRow({ kind = 'footprint', play = { { b = { id = 5334, ms = 800, n = 'vfx_fp_heart' } } } })
eq(fo.kind, 'effects', 'an effect footprint row plays its effect') eq(fo.footfx, true, 'on the figure') eq(fo.killfx, nil, 'no troll that dies')
eq(P.fromPlayRow({ kind = 'footprint', play = {} }), nil, 'a picture footprint row has no play: the prints stay')
eq(P.fromStoreLook({ kind = 'effects', play = { { b = { id = 5 } } }, footfx = true }).footfx, true, 'a store offer carries footfx')
eq(P.fromStoreLook({ kind = 'effects', play = { { b = { id = 5 } } } }).footfx, nil, 'and others do not')
-- O712: an effect footprint is no scene (the figure walks, footwalk.lua plays the effect behind it): not an effects option
-- for the stage, a walk with its effect, one play long
eq(P.effectsOf(fo), nil, 'an effect footprint is no effects scene')
eq(P.effectsOf({ kind = 'bundle', parts = { { kind = 'mount', look = 5 }, fo } }), nil, 'nor inside a bundle')
eq(P.effectsOf({ kind = 'effects', play = { { b = { id = 5 } } } }).kind, 'effects', 'a spell skin still is')
local fw = P.walkOf(fo)
eq(fw.fx.id, 5334, 'the walk plays the footprint effect') eq(fw.fx.ms, 800, 'its length') eq(fw.fx.dur, 800, 'the play lasts that long') eq(fw.art, nil, 'no picture')
eq(P.walkOf(P.fromPlayRow({ kind = 'footprint', play = { { b = { id = 5345, dx = 1, dy = 0 } } } }), function() return 9 end).fx.dur, 900, 'no length sent: the frames of the thing (100 ms each)')
eq(P.walkOf(P.fromPlayRow({ kind = 'footprint', play = { { b = { id = 5345, dx = 1, dy = 0 } } } })).fx.dx, 1, 'the effect own offset')
eq(P.walkOf({ kind = 'footprint', art = 'ash' }).art, 'ash', 'a drawn footprint walks with its art')
eq(P.walkOf({ kind = 'bundle', parts = { { kind = 'mount', look = 5 }, { kind = 'footprint', art = 'rime' } } }).art, 'rime', 'a bundle footprint')
eq(P.walkOf({ kind = 'bundle', parts = { { kind = 'mount', look = 5 }, fo } }).fx.id, 5334, 'a bundle effect footprint')
eq(P.walkOf({ kind = 'outfit', look = 128 }), nil, 'an outfit does not walk') eq(P.walkOf(nil), nil, 'nothing does not')
eq(P.walkOf({ kind = 'effects', footfx = true, play = { { b = { id = 0 } } } }), nil, 'an effect footprint without an effect')
eq(P.sameWalk(P.walkOf(fo), P.walkOf(fo)), true, 'the same effect footprint is the same walk')
eq(P.sameWalk({ art = 'ash' }, { art = 'ash' }), true, 'the same art') eq(P.sameWalk({ art = 'ash' }, { art = 'rime' }), false, 'another art')
eq(P.sameWalk({ art = 'ash' }, P.walkOf(fo)), false, 'art against an effect') eq(P.sameWalk(nil, nil), true, 'no walk twice')
eq(P.sameWalk(nil, { art = 'ash' }), false, 'a walk against none')
local fo2 = P.walkOf(P.fromPlayRow({ kind = 'footprint', play = { { b = { id = 5335, ms = 1100 } } } }))
eq(P.sameWalk(P.walkOf(fo), fo2), false, 'another effect')
eq(P.hasWearer(fo), true, 'the figure is worn')

-- store offers carry their own look (server shop_core.lua K.lookOf): every kind becomes an option
local function L(l) return P.fromShopOffer({ type = 'item', item = 2160, look = l }) end
opt = L({ kind = 'outline', art = 'radiant', pulse = true })
eq(opt.kind, 'outline', 'outline offer') eq(opt.art, 'radiant', 'its art') eq(opt.pulse, true, 'its pulse')
o, line = P.compose('own', own, opt)
eq(line.art, 'radiant', 'the outline reaches the engine call') eq(o.type, 2161, 'on the own look')
opt = L({ kind = 'shader', shader = 'chaos_void_flicker' })
o = P.compose('own', own, opt, function(nm) return nm == 'chaos_void_flicker' end)
eq(o.shader, 'chaos_void_flicker', 'shader unlock offer')
o, line, note = P.compose('own', own, opt, function() return false end)
eq(o.shader, '', 'an unknown shader is left off') eq(note, P.UNKNOWN_SHADER, 'and the note says why')
opt = L({ kind = 'mount', look = 1561 })
eq(opt.kind, 'mount', 'mount offer') o = P.compose('own', own, opt) eq(o.mount, 1561, 'mount under the character')
eq(L({ kind = 'wings', look = 12 }).kind, 'wings', 'wings offer') eq(L({ kind = 'aura', look = 3 }).look, 3, 'aura offer')
opt = L({ kind = 'outfit', look = 1211, addons = 3 })
eq(opt.kind, 'outfit', 'outfit offer') eq(opt.addons, 3, 'addons')
eq(L({ kind = 'addons', look = 129 }).addons, 3, 'addons offer: both')
eq(L({ kind = 'subject', look = 294 }).kind, 'subject', 'a pet')
opt = L({ kind = 'effects', play = { { b = { id = 5 } } }, killfx = true })
eq(opt.kind, 'effects', 'effects offer') eq(opt.killfx, true, 'kill effect')
eq(P.effectsOf(opt), opt, 'effects found')
opt = L({ kind = 'footprint', art = 'ash' })
eq(P.footprintArt(opt), 'ash', 'footprint art')
opt = L({ kind = 'nameplate', frame = 'frost' })
o, line, note = P.compose('own', own, opt)
-- O497: a plate frame is drawn on the stage as a sample of the game_nameplate art, so there is no note (the note stays for
-- a frame with a bad name); a colour sample (the store's swatch) is a chat colour or a loot label sample, nothing to wear
eq(note, nil, 'a plate frame: a stage sample, no note') eq(o.type, 2161, 'the character as worn')
eq(P.sampleOf(opt).kind, 'nameplate', 'the plate sample') eq(P.sampleOf(opt).frame, 'frost', 'its frame')
eq(P.note({ kind = 'nameplate', frame = '../x' }), P.UNSHOWN.nameplate, 'a frame with a bad name keeps the note')
eq(L({ kind = 'swatch', color = '#ffffff' }).kind, 'chatcolor', 'a chat colour swatch is a chat sample')
eq(L({ kind = 'swatch', color = 'white' }), nil, 'a bad colour is nothing')
eq(L({ kind = 'outline', art = '../x' }), nil, 'a bad art name is dropped')
eq(L({ kind = 'mount', look = 0 }), nil, 'a mount without a look')
eq(L({ kind = 'weird' }), nil, 'an unknown kind')
eq(P.fromShopOffer({ type = 'item', item = 1 }), nil, 'no look: no option')

-- a bundle: every part on the character
opt = L({ kind = 'bundle', parts = { { kind = 'outfit', look = 1211, addons = 3 }, { kind = 'mount', look = 1234 },
  { kind = 'wings', look = 22 }, { kind = 'aura', look = 33 }, { kind = 'shader', shader = 'blue_energizer' },
  { kind = 'outline', art = 'frost' }, { kind = 'swatch' } } })
eq(opt.kind, 'bundle', 'bundle offer') eq(#opt.parts, 6, 'the parts that can be worn (the swatch dropped)')
o, line, note = P.compose('own', own, opt)
eq(o.type, 1211, 'bundle outfit') eq(o.addons, 3, 'bundle addons') eq(o.mount, 1234, 'bundle mount')
eq(o.wings, 22, 'bundle wings') eq(o.aura, 33, 'bundle aura') eq(o.shader, 'blue_energizer', 'bundle shader')
eq(line.art, 'frost', 'bundle outline') eq(note, nil, 'no note')
o = P.compose('simple', own, opt)
eq(o.type, 1211, 'simple figure: the bundle outfit') eq(o.mount, 1234, 'and its mount')
opt = L({ kind = 'bundle', parts = { { kind = 'wings', look = 22 }, { kind = 'effects', play = { { b = { id = 9 } } } } } })
eq(P.effectsOf(opt).play[1].b.id, 9, 'a bundle part with effects reaches the stage')
o = P.compose('own', own, opt)
eq(o.wings, 22, 'an effect part leaves the figure alone') eq(o.type, 2161, 'own look')
eq(L({ kind = 'bundle', parts = { { kind = 'swatch' } } }), nil, 'a bundle with nothing to wear')
eq(L({ kind = 'bundle', parts = { { kind = 'bundle', parts = { { kind = 'mount', look = 5 } } } } }), nil, 'nested bundles are not followed')
eq(P.showable({ kind = 'bundle' }), true, 'bundles are shown')

-- ---------------------------------------------------------------- footprints (O496, O712)
-- The character stays exactly where the look alone puts it (2x, centred, the floor shadow); it walks in place (footwalk.lua)
-- and the walk layout adds only the creature tile the marks and effects are placed from.
local function datInfo(id) return DAT[id] end
local winged = P.lookBox({ type = 128, wings = 937, addons = 3 }, anchors, datInfo, 6)
local mounted = P.lookBox({ type = 128, mount = 1338, addons = 3 }, anchors, datInfo, 6)
local plain = P.lookBox({ type = 128, addons = 3 }, anchors, datInfo, 6)
local wmount = P.lookBox({ type = 128, mount = 1338, wings = 937, addons = 3 }, anchors, datInfo, 6)
for _, st in ipairs({ { 318, 130 }, { 318, 211 }, { 204, 150 }, { 188, 130 }, { 400, 300 }, { 150, 130 }, { 110, 130 } }) do
  for name, box in pairs({ plain = plain, winged = winged, mounted = mounted, wmount = wmount }) do
    local W, H = st[1], st[2]
    local tag = name .. ' ' .. W .. 'x' .. H
    local SL, LL = P.walkLayout(box, W, H), P.layout(box, W, H)
    for _, k in ipairs({ 'scale', 'T', 'x', 'y', 'size', 'feetX', 'feetY' }) do eq(SL[k], LL[k], 'same ' .. k .. ' as the look alone: ' .. tag) end
    local rx, ry, rs = P.creatureRect(SL, { x = 0, y = 0 })
    eq(rx .. ',' .. ry .. ',' .. rs, LL.x .. ',' .. LL.y .. ',' .. LL.size, 'the creature rect is the look alone: ' .. tag)
    eq(SL.scale, P.SCALE, 'always 2x: ' .. tag)
    eq(SL.tileX, LL.x + LL.T, 'the creature tile: ' .. tag) eq(SL.tileY, LL.y + LL.T, 'the creature tile row: ' .. tag)
    -- the figure's own centre is the stage's centre
    local fb = box.core or box -- the figure's own box (wings are not part of it)
    eq(math.abs(SL.x + ((fb.left + fb.right) / 2 + 32) * SL.scale - W / 2) <= 1, true, 'the figure stays centred: ' .. tag)
  end
end

-- ---------------------------------------------------------------- samples (O497)
-- the constants are the real modules' own
local function slurp(path) local fh = assert(io.open(path, 'rb')) local t = fh:read('*a') fh:close() return t end
local gl = slurp('client/overlay/modules/game_groundlabels/groundlabelslogic.lua')
eq(gl:find("GL.HIGHLIGHT_BACKGROUND = '" .. P.LABEL_BG .. "'", 1, true) ~= nil, true, 'the stock label background is the ground label\'s')
eq(gl:find("GL.LOOT_BAG_LOOK = " .. P.LOOT_BAG, 1, true) ~= nil, true, 'the loot bag is the one monsters leave')
eq(gl:find("normal = { font = '" .. P.LABEL_FONT .. "'", 1, true) ~= nil, true, 'the label font')
local cl = slurp('client/overlay/modules/game_cosmetics/cosmeticslogic.lua')
eq(cl:find("{ name = 'Legendary', color = '" .. P.LABEL_RARITY .. "' }", 1, true) ~= nil, true, 'the sample rarity colour is the Cosmetics window\'s')
local cos = slurp('client/overlay/modules/game_cosmetics/cosmetics.lua')
eq(cos:find("{ text, '" .. P.CHAT_TEXT .. "' }", 1, true) ~= nil, true, 'the spoken colour is the Cosmetics window\'s sample')
eq(cos:find("box:setBackgroundColor('" .. P.CHAT_BG .. "')", 1, true) ~= nil, true, 'the console background')
local np = slurp('client/overlay/modules/game_nameplate/nameplatemath.lua')
eq(np:find("NAME_COLOR = '" .. P.PLATE_NAME .. "'", 1, true) ~= nil, true, 'the plate name colour')
eq(np:find("'/modules/game_nameplate/images/'", 1, true) ~= nil and P.PLATE_PATH == '/modules/game_nameplate/images/plate_', true, 'the plate art path')
eq(slurp('client/overlay/modules/game_nameplate/nameplate.lua'):find('local BORDER = ' .. P.PLATE_BORDER, 1, true) ~= nil, true, 'the plate border')
eq(slurp('client/overlay/modules/game_nameplate/nameplate.lua'):find("local FONT = '" .. P.LABEL_FONT .. "'", 1, true) ~= nil, true, 'the plate font')
-- the real files exist for every frame the nameplate module knows
for frame in np:match('FRAMES = (%b{})'):gmatch('(%a+) = true') do
  local fh = io.open('client/overlay/modules/game_nameplate/images/plate_' .. frame .. '.png', 'rb')
  eq(fh ~= nil, true, 'plate art of ' .. frame) if fh then fh:close() end
end

eq(P.validColor('#ff9a4a'), true, 'rgb') eq(P.validColor('#461809f0'), true, 'rgba') eq(P.validColor('ff9a4a'), false, 'no hash')
eq(P.validColor('#12345'), false, 'short') eq(P.validColor(nil), false, 'nil') eq(P.validColor('#12345g'), false, 'not hex')

-- which sample an option has
local ll = P.sampleOf({ kind = 'lootlabel', accent = '#461809f0' })
eq(ll.kind, 'lootlabel', 'loot label') eq(ll.bg, '#461809f0', 'its accent') eq(ll.stock, false, 'not stock')
ll = P.sampleOf({ kind = 'lootlabel' })
eq(ll.bg, P.LABEL_BG, 'no accent: the stock background') eq(ll.stock, true, 'stock')
eq(P.sampleOf({ kind = 'lootlabel', accent = 'red' }).bg, P.LABEL_BG, 'a bad accent: stock')
local cc = P.sampleOf({ kind = 'chatcolor', color = '#7fc8ff' })
eq(cc.color, '#7fc8ff', 'chat colour') eq(cc.stock, false, 'not stock')
eq(P.sampleOf({ kind = 'chatcolor' }).color, P.CHAT_TEXT, 'no colour: the spoken colour') eq(P.sampleOf({ kind = 'chatcolor', color = 'x' }).stock, true, 'bad: stock')
eq(P.sampleOf({ kind = 'nameplate', frame = 'laurel' }).frame, 'laurel', 'plate') eq(P.sampleOf({ kind = 'nameplate' }), nil, 'a plate without a frame')
eq(P.sampleOf({ kind = 'nameplate', frame = 'a b' }), nil, 'a bad frame name')
for _, k in ipairs({ 'outfit', 'mount', 'footprint', 'effects', 'outline', 'none' }) do eq(P.sampleOf({ kind = k }), nil, 'no sample: ' .. k) end
eq(P.sampleOf(nil), nil, 'nothing') eq(P.sampleOf('x'), nil, 'not a table')
eq(P.sampleOf({ kind = 'bundle', parts = { { kind = 'outline', art = 'x' }, { kind = 'chatcolor', color = '#ff0000' } } }).kind, 'chatcolor', 'a bundle\'s sample')
eq(P.sampleOf({ kind = 'bundle', parts = { { kind = 'bundle', parts = { { kind = 'chatcolor' } } } } }), nil, 'nested bundles are not followed')
eq(P.showable({ kind = 'lootlabel' }) and P.showable({ kind = 'chatcolor' }) and P.showable({ kind = 'nameplate' }), true, 'samples are shown')
eq(P.note({ kind = 'chatcolor' }), nil, 'no note for a sample') eq(P.hasWearer({ kind = 'lootlabel' }), true, 'the character stays')
o, line, note = P.compose('own', own, { kind = 'bundle', parts = { { kind = 'wings', look = 22 }, { kind = 'nameplate', frame = 'frost' } } })
eq(o.wings, 22, 'a sample part leaves the figure to its other parts') eq(note, nil, 'and gives no note')

-- store offers and Cosmetics rows
opt = P.fromShopOffer({ type = 'item', item = 1, look = { kind = 'swatch', color = '#ff9a4a' } })
eq(opt.kind, 'chatcolor', 'the store\'s chat colour swatch') eq(opt.color, '#ff9a4a', 'its colour')
opt = P.fromShopOffer({ type = 'item', item = 1, look = { kind = 'swatch', color = '#461809f0', accent = true } })
eq(opt.kind, 'lootlabel', 'the store\'s loot label swatch') eq(opt.accent, '#461809f0', 'its accent')
opt = P.fromShopOffer({ type = 'item', item = 1, look = { kind = 'nameplate', frame = 'ember' } })
eq(P.sampleOf(opt).frame, 'ember', 'the store\'s plate frame')
eq(P.fromShopOffer({ type = 'item', item = 1, look = { kind = 'swatch', color = 'nope' } }), nil, 'a bad swatch colour')
opt = P.fromCosmeticRow({ kind = 'lootbeam', id = 202, accent = '#0e2d15f0' })
eq(opt.kind, 'lootlabel', 'a loot label row') eq(opt.accent, '#0e2d15f0', 'its accent')
eq(P.sampleOf(P.fromCosmeticRow({ kind = 'lootbeam', id = 0 })).stock, true, 'the Default loot label row is the stock label')
eq(P.fromCosmeticRow({ kind = 'chatcolor', id = 301, color = '#ff9a4a' }).color, '#ff9a4a', 'a chat colour row')
eq(P.sampleOf(P.fromCosmeticRow({ kind = 'chatcolor', id = 0 })).stock, true, 'the Default chat colour row')
eq(P.fromCosmeticRow({ collection = true, kind = 'chatcolor', key = 'x' }), nil, 'a collection row without a colour shows nothing')
eq(P.fromCosmeticRow({ collection = true, kind = 'chatcolor', key = 'x', color = '#aabbcc' }).color, '#aabbcc', 'with its colour it does')

-- what is drawn
local sp1 = P.sampleSpec(P.sampleOf({ kind = 'lootlabel', accent = '#461809f0' }), 'Aria', 'stage')
eq(sp1.kind, 'lootlabel', 'label spec') eq(sp1.text, 'Ashen Blade', 'the item name') eq(sp1.bg, '#461809f0', 'accent background')
eq(sp1.color, P.LABEL_RARITY, 'rarity text') eq(sp1.border, sp1.color, 'rarity border: text and border keep the rarity colour')
eq(P.sampleSpec(P.sampleOf({ kind = 'lootlabel' }), '', 'card').bg, P.LABEL_BG, 'the stock card')
eq(P.sampleSpec(P.sampleOf({ kind = 'lootlabel' }), '', 'compact').text, 'Aa', 'the compact label')
local sp2 = P.sampleSpec(P.sampleOf({ kind = 'chatcolor', color = '#7fc8ff' }), 'Aria', 'stage')
eq(sp2.parts[1], 'Aria', 'the name') eq(sp2.parts[2], '#7fc8ff', 'in its colour') eq(sp2.parts[4], P.CHAT_TEXT, 'the text keeps the spoken colour')
eq(P.sampleText(sp2), 'Aria: Hail, ash-walkers!', 'the line') eq(#sp2.parts % 2, 0, 'text and colour pairs')
eq(P.sampleText(P.sampleSpec(P.sampleOf({ kind = 'chatcolor' }), 'Aria', 'card')), 'Aria: Hail!', 'the card\'s line')
eq(P.sampleSpec(P.sampleOf({ kind = 'chatcolor' }), 'Aria', 'card').parts[2], P.CHAT_TEXT, 'the stock name takes the spoken colour')
eq(P.sampleSpec(P.sampleOf({ kind = 'chatcolor', color = '#7fc8ff' }), '', 'stage').parts[1], 'You', 'no name: You')
eq(P.shortName('Sir Reginald the Unbreakable', 16), 'Sir Reginald th.', 'a long name is cut') eq(#P.shortName('Sir Reginald the Unbreakable', 16), 16, 'to the limit')
eq(P.shortName('Aria', 16), 'Aria', 'a short name stays') eq(P.shortName(nil), '', 'no name')
eq(#P.sampleSpec(P.sampleOf({ kind = 'chatcolor' }), 'Sir Reginald the Unbreakable', 'card').parts[1], 10, 'a card cuts names at 10')
eq(P.sampleText(P.sampleSpec(P.sampleOf({ kind = 'chatcolor', color = '#7fc8ff' }), 'Aria', 'compact')), 'Aa', 'the compact chat colour')
local sp3 = P.sampleSpec(P.sampleOf({ kind = 'nameplate', frame = 'frost' }), 'Aria', 'stage')
eq(sp3.kind, 'plate', 'plate spec') eq(sp3.path, '/modules/game_nameplate/images/plate_frost', 'the frame art') eq(sp3.border, 6, '9-slice border')
eq(sp3.text, 'Aria', 'the name') eq(sp3.color, P.PLATE_NAME, 'in gold')
eq(P.sampleSpec(nil), nil, 'no sample, no spec')

-- where the stage puts them: inside the stage, the character never moved (a stage layout is P.layout's)
local function inside(r, W, H) return r.x >= 0 and r.y >= 0 and r.x + r.w <= W and r.y + r.h <= H end
for _, st in ipairs({ { 318, 130 }, { 318, 211 }, { 204, 150 }, { 188, 130 }, { 400, 300 }, { 140, 130 } }) do
  for name, box in pairs({ plain = plain, winged = winged, mounted = mounted, wmount = wmount }) do
    local W, H = st[1], st[2]
    local tag = name .. ' ' .. W .. 'x' .. H
    local SL = P.layout(box, W, H)
    local before = SL.x .. ',' .. SL.y .. ',' .. SL.size .. ',' .. SL.scale
    local fr = P.figureRect(SL, box)
    eq(fr.right - fr.left, (box.right - box.left) * 2, 'the figure rect is the box at 2x: ' .. tag)
    -- a loot label 80 x 18 px over its bag
    local lp = P.labelPlace(SL, box, W, H, 80, 18)
    eq(inside({ x = lp.bag.x, y = lp.bag.y, w = lp.bag.size, h = lp.bag.size }, W, H), true, 'the bag is inside: ' .. tag)
    eq(inside({ x = lp.label.x, y = lp.label.y, w = 80, h = 18 }, W, H), true, 'the label is inside: ' .. tag)
    if lp.zone == 'right' then
      eq(lp.bag.x >= fr.right, true, 'the bag is right of the figure: ' .. tag)
      -- the label keeps clear of the figure when the stage has the room; else it stays inside the stage over its edge
      if fr.right + 2 + 80 <= W - P.PRINT_MARGIN then eq(lp.label.x >= fr.right, true, 'the label clear of it: ' .. tag) end
    elseif lp.zone == 'left' then
      eq(lp.bag.x + lp.bag.size <= fr.left, true, 'the bag is left of the figure: ' .. tag)
      if fr.left - 2 - 80 >= P.PRINT_MARGIN then eq(lp.label.x + 80 <= fr.left, true, 'the label clear of it: ' .. tag) end
    end
    eq(lp.bag.size >= 32, true, 'the bag keeps at least half a tile: ' .. tag)
    if W >= 318 then eq(lp.zone, 'right', 'room on the right in a wide stage: ' .. tag) eq(lp.bag.size, 64, 'a whole tile: ' .. tag) end
    eq(math.abs(lp.bag.y + lp.bag.size - (fr.tileY + SL.T)) <= 20, true, 'the bag stands on the figure\'s tile row (or is lifted into the stage): ' .. tag)
    -- a chat line 200 x 16 px, a plate 70 x 20 px
    local cp = P.linePlace(SL, box, W, H, math.min(200, W - 8), 16, true)
    eq(inside({ x = cp.x, y = cp.y, w = math.min(200, W - 8), h = 16 }, W, H), true, 'the chat line is inside: ' .. tag)
    local pp = P.linePlace(SL, box, W, H, 70, 20, false)
    eq(inside({ x = pp.x, y = pp.y, w = 70, h = 20 }, W, H), true, 'the plate is inside: ' .. tag)
    if cp.zone == 'above' then eq(cp.y + 16 <= fr.top, true, 'above the head: ' .. tag) end
    if cp.zone == 'bottom' then eq(cp.y >= fr.bottom, true, 'along the bottom, clear of the figure: ' .. tag) end
    if pp.zone == 'above' then eq(pp.y + 20 <= fr.top, true, 'the plate above the head: ' .. tag) end
    eq(pp.zone ~= 'bottom', true, 'a plate never goes below the figure: ' .. tag)
    eq(SL.x .. ',' .. SL.y .. ',' .. SL.size .. ',' .. SL.scale, before, 'placing a sample does not touch the layout: ' .. tag)
  end
end
-- a plain look in the Customise stage: the chat line above the head, the plate too, the label right of the feet
local cst = P.layout(plain, 318, 130)
eq(P.linePlace(cst, plain, 318, 130, 200, 16, true).zone, 'above', 'plain: the chat line above the head')
eq(P.labelPlace(cst, plain, 318, 130, 80, 18).zone, 'right', 'plain: the label right of the figure')
-- a tall figure in a short stage: no room above, a chat line goes over the head at the top (the bottom is taken by the mount)
local mst = P.layout(mounted, 318, 130)
eq(P.linePlace(mst, mounted, 318, 130, 200, 16, true).zone, 'over', 'a mounted look in a short stage: over the head')
eq(P.linePlace(mst, mounted, 318, 211 + 0, 200, 16, true).zone ~= nil, true, 'a zone is always found')
-- a taller stage: below the figure along the bottom
local tst = P.layout(plain, 318, 260)
eq(P.linePlace(tst, plain, 318, 260, 200, 16, true).zone, 'above', 'room above')
local sml = P.layout(winged, 318, 100)
eq(P.linePlace(sml, winged, 318, 100, 200, 16, true).zone == 'over' or P.linePlace(sml, winged, 318, 100, 200, 16, true).zone == 'bottom', true, 'a short stage')
-- an effects layout (a bundle with effects): the same functions work from the creature tile
local FXL = P.fxLayout(318, 130, -3, -0.5, 1.5, 1)
local fp = P.labelPlace(FXL, plain, 318, 130, 80, 18)
eq(inside({ x = fp.label.x, y = fp.label.y, w = 80, h = 18 }, 318, 130), true, 'effects layout: label inside')

-- capes are drawn from the back (O562)
eq(P.isCape(2569), true, 'first cape') eq(P.isCape(2657), true, 'last cape')
eq(P.isCape(2568), false, 'the last head accessory is no cape') eq(P.isCape(2658), false, 'a kit look is no cape')
eq(P.isCape(0), false, 'no aura') eq(P.isCape(nil), false, 'nil aura') eq(P.isCape('2600'), true, 'a number as text')
-- the range is the server's capes of pair 33
do
  local f = io.open('server/data/lib/chaos_pack33_cosmetics.lua', 'r')
  eq(f ~= nil, true, 'pack33 cosmetics file (run from the repo root)')
  local text = f:read('*a')
  f:close()
  local capes = text:match('M%.capes = (%b{})')
  local lo, hi, count = 1e9, 0, 0
  for look in capes:gmatch('look = (%d+)') do
    look = tonumber(look)
    lo, hi, count = math.min(lo, look), math.max(hi, look), count + 1
  end
  eq(lo, P.CAPE_FIRST, 'cape range starts at the server table') eq(hi, P.CAPE_LAST, 'cape range ends at the server table')
  eq(count, P.CAPE_LAST - P.CAPE_FIRST + 1, 'no gap in the capes')
  local heads = text:match('M%.heads = (%b{})')
  local hmax = 0
  for look in heads:gmatch('look = (%d+)') do hmax = math.max(hmax, tonumber(look)) end
  eq(hmax < P.CAPE_FIRST, true, 'heads stay below the capes')
end
eq(P.shownDirection({ aura = 2600 }, P.SOUTH, false), P.NORTH, 'a cape faces north')
eq(P.shownDirection({ aura = 2600 }, P.EAST, nil), P.NORTH, 'a cape faces north whatever dir')
eq(P.shownDirection({ aura = 2600 }, P.EAST, true), P.EAST, 'turned by hand: the hand wins')
eq(P.shownDirection({ aura = 1511 }, P.SOUTH, false), P.SOUTH, 'a head aura keeps the direction')
eq(P.shownDirection({ aura = 0 }, P.WEST, false), P.WEST, 'no aura keeps the direction')
eq(P.shownDirection(nil, P.EAST, false), P.EAST, 'no outfit keeps the direction')
local st = { dir = P.SOUTH }
local cape, plain = { aura = 2600 }, { aura = 0 }
eq(P.face(st, plain), P.SOUTH, 'plain: south') eq(P.face(st, cape), P.NORTH, 'cape: north')
eq(P.face(st, plain), P.SOUTH, 'plain again: south')
-- a turn button on a cape: from the north shown, one step clockwise = east, and it stays
P.face(st, cape)
eq(P.turnBy(st, cape, 1), P.EAST, 'turn from the back goes east') eq(st.manual, true, 'manual')
eq(P.face(st, cape), P.EAST, 'the hand turn stays on the cape')
eq(P.face(st, { aura = 2601 }), P.EAST, 'another cape keeps the hand turn')
eq(P.face(st, plain), P.EAST, 'leaving the cape keeps the direction turned to')
eq(st.manual, false, 'the manual turn ends when the cape goes')
eq(P.face(st, cape), P.NORTH, 'a cape again: the back')
-- a turn on a plain look is the old turn
local st2 = { dir = P.SOUTH }
P.face(st2, plain)
eq(P.turnBy(st2, plain, 1), P.WEST, 'plain turn: south -> west')
-- a dissolve kill effect (O563): the row's mode and tint reach the option; the plain effect stays in `play`
local dv = P.fromPlayRow({ kind = 'killfx', play = { { b = { id = 468 } } }, dissolve = 'sand', tint = 4 })
eq(dv.dissolve.m, 'sand', 'dissolve mode') eq(dv.dissolve.t, 4, 'dissolve tint') eq(dv.killfx, true, 'dissolve row is a kill scene')
eq(P.fromPlayRow({ kind = 'killfx', play = { { b = { id = 468 } } } }).dissolve, nil, 'a plain kill effect has no dissolve')
eq(P.fromPlayRow({ kind = 'killfx', play = { { b = { id = 468 } } }, dissolve = 'Sand!' }).dissolve, nil, 'a bad mode name is dropped')
eq(P.fromPlayRow({ kind = 'killfx', play = { { b = { id = 468 } } }, dissolve = 'ash', tint = 99 }).dissolve.t, 7, 'tint capped')
eq(P.dissolveOf(nil), nil, 'no row')
local sd = P.fromStoreLook({ kind = 'effects', killfx = true, play = { { b = { id = 468 } } }, dissolve = 'burn', tint = 2 })
eq(sd.dissolve.m, 'burn', 'a store offer carries the dissolve') eq(sd.dissolve.t, 2, 'store tint')

-- a kill scene centres the monster, not the monster plus its effect (O715, owner 2026-11-22: "o monstro nao esta centralizado")
do
  local scene = P.sceneOf({ killfx = true })
  local troll = { left = 4, top = 2, right = 28, bottom = 32 } -- a stock look's box in sprite px from its tile's top left
  local boxes = { target = troll }
  local bigSizes = { [468] = { 3, 3, 16, 16 }, [469] = { 1, 5, 0, 0 } }
  local function bigOf(sp) local z = bigSizes[sp.id] return z[1], z[2], z[3], z[4] end
  for _, play in ipairs({ { { b = { id = 468 } } }, { { b = { id = 469 } } }, {} }) do
    for _, dim in ipairs({ { 188, 240 }, { 318, 130 }, { 240, 240 } }) do
      local W, H = dim[1], dim[2]
      local ox0, oy0, ox1, oy1 = P.fxExtent(play, bigOf, scene, boxes)
      local old = P.fxLayout(W, H, ox0, oy0, ox1, oy1)
      local x0, y0, x1, y1 = P.killExtent(ox0, oy0, ox1, oy1, scene, troll)
      local L = P.fxLayout(W, H, x0, y0, x1, y1)
      local cx = L.tileX + (troll.left + troll.right) / 2 * L.T / 32 -- the monster's middle on the stage
      local cy = L.tileY + (troll.top + troll.bottom) / 2 * L.T / 32
      eq(math.abs(cx - W / 2) <= 1.5, true, 'the monster is centred across a ' .. W .. ' x ' .. H .. ' stage (' .. cx .. ')')
      eq(math.abs(cy - H / 2) <= 1.5, true, 'and up and down (' .. cy .. ')')
      -- the whole effect still fits the stage
      local smallest = L.scale == P.FX_SCALES[#P.FX_SCALES] -- a stage too small even for the smallest scale clips, as before
      eq(smallest or (L.tileX + x0 * L.T >= -1 and L.tileX + x1 * L.T <= W + 1), true, 'the effect fits across')
      eq(smallest or (L.tileY + y0 * L.T >= -1 and L.tileY + y1 * L.T <= H + 1), true, 'and up and down')
      if #play > 0 then
        local ocx = old.tileX + (troll.left + troll.right) / 2 * old.T / 32
        local ocy = old.tileY + (troll.top + troll.bottom) / 2 * old.T / 32
        eq(math.abs(ocx - W / 2) > 1.5 or math.abs(ocy - H / 2) > 1.5, true, 'before the fix the monster stood off the middle (' .. W .. ' x ' .. H .. ')')
      end
    end
  end
  eq(select(1, P.killExtent(-1, -1, 1, 1, { kill = false }, troll)), -1, 'a spell scene keeps its extent')
  eq(select(1, P.killExtent(nil, nil, nil, nil, scene, troll)), nil, 'no extent, none made')
end

-- V41 (seen in a client): compact controls for a short window (the Customise window at 1280 x 720)
do
  local widths = { 22 + 79 + 2, 22 + 33 + 2, 22 + 89 + 2 } -- Turn slowly, Walk, Simple figure in the panel's font
  eq(P.compactFits(widths, 318), true, 'the three boxes fit across the Customise panel (318 px)')
  eq(P.compactFits(widths, 250), false, 'not across 250 px: the panel keeps the full form')
  eq(P.compactFits({}, 318), false, 'no boxes, nothing to fit')
  -- fifth review 2026-12-10: the Wardrobe's look column (287 px) and the kit's text offset 24 (chaos_kit.otui)
  local kit = { 24 + 74 + 2, 24 + 29 + 2, 24 + 88 + 2 }
  eq(P.compactFits(kit, 287), false, 'the Wardrobe column: not at the wide gap (289 px)')
  eq(P.compactGap(kit, 287), P.COMPACT_GAP_MIN, 'the Wardrobe column: compact at the narrow gap')
  eq(P.compactGap(widths, 318), P.COMPACT_GAP, 'the Customise panel keeps the wide gap')
  eq(P.compactGap(kit, 270), nil, 'too narrow at either gap: the full form')
  eq(P.compactGap({}, 318), nil, 'no boxes')
  eq(P.controlsHeight(false, false), P.CONTROLS_FULL, 'full form: the style height')
  eq(P.CONTROLS_FULL, 106, 'the style height of lookpreview.otui controls')
  eq(P.controlsHeight(true, false), 44, 'compact: the turn row and one row of boxes')
  eq(P.controlsHeight(true, true), 64, 'and the Compare box under them when it shows')
  eq(P.CONTROLS_FULL - P.controlsHeight(true, false) >= 60, true, 'the stage gains 60 px or more')
  local f = io.open('client/overlay/modules/game_lookpreview/lookpreview.otui') or io.open('lookpreview.otui')
  if f then
    local otui = f:read('*a') f:close()
    local controls = otui:match('id: controls.-height: (%d+)')
    eq(tonumber(controls), P.CONTROLS_FULL, 'the .otui controls height is P.CONTROLS_FULL')
  end
end

-- orbiting auras (O927): drawn round the figure, the figure unchanged
do
  local oo, ol, on = P.compose('own', own, { kind = 'orbit', art = 'ember' })
  eq(on, nil, 'an orbit needs no note') eq(ol, nil, 'no outline') eq(oo.type, own.type, 'the character itself')
  eq(P.showable({ kind = 'orbit', art = 'ember' }), true, 'an orbit is shown')
  eq(P.orbitOf({ kind = 'orbit', art = 'ember' }), 'ember', 'orbit art')
  eq(P.orbitOf({ kind = 'bundle', parts = { { kind = 'outfit', look = 2 }, { kind = 'orbit', art = 'star' } } }), 'star', 'in a bundle')
  eq(P.orbitOf({ kind = 'orbit', art = '../x' }), nil, 'a path is no art')
  eq(P.orbitOf({ kind = 'orbit', art = 'galaxy' }), 'galaxy', 'a particle aura (second set)')
  eq(P.fromStoreLook({ kind = 'orbit', art = 'rune' }).art, 'rune', 'store look')
  eq(P.fromCosmeticRow({ kind = 'orbit', id = 910, art = 'rune' }).kind, 'orbit', 'cosmetic row')
  eq(P.fromCosmeticRow({ kind = 'orbit', id = 0 }), nil, 'the default row')
  local ox, oy, os = P.orbitRect({ T = 64, tileX = 100, tileY = 80 })
  eq(ox, 100 + 32 - 64, 'orbit x: centred on the tile') eq(oy, 80 + 32 - 64, 'orbit y') eq(os, 128, 'two tiles')
end

print('lookpreview_core_test: ' .. n .. ' checks OK')
