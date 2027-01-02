/* Cinders Forge map editor, a whole natural region (O1346): lakes, rivers with their branches, mountains with a top to walk on, trails that look for
   the easy ground, fords and bridges, ruins, camps and caves under it all. Three floors of one Plan of editor_gen.js: top, land, caves.
   Also the line through points of the tool "Traçado" and the shapes of Shift + drag. Runs in the browser and in node. */
(function (root) {
  'use strict';
  const node = typeof module !== 'undefined', C = node ? require('./editor_core.js') : root.ForgeCore, G = node ? require('./editor_gen.js') : root.ForgeGen;
  const { noise, N4, N8, key } = C, { VOID, FLOOR, ROCK, WALL, DOOR, PATH, WATER, ALT, GARDEN, OPEN, Plan, regions, join, settle, stairs, hole } = G;
  const LAND = 1, CAVE = 2, clamp = (v, a, b) => Math.max(a, Math.min(b, v));
  /** what the page lets the owner move, 0 to 1 */
  const DIALS = [['agua', 'Lagos', 0.35], ['rios', 'Rios', 0.5], ['serra', 'Montanhas', 0.45], ['mata', 'Mata', 0.5], ['ruinas', 'Ruínas', 0.4], ['acampa', 'Acampamentos', 0.4], ['cavernas', 'Cavernas', 0.5]];

  /** the value under which `share` of the numbers lie */
  function cut(list, share) { const s = Float32Array.from(list).sort(); return s.length ? s[clamp(Math.floor(s.length * share), 0, s.length - 1)] : 0; }
  /** every cell takes what most of its 3 x 3 has, so no edge frays */
  function calm(mask, w, h, rounds) {
    for (let n = 0; n < rounds; n++) { const was = mask.slice(); for (let y = 1; y < h - 1; y++) for (let x = 1; x < w - 1; x++) { let c = 0; for (let b = -1; b < 2; b++) for (let a = -1; a < 2; a++) c += was[(y + b) * w + x + a]; mask[y * w + x] = c >= 5 ? 1 : 0; } }
    return mask;
  }
  /** patches of a mask under `small` cells go */
  function weed(mask, w, h, small) {
    const seen = new Uint8Array(w * h);
    for (let i = 0; i < mask.length; i++) {
      if (!mask[i] || seen[i]) continue; const l = [i]; seen[i] = 1;
      for (let n = 0; n < l.length; n++) { const x = l[n] % w, y = (l[n] - x) / w; for (const [a, b] of N4) { const j = (y + b) * w + x + a; if (x + a >= 0 && y + b >= 0 && x + a < w && y + b < h && mask[j] && !seen[j]) { seen[j] = 1; l.push(j); } } }
      if (l.length < small) for (const j of l) mask[j] = 0;
    }
    return mask;
  }
  /** the cheapest way between two cells of a grid whose cells cost cost[i]; cells of the way, or null */
  function route(cost, w, h, from, to) {
    const dist = new Float64Array(w * h).fill(Infinity), back = new Int32Array(w * h).fill(-1), heap = [[0, from]]; dist[from] = 0;
    const push = (e) => { let i = heap.push(e) - 1; while (i) { const u = (i - 1) >> 1; if (heap[u][0] <= e[0]) break; heap[i] = heap[u]; i = u; } heap[i] = e; };
    const pop = () => { const top = heap[0], e = heap.pop(); if (heap.length) { let i = 0; for (;;) { let k = 2 * i + 1; if (k >= heap.length) break; if (k + 1 < heap.length && heap[k + 1][0] < heap[k][0]) k++; if (heap[k][0] >= e[0]) break; heap[i] = heap[k]; i = k; } heap[i] = e; } return top; };
    while (heap.length) {
      const [d, i] = pop(); if (i === to) break; if (d > dist[i]) continue; const x = i % w, y = (i - x) / w;
      for (const [a, b] of N8) { if (x + a < 0 || y + b < 0 || x + a >= w || y + b >= h) continue; const j = i + b * w + a, q = d + cost[j] * (a && b ? 1.42 : 1); if (q < dist[j]) { dist[j] = q; back[j] = i; push([q, j]); } }
    }
    if (from !== to && back[to] < 0) return null;
    const out = [to]; while (out[0] !== from) out.unshift(back[out[0]]); return out;
  }

  function region(w, h, r, o) {
    const q = {}; for (const [k, , v] of DIALS) { const g = Number(((o || {}).region || {})[k]); q[k] = Number.isFinite(g) ? clamp(g, 0, 1) : v; }
    const p = new Plan(w, h, 3, VOID), s = r.int(1, 1e6), n = w * h, big = Math.max(9, Math.min(w, h) / 5), I = (x, y) => y * w + x, land = (x, y) => p.get(x, y, LAND);
    p.edge = true; p.ground = LAND; p.noRing = [true, true, false]; p.cut = PATH; p.under = CAVE;
    const field = (seed, size) => { const out = new Float32Array(n); for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) out[I(x, y)] = noise(x, y, size, s + seed) * 0.7 + noise(x, y, size / 3, s + seed + 1) * 0.3; return out; };
    // ---- the lie of the land: low ground holds the lakes, high ground is rock
    const high = field(1, big), wet = new Uint8Array(n), rock = new Uint8Array(n), low = cut(high, q.agua * 0.3), top = cut(high, 1 - q.serra * 0.36);
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) { const i = I(x, y), m = Math.min(x, y, w - 1 - x, h - 1 - y); if (q.agua && m > 1 && high[i] < low) wet[i] = 1; if (q.serra && m > 3 && high[i] > top) rock[i] = 1; }
    weed(calm(wet, w, h, 2), w, h, 16); weed(calm(rock, w, h, 2), w, h, 30);
    p.floors[LAND].fill(GARDEN); for (let i = 0; i < n; i++) if (wet[i]) p.floors[LAND][i] = WATER; else if (rock[i]) p.floors[LAND][i] = ROCK;
    // ---- rivers wind from side to side; a branch comes down from the heights and meets the first one
    const bed = (a, b, wide, seed) => {
      const len = Math.hypot(b[0] - a[0], b[1] - a[1]), nx = (a[1] - b[1]) / (len || 1), ny = (b[0] - a[0]) / (len || 1), line = [], steps = Math.ceil(len * 1.6);
      for (let i = 0; i <= steps; i++) { const t = i / steps, ease = Math.min(1, t * 5, (1 - t) * 5), off = ((noise(t * len, 3, 15, seed) - 0.5) * 1.5 + (noise(t * len, 9, 6, seed) - 0.5) * 0.5) * Math.min(len * 0.32, 22) * ease, x = a[0] + (b[0] - a[0]) * t + nx * off, y = a[1] + (b[1] - a[1]) * t + ny * off; line.push([x, y]); p.disc(x, y, wide * (0.8 + 0.5 * noise(t * len, 5, 7, seed)), WATER, LAND); }
      return line;
    };
    const many = q.rios ? Math.max(1, Math.round(q.rios * Math.sqrt(n) / 55)) : 0;
    for (let i = 0; i < many; i++) {
      const down = (i + (r() < 0.5 ? 1 : 0)) % 2 === 0, at = (v) => Math.round(v * (0.2 + 0.6 * r())), a = down ? [at(w), 0] : [0, at(h)], b = down ? [at(w), h - 1] : [w - 1, at(h)], wide = 1.5 + Math.min(1.6, n / 30000), line = bed(a, b, wide, s + 40 + i);
      if (q.rios > 0.3 && Math.min(w, h) > 45) { const m = line[Math.floor(line.length * (0.35 + 0.3 * r()))]; let best = null; for (let t = 0; t < 40; t++) { const x = r.int(4, w - 5), y = r.int(4, h - 5), d = Math.hypot(x - m[0], y - m[1]); if (d > Math.min(w, h) * 0.3 && (!best || high[I(x, y)] > best[2])) best = [x, y, high[I(x, y)]]; } if (best) bed(best, m, 1.1, s + 60 + i); }
    }
    // a pocket of land the water cut off goes under; a bigger one gets a way later
    for (const l of regions(p, LAND).slice(1)) if (l.length < 24) for (const i of l) p.floors[LAND][i] = l.some((c) => { const x = c % w, y = (c - x) / w; return N4.some(([a, b]) => land(x + a, y + b) === WATER); }) ? WATER : ROCK;
    // ---- shores of lakes, wider here and narrower there
    for (let y = 1; y < h - 1; y++) for (let x = 1; x < w - 1; x++) if (land(x, y) === GARDEN) { const k = noise(x, y, 8, s + 9); if (k > 0.35 && (N8.some(([a, b]) => wet[I(x + a, y + b)]) || (k > 0.6 && N8.some(([a, b]) => p.in(x + 2 * a, y + 2 * b) && wet[I(x + 2 * a, y + 2 * b)])))) p.set(x, y, ALT, LAND); }
    // ---- places: a way in on two to four sides, ruins, camps, mouths of caves
    const taken = [], clear = (x, y, m, gap) => { if (taken.some((t) => Math.hypot(t[0] - x, t[1] - y) < gap + t[2])) return false; for (let b = -m; b <= m; b++) for (let a = -m; a <= m; a++) { const v = land(x + a, y + b); if (v !== GARDEN && v !== ALT) return false; } return true; };
    const site = (m, gap) => { for (let t = 0; t < 160; t++) { const x = r.int(m + 3, w - m - 4), y = r.int(m + 3, h - m - 4); if (clear(x, y, m, gap)) { taken.push([x, y, m]); return [x, y]; } } return null; };
    const gates = []; for (const [a, b] of r.shuffle([[0, 1], [0, -1], [1, 0], [-1, 0]])) { if (gates.length > 2 && r() < 0.5) break; for (let t = 0; t < 40; t++) { const x = a ? (a > 0 ? w - 2 : 1) : r.int(5, w - 6), y = b ? (b > 0 ? h - 2 : 1) : r.int(5, h - 6); if (OPEN.has(land(x, y)) && N8.every(([c, d]) => OPEN.has(land(x + c, y + d)))) { gates.push([x, y]); break; } } }
    const per = n / 2600, count = (k, v) => (q[k] ? Math.max(1, Math.round(q[k] * per * v)) : 0), goals = gates.slice(), holes = [];
    for (let i = count('cavernas', 1.4); i > 0; i--) { const c = site(2, 16); if (c) { holes.push(c); goals.push([c[0], c[1] + 1]); } }
    const camps = []; for (let i = count('acampa', 1.2); i > 0; i--) { const c = site(4, 9); if (c) { camps.push(c); goals.push([c[0], c[1] + 2]); } }
    for (let i = count('ruinas', 1.3); i > 0; i--) {
      const c = site(5, 7); if (!c) continue; const a = r.int(3, 4), b = r.int(3, 4), [x, y] = c, z = r.int(1, 1e6);
      p.room(x - a, y - b, x + a, y + b, LAND); p.set(x, y + b, FLOOR, LAND); goals.push([x, y + b + 1]);
      for (let v = y - b; v <= y + b; v++) for (let u = x - a; u <= x + a; u++) { const k = noise(u, v, 3, z); if (land(u, v) === WALL && k > 0.56) p.set(u, v, k > 0.72 ? GARDEN : FLOOR, LAND); else if (land(u, v) === FLOOR && k > 0.68) p.set(u, v, GARDEN, LAND); }
      for (const t of r.shuffle(['entulho', 'ossos', 'caixa', 'statue', 'barril']).slice(0, 3)) p.add(x + r.int(1 - a, a - 1), y + r.int(1 - b, b - 2), t, LAND); p.notes.push([x, y, 'Ruína']);
    }
    // ---- trails: coarse cells, each with the price of a step there, so a trail goes round a lake and takes a pass only when it pays
    const f = Math.max(1, Math.ceil(Math.sqrt(n / 9000))), cw = Math.ceil(w / f), ch = Math.ceil(h / f), cost = new Float32Array(cw * ch);
    const mid = (c) => clamp(c * f + (f >> 1), 0, 1e9), price = () => { for (let y = 0; y < ch; y++) for (let x = 0; x < cw; x++) { const a = Math.min(w - 1, mid(x)), b = Math.min(h - 1, mid(y)), v = land(a, b); cost[y * cw + x] = (v === PATH ? 0.5 : v === WATER ? 7 : v === ROCK ? 11 : v === WALL ? 40 : 1 + 2.4 * noise(a, b, 7, s + 21)) + (Math.min(a, b, w - 1 - a, h - 1 - b) < 3 ? 3 : 0); } };
    const cellOf = ([x, y]) => clamp(Math.floor(y / f), 0, ch - 1) * cw + clamp(Math.floor(x / f), 0, cw - 1);
    const crossings = [];
    const trail = (a, b) => {
      price(); const got = route(cost, cw, ch, cellOf(a), cellOf(b)); if (!got) return;
      const pts = [a, ...got.slice(1, -1).map((i) => [Math.min(w - 1, mid(i % cw)), Math.min(h - 1, mid(Math.floor(i / cw)))]), b], cells = []; for (let i = 1; i < pts.length; i++) cells.push(...C.line(...pts[i - 1], ...pts[i]).slice(cells.length ? 1 : 0));
      const was = cells.map(([x, y]) => land(x, y)); let k = 0;
      while (k < cells.length) {
        let e = k; while (e < cells.length && (was[e] === WATER) === (was[k] === WATER)) e++;
        if (was[k] === WATER) { // shallow water: a ford of shore ground with soft ends; deep: a bridge. Both three wide, so two players pass
          const ford = e - k < 7 && r() < 0.55, [x, y] = cells[(k + e) >> 1]; crossings.push([x, y, ford]);
          for (let i = Math.max(0, k - 1); i < Math.min(cells.length, e + 1); i++) for (let c = -1; c < 2; c++) for (let d = -1; d < 2; d++) if (land(cells[i][0] + c, cells[i][1] + d) === WATER) p.set(cells[i][0] + c, cells[i][1] + d, ford ? ALT : PATH, LAND);
        } else for (let i = k; i < e; i++) {
          const [x, y] = cells[i]; if (was[i] === ROCK || N8.some(([c, d]) => land(x + c, y + d) === ROCK)) p.disc(x, y, 3.3, GARDEN, LAND, (c, d) => land(c, d) === ROCK); // a pass wide enough for the rock's own edge
          for (const [c, d] of [[0, 0], [1, 0], [0, 1]]) { const v = land(x + c, y + d); if (v === GARDEN || v === ALT) p.set(x + c, y + d, PATH, LAND); }
        }
        k = e;
      }
    };
    if (goals.length > 1) { const inn = [goals[0]], out = goals.slice(1), far = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]); while (out.length) { let b = [1e9]; out.forEach((c, i) => inn.forEach((d) => { const v = far(c, d); if (v < b[0]) b = [v, i, d]; })); const [c] = out.splice(b[1], 1); trail(b[2], c); inn.push(c); } for (let i = Math.floor(goals.length / 4); i > 0; i--) { const a = r.pick(goals), c = r.pick(goals); if (a !== c) trail(a, c); } }
    // ---- what is still cut off gets a trail of its own, the biggest first
    for (let i = 0; i < 14; i++) { const l = regions(p, LAND); if (l.length < 2 || l[1].length < 24) break; const at = (c) => [c % w, Math.floor(c / w)], a = at(l[1][l[1].length >> 1]); let b = null; for (let k = 0; k < l[0].length; k += 1 + (l[0].length >> 9)) { const c = at(l[0][k]), d = Math.hypot(a[0] - c[0], a[1] - c[1]); if (!b || d < b[0]) b = [d, c]; } trail(a, b[1]); }
    p.solid = ROCK; p.only = [LAND]; join(p, r, 12, 2); settle(p, LAND); join(p, r, 12, 3);
    // ---- the tops: the heart of each mountain, one floor up, only where a stair leads
    const inner = (x, y) => land(x, y) === ROCK && N8.every(([a, b]) => land(x + a, y + b) === ROCK);
    for (let y = 1; y < h - 1; y++) for (let x = 1; x < w - 1; x++) if (inner(x, y)) p.set(x, y, FLOOR, 0);
    const free = (x, y) => p.open(x, y, LAND) && !N8.some(([a, b]) => land(x + a, y + b) === ROCK), plot = regions(p, 0);
    for (const l of plot) {
      const mine = new Set(l), may = [];
      if (l.length >= 14) for (const i of l) { const x = i % w, y = (i - x) / w + 1; if (land(x, y) === ROCK && land(x - 1, y) === ROCK && land(x + 1, y) === ROCK && p.open(x, y + 1, LAND) && free(x, y + 2) && mine.has(i - w)) may.push([x, y]); }
      if (!may.length && l.length >= 30) { // no foot of this mountain has room: the widest gap in front of it is dug clear
        const at = r.shuffle(l.slice()).map((i) => [i % w, Math.floor(i / w) + 1]).find(([x, y]) => y + 5 < h && mine.has((y - 2) * w + x) && land(x, y) === ROCK && p.open(x, y + 1, LAND) && p.open(x, y + 2, LAND) && p.open(x, y + 3, LAND));
        if (at) { const [x, y] = at; for (let v = y + 1; v < y + 5; v++) for (let u = x - 2; u < x + 3; u++) if (p.in(u, v) && land(u, v) === ROCK) { p.set(u, v, GARDEN, LAND); for (const [a, b] of [[0, 0], ...N8]) p.set(u + a, v + b, VOID, 0); } if (land(x - 1, y) === ROCK && land(x + 1, y) === ROCK) may.push(at); }
      }
      if (!may.length) { for (const i of l) p.floors[0][i] = VOID; continue; }
      const a = r.pick(may), b = l.length > 130 ? may.find((c) => Math.hypot(c[0] - a[0], c[1] - a[1]) > 12) : null; stairs(p, a[0], a[1], LAND); if (b) stairs(p, b[0], b[1], LAND);
    }
    const up = new Set(p.links.map((l) => (l.y - 1) * w + l.x)); for (const l of regions(p, 0)) if (!l.some((i) => up.has(i))) for (const i of l) p.floors[0][i] = VOID;
    // ---- caves: rough halls under their mouths, joined by tunnels, so one mouth is the way out of another
    for (const [x, y] of holes) {
      if (!p.open(x, y, LAND) || !N8.every(([a, b]) => p.open(x + a, y + b, LAND))) continue; const z = r.int(1, 1e6), a = 6 + r() * 4, b = 5 + r() * 3.5;
      for (let v = Math.floor(y - 2 * b); v <= y + 2 * b; v++) for (let u = Math.floor(x - 2 * a); u <= x + 2 * a; u++) if (u > 3 && v > 3 && u < w - 4 && v < h - 4 && Math.hypot((u - x) / a, (v - y) / b) + (noise(u, v, 5, z) - 0.5) * 1.1 < 1) p.set(u, v, FLOOR, CAVE);
      for (const [c, d] of [[0, 0], ...N8]) p.set(x + c, y + d, FLOOR, CAVE); hole(p, x, y, LAND); p.notes.push([x, y, 'Boca da caverna']);
    }
    const mouths = holes.filter(([x, y]) => p.links.some((l) => l.d > 0 && l.x === x && l.y === y)), dig = new Float32Array(cw * ch); for (let y = 0; y < ch; y++) for (let x = 0; x < cw; x++) { const a = Math.min(w - 1, mid(x)), b = Math.min(h - 1, mid(y)); dig[y * cw + x] = (p.open(a, b, CAVE) ? 0.4 : 1 + 6 * noise(a, b, 9, s + 77)) + (Math.min(a, b, w - 1 - a, h - 1 - b) < 5 ? 30 : 0); }
    mouths.forEach((m, i) => { // each hall to the nearest one dug before it, by a tunnel that winds
      const to = mouths.slice(0, i).sort((a, b) => Math.hypot(a[0] - m[0], a[1] - m[1]) - Math.hypot(b[0] - m[0], b[1] - m[1]))[0], got = to && route(dig, cw, ch, cellOf(m), cellOf(to)); if (!got) return;
      const pts = [m, ...got.slice(1, -1).map((c) => [mid(c % cw), mid(Math.floor(c / cw))]), to]; let k = 0;
      for (let j = 1; j < pts.length; j++) for (const [x, y] of C.line(...pts[j - 1], ...pts[j])) p.disc(x, y, 1.2 + 1.3 * noise(k++, 2, 8, s + 5), FLOOR, CAVE, (a, b) => a > 2 && b > 2 && a < w - 3 && b < h - 3);
    });
    p.only = [CAVE]; p.cut = FLOOR; join(p, r, 9, 3); p.only = null; p.cut = PATH;
    const shut = []; for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) if (p.get(x, y, CAVE) === VOID) { let near = false; for (let b = -2; b < 3 && !near; b++) for (let a = -2; a < 3 && !near; a++) near = p.open(x + a, y + b, CAVE); if (near) shut.push([x, y]); } for (const [x, y] of shut) p.set(x, y, ROCK, CAVE);
    // ---- camps and trees last, off the trails
    for (const [x, y] of camps) { if (!p.open(x, y, LAND)) continue; p.add(x, y, 'fogueira', LAND); p.add(x - 3, y - 2, 'tenda', LAND); p.add(x + 2, y - 2, 'tenda', LAND); p.add(x + 3, y + 1, r.pick(['caixa', 'barril']), LAND); p.notes.push([x, y, 'Acampamento']); }
    if (q.mata) for (let y = 2; y < h - 2; y++) for (let x = 2; x < w - 2; x++) { const v = noise(x, y, 9, s + 31); if (land(x, y) === GARDEN && v > 0.72 - q.mata * 0.35 && r() < 0.06 + q.mata * 0.2 * v && !N8.some(([a, b]) => p.keep.has(p.k(x + a, y + b, LAND)) || land(x + a, y + b) === PATH)) p.add(x, y, r.pick(TREES), LAND); }
    const way = gates.find((g) => p.open(...g, LAND)) || [regions(p, LAND)[0][0]].map((i) => [i % w, Math.floor(i / w)])[0];
    p.entry = [way[0], way[1], LAND]; p.packs = { density: 2, away: p.entry }; p.crossings = crossings;
    return p;
  }
  const TREES = ['arvore', 'arvoremorta', 'arbusto', 'arbusto', 'samambaia', 'planta'];
  G.KINDS.regiao = { group: 'Terreno', label: 'Região natural completa', make: region, up: 1, min: 34 };

  // ---------------------------------------------------------------- a line through points, and shapes
  /** the tiles of a soft curve through the points (each one is on it), side by side, none twice */
  function curve(points) {
    const P = points.map((q) => [q[0], q[1]]), out = [], seen = new Set(), put = (x, y) => { const k = x + ',' + y; if (!seen.has(k)) { seen.add(k); out.push([x, y]); } };
    if (P.length < 2) return P; let was = P[0]; put(...was);
    for (let i = 0; i < P.length - 1; i++) {
      const a = P[i - 1] || P[i], b = P[i], c = P[i + 1], d = P[i + 2] || c, n = Math.max(1, Math.ceil(Math.hypot(c[0] - b[0], c[1] - b[1])));
      for (let k = 1; k <= n; k++) { const t = k / n, at = [0, 1].map((j) => Math.round(0.5 * (2 * b[j] + (c[j] - a[j]) * t + (2 * a[j] - 5 * b[j] + 4 * c[j] - d[j]) * t * t + (3 * b[j] - a[j] - 3 * c[j] + d[j]) * t * t * t))); for (const q of C.line(...was, ...at).slice(1)) put(...q); was = at; }
    }
    return out;
  }
  /** that line with a width; `rough` 0..1 lets its banks wander. Keys on floor z */
  function band(cells, wide, rough, z, seed) {
    const out = new Set(), r0 = Math.max(0.3, (wide - 1) / 2);
    cells.forEach(([x, y], i) => {
      const r = Math.max(wide > 1 ? 0.8 : 0.3, r0 * (1 + (noise(i, 4, 7, seed || 1) - 0.5) * 1.5 * (rough || 0))), m = Math.ceil(r), sh = wide % 2 ? 0 : 0.5;
      for (let b = -m; b <= m + 1; b++) for (let a = -m; a <= m + 1; a++) if (Math.hypot(a - sh, b - sh) <= r + 0.35 && x + a >= 0 && y + b >= 0 && x + a < 65536 && y + b < 65536) out.add(key(x + a, y + b, z));
    });
    return [...out];
  }
  /** the line with no diagonal step, for a wall that must close */
  function square(cells) { const out = []; cells.forEach((c, i) => { const p = cells[i - 1]; if (p && p[0] !== c[0] && p[1] !== c[1]) out.push([c[0], p[1]]); out.push(c); }); return out; }
  const SHAPES = [['cheio', 'Cheio'], ['moldura', 'Moldura'], ['circulo', 'Círculo'], ['anel', 'Anel']];
  /** the tiles of a shape in the rectangle dragged; a frame or ring is `thick` tiles wide */
  function shape(kind, x0, y0, x1, y1, z, thick) {
    const a = Math.min(x0, x1), b = Math.min(y0, y1), c = Math.max(x0, x1), d = Math.max(y0, y1), t = Math.max(1, thick || 1), mx = (a + c) / 2, my = (b + d) / 2, rx = (c - a + 1) / 2, ry = (d - b + 1) / 2;
    const disc = (x, y) => Math.hypot((x - mx) / rx, (y - my) / ry) <= 1;
    const rim = (x, y) => { for (let v = -t; v <= t; v++) for (let u = -t; u <= t; u++) if (!disc(x + u, y + v)) return true; return false; }; // also closed for a wall: no diagonal gap
    const inside = { moldura: (x, y) => Math.min(x - a, y - b, c - x, d - y) < t, circulo: disc, anel: (x, y) => disc(x, y) && rim(x, y) }[kind];
    return C.rectKeys(a, b, c, d, z).filter((k) => { const [x, y] = C.unkey(k); return !inside || inside(x, y); });
  }

  const api = { DIALS, SHAPES, region, route, curve, band, square, shape };
  root.ForgeRegion = api; if (node) module.exports = api;
})(typeof window !== 'undefined' ? window : globalThis);
