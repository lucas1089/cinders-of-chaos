/* Cinders Forge map editor, the panel "Agrupar por aparência" (O1143): what core/look_groups.py found in the client pair, put together,
   taken apart, named and saved as brushes. The rules at the top have no page (editor_core_test.js runs them). */
(() => {
  'use strict';
  const KINDS = [['ground', 'Chãos'], ['edge', 'Bordas'], ['wall', 'Paredes'], ['thing', 'Decoração'], ['item', 'Itens de pegar'], ['same', 'Repetidos']];
  const WAYS = { edged: 'Chão com as 12 bordas', ground: 'Chão', border: 'Conjunto de borda', wall: 'Parede', doodad: 'Decoração', palette: 'Paleta' };
  const WALL = ['horizontal', 'vertical', 'corner', 'pole'];
  const all = (g) => [...g.ids, ...g.twins];
  /** what a group can be saved as, the best first */
  function ways(g) {
    const out = [];
    if (g.kind === 'ground') out.push(...(g.edge ? ['edged'] : []), 'ground');
    if (g.kind === 'edge' && g.edge) out.push('border');
    if (g.wall) out.push('wall');
    return [...out, ...(g.kind === 'ground' || g.kind === 'same' || g.kind === 'item' ? ['palette', 'doodad'] : ['doodad', 'palette'])];
  }
  /** several groups as one: the first one's name and kind; an edge or a wall stays only when no other group has one too */
  function merge(groups) {
    const [a] = groups, ids = new Set(), twins = new Set(), edges = groups.filter((g) => g.edge), walls = groups.filter((g) => g.wall);
    for (const g of groups) { g.ids.forEach((i) => ids.add(i)); g.twins.forEach((i) => twins.add(i)); }
    const out = { kind: a.kind, name: a.name, ids: [...ids], twins: [...twins].filter((i) => !ids.has(i)), had: groups.reduce((n, g) => n + g.had, 0) };
    if (a.kind === 'ground' && edges.length) Object.assign(out, { edge: edges[0].edge, score: edges[0].score });
    if (walls.length) out.wall = Object.fromEntries(WALL.map((k) => [k, [...new Set(walls.flatMap((g) => g.wall[k]))]]));
    return out;
  }
  /** [what stays, what was taken out]; a group with a piece missing is no edge set any more */
  function split(g, picked) {
    const has = new Set(picked), part = (keep) => {
      const out = { kind: g.kind, name: g.name, ids: g.ids.filter((i) => has.has(i) !== keep), twins: g.twins.filter((i) => has.has(i) !== keep), had: 0 };
      if (!out.ids.length && out.twins.length) out.ids.push(out.twins.shift());
      if (g.kind === 'ground' && g.edge && keep) Object.assign(out, { edge: g.edge, score: g.score });
      if (g.wall) { const w = Object.fromEntries(WALL.map((k) => [k, g.wall[k].filter((i) => has.has(i) !== keep)])); if (w.horizontal.length && w.vertical.length) out.wall = w; }
      return out;
    };
    return [part(true), part(false)];
  }
  const free = (name, used) => { let n = name, k = 2; while (used.has(n)) n = `${name} ${k++}`; return n; };
  /** the group written into the user's library `lib`; `cat` is the open catalogue, for names already taken, doors and what blocks */
  function save(lib, cat, g, way) {
    const into = (k) => lib[k] || (lib[k] = {}), rows = (ids) => ids.map((i) => [i, 1]), blocks = (ids) => ids.length > 0 && ids.every((i) => cat.fact(i).b);
    const base = (g.name || '').trim().slice(0, 60) || `grupo ${g.ids[0]}`, name = free(base, new Set(['grounds', 'borders', 'walls', 'doodads', 'palettes'].flatMap((k) => [...Object.keys(cat[k] || {}), ...Object.keys(lib[k] || {})])));
    if (way === 'edged' || way === 'ground') {
      const edge = way === 'edged' && g.edge; // over every other floor, so its own edges are seen; below water crossings and rock
      if (edge) into('borders')[name] = [...g.edge];
      into('grounds')[name] = { items: rows(g.ids), z: edge ? 6000 : 2500, group: 'Minhas', custom: true, friends: [], solid: blocks(g.ids), borders: edge ? [{ align: 'outer', border: name, to: '*' }] : [] };
    } else if (way === 'border') into('borders')[name] = [...g.edge];
    else if (way === 'wall') {
      const w = Object.fromEntries(WALL.map((k) => [k, rows(g.wall[k])]));
      if (!w.corner.length) w.corner = w.horizontal; if (!w.pole.length) w.pole = w.vertical;
      into('walls')[name] = Object.assign({ custom: true, door: { h: cat.pieces.door_h, v: cat.pieces.door_v } }, w);
    } else if (way === 'palette') into('palettes')[name] = all(g).slice(0, 400);
    else into('doodads')[name] = { items: rows(g.ids), custom: true, name, size: 1, block: blocks(g.ids) };
    return name;
  }
  /** the groups the list shows; `fresh`: only those that mostly have no brush yet */
  function pick(groups, kind, q, fresh, plain) {
    const id = /^\d+$/.test(q) ? Number(q) : 0, word = plain(q);
    return groups.filter((g) => (id ? all(g).includes(id) : g.kind === kind && (!word || plain(g.name).includes(word)) && !(fresh && g.had * 2 > all(g).length)));
  }
  /** groups of the server's answer, the items with one picture as groups of their own */
  const read = (d) => [...d.groups, ...d.same.map((ids) => ({ kind: 'same', name: '', ids, twins: [], had: 0 }))];
  const rules = { KINDS, WAYS, ways, merge, split, save, pick, read };
  if (typeof module !== 'undefined' && module.exports) { module.exports = rules; return; }

  const E = window.ForgeEd, U = E.ui, C = E.C, T = E.T, { $ } = E, { esc, H, field, opts, check, on, panels } = U, nf = (n) => Math.round(n).toLocaleString('pt-BR');
  const S = { strict: 'parecido', kind: 'ground', q: '', fresh: true, shown: 30, groups: null, marked: new Set() };
  const label = (g) => g.name || (g.kind === 'same' ? U.itemName(g.ids[0]) : `sem nome ${g.ids[0]}`), list = () => pick(S.groups, S.kind, S.q.trim(), S.fresh && S.kind !== 'same', C.plain);
  const swap = (gone, next) => { const at = S.groups.indexOf(gone[0]); S.groups = S.groups.filter((g) => !gone.includes(g)); S.groups.splice(Math.max(0, at), 0, ...next); S.marked.clear(); };

  async function store(rows) {
    await E.facts([...new Set(rows.flatMap(([g]) => all(g)))]);
    const l = E.cat.raw.library || (E.cat.raw.library = {}), had = JSON.stringify(l);
    const names = rows.map(([g, way]) => save(l, E.cat, g, way));
    T.tab = 'mine';
    try { await U.saveLib(); } catch (e) { E.cat.raw.library = JSON.parse(had); throw e; }
    rows.forEach(([g]) => { g.had = all(g).length; }); S.marked.clear();
    E.toast(names.length === 1 ? `${names[0]} salvo em Minhas.` : `${names.length} pincéis salvos em Minhas.`);
  }

  function open(g) {
    const picked = new Set(), can = ways(g), edge = g.edge || [], names = ['norte', 'leste', 'sul', 'oeste', 'ponta NO', 'ponta NE', 'ponta SO', 'ponta SE', 'canto NO', 'canto NE', 'canto SE', 'canto SO'];
    const m = U.modal('Grupo por aparência', `<div class="ed-row">${field('Nome', `<input class="input" id="lk-name" maxlength="60" value="${esc(g.name)}">`)}${field('Salvar como', `<select class="select" id="lk-way">${opts(can.map((k) => [k, WAYS[k]]), can[0])}</select>`)}<button class="btn btn-primary" type="button" id="lk-save">Salvar</button></div>
      <p class="muted">Clique nas peças que não são daqui. ${g.twins.length ? `${nf(g.twins.length)} repetem a imagem de outra e ficam de fora do pincel.` : ''}</p>
      <div class="ed-cells ed-grp-all">${all(g).map((i) => `<button type="button" class="ed-cell" data-i="${i}" aria-pressed="false" title="${i}">${U.icon(i, 48)}<span class="mono">${i}</span></button>`).join('')}</div>
      <div class="ed-row"><button class="btn btn-secondary" type="button" id="lk-split" disabled>Separar em outro grupo</button><button class="btn btn-secondary" type="button" id="lk-drop" disabled>Tirar do grupo</button></div>
      ${edge.length ? `<h3>As 12 bordas <small class="muted">${g.score}% de certeza nos lados</small></h3><div class="ed-cells">${edge.map((i, n) => `<span class="ed-cell">${U.icon(i, 48)}<span>${names[n]}</span></span>`).join('')}</div><p class="muted">Se um lado estiver trocado, salve e corrija em Minhas, com o botão direito e Editar.</p>` : ''}
      ${g.wall ? `<h3>Como parede</h3>${WALL.map((k) => `<div class="ed-row"><span>${{ horizontal: 'Horizontal', vertical: 'Vertical', corner: 'Quina sudeste', pole: 'Quina noroeste ou poste' }[k]}</span>${g.wall[k].slice(0, 12).map((i) => U.icon(i, 36)).join('')}</div>`).join('')}` : ''}`, true);
    const again = () => { U.closeModal(); U.againTo('looks'); };
    m.querySelectorAll('[data-i]').forEach((b) => { b.onclick = () => { const i = Number(b.dataset.i), on2 = !picked.has(i); if (on2) picked.add(i); else picked.delete(i); b.classList.toggle('active', on2); b.setAttribute('aria-pressed', on2); const some = picked.size > 0 && picked.size < all(g).length; $('lk-split').disabled = $('lk-drop').disabled = !some; }; });
    $('lk-name').onchange = (ev) => { g.name = ev.target.value.trim(); panels.looks(); };
    on('lk-split', () => { swap([g], split(g, picked)); again(); });
    on('lk-drop', () => { swap([g], [split(g, picked)[0]]); again(); });
    on('lk-save', async () => { g.name = $('lk-name').value.trim(); await store([[g, $('lk-way').value]]); again(); });
    U.paintIcons(m);
  }

  panels.looks = () => {
    const rows = S.groups ? list() : [], one = /^\d+$/.test(S.q.trim());
    H('ed-panel', `<p class="muted">Junta todos os itens do seu par pela imagem: variações de um chão, as 12 bordas, peças de uma parede e enfeites do mesmo material. Tudo é lido neste computador.</p>
      <div class="ed-row">${field('Quão iguais', `<select class="select" id="lk-strict">${opts([['igual', 'Quase iguais'], ['parecido', 'Parecidos'], ['solto', 'Do mesmo tom']], S.strict)}</select>`)}<button class="btn btn-primary" type="button" id="lk-go">${S.groups ? 'Agrupar de novo' : 'Agrupar'}</button></div>
      ${S.groups ? `${field('Procurar', `<input class="input" id="lk-q" value="${esc(S.q)}" placeholder="nome ou id">`)}
      <div class="ed-row ed-grp-kinds">${KINDS.map(([k, l]) => `<button type="button" class="btn-chip${S.kind === k && !one ? ' active' : ''}" data-kind="${k}">${l} <small>${nf(S.groups.filter((g) => g.kind === k).length)}</small></button>`).join('')}</div>
      ${S.kind === 'same' || one ? '' : check('lk-fresh', 'Só o que ainda não tem pincel', S.fresh)}
      <div class="ed-row"><button class="btn-chip" type="button" id="lk-join">Juntar marcados</button><button class="btn-chip" type="button" id="lk-all">${S.marked.size ? 'Desmarcar' : 'Marcar os da lista'}</button><button class="btn btn-primary" type="button" id="lk-keep">Salvar marcados</button></div>
      <div class="ed-list ed-grp-list">${rows.slice(0, S.shown).map((g) => { const n = S.groups.indexOf(g); return `<div class="ed-item ed-grp"><input type="checkbox" data-mark="${n}" aria-label="Marcar ${esc(label(g))}"${S.marked.has(g) ? ' checked' : ''}><button type="button" class="ed-link" data-open="${n}"><b>${esc(label(g))}</b><small class="muted">${nf(all(g).length)}${g.edge ? ` · bordas ${g.score}%` : ''}${g.wall ? ' · parede' : ''}</small><span class="ed-grp-row">${(g.kind === 'edge' && g.edge ? g.edge : g.ids).slice(0, 8).map((i) => U.icon(i, 30)).join('')}</span></button></div>`; }).join('') || '<p class="muted">Nada aqui com esse filtro.</p>'}</div>
      ${rows.length > S.shown ? `<button class="btn btn-secondary" type="button" id="lk-more">Mostrar mais ${nf(Math.min(60, rows.length - S.shown))} de ${nf(rows.length - S.shown)}</button>` : ''}` : '<p class="muted">Na primeira vez leva cerca de um minuto. Depois, uns 15 segundos.</p>'}`);
    const root = $('ed-panel'), marked = () => { const got = [...S.marked]; if (!got.length) throw new Error('Marque ao menos um grupo.'); return got; };
    $('lk-strict').onchange = (ev) => { S.strict = ev.target.value; };
    on('lk-go', async () => { const d = await U.job('looks', { strict: S.strict }, 'Agrupando'); S.groups = read(d); S.marked.clear(); S.shown = 30; U.againTo('looks'); E.toast(`${nf(d.items)} itens em ${nf(d.groups.length)} grupos.`); });
    if (!S.groups) return;
    $('lk-q').onchange = (ev) => { S.q = ev.target.value; S.shown = 30; panels.looks(); };
    root.querySelectorAll('[data-kind]').forEach((b) => { b.onclick = () => { S.kind = b.dataset.kind; if (one) S.q = ''; S.shown = 30; S.marked.clear(); panels.looks(); }; });
    if ($('lk-fresh')) $('lk-fresh').onchange = (ev) => { S.fresh = ev.target.checked; panels.looks(); };
    root.querySelectorAll('[data-mark]').forEach((b) => { b.onchange = () => { const g = S.groups[b.dataset.mark]; if (b.checked) S.marked.add(g); else S.marked.delete(g); H('lk-all', S.marked.size ? 'Desmarcar' : 'Marcar os da lista'); }; });
    root.querySelectorAll('[data-open]').forEach((b) => { b.onclick = () => open(S.groups[b.dataset.open]); });
    on('lk-all', () => { if (S.marked.size) S.marked.clear(); else rows.slice(0, S.shown).forEach((g) => S.marked.add(g)); panels.looks(); });
    on('lk-join', () => { const got = marked(); if (got.length < 2) throw new Error('Marque dois ou mais grupos para juntar.'); swap(got, [merge(got)]); panels.looks(); });
    on('lk-keep', async () => { const got = marked(); await store(got.map((g) => [g, ways(g)[0]])); U.againTo('looks'); });
    if ($('lk-more')) on('lk-more', () => { S.shown += 60; panels.looks(); });
    U.paintIcons(root);
  };
  /** the panel on the groups that hold an item (right click on a tile) */
  E.lookLike = async (id) => { S.q = String(id); U.panelTo('looks'); if (!S.groups) $('lk-go').click(); };
})();
