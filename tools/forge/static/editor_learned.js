/* Cinders Forge map editor, the learned generators: they draw a plan from what core/map_learn.py counted on real maps.
   Caves, coasts, mountains and open land come from "which cell follows which neighbours", first coarse, then fine;
   dungeons, towns and buildings from the sizes of real rooms, corridors, houses and streets. Several drafts are drawn and
   the one closest to the learned proportions wins. Needs editor_core.js and editor_gen.js. Runs in the browser and in node. */
(function (root) {
  'use strict';
  const node = typeof module !== 'undefined', C = node ? require('./editor_core.js') : root.ForgeCore, G = node ? require('./editor_gen.js') : root.ForgeGen;
  const { rng, N4, N8, pick } = C, { Plan, VOID, FLOOR, ROCK, WALL, DOOR, PATH, WATER, ALT, GARDEN } = G;
  const B = 3;
  let model = null;

  const sum = (a) => a.reduce((x, y) => x + y, 0);
  const rows = (d) => Object.entries(d || {}).map(([k, n]) => [k.split('x').map(Number), n]);
  function draw(row, r, sharp) { // sharp above 1 leans to what is common, so a rare odd cell does not spread
    const v = row.map((n) => (n ? Math.pow(n, sharp) : 0)), t = sum(v); let q = r() * t;
    for (let i = 0; i < v.length; i++) { q -= v[i]; if (q < 0) return i; }
    return row.indexOf(Math.max(...row));
  }
  function family(name) {
    const f = model && model.families[name];
    if (!f || !f.windows) throw new Error('A Forge ainda não aprendeu essa família de mapa. Ensine com um mapa que a tenha.');
    return f;
  }

  // ---------------------------------------------------------------- shapes learned cell by cell
  const FAR = [[0, -2], [-2, 0], [2, 0], [0, 2]], RING = [[-1, -1], [0, -1], [1, -1], [-1, 0], [1, 0], [-1, 1], [0, 1], [1, 1]];
  /** goes over a grid of open 0, solid 1 and liquid 2 again and again; each cell is drawn from what real maps hold there, given what
      lies all round it. `want(x, y)` names a region and its shares of the three: each region is pulled back to them on its own, or
      the whole picture would clump into one blot */
  function settle(g, w, h, r, o) {
    const at = (x, y) => (x < 0 || y < 0 || x >= w || y >= h ? o.edge : g[y * w + x]), order = Array.from(g, (_, i) => i);
    const zone = o.regions && Array.from(g, (_, i) => o.regionAt(i % w, Math.floor(i / w))), pull = o.regions && o.regions.map(() => [1, 1, 1]);
    for (let n = 0; n < o.rounds; n++) {
      if (zone) {
        const c = o.regions.map(() => [0, 0, 0]); g.forEach((v, i) => c[zone[i]][v]++);
        c.forEach((q, z) => { const all = sum(q) || 1; for (let i = 0; i < 3; i++) pull[z][i] = Math.max(0.02, Math.min(50, pull[z][i] * Math.pow((o.regions[z][i] + 0.01) / (q[i] / all + 0.01), 0.7))); });
      }
      const sharp = o.sharp[0] + ((o.sharp[1] - o.sharp[0]) * n) / Math.max(1, o.rounds - 1);
      for (const i of r.shuffle(order)) {
        const x = i % w, y = (i - x) / w; let k = o.head ? '' + o.head(x, y) : '';
        for (const [a, b] of RING) k += at(x + a, y + b);
        let row = null;
        if (!o.head) { let k2 = k; for (const [a, b] of FAR) k2 += at(x + a, y + b); row = o.table[k2]; }
        row = row || o.table[k];
        if (row) g[i] = draw(zone ? row.map((v, j) => v * pull[zone[i]][j]) : row, r, sharp);
      }
    }
    return g;
  }
  const R = 8; // a region of the coarse picture: 8 x 8 blocks, 24 x 24 tiles
  function field(f, w, h, r, edge) {
    const bw = Math.ceil(w / B), bh = Math.ceil(h / B), rw = Math.max(1, Math.round(bw / R)), rh = Math.max(1, Math.round(bh / R)), mix = rows(f.mix), total = sum(mix.map((m) => m[1]));
    const regionAt = (x, y) => Math.min(rh - 1, Math.floor((y * rh) / bh)) * rw + Math.min(rw - 1, Math.floor((x * rw) / bw));
    const mean = [0, 0, 0]; for (const [[a, b], n] of mix) { mean[0] += ((a + 0.5) * n) / total / 10; mean[2] += ((b ? b + 0.5 : 0.1) * n) / total / 10; }
    const regions = Array.from({ length: rw * rh }, () => { // half the family's own mean, half the shares of one real window
      let q = r() * total, now = mix[0][0]; for (const [m, n] of mix) { q -= n; if (q < 0) { now = m; break; } }
      const open = 0.5 * mean[0] + 0.05 * (now[0] + 0.5), wet = Math.min(1 - open, 0.5 * mean[2] + 0.05 * (now[1] ? now[1] + 0.5 : 0.1));
      return [open, Math.max(0, 1 - open - wet), wet];
    });
    const s1 = r.int(1, 1e6), big = new Uint8Array(bw * bh), by = regions.map(() => []);
    for (let i = 0; i < big.length; i++) by[regionAt(i % bw, Math.floor(i / bw))].push([C.noise(i % bw, Math.floor(i / bw), 3, s1) + 0.3 * r(), i]);
    by.forEach((list, z) => { list.sort((a, b) => a[0] - b[0]); const [open, , wet] = regions[z]; list.forEach(([, i], n) => { const q = (n + 0.5) / list.length; big[i] = q < open ? 0 : q > 1 - wet ? 2 : 1; }); });
    settle(big, bw, bh, r, { table: f.l1, edge, rounds: 12, sharp: [0.9, 1.4], regions, regionAt });
    const out = Uint8Array.from({ length: w * h }, (_, i) => big[Math.floor(Math.floor(i / w) / B) * bw + Math.floor((i % w) / B)]);
    settle(out, w, h, r, { table: f.l0, edge, rounds: 5, sharp: [1, 2], head: (x, y) => big[Math.floor(y / B) * bw + Math.floor(x / B)] });
    out.want = [0, 1, 2].map((i) => sum(regions.map((q) => q[i])) / regions.length);
    return out;
  }
  /** how far a draft is from the shares it aimed at, with a price for a ragged outline and for loose pieces */
  function miss(f, g, w, h) {
    const n = [0, 0, 0]; let line = 0; for (let i = 0; i < g.length; i++) { n[g[i]]++; if ((i + 1) % w && g[i] !== g[i + 1]) line++; }
    return n.reduce((d, c, i) => d + Math.abs(c / g.length - g.want[i]), 0) + Math.max(0, line / g.length - 0.15) * 3;
  }
  const best = (n, make, score) => { let top = null; for (let i = 0; i < n; i++) { const v = make(i), s = score(v); if (!top || s < top[0]) top = [s, v]; } return top[1]; };
  const LAND = { caverna: { edge: 1, map: [FLOOR, ROCK, WATER] }, natureza: { edge: 0, map: [GARDEN, ROCK, WATER] }, costa: { edge: 2, map: [GARDEN, ROCK, WATER] }, montanha: { edge: 1, map: [GARDEN, ROCK, WATER] } };
  function organic(name) {
    return (w, h, r, o) => {
      const f = family(name), land = LAND[name], drafts = Math.max(1, Math.min(6, Math.round(24000 / (w * h))));
      const g = best(drafts, () => field(f, w, h, r, land.edge), (c) => miss(f, c, w, h)), p = new Plan(w, h, 1, land.map[land.edge]);
      g.forEach((c, i) => { p.floors[0][i] = land.map[c]; });
      p.frame(0, 0, w - 1, h - 1, land.map[land.edge]); // a way is never carved through the outermost row
      p.cut = land.map[0]; if (name === 'costa') p.solid = WATER; p.packs = { density: name === 'caverna' ? 5 : 2.4, away: [-99, -99, 0] };
      G.join(p, r, 12, 2);
      if (land.edge === 1) { // the way in: the open cell nearest the middle with room all round
        let near = null; for (let y = 2; y < h - 2; y++) for (let x = 2; x < w - 2; x++) if (p.open(x, y) && N8.every(([a, b]) => p.open(x + a, y + b))) { const d = Math.hypot(x - w / 2, y - h / 2); if (!near || d < near[0]) near = [d, x, y]; }
        if (near) { p.entry = [near[1], near[2], 0]; if (name === 'caverna') p.packs.away = p.entry; }
      }
      return p;
    };
  }

  // ---------------------------------------------------------------- rooms, houses and streets of learned sizes
  const roll = (list, r) => { let q = r() * sum(list.map((e) => e[1])); for (const [v, n] of list) { q -= n; if (q < 0) return v; } return list[0][0]; };
  const some = (list, spare) => (list.length ? list : spare);
  /** rooms grown one from another: a door in the shared wall, or a corridor of a real length and width */
  function grown(name, o) {
    return (w, h, r) => {
      const f = family(name), p = new Plan(w, h, 1, o.ground), big = (a, b) => Math.pow(a * b, o.lean);
      const sizes = some(rows(f.rooms).filter(([[a, b]]) => a + 4 <= w && b + 4 <= h && a >= 2 && b >= 2).map(([v, n]) => [v, n * big(v[0], v[1])]), [[[5, 5], 1]]);
      const halls = some(rows(f.corridors).filter(([[, l]]) => l <= Math.max(w, h) / 2).map(([v, n]) => [v, n]), [[[2, 7], 1]]), ways = rows(f.doors).filter(([[n]]) => n > 0);
      const free = (x0, y0, x1, y1) => { if (x0 < 1 || y0 < 1 || x1 > w - 2 || y1 > h - 2) return false; for (let y = y0; y <= y1; y++) for (let x = x0; x <= x1; x++) if (p.get(x, y) !== o.ground) return false; return true; };
      const rooms = [], put = (x0, y0, a, b) => { p.room(x0 - 1, y0 - 1, x0 + a, y0 + b); const q = { x0, y0, x1: x0 + a - 1, y1: y0 + b - 1, doors: 0, most: roll(some(ways, [[[2], 1]]), r)[0] + 1 }; rooms.push(q); p.rooms.push([x0, y0, q.x1, q.y1, 0]); return q; };
      const [fa, fb] = Array.from({ length: 5 }, () => roll(sizes, r)).sort((a, b) => b[0] * b[1] - a[0] * a[1])[0];
      put((w - fa) >> 1, (h - fb) >> 1, fa, fb);
      const goal = w * h * o.fill; let area = fa * fb;
      for (let t = 0; t < w * h && area < goal; t++) {
        const from = r.pick(rooms); if (from.doors >= from.most && r() < 0.8) continue;
        const [a, b] = roll(sizes, r), side = r.int(0, 3), hall = r() < o.halls ? roll(halls, r) : null, wide = hall ? Math.max(1, hall[0]) : 1, gap = hall ? hall[1] : 1, flat = side % 2;
        // side 0 north, 1 east, 2 south, 3 west; `m` is where the way leaves the old room's wall
        const lo = flat ? from.y0 : from.x0, hi = (flat ? from.y1 : from.x1) - wide + 1; if (hi < lo) continue;
        const m = r.int(lo, hi), into = r.int(0, (flat ? b : a) - wide); if ((flat ? b : a) < wide) continue;
        const x0 = side === 1 ? from.x1 + 1 + gap : side === 3 ? from.x0 - gap - a : m - into, y0 = side === 2 ? from.y1 + 1 + gap : side === 0 ? from.y0 - gap - b : m - into;
        const s = hall ? 0 : 1, box = [x0 - 1, y0 - 1, x0 + a, y0 + b]; if (s) { if (side === 1) box[0]++; else if (side === 3) box[2]--; else if (side === 2) box[1]++; else box[3]--; }
        if (!free(...box) || x0 < 2 || y0 < 2 || x0 + a > w - 2 || y0 + b > h - 2) continue;
        if (hall) { // the corridor between the two walls, with walls of its own
          const c = flat ? [side === 1 ? from.x1 + 2 : x0 + a + 1, m - 1, side === 1 ? x0 - 2 : from.x0 - 2, m + wide] : [m - 1, side === 2 ? from.y1 + 2 : y0 + b + 1, m + wide, side === 2 ? y0 - 2 : from.y0 - 2];
          if (c[2] < c[0] || c[3] < c[1] || !free(...c)) continue;
          p.rect(...c, WALL); if (flat) p.rect(c[0], c[1] + 1, c[2], c[3] - 1, FLOOR); else p.rect(c[0] + 1, c[1], c[2] - 1, c[3], FLOOR);
        }
        const q = put(x0, y0, a, b); area += a * b; q.doors++; from.doors++;
        const cut = (x, y) => { p.set(x, y, wide === 1 ? DOOR : FLOOR); p.keep.add(p.k(x, y, 0)); };
        for (let i = 0; i < wide; i++) { if (flat) { cut(side === 1 ? from.x1 + 1 : from.x0 - 1, m + i); if (hall) cut(side === 1 ? x0 - 1 : x0 + a, m + i); } else { cut(m + i, side === 2 ? from.y1 + 1 : from.y0 - 1); if (hall) cut(m + i, side === 2 ? y0 - 1 : y0 + b); } }
      }
      // a few more doors between neighbours, so there is more than one way round
      for (let y = 2; y < h - 2; y++) for (let x = 2; x < w - 2; x++) if (p.get(x, y) === WALL && r() < o.loops) {
        const ns = p.get(x, y - 1) === FLOOR && p.get(x, y + 1) === FLOOR && p.get(x - 1, y) === WALL && p.get(x + 1, y) === WALL, ew = p.get(x - 1, y) === FLOOR && p.get(x + 1, y) === FLOOR && p.get(x, y - 1) === WALL && p.get(x, y + 1) === WALL;
        if (ns || ew) { p.set(x, y, DOOR); p.keep.add(p.k(x, y, 0)); }
      }
      for (const q of rooms) { const a = q.x1 - q.x0 + 1, b = q.y1 - q.y0 + 1; if (a >= 5 && b >= 5) { p.add(q.x0, q.y0, 'light'); p.add(q.x1, q.y0, 'light'); if (a >= 9 && b >= 9) for (const [x, y] of [[q.x0 + 2, q.y0 + 2], [q.x1 - 2, q.y0 + 2], [q.x0 + 2, q.y1 - 2], [q.x1 - 2, q.y1 - 2]]) p.add(x, y, 'pillar'); } }
      if (o.ground === GARDEN) { const q = rooms.slice().sort((a, b) => b.y1 - a.y1)[0], x = (q.x0 + q.x1) >> 1; p.set(x, q.y1 + 1, DOOR); p.keep.add(p.k(x, q.y1 + 1, 0)); p.rect(x, q.y1 + 2, x, h - 1, PATH); }
      p.entry = [(rooms[0].x0 + rooms[0].x1) >> 1, (rooms[0].y0 + rooms[0].y1) >> 1, 0];
      p.keepDoors = true; if (o.packs) p.packs = { density: o.packs, away: p.entry };
      return G.join(p, r, 0, 1);
    };
  }
  /** a town: land cut by streets of real widths into lots, each lot a building of a real size with as many rooms as those have */
  function town(w, h, r) {
    const f = family('cidade'), p = new Plan(w, h, 1, GARDEN), lots = [];
    const streets = some(rows(f.streets).filter(([[n]]) => n >= 2 && n <= 5), [[[3], 1]]), parts = some(rows(f.parts).filter(([[n]]) => n > 0 && n < 6), [[[1], 1]]);
    const sizes = some(rows(f.buildings).filter(([[a, b]]) => a >= 6 && b >= 6 && a <= 18 && b <= 16), [[[8, 8], 1]]);
    const cut = (x0, y0, x1, y1, deep) => {
      const a = x1 - x0 + 1, b = y1 - y0 + 1, [la, lb] = roll(sizes, r), across = a - la * 1.5 > b - lb * 1.5, len = across ? a : b, need = Math.round((across ? la : lb) * 0.9);
      const s = Math.max(2, roll(streets, r)[0] - (deep > 2 ? 1 : 0));
      if (len < 2 * Math.max(8, need) + s) { lots.push([x0, y0, x1, y1]); return; }
      const at = r.int(Math.max(8, need), len - s - Math.max(8, need));
      if (across) { p.rect(x0 + at, y0, x0 + at + s - 1, y1, PATH); cut(x0, y0, x0 + at - 1, y1, deep + 1); cut(x0 + at + s, y0, x1, y1, deep + 1); }
      else { p.rect(x0, y0 + at, x1, y0 + at + s - 1, PATH); cut(x0, y0, x1, y0 + at - 1, deep + 1); cut(x0, y0 + at + s, x1, y1, deep + 1); }
    };
    p.rect(0, 0, w - 1, h - 1, PATH); p.rect(2, 2, w - 3, h - 3, GARDEN);
    cut(2, 2, w - 3, h - 3, 0);
    lots.sort((a, b) => Math.hypot((a[0] + a[2] - w) / 2, (a[1] + a[3] - h) / 2) - Math.hypot((b[0] + b[2] - w) / 2, (b[1] + b[3] - h) / 2));
    const kinds = ['temple', 'depot', 'shop', 'shop'];
    lots.forEach(([x0, y0, x1, y1], n) => {
      const a = x1 - x0 + 1, b = y1 - y0 + 1, fit = some(sizes.filter(([[q, v]]) => q <= a && v <= b - 1), [[[Math.min(a, 8), Math.min(b - 1, 8)], 1]]);
      const kind = a >= 9 && b >= 9 && kinds.length ? kinds.shift() : n % 9 === 8 ? 'park' : 'house', [bw, bh] = kind === 'house' ? roll(fit, r) : [Math.min(a, 12), Math.min(b - 1, 10)];
      const X = x0 + r.int(0, a - bw), Y = y1 - bh; // the door side stands one tile off the street south of it
      if (kind === 'park') { p.disc((x0 + x1) >> 1, (y0 + y1) >> 1, 2, WATER); return; }
      const own = G.building(p, X, Y, X + bw - 1, Y + bh - 1, kind, r);
      p.rooms.push([X, Y, X + bw - 1, Y + bh - 1, 0]);
      if (kind === 'temple') { const t = own && own.town ? own.town.slice(0, 2) : [X + (bw >> 1), Y + 4]; p.towns.push(t); p.keep.add(p.k(t[0], t[1], 0)); }
      if (kind === 'house' && !own) { // inner walls: the longer side halved until the house has its rooms
        let halls = [[X + 1, Y + 1, X + bw - 2, Y + bh - 2]]; const want = roll(parts, r)[0];
        for (let i = 1; i < want; i++) {
          halls.sort((c, d) => (d[2] - d[0] + 1) * (d[3] - d[1] + 1) - (c[2] - c[0] + 1) * (c[3] - c[1] + 1));
          const [c0, d0, c1, d1] = halls[0], cw = c1 - c0 + 1, ch = d1 - d0 + 1, wide = cw >= ch, l = wide ? cw : ch; if (l < 5) break;
          const q = r.int(2, l - 3), g = r.int(0, (wide ? ch : cw) - 1);
          const spot = wide ? [c0 + q, d0 + g] : [c0 + g, d0 + q], line = wide ? [c0 + q, d0, c0 + q, d1] : [c0, d0 + q, c1, d0 + q];
          const ends = wide ? [[c0 + q, d0 - 1], [c0 + q, d1 + 1]] : [[c0 - 1, d0 + q], [c1 + 1, d0 + q]]; if (ends.some(([x, y]) => p.get(x, y) === DOOR)) continue;
          for (let y = line[1]; y <= line[3]; y++) for (let x = line[0]; x <= line[2]; x++) if (!p.keep.has(p.k(x, y, 0))) p.set(x, y, WALL);
          p.set(spot[0], spot[1], DOOR); p.keep.add(p.k(spot[0], spot[1], 0));
          halls = halls.slice(1).concat(wide ? [[c0, d0, c0 + q - 1, d1], [c0 + q + 1, d0, c1, d1]] : [[c0, d0, c1, d0 + q - 1], [c0, d0 + q + 1, c1, d1]]);
        }
      }
    });
    p.keepDoors = true;
    return G.join(p, r, 0);
  }

  /** what real maps of a biome lay on the ground: [item id, chance beside a wall, chance in the open] */
  function habit(cat, biome) {
    const d = model && model.decor[biome]; if (!d) return [];
    return Object.entries(d.items).map(([i, v]) => [Number(i), v[0] / Math.max(1, d.cells[0]), v[1] / Math.max(1, d.cells[1])]).filter(([i]) => { const f = cat.fact(i); return f && f.n && !f.unk; });
  }
  const BIOME = { caverna: 'caverna', cripta: 'cripta', ruina: 'pedra', pedra: 'pedra', escura: 'cripta', lava: 'lava', gelo: 'gelo', floresta: 'floresta', pantano: 'pantano', deserto: 'deserto' };
  const THEME = { floresta: 'floresta', deserto: 'deserto', gelo: 'gelo', pantano: 'pantano', lava: 'lava', caverna: 'caverna', cripta: 'cripta', pedra: 'pedra' };
  /** a theme drawn as often as real maps of the family have that biome */
  function themeFor(name, r) {
    const list = Object.entries(family(name).biomes).filter(([b]) => THEME[b] && !(b === 'floresta' && (name === 'caverna' || name === 'masmorra')) && !(name !== 'caverna' && b === 'caverna' && name !== 'masmorra'));
    return THEME[roll(some(list, [['caverna', 1]]), r)];
  }

  /** a picture read by core/image_learn.py as a plan of the same outline */
  function fromPicture(got, r) {
    const map = [ROCK, FLOOR, ROCK, WALL, DOOR, PATH, WATER, GARDEN], dark = got.cells.filter((c) => c === 2 || c === 0).length > got.cells.length * 0.25 && got.biome !== 'floresta' && got.biome !== 'gelo';
    const p = new Plan(got.w, got.h, 1, dark ? ROCK : GARDEN); got.cells.forEach((c, i) => { p.floors[0][i] = c === 7 && dark ? FLOOR : map[c]; });
    const g = p.floors[0]; let seen, more = true; // a speck of under five tiles is a misread square: it becomes what stands round it
    for (let turn = 0; more && turn < 8; turn++) for (let i = (more = false, seen = new Uint8Array(g.length), 0); i < g.length; i++) {
      if (seen[i]) continue; const part = [i], round = new Map(); seen[i] = 1;
      for (let q = 0; q < part.length; q++) { const x = part[q] % got.w; for (const j of [x ? part[q] - 1 : -1, x < got.w - 1 ? part[q] + 1 : -1, part[q] - got.w, part[q] + got.w]) { if (j < 0 || j >= g.length) continue; if (g[j] !== g[i]) round.set(g[j], (round.get(g[j]) || 0) + 1); else if (!seen[j]) { seen[j] = 1; part.push(j); } } }
      if (part.length < 5 && round.size) { const to = [...round].sort((a, b) => b[1] - a[1] || a[0] - b[0])[0][0]; for (const j of part) g[j] = to; more = true; }
    }
    p.cut = dark ? FLOOR : GARDEN; p.keepDoors = true; p.packs = { density: 2.4, away: [-99, -99, 0] };
    return G.join(p, r, 6, 1);
  }

  const KINDS = {
    ap_caverna: { family: 'caverna', label: 'Caverna', make: organic('caverna'), rock: true }, ap_masmorra: { family: 'masmorra', label: 'Masmorra', make: grown('masmorra', { ground: ROCK, fill: 0.36, halls: 0.45, loops: 0.03, lean: 0.55, packs: 4 }), min: 20, rock: true },
    ap_natureza: { family: 'natureza', label: 'Campo aberto', make: organic('natureza') }, ap_costa: { family: 'costa', label: 'Costa e ilhas', make: organic('costa'), min: 20 },
    ap_montanha: { family: 'montanha', label: 'Montanha', make: organic('montanha'), rock: true }, ap_cidade: { family: 'cidade', label: 'Cidade', make: town, min: 34 },
    ap_estrutura: { family: 'estrutura', label: 'Construção', make: grown('estrutura', { ground: GARDEN, fill: 0.3, halls: 0, loops: 0.02, lean: 0.35, packs: 1.5 }), min: 20 },
  };
  for (const k of Object.values(KINDS)) k.group = 'Aprendidos';
  Object.assign(G.KINDS, KINDS);

  const api = { KINDS, BIOME, THEME, fromPicture, habit, themeFor, setModel(m) { model = m; }, get model() { return model; }, field, organic, family, miss };
  root.ForgeLearned = api;
  if (node) module.exports = api;
})(typeof window !== 'undefined' ? window : globalThis);
