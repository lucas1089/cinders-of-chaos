// node tools/forge/cutscene_test.js : the scene player of the Forge (static/cutscene_play.js, O1151) held to the client's own maths
// (cutscenelogic.lua through sceneplay.lua), then what is on the screen at some moments of a made up scene. Started by cutscene_test.py.
'use strict';
const assert = require('assert'), path = require('path'), { execFileSync } = require('child_process');
const P = require('./static/cutscene_play.js'), lua = process.argv[2] || 'luajit';
const V = JSON.parse(execFileSync(lua, [path.join(__dirname, 'sceneplay.lua'), 'frames'], { cwd: path.join(__dirname, '../../server') }));
for (const [g, now, want] of V.glide) assert.deepStrictEqual(P.glideAt({ fx: g[0], fy: g[1], tx: g[2], ty: g[3], t0: g[4], ms: g[5] }, now), want);
for (const [f, now, want] of V.fade) assert.strictEqual(Math.floor(P.fadeAt({ from: f[0], to: f[1], t0: f[2], ms: f[3] }, now) * 1000 + 0.5), want);
for (const [s, now, want] of V.shake) assert.deepStrictEqual(P.shakeAt({ t0: s[0], ms: s[1], px: s[2] }, now).map((v) => v + 0), want);
for (const [[dx, dy], want] of V.facing) assert.strictEqual(P.facing(0, 0, dx, dy, 3), want);
assert.ok(V.glide.length > 100 && V.shake.length > 100 && V.fade.length > 50);

const steps = [{ t: 0, k: 'bars', on: true }, { t: 0, k: 'fade', to: 1, ms: 0 }, { t: 100, k: 'fade', to: 0, ms: 100 }, { t: 200, k: 'actor', id: 'a', look: { type: 1 }, dx: 4, dy: 0, dir: 2 },
  { t: 300, k: 'text', text: 'Hi', pt: 'Oi', ms: 500 }, { t: 400, k: 'move', id: 'a', dx: 1, dy: 0, ms: 600 }, { t: 500, k: 'camera', dx: 3, dy: 1, ms: 200 }, { t: 1500, k: 'say', id: 'a', text: 'Kneel.', pt: 'Ajoelhe.' },
  { t: 1600, k: 'effect', fx: 7, dx: 1, dy: 0 }, { t: 2000, k: 'clear' }, { t: 2100, k: 'follow' }, { t: 2200, k: 'bars', on: false }];
assert.strictEqual(P.length(steps), 2200);
let s = P.at(steps, 50); assert.ok(s.bars && s.fade === 1 && s.actors.length === 0);
s = P.at(steps, 700); assert.deepStrictEqual([s.cam, s.actors[0].dir, s.actors[0].walking, s.caption.pt], [[3, 1], 3, true, 'Oi']); assert.ok(s.actors[0].x < 4 && s.actors[0].x > 1);
s = P.at(steps, 1550); assert.deepStrictEqual([s.actors[0].x, s.actors[0].walking, s.caption, s.says[0].text], [1, false, null, 'Kneel.']);
s = P.at(steps, 1650); assert.deepStrictEqual(s.effects, [{ fx: 7, x: 1, y: 0, age: 50 }]);
s = P.at(steps, 2200); assert.deepStrictEqual([s.bars, s.cam, s.actors.length], [false, [0, 0], 0]);
assert.deepStrictEqual(P.at(steps.slice().reverse(), 1550).actors[0].x, 1); // the order of the list does not matter
console.log('cutscene page player: ok');
