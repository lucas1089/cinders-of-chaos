/* Cinders Forge map editor, the rules (no page, no server): brushes, edges, walls, selections, fills, the clipboard and text scenarios.
   A tile is [flags, house, items]; an item an id or {i: id, ...}. Every edit goes through a Tx, which keeps what was there before.
   Runs in the browser (window.ForgeCore) and in node (editor_core_test.js). */
(function (root) {
  'use strict';

  const SLOTS = ['n', 'e', 's', 'w', 'cnw', 'cne', 'csw', 'cse', 'dnw', 'dne', 'dse', 'dsw'];
  const N8 = [[0, -1], [1, 0], [0, 1], [-1, 0], [1, -1], [-1, -1], [1, 1], [-1, 1]]; // n e s w ne nw se sw
  const N4 = N8.slice(0, 4);
  const key = (x, y, z) => x + y * 65536 + z * 4294967296;
  const unkey = (k) => { const z = Math.floor(k / 4294967296); const r = k - z * 4294967296; return [r % 65536, Math.floor(r / 65536), z]; };
  const idOf = (it) => (typeof it === 'number' ? it : it.i);
  const plain = (s) => String(s).toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '');
  const clone = (t) => (t ? [t[0], t[1], t[2].slice()] : null);

  // ---------------------------------------------------------------- chance
  function rng(seed) {
    let a = (seed >>> 0) || 1;
    const r = () => {
      a = (a + 0x6d2b79f5) >>> 0;
      let t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
    r.int = (lo, hi) => lo + Math.floor(r() * (hi - lo + 1));
    r.pick = (list) => list[Math.floor(r() * list.length)];
    r.shuffle = (list) => { for (let i = list.length - 1; i > 0; i--) { const j = Math.floor(r() * (i + 1)); [list[i], list[j]] = [list[j], list[i]]; } return list; };
    return r;
  }
  function pick(rows, r) {
    if (typeof rows === 'number') return rows;
    let sum = 0;
    for (const [, w] of rows) sum += w;
    let n = r() * sum;
    for (const [id, w] of rows) { n -= w; if (n < 0) return id; }
    return rows[rows.length - 1][0];
  }
  function hash2(x, y, seed) {
    let h = Math.imul(x | 0, 374761393) ^ Math.imul(y | 0, 668265263) ^ Math.imul(seed | 0, 1274126177);
    h = Math.imul(h ^ (h >>> 13), 1103515245);
    return ((h ^ (h >>> 16)) >>> 0) / 4294967296;
  }
  function noise(x, y, scale, seed) {
    let sum = 0, amp = 0.6, tot = 0, s = scale;
    for (let o = 0; o < 3; o++) {
      const fx = x / s, fy = y / s, ix = Math.floor(fx), iy = Math.floor(fy);
      const u = (t) => t * t * (3 - 2 * t), a = u(fx - ix), b = u(fy - iy), q = seed + o * 101;
      const top = hash2(ix, iy, q) * (1 - a) + hash2(ix + 1, iy, q) * a;
      const bot = hash2(ix, iy + 1, q) * (1 - a) + hash2(ix + 1, iy + 1, q) * a;
      sum += amp * (top * (1 - b) + bot * b); tot += amp; amp *= 0.5; s = Math.max(1, s / 2);
    }
    return sum / tot;
  }

  // ---------------------------------------------------------------- edges and walls (areagen_core.lua borderPieces, shorePieces, wallPiece)
  function borderPieces(n, e, s, w, ne, nw, se, sw) {
    const out = [], used = {};
    const two = (name, a, b) => { out.push(name); used[a] = used[b] = true; };
    if (n && w) two('dnw', 'n', 'w');
    if (n && e && !used.n) two('dne', 'n', 'e');
    if (s && e && !used.e) two('dse', 's', 'e');
    if (s && w && !used.s && !used.w) two('dsw', 's', 'w');
    for (const [k, on] of [['n', n], ['e', e], ['s', s], ['w', w]]) if (on && !used[k]) { out.push(k); used[k] = true; }
    if (nw && !used.n && !used.w) out.push('cnw');
    if (ne && !used.n && !used.e) out.push('cne');
    if (sw && !used.s && !used.w) out.push('csw');
    if (se && !used.s && !used.e) out.push('cse');
    return out;
  }
  function shorePieces(n, e, s, w, ne, nw, se, sw) {
    const on = (n ? 'n' : '') + (s ? 's' : '') + (e ? 'e' : '') + (w ? 'w' : ''), out = [];
    if (on) out.push(on.length === 1 ? on : 'in_' + on);
    if (ne && !n && !e) out.push('ne');
    if (nw && !n && !w) out.push('nw');
    if (se && !s && !e) out.push('se');
    if (sw && !s && !w) out.push('sw');
    return out;
  }
  function wallPiece(n, e, s, w) {
    const h = e || w, v = n || s;
    if (!h && !v) return 'pole';
    if (n && w) return 'corner';
    if (h && v) {
      if (e && s && !n && !w) return 'pole';
      if (n && e && !w) return 'vertical';
      if (s && w && !n) return 'horizontal';
      return 'corner';
    }
    return h ? 'horizontal' : 'vertical';
  }

  // ---------------------------------------------------------------- the brushes
  const WALL_KINDS = ['horizontal', 'vertical', 'corner', 'pole'];
  class Catalog {
    constructor(raw) {
      this.raw = raw;
      const lib = raw.library || {};
      const join = (k) => Object.assign({}, raw[k], lib[k]);
      this.borders = join('borders'); this.grounds = join('grounds'); this.walls = join('walls'); this.doodads = join('doodads'); this.carpets = join('carpets');
      this.concepts = [...(lib.concepts || []), ...(raw.concepts || [])];
      this.shore = raw.shore || {}; this.pieces = raw.pieces || {}; this.palettes = join('palettes');
      this.creatures = [...(lib.creatures || []), ...(raw.creatures || [])];
      this.groundOf = new Map(); this.borderIds = new Set(); this.wallOf = new Map(); this.carpetOf = new Map(); this.doodadOf = new Map();
      for (const [name, g] of Object.entries(this.grounds)) for (const [id] of g.items) if (!this.groundOf.has(id)) this.groundOf.set(id, name);
      const each = (v, fn) => { if (Array.isArray(v)) v.forEach(([id]) => fn(id)); else if (v) fn(v); };
      for (const b of Object.values(this.borders)) b.forEach((v) => each(v, (id) => this.borderIds.add(id)));
      for (const id of Object.values(this.shore)) this.borderIds.add(id);
      for (const [name, w] of Object.entries(this.walls)) {
        for (const k of WALL_KINDS) for (const [id] of w[k] || []) if (!this.wallOf.has(id)) this.wallOf.set(id, { name, kind: k });
        for (const k of ['h', 'v']) if (w.door && w.door[k] && !this.wallOf.has(w.door[k])) this.wallOf.set(w.door[k], { name: '', kind: 'door' });
      }
      for (const [name, c] of Object.entries(this.carpets)) { each(c.centre, (id) => this.carpetOf.set(id, name)); (c.edges || []).forEach((v) => each(v, (id) => this.carpetOf.set(id, name))); }
      for (const [name, d] of Object.entries(this.doodads)) for (const [id] of d.items) if (!this.doodadOf.has(id)) this.doodadOf.set(id, name);
      this.water = new Set();
      for (const c of raw.concepts || []) if (c.role === 'water' || c.role === 'river') for (const [id] of c.grounds) this.water.add(this.groundOf.get(id));
      for (const s of (raw.falls || {}).sets || []) this.water.add(this.groundOf.get(s.pool));
      // the edges of rock (dirt walls, mountain rims) stand in the way like the rock itself
      this.solidEdge = new Set();
      for (const g of Object.values(this.grounds)) if (g.solid) for (const b of g.borders || []) (this.borders[b.border] || []).forEach((v) => each(v, (id) => this.solidEdge.add(id)));
      this.facts = new Map();
      // pairs of grounds the owner wants without an edge between them
      this.quiet = new Set((lib.quiet || []).flatMap(([a, b]) => [a + '|' + b, b + '|' + a]));
    }
    /** what is known of an item: the server's facts when they are loaded, else what the brushes say */
    fact(id) { return this.facts.get(id) || this.hint(id); }
    /** the server's facts of an item; without an installed server or a sprite pair the brushes fill in what it is */
    learn(id, f) {
      const h = this.hint(id);
      this.facts.set(id, f.o === 5 && h.o !== 5 ? Object.assign({}, f, { o: h.o, b: f.b || h.b }) : f);
    }
    hint(id) {
      if (id === this.pieces.stairs_top) return { o: 0 };
      if (this.groundOf.has(id)) return { o: 0, b: this.grounds[this.groundOf.get(id)].solid ? 1 : 0 };
      if (this.borderIds.has(id)) return { o: 1, b: this.solidEdge.has(id) ? 1 : 0 };
      if (this.wallOf.has(id)) return { o: 2, b: 1 };
      const d = this.doodadOf.get(id);
      return { o: 5, b: d && this.doodads[d].block ? 1 : 0 };
    }
    isGround(it) { return this.fact(idOf(it)).o === 0; }
    groundName(tile) {
      if (!tile) return null;
      for (const it of tile[2]) if (this.isGround(it)) return this.groundOf.get(idOf(it)) || '#' + idOf(it);
      return null;
    }
    wallAt(tile) {
      if (!tile) return null;
      for (const it of tile[2]) { const w = this.wallOf.get(idOf(it)); if (w) return w; }
      return null;
    }
    /** a player can stand there; doors count as open when `doors` */
    walkable(tile, doors) {
      if (!tile) return false;
      let ground = false;
      for (const it of tile[2]) {
        const f = this.fact(idOf(it)), w = this.wallOf.get(idOf(it));
        if (f.o === 0) ground = true;
        if (w && w.kind === 'door' && doors) continue;
        if (f.b) return false;
      }
      return ground;
    }
    findGround(ids) { return ids.map(([id]) => this.groundOf.get(id)).find(Boolean); }
  }

  // ---------------------------------------------------------------- the map in memory, and one edit of it
  const CHUNK = 32;
  class World {
    constructor() { this.chunks = new Map(); }
    static ck(x, y, z) { return key(x >> 5, y >> 5, z); }
    has(x, y, z) { return this.chunks.has(World.ck(x, y, z)); }
    get(x, y, z) { const c = this.chunks.get(World.ck(x, y, z)); return c ? c[(y & 31) * CHUNK + (x & 31)] || null : null; }
    set(x, y, z, tile) {
      const k = World.ck(x, y, z);
      let c = this.chunks.get(k);
      if (!c) this.chunks.set(k, c = new Array(1024));
      c[(y & 31) * CHUNK + (x & 31)] = tile && (tile[0] || tile[1] || tile[2].length) ? tile : null;
    }
    load(cx, cy, z, rows) { const c = new Array(1024); for (const [i, f, h, items] of rows) c[i] = [f, h, items]; this.chunks.set(key(cx, cy, z), c); }
  }
  const onMap = (x, y, z) => x >= 0 && y >= 0 && x <= 65535 && y <= 65535 && z >= 0 && z <= 15;
  class Tx {
    /** allow(x, y, z): false for a tile this edit may not touch (paint mask, locked area) */
    constructor(world, cat, label, allow) { this.world = world; this.cat = cat; this.label = label || ''; this.allow = allow || null; this.changes = new Map(); this.refused = 0; }
    get(x, y, z) { const c = this.changes.get(key(x, y, z)); return c !== undefined ? c : this.world.get(x, y, z); }
    /** how many of these tiles the edit may not touch */
    blocked(keys) { let n = 0; for (const k of keys) { const p = unkey(k); if (!onMap(...p) || (this.allow && !this.allow(...p))) n++; } return n; }
    set(x, y, z, tile) {
      if (!onMap(x, y, z)) return false;
      if (this.allow && !this.allow(x, y, z)) { this.refused++; return false; }
      this.changes.set(key(x, y, z), tile && (tile[0] || tile[1] || tile[2].length) ? tile : null);
      return true;
    }
    /** drops what did not change, and applies the rest; returns [[x, y, z, before, after], ...] */
    commit() {
      const out = [];
      for (const [k, after] of this.changes) {
        const [x, y, z] = unkey(k), before = this.world.get(x, y, z);
        if (JSON.stringify(before) === JSON.stringify(after)) continue;
        out.push([x, y, z, before, after]);
        this.world.set(x, y, z, after);
      }
      return out;
    }
  }

  // ---------------------------------------------------------------- automatic edges
  const EDGE = { auto: true, mode: 'both', replaceManual: true, vary: true };
  function autoEdges(tx, x, y, z, mode, r) {
    const cat = tx.cat, tile = tx.get(x, y, z), me = cat.groundName(tile);
    if (!me) return [];
    const near = N8.map(([a, b]) => cat.groundName(tx.get(x + a, y + b, z))).map((n) => (n && cat.quiet.size && cat.quiet.has(me + '|' + n) ? me : n));
    const mine = cat.grounds[me], out = [];
    if (cat.water.has(me)) {
      // a cliff over the water keeps its own rim (its picture stands one tile up and shows nothing at the foot); only low land has a beach
      const cliff = (n) => !!n && !cat.water.has(n) && cat.grounds[n] && cat.grounds[n].solid && (cat.grounds[n].borders || []).find((b) => b.align !== 'inner' && b.to === '*' && cat.borders[b.border]);
      const land = near.map((n) => !!n && !cat.water.has(n) && !cliff(n) && !(cat.grounds[n] && /bridge|ford/.test(n)));
      const beach = shorePieces(...land).map((p) => cat.shore[p]).filter(Boolean);
      for (const n of new Set(near)) if (cliff(n)) beach.push(...borderPieces(...near.map((v) => v === n)).map((p) => cat.borders[cliff(n).border][SLOTS.indexOf(p)]).filter(Boolean).map((v) => pick(v, r)));
      return beach;
    }
    const friend = (a, b) => a === b || (mine && mine.friends && mine.friends.includes(b)) || (cat.grounds[b] && (cat.grounds[b].friends || []).includes(a));
    const slots = (set, mask) => borderPieces(...mask).map((p) => cat.borders[set][SLOTS.indexOf(p)]).filter(Boolean).map((v) => pick(v, r));
    for (const n of new Set(near)) {
      const g = n && cat.grounds[n];
      if (!g || friend(me, n)) continue;
      if (mode !== 'inner' && g.z > (mine ? mine.z : -1)) {
        const rules = (g.borders || []).filter((b) => b.align !== 'inner' && cat.borders[b.border]);
        const rule = rules.find((b) => b.to === me) || rules.find((b) => b.to === '*');
        if (rule) out.push([g.z, slots(rule.border, near.map((v) => v === n))]);
      }
      if (mode !== 'outer' && mine) {
        const rule = (mine.borders || []).find((b) => b.align === 'inner' && cat.borders[b.border] && (b.to === n || b.to === '*'));
        if (rule) out.push([mine.z, slots(rule.border, near.map((v) => v === n))]);
      }
    }
    return out.sort((a, b) => a[0] - b[0]).flatMap((o) => o[1]);
  }
  /** makes the edges of these tiles and their neighbours again; replaceManual false leaves edges where the rule asks for none (drawn by hand) */
  function borderize(tx, keys, opts) {
    const o = Object.assign({}, EDGE, opts), cat = tx.cat, todo = new Set();
    for (const k of keys) { const [x, y, z] = unkey(k); todo.add(k); for (const [a, b] of N8) todo.add(key(x + a, y + b, z)); }
    for (const k of todo) {
      const [x, y, z] = unkey(k), tile = tx.get(x, y, z);
      if (!tile) continue;
      const had = tile[2].filter((i) => cat.borderIds.has(idOf(i)));
      const r = rng(Math.floor(hash2(x, y, 77 + z) * 4294967295));
      const want = autoEdges(tx, x, y, z, o.mode, r);
      if (!want.length && (!had.length || !o.replaceManual)) continue;
      const next = [], rest = [];
      for (const i of tile[2]) if (!cat.borderIds.has(idOf(i))) (cat.isGround(i) ? next : rest).push(i);
      const items = [...next, ...want, ...rest];
      if (JSON.stringify(items) !== JSON.stringify(tile[2])) tx.set(x, y, z, [tile[0], tile[1], items]);
    }
  }

  // ---------------------------------------------------------------- painting
  function brushPoints(cx, cy, size, shape) {
    const out = [], lo = -Math.floor((size - 1) / 2), hi = lo + size - 1, mid = (lo + hi) / 2, r2 = (size / 2) * (size / 2) + 0.1;
    for (let b = lo; b <= hi; b++) for (let a = lo; a <= hi; a++) if (shape !== 'circle' || (a - mid) ** 2 + (b - mid) ** 2 <= r2) out.push([cx + a, cy + b]);
    return out;
  }
  function line(x0, y0, x1, y1) {
    const out = [], n = Math.max(Math.abs(x1 - x0), Math.abs(y1 - y0));
    for (let i = 0; i <= n; i++) out.push([Math.round(x0 + ((x1 - x0) * i) / (n || 1)), Math.round(y0 + ((y1 - y0) * i) / (n || 1))]);
    return out;
  }
  const keysOf = (pts, z) => pts.map(([x, y]) => key(x, y, z));

  function setGround(tx, x, y, z, rows, r, clear) {
    const old = tx.get(x, y, z) || [0, 0, []];
    const rest = clear ? [] : old[2].filter((i) => !tx.cat.isGround(i) && !tx.cat.borderIds.has(idOf(i)));
    return tx.set(x, y, z, [old[0], old[1], [pick(rows, r), ...rest]]);
  }
  function paintGround(tx, keys, name, opts, r) {
    const g = tx.cat.grounds[name], done = [];
    if (!g) return done;
    for (const k of keys) {
      const [x, y, z] = unkey(k);
      if (tx.cat.groundName(tx.get(x, y, z)) !== name) setGround(tx, x, y, z, opts && opts.vary === false ? [g.items[0]] : g.items, r, g.solid || tx.cat.water.has(name));
      done.push(k);
    }
    if (!opts || opts.auto !== false) borderize(tx, done, opts);
    return done;
  }
  function dropGround(tx, keys, opts) {
    for (const k of keys) {
      const [x, y, z] = unkey(k), t = tx.get(x, y, z);
      if (t) tx.set(x, y, z, [t[0], t[1], t[2].filter((i) => !tx.cat.isGround(i) && !tx.cat.borderIds.has(idOf(i)))]);
    }
    if (!opts || opts.auto !== false) borderize(tx, keys, opts);
  }
  function alignWalls(tx, keys, r) {
    const cat = tx.cat, todo = new Set();
    for (const k of keys) { const [x, y, z] = unkey(k); todo.add(k); for (const [a, b] of N4) todo.add(key(x + a, y + b, z)); }
    for (const k of todo) {
      const [x, y, z] = unkey(k), t = tx.get(x, y, z), me = cat.wallAt(t);
      if (!me) continue;
      const on = N4.map(([a, b]) => !!cat.wallAt(tx.get(x + a, y + b, z)));
      const items = t[2].map((it) => {
        const w = cat.wallOf.get(idOf(it));
        if (!w) return it;
        let id;
        if (w.kind === 'door') id = cat.pieces[on[0] || on[2] ? 'door_v' : 'door_h'] || idOf(it);
        else {
          const want = wallPiece(...on);
          if (w.kind === want || !(cat.walls[w.name][want] || []).length) return it;
          id = pick(cat.walls[w.name][want], r);
        }
        return typeof it === 'object' ? Object.assign({}, it, { i: id }) : id;
      });
      if (JSON.stringify(items) !== JSON.stringify(t[2])) tx.set(x, y, z, [t[0], t[1], items]);
    }
  }
  function paintWall(tx, keys, name, r) {
    const w = tx.cat.walls[name];
    if (!w) return;
    for (const k of keys) {
      const [x, y, z] = unkey(k), t = tx.get(x, y, z) || [0, 0, []];
      const rest = t[2].filter((i) => !tx.cat.wallOf.has(idOf(i)));
      const at = rest.findIndex((i) => tx.cat.fact(idOf(i)).o > 1);
      rest.splice(at < 0 ? rest.length : at, 0, pick(w.pole, r));
      tx.set(x, y, z, [t[0], t[1], rest]);
    }
    alignWalls(tx, keys, r);
  }
  function placeDoor(tx, k, r) {
    const [x, y, z] = unkey(k), t = tx.get(x, y, z);
    if (!tx.cat.wallAt(t)) return false;
    const items = t[2].filter((i) => !tx.cat.wallOf.has(idOf(i)));
    tx.set(x, y, z, [t[0], t[1], [...items, tx.cat.pieces.door_h]]);
    alignWalls(tx, [k], r);
    return true;
  }
  /** one thing on a tile: only where there is ground, no wall and nothing that blocks already */
  function placeThing(tx, x, y, z, id, force) {
    const t = tx.get(x, y, z);
    if (!force && (!t || !tx.cat.walkable(t) || t[2].some((i) => idOf(i) === id))) return false;
    const old = t || [0, 0, []], o = tx.cat.fact(id).o, items = old[2].slice();
    if (o === 0) { const g = items.findIndex((i) => tx.cat.isGround(i)); if (g >= 0) items[g] = id; else items.unshift(id); }
    else {
      let at = items.findIndex((i) => { const q = tx.cat.fact(idOf(i)).o; return q > o; });
      if (at < 0) at = items.length;
      items.splice(at, 0, id);
    }
    return tx.set(x, y, z, [old[0], old[1], items]);
  }
  const hard = (tx, x, y, z) => { const t = tx.get(x, y, z), g = t && tx.cat.grounds[tx.cat.groundName(t)]; return !!t && (!!tx.cat.wallAt(t) || !!(g && g.solid)); };
  /** may a decoration of this group stand here, by the way its owner set: where (wall, edge, open), group (patches of that size), gap.
      One tile clicked by hand is never refused */
  function placing(tx, x, y, z, name, p, r) {
    const cat = tx.cat;
    if (p.where === 'wall' && !N4.some(([a, b]) => hard(tx, x + a, y + b, z))) return false;
    if (p.where === 'open' && N8.some(([a, b]) => hard(tx, x + a, y + b, z))) return false;
    if (p.where === 'edge') { const g = cat.groundName(tx.get(x, y, z)); if (!N4.some(([a, b]) => cat.groundName(tx.get(x + a, y + b, z)) !== g)) return false; }
    if (p.group) { let h = 7; for (const c of name) h = (h * 31 + c.charCodeAt(0)) % 99991; if (noise(x, y, p.group, h) + (r() - 0.5) * 0.16 < 0.57) return false; }
    if (p.gap) for (let b = -p.gap; b <= p.gap; b++) for (let a = -p.gap; a <= p.gap; a++) { const t = (a || b) && tx.get(x + a, y + b, z); if (t && t[2].some((i) => { const id = idOf(i); return cat.doodadOf.get(id) === name || (p.h || []).includes(id) || (p.v || []).includes(id); })) return false; }
    return true;
  }
  /** the ids that face the wall beside the tile, or null */
  function turned(tx, x, y, z, p) {
    if (p.h && p.h.length && (hard(tx, x, y - 1, z) || hard(tx, x, y + 1, z))) return p.h;
    return p.v && p.v.length && (hard(tx, x - 1, y, z) || hard(tx, x + 1, y, z)) ? p.v : null;
  }
  /** the id a generator lays for this one, by the way its owner set for the group: the same id, one that faces the wall, or 0 for "not here" */
  function asKept(tx, x, y, z, id, r) {
    const ways = (tx.cat.raw.library || {}).placing, name = ways && tx.cat.doodadOf.get(id), p = name && ways[name];
    if (!p) return id;
    if (!placing(tx, x, y, z, name, p, r)) return 0;
    const turn = turned(tx, x, y, z, p); return turn ? r.pick(turn) : id;
  }
  function paintDoodad(tx, keys, names, r, density) {
    let n = 0;
    for (const k of keys) {
      if (density < 1 && r() > density) continue;
      const name = names.length === 1 ? names[0] : r.pick(names), d = tx.cat.doodads[name], [x, y, z] = unkey(k), p = ((tx.cat.raw.library || {}).placing || {})[name];
      if (!d || (p && keys.length > 1 && !placing(tx, x, y, z, name, p, r))) continue;
      const turn = p && turned(tx, x, y, z, p);
      if (placeThing(tx, x, y, z, turn ? r.pick(turn) : pick(d.items, r))) n++;
    }
    return n;
  }
  function paintCarpet(tx, keys, name, r) {
    const cat = tx.cat, c = cat.carpets[name], todo = new Set();
    const at = (x, y, z) => { const t = tx.get(x, y, z); return !!t && t[2].some((i) => cat.carpetOf.get(idOf(i)) === name); };
    for (const k of keys) {
      const [x, y, z] = unkey(k), t = tx.get(x, y, z);
      if (t && !at(x, y, z)) tx.set(x, y, z, [t[0], t[1], [...t[2].filter((i) => !cat.carpetOf.has(idOf(i))), pick(c.centre, r)]]);
      for (const [a, b] of [[0, 0], ...N8]) todo.add(key(x + a, y + b, z));
    }
    for (const k of todo) {
      const [x, y, z] = unkey(k);
      if (!at(x, y, z)) continue;
      const piece = borderPieces(...N8.map(([a, b]) => !at(x + a, y + b, z)))[0], t = tx.get(x, y, z);
      const id = pick((piece && c.edges[SLOTS.indexOf(piece)]) || c.centre, r);
      tx.set(x, y, z, [t[0], t[1], t[2].map((i) => (cat.carpetOf.get(idOf(i)) === name ? id : i))]);
    }
  }
  function erase(tx, keys, what, opts, r) {
    for (const k of keys) {
      const [x, y, z] = unkey(k), t = tx.get(x, y, z);
      if (!t) continue;
      if (what === 'all') tx.set(x, y, z, null);
      else if (what === 'top') { const n = t[2].length; if (n) tx.set(x, y, z, [t[0], t[1], t[2].slice(0, n - 1)]); }
      else tx.set(x, y, z, [t[0], t[1], t[2].filter((i) => tx.cat.isGround(i) || tx.cat.borderIds.has(idOf(i)))]);
    }
    alignWalls(tx, keys, r);
    if (!opts || opts.auto !== false) borderize(tx, keys, opts);
  }
  function setFlag(tx, keys, bit, on) {
    for (const k of keys) { const [x, y, z] = unkey(k), t = tx.get(x, y, z); if (t) tx.set(x, y, z, [on ? t[0] | bit : t[0] & ~bit, t[1], t[2]]); }
  }
  function setHouse(tx, keys, id) { for (const k of keys) { const [x, y, z] = unkey(k), t = tx.get(x, y, z); if (t) tx.set(x, y, z, [t[0], id, t[2]]); } }
  /** an edge set drawn by hand round an area, on the tiles inside it (inner) or just outside; no ground needed */
  function drawEdge(tx, keys, set, inner) {
    const area = new Set(keys), cat = tx.cat, ring = new Set(), r = rng(5);
    for (const k of area) { const [x, y, z] = unkey(k); if (inner) ring.add(k); else for (const [a, b] of N8) { const q = key(x + a, y + b, z); if (!area.has(q)) ring.add(q); } }
    for (const k of ring) {
      const [x, y, z] = unkey(k);
      const mask = N8.map(([a, b]) => area.has(key(x + a, y + b, z)) !== !!inner);
      const ids = borderPieces(...mask).map((p) => cat.borders[set][SLOTS.indexOf(p)]).filter(Boolean).map((v) => pick(v, r));
      if (!ids.length) continue;
      const t = tx.get(x, y, z) || [0, 0, []];
      const own = new Set(cat.borders[set].flatMap((v) => (Array.isArray(v) ? v.map((q) => q[0]) : [v])));
      const items = t[2].filter((i) => !own.has(idOf(i))), at = items.findIndex((i) => cat.fact(idOf(i)).o > 1);
      items.splice(at < 0 ? items.length : at, 0, ...ids);
      tx.set(x, y, z, [t[0], t[1], items]);
    }
  }

  // ---------------------------------------------------------------- areas
  function flood(world, x, y, z, same, limit) {
    const out = [key(x, y, z)], seen = new Set(out);
    for (let i = 0; i < out.length; i++) {
      const [cx, cy] = unkey(out[i]);
      for (const [a, b] of N4) {
        const nx = cx + a, ny = cy + b, k = key(nx, ny, z);
        if (nx < 0 || ny < 0 || nx > 65535 || ny > 65535 || seen.has(k) || !same(world.get(nx, ny, z), nx, ny)) continue;
        if (out.length >= limit) return { keys: out, open: true };
        seen.add(k); out.push(k);
      }
    }
    return { keys: out, open: false };
  }
  /** what the wand takes from the clicked tile: its wall, else its ground, or the kind asked for; `share` keeps the nearest part */
  function wand(world, cat, x, y, z, kind, share, limit) {
    const t = world.get(x, y, z), wall = cat.wallAt(t), g = cat.groundName(t);
    let same;
    if (kind === 'item') { const top = t && t[2].length ? idOf(t[2][t[2].length - 1]) : 0; same = (q) => !!q && q[2].some((i) => idOf(i) === top); }
    else if (kind === 'zone') { const f = t ? t[0] : 0; same = (q) => !!q && q[0] === f; }
    else if (kind === 'house') { const h = t ? t[1] : 0; same = (q) => !!q && q[1] === h; }
    else if (kind !== 'ground' && wall) same = (q) => { const w = cat.wallAt(q); return !!w && (w.name === wall.name || w.kind === 'door' || wall.kind === 'door'); };
    else same = (q) => cat.groundName(q) === g;
    const got = flood(world, x, y, z, same, limit || 40000);
    if (share < 1) got.keys = got.keys.slice(0, Math.max(1, Math.round(got.keys.length * share)));
    return got;
  }
  function rectKeys(x0, y0, x1, y1, z) {
    const out = [];
    for (let y = Math.min(y0, y1); y <= Math.max(y0, y1); y++) for (let x = Math.min(x0, x1); x <= Math.max(x0, x1); x++) out.push(key(x, y, z));
    return out;
  }
  function boxOf(keys) {
    let b = null;
    for (const k of keys) { const [x, y, z] = unkey(k); if (!b) b = [x, y, z, x, y, z]; else { b[0] = Math.min(b[0], x); b[1] = Math.min(b[1], y); b[2] = Math.min(b[2], z); b[3] = Math.max(b[3], x); b[4] = Math.max(b[4], y); b[5] = Math.max(b[5], z); } }
    return b;
  }

  /** fills `keys` like the map round them: tiles are reduced to classes (ground, and one thing on it), which classes may touch is
      learned from the frame, and each cell takes a class all its decided neighbours allow */
  function wfcFill(tx, keys, seed, frame) {
    const cat = tx.cat, r = rng(seed), hole = new Set(keys), z = unkey(keys[0])[2], b = boxOf(keys), m = frame || 8;
    const classes = [], index = new Map(), sample = new Map();
    const classify = (t) => {
      const g = cat.groundName(t);
      if (!g) return -1;
      const thing = t[2].filter((i) => !cat.isGround(i) && !cat.borderIds.has(idOf(i)) && typeof i === 'number');
      const id = g + '|' + (thing.length ? thing.join(',') : '');
      if (!index.has(id)) { index.set(id, classes.length); classes.push({ g, ground: t[2].filter((i) => cat.isGround(i)), things: thing, n: 0 }); }
      const n = index.get(id);
      classes[n].n++; classes[n].ground.push(...t[2].filter((i) => cat.isGround(i)));
      return n;
    };
    for (let y = b[1] - m; y <= b[4] + m; y++) for (let x = b[0] - m; x <= b[3] + m; x++) {
      const k = key(x, y, z);
      if (!hole.has(k)) { const c = classify(tx.world.get(x, y, z)); if (c >= 0) sample.set(k, c); }
    }
    if (!classes.length) return 0;
    const allow = N4.map(() => classes.map(() => new Set()));
    for (const [k, c] of sample) { const [x, y] = unkey(k); N4.forEach(([a, q], d) => { const n = sample.get(key(x + a, y + q, z)); if (n !== undefined) { allow[d][c].add(n); allow[(d + 2) % 4][n].add(c); } }); }
    for (let c = 0; c < classes.length; c++) for (const d of allow) if (!classes[c].things.length) d[c].add(c);
    const all = classes.map((_, i) => i), wave = new Map(keys.map((k) => [k, all])), out = new Map();
    const narrow = (from, options) => {
      const todo = [[from, options]];
      while (todo.length) {
        const [k, opts] = todo.pop(), [x, y] = unkey(k);
        N4.forEach(([a, q], d) => {
          const nk = key(x + a, y + q, z), cur = wave.get(nk);
          if (!cur) return;
          const next = cur.filter((c) => opts.some((o) => allow[d][o].has(c)));
          if (next.length && next.length < cur.length) { wave.set(nk, next); todo.push([nk, next]); }
        });
      }
    };
    for (const [k, c] of sample) narrow(k, [c]);
    while (wave.size) {
      let best = null, low = 1e9;
      for (const [k, o] of wave) { const v = o.length + r() * 0.5; if (v < low) { low = v; best = k; } }
      const [x, y] = unkey(best);
      const near = N4.map(([a, q]) => { const k = key(x + a, y + q, z); return out.has(k) ? out.get(k) : sample.get(k); });
      const c = pick(wave.get(best).map((i) => [i, classes[i].n * (near.some((n) => n !== undefined && classes[n].g === classes[i].g) ? 6 : 1)]), r);
      wave.delete(best); out.set(best, c); narrow(best, [c]);
    }
    for (const [k, c] of out) { const [x, y] = unkey(k), t = tx.world.get(x, y, z) || [0, 0, []]; tx.set(x, y, z, [t[0], t[1], [idOf(r.pick(classes[c].ground)), ...classes[c].things]]); }
    alignWalls(tx, keys, r);
    borderize(tx, keys);
    return out.size;
  }

  /** softens the line between grounds; style: 'organico' rounds it, 'selvagem' roughens it first; strength 0..1 */
  function smoothEdges(tx, keys, style, strength, seed) {
    const area = new Set(keys), cat = tx.cat, rounds = style === 'classico' ? 1 : 1 + Math.round(strength * 3), moved = [];
    const rowsFor = new Map();
    for (let n = 0; n < rounds; n++) {
      const next = [];
      for (const k of area) {
        const [x, y, z] = unkey(k), t = tx.get(x, y, z), me = cat.groundName(t);
        if (!me) continue;
        const votes = new Map([[me, 1.5]]);
        for (const [a, b] of N8) { const g = cat.groundName(tx.get(x + a, y + b, z)); if (g) votes.set(g, (votes.get(g) || 0) + (a && b ? 0.7 : 1)); }
        if (votes.size < 2) continue;
        const wild = style === 'selvagem' && n === 0 ? 3.2 * strength : style === 'classico' ? 0 : 1.8 * strength;
        let best = me, top = -1;
        [...votes].forEach(([g, v], i) => { const q = v + wild * (noise(x, y, 4, seed + i * 31 + n * 7) - 0.5) * 2; if (q > top && cat.grounds[g]) { top = q; best = g; } });
        if (best !== me && cat.grounds[me]) next.push([k, best]);
      }
      for (const [k, g] of next) { const [x, y, z] = unkey(k); if (!rowsFor.has(g)) rowsFor.set(g, rng(seed + rowsFor.size)); setGround(tx, x, y, z, cat.grounds[g].items, rowsFor.get(g), cat.grounds[g].solid); moved.push(k); }
      if (!next.length) break;
    }
    borderize(tx, moved.length ? moved : keys);
    return moved.length;
  }
  /** eats into the ground of the area from its edge with whatever lies outside it; amount 0..1 */
  function erode(tx, keys, amount, seed, partner) {
    const cat = tx.cat, area = new Set(keys), r = rng(seed), done = [];
    const rings = 1 + Math.round(amount * 2);
    for (let n = 0; n < rings; n++) {
      const now = [];
      for (const k of area) {
        const [x, y, z] = unkey(k), me = cat.groundName(tx.get(x, y, z));
        if (!me) continue;
        const other = N4.map(([a, b]) => cat.groundName(tx.get(x + a, y + b, z))).find((g) => g && g !== me && cat.grounds[g] && (!partner || g === partner));
        if (other && noise(x, y, 3, seed + n) < 0.35 + amount * 0.3) now.push([k, other]);
      }
      for (const [k, g] of now) { const [x, y, z] = unkey(k); setGround(tx, x, y, z, cat.grounds[g].items, r); done.push(k); area.delete(k); }
    }
    borderize(tx, done);
    return done.length;
  }
  /** soft patches of another ground inside a wide area, never on its rim; share 0..1 */
  function patches(tx, keys, name, share, seed) {
    const area = new Set(keys), cat = tx.cat, g = cat.grounds[name], r = rng(seed), rows = [];
    if (!g) return 0;
    for (const k of area) {
      const [x, y, z] = unkey(k);
      if (N8.every(([a, b]) => area.has(key(x + a, y + b, z)))) rows.push([noise(x, y, 6, seed), k]);
    }
    rows.sort((a, b) => b[0] - a[0]);
    const put = new Set(rows.slice(0, Math.round(rows.length * share)).map((q) => q[1]));
    for (const k of [...put]) { const [x, y, z] = unkey(k); if (N4.filter(([a, b]) => put.has(key(x + a, y + b, z))).length < 2) put.delete(k); }
    for (const k of put) { const [x, y, z] = unkey(k); setGround(tx, x, y, z, g.items, r); }
    borderize(tx, [...put]);
    return put.size;
  }

  // ---------------------------------------------------------------- clipboard
  function copyKeys(world, keys) {
    const b = boxOf(keys);
    if (!b) return null;
    const tiles = [];
    for (const k of keys) { const [x, y, z] = unkey(k), t = world.get(x, y, z); if (t) tiles.push([x - b[0], y - b[1], z - b[2], clone(t)]); }
    return { w: b[3] - b[0] + 1, h: b[4] - b[1] + 1, from: b.slice(0, 3), tiles, spawns: [] };
  }
  function rotateClip(clip) {
    return { w: clip.h, h: clip.w, from: clip.from, tiles: clip.tiles.map(([x, y, z, t]) => [clip.h - 1 - y, x, z, t]),
      spawns: (clip.spawns || []).map((s) => Object.assign({}, s, { x: clip.h - 1 - s.y, y: s.x, m: s.m.map((m) => [m[0], -m[2], m[1], m[3], m[4], (m[5] + 1) % 4, ...m.slice(6)]) })), turned: true };
  }
  function mirrorClip(clip) {
    return { w: clip.w, h: clip.h, from: clip.from, tiles: clip.tiles.map(([x, y, z, t]) => [clip.w - 1 - x, y, z, t]),
      spawns: (clip.spawns || []).map((s) => Object.assign({}, s, { x: clip.w - 1 - s.x, m: s.m.map((m) => [m[0], -m[1], m[2], m[3], m[4], (4 - m[5]) % 4, ...m.slice(6)]) })), turned: true };
  }
  function pasteClip(tx, clip, x, y, z, opts) {
    const keys = [], cat = tx.cat, o = opts || {};
    for (const [dx, dy, dz, t] of clip.tiles) {
      const old = tx.get(x + dx, y + dy, z + dz);
      let next = clone(t);
      if (clip.turned) next[2] = next[2].filter((i) => !cat.borderIds.has(idOf(i)));
      if (o.merge && old) next = [old[0] | t[0], old[1] || t[1], next[2].some((i) => cat.isGround(i)) ? next[2] : [...old[2], ...next[2]]];
      if (tx.set(x + dx, y + dy, z + dz, next)) keys.push(key(x + dx, y + dy, z + dz));
    }
    if (clip.turned) alignWalls(tx, keys, rng(9));
    if (clip.turned || o.auto) borderize(tx, keys, o);
    return keys;
  }

  /** the creatures that stand on a tile `inside` takes, as spawns of their own, and the spawns that stay: [taken, left] */
  function splitSpawns(spawns, inside) {
    const taken = [], left = [];
    for (const s of spawns) {
      const on = s.m.filter((m) => inside(s.x + m[1], s.y + m[2], s.z));
      if (!s.m.length) (inside(s.x, s.y, s.z) ? taken : left).push(s);
      else if (!on.length) left.push(s);
      else if (on.length === s.m.length && inside(s.x, s.y, s.z)) taken.push(s);
      else {
        const xs = on.map((m) => s.x + m[1]), ys = on.map((m) => s.y + m[2]), x = (Math.min(...xs) + Math.max(...xs)) >> 1, y = (Math.min(...ys) + Math.max(...ys)) >> 1;
        const m = on.map((q) => [q[0], s.x + q[1] - x, s.y + q[2] - y, ...q.slice(3)]);
        taken.push(Object.assign({}, s, { x, y, m, r: Math.max(1, ...m.map((q) => Math.max(Math.abs(q[1]), Math.abs(q[2])))) }));
        if (on.length < s.m.length) left.push(Object.assign({}, s, { m: s.m.filter((q) => !on.includes(q)) }));
      }
    }
    return [taken, left];
  }
  const shifted = (spawns, x, y, z) => spawns.map((s) => Object.assign({}, s, { x: s.x + x, y: s.y + y, z: s.z + z }));
  /** where each selected tile goes in a turn (flip: a mirror) round the corner of the selection; null when that leaves the map */
  function turnKeys(keys, flip) {
    const b = boxOf(keys);
    if (!b || (!flip && !(onMap(b[0] + b[4] - b[1], b[1] + b[3] - b[0], b[2])))) return null;
    return keys.map((k) => { const [x, y, z] = unkey(k); return flip ? key(b[0] + b[3] - x, y, z) : key(b[0] + b[4] - y, b[1] + x - b[0], z); });
  }
  const OUT = 'A área sairia do mapa. Nada mudou.';
  const moveKeys = (keys, dx, dy) => { const b = boxOf(keys); if (!b || !onMap(b[0] + dx, b[1] + dy, b[2]) || !onMap(b[3] + dx, b[4] + dy, b[5])) return null; return keys.map((k) => { const [x, y, z] = unkey(k); return key(x + dx, y + dy, z); }); };
  /** takes the selection from `keys` to `to` with its creatures, whole or not at all: {keys, spawns} or {why} */
  function carry(tx, keys, to, spawns, opts, put) {
    if (!to) return { why: OUT };
    const set = new Set(keys), clip = copyKeys(tx.world, keys);
    if (!clip) return { why: 'Nada na seleção.' };
    if (tx.blocked(new Set([...keys, ...to]))) return { why: 'Parte do caminho está na máscara, em área trancada ou ainda carregando. Nada mudou.' };
    const b = clip.from, [taken, left] = splitSpawns(spawns, (x, y, z) => set.has(key(x, y, z)));
    clip.spawns = shifted(taken, -b[0], -b[1], -b[2]);
    keys.forEach((k) => tx.set(...unkey(k), null));
    const [next, at, o] = put(clip, b), got = pasteClip(tx, next, ...at, o);
    borderize(tx, [...keys, ...got], opts);
    return { keys: got, spawns: taken.length ? [...left, ...shifted(next.spawns, ...at)] : spawns };
  }
  const moveSel = (tx, keys, dx, dy, spawns, opts) => carry(tx, keys, moveKeys(keys, dx, dy), spawns, opts, (clip, b) => [clip, [b[0] + dx, b[1] + dy, b[2]], { merge: true }]);
  function turnSel(tx, keys, flip, spawns, opts) {
    const set = new Set(keys), to = turnKeys(keys, flip);
    if (to && to.some((k) => !set.has(k) && tx.world.get(...unkey(k)))) return { why: 'O giro cobriria tiles fora da seleção que têm algo. Nada mudou.' };
    return carry(tx, keys, to, spawns, opts, (clip, b) => [flip ? mirrorClip(clip) : rotateClip(clip), b]);
  }

  // ---------------------------------------------------------------- fields of an item
  /** what stands inside a container as text, id:count; a star marks an entry that holds more than that */
  const contentsText = (list) => (list || []).map((q) => (typeof q === 'object' ? q.i + (q.n ? ':' + q.n : '') + (Object.keys(q).some((k) => k !== 'i' && k !== 'n') ? '*' : '') : q)).join(', ');
  /** the list the text asks for; what was inside already keeps all it holds and changes only its count */
  function contentsOf(old, text) {
    const had = old || [], used = new Set();
    const rows = text.split(/[,;\s]+/).filter(Boolean).map((q) => q.replace(/\*$/, '').split(':').map(Number)).filter(([a]) => a > 0 && a < 65536 && a % 1 === 0);
    const from = rows.map(([a], i) => (had[i] !== undefined && idOf(had[i]) === a ? (used.add(i), i) : -1));
    return rows.map(([a, n], i) => {
      let j = from[i];
      if (j < 0) { j = had.findIndex((q, k) => !used.has(k) && idOf(q) === a); if (j >= 0) used.add(j); }
      const e = Object.assign({}, j >= 0 && typeof had[j] === 'object' ? had[j] : { i: a });
      if (n > 0) e.n = Math.min(255, Math.floor(n)); else delete e.n;
      return Object.keys(e).length === 1 ? a : e;
    });
  }
  /** a position typed as X, Y, Z: null when the field is empty, an error when it is not on a map */
  function placeOf(text) {
    if (!text.trim()) return null;
    const q = (text.match(/-?\d+/g) || []).map(Number);
    if (q.length !== 3 || !onMap(...q)) throw new Error('Escreva X, Y e Z: X e Y de 0 a 65535, andar de 0 a 15.');
    return q;
  }

  // ---------------------------------------------------------------- tidying a selection
  /** lays the loose things of the area out again; pattern: trilha, clareira, sala, corredor, natural, tatico. A way through always stays */
  function organize(tx, keys, pattern, seed) {
    const cat = tx.cat, r = rng(seed), b = boxOf(keys), area = new Set(keys), z = b[2], loose = [], free = [];
    const cx = (b[0] + b[3]) / 2, cy = (b[1] + b[4]) / 2, wide = b[3] - b[0] >= b[4] - b[1];
    for (const k of keys) {
      const [x, y] = unkey(k), t = tx.get(x, y, z);
      if (!t || !cat.groundName(t) || cat.wallAt(t)) continue;
      const take = t[2].filter((i) => typeof i === 'number' && !cat.isGround(i) && !cat.borderIds.has(i) && !cat.fact(i).fc && cat.fact(i).o !== 0);
      const rest = t[2].filter((i) => !take.includes(i));
      loose.push(...take);
      if (take.length) tx.set(x, y, z, [t[0], t[1], rest]);
      if (cat.walkable([t[0], t[1], rest])) free.push(k);
    }
    const open = new Set(free), way = new Set(), len = wide ? b[3] - b[0] + 1 : b[4] - b[1] + 1, cross = wide ? b[4] - b[1] + 1 : b[3] - b[0] + 1;
    const sway = pattern === 'sala' || pattern === 'corredor' ? 0 : pattern === 'tatico' ? 0.22 : 0.3, half = cross >= 7 ? 1 : 0;
    for (let i = 0; i < len; i++) {
      const c = Math.round((wide ? cy : cx) + (noise(i, 0, 9, seed) - 0.5) * 2 * sway * cross);
      const p = Math.round((wide ? cy : cx) + (noise(i - 1, 0, 9, seed) - 0.5) * 2 * sway * cross);
      for (let q = Math.min(c, p) - half; q <= Math.max(c, p) + half; q++) way.add(wide ? key(b[0] + i, q, z) : key(q, b[1] + i, z));
    }
    const dWay = (x, y) => { for (let d = 0; d < 12; d++) for (let q = -d; q <= d; q++) if (way.has(key(x + q, y - d, z)) || way.has(key(x + q, y + d, z)) || way.has(key(x - d, y + q, z)) || way.has(key(x + d, y + q, z))) return d; return 12; };
    const rad = Math.min(b[3] - b[0], b[4] - b[1]) / 2 || 1;
    const score = (x, y) => {
      const jitter = r() * 0.35, along = wide ? x - b[0] : y - b[1], off = wide ? y - cy : x - cx;
      if (pattern === 'clareira') return Math.hypot(x - cx, y - cy) / rad + jitter;
      if (pattern === 'corredor') return (Math.abs(off) / (cross / 2)) * 2 + (along % 3 === 0 ? 1 : 0) + jitter * 0.2;
      if (pattern === 'sala') return ((x - b[0]) % 4 === 1 && (y - b[1]) % 4 === 1 ? 2 : 0) + Math.max(Math.abs(x - cx) / (cx - b[0] + 1), Math.abs(y - cy) / (cy - b[1] + 1));
      if (pattern === 'tatico') return (Math.abs((along % 10) - 5) < 2 ? 1.5 : 0) + (dWay(x, y) <= 2 ? 1 : 0) + ((Math.floor(along / 10) % 2 ? off > 0 : off < 0) ? 0.8 : 0) + jitter;
      if (pattern === 'natural') return noise(x, y, 5, seed + 3) * 2 + jitter;
      return -Math.abs(dWay(x, y) - 2) / 4 + jitter;
    };
    const spots = free.filter((k) => !way.has(k)).map((k) => { const [x, y] = unkey(k); return [score(x, y), k]; }).sort((p, q) => q[0] - p[0]).map((p) => p[1]);
    const taken = new Set();
    const put = (id, k) => { const [x, y] = unkey(k), t = tx.get(x, y, z); tx.set(x, y, z, [t[0], t[1], [...t[2], id]]); taken.add(k); };
    const solid = r.shuffle(loose.filter((i) => cat.fact(i).b)), soft = r.shuffle(loose.filter((i) => !cat.fact(i).b));
    let left = 0;
    // the pairs of a symmetric room face each other across the middle
    if (pattern === 'sala') {
      solid.sort((p, q) => p - q);
      for (const k of spots) {
        if (!solid.length) break;
        const [x, y] = unkey(k), m = key(Math.round(2 * cx) - x, y, z);
        if (taken.has(k) || taken.has(m) || !open.has(m) || way.has(m)) continue;
        put(solid.pop(), k);
        if (m !== k && solid.length) put(solid.pop(), m);
      }
    }
    // a solid thing goes down only if everything open stays joined
    const joined = (k) => {
      const [x, y] = unkey(k), ring = [[0, -1], [1, -1], [1, 0], [1, 1], [0, 1], [-1, 1], [-1, 0], [-1, -1]].map(([a, q]) => { const n = key(x + a, y + q, z); return open.has(n) && !taken.has(n); });
      let turns = 0;
      for (let i = 0; i < 8; i++) if (ring[i] && !ring[(i + 1) % 8]) turns++;
      return turns <= 1;
    };
    for (const k of spots) { if (!solid.length) break; if (!taken.has(k) && joined(k)) put(solid.pop(), k); }
    left += solid.length;
    const rest = r.shuffle(free.filter((k) => !taken.has(k)));
    for (const id of soft) { const k = rest.pop(); if (k === undefined) left++; else put(id, k); }
    return { placed: loose.length - left, left, way: [...way].filter((k) => area.has(k)) };
  }

  /** puts the same things of the area in other places and gives each its other looks */
  function randomize(tx, keys, seed) {
    const cat = tx.cat, r = rng(seed);
    for (const k of keys) {
      const [x, y, z] = unkey(k), t = tx.get(x, y, z);
      if (!t) continue;
      const items = t[2].map((it) => {
        if (typeof it !== 'number') return it;
        const g = cat.isGround(it) && cat.grounds[cat.groundOf.get(it)], d = cat.doodads[cat.doodadOf.get(it)], w = cat.wallOf.get(it);
        if (g) return pick(g.items, r);
        if (w && w.kind !== 'door') return pick(cat.walls[w.name][w.kind], r);
        return d ? pick(d.items, r) : it;
      });
      tx.set(x, y, z, [t[0], t[1], items]);
    }
  }
  /** swaps grounds, walls or any item ids inside the area; a wall takes the piece its place asks for */
  function replaceIn(tx, keys, from, to, r) {
    const cat = tx.cat;
    let n = 0;
    const touched = [];
    for (const k of keys) {
      const [x, y, z] = unkey(k), t = tx.get(x, y, z);
      if (!t) continue;
      let hit = false;
      const items = t[2].map((it) => {
        const id = idOf(it), w = cat.wallOf.get(id);
        let next = null;
        if (from.ground && cat.groundOf.get(id) === from.ground) next = pick(cat.grounds[to.ground].items, r);
        else if (from.wall && w && w.name === from.wall) next = pick(cat.walls[to.wall][w.kind], r);
        else if (from.id && id === from.id) next = to.id || 0;
        if (next === null) return it;
        hit = true; n++;
        return next && typeof it === 'object' ? Object.assign({}, it, { i: next }) : next;
      }).filter((i) => i !== 0);
      if (hit) { tx.set(x, y, z, [t[0], t[1], items]); touched.push(k); }
    }
    if (from.wall) alignWalls(tx, touched, r);
    if (from.ground) borderize(tx, touched);
    return n;
  }

  /** tiles a player reaches on this floor from `start`, corners included */
  function reach(get, cat, start) {
    const seen = new Set([start]), todo = [start];
    while (todo.length) {
      const [x, y, z] = unkey(todo.pop());
      for (const [a, b] of N8) { const k = key(x + a, y + b, z); if (!seen.has(k) && cat.walkable(get(x + a, y + b, z), true)) { seen.add(k); todo.push(k); } }
    }
    return seen;
  }

  // ---------------------------------------------------------------- scenarios from words
  function parseScenario(cat, text) {
    const words = plain(text).split(/[^a-z0-9#_]+/).filter(Boolean), out = { concepts: [], unknown: [], level: 0, words };
    const lv = plain(text).match(/(?:level|nivel|lvl|lv|nv)\s*(\d+)/);
    if (lv) out.level = Number(lv[1]);
    const skip = new Set([...(cat.raw.stopwords || []), 'com', 'e', 'de', 'do', 'da', 'and', 'with', 'of', 'em', 'no', 'na', 'level', 'nivel', 'lvl', 'lv', 'nv', 'mais', 'plus', 'sobre']);
    const said = ' ' + words.join(' ') + ' ';
    const named = cat.concepts.filter((c) => c.custom && said.includes(' ' + plain(c.key).split(/[^a-z0-9]+/).filter(Boolean).join(' ') + ' '));
    const used = new Set(named.flatMap((c) => plain(c.key).split(/[^a-z0-9]+/)));
    out.concepts.push(...named);
    for (const w of words) {
      if (skip.has(w) || used.has(w) || /^\d+$/.test(w)) continue;
      const one = w.replace(/s$/, '');
      const c = cat.concepts.find((q) => (q.words || []).some((v) => plain(v) === w || plain(v) === one));
      if (c) { if (!out.concepts.includes(c)) out.concepts.push(c); } else out.unknown.push(w);
    }
    return out;
  }
  function decorItems(cat, d) { return d.items || (cat.doodads[d.name] && cat.doodads[d.name].items) || null; }
  /** paints an area from concepts: the first area concept is the ground, the others patches, then roads, rivers, lakes and things */
  function scenario(tx, keys, spec, seed) {
    const cat = tx.cat, r = rng(seed), b = boxOf(keys), z = b[2], area = new Set(keys), w = b[3] - b[0] + 1, h = b[4] - b[1] + 1;
    const lands = spec.concepts.filter((c) => c.role === 'area'), base = lands[0] || cat.concepts.find((c) => c.key === 'grass') || cat.concepts[0];
    const own = new Map(keys.map((k) => [k, base]));
    lands.slice(1).forEach((c, n) => {
      const rows = keys.map((k) => { const [x, y] = unkey(k); return [noise(x, y, (c.scale || 9) * 1.2, seed + 17 * (n + 1)), k]; }).sort((p, q) => q[0] - p[0]);
      for (const [, k] of rows.slice(0, Math.round(rows.length * Math.min(0.5, c.share || 0.3)))) own.set(k, c);
    });
    for (let n = 0; n < 3; n++) for (const k of keys) { // round the patches
      const [x, y] = unkey(k), votes = new Map();
      for (const [a, q] of N8) { const o = own.get(key(x + a, y + q, z)); if (o) votes.set(o, (votes.get(o) || 0) + 1); }
      for (const [o, v] of votes) if (v >= 6 && o !== own.get(k)) own.set(k, o);
    }
    const way = new Set(), wet = new Set();
    const band = (c, down, salt, into) => {
      const len = down ? h : w, across = down ? w : h, mid = across * (0.35 + 0.3 * r()), half = Math.max(0, ((c.width || 2) - 1) / 2);
      const at = (i) => mid + (noise(i, salt, 14, seed + salt) - 0.5) * across * 0.7;
      for (let i = 0; i < len; i++) for (let q = Math.round(Math.min(at(i), at(i + 1)) - half); q <= Math.round(Math.max(at(i), at(i + 1)) + half); q++) {
        const k = down ? key(b[0] + q, b[1] + i, z) : key(b[0] + i, b[1] + q, z);
        if (area.has(k)) { own.set(k, c); into.add(k); }
      }
    };
    const roads = spec.concepts.filter((c) => c.role === 'path'), down = r() < 0.5;
    spec.concepts.filter((c) => c.role === 'river').forEach((c, n) => band(Object.assign({}, c, { width: Math.max(3, c.width || 3) }), down, 40 + n, wet));
    spec.concepts.filter((c) => c.role === 'water').forEach((c, n) => {
      const x0 = b[0] + w * (0.3 + 0.4 * r()), y0 = b[1] + h * (0.3 + 0.4 * r()), rad = Math.min(w, h) * 0.24;
      for (const k of keys) { const [x, y] = unkey(k); if (Math.hypot(x - x0, y - y0) < rad * (0.7 + 0.7 * noise(x, y, 5, seed + 60 + n))) { own.set(k, c); wet.add(k); } }
    });
    roads.forEach((c, n) => band(Object.assign({}, c, { width: Math.max(4, c.width || 4) }), !down, 80 + n, way)); // last: a road crosses the river as a bridge; four wide, as the grass edge covers a third of each side
    for (const k of keys) { const [x, y] = unkey(k); setGround(tx, x, y, z, own.get(k).grounds, r, true); }
    borderize(tx, keys);
    let things = 0;
    for (const k of keys) {
      const [x, y] = unkey(k), c = own.get(k);
      if (way.has(k) || wet.has(k) || N4.some(([a, q]) => way.has(key(x + a, y + q, z)))) continue;
      for (const d of c.decor || []) {
        const rows = decorItems(cat, d);
        if (!rows || r() > d.density * (0.4 + 1.2 * noise(x, y, 6, seed + 5))) continue;
        if (d.block && N8.some(([a, q]) => { const t = tx.get(x + a, y + q, z); return !t || !cat.walkable(t); })) continue;
        const id = asKept(tx, x, y, z, pick(rows, r), r); if (id && placeThing(tx, x, y, z, id)) { things++; break; }
      }
    }
    return { things, base: base.key };
  }
  /** what a selection is made of, as shares: never where each tile was */
  function captureConcept(world, cat, keys, name) {
    const grounds = new Map(), things = new Map();
    let n = 0;
    for (const k of keys) {
      const [x, y, z] = unkey(k), t = world.get(x, y, z);
      if (!t || !cat.groundName(t)) continue;
      n++;
      for (const it of t[2]) { const id = idOf(it); if (cat.isGround(it)) grounds.set(id, (grounds.get(id) || 0) + 1); else if (!cat.borderIds.has(id) && !cat.wallOf.has(id) && typeof it === 'number') things.set(id, (things.get(id) || 0) + 1); }
    }
    if (!n) return null;
    const top = [...grounds].sort((a, b) => b[1] - a[1]), main = cat.groundOf.get(top[0][0]);
    const same = top.filter(([id]) => (main ? cat.groundOf.get(id) === main : id === top[0][0]));
    return { key: name, words: [name], role: 'area', custom: true, grounds: same, scale: 9, share: 0.3, width: 2,
      decor: [...things].sort((a, b) => b[1] - a[1]).slice(0, 30).map(([id, c]) => ({ name: '#' + id, items: [[id, 1]], density: Math.min(0.4, c / n), block: !!cat.fact(id).b })) };
  }

  const api = { asKept, SLOTS, N4, N8, WALL_KINDS, key, unkey, idOf, plain, clone, rng, pick, noise, hash2, borderPieces, shorePieces, wallPiece, Catalog, World, Tx, borderize, brushPoints, line, keysOf,
    setGround, paintGround, dropGround, alignWalls, paintWall, placeDoor, placeThing, paintDoodad, paintCarpet, erase, setFlag, setHouse, drawEdge, flood, wand, rectKeys, boxOf, wfcFill, smoothEdges,
    erode, patches, copyKeys, rotateClip, mirrorClip, pasteClip, splitSpawns, shifted, turnKeys, moveKeys, moveSel, turnSel, contentsText, contentsOf, placeOf, organize, randomize, replaceIn, reach, parseScenario, scenario, captureConcept };
  root.ForgeCore = api;
  if (typeof module !== 'undefined') module.exports = api;
})(typeof window !== 'undefined' ? window : globalThis);
