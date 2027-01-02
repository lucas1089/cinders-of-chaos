/* Cinders Forge map editor, its aids (O1345): the destination of a teleport picked on the map, ids on many items, the ruler, two maps side by side,
   the way between two points, a picture to trace, and Ctrl+K to anything. Rules in editor_aid_rules.js, whole-map work in core/editor_aids.py. */
(() => {
  'use strict';
  const E = window.ForgeEd, U = E.ui, C = E.C, T = E.T, R = window.ForgeAidRules, { $ } = E, { esc, H, field, opts, check, on, num, panels } = U, { key, unkey, idOf } = C;
  const nf = (n) => Math.round(n).toLocaleString('pt-BR'), at = (p) => p.join(', ');

  // ---------------------------------------------------------------- the properties panel: one tile, or many
  /** changes one item of a tile, whatever the panel shows now */
  function put(p, i, patch) {
    const tx = E.tx('Propriedades'), t = tx.get(...p), it = t && t[2][i]; if (!it) throw new Error('O item não está mais lá.');
    tx.set(...p, [t[0], t[1], t[2].map((q, j) => (j === i ? Object.assign({}, typeof q === 'object' ? q : { i: q }, patch) : q))]); E.commit(tx); if (T.panel === 'props') panels.props();
  }
  const free = async (of, n) => (await U.job('free-ids', { of, n }, 'Procurando ids livres')).ids;
  const one = panels.props;
  panels.props = () => {
    if (E.sel.size > 1) { many(); return; }
    one(); if (E.sel.size !== 1) return;
    const p = unkey([...E.sel][0]), root = $('ed-panel');
    const add = (k, fn) => root.querySelectorAll(`[data-aid="${k}"]`).forEach((b) => { b.onclick = U.run((ev) => { ev.preventDefault(); return fn(Number(b.dataset.at)); }); });
    add('to', (i) => {
      const from = [E.cam.x, E.cam.y, E.cam.z]; E.aim = p;
      E.pick('Clique onde o teleporte leva. Pode trocar de andar.', (to) => { E.aim = null; try { put(p, i, { to }); E.toast(`O teleporte leva a ${at(to)}.`); } catch (e) { E.fail(e); } E.go(...from); });
    });
    add('u', async (i) => { const [u] = await free('u', 1); put(p, i, { u }); });
    add('a', async (i) => { const [a] = await free('a', 1); put(p, i, { a }); });
  };
  function many() {
    const keys = U.floorSel(), rows = R.itemsIn(E.world, E.cat, keys).slice(0, 60), g = T.many || (T.many = { id: 0, a: '', text: '' });
    if (g.id && !rows.some(([i]) => i === g.id)) g.id = 0;
    const n = g.id ? R.count(E.world, E.cat, keys, g.id) : rows.length ? keys.filter((k) => { const t = E.world.get(...unkey(k)); return t && t[2].length; }).length : 0;
    H('ed-panel', `<p><b>${nf(keys.length)}</b> tiles selecionados. Escolha em que item os ids entram.</p>
      <div class="ed-list ed-short">${[[0, 0], ...rows].map(([i, c]) => `<button type="button" class="ed-item${g.id === i ? ' active' : ''}" data-it="${i}">${i ? U.icon(i, 28) : '<span class="ed-icon"></span>'}<span>${i ? esc(U.itemName(i)) : 'O item do topo de cada tile'}</span><small class="muted mono">${i ? `${i} · ${nf(c)}` : ''}</small></button>`).join('')}</div>
      <p class="muted">${nf(n)} itens recebem.</p>
      <div class="ed-row">${field('Action id', `<input class="input" id="mn-a" type="number" min="0" max="65535" value="${esc(g.a)}">`, '0 tira')}<button class="btn btn-secondary" type="button" id="mn-ago">Pôr em todos</button></div><button class="btn-chip" type="button" id="mn-afree">Próximo livre</button>
      <hr><p class="muted">Cada item precisa de um unique id só dele. A Forge procura os livres no mapa e nos scripts do servidor.</p><div class="ed-row"><button class="btn btn-secondary" type="button" id="mn-u">Dar unique ids em sequência</button><button class="btn-chip" type="button" id="mn-u0">Tirar os unique ids</button></div>`);
    U.paintIcons($('ed-panel')); $('ed-panel').querySelectorAll('[data-it]').forEach((b) => { b.onclick = () => { g.a = $('mn-a').value; g.id = Number(b.dataset.it); many(); }; });
    const go = async (label, how) => { await U.ready(keys, 0); const tx = E.tx(label), c = R.mark(tx, keys, g.id, how); if (!c) throw new Error('Nenhum tile da seleção tem esse item.'); E.commit(tx); many(); E.toast(`${label}: ${nf(c)} itens.`); };
    on('mn-ago', () => { g.a = $('mn-a').value; const a = num(g.a, -1); if (a < 0 || a > 65535) throw new Error('O action id vai de 0 a 65535.'); return go(a ? `Action id ${a}` : 'Tirar action id', { a }); });
    on('mn-afree', async () => { g.a = (await free('a', 1))[0]; many(); });
    on('mn-u', async () => { if (!n) throw new Error('Nenhum tile da seleção tem esse item.'); if (n > 5000) throw new Error('Até 5 mil itens por vez.'); await go('Unique ids', { us: await free('u', n) }); });
    on('mn-u0', () => go('Tirar unique ids', { us: new Array(keys.length).fill(0) }));
  }

  // ---------------------------------------------------------------- two maps side by side
  const KIND = { new: ['só no outro', '#6fd08c'], gone: ['só neste', '#ff7a6e'], tile: ['mudou', '#ffd27a'], creature: ['criatura', '#8fc2ff'] };
  const fresh = (x) => x && E.map && x.map === E.map.open;
  async function compareWith(body) {
    const r = await U.job('compare', body, 'Comparando');
    E.diff = Object.assign(r, { map: E.map.open }); E.ghost = null; E.redraw(); if (T.panel === 'compare') panels.compare();
  }
  panels.compare = async () => {
    const [m, b] = [await E.api('maps'), (await E.api('backups')).backups]; if (T.panel !== 'compare') return;
    const d = fresh(E.diff) ? E.diff : null, when = (w) => `${w.slice(6, 8)}/${w.slice(4, 6)} ${w.slice(9, 11)}:${w.slice(11, 13)}`, others = m.maps.filter((q) => q.name !== E.map.open);
    H('ed-panel', `<p class="muted">Mostra o que mudou entre o mapa aberto e outro, e traz só as partes que você escolher.</p>
      ${field('Comparar com', `<select class="select" id="cm-with">${b.length ? `<optgroup label="Pontos de restauração">${b.map((q) => `<option value="b:${esc(q.id)}">${when(q.when)} ${esc(q.label.replace(/_/g, ' '))}</option>`).join('')}</optgroup>` : ''}${others.length ? `<optgroup label="Meus mapas">${others.map((q) => `<option value="m:${esc(q.name)}">${esc(q.name)}</option>`).join('')}</optgroup>` : ''}<option value="">um arquivo</option></select>`)}
      <button class="btn btn-primary" type="button" id="cm-go">Comparar</button>
      ${d ? `<hr><p>${d.total ? `<b>${nf(d.total)}</b> tiles diferentes de <b>${esc(d.label)}</b>, em ${nf(d.regions.length)} ${d.regions.length > 1 ? 'regiões' : 'região'}.` : `Nenhuma diferença de <b>${esc(d.label)}</b>.`}</p>
      ${d.total ? `<div class="chip-row">${Object.entries(KIND).map(([, [t, c]]) => `<span class="ed-key"><i style="background:${c}"></i> ${t}</span>`).join('')}</div>
      <div class="ed-row"><button class="btn btn-secondary" type="button" id="cm-take">Trazer as marcadas</button><button class="btn-chip" type="button" id="cm-all">Marcar todas</button><button class="btn-chip" type="button" id="cm-close">Fechar comparação</button></div>
      <div class="ed-list">${d.regions.slice(0, 300).map((g) => `<div class="ed-item"><input type="checkbox" data-pick="${g.id}" aria-label="Trazer esta região"${g.pick ? ' checked' : ''}><button type="button" class="ed-mech-go" data-see="${g.id}"><b class="mono">${g.box[0]}, ${g.box[1]}, ${g.box[4]}</b><small class="muted">${g.box[2] - g.box[0] + 1} x ${g.box[3] - g.box[1] + 1}, ${Object.entries(g.kinds).map(([k, n]) => `${nf(n)} ${KIND[k][0]}`).join(', ')}</small></button><button type="button" class="btn-chip" data-look="${g.id}" title="Mostra no mapa como está no outro. Esc volta.">Ver o outro</button></div>`).join('')}</div>${d.regions.length > 300 ? `<p class="muted">Mais ${nf(d.regions.length - 300)} regiões pequenas não aparecem na lista. Marcar todas inclui elas.</p>` : ''}` : ''}` : ''}`);
    on('cm-go', async () => { const v = $('cm-with').value; if (v) await compareWith(v[0] === 'b' ? { backup: v.slice(2), label: $('cm-with').selectedOptions[0].textContent.trim() } : { name: v.slice(2) }); else U.files('.otbm,.otgz,.gz,.zip', false, async ([f]) => { await E.flush(); await U.send(f, 'compare'); await compareWith({}); }); });
    if (!d || !d.total) return;
    const root = $('ed-panel'), by = (v) => d.regions.find((g) => g.id === Number(v)), mid = (g) => [(g.box[0] + g.box[2]) >> 1, (g.box[1] + g.box[3]) >> 1, g.box[4]];
    root.querySelectorAll('[data-pick]').forEach((c) => { c.onchange = () => { by(c.dataset.pick).pick = c.checked; }; });
    root.querySelectorAll('[data-see]').forEach((q) => { q.onclick = () => { const g = by(q.dataset.see); E.go(...mid(g)); }; });
    root.querySelectorAll('[data-look]').forEach((q) => { q.onclick = U.run(async () => {
      const g = by(q.dataset.look), r = await E.api('compare-see', { id: g.id }), keys = r.tiles.map((t) => key(t[0], t[1], t[2])); await E.ensureKeys(keys, 2); await E.facts([...new Set(r.tiles.flatMap((t) => (t[5] || []).map(idOf)))]);
      const tx = new C.Tx(E.world, E.cat, 'Ver', () => true); r.tiles.forEach((t) => tx.set(t[0], t[1], t[2], t.length > 3 ? [t[3], t[4], t[5]] : null)); E.go(...mid(g)); E.ghost = { tx, all: keys, keys: new Set(keys), other: true }; E.redraw(); E.toast('Assim está no outro mapa. Esc volta.');
    }); });
    on('cm-all', () => { const v = !d.regions.every((g) => g.pick); d.regions.forEach((g) => { g.pick = v; }); root.querySelectorAll('[data-pick]').forEach((c) => { c.checked = v; }); });
    on('cm-close', () => { E.diff = null; E.ghost = null; E.redraw(); panels.compare(); });
    on('cm-take', async () => { const ids = d.regions.filter((g) => g.pick).map((g) => g.id); if (!ids.length) throw new Error('Marque ao menos uma região.'); const r = await U.job('compare-take', { ids }, 'Trazendo'); E.ghost = null; E.bulkDone(r); E.toast(`${nf(r.tiles)} tiles trazidos${r.houses_new ? `, com ${r.houses_new} casas` : ''}. Ctrl+Z desfaz.`); await compareWith({}); });
  };

  // ---------------------------------------------------------------- the way between two points
  const HOW = { floor: 'muda de andar', teleport: 'teleporte' };
  async function findWay() { const w = T.way; if (!w.a || !w.b) throw new Error('Escolha os dois pontos.'); w.got = Object.assign(await U.job('path', { a: w.a, b: w.b }, 'Procurando o caminho'), { map: E.map.open }); E.redraw(); if (T.panel === 'way') panels.way(); }
  E.wayFrom = (a) => { T.way = { a, b: null, got: null }; U.panelTo('way'); E.pick('Clique no ponto de chegada.', (b) => { T.way.b = b; findWay().catch(E.fail); }); };
  panels.way = () => {
    const w = T.way || (T.way = { a: null, b: null, got: null }), g = fresh(w.got) ? w.got : null, row = (k, label) => `<div class="ed-row">${field(label, `<input class="input mono" id="wy-${k}" value="${w[k] ? at(w[k]) : ''}" placeholder="X, Y, Z">`)}<button class="btn-chip" type="button" data-pt="${k}">Escolher no mapa</button></div>`;
    H('ed-panel', `<p class="muted">O caminho mais rápido de um jogador, por portas, escadas e teleportes. Não conta NPC que viaja nem ponto de viagem.</p>${row('a', 'De')}${row('b', 'Até')}<button class="btn btn-primary" type="button" id="wy-go">Achar o caminho</button>
      ${g ? (g.found ? `<p><b>${nf(g.steps)}</b> passos, ${g.doors} ${g.doors === 1 ? 'porta' : 'portas'}, ${g.links.length} ${g.links.length === 1 ? 'troca' : 'trocas'} de andar ou teleporte.</p><div class="ed-list">${[{ at: g.a, t: 'Partida' }, ...g.links.map((l) => ({ at: l.at, t: `${HOW[l.how]}, sai em ${at(l.to)}` })), { at: g.b, t: 'Chegada' }].map((l) => `<button type="button" class="ed-item" data-go="${l.at.join()}"><span>${esc(l.t)}</span><small class="muted mono">${at(l.at)}</small></button>`).join('')}</div>` : `<p>Não há caminho. Da partida dá para pisar em ${nf(g.reached)} tiles, e a chegada não é um deles.</p>`) : ''}`);
    const read = () => { for (const k of ['a', 'b']) { const v = $('wy-' + k).value; if (!v.trim()) { w[k] = null; continue; } const p = R.placeIn(v); if (!p) throw new Error('Escreva X, Y e Z: X e Y de 0 a 65535, andar de 0 a 15.'); w[k] = p.length === 3 ? p : [...p, E.cam.z]; } };
    on('wy-go', () => { read(); return findWay(); }); U.goRows($('ed-panel'));
    $('ed-panel').querySelectorAll('[data-pt]').forEach((b) => { b.onclick = U.run(() => { read(); E.pick(b.dataset.pt === 'a' ? 'Clique no ponto de partida.' : 'Clique no ponto de chegada.', (p) => { w[b.dataset.pt] = p; w.got = null; if (w.a && w.b) findWay().catch(E.fail); if (T.panel === 'way') panels.way(); }); }); });
  };

  // ---------------------------------------------------------------- a picture to trace. It stays on this page: nothing of it is saved or sent
  panels.ref = () => {
    const q = fresh(E.ref) ? E.ref : null;
    H('ed-panel', `<p class="muted">Uma imagem sua por cima do mapa, para desenhar seguindo. Ela não entra no mapa, não é gravada e some quando a página fecha.</p><button class="btn ${q ? 'btn-secondary' : 'btn-primary'}" type="button" id="rf-up">${q ? 'Trocar a imagem' : 'Escolher a imagem'}</button>
      ${q ? `${field('Opacidade', `<input id="rf-a" type="range" min="0.05" max="1" step="0.05" value="${q.a}">`)}<div class="ed-row">${field('Largura em tiles', `<input class="input" id="rf-w" type="number" min="1" max="4096" value="${Math.round(q.w * 10) / 10}" step="any">`, `altura ${nf(q.w * q.img.height / q.img.width)}`)}${field('X', `<input class="input" id="rf-x" type="number" value="${q.x}">`)}${field('Y', `<input class="input" id="rf-y" type="number" value="${q.y}">`)}</div>
      <div class="ed-row"><button class="btn-chip" type="button" id="rf-move">Pôr o canto aqui</button><button class="btn-chip" type="button" id="rf-32">32 px por tile</button><button class="btn-chip" type="button" id="rf-sel"${E.sel.size ? '' : ' disabled'}>Encaixar na seleção</button></div>${check('rf-all', 'Em todos os andares', q.z === null)}${check('rf-hide', 'Esconder', q.hide)}<button class="btn-chip" type="button" id="rf-del">Tirar a imagem</button>` : ''}`);
    on('rf-up', () => U.files('image/*', false, async ([f]) => {
      const img = await createImageBitmap(f).catch(() => { throw new Error('Esse arquivo não é uma imagem.'); }), w = Math.min(300, Math.max(8, Math.round(img.width / 32)));
      E.ref = { map: E.map.open, img, w: q ? q.w : w, x: q ? q.x : Math.floor(E.cam.x - w / 2), y: q ? q.y : Math.floor(E.cam.y - (w * img.height) / img.width / 2), z: q ? q.z : E.cam.z, a: q ? q.a : 0.5, hide: false }; E.redraw(); if (T.panel === 'ref') panels.ref();
    }));
    if (!q) return;
    const set = (patch, again) => { Object.assign(q, patch); E.redraw(); if (again) panels.ref(); };
    $('rf-a').oninput = (ev) => set({ a: Number(ev.target.value) }); $('rf-w').onchange = (ev) => set({ w: Math.max(1, Math.min(4096, Number(ev.target.value) || q.w)) }, true);
    for (const k of ['x', 'y']) $('rf-' + k).onchange = (ev) => set({ [k]: num(ev.target.value, q[k]) });
    $('rf-all').onchange = (ev) => set({ z: ev.target.checked ? null : E.cam.z }); $('rf-hide').onchange = (ev) => set({ hide: ev.target.checked });
    on('rf-move', () => E.pick('Clique onde fica o canto de cima, à esquerda.', (p) => { set({ x: p[0], y: p[1], z: q.z === null ? null : p[2] }); if (T.panel === 'ref') panels.ref(); }));
    on('rf-32', () => set({ w: q.img.width / 32 }, true)); on('rf-del', () => { E.ref = null; E.redraw(); panels.ref(); });
    on('rf-sel', () => { const b = C.boxOf(E.sel); set({ x: b[0], y: b[1], w: b[3] - b[0] + 1, z: q.z === null ? null : b[2] }, true); });
  };

  // ---------------------------------------------------------------- anything by its name or place
  E.places = (q) => {
    const rows = [], go = (name, p, tag) => { if (p && p.length >= 2) rows.push([name, () => E.go(p[0], p[1], p[2]), tag]); }, p = R.placeIn(q);
    for (const t of E.towns) go(t.name, t.pos, 'cidade'); for (const w of E.waypoints) go(w.name, w.pos, 'ponto'); for (const h of E.houses) go(h.name, h.entry, 'casa');
    for (const n of E.notes) if (n.area) go(n.title, [(n.area[0] + n.area[2]) >> 1, (n.area[1] + n.area[3]) >> 1, n.area[4]], 'nota');
    for (const [k, t] of U.PANELS) rows.push([t, () => U.panelTo(k), 'painel']); for (const t of U.TOOLS) rows.push([t[1], () => U.setTool(t[0]), `ferramenta ${t[2]}`]);
    for (const [t, fn] of [['Gravar', () => U.doSave()], ['Testar andando', U.togglePlay], ['Testar no jogo', () => window.ForgePlay.open()], ['Ligar a grade', () => U.flip('grid')], ['Ver onde se anda', () => U.flip('walk')], ['Ver action ids e unique ids', () => U.flip('ids')], ['Ver luz', () => U.flip('light')]]) rows.push([t, fn, 'ação']);
    const seen = new Map(); if (q.length > 1) for (const s of E.spawns) for (const m of s.m) { const e = seen.get(m[0]) || [0, [s.x + m[1], s.y + m[2], s.z]]; e[0]++; seen.set(m[0], e); } for (const [n, [c, w]] of seen) go(n, w, c > 1 ? `no mapa, ${nf(c)} vezes` : 'no mapa');
    const out = q ? R.best(rows, q, 24) : rows.filter((r) => r[2] === 'cidade').slice(0, 8);
    if (p) out.unshift([`Ir para ${at(p)}`, () => E.go(...p), 'posição']);
    if (q) out.push([`Procurar "${q}" em toda a Forge`, () => window.ForgeBridge.search(q), 'outras abas']);
    return out.map(([n, fn, tag]) => ['go', n, 0, tag, fn]);
  };

  // ---------------------------------------------------------------- the marks on the map
  const tag = (g, text, X, Y, colour) => { const w = g.measureText(text).width + 8; X = Math.max(0, Math.min(E.canvas.w - w, X)); Y = Math.max(0, Math.min(E.canvas.h - 16, Y)); g.fillStyle = 'rgba(14,12,10,.88)'; g.fillRect(X, Y, w, 16); g.fillStyle = colour; g.fillText(text, X + 4, Y + 2); };
  E.marks.unshift((g, x0, y0, x1, y1, s, z) => { // under every other mark
    const q = E.ref; if (!fresh(q) || q.hide || (q.z !== null && q.z !== z)) return; const [X, Y] = E.screen(q.x, q.y), w = q.w * s;
    g.globalAlpha = q.a; g.imageSmoothingEnabled = w < q.img.width; g.drawImage(q.img, X, Y, w, (w * q.img.height) / q.img.width); g.globalAlpha = 1; g.imageSmoothingEnabled = false;
  });
  E.marks.push((g, x0, y0, x1, y1, s, z, box) => {
    const mid = (p) => { const [X, Y] = E.screen(p[0], p[1]); return [X + s / 2, Y + s / 2]; }, line = (pts, colour, dash) => { g.strokeStyle = colour; g.lineWidth = Math.max(2, Math.min(4, s / 8)); g.setLineDash(dash || []); g.beginPath(); pts.forEach((p, i) => g[i ? 'lineTo' : 'moveTo'](...mid(p))); g.stroke(); g.setLineDash([]); g.lineWidth = 1; };
    if (fresh(E.diff) && !(E.ghost && E.ghost.other)) for (const r of E.diff.regions) {
      const [a, b, c, d, f] = r.box; if (f !== z || c < x0 || a > x1 || d < y0 || b > y1) continue; if (s < 4) { const [X, Y] = E.screen(a, b); g.strokeStyle = '#ffd27a'; g.strokeRect(X, Y, Math.max(3, (c - a + 1) * s), Math.max(3, (d - b + 1) * s)); continue; }
      for (const p of r.at) if (p[0] >= x0 && p[0] <= x1 && p[1] >= y0 && p[1] <= y1) { const k = KIND[p[3]][1]; box(g, p[0], p[1], s, k + '38', k); }
    }
    const w = T.way && fresh(T.way.got) && T.panel === 'way' ? T.way.got : null;
    if (w && w.found) {
      let run = []; const flush = () => { if (run.length > 1) line(run, '#7fe0ff'); run = []; };
      w.way.forEach((p, i) => { const q = w.way[i - 1]; if (p[2] !== z || (q && Math.max(Math.abs(p[0] - q[0]), Math.abs(p[1] - q[1])) > 1)) flush(); if (p[2] === z) run.push(p); }); flush();
      for (const [p, t] of [[w.a, 'partida'], [w.b, 'chegada'], ...w.links.map((l) => [l.at, HOW[l.how]])]) if (p[2] === z) { box(g, p[0], p[1], s, 'rgba(127,224,255,.35)', '#7fe0ff'); const [X, Y] = E.screen(p[0], p[1]); tag(g, t, X + s + 2, Y, '#7fe0ff'); }
    }
    if (E.aim && E.picking && E.hover && E.aim[2] === z) line([E.aim, E.hover], '#d59bff', [4, 5]);
    if (E.picking && E.hover) box(g, ...E.hover, s, 'rgba(213,155,255,.35)', '#d59bff');
    if (E.ruler && E.ruler.z === z) { const { a, b } = E.ruler, m = R.ruler(a, b); line([a, b], '#ffd27a'); box(g, ...a, s, null, '#ffd27a'); box(g, ...b, s, null, '#ffd27a'); const [X, Y] = mid(b); tag(g, `${m.w} x ${m.h}, ${m.steps} ${m.steps === 1 ? 'passo' : 'passos'}${m.screens >= 1 ? `, ${m.screens.toFixed(1).replace('.', ',')} telas` : ''}`, X + s / 2 + 4, Y + s / 2 + 4, '#ffd27a'); }
  });
})();
