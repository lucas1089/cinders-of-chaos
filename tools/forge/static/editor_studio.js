/* Cinders Forge map editor, the panels of O1070: waterfalls that snap to the cliff under the mouse, and the studio of building models.
   Rules in editor_build.js; the page's helpers come from editor.js (ForgeEd.ui). */
(() => {
  'use strict';
  const E = window.ForgeEd, U = E.ui, C = E.C, G = window.ForgeGen, M = window.ForgeBuild, T = E.T, { $, store } = E, { esc, H, field, opts, check, on, num, panels } = U, { key } = C;
  const themes = () => Object.entries(G.THEMES).map(([k, v]) => [k, v.label]);
  const bind = (o, name, after) => $('ed-panel').querySelectorAll('[data-o]').forEach((el) => { el.onchange = () => { o[el.dataset.o] = el.type === 'checkbox' ? el.checked : el.type === 'number' || el.type === 'range' ? Number(el.value) || 0 : el.value; store.set(name, o); if (after) after(el.dataset.o); if (E.ghost && E.ghost.stamp) U.movePaste(); }; });
  const tick = (o, k, label) => `<label class="ed-check"><input type="checkbox" data-o="${k}"${o[k] ? ' checked' : ''}> ${label}</label>`;
  const pickOf = (o, k, rows) => `<select class="select" data-o="${k}">${opts(rows, o[k])}</select>`;

  // ---------------------------------------------------------------- waterfalls
  const F = Object.assign({ set: 'classic', heading: '', height: 1, lake: 3, spring: true, make: true, count: 3, theme: 'floresta' }, store.get('falls', {}));
  const fallOpts = () => ({ lake: F.lake, spring: F.spring, top: T.partner || G.THEMES[F.theme].garden });
  const fallFacts = async () => { await E.facts(M.fallIds(E.cat)); const bad = M.fallIds(E.cat).some((i) => (E.cat.facts.get(i) || {}).unk); if (bad) throw new Error('O par de sprites carregado não tem as cachoeiras. Elas vêm do par 116 em diante.'); };
  async function fallStamp() {
    await fallFacts();
    U.startStamp({ label: 'Cachoeira', pad: 16, up: 4, build(tx, x, y, z, s) {
      const set = M.setOf(E.cat, F.set), at = M.near(tx, set, F.heading, x, y, z, 4, 4);
      if (!at.why) return Object.assign(M.lay(tx, set, at, fallOpts(), s), { info: `${at.height} ${at.height > 1 ? 'andares' : 'andar'}, para o ${at.heading === 's' ? 'sul' : 'leste'}` });
      if (!F.make) return at;
      return Object.assign(M.raise(tx, set, F.heading || 's', x, y, z, F.height, F.theme, fallOpts(), s), { info: 'com rocha nova' });
    } });
    E.toast('Clique no mapa para colocar. Botão direito ou Esc termina.');
  }
  panels.falls = () => {
    const sets = M.falls(E.cat); if (!sets.length) { H('ed-panel', '<p class="muted">A tabela de cachoeiras não está no projeto.</p>'); return; }
    H('ed-panel', `<p class="muted">Passe o mouse perto de um penhasco e a queda se encaixa nele, de 1 a 4 andares. Funciona na rocha da ferramenta Montanha e na dos geradores.</p>
      <div class="ed-cells" id="fa-sets">${sets.map((s) => `<button type="button" class="ed-cell${s.key === F.set ? ' active' : ''}" data-set="${esc(s.key)}">${U.icon(s.s.falls[0], 40)}<span>${esc(s.pt)}</span></button>`).join('')}</div>
      <div class="ed-row">${field('Cai para', pickOf(F, 'heading', [['', 'Onde couber'], ['s', 'Sul'], ['e', 'Leste']]))}${field('Lago ao pé', pickOf(F, 'lake', [[0, 'Só a poça'], [3, 'Pequeno'], [5, 'Médio'], [8, 'Grande']]))}</div>${tick(F, 'spring', 'Água no topo, de onde ela cai')}
      ${tick(F, 'make', 'Sem penhasco perto, criar a rocha')}<div class="ed-row">${field('Andares da rocha', pickOf(F, 'height', [[1, '1'], [2, '2'], [3, '3'], [4, '4']]))}${field('Tema da rocha', pickOf(F, 'theme', themes()))}</div>
      <button class="btn btn-primary" type="button" id="fa-go">Colocar com o mouse</button>
      <hr><h3>Várias de uma vez</h3><p class="muted">Procura os penhascos da seleção, ou da tela, e espalha as quedas.</p><div class="ed-row">${field('Quantas', `<input class="input" data-o="count" type="number" min="1" max="40" value="${esc(F.count)}">`)}<button class="btn btn-secondary" type="button" id="fa-many">Espalhar</button></div>
      <p class="muted">Terreno completo: geradores Cachoeira e lago e Vale das cachoeiras.</p><div class="ed-row"><button class="btn-chip" type="button" data-kind="cachoeira">Cachoeira e lago</button><button class="btn-chip" type="button" data-kind="vale_cachoeiras">Vale das cachoeiras</button></div>`);
    U.paintIcons(); bind(F, 'falls', (k) => { F.height = Number(F.height); F.lake = Number(F.lake); if (k === 'set') panels.falls(); });
    $('fa-sets').querySelectorAll('[data-set]').forEach((b) => { b.onclick = () => { F.set = b.dataset.set; store.set('falls', F); panels.falls(); if (E.ghost && E.ghost.stamp) U.movePaste(); }; });
    on('fa-go', fallStamp);
    on('fa-many', async () => {
      await fallFacts(); const keys = E.sel.size ? U.floorSel() : U.areaKeys(Math.min(200, Math.ceil(E.canvas.w / E.cam.tile)), Math.min(160, Math.ceil(E.canvas.h / E.cam.tile))), b = C.boxOf(keys), n = Math.max(1, Math.min(40, F.count));
      await U.draft('Cachoeiras', (s) => { const tx = E.tx('Cachoeiras'), got = M.scatter(tx, M.setOf(E.cat, F.set), keys, n, Object.assign({ heading: F.heading, gap: 9 }, fallOpts()), s); if (!got.count) throw new Error('Nenhum trecho reto de penhasco nesta área.'); return { tx, keys: got.keys, info: `${got.count} de ${n}` }; }, 1, async () => { await E.ensure(b[0], b[1], b[3], b[4], Math.max(0, b[2] - 4), b[5], 12); await U.ready(keys, 4); });
    });
    $('ed-panel').querySelectorAll('[data-kind]').forEach((b) => { b.onclick = U.run(async () => { await fallFacts(); await U.generate(b.dataset.kind, { w: 54, h: 42, theme: F.theme, level: 60, floors: 1, count: 1, spawns: false, doors: true, decor: 1 }); }); });
  };

  // ---------------------------------------------------------------- models: the list
  const P = Object.assign({ theme: 'pedra', kind: '' }, store.get('models', {})), lib = () => E.cat.raw.library || (E.cat.raw.library = {});
  // a file someone brings may repeat a key: the later one gets a key of its own
  const mine = () => { const had = new Set(); return (Array.isArray(lib().models) ? lib().models : []).flatMap((m) => { let q; try { q = M.norm(m); } catch (e) { return []; } while (!q.key || had.has(q.key)) q.key = `${q.key || 'm'}_2`; had.add(q.key); return [q]; }); };
  const town = () => new Set(Array.isArray(lib().readyTowns) ? lib().readyTowns : []);
  /** the models the town generators may take */
  const share = () => { const ready = town(), l = [...mine().filter((m) => m.towns), ...M.READY.filter((m) => ready.has(m.key))].filter((m) => m.kind !== 'other' && !M.check(m).some((q) => q.bad)); G.models = l.length ? l : null; };
  E.shareModels = share;
  async function keep(list) { const had = lib().models; lib().models = list; try { await U.saveLib(); } catch (e) { lib().models = had; throw e; } share(); }
  const idsOf = (m) => [...new Set(m.floors.flatMap((f) => f.things.map((t) => t[2]).filter((t) => typeof t === 'number')))];
  /** everything a theme and a model draw, loaded before it is painted */
  const facts = async (m, theme) => {
    const c = E.cat, th = G.THEMES[theme], ids = [...idsOf(m), ...G.extraIds(), ...Object.values(c.pieces).flat()]; for (const n of [th.floor, th.rock, th.path, th.water, th.garden, th.alt]) if (c.grounds[n]) ids.push(...c.grounds[n].items.map((q) => q[0]));
    const w = c.walls[th.wall] || {}; for (const k of ['horizontal', 'vertical', 'corner', 'pole']) ids.push(...(w[k] || []).map((q) => q[0])); if (w.door) ids.push(w.door.h, w.door.v); for (const n of Object.values(G.THINGS)) if (c.doodads[n]) ids.push(...c.doodads[n].items.map((q) => q[0])); await E.facts([...new Set(ids.filter(Boolean))]);
  };
  async function modelStamp(m) {
    const bad = M.check(m, E.cat).find((q) => q.bad); if (bad) throw new Error(`${m.name}: ${bad.text}`);
    await facts(m, P.theme); let now = m;
    U.startStamp({ label: m.name, pad: Math.max(m.w, m.h) + 2, up: m.floors.length - 1, turn(flip) { let q = flip ? M.mirror(now) : M.rotate(now); for (let i = 0; i < 3 && !flip && M.check(q).some((w) => w.bad); i++) q = M.rotate(q); now = q; }, build(tx, x, y, z) {
      if (z - m.floors.length + 1 < 0 || (z > 7 && z - m.floors.length < 7)) return { why: 'Não há andares livres acima daqui.' };
      const x0 = x - (now.w >> 1), y0 = y - (now.h >> 1); if (x0 < 0 || y0 < 0) return { why: 'Fora do mapa.' };
      const got = M.place(tx, now, x0, y0, z, P.theme, 7); return { keys: got.keys, add: got, info: `${now.w} x ${now.h}` };
    } });
    E.toast('Clique para colocar. R gira, Y espelha, botão direito ou Esc termina.');
  }
  panels.models = () => {
    const own = mine(), ready = town(), row = (m, i, r) => `<div class="ed-item ed-model"><canvas width="92" height="64" data-thumb="${r ? 'r' : 'm'}${i}"></canvas><span><b>${esc(m.name)}</b><small class="muted">${M.KIND[m.kind]}, ${m.w} x ${m.h}${m.floors.length > 1 ? `, ${m.floors.length} andares` : ''}</small><span class="ed-row"><button class="btn-chip" type="button" data-put="${r ? 'r' : 'm'}${i}">Colocar</button><button class="btn-chip" type="button" data-edit="${r ? 'r' : 'm'}${i}">${r ? 'Copiar e editar' : 'Editar'}</button>${r ? '' : `<button class="btn-chip" type="button" data-gone="${i}">Excluir</button>`}</span>${m.kind === 'other' ? '' : `<label class="ed-check"><input type="checkbox" data-town="${r ? 'r' : 'm'}${i}"${(r ? ready.has(m.key) : m.towns) ? ' checked' : ''}> Nas cidades geradas</label>`}</span></div>`, show = (l) => l.map((m, i) => [m, i]).filter(([m]) => !P.kind || m.kind === P.kind);
    H('ed-panel', `<p class="muted">Desenhe um prédio uma vez e use em qualquer tema. Os marcados entram no lugar dos prédios nas cidades que você gerar.</p><div class="ed-row"><button class="btn btn-primary" type="button" id="md-new">Novo modelo</button><button class="btn btn-secondary" type="button" id="md-take">Copiar da seleção</button></div>
      <div class="ed-row">${field('Tema ao colocar', pickOf(P, 'theme', themes()))}${field('Mostrar', pickOf(P, 'kind', [['', 'Todos'], ...Object.entries(M.KIND)]))}</div>
      <h3>Meus modelos</h3><div class="ed-list">${show(own).map(([m, i]) => row(m, i, false)).join('') || '<p class="muted">Nenhum ainda. Comece por um pronto ou por uma área selecionada do mapa.</p>'}</div><h3>Prontos</h3><div class="ed-list">${show(M.READY).map(([m, i]) => row(m, i, true)).join('')}</div>`);
    const of = (k) => (k[0] === 'r' ? M.READY : own)[Number(k.slice(1))], each = (a, fn) => $('ed-panel').querySelectorAll(`[data-${a}]`).forEach((b) => fn(b, b.dataset[a])); bind(P, 'models', () => panels.models());
    each('thumb', (cv, k) => thumb(cv, of(k))); each('put', (b, k) => { b.onclick = U.run(() => modelStamp(of(k))); });
    each('edit', (b, k) => { b.onclick = () => studio(k[0] === 'r' ? Object.assign(M.norm(of(k)), { key: '', name: `${of(k).name} (cópia)` }) : of(k)); });
    each('gone', (b, i) => { b.onclick = U.run(async () => { const m = own[i]; if (!(await U.ask(`Excluir o modelo ${m.name}?`, [], 'Excluir'))) return; await keep(own.filter((q) => q !== m)); panels.models(); }); });
    each('town', (b, k) => { b.onchange = U.run(async () => { if (k[0] === 'm') { of(k).towns = b.checked; await keep(own); } else { const s = town(); if (b.checked) s.add(of(k).key); else s.delete(of(k).key); lib().readyTowns = [...s]; await U.saveLib(); share(); } }); });
    on('md-new', async () => { const v = await U.ask('Novo modelo', [['name', 'Nome', 'Minha casa'], ['kind', 'Tipo', 'house', Object.entries(M.KIND)], ['w', 'Largura', 11, 'number'], ['h', 'Altura', 9, 'number']], 'Desenhar'); if (v) studio(Object.assign(M.blank(num(v.w, 11), num(v.h, 9), v.kind), { name: v.name.trim() || 'Minha casa' })); });
    on('md-take', async () => { if (!E.sel.size) throw new Error('Selecione o prédio no mapa antes, no andar térreo.'); const keys = U.floorSel(), b = C.boxOf(keys); await E.ensure(b[0], b[1], b[3], b[4], Math.max(0, b[5] - 2), b[5], 1); await U.ready(keys, 1); studio(M.capture((x, y, z) => E.world.get(x, y, z), E.cat, keys, 'Prédio do mapa')); });
  };
  const HUE = { '.': '#5a4c3e', '#': '#c9b79c', '+': '#e0a04a', ',': '#7a6a8a', ':': '#8a7a5c', '"': '#4c6a35', '~': '#2f5d8c' };
  function thumb(cv, m) { const g = cv.getContext('2d'), s = Math.max(2, Math.floor(Math.min(cv.width / m.w, cv.height / m.h))), x0 = (cv.width - m.w * s) >> 1, y0 = (cv.height - m.h * s) >> 1; m.floors[0].rows.forEach((row, y) => [...row].forEach((c, x) => { if (HUE[c]) { g.fillStyle = HUE[c]; g.fillRect(x0 + x * s, y0 + y * s, s, s); } })); g.fillStyle = '#ffe2a8'; for (const [x, y] of m.floors[0].things) g.fillRect(x0 + x * s + (s >> 2), y0 + y * s + (s >> 2), Math.max(1, s >> 1), Math.max(1, s >> 1)); }

  // ---------------------------------------------------------------- the studio: one model on a grid, drawn with the real sprites
  function studio(model) {
    let m = M.norm(model), f = 0, tool = '#', from = null, hover = null, live = true, scene = null, says = []; const back = [], fwd = [], own = m.key, begun = JSON.stringify(m);
    const box = U.modal('Modelo de prédio', `<div class="ed-studio"><div class="ed-studio-tools"><div class="ed-row">${field('Nome', `<input class="input" id="md-name" maxlength="60" value="${esc(m.name)}">`)}</div><div class="ed-row">${field('Tipo', `<select class="select" id="md-kind">${opts(Object.entries(M.KIND), m.kind)}</select>`)}${field('Tema', `<select class="select" id="md-theme">${opts(themes(), P.theme)}</select>`)}</div>
      <h3>Terreno</h3><div class="chip-row">${M.CELLS.map(([c, l]) => `<button class="btn-chip" type="button" data-t="${esc(c)}">${l}</button>`).join('')}</div><h3>Coisas</h3><div class="chip-row" id="md-things">${Object.entries(M.THING).map(([k, l]) => `<button class="btn-chip" type="button" data-t="${k}">${l}</button>`).join('')}</div>
      <div class="ed-row">${field('Item por id', '<input class="input" id="md-id" type="number" min="100" max="65535" placeholder="ex.: 1740">')}<button class="btn-chip" type="button" id="md-useid">Usar</button></div><div class="chip-row"><button class="btn-chip" type="button" data-t="gone">Tirar coisa</button><button class="btn-chip" type="button" data-t="town">Onde o jogador nasce</button></div></div>
      <div class="ed-studio-stage"><div class="ed-row"><button class="btn-chip" type="button" id="md-undo">Desfazer</button><button class="btn-chip" type="button" id="md-redo">Refazer</button><button class="btn-chip" type="button" id="md-rot">Girar</button><button class="btn-chip" type="button" id="md-mir">Espelhar</button><button class="btn-chip" type="button" id="md-size">Tamanho</button><span class="ed-grow"></span><span id="md-floors" class="chip-row"></span></div><canvas id="md-cv" tabindex="0" aria-label="Planta do prédio"></canvas><p class="muted" id="md-tip">Arraste para pintar um retângulo. Shift faz só a moldura. Botão direito apaga.</p></div>
      <div class="ed-studio-says"><h3>Conferência</h3><div id="md-says"></div><div class="ed-studio-end"><button class="btn btn-primary" type="button" id="md-save">Salvar modelo</button><button class="btn btn-secondary" type="button" id="md-put">Salvar e colocar</button></div></div></div>`, true);
    const cv = $('md-cv'), g = cv.getContext('2d'), size = () => { const w = cv.parentElement.clientWidth || 640, h = Math.max(260, Math.min(560, window.innerHeight - 330)); return Math.max(10, Math.min(48, Math.floor(Math.min(w / (m.w + 2), h / (m.h + 2))))); };
    const mark = () => box.querySelectorAll('[data-t]').forEach((b) => b.classList.toggle('active', b.dataset.t === String(tool)));
    let turn = 0;
    /** paints the model on a map of its own; the screen shows that */
    async function redo() {
      const me = ++turn; await facts(m, P.theme); if (me !== turn || !live) return; const w = new C.World(), tx = new C.Tx(w, E.cat); C.paintGround(tx, C.rectKeys(196, 196, 203 + m.w, 203 + m.h, 7), G.THEMES[P.theme].garden, {}, C.rng(2)); M.place(tx, m, 200, 200, 7, P.theme, 7); tx.commit(); scene = w; says = M.check(m, E.cat); tell(); paint();
    }
    function tell() {
      H('md-says', says.length ? says.map((q, i) => `<button type="button" class="ed-item${q.bad ? ' ed-bad' : ''}" data-say="${i}"><span>${q.bad ? 'Corrija: ' : ''}${esc(q.text)}</span></button>`).join('') : '<p class="ed-good">Tudo certo: porta, passagens e escadas conferidas.</p>');
      $('md-says').querySelectorAll('[data-say]').forEach((b) => { b.onclick = () => { const a = says[b.dataset.say].at; if (a) { f = a[2]; hover = [a[0], a[1]]; floors(); paint(); } }; });
      H('md-floors', ''); floors();
    }
    function floors() {
      H('md-floors', m.floors.map((_, i) => `<button class="btn-chip${i === f ? ' active' : ''}" type="button" data-f="${i}">${i ? `${i}º andar` : 'Térreo'}</button>`).join('') + (m.floors.length < M.LEVELS ? '<button class="btn-chip" type="button" id="md-more">+ andar</button>' : '') + (f && f === m.floors.length - 1 ? '<button class="btn-chip" type="button" id="md-less">Tirar andar</button>' : ''));
      $('md-floors').querySelectorAll('[data-f]').forEach((b) => { b.onclick = () => { f = Number(b.dataset.f); floors(); paint(); }; });
      if ($('md-more')) $('md-more').onclick = () => { edit(() => { m.floors.push({ rows: m.floors[f].rows.map((q) => q.replace(/[+~,:"]/g, (c) => (c === '+' ? '#' : c === '"' || c === ':' || c === '~' ? ' ' : '.'))), things: [] }); f = m.floors.length - 1; }); };
      if ($('md-less')) $('md-less').onclick = () => edit(() => { m.floors.pop(); f = Math.max(0, m.floors.length - 1); });
    }
    function paint() {
      if (!live) return; const s = size(), dpr = window.devicePixelRatio || 1, W = (m.w + 2) * s, h = (m.h + 2) * s, off = [s, s]; cv.width = W * dpr; cv.height = h * dpr; cv.style.width = W + 'px'; cv.style.height = h + 'px'; g.setTransform(dpr, 0, 0, dpr, 0, 0); g.imageSmoothingEnabled = false; g.fillStyle = '#0d0a08'; g.fillRect(0, 0, W, h);
      if (scene) for (let q = 0; q <= f; q++) { const z = 7 - q; if (q === f && f) { g.fillStyle = 'rgba(8,6,5,.62)'; g.fillRect(0, 0, W, h); } for (let y = -2; y <= m.h + 1; y++) for (let x = -2; x <= m.w + 1; x++) { const t = scene.get(200 + x, 200 + y, z); if (t) E.drawTile(g, t, off[0] + x * s, off[1] + y * s, 200 + x, 200 + y, z, s, 0); } }
      g.strokeStyle = 'rgba(255,240,210,.13)'; g.lineWidth = 1; g.beginPath(); for (let x = 0; x <= m.w; x++) { g.moveTo(off[0] + x * s + 0.5, off[1]); g.lineTo(off[0] + x * s + 0.5, off[1] + m.h * s); } for (let y = 0; y <= m.h; y++) { g.moveTo(off[0], off[1] + y * s + 0.5); g.lineTo(off[0] + m.w * s, off[1] + y * s + 0.5); } g.stroke();
      if (m.town && !f) { const [x, y] = m.town; g.strokeStyle = '#ffd27a'; g.lineWidth = 2; g.beginPath(); g.arc(off[0] + (x + 0.5) * s, off[1] + (y + 0.5) * s, s * 0.36, 0, 7); g.stroke(); }
      for (const q of says) if (q.at && q.at[2] === f) { g.strokeStyle = q.bad ? '#ff6a5a' : '#ffb45a'; g.lineWidth = 2; g.strokeRect(off[0] + q.at[0] * s + 1, off[1] + q.at[1] * s + 1, s - 2, s - 2); }
      if (hover) { const a = from || hover, x = Math.min(a[0], hover[0]), y = Math.min(a[1], hover[1]); g.strokeStyle = '#fff'; g.lineWidth = 1.5; g.strokeRect(off[0] + x * s, off[1] + y * s, (Math.abs(a[0] - hover[0]) + 1) * s, (Math.abs(a[1] - hover[1]) + 1) * s); }
    }
    const tileOf = (ev) => { const r = cv.getBoundingClientRect(), s = size(); return [Math.max(0, Math.min(m.w - 1, Math.floor((ev.clientX - r.left) / s) - 1)), Math.max(0, Math.min(m.h - 1, Math.floor((ev.clientY - r.top) / s) - 1))]; };
    const copy = () => JSON.stringify(m);
    function edit(fn) { const was = copy(); try { fn(); m = M.norm(m); } catch (e) { m = M.norm(JSON.parse(was)); E.fail(e); return; } if (copy() === was) return; back.push(was); if (back.length > 200) back.shift(); fwd.length = 0; f = Math.min(f, m.floors.length - 1); redo(); }
    const step = (a, b) => { if (!a.length) return; b.push(copy()); m = M.norm(JSON.parse(a.pop())); $('md-name').value = m.name; $('md-kind').value = m.kind; f = Math.min(f, m.floors.length - 1); redo(); };
    const things = () => m.floors[f].things, drop = (x, y) => { m.floors[f].things = things().filter((t) => t[0] !== x || t[1] !== y); };
    function fill(a, b, ring, wipe) {
      edit(() => {
        const x0 = Math.min(a[0], b[0]), x1 = Math.max(a[0], b[0]), y0 = Math.min(a[1], b[1]), y1 = Math.max(a[1], b[1]);
        for (let y = y0; y <= y1; y++) for (let x = x0; x <= x1; x++) {
          if (ring && x !== x0 && x !== x1 && y !== y0 && y !== y1) continue;
          if (wipe) { if (things().some((t) => t[0] === x && t[1] === y)) drop(x, y); else M.put(m, x, y, f, ' '); } else if (tool === 'gone') drop(x, y); else if (tool === 'town') m.town = [x, y]; else if (tool in M.SIGN) M.put(m, x, y, f, tool); else { if (' #'.includes(M.cell(m, x, y, f))) M.put(m, x, y, f, '.'); drop(x, y); things().push([x, y, /^\d+$/.test(tool) ? Number(tool) : tool]); }
        }
      });
    }
    cv.oncontextmenu = (ev) => ev.preventDefault();
    cv.onpointerdown = (ev) => { from = tileOf(ev); hover = from; cv.setPointerCapture(ev.pointerId); paint(); };
    cv.onpointermove = (ev) => { const t = tileOf(ev); if (hover && hover[0] === t[0] && hover[1] === t[1]) return; hover = t; const c = M.cell(m, t[0], t[1], f), what = things().filter((q) => q[0] === t[0] && q[1] === t[1]).map((q) => M.nameOf(q[2])); $('md-tip').textContent = `${t[0] + 1}, ${t[1] + 1}: ${(M.CELLS.find((q) => q[0] === c) || ['', ''])[1]}${what.length ? ', ' + what.join(', ') : ''}`; paint(); };
    cv.onpointerup = (ev) => { if (!from) return; const a = from; from = null; fill(a, tileOf(ev), ev.shiftKey, ev.button === 2); paint(); };
    cv.onpointercancel = () => { from = null; paint(); }; cv.onpointerleave = () => { if (!from) { hover = null; paint(); } };
    const choose = (t) => { tool = String(t); mark(); };
    box.querySelectorAll('[data-t]').forEach((b) => { b.onclick = () => choose(b.dataset.t); });
    $('md-useid').onclick = () => { const id = num($('md-id').value, 0); if (id < 100 || id > 65535) { E.toast('Digite o id de um item.', true); return; } choose(id); $('md-tip').textContent = `Item ${id} na mão.`; };
    $('md-name').oninput = () => { m.name = $('md-name').value; }; $('md-kind').onchange = () => { const v = $('md-kind').value; edit(() => { m.kind = v; }); }; $('md-theme').onchange = () => { P.theme = $('md-theme').value; store.set('models', P); redo(); };
    $('md-undo').onclick = () => step(back, fwd); $('md-redo').onclick = () => step(fwd, back); $('md-rot').onclick = () => edit(() => { m = M.rotate(m); }); $('md-mir').onclick = () => edit(() => { m = M.mirror(m); });
    // the size is asked inside the studio: a second window would close this one
    $('md-size').onclick = () => { const p = $('md-tip'); p.innerHTML = `Largura <input class="input" id="md-w" type="number" min="3" max="${M.MAX}" value="${m.w}"> Altura <input class="input" id="md-h" type="number" min="3" max="${M.MAX}" value="${m.h}"> <button class="btn-chip" type="button" id="md-resize">Mudar</button>`; $('md-resize').onclick = () => edit(() => { m = M.resize(m, num($('md-w').value, m.w), num($('md-h').value, m.h)); }); };
    const keyed = (ev) => { if (!live || !$('md-cv')) { window.removeEventListener('keydown', keyed, true); return; } if (/^(INPUT|SELECT)$/.test(ev.target.tagName)) return; const k = ev.key.toLowerCase(); if ((ev.ctrlKey || ev.metaKey) && (k === 'z' || k === 'y')) { ev.preventDefault(); ev.stopPropagation(); if (k === 'y' || ev.shiftKey) step(fwd, back); else step(back, fwd); } };
    window.addEventListener('keydown', keyed, true);
    const leave = () => { live = false; window.removeEventListener('keydown', keyed, true); U.closeModal(); };
    box.querySelector('[data-close]').onclick = () => { const b = box.querySelector('[data-close]'); if (copy() !== begun && !b.dataset.sure) { b.dataset.sure = '1'; E.toast('Há mudanças sem salvar. Clique de novo para sair sem salvar.', true); return; } leave(); };
    const save = async () => { m.name = $('md-name').value.trim() || 'Sem nome'; m = M.norm(m); if (!m.key) m.key = own || `m${Date.now().toString(36)}`; const l = mine(), i = l.findIndex((q) => q.key === m.key); if (i < 0) l.unshift(m); else l[i] = m; await keep(l); leave(); if (T.panel === 'models') panels.models(); else U.panelTo('models'); E.toast(`Modelo ${m.name} salvo.`); };
    on('md-save', save); on('md-put', async () => { const bad = M.check(m, E.cat).find((q) => q.bad); if (bad) throw new Error(bad.text); await save(); await modelStamp(m); });
    mark(); redo();
  }
  E.studio = studio;
})();
