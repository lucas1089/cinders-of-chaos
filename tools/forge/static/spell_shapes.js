/* Cinders Forge: the tiles and times of a spell's shape (O1079), the same as the server's attack_kit_core.lua (K.tiles) and
   spell_shapes_core.lua (S.timeline). tools/forge/spelldraw_test.py holds the two to each other. No page code here. */
(function (root) {
  'use strict';
  const STEP = [[0, -1], [1, 0], [0, 1], [-1, 0], [-1, 1], [1, 1], [-1, -1], [1, -1]], { abs, max, min } = Math;
  const disc = (cx, cy, r) => { const o = []; for (let y = -r; y <= r; y++) for (let x = -r; x <= r; x++) if (x * x + y * y <= r * r + r) o.push([cx + x, cy + y]); return o; };
  const ring = (cx, cy, r) => { if (!r) return [[cx, cy]]; const o = []; for (let y = -r; y <= r; y++) for (let x = -r; x <= r; x++) if (max(abs(x), abs(y)) === r) o.push([cx + x, cy + y]); return o; };
  function dirTo(a, b) {
    const dx = b[0] - a[0], dy = b[1] - a[1]; if (!dx && !dy) return 2;
    let sx = Math.sign(dx), sy = Math.sign(dy); if (abs(dx) >= 2 * abs(dy)) sy = 0; else if (abs(dy) >= 2 * abs(dx)) sx = 0;
    return STEP.findIndex((s) => s[0] === sx && s[1] === sy);
  }
  /** the offsets a drawn frame hits from its centre, null when it is not sound */
  function drawn(rows) {
    if (!Array.isArray(rows) || !rows.length || rows.length > 15) return null; let c = null; const o = [];
    for (let y = 0; y < rows.length; y++) { if (typeof rows[y] !== 'string' || !rows[y].length || rows[y].length !== rows[0].length || /[^#.oO]/.test(rows[y])) return null; for (let x = 0; x < rows[y].length; x++) if (/[oO]/.test(rows[y][x])) { if (c) return null; c = [x, y]; } }
    if (!c) return null;
    for (let y = 0; y < rows.length; y++) for (let x = 0; x < rows[y].length; x++) { if (max(abs(x - c[0]), abs(y - c[1])) > 7) return null; if (rows[y][x] === '#' || rows[y][x] === 'O') o.push([x - c[0], y - c[1]]); }
    return o;
  }
  /** rows of the smallest frame that holds these offsets and the centre */
  function rowsOf(cells) {
    const has = new Set(cells.map((c) => c.join())), xs = [0, ...cells.map((c) => c[0])], ys = [0, ...cells.map((c) => c[1])], out = [];
    for (let y = min(...ys); y <= max(...ys); y++) { let s = ''; for (let x = min(...xs); x <= max(...xs); x++) s += !x && !y ? (has.has('0,0') ? 'O' : 'o') : has.has(`${x},${y}`) ? '#' : '.'; out.push(s); }
    return out;
  }
  function turned(dx, dy, dir) { const s = STEP[dir] || STEP[2]; return s[1] < 0 ? [dx, dy] : s[1] > 0 ? [-dx, -dy] : s[0] > 0 ? [-dy, dx] : [dy, -dx]; }
  function kitTiles(s, at, dir) {
    if (s.shape === 'single' || s.shape === 'dot') return [[...at]];
    if (s.shape === 'circle' || s.shape === 'around') return disc(at[0], at[1], s.radius || 1).filter((t) => s.shape === 'circle' || t[0] !== at[0] || t[1] !== at[1]);
    const v = STEP[dir] || STEP[2], o = [];
    if (s.shape === 'line') { for (let d = 1; d <= (s.length || 1); d++) o.push([at[0] + v[0] * d, at[1] + v[1] * d]); return o; }
    const deep = s.depth || 2, half = s.halfWidth === undefined ? 1 : s.halfWidth;
    if (!v[0] || !v[1]) for (let d = 1; d <= deep; d++) { const w = min(half, d - 1); for (let a = -w; a <= w; a++) o.push(v[0] ? [at[0] + v[0] * d, at[1] + a] : [at[0] + a, at[1] + v[1] * d]); }
    else for (let a = 0; a <= deep; a++) for (let b = 0; b <= deep; b++) if (a + b >= 1 && a + b <= deep + 1) o.push([at[0] + v[0] * a, at[1] + v[1] * b]);
    return o;
  }
  /** every step of a cast: {atMs, tiles, mult, warn}. origin and target are [x, y]; rng(n) gives 1..n */
  function timeline(s, origin, target, dir, rng) {
    const self = s.at === 'self' || !target, c = self ? origin : target, one = (tiles, atMs = 0, mult = 1) => ({ atMs, tiles, mult });
    switch (s.shape) {
      case 'single': case 'circle': return [one(kitTiles(s, target, dir))];
      case 'dot': return Array.from({ length: s.ticks }, (_v, i) => one(kitTiles(s, target, dir), i * s.tickMs));
      case 'around': case 'line': case 'wave': return [one(kitTiles(s, origin, dir))];
      case 'zone': return Array.from({ length: s.pulses }, (_v, i) => one(disc(c[0], c[1], s.radius), i * s.pulseMs));
      case 'delayed': { const t = disc(c[0], c[1], s.radius); return [{ ...one(t, 0, 0), warn: true }, one(t, s.delayMs)]; }
      case 'cross': { const o = [[...c]]; for (const d of s.diagonal ? [4, 5, 6, 7] : [0, 1, 2, 3]) for (let i = 1; i <= s.arm; i++) o.push([c[0] + STEP[d][0] * i, c[1] + STEP[d][1] * i]); return [one(o)]; }
      case 'rain': { const all = disc(c[0], c[1], s.radius), out = []; let pool = []; for (let i = 0; i < s.drops; i++) { if (!pool.length) pool = all.slice(); const k = min(max(Math.floor(rng(pool.length)), 1), pool.length); out.push(one([pool[k - 1]], i * s.dropMs)); pool.splice(k - 1, 1); } return out; }
      case 'dash': { const v = STEP[dir] || STEP[2], p = Array.from({ length: s.length }, (_v, i) => [origin[0] + v[0] * (i + 1), origin[1] + v[1] * (i + 1)]), land = p[p.length - 1];
        if (s.width >= 1 && dir <= 3) { const q = dir === 0 || dir === 2 ? STEP[1] : STEP[0]; for (const t of p.slice()) p.push([t[0] + q[0], t[1] + q[1]], [t[0] - q[0], t[1] - q[1]]); } return [{ ...one(p), land }]; }
      case 'bend': { const o = []; let [x, y] = origin, d = dirTo(origin, target), there = false; for (let i = 0; i < s.length; i++) { if (x === target[0] && y === target[1]) there = true; if (!there) d = dirTo([x, y], target); x += STEP[d][0]; y += STEP[d][1]; o.push([x, y]); } return [one(o)]; }
      case 'phased': return s.phases.map((p) => one(p.ring ? ring(c[0], c[1], p.ring) : disc(c[0], c[1], p.radius || 0), p.atMs, p.mult || 1));
      case 'drawn': return s.frames.map((f) => ({ ...one((drawn(f.rows) || []).map(([x, y]) => { const t = s.turn ? turned(x, y, dir) : [x, y]; return [c[0] + t[0], c[1] + t[1]]; }), f.atMs, f.warn ? 0 : f.mult || 1), ...(f.warn ? { warn: true } : {}) })).filter((q) => q.tiles.length);
      default: return []; // the chain is decided by who stands near
    }
  }
  const api = { STEP, disc, ring, dirTo, drawn, rowsOf, turned, timeline };
  if (typeof module !== 'undefined' && module.exports) module.exports = api; else root.ForgeSpellShapes = api;
})(typeof window !== 'undefined' ? window : globalThis);
