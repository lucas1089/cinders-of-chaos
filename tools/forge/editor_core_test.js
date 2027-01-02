/* The rules and generators of the Forge map editor, without a page. Run: node tools/forge/editor_core_test.js CATALOG.json
   (forge_test.py writes the catalogue from the repository's own brushes and runs this). */
'use strict';
const assert = require('assert');
const fs = require('fs');
const C = require('./static/editor_core.js');
const G = require('./static/editor_gen.js');
require('./static/editor_shape.js');
require('./static/editor_kinds.js');
const N = require('./static/editor_region.js');
const K = require('./static/editor_learned.js');
const M = require('./static/editor_build.js');
const A = require('./static/editor_aid_rules.js');
const Q = require('./static/pixel_piece.js');
K.setModel(JSON.parse(fs.readFileSync(__dirname + '/data/map_model.json', 'utf8')));
const argv = process.argv.slice(2).filter((a) => !/^--/.test(a));
const raw = JSON.parse(fs.readFileSync(argv[0], 'utf8'));
const cat = new C.Catalog(raw);
if (argv[2]) for (const [id, f] of Object.entries(JSON.parse(fs.readFileSync(argv[2], 'utf8')))) cat.learn(Number(id), f); // the real items of a server and client
else for (const t of Object.values(G.THEMES)) for (const [id] of cat.grounds[t.water].items) if (!cat.facts.has(id)) cat.learn(id, { o: 0, b: 1 }); // items.otb: no theme's water can be walked
const { key, unkey } = C;
let n = 0;
let bad = 0;
// `--part I/N` runs one share of the tests: the caller starts the shares side by side
const part = (process.argv.find((a) => /^--part=/.test(a)) || '--part=0/1').slice(7).split('/').map(Number);
let nth = 0;
const test = (name, fn) => { if (nth++ % part[1] !== part[0]) return; try { fn(); n++; } catch (e) { bad++; console.error('FAIL ' + name + ': ' + e.message); } };
const world = (w, h, name, z) => { const m = new C.World(), tx = new C.Tx(m, cat); C.paintGround(tx, C.rectKeys(0, 0, w - 1, h - 1, z === undefined ? 7 : z), name, {}, C.rng(1)); tx.commit(); return m; };
const lush = 'cinders thick lush grass', sand = 'cinders fine sand';

test('edges and walls answer like the area generator', () => {
  const lua = argv[1] ? JSON.parse(fs.readFileSync(argv[1], 'utf8')) : null;
  for (let m = 0; m < 256; m++) { const bits = Array.from({ length: 8 }, (_, i) => !!(m & (1 << i))); if (lua) { assert.strictEqual(C.borderPieces(...bits).join(), lua.border[m]); assert.strictEqual(C.shorePieces(...bits).join(), lua.shore[m]); } }
  for (let m = 0; m < 16; m++) { const p = C.wallPiece(!!(m & 1), !!(m & 2), !!(m & 4), !!(m & 8)); assert.ok(C.WALL_KINDS.includes(p)); if (lua) assert.strictEqual(p, lua.wall[m]); }
});
test('a painted ground lays its edge on the lower neighbour and takes it back', () => {
  const m = world(12, 12, sand), tx = new C.Tx(m, cat);
  C.paintGround(tx, C.rectKeys(4, 4, 7, 7, 7), lush, {}, C.rng(2));
  const ch = tx.commit(), set = cat.borders.cinders_lush_grass;
  assert.ok(m.get(5, 3, 7)[2].includes(set[C.SLOTS.indexOf('s')]));
  assert.ok(m.get(3, 3, 7)[2].includes(set[C.SLOTS.indexOf('cse')]));
  assert.ok(ch.every(([x, y]) => x > 2 && x < 9 && y > 2 && y < 9));
  const back = new C.Tx(m, cat);
  C.paintGround(back, C.rectKeys(4, 4, 7, 7, 7), sand, {}, C.rng(3)); back.commit();
  for (const k of C.rectKeys(0, 0, 11, 11, 7)) assert.strictEqual(m.get(...unkey(k))[2].length, 1);
});
test('a cliff over water keeps its rim, low land its beach', () => {
  const m = world(12, 12, 'water_deep'), tx = new C.Tx(m, cat); C.paintGround(tx, C.rectKeys(4, 4, 7, 7, 7), 'mountain', {}, C.rng(1)); C.paintGround(tx, C.rectKeys(0, 0, 1, 1, 7), lush, {}, C.rng(1)); tx.commit();
  assert.ok(m.get(5, 8, 7)[2].some((i) => [cat.borders.gravel[C.SLOTS.indexOf('n')]].flat(3).includes(i)));
  const beach = new Set(Object.values(cat.shore)); assert.ok(!m.get(5, 8, 7)[2].some((i) => beach.has(i))); assert.ok(m.get(2, 0, 7)[2].some((i) => beach.has(i)));
});
test('two grounds the owner joined have no edge between them', () => {
  const lone = new C.Catalog(Object.assign({}, raw, { library: { quiet: [[sand, lush]] } })), m = new C.World(), tx = new C.Tx(m, lone); C.paintGround(tx, C.rectKeys(0, 0, 19, 19, 7), lush, {}, C.rng(1)); C.paintGround(tx, C.rectKeys(5, 5, 9, 9, 7), sand, {}, C.rng(1));
  assert.ok(C.rectKeys(0, 0, 19, 19, 7).every((k) => tx.get(...unkey(k))[2].length === 1)); C.paintGround(tx, C.rectKeys(12, 5, 14, 9, 7), 'cinders fresh snow', {}, C.rng(1)); assert.ok(C.rectKeys(0, 0, 19, 19, 7).some((k) => tx.get(...unkey(k))[2].length > 1));
});
test('edge modes: outer only, off, hand drawn edges kept', () => {
  const m = world(12, 12, sand), tx = new C.Tx(m, cat);
  C.paintGround(tx, C.rectKeys(4, 4, 7, 7, 7), lush, { mode: 'inner' }, C.rng(2)); tx.commit();
  assert.strictEqual(m.get(5, 3, 7)[2].length, 1);
  const t2 = new C.Tx(m, cat); C.drawEdge(t2, C.rectKeys(1, 1, 2, 2, 7), 'gravel', false); t2.commit();
  assert.ok(m.get(1, 3, 7)[2].length === 2);
  const t3 = new C.Tx(m, cat); C.borderize(t3, [key(1, 2, 7)], { replaceManual: false }); t3.commit();
  assert.ok(m.get(0, 3, 7)[2].length === 2);
  const t4 = new C.Tx(m, cat); C.borderize(t4, [key(1, 2, 7)], {}); t4.commit();
  assert.ok(m.get(0, 3, 7)[2].length === 1);
});
test('walls take the piece their place asks for, a door stands in the run', () => {
  const m = world(12, 12, sand), tx = new C.Tx(m, cat), r = C.rng(1);
  const ring = C.rectKeys(2, 2, 7, 7, 7).filter((k) => { const [x, y] = unkey(k); return x === 2 || x === 7 || y === 2 || y === 7; });
  C.paintWall(tx, ring, 'ruin', r); C.placeDoor(tx, key(4, 7, 7), r); tx.commit();
  const at = (x, y) => cat.wallAt(m.get(x, y, 7)).kind;
  assert.deepStrictEqual([at(2, 2), at(4, 2), at(2, 4), at(7, 7), at(4, 7)], ['pole', 'horizontal', 'vertical', 'corner', 'door']);
  assert.ok(m.get(4, 7, 7)[2].includes(cat.pieces.door_h));
  const t2 = new C.Tx(m, cat); assert.strictEqual(C.replaceIn(t2, ring, { wall: 'ruin' }, { wall: 'darkstone' }, r), ring.length - 1); t2.commit();
  assert.strictEqual(cat.wallAt(m.get(4, 2, 7)).name, 'darkstone'); assert.strictEqual(at(4, 7), 'door');
});
test('paint mask, locked tiles and undo', () => {
  const m = world(8, 8, sand), before = JSON.stringify([...m.chunks]), tx = new C.Tx(m, cat, '', (x) => x < 4);
  C.paintGround(tx, C.rectKeys(2, 2, 5, 5, 7), lush, {}, C.rng(1)); assert.ok(tx.refused > 0);
  const ch = tx.commit(); assert.ok(ch.length && ch.every((c) => c[0] < 4));
  for (const [x, y, z, b] of ch) m.set(x, y, z, b);
  assert.strictEqual(JSON.stringify([...m.chunks]), before);
});
test('wand, bucket and shares', () => {
  const m = world(20, 20, sand), tx = new C.Tx(m, cat); C.paintGround(tx, C.rectKeys(5, 5, 9, 9, 7), lush, {}, C.rng(1)); tx.commit();
  assert.strictEqual(C.wand(m, cat, 6, 6, 7, 'ground', 1).keys.length, 25); assert.strictEqual(C.wand(m, cat, 6, 6, 7, 'ground', 0.4).keys.length, 10);
  assert.ok(C.flood(m, 0, 0, 7, (t) => !!t, 50).open);
});
test('fill by example uses only what the frame shows, and joins it', () => {
  const m = world(30, 30, sand), tx = new C.Tx(m, cat); C.paintGround(tx, C.rectKeys(0, 0, 29, 12, 7), lush, {}, C.rng(1));
  const hole = C.rectKeys(10, 8, 18, 17, 7); for (const k of hole) tx.set(...unkey(k), null); tx.commit();
  const t2 = new C.Tx(m, cat); assert.strictEqual(C.wfcFill(t2, hole, 5), hole.length); t2.commit();
  const names = new Set(hole.map((k) => cat.groundName(m.get(...unkey(k))))); assert.ok([...names].every((g) => g === lush || g === sand)); assert.strictEqual(names.size, 2);
});
test('smoothing, erosion, patches keep the ground kinds', () => {
  for (const style of ['classico', 'organico', 'selvagem']) {
    const m = world(30, 30, sand), tx = new C.Tx(m, cat); C.paintGround(tx, C.rectKeys(8, 8, 21, 21, 7), lush, {}, C.rng(1)); tx.commit();
    const t = new C.Tx(m, cat); C.smoothEdges(t, C.rectKeys(4, 4, 25, 25, 7), style, 0.6, 3); t.commit();
    const c = C.rectKeys(0, 0, 29, 29, 7).filter((k) => cat.groundName(m.get(...unkey(k))) === lush).length; assert.ok(c > 120 && c < 280, style + ' ' + c);
  }
  const m = world(30, 30, sand), t0 = new C.Tx(m, cat); C.paintGround(t0, C.rectKeys(8, 8, 21, 21, 7), lush, {}, C.rng(1)); t0.commit();
  const e = new C.Tx(m, cat); assert.ok(C.erode(e, C.rectKeys(8, 8, 21, 21, 7), 0.5, 4) > 5); e.commit();
  const p = new C.Tx(m, cat), got = C.patches(p, C.rectKeys(0, 0, 29, 29, 7), 'cinders loam', 0.2, 4); assert.ok(got > 40); p.commit();
  assert.notStrictEqual(cat.groundName(m.get(0, 0, 7)), 'cinders loam');
});
test('a clip turned four times is itself; its walls and edges fit after a turn', () => {
  const m = world(12, 12, sand), tx = new C.Tx(m, cat); C.paintWall(tx, C.rectKeys(2, 2, 7, 2, 7), 'ruin', C.rng(1)); tx.commit();
  let clip = C.copyKeys(m, C.rectKeys(2, 2, 7, 4, 7)); const first = JSON.stringify(clip.tiles.slice().sort());
  const once = C.rotateClip(clip); assert.deepStrictEqual([once.w, once.h], [3, 6]);
  clip = C.rotateClip(C.rotateClip(C.rotateClip(once))); assert.strictEqual(JSON.stringify(clip.tiles.slice().sort()), first);
  const t = new C.Tx(m, cat); C.pasteClip(t, once, 5, 5, 7); t.commit(); assert.strictEqual(cat.wallAt(m.get(7, 7, 7)).kind, 'vertical');
});
test('a turn or a move of a selection is whole or not at all, with its creatures', () => {
  const at = (m, x, y) => m.get(x, y, 7)[2].slice(-1)[0], rat = [{ x: 9, y: 9, z: 7, r: 9, m: [['Rat', -7, -6, 60, 0, 2], ['Bat', 0, 0, 60, 0, 1]] }], keys = C.rectKeys(2, 2, 5, 3, 7);
  const make = () => { const m = world(14, 14, sand), t = new C.Tx(m, cat); C.placeThing(t, 5, 2, 7, 1950, true); t.commit(); return m; };
  let m = make(), t = new C.Tx(m, cat), got = C.turnSel(t, keys, false, rat, C.EDGE); assert.ok(/giro cobriria/.test(got.why)); assert.strictEqual(t.commit().length, 0);
  m = make(); t = new C.Tx(m, cat); C.rectKeys(2, 4, 3, 5, 7).forEach((k) => t.set(...unkey(k), null)); t.commit(); t = new C.Tx(m, cat); got = C.turnSel(t, keys, false, rat, {}); t.commit(); assert.strictEqual(at(m, 3, 5), 1950); assert.strictEqual(m.get(5, 3, 7), null);
  assert.deepStrictEqual(got.spawns.map((s) => [s.x + s.m[0][1], s.y + s.m[0][2], s.m[0][0], s.m[0][5]]), [[9, 9, 'Bat', 1], [2, 2, 'Rat', 3]]); assert.deepStrictEqual(rat[0].m.length, 2);
  m = make(); t = new C.Tx(m, cat); got = C.turnSel(t, keys, true, [{ x: 3, y: 2, z: 7, r: 2, m: [['Rat', 1, 0, 60, 0, 1]] }], {}); t.commit(); assert.strictEqual(at(m, 2, 2), 1950); assert.deepStrictEqual([got.spawns[0].x, got.spawns[0].m[0][1], got.spawns[0].m[0][5]], [4, -1, 3]);
  m = make(); t = new C.Tx(m, cat, '', (x) => x !== 9); assert.ok(/trancada/.test(C.moveSel(t, keys, 4, 0, rat, {}).why)); assert.strictEqual(t.commit().length, 0); assert.ok(C.moveSel(new C.Tx(m, cat), keys, -3, 0, rat, {}).why); assert.ok(C.moveSel(new C.Tx(m, cat), keys, 65531, 0, rat, {}).why);
  t = new C.Tx(m, cat); got = C.moveSel(t, keys, 1, 0, rat, {}); t.commit(); assert.strictEqual(at(m, 6, 2), 1950); assert.strictEqual(m.get(2, 2, 7), null); assert.strictEqual(got.keys.length, 8);
  const [taken, left] = C.splitSpawns(rat, (x) => x < 6); assert.deepStrictEqual([taken[0].x, taken[0].y, taken[0].r, taken[0].m[0].slice(1, 3)], [2, 3, 1, [0, 0]]); assert.deepStrictEqual(left[0].m.map((q) => q[0]), ['Bat']); assert.deepStrictEqual(C.splitSpawns(rat, () => false), [[], rat]);
  let clip = { w: 4, h: 2, from: [0, 0, 7], tiles: [], spawns: [{ x: 1, y: 1, z: 0, r: 2, m: [['Rat', 1, 0, 60, 0, 1]] }] }; const was = JSON.stringify(clip.spawns); for (let i = 0; i < 4; i++) clip = C.rotateClip(clip); assert.strictEqual(JSON.stringify(clip.spawns).replace(/-0/g, '0'), was);
});
test('the fields of an item keep what they do not show, and refuse a place off the map', () => {
  const bag = { i: 1987, a: 77, c: [{ i: 2148, n: 50 }] }, letter = { i: 1950, u: 9, t: 'carta', n: 3 }, bag2 = { i: 1987, a: 78 }, old = [bag, letter, bag2, 2160];
  assert.strictEqual(C.contentsText(old), '1987*, 1950:3*, 1987*, 2160'); assert.deepStrictEqual(C.contentsOf(old, C.contentsText(old)), old); assert.deepStrictEqual(C.contentsOf(old, '1987*, 1950, 1987, 2160:5'), [bag, { i: 1950, u: 9, t: 'carta' }, bag2, { i: 2160, n: 5 }]);
  assert.deepStrictEqual(C.contentsOf(old, '1950:3, 1987, 1987, 1987'), [letter, bag, bag2, 1987]); assert.deepStrictEqual(C.contentsOf(undefined, 'x, 70000, 2148:999'), [{ i: 2148, n: 255 }]); assert.deepStrictEqual(C.contentsOf(old, ''), []);
  assert.strictEqual(C.placeOf(' '), null); assert.deepStrictEqual(C.placeOf('10, 65535, 15'), [10, 65535, 15]); for (const bad of ['10, 10, 70', '70000, 1, 7', '1, -2, 7', '1, 2', 'a']) assert.throws(() => C.placeOf(bad), /andar de 0 a 15/);
});
test('tidying keeps every thing and a way through', () => {
  for (const pattern of ['trilha', 'clareira', 'sala', 'corredor', 'natural', 'tatico']) for (let s = 1; s < 6; s++) {
    const m = world(24, 16, lush), tx = new C.Tx(m, cat), keys = C.rectKeys(0, 0, 23, 15, 7); C.paintDoodad(tx, keys, ['boulders', 'grass_tufts'], C.rng(s), 0.25); tx.commit();
    const count = () => keys.reduce((a, k) => a + m.get(...unkey(k))[2].length, 0), had = count(), t = new C.Tx(m, cat), res = C.organize(t, keys, pattern, s); t.commit();
    assert.strictEqual(count(), had - res.left); assert.ok(res.left < 12, pattern + res.left);
    const open = keys.filter((k) => cat.walkable(m.get(...unkey(k)))); assert.ok(res.way.every((k) => cat.walkable(m.get(...unkey(k)))));
    const seen = C.reach((x, y, z) => m.get(x, y, z), cat, res.way[0]); assert.ok(open.filter((k) => !seen.has(k)).length <= 2, pattern + s);
  }
});
test('a decoration stands the way its owner set', () => {
  const lib = cat.raw.library, name = 'boulders', on = (t) => t && t[2].some((i) => cat.doodadOf.get(C.idOf(i)) === name);
  const lay = (p, keys) => { cat.raw.library = Object.assign({}, lib, { placing: { [name]: p } }); const m = world(24, 24, lush), tx = new C.Tx(m, cat); C.paintWall(tx, C.rectKeys(12, 4, 12, 18, 7), Object.keys(cat.walls)[0], C.rng(1)); C.paintDoodad(tx, keys || C.rectKeys(0, 0, 23, 23, 7), [name], C.rng(3), 1); tx.commit(); const out = []; for (let y = 0; y < 24; y++) for (let x = 0; x < 24; x++) if (on(m.get(x, y, 7))) out.push([x, y]); return out; };
  try {
    const wall = lay({ where: 'wall' }); assert.ok(wall.length && wall.every(([x, y]) => Math.abs(x - 12) <= 1 && y >= 3 && y <= 19));
    const open = lay({ where: 'open' }); assert.ok(open.length && open.every(([x, y]) => Math.abs(x - 12) > 1 || y < 3 || y > 19));
    const gap = lay({ gap: 3 }); assert.ok(gap.length > 8); gap.forEach(([x, y], i) => gap.forEach(([a, b], j) => assert.ok(i === j || Math.max(Math.abs(x - a), Math.abs(y - b)) > 3)));
    const group = lay({ group: 8 }), all = lay({}); assert.ok(group.length > 10 && group.length < all.length * 0.8); assert.deepEqual(group, lay({ group: 8 }), 'the patches stay put between strokes');
    assert.equal(lay({ where: 'wall' }, [C.key(2, 2, 7)]).length, 1, 'one tile by hand is never refused');
  } finally { cat.raw.library = lib; }
});
test('scenario words in both languages, unknown words named, seeds repeat', () => {
  const s = C.parseScenario(cat, 'Floresta com rio e uma estrada nível 80 xablau'); assert.deepStrictEqual(s.concepts.map((c) => c.key), ['forest', 'river', 'road']); assert.strictEqual(s.level, 80); assert.deepStrictEqual(s.unknown, ['xablau']);
  const run = (seed) => { const m = new C.World(), tx = new C.Tx(m, cat); C.scenario(tx, C.rectKeys(0, 0, 39, 39, 7), s, seed); return JSON.stringify(tx.commit()); };
  assert.strictEqual(run(4), run(4)); assert.notStrictEqual(run(4), run(5));
  const m = world(20, 20, lush), tx = new C.Tx(m, cat); C.paintDoodad(tx, C.rectKeys(0, 0, 19, 19, 7), ['boulders'], C.rng(1), 0.1); tx.commit();
  const c = C.captureConcept(m, cat, C.rectKeys(0, 0, 19, 19, 7), 'meu bosque'); assert.ok(c.decor[0].density > 0.01 && c.decor[0].block);
  cat.concepts.unshift(c); assert.strictEqual(C.parseScenario(cat, 'meu bosque com rio').concepts[0], c); cat.concepts.shift();
});
test('themes and doodads name brushes that exist', () => { for (const [k, t] of Object.entries(G.THEMES)) { for (const f of ['floor', 'alt', 'rock', 'path', 'water', 'garden']) assert.ok(cat.grounds[t[f]], k + '.' + f + ' ' + t[f]); assert.ok(cat.walls[t.wall], k + ' ' + t.wall); assert.ok(raw.kits[t.kit], k + ' ' + t.kit); } });

/** everything open on the map is reached from the first open tile, over holes, ladders and stairs too */
function allReached(m, keys, label, least) {
  const pc = cat.pieces, has = (x, y, z, id) => { const t = m.get(x, y, z); return !!t && t[2].some((i) => C.idOf(i) === id); };
  const open = keys.filter((k) => cat.walkable(m.get(...unkey(k)), true)), get = (x, y, z) => m.get(x, y, z), seen = new Set(), todo = [open[0]];
  assert.ok(open.length > (least || 20), label + ' open ' + open.length);
  while (todo.length) {
    const s = todo.pop(); if (seen.has(s)) continue;
    for (const k of C.reach(get, cat, s)) {
      if (seen.has(k)) continue; seen.add(k); const [x, y, z] = unkey(k);
      if (has(x, y, z, pc.hole)) { assert.ok(cat.walkable(get(x, y, z + 1), true), label + ' hole lands on nothing'); todo.push(key(x, y, z + 1)); }
      if (has(x, y, z, pc.ladder)) { assert.ok(cat.walkable(get(x, y + 1, z - 1), true), label + ' ladder comes out on nothing'); todo.push(key(x, y + 1, z - 1)); }
      if (has(x, y, z, pc.stairs_up_n)) { assert.ok(cat.walkable(get(x, y - 1, z - 1), true), label + ' stairs lead nowhere'); todo.push(key(x, y - 1, z - 1)); }
      if (has(x, y, z, pc.stairs_top)) { assert.ok(cat.walkable(get(x, y + 1, z + 1), true), label + ' stairs down'); todo.push(key(x, y + 1, z + 1)); }
    }
  }
  const lost = open.filter((k) => !seen.has(k)); assert.ok(lost.length === 0, `${label}: ${lost.length} of ${open.length} not reached, first ${unkey(lost[0] || 0)}`);
}
for (const kind of Object.keys(G.KINDS)) for (const [w, h] of [[40, 40], [64, 44]]) test(`generator ${kind} ${w}`, () => {
  for (let s = 1; s < 9; s++) {
    const run = () => { const m = new C.World(), tx = new C.Tx(m, cat), p = G.make(kind, w, h, s, { floors: 1 + (s % 3) }), got = G.paintPlan(tx, p, 100, 100, 7, Object.keys(G.THEMES)[s % 15], s, { monsters: ['Rat', 'Bat'] }); return [m, tx.commit(), got, p]; };
    const [m, ch, got] = run(), label = `${kind} ${w}x${h} seed ${s}`;
    if (s === 1) assert.strictEqual(JSON.stringify(run()[1]), JSON.stringify(ch));
    assert.ok(ch.every(([x, y]) => x >= 100 && y >= 100 && x < 100 + w && y < 100 + h), label);
    if (!G.KINDS[kind].bare) allReached(m, ch.map((c) => key(c[0], c[1], c[2])), label);
    for (const q of got.spawns) for (const c of q.m) assert.ok(cat.walkable(m.get(q.x + c[1], q.y + c[2], q.z)), label + ' spawn');
    if (kind === 'hunt') assert.ok(got.spawns.reduce((a, q) => a + q.m.length, 0) > 8, label);
    if (kind === 'cidade' || kind === 'vila') { assert.strictEqual(got.towns.length, 1, label); assert.ok(cat.walkable(m.get(...got.towns[0])), label + ' temple'); if (w > 50) assert.ok(got.houses.length, label); for (const q of got.houses) assert.ok(cat.walkable(m.get(...q.entry)), label + ' house entry'); }
  }
});
for (const kind of Object.keys(G.KINDS)) test(kind + ' takes any size from 5 x 5 up', () => {
  for (const [w, h] of [[5, 5], [6, 11], [12, 7], [14, 14], [19, 23]]) for (let s = 1; s < 4; s++) {
    const m = new C.World(), tx = new C.Tx(m, cat), p = G.make(kind, w, h, s, {}), got = G.paintPlan(tx, p, 50, 50, 7, Object.keys(G.THEMES)[s % 15], s, { monsters: ['Rat'] }), ch = tx.commit(), label = `${kind} ${w}x${h} seed ${s}`;
    assert.ok(ch.every(([x, y]) => x >= 50 && y >= 50 && x < 50 + w && y < 50 + h), label); assert.ok(p.floors.some((f) => f.some((c) => G.OPEN.has(c))), label + ' nothing open');
    if (!G.KINDS[kind].bare && w > 13) allReached(m, ch.map((c) => key(c[0], c[1], c[2])), label, 8);
    for (const q of got.spawns) for (const c of q.m) assert.ok(cat.walkable(m.get(q.x + c[1], q.y + c[2], q.z)), label + ' spawn');
  }
});
test('a whole region: water, rock with a top, trails, caves, all of it reached, and its dials', () => {
  const share = (p, v) => p.floors[1].filter((c) => c === v).length / (p.w * p.h); let tops = 0, mouths = 0, over = 0;
  for (let s = 1; s < 9; s++) {
    const [w, h] = s % 2 ? [110, 84] : [72, 120], m = new C.World(), tx = new C.Tx(m, cat), p = G.make('regiao', w, h, s, {}), got = G.paintPlan(tx, p, 100, 100, 6, Object.keys(G.THEMES)[(s * 2) % 15], s, { monsters: ['Rat'] }), label = 'regiao seed ' + s;
    allReached(m, tx.commit().map((c) => key(c[0], c[1], c[2])), label); assert.strictEqual(G.regions(p, 1).length, 1, label);
    assert.ok(share(p, G.WATER) > 0.03 && share(p, G.PATH) > 0.02 && share(p, G.ROCK) < 0.5 && share(p, G.GARDEN) > 0.3, label); assert.ok(p.open(p.entry[0], p.entry[1], 1), label);
    tops += p.links.filter((l) => l.d < 0).length; mouths += p.links.filter((l) => l.d > 0).length; over += p.crossings.length; assert.ok(got.spawns.length > 5, label);
  }
  assert.ok(tops > 4 && mouths > 8 && over > 8, [tops, mouths, over].join());
  const none = Object.fromEntries(N.DIALS.map(([k]) => [k, 0])), flat = G.make('regiao', 80, 80, 3, { region: none }); assert.strictEqual(share(flat, G.WATER) + share(flat, G.ROCK), 0); assert.strictEqual(flat.links.length, 0);
  const dial = (k, v, c) => share(G.make('regiao', 90, 90, 4, { region: Object.assign({}, none, { [k]: v }) }), c); assert.ok(dial('agua', 1, G.WATER) > 2 * dial('agua', 0.3, G.WATER)); assert.ok(dial('serra', 1, G.ROCK) > 1.5 * dial('serra', 0.3, G.ROCK));
});
test('the way of a trail takes the cheap cells', () => {
  const cost = new Float32Array(81).fill(1); for (let y = 0; y < 8; y++) cost[y * 9 + 4] = 50; const way = N.route(cost, 9, 9, 0, 8); assert.strictEqual(way[0], 0); assert.strictEqual(way[way.length - 1], 8); assert.ok(way.includes(8 * 9 + 4)); assert.deepStrictEqual(N.route(cost, 9, 9, 5, 5), [5]);
});
test('a curve passes its points with no gap, a band has its width, shapes are closed', () => {
  const pts = [[10, 10], [30, 14], [34, 30], [12, 40]], c = N.curve(pts); for (const p of pts) assert.ok(c.some(([x, y]) => x === p[0] && y === p[1]), p.join());
  c.forEach((q, i) => { if (i) assert.ok(c.slice(0, i).some((o) => Math.max(Math.abs(o[0] - q[0]), Math.abs(o[1] - q[1])) === 1)); }); assert.deepStrictEqual(N.curve([[1, 2]]), [[1, 2]]);
  for (const wide of [1, 2, 3, 5, 9]) { const b = N.band(Array.from({ length: 21 }, (_, i) => [i + 20, 50]), wide, 0, 7); assert.strictEqual(b.filter((k) => unkey(k)[0] === 30).length, wide, 'width ' + wide); }
  const sq = N.square([[0, 0], [1, 1], [2, 1], [3, 2]]); sq.forEach((q, i) => { if (i) assert.strictEqual(Math.abs(q[0] - sq[i - 1][0]) + Math.abs(q[1] - sq[i - 1][1]), 1); });
  const n = (k, t) => N.shape(k, 0, 0, 10, 10, 7, t).length; assert.strictEqual(n('cheio'), 121); assert.strictEqual(n('moldura', 1), 40); assert.strictEqual(n('moldura', 2), 72); assert.ok(n('circulo') > 85 && n('circulo') < 121); assert.ok(n('anel', 1) < n('circulo') / 2);
  for (const t of [1, 2]) { const ring = new Set(N.shape('anel', 0, 0, 14, 10, 7, t)), seen = new Set([key(7, 5, 7)]), todo = [[7, 5]]; while (todo.length) { const [x, y] = todo.pop(); for (const [a, b] of C.N8) { const k = key(x + a, y + b, 7); assert.ok(x + a >= 0 && y + b >= 0 && x + a <= 14 && y + b <= 10, 'the ring leaks'); if (!ring.has(k) && !seen.has(k)) { seen.add(k); todo.push([x + a, y + b]); } } } }
});
test('under 5 x 5 there is no place', () => assert.throws(() => G.make('hunt', 4, 9, 1, {})));
test('big plans stay whole and quick', () => { const t0 = Date.now(); for (const kind of ['caverna', 'hunt_mega', 'salas', 'planicie']) { const p = G.make(kind, 300, 260, 3, {}); assert.strictEqual(G.regions(p, 0).length, 1, kind); } assert.ok(Date.now() - t0 < 30000); });
test('a boss arena keeps the boss tile clear and names the boss', () => { for (const [kind, k] of Object.entries(G.KINDS)) if (k.group === 'Chefes') for (const n of [9, 21, 33]) { const m = new C.World(), tx = new C.Tx(m, cat), p = G.make(kind, n, n, 2, {}), got = G.paintPlan(tx, p, 50, 50, 7, 'cripta', 2, { boss: 'Talath' }); tx.commit(); const b = got.spawns.find((q) => q.m[0][0] === 'Talath'); assert.ok(b && cat.walkable(m.get(b.x, b.y, b.z)), kind + n); } });
test('a small world: town, hunts under their holes, all of it reached', () => {
  for (let s = 1; s < 7; s++) { const m = new C.World(), tx = new C.Tx(m, cat), got = G.world(tx, 200, 200, 7, 160, s, { hunts: 4 }), ch = tx.commit(); assert.strictEqual(got.towns.length, 1); assert.ok(got.spawns.length > 10); assert.ok(got.notes.length >= 4, 'notes ' + got.notes.length);
    allReached(m, [key(...got.towns[0]), ...ch.map((c) => key(c[0], c[1], c[2]))], 'world ' + s); }
});
test('monsters by level and a quest', () => { assert.ok(G.monstersFor(cat, 'gelo', 60, 3).length === 3); const q = G.quest(3, ['Rat', 'Bat'], [[1, 2, 7]]); assert.ok(q.title && q.steps.length === 5 && q.texts.length === 3); });
test('learned generators keep the shares and sizes real maps have', () => {
  for (const [kind, k] of Object.entries(K.KINDS)) { const f = K.family(k.family), all = f.cells.reduce((a, b) => a + b, 0), want = (f.cells[1] + f.cells[4] + f.cells[5] + f.cells[7]) / all; let open = 0, size = 0;
    for (let s = 1; s < 7; s++) { const p = G.make(kind, 72, 60, s, {}); open += p.floors[0].filter((c) => G.OPEN.has(c)).length; size += 72 * 60; assert.strictEqual(G.regions(p, 0).length, 1, kind); }
    // a real window of a town also holds upper floors and empty land, so only the others compare
    if (!['cidade', 'estrutura'].includes(k.family)) assert.ok(Math.abs(open / size - want) < 0.2, `${kind}: open ${open / size} for ${want}`); }
  const town = G.make('ap_cidade', 80, 70, 3, {}); assert.ok(town.houses.length > 5); assert.ok(G.make('ap_masmorra', 80, 70, 3, {}).rooms.length > 12);
});
test('a learned cave never repeats one shape, and a world takes learned caves and town', () => {
  const a = [1, 2, 3, 4].map((s) => G.make('ap_caverna', 60, 60, s, {}).floors[0].join('')); assert.strictEqual(new Set(a).size, 4);
  let groups = 0; // one world has 4 to 17 groups by its seed alone, whatever the model: the rule is held over three
  for (const s of [2, 3, 4]) {
    const m = new C.World(), tx = new C.Tx(m, cat), got = G.world(tx, 200, 200, 7, 170, s, { hunts: 3, learned: true }), ch = tx.commit(); assert.strictEqual(got.towns.length, 1); assert.ok(got.spawns.length >= 3, 'seed ' + s); groups += got.spawns.length;
    allReached(m, [key(...got.towns[0]), ...ch.map((c) => key(c[0], c[1], c[2]))], 'learned world ' + s);
  }
  assert.ok(groups > 15, 'groups ' + groups);
});
test('decoration by habit stands beside walls when real maps put it there, and closes no way', () => {
  const m = new C.World(), tx = new C.Tx(m, cat), p = G.make('ap_masmorra', 60, 60, 4, {}); for (const [id, b] of [[90001, 1], [90002, 0]]) cat.learn(id, { n: 'x', o: 5, b });
  G.paintPlan(tx, p, 100, 100, 7, 'cripta', 4, { spawns: false, habit: [[90001, 0.3, 0], [90002, 0.02, 0.2]] }); const ch = tx.commit(); allReached(m, ch.map((c) => key(c[0], c[1], c[2])), 'habit');
  const count = (id) => ch.filter(([x, y, z]) => m.get(x, y, z) && m.get(x, y, z)[2].includes(id)).length; assert.ok(count(90001) > 3 && count(90002) > 20, count(90001) + ' ' + count(90002));
  assert.deepStrictEqual(K.habit(cat, 'nada'), []);
});
test('a picture becomes a plan of the same outline', () => {
  const cells = Array.from({ length: 30 * 20 }, (_, i) => (i % 30 < 8 ? 6 : 7)), p = K.fromPicture({ w: 30, h: 20, cells, biome: 'floresta' }, C.rng(1));
  assert.strictEqual(p.get(3, 5), G.WATER); assert.strictEqual(p.get(20, 5), G.GARDEN);
  cells[5 * 30 + 20] = 0; cells[5 * 30 + 21] = 1; const q = K.fromPicture({ w: 30, h: 20, cells, biome: 'floresta' }, C.rng(1)); assert.deepStrictEqual([q.get(20, 5), q.get(21, 5)], [G.GARDEN, G.GARDEN]); assert.ok(!q.floors[0].includes(G.VOID));
  const noisy = Array.from({ length: 600 }, (_, i) => (i % 30 > 10 && i % 30 < 16 && i > 120 && i < 300 ? [3, 1, 2, 5, 6][(i * 7 + (i >> 3)) % 5] : 7)), t = K.fromPicture({ w: 30, h: 20, cells: noisy, biome: 'floresta' }, C.rng(1)); for (const c of [G.WALL, G.PATH, G.WATER]) { const at = t.floors[0].reduce((a, b) => a + (b === c), 0); assert.ok(!at || at > 4, c + ': ' + at); }
});
// ---- effects, fights, levels and seasons (O1068)
const Fx = require('./static/editor_fx.js'), B = require('./static/editor_boss.js'), mech = JSON.parse(fs.readFileSync(__dirname + '/data/mechanics.json', 'utf8'));
test('boss shapes mark the tiles the server marks', () => {
  const list = []; for (let y = 1; y < 18; y++) for (let x = 1; x < 20; x++) if (!(x > 12 && x < 15 && y > 11 && y < 14)) list.push({ x, y });
  const rows = JSON.parse(fs.readFileSync(__dirname + '/data/boss_shape_vectors.json', 'utf8')), kinds = new Set(); assert.ok(rows.length > 60);
  for (const v of rows) { const b = mech.bosses.find((q) => q.key === v.boss), t = b.telegraphs[v.i], players = [0, 2, 4, 6].map((i) => ({ x: v.players[i], y: v.players[i + 1] })); let seed = v.seed; const rand = (a, c) => { if (c === undefined) { c = a; a = 1; } seed = (seed * 1103515 + 12345) % 2147483647; return a + (seed % (c - a + 1)); };
    const got = B.shape(B.scaleShape(t, b.size), { list, rect: { x1: 1, y1: 1, x2: 19, y2: 17 }, boss: { x: v.at[0], y: v.at[1] }, size: b.size, target: players[0], players, rand }).map((q) => (q.y - 1) * 19 + q.x - 1); assert.deepStrictEqual(got, v.marks, v.boss + ' ' + t.key); assert.strictEqual(B.warnMs(t, b.difficulty, mech.fair), v.warn); kinds.add(t.kind); }
  assert.strictEqual(kinds.size, 12); assert.deepStrictEqual([...kinds].sort(), Object.keys(B.KINDS).sort());
});
test('every arena kind built for a boss passes its check, a corridor does not', () => {
  for (const [kind, k] of Object.entries(G.KINDS)) if (k.group === 'Chefes') for (const name of ['talath', 'malgrath, the drowned crown', 'grael']) { const b = mech.bosses.find((q) => q.key === name), [w, h] = B.roomFor(b, k), m = new C.World(), tx = new C.Tx(m, cat), p = G.make(kind, w, h, 5, {}), got = G.paintPlan(tx, p, 50, 50, 7, 'cripta', 5, { boss: b.name || name }); tx.commit(); const s = got.spawns[0], res = B.check((x, y, z) => m.get(x, y, z), cat, { x: s.x, y: s.y, z: 7 }, b, mech.fair, {}); assert.notStrictEqual(res.worst, 'erro', kind + ' ' + name + JSON.stringify(res.rows)); }
  const m = world(30, 3, lush), res = B.check((x, y, z) => m.get(x, y, z), cat, { x: 15, y: 1, z: 7 }, mech.bosses.find((q) => q.key === 'talath'), mech.fair, {}); assert.strictEqual(res.worst, 'erro');
});
test('spawns climb from the first level to the last, stay on walkable tiles and repeat by seed', () => {
  const m = world(80, 30, lush), get = (x, y, z) => m.get(x, y, z), keys = C.rectKeys(0, 0, 79, 29, 7), lv = new Map(cat.creatures.map((c) => [c.name, c.level]));
  for (const order of Object.keys(B.ORDERS)) for (let s = 1; s < 4; s++) { const o = { from: 100, to: 400, order, density: 3, seed: s, entry: [0, 15] }, got = B.levelSpawns(get, cat, keys, o); assert.deepStrictEqual(got, B.levelSpawns(get, cat, keys, o)); assert.ok(Math.abs(got.count - 72) < 8, order + got.count); assert.ok(got.exp > 0);
    for (const q of got.spawns) for (const c of q.m) { assert.ok(cat.walkable(get(q.x + c[1], q.y + c[2], 7))); assert.ok(lv.get(c[0]) >= 80 && lv.get(c[0]) <= 450, c[0] + lv.get(c[0])); }
    if (order === 'leste' || order === 'entrada') { const mean = (l) => l.reduce((a, q) => a + lv.get(q.m[0][0]), 0) / l.length, west = got.spawns.filter((q) => q.x < 25), east = got.spawns.filter((q) => q.x > 55); assert.ok(mean(east) > mean(west) * 1.5, order); } }
  const only = B.levelSpawns(get, cat, keys, { from: 1, to: 2000, order: 'igual', only: ['Rat'], seed: 2 }); assert.deepStrictEqual(only.names, ['Rat']);
  C.setFlag((() => { const t = new C.Tx(m, cat); C.setFlag(t, keys, 1, true); t.commit(); return t; })(), [], 1, true); assert.strictEqual(B.levelSpawns(get, cat, keys, { from: 10, to: 20, order: 'igual', seed: 1 }).count, 0, 'no monster in a protected zone');
});
for (const outline of Object.keys(G.OUTLINES)) test('outline ' + outline + ': no box, dead ends, all of it reached', () => {
  Object.keys(G.KINDS).forEach((kind, n) => { if (G.KINDS[kind].bare) return;
    const m = new C.World(), tx = new C.Tx(m, cat), s = n + 1, p = G.make(kind, 52, 44, s, { outline, dead: 0.6 }), got = G.paintPlan(tx, p, 50, 50, 7, Object.keys(G.THEMES)[n % 15], s, { monsters: ['Rat'] }), ch = tx.commit(), label = `${kind} ${outline} seed ${s}`;
    allReached(m, ch.map((c) => key(c[0], c[1], c[2])), label, 8);
    for (const q of got.spawns) for (const c of q.m) assert.ok(cat.walkable(m.get(q.x + c[1], q.y + c[2], q.z)), label + ' spawn');
    const row = [...p.floors[0]].map((v, i) => (v ? i % p.w : -1)), full = row.filter((v) => v >= 0).length; assert.ok(full < p.w * p.h * 0.97 || p.rooms.length < 5, label + ' still a box'); });
  const p = G.make('caverna', 80, 60, 4, { outline, dead: 1 }); assert.ok(p.deadEnds.length > 3, 'dead ends ' + p.deadEnds.length);
  assert.deepStrictEqual([...G.make('caverna', 80, 60, 4, { outline, dead: 1 }).floors[0]], [...p.floors[0]]);
});
test('a plan stays inside a shape drawn by hand, whole', () => {
  const has = (x, y) => (x < 16 && y < 48) || (y >= 32 && y < 48 && x < 50) || Math.hypot(x - 42, y - 20) < 9 || (x >= 38 && x < 44 && y > 20 && y < 40);
  Object.keys(G.KINDS).forEach((kind, n) => { if (G.KINDS[kind].bare) return; const m = new C.World(), tx = new C.Tx(m, cat), p = G.make(kind, 52, 48, n + 1, { outline: { has }, dead: 0.5 }); if (p.floors[0].some((v, i) => v && !has(i % 52, Math.floor(i / 52)))) assert.fail(kind + ' leaves the shape');
    G.paintPlan(tx, p, 50, 50, 7, 'cripta', n + 1, { monsters: ['Rat'] }); allReached(m, tx.commit().map((c) => key(c[0], c[1], c[2])), kind + ' drawn', 8); });
});
test('the finishing pass adds pieces and closes no way', () => {
  for (const [kind, theme] of [['caverna', 'caverna'], ['planicie', 'floresta'], ['salas', 'cripta'], ['praia', 'deserto'], ['cidade', 'pedra']]) {
    const m = new C.World(), tx = new C.Tx(m, cat), p = G.make(kind, 50, 40, 6, {}); G.paintPlan(tx, p, 50, 50, 7, theme, 6, { decor: 0, spawns: false }); const keys = tx.commit().map((c) => key(c[0], c[1], c[2])).filter((k) => unkey(k)[2] === 7), was = new Map(keys.map((k) => [k, m.get(...unkey(k))[2].length]));
    const t2 = new C.Tx(m, cat), got = G.detail(t2, keys, null, 9, 1); t2.commit(); assert.ok(got.things > 8, kind + ' ' + got.things); if (kind === 'caverna' || kind === 'salas') assert.strictEqual(got.theme, theme);
    allReached(m, keys, 'detail ' + kind); assert.ok(was.size);
  }
});
/** counts the free tiles of a map, floor by floor */
const freeOf = (m) => { const s = new Set(); for (const [ck, ch] of m.chunks) { const [cx, cy, z] = unkey(ck); ch.forEach((t, i) => { if (t && cat.walkable(t, true)) s.add(key(cx * 32 + (i & 31), cy * 32 + (i >> 5), z)); }); } return s; };
for (let g = 0; g < 8; g++) test('no player sees black round what a generator made, ' + g, () => {
  Object.keys(G.KINDS).forEach((kind, i) => {
    if (i % 8 !== g) return;
    const theme = Object.keys(G.THEMES)[(i >> 3) % 15], w = G.KINDS[kind].min > 40 ? 60 : 34, m = new C.World(), tx = new C.Tx(m, cat), p = G.make(kind, w, w - 4, 7 + i, { outline: i % 3 ? 'organico' : '' }), got = G.paintPlan(tx, p, 60, 60, 6, theme, 7, { spawns: false }), label = kind + ' ' + theme; tx.commit();
    const free = freeOf(m), t2 = new C.Tx(m, cat), made = G.fillBlack(t2, got.keys, theme, 5), ch = t2.commit();
    assert.ok(made.length > 60, label + ' ' + made.length); for (const [z, b] of G.blackInView(new C.Tx(m, cat), got.keys)) assert.strictEqual(b.n, 0, `${label}: ${b.n} black on floor ${z}`);
    const now = freeOf(m); assert.strictEqual(now.size, free.size, label + ' walkable ' + free.size + ' > ' + now.size); for (const k of free) assert.ok(now.has(k), label + ' closed ' + unkey(k));
    for (const c of ch) if (c[3]) assert.ok(cat.groundName(c[3]) === cat.groundName(c[4]), label + ' changed a ground');
  });
});
test('the black goes on with the water of an island and the rock of a cave, and keeps what stands beside it', () => {
  const run = (kind, theme, before) => { const m = new C.World(), t0 = new C.Tx(m, cat); if (before) { C.paintGround(t0, before, lush, {}, C.rng(1)); t0.commit(); } const tx = new C.Tx(m, cat), got = G.paintPlan(tx, G.make(kind, 40, 40, 3, {}), 60, 60, 7, theme, 3, { spawns: false }); tx.commit(); const t2 = new C.Tx(m, cat), made = G.fillBlack(t2, got.keys, theme, 2); t2.commit(); return [m, made]; };
  const [sea, wet] = run('ilha', 'floresta'); assert.ok(wet.every((k) => cat.water.has(cat.groundName(sea.get(...unkey(k))))));
  const [cave, dark] = run('caverna', 'caverna'); assert.ok(dark.every((k) => !cat.walkable(cave.get(...unkey(k)), true)));
  const beside = C.rectKeys(103, 60, 108, 99, 7), [both] = run('caverna', 'caverna', beside); assert.ok(beside.every((k) => cat.groundName(both.get(...unkey(k))) === lush));
});
// ---- waterfalls and building models (O1070)
if (!argv[2]) for (const id of M.fallIds(cat)) if (!cat.isGround(id)) cat.learn(id, { o: 5, b: M.falls(cat).some((s) => ['s', 'e'].some((h) => s[h] && s[h].falls.includes(id))) ? 1 : 0 });
const mound = (h) => { const m = world(40, 40, lush), tx = new C.Tx(m, cat), f = (z, a, b, c, d, n) => C.rectKeys(a, b, c, d, z).forEach((k) => C.setGround(tx, ...unkey(k), cat.grounds[n].items, C.rng(1), true)); for (let k = 0; k < h; k++) f(7 - k, 10, 8, 24, 20, 'mountain'); f(7 - h, 11, 9, 23, 19, sand); C.borderize(tx, C.rectKeys(9, 7, 25, 21, 7)); tx.commit(); return m; };
test('a fall takes the pieces of its set down one to four floors, south and east', () => {
  assert.strictEqual(M.falls(cat).length, 7);
  for (const s of M.falls(cat)) for (const h of ['s', 'e']) for (let q = 1; q <= 4; q++) {
    const m = mound(q), tx = new C.Tx(m, cat), at = M.near(tx, s, h, h === 's' ? 17 : 24, h === 's' ? 20 : 14, 7, 2, 4), label = s.key + h + q;
    if (!s[h]) { assert.ok(at.why, label); continue; }
    assert.ok(!at.why, label + ' ' + at.why); assert.strictEqual(at.height, q, label); const got = M.lay(tx, s, at, { lake: 3 }, 4); assert.ok(!got.why, label + ' ' + got.why); tx.commit();
    for (const [x, y, z, id, part] of M.pieces(s, h, at.x, at.y, at.z, q)) { const t = m.get(x, y, z); assert.ok(t && (part === 'pool' || part === 'source' ? cat.groundName(t) === cat.groundOf.get(id) : t[2].some((i) => C.idOf(i) === id)), `${label} ${part} ${x},${y},${z}`); if (part === 'fall') assert.ok(!cat.walkable(t), label + ' open face'); }
  }
});
test('no fall where there is no cliff, over a house or from under the ground to the surface', () => {
  const s = M.setOf(cat, 'classic'), flat = new C.Tx(world(30, 30, lush), cat); assert.ok(M.near(flat, s, '', 15, 15, 7, 4, 4).why);
  const m = mound(1); m.set(17, 21, 7, [0, 5, m.get(17, 21, 7)[2]]); assert.ok(M.site(new C.Tx(m, cat), s, 's', 17, 20, 7, 4).why); const w = world(30, 30, 'cave', 8); assert.ok(M.raise(new C.Tx(w, cat), s, 's', 15, 15, 8, 1, 'caverna', {}, 1).why);
});
test('a rock raised for a fall holds it, and a lake never cuts a way in two', () => {
  for (const s of M.falls(cat)) for (const h of ['s', 'e']) for (let q = 1; q <= 3; q++) { if (!s[h]) continue; const m = world(60, 60, lush), tx = new C.Tx(m, cat), got = M.raise(tx, s, h, 30, 30, 7, q, 'floresta', { lake: 4 }, 11 * q); assert.ok(!got.why, s.key + h + q + ' ' + got.why); assert.strictEqual(got.height, q); }
  const m = new C.World(), t0 = new C.Tx(m, cat), s = M.setOf(cat, 'jade'); C.rectKeys(10, 8, 24, 20, 7).forEach((k) => C.setGround(t0, ...unkey(k), cat.grounds.mountain.items, C.rng(1), true)); C.rectKeys(11, 9, 23, 19, 6).forEach((k) => C.setGround(t0, ...unkey(k), cat.grounds[sand].items, C.rng(1), true)); C.paintGround(t0, C.rectKeys(5, 21, 30, 25, 7), sand, {}, C.rng(1)); t0.commit();
  const tx = new C.Tx(m, cat), at = M.near(tx, s, 's', 17, 20, 7, 1, 4), got = M.lay(tx, s, at, { lake: 8 }, 3); assert.ok(!got.why, got.why); assert.ok(C.reach((x, y, z) => tx.get(x, y, z), cat, key(6, 24, 7)).has(key(29, 24, 7)), 'cut');
});
test('the generators with falls lay them', () => {
  for (const k of ['cachoeira', 'vale_cachoeiras']) for (const theme of ['floresta', 'gelo', 'pantano', 'deserto', 'caverna']) for (let q = 1; q <= 6; q++) { const w = 40 + q * 4, p = G.make(k, w, 40, q, {}), tx = new C.Tx(new C.World(), cat); G.paintPlan(tx, p, 50, 50, 6, theme, q, { spawns: false }); assert.strictEqual(p.fallsLaid, p.falls.length, `${k} ${theme} ${q}: ${p.fallsLaid} of ${p.falls.length}`); }
});
test('every ready model is sound in all four turns and mirrored', () => {
  assert.ok(M.READY.length >= 14); assert.strictEqual(new Set(M.READY.map((m) => m.key)).size, M.READY.length);
  for (const m of M.READY) { assert.deepStrictEqual(M.check(m, cat), [], m.name); assert.deepStrictEqual(M.norm(JSON.parse(JSON.stringify(m))), m); assert.deepStrictEqual(M.rotate(M.rotate(M.rotate(M.rotate(m)))), m, m.name); assert.deepStrictEqual(M.mirror(M.mirror(m)), m); assert.strictEqual(M.check(M.mirror(m), cat).filter((q) => q.bad).length, 0, m.name); }
});
test('a model stands on the map as drawn, with its house, zone and birth place', () => {
  for (const m of M.READY) for (const theme of ['pedra', 'deserto', 'cripta']) {
    const w = world(40, 40, lush), tx = new C.Tx(w, cat), got = M.place(tx, m, 8, 8, 7, theme, 3); tx.commit();
    m.floors.forEach((f, i) => { f.rows.forEach((row, y) => [...row].forEach((c, x) => { const t = w.get(8 + x, 8 + y, 7 - i); if (c === '#') assert.ok(cat.wallAt(t), m.name); if (c === '+') assert.strictEqual(cat.wallAt(t).kind, 'door', m.name); if (c === ' ') assert.ok(!cat.wallAt(t)); })); });
    assert.strictEqual(got.houses.length, m.kind === 'house' ? 1 : 0); assert.strictEqual(got.towns.length, m.town ? 1 : 0); if (m.town) { assert.deepStrictEqual(got.towns[0], [8 + m.town[0], 8 + m.town[1], 7]); assert.ok(w.get(...got.towns[0])[0] & 1); }
    const n = m.floors.reduce((a, f) => a + f.things.length, 0); assert.strictEqual(got.things, n, m.name + ' ' + theme + ': a thing is missing');
  }
});
test('a model read back from the map is the one laid', () => {
  for (const key2 of ['casa_l', 'loja_balcao', 'depot_grande', 'sobrado']) { const m = M.READY.find((q) => q.key === key2), w = new C.World(), tx = new C.Tx(w, cat); M.place(tx, m, 8, 8, 7, 'pedra', 3); tx.commit(); const got = M.capture((x, y, z) => w.get(x, y, z), cat, C.rectKeys(8, 8, 7 + m.w, 7 + m.h, 7), 'x'); assert.strictEqual(got.floors.length, m.floors.length, key2); m.floors.forEach((f, i) => { f.rows.forEach((row, y) => assert.strictEqual(got.floors[i].rows[y].replace(/[,":]/g, '.'), row.replace(/[,":]/g, '.'), key2 + ' ' + i + ' ' + y)); assert.strictEqual(got.floors[i].things.length, f.things.length); }); }
});
test('a broken model is refused in words', () => {
  const m = M.blank(7, 6, 'depot'), say = () => M.check(m, cat).filter((q) => q.bad).map((q) => q.text).join(); assert.ok(/porta/.test(say())); M.put(m, 3, 5, 0, '+'); assert.ok(/armários/.test(say())); m.floors[0].things.push([1, 1, 'locker']); assert.strictEqual(say(), ''); m.floors[0].things.push([3, 3, 'stairs']); assert.ok(/andar acima/.test(say()));
  for (const bad of [null, {}, { w: 5, h: 5, floors: [] }, { w: 500, h: 5, floors: [{}] }, { w: 'x', h: 5, floors: [{}] }]) assert.throws(() => M.norm(bad)); const q = M.norm({ w: 4, h: 4, name: 'a', floors: [{ rows: ['####', '#<>#'], things: [[1, 1, 'constructor'], [9, 9, 'light'], [1, 1, 1740], [1, 1, 'light']] }] }); assert.strictEqual(q.floors[0].rows[1], '#  #'); assert.strictEqual(q.floors[0].things.length, 2);
});
test('the towns build with the models of the owner, and as before without them', () => {
  const plain = JSON.stringify([...G.make('cidade', 70, 60, 5, {}).floors[0]]);
  // a building larger than the usual lot gets a larger lot, and one no lot can take is named
  const wideHouse = M.READY.find((m) => m.key === 'casa_patio'), huge = Object.assign(M.blank(40, 30, 'house'), { key: 'huge', name: 'Enorme' });
  try { for (const k of ['cidade', 'cidade_radial']) { G.models = [wideHouse]; G.modelsTry.clear(); G.modelsFit.clear(); const p = G.make(k, 64, 52, 5, {}); assert.ok(G.modelsFit.has('casa_patio'), k); assert.ok(p.towns.length, k + ' keeps its temple'); assert.deepEqual(G.modelsLeft(), []); G.models = [huge]; G.modelsTry.clear(); G.modelsFit.clear(); G.make(k, 64, 52, 5, {}); assert.deepEqual(G.modelsLeft(), ['Enorme'], k); } } finally { G.models = null; }
  G.models = M.READY.filter((m) => m.kind !== 'other');
  try { for (const k of ['cidade', 'aldeia', 'cidade_radial', 'bairro', 'cidade_real']) { if (!G.KINDS[k]) continue; for (const q of [70, 96]) { const p = G.make(k, q, q, 5, {}), w = new C.World(), tx = new C.Tx(w, cat), got = G.paintPlan(tx, p, 20, 20, 7, 'pedra', 5, { spawns: false }); assert.ok(p.things.some((t) => t.force), k); for (const t of got.towns) assert.ok(cat.walkable(tx.get(...t), true), k + ' birth place'); for (const h of got.houses) assert.ok(cat.walkable(tx.get(...h.entry), true), k + ' ' + q + ' entry ' + h.entry); } } } finally { G.models = null; }
  assert.strictEqual(JSON.stringify([...G.make('cidade', 70, 60, 5, {}).floors[0]]), plain);
});
test('the models of a town keep their upper floors, reached by their stairs', () => {
  const m = M.READY.find((q) => q.key === 'sobrado'); let seen = 0;
  try {
    G.models = [m]; assert.strictEqual(G.modelsUp(), 1);
    for (const k of ['cidade', 'vila', 'aldeia', 'cidade_radial', 'bairro']) for (const [z, up] of [[7, true], [3, true], [0, false], [9, false]]) {
      const p = G.make(k, 70, 60, 5, {}), n = p.uppers.length, w = new C.World(), tx = new C.Tx(w, cat), got = G.paintPlan(tx, p, 20, 20, z, 'pedra', 5, { spawns: false }); if (!n) continue;
      const over = got.keys.filter((q) => unkey(q)[2] === z - 1); assert.strictEqual(over.length > 0, up, k + z); assert.ok(got.keys.every((q) => unkey(q)[2] === z || unkey(q)[2] === z - 1)); assert.ok(got.houses.every((h) => h.z === z && h.entry[2] === z) && got.towns.every((t) => t[2] === z), k + ' stays on its floor');
      if (!up) continue; seen += n;
      const home = got.houses.filter((h) => h.keys && h.keys.some((q) => unkey(q)[2] === z - 1)); assert.strictEqual(home.length, n, k + ' houses own their upper floor');
      const get = (x, y, q) => tx.get(x, y, q), down = C.reach(get, cat, key(home[0].entry[0], home[0].entry[1] + 1, z));
      for (const h of home) { const at = h.keys.map(unkey).find(([x, y, q]) => q === z && tx.get(x, y, q)[2].some((i) => C.idOf(i) === cat.pieces.stairs_up_n)); assert.ok(at, k + ' stairs'); assert.ok(down.has(key(at[0], at[1] + 1, z)), k + ' the way to the stairs'); const top = C.reach(get, cat, key(at[0], at[1] - 1, z - 1)); assert.ok(h.keys.filter((q) => unkey(q)[2] === z - 1 && cat.walkable(get(...unkey(q)), true)).every((q) => top.has(q) || (unkey(q)[0] === at[0] && unkey(q)[1] === at[1])), k + ' upstairs'); }
    }
  } finally { G.models = null; }
  assert.ok(seen > 5, 'models ' + seen);
});
test('a generator lays decoration the way its owner set', () => {
  const lib = cat.raw.library, run = (placing) => { cat.raw.library = Object.assign({}, lib, { placing }); try { const tx = new C.Tx(new C.World(), cat); G.paintPlan(tx, G.make('hunt', 60, 60, 4, {}), 20, 20, 7, 'caverna', 4, { spawns: false, decor: 2 }); const at = new Map(); for (let y = 20; y < 80; y++) for (let x = 20; x < 80; x++) for (const i of (tx.get(x, y, 7) || [0, 0, []])[2]) { const g = cat.doodadOf.get(C.idOf(i)); if (g) at.set(g, (at.get(g) || []).concat([[x, y]])); } return { at, tx }; } finally { cat.raw.library = lib; } };
  const plain = run({}), name = [...plain.at].filter(([g]) => !cat.doodads[g].block).sort((a, b) => b[1].length - a[1].length)[0][0], n = plain.at.get(name).length; assert.ok(n > 8, name + n);
  const far = run({ [name]: { gap: 4 } }).at.get(name) || []; assert.ok(far.length > 0 && far.length < n); far.forEach((a, i) => far.forEach((b, j) => assert.ok(i === j || Math.max(Math.abs(a[0] - b[0]), Math.abs(a[1] - b[1])) > 4)));
});
test('a tent of 2 x 2 stands whole, and a town in rings has houses at every size', () => {
  const w = new C.World(), tx = new C.Tx(w, cat), at = G.EXTRA.tenda[0]; G.paintPlan(tx, G.make('acampamento', 44, 36, 5, {}), 100, 100, 7, 'floresta', 5, { decor: 0, spawns: false });
  let n = 0; for (let y = 100; y < 136; y++) for (let x = 100; x < 144; x++) for (const i of (tx.get(x, y, 7) || [0, 0, []])[2]) { const k = at.indexOf(C.idOf(i)); if (k >= 0 && k % 4 === 0) { n++; for (let j = 1; j < 4; j++) assert.ok(tx.get(x + (j % 2), y + (j >> 1), 7)[2].some((q) => C.idOf(q) === at[k + j])); } }
  assert.ok(n > 2, 'tents ' + n);
  for (const q of [44, 70, 96]) assert.ok(G.make('cidade_radial', q, q, 3, {}).houses.length > 0);
});
test('a world climbs to the level asked and keeps its lairs', () => {
  const tx = new C.Tx(new C.World(), cat), got = G.world(tx, 40, 40, 7, 200, 11, { hunts: 3, level: 20, to: 300, lairs: 1 }), hunts = got.notes.filter((q) => /^Hunt/.test(q.text)).map((q) => Number(q.text.match(/\d+/)[0]));
  assert.ok(got.notes.some((q) => /^Covil/.test(q.text)), JSON.stringify(got.notes)); assert.ok(hunts.length > 1 && hunts[0] === 20 && hunts[hunts.length - 1] > 200 && hunts[hunts.length - 1] <= 320, hunts.join());
});
const Rv = require('./static/editor_review.js');
const openOf = (m, keys) => keys.filter((k) => cat.walkable(m.get(...unkey(k)), true)).length;
test('the review finds what a mapper sees, and the fix takes it away', () => {
  const m = world(60, 40, lush), keys = C.rectKeys(0, 0, 59, 39, 7), tx = new C.Tx(m, cat);
  C.paintGround(tx, C.rectKeys(10, 5, 40, 20, 7), sand, {}, C.rng(2)); C.paintGround(tx, [key(50, 30, 7)], sand, {}, C.rng(2)); const id = cat.doodads.boulders.items[0][0]; for (const x of [45, 46, 50, 53, 56]) C.placeThing(tx, x, x < 47 ? 10 : 25, 7, id); tx.commit();
  const kinds = (q) => q.rows.map((o) => o.kind), q = Rv.review(new C.Tx(m, cat), keys); for (const k of ['straight', 'crumb', 'twin', 'line', 'bare']) assert.ok(kinds(q).includes(k), k + ' in ' + kinds(q)); assert.ok(q.score < 95, 'score ' + q.score);
  const fx = new C.Tx(m, cat), done = Rv.fix(fx, keys, '', 5); fx.commit(); assert.ok(done.straight && done.crumb && done.twin && done.bare, JSON.stringify(done));
  const after = Rv.review(new C.Tx(m, cat), keys); assert.ok(after.score > q.score, after.score + ' ' + q.score); assert.ok(!kinds(after).includes('twin') && !kinds(after).includes('bare'), kinds(after).join()); const long = after.rows.find((o) => o.kind === 'straight'); assert.ok(!long || long.n < q.rows[0].n, 'edges');
  allReached(m, keys, 'after the fix');
});
test('a fix closes no way in caves, hunts and halls, and repeats by seed', () => {
  for (const [kind, theme] of [['caverna', 'caverna'], ['hunt_mega', 'lava'], ['salas', 'cripta'], ['brejo', 'pantano'], ['fortaleza_lava', 'lava']]) for (const s of [2, 5]) {
    const make = () => { const m = new C.World(), tx = new C.Tx(m, cat), p = G.make(kind, 60, 50, s, {}); G.paintPlan(tx, p, 100, 100, 9, theme, s, { monsters: ['Rat'] }); const ch = tx.commit(); return [m, ch.map((c) => key(c[0], c[1], c[2]))]; };
    const [m, keys] = make(), n = openOf(m, keys), tx = new C.Tx(m, cat), before = Rv.review(tx, keys).score; Rv.fix(tx, keys, '', s); const ch = tx.commit(); allReached(m, keys, `${kind} ${s} fixed`); assert.ok(openOf(m, keys) > n * 0.93, `${kind} ${openOf(m, keys)} of ${n}`); assert.ok(Rv.review(new C.Tx(m, cat), keys).score >= before, kind + ' score');
    const [m2] = make(), t2 = new C.Tx(m2, cat); Rv.fix(t2, keys, '', s); assert.strictEqual(JSON.stringify(t2.commit()), JSON.stringify(ch));
  }
});
test('a thing before a door goes, a dark hall gets a light', () => {
  const m = world(30, 30, sand, 9), tx = new C.Tx(m, cat), keys = C.rectKeys(0, 0, 29, 29, 9), wall = Object.keys(cat.walls)[0]; C.paintWall(tx, C.rectKeys(0, 15, 29, 15, 9), wall, C.rng(1)); C.placeDoor(tx, key(12, 15, 9), C.rng(1)); C.placeThing(tx, 12, 14, 9, cat.doodads.boulders.items[0][0], true); tx.commit();
  const kinds = (t) => Rv.review(t, keys, ['door', 'dark']).rows.map((q) => q.kind); assert.deepStrictEqual(kinds(new C.Tx(m, cat)), ['door', 'dark']); const fx = new C.Tx(m, cat); Rv.fix(fx, keys, 'door', 1); assert.deepStrictEqual(kinds(fx), ['dark']); for (let i = 0; i < 3; i++) Rv.fix(fx, keys, 'dark', i + 1); assert.deepStrictEqual(kinds(fx), []);
});
test('rules lay what they say: floor, share, most, distance, grid, a floor beside', () => {
  const m = world(50, 50, lush), tx = new C.Tx(m, cat); C.paintGround(tx, C.rectKeys(0, 0, 24, 49, 7), sand, {}, C.rng(1)); tx.commit(); const keys = C.rectKeys(0, 0, 49, 49, 7), id = cat.doodads.boulders.items[0][0], at = (t) => keys.map(unkey).filter(([x, y, z]) => t.get(x, y, z)[2].includes(id));
  const run = (q, s) => { const t = new C.Tx(m, cat), got = Rv.byRules(t, keys, [Object.assign({ items: [[id, 1]], same: 0 }, q)], s || 3); assert.strictEqual(got[0].n, at(t).length); return at(t); };
  const a = run({ on: [sand], share: 4 }); assert.ok(a.length > 30 && a.length < 60 && a.every(([x]) => x < 25), a.length); assert.strictEqual(run({ on: [sand], share: 40, most: 7 }).length, 7);
  const far = run({ share: 8, same: 4 }); for (const [i, p] of far.entries()) for (const q of far.slice(i + 1)) assert.ok(Math.max(Math.abs(p[0] - q[0]), Math.abs(p[1] - q[1])) > 4);
  assert.ok(run({ share: 20, near: lush, on: [sand] }).every(([x]) => x === 24)); assert.ok(run({ way: 'grade', share: 4 }).length > 60); const n = String(cat.grounds[sand].items[0][0]); assert.ok(run({ on: [n + '-' + n], share: 10 }).every(([x]) => x < 25)); assert.throws(() => run({ items: [], group: 'x' }), /itens/);
  for (const t of Object.keys(G.THEMES)) assert.ok(Rv.starter(cat, t).length, t);
});
test('season decoration goes on without closing a way and comes off again', () => {
  for (const kind of Object.keys(B.DRESS)) { const m = world(40, 24, lush), keys = C.rectKeys(0, 0, 39, 23, 7), had = JSON.stringify(keys.map((k) => m.get(...unkey(k)))), tx = new C.Tx(m, cat), n = B.dress(tx, G, keys, kind, 3, 1); assert.ok(n > 10, kind + n); const ch = tx.commit(); allReached(m, keys, 'dress ' + kind); const t2 = new C.Tx(m, cat); assert.strictEqual(B.undress(t2, G, keys, kind), n); t2.commit(); assert.strictEqual(JSON.stringify(keys.map((k) => m.get(...unkey(k)))), had, kind); assert.ok(ch.length); }
});
test('the calendar knows Easter, Carnival and the days of the configs', () => {
  assert.deepStrictEqual([B.easter(2026), B.easter(2027), B.easter(2030)], [[4, 5], [3, 28], [4, 21]]); const day = (d) => d.toISOString().slice(0, 10), c = Object.fromEntries(B.calendar(2027, mech.windows).map((q) => [q[0], [day(q[2]), day(q[3])]])); assert.deepStrictEqual(c.carnaval, ['2027-02-05', '2027-02-10']); assert.deepStrictEqual(c.natal, ['2027-12-01', '2028-01-06']);
});
test('every arrival theme and order gives each tile one time in the show, the same for the same seed', () => {
  const cells = []; for (let y = 0; y < 14; y++) for (let x = 0; x < 20; x++) cells.push([x, y, 7, null, [0, 0, [106]]]);
  for (const theme of Object.keys(Fx.THEMES)) for (const order of Object.keys(Fx.ORDERS)) { const o = { theme, order, seed: 4, open: () => true, entry: [0, 0] }, p = Fx.plan(cells, o); for (const k of ['ground', 'wall', 'thing']) { assert.strictEqual(p[k].length, 280); assert.ok(p[k].every((t) => t >= 0 && t <= p.total && Number.isFinite(t)), theme + order + k); assert.deepStrictEqual(p[k], Fx.plan(cells, o)[k]); assert.ok(new Set(p[k]).size > 5, order); }
    assert.ok(p.ground.every((t, i) => p.wall[i] > t && p.thing[i] > t), order + ': a thing before its ground'); // no gap: every tenth of the show has something on its way in
    for (let q = 0; q < p.total; q += p.total / 10) assert.ok(['ground', 'wall', 'thing'].some((k, d) => p[k].some((t) => t <= q + p.total / 10 && t + p.dur[d] * 1.4 >= q)), order + ' stands still at ' + q); }
  for (const [k, t] of Object.entries(Fx.THEMES)) { assert.ok(Fx.ORDERS[t.order] && Fx.MOVES[t.move], k); }
  for (const [k, move] of Object.entries(Fx.MOVES)) for (const v of [0, 0.4, 1]) {
    for (const p of [0.9999, 1, 1 + Fx.TAIL]) { const [dx, dy, w, h, a, turn] = move(p, v); assert.ok(Math.abs(dx) < 0.01 && Math.abs(dy) < 0.01 && Math.abs(w - 1) < 0.01 && Math.abs(h - 1) < 0.01 && a > 0.99 && Math.abs(turn) < 0.01, k + ' does not land in place at ' + p); }
    let was = move(0, v); assert.ok(was[4] <= 0.01 || k === 'raio', k + ' starts in sight'); // a frame at 60 a second is 1/38 of the flight: nothing jumps between two of them
    for (let p = 1 / 38; p <= 1 + Fx.TAIL; p += 1 / 38) { const m = move(p, v); assert.ok(m[2] > 0 && m[3] > 0 && m[4] >= 0 && m[4] <= 1, k); if (was[4] > 0.1) assert.ok(Math.abs(m[2] - was[2]) < 0.3 && Math.abs(m[3] - was[3]) < 0.3 && Math.abs(m[1] - was[1]) < 0.7 && Math.abs(m[0] - was[0]) < 0.6, k + ' jumps at ' + p); was = m; }
  }
  for (const b of Object.keys(G.THEMES)) assert.ok(Fx.THEMES[Fx.BIOMES[b]], b); for (const w of Object.values(Fx.SKY)) assert.ok(Fx.WEATHER[w]);
  assert.ok(Fx.plan(cells, { theme: 'brasa', speed: 2, seed: 1 }).total < Fx.plan(cells, { theme: 'brasa', speed: 0.5, seed: 1 }).total);
});
test('snippets for the server are Lua tables', () => { const b = { name: 'O "Teste"', size: 2, radius: 8, difficulty: 0.2, every: 9000, refLevel: 300, element: 'ice', telegraphs: [{ key: 'a', kind: 'cone', length: 7, spread: 3, share: 0.4 }] }, t = B.profileLua(b); assert.ok(t.includes('["o \\"teste\\""]') && t.includes('{key = "a", kind = "cone", length = 7, spread = 3, share = 0.4}'), t); });
test('groups by look become brushes (O1143)', () => {
  const L = require('./static/editor_looks.js');
  const edge = Array.from({ length: 12 }, (_, i) => 60001 + i), floor = { kind: 'ground', name: 'grama', ids: [60100, 60101, 60102], twins: [60103], had: 0, edge, score: 90 };
  assert.strictEqual(L.ways(floor)[0], 'edged'); assert.strictEqual(L.ways({ kind: 'thing' })[0], 'doodad'); assert.strictEqual(L.ways({ kind: 'edge', edge })[0], 'border');
  const lib = {}, facts = new C.Catalog(raw); for (const i of floor.ids) facts.learn(i, { o: 0 });
  assert.strictEqual(L.save(lib, facts, floor, 'edged'), 'grama');
  assert.deepStrictEqual(lib.grounds.grama.items, [[60100, 1], [60101, 1], [60102, 1]]); assert.deepStrictEqual(lib.borders.grama, edge); assert.strictEqual(lib.grounds.grama.solid, false);
  assert.strictEqual(L.save(lib, facts, floor, 'ground'), 'grama 2'); assert.deepStrictEqual(lib.grounds['grama 2'].borders, []);
  // the saved floor paints with its edges like any other
  const c2 = new C.Catalog(Object.assign({}, raw, { library: lib })), m = new C.World(), tx = new C.Tx(m, c2); C.paintGround(tx, C.rectKeys(0, 0, 8, 8, 7), sand, {}, C.rng(1)); C.paintGround(tx, C.rectKeys(3, 3, 5, 5, 7), 'grama', {}, C.rng(1)); tx.commit();
  assert.ok(floor.ids.includes(C.idOf(m.get(4, 4, 7)[2][0]))); assert.ok(m.get(4, 2, 7)[2].some((i) => edge.includes(C.idOf(i))), 'no edge beside it');
  const wall = { kind: 'wall', name: 'muro', ids: [1, 2, 3], twins: [], had: 0, wall: { horizontal: [1], vertical: [2], corner: [3], pole: [] } };
  L.save(lib, facts, wall, 'wall'); assert.deepStrictEqual(lib.walls.muro.pole, [[2, 1]]); assert.ok(lib.walls.muro.door.h);
  const both = L.merge([floor, { kind: 'ground', name: 'x', ids: [60102, 60200], twins: [60100], had: 1 }]);
  assert.deepStrictEqual([both.ids, both.twins, both.had, both.edge], [[60100, 60101, 60102, 60200], [60103], 1, edge]);
  const [stay, out] = L.split(floor, [60100, 60103]);
  assert.deepStrictEqual([stay.ids, stay.twins, out.ids, out.twins, stay.edge, out.edge], [[60101, 60102], [], [60100], [60103], edge, undefined]);
  assert.strictEqual(L.split({ kind: 'edge', name: '', ids: edge, twins: [], had: 0, edge, score: 80 }, [60001])[0].edge, undefined, 'a set with a piece missing');
  const rows = L.read({ groups: [floor, wall], same: [[5, 6]] }), plain = (s) => s.toLowerCase();
  assert.strictEqual(L.pick(rows, 'ground', 'GRA', true, plain).length, 1); assert.strictEqual(L.pick(rows, 'ground', '3', true, plain)[0].name, 'muro'); assert.strictEqual(L.pick([Object.assign({}, floor, { had: 3 })], 'ground', '', true, plain).length, 0);
});

test('a position is read in any form, and only a position', () => {
  for (const s of ['1023, 1044, 7', '{x = 1023, y = 1044, z = 7}', 'x="1023" y="1044" z="7"', 'Position(1023, 1044, 7)', 'centerx="1023" centery="1044" centerz="7"', '1023 1044 7', '(1023,1044,7)']) assert.deepStrictEqual(A.placeIn(s), [1023, 1044, 7], s);
  assert.deepStrictEqual(A.placeIn('100 200'), [100, 200]); for (const s of ['', 'rat', '2148', 'sala 3, 4', '1, 2, 16', '70000, 1, 7', '1 2 3 4']) assert.strictEqual(A.placeIn(s), null, s);
});
test('ids go on the chosen item of each tile, unique ids one by one in reading order', () => {
  const m = world(4, 2, lush), keys = C.rectKeys(0, 0, 3, 1, 7), id = 1740, put = new C.Tx(m, cat); for (const [x, y] of [[2, 0], [0, 1], [3, 1]]) { const t = put.get(x, y, 7); put.set(x, y, 7, [t[0], t[1], [...t[2], id, { i: 2148, n: 5 }]]); } put.commit();
  assert.deepStrictEqual(A.itemsIn(m, cat, keys), [[id, 3], [2148, 3]]); assert.strictEqual(A.count(m, cat, keys, id), 3); assert.strictEqual(A.count(m, cat, keys, 9), 0);
  const tx = new C.Tx(m, cat); assert.strictEqual(A.mark(tx, keys, id, { a: 47001 }), 3); assert.strictEqual(A.mark(tx, keys, id, { us: [5001, 5002, 5003] }), 3); tx.commit();
  assert.deepStrictEqual([[2, 0], [0, 1], [3, 1]].map(([x, y]) => m.get(x, y, 7)[2].slice(-2)), [5001, 5002, 5003].map((u) => [{ i: id, a: 47001, u }, { i: 2148, n: 5 }]));
  const off = new C.Tx(m, cat); A.mark(off, keys, id, { a: 0 }); A.mark(off, keys, id, { us: [0, 0, 0] }); off.commit(); assert.strictEqual(m.get(2, 0, 7)[2].slice(-2)[0], id);
});
test('the ruler, the outline of a rectangle and the closest name first', () => {
  const r = A.ruler([10, 10], [13, 20]); assert.deepStrictEqual([r.w, r.h, r.steps, r.straight], [4, 11, 10, 13]); assert.strictEqual(A.outline(5, 5, 1, 1, 7).length, 16); assert.strictEqual(A.outline(1, 1, 1, 1, 7).length, 1);
  assert.deepStrictEqual(A.best([['Casa do Porto'], ['Porto'], ['Aporto'], ['Porto Velho'], ['Águia']], 'porto').map((q) => q[0]), ['Porto', 'Porto Velho', 'Casa do Porto', 'Aporto']); assert.strictEqual(A.best([['Águia']], 'aguia').length, 1);
});
test('a piece of a sprite is lifted, turned and put down inside its frame', () => {
  const W = 8, sheet = new Array(64).fill(''); sheet[0] = 'aa0000'; sheet[1] = 'bb0000'; sheet[9] = 'cc0000'; const p = Q.lift((x, y) => sheet[y * W + x], [0, 0, 1, 1]);
  assert.deepStrictEqual(p.px, ['aa0000', 'bb0000', '', 'cc0000']); assert.deepStrictEqual(Q.mirror(p).px, ['bb0000', 'aa0000', 'cc0000', '']); assert.deepStrictEqual(Q.flip(p).px, ['', 'cc0000', 'aa0000', 'bb0000']); assert.deepStrictEqual(Q.turn(p).px, ['', 'aa0000', 'cc0000', 'bb0000']);
  let t = p; for (let i = 0; i < 4; i++) t = Q.turn(t); assert.deepStrictEqual(t, p);
  const w = Q.writes(p, 1, 0, W, W, { hole: [0, 0, 1, 1], fw: 4, fh: 4 }); assert.deepStrictEqual([...w].sort((a, b) => a[0] - b[0]), [[0, ''], [1, 'aa0000'], [2, 'bb0000'], [8, ''], [9, ''], [10, 'cc0000']]);
  assert.ok([...Q.writes(p, 3, 0, W, W, { fw: 4, fh: 4 }).keys()].every((i) => i % 4 === 3 || i % 4 === 0)); assert.strictEqual(Q.writes(p, 3, 0, W, W, { fw: 4, fh: 4 }).size, 2); // half of it past the frame stays out
  assert.deepStrictEqual([...Q.writes(p, 0, 0, W, W, { fw: 4, fh: 4, every: true, whole: true }).keys()].length, 16);
});

test('scripts of the owner (O1350): the header, a run and what is refused', () => {
  const S = require('./static/editor_scripts.js'), head = S.parse('// @titulo Meu script\n// @numero tam 9 3 40 Tamanho da mancha\n// @escolha modo a|b Modo\n// @chao solo\n// @andares 9\nconst x = 1; // @numero nao 1 1 1');
  assert.deepStrictEqual([head.title, head.floors, head.bad, head.params.map((p) => [p.id, p.kind, p.label])], ['Meu script', 3, [], [['tam', 'numero', 'Tamanho da mancha'], ['modo', 'escolha', 'Modo'], ['solo', 'chao', 'solo']]]);
  assert.deepStrictEqual(S.values(head.params, { tam: '99', modo: 'z', solo: lush }), { tam: 40, modo: 'a', solo: lush });
  assert.deepStrictEqual(['// @numero 1x 1 1 1', '// @nada x', '// @numero a 5 9 1', '// @escolha b'].map((t) => S.parse(t).bad.length), [1, 1, 1, 1]);
  const inside = new Function('return (' + S.INSIDE + ')')(), m = world(40, 40, lush), box = { x0: 5, y0: 5, x1: 24, y1: 24, z: 7 }, wall = Object.keys(cat.walls)[0];
  const play = (src, p, seed, keys) => { let got; inside({ src, p: p || {}, seed: seed || 1, box, floors: 0, keys, tiles: S.snapshot(m, cat, box, 0) }, (a) => { got = a; }); return got; };
  const put = (got, seed) => { const tx = new C.Tx(m, cat); return [S.lay(tx, got.orders, box, 0, {}, seed || 1), tx]; };
  for (const [name, src] of Object.entries(S.EXAMPLES)) { const h = S.parse(src), p = S.values(h.params, { chao: sand, parede: wall, peca: Object.keys(cat.doodads)[0] }), got = play(src, p); assert.deepStrictEqual([h.bad, got.error], [[], undefined], name); put(got); assert.deepStrictEqual(play(src, p).orders, got.orders, name + ' is not the same twice'); }
  const spots = S.EXAMPLES['Manchas de outro chão'], a = play(spots, { chao: sand, tamanho: 6, quanto: 50 }), [made, tx] = put(a); assert.ok(made.keys.size > 20 && made.keys.size < 400); for (const k of made.keys) assert.strictEqual(cat.groundName(tx.get(...unkey(k))), sand); assert.notDeepStrictEqual(play(spots, { chao: sand, tamanho: 6, quanto: 50 }, 2).orders, a.orders);
  assert.strictEqual(play('area.cada((x, y) => mapa.limpa(x, y));', {}, 1, ['6,6', '7,6']).orders.length, 2); // only the chosen tiles of a crooked selection
  const t = play('const t = mapa.tile(5, 5); diz(t.chao, t.livre, mapa.tile(1, 1), area.largura);'); assert.deepStrictEqual(t.lines, [`${lush} true null 20`]);
  assert.match(play('nada()').error, /nada/); assert.match(play('for (let i = 0; i < 300000; i++) mapa.limpa(5, 5);').error, /200 mil/);
  const no = (orders, what) => assert.throws(() => put({ orders }), what); no([['chao', 1, 5, 7, lush]], /saiu da área/); no([['chao', 5, 5, 6, lush]], /saiu da área/); no([['chao', 5.5, 5, 7, lush]], /saiu/); no([['chao', 5, 5, 7, '__proto__']], /Não há chão/); no([['item', 5, 5, 7, 1]], /id entre/); no([['apaga', 5, 5, 7, 1]], /não existe/); no('x', /não devolveu/);
  const [mob] = put({ orders: [['criatura', 8, 8, 7, 'Wolf']] }); assert.deepStrictEqual(mob.spawns, [{ x: 8, y: 8, z: 7, r: 1, m: [['Wolf', 0, 0, 60, 0, 2]] }]);
});

console.log(n + ' tests passed, ' + bad + ' failed');
process.exit(bad ? 1 : 0);
