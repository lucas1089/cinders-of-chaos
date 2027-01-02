/* Cinders Forge: pair object assembler (O1075). An approved sprite or a PNG of ours becomes an item, an outfit, an effect or a projectile (O1078) of the next pair. */
(() => {
  'use strict';
  const B = () => window.ForgeBridge, $ = (id) => document.getElementById(id), esc = (s) => B().esc(String(s === undefined || s === null ? '' : s));
  const DIRS = ['Norte', 'Leste', 'Sul', 'Oeste'], PICK = { pickup: 1, stack: 1 };
  const fresh = () => ({ key: '', name: '', name_pt: '', cat: 'item', kind: 'decor', w: 1, h: 1, frames: [1], ms: [120], patterns: [1, 1], layers: 1, light: null, minimap: null, speed: null, weight: null, offset: [0, 0], from: '', layout: 'one', facing: 'e', headings: 1, fw: 32, fh: 32, first: 1, last: null, anchor: null, point: '', element: 'any' });
  const FX = { effect: 1, missile: 1 }, D8 = ['n', 'ne', 'e', 'se', 's', 'sw', 'w', 'nw'], D4 = ['n', 'e', 's', 'w'], WORD = { n: 'norte', ne: 'nordeste', e: 'leste', se: 'sudeste', s: 'sul', sw: 'sudoeste', w: 'oeste', nw: 'noroeste' }, STEP = { n: [0, -1], ne: [1, -1], e: [1, 0], se: [1, 1], s: [0, 1], sw: [-1, 1], w: [-1, 0], nw: [-1, -1] }, NINE = { nw: [0, 0], n: [1, 0], ne: [2, 0], w: [0, 1], e: [2, 1], sw: [0, 2], s: [1, 2], se: [2, 2] };
  const LAYOUTS = [['one', 'Uma linha de quadros'], ['four', 'Quatro linhas: norte, leste, sul, oeste'], ['eight', 'Oito linhas, do norte ao noroeste'], ['eight_e', 'Oito linhas, do leste ao nordeste']], POINTS = [['middle', 'Meio do quadrado'], ['feet', 'Pés do alvo'], ['body', 'Corpo do alvo']];
  const st = { view: null, f: fresh(), src: 'png', slug: '', png: '', file: '', dims: null, ours: false, harden: false, replace: '', keyed: false, studio: [], got: null, zoom: 2, timers: [], asked: 0, wait: 0, job: null };
  const box = () => $('spr-view-objects');

  async function open(slug) {
    if (!st.view) box().innerHTML = '<p class="muted">Abrindo o montador.</p>';
    const { data } = await B().api('/api/sprites/list?status=approved'); st.studio = data.items || [];
    if (slug) { reset(); st.src = 'studio'; pick(slug); }
    await load(); draw(); if (st.slug || st.png) check();
  }
  async function load() { st.view = (await B().api('/api/objects')).data; }
  const me = window.ForgeBridge.page({ tab: 'sprites', name: 'Montador de objetos', draft: () => [st.f, st.png, st.slug], loaded: () => st.view, now: true, reload: async () => { reset(); await load(); draw(); if (box().classList.contains('hidden')) stop(); } });
  function reset() { Object.assign(st, { f: fresh(), slug: '', png: '', file: '', dims: null, pixels: null, ours: false, harden: false, replace: '', keyed: false, timed: false, got: null }); me.base(); stop(); }
  function stop() { st.timers.forEach(clearInterval); st.timers = []; }
  const keyOf = (s) => s.toLowerCase().normalize('NFD').replace(/[^a-z0-9]+/g, '_').replace(/^[_0-9]+|_+$/g, '').slice(0, 40);
  function pick(slug) { st.slug = slug; st.f.ms = [300, 100]; const it = st.studio.find((q) => q.slug === slug); st.f.cat = 'outfit'; if (it && !st.f.name) { st.f.name = it.name.replace(/["<>&]/g, '').toLowerCase(); st.f.key = keyOf(it.name); } }

  // ---------------------------------------------------------------- the page
  function draw() {
    const v = st.view, f = st.f, item = f.cat === 'item', fx = !!FX[f.cat], lot = v.lots[v.lots.length - 1], openLot = !lot.live, auto = st.src === 'studio';
    const num = (k, val, label, min, max, tip = '') => `<label class="obj-f" title="${esc(tip)}"><span>${label}</span><input class="input" type="number" data-of="${k}" value="${val === null || val === undefined ? '' : esc(val)}" min="${min}" max="${max}"></label>`;
    const txt = (k, label, hint) => `<label class="obj-f obj-wide"><span>${label}</span><input class="input" data-of="${k}" value="${esc(f[k])}" placeholder="${esc(hint)}" maxlength="80"></label>`;
    const seg = (name, list, on) => `<div class="chip-row">${list.map(([k, t]) => `<button type="button" class="btn-chip${on === k ? ' active' : ''}" data-oseg="${name}:${k}"${st.replace && name === 'cat' ? ' disabled' : ''}>${t}</button>`).join('')}</div>`;
    box().innerHTML = `<div class="obj-grid">
      <section class="card-block obj-list">
        <div class="card-title-row"><span class="card-title">Próximo par: ${v.next.pair}</span><button type="button" class="btn btn-secondary btn-sm" data-ob="new">Novo objeto</button></div>
        <p class="muted">Próximo item livre #${v.next.item}, próxima roupa livre #${v.next.outfit}, próximo efeito #${v.next.effect}, próximo projétil #${v.next.missile}.</p>
        ${v.problems.map((p) => `<p class="lf-bad-t">${esc(p)}</p>`).join('')}
        ${v.lots.slice().reverse().map((q) => `<h4>Par ${q.pair}${q.live ? ' <span class="badge">publicado</span>' : ''}</h4>${q.objects.map((o) => `<div class="obj-row${st.replace === o.key ? ' active' : ''}"><img src="/api/objects/picture?key=${esc(o.key)}&amp;v=${esc(o.sha256.slice(0, 8))}" alt="" style="width:${o.w * 32}px;height:${o.h * 32}px"><span><b>${esc(o.name_pt)}</b><br><span class="mono muted">${o.cat === 'item' ? `item #${o.id}, servidor #${o.server_id}` : `${{ outfit: "roupa", effect: "efeito", missile: "projétil" }[o.cat]} #${o.id}${o.headings > 1 ? ` a ${o.id + o.headings - 1}` : ""}`}</span></span>${q.live ? '' : `<span class="chip-row"><button type="button" class="btn-chip" data-oedit="${esc(o.key)}">Editar</button><button type="button" class="btn-chip" data-odel="${esc(o.key)}">Tirar</button></span>`}</div>`).join('') || '<p class="muted">Nenhum objeto ainda.</p>'}`).join('')}
        <div class="obj-build"><button type="button" class="btn btn-primary" data-ob="build"${openLot && lot.objects.length && v.pair.available && !st.job ? '' : ' disabled'}>${v.pair.fits ? `Montar o par ${lot.pair}` : 'Montar um par de teste'}</button>
        <p class="muted">${!v.pair.available ? 'Aponte a pasta do par em Ajustes para montar.' : v.pair.fits ? 'Cria um par novo ao lado. O seu par não muda.' : `Seu par termina no item ${v.pair.counts[0]}, na roupa ${v.pair.counts[1]}, no efeito ${v.pair.counts[2]} e no projétil ${v.pair.counts[3]}. O teste deixa vazios os ids que faltam até o lote. Serve para olhar, não para publicar.`}</p>
        <div id="obj-job"></div>${v.trial ? `<p>Montagem pronta: <span class="mono obj-path">${esc(v.trial.path)}</span> (${v.trial.mb} MB). <button type="button" class="btn-chip" data-ob="drop">Apagar montagem</button></p>` : ''}</div>
      </section>
      <section class="card-block obj-form">
        <div class="card-title">${st.replace ? `Editando ${esc(st.replace)}` : 'Objeto novo'}</div>
        <div class="obj-f obj-wide"><span>Imagem</span>${seg('src', [['png', 'Arquivo PNG'], ['studio', 'Sprite aprovada']], st.src)}</div>
        ${auto ? `<label class="obj-f obj-wide"><span>Sprite do catálogo</span><select class="select" data-oslug><option value="">Escolha uma sprite aprovada</option>${st.studio.map((s) => `<option value="${esc(s.slug)}"${s.slug === st.slug ? ' selected' : ''}>${esc(s.name)}</option>`).join('')}</select></label>${st.studio.length ? '<p class="muted">O tamanho, os quadros e o ponto dos pés saem da sprite.</p>' : '<p class="muted">Nenhuma sprite aprovada ainda. Aprove uma em Catálogo / Revisão.</p>'}`
          : `<div class="obj-f obj-wide"><span>Folha de quadros</span><span><input type="file" accept="image/png" id="obj-file" class="hidden"><button type="button" class="btn btn-secondary btn-sm" data-ob="file">Escolher PNG</button> <span class="muted">${st.file ? esc(st.file) : ''}${st.dims ? ` ${st.dims[0]} x ${st.dims[1]} px` : ''}</span></span></div>
          <p class="muted">${fx ? (f.layout === 'ready' ? 'Folha já pronta. Para mudar o centro ou as direções, escolha o PNG de novo.' : 'Um quadro por coluna, todos do mesmo tamanho.') : item ? 'Item: um quadro por coluna. Cada padrão é uma linha.' : 'Roupa: quatro colunas, norte, leste, sul e oeste. Uma linha por quadro, primeiro o parado.'}</p>
          ${txt('from', 'De onde veio a arte', 'desenhada por nós no PixelLab')}
          <label class="lf-bool"><input type="checkbox" data-obool="ours"${st.ours ? ' checked' : ''}> Confirmo que esta arte é nossa</label>`}
        <label class="lf-bool"><input type="checkbox" data-obool="harden"${st.harden ? ' checked' : ''}> Endurecer a borda (sem meia transparência)</label>
        ${auto ? '' : `<div class="obj-f obj-wide"><span>Vira</span>${seg('cat', [['item', 'Item'], ['outfit', 'Roupa ou monstro'], ['effect', 'Efeito'], ['missile', 'Projétil']], f.cat)}</div>`}
        ${txt('name_pt', 'Nome em português', 'ídolo de brasa')}${txt('name', 'Nome em inglês', 'ember idol')}${txt('key', 'Chave', 'ember_idol')}
        ${item ? `<label class="obj-f obj-wide"><span>Tipo</span><select class="select" data-okind>${v.kinds.map((k) => `<option value="${k.key}"${k.key === f.kind ? ' selected' : ''}>${esc(k.text)}</option>`).join('')}</select></label>` : ''}
        ${fx ? fxForm(f, num) : ''}
        <div class="obj-nums"${fx ? ' hidden' : ''}>${auto || fx ? '' : num('w', f.w, 'Largura (tiles)', 1, 8) + num('h', f.h, 'Altura (tiles)', 1, 8)}
          ${item ? num('frames.0', f.frames[0], 'Quadros', 1, 64) + num('ms.0', f.ms[0], 'Tempo do quadro (ms)', 20, 5000) + num('patterns.0', f.patterns[0], 'Padrões na largura', 1, 8, 'Variações que se repetem no mapa pela posição') + num('patterns.1', f.patterns[1], 'Padrões na altura', 1, 8)
          : (auto ? '' : num('frames.0', f.frames[0], 'Quadros parado', 1, 64) + num('frames.1', f.frames[1], 'Quadros andando', 0, 64)) + num('ms.0', f.ms[0], 'Tempo parado (ms)', 20, 5000) + num('ms.1', f.ms[1], 'Tempo andando (ms)', 20, 5000)}
          ${auto ? '' : num('offset.0', f.offset[0], 'Mover para a esquerda (px)', -255, 255) + num('offset.1', f.offset[1], 'Mover para cima (px)', -255, 255)}
          ${item && f.kind === 'ground' ? num('speed', f.speed, 'Velocidade do chão', 1, 1000, 'Quanto maior, mais devagar se anda. O comum é 150.') : ''}${item && PICK[f.kind] ? num('weight', f.weight, 'Peso (100 = 1 oz)', 1, 1000000) : ''}
          ${item ? num('light.0', f.light && f.light[0], 'Luz (0 a 15)', 0, 15) + num('light.1', f.light && f.light[1], 'Cor da luz (0 a 215)', 0, 215) + num('minimap', f.minimap, 'Cor no minimapa', 0, 215) : ''}</div>
        ${!item && !fx && !auto ? `<label class="lf-bool"><input type="checkbox" data-obool="mask"${f.layers === 2 ? ' checked' : ''}> A folha traz a máscara de cores em mais quatro colunas</label>` : ''}
      </section>
      <section class="card-block obj-see"><div class="card-title-row"><span class="card-title">Prévia</span><span class="chip-row">${[1, 2, 3, 4].map((z) => `<button type="button" class="btn-chip${z === st.zoom ? ' active' : ''}" data-ozoom="${z}">${z}x</button>`).join('')}</span></div><div id="obj-play" class="pair-play"></div><div id="obj-notes"></div>
        <div class="lf-bar"><button type="button" class="btn btn-primary" data-ob="save" disabled>${st.replace ? 'Gravar mudanças' : `Guardar no par ${v.next.pair}`}</button></div></section></div>`;
    wire(); paint(); anchorView();
  }
  const pickOne = (k, label, list, on) => `<label class="obj-f obj-wide"><span>${label}</span><select class="select" data-opick="${k}">${list.map(([q, t]) => `<option value="${q}"${String(q) === String(on) ? ' selected' : ''}>${esc(t)}</option>`).join('')}</select></label>`;
  /** the numbers of an effect or a projectile: how the sheet is cut, where the art points, its centre */
  function fxForm(f, num) {
    const el = pickOne('element', 'Elemento', st.view.elements.map((q) => [q.key, q.text]), f.element); if (f.layout === 'ready') return el + `<div class="obj-nums">${num('ms.0', f.ms[0], 'Tempo do quadro (ms)', 20, 5000)}</div>`;
    const turn = f.layout === 'one' && (f.cat === 'missile' || f.headings > 1), four = f.layout === 'four';
    return `${pickOne('layout', 'A folha tem', f.cat === 'missile' ? LAYOUTS.filter((q) => q[0] !== 'four') : LAYOUTS, f.layout)}
      ${f.cat === 'effect' ? pickOne('headings', 'O efeito aponta para', [[1, 'Nenhum lado, é sempre igual'], [4, 'Quatro direções'], ...(four ? [] : [[8, 'Oito direções']])], f.headings) : ''}
      ${turn ? pickOne('facing', 'Na sua arte, a ponta olha para o', D8.map((d) => [d, WORD[d]]), f.facing) + '<p class="muted">A Forge gira a arte para as outras direções, sem criar cor nova.</p>' : ''}
      ${el}<div class="obj-nums">${num('fw', f.fw, 'Largura do quadro (px)', 4, 512)}${num('fh', f.fh, 'Altura do quadro (px)', 4, 512)}${num('ms.0', f.ms[0], 'Tempo do quadro (ms)', 20, 5000)}${num('first', f.first, 'Do quadro', 1, 256)}${num('last', f.last, 'Até o quadro', 1, 256)}</div>
      ${pickOne('point', 'O centro da arte cai em', POINTS, f.point || (f.cat === 'missile' ? 'body' : 'middle'))}
      ${st.dims ? '<div class="obj-f obj-wide"><span>Centro da arte: clique no ponto que acerta o alvo</span><canvas id="obj-anchor" class="obj-anchor"></canvas></div>' : ''}`;
  }
  function anchorView() {
    const c = $('obj-anchor'), f = st.f; if (!c || !st.img || !(f.fw > 3 && f.fh > 3)) return; const z = Math.max(1, Math.min(6, Math.floor(260 / Math.max(f.fw, f.fh))));
    c.width = f.fw * z; c.height = f.fh * z; const g = c.getContext('2d'); g.imageSmoothingEnabled = false; const n = Math.floor(st.dims[0] / f.fw), lo = Math.max(1, f.first || 1), hi = Math.min(n, f.last || n); g.globalAlpha = 0.35; for (let i = lo; i <= hi; i++) g.drawImage(st.img, (i - 1) * f.fw, 0, f.fw, f.fh, 0, 0, c.width, c.height);
    g.globalAlpha = 1; g.drawImage(st.img, (Math.floor((lo + hi) / 2) - 1) * f.fw, 0, f.fw, f.fh, 0, 0, c.width, c.height); const [x, y] = f.anchor || [f.fw / 2, f.fh / 2]; g.strokeStyle = '#d8a24a'; g.beginPath(); g.moveTo(x * z, 0); g.lineTo(x * z, c.height); g.moveTo(0, y * z); g.lineTo(c.width, y * z); g.stroke();
    c.onclick = (e) => { const b = c.getBoundingClientRect(); f.anchor = [Math.round((e.clientX - b.left) * f.fw / b.width), Math.round((e.clientY - b.top) * f.fh / b.height)]; anchorView(); soon(); };
  }
  /** the effect on a target, the projectile flying round, as the game places them: the bottom right tile of the art at the target + (dx, dy) */
  function fxPlay(play, g) {
    const o = g.object, z = Math.min(3, st.zoom), side = Math.max(7, o.cat === 'missile' ? 9 : Math.max(o.w, o.h) + 2) | 1, S = side * 32, mid = (side - 1) / 2, W = o.w * 32, H = o.h * 32, n = o.frames[0], ms = Math.max(20, o.ms[0] || 100);
    const dirs = o.cat === 'missile' ? D8 : o.headings === 8 ? D8 : o.headings === 4 ? D4 : [''], im = new Image(); im.src = g.sheet;
    play.innerHTML = `<figure><canvas width="${S}" height="${S}" style="width:${S * z / 2}px;height:${S * z / 2}px" class="obj-fx"></canvas><figcaption class="muted" id="obj-fxd"></figcaption></figure>`; const c = play.querySelector('canvas'), q = c.getContext('2d'), from = performance.now(); q.imageSmoothingEnabled = false;
    const one = (t, x, y, d, frame) => { const [sx, sy] = o.cat === 'missile' ? [(NINE[d][0] * n + frame) * W, NINE[d][1] * H] : [frame * W, Math.max(0, dirs.indexOf(d)) * H]; q.drawImage(im, sx, sy, W, H, (x + o.dx + 1) * 32 - W, (y + o.dy + 1) * 32 - H, W, H); };
    const body = (x, y) => { q.fillStyle = 'rgba(0,0,0,.35)'; q.beginPath(); q.ellipse(x * 32 + 16, y * 32 + 22, 11, 5, 0, 0, 7); q.fill(); q.fillStyle = '#6b5a52'; q.fillRect(x * 32 + 8, y * 32 - 2, 13, 22); q.fillStyle = '#b08d74'; q.fillRect(x * 32 + 10, y * 32 - 10, 9, 9); };
    st.timers.push(setInterval(() => {
      if (!c.isConnected || !im.complete) return; const t = performance.now() - from; for (let y = 0; y < side; y++) for (let x = 0; x < side; x++) { q.fillStyle = (x + y) % 2 ? '#2b2724' : '#322d29'; q.fillRect(x * 32, y * 32, 32, 32); }
      const cycle = o.cat === 'missile' ? 900 : Math.max(700, n * ms + 350), k = Math.floor(t / cycle) % dirs.length, d = dirs[k], p = (t % cycle), word = $('obj-fxd'); if (word) word.textContent = d ? WORD[d] : `${(n * ms / 1000).toFixed(1)} s`;
      body(mid, mid); if (o.cat === 'missile') { const [vx, vy] = STEP[d], far = mid - 1, u = Math.min(1, p / 650); body(mid + vx * far, mid + vy * far); if (u < 1) one(t, mid + vx * far * u, mid + vy * far * u, d, Math.floor(t / ms) % n); } else if (p < n * ms) one(t, mid, mid, d, Math.floor(p / ms));
    }, 30));
  }
  /** the preview and what the check says; the form keeps its focus */
  function paint() {
    stop(); const g = st.got, play = $('obj-play'), notes = $('obj-notes'), save = box().querySelector('[data-ob=save]'); if (!play) return;
    save.disabled = !g || g.problems.length > 0;
    notes.innerHTML = !g ? `<p class="muted">${st.src === 'studio' ? 'Escolha uma sprite aprovada para ver a prévia.' : 'Escolha um PNG para ver a prévia.'}</p>` : `${g.problems.length ? `<ul class="obj-bad">${g.problems.map((p) => `<li>${esc(p)}</li>`).join('')}</ul>` : '<p class="lf-ok-t">Pronto para guardar.</p>'}${g.notes.length ? `<ul class="obj-info muted">${g.notes.map((p) => `<li>${esc(p)}</li>`).join('')}</ul>` : ''}`;
    if (!g) { play.innerHTML = ''; return; }
    const o = g.object, item = o.cat === 'item', W = o.w * 32, H = o.h * 32, z = st.zoom, fr = o.frames || [1], cells = [];
    if (!(W && H && W <= g.size[0] && H <= g.size[1])) { play.innerHTML = `<img src="${g.sheet}" alt="Folha enviada" class="obj-sheet">`; return; }
    if (FX[o.cat]) { fxPlay(play, g); return; }
    if (item) for (let y = 0; y < Math.min(16, Math.floor(g.size[1] / H)); y++) cells.push({ n: fr[0], ms: o.ms[0], at: (i) => [i, y], text: g.size[1] / H > 1 ? `padrão ${y + 1}` : '' });
    else { let from = 0; fr.forEach((n, k) => { const base = from; for (let x = 0; x < 4; x++) cells.push({ n, ms: (o.ms || [])[k], at: (i) => [x, base + i], text: `${k ? 'andando' : 'parado'}, ${DIRS[x].toLowerCase()}` }); from += n; }); }
    play.innerHTML = cells.map((c, i) => `<figure><div class="pair-anim obj-tiles" data-oc="${i}" style="width:${W * z}px;height:${H * z}px;background-image:url('${g.sheet}');background-size:${g.size[0] * z}px ${g.size[1] * z}px"></div><figcaption class="muted">${esc(c.text)}</figcaption></figure>`).join('');
    play.querySelectorAll('[data-oc]').forEach((el) => {
      const c = cells[Number(el.dataset.oc)], show = (i) => { const [x, y] = c.at(i); el.style.backgroundPosition = `${-x * W * z}px ${-y * H * z}px`; }; show(0);
      if (c.n > 1) { const from = performance.now(); st.timers.push(setInterval(() => { if (el.isConnected) show(Math.floor((performance.now() - from) / Math.max(20, c.ms || 100)) % c.n); }, 20)); }
    });
  }

  // ---------------------------------------------------------------- what the form does
  function spec() {
    const f = { ...st.f, frames: st.f.frames.slice(), ms: st.f.ms.slice() };
    if (FX[f.cat]) { f.point = f.point || (f.cat === 'missile' ? 'body' : 'middle'); f.headings = Number(f.headings); f.ms = f.ms.slice(0, 1); } else if (f.cat === 'item') { f.frames = f.frames.slice(0, 1); f.ms = f.ms.slice(0, 1); } else if (st.src === 'png' && !f.frames[1]) { f.frames = f.frames.slice(0, 1); f.ms = f.ms.slice(0, 1); }
    if (f.kind !== 'ground') f.speed = null; if (!PICK[f.kind]) f.weight = null; if (!(f.light && f.light[0])) f.light = null; else f.light = [f.light[0], f.light[1] || 0];
    return { fields: f, slug: st.src === 'studio' ? st.slug : '', png: st.src === 'png' ? st.png : '', ours: st.ours, harden: st.harden, replace: st.replace };
  }
  async function check() {
    if (st.src === 'studio' ? !st.slug : !st.png) { st.got = null; paint(); return; }
    const mine = ++st.asked, { ok, data } = await B().api('/api/objects/check', { method: 'POST', body: spec(), allowError: true }); if (mine !== st.asked) return;
    if (!ok) { st.got = null; paint(); $('obj-notes').innerHTML = `<p class="lf-bad-t">${esc(data.error)}</p>`; return; }
    st.got = data; paint();
  }
  const soon = () => { clearTimeout(st.wait); st.wait = setTimeout(check, 250); };
  /** no figure runs across a cut every `step` px, so the cuts part whole frames */
  function clean(step) {
    const { data, width, height } = st.pixels; for (let x = step; x < width; x += step) for (let y = 0; y < height; y++) if (data[(y * width + x) * 4 + 3] && data[(y * width + x - 1) * 4 + 3]) return false;
    return true;
  }
  /** the first guess of size and frames from the picture */
  function guess() {
    const [w, h] = st.dims, f = st.f;
    if (FX[f.cat]) { // square frames when they fit, else the widest cut that parts whole figures
      const rows = { one: 1, four: 4, eight: 8, eight_e: 8 }[f.layout] || 1, high = Math.floor(h / rows); if (f.layout === 'ready') f.layout = 'one'; f.fh = high; f.fw = w % high === 0 ? high : Array.from({ length: Math.floor(w / 4) }, (_v, i) => (i + 1) * 4).find((n) => w % n === 0 && n >= high / 2 && clean(n)) || w; f.ms = [st.timed ? f.ms[0] : 80]; f.anchor = null; f.first = 1; f.last = null; return;
    }
    if (f.cat === 'item') { const side = Math.max(1, Math.min(7, Math.floor(h / 32))); f.h = side; f.w = [1, 2, 3, 4, 5, 6, 7].find((n) => w % (n * 32) === 0 && clean(n * 32)) || Math.max(1, Math.min(7, Math.floor(w / 32))); f.frames = [Math.max(1, Math.floor(w / (f.w * 32)))]; f.ms = [f.ms[0] || 120]; f.patterns = [1, 1]; }
    else { f.w = f.h = Math.max(1, Math.min(7, Math.round(w / (4 * f.layers) / 32))); const rows = Math.max(1, Math.floor(h / (f.h * 32))); f.frames = rows > 8 ? [rows - 8, 8] : rows > 1 ? [1, rows - 1] : [1]; f.ms = [300, 100]; }
  }
  async function take(file) {
    const url = await new Promise((yes, no) => { const r = new FileReader(); r.onload = () => yes(r.result); r.onerror = no; r.readAsDataURL(file); });
    const im = new Image(); await new Promise((yes, no) => { im.onload = yes; im.onerror = () => no(new Error('Esse arquivo não é um PNG.')); im.src = url; });
    Object.assign(st, { png: url.split(',')[1], file: file.name, dims: [im.naturalWidth, im.naturalHeight] }); if (Math.max(...st.dims) > 8192) throw new Error('O PNG passa de 8192 px.');
    const c = Object.assign(document.createElement('canvas'), { width: st.dims[0], height: st.dims[1] }).getContext('2d'); c.drawImage(im, 0, 0); st.pixels = c.getImageData(0, 0, ...st.dims); st.img = im; if (st.f.layout === 'ready') st.f.layout = 'one'; guess(); draw(); check();
  }
  async function edit(key) {
    const o = st.view.lots.flatMap((q) => q.objects).find((q) => q.key === key); if (o.recipe) { await window.ForgeAtelier.change(o); return; } reset();
    const blob = await (await fetch(`/api/objects/picture?key=${encodeURIComponent(key)}`)).blob(), raw = new Uint8Array(await blob.arrayBuffer()); let s = ''; raw.forEach((c) => { s += String.fromCharCode(c); });
    const f = { ...fresh(), ...JSON.parse(JSON.stringify(o)) }; Object.assign(st, { f, src: 'png', png: btoa(s), file: `${key}.png`, replace: key, keyed: true, ours: true }); if (FX[f.cat]) st.f.layout = 'ready'; me.base(); draw(); check();
  }
  async function build() {
    const { data } = await B().api('/api/objects/build', { method: 'POST', body: {} }); st.job = data.id; draw(); B().pollJobs();
    for (;;) {
      await new Promise((r) => setTimeout(r, 1000)); const { data: j } = await B().api(`/api/jobs/${st.job}`), out = $('obj-job'), live = j.status === 'running';
      if (out) out.innerHTML = live ? `<p>Montando e conferindo cada pixel, ${Math.round(j.elapsed)} s. Pode levar alguns minutos.</p>` : '';
      if (!live) { st.job = null; await load(); draw(); check(); if ($('obj-job')) $('obj-job').innerHTML = j.status === 'passed' ? '<p class="lf-ok-t">Par montado e conferido pixel por pixel.</p>' : `<p class="lf-bad-t">A montagem ${j.status === 'canceled' ? 'foi cancelada' : 'não terminou'}.</p><pre class="ops-log mono">${esc((j.output || '').slice(-1500))}</pre>`; return; }
    }
  }
  const actions = {
    new: () => { reset(); draw(); }, file: () => $('obj-file').click(), build,
    drop: async () => { await B().api('/api/objects/drop-trial', { method: 'POST', body: {} }); await load(); draw(); check(); },
    save: async () => { const { data } = await B().api('/api/objects/save', { method: 'POST', body: spec() }); B().toast(`Guardado: ${data.key}, id ${data.id} no par ${data.pair}. Desfazer volta atrás.`); reset(); await load(); draw(); B().refreshAll(); },
  };
  function wire() {
    const el = box(), go = (fn) => Promise.resolve().then(fn).catch((e) => B().toast(e.message, true));
    el.querySelectorAll('[data-ob]').forEach((b) => { b.onclick = () => go(actions[b.dataset.ob]); });
    el.querySelectorAll('[data-oseg]').forEach((b) => { b.onclick = () => { const [k, v] = b.dataset.oseg.split(':'); if (k === 'src') { st.src = v; st.got = null; if (v === 'png' && st.dims === null) st.slug = ''; if (v === 'studio') st.f.cat = 'outfit'; } else { st.f.cat = v; if (st.dims && st.pixels) guess(); } draw(); check(); }; });
    el.querySelectorAll('[data-of]').forEach((i) => { i.oninput = () => {
      if (/^(fw|fh|first|last)$/.test(i.dataset.of)) setTimeout(anchorView);
      const [k, n] = i.dataset.of.split('.'), v = i.type === 'number' ? (i.value === '' ? null : Number(i.value)) : i.value;
      if (n !== undefined) { const a = (st.f[k] || []).slice(); a[n] = v; st.f[k] = a; } else st.f[k] = v;
      if (k === 'ms') st.timed = true; if (k === 'key') st.keyed = true; if (k === 'name' && !st.keyed) { st.f.key = keyOf(v); el.querySelector('[data-of=key]').value = st.f.key; } soon();
    }; });
    el.querySelectorAll('[data-obool]').forEach((i) => { i.onchange = () => { if (i.dataset.obool === 'mask') { st.f.layers = i.checked ? 2 : 1; if (st.dims && st.pixels) guess(); draw(); } else st[i.dataset.obool] = i.checked; check(); }; });
    el.querySelectorAll('[data-ozoom]').forEach((b) => { b.onclick = () => { st.zoom = Number(b.dataset.ozoom); el.querySelectorAll('[data-ozoom]').forEach((q) => q.classList.toggle('active', q === b)); paint(); }; });
    el.querySelectorAll('[data-oedit]').forEach((b) => { b.onclick = () => go(() => edit(b.dataset.oedit)); });
    el.querySelectorAll('[data-odel]').forEach((b) => { b.onclick = () => go(async () => { const { data } = await B().api('/api/objects/remove', { method: 'POST', body: { key: b.dataset.odel } }); B().toast(data.moved.length ? `Tirado. Mudaram de id: ${data.moved.join(', ')}.` : 'Tirado. Desfazer volta atrás.'); if (st.replace === b.dataset.odel) reset(); await load(); draw(); check(); B().refreshAll(); }); });
    el.querySelectorAll('[data-opick]').forEach((i) => { i.onchange = () => { const k = i.dataset.opick; st.f[k] = k === 'headings' ? Number(i.value) : i.value; if (k === 'layout') { if (i.value === 'four' && st.f.headings === 8) st.f.headings = 4; if (st.dims) guess(); } draw(); check(); }; });
    const slug = el.querySelector('[data-oslug]'); if (slug) slug.onchange = () => { st.f.name = ''; pick(slug.value); draw(); check(); };
    const kind = el.querySelector('[data-okind]'); if (kind) kind.onchange = () => { st.f.kind = kind.value; if (kind.value === 'ground' && !st.f.speed) st.f.speed = 150; if (PICK[kind.value] && !st.f.weight) st.f.weight = 100; draw(); check(); };
    const file = $('obj-file'); if (file) file.onchange = () => { if (file.files[0]) go(() => take(file.files[0])); };
  }
  /** a PNG dropped on the page: a new object from it, or the new picture of the one that is open */
  const drop = (file) => take(file).catch((e) => B().toast(e.message, true));
  window.ForgeObjects = { open, stop,
    async give(file, k) { if (!st.view) await load(); reset(); st.src = 'png'; st.f.cat = k.cat; await take(file); Object.assign(st.f, { w: k.size, h: k.size, frames: k.frames.slice(), ms: k.ms.slice(0, Math.max(1, k.frames.length)) }); draw(); check(); }, take: (file) => { if (st.src !== 'png') { reset(); st.src = 'png'; } drop(file); } };
})();
