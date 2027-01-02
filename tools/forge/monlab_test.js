// node tools/forge/monlab_test.js : the loot simulator and the comparison of the monster tab (static/monlab.js, O1348). Started by forge_test.py.
'use strict';
const assert = require('assert'), L = require('./static/monlab.js');
const near = (a, b, part, what) => assert.ok(Math.abs(a - b) <= Math.abs(b) * part, `${what}: ${a}, not near ${b}`);
const list = L.rows([{ id: '2148', chance: '50000', countmax: '100' }, { id: '7', chance: '500', countmax: '1', comment: 'ring' }, { id: '8', chance: '100000', countmax: '3', countmin: '2' }, { id: 'x', chance: '9' }, { id: '9', chance: '0' }], [{ id: 11, chance: 2000, name: 'key', price: 5, source: 'rift' }], { 7: ['ring of ash', 900] }, 1);
assert.deepStrictEqual(list.map((r) => [r.id, r.name, r.p, r.min, r.max, r.gold, r.from]), [[2148, 'item 2148', 0.5, 1, 100, 1, ''], [7, 'ring of ash', 0.005, 1, 1, 900, ''], [8, 'item 8', 1, 2, 3, 0, ''], [11, 'key', 0.02, 1, 1, 5, 'rift']]);
assert.strictEqual(L.rows([{ id: 1, chance: 60000 }], [], {}, 3)[0].p, 1); // the rate never goes past certain
// the gaps give the same law as one roll a kill
const big = L.run(list, 400000, 3); near(big.rows[0].hits, 200000, 0.01, 'coins'); near(big.rows[0].pieces, 200000 * 50.5, 0.01, 'coin pieces'); near(big.rows[1].hits, 2000, 0.08, 'a rare one'); assert.strictEqual(big.rows[2].hits, 400000); near(big.rows[2].pieces, 1e6, 0.01, 'two or three'); assert.strictEqual(big.rows[2].wait, 0);
const plain = L.rng(5); let same = 0, wait = 0, now = 0; for (let i = 0; i < 400000; i++) { if (plain() < 0.005) { same++; now = 0; } else { now++; wait = Math.max(wait, now); } } near(big.rows[1].hits, same, 0.1, 'one roll a kill'); assert.ok(big.rows[1].wait > wait * 0.5 && big.rows[1].wait < wait * 2, 'the longest wait');
// nothing drops in a run that is too short: the whole run is the wait
const none = L.run([{ p: 1e-9, min: 1, max: 1, gold: 1 }], 50, 1); assert.deepStrictEqual(none.rows[0], { hits: 0, pieces: 0, gold: 0, wait: 50 });
const one = L.run([{ p: 1, min: 1, max: 1, gold: 2 }], 1, 1); assert.deepStrictEqual([one.gold, one.rows[0].wait], [2, 0]);
const s = L.simulate(list, 1000, 9, 200); assert.deepStrictEqual(L.simulate(list, 1000, 9, 200), s); assert.ok(s.low <= s.mid && s.mid <= s.high && s.low < s.high); near(s.each, 0.5 * 50.5 + 0.005 * 900 + 0.02 * 5, 0.0001, 'the expected gold'); near(s.mid, s.each * 1000, 0.05, 'the middle run'); near(s.rows[1].none, Math.pow(0.995, 1000), 1e-9, 'none at all'); assert.strictEqual(s.rows[1].every, 200);
const d = { editable: true, rate_loot: 1, added_loot: [], prices: {}, meta: { name: 'A', level: 90 }, model: { root: { name: 'A', experience: '300', speed: '200' }, health: { max: '1000' }, elements: [{ key: 'firePercent', value: '-20' }, { key: 'icePercent', value: '0' }], loot: [{ id: '2152', chance: '50000', countmax: '1' }, { id: '5', chance: '50000' }],
  attacks: [{ name: 'melee', interval: '2000', chance: '100', min: '0', max: '-100' }, { name: 'fire', interval: '1000', chance: '10', min: '-100', max: '-300' }, { name: 'speed', interval: '1000', chance: '10' }], defenses: { armor: '20', defense: '30', spells: [{ name: 'healing', interval: '1000', chance: '50', min: '10', max: '30' }] } } };
const f = L.facts(d); assert.deepStrictEqual([f.level, f.hp, f.attacks, f.hit, f.dps, f.heal, f.gold, f.some, f.armor, f.elements, f.xphp, f.goldhp], [90, 1000, 2, 300, 45, 10, 50, 0.75, 20, [['fire', -20]], 0.3, 50]);
assert.strictEqual(L.facts(d, Object.assign({}, d.model, { health: { max: '2000' } })).hp, 2000); // the open model, not the file
console.log('monlab: ok');
