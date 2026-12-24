/* Cinders Forge map editor, the panels of O1116: the composition review, decoration by rules, a camera walk, grounds without an edge between
   them, the way from a tile to every other one like it, and the edits a closed session left behind. Rules in editor_review.js. */
(() => {
  'use strict';
  const E = window.ForgeEd, U = E.ui, C = E.C, G = window.ForgeGen, R = window.ForgeReview, T = E.T, { $, store } = E, { esc, H, field, opts, check, on, num, panels } = U, { key, unkey } = C;
  const nf = (n) => Math.round(n).toLocaleString('pt-BR'), lib = () => E.cat.raw.library || (E.cat.raw.library = {});
  const area = () => (E.sel.size ? U.floorSel() : U.areaKeys(Math.min(220, Math.ceil(E.canvas.w / E.cam.tile)), Math.min(180, Math.ceil(E.canvas.h / E.cam.tile))));
  const where = () => (E.sel.size ? `${nf(E.sel.size)} tiles selecionados` : 'a área à vista');
  const facts = async (keys) => { await U.ready(keys, 12); await E.facts([...G.extraIds(), ...((E.cat.doodads[G.THINGS.light] || { items: [] }).items.map(([i]) => i))]); };

  // ---------------------------------------------------------------- the review
  const TIPS = {
    straight: 'Mais de 5 tiles de borda em linha. A correção abre reentrâncias.', crumb: 'Manchas de menos de 4 tiles. A correção junta com o chão em volta.', twin: 'A mesma peça encostada em outra igual. A correção troca por outra da família.',
    line: 'Três peças iguais na mesma distância. A correção troca uma delas.', bare: 'Blocos de 16 por 16 quase sem nada. A correção enfeita pelo bioma.', crowd: 'Blocos com algo em mais de 40% do chão. A correção tira o excesso.',
    dark: 'Subsolo a mais de 10 tiles de uma luz. A correção põe luz perto da parede.', door: 'Algo sólido a menos de 2 tiles de uma porta. A correção tira.', black: 'O jogador veria preto daqui. A correção continua a água ou a rocha do lugar.',
  };
  panels.review = () => {
    const q = T.review;
    H('ed-panel', `<p class="muted">Lê ${where()} como um mapeador experiente e aponta o que quebra a composição. Cada correção pode ser desfeita e nunca fecha uma passagem.</p>
      <div class="ed-row"><button class="btn btn-primary" type="button" id="rv-go">Revisar</button>${q && q.rows.length ? '<button class="btn btn-secondary" type="button" id="rv-all">Corrigir tudo</button>' : ''}</div>
      ${q ? `<p class="ed-score"><b>${q.score}</b> de 100</p>${q.rows.length ? '' : '<p>Nada a corrigir aqui.</p>'}${q.rows.map((r, i) => `<div class="ed-find"><div class="ed-row"><b>${esc(R.KINDS[r.kind][0])}</b><span class="muted mono">${nf(r.n)}</span></div><p class="muted">${TIPS[r.kind]}</p><div class="ed-row"><button class="btn-chip" type="button" data-see="${i}">Mostrar</button><button class="btn-chip" type="button" data-next="${i}">Ir ao próximo</button><button class="btn-chip" type="button" data-fix="${r.kind}">Corrigir</button></div></div>`).join('')}` : ''}`);
    on('rv-go', async () => { T.reviewKeys = area(); await facts(T.reviewKeys); T.review = R.review(new C.Tx(E.world, E.cat), T.reviewKeys); T.review.at = {}; E.hits = []; E.redraw(); panels.review(); });
    const mend = async (kind) => {
      const keys = T.reviewKeys; await facts(keys);
      await U.draft(kind ? R.KINDS[kind][0] : 'Corrigir composição', (s) => { const tx = E.tx('Composição'), done = R.fix(tx, keys, kind, s), n = Object.values(done).reduce((a, b) => a + b, 0); if (!n) throw new Error('Nada pôde ser corrigido sem fechar uma passagem.'); return { tx, keys: [...tx.changes.keys()], info: `${nf(n)} correções, nota ${R.review(tx, keys).score}` }; }, 1);
      T.review = null;
    };
    on('rv-all', () => mend(''));
    const root = $('ed-panel');
    root.querySelectorAll('[data-fix]').forEach((b) => { b.onclick = U.run(() => mend(b.dataset.fix)); });
    root.querySelectorAll('[data-see]').forEach((b) => { b.onclick = () => { E.hits = q.rows[b.dataset.see].at.map((p) => p.slice()); E.redraw(); E.toast(`${nf(E.hits.length)} lugares marcados. Esc apaga as marcas.`); }; });
    root.querySelectorAll('[data-next]').forEach((b) => { b.onclick = () => { const r = q.rows[b.dataset.next], n = q.at[r.kind] = ((q.at[r.kind] === undefined ? -1 : q.at[r.kind]) + 1) % r.at.length; E.hits = [r.at[n]]; E.go(...r.at[n]); }; });
  };

  // ---------------------------------------------------------------- decoration by rules
  const plain = (n) => String(n).replace(/^cinders /, '').replace(/_/g, ' ');
  let set = store.get('rules', null);
  const keep = () => store.set('rules', set);
  const itemsText = (q) => (q.items || []).map(([i, w]) => (w === 1 ? i : `${i}:${w}`)).join(', ');
  const parse = (t) => String(t).split(/[,;\s]+/).filter(Boolean).map((p) => p.split(':').map(Number)).filter(([i]) => i >= 100 && i <= 65535).map(([i, w]) => [i, w > 0 ? w : 1]);
  async function edit(i) {
    const q = i < 0 ? R.rule({ name: 'Regra nova', group: 'bushes', on: T.ground ? [T.ground] : [] }) : set.rules[i], groups = Object.keys(E.cat.doodads).map((n) => [n, plain(n)]), grounds = Object.keys(E.cat.grounds);
    const v = await U.ask(i < 0 ? 'Regra nova' : q.name, [
      ['name', 'Nome', q.name], ['group', 'O que põe', q.group, [['', 'os ids abaixo'], ...groups]], ['items', 'Ids, com peso depois de dois pontos', itemsText(q)],
      ['on', 'Em que chão (nomes ou faixas de id; vazio vale todo chão natural)', q.on.map(plain).join(', ')], ['near', 'Só encostado neste chão', q.near, [['', 'em qualquer lugar'], ...grounds.map((n) => [n, plain(n)])]],
      ['way', 'Como espalha', q.way, Object.entries(R.WAYS)], ['share', 'Quanto do chão, em %', q.share], ['most', 'No máximo (0 não limita)', q.most, 'number'],
      ['same', 'Distância entre iguais', q.same, 'number'], ['gap', 'Distância de qualquer coisa', q.gap, 'number'], ['wall', 'Distância da parede', q.wall, 'number']], 'Salvar'); if (!v) return;
    const named = String(v.on).split(',').map((w) => w.trim()).filter(Boolean).map((w) => (/^\d+(-\d+)?$/.test(w) ? w : grounds.find((g) => plain(g) === w || g === w))), odd = named.indexOf(undefined); if (odd >= 0) throw new Error(`Não conheço o chão "${String(v.on).split(',')[odd].trim()}".`);
    const next = R.rule(Object.assign({}, v, { on: named, items: parse(v.items), group: v.group, off: q.off })); if (!next.items.length && !next.group) throw new Error('Escolha um grupo ou escreva os ids.');
    if (i < 0) set.rules.push(next); else set.rules[i] = next; keep(); panels.rules();
  }
  panels.rules = () => {
    if (!set) { set = { name: '', theme: 'floresta', rules: R.starter(E.cat, 'floresta') }; }
    const mine = lib().rulesets || {};
    H('ed-panel', `<p class="muted">Cada regra diz o que nasce em que chão, quanto e com que distância. Vale para ${where()}, de cima para baixo, sem fechar passagem.</p>
      <div class="ed-row">${field('Começar de um tema', `<select class="select" id="ru-theme">${opts(Object.entries(G.THEMES).map(([k, t]) => [k, t.label]), set.theme)}</select>`)}<button class="btn btn-secondary" type="button" id="ru-start">Usar</button></div>
      ${Object.keys(mine).length ? `<div class="ed-row">${field('Meus conjuntos', `<select class="select" id="ru-mine">${opts(Object.keys(mine).map((n) => [n, n]), set.name)}</select>`)}<button class="btn-chip" type="button" id="ru-load">Abrir</button><button class="btn-chip" type="button" id="ru-del">Apagar</button></div>` : ''}
      <div class="ed-list">${set.rules.map((q, i) => { const id = q.items.length ? q.items[0][0] : ((E.cat.doodads[q.group] || { items: [[0]] }).items[0] || [0])[0]; return `<div class="ed-item ed-rule">${U.icon(id, 32)}<span><b>${esc(q.name)}</b><small class="muted">${R.WAYS[q.way].toLowerCase()}, ${q.share}%${q.most ? `, até ${q.most}` : ''}, ${q.on.length ? esc(q.on.map(plain).join(', ')) : 'todo chão natural'}</small></span><div class="ed-row"><button class="btn-chip" type="button" data-on="${i}">${q.off ? 'Ligar' : 'Desligar'}</button><button class="btn-chip" type="button" data-ed="${i}">Mudar</button><button class="btn-chip" type="button" data-up="${i}" title="Subir">↑</button><button class="btn-chip" type="button" data-rm="${i}" title="Tirar">×</button></div></div>`; }).join('')}</div>
      <div class="ed-row"><button class="btn-chip" type="button" id="ru-new">Regra nova</button><button class="btn-chip" type="button" id="ru-save">Salvar conjunto</button></div>
      <div class="ed-row"><button class="btn btn-primary" type="button" id="ru-go">Decorar</button><button class="btn btn-secondary" type="button" id="ru-4">4 variações</button></div>${check('ru-clear', 'Tirar antes a decoração que está lá', !!set.clear)}`);
    const root = $('ed-panel'), each = (k, fn) => root.querySelectorAll(`[data-${k}]`).forEach((b) => { b.onclick = U.run(() => fn(Number(b.dataset[k]))); }), again = () => { keep(); panels.rules(); };
    each('on', (i) => { set.rules[i].off = !set.rules[i].off; again(); }); each('ed', edit); each('rm', (i) => { set.rules.splice(i, 1); again(); }); each('up', (i) => { if (i) { const [q] = set.rules.splice(i, 1); set.rules.splice(i - 1, 0, q); again(); } });
    $('ru-theme').onchange = (ev) => { set.theme = ev.target.value; keep(); }; $('ru-clear').onchange = (ev) => { set.clear = ev.target.checked; keep(); };
    on('ru-start', () => { set = { name: '', theme: $('ru-theme').value, clear: set.clear, rules: R.starter(E.cat, $('ru-theme').value) }; again(); });
    on('ru-load', () => { const n = $('ru-mine').value; set = Object.assign({ theme: 'floresta' }, JSON.parse(JSON.stringify(mine[n])), { name: n }); set.rules = (set.rules || []).map(R.rule); again(); });
    on('ru-del', async () => { const n = $('ru-mine').value; if (!(await U.ask(`Apagar o conjunto ${n}?`, [], 'Apagar'))) return; const l = lib(); l.rulesets = Object.fromEntries(Object.entries(mine).filter(([k]) => k !== n)); await U.saveLib(); panels.rules(); });
    on('ru-new', () => edit(-1));
    on('ru-save', async () => { const v = await U.ask('Salvar conjunto', [['name', 'Nome', set.name]], 'Salvar'); if (!v || !v.name.trim()) return; set.name = v.name.trim().slice(0, 60); const l = lib(); l.rulesets = Object.assign({}, l.rulesets, { [set.name]: { theme: set.theme, rules: set.rules } }); await U.saveLib(); again(); E.toast('Conjunto salvo.'); });
    const go = (n) => async () => {
      const keys = area(); if (!set.rules.some((q) => !q.off)) throw new Error('Nenhuma regra ligada.');
      await U.draft('Decorar por regras', (s) => { const tx = E.tx('Decorar por regras'); if (set.clear) for (const k of keys) { const p = unkey(k), t = tx.get(...p), left = t && t[2].filter((q) => typeof q !== 'number' || !E.cat.doodadOf.has(q)); if (left && left.length < t[2].length) tx.set(...p, [t[0], t[1], left]); } const got = R.byRules(tx, keys, set.rules, s), sum = got.reduce((a, q) => a + q.n, 0); if (!sum) throw new Error('Nenhuma regra achou lugar aqui. Veja o chão de cada uma.'); return { tx, keys: [...tx.changes.keys()], info: got.filter((q) => q.n).map((q) => `${q.name} ${q.n}`).join(', ') }; }, n, async () => { await U.ready(keys, 2); await E.facts([...new Set(set.rules.flatMap((q) => (q.items.length ? q.items : (E.cat.doodads[q.group] || { items: [] }).items).map(([i]) => i)))]); });
    };
    on('ru-go', go(1)); on('ru-4', go(4)); U.paintIcons(root);
  };

  // ---------------------------------------------------------------- a walk of the camera, shown or kept as a video
  const Walk = { list: [], playing: false };
  const stops = () => (Walk.map === E.map.open ? Walk.list : (Walk.map = E.map.open, Walk.list = (store.get('walks', {})[E.map.open] || [])));
  const saveWalk = () => { const all = store.get('walks', {}); all[E.map.open] = Walk.list; store.set('walks', all); };
  async function playWalk(record) {
    const l = stops(), o = store.get('walkOpt', { speed: 8 }); if (l.length < 2) throw new Error('Marque pelo menos dois pontos.');
    const cam = Object.assign({}, E.cam), parts = []; let rec = null; for (const [x, y, z] of l) await E.ensure(x - 20, y - 16, x + 20, y + 16, Math.max(0, z - 1), Math.min(15, z + 2));
    if (record) { if (!window.MediaRecorder) throw new Error('Este navegador não grava vídeo.'); rec = new MediaRecorder(E.canvas.captureStream(30), { mimeType: ['video/webm;codecs=vp9', 'video/webm'].find((m) => MediaRecorder.isTypeSupported(m)), videoBitsPerSecond: 9e6 }); rec.ondataavailable = (e) => { if (e.data.size) parts.push(e.data); }; rec.start(500); }
    Walk.playing = true; $('cw-stop').disabled = false; const frame = () => new Promise((r) => { requestAnimationFrame(r); });
    try {
      for (let i = 0; i + 1 < l.length && Walk.playing; i++) {
        const a = l[i], b = l[i + 1], p = l[i - 1] || a, q = l[i + 2] || b, far = Math.hypot(b[0] - a[0], b[1] - a[1]), ms = Math.max(500, (far / o.speed) * 1000), t0 = performance.now(), at = (k, t) => 0.5 * (2 * a[k] + (b[k] - p[k]) * t + (2 * p[k] - 5 * a[k] + 4 * b[k] - q[k]) * t * t + (3 * a[k] - p[k] - 3 * b[k] + q[k]) * t * t * t);
        E.cam.z = a[2]; for (let t = 0; t < 1 && Walk.playing;) { t = Math.min(1, (performance.now() - t0) / ms); E.cam.x = at(0, t); E.cam.y = at(1, t); E.redraw(); await frame(); } E.cam.z = b[2];
      }
    } finally { Walk.playing = false; if ($('cw-stop')) $('cw-stop').disabled = true; if (rec) { await new Promise((r) => { rec.onstop = r; rec.stop(); }); const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob(parts, { type: 'video/webm' })); a.download = `${E.map.open || 'mapa'}-passeio.webm`; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 20000); } Object.assign(E.cam, cam); E.redraw(); }
  }
  panels.camera = () => {
    const l = stops(), o = store.get('walkOpt', { speed: 8 });
    H('ed-panel', `<p class="muted">Marque pontos e a câmera passa por eles numa curva. O vídeo sai no tamanho da janela do mapa.</p><div class="ed-row"><button class="btn btn-secondary" type="button" id="cw-add">Marcar aqui</button><button class="btn-chip" type="button" id="cw-hunt">Seguir a trilha da seleção</button></div>
      <div class="ed-list">${l.map((p, i) => `<div class="ed-item"><button class="btn-chip mono" type="button" data-go="${p.join()}">${i + 1}. ${p.join(', ')}</button><button class="btn-chip" type="button" data-rm="${i}" title="Tirar">×</button></div>`).join('') || '<p class="muted">Nenhum ponto ainda.</p>'}</div>
      ${field('Tiles por segundo', `<input class="input" id="cw-speed" type="number" min="1" max="60" value="${o.speed}">`)}<div class="ed-row"><button class="btn btn-primary" type="button" id="cw-play">Ver</button><button class="btn btn-secondary" type="button" id="cw-rec">Gravar vídeo</button><button class="btn-chip" type="button" id="cw-stop" disabled>Parar</button></div>`);
    U.goRows($('ed-panel')); $('cw-speed').onchange = (ev) => store.set('walkOpt', { speed: Math.max(1, Math.min(60, num(ev.target.value, 8))) });
    $('ed-panel').querySelectorAll('[data-rm]').forEach((b) => { b.onclick = () => { l.splice(Number(b.dataset.rm), 1); saveWalk(); panels.camera(); }; });
    on('cw-add', () => { l.push([Math.floor(E.cam.x), Math.floor(E.cam.y), E.cam.z]); saveWalk(); panels.camera(); }); on('cw-play', () => playWalk(false)); on('cw-rec', () => playWalk(true)); $('cw-stop').onclick = () => { Walk.playing = false; };
    on('cw-hunt', async () => { // from the open tile farthest one way to the one farthest from it, by the ways of the area
      if (!E.sel.size) throw new Error('Selecione a área do passeio.'); const keys = U.floorSel(), set2 = new Set(keys); await U.ready(keys, 0); const open = new Set(keys.filter((k) => E.cat.walkable(E.world.get(...unkey(k)), true))); if (open.size < 20) throw new Error('Há pouco chão livre na seleção.');
      const flood = (s) => { const from = new Map([[s, 0]]), todo = [s]; for (let i = 0; i < todo.length; i++) { const [x, y, z] = unkey(todo[i]); for (const [a, b] of C.N4) { const k = key(x + a, y + b, z); if (open.has(k) && set2.has(k) && !from.has(k)) { from.set(k, todo[i]); todo.push(k); } } } return [from, todo[todo.length - 1]]; };
      const [, far] = flood([...open][0]), [from, last] = flood(far), way = []; for (let k = last; k; k = from.get(k)) way.push(unkey(k)); if (way.length < 6) throw new Error('A trilha da seleção é curta demais.');
      const step = Math.max(6, Math.round(way.length / 24)); Walk.list = way.filter((_, i) => i % step === 0 || i === way.length - 1); saveWalk(); panels.camera(); E.toast(`${Walk.list.length} pontos pela trilha de ${way.length} tiles.`);
    });
  };

  // ---------------------------------------------------------------- pieces of a map kept with their picture
  const clips = () => (Array.isArray(lib().clips) ? lib().clips : []), keepClips = async (next) => { const had = lib().clips; lib().clips = next; try { await U.saveLib(); } catch (e) { lib().clips = had; throw e; } };
  async function portrait(cv, c) { // the real sprites, floor over floor, as small as they fit
    await E.facts([...new Set(c.tiles.flatMap((t) => t[3][2].map(C.idOf)))]); const floors = [...new Set(c.tiles.map((t) => t[2]))].sort((a, b) => b - a), at = new Map(c.tiles.map((t) => [t.slice(0, 3).join(), t])), big = Object.assign(document.createElement('canvas'), { width: c.w * 16, height: c.h * 16 }), g = big.getContext('2d');
    for (const z of floors) for (let y = 0; y < c.h; y++) for (let x = 0; x < c.w; x++) { const t = at.get([x, y, z].join()); if (t) E.drawTile(g, t[3], x * 16, y * 16, x, y, z, 16, 0); }
    const k = Math.min(cv.width / big.width, cv.height / big.height), q = cv.getContext('2d'); q.imageSmoothingEnabled = k < 0.5; q.drawImage(big, (cv.width - big.width * k) / 2, (cv.height - big.height * k) / 2, big.width * k, big.height * k);
  }
  panels.clips = () => {
    const l = clips();
    H('ed-panel', `<p class="muted">Um pedaço do mapa, com andares e criaturas, guardado para usar em qualquer mapa.</p><button class="btn btn-secondary" type="button" id="cl-add">Guardar a seleção</button><div class="ed-clips">${l.map((c, i) => `<figure><button type="button" data-use="${i}" title="Colar"><canvas width="128" height="96"></canvas></button><figcaption>${esc(c.name)} <small class="muted mono">${c.w} x ${c.h}</small> <button class="btn-chip" type="button" data-rm="${i}" title="Apagar">×</button></figcaption></figure>`).join('')}</div>`);
    on('cl-add', async () => {
      if (!E.sel.size) throw new Error('Selecione o pedaço antes.'); const keys = [...E.sel]; await U.ready(keys, 0); const c = C.copyKeys(E.world, keys); if (!c) throw new Error('A seleção está vazia.'); if (c.tiles.length > 6000) throw new Error('Um recorte guarda até 6 mil tiles.');
      const v = await U.ask('Guardar recorte', [['name', 'Nome', '']], 'Guardar'); if (!v || !v.name.trim()) return; const [x, y, z] = c.from; c.spawns = E.spawns.filter((s) => E.sel.has(key(s.x, s.y, s.z))).map((s) => Object.assign({}, s, { x: s.x - x, y: s.y - y, z: s.z - z }));
      await keepClips([...clips(), Object.assign({ name: v.name.trim().slice(0, 60) }, c)]); panels.clips();
    });
    const root = $('ed-panel'); root.querySelectorAll('[data-use]').forEach((b) => { const c = l[b.dataset.use]; portrait(b.firstChild, c).catch(E.fail); b.onclick = () => { E.ghost = { paste: JSON.parse(JSON.stringify(c)) }; if (!E.hover) E.hover = [Math.floor(E.cam.x), Math.floor(E.cam.y)]; U.movePaste(); }; });
    root.querySelectorAll('[data-rm]').forEach((b) => { b.onclick = U.run(async () => { const i = Number(b.dataset.rm); if (!(await U.ask(`Apagar o recorte ${l[i].name}?`, [], 'Apagar'))) return; await keepClips(clips().filter((_, n) => n !== i)); panels.clips(); }); });
  };

  // ---------------------------------------------------------------- an item by its picture
  /** what is on the map in view (or selected) first, then every palette; resolves with the id, or nothing */
  E.pickItem = (title, here) => new Promise((done) => {
    const seen = new Map(); for (const k of area()) { const t = E.world.get(...unkey(k)); if (t) for (const it of t[2]) seen.set(C.idOf(it), (seen.get(C.idOf(it)) || 0) + 1); }
    const near = [...seen].sort((a, b) => b[1] - a[1]).map(([i]) => i), all = [...new Set([...near, ...Object.values(E.cat.palettes).flat(), ...Object.values(E.cat.grounds).flatMap((g) => g.items.map(([i]) => i)), ...Object.values(E.cat.doodads).flatMap((g) => g.items.map(([i]) => i))])], group = new Map(); for (const [n, ids] of Object.entries(E.cat.palettes)) for (const i of ids) group.set(i, C.plain(n));
    const m = U.modal(title, `<input class="input" id="pi-q" placeholder="nome, paleta ou id"><div class="chip-row"><button type="button" class="btn-chip${here ? ' active' : ''}" data-w="here">Do mapa à vista</button><button type="button" class="btn-chip${here ? '' : ' active'}" data-w="all">Tudo</button></div><div class="ed-cells ed-pick" id="pi-grid"></div>`, true); let where2 = here ? 'here' : 'all';
    const draw = () => {
      const q = C.plain(m.querySelector('#pi-q').value.trim()), list = (where2 === 'here' ? near : all).filter((i) => !q || String(i) === q || C.plain(U.itemName(i)).includes(q) || (group.get(i) || '').includes(q)), rows = (/^\d+$/.test(q) && !list.length ? [Number(q)] : list).slice(0, 400);
      m.querySelector('#pi-grid').innerHTML = rows.map((i) => `<button type="button" class="ed-cell" data-i="${i}" title="${esc(U.itemName(i))} (${i})">${U.icon(i, 40)}<span>${seen.get(i) ? `${nf(seen.get(i))} x ` : ''}${i}</span></button>`).join('') || '<p class="muted">Nada com esse nome.</p>'; U.paintIcons(m); m.querySelectorAll('[data-i]').forEach((b) => { b.onclick = () => { U.closeModal(); done(Number(b.dataset.i)); }; });
    };
    m.querySelector('#pi-q').oninput = draw; m.querySelectorAll('[data-w]').forEach((b) => { b.onclick = () => { where2 = b.dataset.w; m.querySelectorAll('[data-w]').forEach((x) => x.classList.toggle('active', x === b)); draw(); }; }); m.querySelector('[data-close]').onclick = () => { U.closeModal(); done(0); }; draw();
  });

  // ---------------------------------------------------------------- small helps
  E.findAll = (id) => { T.search = { kind: 'item', text: String(id), z: '', limit: 500, containers: false }; T.found = null; U.panelTo('search'); $('se-f').requestSubmit(); };
  E.toAtelier = (id) => { if (window.ForgeAtelier) window.ForgeAtelier.open(id); };
  E.quietForm = (box) => {
    const list = () => lib().quiet || [], names = Object.keys(E.cat.grounds).map((n) => [n, plain(n)]);
    const draw = () => {
      box.innerHTML = `<p class="muted">O chão de um lado encosta no outro sem peça de borda.</p>${list().map(([a, b], i) => `<div class="ed-row"><span>${esc(plain(a))} e ${esc(plain(b))}</span><button class="btn-chip" type="button" data-q="${i}">Tirar</button></div>`).join('')}<div class="ed-row"><select class="select" id="qt-a">${opts(names, T.ground)}</select><select class="select" id="qt-b">${opts(names, T.partner)}</select><button class="btn-chip" type="button" id="qt-add">Juntar</button></div>`;
      const put = async (next) => { const had = list(); lib().quiet = next; try { await U.saveLib(); } catch (e) { lib().quiet = had; throw e; } draw(); E.toast('Vale para o que for pintado daqui em diante. Refazer bordas aplica no que já existe.'); };
      box.querySelectorAll('[data-q]').forEach((b) => { b.onclick = U.run(() => put(list().filter((_, i) => i !== Number(b.dataset.q)))); });
      on('qt-add', async () => { const a = $('qt-a').value, b = $('qt-b').value; if (a === b) throw new Error('Escolha dois chãos diferentes.'); await put([...list().filter(([c, d]) => !(c === a && d === b) && !(c === b && d === a)), [a, b]]); });
    };
    draw();
  };
  // the edits of a session that ended without saving
  const reset = E.reset; let asked = '';
  E.reset = (state) => {
    reset(state); T.review = null; const q = state.recover; if (!q || asked === state.open + q.time) return; asked = state.open + q.time;
    setTimeout(U.run(async () => {
      const when = new Date(q.time * 1000).toLocaleString('pt-BR'), yes = await U.ask(`${state.open} tem ${nf(q.edits)} ${q.edits > 1 ? 'edições' : 'edição'} que não foram gravadas, de ${when}`, [['what', 'O que fazer', 'take', [['take', 'trazer de volta'], ['drop', 'jogar fora']]]], 'Continuar'); if (!yes) return;
      const got = await E.api('recover', { take: yes.what === 'take' }); asked = ''; const cam = Object.assign({}, E.cam); if (yes.what === 'take') { reset(got); Object.assign(E.cam, cam); E.saved = false; if (E.onChange) E.onChange(); E.toast(`${nf(got.recovered)} edições de volta. Salve para guardar.`); }
    }), 0);
  };
})();
