/* Cinders Forge: a cutscene at a moment (O1151), without a page: the maths of the client (cutscenelogic.lua) and its clock (cutscene.lua).
   tools/forge/cutscene_test.js holds it to the client's own file. */
(function (root) {
  'use strict';
  const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v)), lerp = (a, b, f) => a + (b - a) * f, ease = (f) => { const q = clamp(f, 0, 1); return q * q * (3 - 2 * q); };
  /** the camera and the figures go tile by tile */
  function glideAt(g, now) { if (!g) return [0, 0, true]; const f = g.ms > 0 ? (now - g.t0) / g.ms : 1, e = ease(f); return [Math.floor(lerp(g.fx, g.tx, e) + 0.5), Math.floor(lerp(g.fy, g.ty, e) + 0.5), f >= 1]; }
  function fadeAt(d, now) { return d ? lerp(d.from, d.to, d.ms > 0 ? clamp((now - d.t0) / d.ms, 0, 1) : 1) : 0; }
  function shakeAt(s, now) {
    if (!s || s.ms <= 0) return [0, 0]; const f = (now - s.t0) / s.ms; if (f < 0 || f >= 1) return [0, 0];
    const amp = s.px * (1 - f), k = Math.floor((now - s.t0) / 40), sx = k % 2 === 0 ? 1 : -1, sy = Math.floor(k / 2) % 2 === 0 ? 1 : -1;
    return [Math.floor(amp * sx + 0.5), Math.floor(amp * sy * 0.6 + 0.5)];
  }
  function facing(ax, ay, bx, by, keep) { const dx = bx - ax, dy = by - ay; if (!dx && !dy) return keep; return Math.abs(dx) >= Math.abs(dy) ? (dx > 0 ? 1 : 3) : dy > 0 ? 2 : 0; }
  const length = (steps) => steps.reduce((n, s) => Math.max(n, s.t + Math.max(0, s.ms || 0)), 0);
  const sayFor = (text) => Math.max(3000, 60 * text.length); // how long the engine keeps a spoken text up
  /** everything on the screen at `now`: the steps played from the start, in time order */
  function at(steps, now) {
    const out = { bars: false, fade: 0, caption: null, cam: [0, 0], actors: [], says: [], effects: [], shake: [0, 0] }, actors = new Map(); let fade = null, glide = null, shake = null;
    const list = steps.map((s, i) => [s, i]).sort((a, b) => a[0].t - b[0].t || a[1] - b[1]);
    const settle = (a, t) => { if (!a.walk) return; const [x, y, done] = glideAt(a.walk, t); if (x !== a.x || y !== a.y) { const d = facing(a.x, a.y, x, y, a.dir); a.x = x; a.y = y; a.dir = d; } a.walking = !done; if (done) a.walk = null; };
    let seen = 0;
    const walkTo = (t) => { for (let q = seen; q < t; q += 30) for (const a of actors.values()) settle(a, q); for (const a of actors.values()) settle(a, t); seen = t; };
    for (const [s] of list) {
      if (s.t > now) break;
      walkTo(s.t); const a = s.id && actors.get(s.id);
      if (s.k === 'bars') out.bars = !!s.on;
      else if (s.k === 'fade') fade = { from: fadeAt(fade, s.t), to: s.to, t0: s.t, ms: s.ms || 0 };
      else if (s.k === 'text') out.caption = { text: s.text, pt: s.pt, until: s.t + Math.max(s.ms || 0, 1200) };
      else if (s.k === 'camera') { const [x, y] = glideAt(glide, s.t); glide = { fx: x, fy: y, tx: s.dx, ty: s.dy, t0: s.t, ms: s.ms || 0 }; }
      else if (s.k === 'follow') glide = null;
      else if (s.k === 'actor') actors.set(s.id, { id: s.id, look: s.look, x: s.dx, y: s.dy, dir: s.dir === undefined ? 2 : s.dir, walk: null, walking: false });
      else if (s.k === 'move') { if (a) a.walk = { fx: a.x, fy: a.y, tx: s.dx, ty: s.dy, t0: s.t, ms: s.ms || 0 }; }
      else if (s.k === 'face') { if (a) a.dir = s.dir; }
      else if (s.k === 'say') { if (a && now < s.t + sayFor(s.text)) out.says.push({ id: s.id, x: a.x, y: a.y, text: s.text, pt: s.pt }); }
      else if (s.k === 'effect') out.effects.push({ fx: s.fx, x: s.dx, y: s.dy, age: now - s.t });
      else if (s.k === 'clear') { if (s.id) actors.delete(s.id); else actors.clear(); }
      else if (s.k === 'shake') shake = { t0: s.t, ms: s.ms || 0, px: s.px };
    }
    walkTo(now); if (out.caption && now >= out.caption.until) out.caption = null;
    out.fade = fadeAt(fade, now); out.cam = glideAt(glide, now).slice(0, 2); out.shake = shakeAt(shake, now); out.actors = [...actors.values()];
    return out;
  }
  const api = { glideAt, fadeAt, shakeAt, facing, length, at, sayFor };
  if (typeof module === 'object' && module.exports) module.exports = api; else root.ForgeScenePlay = api;
})(this);
