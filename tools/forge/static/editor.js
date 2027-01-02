/* Cinders Forge map editor, the tools and panels (tab Editor). Rules: editor_core.js, generators: editor_gen.js, view: editor_view.js. */
(() => {
  'use strict';
  const E = window.ForgeEd, C = E.C, G = window.ForgeGen, K = window.ForgeLearned, B = window.ForgeBoss, Fx = window.ForgeFx, { $, store } = E, { key, unkey, idOf } = C;
  /** text for the page: every value that is not markup of this file goes through here */
  const esc = (v) => String(v === undefined || v === null ? '' : v).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
  const H = (id, html) => { $(id).innerHTML = html; };
  const seed = () => 1 + Math.floor(Math.random() * 999999);
  const num = (v, d) => { const n = parseInt(v, 10); return Number.isFinite(n) ? n : d; };
  const T = { tool: 'sel', size: 1, shape: 'square', density: 1, wandKind: 'auto', wandShare: 1, ground: '', wall: '', doodads: [], item: 0, carpet: '', edge: '', edgeInner: false, zone: 1, house: 0, creature: '', secs: 60, eraser: 'things', partner: '', tab: 'ground', q: '', clip: null, panel: 'mini' };
  E.T = T;

  const TOOLS = [
    ['sel', 'Selecionar', 'V', 'Arraste para selecionar. Shift soma, Ctrl tira.'], ['wand', 'Varinha', 'W', 'Seleciona o chão ou a parede tocada. Alt + roda muda a área.'], ['ground', 'Chão', 'B', 'Pinta chão com borda automática.'],
    ['bucket', 'Balde', 'F', 'Preenche uma área fechada com o chão ativo.'], ['wall', 'Parede', 'P', 'Paredes que se alinham sozinhas.'], ['door', 'Porta', 'O', 'Troca um trecho de parede por porta.'], ['doodad', 'Decoração', 'D', 'Espalha decoração. Ctrl + clique na paleta mistura grupos.'],
    ['carpet', 'Tapete', 'T', 'Peças com borda própria sobre o chão.'], ['item', 'Item', 'I', 'Coloca um item qualquer pelo id.'], ['edge', 'Borda à mão', 'L', 'Desenha só a borda em volta do traço, sem chão.'], ['mountain', 'Montanha', 'M', 'Pinta rocha e cria o topo no andar de cima.'],
    ['erase', 'Borracha', 'X', 'Apaga coisas, o item do topo ou o tile inteiro.'], ['zone', 'Zona', 'Z', 'Proteção, sem PvP, PvP, sem logout.'], ['house', 'Casa', 'H', 'Marca os tiles da casa ativa.'], ['creature', 'Criatura', 'C', 'Coloca criaturas. Botão direito tira.'], ['note', 'Nota', 'N', 'Arraste uma área e escreva uma nota.'], ['line', 'Traçado', 'Shift+T', 'Rio, trilha, muro ou decoração por uma curva de pontos.'], ['ruler', 'Régua', 'Shift+R', 'Arraste para medir. Esc apaga a medida.'],
  ];
  const TABS = [['ground', 'Chão'], ['wall', 'Paredes'], ['doodad', 'Decoração'], ['item', 'Itens'], ['carpet', 'Tapetes'], ['edge', 'Bordas'], ['creature', 'Criaturas'], ['fav', 'Favoritos'], ['mine', 'Minhas']];
  const PANELS = [['mini', 'Minimapa'], ['props', 'Propriedades'], ['scene', 'Cenário'], ['gen', 'Geradores'], ['falls', 'Cachoeiras'], ['models', 'Modelos de prédios'], ['level', 'Criaturas por nível'], ['boss', 'Chefes'], ['season', 'Temporada e eventos'], ['review', 'Revisar composição'], ['rules', 'Decorar por regras'], ['scripts', 'Meus scripts'], ['clips', 'Recortes guardados'], ['camera', 'Passeio de câmera'], ['fx', 'Efeitos e clima'], ['select', 'Seleção'], ['search', 'Pesquisar'], ['diag', 'Diagnóstico'], ['compare', 'Comparar mapas'], ['way', 'Caminho entre dois pontos'], ['ref', 'Imagem de referência'], ['teach', 'Aprender'], ['learn', 'Famílias'], ['looks', 'Agrupar por aparência'], ['notes', 'Notas'], ['world', 'Casas e cidades'], ['mechs', 'Mecanismos'], ['quest', 'Missões'], ['files', 'Arquivos'], ['send', 'Enviar mapa ao jogo'], ['undo', 'Histórico']];

  let said = ''; // the status bar's message
  // ---------------------------------------------------------------- shared helpers
  const lib = () => { const l = E.cat.raw.library || (E.cat.raw.library = {}); return l; };
  async function saveLib() { await E.api('library', { library: lib() }); const facts = E.cat.facts; E.cat = new C.Catalog(E.cat.raw); E.cat.facts = facts; for (const [id, s] of E.sprites) E.cat.learn(id, s.m); palette(); }
  /** the map and the facts of every item in and round `keys`, loaded before a rule works there */
  async function ready(keys, pad) {
    await E.ensureKeys(keys, pad);
    const b = C.boxOf(keys), ids = new Set(), m = pad === undefined ? 10 : pad;
    if (!b) return;
    for (let z = b[2]; z <= b[5]; z++) for (let y = b[1] - m; y <= b[4] + m; y++) for (let x = b[0] - m; x <= b[3] + m; x++) { const t = E.world.get(x, y, z); if (t) for (const i of t[2]) if (!E.cat.facts.has(idOf(i))) ids.add(idOf(i)); }
    await E.facts([...ids]);
  }
  const floorSel = () => [...E.sel];
  function needSel() { if (!E.sel.size) throw new Error('Selecione uma área antes.'); return floorSel(); }
  /** runs one edit on the selection: fn(tx, keys, rng) */
  async function onSel(label, fn, pad) {
    try {
      const keys = needSel();
      await ready(keys, pad);
      const tx = E.tx(label), r = C.rng(seed()), out = fn(tx, keys, r), n = E.commit(tx);
      E.toast(typeof out === 'string' ? out : `${label}: ${n} tiles mudaram.`);
    } catch (e) { E.fail(e); }
  }
  const ACCENT = { pantano: 'pântano', agua: 'água', oceano: 'oceano', ceu: 'céu', vulcao: 'vulcão' };
  const word = (q) => { const w = q.custom ? q.key : (q.words || [q.key])[1] || q.key; return ACCENT[w] || w; };
  const areaKeys = (w, h) => { const x = Math.floor(E.cam.x - w / 2), y = Math.floor(E.cam.y - h / 2); return C.rectKeys(x, y, x + w - 1, y + h - 1, E.cam.z); };
  function field(label, html, hint) { return `<label class="ed-field"><span>${label}</span>${html}${hint ? `<small class="muted">${hint}</small>` : ''}</label>`; }
  const opts = (rows, cur) => rows.map(([v, l]) => `<option value="${esc(v)}"${String(v) === String(cur) ? ' selected' : ''}>${esc(l)}</option>`).join('');
  const check = (id, label, on) => `<label class="ed-check"><input type="checkbox" id="${id}"${on ? ' checked' : ''}> ${label}</label>`;
  function icon(id, px) { return `<canvas class="ed-icon" data-item="${Number(id)}" width="${px || 36}" height="${px || 36}"></canvas>`; }
  function paintIcons(root) {
    (root || document.querySelector('#view-editor')).querySelectorAll('canvas[data-item]').forEach((cv) => {
      const id = Number(cv.dataset.item), sp = E.sprites.get(id);
      if (!sp) { E.want(id); return; }
      if (cv.dataset.done) return;
      cv.dataset.done = '1';
      const g = cv.getContext('2d'), w = cv.width; g.imageSmoothingEnabled = false;
      if (!sp.bmp) { g.fillStyle = sp.m.c ? E.colour(sp.m.c) : '#3a332d'; g.fillRect(4, 4, w - 8, w - 8); return; }
      const W = sp.m.w * 32, H2 = sp.m.h * 32, k = Math.min(w / W, w / H2, 1.125); g.drawImage(sp.bmp, sp.m.x, sp.m.y, W, H2, (w - W * k) / 2, (w - H2 * k) / 2, W * k, H2 * k);
    });
    (root || document).querySelectorAll('img[data-look]').forEach((im) => { if (!im.src) im.src = E.lookUrl(im.dataset.look.split('.')); });
  }
  let iconTimer = null;
  E.onSprites = () => { clearTimeout(iconTimer); iconTimer = setTimeout(() => { paintIcons(); if (T.panel === 'props') panels.props(); }, 60); };
  const itemName = (id) => { const s = E.sprites.get(id); return (s && s.m.n) || 'item ' + id; };
  const lookFor = new Map();
  E.lookOf = (name) => { if (!lookFor.size && E.cat) for (const c of E.cat.creatures) lookFor.set(c.name.toLowerCase(), c.look); return lookFor.get(String(name).toLowerCase()); };

  // ---------------------------------------------------------------- modal
  function modal(title, html, wide) {
    H('ed-modal', `<div class="modal ${wide ? 'ed-modal-wide' : 'modal-lg'}" role="dialog" aria-modal="true" aria-label="${esc(title)}"><div class="modal-head"><h2>${esc(title)}</h2><button class="btn-chip" type="button" data-close aria-label="Fechar">×</button></div><div class="modal-body">${html}</div></div>`);
    $('ed-modal').classList.remove('hidden');
    $('ed-modal').querySelector('[data-close]').onclick = closeModal;
    paintIcons($('ed-modal'));
    const f = $('ed-modal').querySelector('input,select,textarea'); if (f) f.focus();
    return $('ed-modal');
  }
  function closeModal() { $('ed-modal').classList.add('hidden'); H('ed-modal', ''); }
  /** a small form in a modal: fields [[id, label, value, kind]], resolves with the values or null */
  function ask(title, fields, ok) {
    return new Promise((done) => {
      const m = modal(title, `<form id="ed-ask">${fields.map(([id, label, value, kind]) => field(label, kind === 'area' ? `<textarea class="input" name="${id}" rows="5">${esc(value || '')}</textarea>` : Array.isArray(kind) ? `<select class="select" name="${id}">${opts(kind, value)}</select>` : `<input class="input" name="${id}" type="${kind || 'text'}" value="${esc(value === undefined ? '' : value)}">`)).join('')}<div class="ed-row ed-end"><button class="btn btn-primary" type="submit">${esc(ok || 'Aplicar')}</button></div></form>`);
      let answered = false;
      m.querySelector('form').onsubmit = (ev) => { ev.preventDefault(); answered = true; const v = Object.fromEntries(new FormData(ev.target)); closeModal(); done(v); };
      m.querySelector('[data-close]').onclick = () => { closeModal(); if (!answered) done(null); };
    });
  }

  // ---------------------------------------------------------------- the tool in the hand
  const brush = (x, y) => C.brushPoints(x, y, T.size, T.shape).map(([a, b]) => key(a, b, E.cam.z));
  function setTool(t) {
    T.tool = t; E.ghost = E.ghost && E.ghost.paste ? null : E.ghost;
    const tab = { ground: 'ground', bucket: 'ground', wall: 'wall', door: 'wall', doodad: 'doodad', carpet: 'carpet', item: 'item', edge: 'edge', creature: 'creature' }[t];
    if (tab && T.tab !== tab && !['fav', 'mine'].includes(T.tab)) T.tab = tab;
    toolbar(); toolOptions(); palette(); E.redraw();
  }
  function pickedIcon() { const c = E.cat; if (['ground', 'bucket', 'mountain'].includes(T.tool)) return (c.grounds[T.ground] || { items: [[0]] }).items[0][0]; if (T.tool === 'wall') return ((c.walls[T.wall] || {}).horizontal || [[0]])[0][0]; if (T.tool === 'doodad') return ((c.doodads[T.doodads[0]] || {}).items || [[0]])[0][0]; return T.tool === 'item' ? T.item : 0; }
  let stroke = 0, scatter = C.rng(1);
  /** one dab of the active tool on tiles `keys` */
  function dab(keys, ev) {
    const tx = E.tx((TOOLS.find((t) => t[0] === T.tool) || [])[1]), r = scatter, o = E.edge, z = E.cam.z;
    let side = null;
    switch (T.tool) {
      case 'ground': C.paintGround(tx, keys, T.ground, o, r); break;
      case 'wall': C.paintWall(tx, keys, T.wall, r); break;
      case 'door': keys.forEach((k) => C.placeDoor(tx, k, r)); break;
      case 'doodad': C.paintDoodad(tx, keys, T.doodads, r, T.size === 1 ? 1 : T.density); break;
      case 'carpet': if (E.cat.carpets[T.carpet]) C.paintCarpet(tx, keys, T.carpet, r); break;
      case 'item': if (T.item) keys.forEach((k) => C.placeThing(tx, ...unkey(k), T.item, true)); break;
      case 'erase': C.erase(tx, keys, T.eraser, o, r); break;
      case 'zone': if (T.zone) C.setFlag(tx, keys, T.zone, !ev.altKey); else keys.forEach((k) => { const p = unkey(k), t = tx.get(...p); if (t) tx.set(...p, [0, t[1], t[2]]); }); break;
      case 'house': C.setHouse(tx, keys, ev.altKey ? 0 : T.house); break;
      case 'mountain': {
        C.paintGround(tx, keys, T.ground && E.cat.grounds[T.ground].solid ? T.ground : 'mountain', o, r);
        if (z > 0 && z !== 8) for (const k of keys) { const [x, y] = unkey(k); if (C.N8.every(([a, b]) => { const g = E.cat.grounds[E.cat.groundName(tx.get(x + a, y + b, z))]; return g && g.solid; }) && !tx.get(x, y, z - 1)) C.setGround(tx, x, y, z - 1, (E.cat.grounds[T.partner] || E.cat.grounds['cinders thick lush grass'] || E.cat.grounds.cave).items, r); }
        break;
      }
      case 'creature': side = { label: 'Criatura', spawns: addCreature(unkey(keys[0]), T.creature) }; break;
      default: return;
    }
    E.commit(tx, side, stroke);
  }
  function addCreature([x, y, z], name) {
    if (!name) return E.spawns;
    const c = E.cat.creatures.find((q) => q.name === name), m = [name, 0, 0, T.secs, c && c.npc ? 1 : 0, 2];
    if (E.spawns.some((s) => s.z === z && s.m.some((q) => s.x + q[1] === x && s.y + q[2] === y))) return E.spawns;
    const i = E.spawns.findIndex((s) => s.z === z && Math.abs(s.x - x) <= s.r && Math.abs(s.y - y) <= s.r);
    if (i < 0) return [...E.spawns, { x, y, z, r: 3, m: [m] }];
    const s = E.spawns[i]; m[1] = x - s.x; m[2] = y - s.y;
    return E.spawns.map((q, n) => (n === i ? Object.assign({}, q, { m: [...q.m, m] }) : q));
  }
  const dropCreatures = (inside) => C.splitSpawns(E.spawns, inside)[1];
  /** the highest house number of the map: of the list, and of tiles whose house is gone from it. Read once for each open map */
  async function houseTop() { const map = E.map; if (E.topHouse === undefined) { const got = await job('house-top', {}, 'Vendo as casas'); if (E.map !== map) throw new Error('Outro mapa foi aberto.'); E.topHouse = got.top; } return topHouse(); }
  const topHouse = () => (E.topHouse = E.houses.reduce((m, h) => Math.max(m, h.id), E.topHouse || 0));

  // ---------------------------------------------------------------- clipboard, selection commands
  // each waits for the map round its tiles and for the one before it (E.inTurn): what is not loaded would be copied and written as empty
  const refusedNote = () => { if (E.refused) { E.toast(`${E.refused} tiles ficaram de fora (máscara, área trancada ou mapa ainda carregando).`, true); E.refused = 0; } };
  /** the selection as it is now, for a command that has to wait: fn(keys, inside) */
  function withSel(fn) {
    let keys; try { keys = needSel(); } catch (e) { E.fail(e); return undefined; }
    const map = E.map, set = new Set(keys);
    return E.inTurn(async () => { let world; do { if (E.map !== map) return; world = E.world; await ready(keys, 2); } while (E.world !== world); await fn(keys, (x, y, z) => set.has(key(x, y, z))); });
  }
  function clear(label, keys, inside) { const tx = E.tx(label); keys.forEach((k) => tx.set(...unkey(k), null)); C.borderize(tx, keys, E.edge); E.commit(tx, { spawns: dropCreatures((x, y, z) => inside(x, y, z) && E.allow(x, y, z)) }); refusedNote(); }
  function copy(cut) {
    return withSel((keys, inside) => {
      const clip = C.copyKeys(E.world, keys); if (!clip) throw new Error('A seleção está vazia.');
      const b = clip.from; clip.spawns = C.shifted(C.splitSpawns(E.spawns, inside)[0], -b[0], -b[1], -b[2]); T.clip = clip;
      E.toast(`${clip.tiles.length} tiles na área de transferência. Ctrl+V cola, R gira, Y espelha.`);
      if (cut) clear('Recortar', keys, inside);
    });
  }
  function startPaste() { return E.inTurn(() => { if (!T.clip) { E.toast('Nada copiado.', true); return; } E.ghost = { paste: T.clip }; movePaste(); }); }
  function movePaste(at) {
    const g = E.ghost;
    if (!g || !g.paste || !(at || E.hover)) return;
    if (g.stamp) { moveStamp(g); return; }
    const tx = E.tx('Colar'), [x, y] = at || E.hover, c = g.paste;
    g.at = [x, y, E.cam.z]; g.tx = tx; g.keys = new Set(C.pasteClip(tx, c, x, y, E.cam.z, { merge: g.merge, auto: E.edge.onPaste }));
    g.spawns = (c.spawns || []).map((s) => Object.assign({}, s, { x: s.x + x, y: s.y + y, z: s.z + E.cam.z }));
    E.redraw();
  }
  async function dropPaste(stay) {
    const g = E.ghost, at = E.hover, z = E.cam.z;
    if (g.stamp) { await dropStamp(g); return; }
    await E.inTurn(async () => {
      if (E.ghost !== g) return;
      // every tile the clip covers, not only those that are loaded already
      const to = g.paste.tiles.map((t) => [at[0] + t[0], at[1] + t[1], z + t[2]]).filter((p) => p[0] >= 0 && p[1] >= 0 && p[2] >= 0 && p[0] < 65536 && p[1] < 65536 && p[2] < 16).map((p) => key(...p));
      await ready(to, 2); if (E.ghost !== g || E.cam.z !== z) return;
      movePaste(at);
      const n = E.commit(g.tx, { spawns: g.spawns.length ? [...E.spawns, ...g.spawns] : E.spawns });
      E.sel = new Set(g.keys); E.ghost = stay ? { paste: g.paste } : null;
      E.toast(`${n} tiles colados.`); refusedNote(); if (stay) movePaste(); panel(); E.redraw();
    });
  }
  // a stamp builds itself again wherever the mouse is: {label, build(tx, x, y, z, seed) -> {keys, add, info} or {why}, turn(flip), pad, up}
  function startStamp(s) { E.ghost = { paste: { tiles: [] }, stamp: s, seed: seed() }; if (!E.hover) E.hover = [Math.floor(E.cam.x), Math.floor(E.cam.y)]; movePaste(); }
  const around = (s) => { const [x, y] = E.hover, z = E.cam.z, p = s.pad || 12; return E.ensure(x - p, y - p, x + p, y + p, Math.max(0, z - (s.up || 0)), z, 2); };
  function moveStamp(g) {
    const s = g.stamp, [x, y] = E.hover, z = E.cam.z, place = [x >> 3, y >> 3, z].join();
    if (g.place !== place) { g.place = place; around(s).then(() => { if (E.ghost === g) moveStamp(g); }).catch(E.fail); }
    const tx = E.tx(s.label), got = s.build(tx, x, y, z, g.seed), bad = got.why || !got.keys || !got.keys.length;
    g.pic = got.why ? null : got.pic; g.got = got; g.tx = bad ? null : tx; g.all = bad ? null : got.keys; g.keys = bad ? null : new Set(got.keys.filter((k) => unkey(k)[2] === z)); status(got.why || got.info || ''); E.redraw();
  }
  async function dropStamp(g) {
    if (g.busy) return; g.busy = true;
    if (g.stamp.drop) { try { await E.flush(); if (await g.stamp.drop(...E.hover, E.cam.z)) E.ghost = null; E.redraw(); } catch (e) { E.fail(e); } finally { g.busy = false; } return; }
    try {
      await around(g.stamp); if (E.ghost !== g) return; moveStamp(g); if (g.all) { await ready(g.all, 2); if (E.ghost !== g) return; moveStamp(g); }
      const got = g.got; if (!g.tx) { E.toast(got.why || 'Nada para colocar aqui.', true); return; }
      const side = {}; if ((got.add || {}).houses && got.add.houses.length) { await houseTop(); if (E.ghost !== g) return; } addSides(g.tx, got.add || {}, side); const n = E.commit(g.tx, Object.assign(side, { label: g.stamp.label, fx: { biome: T.stampTheme } }));
      E.toast(`${g.stamp.label}: ${n} tiles. Ctrl+Z desfaz.`); g.seed = seed(); g.tx = null; g.all = g.keys = null; E.redraw(); // the next one shows when the mouse moves
    } catch (e) { E.fail(e); } finally { g.busy = false; }
  }
  function del() { return E.sel.size ? withSel((keys, inside) => clear('Apagar', keys, inside)) : undefined; }
  /** a move or a turn of the selection: loads where it stands and where it goes, and does all of it or nothing */
  function carrySel(label, to, make) {
    const sel = E.sel;
    return withSel(async (keys) => {
      const all = to(keys); if (all) await ready([...keys, ...all], 2);
      const tx = E.tx(label), got = make(tx, keys);
      if (got.why) { E.toast(got.why, true); E.redraw(); return; }
      const n = E.commit(tx, { spawns: got.spawns }); if (E.sel === sel) E.sel = new Set(got.keys);
      E.toast(`${label}: ${n} tiles mudaram.`); refusedNote(); E.redraw();
    });
  }
  function rotateSel(flip) {
    if (E.ghost && E.ghost.stamp) { if (E.ghost.stamp.turn) { E.ghost.stamp.turn(flip); movePaste(); } return; }
    if (E.ghost && E.ghost.paste) { E.ghost.paste = T.clip = flip ? C.mirrorClip(E.ghost.paste) : C.rotateClip(E.ghost.paste); movePaste(); return; }
    carrySel(flip ? 'Espelhar' : 'Girar', (keys) => C.turnKeys(keys, flip), (tx, keys) => C.turnSel(tx, keys, flip, E.spawns, E.edge));
  }

  // ---------------------------------------------------------------- previews of generators: up to four, then one is kept
  /** build(seed) -> {tx, side?, keys, info}; shows variation n of the draft */
  const frame = () => new Promise((r) => { requestAnimationFrame(() => setTimeout(r, 0)); });
  /** the black a player would see round a draft, filled (G.fillBlack); d.fill names the theme, or 'auto' */
  async function fillDraft(d, s) {
    const b = C.boxOf(d.keys); if (!b) return 0;
    await ready([key(b[0], b[1], b[2]), key(b[3], b[4], b[5])], 12); if (b[5] < 7) await E.ensure(b[0], b[1], b[3], b[4], b[5] + 1, 7, 18);
    const made = G.fillBlack(d.tx, d.keys, d.fill, s); d.keys = d.keys.concat(made); return made.length;
  }
  /** box [x0, y0, x1, y1]: where the veil with the progress lies while a big area is made */
  async function draft(label, build, count, prep, box) {
    const big = box && (box[2] - box[0] + 1) * (box[3] - box[1] + 1) * count > 1500 && Fx.cfg.quality !== 'off', t0 = performance.now(), world = E.world, say = async (l, part) => { if (!big) return; if (!E.veil) E.veil = { box, z: E.cam.z, at: performance.now() }; Object.assign(E.veil, { label: l, part }); E.redraw(); await frame(); await frame(); };
    try {
      await say('Lendo o lugar', 0.05); if (prep) await prep();
      const list = [], g = T.gen || {};
      for (let i = 0; i < count; i++) {
        const s = seed(), at = (k) => 0.1 + 0.85 * (i + k) / count; await say(count > 1 ? `Montando ${i + 1} de ${count}` : 'Montando', at(0)); const d = await build(s); d.seed = s;
        if (d.fill && g.fill !== false) { await say('Fechando em volta', at(0.6)); const n = await fillDraft(d, s); if (n) d.info = `${d.info ? d.info + ' · ' : ''}${n} tiles em volta`; }
        list.push(d);
      }
      await say('Pronto', 1); if (big && performance.now() - t0 < 520) await new Promise((r) => { setTimeout(r, 520 - (performance.now() - t0)); });
      if (E.world !== world) return; // another map was opened meanwhile
      E.draft = { label, build, list, at: 0, count, prep, box }; show(0);
    } catch (e) { E.fail(e); } finally { if (E.veil) { E.veil.gone = performance.now(); E.redraw(); } }
  }
  function show(i) {
    const d = E.draft; d.at = i; const v = d.list[i];
    E.ghost = { tx: v.tx, all: v.keys, keys: v.keys.length < 60000 ? new Set(v.keys.filter((k) => unkey(k)[2] === E.cam.z)) : null, spawns: (v.side && v.side.add && v.side.add.spawns) || [] };
    draftBar(); E.redraw();
  }
  function draftBar() {
    const d = E.draft, bar = $('ed-draft');
    bar.classList.toggle('hidden', !d);
    if (!d) return;
    const v = d.list[d.at];
    bar.innerHTML = `<b>${esc(d.label)}</b>${d.list.length > 1 ? d.list.map((q, i) => `<button class="btn-chip${i === d.at ? ' active' : ''}" type="button" data-v="${i}">V${i + 1}</button>`).join('') : ''}<span class="muted mono">semente ${v.seed}${v.info ? ' · ' + esc(v.info) : ''}</span><button class="btn btn-primary" type="button" data-ok>Confirmar</button><button class="btn btn-secondary" type="button" data-more>Outras</button><button class="btn btn-secondary" type="button" data-no>Cancelar</button>`;
    bar.querySelectorAll('[data-v]').forEach((b) => { b.onclick = () => show(Number(b.dataset.v)); });
    bar.querySelector('[data-ok]').onclick = keepDraft; bar.querySelector('[data-no]').onclick = dropDraft;
    bar.querySelector('[data-more]').onclick = () => draft(d.label, d.build, d.count, d.prep, d.box);
  }
  /** the houses and birth places a build brings, as new entries of the map */
  function addSides(tx, add, side) {
    if (add.houses && add.houses.length) {
      let id = topHouse(); side.houses = E.houses.slice();
      for (const h of add.houses) { id++; side.houses.push({ id, name: `Casa ${id}`, entry: h.entry, rent: 0, town: (E.towns[0] || {}).id || 1 }); C.setHouse(tx, h.keys || C.rectKeys(h.x0, h.y0, h.x1, h.y1, h.z), id); }
    }
    if (add.towns && add.towns.length) { let id = E.towns.reduce((m, t) => Math.max(m, t.id), 0); side.towns = [...E.towns, ...add.towns.map((p) => { id++; return { id, name: `Cidade ${id}`, pos: p }; })]; }
  }
  async function keepDraft() {
    const d = E.draft; if (!d) return;
    const v = d.list[d.at], add = (v.side && v.side.add) || {}, side = {};
    if (v.tx.world !== E.world) { dropDraft(); E.toast('O mapa mudou por baixo da prévia. Gere de novo.', true); return; }
    if (add.houses && add.houses.length) { try { await houseTop(); } catch (e) { E.fail(e); return; } if (E.draft !== d || d.list[d.at] !== v) return; }
    if (add.spawns && add.spawns.length) side.spawns = [...(v.before ? v.before().spawns : E.spawns), ...add.spawns];
    addSides(v.tx, add, side);
    const n = E.commit(v.tx, Object.assign(side, { label: d.label, fx: v.fx }));
    if (add.notes && add.notes.length) { E.notes = [...E.notes, ...add.notes.map((q) => note(q.text, '', [q.pos[0], q.pos[1], q.pos[0], q.pos[1], q.pos[2]]))]; saveNotes(); }
    dropDraft(); E.toast(`${d.label}: ${n ? n + ' tiles no mapa' : 'pronto'}. Ctrl+Z desfaz.`); panel();
  }
  // another map: the bar of a draft and the active house were of the one before
  const viewReset = E.reset;
  E.reset = (state) => { viewReset(state); T.house = 0; E.topHouse = undefined; draftBar(); };
  function dropDraft() { E.draft = null; E.ghost = null; draftBar(); E.redraw(); }

  // ---------------------------------------------------------------- pointer
  let from = null, space = false, wheelShare = 0;
  function bindCanvas(cv) {
    const pos = (ev) => { const r = cv.getBoundingClientRect(); return [ev.clientX - r.left, ev.clientY - r.top]; };
    cv.addEventListener('contextmenu', (ev) => ev.preventDefault());
    // a file dropped on the map: XML loads spawns or houses, a map opens (Shift: is brought into the open one)
    cv.parentElement.addEventListener('dragover', (ev) => ev.preventDefault());
    cv.parentElement.addEventListener('drop', (ev) => { const f = ev.dataTransfer.files[0]; if (!f || !/\.(otbm|otgz|gz|zip|xml)$/i.test(f.name)) return; ev.preventDefault(); ev.stopPropagation(); sendFile(f, /xml$/i.test(f.name) ? 'xml' : ev.shiftKey && E.map ? 'import' : 'open'); });
    cv.addEventListener('pointerdown', async (ev) => {
      if (!E.map) return;
      cv.focus(); hideMenu();
      const p = pos(ev), t = E.tileAt(...p);
      if (E.play) { if (ev.button === 0) { E.play.goal = t; } return; }
      if (ev.button === 1 || space || (ev.button === 0 && T.tool === 'hand')) { from = { pan: p, cam: [E.cam.x, E.cam.y] }; cv.setPointerCapture(ev.pointerId); return; }
      if (E.picking && ev.button === 0) { const f = E.picking.done; E.pick(null); f([...t, E.cam.z]); return; }
      if (E.picking && ev.button === 2) { E.pick(null); return; }
      if (T.tool === 'line') { E.lineClick(t, ev); return; }
      if (T.tool === 'ruler' && ev.button === 0) { from = { ruler: t }; E.ruler = { a: t, b: t, z: E.cam.z }; cv.setPointerCapture(ev.pointerId); E.redraw(); return; }
      if (ev.button === 2) { if (T.tool === 'creature') { E.commit(null, { label: 'Tirar criatura', spawns: dropCreatures((x, y, z) => x === t[0] && y === t[1] && z === E.cam.z) }); return; } if (E.ghost && E.ghost.paste) { E.ghost = null; E.redraw(); return; } menu(ev, t); return; }
      if (ev.button !== 0) return;
      if (E.draft) { E.toast('Confirme ou cancele a prévia antes.', true); return; }
      if (E.ghost && E.ghost.paste) { dropPaste(ev.shiftKey); return; }
      if (T.tool === 'sel' || T.tool === 'note') {
        const inside = T.tool === 'sel' && E.sel.has(key(...t, E.cam.z)) && !ev.shiftKey && !ev.ctrlKey && !ev.metaKey;
        from = inside ? { move: t } : { rect: t, add: ev.shiftKey, cut: ev.ctrlKey || ev.metaKey }; if (from.rect) E.drag = { rect: [...t, ...t], tool: T.tool === 'sel' ? 'sel' : '' }; cv.setPointerCapture(ev.pointerId); E.redraw(); return;
      }
      if (T.tool === 'wand') { wandAt(t, ev); return; }
      if (T.tool === 'bucket') { bucketAt(t); return; }
      if (T.tool === 'edge') { from = { paint: true, last: t, keys: new Set(brush(...t)) }; cv.setPointerCapture(ev.pointerId); return; }
      if (['ground', 'mountain', 'wall', 'doodad', 'item', 'creature'].includes(T.tool) && !{ ground: T.ground, mountain: 1, wall: T.wall, doodad: T.doodads.length, item: T.item, creature: T.creature }[T.tool]) { E.toast('Escolha algo na paleta antes.', true); return; }
      if (T.tool === 'house' && !ev.altKey && !E.houses.some((h) => h.id === T.house)) { T.house = 0; panelTo('world'); E.toast('Crie ou escolha uma casa antes.', true); return; }
      if (ev.shiftKey && BOXED.has(T.tool)) { from = { box: t }; E.drag = { rect: [...t, ...t], tool: T.tool }; cv.setPointerCapture(ev.pointerId); E.redraw(); return; }
      stroke = Date.now(); scatter = C.rng(seed()); from = { paint: true, last: t, seen: new Set() }; cv.setPointerCapture(ev.pointerId); paintAt(t, ev);
    });
    cv.addEventListener('pointermove', (ev) => {
      if (!E.map) return;
      const p = pos(ev), t = E.tileAt(...p), moved = !E.hover || E.hover[0] !== t[0] || E.hover[1] !== t[1];
      E.hover = t; E.mouse = p;
      if (from && from.pan) { E.cam.x = from.cam[0] - (p[0] - from.pan[0]) / E.cam.tile; E.cam.y = from.cam[1] - (p[1] - from.pan[1]) / E.cam.tile; E.redraw(); return; }
      if (!moved) return;
      if (from && from.ruler) E.ruler.b = t;
      else if (from && (from.rect || from.box)) { E.drag = { rect: [...(from.rect || from.box), ...t], tool: E.drag && E.drag.tool }; }
      else if (from && from.move) { if (!from.clip) { from.clip = C.copyKeys(E.world, floorSel()); } if (from.clip) { const tx = E.tx('Mover'); floorSel().forEach((k) => tx.set(...unkey(k), null)); const b = from.clip.from; from.to = new Set(C.pasteClip(tx, from.clip, b[0] + t[0] - from.move[0], b[1] + t[1] - from.move[1], b[2], { merge: true })); E.ghost = { tx, keys: from.to }; } }
      else if (from && from.paint) { for (const q of C.line(...from.last, ...t).slice(1)) if (from.keys) brush(...q).forEach((k) => from.keys.add(k)); else paintAt(q, ev); from.last = t; }
      else if (E.ghost && E.ghost.paste) movePaste();
      E.redraw(); status(); card();
    });
    cv.addEventListener('pointerup', (ev) => {
      const f = from; from = null;
      if (!f || f.pan || f.ruler) return;
      if (f.box) { const b = E.drag.rect; E.drag = null; boxPaint(b, ev).catch(E.fail); E.redraw(); return; }
      if (f.rect) {
        const r = E.drag.rect; E.drag = null;
        if (T.tool === 'note') { newNote([Math.min(r[0], r[2]), Math.min(r[1], r[3]), Math.max(r[0], r[2]), Math.max(r[1], r[3]), E.cam.z]); return; }
        const keys = E.shapeKeys(r, 'sel');
        if (keys.length > 400000) { E.toast('Área grande demais: até 400 mil tiles por seleção.', true); return; }
        if (!f.add && !f.cut) E.sel = new Set();
        const single = keys.length === 1 && !f.add && !f.cut;
        keys.forEach((k) => (f.cut ? E.sel.delete(k) : E.sel.add(k)));
        if (!single && T.deep !== 'um') { const into = E.sel; E.deepKeys(keys).then((l) => { if (E.sel !== into) return; l.forEach((k) => (f.cut ? into.delete(k) : into.add(k))); panel(); E.redraw(); status(); }).catch(E.fail); }
        if (single) panelTo('props'); else panel();
      } else if (f.move) {
        if (f.clip) { const dx = E.hover[0] - f.move[0], dy = E.hover[1] - f.move[1]; E.ghost = null; E.refused = 0; if (dx || dy) carrySel('Mover', (keys) => C.moveKeys(keys, dx, dy), (tx, keys) => C.moveSel(tx, keys, dx, dy, E.spawns, E.edge)); } else { E.sel = new Set([key(...f.move, E.cam.z)]); panelTo('props'); }
      } else if (f.keys && T.edge) { const tx = E.tx('Borda à mão'); C.drawEdge(tx, [...f.keys], T.edge, T.edgeInner); E.commit(tx); } else if (f.keys) E.toast('Escolha uma borda na paleta antes.', true);
      refusedNote(); E.redraw(); status(); ev.preventDefault();
    });
    cv.addEventListener('pointerleave', () => { $('ed-card').classList.add('hidden'); });
    cv.addEventListener('wheel', (ev) => {
      ev.preventDefault(); const d = Math.sign(ev.deltaY);
      if (ev.altKey && T.tool === 'wand') { const s = [0.25, 0.5, 0.75, 1]; T.wandShare = s[Math.max(0, Math.min(3, s.indexOf(T.wandShare) - d))]; toolOptions(); if (wheelShare) wandAt(wheelShare, {}); return; }
      if (ev.ctrlKey || ev.metaKey) { T.size = Math.max(1, Math.min(9, T.size - d)); toolOptions(); E.redraw(); return; }
      if (ev.shiftKey) { floor(d); return; }
      E.zoom(-d, ...pos(ev)); status();
    }, { passive: false });
  }
  function paintAt(t, ev) { if (T.tool === 'creature') { dab([key(...t, E.cam.z)], ev); return; } const keys = brush(...t).filter((k) => (T.tool === 'doodad' || T.tool === 'item') ? !from.seen.has(k) && from.seen.add(k) : true); if (keys.length) dab(keys, ev); }
  function wandAt(t, ev) {
    if (!E.world.get(...t, E.cam.z)) return;
    wheelShare = t;
    const got = C.wand(E.world, E.cat, ...t, E.cam.z, T.wandKind, T.wandShare, 60000);
    if (!ev.shiftKey && !ev.ctrlKey) E.sel = new Set();
    got.keys.forEach((k) => (ev.ctrlKey ? E.sel.delete(k) : E.sel.add(k)));
    E.toast(`${E.sel.size} tiles selecionados${got.open ? ' (a área continua além do que está carregado)' : ''}.`); panel(); E.redraw();
  }
  const BOXED = new Set(['ground', 'mountain', 'wall', 'doodad', 'carpet', 'item', 'erase', 'zone', 'house']);
  /** Shift + drag: the tool over a whole rectangle in one step; a wall goes round its border */
  async function boxPaint(r, ev) {
    const z = E.cam.z, n = (Math.abs(r[2] - r[0]) + 1) * (Math.abs(r[3] - r[1]) + 1); if (n > 60000) throw new Error('Retângulo grande demais: até 60 mil tiles por vez.');
    const keys = E.shapeKeys(r, T.tool), e = { altKey: ev.altKey };
    // the hand may hold another tool, or the view another floor, by the time the map is read
    const hand = Object.fromEntries(['tool', 'ground', 'wall', 'doodads', 'item', 'carpet', 'eraser', 'zone', 'house', 'density', 'partner'].map((k) => [k, T[k]])); hand.size = n === 1 ? T.size : Math.max(2, T.size);
    await ready(keys, 2); const now = Object.fromEntries(Object.keys(hand).map((k) => [k, T[k]])), floorNow = E.cam.z; stroke = Date.now(); scatter = C.rng(seed()); E.refused = 0;
    Object.assign(T, hand); E.cam.z = z; try { dab(keys, e); } finally { Object.assign(T, now); E.cam.z = floorNow; }
    refusedNote(); status(`${Math.abs(r[2] - r[0]) + 1} x ${Math.abs(r[3] - r[1]) + 1}`);
  }
  async function bucketAt(t) {
    if (!T.ground) { E.toast('Escolha um chão na paleta antes.', true); return; }
    await E.ensure(t[0] - 120, t[1] - 120, t[0] + 120, t[1] + 120, E.cam.z, E.cam.z, 0);
    const g = E.cat.groundName(E.world.get(...t, E.cam.z)), got = E.sel.has(key(...t, E.cam.z)) ? { keys: floorSel().filter((k) => unkey(k)[2] === E.cam.z) }
      : C.flood(E.world, ...t, E.cam.z, (q, x, y) => E.world.has(x, y, E.cam.z) && E.cat.groundName(q) === g && !E.cat.wallAt(q), 30000);
    if (got.open) { E.toast('A área é aberta demais. Feche com uma borda ou selecione antes.', true); return; }
    const tx = E.tx('Balde'); C.paintGround(tx, got.keys, T.ground, E.edge, C.rng(seed())); E.commit(tx);
  }
  E.cursor = (g, s, z, box) => {
    if (!E.hover || (E.ghost && E.ghost.paste) || from) { if (!(from && from.paint)) return; }
    const wide = !['sel', 'wand', 'bucket', 'door', 'creature', 'note', 'hand', 'ruler', 'line'].includes(T.tool), keys = wide ? brush(...E.hover) : [key(...E.hover, z)];
    const id = pickedIcon();
    if (id && keys.length === 1 && s >= 10) { const [X, Y] = E.screen(...E.hover); g.globalAlpha = 0.6; E.drawItem(g, id, X, Y, ...E.hover, z, s, 0, 0); g.globalAlpha = 1; }
    for (const k of keys) { const [x, y] = unkey(k); box(g, x, y, s, null, E.world.has(x, y, z) ? '#ffd27a' : '#6b5d4f'); }
  };

  // ---------------------------------------------------------------- play mode: walk the map as a player would
  const walkOk = (x, y, z) => E.cat.walkable(E.world.get(x, y, z), true);
  const hasId = (x, y, z, id) => { const t = E.world.get(x, y, z); return !!t && t[2].some((i) => idOf(i) === id); };
  function togglePlay() {
    if (E.play) { E.play = null; E.toast('Fim do teste.'); } else {
      const t = E.hover && walkOk(...E.hover, E.cam.z) ? E.hover : [Math.floor(E.cam.x), Math.floor(E.cam.y)];
      if (!walkOk(...t, E.cam.z)) { E.toast('Ponha o mouse sobre um tile onde se anda e aperte de novo.', true); return; }
      E.play = { x: t[0], y: t[1], z: E.cam.z, at: 0, keys: new Set(), torch: true }; E.toast('Teste: WASD ou setas andam, E usa escada, L liga a tocha, Esc sai.');
    }
    viewButtons(); E.redraw();
  }
  function stepTo(x, y, z) { const p = E.play; p.x = x; p.y = y; p.z = z; E.cam.x = x + 0.5; E.cam.y = y + 0.5; E.cam.z = z; p.at = performance.now(); E.redraw(); status(); }
  async function moved() {
    const p = E.play, t = E.world.get(p.x, p.y, p.z), pc = E.cat.pieces;
    if (!t) return;
    for (const it of t[2]) if (typeof it === 'object' && it.to) { const [x, y, z] = it.to; await E.ensure(x, y, x, y, z, z); if (E.play && walkOk(x, y, z)) stepTo(x, y, z); return; }
    const fc = t[2].map((i) => [idOf(i), E.cat.fact(idOf(i)).fc]).find(([id, f]) => f || id === pc.hole || id === pc.stairs_up_n || id === pc.stairs_up_w);
    if (!fc) return;
    const way = fc[1] || (fc[0] === pc.hole ? 'down' : fc[0] === pc.stairs_up_w ? 'west' : 'north'), d = { north: [0, -1], south: [0, 1], east: [1, 0], west: [-1, 0] };
    if (way === 'down') { await E.ensure(p.x, p.y, p.x, p.y, p.z + 1, p.z + 1); if (hasId(p.x, p.y, p.z + 1, pc.stairs_up_n)) stepTo(p.x, p.y + 1, p.z + 1); else if (hasId(p.x, p.y, p.z + 1, pc.stairs_up_w)) stepTo(p.x + 1, p.y, p.z + 1); else if (walkOk(p.x, p.y, p.z + 1)) stepTo(p.x, p.y, p.z + 1); } else if (d[way]) { const [a, b] = d[way]; await E.ensure(p.x + a, p.y + b, p.x + a, p.y + b, p.z - 1, p.z - 1); if (walkOk(p.x + a, p.y + b, p.z - 1)) stepTo(p.x + a, p.y + b, p.z - 1); }
  }
  E.tick = (now) => {
    const p = E.play;
    if (!p || now - p.at < 150) return;
    let dx = 0, dy = 0;
    if (p.keys.has('w') || p.keys.has('arrowup')) dy--; if (p.keys.has('s') || p.keys.has('arrowdown')) dy++; if (p.keys.has('a') || p.keys.has('arrowleft')) dx--; if (p.keys.has('d') || p.keys.has('arrowright')) dx++;
    if (!dx && !dy && p.goal) { dx = Math.sign(p.goal[0] - p.x); dy = Math.sign(p.goal[1] - p.y); if (!dx && !dy) p.goal = null; }
    if (!dx && !dy) return;
    // a blocked diagonal slides along the side that is free
    const go = [[dx, dy], [dx, 0], [0, dy]].find(([a, b]) => (a || b) && walkOk(p.x + a, p.y + b, p.z));
    if (!go) { p.goal = null; return; }
    stepTo(p.x + go[0], p.y + go[1], p.z); if (go[0] && go[1]) p.at += 100; moved();
  };

  // ---------------------------------------------------------------- keyboard
  const open = () => !$('ed-modal').classList.contains('hidden');
  function onKey(ev) {
    if (window.ForgeBridge.state.tab !== 'editor' || !E.map) return;
    if (open()) { if (ev.key === 'Escape') { ev.stopImmediatePropagation(); $('ed-modal').querySelector('[data-close]').click(); } return; }
    const typing = /^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement.tagName) && document.activeElement.type !== 'checkbox', ctrl = ev.ctrlKey || ev.metaKey, k = ev.key.toLowerCase();
    const stop = () => { ev.preventDefault(); ev.stopImmediatePropagation(); };
    if (ctrl && k === 's') { stop(); doSave(); return; }
    if (typing) { if (ev.key === 'Escape') document.activeElement.blur(); return; }
    if (ev.altKey && /^Digit\d$/.test(ev.code) && !E.play) { stop(); E.usePin((Number(ev.code[5]) + 9) % 10); return; }
    if (E.play) { if (k === 'escape') { stop(); togglePlay(); } else if (k === 'l') E.play.torch = !E.play.torch; else if (k === 'e') { const p = E.play; if (hasId(p.x, p.y, p.z, E.cat.pieces.ladder)) E.ensure(p.x, p.y + 1, p.x, p.y + 1, p.z - 1, p.z - 1).then(() => { if (walkOk(p.x, p.y + 1, p.z - 1)) stepTo(p.x, p.y + 1, p.z - 1); }); } else { E.play.keys.add(k); E.play.goal = null; } if (!ctrl) stop(); return; }
    if (!ctrl && E.lineKey && E.lineKey(k)) { stop(); return; }
    if (ctrl) {
      const act = { z: () => (ev.shiftKey ? E.doRedo() : E.doUndo()), y: E.doRedo, c: () => copy(false), x: () => copy(true), v: startPaste, a: selectView, d: () => { copy(false); startPaste(); }, g: goDialog, f: () => panelTo('search'), j: finder, k: finder }[k];
      if (act) { stop(); act(); }
      return;
    }
    const act = { escape: escape, delete: del, backspace: del, ' ': () => { space = true; }, r: () => rotateSel(false), y: () => rotateSel(true), '+': () => E.zoom(1), '=': () => E.zoom(1), '-': () => E.zoom(-1), pageup: () => floor(-1), pagedown: () => floor(1), '[': () => { T.size = Math.max(1, T.size - 1); toolOptions(); E.redraw(); }, ']': () => { T.size = Math.min(9, T.size + 1); toolOptions(); E.redraw(); },
      g: () => flip('grid'), q: () => flip('shade'), k: () => flip('walk'), u: () => flip('ids'), e: () => flip('zones'), s: () => flip('spawns'), a: () => edgeSet('auto', !E.edge.auto), j: finder, '?': shortcuts, enter: () => { if (E.draft) keepDraft(); else togglePlay(); }, '1': () => vary(0), '2': () => vary(1), '3': () => vary(2), '4': () => vary(3),
      arrowleft: () => pan(-3, 0), arrowright: () => pan(3, 0), arrowup: () => pan(0, -3), arrowdown: () => pan(0, 3) }[k];
    if (ev.shiftKey && { l: 1, a: 1, m: 1, b: 1, r: 1, t: 1 }[k]) { stop(); ({ r: () => setTool('ruler'), t: () => setTool('line'), l: () => flip('light'), a: () => flip('lower'), m: maskToggle, b: () => setTool('edge') })[k](); return; }
    if (act) { stop(); act(); return; }
    const t = TOOLS.find((q) => q[2].toLowerCase() === k); if (t) { stop(); setTool(t[0]); }
  }
  const pan = (a, b) => { E.cam.x += a; E.cam.y += b; E.redraw(); status(); };
  const vary = (i) => { if (E.draft && E.draft.list[i]) show(i); };
  function escape() { if (E.picking) E.pick(null); else if (E.draft) dropDraft(); else if (E.ruler) E.ruler = null; else if (E.ghost) { E.ghost = null; } else if (E.hits.length) E.hits = []; else if (E.sel.size) { E.sel = new Set(); panel(); } else if (E.mask) maskToggle(); hideMenu(); E.redraw(); }
  function selectView() { const [a, b, c, d] = E.visible(0); E.sel = new Set(C.rectKeys(a, b, c, d, E.cam.z).filter((k) => E.world.get(...unkey(k)))); panel(); E.redraw(); }
  function maskToggle() { if (E.mask) { E.mask = null; E.toast('Máscara desligada.'); } else if (E.sel.size) { E.mask = new Set(E.sel); E.toast('Agora só se pinta dentro da seleção. Shift+M desliga.'); } else E.toast('Selecione a área da máscara antes.', true); E.redraw(); topbar(); }
  function floor(d) { E.cam.z = Math.max(0, Math.min(15, E.cam.z + d)); if (E.draft) show(E.draft.at); if (E.ghost && E.ghost.paste) movePaste(); E.redraw(); status(); }
  function flip(k) { E.setView(k, !E.view[k]); viewButtons(); }
  function edgeSet(k, v) { E.edge[k] = v; store.set('edge', E.edge); toolOptions(); if (k === 'auto') E.toast('Borda automática ' + (v ? 'ligada.' : 'desligada.')); }
  async function goDialog() { const v = await ask('Ir para', [['pos', 'Posição (X, Y, Z)', `${Math.floor(E.cam.x)}, ${Math.floor(E.cam.y)}, ${E.cam.z}`]], 'Ir'); const p = v && v.pos.match(/\d+/g); if (p && p.length >= 2) E.go(+p[0], +p[1], p[2] === undefined ? undefined : Math.min(15, +p[2])); }
  function goBack() { const p = E.back.pop(); if (p) { [E.cam.x, E.cam.y, E.cam.z] = p; E.redraw(); status(); } else E.toast('Nada para voltar.'); }
  function shortcuts() {
    const rows = [...TOOLS.map((t) => [t[2], t[1], t[3]]), ['Ctrl+C / X / V', 'Copiar, recortar, colar', 'R gira e Y espelha. Shift + clique cola de novo.'], ['Ctrl+Z / Ctrl+Y', 'Desfazer e refazer', ''], ['Ctrl+S', 'Gravar', ''], ['Ctrl+G', 'Ir para uma posição', ''], ['Ctrl+K ou J', 'Ir a qualquer coisa', 'Posição em qualquer formato, cidade, casa, nota, criatura, painel, ferramenta, pincel ou item.'], ['Shift + arraste', 'Pintar um retângulo', 'Com a parede, só o contorno.'], ['Roda', 'Zoom', 'Shift troca de andar, Ctrl muda o tamanho do pincel.'], ['Espaço + arraste', 'Mover a visão', ''], ['PgUp / PgDn', 'Trocar de andar', ''], ['Enter', 'Testar andando, ou confirmar a prévia', ''], ['1 a 4', 'Trocar de variação na prévia', ''],
      ['G, Q, K, U, E, S', 'Grade, sombra, passagem, AID/UID, zonas, criaturas', ''], ['Shift+L / Shift+A', 'Luz, andares de baixo', ''], ['Shift+M', 'Pintar só na seleção', ''], ['A', 'Borda automática', ''], ['[ e ]', 'Tamanho do pincel', '']];
    modal('Atalhos', `<table class="ed-table">${rows.map((r) => `<tr><td><kbd>${esc(r[0])}</kbd></td><td>${esc(r[1])}</td><td class="muted">${esc(r[2])}</td></tr>`).join('')}</table>`);
  }
  function finder() {
    const m = modal('Ir a qualquer coisa', '<input class="input" id="ed-find" placeholder="Posição, lugar, painel, pincel, item ou criatura"><div id="ed-find-list" class="ed-list"></div>');
    let rows = [], at = 0;
    const run = async () => {
      const q = C.plain($('ed-find').value.trim()), c = E.cat;
      rows = [...(E.places ? E.places($('ed-find').value.trim()) : []), ...Object.keys(c.grounds).map((n) => ['ground', n, c.grounds[n].items[0][0]]), ...Object.keys(c.walls).map((n) => ['wall', n, c.walls[n].horizontal[0][0]]), ...Object.keys(c.doodads).map((n) => ['doodad', n, c.doodads[n].items[0][0]]), ...c.creatures.map((k) => ['creature', k.name, 0])].filter((r) => r[0] === 'go' || C.plain(r[1].replace(/_/g, ' ')).includes(q)).slice(0, 60);
      if (q) { const d = (await window.ForgeBridge.api('/api/items?q=' + encodeURIComponent(q) + '&limit=60')).data, list = d.items || d.results || d; if (Array.isArray(list)) rows.push(...list.map((i) => ['item', i.name || 'item ' + i.id, i.id])); }
      at = 0; draw();
    };
    const label = { ground: 'chão', wall: 'parede', doodad: 'decoração', creature: 'criatura', item: 'item' };
    const draw = () => { H('ed-find-list', rows.map((r, i) => `<button type="button" class="ed-item${i === at ? ' active' : ''}" data-i="${i}">${r[2] ? icon(r[2], 28) : '<span class="ed-icon"></span>'}<span>${esc(r[1])}</span><small class="muted">${r[0] === 'go' ? esc(r[3]) : label[r[0]]}${r[0] === 'item' ? ' ' + r[2] : ''}</small></button>`).join('') || '<p class="muted">Nada com esse nome.</p>'); $('ed-find-list').querySelectorAll('[data-i]').forEach((b) => { b.onclick = () => take(rows[b.dataset.i]); }); paintIcons(m); };
    const take = (r) => { closeModal(); if (r[0] === 'go') { r[4](); return; } choose(r[0], r[0] === 'item' ? r[2] : r[1]); };
    $('ed-find').oninput = run;
    $('ed-find').onkeydown = (ev) => { if (ev.key === 'ArrowDown' || ev.key === 'ArrowUp') { ev.preventDefault(); at = Math.max(0, Math.min(rows.length - 1, at + (ev.key === 'ArrowDown' ? 1 : -1))); draw(); } else if (ev.key === 'Enter' && rows[at]) { ev.preventDefault(); take(rows[at]); } };
    run();
  }

  // ---------------------------------------------------------------- palette
  function choose(kind, v, mix) {
    const rec = store.get('recent', []).filter((r) => r[0] !== kind || r[1] !== v); store.set('recent', [[kind, v], ...rec].slice(0, 16));
    T.tab = kind; T.q = '';
    if (kind === 'doodad') T.doodads = mix ? (T.doodads.includes(v) ? T.doodads.filter((d) => d !== v) : [...T.doodads, v]) : [v]; else if (kind === 'ground') T.ground = v; else if (kind === 'wall') T.wall = v; else if (kind === 'carpet') T.carpet = v; else if (kind === 'edge') T.edge = v; else if (kind === 'creature') T.creature = v; else if (kind === 'item') T.item = Number(v);
    setTool(kind === 'ground' && (T.tool === 'bucket' || (T.tool === 'mountain' && E.cat.grounds[v].solid)) ? T.tool : kind);
  }
  function entries(tab) {
    const c = E.cat, q = C.plain(T.q), has = (s) => !q || C.plain(String(s).replace(/_/g, ' ')).includes(q);
    const row = (kind, name, id, group, tip) => ({ kind, name, id, group, tip });
    if (tab === 'ground') return Object.entries(c.grounds).filter(([n]) => has(n)).map(([n, g]) => row('ground', n, g.items[0][0], g.custom ? 'Minhas' : g.group, `${g.items.length} variações, ordem ${g.z}`));
    if (tab === 'wall') return Object.entries(c.walls).filter(([n]) => has(n)).map(([n, w]) => row('wall', n, w.horizontal[0][0], w.custom ? 'Minhas' : 'Paredes'));
    if (tab === 'doodad') return Object.entries(c.doodads).filter(([n, d]) => has(n) || has(d.name)).map(([n, d]) => row('doodad', n, d.items[0][0], d.custom ? 'Minhas' : d.light ? 'Com luz' : d.block ? 'Bloqueiam' : 'Soltas', `${d.items.length} variações`));
    if (tab === 'carpet') return Object.entries(c.carpets).filter(([n]) => has(n)).map(([n, d]) => row('carpet', n, Array.isArray(d.centre) ? d.centre[0][0] : d.centre, 'Tapetes'));
    if (tab === 'edge') return Object.entries(c.borders).filter(([n]) => has(n)).map(([n, b]) => { const v = b.find(Boolean); return row('edge', n, Array.isArray(v) ? v[0][0] : v, 'Bordas'); });
    if (tab === 'creature') return c.creatures.filter((k) => has(k.name) || (q && String(k.level) === q)).slice(0, 240).map((k) => Object.assign(row('creature', k.name, 0, k.custom ? 'Minhas' : k.boss ? 'Chefes' : 'Criaturas', k.level ? 'nível ' + k.level : ''), { look: k.look }));
    if (tab === 'item') { const out = []; for (const [n, ids] of Object.entries(c.palettes)) for (const id of ids) if (has(n) || q === String(id) || (E.sprites.has(id) && has(itemName(id)))) out.push(row('item', itemName(id), id, n)); return (/^\d+$/.test(q) && !out.length ? [row('item', itemName(+q), +q, 'Por id')] : out).slice(0, 900); }
    if (tab === 'fav') return (lib().favourites || []).map((f) => resolve(f, 'Favoritos')).concat(store.get('recent', []).map((f) => resolve(f, 'Recentes'))).filter((r) => r && has(r.name));
    return [...entries('ground'), ...entries('wall'), ...entries('doodad'), ...entries('carpet')].filter((e) => e.group === 'Minhas' || e.kind === 'carpet').concat(Object.entries(lib().palettes || {}).flatMap(([n, ids]) => ids.map((id) => row('item', itemName(id), id, n))));
  }
  function resolve([kind, v], group) { const c = E.cat; if (kind === 'item') return { kind, name: itemName(v), id: v, group }; const src = { ground: c.grounds, wall: c.walls, doodad: c.doodads, carpet: c.carpets, edge: c.borders }[kind]; if (kind === 'creature') { const k = c.creatures.find((q) => q.name === v); return k ? { kind, name: v, id: 0, group, look: k.look } : null; } return src && src[v] ? Object.assign(entriesOf(kind, v), { group }) : null; }
  function entriesOf(kind, v) { const q = T.q; T.q = ''; const e = entries(kind).find((r) => r.name === v); T.q = q; return Object.assign({}, e); }
  const active = (e) => (e.kind === 'doodad' ? T.doodads.includes(e.name) : e.kind === 'item' ? T.item === e.id && T.tool === 'item' : T[e.kind] === e.name);
  function palette() {
    if (!E.cat) return;
    H('ed-tabs', TABS.map(([k, l]) => `<button type="button" class="btn-chip${T.tab === k ? ' active' : ''}" data-tab="${k}">${l}</button>`).join(''));
    $('ed-tabs').querySelectorAll('button').forEach((b) => { b.onclick = () => { T.tab = b.dataset.tab; palette(); }; });
    if ($('ed-q').value !== T.q) $('ed-q').value = T.q;
    const list = entries(T.tab), groups = new Map();
    list.forEach((e) => { if (!groups.has(e.group)) groups.set(e.group, []); groups.get(e.group).push(e); });
    const flat = [];
    const cell = (e) => { flat.push(e); return `<button type="button" class="ed-cell${active(e) ? ' active' : ''}" data-e="${flat.length - 1}" title="${esc(e.name)}${e.kind === 'item' ? ' (' + e.id + ')' : ''}${e.tip ? ' · ' + esc(e.tip) : ''}">${e.look ? `<img data-look="${e.look.join('.')}" alt="" loading="lazy">` : icon(e.id)}<span>${esc(e.name.replace(/^cinders /, '').replace(/_/g, ' '))}</span></button>`; };
    H('ed-grid', [...groups].map(([g, es]) => `<details ${groups.size < 7 || T.q || es.some(active) ? 'open' : ''}><summary>${esc(g.replace(/^Cinders /, ''))} <small class="muted">${es.length}</small></summary><div class="ed-cells">${es.map(cell).join('')}</div></details>`).join('') || `<p class="muted ed-pad">${T.tab === 'mine' || T.tab === 'carpet' ? 'Vazio. Crie em "Novo pincel" ou salve a seleção como paleta.' : 'Nada com esse nome.'}</p>`);
    $('ed-grid').querySelectorAll('[data-e]').forEach((b) => {
      const e = flat[b.dataset.e];
      b.onclick = (ev) => choose(e.kind, e.kind === 'item' ? e.id : e.name, (ev.ctrlKey || ev.metaKey) && e.kind === 'doodad');
      b.oncontextmenu = (ev) => { ev.preventDefault(); popup(ev, [[isFav(e) ? 'Tirar dos favoritos' : 'Favoritar', () => fav(e)], [E.isPin(JSON.parse(favKey(e))) ? 'Tirar da barra' : 'Fixar na barra', run(() => E.pin(JSON.parse(favKey(e))))], ...(e.kind === 'doodad' ? [['Como fica no mapa', run(() => E.placeForm(e.name))]] : []), ...(e.kind === 'item' && (lib().palettes || {})[e.group] ? [['Excluir a paleta', run(async () => { delete lib().palettes[e.group]; await saveLib(); })]] : []), ...(e.group === 'Minhas' || e.kind === 'carpet' ? [['Editar', () => editBrush(e.kind, e.name)], ['Excluir', () => dropBrush(e)]] : e.kind !== 'item' && e.kind !== 'creature' && e.kind !== 'edge' ? [['Copiar e editar', () => editBrush(e.kind, e.name, true)]] : [])]); };
    });
    $('ed-grid').querySelectorAll('details').forEach((d) => { d.ontoggle = () => paintIcons(d); });
    $('ed-grid').querySelectorAll('details[open]').forEach((d) => paintIcons(d));
  }
  const favKey = (e) => JSON.stringify([e.kind, e.kind === 'item' ? e.id : e.name]);
  const isFav = (e) => (lib().favourites || []).some((f) => JSON.stringify(f) === favKey(e));
  function fav(e) { const l = lib(), k = favKey(e); l.favourites = isFav(e) ? l.favourites.filter((f) => JSON.stringify(f) !== k) : [...(l.favourites || []), JSON.parse(k)]; saveLib().catch(E.fail); }
  function dropBrush(e) { const l = lib(), k = { ground: 'grounds', wall: 'walls', doodad: 'doodads', carpet: 'carpets', creature: 'creatures' }[e.kind]; if (k === 'creatures') l.creatures = (l.creatures || []).filter((c) => c.name !== e.name); else if (l[k]) delete l[k][e.name]; saveLib().catch(E.fail); }

  // ---------------------------------------------------------------- brush and creature editors
  const rowsText = (rows) => (Array.isArray(rows) ? rows.map(([i, w]) => (w === 1 ? i : i + ':' + w)).join(', ') : rows || '');
  function readRows(text) { return String(text).split(/[,;\s]+/).filter(Boolean).map((p) => p.split(':').map(Number)).filter(([i]) => i > 0 && i < 65536).map(([i, w]) => [i, w > 0 ? w : 1]); }
  function editBrush(kind, name, fresh) {
    const c = E.cat, src = name ? { ground: c.grounds, wall: c.walls, doodad: c.doodads, carpet: c.carpets }[kind][name] : null, slotsOf = kind === 'carpet' ? (src && src.edges) || [] : src && src.borders && src.borders[0] ? c.borders[src.borders[0].border] || [] : [];
    const names = { n: 'norte', e: 'leste', s: 'sul', w: 'oeste', cnw: 'ponta NO', cne: 'ponta NE', csw: 'ponta SO', cse: 'ponta SE', dnw: 'canto NO', dne: 'canto NE', dse: 'canto SE', dsw: 'canto SO' };
    const grid = [['dnw', 'n', 'dne'], ['w', '', 'e'], ['dsw', 's', 'dse'], ['cnw', '', 'cne'], ['csw', '', 'cse']];
    const slots = `<div class="ed-slots">${grid.flat().map((s) => (s ? `<label><small>${names[s]}</small><input class="input" name="s_${s}" value="${esc(rowsText(slotsOf[C.SLOTS.indexOf(s)]))}"></label>` : '<span></span>')).join('')}</div>`;
    const m = modal('Pincel', `<form id="ed-brush"><div class="ed-row">${field('Tipo', `<select class="select" name="kind" ${name && !fresh ? 'disabled' : ''}>${opts([['ground', 'Chão com borda'], ['wall', 'Parede'], ['doodad', 'Decoração'], ['carpet', 'Tapete']], kind)}</select>`)}${field('Nome', `<input class="input" name="name" required value="${esc(name ? (fresh ? name + ' cópia' : name) : '')}">`)}</div>
      <div data-k="ground doodad carpet">${field(kind === 'carpet' ? 'Centro' : 'Itens', `<input class="input" name="items" value="${esc(rowsText(src ? (kind === 'carpet' ? src.centre : src.items) : []))}">`, 'Ids separados por vírgula. Use id:peso para variar a chance.')}</div>
      <div data-k="ground">${field('Ordem', `<input class="input" name="z" type="number" value="${src && src.z !== undefined ? src.z : 3000}">`, 'O chão de ordem maior desenha a borda sobre o de ordem menor.')}${check('eb-solid', 'Rocha: bloqueia a passagem', src && src.solid)}</div>
      <div data-k="ground carpet"><p class="muted">Peças da borda</p>${slots}</div>
      <div data-k="wall">${C.WALL_KINDS.map((k) => field({ horizontal: 'Horizontal', vertical: 'Vertical', corner: 'Quina sudeste', pole: 'Quina noroeste ou poste' }[k], `<input class="input" name="w_${k}" value="${esc(rowsText(src && kind === 'wall' ? src[k] : []))}">`)).join('')}</div>
      <div data-k="doodad">${check('eb-block', 'Bloqueia a passagem', src && src.block)}</div>
      <div id="eb-prev" class="ed-cells"></div><div class="ed-row ed-end"><button class="btn btn-secondary" type="button" id="eb-json">Copiar JSON</button><button class="btn btn-primary" type="submit">Salvar pincel</button></div></form>`, true);
    const f = m.querySelector('form'), read = () => {
      const v = (n) => f.elements[n].value, k = f.elements.kind.value, one = (rows) => (rows.length === 1 ? rows[0][0] : rows.length ? rows : 0), edges = C.SLOTS.map((s) => one(readRows(v('s_' + s))));
      if (k === 'ground') return [k, { items: readRows(v('items')), z: num(v('z'), 3000), solid: $('eb-solid').checked, group: 'Minhas', custom: true, friends: [], borders: edges.some(Boolean) ? [{ align: 'outer', border: v('name'), to: '*' }] : [] }, edges];
      if (k === 'wall') return [k, Object.assign({ custom: true, door: { h: c.pieces.door_h, v: c.pieces.door_v } }, Object.fromEntries(C.WALL_KINDS.map((w) => [w, readRows(v('w_' + w))])))];
      return k === 'carpet' ? [k, { custom: true, centre: readRows(v('items')), edges }] : [k, { items: readRows(v('items')), block: $('eb-block').checked, custom: true, name: v('name'), size: 1 }];
    };
    const sync = () => { const k = f.elements.kind.value; f.querySelectorAll('[data-k]').forEach((d) => d.classList.toggle('hidden', !d.dataset.k.split(' ').includes(k))); const ids = new Set(); JSON.stringify(read(), (q, v) => { if (typeof v === 'number' && v > 99 && q !== 'z') ids.add(v); return v; }); H('eb-prev', [...ids].slice(0, 60).map((i) => icon(i)).join('')); paintIcons(m); };
    f.oninput = sync; sync();
    $('eb-json').onclick = () => window.ForgeBridge.copyText(JSON.stringify(read()));
    f.onsubmit = async (ev) => {
      ev.preventDefault(); const [k, b, edges] = read(), n = f.elements.name.value.trim(), l = lib(), into = { ground: 'grounds', wall: 'walls', doodad: 'doodads', carpet: 'carpets' }[k];
      const empty = k === 'wall' ? !b.horizontal.length || !b.vertical.length : k === 'carpet' ? !b.centre.length : !b.items.length;
      if (!n || empty) { E.toast(k === 'wall' ? 'Parede precisa de horizontal e vertical.' : 'Diga ao menos um item.', true); return; }
      if (k === 'wall') { if (!b.corner.length) b.corner = b.horizontal; if (!b.pole.length) b.pole = b.vertical; }
      (l[into] = l[into] || {})[n] = b; if (edges && b.borders && b.borders.length) (l.borders = l.borders || {})[n] = edges;
      closeModal(); try { await saveLib(); choose(k, n); E.toast('Pincel salvo.'); } catch (e) { E.fail(e); }
    };
  }
  function editCreature() {
    const cur = E.cat.creatures.find((c) => c.name === T.creature) || { name: '', look: [128, 78, 69, 58, 76, 0], level: 0 };
    const m = modal('Criatura', `<form id="ed-cr"><div class="ed-row"><img id="cr-img" class="ed-look" alt=""><div class="ed-grow">${field('Nome', `<input class="input" name="name" required value="${esc(cur.name)}">`, 'O nome tem de existir no servidor. Para criar o monstro de verdade, use a aba Monstros.')}<div class="ed-row">${field('Tipo', `<select class="select" name="npc">${opts([['0', 'Monstro'], ['1', 'NPC']], cur.npc ? 1 : 0)}</select>`)}${field('Nível', `<input class="input" type="number" name="level" value="${cur.level || 0}">`)}</div></div></div><div class="ed-row">${['Look', 'Cabeça', 'Corpo', 'Pernas', 'Pés', 'Addons'].map((l, i) => field(l, `<input class="input" type="number" min="${i && i < 5 ? -1 : 0}" name="l${i}" value="${cur.look[i]}">`)).join('')}</div><div class="ed-row ed-end"><button class="btn btn-secondary" type="button" id="cr-any">Cores ao acaso</button><button class="btn btn-primary" type="submit">Salvar na paleta</button></div></form>`), f = m.querySelector('form');
    const look = () => [0, 1, 2, 3, 4, 5].map((i) => num(f.elements['l' + i].value, 0)), sync = () => { $('cr-img').src = E.lookUrl(look()); };
    f.oninput = sync; sync(); $('cr-any').onclick = () => { E.someColours(Math.random).forEach((c, i) => { f.elements['l' + (i + 1)].value = c; }); sync(); };
    f.onsubmit = async (ev) => { ev.preventDefault(); const l = lib(), n = f.elements.name.value.trim(); l.creatures = [{ name: n, look: look(), level: num(f.elements.level.value, 0), npc: f.elements.npc.value === '1', custom: true }, ...(l.creatures || []).filter((c) => c.name !== n)]; lookFor.clear(); E.looks.clear(); closeModal(); try { await saveLib(); choose('creature', n); } catch (e) { E.fail(e); } };
  }

  // ---------------------------------------------------------------- right-click menu
  function popup(ev, rows) {
    const m = $('ed-menu'); m.innerHTML = rows.map((r, i) => (r ? `<button type="button" data-i="${i}">${esc(r[0])}</button>` : '<hr>')).join('');
    m.classList.remove('hidden'); const w = m.offsetWidth, h = m.offsetHeight; m.style.left = Math.min(ev.clientX, innerWidth - w - 6) + 'px'; m.style.top = Math.min(ev.clientY, innerHeight - h - 6) + 'px';
    m.querySelectorAll('[data-i]').forEach((b) => { b.onclick = () => { hideMenu(); rows[b.dataset.i][1](); }; });
  }
  function hideMenu() { $('ed-menu').classList.add('hidden'); }
  function menu(ev, t) {
    const z = E.cam.z, tile = E.world.get(...t, z), c = E.cat, rows = [], g = c.groundName(tile), w = c.wallAt(tile), top = tile && tile[2][tile[2].length - 1], d = tile && tile[2].map(idOf).map((i) => c.doodadOf.get(i)).find(Boolean), to = tile && tile[2].find((i) => typeof i === 'object' && i.to);
    if (g && c.grounds[g]) rows.push([`Pegar chão: ${g.replace('cinders ', '')}`, () => choose('ground', g)]);
    if (w && w.name) rows.push([`Pegar parede: ${w.name}`, () => choose('wall', w.name)]);
    if (d) rows.push([`Pegar decoração: ${d.replace(/_/g, ' ')}`, () => choose('doodad', d)]);
    if (top) rows.push([`Pegar item: ${itemName(idOf(top))}`, () => choose('item', idOf(top))], ['Achar iguais no mapa', () => E.findAll(idOf(top))], ['Ver parecidos', run(() => E.lookLike(idOf(top)))], ['Trocar por um parecido', run(() => E.swapAlike(idOf(top)))], ['Abrir no ateliê', () => E.toAtelier(idOf(top))]);
    if (to) rows.push([`Ir ao destino (${to.to.join(', ')})`, () => E.go(...to.to)]);
    rows.push(null, ['Propriedades', () => { E.sel = new Set([key(...t, z)]); panelTo('props'); }], ['Selecionar iguais ligados', () => wandAt(t, {})]);
    if (E.sel.size) rows.push(['Copiar', () => copy(false)], ['Recortar', () => copy(true)], ['Apagar', del], ['Girar 90 graus', () => rotateSel(false)], ['Refazer bordas', () => onSel('Bordas', (tx, k) => { C.borderize(tx, k, E.edge); })], ['Salvar como conceito', saveConcept], ['Salvar como paleta', savePalette], ['Trocar itens', () => panelTo('select')]);
    if (T.clip) rows.push(['Colar aqui', startPaste]);
    rows.push(null, ['Caminho daqui até...', () => E.wayFrom([...t, z])], ['Testar andando daqui', () => { E.hover = t; if (E.play) togglePlay(); togglePlay(); }], ['Testar no jogo daqui', () => E.flush().then(() => window.ForgePlay.open({ x: t[0], y: t[1], z })).catch(E.fail)], ['Nota aqui', () => newNote(E.sel.size ? selArea() : [...t, ...t, z])], [`Copiar posição ${t.join(', ')}, ${z}`, () => window.ForgeBridge.copyText(`${t[0]}, ${t[1]}, ${z}`)]);
    popup(ev, rows);
  }
  const selArea = () => { const b = C.boxOf(E.sel); return [b[0], b[1], b[3], b[4], b[2]]; };
  async function saveConcept() { try { const keys = needSel(), v = await ask('Salvar conceito', [['name', 'Nome', '']], 'Salvar'); if (!v || !v.name.trim()) return; await ready(keys, 0); const c = C.captureConcept(E.world, E.cat, keys, v.name.trim().toLowerCase()); if (!c) throw new Error('A seleção não tem chão.'); const l = lib(); l.concepts = [c, ...(l.concepts || []).filter((q) => q.key !== c.key)]; await saveLib(); E.toast(`Conceito salvo. Use "${c.key}" no texto do cenário.`); } catch (e) { E.fail(e); } }
  async function savePalette() { try { const keys = needSel(), v = await ask('Salvar paleta', [['name', 'Nome', '']], 'Salvar'); if (!v || !v.name.trim()) return; const ids = new Set(); keys.forEach((k) => { const t = E.world.get(...unkey(k)); if (t) t[2].forEach((i) => ids.add(idOf(i))); }); const l = lib(); (l.palettes = l.palettes || {})[v.name.trim()] = [...ids].slice(0, 400); await saveLib(); T.tab = 'mine'; palette(); } catch (e) { E.fail(e); } }

  // ---------------------------------------------------------------- notes
  const note = (title, text, area) => ({ id: Date.now().toString(36) + Math.random().toString(36).slice(2, 6), title, text, area, status: 'fazer', author: store.get('author', ''), colour: '#d6a24a', time: Date.now(), log: [[Date.now(), 'criada']] });
  const STATUS = [['fazer', 'A fazer'], ['fazendo', 'Fazendo'], ['feito', 'Feito'], ['fechado', 'Fechado']];
  async function saveNotes() { try { await E.api('notes', { notes: E.notes }); } catch (e) { E.fail(e); } E.redraw(); if (T.panel === 'notes') panels.notes(); }
  async function newNote(area, old) {
    const n = old || note('', '', area), v = await ask(old ? 'Editar nota' : 'Nova nota', [['title', 'Título', n.title], ['text', 'Texto', n.text, 'area'], ['author', 'Autor', n.author], ['status', 'Situação', n.status, STATUS], ['colour', 'Cor', n.colour, 'color']], 'Salvar');
    if (!v || !v.title.trim()) return;
    store.set('author', v.author); const next = Object.assign({}, n, v, { log: old && old.status !== v.status ? [...n.log, [Date.now(), 'passou para ' + STATUS.find((s) => s[0] === v.status)[1].toLowerCase()]] : n.log });
    E.notes = old ? E.notes.map((q) => (q.id === n.id ? next : q)) : [...E.notes, next]; saveNotes();
  }
  function board() {
    const m = modal('Quadro de notas', `<div class="ed-row"><input class="input" id="kb-q" placeholder="Filtrar por texto ou autor"><select class="select" id="kb-z"><option value="">Todos os andares</option>${Array.from({ length: 16 }, (_, z) => `<option value="${z}">Andar ${z}</option>`).join('')}</select></div><div class="ed-board" id="kb"></div>`, true);
    const draw = () => {
      const q = C.plain($('kb-q').value), z = $('kb-z').value, rows = E.notes.filter((n) => C.plain(n.title + n.text + n.author).includes(q) && (z === '' || (n.area && n.area[4] === Number(z))));
      H('kb', STATUS.map(([s, l]) => `<div class="ed-lane" data-s="${s}"><h3>${l} <small class="muted">${rows.filter((n) => n.status === s).length}</small></h3>${rows.filter((n) => n.status === s).map((n) => `<article draggable="true" tabindex="0" data-id="${esc(n.id)}" style="border-color:${esc(n.colour)}"><b>${esc(n.title)}</b><p>${esc(n.text)}</p><small class="muted">${esc(n.author || 'sem autor')} · ${n.area ? `${n.area[0]}, ${n.area[1]}, ${n.area[4]}` : 'sem área'} · ${new Date(n.time).toLocaleDateString('pt-BR')}</small><details><summary>Histórico</summary>${n.log.map(([t, a]) => `<small class="muted">${new Date(t).toLocaleString('pt-BR')}: ${esc(a)}</small>`).join('<br>')}</details><div class="ed-row"><button class="btn-chip" type="button" data-go>Ir</button><button class="btn-chip" type="button" data-ed>Editar</button><button class="btn-chip" type="button" data-rm>Excluir</button></div></article>`).join('')}</div>`).join(''));
      m.querySelectorAll('article').forEach((a) => { const n = E.notes.find((q2) => q2.id === a.dataset.id); a.ondragstart = (ev) => ev.dataTransfer.setData('text/plain', n.id); a.querySelector('[data-go]').onclick = () => { closeModal(); if (n.area) E.go(n.area[0], n.area[1], n.area[4]); }; a.querySelector('[data-ed]').onclick = () => newNote(null, n).then(board); a.querySelector('[data-rm]').onclick = () => { E.notes = E.notes.filter((q2) => q2 !== n); saveNotes(); draw(); }; });
      m.querySelectorAll('.ed-lane').forEach((l) => { l.ondragover = (ev) => ev.preventDefault(); l.ondrop = (ev) => { ev.preventDefault(); ev.stopPropagation(); const id = ev.dataTransfer.getData('text/plain'), s = l.dataset.s; E.notes = E.notes.map((n) => (n.id === id && n.status !== s ? Object.assign({}, n, { status: s, log: [...n.log, [Date.now(), 'passou para ' + STATUS.find((q2) => q2[0] === s)[1].toLowerCase()]] }) : n)); saveNotes(); draw(); }; });
    };
    $('kb-q').oninput = draw; $('kb-z').onchange = draw; draw();
  }

  // ---------------------------------------------------------------- jobs on the server
  async function job(kind, body, label) { await E.flush(); return follow(await E.api('job', Object.assign({ kind }, body)), label); }
  /** waits for a job of the server and gives its result */
  async function follow(rec, label) {
    for (;;) {
      await new Promise((r) => setTimeout(r, 350));
      const d = (await window.ForgeBridge.api('/api/jobs/' + rec.id, { allowError: true })).data, j = d.job || d;
      status(`${label}: ${j.progress || 0}%`);
      if (j.status === 'running' || j.status === 'pending') continue;
      status();
      if (j.status !== 'passed') throw new Error((j.output || 'A tarefa falhou.').split('\n').pop());
      return j.result;
    }
  }
  const run = (fn) => async (ev) => { const b = ev && ev.currentTarget; if (b) b.disabled = true; try { await fn(ev); } catch (e) { E.fail(e); } if (b && b.isConnected) b.disabled = false; };

  // ---------------------------------------------------------------- panels
  const on = (id, fn) => { const el = $(id); if (el) el.onclick = run(fn); };
  const goRows = (root) => root.querySelectorAll('[data-go]').forEach((b) => { b.onclick = () => { const p = b.dataset.go.split(',').map(Number); E.hits = [p]; E.go(...p); }; });
  const panels = {
    mini() {
      H('ed-panel', '<canvas id="ed-mini" class="ed-mini" width="280" height="220"></canvas><div class="ed-row"><button class="btn-chip" type="button" id="mm-in">+</button><button class="btn-chip" type="button" id="mm-out">-</button><button class="btn-chip" type="button" id="mm-all">Mapa inteiro</button><button class="btn-chip" type="button" id="mm-png">Salvar PNG</button></div><p class="muted">Clique para ir. A roda muda o zoom.</p>');
      const cv = $('ed-mini'); if (!T.mini) T.mini = 1;
      const zoom = (f) => { T.mini = Math.max(0.0625, Math.min(8, T.mini * f)); miniDraw(); };
      cv.onpointerdown = (ev) => { const r = cv.getBoundingClientRect(), [x0, y0] = cv.org; E.go(Math.floor(x0 + ((ev.clientX - r.left) * cv.width) / r.width / T.mini), Math.floor(y0 + ((ev.clientY - r.top) * cv.height) / r.height / T.mini)); };
      cv.onwheel = (ev) => { ev.preventDefault(); zoom(ev.deltaY < 0 ? 2 : 0.5); };
      $('mm-in').onclick = () => zoom(2); $('mm-out').onclick = () => zoom(0.5);
      $('mm-all').onclick = () => { const b = E.map.floors[E.cam.z]; if (!b) { E.toast('Este andar está vazio.'); return; } T.mini = Math.min(cv.width / (b[2] - b[0]), cv.height / (b[3] - b[1])); E.go((b[0] + b[2]) >> 1, (b[1] + b[3]) >> 1); };
      on('mm-png', async () => {
        const b = E.map.floors[E.cam.z]; if (!b) throw new Error('Este andar está vazio.');
        for (let a = b[1] >> 8; a <= b[3] >> 8; a++) for (let q = b[0] >> 8; q <= b[2] >> 8; q++) E.miniArea(q, a, E.cam.z);
        for (let i = 0; i < 300 && [...E.mini.entries()].some(([k, m]) => unkey(k)[2] === E.cam.z && !m.cv); i++) await new Promise((r) => setTimeout(r, 100));
        const w = b[2] - b[0] + 1, h = b[3] - b[1] + 1, k = Math.min(4, Math.max(1, Math.floor(2048 / Math.max(w, h)))), out = document.createElement('canvas'); out.width = Math.min(16000, w * k); out.height = Math.min(16000, h * k);
        E.drawMini(out.getContext('2d'), out.width, out.height, b[0] + w / 2, b[1] + h / 2, E.cam.z, k); const a = document.createElement('a'); a.href = out.toDataURL('image/png'); a.download = `${E.map.open}-andar${E.cam.z}.png`; a.click();
      });
      miniDraw();
    },
    props() {
      const one = E.sel.size === 1 ? [...E.sel][0] : null;
      if (one === null) { H('ed-panel', '<p class="muted">Clique em um tile com a ferramenta Selecionar para ver o que ele tem.</p>'); return; }
      const p = unkey(one), t = E.world.get(...p);
      const f = (i, k, l, v, type) => `<label><small>${l}</small><input class="input" data-i="${i}" data-k="${k}" type="${type || 'number'}" value="${esc(v === undefined ? '' : v)}">${{ a: 1, u: 1, to: 1 }[k] ? `<button class="btn-chip" type="button" data-aid="${k}" data-at="${i}">${k === 'to' ? 'Escolher no mapa' : 'Próximo livre'}</button>` : ''}</label>`;
      const line = (it, i) => { const e = typeof it === 'object' ? it : { i: it }, fact = E.cat.fact(e.i); return `<details class="ed-prop"${typeof it === 'object' ? ' open' : ''}><summary>${icon(e.i, 28)}<span>${esc(itemName(e.i))}</span><small class="muted mono">${e.i}</small></summary><div class="ed-props">${f(i, 'a', 'Action id', e.a)}${f(i, 'u', 'Unique id', e.u)}${f(i, 'n', 'Quantidade', e.n)}${f(i, 'ch', 'Cargas', e.ch)}${f(i, 'dp', 'Depot', e.dp)}${f(i, 'dr', 'Porta de casa', e.dr)}${f(i, 'to', 'Destino X, Y, Z', e.to ? e.to.join(', ') : '', 'text')}${f(i, 's', 'Descrição', e.s, 'text')}</div><label><small>Texto</small><textarea class="input" rows="2" data-i="${i}" data-k="t">${esc(e.t || '')}</textarea></label>${fact.ct || e.c ? `<label><small>Conteúdo, id:quantidade</small><input class="input" type="text" data-i="${i}" data-k="c" value="${esc(C.contentsText(e.c))}">${C.contentsText(e.c).includes('*') ? '<small class="muted">O * marca o que guarda mais que a quantidade: action id, texto ou outros itens dentro. Tirar da lista apaga isso também.</small>' : ''}</label>` : ''}<div class="ed-row"><button class="btn-chip" type="button" data-up="${i}">Subir</button><button class="btn-chip" type="button" data-down="${i}">Descer</button><button class="btn-chip" type="button" data-rm="${i}">Tirar</button>${e.to ? `<button class="btn-chip" type="button" data-go="${e.to.join()}">Ir ao destino</button>` : ''}</div></details>`; };
      const flags = t ? [[1, 'Proteção'], [4, 'Sem PvP'], [16, 'PvP'], [8, 'Sem logout']].filter(([b]) => t[0] & b).map((q) => q[1]) : [];
      H('ed-panel', `<p class="mono">${p.join(', ')}</p><p class="muted">${t ? `${t[2].length} itens${flags.length ? ' · ' + flags.join(', ') : ''}${t[1] ? ' · casa ' + t[1] : ''} · ${E.cat.walkable(t, true) ? 'dá para andar' : 'bloqueado'}` : 'Tile vazio.'}</p>${t ? t[2].map(line).join('') : ''}<div class="ed-row"><input class="input" id="pr-id" type="number" placeholder="id do item"><button class="btn btn-secondary" type="button" id="pr-add">Pôr item</button></div>`);
      const put = (items) => { const tx = E.tx('Propriedades'), q = E.world.get(...p) || [0, 0, []]; tx.set(...p, [q[0], q[1], items]); E.commit(tx); panels.props(); };
      $('ed-panel').querySelectorAll('[data-k]').forEach((el) => { el.onchange = () => {
        const i = Number(el.dataset.i), k = el.dataset.k, it = t[2][i], e = Object.assign({}, typeof it === 'object' ? it : { i: it }), v = el.value.trim();
        if (k === 'to') { let to; try { to = C.placeOf(v); } catch (err) { E.fail(err); el.value = e.to ? e.to.join(', ') : ''; return; } if (to) e.to = to; else delete e.to; } else if (k === 'c') e.c = C.contentsOf(e.c, v); else if (k === 't' || k === 's') { if (v) e[k] = v; else delete e[k]; } else { const n = Math.max(0, Math.min(k === 'n' || k === 'dr' ? 255 : 65535, num(v, 0))); if (n) e[k] = n; else delete e[k]; }
        if (e.c && !e.c.length) delete e.c;
        put(t[2].map((q, j) => (j === i ? (Object.keys(e).length === 1 ? e.i : e) : q)));
      }; });
      const act = (a, fn) => $('ed-panel').querySelectorAll(`[data-${a}]`).forEach((b) => { b.onclick = () => { const l = t[2].slice(); fn(l, Number(b.dataset[a])); put(l); }; });
      act('rm', (l, i) => l.splice(i, 1)); act('up', (l, i) => { if (i < l.length - 1) [l[i], l[i + 1]] = [l[i + 1], l[i]]; }); act('down', (l, i) => { if (i) [l[i], l[i - 1]] = [l[i - 1], l[i]]; });
      on('pr-add', () => { const id = num($('pr-id').value, 0); if (id > 0 && id < 65536) put([...((E.world.get(...p) || [0, 0, []])[2]), id]); }); goRows($('ed-panel')); paintIcons($('ed-panel'));
    },
    scene() {
      const c = E.cat, text = T.scene || '';
      H('ed-panel', `${field('O que você quer', `<textarea class="input" id="sc-text" rows="3" placeholder="floresta com rio e estrada">${esc(text)}</textarea>`)}<div class="chip-row" id="sc-chips">${c.concepts.slice(0, 40).map((q) => `<button class="btn-chip" type="button" data-w="${esc(word(q))}">${esc(word(q))}</button>`).join('')}</div><p class="muted" id="sc-info"></p><div class="ed-row">${field('Largura', '<input class="input" id="sc-w" type="number" value="40">')}${field('Altura', '<input class="input" id="sc-h" type="number" value="30">')}</div><p class="muted">Com uma seleção, o cenário preenche só ela. Escreva "hunt", "castelo" ou "cidade" com um nível para usar os geradores.</p><div class="ed-row"><button class="btn btn-primary" type="button" id="sc-1">Gerar</button><button class="btn btn-secondary" type="button" id="sc-4">Gerar 4 variações</button></div><button class="btn btn-secondary" type="button" id="sc-save">Salvar a seleção como conceito</button>`);
      const info = () => { T.scene = $('sc-text').value; const p = C.parseScenario(c, T.scene), k = kindIn(p); p.unknown = p.unknown.filter((w) => !k || !k.words.has(w)); H('sc-info', esc(`${k ? 'Gerador: ' + G.KINDS[k.kind].label + '. ' : ''}Entendi: ${p.concepts.map(word).join(', ') || 'nada ainda'}${p.level ? ', nível ' + p.level : ''}.${p.unknown.length ? ' Não conheço: ' + p.unknown.join(', ') + '.' : ''}`) + p.unknown.map((w) => [w, nearWord(w, c)]).filter((q) => q[1]).map(([w, q]) => ` <button class="btn-chip" type="button" data-fix="${esc(w)}">Você quis dizer ${esc(q)}?</button>`).join('')); $('sc-info').querySelectorAll('[data-fix]').forEach((b) => { b.onclick = () => { const w = b.dataset.fix; $('sc-text').value = $('sc-text').value.split(/(\s+)/).map((q) => (E.ui.norm(q).replace(/[^a-z0-9]/g, '') === w ? nearWord(w, c) : q)).join(''); info(); }; }); };
      $('sc-text').oninput = info; info();
      $('sc-chips').querySelectorAll('button').forEach((b) => { b.onclick = () => { $('sc-text').value += ($('sc-text').value.trim() ? ' com ' : '') + b.dataset.w; info(); }; });
      const go = (n) => async () => {
        const spec = C.parseScenario(c, $('sc-text').value), k = kindIn(spec), keys = E.sel.size ? floorSel().filter((q) => unkey(q)[2] === E.cam.z) : areaKeys(Math.min(200, num($('sc-w').value, 40)), Math.min(200, num($('sc-h').value, 30)));
        if (k) { const said = E.ui.norm($('sc-text').value), bent = /irregular|tort[oa]|organic/.test(said), blind = /beco|sem saida/.test(said); await generate(k.kind, { keys, theme: themeIn(spec), level: spec.level, floors: 1, count: n, outline: bent || blind ? 'sorteio' : '', dead: blind ? 0.7 : bent ? 0.3 : 0 }); return; }
        if (!spec.concepts.length) throw new Error('Não reconheci nenhuma palavra. Clique nos atalhos para montar o texto.');
        await draft('Cenário', (s) => { const tx = E.tx('Cenário'), out = C.scenario(tx, keys, spec, s); return { tx, keys, fill: 'auto', info: `${out.things} objetos` }; }, n, () => ready(keys), flatBox(keys));
      };
      on('sc-1', go(1)); on('sc-4', go(4)); on('sc-save', saveConcept);
    },
    gen() {
      const g = T.gen || (T.gen = { habit: true, learned: true, kind: 'hunt', theme: 'caverna', w: 48, h: 40, floors: 1, level: 60, decor: 1, grid: 1, spawns: true, doors: true, dense: false, lava: false, bridges: 1, hunts: 5, outline: '', dead: 0, to: 0, boss: '', lairs: 2 }), groups = {};
      Object.entries(G.KINDS).forEach(([k, v]) => (groups[v.group] = groups[v.group] || []).push([k, v.label])); groups.Mundo = [['mundo', 'Continente com cidade e hunts']];
      const isWorld = g.kind === 'mundo', isBoss = !isWorld && G.KINDS[g.kind].group === 'Chefes';
      if (isBoss && !E.mech) { E.loadMech().then(() => { if (T.panel === 'gen') panels.gen(); }).catch(E.fail); }
      H('ed-panel', `<div class="ed-row"><input class="input" id="gn-q" type="search" placeholder="Procurar gerador" aria-label="Procurar gerador"><button class="btn btn-secondary" type="button" id="gn-more" title="Enfeita e ilumina o que já está no mapa, sem fechar passagem">Detalhar</button><button class="btn btn-secondary" type="button" id="gn-luck" title="Sorteia gerador, tema e semente">Surpresa</button><button class="btn btn-secondary" type="button" id="gn-black" title="Fecha com água ou rocha todo o preto que um jogador veria aqui">Preencher o preto</button></div>${field('Gerador', `<select class="select" id="gn-kind">${Object.entries(groups).map(([n, l]) => `<optgroup label="${n}">${opts(l, g.kind)}</optgroup>`).join('')}</select>`)}
        ${isWorld ? `<div class="ed-row">${field('Tamanho', `<input class="input" data-g="size" type="number" min="120" max="1000" value="${esc(g.size || 200)}">`)}${field('Hunts', `<input class="input" data-g="hunts" type="number" min="1" max="40" value="${esc(g.hunts)}">`)}${field('Covis', `<input class="input" data-g="lairs" type="number" min="0" max="12" value="${esc(g.lairs)}">`)}</div><div class="ed-row">${field('Nível de', `<input class="input" data-g="level" type="number" value="${esc(g.level)}">`)}${field('até', `<input class="input" data-g="to" type="number" value="${esc(g.to || '')}" placeholder="sobe sozinho">`)}</div>`
    : `${field('Tema', `<select class="select" data-g="theme">${opts([...(K.KINDS[g.kind] ? [['auto', 'Como nos mapas reais']] : []), ...Object.entries(G.THEMES).map(([k, v]) => [k, v.label])], g.theme)}</select>`)}<div class="ed-row">${field('Largura', `<input class="input" data-g="w" type="number" value="${esc(g.w)}">`)}${field('Altura', `<input class="input" data-g="h" type="number" value="${esc(g.h)}">`)}</div><div class="chip-row">${[['Mínimo', 7, 7], ['P', 25, 25], ['M', 48, 40], ['G', 96, 80], ['GG', 200, 160], ['Máximo', 512, 512]].map(([l, a, b]) => `<button class="btn-chip" type="button" data-size="${a},${b}">${l}</button>`).join('')}${isBoss ? '<button class="btn-chip" type="button" data-size="boss">Do tamanho da luta</button>' : ''}</div><div class="ed-row">${field('Contorno', `<select class="select" data-g="outline">${opts([['', E.sel.size ? 'o da seleção' : 'reto, o do gerador'], ['sorteio', 'sorteado a cada vez'], ...Object.entries(G.OUTLINES).map(([k, q]) => [k, q.label])], g.outline)}</select>`)}${field('Becos sem saída', `<input data-g="dead" type="range" min="0" max="1" step="0.1" value="${esc(g.dead)}">`)}</div><div class="ed-row">${isBoss ? field('Chefe', `<select class="select" id="gn-boss">${E.bossOptions ? E.bossOptions(g.boss) : ''}</select>`) : ''}${g.kind === 'regiao' && E.regionDials ? E.regionDials(g) : ''}${g.kind === 'hunt' ? field('Andares', `<input class="input" data-g="floors" type="number" min="1" max="3" value="${esc(g.floors)}">`) : ''}</div><div class="ed-row">${field('Nível de', `<input class="input" data-g="level" type="number" value="${esc(g.level)}">`)}${field('até', `<input class="input" data-g="to" type="number" value="${esc(g.to || '')}" placeholder="igual">`)}${field('Decoração', `<input data-g="decor" type="range" min="0" max="2" step="0.25" value="${esc(g.decor)}">`)}${field('Em grade', `<select class="select" data-g="grid">${opts([[1, 'uma'], [2, '2 x 2'], [3, '3 x 3'], [4, '4 x 4']], g.grid)}</select>`)}</div>${check('gn-spawns', 'Criaturas', g.spawns)}${check('gn-doors', 'Portas', g.doors)}${g.kind === 'hunt' ? check('gn-dense', 'Lotada', g.dense) + check('gn-lava', 'Com líquido', g.lava) : ''}${g.kind === 'rio' ? field('Pontes', `<input class="input" data-g="bridges" type="number" min="0" max="5" value="${esc(g.bridges)}">`) : ''}<p class="muted">Para uma forma sua, selecione os tiles com Ctrl ou a varinha: o gerador se fecha dentro dela. O contorno e os becos valem para qualquer gerador. Tudo que é aberto fica alcançável. De 5 x 5 até 1024 x 1024; abaixo do mínimo do gerador sai a versão pequena dele.</p>`}
        ${isWorld ? check('gn-learned', 'Cavernas e cidade como nos mapas reais', g.learned) : check('gn-habit', 'Decoração como nos mapas reais', g.habit)}${check('gn-fill', 'Preencher em volta, para o jogador não ver preto', g.fill !== false)}<div class="ed-row"><button class="btn btn-primary" type="button" id="gn-1">Gerar</button>${isWorld ? '' : '<button class="btn btn-secondary" type="button" id="gn-4">4 variações</button>'}</div><hr><details><summary>Mundo completo do servidor</summary><p class="muted">Usa o gerador de mundo do repositório (cidade, esgoto, hunts, quests). Precisa do luajit instalado e pode levar minutos. O resultado abre como um mapa novo.</p>${field('Modelo', '<select class="select" id="gw-ex"><option value="three_realms">Três reinos</option><option value="campaign_world">Campanha</option></select>')}${field('Semente', '<input class="input" id="gw-seed" type="number" value="0">', '0 usa a do modelo.')}<button class="btn btn-secondary" type="button" id="gw-go">Gerar mundo</button></details>`);
      $('gn-kind').onchange = (ev) => { g.kind = ev.target.value; if (K.KINDS[g.kind]) { if (!T.autoTheme) { T.autoTheme = true; g.theme = 'auto'; } g.w = Math.max(g.w, 60); g.h = Math.max(g.h, 50); } else if (g.theme === 'auto') { g.theme = 'caverna'; T.autoTheme = false; } const k = G.KINDS[g.kind]; if (k && k.group === 'Estruturas' && g.w > 34) { g.w = 25; g.h = 25; } if (g.kind === 'regiao') { g.w = Math.max(g.w, 96); g.h = Math.max(g.h, 80); if (g.theme === 'caverna') g.theme = 'floresta'; } if (k && k.min > 25) { g.w = Math.max(g.w, 58); g.h = Math.max(g.h, 58); } if (k && k.group === 'Chefes') { g.w = 25; g.h = 29; } panels.gen(); };
      $('gn-q').oninput = () => { const q = E.ui.norm($('gn-q').value), hit = $('gn-kind').querySelectorAll('option'); let first = null; hit.forEach((o) => { const ok = E.ui.norm(o.textContent + ' ' + o.parentElement.label).includes(q); o.hidden = !ok; if (ok && !first) first = o; }); if (q && first && $('gn-kind').selectedOptions[0].hidden) $('gn-kind').value = first.value; };
      $('gn-q').onkeydown = (ev) => { if (ev.key === 'Enter') $('gn-kind').onchange({ target: $('gn-kind') }); };
      $('ed-panel').querySelectorAll('[data-size]').forEach((b) => { b.onclick = () => { const v = b.dataset.size === 'boss' ? B.roomFor(E.bossOf(g.boss) || { radius: 8 }, G.KINDS[g.kind]) : b.dataset.size.split(',').map(Number); [g.w, g.h] = v; panels.gen(); }; });
      if ($('gn-boss')) { g.boss = $('gn-boss').value; $('gn-boss').onchange = (ev) => { g.boss = ev.target.value; const q = E.bossOf(g.boss); if (q) { [g.w, g.h] = B.roomFor(q, G.KINDS[g.kind]); if (q.level) g.level = q.level; } panels.gen(); }; }
      $('ed-panel').querySelectorAll('[data-g]').forEach((el) => { el.onchange = () => { if (el.dataset.g === 'theme') g.theme = G.THEMES[el.value] || (el.value === 'auto' && K.KINDS[g.kind]) ? el.value : g.theme; else g[el.dataset.g] = Number(el.value) || 0; }; });
      if (g.kind === 'regiao') E.bindDials(g);
      for (const k of ['spawns', 'doors', 'dense', 'lava', 'habit', 'learned', 'fill']) if ($('gn-' + k)) $('gn-' + k).onchange = (ev) => { g[k] = ev.target.checked; };
      const go = (n) => async () => { if (g.kind === 'mundo') { await makeWorld(g); return; } await generate(g.kind, Object.assign({}, g, { count: n, keys: E.sel.size ? floorSel() : null })); };
      on('gn-1', go(1)); on('gn-4', go(4));
      on('gn-more', async () => { const keys = E.sel.size ? floorSel() : areaKeys(Math.min(300, Math.ceil(E.canvas.w / E.cam.tile)), Math.min(300, Math.ceil(E.canvas.h / E.cam.tile))); await draft('Detalhar', (s) => { const tx = E.tx('Detalhar'), got = G.detail(tx, keys, null, s, 0.5 + num(g.decor, 1) * 0.7); return { tx, keys, fill: got.theme, fx: { biome: got.theme }, info: `${got.things} peças, tema ${G.THEMES[got.theme].label.toLowerCase()}` }; }, 1, async () => { await ready(keys, 2); await E.facts(G.extraIds()); }, flatBox(keys)); });
      on('gn-black', async () => { const keys = E.sel.size ? floorSel() : areaKeys(Math.min(500, Math.ceil(E.canvas.w / E.cam.tile)), Math.min(500, Math.ceil(E.canvas.h / E.cam.tile))); await ready(keys, 2); const tx = E.tx('Preencher o preto'), d = { tx, keys: keys.filter((k) => E.world.get(...unkey(k))), fill: 'auto' }, n = d.keys.length ? await fillDraft(d, seed()) : 0; if (!n) { E.toast('Nenhum preto à vista do jogador aqui.'); return; } E.commit(tx); E.toast(`${n} tiles pretos preenchidos. Ctrl+Z desfaz.`); });
      on('gn-luck', async () => { const r = C.rng(seed()), l = Object.keys(G.KINDS); g.kind = r.pick(l); const k = G.KINDS[g.kind], big = k.group === 'Cidades' || k.group === 'Aprendidos'; g.theme = r.pick(Object.keys(G.THEMES)); g.outline = r() < 0.6 ? 'sorteio' : ''; g.dead = r.int(0, 8) / 10; g.w = r.int(big ? 48 : 21, big ? 80 : 56); g.h = r.int(big ? 48 : 21, big ? 80 : 50); panels.gen(); await go(1)(); });
      on('gw-go', async () => { const r = await job('world', { example: $('gw-ex').value, seed: num($('gw-seed').value, 0) }, 'Gerando mundo'); E.reset(await E.api('state')); topbar(); panelTo('files'); E.toast(`Mundo ${r.name} aberto.`); });
    },
    select() {
      const c = E.cat, g = Object.keys(c.grounds), names = (l) => l.map((n) => [n, n.replace(/^cinders /, '')]);
      H('ed-panel', `<p>${E.sel.size ? `<b>${E.sel.size}</b> tiles selecionados` : 'Nada selecionado.'}</p><div class="ed-row"><button class="btn-chip" type="button" id="sl-rot">Girar</button><button class="btn-chip" type="button" id="sl-mir">Espelhar</button><button class="btn-chip" type="button" id="sl-bord">Refazer bordas</button><button class="btn-chip" type="button" id="sl-rand">Variar peças</button><button class="btn-chip" type="button" id="sl-mask">${E.mask ? 'Soltar máscara' : 'Pintar só aqui'}</button><button class="btn-chip" type="button" id="sl-lock">Trancar área</button></div>
        <details open><summary>Preencher</summary><p class="muted">Pelo exemplo copia o jeito do mapa em volta e fecha o buraco.</p><div class="ed-row"><button class="btn btn-secondary" type="button" id="sl-wfc">Pelo exemplo em volta</button><button class="btn btn-secondary" type="button" id="sl-fill">Com o chão ativo</button></div></details>
        <details open><summary>Forma do terreno</summary><div class="ed-row">${field('Estilo', `<select class="select" id="sl-style">${opts([['classico', 'Leve'], ['organico', 'Orgânico'], ['selvagem', 'Selvagem']], 'organico')}</select>`)}${field('Força', '<input id="sl-force" type="range" min="0.1" max="1" step="0.1" value="0.5">')}</div><div class="ed-row"><button class="btn btn-secondary" type="button" id="sl-smooth">Suavizar</button><button class="btn btn-secondary" type="button" id="sl-erode">Corroer</button></div><div class="ed-row">${field('Manchas de', `<select class="select" id="sl-patch">${opts(names(g), 'cinders loam')}</select>`)}<button class="btn btn-secondary" type="button" id="sl-patches">Pôr manchas</button></div></details>
        <details open><summary>Arrumar decoração</summary><div class="ed-row">${field('Padrão', `<select class="select" id="sl-pat">${opts([['trilha', 'Trilha'], ['clareira', 'Clareira'], ['sala', 'Sala simétrica'], ['corredor', 'Corredor'], ['natural', 'Grupos naturais'], ['tatico', 'Rota tática']], 'trilha')}</select>`)}<button class="btn btn-secondary" type="button" id="sl-org">Arrumar</button></div></details>
        <details open><summary>Trocar</summary>${field('Tipo', `<select class="select" id="sl-kind">${opts([['ground', 'Chão'], ['wall', 'Parede'], ['id', 'Item por id']], T.swap || 'ground')}</select>`)}<div class="ed-row" id="sl-swap"></div><div class="ed-row"><button class="btn btn-secondary" type="button" id="sl-rep">Trocar na seleção</button><button class="btn btn-secondary" type="button" id="sl-repall">No mapa inteiro</button></div></details>
        <div class="ed-row"><button class="btn-chip" type="button" id="sl-con">Salvar conceito</button><button class="btn-chip" type="button" id="sl-pal">Salvar paleta</button></div>${E.locks.filter((l) => l.map === E.map.open).map((l, i) => `<div class="ed-row"><span class="mono">${l.x0}, ${l.y0} a ${l.x1}, ${l.y1}, andar ${l.z}</span><button class="btn-chip" type="button" data-unlock="${i}">Destrancar</button></div>`).join('')}`);
      const swap = () => {
        const k = T.swap = $('sl-kind').value, found = new Map();
        for (const q of E.sel) { const t = E.world.get(...unkey(q)); if (t) { const n = k === 'ground' ? c.groundName(t) : k === 'wall' ? (c.wallAt(t) || {}).name : null; if (n && (k === 'wall' ? c.walls[n] : c.grounds[n])) found.set(n, (found.get(n) || 0) + 1); } }
        const all = k === 'wall' ? Object.keys(c.walls) : g, here = [...found].sort((a, b) => b[1] - a[1]).map(([n, v]) => [n, `${n.replace(/^cinders /, '')} (${v})`]);
        H('sl-swap', k === 'id' ? field('De', '<input class="input" id="sl-from" type="number"><button class="btn-chip" type="button" data-see="from">Pela imagem</button>') + field('Para', '<input class="input" id="sl-to" type="number"><button class="btn-chip" type="button" data-see="to">Pela imagem</button><button class="btn-chip" type="button" data-see="like">Parecidos</button>', '0 apaga') : field('De', `<select class="select" id="sl-from">${opts(here.length ? here : names(all))}</select>`) + field('Para', `<select class="select" id="sl-to">${opts(names(all))}</select>`));
      };
      $('sl-swap').onclick = run(async (ev) => { const b = ev.target.closest('[data-see]'); if (b && b.dataset.see === 'like') { ev.preventDefault(); const from = num($('sl-from').value, 0); if (!from) throw new Error('Escolha antes o item que sai.'); const id = await E.pickAlike(from); if (id) $('sl-to').value = id; return; } if (b) { ev.preventDefault(); const id = await E.pickItem(b.dataset.see === 'from' ? 'Trocar qual?' : 'Trocar por qual?', b.dataset.see === 'from'); if (id) $(`sl-${b.dataset.see}`).value = id; } });
      $('sl-kind').onchange = swap; swap();
      const force = () => Number($('sl-force').value), pair = () => { const k = $('sl-kind').value, a = $('sl-from').value, b = $('sl-to').value; return k === 'id' ? [{ id: num(a, 0) }, { id: num(b, 0) }] : [{ [k]: a }, { [k]: b }]; };
      on('sl-rot', () => rotateSel(false)); on('sl-mir', () => rotateSel(true)); on('sl-mask', () => { maskToggle(); panels.select(); });
      on('sl-bord', () => onSel('Bordas', (tx, k) => { C.borderize(tx, k, E.edge); })); on('sl-rand', () => onSel('Variar peças', (tx, k) => { C.randomize(tx, k, seed()); }));
      on('sl-wfc', () => onSel('Preencher pelo exemplo', (tx, k) => (k.length > 6000 ? 'Selecione até 6 mil tiles.' : C.wfcFill(tx, k, seed()) ? undefined : 'Não há mapa em volta para copiar.'))); on('sl-fill', () => onSel('Preencher', (tx, k, r) => { if (!T.ground) return 'Escolha um chão na paleta.'; C.paintGround(tx, k, T.ground, E.edge, r); return undefined; }));
      on('sl-smooth', () => onSel('Suavizar', (tx, k) => { C.smoothEdges(tx, k, $('sl-style').value, force(), seed()); })); on('sl-erode', () => onSel('Corroer', (tx, k) => { C.erode(tx, k, force(), seed()); })); on('sl-patches', () => onSel('Manchas', (tx, k) => { C.patches(tx, k, $('sl-patch').value, force() * 0.4, seed()); }));
      on('sl-org', () => onSel('Arrumar decoração', (tx, k) => { const o = C.organize(tx, k, $('sl-pat').value, seed()); return `${o.placed} objetos arrumados${o.left ? `, ${o.left} não couberam e saíram` : ''}.`; }));
      on('sl-rep', () => onSel('Trocar', (tx, k, r) => { const [a, b] = pair(); return `${C.replaceIn(tx, k, a, b, r)} peças trocadas.`; }));
      on('sl-repall', async () => { const [a, b] = pair(); if (!a.id || $('sl-kind').value !== 'id') throw new Error('No mapa inteiro a troca é por id de item. Escolha "Item por id".'); const r = await job('replace', { from: [a.id], to: b.id || null }, 'Trocando'); E.bulkDone(r); E.toast(`${r.replaced} itens trocados no mapa.`); });
      on('sl-con', saveConcept); on('sl-pal', savePalette); on('sl-lock', () => { needSel(); const a = selArea(); E.locks.push({ map: E.map.open, x0: a[0], y0: a[1], x1: a[2], y1: a[3], z: a[4] }); store.set('locks', E.locks); E.redraw(); panels.select(); });
      $('ed-panel').querySelectorAll('[data-unlock]').forEach((b) => { b.onclick = () => { const l = E.locks.filter((q) => q.map === E.map.open)[b.dataset.unlock]; E.locks.splice(E.locks.indexOf(l), 1); store.set('locks', E.locks); E.redraw(); panels.select(); }; });
    },
    search() {
      const s = T.search || (T.search = { kind: 'item', text: '', z: '', limit: 500, containers: false });
      H('ed-panel', `<form id="se-f">${field('Procurar', `<select class="select" name="kind">${opts([['item', 'Item por nome ou id'], ['creature', 'Criatura'], ['aid', 'Action id'], ['uid', 'Unique id'], ['text', 'Texto escrito'], ['teleport', 'Teleportes'], ['depot', 'Depósitos']], s.kind)}</select>`)}${field('Texto, id ou faixa', `<input class="input" name="text" value="${esc(s.text)}" placeholder="2148, 100-200 ou nome">`)}<button class="btn-chip" type="button" id="se-see">Escolher pela imagem</button><div class="ed-row">${field('Andar', `<select class="select" name="z"><option value="">todos</option>${opts(Array.from({ length: 16 }, (_, z) => [z, z]), s.z)}</select>`)}${field('Limite', `<select class="select" name="limit">${opts([200, 500, 1000, 5000].map((n) => [n, n]), s.limit)}</select>`)}</div>${check('se-in', 'Só dentro de baús e mochilas', s.containers)}<button class="btn btn-primary" type="submit">Varrer o mapa</button></form><div id="se-out"></div>`);
      const out = () => { const r = T.found; if (r) { H('se-out', `<p>${r.total} achados${r.total > r.hits.length ? `, mostrando ${r.hits.length}` : ''}</p><div class="ed-list">${r.hits.map((h) => `<button type="button" class="ed-item" data-go="${h.pos.join()}"><span>${esc(h.text)}</span><small class="muted mono">${h.pos.join(', ')}${h.in ? ' · dentro' : ''}</small></button>`).join('')}</div>`); goRows($('se-out')); } };
      out(); on('se-see', async () => { const id = await E.pickItem('Procurar qual?', true); if (id) E.findAll(id); });
      $('se-f').onsubmit = async (ev) => { ev.preventDefault(); const v = Object.fromEntries(new FormData(ev.target)); Object.assign(s, v, { containers: $('se-in').checked }); try { T.found = await job('search', bodyOf(s), 'Varrendo'); out(); } catch (e) { E.fail(e); } };
    },
    diag() {
      const d = T.diag;
      H('ed-panel', `<div class="ed-row"><button class="btn btn-primary" type="button" id="dg-go">Examinar o mapa</button>${check('dg-reach', 'Ver o que ninguém alcança', T.reach)}</div>${d ? diagHtml(d) : '<p class="muted">Conta tudo, aponta problemas e oferece limpezas que podem ser desfeitas.</p>'}<hr><h3>Limpezas</h3><div class="ed-row">${[['corpse', 'Corpos'], ['dup', 'Itens repetidos'], ['noground', 'Itens sem chão'], ['unknown', 'Ids desconhecidos'], ['spawn', 'Criaturas presas'], ['reach', 'Áreas sem acesso'], ['group', 'Agrupar spawns']].map(([k, l]) => `<button class="btn-chip" type="button" data-clean="${k}">${l}</button>`).join('')}</div>`);
      on('dg-go', async () => { T.reach = $('dg-reach').checked; T.diag = await job('diagnose', { reach: T.reach }, 'Examinando'); panels.diag(); });
      goRows($('ed-panel'));
      $('ed-panel').querySelectorAll('[data-clean]').forEach((b) => { b.onclick = run(async () => { const what = b.dataset.clean, big = ['corpse', 'unknown', 'reach', 'noground'].includes(what); if (big && !(await ask(`Limpar: ${b.textContent}?`, [], 'Limpar o mapa inteiro'))) return; const r = await job('clean', { what }, 'Limpando'); E.bulkDone(r); E.toast(`${b.textContent}: ${r.removed} de mudança. Ctrl+Z desfaz.`); }); });
      if (d) { const n = $('dg-copy'); if (n) n.onclick = () => window.ForgeBridge.copyText($('dg-text').innerText); }
    },
    async teach() {
      let m; try { m = await lessons(); } catch (e) { E.fail(e); return; }
      if (T.panel !== 'teach') return;
      const own = m.own, n = (v) => Number(v || 0).toLocaleString('pt-BR'), src = m.sources, last = T.taught;
      H('ed-panel', `<p class="muted">A Forge estuda mapas e imagens e aprende como são as formas, as salas, as ruas e a decoração. Guarda só contagens: nenhum mapa é copiado e nada sai deste computador.</p>
        <p>Já estudou <b>${n(src.maps)}</b> mapas, <b>${n(src.images)}</b> imagens e <b>${n(src.tiles)}</b> tiles.</p>
        <table class="ed-know"><tr><th>Tipo</th><th>Trechos</th><th>Seus</th></tr>${Object.entries(K.KINDS).map(([k, v]) => `<tr><td><button class="ed-link" type="button" data-use="${k}">${v.label}</button></td><td class="mono">${n((m.families[v.family] || {}).windows)}</td><td class="mono">${n(own.families[v.family])}</td></tr>`).join('')}</table>
        <h3>Ensinar</h3><div class="ed-row"><button class="btn btn-primary" type="button" id="tc-file">Mapas ou imagens</button><button class="btn btn-secondary" type="button" id="tc-open">Mapa aberto</button></div>
        <div class="ed-row"><button class="btn-chip" type="button" id="tc-ours">Mapas do projeto</button><button class="btn-chip" type="button" id="tc-dirs">Pastas da Config</button>${own.sources.maps || own.sources.images ? '<button class="btn-chip" type="button" id="tc-forget">Esquecer o que ensinei</button>' : ''}</div>
        <p class="muted">Aceita .otbm, .otmm, .zip, .png, .jpg e .webp. O que você ensina pesa mais. Imagem e minimapa ensinam só terreno: parede e sala não se leem pela cor.</p>
        ${last ? `<details open><summary>Última lição</summary><div class="ed-list ed-short">${last.map((f) => `<div class="ed-item"><span>${esc(f.name)}</span><small class="muted">${f.windows ? n(f.windows) + ' trechos' : esc(f.why)}</small></div>`).join('')}</div></details>` : ''}
        <h3>Imagem vira mapa</h3><p class="muted">Lê um print ou um desenho e monta o terreno dele com as nossas peças, para você confirmar.</p><div class="ed-row">${field('Pixels por tile', '<input class="input" id="tc-size" type="number" min="0" max="256" value="0">', '0 descobre sozinho, 1 é um desenho em que cada pixel é um tile.')}<button class="btn btn-secondary" type="button" id="tc-pic">Escolher imagem</button></div>`);
      const done = async (res) => { T.taught = res.files.slice(0, 300); await lessons(true); panels.teach(); const got = Object.values(res.families).reduce((a, b) => a + b, 0); E.toast(got ? `Aprendi com ${n(got)} trechos novos.` : `Nada novo para aprender${res.files.length === 1 && res.files[0].why ? `: ${res.files[0].why}` : ' aí.'}`, !got); };
      const from = (what) => async () => { await E.flush(); done(await follow(await E.api('teach', { what }), 'Estudando')); };
      on('tc-file', () => files('.otbm,.otmm,.zip,.png,.jpg,.jpeg,.webp', true, async (list) => {
        const all = { files: [], families: {} };
        for (const f of list) { const r = await follow(await send(f, 'teach'), `Estudando ${f.name}`).catch((e) => ({ files: [{ name: f.name, windows: 0, why: e.message }], families: {} })); all.files.push(...r.files); for (const [k, v] of Object.entries(r.families)) all.families[k] = (all.families[k] || 0) + v; }
        await done(all);
      }));
      on('tc-open', from('open')); on('tc-ours', from('ours')); on('tc-dirs', from('dirs'));
      on('tc-forget', async () => { if (!(await ask('Esquecer tudo o que você ensinou? O que veio com a Forge fica.', [], 'Esquecer'))) return; K.setModel(await E.api('forget', {})); T.taught = null; panels.teach(); });
      on('tc-pic', () => { const size = Math.max(0, num($('tc-size').value, 0)); files('.png,.jpg,.jpeg,.webp', false, async ([f]) => { status('Lendo a imagem...'); const got = await send(f, 'picture' + size); status(); await fromPicture(got, f.name); }); });
      $('ed-panel').querySelectorAll('[data-use]').forEach((b) => { b.onclick = () => { panels.gen(); const q = $('gn-kind'); q.value = b.dataset.use; q.onchange({ target: q }); panelTo('gen'); }; });
    },
    learn() {
      const d = T.learned, min = T.learnMin || 90;
      H('ed-panel', `<p class="muted">Lê o mapa e propõe pincéis: chão com as 12 bordas, paredes e grupos de decoração, com a confiança de cada um. Nada é salvo sem você marcar.</p><div class="ed-row"><button class="btn btn-primary" type="button" id="le-go">Ler o mapa</button><button class="btn btn-secondary" type="button" id="le-sel">Só a seleção</button></div>${d ? `<p>${d.tiles} tiles lidos</p>${field('Marcar a partir de', `<select class="select" id="le-min">${opts([85, 90, 95, 101].map((n) => [n, n > 100 ? 'nenhum' : n + '%']), min)}</select>`)}${[['grounds', 'Chãos'], ['walls', 'Paredes'], ['doodads', 'Decoração']].map(([k, l]) => `<details ${k === 'grounds' ? 'open' : ''}><summary>${l} <small class="muted">${d[k].filter((q) => !q.known).length} novos de ${d[k].length}</small></summary>${d[k].filter((q) => !q.known).slice(0, 80).map((q) => `<label class="ed-learn"><input type="checkbox" data-l="${k}" data-n="${d[k].indexOf(q)}"${q.score >= min && k !== 'doodads' ? ' checked' : ''}>${icon(k === 'walls' ? q.horizontal[0][0] : q.items[0][0], 28)}<span>${esc(q.name)}</span><small class="mono ${q.score >= 90 ? 'ed-good' : 'muted'}">${q.score}%</small></label>`).join('') || '<p class="muted">Tudo já tem pincel.</p>'}</details>`).join('')}<button class="btn btn-primary" type="button" id="le-save">Salvar os marcados</button>` : ''}`);
      const go = (box) => async () => { T.learned = await job('learn', { box }, 'Lendo'); panels.learn(); };
      on('le-go', go(null)); on('le-sel', () => { needSel(); return go(selArea())(); });
      if ($('le-min')) $('le-min').onchange = (ev) => { T.learnMin = Number(ev.target.value); panels.learn(); };
      on('le-save', async () => {
        const l = lib(); let n = 0;
        $('ed-panel').querySelectorAll('[data-l]:checked').forEach((b) => {
          const k = b.dataset.l, q = d[k][b.dataset.n]; n++;
          if (k === 'grounds') { (l.grounds = l.grounds || {})[q.name] = { items: q.items, z: 2500, group: 'Minhas', custom: true, friends: [], borders: q.border.some(Boolean) ? [{ align: 'outer', border: q.name, to: '*' }] : [] }; if (q.border.some(Boolean)) (l.borders = l.borders || {})[q.name] = q.border; }
          else if (k === 'walls') (l.walls = l.walls || {})[q.name] = { custom: true, horizontal: q.horizontal, vertical: q.vertical, corner: q.corner.length ? q.corner : q.horizontal, pole: q.pole.length ? q.pole : q.vertical, door: { h: E.cat.pieces.door_h, v: E.cat.pieces.door_v } };
          else (l.doodads = l.doodads || {})[q.name] = { items: q.items, custom: true, name: q.name, size: 1, block: !!E.cat.fact(q.items[0][0]).b };
        });
        if (!n) throw new Error('Marque ao menos um.'); await saveLib(); T.tab = 'mine'; palette(); E.toast(`${n} pincéis salvos em Minhas.`);
      });
      paintIcons($('ed-panel'));
    },
    notes() {
      H('ed-panel', `<div class="ed-row"><button class="btn btn-primary" type="button" id="nt-new">Nova nota</button><button class="btn btn-secondary" type="button" id="nt-board">Abrir quadro</button></div><div class="ed-list">${E.notes.filter((n) => n.status !== 'fechado').map((n) => `<button type="button" class="ed-item" ${n.area ? `data-go="${n.area[0]},${n.area[1]},${n.area[4]}"` : ''}><span>${esc(n.title)}</span><small class="muted">${STATUS.find((s) => s[0] === n.status)[1]}</small></button>`).join('') || '<p class="muted">Nenhuma nota aberta.</p>'}</div>`);
      on('nt-new', () => newNote(E.sel.size ? selArea() : [Math.floor(E.cam.x), Math.floor(E.cam.y), Math.floor(E.cam.x), Math.floor(E.cam.y), E.cam.z])); on('nt-board', board); goRows($('ed-panel'));
    },
    world() {
      const here = () => (E.sel.size ? unkey([...E.sel][0]) : [Math.floor(E.cam.x), Math.floor(E.cam.y), E.cam.z]);
      H('ed-panel', `<h3>Casas</h3><p class="muted">Escolha uma casa e pinte os tiles com a ferramenta Casa. Alt apaga.</p><div class="ed-row"><button class="btn btn-secondary" type="button" id="hs-new">Nova casa</button><button class="btn btn-secondary" type="button" id="hs-sel">Seleção vira casa</button></div><div class="ed-list ed-short">${E.houses.map((h) => `<div class="ed-item${T.house === h.id ? ' active' : ''}"><button type="button" class="ed-link" data-h="${h.id}">${esc(h.name)}</button><small class="muted mono">${h.id}</small><button class="btn-chip" type="button" data-he="${h.id}">Editar</button><button class="btn-chip" type="button" data-hd="${h.id}">Entrada aqui</button></div>`).join('') || '<p class="muted">Nenhuma casa.</p>'}</div><h3>Cidades</h3><div class="ed-row"><button class="btn btn-secondary" type="button" id="tw-new">Templo aqui</button></div><div class="ed-list ed-short">${E.towns.map((t, i) => `<div class="ed-item"><button type="button" class="ed-link" data-go="${t.pos.join()}">${esc(t.name)}</button><small class="muted mono">${t.id}</small><button class="btn-chip" type="button" data-te="${i}">Editar</button></div>`).join('')}</div><h3>Waypoints</h3><div class="ed-row"><button class="btn btn-secondary" type="button" id="wp-new">Waypoint aqui</button></div><div class="ed-list ed-short">${E.waypoints.map((t, i) => `<div class="ed-item"><button type="button" class="ed-link" data-go="${t.pos.join()}">${esc(t.name)}</button><button class="btn-chip" type="button" data-wd="${i}">Excluir</button></div>`).join('')}</div>`);
      const side = (label, s) => { E.commit(null, Object.assign({ label }, s)); panels.world(); };
      const make = async (tiles) => { const world = E.world; if (tiles) await ready(tiles, 0); const id = (await houseTop()) + 1, v = await ask('Nova casa', [['name', 'Nome', `Casa ${id}`], ['rent', 'Aluguel', 0, 'number'], ['town', 'Cidade', (E.towns[0] || {}).id || 1, 'number']], 'Criar'); if (!v || E.world !== world) return; const tx = E.tx('Nova casa'); if (tiles) C.setHouse(tx, tiles, id); E.commit(tx, { houses: [...E.houses, { id, name: v.name, entry: here(), rent: num(v.rent, 0), town: num(v.town, 1) }] }); T.house = id; setTool('house'); panels.world(); };
      on('hs-new', () => make(null)); on('hs-sel', () => make(needSel()));
      const each = (a, fn) => $('ed-panel').querySelectorAll(`[data-${a}]`).forEach((b) => { b.onclick = run(() => fn(b.dataset[a])); });
      each('h', (id) => { T.house = Number(id); const h = E.houses.find((q) => q.id === T.house); if (h.entry[0]) E.go(...h.entry); setTool('house'); panels.world(); });
      each('hd', (id) => side('Entrada da casa', { houses: E.houses.map((h) => (h.id === Number(id) ? Object.assign({}, h, { entry: here() }) : h)) }));
      each('he', async (id) => { const h = E.houses.find((q) => q.id === Number(id)), v = await ask('Casa', [['name', 'Nome', h.name], ['rent', 'Aluguel', h.rent, 'number'], ['town', 'Cidade', h.town, 'number'], ['gone', 'Excluir esta casa?', 'nao', [['nao', 'não'], ['sim', 'sim, sem apagar o prédio']]]], 'Salvar'); if (!v) return; if (v.gone === 'sim') { E.bulkDone(await job('house', { id: h.id }, 'Excluindo a casa')); if (T.house === h.id) T.house = 0; panels.world(); toolOptions(); } else side('Casa', { houses: E.houses.map((q) => (q === h ? Object.assign({}, h, { name: v.name, rent: num(v.rent, 0), town: num(v.town, 0) }) : q)) }); });
      on('tw-new', async () => { const id = E.towns.reduce((m, t) => Math.max(m, t.id), 0) + 1, p = here(), v = await ask('Nova cidade', [['name', 'Nome', `Cidade ${id}`]], 'Criar'); if (v) side('Cidade', { towns: [...E.towns, { id, name: v.name, pos: p }] }); });
      each('te', async (i) => { const t = E.towns[i], p = here(), v = await ask('Cidade', [['name', 'Nome', t.name], ['what', 'Templo', 'fica', [['fica', 'fica onde está'], ['aqui', `vem para ${p.join(', ')}`], ['sai', 'excluir a cidade']]]], 'Salvar'); if (v) side('Cidade', { towns: v.what === 'sai' ? E.towns.filter((q) => q !== t) : E.towns.map((q) => (q === t ? Object.assign({}, t, { name: v.name, pos: v.what === 'aqui' ? p : t.pos }) : q)) }); });
      on('wp-new', async () => { const p = here(), v = await ask('Novo waypoint', [['name', 'Nome', '']], 'Criar'); if (v && v.name) side('Waypoint', { waypoints: [...E.waypoints, { name: v.name, pos: p }] }); }); each('wd', (i) => side('Waypoint', { waypoints: E.waypoints.filter((_, n) => n !== Number(i)) }));
      goRows($('ed-panel'));
    },
    quest() {
      H('ed-panel', `<p class="muted">Lê as criaturas da seleção e escreve uma missão com placas no mapa e uma nota com os passos. É um rascunho para você editar: a missão de verdade continua sendo feita no servidor.</p><button class="btn btn-primary" type="button" id="qs-go">Escrever missão para a seleção</button><div id="qs-out">${T.quest ? questHtml(T.quest) : ''}</div>`);
      on('qs-go', async () => { const keys = needSel(); await ready(keys, 0); const names = new Map(); E.spawns.forEach((s) => s.m.forEach((m) => { if (E.sel.has(key(s.x + m[1], s.y + m[2], s.z))) names.set(m[0], (names.get(m[0]) || 0) + 1); })); const r = C.rng(seed()), free = r.shuffle(keys.filter((k) => { const t = E.world.get(...unkey(k)); return E.cat.walkable(t) && t[2].length < 2; })).slice(0, 3).map(unkey); if (free.length < 3) throw new Error('A seleção precisa de ao menos três tiles livres.'); T.quest = G.quest(seed(), [...names].sort((a, b) => b[1] - a[1]).map((q) => q[0]), free); panels.quest(); });
      on('qs-put', () => { const q = T.quest, tx = E.tx('Missão'); q.texts.forEach((t) => { const o = tx.get(...t.pos); if (o) tx.set(...t.pos, [o[0], o[1], [...o[2], { i: E.cat.pieces.sign, t: t.text }]]); }); E.commit(tx); E.notes = [...E.notes, note(q.title, q.steps.map((s, i) => `${i + 1}. ${s}`).join('\n'), E.sel.size ? selArea() : null)]; saveNotes(); T.quest = null; panels.quest(); E.toast('Placas no mapa e passos nas notas.'); });
    },
    async files() {
      H('ed-panel', '<p class="muted">Lendo...</p>'); const m = await E.api('maps'), b = E.map ? (await E.api('backups')).backups : [], kb = (n) => (n > 1048576 ? (n / 1048576).toFixed(1) + ' MB' : Math.ceil(n / 1024) + ' KB'), when = (w) => `${w.slice(6, 8)}/${w.slice(4, 6)} ${w.slice(9, 11)}:${w.slice(11, 13)}`;
      if (T.panel !== 'files') return;
      H('ed-panel', `<div class="ed-row"><button class="btn btn-primary" type="button" id="fl-new">Novo mapa</button><button class="btn btn-secondary" type="button" id="fl-up">Abrir arquivo</button></div><div class="ed-row"><button class="btn-chip" type="button" id="fl-libout" title="Seus pincéis, paletas, conceitos e favoritos em um arquivo">Exportar meus pincéis</button><button class="btn-chip" type="button" id="fl-libin">Trazer pincéis</button></div><h3>Meus mapas</h3><div class="ed-list ed-short">${m.maps.map((q) => `<button type="button" class="ed-item${E.map && q.name === E.map.open ? ' active' : ''}" data-open="${esc(q.name)}"><span>${esc(q.name)}</span><small class="muted">${kb(q.size)}</small></button>`).join('') || '<p class="muted">Nenhum mapa gravado ainda.</p>'}</div>${m.base.length ? `<h3>Da pasta base</h3><p class="muted">Abre uma cópia. O arquivo da base não é tocado.</p><div class="ed-list ed-short">${m.base.map((q) => `<button type="button" class="ed-item" data-base="${esc(q.name)}"><span>${esc(q.name)}</span><small class="muted">${kb(q.size)}</small></button>`).join('')}</div>` : ''}${E.map ? `<h3>Mapa aberto</h3><div class="ed-row"><button class="btn btn-secondary" type="button" id="fl-save">Gravar</button><button class="btn btn-secondary" type="button" id="fl-down">Baixar tudo</button><button class="btn btn-secondary" type="button" id="fl-xml">Carregar spawns ou casas</button></div>${field('Gravar sozinho a cada', `<select class="select" id="fl-auto">${opts([[0, 'nunca'], [3, '3 minutos'], [5, '5 minutos'], [10, '10 minutos']], store.get('auto', 5))}</select>`)}<h3>Trazer outro mapa</h3><div class="ed-row"><button class="btn btn-secondary" type="button" id="fl-imp">De um arquivo</button><select class="select" id="fl-impn"><option value="">ou um dos meus</option>${opts(m.maps.filter((q) => q.name !== E.map.open).map((q) => [q.name, q.name]))}</select></div><h3>Pontos de restauração</h3><button class="btn btn-secondary" type="button" id="fl-point">Criar ponto agora</button><div class="ed-list ed-short">${b.map((q) => `<div class="ed-item"><span>${when(q.when)} ${esc(q.label.replace(/_/g, ' '))}</span><small class="muted">${kb(q.size)}</small><button class="btn-chip" type="button" data-back="${esc(q.id)}">Voltar</button></div>`).join('') || '<p class="muted">Cada gravação guarda a versão anterior aqui.</p>'}</div>` : ''}`);
      on('fl-new', newMap); on('fl-libout', () => { const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([JSON.stringify(lib(), null, 1)], { type: 'application/json' })); a.download = 'meus-pinceis.json'; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 9000); });
      on('fl-libin', () => files('.json', false, async ([f]) => { let d; try { d = JSON.parse(await f.text()); } catch (e) { d = null; } if (!d || typeof d !== 'object' || Array.isArray(d)) throw new Error('Este arquivo não tem pincéis da Forge.'); const l = lib(), had = JSON.stringify(l); for (const [k, v] of Object.entries(d)) if (Array.isArray(v)) { const seen = new Set((l[k] || []).map((q) => JSON.stringify(q))); l[k] = [...(l[k] || []), ...v.filter((q) => !seen.has(JSON.stringify(q)))]; } else if (v && typeof v === 'object') l[k] = Object.assign({}, v, l[k]); try { await saveLib(); } catch (e) { E.cat.raw.library = JSON.parse(had); throw e; } E.toast('Pincéis somados aos seus. O que tinha o mesmo nome ficou como estava.'); })); on('fl-up', () => upload('open')); on('fl-save', doSave); on('fl-down', async () => { await E.flush(); location.href = '/api/editor/download'; }); on('fl-xml', () => upload('xml')); on('fl-imp', () => upload('import')); on('fl-point', async () => { await doSave('manual'); panels.files(); });
      if ($('fl-auto')) $('fl-auto').onchange = (ev) => { store.set('auto', Number(ev.target.value)); autosave(); };
      if ($('fl-impn')) $('fl-impn').onchange = run(async () => importForm(await E.api('import-from', { name: $('fl-impn').value })));
      const root = $('ed-panel'); root.querySelectorAll('[data-open]').forEach((q) => { q.onclick = run(() => openMap({ name: q.dataset.open })); }); root.querySelectorAll('[data-base]').forEach((q) => { q.onclick = run(() => openMap({ name: q.dataset.base, base: true })); });
      root.querySelectorAll('[data-back]').forEach((q) => { q.onclick = run(async () => { if (await ask('Voltar a este ponto? A versão atual é guardada antes.', [], 'Voltar')) { await E.flush(); E.reset(await E.api('restore', { backup: q.dataset.back })); topbar(); panels.files(); } }); });
    },
    undo() { H('ed-panel', `<p class="muted">Da mais nova para a mais velha. Clique para voltar até ali.</p><div class="ed-list">${E.undo.map((u, i) => `<button type="button" class="ed-item" data-n="${E.undo.length - i}"><span>${esc(u.label)}</span><small class="muted">${u.op ? 'mapa inteiro' : u.ch.length + ' tiles'}</small></button>`).reverse().join('') || '<p class="muted">Nada feito ainda.</p>'}</div>`); $('ed-panel').querySelectorAll('[data-n]').forEach((b) => { b.onclick = run(async () => { for (let n = Number(b.dataset.n); n > 0; n--) await E.doUndo(); }); }); },
  };
  const bodyOf = (s) => ({ what: s.kind, text: s.text, z: s.z === '' ? null : Number(s.z), limit: Number(s.limit), containers: s.containers });
  const questHtml = (q) => `<h3>${esc(q.title)}</h3><ol>${q.steps.map((s) => `<li>${esc(s)}</li>`).join('')}</ol>${q.texts.map((t) => `<blockquote>${esc(t.text).replace(/\n/g, '<br>')}</blockquote>`).join('')}<button class="btn btn-primary" type="button" id="qs-put">Pôr no mapa</button>`;
  function diagHtml(d) {
    const names = { unknown: 'Ids desconhecidos', tele: 'Teleportes ruins', town: 'Templos', spawn: 'Criaturas fora do mapa', spawnstuck: 'Criaturas presas', spawnpz: 'Monstros em proteção', uid: 'Unique ids repetidos', house: 'Casas', noground: 'Itens sem chão', dup: 'Itens repetidos', corpse: 'Corpos', reach: 'Sem acesso', pile: 'Pilhas altas', housedoor: 'Portas e saídas de casas', depot: 'Depósitos sem cidade', teleloop: 'Teleportes que se devolvem', stairs: 'Escadas e buracos para o nada', waypoint: 'Pontos de referência', creature: 'Criaturas desconhecidas', spawnempty: 'Spawns vazios', spawntwin: 'Criaturas no mesmo tile' }, max = Math.max(1, ...Object.values(d.floors)), fmt = window.ForgeBridge.fmtNum;
    return `<div id="dg-text"><p class="ed-score"><b>${d.score}</b> de 100</p><p>${fmt(d.tiles)} tiles, ${fmt(d.items)} itens de ${fmt(d.kinds)} tipos, ${fmt(d.monsters)} monstros e ${d.npcs} NPCs em ${fmt(d.spawns)} spawns, ${d.houses} casas, ${d.towns.length} cidades.</p><p class="muted">${d.special.door || 0} portas, ${d.special.container || 0} baús e recipientes, ${d.special.teleport || 0} teleportes, ${d.special.aid || 0} action ids, ${d.special.uid || 0} unique ids, ${d.special.text || 0} textos, ${d.special.depot || 0} depósitos, ${fmt(d.zones.pz || 0)} tiles de proteção.</p>${Object.entries(d.issues).map(([k, v]) => `<details><summary>${names[k] || k} <b>${fmt(v.n)}</b></summary><div class="ed-list ed-short">${v.rows.map((r) => `<button type="button" class="ed-item" data-go="${r.pos.join()}"><span>${esc(r.text)}</span><small class="muted mono">${r.pos.join(', ')}</small></button>`).join('')}</div></details>`).join('') || '<p class="ed-good">Nenhum problema achado.</p>'}</div><details><summary>Tiles por andar</summary>${Object.entries(d.floors).map(([z, n]) => `<div class="ed-bar"><span class="mono">${z}</span><i style="width:${(100 * n) / max}%"></i><small>${fmt(n)}</small></div>`).join('')}</details><details><summary>Chãos e itens mais usados</summary>${[...d.grounds, ...d.loot].map(([i, n]) => `<div class="ed-item">${icon(i, 24)}<span>${esc(d.names[i])}</span><small class="muted">${fmt(n)}</small></div>`).join('')}</details><button class="btn-chip" type="button" id="dg-copy">Copiar resumo</button>`;
  }
  /** draws a panel again after a wait, only when it is still the one on screen */
  const againTo = (p) => (T.panel === p ? panels[p]() : undefined);
  function panelTo(p) { T.panel = p; panel(); }
  function panel() { if (!E.cat) return; if (!E.map && T.panel !== 'files') T.panel = 'files'; $('ed-panel-pick').value = T.panel; Promise.resolve(panels[T.panel]()).catch(E.fail); }

  // ---------------------------------------------------------------- generators
  const WORDS = { hunt: 'hunt', hunts: 'hunt', cacada: 'hunt', castelo: 'castelo', castle: 'castelo', cidadela: 'cidadela', catedral: 'catedral', igreja: 'catedral', costa: 'ap_costa', litoral: 'ap_costa', serra: 'ap_montanha', claustro: 'claustro', anfiteatro: 'anfiteatro', palacio: 'palacio_espelhado', fortaleza: 'fortaleza_lava', caveira: 'rosto_demonio', demonio: 'rosto_demonio', rosto: 'rosto_demonio', estrela: 'chefe_estrela', pentagrama: 'chefe_estrela', arena: 'anfiteatro', observatorio: 'observatorio', torre: 'observatorio', santuario: 'santuario', salao: 'salao', cidade: 'cidade', city: 'cidade', vila: 'vila', labirinto: 'labirinto', maze: 'labirinto', masmorra: 'salas', dungeon: 'salas', catacumba: 'catacumba', ilha: 'ilha', arquipelago: 'arquipelago', planalto: 'planalto' };
  const TWORDS = { gelo: 'gelo', neve: 'gelo', ice: 'gelo', gelada: 'gelo', gelado: 'gelo', lava: 'lava', vulcao: 'lava', fogo: 'lava', dragao: 'lava', cripta: 'cripta', morto: 'cripta', mortos: 'cripta', ossos: 'cripta', floresta: 'floresta', mata: 'floresta', pantano: 'pantano', deserto: 'deserto', areia: 'deserto', ruina: 'ruina', ruinas: 'ruina', caverna: 'caverna', ceu: 'ceu', escura: 'escura', escuro: 'escura' };
  function kindIn(p) { const w = p.words.find((q) => WORDS[q]); return w ? { kind: WORDS[w], words: new Set(p.words.filter((q) => WORDS[q] || TWORDS[q])) } : null; }
  const flatBox = (keys) => { const b = C.boxOf(keys); return b && [b[0], b[1], b[3], b[4]]; };
  /** the known word closest to a mistyped one, or '' */
  function nearWord(w, c) {
    if (w.length < 4) return ''; let best = '', top = w.length > 6 ? 3 : 2;
    for (const raw of new Set([...c.concepts.map(word), ...Object.keys(WORDS), ...Object.keys(TWORDS)])) {
      const q = E.ui.norm(raw); if (Math.abs(q.length - w.length) >= top) continue;
      let row = Array.from({ length: q.length + 1 }, (_, i) => i); for (let i = 1; i <= w.length; i++) { const next = [i]; for (let j = 1; j <= q.length; j++) next.push(Math.min(row[j] + 1, next[j - 1] + 1, row[j - 1] + (w[i - 1] === q[j - 1] ? 0 : 1))); row = next; }
      if (row[q.length] < top) { top = row[q.length]; best = raw; }
    }
    return best;
  }
  const themeIn = (p) => TWORDS[p.words.find((w) => TWORDS[w])] || 'pedra';
  /** the model, loaded once and again after a lesson */
  async function lessons(fresh) { if (fresh || !K.model) K.setModel(await E.api('learned')); return K.model; }
  /** the decoration real maps of the theme's biome have, with the facts of its items loaded */
  async function habitOf(theme) {
    await lessons(); const biome = K.BIOME[theme], d = biome && K.model.decor[biome]; if (!d) return null;
    await E.facts(Object.keys(d.items).map(Number)); const list = K.habit(E.cat, biome); return list.length ? list : null;
  }
  async function generate(kind, o) {
    if (K.KINDS[kind]) await lessons();
    const auto = o.theme === 'auto', themes = auto ? [...new Set(Object.values(K.THEME))] : [o.theme], habits = {};
    if (o.habit) for (const t of themes) habits[t] = await habitOf(t);
    const k = G.KINDS[kind], b = o.keys ? C.boxOf(o.keys) : null, n = o.grid || 1, w = b ? b[3] - b[0] + 1 : o.w, h = b ? b[4] - b[1] + 1 : o.h;
    if (w * h * n * n > 1048576) throw new Error('Grande demais: até 1024 x 1024 tiles por geração.');
    if (w * h * n * n > 90000) { E.toast('Mapa grande: pode levar alguns segundos.'); await new Promise((q) => setTimeout(q, 40)); }
    const x0 = b ? b[0] : Math.floor(E.cam.x - (w * n + 4 * (n - 1)) / 2), y0 = b ? b[1] : Math.floor(E.cam.y - (h * n + 4 * (n - 1)) / 2), z0 = E.cam.z - (k.up || 0), set = o.keys ? new Set(o.keys.map((q) => { const p = unkey(q); return p[0] + ',' + p[1]; })) : null;
    if (x0 < 0 || y0 < 0) throw new Error('Não cabe aqui; vá mais para o meio do mapa.');
    await E.facts([...G.extraIds(), ...window.ForgeBuild.fallIds(E.cat)]); if (E.shareModels) { E.shareModels(); await E.facts([...new Set((G.models || []).flatMap((m) => m.floors.flatMap((f) => f.things.map((t) => t[2]).filter((t) => typeof t === 'number'))))]); } const boss = k.group === 'Chefes' ? E.bossName(o.boss) : '';
    if (z0 < 0) throw new Error('Este gerador usa o andar de cima; desça um andar.');
    const W = w * n + 4 * (n - 1), H2 = h * n + 4 * (n - 1);
    await draft(k.label, (s) => {
      if (G.modelsTry) { G.modelsTry.clear(); G.modelsFit.clear(); }
      const tx = E.tx(k.label), add = { spawns: [], houses: [], towns: [], notes: [] }, keys = [], range = o.to && o.to !== o.level, seen = new Set(), theme = auto ? K.themeFor(K.KINDS[kind].family, C.rng(s + 5)) : o.theme, names = G.monstersFor(E.cat, theme, o.level, 3);
      for (let j = 0; j < n; j++) for (let i = 0; i < n; i++) {
        const q = s + i * 31 + j * 977, drawn = set && set.size < w * h ? { has: (x, y) => set.has((x0 + x) + ',' + (y0 + y)) } : null, p = G.make(kind, w, h, q, Object.assign({}, o, { outline: drawn || o.outline })), got = G.paintPlan(tx, p, x0 + i * (w + 4), y0 + j * (h + 4), z0, theme, q, { habit: habits[theme], monsters: names, decor: o.decor, spawns: o.spawns && !range, boss, doors: o.doors, allowed: set && set.size < w * h ? (x, y) => set.has(x + ',' + y) : null });
        for (const a of ['spawns', 'houses', 'towns']) add[a].push(...got[a]); for (const q2 of got.keys) keys.push(q2);
        const X = x0 + i * (w + 4), Y = y0 + j * (h + 4); if (p.entry && !add.entry) add.entry = [X + p.entry[0], Y + p.entry[1]];
        for (const [a, c, t] of p.notes) add.notes.push({ text: t, pos: [X + a, Y + c, z0] });
        if (range && o.spawns && p.packs) { const l = B.levelSpawns((a, c, d) => tx.get(a, c, d), E.cat, got.keys, { from: o.level, to: o.to, order: 'entrada', entry: [X + p.entry[0], Y + p.entry[1]], density: p.packs.density, species: 3, seed: q }); add.spawns.push(...l.spawns); l.names.forEach((nm) => seen.add(nm)); }
      }
      const left = G.modelsLeft ? G.modelsLeft() : [];
      return { tx, keys, fill: theme, side: { add }, fx: { biome: theme, entry: add.entry }, info: left.length ? `sem lote para: ${left.join(', ')}` : add.spawns.length ? `${add.spawns.reduce((a, q) => a + q.m.length, 0)} criaturas: ${boss ? boss : (range ? [...seen] : names).slice(0, 6).join(', ')}` : '' };
    }, o.count || 1, () => ready(C.rectKeys(x0, y0, x0 + W - 1, y0 + H2 - 1, E.cam.z), 4).then(() => E.ensure(x0, y0, x0 + W, y0 + H2, Math.max(0, z0 - (G.modelsUp ? G.modelsUp() : 0)), z0 + 2, 4)), [x0, y0, x0 + W - 1, y0 + H2 - 1]);
  }
  /** a picture's terrain laid on the map as a draft */
  async function fromPicture(got, name) {
    const theme = K.BIOME[got.biome] ? got.biome : got.biome === 'pedra' ? 'pedra' : 'caverna', w = got.w, h = got.h; await lessons(); const habit = await habitOf(theme);
    const x0 = Math.floor(E.cam.x - w / 2), y0 = Math.floor(E.cam.y - h / 2), z = E.cam.z; if (x0 < 0 || y0 < 0) throw new Error('Não cabe aqui; vá mais para o meio do mapa.');
    E.toast(`${name}: ${w} x ${h} tiles, ${got.size} px por tile, bioma ${got.biome}.`);
    await draft('Imagem', (s) => { const tx = E.tx('Imagem'), p = K.fromPicture(got, C.rng(s)), r = G.paintPlan(tx, p, x0, y0, z, theme, s, { spawns: false, habit }); return { tx, keys: r.keys, fill: theme, side: { add: { spawns: [], houses: [], towns: [] } }, info: `${w} x ${h} tiles` }; }, 1, () => ready(C.rectKeys(x0, y0, x0 + w - 1, y0 + h - 1, z), 4), [x0, y0, x0 + w - 1, y0 + h - 1]);
  }
  async function makeWorld(g) {
    const size = Math.max(120, Math.min(1000, g.size || 200)), x = Math.floor(E.cam.x - size / 2), y = Math.floor(E.cam.y - size / 2), z = Math.min(7, E.cam.z);
    if (g.learned) await lessons();
    if (x < 0 || y < 0) throw new Error('O continente não cabe aqui; vá mais para o meio do mapa.');
    await draft('Continente', (s) => { const tx = E.tx('Continente'), got = G.world(tx, x, y, z, size, s, { hunts: g.hunts, level: g.level, to: g.to, lairs: g.lairs, learned: g.learned }); return { tx, keys: got.keys, fill: 'floresta', side: { add: got }, fx: { entry: got.towns[0], biome: 'floresta' }, info: `${got.towns.length} cidade, ${got.notes.length} lugares` }; }, 1, () => E.ensure(x, y, x + size, y + size, Math.max(0, z - (G.modelsUp ? G.modelsUp() : 0)), z + 1, 4), [x, y, x + size - 1, y + size - 1]);
  }

  // ---------------------------------------------------------------- files
  async function openMap(body) { if (!(await leave())) return; E.reset(await E.api('open', body)); topbar(); panelTo('mini'); }
  async function leave() { if (!E.map || E.saved) return true; const v = await ask('O mapa aberto tem mudanças não gravadas', [['what', 'O que fazer', 'save', [['save', 'gravar antes'], ['drop', 'abrir sem gravar']]]], 'Continuar'); if (!v) return false; if (v.what === 'save') { await E.save(); if (!E.saved) { E.toast('Parte do mapa não foi gravada. Corrija ou desfaça antes de sair.', true); return false; } } return true; }
  async function newMap() { const v = await ask('Novo mapa', [['name', 'Nome', 'meu-mapa'], ['width', 'Largura', 1024, 'number'], ['height', 'Altura', 1024, 'number'], ['fill', 'Começar com', '', [['', 'nada'], ...Object.keys(E.cat.grounds).filter((n) => !E.cat.grounds[n].solid).map((n) => [n, n.replace(/^cinders /, '')])]]], 'Criar'); if (!v || !(await leave())) return; E.reset(await E.api('new', v)); if (v.fill) { const keys = areaKeys(64, 48); await E.ensureKeys(keys); const tx = E.tx('Chão inicial'); C.paintGround(tx, keys, v.fill, {}, C.rng(seed())); E.commit(tx); } topbar(); panelTo('mini'); }
  function files(accept, many, then) { const inp = document.createElement('input'); inp.type = 'file'; inp.accept = accept; inp.multiple = many; inp.onchange = run(async () => { if (inp.files.length) await then([...inp.files]); }); inp.click(); }
  async function send(f, mode) {
    const r = await fetch(`/api/editor/upload?mode=${mode}&filename=${encodeURIComponent(f.name)}`, { method: 'POST', body: f }), d = await r.json();
    if (!r.ok) throw new Error(d.error || 'O arquivo não pôde ser lido.');
    return d;
  }
  function upload(mode) {
    const inp = document.createElement('input'); inp.type = 'file'; inp.accept = mode === 'xml' ? '.xml' : '.otbm,.otgz,.gz,.zip';
    inp.onchange = () => { if (inp.files[0]) sendFile(inp.files[0], mode); };
    inp.click();
  }
  async function sendFile(f, mode) {
    try {
      if (mode === 'open' && !(await leave())) return; await E.flush(); status(`Enviando ${f.name}...`);
      const r = await fetch(`/api/editor/upload?mode=${mode}&filename=${encodeURIComponent(f.name)}`, { method: 'POST', body: f }), d = await r.json(); status();
      if (!r.ok) throw new Error(d.error || 'O arquivo não pôde ser lido.');
      if (mode === 'import') { importForm(d); return; }
      if (mode === 'xml') { E.tookIn('Carregar XML', { spawns: d.spawns, houses: d.houses }); topbar(); E.toast('XML carregado. Ctrl+Z desfaz.'); } else { E.reset(d); topbar(); panelTo('mini'); }
    } catch (e) { status(); E.fail(e); }
  }
  const importForm = (d) => E.importGhost(d).catch(E.fail);
  async function doSave(label) { try { status('Gravando...'); const r = await E.save(typeof label === 'string' ? label : ''); status(); topbar(); if (E.aside.size) E.toast('Gravado, menos o que o mapa não aceitou. Corrija ou desfaça essas mudanças.', true); else E.toast(`Gravado em ${r.path}`); } catch (e) { status(); E.fail(e); } }
  let auto = null;
  function autosave() { clearInterval(auto); const m = store.get('auto', 5); if (m) auto = setInterval(() => { if (E.map && !E.saved && !E.draft && !from) E.save('automatico').then(() => { topbar(); status('Gravado sozinho agora'); }).catch(E.fail); }, m * 60000); }

  // ---------------------------------------------------------------- frame: top bar, tools, options, status
  function topbar() {
    H('ed-name', E.map ? `<b>${esc(E.map.open)}</b> <span class="muted">${E.saved ? 'gravado' : 'não gravado'}${E.map.pair ? '' : ' · sem sprites'}</span>${E.mask ? ' <span class="badge">máscara</span>' : ''}` : '<span class="muted">Nenhum mapa aberto</span>');
    $('ed-pair').classList.toggle('hidden', !E.map || E.map.pair);
    $('ed-undo').disabled = !E.undo.length; $('ed-redo').disabled = !E.redo.length; $('ed-save').disabled = !E.map; $('ed-empty').classList.toggle('hidden', !!E.map); if (!said) status();
  }
  E.onChange = () => { topbar(); status(); if (T.panel === 'undo') panels.undo(); };
  function toolbar() {
    const hide = new Set(store.get('hidden', []));
    H('ed-tools', TOOLS.filter((t) => !hide.has(t[0])).map((t) => `<button type="button" class="ed-tool${T.tool === t[0] ? ' active' : ''}" data-t="${t[0]}" title="${t[3]} (${t[2]})" aria-pressed="${T.tool === t[0]}"><span>${t[1]}</span><kbd>${t[2]}</kbd></button>`).join(''));
    $('ed-tools').querySelectorAll('button').forEach((b) => { b.onclick = () => setTool(b.dataset.t); });
  }
  function toolOptions() {
    const t = T.tool, sized = !['sel', 'wand', 'bucket', 'door', 'creature', 'note', 'ruler', 'line'].includes(t), o = [];
    if (sized) o.push(`<span class="ed-opt">Tamanho ${[1, 2, 3, 5, 7, 9].map((n) => `<button class="btn-chip${T.size === n ? ' active' : ''}" type="button" data-size="${n}">${n}</button>`).join('')}</span><button class="btn-chip" type="button" id="to-shape">${T.shape === 'circle' ? 'Redondo' : 'Quadrado'}</button>`);
    if (t === 'doodad') o.push(`<label class="ed-opt">Densidade <input type="range" id="to-den" min="0.05" max="1" step="0.05" value="${esc(T.density)}"></label>${T.doodads.length > 1 ? `<span class="muted">mistura de ${T.doodads.length}</span>` : '<button class="btn-chip" type="button" id="to-how">Como fica no mapa</button>'}`);
    if (t === 'wand') o.push(`<select class="select" id="to-wk" aria-label="O que a varinha pega">${opts([['auto', 'Parede ou chão'], ['ground', 'Só chão'], ['item', 'Mesmo item'], ['zone', 'Mesma zona'], ['house', 'Mesma casa']], T.wandKind)}</select>${[0.25, 0.5, 0.75, 1].map((n) => `<button class="btn-chip${T.wandShare === n ? ' active' : ''}" type="button" data-share="${n}">${n * 100}%</button>`).join('')}`);
    if (t === 'erase') o.push(`<select class="select" id="to-er" aria-label="O que apagar">${opts([['things', 'Objetos, deixa o chão'], ['top', 'Só o do topo'], ['all', 'Tile inteiro']], T.eraser)}</select>`);
    if (t === 'zone') o.push(`<select class="select" id="to-zn" aria-label="Zona">${opts([[1, 'Proteção'], [4, 'Sem PvP'], [16, 'PvP'], [8, 'Sem logout'], [0, 'Limpar zonas']], T.zone)}</select><span class="muted">Alt tira</span>`);
    if (t === 'house') { const h = E.houses.find((q) => q.id === T.house); o.push(`<span>${h ? esc(h.name) : 'Nenhuma casa ativa'}</span><button class="btn-chip" type="button" id="to-hs">Casas</button>`); }
    if (t === 'creature') o.push(`<b>${esc(T.creature || 'Escolha na paleta')}</b><label class="ed-opt">Renasce em <input class="input ed-num" type="number" id="to-secs" min="1" value="${esc(T.secs)}"> s</label><button class="btn-chip" type="button" id="to-cr">Editar visual</button>`);
    if (t === 'edge') o.push(`<button class="btn-chip" type="button" id="to-in">${T.edgeInner ? 'Por dentro do traço' : 'Por fora do traço'}</button>`);
    if (t === 'mountain') o.push(`<label class="ed-opt">Topo <select class="select" id="to-top">${opts(Object.keys(E.cat ? E.cat.grounds : {}).filter((n) => !E.cat.grounds[n].solid).map((n) => [n, n.replace(/^cinders /, '')]), T.partner || 'cinders thick lush grass')}</select></label>`);
    if (['ground', 'bucket', 'mountain', 'erase', 'sel'].includes(t)) o.push(`<button class="btn-chip${E.edge.auto ? ' active' : ''}" type="button" id="to-auto">Borda automática</button><button class="btn-chip" type="button" id="to-edge">Ajustes da borda</button>`);
    if (E.moreOptions) o.push(...E.moreOptions(t, BOXED.has(t)));
    if (E.pinBar) E.pinBar();
    H('ed-opts', o.join('') || `<span class="muted">${(TOOLS.find((q) => q[0] === t) || [])[3] || ''}</span>`);
    const w = (id, fn, evn) => { if ($(id)) $(id)[evn || 'onclick'] = (ev) => { fn(ev.target.value); if (!evn) toolOptions(); E.redraw(); }; };
    $('ed-opts').querySelectorAll('[data-size]').forEach((b) => { b.onclick = () => { T.size = Number(b.dataset.size); toolOptions(); E.redraw(); }; }); $('ed-opts').querySelectorAll('[data-share]').forEach((b) => { b.onclick = () => { T.wandShare = Number(b.dataset.share); toolOptions(); }; });
    w('to-shape', () => { T.shape = T.shape === 'circle' ? 'square' : 'circle'; }); w('to-in', () => { T.edgeInner = !T.edgeInner; }); w('to-auto', () => edgeSet('auto', !E.edge.auto)); w('to-edge', edgeModal); w('to-hs', () => panelTo('world')); w('to-cr', editCreature); w('to-how', run(() => E.placeForm(T.doodads[0])));
    w('to-den', (v) => { T.density = Number(v); }, 'onchange'); w('to-wk', (v) => { T.wandKind = v; }, 'onchange'); w('to-er', (v) => { T.eraser = v; }, 'onchange'); w('to-zn', (v) => { T.zone = Number(v); }, 'onchange'); w('to-secs', (v) => { T.secs = Math.max(1, num(v, 60)); }, 'onchange'); w('to-top', (v) => { T.partner = v; }, 'onchange');
    if (E.bindOptions) E.bindOptions();
  }
  function edgeModal() {
    const e = E.edge, m = modal('Borda automática', `${field('Quais bordas', `<select class="select" id="ej-mode">${opts([['both', 'por fora e por dentro'], ['outer', 'só por fora'], ['inner', 'só por dentro']], e.mode)}</select>`)}${check('ej-auto', 'Ligada ao pintar', e.auto)}${check('ej-replaceManual', 'Refazer bordas desenhadas à mão', e.replaceManual)}${check('ej-onPaste', 'Refazer bordas ao colar', e.onPaste)}${check('ej-vary', 'Variar as peças de chão', e.vary)}<p class="muted">Para arredondar ou deixar o terreno mais selvagem, use o painel Seleção, em Forma do terreno.</p><h3>Chãos sem borda entre si</h3><div id="ej-quiet"></div>`); E.quietForm($('ej-quiet'));
    $('ej-mode').onchange = (ev) => edgeSet('mode', ev.target.value); m.querySelectorAll('[type=checkbox]').forEach((c) => { c.onchange = () => edgeSet(c.id.slice(3), c.checked); });
  }
  const VIEWS = [['lower', 'Andares de baixo'], ['shade', 'Sombrear os de baixo'], ['grid', 'Grade'], ['zones', 'Zonas'], ['houses', 'Casas'], ['spawns', 'Criaturas'], ['notes', 'Notas'], ['mechs', 'Mecanismos'], ['robots', 'Teste com robôs'], ['players', 'Dados dos jogadores'], ['ids', 'AID, UID e teleportes'], ['items', 'Tiles com itens'], ['hidden', 'Itens invisíveis'], ['faulty', 'Falta chão ou item desconhecido'], ['changed', 'Só o que mudei'], ['counts', 'Contagem de criaturas'], ['flat', 'Cores do minimapa'], ['walk', 'Onde se anda'], ['light', 'Luz'], ['anim', 'Animações'], ['wind', 'Vento nas árvores'], ['flash', 'Efeitos ao mudar o mapa'], ['card', 'Cartão ao passar o mouse']];
  function viewButtons() { $('ed-play').classList.toggle('active', !!E.play); if ($('vw-list')) viewModal(); }
  function viewModal() {
    const m = modal('Exibir', `<div id="vw-list" class="ed-two">${VIEWS.map(([k, l]) => check('vw-' + k, l, E.view[k])).join('')}</div><p class="muted">Os efeitos de chegada e o clima ficam no painel Efeitos e clima.</p>${field('Qualidade', `<select class="select" id="vw-q">${opts([['alta', 'Alta'], ['media', 'Média'], ['baixa', 'Baixa, para PC fraco']], E.view.quality)}</select>`)}`);
    m.querySelectorAll('#vw-list input').forEach((c) => { c.onchange = () => E.setView(c.id.slice(3), c.checked); }); $('vw-q').onchange = (ev) => E.setView('quality', ev.target.value);
  }
  function layoutModal() {
    const l = Object.assign({ side: 'left', cell: 'normal', preset: 'completo' }, store.get('layout', {})), hide = new Set(store.get('hidden', []));
    const m = modal('Layout', `${field('Modelo', `<select class="select" id="ly-preset">${opts([['completo', 'Completo'], ['compacto', 'Compacto: ferramentas sem nome'], ['classico', 'Clássico: só o mapa e a paleta']], l.preset)}</select>`)}${field('Paleta', `<select class="select" id="ly-side">${opts([['left', 'à esquerda'], ['right', 'à direita']], l.side)}</select>`)}${field('Itens da paleta', `<select class="select" id="ly-cell">${opts([['compact', 'compactos'], ['normal', 'normais'], ['large', 'grandes']], l.cell)}</select>`)}<p class="muted">Ferramentas à vista. As escondidas continuam no atalho.</p><div class="ed-two">${TOOLS.map((t) => check('lt-' + t[0], t[1], !hide.has(t[0]))).join('')}</div>`);
    const save = () => { store.set('layout', { side: $('ly-side').value, cell: $('ly-cell').value, preset: $('ly-preset').value }); layout(); }; ['ly-side', 'ly-cell', 'ly-preset'].forEach((i) => { $(i).onchange = save; });
    m.querySelectorAll('[id^=lt-]').forEach((c) => { c.onchange = () => { const k = c.id.slice(3); if (c.checked) hide.delete(k); else hide.add(k); store.set('hidden', [...hide]); toolbar(); }; });
  }
  function layout() { const l = Object.assign({ side: 'left', cell: 'normal', preset: 'completo' }, store.get('layout', {})); $('view-editor').dataset.side = l.side; $('view-editor').dataset.cell = l.cell; $('view-editor').dataset.preset = l.preset; }
  function status(msg) {
    if (msg !== undefined || !E.map) said = msg || ''; if (msg === undefined) said = '';
    if (!E.map) { H('ed-status', esc(said)); return; }
    const h = E.hover, t = h && E.world.get(...h, E.cam.z), top = t && t[2][t[2].length - 1];
    H('ed-status', `<button class="btn-chip mono" type="button" id="st-pos" title="Ir para uma posição (Ctrl+G)">${h ? h.join(', ') : `${Math.floor(E.cam.x)}, ${Math.floor(E.cam.y)}`}, ${E.cam.z}</button><button class="btn-chip" type="button" id="st-back">Voltar</button><span class="ed-floor"><button class="btn-chip" type="button" id="st-up" aria-label="Andar de cima">▲</button><b class="mono">Andar ${E.cam.z}</b><button class="btn-chip" type="button" id="st-down" aria-label="Andar de baixo">▼</button></span><span class="mono">${Math.round((E.cam.tile / 32) * 100)}%</span><span class="muted">${top ? esc(itemName(idOf(top))) + ' ' + idOf(top) : ''}</span><span class="ed-grow"></span>${E.sel.size ? (() => { const b = E.sel.size < 50000 ? C.boxOf(E.sel) : null; return `<span>${b ? `${b[3] - b[0] + 1} x ${b[4] - b[1] + 1}, ` : ''}${E.sel.size} tiles</span>`; })() : ''}<span>${esc(said)}</span>`);
    $('st-pos').onclick = goDialog; $('st-back').onclick = goBack; $('st-up').onclick = () => floor(-1); $('st-down').onclick = () => floor(1);
  }
  function card() {
    const el = $('ed-card'), h = E.hover, t = h && E.world.get(...h, E.cam.z);
    if (!E.view.card || !t || from || E.play || E.ghost || !t[2].some((i) => typeof i === 'object' || E.cat.fact(idOf(i)).ct)) { el.classList.add('hidden'); return; }
    el.innerHTML = t[2].filter((i) => typeof i === 'object' || E.cat.fact(idOf(i)).ct).map((i) => { const e = typeof i === 'object' ? i : { i }; return `<b>${esc(itemName(e.i))}</b> <small class="mono muted">${e.i}</small>${e.a ? `<br>Action id ${e.a}` : ''}${e.u ? `<br>Unique id ${e.u}` : ''}${e.to ? `<br>Leva a ${e.to.join(', ')}` : ''}${e.t ? `<br>${esc(e.t.slice(0, 160))}` : ''}${e.c ? `<br>Dentro: ${e.c.map((q) => esc(itemName(idOf(q))) + (q.n ? ' x' + q.n : '')).join(', ')}` : ''}`; }).join('<hr>');
    el.classList.remove('hidden'); el.style.left = E.mouse[0] + 16 + 'px'; el.style.top = E.mouse[1] + 16 + 'px';
  }
  let miniAt = 0;
  function miniDraw() { const cv = $('ed-mini'); if (!cv || !E.map) return; const g = cv.getContext('2d'); cv.org = E.drawMini(g, cv.width, cv.height, E.cam.x, E.cam.y, E.cam.z, T.mini); const w = (E.canvas.w / E.cam.tile) * T.mini, h = (E.canvas.h / E.cam.tile) * T.mini; g.strokeStyle = '#ffd27a'; g.strokeRect(cv.width / 2 - w / 2, cv.height / 2 - h / 2, w, h); }
  E.after = () => { const n = performance.now(); if (T.panel === 'mini' && n - miniAt > 120) { miniAt = n; miniDraw(); } };

  // ---------------------------------------------------------------- start
  let booted = false;
  async function activate() {
    E.active = true;
    if (!booted) {
      booted = true;
      H('ed-panel-pick', opts(PANELS)); $('ed-panel-pick').onchange = (ev) => panelTo(ev.target.value);
      layout(); toolbar(); E.start($('ed-canvas')); bindCanvas($('ed-canvas'));
      window.addEventListener('keydown', onKey, true); window.addEventListener('keyup', (ev) => { if (ev.key === ' ') space = false; if (E.play) E.play.keys.delete(ev.key.toLowerCase()); }, true); window.addEventListener('blur', () => { space = false; if (E.play) E.play.keys.clear(); });
      document.addEventListener('pointerdown', (ev) => { if (!ev.target.closest('#ed-menu, #ed-canvas')) hideMenu(); });
      window.addEventListener('beforeunload', (ev) => { if (E.map && !E.saved) ev.preventDefault(); });
      $('ed-q').oninput = () => { T.q = $('ed-q').value; palette(); };
      const b = { 'ed-undo': E.doUndo, 'ed-redo': E.doRedo, 'ed-save': () => doSave(), 'ed-play': togglePlay, 'ed-view': viewModal, 'ed-layout': layoutModal, 'ed-keys': shortcuts, 'ed-find-btn': finder, 'ed-new': newMap, 'ed-open': () => upload('open'), 'ed-newbrush': () => editBrush(['wall', 'doodad', 'carpet'].includes(T.tab) ? T.tab : 'ground') };
      for (const [id, fn] of Object.entries(b)) on(id, fn);
      on('ed-pair', () => window.ForgeBridge.switchTab('settings'));
      try { E.cat = new C.Catalog(await E.api('catalog')); E.learnWords(); T.ground = 'cinders thick lush grass'; T.wall = Object.keys(E.cat.walls)[0]; T.doodads = ['bushes']; const s = await E.api('state'); if (s.open) E.reset(s); } catch (e) { E.fail(e); booted = false; return; }
      autosave(); toolOptions(); palette(); topbar(); panel(); status();
    }
    E.fit(); E.redraw();
  }
  /** the next click on the map answers `done([x, y, z])`; null takes the question back */
  E.pick = (say, done) => { E.picking = done ? { done } : null; $('ed-canvas').classList.toggle('ed-picking', !!E.picking); status(E.picking ? say + ' Esc cancela.' : ''); E.redraw(); if (E.picking) $('ed-canvas').focus(); };
  E.palette = palette;
  E.ui = { esc, H, toolOptions, files, send, setTool, flip, doSave, togglePlay, TOOLS, PANELS, goRows, itemName, field, opts, check, ask, modal, closeModal, run, on, ready, resolve, active, choose, icon, saveLib, startStamp, movePaste, floorSel, areaKeys, draft, panelTo, againTo, panels, seed, num, note, saveNotes, generate, job, paintIcons, panel, modal, status, onSel, brushName: () => T.ground, walkOk, WORDS, TWORDS, norm: (w) => String(w).toLowerCase().normalize('NFD').replace(/[^a-z0-9 ]/g, '') };
  window.ForgeEditor = { activate, /** where the owner is looking, everything drawn already sent */ async spot() { if (!E.map) return null; await E.flush(); const [x, y] = E.sel.size ? ((b) => [(b[0] + b[2]) >> 1, (b[1] + b[3]) >> 1])(selArea()) : [Math.floor(E.cam.x), Math.floor(E.cam.y)]; return { x, y, z: E.cam.z }; }, sleep() { E.active = false; if (E.map) E.flush().catch(() => {}); } };
})();
