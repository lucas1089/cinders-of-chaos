// node website/tests/chaos_worldmap_core_test.js: the public world map (O1351): the search, the links, what shows at a zoom, the regions
// (chaos-worldmap-core.js) and the scale both maps of the site use (chaos-botmap-core.js crs).
'use strict';
const assert = require('assert');
const W = require('../overlay/plugins/chaos/assets/js/chaos-worldmap-core.js');
const C = require('../overlay/plugins/chaos/assets/js/chaos-botmap-core.js');

const hunt = { kind: 'hunt', name: 'Poço de Brenmoor', line: 'Caçada para os níveis 10 a 15. Prólogo.', level: [10, 15] };
const npc = { kind: 'npc', name: 'Cassian Auric', line: 'O banco: deposite ouro.', city: 'Ostenvale' };
const oracle = { kind: 'npc', name: 'Ascendant Oracle', line: 'At level 100.' };
for (const [p, q, want] of [[hunt, 'poco', true], [hunt, '  POÇO  bren ', true], [hunt, 'cacada', true], [hunt, '12', true], [hunt, '16', false],
	[hunt, '1', false], [npc, 'banco ostenvale', true], [npc, 'banco brenmoor', false], [npc, '12', false], [oracle, '100', true], [oracle, '10', false], [npc, '', true]]) {
	assert.strictEqual(W.matches(p, q), want, `${p.name} / "${q}"`);
}

assert.deepStrictEqual(W.parseHash(W.placeHash('npc.cassian-auric@ostenvale')), { id: 'npc.cassian-auric@ostenvale' });
assert.deepStrictEqual(W.parseHash(W.viewHash(40100, 41200, 7, 2.26)), { x: 40100, y: 41200, z: 7, zoom: 2.5 });
assert.deepStrictEqual(W.parseHash(W.viewHash(1, 2, 5, -0.5)), { x: 1, y: 2, z: 5, zoom: -0.5 });
for (const bad of ['', '#', '#m=', '#m=<b>', '#m=a b', '#at=1,2,3', '#at=1,2,3,99', '#at=a,2,7,1', '#chaos-nav']) {
	assert.strictEqual(W.parseHash(bad), null, bad);
}

assert.ok(W.shown('city', 0, 4) && W.shown('hunt', 0, 4) && !W.shown('npc', 2, 4) && W.shown('npc', 3, 4));
assert.ok(W.named('city', 0, 4) && !W.named('hunt', 1, 4) && W.named('hunt', 2, 4) && !W.named('npc', 4, 4) && W.named('npc', 5, 4));
assert.deepStrictEqual([5, 7, 9].map((z) => W.floorName(z, 'Ground')), ['+2', 'Ground', '-2']);

const regions = [{ id: 'land', box: [0, 0, 100, 100, 7] }, { id: 'sky', box: [50, 50, 200, 200, 5] }];
assert.strictEqual(W.regionAt(regions, 10, 10, 7).id, 'land');
assert.strictEqual(W.regionAt(regions, 60, 60, 7).id, 'land');
assert.strictEqual(W.regionAt(regions, 60, 60, 5).id, 'sky');
assert.strictEqual(W.regionAt(regions, 300, 10, 7), null);

// a map unit is one tile of 256 px at zoom 0: with Leaflet's own simple CRS (1 px a unit) the world is a dot
const simple = { infinite: true, scale: (z) => Math.pow(2, z), zoom: (s) => Math.log(s) / Math.LN2 };
const crs = C.crs({ CRS: { Simple: simple } });
assert.strictEqual(crs.infinite, true);
assert.deepStrictEqual([0, 1, 4].map(crs.scale), [256, 512, 4096]);
assert.strictEqual(crs.zoom(crs.scale(3)), 3);
assert.strictEqual(simple.scale(0), 1);
const meta = { origin: [1000, 2000], span0: 512 };
assert.strictEqual(C.toLatLng(meta, 1512, 2000)[1] * crs.scale(4) - C.toLatLng(meta, 1000, 2000)[1] * crs.scale(4), 4096); // 512 tiles of 8 px
console.log('chaos_worldmap_core_test: OK');
