/* Cinders Forge map editor, the generators: each one draws a plan (cells of a few kinds on 1-3 floors), `join` makes every open cell
   reachable, and `paintPlan` lays the plan on the map with a theme. Needs editor_core.js. Runs in the browser and in node. */
(function (root) {
  'use strict';
  const C = typeof module !== 'undefined' ? require('./editor_core.js') : root.ForgeCore;
  const { rng, noise, key, pick, N4, N8 } = C;

  const VOID = 0, FLOOR = 1, ROCK = 2, WALL = 3, DOOR = 4, PATH = 5, WATER = 6, ALT = 7, GARDEN = 8;
  const OPEN = new Set([FLOOR, DOOR, PATH, ALT, GARDEN]);

  class Plan {
    constructor(w, h, floors, fill) {
      this.w = w; this.h = h; this.floors = Array.from({ length: floors || 1 }, () => new Uint8Array(w * h).fill(fill || VOID));
      this.things = []; this.spawns = []; this.houses = []; this.links = []; this.zones = []; this.rooms = []; this.towns = []; this.keep = new Set(); this.notes = []; this.falls = []; this.uppers = []; this.ground = 0;
    }
    in(x, y) { return x >= 0 && y >= 0 && x < this.w && y < this.h; }
    get(x, y, f) { return this.in(x, y) ? this.floors[f || 0][y * this.w + x] : VOID; }
    set(x, y, v, f) { if (this.in(x, y)) this.floors[f || 0][y * this.w + x] = v; }
    rect(x0, y0, x1, y1, v, f) { for (let y = y0; y <= y1; y++) for (let x = x0; x <= x1; x++) this.set(x, y, v, f); }
    frame(x0, y0, x1, y1, v, f) { for (let x = x0; x <= x1; x++) { this.set(x, y0, v, f); this.set(x, y1, v, f); } for (let y = y0; y <= y1; y++) { this.set(x0, y, v, f); this.set(x1, y, v, f); } }
    room(x0, y0, x1, y1, f) { this.rect(x0, y0, x1, y1, FLOOR, f); this.frame(x0, y0, x1, y1, WALL, f); }
    open(x, y, f) { return OPEN.has(this.get(x, y, f)); }
    add(x, y, what, f) { this.things.push({ x, y, f: f || 0, what }); this.keep.add(this.k(x, y, f)); }
    k(x, y, f) { return (f || 0) * this.w * this.h + y * this.w + x; }
    disc(cx, cy, r, v, f, only) { for (let y = Math.floor(cy - r); y <= cy + r; y++) for (let x = Math.floor(cx - r); x <= cx + r; x++) if ((x - cx) ** 2 + (y - cy) ** 2 <= r * r && (!only || only(x, y))) this.set(x, y, v, f); }
    carve(x0, y0, x1, y1, wide, v, f, r) {
      let x = x0, y = y0;
      const m = this.edge ? -1 : 0; // open land may be dug up to its last row
      const put = () => { for (let b = 0; b < wide; b++) for (let a = 0; a < wide; a++) { const c = this.get(x + a, y + b, f); if (x + a > m && y + b > m && x + a < this.w - 1 - m && y + b < this.h - 1 - m && !OPEN.has(c)) this.set(x + a, y + b, c === WALL ? (wide === 1 ? DOOR : v) : v, f); } };
      put();
      const xFirst = !r || r() < 0.5;
      const goX = () => { while (x !== x1) { x += Math.sign(x1 - x); put(); } }, goY = () => { while (y !== y1) { y += Math.sign(y1 - y); put(); } };
      if (xFirst) { goX(); goY(); } else { goY(); goX(); }
    }
  }

  /** the separate open areas of a floor, biggest first; steps go to the 4 sides */
  function regions(p, f) {
    const seen = new Uint8Array(p.w * p.h), out = [];
    for (let i = 0; i < seen.length; i++) {
      if (seen[i] || !OPEN.has(p.floors[f][i])) continue;
      const list = [i]; seen[i] = 1;
      for (let n = 0; n < list.length; n++) {
        const x = list[n] % p.w, y = (list[n] - x) / p.w;
        for (const [a, b] of N4) { const j = (y + b) * p.w + x + a; if (p.open(x + a, y + b, f) && !seen[j]) { seen[j] = 1; list.push(j); } }
      }
      out.push(list);
    }
    return out.sort((a, b) => b.length - a.length);
  }
  /** joins the open areas of each floor with the shortest carved way; areas under `small` cells are closed instead */
  function join(p, r, small, wide) {
    if (p.w * p.h > 12000) return joinBig(p, r, small, wide);
    for (let f = 0; f < p.floors.length; f++) {
      if (p.only && !p.only.includes(f)) continue;
      const keep = new Set(p.links.flatMap((l) => (l.f === f ? [l.y * p.w + l.x] : l.f + l.d === f ? [l.y * p.w + l.x, (l.y + l.out) * p.w + l.x] : [])));
      let stuck = ''; // a carved way stops short of the border, so a sliver on it stays apart: it closes
      for (let guard = 0; guard < 200; guard++) {
        const rs = regions(p, f), same = rs.length > 1 && stuck === rs[1].length + ':' + rs[1][0];
        const tiny = rs.slice(1).filter((q, n) => (q.length < (small || 0) || (same && !n)) && !q.some((i) => keep.has(i)));
        for (const q of tiny) for (const i of q) p.floors[f][i] = p.floors[f][i] === DOOR ? WALL : p.solid || ROCK;
        const rest = rs.filter((q) => !tiny.includes(q));
        if (rest.length < 2) break;
        stuck = rest[1].length + ':' + rest[1][0];
        const main = rest[0], other = rest[1], step = Math.max(1, Math.floor(main.length / 500)), step2 = Math.max(1, Math.floor(other.length / 120));
        let best = null;
        for (let i = 0; i < other.length; i += step2) for (let j = 0; j < main.length; j += step) {
          const ax = other[i] % p.w, ay = (other[i] - ax) / p.w, bx = main[j] % p.w, by = (main[j] - bx) / p.w, d = Math.abs(ax - bx) + Math.abs(ay - by);
          if (!best || d < best[0]) best = [d, ax, ay, bx, by];
        }
        p.carve(best[1], best[2], best[3], best[4], wide || 1, p.cut || PATH, f, r);
      }
    }
    return p;
  }
  /** the same for big plans: all areas grow at once over the closed cells, and the shortest meetings between them are carved */
  function joinBig(p, r, small, wide) {
    const { w, h } = p, e = p.edge ? 0 : 1;
    for (let f = 0; f < p.floors.length; f++) {
      if (p.only && !p.only.includes(f)) continue;
      const keep = new Set(p.links.flatMap((l) => (l.f === f ? [l.y * w + l.x] : l.f + l.d === f ? [l.y * w + l.x, (l.y + l.out) * w + l.x] : [])));
      for (let guard = 0; guard < 12; guard++) {
        const rs = regions(p, f), rest = [];
        rs.forEach((q, i) => { if (i && q.length < (small || 0) && !q.some((c) => keep.has(c))) for (const c of q) p.floors[f][c] = p.floors[f][c] === DOOR ? WALL : p.solid || ROCK; else rest.push(q); });
        if (rest.length < 2) break;
        const own = new Int32Array(w * h).fill(-1), from = new Int32Array(w * h), dist = new Int32Array(w * h), list = [];
        rest.forEach((q, i) => { for (const c of q) { own[c] = i; from[c] = c; list.push(c); } });
        const met = [];
        for (let n = 0; n < list.length; n++) {
          const c = list[n], x = c % w, y = (c - x) / w;
          for (const [a, b] of N4) { if (x + a < e || y + b < e || x + a >= w - e || y + b >= h - e) continue; const d = c + b * w + a; if (own[d] < 0) { own[d] = own[c]; from[d] = from[c]; dist[d] = dist[c] + 1; list.push(d); } else if (own[d] !== own[c]) met.push([dist[c] + dist[d], from[c], from[d], own[c], own[d]]); }
        }
        met.sort((a, b) => a[0] - b[0] || a[1] - b[1] || a[2] - b[2]);
        const up = rest.map((_, i) => i), top = (i) => { while (up[i] !== i) i = up[i] = up[up[i]]; return i; };
        for (const [, a, b, i, j] of met) { const u = top(i), v = top(j); if (u === v) continue; up[u] = v; p.carve(a % w, Math.floor(a / w), b % w, Math.floor(b / w), wide || 1, p.cut || PATH, f, r); }
      }
    }
    return p;
  }
  /** a hole at (x, y) of floor f and the ladder under it: the way back comes out on the tile south of the hole */
  function hole(p, x, y, f) {
    p.set(x, y, FLOOR, f); p.set(x, y + 1, FLOOR, f); p.set(x, y, FLOOR, f + 1); p.set(x, y + 1, FLOOR, f + 1);
    p.links.push({ x, y, f, d: 1, out: 1 }); p.add(x, y, 'hole', f); p.add(x, y, 'ladder', f + 1); p.keep.add(p.k(x, y + 1, f));
  }
  /** a stair on floor f that goes up north to floor f - 1 */
  function stairs(p, x, y, f) {
    p.set(x, y, FLOOR, f); p.set(x, y + 1, FLOOR, f); p.set(x, y, FLOOR, f - 1); p.set(x, y - 1, FLOOR, f - 1);
    p.links.push({ x, y, f, d: -1, out: -1 }); p.add(x, y, 'stairs_up_n', f); p.add(x, y, 'stairs_top', f - 1); p.keep.add(p.k(x, y + 1, f)); p.keep.add(p.k(x, y - 1, f - 1));
  }

  // ---------------------------------------------------------------- caves and dungeons
  function smooth(p, f, rounds, need) {
    for (let n = 0; n < rounds; n++) {
      const next = p.floors[f].slice();
      for (let y = 1; y < p.h - 1; y++) for (let x = 1; x < p.w - 1; x++) {
        let c = 0;
        for (const [a, b] of N8) if (p.open(x + a, y + b, f)) c++;
        next[y * p.w + x] = c >= (p.open(x, y, f) ? need - 1 : need) ? FLOOR : ROCK;
      }
      p.floors[f] = next;
    }
  }
  function cave(w, h, r, o) {
    const p = new Plan(w, h, 1, ROCK), open = o.open || 0.55, seed = r.int(1, 1e6), tunnels = o.width || 2;
    for (let y = 1; y < h - 1; y++) for (let x = 1; x < w - 1; x++) if (noise(x, y, o.scale || 7, seed) + (r() - 0.5) * (o.jagged || 0.18) < open * 0.92) p.set(x, y, FLOOR);
    smooth(p, 0, 3, 5);
    p.cut = FLOOR;
    return join(p, r, 14, tunnels);
  }
  function bsp(w, h, r, o) {
    const p = new Plan(w, h, 1, ROCK), leaf = o.room || 11, rooms = [];
    (function cut(x0, y0, x1, y1, deep) {
      const ww = x1 - x0 + 1, hh = y1 - y0 + 1, wide = ww > hh * 1.2 || (hh <= ww * 1.2 && r() < 0.5);
      if (deep > Math.max(7, Math.ceil(Math.log2((w * h) / 60))) || (wide ? ww : hh) < leaf * 2) {
        const a = x0 + r.int(0, Math.max(0, Math.min(3, ww - 7))), b = y0 + r.int(0, Math.max(0, Math.min(3, hh - 7)));
        const c = x1 - r.int(0, Math.max(0, Math.min(3, x1 - a - 6))), d = y1 - r.int(0, Math.max(0, Math.min(3, y1 - b - 6)));
        p.room(a, b, c, d); rooms.push([a, b, c, d]);
        return;
      }
      const at = wide ? r.int(x0 + leaf - 1, x1 - leaf + 1) : r.int(y0 + leaf - 1, y1 - leaf + 1);
      if (wide) { cut(x0, y0, at, y1, deep + 1); cut(at + 1, y0, x1, y1, deep + 1); } else { cut(x0, y0, x1, at, deep + 1); cut(x0, at + 1, x1, y1, deep + 1); }
    })(1, 1, w - 2, h - 2, 0);
    const mid = (q) => [(q[0] + q[2]) >> 1, (q[1] + q[3]) >> 1];
    for (let i = 1; i < rooms.length; i++) p.carve(...mid(rooms[i - 1]), ...mid(rooms[i]), 1, PATH, 0, r);
    for (let i = 0; i < Math.floor(rooms.length / 3); i++) p.carve(...mid(r.pick(rooms)), ...mid(r.pick(rooms)), 1, PATH, 0, r); // loops
    p.rooms = rooms;
    return doors(join(p, r, 6), r);
  }
  /** a doorway cut into a wall stays a door only between two walls; the walls of a corridor get none */
  function doors(p) {
    for (let f = 0; f < p.floors.length; f++) for (let y = 0; y < p.h; y++) for (let x = 0; x < p.w; x++) {
      if (p.get(x, y, f) !== DOOR) continue;
      const v = (a, b) => p.get(x + a, y + b, f) === WALL;
      if (!((v(-1, 0) && v(1, 0) && p.open(x, y - 1, f) && p.open(x, y + 1, f)) || (v(0, -1) && v(0, 1) && p.open(x - 1, y, f) && p.open(x + 1, y, f)))) p.set(x, y, PATH, f);
    }
    return p;
  }
  function maze(w, h, r, o) {
    const lane = o.width || 2, step = lane + 1, cw = Math.floor((w - 1) / step), ch = Math.floor((h - 1) / step), p = new Plan(w, h, 1, VOID);
    p.rect(0, 0, cw * step, ch * step, WALL);
    const cell = (cx, cy) => p.rect(cx * step + 1, cy * step + 1, cx * step + lane, cy * step + lane, FLOOR);
    const link = (cx, cy, a, b) => { if (a) { const x = Math.max(cx, cx + a) * step; p.rect(x, cy * step + 1, x, cy * step + lane, FLOOR); } else { const y = Math.max(cy, cy + b) * step; p.rect(cx * step + 1, y, cx * step + lane, y, FLOOR); } };
    const seen = new Set([0]), todo = [[0, 0]];
    cell(0, 0);
    while (todo.length) {
      const [cx, cy] = todo[todo.length - 1], go = r.shuffle(N4.slice(0, 4)).find(([a, b]) => cx + a >= 0 && cy + b >= 0 && cx + a < cw && cy + b < ch && !seen.has((cy + b) * cw + cx + a));
      if (!go) { todo.pop(); continue; }
      const nx = cx + go[0], ny = cy + go[1];
      seen.add(ny * cw + nx); cell(nx, ny); link(cx, cy, go[0], go[1]); todo.push([nx, ny]);
    }
    for (let i = 0; i < Math.floor(cw * ch * 0.08); i++) { const a = r() < 0.5 ? 1 : 0, cx = r.int(0, cw - 1 - a), cy = r.int(0, ch - 2 + a); if (cy >= 0 && cx + a < cw && cy + 1 - a < ch) link(cx, cy, a, a ? 0 : 1); }
    // the treasure room in the middle
    const tx = Math.max(1, (cw >> 1) - 1) * step, ty = Math.max(1, (ch >> 1) - 1) * step, tw = Math.min(3, cw - 2) * step, th = Math.min(3, ch - 2) * step;
    if (tw >= 6 && th >= 6) {
      p.rect(tx + 1, ty + 1, tx + tw - 1, ty + th - 1, ALT); p.frame(tx, ty, tx + tw, ty + th, WALL); p.set(tx + 1 + r.int(0, lane - 1), ty + th, DOOR);
      p.add(tx + (tw >> 1), ty + (th >> 1), 'chest'); p.rooms.push([tx, ty, tx + tw, ty + th]);
    }
    return doors(join(p, r, 0));
  }
  function ruins(w, h, r, o) {
    const p = bsp(w, h, r, Object.assign({ room: 12 }, o)), seed = r.int(1, 1e6);
    for (let y = 1; y < h - 1; y++) for (let x = 1; x < w - 1; x++) { const c = p.get(x, y), n = noise(x, y, 5, seed); if (c === WALL && n > 0.6) p.set(x, y, FLOOR); else if (c === ROCK && n > 0.55) p.set(x, y, GARDEN); }
    return join(p, r, 10);
  }
  function facets(w, h, r, o) {
    const p = new Plan(w, h, 1, WALL), n = Math.max(4, Math.round((w * h) / ((o.room || 11) ** 2))), seeds = Array.from({ length: n }, () => [r.int(2, w - 3), r.int(2, h - 3)]);
    const own = (x, y) => { let b = 0, d = 1e9; seeds.forEach(([a, c], i) => { const q = (x - a) ** 2 + (y - c) ** 2; if (q < d) { d = q; b = i; } }); return b; };
    const map = new Int16Array(w * h);
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) map[y * w + x] = own(x, y);
    for (let y = 1; y < h - 1; y++) for (let x = 1; x < w - 1; x++) { const me = map[y * w + x]; if (map[y * w + x + 1] === me && map[(y + 1) * w + x] === me && map[(y + 1) * w + x + 1] === me) p.set(x, y, me % 5 === 0 ? ALT : FLOOR); }
    return doors(join(p, r, 6));
  }
  function drunk(w, h, r, o) {
    const p = new Plan(w, h, 1, ROCK), want = w * h * (o.open || 0.42);
    let x = w >> 1, y = h >> 1, n = 0, dir = [1, 0];
    for (let i = 0; n < want && i < w * h * 40; i++) {
      for (let b = 0; b < 2; b++) for (let a = 0; a < 2; a++) if (x + a < w - 1 && y + b < h - 1 && !p.open(x + a, y + b)) { p.set(x + a, y + b, FLOOR); n++; }
      if (r() < 0.3) dir = r.pick(N4);
      const nx = x + dir[0], ny = y + dir[1];
      if (nx > 0 && ny > 0 && nx < w - 2 && ny < h - 2) { x = nx; y = ny; } else dir = r.pick(N4);
    }
    return join(p, r, 0);
  }
  function hybrid(w, h, r, o) {
    const p = cave(w, h, r, o), rooms = [];
    for (let i = 0; i < Math.max(2, Math.round((w * h) / 700)); i++) {
      const rw = r.int(7, 11), rh = r.int(7, 10), x = r.int(1, Math.max(1, w - rw - 2)), y = r.int(1, Math.max(1, h - rh - 2));
      if (rooms.some((q) => x <= q[2] + 2 && x + rw >= q[0] - 2 && y <= q[3] + 2 && y + rh >= q[1] - 2) || x + rw > w - 2 || y + rh > h - 2) continue;
      p.room(x, y, x + rw, y + rh); rooms.push([x, y, x + rw, y + rh]);
      const side = r.int(0, 1) ? [x + r.int(2, rw - 2), y + rh] : [x + rw, y + r.int(2, rh - 2)];
      p.set(side[0], side[1], DOOR);
    }
    p.rooms = rooms;
    return doors(join(p, r, 10));
  }

  /** the rim of a rock blocks the tiles beside it: pockets of ground that rim cuts off become rock too */
  function settle(p, f) {
    for (let guard = 0; guard < 40; guard++) {
      const free = new Plan(p.w, p.h, 1, VOID);
      for (let y = 0; y < p.h; y++) for (let x = 0; x < p.w; x++) if (p.open(x, y, f) && !N8.some(([a, b]) => p.get(x + a, y + b, f) === ROCK)) free.set(x, y, FLOOR);
      const lost = regions(free, 0).slice(1);
      if (!lost.length) return;
      for (const q of lost) for (const i of q) { const x = i % p.w, y = (i - x) / p.w; if (x > 1 && y > 1 && x < p.w - 2 && y < p.h - 2) for (const [a, b] of [[0, 0], ...N8]) if (x + a > 2 && y + b > 2 && x + a < p.w - 3 && y + b < p.h - 3) p.set(x + a, y + b, ROCK, f); }
    }
  }

  // ---------------------------------------------------------------- land shapes
  function island(w, h, r, o) {
    const p = new Plan(w, h, 1, WATER), seed = r.int(1, 1e6), n = o.count || 1;
    const seeds = n > 1 ? Array.from({ length: n }, () => [r.int(w * 0.2, w * 0.8), r.int(h * 0.2, h * 0.8), 0.28]) : [[w / 2, h / 2, 0.5]];
    for (let y = 2; y < h - 2; y++) for (let x = 2; x < w - 2; x++) if (seeds.some(([a, b, s]) => Math.hypot((x - a) / (w * s), (y - b) / (h * s)) + (noise(x, y, 8, seed) - 0.5) * 0.9 < 0.8)) p.set(x, y, FLOOR);
    p.solid = WATER;
    return join(p, r, 12, 2);
  }
  function river(w, h, r, o) {
    const p = new Plan(w, h, 1, VOID), down = o.down === undefined ? h >= w : o.down, len = down ? h : w, across = down ? w : h, seed = r.int(1, 1e6), half = (o.width || 4) / 2;
    const at = (i) => across / 2 + (noise(i, 0, 16, seed) - 0.5) * across * 0.8;
    for (let i = 0; i < len; i++) { const wob = half + (noise(i, 9, 6, seed) - 0.5) * 2, a = Math.min(at(i), at(i + 1)) - wob, b = Math.max(at(i), at(i + 1)) + wob; for (let q = Math.round(a); q <= Math.round(b); q++) if (down) p.set(q, i, WATER); else p.set(i, q, WATER); }
    for (let n = 1; n <= (o.bridges === undefined ? 1 : o.bridges); n++) { const i = Math.round((len * n) / ((o.bridges || 1) + 1)); for (let e = 0; e < 2; e++) for (let q = 0; q < across; q++) if ((down ? p.get(q, i + e) : p.get(i + e, q)) === WATER) { if (down) p.set(q, i + e, PATH); else p.set(i + e, q, PATH); } }
    return p;
  }
  /** a mountain: rock below with a walkable top one floor up, reached by stairs; floor 0 is the top, floor 1 the foot */
  function plateau(w, h, r, o) {
    const p = new Plan(w, h, 2, VOID), seed = r.int(1, 1e6), body = (x, y) => Math.hypot((x - w / 2) / (w * 0.42), (y - h / 2) / (h * 0.42)) + (noise(x, y, 9, seed) - 0.5) * 0.6 < 1;
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) p.set(x, y, x > 2 && y > 2 && x < w - 3 && y < h - 3 && body(x, y) ? ROCK : FLOOR, 1);
    p.noRing = true;
    settle(p, 1);
    const inner = (x, y) => p.get(x, y, 1) === ROCK && N8.every(([a, b]) => p.get(x + a, y + b, 1) === ROCK);
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) if (inner(x, y)) p.set(x, y, FLOOR, 0);
    const cols = [];
    for (let x = 4; x < w - 4; x++) for (let y = h - 4; y > 4; y--) if (p.get(x, y, 1) === ROCK) { if (p.open(x, y + 1, 1) && p.get(x, y - 1, 0) === FLOOR && p.get(x, y - 2, 0) === FLOOR) cols.push([x, y]); break; }
    for (const [x, y] of r.shuffle(cols).slice(0, o.stairs || 2)) stairs(p, x, y, 1);
    p.cut = PATH;
    return join(p, r, 12, 2);
  }
  /** a hunt: caverns on a loop joined by tunnels 3 wide, packs of monsters away from the way in, a boss hall, more floors by holes */
  function hunt(w, h, r, o) {
    const floors = Math.max(1, Math.min(3, o.floors || 1)), p = new Plan(w, h, floors, ROCK), seed = r.int(1, 1e6);
    p.cut = FLOOR;
    for (let f = 0; f < floors; f++) {
      const n = Math.max(3, Math.min(9, Math.round((w * h) / 420))), rooms = [];
      for (let i = 0; i < n; i++) { const a = (i / n) * Math.PI * 2 + f, q = 0.27 + 0.1 * r(); rooms.push([Math.round(w / 2 + Math.cos(a) * w * q), Math.round(h / 2 + Math.sin(a) * h * q), Math.min(w, h) * (0.1 + 0.05 * r()) + 2]); }
      if (n > 5) rooms.push([w >> 1, h >> 1, Math.min(w, h) * 0.13 + 2]);
      for (const [x, y, q] of rooms) for (let b = Math.floor(y - q); b <= y + q; b++) for (let a = Math.floor(x - q); a <= x + q; a++) if (a > 1 && b > 1 && a < w - 2 && b < h - 2 && Math.hypot(a - x, b - y) < q * (0.75 + 0.5 * noise(a, b, 4, seed + f))) p.set(a, b, FLOOR, f);
      for (let i = 0; i < rooms.length; i++) p.carve(rooms[i][0], rooms[i][1], rooms[(i + 1) % rooms.length][0], rooms[(i + 1) % rooms.length][1], 3, FLOOR, f, r);
      p.rooms.push(...rooms.map(([x, y, q]) => [Math.round(x - q), Math.round(y - q), Math.round(x + q), Math.round(y + q), f]));
      if (o.lava) for (let y = 3; y < h - 3; y++) for (let x = 3; x < w - 3; x++) if (p.get(x, y, f) === ROCK && noise(x, y, 6, seed + 50 + f) > 0.64) p.set(x, y, WATER, f);
      if (f) { const [x, y] = rooms[1]; hole(p, x, y, f - 1); }
    }
    join(p, r, 9, 3);
    const first = p.rooms[0];
    p.entry = [(first[0] + first[2]) >> 1, (first[1] + first[3]) >> 1, 0];
    p.packs = { density: o.dense ? 5 : 3.2, away: p.entry, boss: o.boss };
    return p;
  }

  // ---------------------------------------------------------------- structures
  const mirror = (p, fn) => { fn((x) => x); fn((x) => p.w - 1 - x); };
  function castle(w, h, r) {
    const p = new Plan(w, h, 1, VOID), t = Math.max(4, Math.min(7, Math.floor(Math.min(w, h) / 6)));
    p.rect(2, 2, w - 3, h - 3, GARDEN); p.frame(2, 2, w - 3, h - 3, WALL);
    const mid = w >> 1;
    for (const [x, y] of [[0, 0], [w - 1 - t, 0], [0, h - 1 - t], [w - 1 - t, h - 1 - t]]) { p.room(x, y, x + t, y + t); p.set(x + (x ? 0 : t), y + (y ? 1 : t - 1), DOOR); p.add(x + (t >> 1), y + (t >> 1), 'light'); }
    const kx = Math.floor(w * 0.28), ky = t + 2, kb = Math.floor(h * 0.62);
    p.room(kx, ky, w - 1 - kx, kb); p.set(mid, kb, DOOR); p.set(mid, h - 3, DOOR); p.set(mid - 1, h - 3, DOOR);
    p.rect(mid, kb + 1, mid, h - 4, PATH); p.rect(mid - 1, ky + 2, mid + 1, kb - 1, ALT);
    p.add(mid, ky + 1, 'throne');
    mirror(p, (m) => { for (let y = ky + 3; y < kb - 1; y += 3) p.add(m(mid - 3), y, 'pillar'); p.add(m(kx + 1), ky + 1, 'light'); });
    return doors(join(p, r, 0));
  }
  function citadel(w, h, r) {
    const p = new Plan(w, h, 1, VOID), cx = (w - 1) / 2, cy = (h - 1) / 2, big = Math.min(w, h) / 2 - 1;
    const ring = (q, v, v2) => { for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) { const d = Math.max(Math.abs(x - cx), Math.abs(y - cy), (Math.abs(x - cx) + Math.abs(y - cy)) * 0.72); if (d <= q) p.set(x, y, d > q - 1 ? v2 : v); } };
    ring(big, GARDEN, WALL); ring(big * 0.66, FLOOR, WALL); ring(big * 0.33, ALT, WALL);
    const mx = Math.round(cx);
    for (const y of [Math.round(cy + big), Math.round(cy + big * 0.66), Math.round(cy + big * 0.33)]) for (let q = y - 2; q <= y + 1; q++) if (p.get(mx, q) === WALL) p.set(mx, q, DOOR);
    p.add(mx, Math.round(cy), 'statue');
    mirror(p, (m) => { p.add(m(mx - Math.round(big * 0.45)), Math.round(cy), 'light'); });
    return doors(join(p, r, 4));
  }
  function cathedral(w, h, r) {
    const p = new Plan(w, h, 1, VOID), mid = w >> 1, nave = Math.max(3, Math.floor(w / 5)), ty = Math.floor(h * 0.3);
    p.rect(mid - nave, 1, mid + nave, h - 1, FLOOR); p.rect(1, ty - 2, w - 2, ty + 3, FLOOR);
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) if (p.get(x, y) === FLOOR && N8.some(([a, b]) => p.get(x + a, y + b) === VOID)) p.set(x, y, WALL);
    p.set(mid, h - 1, DOOR); p.rect(mid, 5, mid, h - 2, ALT); p.add(mid, 3, 'altar');
    mirror(p, (m) => { for (let y = ty + 6; y < h - 3; y += 3) p.add(m(mid - nave + 2), y, 'pillar'); p.add(m(mid - 2), 3, 'light'); p.add(m(2), ty, 'statue'); });
    return doors(join(p, r, 0));
  }
  function cloister(w, h, r) {
    const p = new Plan(w, h, 1, VOID), mid = w >> 1, d = Math.max(5, Math.floor(Math.min(w, h) * 0.24));
    p.room(0, 0, w - 1, h - 1); p.rect(d, d, w - 1 - d, h - 1 - d, GARDEN);
    for (let x = d; x <= w - 1 - d; x += 2) { p.add(x, d, 'pillar'); p.add(x, h - 1 - d, 'pillar'); }
    for (let y = d + 2; y < h - 1 - d; y += 2) { p.add(d, y, 'pillar'); p.add(w - 1 - d, y, 'pillar'); }
    p.set(mid, h - 1, DOOR); p.disc(mid, h >> 1, 1.5, WATER); p.keepOpen = true;
    return doors(join(p, r, 0));
  }
  function amphitheatre(w, h, r) {
    const p = new Plan(w, h, 1, VOID), cx = (w - 1) / 2, cy = (h - 1) / 2;
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) { const d = Math.hypot((x - cx) / (w / 2), (y - cy) / (h / 2)); if (d <= 1) p.set(x, y, d > 0.9 ? WALL : d > 0.55 ? (Math.floor(d * 22) % 2 ? ALT : FLOOR) : GARDEN); }
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) if (p.open(x, y) && N4.some(([a, b]) => p.get(x + a, y + b) === VOID)) p.set(x, y, WALL);
    const mx = Math.round(cx);
    for (let y = h - 1; y > cy; y--) if (p.get(mx, y) === WALL) p.set(mx, y, DOOR);
    mirror(p, (m) => { p.add(m(Math.round(cx - w * 0.2)), Math.round(cy), 'light'); });
    return doors(join(p, r, 4));
  }
  function observatory(w, h, r) {
    const p = new Plan(w, h, 2, VOID), cx = w >> 1, cy = h >> 1, q = Math.min(w, h) / 2 - 1;
    for (const f of [0, 1]) { const s = f ? q : q * 0.8; p.disc(cx, cy, s, FLOOR, f); for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) if (p.get(x, y, f) === FLOOR && N8.some(([a, b]) => p.get(x + a, y + b, f) === VOID)) p.set(x, y, WALL, f); }
    for (let y = h - 1; y > cy; y--) if (p.get(cx, y, 1) === WALL) { p.set(cx, y, DOOR, 1); break; }
    stairs(p, cx, cy - 1, 1); p.disc(cx, cy + 2, 1.5, ALT, 0); p.add(cx, cy + 2, 'statue', 0);
    mirror(p, (m) => { p.add(m(cx - 3), cy + 1, 'light', 1); });
    return doors(join(p, r, 0));
  }
  function sanctuary(w, h, r) {
    const p = new Plan(w, h, 1, VOID), cx = (w - 1) / 2, cy = (h - 1) / 2;
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) { const a = Math.atan2(y - cy, x - cx), d = Math.hypot((x - cx) / (w / 2), (y - cy) / (h / 2)); if (d < 0.68 + 0.2 * Math.cos(a * 6)) p.set(x, y, d < 0.3 ? WATER : FLOOR); }
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) if (p.get(x, y) === FLOOR && N8.some(([a, b]) => p.get(x + a, y + b) === VOID)) p.set(x, y, WALL);
    const mx = Math.round(cx), my = Math.round(cy);
    for (let y = h - 1; y > cy; y--) if (p.get(mx, y) === WALL) { p.set(mx, y, DOOR); break; }
    p.rect(mx, my, mx, h - 1, PATH, 0); for (let y = 0; y < h; y++) if (y > my && p.get(mx, y) === PATH && p.get(mx - 1, y) === VOID) p.set(mx, y, VOID);
    for (let y = h - 1; y > cy; y--) if (p.get(mx, y) === PATH && p.get(mx - 1, y) === WALL && p.get(mx + 1, y) === WALL) p.set(mx, y, DOOR);
    p.add(mx, my, 'altar'); mirror(p, (m) => { p.add(m(Math.round(cx - w * 0.3)), my, 'light'); });
    return doors(join(p, r, 4));
  }
  function hall(w, h, r) {
    const p = new Plan(w, h, 1, VOID), mid = w >> 1;
    p.room(0, 0, w - 1, h - 1); p.set(mid, h - 1, DOOR); p.rect(mid - 1, 2, mid + 1, h - 2, ALT); p.add(mid, 1, 'throne');
    mirror(p, (m) => { for (let y = 3; y < h - 2; y += 3) { p.add(m(mid - 3), y, 'pillar'); if (mid - 5 > 1) p.add(m(mid - 5), y, y % 2 ? 'light' : 'statue'); } });
    return doors(join(p, r, 0));
  }

  // ---------------------------------------------------------------- towns
  /** kind of a building -> its rooms and things; the door is on the south side, toward its street */
  function building(p, x0, y0, x1, y1, kind, r) {
    const own = api.models && api.fromModel && api.fromModel(p, x0, y0, x1, y1, kind, r); if (own) return own;
    p.room(x0, y0, x1, y1);
    const dx = r.int(x0 + 2, x1 - 2), mid = (x0 + x1) >> 1;
    p.set(kind === 'temple' || kind === 'depot' ? mid : dx, y1, DOOR);
    if (kind === 'depot') for (let x = x0 + 2; x < x1 - 1; x += 2) p.add(x, y0 + 1, 'locker');
    else if (kind === 'temple') { p.add(mid, y0 + 1, 'altar'); p.add(mid - 2, y0 + 1, 'light'); p.add(mid + 2, y0 + 1, 'light'); }
    else if (kind === 'shop') { for (let x = x0 + 1; x < x1 - 1; x++) p.add(x, y0 + 3, 'counter_h'); p.add(x0 + 1, y0 + 1, 'shelf_h'); p.add(x0 + 2, y0 + 1, 'shelf_h'); }
    else p.add(x0 + 1, y0 + 1, 'light');
    if (kind === 'house') p.houses.push({ x0, y0, x1, y1, door: [dx, y1 + 1] });
    if (kind === 'temple' || kind === 'depot') p.zones.push({ x0, y0, x1, y1, flag: 1 });
    return null;
  }
  function city(w, h, r, o) {
    const p = new Plan(w, h, 1, GARDEN), walled = o.walled !== false, m = walled ? 3 : 1, street = 3, lot = api.modelLot ? api.modelLot() : [0, 0];
    // the owner's buildings may ask for larger lots, as long as three by three of them stay
    const wide = (size, need, least) => Math.max(least, Math.min(need, Math.floor((size - 2 * m - street) / 3) - street)), bw = wide(w, lot[0] + 1, 10), bh = wide(h, lot[1] + 3, 9);
    if (walled) { p.frame(0, 0, w - 1, h - 1, WALL); }
    const cols = Math.max(1, Math.floor((w - 2 * m - street) / (bw + street))), rows = Math.max(1, Math.floor((h - 2 * m - street) / (bh + street)));
    const ox = Math.floor((w - (cols * (bw + street) + street)) / 2), oy = Math.floor((h - (rows * (bh + street) + street)) / 2);
    for (let i = 0; i <= cols; i++) p.rect(ox + i * (bw + street), oy, ox + i * (bw + street) + street - 1, oy + rows * (bh + street) + street - 1, PATH);
    for (let i = 0; i <= rows; i++) p.rect(ox, oy + i * (bh + street), ox + cols * (bw + street) + street - 1, oy + i * (bh + street) + street - 1, PATH);
    const lots = [];
    for (let j = 0; j < rows; j++) for (let i = 0; i < cols; i++) lots.push([i, j]);
    const near = (a) => Math.hypot(a[0] - (cols - 1) / 2, a[1] - (rows - 1) / 2);
    lots.sort((a, b) => near(a) - near(b) || a[1] - b[1] || a[0] - b[0]);
    const kinds = ['plaza', 'temple', 'depot', 'shop', 'shop'].slice(lots.length < 5 ? 1 : 0);
    lots.forEach(([i, j], n) => {
      const x0 = ox + i * (bw + street) + street, y0 = oy + j * (bh + street) + street, x1 = x0 + bw - 1, y1 = y0 + bh - 1;
      const kind = kinds[n] || (n % 7 === 6 ? 'park' : n % 5 === 4 ? 'shop' : 'house');
      if (kind === 'plaza') { p.rect(x0, y0, x1, y1, ALT); p.add((x0 + x1) >> 1, (y0 + y1) >> 1, 'statue'); for (const [a, b] of [[x0 + 1, y0 + 1], [x1 - 1, y0 + 1], [x0 + 1, y1 - 1], [x1 - 1, y1 - 1]]) p.add(a, b, 'light'); p.zones.push({ x0, y0, x1, y1, flag: 1 }); }
      else if (kind === 'park') { p.disc((x0 + x1) >> 1, (y0 + y1) >> 1, 2, WATER); p.park = true; }
      else {
        const x = r.int(0, 1), yy = kind === 'house' ? r.int(0, 2) : 0;
        const own = building(p, x0, y0 + yy, x1 - x, y1 - 1, kind, r);
        p.rooms.push([x0, y0 + yy, x1 - x, y1 - 1, 0]);
        if (kind === 'temple') { const t = own && own.town ? own.town.slice(0, 2) : [(x0 + x1 - x) >> 1, y0 + yy + 4]; p.towns.push(t); p.keep.add(p.k(...t, 0)); }
      }
    });
    if (walled) {
      const gx = ox + Math.floor(cols / 2) * (bw + street), gy = oy + Math.floor(rows / 2) * (bh + street);
      for (let a = 0; a < street; a++) { p.set(gx + a, 0, PATH); p.set(gx + a, h - 1, PATH); p.set(0, gy + a, PATH); p.set(w - 1, gy + a, PATH); }
      p.rect(gx, 1, gx + 2, oy, PATH); p.rect(gx, oy + rows * (bh + street), gx + 2, h - 2, PATH); p.rect(1, gy, ox, gy + 2, PATH); p.rect(ox + cols * (bw + street), gy, w - 2, gy + 2, PATH);
    }
    p.keepDoors = true;
    return join(p, r, 0);
  }

  // ---------------------------------------------------------------- themes and the painter
  const THEMES = {
    caverna: { label: 'Caverna', floor: 'cave', alt: 'cracks', rock: 'earth', wall: 'ruin', path: 'cave', water: 'water_deep', garden: 'cave', kit: 'cave', monsters: 'undead' },
    cripta: { label: 'Cripta', floor: 'cinders crypt cobble', alt: 'cinders crypt bloodied flagstone', rock: 'earth', wall: 'crypt_stone', path: 'cinders crypt flagstone', water: 'cinders swamp black water', garden: 'cinders crypt grave earth', kit: 'crypt', monsters: 'undead' },
    ruina: { label: 'Ruína', floor: 'cinders flagstone floor', alt: 'cinders jade tile floor', rock: 'mountain', wall: 'ruin', path: 'cinders flagstone floor', water: 'water_deep', garden: 'cinders dry prairie grass', kit: 'vault', monsters: 'orc' },
    pedra: { label: 'Pedra clara', floor: 'cinders flagstone floor', alt: 'cinders jade tile floor', rock: 'mountain', wall: 'pedra clara', path: 'cinders flagstone floor', water: 'water_deep', garden: 'cinders meadow grass', kit: 'townhall', monsters: 'orc' },
    escura: { label: 'Pedra escura', floor: 'cinders violet slate floor', alt: 'slate', rock: 'earth', wall: 'darkstone', path: 'cinders violet slate floor', water: 'cinders swamp black water', garden: 'cinders loam', kit: 'abyss', monsters: 'undead' },
    lava: { label: 'Lava', floor: 'rockfloor', alt: 'basalt', rock: 'earth', wall: 'darkstone', path: 'rockfloor', water: 'lava', garden: 'rockfloor', kit: 'lava', monsters: 'volcano' },
    gelo: { label: 'Gelo', floor: 'cinders fresh snow', alt: 'marble', rock: 'mountain', wall: 'pedra clara', path: 'cinders fresh snow', water: 'water_deep', garden: 'cinders fresh snow', kit: 'ice', monsters: 'ice' },
    floresta: { label: 'Floresta', floor: 'cinders dense grass', alt: 'cinders meadow grass', rock: 'mountain', wall: 'ruin', path: 'cinders loam', water: 'water_deep', garden: 'cinders meadow grass', kit: 'forest', monsters: 'forest' },
    pantano: { label: 'Pântano', floor: 'cinders loam', alt: 'cinders dense grass', rock: 'mountain', wall: 'darkstone', path: 'cinders loam', water: 'cinders swamp green water', garden: 'cinders dense grass', kit: 'swamp', monsters: 'swamp' },
    deserto: { label: 'Deserto', floor: 'cinders fine sand', alt: 'cinders red clay', rock: 'mountain', wall: 'ruin', path: 'cinders red clay', water: 'water_deep', garden: 'cinders fine sand', kit: 'vault', monsters: 'desert' },
    ceu: { label: 'Céu em ruínas', floor: 'cinders ruined heaven cracked sky marble', alt: 'cinders ruined heaven blood-soaked marble', rock: 'cinders ruined heaven open sky', wall: 'sky', path: 'cinders ruined heaven rotting gilded floor', water: 'cinders ruined heaven open sky', garden: 'cinders ruined heaven sickly cloud', kit: 'vault', monsters: 'undead' },
    abismo: { label: 'Abismo em brasa', floor: 'cinders abyssal basalt', alt: 'cinders smouldering basalt', rock: 'cinders drifting magma', wall: 'abyss_glass', path: 'cinders furnace grate', water: 'cinders drifting magma', garden: 'cinders living flesh', kit: 'burning_abyss', monsters: 'volcano' },
    astral: { label: 'Céu astral', floor: 'cinders astral marble', alt: 'cinders heaped cloud', rock: 'cinders starry night below', wall: 'astral_marble', path: 'cinders astral marble', water: 'cinders starry night below', garden: 'cinders heaped cloud', kit: 'astral_heaven', monsters: 'undead' },
    podre: { label: 'Terra podre', floor: 'cinders dead meat', alt: 'cinders bare grey rock', rock: 'cinders sea of blood', wall: 'rot_rock', path: 'cinders bare grey rock', water: 'cinders sea of blood', garden: 'cinders dead meat', kit: 'rot_land', monsters: 'undead' },
    infestada: { label: 'Cripta infestada', floor: 'cinders blighted crypt slabs', alt: 'cinders blighted crypt paving', rock: 'cinders seething acid', wall: 'blight_crypt', path: 'cinders blighted crypt paving', water: 'cinders seething acid', garden: 'cinders dark leaf mat', kit: 'blight_crypt', monsters: 'undead' },
  };
  /** things by item id: [ids, 1 when they block]; filled by editor_kinds.js */
  const EXTRA = {};
  const THINGS = { light: 'coal_basin', pillar: 'marble_pillar', statue: 'statues', altar: 'altars', throne: 'stone_throne' };

  /** the creatures of a level band: the theme's own list first, else any hunt monster near the level */
  function monstersFor(cat, theme, level, n) {
    const lv = level || 60, list = ((cat.raw.hunts || {}).themes || []).find((t) => t.key === (THEMES[theme] || {}).monsters || t.key === theme);
    const near = (rows, share) => rows.filter((m) => m.level >= lv * (1 - share) - 5 && m.level <= lv * (1 + share) + 5);
    let rows = list ? near(list.monsters, 0.3) : [];
    if (rows.length < 2) rows = rows.concat(near(cat.creatures.filter((c) => !c.boss && !c.npc), 0.08).filter((m) => !rows.some((q) => q.name === m.name)));
    if (!rows.length) rows = cat.creatures.filter((c) => !c.boss && !c.npc).sort((a, b) => Math.abs(a.level - lv) - Math.abs(b.level - lv));
    return rows.sort((a, b) => Math.abs(a.level - lv) - Math.abs(b.level - lv)).slice(0, n || 3).map((m) => m.name);
  }

  /** lays a plan with its corner at (x0, y0) and floor 0 at z0; allowed(x, y): cells outside stay as they are.
      Returns { spawns, houses, towns, zones } in map positions and the keys painted */
  function paintPlan(tx, plan, x0, y0, z0, themeKey, seed, o) {
    if (plan.uppers.length && api.lifted) { const q = api.lifted(plan, z0); z0 -= q.floors.length - plan.floors.length; plan = q; } // the models of a town keep their upper floors
    const cat = tx.cat, theme = typeof themeKey === 'string' ? THEMES[themeKey] : themeKey, r = rng(seed + 7), opt = o || {}, keys = [], walls = [], doorsAt = [];
    const deep = plan.under !== undefined && /grass|loam|prairie/.test(theme.floor + theme.garden) ? THEMES.caverna : theme; // no meadow grows in a cave under one
    const names = (q) => ({ [FLOOR]: q.floor, [ROCK]: q.rock, [WALL]: q.floor, [DOOR]: q.floor, [PATH]: q.path, [WATER]: q.water, [ALT]: q.alt, [GARDEN]: q.garden }), name = names(theme), low = names(deep);
    const out = { spawns: [], houses: [], towns: [], keys, things: 0 }, ok = opt.allowed || (() => true);
    plan.floors.forEach((cells, f) => {
      for (let y = 0; y < plan.h; y++) for (let x = 0; x < plan.w; x++) {
        const v = cells[y * plan.w + x], X = x0 + x, Y = y0 + y;
        if (!v || !ok(X, Y)) continue;
        const k = key(X, Y, z0 + f);
        // rock beside an open cell is floor that carries the rock's own edge, so the open cell itself stays free
        const lip = v === ROCK && !(Array.isArray(plan.noRing) ? plan.noRing[f] : plan.noRing) && N8.some(([a, b]) => plan.open(x + a, y + b, f));
        C.setGround(tx, X, Y, z0 + f, cat.grounds[f === plan.under ? (lip ? deep.floor : low[v]) : lip ? theme.floor : name[v]].items, r, true);
        keys.push(k);
        if (v === WALL) walls.push(k);
        if (v === DOOR) { walls.push(k); doorsAt.push(k); }
      }
    });
    C.paintWall(tx, walls, theme.wall, r);
    if (opt.doors !== false) for (const k of doorsAt) C.placeDoor(tx, k, r); else for (const k of doorsAt) { const [x, y, z] = C.unkey(k), t = tx.get(x, y, z); if (t) tx.set(x, y, z, [t[0], t[1], t[2].filter((i) => !cat.wallOf.has(C.idOf(i)))]); }
    C.borderize(tx, keys);
    const bare = (k, all) => { const [x, y, z] = C.unkey(k), t = tx.get(x, y, z); if (t) tx.set(x, y, z, [t[0], t[1], t[2].filter((i) => !cat.borderIds.has(C.idOf(i)) || (!all && !cat.fact(C.idOf(i)).b))]); };
    for (const k of walls) bare(k, true);
    // a rock drawn two tiles wide covers the tile up and to its left: the rock goes on under a wall, or a black strip shows behind it
    const rock = cat.grounds[theme.rock].items, wide = cat.fact(rock[0][0]).w > 1;
    if (wide) plan.floors.forEach((_, f) => { for (let y = 0; y < plan.h; y++) for (let x = 0; x < plan.w; x++) if (plan.get(x, y, f) === WALL && [[-1, 0], [0, -1], [-1, -1]].some(([a, b]) => plan.get(x + a, y + b, f) === ROCK)) { const X = x0 + x, Y = y0 + y, t = tx.get(X, Y, z0 + f); if (t && t[2].some((i) => cat.wallOf.has(C.idOf(i)))) C.setGround(tx, X, Y, z0 + f, rock, r); } });
    for (const l of plan.links) for (const [x, y, f] of [[l.x, l.y, l.f], [l.x, l.y - l.out * (l.d < 0 ? 1 : 0), l.f], [l.x, l.y + l.out, l.d < 0 ? l.f - 1 : l.f], [l.x, l.y, l.f + l.d]]) bare(key(x0 + x, y0 + y, z0 + f));
    const used = new Set(plan.keep);
    for (const t of plan.things) {
      const X = x0 + t.x, Y = y0 + t.y, Z = z0 + t.f;
      if (!ok(X, Y)) continue;
      const pc = cat.pieces, group = THINGS[t.what] && cat.doodads[THINGS[t.what]];
      const extra = EXTRA[t.what], id = t.what === 'locker' ? { i: pc.lockers[0], dp: opt.depot || 1 } : typeof t.what === 'number' ? t.what : pc[t.what] || (group && pick(group.items, r)) || (extra && extra[0][r.int(0, extra[0].length - 1)]);
      if (!id) continue;
      if (extra && extra[2]) { // a thing of 2 x 2 tiles: all four free, or none of it
        const n = r.int(0, extra[0].length / 4 - 1) * 4, at = [0, 1, 2, 3].map((i) => [X + (i % 2), Y + (i >> 1), extra[0][n + i]]);
        for (const [, , i] of at) if (!cat.facts.get(i)) cat.learn(i, { o: 5, b: extra[1] });
        const free = at.every(([a, b]) => ok(a, b) && cat.walkable(tx.get(a, b, Z), true) && ((a === X && b === Y) || !used.has(plan.k(a - x0, b - y0, t.f)))), ring = []; for (let i = -1; i < 3; i++) for (let j = -1; j < 3; j++) if (i < 0 || j < 0 || i > 1 || j > 1) ring.push([X + i, Y + j]);
        if (free && ring.every(([a, b]) => cat.walkable(tx.get(a, b, Z), true))) for (const [a, b, i] of at) { const q = tx.get(a, b, Z); tx.set(a, b, Z, [q[0], q[1], [...q[2], i]]); used.add(plan.k(a - x0, b - y0, t.f)); out.things++; }
        continue;
      }
      if (extra) { const known = cat.facts.get(id); if (known && (known.unk || known.o === 0)) continue; if (!known) cat.learn(id, { o: 5, b: extra[1] }); }
      if (t.force) { const q = tx.get(X, Y, Z); if (!q || cat.wallAt(q) || (typeof t.what !== 'number' && !cat.walkable(q, true) && !/^(light|bandeira)$/.test(t.what))) continue; tx.set(X, Y, Z, [q[0], q[1], [...q[2], id]]); out.things++; continue; } // a model says where its things stand
      if ((group || extra || /^(counter|shelf|chest)/.test(t.what)) && !cat.walkable(tx.get(X, Y, Z), true)) continue;
      if (/^(counter|shelf)/.test(t.what) || ((group || extra || t.what === 'chest') && cat.fact(id).b)) { // a light or a pillar never stands where it would close a way
        const on = [[0, -1], [1, -1], [1, 0], [1, 1], [0, 1], [-1, 1], [-1, 0], [-1, -1]].map(([a, b]) => cat.walkable(tx.get(X + a, Y + b, Z), true));
        if (on.filter((v, i) => v && !on[(i + 1) % 8]).length > 1) continue;
      }
      if (t.what === 'stairs_top') { const q = tx.get(X, Y, Z) || [0, 0, []]; tx.set(X, Y, Z, [q[0], q[1], [id, ...q[2].filter((i) => !cat.isGround(i) && !cat.borderIds.has(C.idOf(i)))]]); }
      else { const q = tx.get(X, Y, Z); if (q) { tx.set(X, Y, Z, [q[0], q[1], [...q[2], id]]); out.things++; } }
    }
    for (const q of plan.zones) if (q.cells) C.setFlag(tx, q.cells.filter((c) => ok(x0 + c[0], y0 + c[1])).map((c) => key(x0 + c[0], y0 + c[1], z0 + c[2])), q.flag, true); else for (let y = q.y0; y <= q.y1; y++) for (let x = q.x0; x <= q.x1; x++) if (ok(x0 + x, y0 + y)) C.setFlag(tx, [key(x0 + x, y0 + y, z0 + plan.ground)], q.flag, true);
    plan.houses.forEach((q) => out.houses.push({ x0: x0 + q.x0, y0: y0 + q.y0, x1: x0 + q.x1, y1: y0 + q.y1, z: z0 + plan.ground, entry: [x0 + q.door[0], y0 + q.door[1], z0 + (q.door[2] || 0)], keys: q.cells && q.cells.map((c) => key(x0 + c[0], y0 + c[1], z0 + c[2])) }));
    plan.towns.forEach(([x, y, f]) => out.towns.push([x0 + x, y0 + y, z0 + (f || 0)]));
    if (plan.falls.length && api.layFalls) { const got = api.layFalls(tx, plan, x0, y0, z0, typeof themeKey === 'string' ? themeKey : '', seed); for (const k of got) { const p = C.unkey(k); used.add(plan.k(p[0] - x0, p[1] - y0, p[2] - z0)); } const have = new Set(keys); for (const k of got) if (!have.has(k)) { have.add(k); keys.push(k); } }
    if (opt.decor !== 0) out.things += deep === theme ? dress(tx, plan, x0, y0, z0, theme, r, opt, used, ok) : dress(tx, plan, x0, y0, z0, theme, r, Object.assign({}, opt, { floor: (f) => f !== plan.under }), used, ok) + dress(tx, plan, x0, y0, z0, deep, r, Object.assign({}, opt, { habit: null, floor: (f) => f === plan.under }), used, ok);
    if (plan.boss && opt.boss) out.spawns.push({ x: x0 + plan.boss[0], y: y0 + plan.boss[1], z: z0 + plan.ground, r: 1, m: [[opt.boss, 0, 0, opt.bossTime || 3600, 0, 2]] });
    if (opt.spawns !== false && plan.packs) out.spawns = out.spawns.concat(packs(plan, x0, y0, z0, r, opt.monsters || ['Rat'], opt.spawnTime || 60, used, tx, ok));
    return out;
  }
  /** decoration the way its owner set for its group: where it stands, its patches and gap, the ids that face a wall */
  const lay = (tx, x, y, z, id, r) => { const own = C.asKept(tx, x, y, z, id, r); return !!own && C.placeThing(tx, x, y, z, own); };
  function dress(tx, plan, x0, y0, z0, theme, r, opt, used, ok) {
    const cat = tx.cat, kit = (cat.raw.kits || {})[theme.kit] || {}, amount = opt.decor === undefined ? 1 : opt.decor;
    if (opt.habit && opt.habit.length) return habits(tx, plan, x0, y0, z0, r, amount, opt.habit, used, ok, opt.floor);
    const list = (k) => (kit[k] || []).filter(([g]) => cat.doodads[g] && !/_[hv]$|corner/.test(g)).map(([g, w]) => [g, w]);
    const soft = list('floor').filter(([g]) => !cat.doodads[g].block), solid = [...list('wall_side'), ...list('centre')].filter(([g]) => cat.doodads[g].block);
    let n = 0;
    plan.floors.forEach((_, f) => {
      if (opt.floor && !opt.floor(f)) return;
      for (let y = 0; y < plan.h; y++) for (let x = 0; x < plan.w; x++) {
        const v = plan.get(x, y, f), k = plan.k(x, y, f);
        if ((v !== FLOOR && v !== GARDEN && v !== ALT) || used.has(k) || !ok(x0 + x, y0 + y)) continue;
        const wall = N4.some(([a, b]) => { const q = plan.get(x + a, y + b, f); return q === WALL || q === ROCK; }), q = r();
        // a solid piece only where all eight neighbours but the wall side stay open round it, so it never closes a way
        const room = N8.filter(([a, b]) => plan.open(x + a, y + b, f) && !used.has(plan.k(x + a, y + b, f))).length;
        if (solid.length && q < (wall ? 0.05 : 0.018) * amount && (room === 8 || (wall && room === 5 && flat(plan, x, y, f)))) { if (lay(tx, x0 + x, y0 + y, z0 + f, pick(cat.doodads[pick(solid, r)].items, r), r)) { n++; used.add(k); for (const [a, b] of N8) used.add(plan.k(x + a, y + b, f)); } }
        else if (soft.length && q > 1 - 0.07 * amount * (0.4 + 1.2 * noise(x, y, 6, 11)) && lay(tx, x0 + x, y0 + y, z0 + f, pick(cat.doodads[pick(soft, r)].items, r), r)) n++;
      }
    });
    return n;
  }
  /** the finishing pass over a map that stands already: patches of a second ground, lights along the walls and the decoration of its biome.
      Only on free tiles of `keys` (one floor); what is there stays, and no way closes. Returns {things, theme} */
  function detail(tx, keys, themeKey, seed, amount) {
    const cat = tx.cat, r = rng(seed + 3), [x0, y0, z, x1, y1] = C.boxOf(keys), w = x1 - x0 + 1, h = y1 - y0 + 1; if (w * h > 160000) throw new Error('Área grande demais: até 160 mil tiles.');
    const plan = new Plan(w, h, 1, VOID), mine = new Set(keys), used = new Set(), count = new Map();
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
      const t = tx.get(x0 + x, y0 + y, z); if (!t || !t[2].length) continue;
      const name = cat.groundName(t), free = cat.walkable(t, true);
      plan.set(x, y, free ? FLOOR : cat.water.has(name) ? WATER : t[2].some((i) => cat.wallOf.has(C.idOf(i))) || t[2].length > 1 ? WALL : ROCK);
      if (t[1] || t[0] & 1 || t[2].some((i) => typeof i === 'object' || (!cat.isGround(i) && !cat.borderIds.has(C.idOf(i))))) used.add(plan.k(x, y));
      else if (free && mine.has(key(x0 + x, y0 + y, z)) && name) count.set(name, (count.get(name) || 0) + 1);
    }
    const main = [...count].sort((a, b) => b[1] - a[1])[0]; if (!main) throw new Error('Nenhum chão livre aqui para detalhar.');
    const fits = (t) => (t.floor === main[0] ? 3 : 0) + (t.garden === main[0] ? 2 : 0) + (t.path === main[0] || t.alt === main[0] ? 1 : 0), word = main[0], guess = /snow|ice/.test(word) ? 'gelo' : /sand|clay|desert/.test(word) ? 'deserto' : /grass|meadow|jungle/.test(word) ? 'floresta' : /swamp|bog|mud/.test(word) ? 'pantano' : /lava|basalt|ember|magma/.test(word) ? 'lava' : /crypt/.test(word) ? 'cripta' : /flagstone|marble|tile/.test(word) ? 'pedra' : 'caverna';
    const best = Object.entries(THEMES).map(([k, t]) => [k, fits(t)]).sort((a, b) => b[1] - a[1])[0], pickd = THEMES[themeKey] ? themeKey : best[1] ? best[0] : guess, theme = THEMES[pickd], q = amount === undefined ? 1 : amount;
    const alt = theme.alt !== main[0] ? theme.alt : theme.floor; let things = 0;
    if (alt !== main[0] && cat.grounds[alt] && !cat.grounds[alt].solid && !cat.water.has(alt)) C.patches(tx, keys.filter((k) => { const [x, y] = C.unkey(k), a = x - x0, b = y - y0; return !used.has(plan.k(a, b)) && cat.groundName(tx.get(x, y, z)) === main[0] && N8.every(([i, j]) => plan.get(a + i, b + j) === FLOOR); }), alt, Math.min(0.3, 0.12 * q), seed);
    const ok = (x, y) => mine.has(key(x, y, z)), lamp = cat.doodads[THINGS.light]; let next = 0;
    if (lamp) for (let y = 1; y < h - 1; y++) for (let x = 1; x < w - 1; x++) { if (++next < 130 / Math.max(0.3, q) || plan.get(x, y) !== FLOOR || used.has(plan.k(x, y)) || !ok(x0 + x, y0 + y) || !N4.some(([a, b]) => plan.get(x + a, y + b) === WALL || plan.get(x + a, y + b) === ROCK) || !flat(plan, x, y, 0) || N8.filter(([a, b]) => plan.open(x + a, y + b) && !used.has(plan.k(x + a, y + b))).length !== 5) continue; if (C.placeThing(tx, x0 + x, y0 + y, z, pick(lamp.items, r))) { things++; next = 0; used.add(plan.k(x, y)); for (const [a, b] of N8) used.add(plan.k(x + a, y + b)); } }
    things += dress(tx, plan, x0, y0, z, theme, r, { decor: q * 1.4 }, used, ok);
    return { things, theme: pickd };
  }
  /** what the player's screen shows round a character: 8 tiles across and 6 up and down, and one more while walking */
  const VIEW = [9, 7];
  /** the black a player would see from the walkable tiles of `keys`: places with no tile on that floor and none of a lower floor showing through
      (a tile n floors down draws n tiles up and to the left). Returns Map floor -> {x0, y0, w, h, black: Uint8Array, n} */
  function blackInView(tx, keys) {
    const cat = tx.cat, by = new Map(), full = (x, y, z) => { const t = tx.get(x, y, z); return !!t && t[2].length > 0; };
    for (const k of keys) { const p = C.unkey(k); if (!cat.walkable(tx.get(p[0], p[1], p[2]), true)) continue; const b = by.get(p[2]); if (!b) by.set(p[2], { a: [p[0], p[1], p[0], p[1]], l: [p] }); else { b.l.push(p); b.a = [Math.min(b.a[0], p[0]), Math.min(b.a[1], p[1]), Math.max(b.a[2], p[0]), Math.max(b.a[3], p[1])]; } }
    const out = new Map();
    for (const [z, { a, l }] of by) {
      const x0 = Math.max(0, a[0] - VIEW[0]), y0 = Math.max(0, a[1] - VIEW[1]), w = Math.min(65535, a[2] + VIEW[0]) - x0 + 1, h = Math.min(65535, a[3] + VIEW[1]) - y0 + 1, sum = new Int32Array((w + 1) * (h + 1)), black = new Uint8Array(w * h); let n = 0;
      for (const p of l) sum[(p[1] - y0 + 1) * (w + 1) + p[0] - x0 + 1] = 1;
      for (let y = 1; y <= h; y++) for (let x = 1; x <= w; x++) sum[y * (w + 1) + x] += sum[(y - 1) * (w + 1) + x] + sum[y * (w + 1) + x - 1] - sum[(y - 1) * (w + 1) + x - 1];
      const seen = (x, y) => { const l0 = Math.max(0, x - VIEW[0]), t0 = Math.max(0, y - VIEW[1]), r0 = Math.min(w, x + VIEW[0] + 1), b0 = Math.min(h, y + VIEW[1] + 1); return sum[b0 * (w + 1) + r0] - sum[t0 * (w + 1) + r0] - sum[b0 * (w + 1) + l0] + sum[t0 * (w + 1) + l0] > 0; };
      for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
        if (full(x0 + x, y0 + y, z) || !seen(x, y)) continue;
        let below = false; for (let d = 1; !below && z + d <= (z <= 7 ? 7 : Math.min(15, z + 2)); d++) below = full(x0 + x + d, y0 + y + d, z + d);
        if (!below) { black[y * w + x] = 1; n++; }
      }
      out.set(z, { x0, y0, w, h, black, n });
    }
    return out;
  }
  /** fills that black so no player ever sees it: the water, lava or rock of the place goes on, else the rock of the theme. Only empty places are
      filled, nothing new can be walked on, and the upper floors of a building fill on its ground floor. Returns the new keys */
  function fillBlack(tx, keys, themeKey, seed) {
    const cat = tx.cat, r = rng((seed || 1) + 17), made = [], count = new Map(), theme = THEMES[themeKey] || null;
    for (const k of keys) { const z = C.unkey(k)[2]; count.set(z, (count.get(z) || 0) + 1); }
    const top = Math.max(0, ...[...count].filter(([z]) => z <= 7).map(([, n]) => n)), base = Math.max(-1, ...[...count].filter(([z, n]) => z <= 7 && n >= top * 0.75).map(([z]) => z));
    const holds = (name) => name && cat.grounds[name] && (cat.water.has(name) || cat.grounds[name].solid), stone = theme && holds(theme.rock) ? theme.rock : guessRock(tx, keys);
    for (let round = 0; round < 3; round++) {
      const todo = new Map();
      for (const [z, b] of blackInView(tx, keys)) if (b.n) for (let i = 0; i < b.black.length; i++) if (b.black[i]) { const d = z < base ? base - z : 0, x = b.x0 + (i % b.w) + d, y = b.y0 + Math.floor(i / b.w) + d; if (x < 65536 && y < 65536) todo.set(key(x, y, z + d), null); }
      if (!todo.size) break;
      // the nearest water or rock goes on into the empty place, no further than a screen
      let edge = [];
      for (const k of todo.keys()) { const [x, y, z] = C.unkey(k); let best = null; for (const [a, b] of N8) { const n = cat.groundName(tx.get(x + a, y + b, z)); if (holds(n) && !tx.get(x + a, y + b, z)[2].some((i) => cat.wallOf.has(C.idOf(i))) && (!best || cat.water.has(n))) best = n; } if (best) { todo.set(k, best); edge.push(k); } }
      for (let step = 0; edge.length && step < 12; step++) { const next = []; for (const k of edge) { const [x, y, z] = C.unkey(k), v = todo.get(k); for (const [a, b] of N4) { const q = key(x + a, y + b, z); if (todo.has(q) && !todo.get(q)) { todo.set(q, v); next.push(q); } } } edge = next; }
      const now = [];
      for (const [k, v] of todo) {
        const [x, y, z] = C.unkey(k), name = v || stone; let own = name;
        // rock drawn over a free tile would hide it: beside one, the floor goes on and carries the rock's edge
        if (!cat.water.has(name)) { const near = N8.map(([a, b]) => [x + a, y + b]).filter(([a, b]) => cat.walkable(tx.get(a, b, z), true) && !todo.has(key(a, b, z))), back = near.length && N8.some(([a, b]) => { const q = key(x + a, y + b, z); return todo.has(q) && !N8.some(([c, d]) => cat.walkable(tx.get(x + a + c, y + b + d, z), true) && !todo.has(key(x + a + c, y + b + d, z))); }); if (back) own = cat.groundName(tx.get(near[0][0], near[0][1], z)) || name; }
        now.push([k, own, name]);
      }
      const laid = []; for (const [k, own, name] of now) { const [x, y, z] = C.unkey(k); if (C.setGround(tx, x, y, z, cat.grounds[own].items, r, true)) laid.push([k, name]); }
      if (!laid.length) break;
      const mine = new Set(laid.map((q) => q[0])), was = new Map(); for (const [k] of laid) { const [x, y, z] = C.unkey(k); for (const [a, b] of N8) { const q = key(x + a, y + b, z), t = tx.get(x + a, y + b, z); if (t && !mine.has(q)) was.set(q, t); } }
      C.borderize(tx, [...mine], { replaceManual: false });
      const open = laid.filter(([k]) => cat.walkable(tx.get(...C.unkey(k)), true)); for (const [k, name] of open) { const [x, y, z] = C.unkey(k); C.setGround(tx, x, y, z, cat.grounds[name].items, r, true); } if (open.length) C.borderize(tx, open.map((q) => q[0]), { replaceManual: false });
      for (const [k, t] of was) if (cat.walkable(t, true)) { const p = C.unkey(k); if (!cat.walkable(tx.get(...p), true)) tx.set(...p, t); } // an edge never closes a tile that was free
      for (const [k] of laid) made.push(k);
    }
    return made;
  }
  /** the rock that fits a place: the one it has most of, else the rock of the theme its floor belongs to */
  function guessRock(tx, keys) {
    const cat = tx.cat, rock = new Map(), floor = new Map(), step = Math.max(1, Math.floor(keys.length / 20000));
    for (let i = 0; i < keys.length; i += step) { const n = cat.groundName(tx.get(...C.unkey(keys[i]))), g = n && cat.grounds[n]; if (g && !cat.water.has(n)) { const m = g.solid ? rock : floor; m.set(n, (m.get(n) || 0) + 1); } }
    const most = (m) => ([...m].sort((a, b) => b[1] - a[1])[0] || [])[0]; if (most(rock)) return most(rock);
    const f = most(floor), t = Object.values(THEMES).find((q) => [q.floor, q.garden, q.alt, q.path].includes(f) && cat.grounds[q.rock].solid); return t ? t.rock : 'mountain';
  }
  /** decoration by habit: rows of [item id, chance beside a wall, chance in the open], as counted on real maps */
  function habits(tx, plan, x0, y0, z0, r, amount, list, used, ok, floor) {
    const cat = tx.cat, all = [1, 2].map((c) => list.reduce((s, q) => s + q[c], 0));
    let n = 0;
    plan.floors.forEach((_, f) => {
      if (floor && !floor(f)) return;
      for (let y = 0; y < plan.h; y++) for (let x = 0; x < plan.w; x++) {
        const v = plan.get(x, y, f), k = plan.k(x, y, f);
        if ((v !== FLOOR && v !== GARDEN && v !== ALT) || used.has(k) || !ok(x0 + x, y0 + y)) continue;
        const c = N4.some(([a, b]) => !plan.open(x + a, y + b, f)) ? 1 : 2, tuft = 0.35 + 1.3 * noise(x, y, 5, 23);
        let q = r(); if (q >= all[c - 1] * amount * tuft) continue;
        q /= amount * tuft; const hit = list.find((e) => (q -= e[c]) < 0); if (!hit) continue;
        const room = N8.filter(([a, b]) => plan.open(x + a, y + b, f) && !used.has(plan.k(x + a, y + b, f))).length;
        if (cat.fact(hit[0]).b && !(room === 8 || (c === 1 && room === 5 && flat(plan, x, y, f)))) continue;
        if (lay(tx, x0 + x, y0 + y, z0 + f, hit[0], r)) { n++; if (cat.fact(hit[0]).b) used.add(k); }
      }
    });
    return n;
  }
  /** (x, y) lies against one straight wall: its other five neighbours are open in a row */
  const flat = (p, x, y, f) => N4.some(([a, b]) => { const at = (i, j) => !p.open(x + i, y + j, f); return a ? at(a, -1) && at(a, 0) && at(a, 1) : at(-1, b) && at(0, b) && at(1, b); });
  function packs(plan, x0, y0, z0, r, names, secs, used, tx, ok) {
    const out = [], put = new Map(), cells = [];
    const close = (x, y, f) => { for (let b = -1; b < 2; b++) for (let a = -1; a < 2; a++) if ((put.get(((x >> 3) + a) + ',' + ((y >> 3) + b) + ',' + f) || []).some((q) => Math.hypot(q[0] - x, q[1] - y) < 7)) return true; return false; };
    plan.floors.forEach((_, f) => { for (let y = 1; y < plan.h - 1; y++) for (let x = 1; x < plan.w - 1; x++) if (plan.open(x, y, f)) cells.push([x, y, f]); });
    const want = Math.round((cells.length / 100) * plan.packs.density), [ex, ey, ef] = plan.packs.away;
    r.shuffle(cells);
    let n = 0;
    for (const [x, y, f] of cells) {
      if (n >= want) break;
      if ((f === ef && Math.hypot(x - ex, y - ey) < Math.min(8, (plan.w + plan.h) / 6)) || close(x, y, f)) continue;
      const m = [], size = r.int(2, 4);
      for (const [a, b] of r.shuffle([[0, 0], ...N8])) {
        if (m.length >= size) break;
        if (plan.open(x + a, y + b, f) && ok(x0 + x + a, y0 + y + b) && !used.has(plan.k(x + a, y + b, f)) && tx.cat.walkable(tx.get(x0 + x + a, y0 + y + b, z0 + f))) m.push([r.pick(names), a, b, secs, 0, 2]);
      }
      if (!m.length) continue;
      const at = (x >> 3) + ',' + (y >> 3) + ',' + f; put.set(at, (put.get(at) || []).concat([[x, y]])); n += m.length;
      out.push({ x: x0 + x, y: y0 + y, z: z0 + f, r: 3, m });
    }
    return out;
  }

  // ---------------------------------------------------------------- a small world
  /** a continent in the sea: a town in the middle, hunts in caves of their own biome, structures, roads between them all */
  function world(tx, x0, y0, z, size, seed, o) {
    const cat = tx.cat, r = rng(seed), w = size, h = size, opt = o || {}, out = { spawns: [], houses: [], towns: [], keys: [], notes: [], things: 0 };
    const shape = (x, y) => Math.hypot((x - w / 2) / (w * 0.47), (y - h / 2) / (h * 0.47)) + (noise(x, y, w / 8, seed) - 0.5) * 0.55 < 0.92;
    // one land mass: what the noise cut off from the middle goes back to the sea
    const mass = new Set([(h >> 1) * w + (w >> 1)]);
    for (const i of mass) { const x = i % w, y = (i - x) / w; for (const [a, c] of N4) if (x + a >= 2 && y + c >= 2 && x + a < w - 2 && y + c < h - 2 && shape(x + a, y + c)) mass.add((y + c) * w + x + a); }
    const land = (x, y) => x >= 0 && y >= 0 && x < w && y < h && mass.has(y * w + x);
    const biomes = r.shuffle(['floresta', 'deserto', 'gelo', 'pantano', 'floresta', 'ruina']).map((b, i) => { const a = (i / 6) * Math.PI * 2 + r(); return [w / 2 + Math.cos(a) * w * 0.36, h / 2 + Math.sin(a) * h * 0.36, b]; });
    const biomeAt = (x, y) => { let b = 'floresta', d = Math.hypot(x - w / 2, y - h / 2) * 1.15; for (const [a, c, n] of biomes) { const q = Math.hypot(x - a, y - c) + (noise(x, y, 12, seed + 5) - 0.5) * 26; if (q < d) { d = q; b = n; } } return b; };
    const ground = new Map(), keys = [];
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) { const b = land(x, y) ? biomeAt(x, y) : null, k = key(x0 + x, y0 + y, z); ground.set(k, b); C.setGround(tx, x0 + x, y0 + y, z, cat.grounds[b ? THEMES[b].garden : 'water_deep'].items, r, true); keys.push(k); }
    const cs = Math.max(34, Math.min(58, Math.round(size * 0.3))), sites = [[w >> 1, h >> 1, cs / 2 + 3, 'cidade']], lairs = Math.min(12, opt.lairs || 0), count = (opt.hunts || 5) + lairs;
    for (let i = 0; i < count + 3; i++) for (let t = 0; t < 60; t++) {
      const hunts = i < count, q = hunts ? 17 : 11, x = r.int(q + 6, w - q - 7), y = r.int(q + 6, h - q - 7);
      const cave = hunts ? make(i >= count - lairs ? 'chefe_natural' : opt.learned ? 'ap_caverna' : 'hunt', 32, 32, seed + 700 + i * 60 + t, { floors: 1 }) : null, bx = cave && cave.entry ? x - cave.entry[0] : 0, by = cave && cave.entry ? y - cave.entry[1] : 0;
      // a hunt lies one floor down: on the surface it only needs the ground round its hole
      const q2 = hunts ? 4 : q, side = 2 * q2 + 5;
      if (sites.some((s) => Math.hypot(s[0] - x, s[1] - y) < (s[3] === 'hunt' ? 4 : s[2]) + q2 + 5)) continue;
      if (cave && (!cave.entry || bx < 0 || by < 0 || bx + 32 > w || by + 32 > h || sites.some((s) => s[4] && Math.abs(s[5] - bx) < 34 && Math.abs(s[6] - by) < 34))) continue;
      if (Array.from({ length: side * side }).some((_, n) => !land(x - q2 - 2 + (n % side), y - q2 - 2 + Math.floor(n / side)))) continue;
      sites.push([x, y, q, hunts ? 'hunt' : r.pick(['castelo', 'catedral', 'anfiteatro', 'santuario']), cave, bx, by]);
      break;
    }
    const road = (a, b) => { let x = a[0], y = a[1]; while (x !== b[0] || y !== b[1]) { if (x !== b[0] && (y === b[1] || r() < Math.abs(b[0] - x) / (Math.abs(b[0] - x) + Math.abs(b[1] - y)))) x += Math.sign(b[0] - x); else y += Math.sign(b[1] - y); for (const [p, q] of [[0, 0], [1, 0], [0, 1]]) C.setGround(tx, x0 + x + p, y0 + y + q, z, cat.grounds['cinders loam'].items, r, true); } };
    for (let i = 1; i < sites.length; i++) { const near = sites.slice(0, i).sort((a, b) => Math.hypot(a[0] - sites[i][0], a[1] - sites[i][1]) - Math.hypot(b[0] - sites[i][0], b[1] - sites[i][1]))[0]; road([sites[i][0], sites[i][1] + (sites[i][3] === 'hunt' ? 0 : 12)], [near[0], near[1] + (near[3] === 'cidade' ? Math.round(near[2]) - 1 : near[3] === 'hunt' ? 0 : 12)]); }
    C.borderize(tx, keys);
    let level = opt.level || 20, last = level; const rises = opt.to > level ? (opt.to / level) ** (1 / Math.max(1, sites.filter((s) => s[3] === 'hunt' && !s[4].boss).length - 1)) : 0;
    sites.slice(1).sort((a, b) => Math.hypot(a[0] - w / 2, a[1] - h / 2) - Math.hypot(b[0] - w / 2, b[1] - h / 2)).concat([sites[0]]).forEach(([x, y, , kind, p, bx, by], i) => {
      const s = seed + 101 * (i + 1), b = ground.get(key(x0 + x, y0 + y, z)) || 'floresta', names = monstersFor(cat, b, level, 3), chief = p && p.boss ? cat.creatures.filter((c) => c.boss).sort((q, u) => Math.abs(q.level - last) - Math.abs(u.level - last))[r.int(0, 2)] : null;
      let got;
      if (kind === 'cidade') { got = paintPlan(tx, opt.learned ? make('ap_cidade', cs, cs, s, {}) : city(cs, cs, rng(s), {}), x0 + x - (cs >> 1), y0 + y - (cs >> 1), z, 'pedra', s); }
      else if (kind === 'hunt') {
        const hx = x0 + bx, hy = y0 + by, [ex, ey] = p.entry;
        for (const [a, c] of [[0, 0], ...N8]) p.keep.add(p.k(ex + a, ey + c, 0));
        got = paintPlan(tx, p, hx, hy, z + 1, b === 'gelo' ? 'gelo' : b === 'deserto' ? 'deserto' : b === 'pantano' ? 'pantano' : 'caverna', s, { monsters: names, boss: chief ? chief.name : '' });
        // the way down: a hole on the surface over the cave's first room, its ladder below
        for (const [a, c] of [[0, 0], ...N8]) C.setGround(tx, hx + ex + a, hy + ey + c, z, cat.grounds['cinders loam'].items, r, true);
        for (const [zz, id] of [[z, cat.pieces.hole], [z + 1, cat.pieces.ladder]]) { const t = tx.get(hx + ex, hy + ey, zz); tx.set(hx + ex, hy + ey, zz, [t[0], t[1], [...t[2].filter((q2) => cat.isGround(q2)), id]]); }
        out.notes.push({ text: chief ? `Covil: ${chief.name}, nível ${chief.level}` : 'Hunt nível ' + level + ': ' + names.join(', '), pos: [hx + ex, hy + ey, z] });
        if (!chief) { last = level; level = rises ? Math.round(level * rises) : Math.round(level * 1.45) + 8; }
      } else { const make = { castelo: castle, catedral: cathedral, anfiteatro: amphitheatre, santuario: sanctuary }[kind]; got = paintPlan(tx, make(21, 21, rng(s), {}), x0 + x - 10, y0 + y - 10, z, b === 'gelo' ? 'gelo' : 'ruina', s); out.notes.push({ text: KINDS[kind].label, pos: [x0 + x, y0 + y, z] }); }
      for (const k of ['spawns', 'houses', 'towns']) out[k].push(...got[k]);
      out.things += got.things;
    });
    for (const k of keys) { // trees and stones on open land, thin, off the roads
      const [x, y] = C.unkey(k), b = ground.get(k);
      if (!b || r() > 0.03 || C.N8.some(([a, c]) => { const t = tx.get(x + a, y + c, z), g = cat.groundName(t); return !cat.walkable(t) || g !== THEMES[b].garden || t[2].length > 1; })) continue;
      const kit = ((cat.raw.kits || {})[THEMES[b].kit] || {}).floor || [], g = kit.filter(([n]) => cat.doodads[n]);
      if (g.length && lay(tx, x, y, z, pick(cat.doodads[pick(g, r)].items, r), r)) out.things++;
    }
    C.borderize(tx, keys);
    out.keys = [...tx.changes.keys()];
    return out;
  }

  // ---------------------------------------------------------------- quest and lore
  const LORE = {
    first: ['A Última Brasa', 'O Juramento Partido', 'Cinzas sem Dono', 'A Vigília Esquecida', 'O Sino Submerso', 'O Nome Riscado', 'A Ferida da Terra', 'O Lume Roubado'],
    who: ['uma sentinela sem rosto', 'o último escriba', 'uma viúva da vigília', 'um ferreiro que não dorme', 'a guardiã do lume', 'um caçador que voltou sozinho'],
    lost: ['um selo de osso', 'três páginas queimadas', 'a chave do altar', 'um frasco de cinza viva', 'o anel do capitão', 'uma lanterna que não apaga'],
    why: ['antes que o fogo chegue à vila', 'porque os mortos ainda respondem', 'e ninguém mais desce até lá', 'enquanto a noite durar', 'para que o sino volte a tocar'],
    end: ['A pedra ainda guarda o calor de quem ficou.', 'Quem lê isto já está perto demais.', 'O nome dele foi riscado de todas as portas.', 'Conte os passos. Eles contam os seus.', 'Nem toda brasa quer ser acesa.'],
  };
  /** a quest and its written pieces for an area: monsters are the area's own; places are map positions of the area */
  function quest(seed, monsters, places) {
    const r = rng(seed), p = (k) => r.pick(LORE[k]), foe = monsters.length ? monsters : ['sombras'], who = p('who'), lost = p('lost'), at = (i) => places[i % places.length] || [0, 0, 7];
    const steps = [`Falar com ${who}`, `Derrotar ${foe[0]}, ${r.int(4, 12) * 5} vezes`, `Encontrar ${lost}`];
    if (foe.length > 1) steps.push(`Derrotar ${foe[1]}, ${r.int(2, 6) * 5} vezes`);
    steps.push('Voltar e decidir o que fazer com o que foi achado');
    const title = p('first');
    return { title, steps, texts: [
      { pos: at(0), kind: 'sign', text: `${title}\n${who[0].toUpperCase() + who.slice(1)} espera aqui.` },
      { pos: at(1), kind: 'sign', text: `Procuro ${lost}, ${p('why')}.\n${p('end')}` },
      { pos: at(2), kind: 'sign', text: `${p('end')}\n${foe[0]} vieram depois da chuva de cinza.` }] };
  }

  const KINDS = {
    caverna: { group: 'Masmorras', label: 'Caverna natural', make: cave, rock: true }, salas: { group: 'Masmorras', label: 'Salas e corredores', make: bsp, rock: true }, labirinto: { group: 'Masmorras', label: 'Labirinto com tesouro', make: maze },
    ruinas: { group: 'Masmorras', label: 'Ruínas tomadas', make: ruins, rock: true }, camaras: { group: 'Masmorras', label: 'Câmaras facetadas', make: facets }, catacumba: { group: 'Masmorras', label: 'Catacumba errante', make: drunk, rock: true }, hibrida: { group: 'Masmorras', label: 'Caverna com salas', make: hybrid, rock: true },
    ilha: { group: 'Terreno', label: 'Ilha', make: island }, arquipelago: { group: 'Terreno', label: 'Arquipélago', make: (w, h, r, o) => island(w, h, r, Object.assign({}, o, { count: 5 })) }, rio: { group: 'Terreno', label: 'Rio com ponte', make: river, bare: true },
    planalto: { group: 'Terreno', label: 'Montanha com topo', make: plateau, up: 1 }, hunt: { group: 'Hunts', label: 'Hunt', make: hunt, rock: true },
    castelo: { group: 'Estruturas', label: 'Castelo', make: castle }, cidadela: { group: 'Estruturas', label: 'Cidadela', make: citadel }, catedral: { group: 'Estruturas', label: 'Catedral', make: cathedral }, claustro: { group: 'Estruturas', label: 'Claustro', make: cloister },
    anfiteatro: { group: 'Estruturas', label: 'Anfiteatro', make: amphitheatre }, observatorio: { group: 'Estruturas', label: 'Observatório', make: observatory, up: 1 }, santuario: { group: 'Estruturas', label: 'Santuário', make: sanctuary }, salao: { group: 'Estruturas', label: 'Grande salão', make: hall },
    cidade: { group: 'Cidades', label: 'Cidade murada', make: city, min: 34 }, vila: { group: 'Cidades', label: 'Cidade aberta', make: (w, h, r, o) => city(w, h, r, Object.assign({}, o, { walled: false })), min: 30 },
  };
  function make(kind, w, h, seed, o) {
    const k = KINDS[kind], n = k.min || 13;
    if (w < 5 || h < 5) throw new Error('O menor tamanho é 5 x 5 tiles.');
    if ((w < n || h < n) && api.tiny) return api.tiny(kind, w, h, rng(seed));
    const plan = full(k, w, h, seed, o);
    return api.tiny && plan.floors[0].reduce((n, c) => n + (OPEN.has(c) ? 1 : 0), 0) < 9 && !plan.floors.slice(1).some((f) => f.some((c) => OPEN.has(c))) ? api.tiny(kind, w, h, rng(seed)) : api.reshape && o && (o.outline || o.dead) ? api.reshape(plan, o.outline, o.dead || 0, seed, k.rock) : plan;
  }
  function full(k, w, h, seed, o) {
    if (!k.rock) return stocked(k, k.make(w, h, rng(seed), o || {}));
    // one more row of rock all round: the rock's edge needs rock behind it
    const p = k.make(w - 2, h - 2, rng(seed), o || {}), q = new Plan(w, h, p.floors.length, p.solid || ROCK), W = p.w;
    p.floors.forEach((c, f) => { for (let y = 0; y < p.h; y++) for (let x = 0; x < W; x++) if (c[y * W + x]) q.set(x + 1, y + 1, c[y * W + x], f); });
    const by = (l) => l.map((t) => Object.assign({}, t, { x: t.x + 1, y: t.y + 1 }));
    q.things = by(p.things); q.links = by(p.links); q.rooms = p.rooms.map(([a, b, c, d, f]) => [a + 1, b + 1, c + 1, d + 1, f || 0]);
    for (const k2 of p.keep) { const f = Math.floor(k2 / (W * p.h)), i = k2 - f * W * p.h; q.keep.add(q.k((i % W) + 1, Math.floor(i / W) + 1, f)); }
    if (p.boss) q.boss = [p.boss[0] + 1, p.boss[1] + 1];
    q.uppers = p.uppers.map((u) => ({ m: u.m, x0: u.x0 + 1, y0: u.y0 + 1 }));
    const cells = (l) => l && l.map((c) => [c[0] + 1, c[1] + 1, c[2], c[3]]);
    q.zones = p.zones.map((t) => Object.assign({}, t, { x0: t.x0 + 1, y0: t.y0 + 1, x1: t.x1 + 1, y1: t.y1 + 1, cells: cells(t.cells) }));
    q.houses = p.houses.map((t) => ({ x0: t.x0 + 1, y0: t.y0 + 1, x1: t.x1 + 1, y1: t.y1 + 1, door: [t.door[0] + 1, t.door[1] + 1, t.door[2] || 0], cells: cells(t.cells) })); q.towns = p.towns.map(([a, b]) => [a + 1, b + 1]); q.notes = p.notes.map(([a, b, t]) => [a + 1, b + 1, t]);
    if (p.entry) { q.entry = [p.entry[0] + 1, p.entry[1] + 1, p.entry[2]]; q.packs = p.packs && Object.assign({}, p.packs, { away: q.entry }); }
    return stocked(k, q);
  }
  /** a dungeon gets monsters too, fewer than a hunt and away from its way in */
  function stocked(k, p) {
    if (k.group === 'Masmorras' && !p.packs) p.packs = { density: 2.4, away: p.entry || [-99, -99, 0] };
    return p;
  }

  const api = { detail, VIEW, blackInView, fillBlack, building, stocked, VOID, FLOOR, ROCK, WALL, DOOR, PATH, WATER, ALT, GARDEN, OPEN, Plan, regions, join, doors, settle, stairs, hole, smooth, EXTRA, THINGS, THEMES, KINDS, make, monstersFor, paintPlan, world, quest };
  root.ForgeGen = api;
  if (typeof module !== 'undefined') module.exports = api;
})(typeof window !== 'undefined' ? window : globalThis);
