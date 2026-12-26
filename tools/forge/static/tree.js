/* Cinders Forge: the passive tree (O1089). The whole tree as the client draws it; a node is changed at the side and what is wrong is said by
   the game's own rules (tree.lua). Nothing is written before the save. */
(() => {
  'use strict';
  const B = () => window.ForgeBridge, M = () => window.ForgeMaker, $ = (id) => document.getElementById(id), esc = (s) => B().esc(String(s === undefined || s === null ? '' : s)), go = (fn) => M().go(fn);
  const RANK = { small: 'Pequeno', uncommon: 'Notável', rare: 'Notável raro', veryrare: 'Notável forte', mythic: 'Notável mítico', divine: 'Keystone', mastery: 'Maestria', socket: 'Encaixe de joia', start: 'Início' };
  const RING = { small: '#6d6259', uncommon: '#5f9f63', rare: '#4f86c6', veryrare: '#a06bd0', mythic: '#d99a3c', divine: '#e2562f', mastery: '#d8c27a', socket: '#59b8b0', start: '#8a7a66' };
  const VAR = { knight: ['warrior'], sorcerer: ['mystic', 'elementalist'], paladin: ['ranger'] };
  const st = { d: null, by: new Map(), sel: 0, tool: 'pick', cls: '', stat: '', q: '', cam: { x: 0, y: 0, k: 0.22 }, img: {}, ed: null, past: [], out: null, asked: 0, wait: 0, stale: false, busy: false, drag: null, hover: 0, size: 0 };
  const blank = () => ({ nodes: {}, added: [], links: { add: [], del: [] } }), copy = (v) => JSON.parse(JSON.stringify(v));
  const pc = (v) => String(v).replace('.', ','), stat = (k) => (st.d.stats[k] || { name: k }).name, title = (k) => k.replace(/^ironsage$/, 'Iron Sage').replace(/^bonelord$/, 'Bone Lord').replace(/^\w/, (c) => c.toUpperCase());
  const power = (k) => !st.d.stats[k], many = () => Object.keys(st.ed.nodes).length + st.ed.added.length + st.ed.links.add.length + st.ed.links.del.length;

  const me = window.ForgeBridge.page({ tab: 'tree', dirty: () => many(), loaded: () => st.d, reload: async () => { const cam = { ...st.cam }, sel = st.sel; await open(); st.cam = cam; choose(st.by.has(sel) ? sel : 0); } });
  async function activate() {
    if (me.fresh(st.d)) { fit(); paint(); return; }
    $('tr-body').innerHTML = '<p class="muted">Lendo a árvore.</p>';
    await open();
  }
  async function open() {
    clearTimeout(st.wait); st.asked += 1; st.stale = false; st.d = await M().load('tree'); st.ed = blank(); st.past = []; st.out = null;
    await Promise.all(st.d.sheets.map((s) => st.img[s] || new Promise((ok) => { const i = new Image(); i.onload = () => { st.img[s] = i; ok(); }; i.onerror = ok; i.src = `/api/tree/sheet?name=${s}`; })));
    merge(); frame(); side(); fit(true); paint(); show();
  }
  /** the tree with the changes of the page in it */
  function merge() {
    st.by = new Map(st.d.nodes.map((n) => [n.id, { ...n }]));
    for (const [id, e] of Object.entries(st.ed.nodes)) Object.assign(st.by.get(Number(id)), e, 'classes' in e ? { classes: e.classes || undefined } : {});
    for (const a of st.ed.added) st.by.set(a.id, { ...a, fresh: true, out: [], inputs: [], group: 0, orbit: -1 });
    const gone = new Set(st.ed.links.del.map((p) => key(...p))), seen = new Set(); st.links = [];
    const add = (a, b) => { const k = key(a, b); if (gone.has(k) || seen.has(k) || !st.by.has(a) || !st.by.has(b)) return; seen.add(k); st.links.push([st.by.get(a), st.by.get(b)]); };
    for (const n of st.d.nodes) for (const o of [...n.out, ...n.inputs]) add(n.id, o);
    gone.clear(); for (const [a, b] of st.ed.links.add) add(a, b);
    st.near = new Map(); for (const [a, b] of st.links) { for (const [p, q] of [[a, b], [b, a]]) (st.near.get(p.id) || st.near.set(p.id, []).get(p.id)).push(q.id); }
  }
  const key = (a, b) => (a < b ? `${a}-${b}` : `${b}-${a}`), node = () => st.by.get(st.sel);
  /** what this class gets from the node: the lane of the class, else the node's own */
  function given(n, cls) {
    const lane = st.d.lanes[n.id]; if (!cls || !lane) return n.s || {};
    for (const k of Object.keys(lane)) if (k === cls || (VAR[k] || []).includes(cls)) return lane[k];
    return n.s || {};
  }
  const lit = (n) => {
    if (st.cls && n.classes && !n.classes.includes(st.cls)) return false;
    const own = given(n, st.cls), all = [own, ...(n.m || []).map((e) => e.s)];
    if (st.stat && !all.some((s) => st.stat in s)) return false;
    const q = st.q.toLowerCase(); return !q || n.name.toLowerCase().includes(q) || String(n.id) === q || all.some((s) => Object.keys(s).some((k) => stat(k).toLowerCase().includes(q)));
  };

  // ---------------------------------------------------------------- the frame of the page
  function frame() {
    const list = Object.entries(st.d.stats).sort((a, b) => a[1].name.localeCompare(b[1].name));
    $('tr-body').innerHTML = `<div class="tr-bar"><div class="chip-row" id="tr-tools">${[['pick', 'Escolher'], ['move', 'Mover'], ['link', 'Ligar'], ['new', 'Novo nó']].map(([k, t]) => `<button type="button" class="btn-chip" data-tool="${k}">${t}</button>`).join('')}</div>
        <select class="input" id="tr-cls" aria-label="Classe"><option value="">Todas as classes</option>${Object.keys(st.d.classes).sort().map((c) => `<option value="${c}">${title(c)}</option>`).join('')}</select>
        <select class="input" id="tr-stat" aria-label="Atributo"><option value="">Todos os atributos</option>${list.map(([k, s]) => `<option value="${k}">${esc(s.name)}</option>`).join('')}</select>
        <input class="input" id="tr-q" type="search" placeholder="Nome, atributo ou número" aria-label="Buscar um nó"><span class="muted" id="tr-found"></span><button type="button" class="btn-chip" data-do="fit">Ver tudo</button></div>
      <div class="tr-two"><div class="tr-stage"><canvas id="tr-canvas" tabindex="0" aria-label="Árvore de passivas"></canvas><div id="tr-hint" class="tr-hint"></div></div><aside id="tr-side"></aside></div>
      <div id="tr-notes"></div><div id="tr-job"></div>
      <div class="lf-bar"><span class="lf-count" id="tr-count"></span><button type="button" class="btn btn-secondary" data-do="undo">Voltar uma mudança</button><button type="button" class="btn btn-secondary" data-do="try">Testar numa cópia</button><button type="button" class="btn btn-primary" data-do="save">Gravar árvore</button></div>`;
    const el = $('tr-body');
    el.querySelectorAll('[data-do]').forEach((b) => { b.onclick = () => go(doing[b.dataset.do]); });
    el.querySelectorAll('[data-tool]').forEach((b) => { b.onclick = () => { st.tool = b.dataset.tool; tools(); }; });
    $('tr-cls').value = st.cls; $('tr-stat').value = st.stat; $('tr-q').value = st.q;
    $('tr-cls').onchange = (e) => { st.cls = e.target.value; paint(); side(); }; $('tr-stat').onchange = (e) => { st.stat = e.target.value; paint(); };
    $('tr-q').oninput = (e) => { st.q = e.target.value; paint(); }; $('tr-q').onkeydown = (e) => { if (e.key !== 'Enter' || !st.hits.length) return; const at = st.hits.findIndex((n) => n.id === st.sel); choose(st.hits[(at + 1) % st.hits.length].id, true); };
    mouse($('tr-canvas')); tools();
  }
  const HINT = { pick: 'Clique num nó. Arraste o fundo para andar e use a roda para aproximar.', move: 'Arraste um nó para outro lugar. As ligações vão junto.', link: 'Clique em dois nós para ligar. Se já estiverem ligados, a ligação sai.', new: 'Clique num nó da árvore, depois no lugar do nó novo.' };
  function tools() { $('tr-tools').querySelectorAll('[data-tool]').forEach((b) => { b.classList.toggle('active', b.dataset.tool === st.tool); b.setAttribute('aria-pressed', b.dataset.tool === st.tool); }); $('tr-hint').textContent = HINT[st.tool]; $('tr-canvas').dataset.tool = st.tool; st.from = 0; paint(); }

  // ---------------------------------------------------------------- the picture
  function fit(all) {
    const c = $('tr-canvas'); if (!c) return; const r = c.parentElement.getBoundingClientRect(), dpr = window.devicePixelRatio || 1; if (!r.width) return;
    c.width = Math.round(r.width * dpr); c.height = Math.round(r.height * dpr); st.w = r.width; st.h = r.height; st.dpr = dpr;
    if (!all) return; const on = [...st.by.values()].filter((n) => !n.hidden), xs = on.map((n) => n.x), ys = on.map((n) => n.y), [a, b, e, f] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)];
    st.cam = { x: (a + b) / 2, y: (e + f) / 2, k: Math.min(st.w / (b - a + 200), st.h / (f - e + 200)) };
  }
  const sx = (x) => (x - st.cam.x) * st.cam.k + st.w / 2, sy = (y) => (y - st.cam.y) * st.cam.k + st.h / 2, wx = (x) => (x - st.w / 2) / st.cam.k + st.cam.x, wy = (y) => (y - st.h / 2) / st.cam.k + st.cam.y;
  let queued = 0;
  function paint() { if (!queued) queued = requestAnimationFrame(() => { queued = 0; draw(); }); }
  function draw() {
    const c = $('tr-canvas'); if (!c || !st.w) return; const g = c.getContext('2d'), k = st.cam.k, bad = new Set(((st.out && st.out.problems) || []).map((p) => p.id)), on = new Map();
    g.setTransform(st.dpr, 0, 0, st.dpr, 0, 0); g.fillStyle = '#0b0908'; g.fillRect(0, 0, st.w, st.h); g.imageSmoothingEnabled = k < 0.9;
    const some = Boolean(st.cls || st.stat || st.q); st.hits = [];
    for (const n of st.by.values()) if (!n.hidden) { const y = lit(n); on.set(n.id, y); if (y && some && n.rank !== 'start') st.hits.push(n); }
    $('tr-found').textContent = some ? `${st.hits.length} nós` : '';
    for (const [a, b] of st.links) {
      if (a.hidden || b.hidden) continue; const strong = a.id === st.sel || b.id === st.sel; g.strokeStyle = strong ? '#f0a44a' : on.get(a.id) && on.get(b.id) ? '#6b5a48' : '#2a2420'; g.lineWidth = Math.max(0.7, (strong ? 5 : 3.5) * k); g.beginPath();
      const c0 = st.d.groups[a.group - 1];
      if (a.group === b.group && a.orbit === b.orbit && a.orbit > 0 && c0 && a.rank !== 'start' && b.rank !== 'start') {
        const p = Math.atan2(a.y - c0[1], a.x - c0[0]), q = Math.atan2(b.y - c0[1], b.x - c0[0]), turn = ((q - p) % (2 * Math.PI) + 2 * Math.PI) % (2 * Math.PI);
        if (Math.min(turn, 2 * Math.PI - turn) < Math.PI * 0.9) g.arc(sx(c0[0]), sy(c0[1]), Math.hypot(a.x - c0[0], a.y - c0[1]) * k, p, q, turn > Math.PI); else { g.moveTo(sx(a.x), sy(a.y)); g.lineTo(sx(b.x), sy(b.y)); }
      } else { g.moveTo(sx(a.x), sy(a.y)); g.lineTo(sx(b.x), sy(b.y)); }
      g.stroke();
    }
    for (const n of st.by.values()) {
      if (n.hidden) continue; const x = sx(n.x), y = sy(n.y), r = Math.max(1.6, (n.size / 2) * k * (n.rank === 'start' ? 0.8 : 1.15)); if (x < -r || y < -r || x > st.w + r || y > st.h + r) continue;
      g.globalAlpha = on.get(n.id) ? 1 : 0.22; g.beginPath(); g.arc(x, y, r, 0, 7); g.fillStyle = r < 4 ? RING[n.rank] : '#171210'; g.fill();
      const i = st.d.icons[n.icon], im = i && st.img[i[4]];
      if (im && r >= 4) { g.save(); g.beginPath(); g.arc(x, y, r * 0.9, 0, 7); g.clip(); g.drawImage(im, i[0], i[1], i[2], i[3], x - r * 0.9, y - r * 0.9, r * 1.8, r * 1.8); g.restore(); }
      if (r >= 4) { g.lineWidth = Math.max(1, 3 * k); g.strokeStyle = RING[n.rank]; g.beginPath(); g.arc(x, y, r, 0, 7); g.stroke(); }
      g.globalAlpha = 1; const mark = bad.has(n.id) ? '#ff5b45' : n.id === st.sel ? '#ffd08a' : n.fresh || st.ed.nodes[n.id] ? '#7fd18b' : n.id === st.from ? '#8ec5ff' : '';
      if (mark) { g.lineWidth = 2.5; g.strokeStyle = mark; g.beginPath(); g.arc(x, y, r + 4, 0, 7); g.stroke(); }
      if (k > 0.75 && n.name && n.rank !== 'small' && n.rank !== 'start' && on.get(n.id)) { g.font = '12px Inter, sans-serif'; g.textAlign = 'center'; g.fillStyle = '#d9c9b0'; g.fillText(n.name, x, y + r + 15); }
    }
  }
  function mouse(c) {
    const at = (e) => { const r = c.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; };
    const under = (px, py) => { let best = 0, far = 1e9; for (const n of st.by.values()) { if (n.hidden) continue; const d = Math.hypot(sx(n.x) - px, sy(n.y) - py); if (d < Math.max(9, (n.size / 2) * st.cam.k * 1.2) && d < far) { far = d; best = n.id; } } return best; };
    c.onpointerdown = (e) => { const [x, y] = at(e), id = under(x, y); c.setPointerCapture(e.pointerId); st.drag = { x, y, id, cam: { ...st.cam }, far: false, move: st.tool === 'move' && id && st.by.get(id).rank !== 'start' }; if (st.drag.move) st.drag.was = { x: st.by.get(id).x, y: st.by.get(id).y }; };
    c.onpointermove = (e) => {
      const [x, y] = at(e), d = st.drag; if (!d) { const id = under(x, y); if (id !== st.hover) { st.hover = id; c.title = id ? tip(st.by.get(id)) : ''; c.style.cursor = id ? 'pointer' : ''; } return; }
      if (Math.hypot(x - d.x, y - d.y) > 4) d.far = true; if (!d.far) return;
      if (d.move) { const n = st.by.get(d.id); n.x = Math.round(d.was.x + (x - d.x) / st.cam.k); n.y = Math.round(d.was.y + (y - d.y) / st.cam.k); } else { st.cam.x = d.cam.x - (x - d.x) / st.cam.k; st.cam.y = d.cam.y - (y - d.y) / st.cam.k; } paint();
    };
    c.onpointerup = (e) => { const [x, y] = at(e), d = st.drag; st.drag = null; if (!d) return; if (d.far) { if (d.move) { const n = st.by.get(d.id); edit(d.id, { x: n.x, y: n.y }); choose(d.id); } return; } click(d.id, x, y); };
    c.onpointercancel = () => { st.drag = null; merge(); paint(); };
    c.onwheel = (e) => { e.preventDefault(); zoom(Math.exp(-e.deltaY * 0.0014), ...at(e)); };
    c.onkeydown = (e) => { const step = 80 / st.cam.k, way = { ArrowLeft: [-step, 0], ArrowRight: [step, 0], ArrowUp: [0, -step], ArrowDown: [0, step] }[e.key]; if (way) { st.cam.x += way[0]; st.cam.y += way[1]; } else if (e.key === '+' || e.key === '=') zoom(1.25, st.w / 2, st.h / 2); else if (e.key === '-') zoom(0.8, st.w / 2, st.h / 2); else return; e.preventDefault(); paint(); };
    if (window.ResizeObserver) new ResizeObserver(() => { fit(); draw(); }).observe(c.parentElement);
  }
  function zoom(by, px, py) { const x = wx(px), y = wy(py); st.cam.k = Math.max(0.08, Math.min(3, st.cam.k * by)); st.cam.x = x - (px - st.w / 2) / st.cam.k; st.cam.y = y - (py - st.h / 2) / st.cam.k; paint(); }
  const said = (s) => Object.entries(s || {}).map(([k, v]) => `${power(k) ? 'Poder próprio' : stat(k)}${power(k) ? '' : ` ${pc(v)}`}`).join(', '), tip = (n) => `${n.name || RANK[n.rank]} (${n.id})\n${n.m ? n.m.map((e) => e.name).join(', ') : said(given(n, st.cls))}`;
  function click(id, x, y) {
    if (st.tool === 'link' && id) { if (!st.from || st.from === id) { st.from = st.from === id ? 0 : id; choose(id); return; } link(st.from, id); st.from = 0; choose(id); return; }
    if (st.tool === 'new') { if (id) { st.from = id; choose(id); $('tr-hint').textContent = 'Agora clique no lugar do nó novo.'; return; } if (!st.from) { B().toast('Clique primeiro no nó da árvore que recebe a ligação.', true); return; } fresh(st.from, Math.round(wx(x)), Math.round(wy(y))); return; }
    choose(id);
  }
  function choose(id, look) { st.sel = id; if (look && id) { const n = node(); st.cam.x = n.x; st.cam.y = n.y; st.cam.k = Math.max(st.cam.k, 0.7); } side(); paint(); }

  // ---------------------------------------------------------------- the changes
  const keep = () => { st.past.push(copy(st.ed)); if (st.past.length > 80) st.past.shift(); };
  function edit(id, e) { keep(); const a = st.ed.added.find((n) => n.id === id); if (a) Object.assign(a, e); else st.ed.nodes[id] = { ...st.ed.nodes[id], ...e }; after(); }
  function link(a, b) {
    keep(); const l = st.ed.links, k = key(a, b), tied = (st.near.get(a) || []).includes(b), out = (list) => list.filter((p) => key(...p) !== k);
    if (tied) { const mine = l.add.some((p) => key(...p) === k); l.add = out(l.add); if (!mine) l.del.push([a, b]); } else { const back = l.del.some((p) => key(...p) === k); l.del = out(l.del); if (!back) l.add.push([a, b]); }
    after();
  }
  function fresh(from, x, y) {
    keep(); const f = st.by.get(from), id = st.d.nodes.length + st.ed.added.length + 1, s = Object.keys(f.s || {}).find((k) => !power(k)) || 'vitality', icon = (st.d.nodes.find((n) => n.rank === 'small' && n.s[s]) || { icon: 'strength' }).icon;
    st.ed.added.push({ id, name: 'Attribute', icon, rank: 'small', size: 27, s: { [s]: st.d.medians[s] || 1 }, x, y, ...(f.classes ? { classes: [...f.classes] } : {}) }); st.ed.links.add.push([from, id]); after(); st.from = id; choose(id);
  }
  function after() { merge(); paint(); side(); soon(); }
  const soon = () => { st.stale = true; show(); clearTimeout(st.wait); st.wait = setTimeout(() => go(ask), 350); };
  const body = () => ({ nodes: st.ed.nodes, added: st.ed.added, links: st.ed.links });
  async function ask() {
    const mine = ++st.asked; if (!many()) { st.out = null; st.stale = false; show(); paint(); return; }
    const { ok, data } = await M().post('tree', 'play', body()); if (mine !== st.asked || !$('tr-count')) return; st.stale = false; st.out = ok ? data : { problems: [{ id: 0, text: data.error }], warnings: [], changed: true }; show(); paint();
  }

  // ---------------------------------------------------------------- the side
  const icon = (k, px) => { const i = st.d.icons[k]; if (!i || !st.img[i[4]]) return `<span class="tr-ico" style="width:${px}px;height:${px}px"></span>`; const f = px / Math.max(i[2], i[3]), im = st.img[i[4]]; return `<span class="tr-ico" style="width:${px}px;height:${px}px;background:url(/api/tree/sheet?name=${i[4]}) ${-i[0] * f}px ${-i[1] * f}px / ${im.width * f}px ${im.height * f}px"></span>`; };
  const statRows = (s, at) => Object.entries(s || {}).map(([k, v]) => (power(k) ? `<div class="tr-stat"><span class="tr-power">Poder próprio da keystone</span></div>` : `<div class="tr-stat"><select class="input" data-key="${at}:${k}" aria-label="Atributo">${opts(k)}</select><input class="input" type="number" min="0.1" step="any" data-val="${at}:${k}" value="${v}" aria-label="Valor de ${esc(stat(k))}"><button type="button" class="btn-chip" data-cut="${at}:${k}" aria-label="Tirar ${esc(stat(k))}">✕</button></div>`)).join('') + `<button type="button" class="btn-chip" data-more="${at}">Somar atributo</button>`;
  const opts = (now) => Object.entries(st.d.stats).sort((a, b) => a[1].name.localeCompare(b[1].name)).map(([k, s]) => `<option value="${k}"${k === now ? ' selected' : ''}>${esc(s.name)}</option>`).join('');
  function side() {
    const el = $('tr-side'), n = node(); if (!el) return;
    if (!n) { const c = {}; for (const q of st.by.values()) if (!q.hidden) c[q.rank] = (c[q.rank] || 0) + 1; el.innerHTML = `<h3>${st.by.size} nós</h3><ul class="tr-legend">${Object.keys(RANK).map((k) => `<li><i style="background:${RING[k]}"></i>${RANK[k]}<b>${c[k] || 0}</b></li>`).join('')}</ul><p class="muted">Um personagem pega até 250 pontos. Um nó gravado não sai mais da árvore, porque jogadores podem ter pontos nele.</p>`; return; }
    if (n.rank === 'start') { el.innerHTML = `<h3>Início</h3><p class="muted">${n.line ? 'O começo da parte de uma classe.' : 'O começo da árvore.'} Este nó não muda.</p>`; return; }
    const lanes = Object.entries(st.d.lanes[n.id] || {}), all = Object.keys(st.d.classes).sort(), who = n.classes || all, uses = st.d.uses[n.id] || 0, swap = n.rank in { small: 1, uncommon: 1, rare: 1, veryrare: 1, mythic: 1 };
    el.innerHTML = `<div class="tr-head">${icon(n.icon, 44)}<div><h3>${esc(n.name)}</h3><small class="muted">${RANK[n.rank]}, nó ${n.id}. ${n.fresh ? 'Novo.' : `Em ${uses} de ${st.d.builds} construções automáticas.`}</small></div></div>
      ${n.text ? `<p class="tr-text">${esc(n.text.join(' '))}</p>` : ''}
      <label class="obj-f"><span>Nome no jogo, em inglês</span><input class="input" id="tr-name" value="${esc(n.name)}" maxlength="40"></label>
      ${swap ? `<label class="obj-f"><span>Tipo</span><select class="input" id="tr-rank">${['small', 'uncommon', 'rare', 'veryrare', 'mythic'].map((k) => `<option value="${k}"${k === n.rank ? ' selected' : ''}>${RANK[k]}</option>`).join('')}</select></label>` : ''}
      ${n.rank === 'socket' ? '<p class="muted">O jogador põe uma joia aqui.</p>' : n.m ? n.m.map((e, i) => `<fieldset class="tr-fx"><legend>Efeito ${i + 1}</legend><input class="input" data-fx="${i}" value="${esc(e.name)}" maxlength="40" aria-label="Nome do efeito">${statRows(e.s, i)}</fieldset>`).join('') : `<h4>O que dá</h4>${statRows(n.s, 'n')}`}
      ${lanes.length ? `<details><summary>${lanes.length} classes recebem outra coisa aqui</summary><p class="muted">A faixa da classe vale no lugar do atributo do nó.</p><ul class="tr-lanes">${lanes.map(([k, s]) => `<li><b>${(VAR[k] || [k]).map(title).join(', ')}</b> ${esc(said(s))}</li>`).join('')}</ul></details>` : ''}
      <details${n.classes ? ' open' : ''}><summary>${n.classes ? `Só para ${who.length} ${who.length === 1 ? 'classe' : 'classes'}` : 'Todas as classes'}</summary><div class="chip-row">${all.map((c) => `<button type="button" class="btn-chip${who.includes(c) ? ' active' : ''}" data-cls="${c}" aria-pressed="${who.includes(c)}">${title(c)}</button>`).join('')}</div></details>
      <details><summary>Desenho</summary><div class="tr-icons">${[...new Set(st.d.nodes.filter((q) => (n.rank === 'small') === (q.rank === 'small') && q.rank !== 'start').map((q) => q.icon))].sort().map((k) => `<button type="button" data-icon="${esc(k)}" title="${esc(k)}" aria-label="${esc(k)}"${k === n.icon ? ' class="active"' : ''}>${icon(k, 30)}</button>`).join('')}</div></details>
      <h4>Ligações</h4><div class="chip-row">${(st.near.get(n.id) || []).sort((a, b) => a - b).map((o) => `<span class="tr-tie"><button type="button" class="btn-chip" data-go="${o}">${esc(st.by.get(o).name || 'Início')} (${o})</button><button type="button" class="btn-chip" data-untie="${o}" aria-label="Desligar de ${o}">✕</button></span>`).join('') || '<span class="muted">Nenhuma.</span>'}</div>
      ${n.fresh && n.id === st.d.nodes.length + st.ed.added.length ? '<button type="button" class="btn btn-secondary" data-drop>Tirar este nó novo</button>' : ''}${st.ed.nodes[n.id] ? '<button type="button" class="btn btn-secondary" data-back>Voltar este nó ao que era</button>' : ''}`;
    const on = (q, ev, fn) => el.querySelectorAll(q).forEach((b) => { b[ev] = () => fn(b); });
    const part = (v) => { const [at, k] = v.split(':'); return [at, k, at === 'n' ? { ...n.s } : { ...n.m[at].s }]; }, put = (at, s) => { if (at === 'n') edit(n.id, { s }); else { const m = copy(n.m); m[at].s = s; edit(n.id, { m }); } };
    $('tr-name').onchange = (e) => edit(n.id, { name: e.target.value.trim() }); if ($('tr-rank')) $('tr-rank').onchange = (e) => edit(n.id, { rank: e.target.value, size: e.target.value === 'small' ? 27 : e.target.value === 'rare' ? 41 : 38 });
    on('[data-fx]', 'onchange', (b) => { const m = copy(n.m); m[b.dataset.fx].name = b.value.trim(); edit(n.id, { m }); });
    on('[data-val]', 'onchange', (b) => { const [at, k, s] = part(b.dataset.val); s[k] = Number(b.value) || 0; put(at, s); });
    on('[data-key]', 'onchange', (b) => { const [at, k, s] = part(b.dataset.key); if (b.value in s) { b.value = k; B().toast('Este nó já dá esse atributo.', true); return; } put(at, Object.fromEntries(Object.entries(s).map(([q, v]) => (q === k ? [b.value, st.d.medians[b.value] || v] : [q, v])))); });
    on('[data-cut]', 'onclick', (b) => { const [at, k, s] = part(b.dataset.cut); delete s[k]; put(at, s); });
    on('[data-more]', 'onclick', (b) => { const at = b.dataset.more, s = at === 'n' ? { ...n.s } : { ...n.m[at].s }, c = st.d.classes[st.cls || who[0]], k = [...c.primary, ...c.secondary, ...Object.keys(st.d.stats)].find((q) => !(q in s) && st.d.stats[q]); s[k] = st.d.medians[k] || 1; put(at, s); });
    on('[data-cls]', 'onclick', (b) => { const c = b.dataset.cls, next = who.includes(c) ? who.filter((q) => q !== c) : [...who, c]; if (!next.length) { B().toast('Deixe pelo menos uma classe.', true); return; } edit(n.id, { classes: next.length === all.length ? null : next }); });
    on('[data-icon]', 'onclick', (b) => edit(n.id, { icon: b.dataset.icon })); on('[data-go]', 'onclick', (b) => choose(Number(b.dataset.go), true)); on('[data-untie]', 'onclick', (b) => link(n.id, Number(b.dataset.untie)));
    on('[data-drop]', 'onclick', () => { keep(); st.ed.added.pop(); st.ed.links.add = st.ed.links.add.filter((p) => !p.includes(n.id)); st.sel = 0; after(); }); on('[data-back]', 'onclick', () => { keep(); delete st.ed.nodes[n.id]; after(); });
  }
  function show() {
    if (!$('tr-count')) return; const n = many(), o = st.out, bad = o ? o.problems.length : 0;
    for (const k of ['save', 'try']) $('tr-body').querySelector(`[data-do=${k}]`).disabled = st.busy || st.stale || !n || bad > 0; $('tr-body').querySelector('[data-do=undo]').disabled = st.busy || !st.past.length;
    $('tr-count').textContent = !n ? 'Nada mudou' : st.stale ? 'Conferindo.' : bad ? `${bad} para resolver` : `${n} ${n === 1 ? 'mudança pronta' : 'mudanças prontas'}`;
    $('tr-notes').innerHTML = o && !st.stale ? `<div class="val-list">${o.problems.slice(0, 12).map((p) => `<button type="button" class="val-row err tr-note" data-go="${p.id}">✗ ${esc(p.text)}</button>`).join('')}${o.warnings.slice(0, 8).map((p) => `<button type="button" class="val-row warn tr-note" data-go="${p.id}">! ${esc(p.text)}</button>`).join('')}</div>` : '';
    $('tr-notes').querySelectorAll('[data-go]').forEach((b) => { b.onclick = () => { if (st.by.has(Number(b.dataset.go))) choose(Number(b.dataset.go), true); }; });
  }
  async function work(fn) { st.busy = true; show(); try { await fn(); } finally { st.busy = false; show(); } }
  const doing = {
    fit: () => { fit(true); paint(); }, undo: () => { st.ed = st.past.pop(); if (!node()) st.sel = 0; after(); if (!st.by.has(st.sel)) choose(0); },
    try: () => work(async () => { await M().follow(await M().must('tree', 'try', body()), $('tr-job'), 'Refazendo as construções e testando numa cópia'); }),
    save: () => M().save('tree', body(), async () => { const cam = { ...st.cam }, sel = st.sel; await open(); st.cam = cam; choose(st.by.has(sel) ? sel : 0); await work(async () => { await M().follow(await M().must('tree', 'remake', {}), $('tr-job'), 'Refazendo a árvore do servidor e as construções'); st.d.uses = (await M().load('tree')).uses; side(); }); }),
  };
  window.ForgeTree = { activate, choose: async (id) => { await activate(); choose(Number(id), true); } };
})();
