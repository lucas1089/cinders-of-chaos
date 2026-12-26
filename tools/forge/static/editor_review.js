/* Cinders Forge map editor, the composition review and the decoration rules (O1116). The review reads a piece of the map the way a mapper
   does (straight edges, crumbs of ground, equal things side by side, bare or crowded floor, dark corners, blocked doors, black in view), and
   each finding has a fix that never closes a way. The rules say which thing lies on which floor, how close and how many.
   Needs editor_core.js and editor_gen.js. Runs in the browser and in node. */
(function (root) {
  'use strict';
  const node = typeof module !== 'undefined', C = node ? require('./editor_core.js') : root.ForgeCore, G = node ? require('./editor_gen.js') : root.ForgeGen;
  const { key, unkey, idOf, N4, N8, rng, noise } = C;

  /** what counts as a fault. `straight`: tiles of one edge in a line; `crumb`: ground patches under this size; the rest per 16 x 16 block */
  const LIMIT = { straight: 5, crumb: 4, bare: 0.02, crowd: 0.4, light: 10, door: 2, block: 16, least: 90 };
  const KINDS = {
    straight: ['Bordas retas', 3], crumb: ['Migalhas de chão', 2], twin: ['Iguais lado a lado', 1], line: ['Três iguais em fila', 1], bare: ['Chão vazio', 4], crowd: ['Decoração demais', 3],
    dark: ['Escuro', 3], door: ['Porta apertada', 5], black: ['Preto à vista', 8],
  };
  const BUILT = /flagstone|tile|slate floor|boardwalk|bridge|marble|plaza|mosaic|block|plate|path|carpet|void|open sky|ford|chasm|cobble$|plank|wood|grate|slabs|paving|floor/;
  const GROWS = /tree|bush|boulder|rock|plant|fern|mushroom|stalag|crystal|grass|reed|flower|stone_pile|jagged|thorn|snowy_stones|ice_stones|bones|gnarls|claw/;

  /** a view of the keys: the ground of each tile, what lies on it, whether one can walk there */
  function look(tx, keys) {
    const cat = tx.cat, set = new Set(keys), memo = new Map();
    const at = (x, y, z) => {
      const k = key(x, y, z); let q = memo.get(k); if (q !== undefined) return q;
      const t = tx.get(x, y, z);
      if (!t || !t[2].length) q = null;
      else {
        const g = cat.groundName(t), things = t[2].filter((i) => !cat.isGround(i) && !cat.borderIds.has(idOf(i)) && !cat.wallOf.has(idOf(i)));
        q = { g, t, things, wall: cat.wallAt(t), walk: cat.walkable(t, true), natural: !!g && !!cat.grounds[g] && !BUILT.test(g), own: !!t[1] || things.some((i) => typeof i === 'object' || cat.fact(i).fc || cat.fact(i).ct) };
      }
      memo.set(k, q); return q;
    };
    return { cat, set, at, forget: (k) => memo.delete(k) };
  }
  const shines = (cat, i) => { const id = idOf(i), l = cat.fact(id).l, d = cat.doodads[G.THINGS.light]; return !!(l && l[0] > 2) || !!(d && d.items.some(([q]) => q === id)) || /torch|candle|ice_light|glow|lamp|brazier/.test(cat.doodadOf.get(id) || ''); };

  /** the straight runs of one kind of edge: [{x, y, z, n, across}] with the tiles (x + i, y) and (x + i, y + 1), or turned */
  function straights(v, keys) {
    const out = [], edge = (x, y, z, across) => {
      const a = v.at(x, y, z), b = across ? v.at(x + 1, y, z) : v.at(x, y + 1, z);
      return a && b && a.g !== b.g && a.natural && b.natural && !a.wall && !b.wall ? a.g + '|' + b.g : null;
    };
    for (const k of keys) {
      const [x, y, z] = unkey(k);
      for (const across of [false, true]) {
        const e = edge(x, y, z, across), px = across ? x : x - 1, py = across ? y - 1 : y;
        if (!e || (v.set.has(key(px, py, z)) && edge(px, py, z, across) === e)) continue;
        let n = 1; while (n < 400 && v.set.has(across ? key(x, y + n, z) : key(x + n, y, z)) && edge(across ? x : x + n, across ? y + n : y, z, across) === e) n++;
        if (n > LIMIT.straight) out.push({ x, y, z, n, across });
      }
    }
    return out;
  }
  /** patches of one ground under LIMIT.crumb tiles, with the ground round them */
  function crumbs(v, keys) {
    const seen = new Set(), out = [];
    for (const k of keys) {
      if (seen.has(k)) continue; const [x, y, z] = unkey(k), me = v.at(x, y, z); if (!me || !me.natural || me.wall) continue;
      const list = [k], mine = new Set(list); let whole = true;
      for (let i = 0; i < list.length && whole; i++) { const [a, b] = unkey(list[i]); for (const [c, d] of N4) { const q = v.at(a + c, b + d, z), n = key(a + c, b + d, z); if (q && q.g === me.g && !mine.has(n)) { mine.add(n); list.push(n); if (list.length >= LIMIT.crumb) { whole = false; break; } } } }
      list.forEach((q) => seen.add(q)); if (!whole || !list.every((q) => v.set.has(q))) continue;
      const near = new Map(); let walkRound = false;
      for (const q of list) { const [a, b] = unkey(q); for (const [c, d] of N4) { const o = v.at(a + c, b + d, z); if (!o || o.g === me.g) continue; if (o.walk) walkRound = true; if (o.natural) near.set(o.g, (near.get(o.g) || 0) + 1); } }
      const best = [...near].sort((p, q) => q[1] - p[1])[0]; if (!best) continue;
      const solid = v.cat.grounds[best[0]].solid || v.cat.water.has(best[0]); if (me.walk && solid && walkRound) continue; // it may be the step between two shores
      if (list.some((q) => { const o = v.at(...unkey(q)); return o.own || o.things.length; })) continue;
      out.push({ keys: list, to: best[0] });
    }
    return out;
  }
  /** things of nature that repeat: the same id beside itself, or three at one step in a line */
  function repeats(v, keys) {
    const twin = [], line = [], ids = (x, y, z) => { const q = v.at(x, y, z); return q && !q.own ? q.things.filter((i) => typeof i === 'number' && GROWS.test(v.cat.doodadOf.get(i) || '')) : []; };
    for (const k of keys) {
      const [x, y, z] = unkey(k);
      for (const id of ids(x, y, z)) {
        if ([[-1, 0], [0, -1], [-1, -1], [1, -1]].some(([a, b]) => ids(x + a, y + b, z).includes(id))) { twin.push([k, id]); continue; }
        if (!v.cat.fact(id).b) continue;
        for (const [a, b] of [[1, 0], [0, 1]]) for (let d = 2; d < 6; d++) if (ids(x - a * d, y - b * d, z).includes(id) && ids(x - a * 2 * d, y - b * 2 * d, z).includes(id)) { line.push([k, id]); d = 9; }
      }
    }
    return { twin, line };
  }
  /** doors with something in the way of the two tiles on either side */
  function tight(v, keys) {
    const out = [];
    for (const k of keys) {
      const [x, y, z] = unkey(k), me = v.at(x, y, z); if (!me || !me.wall || me.wall.kind !== 'door') continue;
      const wall = (a, b) => { const q = v.at(x + a, y + b, z); return !!(q && q.wall); }, way = wall(-1, 0) || wall(1, 0) ? [0, 1] : [1, 0], bad = [];
      for (const s of [-1, 1]) for (let d = 1; d <= LIMIT.door; d++) { const a = x + way[0] * s * d, b = y + way[1] * s * d, q = v.at(a, b, z); if (!q || q.wall || q.own) break; for (const i of q.things) if (typeof i === 'number' && v.cat.fact(i).b) bad.push([key(a, b, z), i]); }
      if (bad.length) out.push({ k, bad });
    }
    return out;
  }
  /** blocks of 16 x 16 natural floor with next to nothing on them, or with something on nearly every tile */
  function shares(v, keys) {
    const by = new Map(), q0 = LIMIT.block;
    for (const k of keys) { const [x, y, z] = unkey(k), me = v.at(x, y, z); if (!me || !me.natural || me.wall || v.cat.water.has(me.g) || v.cat.grounds[me.g].solid) continue; const b = key(Math.floor(x / q0), Math.floor(y / q0), z); let o = by.get(b); if (!o) by.set(b, o = { keys: [], n: 0, z }); o.keys.push(k); if (me.things.length) o.n++; }
    const all = [...by.values()].filter((o) => o.keys.length >= LIMIT.least);
    return { bare: all.filter((o) => o.n / o.keys.length < LIMIT.bare), crowd: all.filter((o) => o.n / o.keys.length > LIMIT.crowd) };
  }
  /** blocks under the ground where a player stands more than LIMIT.light tiles from any light */
  function dark(v, keys) {
    const under = keys.filter((k) => unkey(k)[2] > 7), out = []; if (!under.length) return out;
    const b = C.boxOf(under), m = LIMIT.light, w = b[3] - b[0] + 1 + 2 * m, h = b[4] - b[1] + 1 + 2 * m;
    for (let z = b[2]; z <= b[5]; z++) {
      const lit = new Uint8Array(w * h);
      for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) { const q = v.at(b[0] - m + x, b[1] - m + y, z); if (!q || !q.t[2].some((i) => shines(v.cat, i))) continue; for (let j = Math.max(0, y - m); j <= Math.min(h - 1, y + m); j++) lit.fill(1, j * w + Math.max(0, x - m), j * w + Math.min(w - 1, x + m) + 1); }
      const by = new Map();
      for (const k of under) { const [x, y, z1] = unkey(k); if (z1 !== z || lit[(y - b[1] + m) * w + x - b[0] + m]) continue; const q = v.at(x, y, z); if (!q || !q.walk) continue; const c = key(Math.floor(x / 12), Math.floor(y / 12), z); by.set(c, [...(by.get(c) || []), k]); }
      for (const l of by.values()) if (l.length > 8) out.push(l);
    }
    return out;
  }

  /** reads the keys; returns {rows: [{kind, n, tiles, at: [[x, y, z], ...]}], score, open} */
  function review(tx, keys, only) {
    const v = look(tx, keys), rows = [], want = (k) => !only || only.includes(k), add = (kind, list, tiles) => { if (list.length) rows.push({ kind, n: list.length, tiles, at: list.slice(0, 200) }); };
    if (want('straight')) { const l = straights(v, keys); add('straight', l.map((q) => (q.across ? [q.x, q.y + (q.n >> 1), q.z] : [q.x + (q.n >> 1), q.y, q.z])), l.reduce((a, q) => a + q.n, 0)); }
    if (want('crumb')) { const l = crumbs(v, keys); add('crumb', l.map((q) => unkey(q.keys[0])), l.reduce((a, q) => a + q.keys.length, 0)); }
    if (want('twin') || want('line')) { const q = repeats(v, keys); if (want('twin')) add('twin', q.twin.map((p) => unkey(p[0])), q.twin.length); if (want('line')) add('line', q.line.map((p) => unkey(p[0])), q.line.length); }
    if (want('door')) { const l = tight(v, keys); add('door', l.map((q) => unkey(q.k)), l.length); }
    if (want('bare') || want('crowd')) { const q = shares(v, keys), mid = (o) => unkey(o.keys[o.keys.length >> 1]); if (want('bare')) add('bare', q.bare.map(mid), q.bare.reduce((a, o) => a + o.keys.length, 0)); if (want('crowd')) add('crowd', q.crowd.map(mid), q.crowd.reduce((a, o) => a + o.keys.length, 0)); }
    if (want('dark')) { const l = dark(v, keys); add('dark', l.map((q) => unkey(q[q.length >> 1])), l.reduce((a, q) => a + q.length, 0)); }
    if (want('black')) { let n = 0; const l = []; for (const [z, b] of G.blackInView(tx, keys)) { n += b.n; for (let i = 0; i < b.black.length && l.length < 200; i++) if (b.black[i]) { l.push([b.x0 + (i % b.w), b.y0 + Math.floor(i / b.w), z]); i += 24; } } if (n) rows.push({ kind: 'black', n, tiles: n, at: l }); }
    let open = 0; for (const k of keys) { const q = v.at(...unkey(k)); if (q && q.walk) open++; }
    const lost = rows.reduce((a, q) => a + KINDS[q.kind][1] * Math.min(8, (q.tiles * 60) / Math.max(60, open)), 0);
    return { rows, open, score: Math.max(0, Math.round(100 - lost)) };
  }

  // ---------------------------------------------------------------- the fixes
  const free = (tx, x, y, z) => tx.cat.walkable(tx.get(x, y, z), true);
  /** something solid may stand there: what is open round it stays joined */
  const roomFor = (tx, x, y, z) => { const on = [[0, -1], [1, -1], [1, 0], [1, 1], [0, 1], [-1, 1], [-1, 0], [-1, -1]].map(([a, b]) => free(tx, x + a, y + b, z)); return on.filter((q, i) => q && !on[(i + 1) % 8]).length <= 1; };
  const drop = (tx, k, id) => { const [x, y, z] = unkey(k), t = tx.get(x, y, z), n = t ? t[2].indexOf(id) : -1; if (n < 0) return false; tx.set(x, y, z, [t[0], t[1], t[2].filter((_, i) => i !== n)]); return true; };
  /** runs `change` on a copy laid over the edit and keeps it only when, in the window round `keys`, what was joined stays joined and no
      pocket opens that nothing leads to: the rim of a rock stands on its neighbours, so even eating rock can close a narrow way */
  function safely(tx, keys, change) {
    const sub = new C.Tx(tx, tx.cat), moved = change(sub); if (!moved.length) return [];
    const b = C.boxOf(keys), m = 7, x0 = b[0] - m, y0 = b[1] - m, w = b[3] - b[0] + 1 + 2 * m, h = b[4] - b[1] + 1 + 2 * m, z = b[2];
    const label = (t) => { const g = new Int32Array(w * h); for (let i = 0; i < g.length; i++) g[i] = free(t, x0 + (i % w), y0 + Math.floor(i / w), z) ? -1 : 0; let n = 0; for (let i = 0; i < g.length; i++) { if (g[i] !== -1) continue; g[i] = ++n; const l = [i]; while (l.length) { const c = l.pop(), x = c % w, y = (c - x) / w; for (const [a, d] of N4) if (x + a >= 0 && y + d >= 0 && x + a < w && y + d < h && g[(y + d) * w + x + a] === -1) { g[(y + d) * w + x + a] = n; l.push((y + d) * w + x + a); } } } return g; };
    const old = label(tx), now = label(sub), to = new Map(), led = new Set(), all = new Set();
    for (let i = 0; i < old.length; i++) { if (now[i]) { all.add(now[i]); if (old[i]) { led.add(now[i]); if (!to.has(old[i])) to.set(old[i], now[i]); else if (to.get(old[i]) !== now[i]) return []; } } }
    if (led.size !== all.size || new Set(old.filter(Boolean)).size !== to.size) return [];
    sub.commit(); return moved;
  }
  const FIX = {
    /** bites 2 or 3 wide and 1 or 2 deep along the run; the ground one can walk on takes them from the one that blocks, so no way closes */
    straight(tx, keys, r) {
      const v = look(tx, keys), cat = tx.cat; let n = 0;
      for (const q of straights(v, keys)) {
        const cell = (i, side) => (q.across ? [q.x + side, q.y + i, q.z] : [q.x + i, q.y + side, q.z]), a = v.at(...cell(0, 0)), b = v.at(...cell(0, 1)); if (!a || !b) continue;
        for (let i = r.int(1, 3); i < q.n - 1; i += r.int(4, 6)) {
          const into = a.walk === b.walk ? r.int(0, 1) : a.walk ? 1 : 0, g = into ? a.g : b.g, wide = r.int(2, 3), deep = r() < 0.3 ? 2 : 1, bite = [];
          for (let j = 0; j < wide && i + j < q.n; j++) for (let d = 0; d < (j === 0 || j === wide - 1 ? 1 : deep); d++) {
            const [x, y, z] = cell(i + j, into ? 1 + d : -d), o = v.at(x, y, z), k = key(x, y, z);
            if (!o || o.g === g || !o.natural || o.wall || o.own || o.things.length || !v.set.has(k)) break;
            bite.push(k);
          }
          if (bite.length && safely(tx, bite, (t) => { for (const k of bite) C.setGround(t, ...unkey(k), cat.grounds[g].items, r, true); C.borderize(t, bite); return bite; }).length) { n++; bite.forEach((k) => { v.forget(k); }); }
        }
      }
      return n;
    },
    crumb(tx, keys, r) { let n = 0; for (const q of crumbs(look(tx, keys), keys)) if (safely(tx, q.keys, (t) => { for (const k of q.keys) C.setGround(t, ...unkey(k), tx.cat.grounds[q.to].items, r, true); C.borderize(t, q.keys); return q.keys; }).length) n++; return n; },
    twin(tx, keys, r) { return vary(tx, repeats(look(tx, keys), keys).twin, r); },
    line(tx, keys, r) { return vary(tx, repeats(look(tx, keys), keys).line, r); },
    door(tx, keys) { let n = 0; for (const q of tight(look(tx, keys), keys)) for (const [k, id] of q.bad) if (drop(tx, k, id)) n++; return n; },
    bare(tx, keys, r) { let n = 0; for (const o of shares(look(tx, keys), keys).bare) { try { n += G.detail(tx, o.keys, null, r.int(1, 1e6), 1).things ? 1 : 0; } catch (e) { /* no free floor there */ } } return n; },
    crowd(tx, keys, r) {
      let n = 0; const v = look(tx, keys);
      for (const o of shares(v, keys).crowd) { const full = r.shuffle(o.keys.filter((k) => { const q = v.at(...unkey(k)); return q.things.length && !q.own; })); for (const k of full.slice(0, Math.max(0, o.n - Math.floor(o.keys.length * 0.22)))) for (const i of v.at(...unkey(k)).things) if (typeof i === 'number' && tx.cat.doodadOf.has(i) && drop(tx, k, i)) n++; }
      return n;
    },
    dark(tx, keys, r) {
      const d = tx.cat.doodads[G.THINGS.light], v = look(tx, keys); let n = 0; if (!d) return 0;
      for (const l of dark(v, keys)) {
        const mid = C.boxOf(l), cx = (mid[0] + mid[3]) / 2, cy = (mid[1] + mid[4]) / 2, ok = (k) => { const [x, y, z] = unkey(k), q = v.at(x, y, z); return q.walk && !q.wall && !q.things.length && roomFor(tx, x, y, z); };
        const best = l.filter(ok).map((k) => { const [x, y, z] = unkey(k), side = N4.some(([a, b]) => !free(tx, x + a, y + b, z)); return [Math.hypot(x - cx, y - cy) - (side ? 5 : 0), k]; }).sort((p, q) => p[0] - q[0])[0];
        if (best && C.placeThing(tx, ...unkey(best[1]), C.pick(d.items, r))) n++;
      }
      return n;
    },
    black(tx, keys, r) { return G.fillBlack(tx, keys, 'auto', r.int(1, 1e6)).length; },
  };
  /** another look of the same family, else the thing goes */
  function vary(tx, list, r) {
    let n = 0; const cat = tx.cat;
    for (const [k, id] of list) {
      const [x, y, z] = unkey(k), has = (a, b, q) => { const t = tx.get(x + a, y + b, z); return !!t && t[2].some((i) => idOf(i) === q); }, solid = !!cat.fact(id).b;
      const near = [...N8, ...[2, 3, 4, 5].flatMap((d) => N4.map(([a, b]) => [a * d, b * d]))];
      const other = cat.doodads[cat.doodadOf.get(id)].items.map(([i]) => i).filter((i) => i !== id && !!cat.fact(i).b === solid && !near.some(([a, b]) => has(a, b, i)));
      if (!drop(tx, k, id)) continue; n++;
      if (other.length) C.placeThing(tx, x, y, z, r.pick(other));
    }
    return n;
  }
  /** fixes one kind, or all of them in the order that makes the least new work; returns {kind: count} */
  function fix(tx, keys, kind, seed) {
    const r = rng(seed || 1), done = {}, order = kind ? [kind] : ['black', 'crumb', 'straight', 'crumb', 'door', 'crowd', 'bare', 'twin', 'line', 'dark'];
    for (const k of order) { const n = FIX[k](tx, keys, r); if (n) done[k] = (done[k] || 0) + n; }
    return done;
  }

  // ---------------------------------------------------------------- decoration by rules
  const WAYS = { solto: 'Solto', moita: 'Em moitas', grade: 'Em grade' };
  /** a rule cleaned: on (names of grounds, or ids as text "100-120"; none: any natural floor), items [[id, weight]] or group, way, share (% of the
      floor), most, gap (tiles to anything), same (tiles to the same thing), wall (least tiles to a wall), near (a ground that must be beside) */
  function rule(q) {
    const n = (v, d, a, b) => { const x = Number(v); return Number.isFinite(x) ? Math.max(a, Math.min(b, x)) : d; };
    return { name: String(q.name || 'Regra').slice(0, 60), on: (q.on || []).map(String).slice(0, 30), items: (q.items || []).filter((i) => Number(i[0]) > 99).map(([i, w]) => [Number(i), n(w, 1, 0.01, 100)]).slice(0, 60), group: String(q.group || ''), way: WAYS[q.way] ? q.way : 'solto', share: n(q.share, 5, 0.1, 100), most: n(q.most, 0, 0, 1e5), gap: n(q.gap, 0, 0, 12), same: n(q.same, 2, 0, 30), wall: n(q.wall, 0, 0, 12), near: String(q.near || ''), off: !!q.off };
  }
  /** lays the rules one after the other on the free floor of `keys`; returns [{name, n}]. Nothing solid ever closes a way */
  function byRules(tx, keys, rules, seed) {
    const cat = tx.cat, out = [], laid = new Set(), v = look(tx, keys);
    const base = keys.filter((k) => { const q = v.at(...unkey(k)); return q && q.walk && !q.wall && !q.own && !q.things.length; });
    const hard = (x, y, z) => { const q = v.at(x, y, z); return !!q && (!!q.wall || !!(q.g && cat.grounds[q.g] && cat.grounds[q.g].solid)); };
    rules.map(rule).forEach((q, at) => {
      if (q.off) { out.push({ name: q.name, n: 0 }); return; }
      const r = rng((seed || 1) * 31 + at * 977), items = q.items.length ? q.items : (cat.doodads[q.group] || { items: [] }).items, where = new Map(); if (!items.length) throw new Error(`A regra "${q.name}" não tem itens.`);
      const spans = q.on.filter((s) => /^\d+(-\d+)?$/.test(s)).map((s) => s.split('-').map(Number)).map(([a, b]) => [a, b || a]), names = new Set(q.on.filter((s) => !/^\d+(-\d+)?$/.test(s)));
      const fits = (k) => {
        const [x, y, z] = unkey(k), me = v.at(x, y, z);
        if (q.on.length ? !names.has(me.g) && !spans.some(([a, b]) => me.t[2].some((i) => cat.isGround(i) && idOf(i) >= a && idOf(i) <= b)) : !me.natural || cat.water.has(me.g)) return false;
        if (q.near && !N8.some(([a, b]) => { const o = v.at(x + a, y + b, z); return o && o.g === q.near; })) return false;
        for (let b = -q.wall; b <= q.wall; b++) for (let a = -q.wall; a <= q.wall; a++) if ((a || b) && hard(x + a, y + b, z)) return false;
        return true;
      };
      const spots = base.filter((k) => !laid.has(k) && fits(k)), want = Math.min(q.most || 1e9, Math.max(1, Math.round((spots.length * q.share) / 100))); let n = 0, list = spots;
      if (q.way === 'moita') { const h = r.int(1, 1e6); list = spots.map((k) => { const [x, y] = unkey(k); return [noise(x, y, 6, h) + (r() - 0.5) * 0.12, k]; }).sort((a, b) => b[0] - a[0]).slice(0, Math.max(want * 3, 12)).map((p) => p[1]); }
      if (q.way === 'grade') { const step = Math.max(1, Math.round(Math.sqrt(100 / q.share))), ox = r.int(0, step - 1), oy = r.int(0, step - 1), have = new Set(spots), seen = new Set(); list = []; for (const k of spots) { const [x, y, z] = unkey(k); if ((x + ox) % step || (y + oy) % step) continue; const j = step > 3 ? 1 : 0, p = key(x + r.int(-j, j), y + r.int(-j, j), z), t = have.has(p) ? p : k; if (!seen.has(t)) { seen.add(t); list.push(t); } } } else list = r.shuffle(list.slice());
      const close = (x, y, z, d, id) => { for (let b = -d; b <= d; b++) for (let a = -d; a <= d; a++) { if (!a && !b) continue; const k = key(x + a, y + b, z), i = where.get(k); if (id === undefined ? laid.has(k) || (v.at(x + a, y + b, z) || { things: [] }).things.length : i === id) return true; } return false; };
      for (const k of list) {
        if (n >= want) break; const [x, y, z] = unkey(k); if (q.gap && close(x, y, z, q.gap)) continue;
        const left = items.filter(([i]) => !q.same || !close(x, y, z, q.same, i)); if (!left.length) continue;
        const id = C.pick(left, r); if (cat.fact(id).b && !roomFor(tx, x, y, z)) continue;
        if (C.placeThing(tx, x, y, z, id)) { laid.add(k); where.set(k, id); n++; }
      }
      out.push({ name: q.name, n });
    });
    return out;
  }
  /** a set of rules to start from, made of the decoration kit of a theme */
  function starter(cat, themeKey) {
    const t = G.THEMES[themeKey] || G.THEMES.floresta, kits = cat.raw.kits || {}, own = kits[t.kit] || {}, kit = (own.floor || []).length || (own.centre || []).length ? own : kits.vault || {}, rows = (k, solid) => (kit[k] || []).filter(([g]) => cat.doodads[g] && !/_[hv]$|corner/.test(g) && !!cat.doodads[g].block === solid).map(([g]) => g), on = [...new Set([t.floor, t.garden, t.alt])].filter((g) => cat.grounds[g] && !cat.water.has(g));
    const plain = (g) => g.replace(/_/g, ' '), out = [];
    rows('floor', false).slice(0, 3).forEach((g, i) => out.push(rule({ name: plain(g), group: g, on, way: i ? 'solto' : 'moita', share: [4, 2, 1.5][i], same: 2 })));
    [...new Set([...rows('wall_side', true), ...rows('centre', true)])].slice(0, 3).forEach((g, i) => out.push(rule({ name: plain(g), group: g, on, share: [1.4, 0.8, 0.5][i], gap: 1, same: 5 })));
    return out;
  }

  const api = { LIMIT, KINDS, WAYS, review, fix, rule, byRules, starter };
  if (node) module.exports = api; else root.ForgeReview = api;
})(typeof window !== 'undefined' ? window : globalThis);
