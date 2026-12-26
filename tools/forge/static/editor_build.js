/* Cinders Forge map editor, waterfalls and building models (O1070). Waterfalls: the sets of client pair 116 laid down a cliff that is there,
   or down a rock made for them. Models: buildings drawn on a grid (cells and things on up to 3 floors), checked, turned, laid on the map with
   any theme, and used by the town generators. Pure rules: runs in the browser and in node. */
(function (root) {
  'use strict';
  const node = typeof module !== 'undefined', C = node ? require('./editor_core.js') : root.ForgeCore, G = node ? require('./editor_gen.js') : root.ForgeGen;
  const { rng, noise, key, unkey, idOf, N4, N8 } = C, { VOID, FLOOR, ROCK, WALL, DOOR, PATH, WATER, ALT, GARDEN, Plan } = G;

  // ================================================================ waterfalls
  const MATCH = { gelo: 'glacial', pantano: 'swamp', cripta: 'night', escura: 'night', lava: 'nightglow', ceu: 'nightglow', abismo: 'nightglow', astral: 'nightglow', podre: 'nightglow', infestada: 'swamp' };
  const falls = (cat) => (cat.raw.falls || {}).sets || [];
  const setOf = (cat, k) => falls(cat).find((s) => s.key === k) || falls(cat).find((s) => s.key === (cat.raw.falls || {}).default) || null;
  const setFor = (cat, theme) => setOf(cat, MATCH[theme]);
  const fallIds = (cat) => [...new Set(falls(cat).flatMap((s) => [s.pool, ...['s', 'e'].flatMap((h) => (s[h] ? [...s[h].falls, ...s[h].lips, ...s[h].foams] : []))]))];
  /** (a, b) runs along the face and out from it: heading s looks south, e looks east */
  const spot = (heading, a, b) => (heading === 's' ? [a, b] : [b, a]);
  /** the pieces of one fall. (x, y, z): the last tile of the width on the rock's face, on the lower floor -> [[x, y, z, id, part]] */
  function pieces(set, heading, x, y, z, height) {
    const h = set[heading], w = h.width, [a0, b0] = heading === 's' ? [x, y] : [y, x], out = [], put = (a, b, zz, id, part) => out.push([...spot(heading, a, b), zz, id, part]);
    for (let b = 1; b <= 2; b++) for (let i = 1; i <= w + 1; i++) put(a0 - w + i, b0 + b, z, set.pool, 'pool');
    for (let i = 1; i <= w; i++) put(a0 - w + 1 + i, b0 - 1, z - height, set.pool, 'source');
    for (let k = 0; k < height; k++) {
      // the slant of the fall and the slant of the rock differ: one more column of water behind the next stone closes the gap
      if (h.wide) for (const q of [0, 1]) put(a0 + q, b0, z - k, h.falls[0], 'fall'); else for (let i = 0; i <= w + 1; i++) put(a0 - w + i, b0, z - k, h.falls[i === 0 ? 0 : i <= w ? 1 : w - 1], 'fall');
    }
    h.lips.forEach((id, i) => put(a0 - w + 2 + i, b0, z - height, id, 'lip'));
    if (h.foamWide) put(a0, b0 + 2, z, h.foams[0], 'foam'); else for (let i = 1; i <= w + 1; i++) put(a0 - w + i, b0 + 1, z, h.foams[1], 'foam'); // the first one is open at one end
    return out;
  }
  const rockAt = (tx, x, y, z) => { const n = tx.cat.groundName(tx.get(x, y, z)), g = n && tx.cat.grounds[n]; return !!g && !!g.solid && !tx.cat.water.has(n); };
  const bareAt = (tx, x, y, z) => { const t = tx.get(x, y, z); return !t || !t[2].length; };
  /** a tile a fall may take: no wall, house, stair, teleport or door on it */
  const plainAt = (tx, x, y, z) => { const t = tx.get(x, y, z); return !t || (!t[1] && !tx.cat.wallAt(t) && !t[2].some((i) => typeof i === 'object' || tx.cat.fact(idOf(i)).fc || [tx.cat.pieces.stairs_up_n, tx.cat.pieces.stairs_up_w, tx.cat.pieces.hole, tx.cat.pieces.ladder].includes(idOf(i)))); };
  /** can a fall of this set stand with its face at (x, y, z)? -> {x, y, z, heading, height, roof} or {why}. roof: nothing is up there yet */
  function site(tx, set, heading, x, y, z, max) {
    const h = set[heading]; if (!h) return { why: `${set.pt} não tem queda para o ${heading === 's' ? 'sul' : 'leste'}.` };
    const w = h.width, [a0, b0] = heading === 's' ? [x, y] : [y, x], at = (a, b) => spot(heading, a, b);
    for (let a = a0 - w + (h.wide ? 1 : 0); a <= a0 + 1; a++) for (const b of [0, -1]) if (!rockAt(tx, ...at(a, b0 + b), z)) return { why: 'Precisa de um trecho reto de rocha.' };
    if (!rockAt(tx, ...at(a0 + 2, b0), z)) return { why: 'Precisa de um trecho reto de rocha.' };
    for (let i = 1; i <= w + 1; i++) for (const b of [1, 2]) { const p = at(a0 - w + i, b0 + b); if (rockAt(tx, ...p, z) || bareAt(tx, ...p, z)) return { why: 'Precisa de chão ao pé da rocha.' }; if (!plainAt(tx, ...p, z)) return { why: 'Há algo construído ao pé da rocha.' }; }
    const least = z > 7 ? 8 : 0;
    for (let k = 1; k <= (max || 4) && z - k >= least; k++) {
      const row = (b) => Array.from({ length: w }, (_, i) => at(a0 - w + 2 + i, b0 + b));
      if (row(1).some((p) => !bareAt(tx, ...p, z - k))) return { why: 'Há um piso na frente da queda, no andar de cima.' };
      const back = row(-1); if (back.every((p) => rockAt(tx, ...p, z - k))) continue; // the cliff goes on up
      if (![...back, ...row(0)].every((p) => plainAt(tx, ...p, z - k))) return { why: 'Há algo construído no topo.' };
      if (back.some((p) => rockAt(tx, ...p, z - k))) return { why: 'O topo precisa estar livre na largura toda.' };
      return { x, y, z, heading, height: k, roof: back.some((p) => bareAt(tx, ...p, z - k)) };
    }
    return { why: z > 7 && z - 1 < least ? 'Uma queda não passa do subsolo para a superfície.' : 'A rocha é mais alta que 4 andares.' };
  }
  /** the site nearest to a point; heading 's', 'e' or '' for both */
  function near(tx, set, heading, x, y, z, far, max) {
    let best = null, why = '';
    for (let q = 0; q <= far && !best; q++) for (let b = -q; b <= q; b++) for (let a = -q; a <= q; a++) {
      if (Math.max(Math.abs(a), Math.abs(b)) !== q) continue;
      for (const h of heading ? [heading] : ['s', 'e']) { if (!set[h]) continue; const s = site(tx, set, h, x + a, y + b, z, max), d = Math.hypot(a, b) + (h === 'e' ? 0.2 : 0); if (s.why) { if (!q) why = why || s.why; } else if (!best || d < best.d) best = Object.assign(s, { d }); }
    }
    return best || { why: why || 'Nenhum penhasco perto.' };
  }
  const poolName = (cat, set) => cat.groundOf.get(set.pool);
  /** lays a fall at a site. o: {lake 0..8, spring, top: ground of a new top}. Returns {keys, height} or {why} */
  function lay(tx, set, s, o, seed) {
    const cat = tx.cat, opt = o || {}, r = rng((seed || 1) + 5), keys = new Set(), h = set[s.heading], w = h.width, [a0, b0] = s.heading === 's' ? [s.x, s.y] : [s.y, s.x], at = (a, b) => spot(s.heading, a, b), up = s.z - s.height;
    const ground = (x, y, z, name, clear) => { if (C.setGround(tx, x, y, z, cat.grounds[name].items, r, clear)) keys.add(key(x, y, z)); };
    const rock = cat.groundName(tx.get(s.x, s.y, s.z)), pool = poolName(cat, set), list = pieces(set, s.heading, s.x, s.y, s.z, s.height);
    // the top: what stands behind the edge goes on to it; with no top yet, a ledge of three rows
    const behind = tx.get(...at(a0, b0 - 1), up), top = (behind && behind[2].length && cat.grounds[cat.groundName(behind)] ? cat.groundName(behind) : 0) || opt.top || 'cinders thick lush grass';
    for (let i = 1; i <= w; i++) for (let b = 0; b <= (s.roof ? 3 : 1); b++) { const p = at(a0 - w + 1 + i, b0 - b); if (bareAt(tx, ...p, up) && (b < 2 || rockAt(tx, ...p, up + 1))) ground(...p, up, top); }
    for (let k = 1; k < s.height; k++) for (let i = 0; i <= w; i++) { const p = at(a0 - w + 1 + i, b0); if (!rockAt(tx, ...p, s.z - k)) ground(...p, s.z - k, rock, true); }
    // the lake: a soft blob from the foot, over open ground only, never cutting a way in two
    const wet = new Set(list.filter((p) => p[4] === 'pool').map((p) => key(p[0], p[1], p[2]))), cx = a0 - (w - 1) / 2, swim = cat.walkable([0, 0, [set.pool]]);
    const lake = (q) => { const out = new Set(wet); for (let b = 1; b <= q * 1.5 + 1; b++) for (let a = Math.floor(cx - q * 1.5); a <= cx + q * 1.5 + 1; a++) { const [x, y] = at(a, b0 + b), t = tx.get(x, y, s.z); if (Math.hypot((a - cx) / (q * 1.25), (b - q * 0.5) / q) + (noise(x, y, 4, seed || 1) - 0.5) * 0.5 < 1 && t && t[2].length && !rockAt(tx, x, y, s.z) && plainAt(tx, x, y, s.z)) out.add(key(x, y, s.z)); } for (let i = 0; i < 3; i++) for (const k of [...out]) { const [x, y, z] = unkey(k); if (!wet.has(k) && [[1, 0], [-1, 0], [0, 1], [0, -1]].filter(([p, v]) => out.has(key(x + p, y + v, z))).length < 2) out.delete(k); } return linked(out, wet); }; // no spike of one tile
    let area = wet; for (let q = Math.min(9, opt.lake || 0); q >= 1; q--) { const l = lake(q); if (swim || !cuts(tx, l)) { area = l; break; } }
    if (area === wet && !swim && cuts(tx, wet)) return { why: 'A poça fecharia a passagem.' };
    for (const k of area) ground(...unkey(k), pool, true);
    if (opt.spring !== false) { const sp = list.filter((p) => p[4] === 'source').flatMap((p) => { const a = s.heading === 's' ? p[0] : p[1]; return [0, 1, 2].map((b) => at(a, b0 - b)).filter((q, b) => !bareAt(tx, ...q, up) && (b < 2 || (!rockAt(tx, ...q, up) && plainAt(tx, ...q, up)))).map((q) => key(...q, up)); }); if (swim || !cuts(tx, new Set(sp))) for (const k of sp) ground(...unkey(k), pool, true); }
    C.borderize(tx, [...keys], { replaceManual: false });
    // the rock's face is drawn by the edge pieces in front of it, one tile further along at its foot: where the water falls they make room
    const bare = (x, y, z) => { const t = tx.get(x, y, z); if (t) tx.set(x, y, z, [t[0], t[1], t[2].filter((i) => !cat.borderIds.has(idOf(i)) || !cat.solidEdge.has(idOf(i)))]); };
    for (let i = 2; i <= w + 1; i++) { bare(...at(a0 - w + i, b0 + 1), s.z); keys.add(key(...at(a0 - w + i, b0 + 1), s.z)); }
    for (const [x, y, z, id, part] of list) { if (part === 'pool' || part === 'source') continue; const t = tx.get(x, y, z); if (!t) continue; tx.set(x, y, z, [t[0], t[1], [...t[2].filter((i) => part === 'foam' || cat.isGround(i) || (part === 'fall' && !cat.borderIds.has(idOf(i)))), id]]); keys.add(key(x, y, z)); }
    return { keys: [...keys], height: s.height };
  }
  /** the part of `area` that hangs together with `from` */
  function linked(area, from) { const seen = new Set(from), todo = [...from]; while (todo.length) { const [x, y, z] = unkey(todo.pop()); for (const [a, b] of N4) { const k = key(x + a, y + b, z); if (area.has(k) && !seen.has(k)) { seen.add(k); todo.push(k); } } } return seen; }
  /** would closing these tiles part ground that hangs together now? Looked at in the box round them */
  function cuts(tx, area) {
    const b = C.boxOf([...area]), z = b[2], m = 6, seen = new Set(), free = (x, y) => x >= b[0] - m && x <= b[3] + m && y >= b[1] - m && y <= b[4] + m && !area.has(key(x, y, z)) && tx.cat.walkable(tx.get(x, y, z), true), rim = new Map();
    const flood = (x0, y0, ok, mark) => { const todo = [[x0, y0]]; mark(x0, y0); while (todo.length) { const [x, y] = todo.pop(); for (const [a, c] of N8) if (ok(x + a, y + c)) { mark(x + a, y + c); todo.push([x + a, y + c]); } } };
    let n = 0; for (let y = b[1] - 1; y <= b[4] + 1; y++) for (let x = b[0] - 1; x <= b[3] + 1; x++) if (free(x, y) && !seen.has(key(x, y, z))) { n++; flood(x, y, (p, q) => free(p, q) && !seen.has(key(p, q, z)), (p, q) => { seen.add(key(p, q, z)); rim.set(key(p, q, z), n); }); }
    if (n < 2) return false;
    // parts that were apart before stay apart: only parts joined through the area count
    const open = (x, y) => (x >= b[0] - m && x <= b[3] + m && y >= b[1] - m && y <= b[4] + m) && tx.cat.walkable(tx.get(x, y, z), true), was = new Map(); let c = 0;
    for (const k of rim.keys()) if (!was.has(k)) { c++; const [x, y] = unkey(k); flood(x, y, (p, q) => open(p, q) && !was.has(key(p, q, z)), (p, q) => was.set(key(p, q, z), c)); }
    const pair = new Map(); for (const [k, v] of rim) { const q = was.get(k); if (!pair.has(q)) pair.set(q, new Set()); pair.get(q).add(v); }
    return [...pair.values()].some((s) => s.size > 1);
  }
  /** a rock with a fall on open ground: its face at (x, y, z), `height` floors up. Returns {keys, height} or {why} */
  function raise(tx, set, heading, x, y, z, height, theme, o, seed) {
    const cat = tx.cat, th = G.THEMES[theme] || G.THEMES.floresta, rock = cat.grounds[th.rock].solid && !cat.water.has(th.rock) && th.rock !== 'cinders ruined heaven open sky' ? th.rock : 'mountain', h = set[heading], r = rng((seed || 1) + 3), s = (seed || 1) % 9973, keys = [];
    if (!h) return { why: `${set.pt} não tem queda para o ${heading === 's' ? 'sul' : 'leste'}.` };
    if (z - height < (z > 7 ? 8 : 0)) return { why: 'Não há andares bastantes acima.' };
    const w = h.width, [a0, b0] = heading === 's' ? [x, y] : [y, x], cx = a0 - (w - 1) / 2, wide = w / 2 + 3 + height * 1.6, deep = 5 + height * 2;
    const inside = (a, b, k) => { const d = b0 - b; if (d < 0) return false; if (a >= a0 - w && a <= a0 + 2 && d <= 3) return true; return Math.hypot((a - cx - 0.5) / (wide - k), (d - 1) / (deep - k)) + (noise(a, b, 4, s) - 0.5) * 0.35 < 1 && (k === 0 || d >= k); };
    const cells = (k) => { const out = []; for (let b = b0 - Math.ceil(deep) - 2; b <= b0; b++) for (let a = Math.floor(cx - wide) - 2; a <= cx + wide + 2; a++) if (inside(a, b, k)) out.push(spot(heading, a, b)); return out; };
    for (let k = 0; k <= height; k++) for (const [p, q] of cells(k)) if (!plainAt(tx, p, q, z - k) || (k && !bareAt(tx, p, q, z - k))) return { why: k ? 'Há algo no andar de cima.' : 'Há algo construído aqui.' };
    for (let k = 0; k < height; k++) for (const [p, q] of cells(k)) if (C.setGround(tx, p, q, z - k, cat.grounds[rock].items, r, true)) keys.push(key(p, q, z - k));
    const top = cat.grounds[(o || {}).top] ? o.top : th.garden, up = new Set(cells(height).map((p) => p.join()));
    for (const [p, q] of cells(height)) { const face = heading === 's' ? q === b0 : p === b0; if (!face && C.setGround(tx, p, q, z - height, cat.grounds[top].items, r, true)) keys.push(key(p, q, z - height)); }
    for (let i = 1; i <= w; i++) for (const b of [1, 2]) { const p = spot(heading, a0 - w + i, b0 + b); if (bareAt(tx, ...p, z)) { C.setGround(tx, ...p, z, cat.grounds[th.garden].items, r); keys.push(key(...p, z)); } }
    C.borderize(tx, keys, { replaceManual: false });
    const at = site(tx, set, heading, x, y, z, 4); if (at.why) return at;
    const got = lay(tx, set, at, o, seed); return got.why || !up.size ? got : { keys: [...new Set([...keys, ...got.keys])], height: got.height };
  }
  /** many falls along the cliffs of an area, spread out */
  function scatter(tx, set, keys, count, o, seed) {
    const r = rng(seed || 1), done = [], out = new Set(); let tried = 0;
    for (const k of r.shuffle(keys.slice())) { if (done.length >= count || tried++ > 60000) break; const [x, y, z] = unkey(k); if (done.some((d) => d[2] === z && Math.hypot(d[0] - x, d[1] - y) < (o.gap || 9)) || !rockAt(tx, x, y, z)) continue; for (const h of o.heading ? [o.heading] : ['s', 'e']) { if (!set[h]) continue; const s = site(tx, set, h, x, y, z, 4); if (s.why) continue; const got = lay(tx, set, s, o, seed + done.length); if (got.why) continue; got.keys.forEach((q) => out.add(q)); done.push([x, y, z]); break; } }
    return { keys: [...out], count: done.length };
  }
  // the generators ask for falls in their plan: {x, y, f, heading, lake}; the nearest cliff takes it
  G.layFalls = (tx, plan, x0, y0, z0, theme, seed) => {
    const set = setFor(tx.cat, theme); let n = 0; if (!set) return [];
    const out = []; plan.falls.forEach((q, i) => { const s = near(tx, set, q.heading || 's', x0 + q.x, y0 + q.y, z0 + q.f, 5, 4); if (s.why) return; const got = lay(tx, set, s, { lake: q.lake || 0, top: G.THEMES[theme].garden }, seed + i); if (!got.why) { n++; out.push(...got.keys); } }); plan.fallsLaid = n; return out;
  };

  // ---- generators with falls: a rock on the north side, its top a floor up, stairs beside the water
  const L = 'Terreno', def = (k, group, label, make, o) => { G.KINDS[k] = Object.assign({ group, label, make }, o); };
  function valley(w, h, r, n, high) {
    const p = new Plan(w, h, high + 1, VOID), s = r.int(1, 1e6), base = high, at = Array.from({ length: n }, (_, i) => Math.round((w * (i + 0.5)) / n) + r.int(-1, 1)), line = Math.max(9 + high, Math.round(h * 0.45));
    const face = (x) => { let y = line + Math.round((noise(x, 3, 7, s) - 0.5) * Math.min(8, h * 0.18)); for (const a of at) if (Math.abs(x - a) <= 4) y = line + (a % 3) - 1; return y; };
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) p.set(x, y, y <= face(x) ? ROCK : GARDEN, base);
    for (let x = 0; x < w; x++) for (let y = 0; y < h; y++) if (p.get(x, y, base) === GARDEN && (x < 1 || x > w - 2 || y > h - 2)) p.set(x, y, ROCK, base);
    // floors above: the rock drawn in by one tile a floor, except at the falls; the topmost is the meadow
    for (let k = 1; k <= high; k++) for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) { const f = Math.min(face(x), face(x - 1), face(x + 1)), fall = at.some((a) => Math.abs(x - a) <= 3), rim = f - 2 - (fall ? 0 : k - 1); if (y <= rim && x > 0 && x < w - 1) p.set(x, y, k === high ? GARDEN : ROCK, base - k); }
    for (const a of at) p.falls.push({ x: a, y: line - 2, f: base, heading: 's', lake: r.int(3, 4) });
    // a brook on the meadow to each edge, and the way up
    if (high === 1) { const x = at.length > 1 ? Math.round((at[0] + at[1]) / 2) : Math.min(w - 5, at[0] + 8), y = face(x) - 1; for (let b = 1; b < 5; b++) for (const a of [-1, 0, 1]) if (p.get(x + a, y + b, base) === ROCK) p.set(x + a, y + b, GARDEN, base); G.stairs(p, x, y, base); for (const a of [-1, 0, 1]) for (const b of [-1, -2]) p.set(x + a, y + b, GARDEN, 0); }
    else for (let k = 0; k < high; k++) { const x = Math.max(4, at[0] - 9), y = line - 4 - 3 * k; for (let b = 1; b < (k ? 3 : 9); b++) for (const a of [0, 1]) if (p.get(x + a, y + b, base - k) === ROCK) p.set(x + a, y + b, FLOOR, base - k); G.stairs(p, x, y, base - k); if (k + 1 < high) for (const b of [-1, -2]) for (const a of [0, 1]) p.set(x + a, y + b, FLOOR, base - k - 1); }
    p.noRing = false; p.entry = [w >> 1, h - 3, base]; p.packs = { density: 2.5, away: p.entry };
    return p;
  }
  def('cachoeira', L, 'Cachoeira e lago', (w, h, r) => valley(w, h, r, 1, 1), { up: 1, min: 26 });
  def('vale_cachoeiras', L, 'Vale das cachoeiras', (w, h, r) => valley(w, h, r, Math.max(2, Math.min(5, Math.round(w / 18))), 1), { up: 1, min: 38 });

  // ================================================================ building models
  const SIGN = { ' ': VOID, '.': FLOOR, '#': WALL, '+': DOOR, ':': PATH, '~': WATER, ',': ALT, '"': GARDEN }, CHARS = Object.keys(SIGN), OF = Object.fromEntries(CHARS.map((c) => [SIGN[c], c]));
  const CELLS = [['.', 'Piso'], ['#', 'Parede'], ['+', 'Porta'], [',', 'Piso de destaque'], [':', 'Caminho'], ['"', 'Jardim'], ['~', 'Água'], [' ', 'Vazio']];
  const KIND = { house: 'Casa', shop: 'Loja', depot: 'Depot', temple: 'Templo', other: 'Outro prédio' };
  const THING = { stairs: 'Escada para cima', locker: 'Armário de depot', counter_h: 'Balcão deitado', counter_v: 'Balcão em pé', shelf_h: 'Estante deitada', shelf_v: 'Estante em pé', light: 'Luz', altar: 'Altar', statue: 'Estátua', pillar: 'Pilar', throne: 'Trono', chest: 'Baú', mesa: 'Mesa', banco: 'Banco', forno: 'Forno', bigorna: 'Bigorna', fogueira: 'Fogueira', fonte: 'Fonte', poste: 'Poste', bandeira: 'Bandeira', feno: 'Feno', abobora: 'Abóbora', jaula: 'Jaula', sign: 'Placa' };
  const TURN = { counter_h: 'counter_v', counter_v: 'counter_h', shelf_h: 'shelf_v', shelf_v: 'shelf_h' }, MAX = 60, LEVELS = 3;
  /** a model that is safe to use, or an error in the reader's words */
  function norm(m) {
    if (!m || typeof m !== 'object' || !Array.isArray(m.floors) || !m.floors.length || m.floors.length > LEVELS) throw new Error('Este modelo não tem andares válidos.');
    const w = Math.floor(Number(m.w)), h = Math.floor(Number(m.h)); if (!(w >= 3 && h >= 3 && w <= MAX && h <= MAX)) throw new Error(`Um modelo tem de 3 x 3 a ${MAX} x ${MAX} tiles.`);
    const floors = m.floors.map((f) => ({
      rows: Array.from({ length: h }, (_, y) => Array.from({ length: w }, (_q, x) => { const c = String((f.rows || [])[y] || '')[x]; return c in SIGN ? c : ' '; }).join('')),
      things: (Array.isArray(f.things) ? f.things : []).filter((t) => Array.isArray(t) && Number.isInteger(t[0]) && Number.isInteger(t[1]) && t[0] >= 0 && t[1] >= 0 && t[0] < w && t[1] < h && (Object.prototype.hasOwnProperty.call(THING, t[2]) || (Number.isInteger(t[2]) && t[2] >= 100 && t[2] <= 65535))).slice(0, 1500).map((t) => [t[0], t[1], t[2]]) }));
    const out = { key: String(m.key || '').slice(0, 40), name: String(m.name || 'Sem nome').slice(0, 60), kind: KIND[m.kind] ? m.kind : 'other', w, h, floors, towns: m.towns === true };
    if (Array.isArray(m.town) && m.town.length === 2 && m.town.every(Number.isInteger) && m.town[0] >= 0 && m.town[1] >= 0 && m.town[0] < w && m.town[1] < h) out.town = [m.town[0], m.town[1]];
    return out;
  }
  const blank = (w, h, kind) => norm({ name: 'Novo prédio', kind: kind || 'house', w, h, floors: [{ rows: Array.from({ length: h }, (_, y) => Array.from({ length: w }, (_q, x) => (x === 0 || y === 0 || x === w - 1 || y === h - 1 ? '#' : '.')).join('')), things: [] }] });
  const cell = (m, x, y, f) => ((m.floors[f || 0] || { rows: [] }).rows[y] || '')[x] || ' ';
  function put(m, x, y, f, c) { if (x < 0 || y < 0 || x >= m.w || y >= m.h || !(c in SIGN)) return; const rows = m.floors[f].rows; rows[y] = rows[y].slice(0, x) + c + rows[y].slice(x + 1); if (c === ' ' || c === '#') m.floors[f].things = m.floors[f].things.filter((t) => t[0] !== x || t[1] !== y); }
  /** a new size; what no longer fits is cut off */
  const resize = (m, w, h) => norm(Object.assign({}, m, { w, h }));
  const move = (m, w, h, at, turn) => { const floors = m.floors.map((f) => { const g = Array.from({ length: h }, () => new Array(w).fill(' ')); f.rows.forEach((row, y) => { for (let x = 0; x < m.w; x++) { const [a, b] = at(x, y); g[b][a] = row[x]; } }); return { rows: g.map((q) => q.join('')), things: f.things.map(([x, y, t]) => [...at(x, y), turn && TURN[t] ? TURN[t] : t]) }; }); return norm(Object.assign({}, m, { w, h, floors, town: m.town ? at(...m.town) : undefined })); };
  const rotate = (m) => move(m, m.h, m.w, (x, y) => [m.h - 1 - y, x], true), mirror = (m) => move(m, m.w, m.h, (x, y) => [m.w - 1 - x, y]);
  /** the cells of a model in a plan with its corner at (x0, y0); `top` is the plan floor of the model's highest floor */
  function stamp(p, x0, y0, m, top) {
    const last = m.floors.length - 1, one = !top && p.floors.length <= last, cells = []; if (one) p.uppers.push({ m, x0, y0 });
    m.floors.forEach((f, i) => {
      if (one && i) return; const pf = one ? 0 : (top || 0) + last - i;
      f.rows.forEach((row, y) => { for (let x = 0; x < m.w; x++) { const v = SIGN[row[x]]; if (v) { p.set(x0 + x, y0 + y, v, pf); cells.push([x0 + x, y0 + y, pf, v]); } } });
      for (const [x, y, t] of f.things) if (t === 'stairs') { if (!one && i < last) G.stairs(p, x0 + x, y0 + y, pf); } else { p.things.push({ x: x0 + x, y: y0 + y, f: pf, what: t, force: true }); p.keep.add(p.k(x0 + x, y0 + y, pf)); }
    });
    const base = one ? 0 : (top || 0) + last, door = doorOf(m), roof = cells.filter((c) => c[3] !== GARDEN && c[3] !== PATH && c[3] !== WATER);
    if (m.kind === 'house' && door) p.houses.push({ x0, y0, x1: x0 + m.w - 1, y1: y0 + m.h - 1, door: [x0 + door[2], y0 + door[3], base], cells: roof });
    if (m.kind === 'temple' || m.kind === 'depot') p.zones.push({ x0, y0, x1: x0 + m.w - 1, y1: y0 + m.h - 1, flag: 1, cells: roof });
    return { town: m.town ? [x0 + m.town[0], y0 + m.town[1], base] : null, door: door ? [x0 + door[2], y0 + door[3]] : null };
  }
  /** a town plan of one floor with the upper floors of its models over it, as a plan of more floors: the ground floor is the lowest.
      A model whose ground floor was cut (one more door is no cut) stays without them; none above floor 0 and none from under the ground */
  G.lifted = (p, z0) => {
    const whole = (u) => u.m.floors[0].rows.every((row, y) => [...row].every((c, x) => !SIGN[c] || p.get(u.x0 + x, u.y0 + y) === SIGN[c] || (c === '#' && p.get(u.x0 + x, u.y0 + y) === DOOR)));
    const list = z0 > 7 || p.floors.length > 1 ? [] : p.uppers.filter((u) => u.m.floors.length - 1 <= z0 && whole(u)), up = Math.max(0, ...list.map((u) => u.m.floors.length - 1));
    if (!up) return p;
    const q = Object.assign(new Plan(p.w, p.h, up + 1, VOID), { noRing: p.noRing, edge: p.edge, exact: p.exact, solid: p.solid, entry: p.entry, boss: p.boss, notes: p.notes, falls: p.falls.map((t) => Object.assign({}, t, { f: (t.f || 0) + up })), ground: up });
    q.floors[up] = p.floors[0].slice(); q.packs = p.packs && Object.assign({}, p.packs, { away: [p.packs.away[0], p.packs.away[1], (p.packs.away[2] || 0) + up] });
    q.things = p.things.map((t) => Object.assign({}, t, { f: (t.f || 0) + up })); for (const k of p.keep) q.keep.add(k + up * p.w * p.h);
    q.rooms = p.rooms.map(([a, b, c, d, f]) => [a, b, c, d, (f || 0) + up]); q.towns = p.towns.map(([x, y, f]) => [x, y, (f || 0) + up]);
    const cells = (l) => l && l.map((c) => [c[0], c[1], c[2] + up, c[3]]); q.zones = p.zones.map((t) => Object.assign({}, t, { cells: cells(t.cells) })); q.houses = p.houses.map((t) => Object.assign({}, t, { door: [t.door[0], t.door[1], (t.door[2] || 0) + up], cells: cells(t.cells) }));
    for (const { m, x0, y0 } of list) {
      const own = []; m.floors.slice(1).forEach((f, i) => f.rows.forEach((row, y) => { for (let x = 0; x < m.w; x++) { const v = SIGN[row[x]]; if (v) { q.set(x0 + x, y0 + y, v, up - i - 1); if (v !== GARDEN && v !== PATH && v !== WATER) own.push([x0 + x, y0 + y, up - i - 1, v]); } } }));
      m.floors.forEach((f, i) => { for (const [x, y, t] of f.things) if (t === 'stairs') { if (i < m.floors.length - 1) G.stairs(q, x0 + x, y0 + y, up - i); } else if (i) { q.things.push({ x: x0 + x, y: y0 + y, f: up - i, what: t, force: true }); q.keep.add(q.k(x0 + x, y0 + y, up - i)); } });
      for (const t of [...q.houses, ...q.zones]) if (t.cells && t.x0 === x0 && t.y0 === y0) t.cells = t.cells.concat(own);
    }
    return q;
  };
  /** how many floors the models of the towns go up, for the page to load them first */
  G.modelsUp = () => Math.max(0, ...(G.models || []).map((m) => m.floors.length - 1));
  const OUT = (m, x, y) => x < 0 || y < 0 || x >= m.w || y >= m.h || cell(m, x, y) === ' ' || '":'.includes(cell(m, x, y));
  /** the front door: [x, y, outside x, outside y], a south one first */
  function doorOf(m) { for (const [a, b] of [[0, 1], [1, 0], [-1, 0], [0, -1]]) for (let y = m.h - 1; y >= 0; y--) for (let x = 0; x < m.w; x++) if (cell(m, x, y) === '+' && OUT(m, x + a, y + b)) return [x, y, x + a, y + b]; return null; }
  const toPlan = (m) => { const p = new Plan(m.w, m.h, m.floors.length, VOID), at = stamp(p, 0, 0, m, 0); p.exact = true; if (at.town) p.towns.push(at.town); return p; };
  /** the model on the map: its ground floor on floor z. Returns what paintPlan returns */
  const place = (tx, m, x, y, z, theme, seed) => G.paintPlan(tx, toPlan(m), x, y, z - m.floors.length + 1, theme, seed || 1, { decor: 0, spawns: false });
  /** what is wrong with a model: [{bad, text, at: [x, y, floor]}]; bad ones keep it off the map */
  function check(m, cat) {
    const out = [], say = (bad, text, at) => out.push({ bad, text, at }), walls = m.floors[0].rows.some((q) => q.includes('#')), door = doorOf(m), z = 7;
    if (!m.floors[0].rows.some((q) => /[^ ]/.test(q))) { say(true, 'O térreo está vazio.'); return out; }
    if (walls && !door) say(true, 'Falta uma porta para fora no térreo.');
    m.floors.forEach((f, i) => {
      if (i && !m.floors[i - 1].things.some((t) => t[2] === 'stairs')) say(true, `Nenhuma escada leva ao ${i}º andar.`);
      for (const [x, y, t] of f.things) {
        const c = cell(m, x, y, i); if (' #'.includes(c)) say(false, `${nameOf(t)} está ${c === '#' ? 'na parede' : 'fora do piso'}.`, [x, y, i]);
        if (t !== 'stairs') continue;
        if (!m.floors[i + 1]) say(true, 'A escada não tem andar acima.', [x, y, i]);
        else { if (' #~'.includes(cell(m, x, y - 1, i + 1))) say(true, 'A escada chega em parede ou vazio: deixe piso ao norte dela no andar de cima.', [x, y, i]); if (' #~'.includes(cell(m, x, y + 1, i))) say(true, 'A escada precisa de piso ao sul dela.', [x, y, i]); }
      }
      if (i) for (let y = 0; y < m.h; y++) for (let x = 0; x < m.w; x++) if ('.,:"+'.includes(cell(m, x, y, i)) && N4.some(([a, b]) => cell(m, x + a, y + b, i) === ' ')) { say(false, 'O andar de cima tem piso sem parede na beira.', [x, y, i]); y = m.h; break; }
    });
    const has = (t) => m.floors.some((f) => f.things.some((q) => q[2] === t || (t === 'counter' && /^counter/.test(q[2]))));
    if (m.kind === 'depot' && !has('locker')) say(true, 'Um depot precisa de armários.');
    if (m.kind === 'temple' && !m.town) say(true, 'Marque onde o jogador nasce no templo.');
    if (m.town && !'.,:"'.includes(cell(m, ...m.town))) say(true, 'O ponto de nascimento está fora do piso.', [...m.town, 0]);
    if (m.kind === 'shop' && !has('counter')) say(false, 'A loja está sem balcão.');
    if (cat && !out.some((q) => q.bad)) { // walked for real: painted on an empty map, from the front door in and up the stairs
      const w = new C.World(), tx = new C.Tx(w, cat); C.paintGround(tx, C.rectKeys(98, 98, 101 + m.w, 101 + m.h, z), 'cinders thick lush grass', {}, rng(1)); place(tx, m, 100, 100, z, 'pedra', 1);
      const seen = new Set([key(98, 98, z)]), todo = [...seen], go = (k) => { if (!seen.has(k)) { seen.add(k); todo.push(k); } }, up = new Map(); m.floors.forEach((f, i) => { for (const [x, y, t] of f.things) if (t === 'stairs') { up.set(key(100 + x, 100 + y, z - i), key(100 + x, 99 + y, z - i - 1)); up.set(key(100 + x, 100 + y, z - i - 1), key(100 + x, 101 + y, z - i)); } });
      while (todo.length) { const [x, y, q] = unkey(todo.pop()); for (const [a, b] of N8) { const k = key(x + a, y + b, q); if (up.has(k)) go(up.get(k)); else if (tx.cat.walkable(tx.get(x + a, y + b, q), true)) go(k); } }
      if (m.town && !seen.has(key(100 + m.town[0], 100 + m.town[1], z))) say(true, 'Não dá para sair de onde o jogador nasce.', [...m.town, 0]);
      m.floors.forEach((f, i) => { let n = 0, first = null; for (let y = 0; y < m.h; y++) for (let x = 0; x < m.w; x++) { const k = key(100 + x, 100 + y, z - i); if ('.,+'.includes(cell(m, x, y, i)) && !up.has(k) && tx.cat.walkable(tx.get(100 + x, 100 + y, z - i), true) && !seen.has(k)) { n++; first = first || [x, y, i]; } } if (n && m.kind !== 'shop') say(false, `${n} ${n > 1 ? 'pisos que ninguém alcança' : 'piso que ninguém alcança'}.`, first); for (const [x, y, t] of f.things) if (t === 'locker' && !N8.some(([a, b]) => seen.has(key(100 + x + a, 100 + y + b, z - i)))) say(false, 'Um armário que ninguém alcança.', [x, y, i]); });
    }
    return out;
  }
  const nameOf = (t) => THING[t] || `Item ${t}`;
  /** a model read from the map: walls, doors, water and floors by what stands there, the loose things by their id. keys: one ground floor area */
  function capture(get, cat, keys, name) {
    const b = C.boxOf(keys), w = b[3] - b[0] + 1, h = b[4] - b[1] + 1, z = b[5], area = new Set(keys.map((k) => { const p = unkey(k); return p[0] + ',' + p[1]; })), pc = cat.pieces, back = Object.fromEntries(['counter_h', 'counter_v', 'shelf_h', 'shelf_v', 'sign', 'chest'].map((k) => [pc[k], k])); (pc.lockers || []).forEach((i) => { back[i] = 'locker'; });
    if (w > MAX || h > MAX) throw new Error(`A área passa de ${MAX} x ${MAX} tiles.`);
    const floors = [], main = new Map(); let house = 0, pz = 0, lockers = 0;
    const each = (i, fn) => { for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) { const t = area.has(`${b[0] + x},${b[1] + y}`) ? get(b[0] + x, b[1] + y, z - i) : null; fn(x, y, t); } };
    each(0, (x, y, t) => { const n = t && cat.groundName(t); if (n && !cat.wallAt(t)) main.set(n, (main.get(n) || 0) + 1); });
    const usual = [...main].sort((a, c) => c[1] - a[1]).map((q) => q[0]).filter((n) => !cat.water.has(n))[0];
    for (let i = 0; i < LEVELS && z - i >= 0; i++) {
      const rows = Array.from({ length: h }, () => new Array(w).fill(' ')), things = []; let n = 0;
      each(i, (x, y, t) => {
        if (!t || !t[2].length) return; const g = cat.groundName(t), wall = cat.wallAt(t); n++;
        rows[y][x] = wall ? (wall.kind === 'door' ? '+' : '#') : g && cat.water.has(g) ? '~' : /grass|loam|snow|sand/.test(g || '') && !i ? '"' : g === usual || i || !g ? '.' : ',';
        if (t[1]) house++; if (t[0] & 1) pz++;
        for (const it of t[2]) { const id = idOf(it); if (cat.isGround(it) || cat.borderIds.has(id) || cat.wallOf.has(id)) continue; const what = id === pc.stairs_up_n ? 'stairs' : back[id] || id; if (id === pc.ladder || id === pc.hole) continue; if (what === 'locker') lockers++; things.push([x, y, what]); }
      });
      if (i && !floors[i - 1].things.some((q) => q[2] === 'stairs')) break; if (i && !n) break;
      floors.push({ rows: rows.map((q) => q.join('')), things });
    }
    return norm({ name: name || 'Prédio do mapa', kind: lockers ? 'depot' : house ? 'house' : pz ? 'temple' : 'other', w, h, floors });
  }
  /** the town generators ask here before they draw a building of their own: a model of that kind that fits the lot, turned so its door looks
      south. G.models is set by the page to the models the owner wants in towns; nobody set: every building is drawn as before */
  G.fromModel = (p, x0, y0, x1, y1, kind, r) => {
    const list = (G.models || []).filter((m) => m.kind === kind), W = x1 - x0 + 1, H = y1 - y0 + 1, fits = [];
    for (const m of list) { let q = m; for (let t = 0; t < 4; t++) { const d = doorOf(q); if (q.w <= W && q.h <= H && d && d[3] === d[1] + 1 && d[1] === lowest(q)) { fits.push(q); G.modelsFit.add(m.key || m.name); break; } q = rotate(q); } }
    for (const m of list) G.modelsTry.set(m.key || m.name, m.name); if (!fits.length) return null; const big = Math.max(...fits.map((m) => m.w * m.h)), m = r.pick(fits.filter((q) => q.w * q.h >= big * 0.55)), x = x0 + ((W - m.w) >> 1), y = y1 - m.h + 1;
    return stamp(p, x, y, m, 0);
  };
  /** the models a town asked for and those a lot took, since the page last cleared them */
  G.modelsTry = new Map(); G.modelsFit = new Set();
  G.modelsLeft = () => [...G.modelsTry].filter(([k]) => !G.modelsFit.has(k)).map(([, n]) => n);
  /** the lot the largest of those models needs with its door to the south, [0, 0] with none */
  G.modelLot = () => { const out = [0, 0]; for (const m of G.models || []) { let q = m; for (let t = 0; t < 4; t++) { const d = doorOf(q); if (d && d[3] === d[1] + 1 && d[1] === lowest(q)) { out[0] = Math.max(out[0], q.w); out[1] = Math.max(out[1], q.h); break; } q = rotate(q); } } return out; };
  const lowest = (m) => { for (let y = m.h - 1; y >= 0; y--) if (/[#+]/.test(m.floors[0].rows[y])) return y; return m.h - 1; };

  // ---- ready models, ours; '1'..'9' and letters stand for things
  const T = { L: 'locker', c: 'counter_h', C: 'counter_v', e: 'shelf_h', E: 'shelf_v', l: 'light', a: 'altar', s: 'statue', p: 'pillar', t: 'throne', b: 'chest', m: 'mesa', n: 'banco', f: 'forno', g: 'bigorna', o: 'fogueira', F: 'fonte', B: 'bandeira', h: 'feno', S: 'stairs' };
  const draw = (k, name, kind, floors, town) => { const w = Math.max(...floors.flat().map((q) => q.length)); return norm({ key: k, name, kind, w, h: floors[0].length, town, floors: floors.map((rows) => ({ rows: rows.map((q) => q.replace(/[A-Za-z]/g, '.')), things: rows.flatMap((q, y) => [...q].map((c, x) => [x, y, T[c]]).filter((t) => t[2])) })) }); };
  const READY = [
    draw('casa_simples', 'Casa simples', 'house', [['#######', '#e.l.b#', '#.....#', '#..m..#', '#.....#', '###+###']]),
    draw('casa_l', 'Casa em L', 'house', [['#########', '#e.l#..b#', '#...#...#', '#...+...#', '#...#####', '#.m.#', '#...#', '##+##']]),
    draw('sobrado', 'Sobrado', 'house', [['#########', '#e.l....#', '#......S#', '#..m....#', '#.......#', '####+####'], ['#########', '#b......#', '#.......#', '#.e.....#', '#......l#', '#########']]),
    draw('casa_patio', 'Casa com pátio', 'house', [['###########', '#e.l#.b..l#', '#...+.....#', '#...###+###', '#...#"""""#', '#.m.+""F""#', '#...#"""""#', '##+########']]),
    draw('loja_balcao', 'Loja com balcão', 'shop', [['#########', '#eee.eee#', '#.......#', '#ccccccc#', '#.......#', '#l.....l#', '####+####']]),
    draw('loja_dupla', 'Loja com depósito', 'shop', [['###########', '#eeeee#b.b#', '#.....+...#', '#ccccc#hh.#', '#.....#####', '#l...l#', '###+###']]),
    draw('ferraria', 'Ferraria', 'shop', [['##########', '#f.g..e.E#', '#.......E#', '#cccccc..#', '#........#', '#l......l#', '####+#####']]),
    draw('depot_pequeno', 'Depot pequeno', 'depot', [['###########', '#LLL.l.LLL#', '#.........#', '#.........#', '#L.......L#', '#L...l...L#', '#####+#####']]),
    draw('depot_grande', 'Depot com mezanino', 'depot', [['###############', '#LLLLL.l.LLLLL#', '#.............#', '#.LL.......LL.#', '#.LL...S...LL.#', '#.............#', '#l...........l#', '#######+#######'], ['###############', '#LLLLLL.LLLLLL#', '#.............#', '#.............#', '#.....p.p.....#', '#LLLLLL.LLLLLL#', '#.............#', '###############']]),
    draw('templo_pequeno', 'Templo pequeno', 'temple', [['###########', '#s.l.a.l.s#', '#...,,,...#', '#p..,,,..p#', '#...,,,...#', '#p..,,,..p#', '#....,....#', '#####+#####']], [5, 4]),
    draw('templo_cruz', 'Templo em cruz', 'temple', [['    #######', '    #l.a.l#', '    #.,,,.#', '#####.,,,.#####', '#s...p,,,p...s#', '#....,,,,,....#', '#s...p,,,p...s#', '#####.,,,.#####', '    #..,..#', '    ###+###']], [7, 5]),
    draw('taverna', 'Taverna com quartos', 'other', [['#############', '#eee.f..#...#', '#.......+..S#', '#cccccc.#...#', '#.......#####', '#.m..m..m..l#', '#nn..nn.nn..#', '#...........#', '######+######'], ['#############', '#b..#b..#...#', '#...#...#...#', '#.l.#.l.#...#', '##+###+##...#', '#..........l#', '#...........#', '#############']]),
    draw('casa_guilda', 'Casa de guilda', 'other', [['#############', '#B...ltl...B#', '#...,,,,,...#', '#p..,,,,,..p#', '#.m.,,,,,.m.#', '#...,,,,,...#', '#p.m,,,,,m.p#', '#...,,,,,...#', '######+######']]),
    draw('praca', 'Praça com fonte', 'other', [['""""":"""""', '"l""":"""l"', '""":::::"""', '""::,,,::""', '""::,F,::""', '""::,,,::""', '""":::::"""', '"l""":"""l"', '""""":"""""']]),
  ];
  const api = { falls, setOf, setFor, fallIds, pieces, site, near, lay, raise, scatter, SIGN, CELLS, KIND, THING, READY, MAX, LEVELS, norm, blank, cell, put, resize, rotate, mirror, stamp, doorOf, toPlan, place, check, capture, nameOf };
  if (node) module.exports = api; else root.ForgeBuild = api;
})(typeof window !== 'undefined' ? window : globalThis);
