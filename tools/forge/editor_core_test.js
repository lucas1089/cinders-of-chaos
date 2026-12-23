/* The rules and generators of the Forge map editor, without a page. Run: node tools/forge/editor_core_test.js CATALOG.json
   (forge_test.py writes the catalogue from the repository's own brushes and runs this). */
'use strict';
const assert = require('assert');
const fs = require('fs');
const C = require('./static/editor_core.js');
const G = require('./static/editor_gen.js');
const K = require('./static/editor_learned.js');
K.setModel(JSON.parse(fs.readFileSync(__dirname + '/data/map_model.json', 'utf8')));
const raw = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const cat = new C.Catalog(raw);
if (process.argv[4]) for (const [id, f] of Object.entries(JSON.parse(fs.readFileSync(process.argv[4], 'utf8')))) cat.learn(Number(id), f); // the real items of a server and client
else for (const t of Object.values(G.THEMES)) for (const [id] of cat.grounds[t.water].items) if (!cat.facts.has(id)) cat.learn(id, { o: 0, b: 1 }); // items.otb: no theme's water can be walked
const { key, unkey } = C;
let n = 0;
let bad = 0;
const test = (name, fn) => { try { fn(); n++; } catch (e) { bad++; console.error('FAIL ' + name + ': ' + e.message); } };
const world = (w, h, name, z) => { const m = new C.World(), tx = new C.Tx(m, cat); C.paintGround(tx, C.rectKeys(0, 0, w - 1, h - 1, z === undefined ? 7 : z), name, {}, C.rng(1)); tx.commit(); return m; };
const lush = 'cinders thick lush grass', sand = 'cinders fine sand';

test('edges and walls answer like the area generator', () => {
  const lua = process.argv[3] ? JSON.parse(fs.readFileSync(process.argv[3], 'utf8')) : null;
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
test('tidying keeps every thing and a way through', () => {
  for (const pattern of ['trilha', 'clareira', 'sala', 'corredor', 'natural', 'tatico']) for (let s = 1; s < 6; s++) {
    const m = world(24, 16, lush), tx = new C.Tx(m, cat), keys = C.rectKeys(0, 0, 23, 15, 7); C.paintDoodad(tx, keys, ['boulders', 'grass_tufts'], C.rng(s), 0.25); tx.commit();
    const count = () => keys.reduce((a, k) => a + m.get(...unkey(k))[2].length, 0), had = count(), t = new C.Tx(m, cat), res = C.organize(t, keys, pattern, s); t.commit();
    assert.strictEqual(count(), had - res.left); assert.ok(res.left < 12, pattern + res.left);
    const open = keys.filter((k) => cat.walkable(m.get(...unkey(k)))); assert.ok(res.way.every((k) => cat.walkable(m.get(...unkey(k)))));
    const seen = C.reach((x, y, z) => m.get(x, y, z), cat, res.way[0]); assert.ok(open.filter((k) => !seen.has(k)).length <= 2, pattern + s);
  }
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
function allReached(m, keys, label) {
  const pc = cat.pieces, has = (x, y, z, id) => { const t = m.get(x, y, z); return !!t && t[2].some((i) => C.idOf(i) === id); };
  const open = keys.filter((k) => cat.walkable(m.get(...unkey(k)), true)), get = (x, y, z) => m.get(x, y, z), seen = new Set(), todo = [open[0]];
  assert.ok(open.length > 20, label + ' open ' + open.length);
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
for (const kind of Object.keys(G.KINDS)) test('generator ' + kind, () => {
  for (const [w, h] of [[40, 40], [64, 44]]) for (let s = 1; s < 9; s++) {
    const run = () => { const m = new C.World(), tx = new C.Tx(m, cat), p = G.make(kind, w, h, s, { floors: 1 + (s % 3) }), got = G.paintPlan(tx, p, 100, 100, 7, Object.keys(G.THEMES)[s % 11], s, { monsters: ['Rat', 'Bat'] }); return [m, tx.commit(), got, p]; };
    const [m, ch, got] = run(), label = `${kind} ${w}x${h} seed ${s}`;
    if (s === 1) assert.strictEqual(JSON.stringify(run()[1]), JSON.stringify(ch));
    assert.ok(ch.every(([x, y]) => x >= 100 && y >= 100 && x < 100 + w && y < 100 + h), label);
    if (!G.KINDS[kind].bare) allReached(m, ch.map((c) => key(c[0], c[1], c[2])), label);
    for (const q of got.spawns) for (const c of q.m) assert.ok(cat.walkable(m.get(q.x + c[1], q.y + c[2], q.z)), label + ' spawn');
    if (kind === 'hunt') assert.ok(got.spawns.reduce((a, q) => a + q.m.length, 0) > 8, label);
    if (kind === 'cidade' || kind === 'vila') { assert.strictEqual(got.towns.length, 1, label); assert.ok(cat.walkable(m.get(...got.towns[0])), label + ' temple'); if (w > 50) assert.ok(got.houses.length, label); for (const q of got.houses) assert.ok(cat.walkable(m.get(...q.entry)), label + ' house entry'); }
  }
});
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
  const m = new C.World(), tx = new C.Tx(m, cat), got = G.world(tx, 200, 200, 7, 170, 2, { hunts: 3, learned: true }), ch = tx.commit(); assert.strictEqual(got.towns.length, 1); assert.ok(got.spawns.length > 5);
  allReached(m, [key(...got.towns[0]), ...ch.map((c) => key(c[0], c[1], c[2]))], 'learned world');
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
console.log(n + ' tests passed, ' + bad + ' failed');
process.exit(bad ? 1 : 0);
