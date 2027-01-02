/* Cinders Forge map editor, the rules of its aids (O1345), without a page: a position written in any way, the ruler, the same id on many items,
   the outline of a rectangle, the best names for a search. Used by editor_aids.js and editor_core_test.js. */
(function (root) {
  'use strict';
  const C = root.ForgeCore || (typeof require !== 'undefined' ? require('./editor_core.js') : null), { key, unkey, idOf } = C;

  /** a position in a text, however it was copied: "1023, 1044, 7", "{x = 1023, y = 1044, z = 7}", 'x="1023" y="1044" z="7"', "Position(1023, 1044, 7)".
      [x, y, z], [x, y] when no floor is there, null when the text is something else */
  function placeIn(text) {
    const s = String(text).trim(), n = (s.match(/\d+/g) || []).map(Number);
    if (n.length < 2 || n.length > 3 || /[a-z]/i.test(s.replace(/\b(center|pos|position|to|from|destx|desty|destz)\w*/gi, '').replace(/[xyz]\s*=/gi, ''))) return null;
    if (n[0] > 65535 || n[1] > 65535 || (n.length === 3 && n[2] > 15)) return null;
    return n;
  }

  /** tiles between two points: the box, the steps of a walk (a diagonal counts once) and how many screens of the game it spans */
  function ruler(a, b) {
    const dx = Math.abs(a[0] - b[0]), dy = Math.abs(a[1] - b[1]);
    return { w: dx + 1, h: dy + 1, steps: Math.max(dx, dy), straight: dx + dy, screens: Math.max(dx / 15, dy / 11) };
  }

  /** the tiles of a rectangle's border */
  const outline = (x0, y0, x1, y1, z) => C.rectKeys(x0, y0, x1, y1, z).filter((k) => { const [x, y] = unkey(k); return x === Math.min(x0, x1) || x === Math.max(x0, x1) || y === Math.min(y0, y1) || y === Math.max(y0, y1); });

  /** what lies on the tiles, grounds and edges out: [[id, how many tiles]], the most common first */
  function itemsIn(world, cat, keys) {
    const n = new Map(); for (const k of keys) { const t = world.get(...unkey(k)); if (t) for (const i of new Set(t[2].map(idOf))) if (!cat.isGround(i) && !cat.borderIds.has(i) && cat.fact(i).o !== 0) n.set(i, (n.get(i) || 0) + 1); }
    return [...n].sort((a, b) => b[1] - a[1] || a[0] - b[0]);
  }

  /** how many items `mark` would touch */
  const count = (world, cat, keys, id) => keys.reduce((a, k) => a + (spot(world.get(...unkey(k)), id) < 0 ? 0 : 1), 0);
  /** the item of a tile the mark goes on: the topmost of that id, or the top one with id 0 */
  function spot(t, id) { if (!t) return -1; for (let i = t[2].length - 1; i >= 0; i--) if (!id || idOf(t[2][i]) === id) return i; return -1; }

  /** gives one item of each tile an action id (`a`, 0 takes it off) or a unique id of the list `us`, in reading order. Returns how many changed */
  function mark(tx, keys, id, { a, us }) {
    const rows = keys.map(unkey).sort((p, q) => p[2] - q[2] || p[1] - q[1] || p[0] - q[0]); let n = 0, u = 0;
    for (const p of rows) {
      const t = tx.get(...p), i = spot(t, id); if (i < 0) continue;
      const e = Object.assign({}, typeof t[2][i] === 'object' ? t[2][i] : { i: t[2][i] });
      if (a !== undefined) { if (a) e.a = a; else delete e.a; }
      if (us) { if (u >= us.length) break; if (us[u]) e.u = us[u]; else delete e.u; u++; }
      tx.set(...p, [t[0], t[1], t[2].map((q, j) => (j === i ? (Object.keys(e).length === 1 ? e.i : e) : q))]); n++;
    }
    return n;
  }

  /** rows [[name, ...]] whose name has every word of the query, the closest first: the whole name, its start, a word's start, inside */
  function best(rows, query, most) {
    const q = C.plain(query).trim(), words = q.split(/\s+/).filter(Boolean); if (!q) return rows.slice(0, most || 40);
    const out = []; rows.forEach((r, i) => { const n = C.plain(r[0]); if (words.every((w) => n.includes(w))) out.push([n === q ? 0 : n.startsWith(q) ? 1 : (' ' + n).includes(' ' + words[0]) ? 2 : 3, n.length, i, r]); });
    return out.sort((a, b) => a[0] - b[0] || a[1] - b[1] || a[2] - b[2]).slice(0, most || 40).map((r) => r[3]);
  }

  const api = { placeIn, ruler, outline, itemsIn, count, spot, mark, best, keyOf: key };
  root.ForgeAidRules = api;
  if (typeof module !== 'undefined') module.exports = api;
})(typeof window !== 'undefined' ? window : globalThis);
