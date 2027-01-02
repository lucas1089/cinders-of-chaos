/* Cinders Forge map editor, fights and hunts by level (O1068): the shapes of boss_mechanics_core.lua (held equal by data/boss_shape_vectors.json),
   the check of an arena, spawns between two levels, season decoration and the snippets for the server. No page here: runs in node too. */
(function (root) {
  'use strict';
  const node = typeof module !== 'undefined', C = node ? require('./editor_core.js') : root.ForgeCore, { rng, key, N4, N8 } = C, floor = Math.floor;

  // ---------------------------------------------------------------- the shapes, as the server draws them
  const footprint = (p, size) => { const s = Math.max(1, size || 1); return { x1: p.x - s + 1, y1: p.y - s + 1, x2: p.x, y2: p.y }; };
  const off = (v, a, b) => (v < a ? a - v : v > b ? v - b : 0);
  const distBody = (x, y, b) => Math.sqrt(off(x, b.x1, b.x2) ** 2 + off(y, b.y1, b.y2) ** 2);
  const dist = (x, y, p) => Math.sqrt((x - p.x) ** 2 + (y - p.y) ** 2);
  const direction = (a, b) => { const dx = b.x - a.x, dy = b.y - a.y; if (!dx && !dy) return [0, 1]; return Math.abs(dx) > Math.abs(dy) ? [dx > 0 ? 1 : -1, 0] : [0, dy > 0 ? 1 : -1]; };
  function aimFrom(body, b0, target) {
    const t = target || { x: b0.x, y: b0.y + 1 }, inside = t.x >= body.x1 && t.x <= body.x2 && t.y >= body.y1 && t.y <= body.y2;
    if (!inside || (body.x1 === body.x2 && body.y1 === body.y2)) return [...direction(b0, t), body];
    const [dx, dy] = direction({ x: (body.x1 + body.x2) / 2, y: (body.y1 + body.y2) / 2 }, t), b = Object.assign({}, body);
    if (dx > 0) b.x2 = t.x - 1; else if (dx < 0) b.x1 = t.x + 1; else if (dy > 0) b.y2 = t.y - 1; else b.y1 = t.y + 1;
    return [dx, dy, b];
  }
  const alongSide = (x, y, b, dx, dy) => (dx ? [dx > 0 ? x - b.x2 : b.x1 - x, off(y, b.y1, b.y2)] : [dy > 0 ? y - b.y2 : b.y1 - y, off(x, b.x1, b.x2)]);
  function scaleShape(spec, size) {
    const bonus = floor((Math.max(1, size || 1) - 1) / 2), out = Object.assign({}, spec);
    if (bonus > 0 && !spec.fixedSize) for (const k of ['radius', 'length', 'spread', 'outer', 'inner', 'halfWidth']) if (typeof out[k] === 'number' && !(k === 'radius' && (spec.kind === 'marks' || spec.kind === 'puddles'))) out[k] += bonus;
    return out;
  }
  // shots that walk (walkshot_core.lua, O1352): the tiles of the true line, a wall ends it or turns it back
  const WAYS = [[0, -1], [1, -1], [1, 0], [1, 1], [0, 1], [-1, 1], [-1, 0], [-1, -1]];
  function shotLanes(P, ctx, body, b0) {
    const lanes = [], seen = new Set(), count = Math.max(1, Math.min(12, P.count || 1)), most = Math.min(P.onPlayers === undefined ? 1 : P.onPlayers, count), fit = (v, a, b) => Math.max(a, Math.min(b, v));
    for (const t of [ctx.target, ...(ctx.players || [])]) {
      if (!t || lanes.length >= most || seen.has(key(t.x, t.y, 0))) continue;
      seen.add(key(t.x, t.y, 0)); const x = fit(t.x, body.x1, body.x2), y = fit(t.y, body.y1, body.y2);
      if (x === t.x && y === t.y) { const [dx, dy] = aimFrom(body, b0, t); lanes.push([x - dx, y - dy, dx, dy]); } else lanes.push([x, y, t.x - x, t.y - y]);
    }
    const rest = Math.min(8, count - lanes.length), from = rest === 8 ? 1 : rest > 0 ? ctx.rand(1, 8) : 0;
    for (let i = 0; i < rest; i++) { const [dx, dy] = WAYS[(from - 1 + i * floor(8 / rest)) % 8]; lanes.push([dx > 0 ? body.x2 : dx < 0 ? body.x1 : b0.x, dy > 0 ? body.y2 : dy < 0 ? body.y1 : b0.y, dx, dy]); }
    return lanes;
  }
  /** every tile the shot covers, as 'x,y'; open(x, y) is the floor */
  function shotTiles([x, y, dx, dy], P, open, out) {
    let ex = 0, ey = 0, bounce = P.bounce || 0; const half = Math.min(6, P.halfWidth || 0);
    const next = () => { const ax = Math.abs(dx), ay = Math.abs(dy), m = Math.max(ax, ay); let mx = 0, my = 0; ex += ax; ey += ay; if (2 * ex >= m) { ex -= m; mx = Math.sign(dx); } if (2 * ey >= m) { ey -= m; my = Math.sign(dy); } return [mx, my]; };
    const free = (mx, my) => open(x + mx, y + my) && (!mx || !my || open(x + mx, y) || open(x, y + my));
    for (let n = Math.min(40, P.length || 40); n > 0 && (dx || dy); n--) {
      let [mx, my] = next();
      if (!free(mx, my)) {
        if (bounce-- <= 0) return; let bx = mx && !open(x + mx, y), by = my && !open(x, y + my); if (!bx && !by) bx = by = true;
        if (bx) dx = -dx; if (by) dy = -dy; ex = ey = 0; [mx, my] = next(); if (!free(mx, my)) return;
      }
      x += mx; y += my; out.add(x + ',' + y); const across = Math.abs(dx) >= Math.abs(dy);
      for (const s of [-1, 1]) for (let o = 1; o <= half; o++) { const a = x + (across ? 0 : s * o), b = y + (across ? s * o : 0); if (!open(a, b)) break; out.add(a + ',' + b); }
    }
  }
  /** the tiles [{x, y}] of `ctx.list` a telegraph marks. ctx: list, rect, boss, size, target, players, rand(a, b) */
  function shape(P, ctx) {
    const list = ctx.list, rect = ctx.rect, b0 = ctx.boss, body = footprint(b0, ctx.size), rand = ctx.rand, some = (fn) => list.filter((t) => fn(t.x, t.y)), t = ctx.target || b0, players = ctx.players || [];
    switch (P.kind) {
      case 'cone': case 'line': {
        const [dx, dy, from] = aimFrom(body, b0, ctx.target), len = P.kind === 'cone' ? P.length : P.length || 99;
        return some((x, y) => { const [a, s] = alongSide(x, y, from, dx, dy); return a >= 1 && a <= len && s <= (P.kind === 'cone' ? Math.max(1, floor((P.spread * a) / P.length + 0.5)) : P.halfWidth || 0); });
      }
      case 'ring': return some((x, y) => { const d = distBody(x, y, body); return d >= P.inner && d <= P.outer; });
      case 'circle': return some((x, y) => (P.at === 'target' && ctx.target ? dist(x, y, ctx.target) : distBody(x, y, body)) <= P.radius);
      case 'follow': return some((x, y) => dist(x, y, t) <= P.radius);
      case 'marks': return some((x, y) => players.some((p) => dist(x, y, p) <= P.radius));
      case 'puddles': {
        let n = (P.count || 3) + floor((P.perPlayer || 0) * players.length); if (P.maxCount) n = Math.min(n, P.maxCount);
        const c = players.slice(0, P.onPlayers || 0); while (c.length < n && list.length) c.push(list[rand(1, list.length) - 1]);
        return some((x, y) => c.some((p) => dist(x, y, p) <= (P.radius || 1)));
      }
      case 'cross': { const hw = P.halfWidth === undefined ? 1 : P.halfWidth; return some((x, y) => off(x, body.x1, body.x2) <= hw || off(y, body.y1, body.y2) <= hw); }
      case 'half': { const s = rand(1, 4); return some((x, y) => (s === 1 ? y < body.y1 : s === 3 ? y > body.y2 : s === 2 ? x > body.x2 : x < body.x1)); }
      case 'lines': { const rows = new Set(), cols = new Set(); for (let i = 0; i < (P.count || 3); i++) if (rand(1, 2) === 1) rows.add(rand(rect.y1, rect.y2)); else cols.add(rand(rect.x1, rect.x2)); return some((x, y) => rows.has(y) || cols.has(x)); }
      case 'eye': { const m = (P.safe || 2) + 1, x = rand(rect.x1 + m, rect.x2 - m), s = { x, y: rand(rect.y1 + m, rect.y2 - m) }; return some((a, b) => dist(a, b, s) > P.safe); }
      case 'shot': { const set = new Set(list.map((q) => q.x + ',' + q.y)), out = new Set(); for (const l of shotLanes(P, ctx, body, b0)) shotTiles(l, P, (x, y) => set.has(x + ',' + y), out); return some((x, y) => out.has(x + ',' + y)); }
      default: return [];
    }
  }
  const warnMs = (spec, difficulty, fair) => { const lo = Math.max(1500, fair.minWarnMs || 1500), hi = fair.maxWarnMs || 3000, d = Math.max(0, Math.min(1, difficulty || 0)); return Math.max(lo, Math.min(hi, floor((spec.warnMs || floor(hi - (hi - lo) * d + 0.5)) / 100 + 0.5) * 100)); };
  const stepMs = (fair, level) => fair.steps[Math.min(fair.steps.length - 1, Math.max(0, Math.round((level || 300) / 50)))];

  // ---------------------------------------------------------------- the ground of a fight
  /** the tiles of the fight: walkable, in reach of the boss, at most `radius` away. get(x, y, z) gives a tile */
  function ground(get, cat, pos, radius) {
    const { x: X, y: Y, z } = pos, seen = new Map(), todo = [[X, Y]], rect = { x1: X, y1: Y, x2: X, y2: Y };
    seen.set(X + ',' + Y, { x: X, y: Y });
    for (const [x, y] of todo) for (const [a, b] of N8) { const i = x + a, j = y + b, k = i + ',' + j; if (Math.abs(i - X) > radius || Math.abs(j - Y) > radius || seen.has(k) || !cat.walkable(get(i, j, z))) continue; seen.set(k, { x: i, y: j }); todo.push([i, j]); rect.x1 = Math.min(rect.x1, i); rect.x2 = Math.max(rect.x2, i); rect.y1 = Math.min(rect.y1, j); rect.y2 = Math.max(rect.y2, j); }
    return { set: seen, list: [...seen.values()], rect };
  }
  /** ms to the nearest unmarked tile, or null when none is reached in time */
  function escape(g, marked, from, budget, step) {
    if (!marked.has(from.x + ',' + from.y)) return 0;
    const seen = new Set([from.x + ',' + from.y]); let edge = [from];
    for (let ms = step; ms <= budget; ms += step) { const next = []; for (const p of edge) for (const [a, b] of N8) { const k = (p.x + a) + ',' + (p.y + b), t = g.set.get(k); if (!t || seen.has(k)) continue; if (!marked.has(k)) return ms; seen.add(k); next.push(t); } if (!next.length) return null; edge = next; }
    return null;
  }
  /** checks the place of a fight. Rows: [state 'ok' | 'aviso' | 'erro', text] and the numbers of every attack */
  function check(get, cat, pos, boss, fair, o) {
    const r = rng((o && o.seed) || 7), g = ground(get, cat, pos, boss.radius), rows = [], hits = [], say = (s, t) => rows.push([s, t]), full = (2 * boss.radius + 1) ** 2, share = g.list.length / full, body = footprint(pos, boss.size);
    const inBody = g.list.filter((t) => distBody(t.x, t.y, body) === 0).length;
    if (!cat.walkable(get(pos.x, pos.y, pos.z))) say('erro', 'O tile do chefe não se anda: ele não nasce aqui.');
    if (share < 0.3) say('erro', `Arena apertada: ${g.list.length} tiles livres em um raio de ${boss.radius}.`); else if (share < 0.5) say('aviso', `Arena pequena: ${Math.round(share * 100)}% do raio de ${boss.radius} é livre.`); else say('ok', `Espaço bom: ${g.list.length} tiles livres em um raio de ${boss.radius}.`);
    if (inBody < boss.size ** 2) say('aviso', `O corpo ocupa ${boss.size} x ${boss.size} e parte dele fica sobre a parede.`);
    const pz = g.list.filter((t) => get(t.x, t.y, pos.z)[0] & 1).length; if (pz > g.list.length * 0.1) say('erro', `${pz} tiles da luta são zona de proteção: o jogador descansa no meio da luta.`); else if (pz) say('ok', 'Há um canto protegido na entrada.');
    const step = stepMs(fair, boss.refLevel), rand = (a, b) => (b === undefined ? r.int(1, a) : r.int(Math.min(a, b), Math.max(a, b)));
    for (const spec0 of boss.telegraphs) {
      const spec = scaleShape(spec0, boss.size), warn = warnMs(spec, boss.difficulty, fair), budget = Math.max(0, warn - boss.reactionMs); let safe = 0, seen = 0, marks = 0;
      for (let n = 0; n < 24; n++) { const free = g.list.filter((t) => distBody(t.x, t.y, body) > 0), players = Array.from({ length: 5 }, () => free[r.int(0, Math.max(0, free.length - 1))] || pos), m = shape(spec, { list: g.list, rect: g.rect, boss: pos, size: boss.size, target: players[0], players, rand }), set = new Set(m.map((t) => t.x + ',' + t.y)); marks += m.length; for (const p of players) { seen++; if (escape(g, set, p, budget, step) !== null) safe++; } }
      const q = seen ? safe / seen : 1; hits.push({ key: spec.key, label: spec.label, kind: spec.kind, warn, safe: q, tiles: Math.round(marks / 24) });
      if (q < 0.8) say('aviso', `${spec.label}: só ${Math.round(q * 100)}% dos jogadores saem a tempo aqui. O servidor abre um bolso seguro, mas a sala ajuda pouco.`);
    }
    if (boss.telegraphs.length && hits.every((q) => q.safe >= 0.8)) say('ok', 'Dá tempo de sair de todos os golpes marcados.');
    const need = Math.max(0, ...(boss.adds || []).map((a) => (a.count || 1))); if (need && g.list.length < 40 + need * 9) say('aviso', `Os ajudantes (${need}) lotam a sala.`);
    const others = ((o && o.spawns) || []).filter((s) => s.z === pos.z && Math.hypot(s.x - pos.x, s.y - pos.y) <= boss.radius + s.r && !(s.x === pos.x && s.y === pos.y)); if (others.length) say('aviso', `${others.length} grupos de monstros nascem dentro da luta.`);
    if ((boss.timed || []).some((t) => t.kind === 'los')) say('ok', 'O golpe em linha de visão traz os próprios pilares do servidor; deixe os quatro cantos livres.');
    return { rows, hits, ground: g, step, worst: rows.some((q) => q[0] === 'erro') ? 'erro' : rows.some((q) => q[0] === 'aviso') ? 'aviso' : 'ok' };
  }
  /** the smallest square room where the whole fight fits, its walls and the way in included */
  const roomFor = (boss, kind) => { const n = Math.round((2 * boss.radius + 5) * ((kind && kind.room) || 1)); return [n, n + 4]; }; // a star needs its middle as wide as the fight

  // ---------------------------------------------------------------- spawns between two levels
  /** the hunt monsters round a level, nearest first; `only` (names) and `not` narrow them */
  function near(cat, level, o) {
    const opt = o || {}, only = opt.only && opt.only.length ? new Set(opt.only.map((n) => n.toLowerCase())) : null, not = new Set((opt.not || []).map((n) => n.toLowerCase()));
    const rows = cat.creatures.filter((c) => !c.boss && !c.npc && c.level > 0 && (!only || only.has(c.name.toLowerCase())) && !not.has(c.name.toLowerCase())).sort((a, b) => Math.abs(a.level - level) - Math.abs(b.level - level) || (a.name < b.name ? -1 : 1));
    const span = Math.max(4, level * 0.1), hit = rows.filter((c) => Math.abs(c.level - level) <= span);
    return hit.length >= 2 ? hit : rows.slice(0, 3);
  }
  const ORDERS = { entrada: 'Mais fortes longe da entrada', centro: 'Mais fortes no centro', leste: 'Mais fortes a leste', sul: 'Mais fortes ao sul', igual: 'Misturados por igual' };
  /** packs over `keys` with levels from `from` to `to`. o: from, to, order, density (per 100 tiles), pack [a, b], gap, species, only, not, secs, radius, entry [x, y], seed */
  function levelSpawns(get, cat, keys, o) {
    const r = rng(o.seed || 1), cells = new Map(), low = Math.min(o.from, o.to), high = Math.max(o.from, o.to), out = [], names = new Map();
    for (const k of keys) { const [x, y, z] = C.unkey(k), t = get(x, y, z); if (t && !(t[0] & 1) && !t[1] && cat.walkable(t)) cells.set(k, [x, y, z]); }
    if (!cells.size) return { spawns: [], count: 0, names: [], exp: 0, tiles: 0 };
    const b = C.boxOf([...cells.keys()]), at = new Map(); let far = 1;
    if (o.order === 'entrada') {
      let start = null; if (o.entry) { let d = Infinity; for (const [k, c] of cells) { const q = Math.hypot(c[0] - o.entry[0], c[1] - o.entry[1]); if (q < d) { d = q; start = k; } } }
      const list = [start || [...cells.keys()].sort((p, q) => cells.get(q)[1] - cells.get(p)[1])[0]]; at.set(list[0], 0);
      for (const k of list) { const [x, y, z] = cells.get(k); for (const [a, c] of N8) { const q = key(x + a, y + c, z); if (cells.has(q) && !at.has(q)) { at.set(q, at.get(k) + 1); far = Math.max(far, at.get(k) + 1); list.push(q); } } }
    }
    const share = (k, [x, y]) => (o.order === 'entrada' ? (at.has(k) ? at.get(k) / far : 1) : o.order === 'centro' ? 1 - Math.min(1, Math.hypot((x - (b[0] + b[3]) / 2) / ((b[3] - b[0]) / 2 + 1), (y - (b[1] + b[4]) / 2) / ((b[4] - b[1]) / 2 + 1))) : o.order === 'leste' ? (x - b[0]) / Math.max(1, b[3] - b[0]) : o.order === 'sul' ? (y - b[1]) / Math.max(1, b[4] - b[1]) : r());
    const kinds = Math.max(1, Math.min(6, o.species || 3)), bands = high - low < 6 || high < low * 1.15 ? 1 : Math.min(6, Math.max(2, Math.round(Math.log(high / Math.max(1, low)) * 5)));
    const band = (n) => { if (!names.has(n)) { const lv = bands === 1 ? (low + high) / 2 : low * (high / Math.max(1, low)) ** (n / (bands - 1)), l = near(cat, lv, o), pick = r.shuffle(l.slice(0, Math.max(kinds, 7))).slice(0, kinds); names.set(n, pick); } return names.get(n); };
    const used = new Map(), gap = o.gap || 7, close = (x, y, z) => { for (let q = -1; q < 2; q++) for (let p = -1; p < 2; p++) if ((used.get(`${floor(x / gap) + p},${floor(y / gap) + q},${z}`) || []).some((c) => Math.hypot(c[0] - x, c[1] - y) < gap)) return true; return false; };
    const want = Math.max(1, Math.round((cells.size / 100) * (o.density === undefined ? 3.2 : o.density))), [pa, pb] = o.pack || [2, 4]; let count = 0, exp = 0, sum = 0;
    for (const k of r.shuffle([...cells.keys()])) {
      if (count >= want) break;
      const c = cells.get(k), [x, y, z] = c; if (close(x, y, z) || (o.order === 'entrada' && at.has(k) && at.get(k) < 4 && cells.size > 90)) continue;
      const list = band(bands === 1 ? 0 : Math.max(0, Math.min(bands - 1, Math.round(share(k, c) * (bands - 1))))), m = [], size = Math.min(want - count, r.int(pa, Math.max(pa, pb))); if (!list.length) break;
      for (const [a, d] of [[0, 0], ...r.shuffle(N8.slice())]) { if (m.length >= size) break; if (!cells.has(key(x + a, y + d, z))) continue; const who = r.pick(list); m.push([who.name, a, d, o.secs || 60, 0, 2]); exp += who.exp || 0; sum += who.level; }
      const cell = `${floor(x / gap)},${floor(y / gap)},${z}`; used.set(cell, (used.get(cell) || []).concat([[x, y]])); count += m.length; out.push({ x, y, z, r: o.radius || 3, m });
    }
    const all = [...new Set([...names].sort((p, q) => p[0] - q[0]).flatMap(([, l]) => l.map((c) => c.name)))].filter((n) => out.some((s) => s.m.some((q) => q[0] === n)));
    return { spawns: out, count, names: all, exp, tiles: cells.size, level: count ? sum / count : 0, hour: count ? (exp * 3600) / (o.secs || 60) : 0 };
  }

  // ---------------------------------------------------------------- decoration of a season, on and off in one step
  /** kind -> [weight, plan thing]; the ids come from editor_gen.js THINGS and EXTRA. `near`: beside a wall */
  const DRESS = {
    natal: { label: 'Natal', say: 'Árvores, presentes e neve de enfeite.', things: [[5, 'presente'], [2, 'arvorenatal']] }, carnaval: { label: 'Carnaval', say: 'Balões e bandeiras.', things: [[6, 'balao'], [2, 'bandeira']] }, pascoa: { label: 'Páscoa', say: 'Ovos e flores.', things: [[2, 'ovo'], [6, 'flor'], [2, 'arbusto']] },
    colheita: { label: 'Colheita sombria', say: 'Abóboras, feno e árvores secas.', things: [[6, 'abobora'], [3, 'feno'], [2, 'arvoremorta']] }, aniversario: { label: 'Aniversário', say: 'Balões, flores e postes.', things: [[6, 'balao'], [2, 'poste'], [3, 'flor']] }, brasas: { label: 'Temporada das Cinzas', say: 'Braseiros, entulho e ossos.', things: [[3, 'light'], [4, 'entulho'], [2, 'ossos']] },
  };
  const idsOf = (G, cat, what) => (G.EXTRA[what] ? G.EXTRA[what][0] : ((cat.doodads[G.THINGS[what]] || {}).items || []).map((q) => q[0]));
  /** true when something solid at (x, y) would cut the ground round it in two */
  const closes = (get, cat, x, y, z) => { const on = [[0, -1], [1, -1], [1, 0], [1, 1], [0, 1], [-1, 1], [-1, 0], [-1, -1]].map(([a, b]) => cat.walkable(get(x + a, y + b, z), true)); return on.filter((v, i) => v && !on[(i + 1) % 8]).length > 1; };
  function dress(tx, G, keys, kind, seed, amount) {
    const r = rng(seed), cat = tx.cat, d = DRESS[kind], bag = d.things.flatMap(([w, t]) => Array(w).fill(t)), get = (x, y, z) => tx.get(x, y, z), used = new Set(); let n = 0;
    for (const k of r.shuffle(keys.slice())) {
      const [x, y, z] = C.unkey(k), t = get(x, y, z); if (n >= keys.length * 0.05 * (amount || 1)) break;
      if (!t || !cat.walkable(t) || t[2].length > 2 || t[2].some((i) => typeof i === 'object') || N8.some(([a, b]) => used.has(key(x + a, y + b, z)))) continue;
      const ids = idsOf(G, cat, r.pick(bag)).filter((i) => !(cat.facts.get(i) || {}).unk); if (!ids.length) continue; const id = r.pick(ids);
      if (cat.fact(id).b && (closes(get, cat, x, y, z) || N4.some(([a, b]) => { const q = get(x + a, y + b, z); return q && q[2].some((i) => (cat.wallOf.get(C.idOf(i)) || {}).kind === 'door'); }))) continue;
      if (C.placeThing(tx, x, y, z, id)) { used.add(k); n++; }
    }
    return n;
  }
  function undress(tx, G, keys, kind) {
    const ids = new Set(DRESS[kind].things.flatMap(([, w]) => idsOf(G, tx.cat, w))); let n = 0;
    for (const k of keys) { const [x, y, z] = C.unkey(k), t = tx.get(x, y, z); if (!t) continue; const left = t[2].filter((i) => !ids.has(i)); if (left.length < t[2].length) { n += t[2].length - left.length; tx.set(x, y, z, [t[0], t[1], left]); } }
    return n;
  }

  // ---------------------------------------------------------------- the calendar
  const easter = (y) => { const a = y % 19, b = floor(y / 100), c = y % 100, d = b >> 2, e = b % 4, g = floor((8 * b + 13) / 25), h = (19 * a + b - d - g + 15) % 30, i = c >> 2, k = c % 4, l = (32 + 2 * e + 2 * i - h - k) % 7, m = floor((a + 11 * h + 19 * l) / 433), n = floor((h + l - 7 * m + 90) / 25); return [n, (h + l - 7 * m + 33 * n + 19) % 32]; };
  /** the events of a year as [key, label, first day, last day] (Date, day only) */
  function calendar(year, w) {
    const day = (m, d, y) => new Date(Date.UTC(y || year, m - 1, d)), plus = (t, n) => new Date(t.getTime() + n * 864e5), e = day(...easter(year)), tue = plus(e, -47);
    return [['carnaval', 'Carnaval das Brasas', plus(tue, w.carnaval.startDays), plus(tue, w.carnaval.endDays)], ['pascoa', 'Páscoa das Brasas', plus(e, -w.easter.daysBefore), plus(e, w.easter.daysAfter)], ['colheita', 'Colheita sombria', day(w.harvest.from.month, w.harvest.from.day), day(w.harvest.to.month, w.harvest.to.day)], ['natal', 'Natal de Cinderhold', day(w.xmas.fromMonth, w.xmas.fromDay), day(w.xmas.toMonth, w.xmas.toDay, year + 1)]];
  }

  // ---------------------------------------------------------------- snippets for the server (the owner's team pastes them after review)
  const q = (s) => '"' + String(s).replace(/[\\"]/g, '\\$&').replace(/[\r\n]+/g, ' ') + '"', slug = (s) => String(s).toLowerCase().normalize('NFD').replace(/[^a-z0-9]+/g, '_').replace(/^_+|_+$/g, '').slice(0, 40) || 'chefe';
  const val = (v) => (typeof v === 'string' ? q(v) : typeof v === 'object' ? '{' + Object.entries(v).filter(([, x]) => x !== undefined && x !== '').map(([k, x]) => (Array.isArray(v) ? val(x) : `${k} = ${val(x)}`)).join(', ') + '}' : String(v));
  /** a profile for boss_mechanics_config.lua `profiles` */
  const profileLua = (b) => `-- colar em boss_mechanics_config.lua, dentro de profiles\n[${q(b.name.toLowerCase())}] = {\n\tlabel = ${q(b.label || b.name)}, size = ${b.size}, element = ${q(b.element || 'fire')}, difficulty = ${b.difficulty}, every = ${b.every}, radius = ${b.radius},\n\tfair = {refLevel = ${b.refLevel}},\n\ttelegraphs = {\n${b.telegraphs.map((t) => '\t\t' + val(t)).join(',\n')}\n\t}\n},\n`;
  /** a lair for bosslair_config.lua `lairs` */
  const lairLua = (o) => `-- colar em bosslair_config.lua, dentro de lairs\n{\n\tkey = ${q(slug(o.boss))}, monster = ${q(o.boss)}, name = ${q(o.name)},\n\tat = {x = ${o.at[0]}, y = ${o.at[1]}, z = ${o.at[2]}}, -- canto do covil\n\tarrival = {${o.arrival.join(', ')}}, boss = {${o.spot.join(', ')}},\n\tminLevel = ${o.minLevel}, healthLevel = ${o.level}, respawn = ${o.respawn},\n\ttext = ${q(o.text)}\n},\n`;
  const areaLua = (o) => `-- colar em invasion_config.lua, dentro de areas\n{key = ${q(slug(o.name))}, name = ${q(o.name)}, kind = "hunt", level = ${o.level},\n\tfrom = {x = ${o.box[0]}, y = ${o.box[1]}}, to = {x = ${o.box[3]}, y = ${o.box[4]}}, z = ${o.box[2]},\n\ttarget = {x = ${o.target[0]}, y = ${o.target[1]}, z = ${o.target[2]}}, targetName = ${q(o.targetName || o.name)}},\n\n-- colar em professions_config.lua areas e em minievents_config.lua huntBands\n-- {area = ${q(slug(o.name))}, level = ${o.level}, champion = ${q(o.champion || '')}},\n`;

  const KINDS = { circle: ['Círculo no chefe', { radius: 3 }], cone: ['Cone', { length: 7, spread: 3 }], line: ['Raio reto', { halfWidth: 1, length: 12 }], ring: ['Anel', { inner: 3, outer: 7 }], cross: ['Cruz', { halfWidth: 1 }], puddles: ['Poças', { count: 4, onPlayers: 2, radius: 1 }], follow: ['Segue o alvo', { radius: 2 }], marks: ['Marca nos jogadores', { radius: 2 }], half: ['Meia sala', {}], lines: ['Linhas', { count: 3 }], eye: ['Olho da tempestade', { safe: 2 }], shot: ['Tiros que andam', { count: 3, onPlayers: 3, length: 12, stepMs: 200, bounce: 0 }] };
  const ELEMENTS = { fire: '#ff7a2a', ice: '#8fd3ff', energy: '#c89bff', earth: '#8fd35a', death: '#a88ac8', holy: '#ffe08a', physical: '#ff5a5a' };
  const api = { shape, scaleShape, warnMs, stepMs, ground, escape, check, roomFor, near, levelSpawns, ORDERS, DRESS, dress, undress, closes, easter, calendar, profileLua, lairLua, areaLua, slug, KINDS, ELEMENTS, footprint, distBody };
  root.ForgeBoss = api;
  if (node) module.exports = api;
})(typeof window !== 'undefined' ? window : globalThis);
