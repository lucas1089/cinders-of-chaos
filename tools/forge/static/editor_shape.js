/* Cinders Forge map editor, irregular areas (O1068): any generator's plan cut to an outline that is no box, or to the shape the user selected,
   joined again, closed again with rock or walls, and given dead ends: winding arms that lead nowhere, some with a find at the tip.
   Stairs, bosses, houses, temples and whole rooms are never cut in half. Runs in the browser and in node. */
(function (root) {
  'use strict';
  const node = typeof module !== 'undefined', C = node ? require('./editor_core.js') : root.ForgeCore, G = node ? require('./editor_gen.js') : root.ForgeGen;
  const { noise, N4, N8, rng } = C, { VOID, FLOOR, ROCK, WALL, DOOR, PATH, WATER, ALT, GARDEN, OPEN, join } = G, T = Math.PI * 2;

  // an outline answers "how far out" for a point of the box (-1..1 both ways): under 1 is inside
  const seg = (u, v, a, b, c, d) => { const x = c - a, y = d - b, t = Math.max(0, Math.min(1, ((u - a) * x + (v - b) * y) / (x * x + y * y || 1))); return Math.hypot(u - a - x * t, v - b - y * t); };
  const lines = (list) => (u, v) => { let m = 9; for (const [a, b, c, d, q] of list) m = Math.min(m, seg(u, v, a, b, c, d) / q); return m; };
  const OUTLINES = {
    organico: { label: 'Orgânico', make: () => (u, v) => Math.hypot(u, v) / 0.9 },
    bracos: { label: 'Com braços', make: (r) => { const n = r.int(4, 6), a0 = r() * T, l = [[-0.1, 0, 0.1, 0, 0.42]]; for (let i = 0; i < n; i++) { const a = a0 + (i / n) * T + (r() - 0.5) * 0.5, b = a + (r() - 0.5) * 0.9; l.push([0, 0, Math.cos(a) * 0.55, Math.sin(a) * 0.55, 0.2], [Math.cos(a) * 0.55, Math.sin(a) * 0.55, Math.cos(b) * 0.88, Math.sin(b) * 0.88, 0.15]); } return lines(l); } },
    raiz: { label: 'Raiz', make: (r) => { const l = []; let x = (r() - 0.5) * 0.4; for (let i = 0; i < 5; i++) { const y = -0.85 + i * 0.34, nx = Math.max(-0.5, Math.min(0.5, x + (r() - 0.5) * 0.5)); l.push([x, y, nx, y + 0.34, 0.2]); const side = i % 2 ? 1 : -1; l.push([nx, y + 0.34, side * (0.62 + r() * 0.26), Math.min(0.88, y + 0.34 + (r() - 0.3) * 0.5), 0.14]); x = nx; } return lines(l); } },
    lua: { label: 'Meia-lua', make: (r) => { const a = r() * T, x = Math.cos(a) * 0.42, y = Math.sin(a) * 0.42; return (u, v) => Math.max(Math.hypot(u, v) / 0.94, 0.58 / Math.max(0.01, Math.hypot(u - x, v - y))); } },
    estrela: { label: 'Estrela torta', make: (r) => { const n = r.int(5, 7), a0 = r() * T; return (u, v) => Math.hypot(u, v) / (0.62 + 0.32 * Math.cos(Math.atan2(v, u) * n + a0)); } },
    serpente: { label: 'Serpente', make: (r) => { const l = [], a = r() * T, k = 1.4 + r() * 0.5; let p = null; for (let i = 0; i <= 14; i++) { const x = -0.86 + (i / 14) * 1.72, q = [x, Math.sin(a + x * T * k * 0.5) * 0.6]; if (p) l.push([...p, ...q, 0.23]); p = q; } return lines(l); } },
    bolsoes: { label: 'Bolsões ligados', make: (r) => { const l = [], n = r.int(4, 6), a0 = r() * T; for (let i = 0; i < n; i++) { const a = a0 + (i / n) * T, d = 0.42 + r() * 0.22, x = Math.cos(a) * d, y = Math.sin(a) * d; l.push([x, y, x + 0.01, y, 0.24 + r() * 0.1]); } return lines(l); } },
  };

  /** cuts plan `p` to an outline (a key of OUTLINES, 'sorteio', or {has(x, y)}), then digs `dead` (0..1) dead ends. Works in place. */
  function reshape(p, outline, dead, seed, isRock) {
    const r = rng(seed + 31), { w, h } = p, drawn = outline && typeof outline === 'object' ? outline : null, area = w * h;
    if (Math.min(w, h) < 13 && !drawn) return p;
    const may = drawn ? (x, y) => drawn.has(x, y) : () => true, core = (x, y) => may(x, y) && N8.every(([a, b]) => may(x + a, y + b));
    const count = () => p.floors[0].reduce((n, c) => n + (OPEN.has(c) ? 1 : 0), 0), before = count(), saved = p.floors.map((c) => c.slice());
    const filled = p.floors[0].reduce((n, c) => n + (c === ROCK ? 1 : 0), 0), rock = isRock || filled > area * 0.05;
    let rim = 0, walled = 0; // a building closes with walls, open land just ends
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) if ((x < 2 || y < 2 || x > w - 3 || y > h - 3) && p.get(x, y)) { rim++; if (p.get(x, y) === WALL) walled++; }
    const walls = !rock && !p.edge && walled > rim * 0.25, out = rock ? p.solid || ROCK : VOID;
    // what stays whole
    const whole = new Set(), hold = (x0, y0, x1, y1, f) => { for (let y = Math.max(0, y0); y <= Math.min(h - 1, y1); y++) for (let x = Math.max(0, x0); x <= Math.min(w - 1, x1); x++) whole.add(p.k(x, y, f)); };
    for (const l of p.links) for (const f of [l.f, l.f + l.d]) hold(l.x - 2, l.y - 3, l.x + 2, l.y + 3, f);
    for (const q of p.houses) hold(q.x0 - 1, q.y0 - 1, q.x1 + 1, q.y1 + 2, 0);
    for (const [x, y] of p.towns) hold(x - 4, y - 4, x + 4, y + 4, 0);
    if (p.boss) { const q = Math.min(11, Math.max(4, Math.floor(Math.min(w, h) * 0.36))); for (let y = -q; y <= q; y++) for (let x = -q; x <= q; x++) if (Math.hypot(x, y) <= q + noise(p.boss[0] + x, p.boss[1] + y, 4, seed) * 2 - 1) whole.add(p.k(p.boss[0] + x, p.boss[1] + y, 0)); }
    const key = drawn ? null : outline === 'sorteio' ? r.pick(Object.keys(OUTLINES)) : outline, form = key && OUTLINES[key] ? OUTLINES[key].make(r) : null, grain = Math.max(5, Math.min(w, h) / 5);
    if (drawn || form) for (let grow = 1; ; grow *= 1.14) {
      const inside = drawn ? (rock || walls ? core : may) : (x, y) => form((x / (w - 1)) * 2 - 1, (y / (h - 1)) * 2 - 1) + (noise(x, y, grain, seed + 5) - 0.5) * 0.7 + (noise(x, y, 3, seed + 9) - 0.5) * 0.22 < grow;
      p.floors.forEach((cells, f) => {
        const kept = new Set(whole), gone = [];
        if (!drawn) for (const [a, b, c, d, q] of p.rooms) if ((q || 0) === f && c - a < w * 0.6 && d - b < h * 0.6) { if (inside((a + c) >> 1, (b + d) >> 1)) { for (let y = b; y <= d; y++) for (let x = a; x <= c; x++) kept.add(p.k(x, y, f)); } else gone.push([a, b, c, d]); }
        for (const [a, b, c, d] of gone) for (let y = b; y <= d; y++) for (let x = a; x <= c; x++) if (!kept.has(p.k(x, y, f))) p.set(x, y, out, f);
        for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) if (cells[y * w + x] && !inside(x, y) && (drawn || !kept.has(p.k(x, y, f)))) cells[y * w + x] = out;
      });
      if (drawn || grow > 1.4 || count() >= Math.min(before * 0.25, before - 1)) break;
      p.floors.forEach((c, f) => c.set(saved[f]));
    }
    if (!count()) { p.floors.forEach((c, f) => c.set(saved[f])); return p; }
    if (rock) p.cut = p.cut || FLOOR;
    p.solid = out || p.solid;
    if (drawn) within(p, rock || walls ? core : may, out); else join(p, r, 7, rock ? 2 : 1);
    if (!rock) for (const c of p.floors) for (let i = 0; i < c.length; i++) if (c[i] === ROCK) c[i] = VOID;
    p.deadEnds = dead > 0 ? arms(p, r, dead, out, rock || walls ? core : may, walls) : [];
    if (walls) close(p);
    if (rock) trim(p, seed);
    if (drawn) for (const c of p.floors) for (let i = 0; i < c.length; i++) if (!may(i % w, Math.floor(i / w))) c[i] = VOID;
    // what stood on a tile that went away
    const lost = (x, y, f) => !p.open(x, y, f) && p.floors[f || 0][y * w + x] !== saved[f || 0][y * w + x];
    p.things = p.things.filter((t) => { if (!lost(t.x, t.y, t.f)) return true; p.keep.delete(p.k(t.x, t.y, t.f)); return false; });
    const cut = p.links.filter((l) => !p.open(l.x, l.y, l.f) || !p.open(l.x, l.y, l.f + l.d) || !p.open(l.x, l.y + l.out, l.f + l.d)); // a way between floors the shape cut goes on both floors
    p.links = p.links.filter((l) => !cut.includes(l)); p.things = p.things.filter((t) => !cut.some((l) => l.x === t.x && l.y === t.y && (t.f === l.f || t.f === l.f + l.d)));
    if (cut.length) { // a floor no way leads to any more goes
      const n = p.floors.map((c) => c.reduce((a, v) => a + (OPEN.has(v) ? 1 : 0), 0)), on = new Set([n.indexOf(Math.max(...n))]); for (let i = 0; i < p.floors.length; i++) for (const l of p.links) if (on.has(l.f) || on.has(l.f + l.d)) { on.add(l.f); on.add(l.f + l.d); }
      p.floors.forEach((c, f) => { if (!on.has(f)) c.fill(VOID); }); p.things = p.things.filter((t) => on.has(t.f));
    }
    if (drawn) p.houses = p.houses.filter((q) => { for (let y = q.y0; y <= q.y1; y++) for (let x = q.x0; x <= q.x1; x++) if (!may(x, y)) return false; return true; });
    p.notes = p.notes.filter(([x, y]) => !lost(x, y, 0)); p.houses = p.houses.filter((q) => !lost(q.door[0], q.door[1], 0)); p.towns = p.towns.filter(([x, y]) => p.open(x, y));
    passage(p);
    if (p.boss && !p.open(...p.boss)) p.boss = near(p, ...p.boss);
    if (p.entry && !p.open(...p.entry)) { const e = near(p, ...p.entry); if (e) { p.entry = [e[0], e[1], p.entry[2]]; if (p.packs) p.packs = Object.assign({}, p.packs, { away: p.entry }); } }
    return p;
  }
  function near(p, x, y) { let best = null; p.floors[0].forEach((c, i) => { if (!OPEN.has(c)) return; const a = i % p.w, b = (i - a) / p.w, d = Math.hypot(a - x, b - y); if (!best || d < best[2]) best = [a, b, d]; }); return best && best.slice(0, 2); }
  /** joins the open areas by ways that never leave a drawn shape; a shape in several parts keeps one area in each */
  function within(p, may, out) {
    p.floors.forEach((c, f) => {
      for (let guard = 0; guard < 60; guard++) {
        const rs = G.regions(p, f); rs.slice(1).filter((q) => q.length < 5).forEach((q) => q.forEach((i) => { c[i] = out; }));
        const list = rs.filter((q, i) => !i || q.length >= 5); if (list.length < 2) return;
        let made = false;
        for (const q of list.slice(1)) {
          const own = new Set(q), from = new Map(q.map((i) => [i, -1])), todo = q.slice(); let hit = -1;
          for (let n = 0; n < todo.length && hit < 0; n++) { const x = todo[n] % p.w, y = (todo[n] - x) / p.w; for (const [a, b] of N4) { const j = (y + b) * p.w + x + a; if (!p.in(x + a, y + b) || from.has(j) || !may(x + a, y + b)) continue; from.set(j, todo[n]); if (OPEN.has(c[j]) && !own.has(j)) { hit = j; break; } todo.push(j); } }
          if (hit < 0) continue;
          for (let i = from.get(hit); i >= 0 && !own.has(i); i = from.get(i)) c[i] = c[i] === WALL ? DOOR : p.cut || PATH;
          made = true; break;
        }
        if (!made) return;
      }
    });
  }
  /** a row of counters or shelves the outline made reach from wall to wall opens in its middle */
  function passage(p) {
    const row = (t) => /^(counter|shelf)/.test(t.what);
    p.floors.forEach((c, f) => { for (let guard = 0; guard < 30; guard++) {
      const shut = p.things.filter((t) => t.f === f && row(t) && p.open(t.x, t.y, f)); if (!shut.length) return;
      const old = shut.map((t) => c[t.y * p.w + t.x]); shut.forEach((t) => { c[t.y * p.w + t.x] = WALL; }); const own = new Map(); G.regions(p, f).forEach((q, i) => q.forEach((j) => own.set(j, i))); shut.forEach((t, i) => { c[t.y * p.w + t.x] = old[i]; });
      const cut = shut.filter((t) => new Set(N4.map(([a, b]) => own.get((t.y + b) * p.w + t.x + a)).filter((v) => v !== undefined)).size > 1); if (!cut.length) return;
      const mid = cut[cut.length >> 1], go = new Set(cut.filter((t) => Math.abs(t.x - mid.x) + Math.abs(t.y - mid.y) < 2)); p.things = p.things.filter((t) => !go.has(t));
    } });
  }
  /** open cells never touch the void: a wall stands round them */
  function close(p) { p.floors.forEach((_, f) => { const add = []; for (let y = 0; y < p.h; y++) for (let x = 0; x < p.w; x++) if (p.open(x, y, f)) for (const [a, b] of N8) { if (!p.in(x + a, y + b)) add.push([x, y]); else if (p.get(x + a, y + b, f) === VOID) add.push([x + a, y + b]); } for (const [x, y] of add) if (p.get(x, y, f) !== DOOR) p.set(x, y, WALL, f); }); }
  /** rock far from any open cell goes, so the mass itself has no straight side */
  function trim(p, seed) {
    p.floors.forEach((c, f) => { const { w, h } = p, dist = new Int16Array(w * h).fill(-1), list = []; c.forEach((v, i) => { if (v !== ROCK && v !== VOID) { dist[i] = 0; list.push(i); } });
      for (let n = 0; n < list.length; n++) { const i = list[n], x = i % w, y = (i - x) / w; if (dist[i] > 6) continue; for (const [a, b] of N8) { const j = i + b * w + a; if (x + a >= 0 && y + b >= 0 && x + a < w && y + b < h && dist[j] < 0) { dist[j] = dist[i] + 1; list.push(j); } } }
      for (let i = 0; i < c.length; i++) if (c[i] === ROCK && (dist[i] < 0 || dist[i] > 2 + noise(i % w, Math.floor(i / w), 5, seed + 77) * 3.4)) c[i] = VOID;
      const sea = new Uint8Array(w * h), far = []; for (let i = 0; i < c.length; i++) { const x = i % w, y = (i - x) / w; if (c[i] === VOID && (!x || !y || x === w - 1 || y === h - 1)) { sea[i] = 1; far.push(i); } } // no hole in the rock itself
      for (let n = 0; n < far.length; n++) { const x = far[n] % w, y = (far[n] - x) / w; for (const [a, b] of N4) { const j = far[n] + b * w + a; if (x + a >= 0 && y + b >= 0 && x + a < w && y + b < h && c[j] === VOID && !sea[j]) { sea[j] = 1; far.push(j); } } }
      for (let i = 0; i < c.length; i++) if (c[i] === VOID && !sea[i]) c[i] = ROCK; });
  }
  /** winding ways out of the open area that lead nowhere; they never touch another open cell */
  function arms(p, r, dead, out, may, walls) {
    const { w, h } = p, want = Math.max(1, Math.round((dead * w * h) / 260)), done = [], e = p.edge ? 0 : 2;
    for (let f = 0; f < p.floors.length; f++) {
      const c = p.floors[f], from = []; const free = (x, y) => x >= e && y >= e && x < w - e && y < h - e && (p.get(x, y, f) === out || p.get(x, y, f) === VOID) && may(x, y);
      c.forEach((v, i) => { if (!OPEN.has(v) || v === DOOR) return; const x = i % w, y = (i - x) / w; for (const [a, b] of N4) { const at = p.get(x + a, y + b, f); if (free(x + a, y + b) || (walls && at === WALL && free(x + 2 * a, y + 2 * b))) from.push([x, y, a, b]); } });
      let n = 0;
      for (let t = 0; t < want * 24 && n < want && from.length; t++) {
        const [sx, sy, a0, b0] = from[r.int(0, from.length - 1)], long = r.int(6, 9 + Math.floor(Math.min(w, h) / 6)), way = [], own = new Set(); let x = sx, y = sy, a = a0, b = b0;
        const clear = (q, u, step) => { for (let j = -2; j <= 2; j++) for (let i = -2; i <= 2; i++) if (p.open(q + i, u + j, f) && (step > 3 || Math.max(Math.abs(q + i - sx), Math.abs(u + j - sy)) > 4)) return false; for (let k = 0; k < way.length - 4; k++) if (Math.max(Math.abs(way[k][0] - q), Math.abs(way[k][1] - u)) < 3) return false; return true; };
        for (let s = 0; s < long; s++) {
          const turn = s > 1 && r() < 0.34 ? (r() < 0.5 ? [b, -a] : [-b, a]) : [a, b], opts = [turn, [a, b], [b, -a], [-b, a]]; let ok = null;
          for (const [i, j] of s < 2 ? [[a, b]] : opts) { const q = x + i, u = y + j; if (own.has(q + ',' + u) || (!free(q, u) && !(walls && s === 0 && p.get(q, u, f) === WALL)) || !clear(q, u, s)) continue; ok = [i, j]; break; }
          if (!ok) break; [a, b] = ok; x += a; y += b; way.push([x, y]); own.add(x + ',' + y);
        }
        if (way.length < 5) continue;
        const v = c[sy * w + sx] === PATH || c[sy * w + sx] === ALT ? FLOOR : c[sy * w + sx];
        const [tx, ty] = way[way.length - 1]; let bulb = r() < 0.55;
        if (bulb) for (let j = -2; j <= 2; j++) for (let i = -2; i <= 2; i++) if (!free(tx + i, ty + j) && !own.has((tx + i) + ',' + (ty + j))) bulb = false;
        for (const [q, u] of way) p.set(q, u, v, f);
        if (bulb) { for (const [i, j] of [[0, 0], ...N8]) p.set(tx + i, ty + j, v, f); if (r() < 0.7) p.add(tx, ty, r.pick(['ossos', 'bau', 'light', 'tumba']), f); }
        done.push([tx, ty, f]); n++;
      }
    }
    return done;
  }
  Object.assign(G, { OUTLINES, reshape });
  if (node) module.exports = { OUTLINES, reshape };
})(typeof window !== 'undefined' ? window : globalThis);
