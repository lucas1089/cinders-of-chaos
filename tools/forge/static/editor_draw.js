/* Cinders Forge map editor, more ways to draw and to look (O1346): a line through points, shapes for Shift + drag and for the selection, a selection
   over several floors, four more views, the dials of the region generator, items that look alike, the minimap of our client. Rules in editor_region.js. */
(() => {
  'use strict';
  const E = window.ForgeEd, U = E.ui, C = E.C, T = E.T, N = window.ForgeRegion, { $ } = E, { esc, field, opts, on, panels } = U, { key, unkey, idOf } = C;
  const nf = (n) => Math.round(n).toLocaleString('pt-BR');
  T.box = 'cheio'; T.deep = 'um'; T.line = { what: 'ground', wide: 3, rough: 0.3, pts: [], z: 0, map: '' };

  // ---------------------------------------------------------------- the line: click by click, Enter lays it
  const LAYS = [['ground', 'Chão ativo'], ['trail', 'Trilha'], ['river', 'Rio'], ['rock', 'Rocha'], ['wall', 'Parede ativa'], ['doodad', 'Decoração ativa'], ['erase', 'Apagar objetos']];
  const L = T.line, live = () => L.pts.length && E.map && L.map === E.map.open;
  /** the tiles the line covers now, with the place under the mouse as its next point */
  function tiles(hover) {
    const pts = hover && E.hover ? [...L.pts, E.hover] : L.pts, c = N.curve(pts.filter((p, i) => !i || p[0] !== pts[i - 1][0] || p[1] !== pts[i - 1][1]));
    return L.what === 'wall' ? N.square(c).map(([x, y]) => key(x, y, L.z)) : N.band(c, L.wide, L.rough, L.z, L.seed);
  }
  const stop = () => { L.pts = []; E.redraw(); };
  E.lineClick = (t, ev) => {
    if (ev.button === 2) { L.pts.pop(); E.redraw(); return; } if (ev.button !== 0) return;
    if (!live() || L.z !== E.cam.z) { L.pts = []; L.z = E.cam.z; L.map = E.map.open; L.seed = U.seed(); }
    const b = L.pts[L.pts.length - 1]; if (b && b[0] === t[0] && b[1] === t[1]) { E.lineDone().catch(E.fail); return; } // a second click on the last point ends it
    if (b && Math.hypot(b[0] - t[0], b[1] - t[1]) > 1500) { E.toast('Ponto longe demais do anterior.', true); return; }
    L.pts.push(t.slice()); E.redraw();
  };
  E.lineKey = (k) => { if (T.tool !== 'line' || !live()) return false; if (k === 'enter') { E.lineDone().catch(E.fail); return true; } if (k === 'escape') { stop(); return true; } if (k === 'backspace') { L.pts.pop(); E.redraw(); return true; } return false; };
  E.lineDone = async () => {
    const keys = tiles(false), what = L.what, r = C.rng(L.seed || 1), c = E.cat, hand = { ground: T.ground, wall: T.wall, doodads: T.doodads.slice(), density: T.density }; stop(); if (!keys.length) return;
    if (keys.length > 60000) throw new Error('Traçado grande demais: até 60 mil tiles por vez.');
    if (what === 'ground' && !hand.ground) throw new Error('Escolha um chão na paleta antes.'); if (what === 'wall' && !c.walls[hand.wall]) throw new Error('Escolha uma parede na paleta antes.'); if (what === 'doodad' && !hand.doodads.length) throw new Error('Escolha uma decoração na paleta antes.');
    await U.ready(keys, 2); const tx = E.tx('Traçado'), ground = { ground: hand.ground, trail: 'cinders loam', river: 'water_deep', rock: 'mountain' }[what];
    if (ground) { if (!c.grounds[ground]) throw new Error('Esse chão não está na paleta deste par.'); C.paintGround(tx, keys, ground, E.edge, r); } else if (what === 'wall') C.paintWall(tx, keys, hand.wall, r); else if (what === 'doodad') C.paintDoodad(tx, keys, hand.doodads, r, hand.density); else C.erase(tx, keys, 'things', E.edge, r);
    const n = E.commit(tx); E.toast(n ? `Traçado: ${nf(n)} tiles. Ctrl+Z desfaz.` : 'O traçado não mudou nada.'); E.redraw();
  };

  // ---------------------------------------------------------------- what each tool offers over the map
  const pickOf = (id, label, rows, cur) => `<label class="ed-opt">${label} <select class="select" id="${id}">${opts(rows, cur)}</select></label>`;
  E.moreOptions = (t, boxed) => {
    const o = [];
    if (t === 'line') o.push(pickOf('to-lw', 'O que', LAYS, L.what), L.what === 'wall' ? '' : `<label class="ed-opt">Largura <input class="input ed-num" type="number" id="to-lz" min="1" max="25" value="${esc(L.wide)}"></label><label class="ed-opt">Margem torta <input type="range" id="to-lr" min="0" max="1" step="0.1" value="${esc(L.rough)}"></label>`, '<button class="btn-chip" type="button" id="to-lok">Pôr no mapa</button><span class="muted">Clique ponto a ponto. Enter põe, botão direito volta um ponto.</span>');
    if (boxed || t === 'sel') o.push(pickOf('to-box', t === 'sel' ? 'Forma' : 'Forma com Shift', N.SHAPES, T.box));
    if (t === 'sel') o.push(pickOf('to-deep', 'Andares', [['um', 'só este'], ['baixo', 'este e os de baixo'], ['cima', 'este e os de cima'], ['todos', 'todos']], T.deep));
    return o;
  };
  E.bindOptions = () => {
    const w = (id, fn, again) => { if ($(id)) $(id).onchange = (ev) => { fn(ev.target.value); if (again) U.toolOptions(); E.redraw(); }; };
    w('to-lw', (v) => { L.what = v; }, true); w('to-lz', (v) => { L.wide = Math.max(1, Math.min(25, Math.round(Number(v)) || 1)); }, true); w('to-lr', (v) => { L.rough = Number(v); }); w('to-box', (v) => { T.box = v; }); w('to-deep', (v) => { T.deep = v; });
    if ($('to-lok')) $('to-lok').onclick = () => { if (!live()) { E.toast('Clique os pontos no mapa antes.', true); return; } E.lineDone().catch(E.fail); };
  };
  /** the tiles of a drag: the shape chosen; a wall with the full box goes round its border, as before */
  E.shapeKeys = (r, tool) => N.shape(tool === 'wall' && T.box === 'cheio' ? 'moldura' : tool === 'wall' && T.box === 'circulo' ? 'anel' : T.box, ...r, E.cam.z, tool === 'wall' || tool === 'sel' ? 1 : T.size);
  /** the same places on the other floors chosen, where the map has something there */
  E.deepKeys = async (keys) => {
    if (T.deep === 'um' || !keys.length) return []; const z = E.cam.z, b = C.boxOf(keys), a = T.deep === 'baixo' ? z + 1 : 0, d = T.deep === 'cima' ? z - 1 : 15, out = []; if (a > d) return out;
    if (keys.length * (d - a + 1) > 1200000) throw new Error('Área grande demais para tantos andares.'); await E.ensure(b[0], b[1], b[3], b[4], a, d, 0);
    for (let f = a; f <= d; f++) if (f !== z) for (const k of keys) { const [x, y] = unkey(k), t = E.world.get(x, y, f); if (t && t[2].length) out.push(key(x, y, f)); }
    return out;
  };

  // ---------------------------------------------------------------- the region generator's dials
  E.regionDials = (g) => { const v = g.region || (g.region = Object.fromEntries(N.DIALS.map(([k, , q]) => [k, q]))); return `<div class="ed-two">${N.DIALS.map(([k, l]) => field(l, `<input data-dial="${k}" type="range" min="0" max="1" step="0.05" value="${esc(v[k])}">`)).join('')}</div><p class="muted">Todo lugar fica ligado: a trilha contorna a água, e faz vau, ponte ou passagem na rocha quando precisa.</p>`; };
  E.bindDials = (g) => { $('ed-panel').querySelectorAll('[data-dial]').forEach((el) => { el.onchange = () => { g.region[el.dataset.dial] = Number(el.value); }; }); };

  // ---------------------------------------------------------------- items that look alike
  /** the looks closest to an item; resolves with the id taken, or 0 */
  E.pickAlike = async (id) => {
    const r = await U.job('alike', { id, n: 30 }, 'Procurando parecidos'); await E.facts(r.items.map((q) => q.i));
    return new Promise((done) => {
      const m = U.modal(`Parecidos com ${U.itemName(id)}`, `<p class="muted">Do mais parecido ao menos. A troca só acontece quando você mandar.</p><div class="ed-cells ed-pick">${r.items.map((q) => `<button type="button" class="ed-cell" data-i="${q.i}" title="${esc(q.name || U.itemName(q.i))} (${q.i})">${U.icon(q.i, 40)}<span>${q.like}%</span><small class="muted mono">${q.i}</small></button>`).join('') || '<p class="muted">Nenhum outro item desse tamanho.</p>'}</div>`, true);
      U.paintIcons(m); m.querySelectorAll('[data-i]').forEach((b) => { b.onclick = () => { U.closeModal(); done(Number(b.dataset.i)); }; }); m.querySelector('[data-close]').onclick = () => { U.closeModal(); done(0); };
    });
  };
  /** from the map's menu: the exchange form filled with the item and the look chosen */
  E.swapAlike = async (id) => { const to = await E.pickAlike(id); if (!to) return; T.swap = 'id'; U.panelTo('select'); $('sl-from').value = id; $('sl-to').value = to; $('sl-from').closest('details').open = true; E.toast('Confira a troca e escolha: na seleção ou no mapa inteiro.'); };

  // ---------------------------------------------------------------- the minimap our client reads
  const mini = panels.mini;
  panels.mini = () => {
    mini(); const row = $('mm-png').parentElement, b = document.createElement('button'); b.className = 'btn-chip'; b.type = 'button'; b.id = 'mm-client'; b.textContent = 'Minimapa do client'; b.title = 'Um arquivo .otmm com o mapa inteiro explorado'; row.appendChild(b);
    on('mm-client', async () => { await E.flush(); const r = await U.job('client-map', {}, 'Fazendo o minimapa'); const a = document.createElement('a'); a.href = '/api/editor/client-map'; a.download = ''; a.click(); E.toast(`Minimapa pronto: ${Math.ceil(r.size / 1024).toLocaleString('pt-BR')} KB. Ponha na pasta do client com o nome minimap.otmm.`); });
  };

  // ---------------------------------------------------------------- the marks on the map
  let seen = { n: -1, undo: null, of: new Set() };
  /** the tiles the edits still standing changed since the map was opened */
  function changed() {
    const last = E.undo[E.undo.length - 1]; if (seen.undo !== last || seen.n !== E.edits || seen.map !== E.map.open) { const of = new Set(); for (const u of E.undo) for (const c of u.ch || []) of.add(key(c[0], c[1], c[2])); seen = { n: E.edits, undo: last, of, map: E.map.open }; }
    return seen.of;
  }
  E.marks.unshift((g, x0, y0, x1, y1, s, z, box) => {
    const v = E.view, tiny = s < 10;
    if (v.changed) { const of = changed(); if (tiny) { if (of.size < 60000) for (const k of of) { const [x, y, f] = unkey(k); if (f === z && x >= x0 && x <= x1 && y >= y0 && y <= y1) { const [X, Y] = E.screen(x, y); g.fillStyle = '#ffd27a'; g.fillRect(X, Y, Math.max(2, s), Math.max(2, s)); } } } else for (let y = y0; y <= y1; y++) for (let x = x0; x <= x1; x++) if (!of.has(key(x, y, z))) box(g, x, y, s, 'rgba(8,6,5,.62)'); }
    if (v.faulty && !tiny) for (let y = y0; y <= y1; y++) for (let x = x0; x <= x1; x++) { const t = E.world.get(x, y, z); if (!t) continue; const bare = !t[2].some((i) => E.cat.isGround(i)), odd = t[2].some((i) => E.cat.fact(idOf(i)).unk); if (bare || odd) box(g, x, y, s, odd ? 'rgba(214,90,255,.34)' : 'rgba(255,90,70,.34)', odd ? '#d65aff' : '#ff5a46'); }
  });
  E.marks.push((g, x0, y0, x1, y1, s, z, box) => {
    if (E.view.counts) { // how many creatures a screen of the game has, by squares of 16 tiles
      const n = new Map(); for (const q of E.spawns) if (q.z === z && q.x >= x0 - 16 && q.x <= x1 + 16 && q.y >= y0 - 16 && q.y <= y1 + 16) for (const m of q.m) { const k = ((q.x + m[1]) >> 4) + ',' + ((q.y + m[2]) >> 4); n.set(k, (n.get(k) || 0) + 1); }
      if (16 * s >= 20) for (const [k, c] of n) { const [a, b] = k.split(',').map(Number), [X, Y] = E.screen(a * 16 + 8, b * 16 + 8), t = String(c), w = g.measureText(t).width + 8; g.fillStyle = c > 12 ? 'rgba(200,60,46,.92)' : c > 6 ? 'rgba(190,120,30,.92)' : 'rgba(44,110,66,.92)'; g.fillRect(X - w / 2, Y - 8, w, 16); g.fillStyle = '#fff'; g.fillText(t, X - w / 2 + 4, Y - 6); }
    }
    const d = E.drag && E.drag.rect; if (d && E.drag.tool && (Math.abs(d[2] - d[0]) + 1) * (Math.abs(d[3] - d[1]) + 1) <= 20000 && (T.box !== 'cheio' || E.drag.tool === 'wall')) for (const k of E.shapeKeys(d, E.drag.tool)) { const [x, y] = unkey(k); box(g, x, y, s, 'rgba(255,210,122,.32)'); }
    if (T.tool === 'line' && live() && L.z === z) {
      const keys = tiles(true); if (keys.length < 30000) for (const k of keys) { const [x, y] = unkey(k); if (x >= x0 && x <= x1 && y >= y0 && y <= y1) box(g, x, y, s, 'rgba(255,210,122,.3)'); }
      for (const p of L.pts) box(g, p[0], p[1], s, 'rgba(255,210,122,.75)', '#fff');
    }
  });
})();
