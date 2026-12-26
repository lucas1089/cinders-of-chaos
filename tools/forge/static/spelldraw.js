/* Cinders Forge: the visual spell editor (O1079). Draws the area on squares, picks the effects, plays the cast and shows the damage by level. */
(() => {
  'use strict';
  const B = () => window.ForgeBridge, S = window.ForgeSpellShapes, $ = (id) => document.getElementById(id), esc = (s) => B().esc(String(s === undefined || s === null ? '' : s));
  const N = 15, MID = 7, T = 32, DIRS = [[0, 'Norte'], [1, 'Leste'], [2, 'Sul'], [3, 'Oeste']];
  const SHAPE = { drawn: 'Desenho livre', single: 'Um alvo', dot: 'Dano com o tempo', circle: 'Círculo no alvo', around: 'Em volta de você', wave: 'Onda em leque', line: 'Linha', chain: 'Corrente que salta', zone: 'Zona que pulsa', delayed: 'Explosão com aviso', cross: 'Cruz ou X', rain: 'Chuva', dash: 'Investida', bend: 'Raio que curva', phased: 'Fases em anéis' };
  const FIELD = { ticks: ['Golpes', 1, 20, 5], tickMs: ['Tempo entre golpes (ms)', 100, 5000, 1000], radius: ['Raio', 0, 5, 2], depth: ['Profundidade', 1, 8, 3], halfWidth: ['Meia largura', 0, 5, 1], length: ['Comprimento', 1, 10, 4], jumps: ['Saltos', 1, 8, 3], jumpRadius: ['Alcance do salto', 1, 6, 3], falloff: ['Força a cada salto', 0.3, 1, 0.75], pulses: ['Pulsos', 2, 12, 3], pulseMs: ['Tempo entre pulsos (ms)', 300, 3000, 1000], delayMs: ['Espera (ms)', 500, 3000, 1000], arm: ['Braço', 1, 6, 2], drops: ['Gotas', 2, 20, 10], dropMs: ['Tempo entre gotas (ms)', 100, 1000, 200], width: ['Largura extra', 0, 1, 0] };
  const FLAG = { diagonal: 'Em X, nas diagonais', leap: 'Salta por cima do que bloqueia', turn: 'Vira para onde o jogador olha (desenhe olhando para o norte)' };
  const ART = [['nsfx', 'ns', 'Efeito em cada quadrado', 'effects'], ['nsshot', 'nsm', 'Projétil', 'missiles'], ['nswarn', 'ns', 'Efeito do aviso', 'effects'], ['fofx', 'fo', 'Efeito feito na Forge', 'effects'], ['foshot', 'fom', 'Projétil feito na Forge', 'missiles']];
  const OLD = [['fx', 'fx', 'Efeito', 'effects'], ['vfx', 'vfx', 'Segundo efeito', 'effects'], ['shot', 'shot', 'Projétil', 'missiles'], ['warnFx', 'fx', 'Aviso', 'effects']];
  const st = { d: null, s: null, a: null, t5: null, cls: '', dir: 1, frame: 0, out: null, asked: 0, wait: 0, timer: 0, from: 0, pics: new Map(), things: new Map(), paint: null, find: {}, job: null, mirror: false };
  const box = () => $('sd-body'), go = (fn) => Promise.resolve().then(fn).catch((e) => B().toast(e.message, true));
  const copy = (v) => JSON.parse(JSON.stringify(v)), fmt = (n) => B().fmtNum(n);

  const me = window.ForgeBridge.page({ tab: 'spells', name: 'Desenhar magia', modal: 'modal-spelldraw', draft: () => [st.s, st.a, st.t5], loaded: () => st.d, reload: () => open(st.d.id) });
  async function open(id) {
    me.base(); clearTimeout(st.wait); st.asked += 1; B().openModal('modal-spelldraw'); box().innerHTML = '<p class="muted">Abrindo a magia.</p>';
    const { ok, data } = await B().api(`/api/spelldraw?id=${id}`, { allowError: true });
    if (!ok) { box().innerHTML = `<p>${esc(data.error)}</p>`; return; }
    start(data);
  }
  function start(d) { Object.assign(st, { d, s: copy(d.spec), a: { ...d.attrs }, t5: null, frame: 0, out: null, cls: d.classes.includes(st.cls) ? st.cls : d.classes[0], from: performance.now() }); $('sd-title').textContent = `Desenhar: ${d.namePt || d.name}`; draw(); me.base(); ask(); clearInterval(st.timer); st.timer = setInterval(tick, 40); }
  const isSelf = (s) => s.shape === 'around' || (st.d.at.includes(s.shape) && s.at === 'self');
  const dist = () => (st.d.fixed.melee || st.s.shape === 'around' || (!isSelf(st.s) && (st.s.range || 5) < 3) ? 1 : 3);
  const target = () => [S.STEP[st.dir][0] * dist(), S.STEP[st.dir][1] * dist()];
  let seed = 3; const rng = (n) => { seed = (seed * 7 + 3) % 1009; return seed % n + 1; };
  const steps = () => { seed = 0; try { return S.timeline(st.s, [0, 0], isSelf(st.s) ? null : target(), st.dir, rng); } catch (e) { return []; } };

  // ---------------------------------------------------------------- the form
  const num = (k, v, label, lo, hi, step = 1, off = '') => `<label class="obj-f"><span>${label}</span><input class="input" type="number" data-sd="${k}" value="${v === undefined || v === null ? '' : esc(v)}" min="${lo}" max="${hi}" step="${step}"${off ? ` disabled title="${esc(off)}"` : ''}></label>`;
  function draw() {
    const { d, s, a } = st, f = d.fields[s.shape], locked = 'Preso ao lugar desta magia na classe';
    box().innerHTML = `<div class="sd-grid">
      <section class="sd-col">
        <label class="obj-f obj-wide"><span>Forma da área</span><select class="select" data-shape>${d.shapes.slice().sort((x, y) => (x === 'drawn' ? -1 : y === 'drawn' ? 1 : 0)).map((k) => `<option value="${k}"${k === s.shape ? ' selected' : ''}>${SHAPE[k]}</option>`).join('')}</select></label>
        ${d.free ? '' : '<p class="muted">O script desta magia faz a própria área. Aqui mudam os números e os efeitos; a prévia mostra o que o script envia.</p>'}
        ${d.at.includes(s.shape) ? `<div class="chip-row">${[['target', 'No alvo'], ['self', 'Em você']].map(([k, t]) => `<button type="button" class="btn-chip${(s.at === 'self') === (k === 'self') ? ' active' : ''}" data-at="${k}">${t}</button>`).join('')}</div>` : ''}
        <div class="obj-nums">${f.filter((k) => FIELD[k]).map((k) => num(`s.${k}`, s[k], FIELD[k][0], FIELD[k][1], FIELD[k][2], k === 'falloff' ? 0.05 : 1)).join('')}${s.shape !== 'around' && !isSelf(s) ? num('s.range', s.range, 'Alcance', 1, 7) : ''}</div>
        ${f.filter((k) => FLAG[k]).map((k) => `<label class="lf-bool"><input type="checkbox" data-flag="${k}"${s[k] ? ' checked' : ''}> ${FLAG[k]}</label>`).join('')}
        ${s.shape === 'phased' ? phases() : ''}${s.shape === 'drawn' ? frames() : d.shapes.includes('drawn') && s.shape !== 'chain' ? '<button type="button" class="btn btn-secondary btn-sm" data-do="free">Passar para desenho livre</button>' : ''}
        <h4>Dano e custo</h4>
        <div class="obj-nums">${num('s.scale', s.scale, 'Força geral', 0.0001, 100, 0.01)}${num('t5', st.t5 === null ? '' : st.t5, 'Alvos de um grupo de 5', 1, 5, d.kit ? 1 : 0.1)}${num('a.cooldown', a.cooldown, 'Recarga (ms)', 2000, 60000, 1000, d.locks.cooldown && locked)}${num('a.mana', a.mana, 'Mana', 1, 20000)}${num('a.level', a.level, 'Nível', 1, 2500, 1, d.locks.level && locked)}</div>
        <details${st.more ? ' open' : ''} data-more><summary>De onde vem o dano</summary><p class="muted">Cada golpe soma nível / 5, a perícia vezes a arma, o nível mágico e o fixo. Vezes a força geral.</p><div class="obj-nums">${[['pMin', 'Arma, mínimo'], ['pMax', 'Arma, máximo'], ['mMin', 'Nível mágico, mínimo'], ['mMax', 'Nível mágico, máximo'], ['bMin', 'Fixo, mínimo'], ['bMax', 'Fixo, máximo']].map(([k, t]) => num(`s.${k}`, s[k] || 0, t, 0, 100000, k[0] === 'p' ? 0.001 : 0.1)).join('')}</div></details>
      </section>
      <section class="sd-col sd-mid">
        <div class="chip-row">${DIRS.map(([k, t]) => `<button type="button" class="btn-chip${k === st.dir ? ' active' : ''}" data-dir="${k}">${t}</button>`).join('')}<button type="button" class="btn-chip" data-do="again">Tocar de novo</button></div>
        <canvas id="sd-stage" width="${N * T}" height="${N * T}" class="sd-stage${s.shape === 'drawn' ? ' sd-paint' : ''}"></canvas>
        <p class="muted" id="sd-say"></p>
      </section>
      <section class="sd-col">
        <h4>Efeitos</h4>${ART.filter(([, k]) => k[0] !== 'f' || Object.keys(d.names[k]).length).map(art).join('')}
        <details${st.old ? ' open' : ''} data-oldart><summary>Reserva para clientes com o par antigo</summary>${OLD.map(art).join('')}</details>
        <h4>Dano por nível</h4><label class="obj-f obj-wide"><span>Classe</span><select class="select" data-cls>${d.classes.map((c) => `<option${c === st.cls ? ' selected' : ''}>${esc(c)}</option>`).join('')}</select></label>
        <div id="sd-table"></div>
      </section></div>
      <div id="sd-notes"></div><div id="sd-job"></div>
      <div class="lf-bar"><span class="lf-count" id="sd-count"></span><button type="button" class="btn btn-ghost" data-do="reset">Voltar ao que está gravado</button><button type="button" class="btn btn-secondary" data-do="remake" title="Refaz os dados do cliente e as rotações a partir das magias. Leva cerca de um minuto.">Refazer gerados</button><button type="button" class="btn btn-secondary" data-do="try">Testar numa cópia</button><button type="button" class="btn btn-primary" data-do="save">Ver diferença e gravar</button></div>`;
    wire(); show();
  }
  const art = ([k, kind, label]) => { const list = st.d.names[kind], v = st.s[k] || '', id = `sd-l-${kind}`; return `<label class="obj-f obj-wide"><span>${label}</span><span class="sd-art"><input class="input" data-art="${k}" list="${id}" value="${esc(v)}" placeholder="nenhum"><span class="sd-pic" data-pic="${k}"></span></span></label><datalist id="${id}">${Object.keys(list).map((n) => `<option value="${esc(n)}"></option>`).join('')}</datalist>`; };
  const phases = () => `<div class="sd-list">${st.s.phases.map((p, i) => `<div class="sd-row"><b>${i + 1}</b>${num(`p.${i}.atMs`, p.atMs, 'Tempo (ms)', 0, 6000, 50)}<label class="obj-f"><span>Tipo</span><select class="select" data-ring="${i}"><option value="radius">Disco</option><option value="ring"${p.ring !== undefined ? ' selected' : ''}>Anel</option></select></label>${num(`p.${i}.${p.ring !== undefined ? 'ring' : 'radius'}`, p.ring !== undefined ? p.ring : p.radius, 'Tamanho', 0, 5)}${num(`p.${i}.mult`, p.mult === undefined ? 1 : p.mult, 'Força', 0.1, 3, 0.1)}<button type="button" class="btn-chip" data-pdel="${i}" title="Tirar a fase">×</button></div>`).join('')}<button type="button" class="btn btn-secondary btn-sm" data-do="padd"${st.s.phases.length > 5 ? ' disabled' : ''}>Mais uma fase</button></div>`;
  function frames() {
    const f = st.s.frames[st.frame];
    return `<div class="sd-list"><div class="chip-row">${st.s.frames.map((q, i) => `<button type="button" class="btn-chip${i === st.frame ? ' active' : ''}" data-fr="${i}">${q.warn ? 'Aviso ' : ''}${q.atMs} ms</button>`).join('')}<button type="button" class="btn-chip" data-do="fadd"${st.s.frames.length > 11 ? ' disabled' : ''}>+ quadro</button></div>
      <p class="muted">Clique e arraste nos quadrados para pintar ou apagar. O ponto dourado é o centro.</p>
      <div class="obj-nums">${num(`f.atMs`, f.atMs, 'Quando (ms)', 0, 6000, 50)}${f.warn ? '' : num('f.mult', f.mult === undefined ? 1 : f.mult, 'Força do quadro', 0.1, 3, 0.1)}</div>
      <label class="lf-bool"><input type="checkbox" data-warn${f.warn ? ' checked' : ''}> Só avisa, não dá dano</label><label class="lf-bool"><input type="checkbox" data-mirror${st.mirror ? ' checked' : ''}> Espelhar dos dois lados</label>
      <div class="chip-row"><button type="button" class="btn-chip" data-do="grow">Engordar</button><button type="button" class="btn-chip" data-do="rot">Girar</button><button type="button" class="btn-chip" data-do="clear">Limpar</button><button type="button" class="btn-chip" data-do="fdel"${st.s.frames.length < 2 ? ' disabled' : ''}>Tirar quadro</button></div></div>`;
  }

  // ---------------------------------------------------------------- the stage
  function pic(kind, id) { // every frame of one thing of the pair, side by side
    const k = `${kind}:${id}`; if (st.things.has(k)) return st.things.get(k); st.things.set(k, null);
    (async () => { const { ok, data } = await B().api(`/api/pair/thing?kind=${kind}&id=${id}`, { allowError: true }); if (!ok) return; const g = data.groups[0]; st.things.set(k, { ...g, kind, id, im: new Map() }); minis(); })().catch(() => {});
    return null;
  }
  function strip(t, x, y) { const k = `${x},${y}`; if (!t.im.has(k)) { const im = new Image(); im.src = `/api/pair/strip?kind=${t.kind}&id=${t.id}&x=${x}&y=${y}`; t.im.set(k, im); } const im = t.im.get(k); return im.complete && im.naturalWidth ? im : null; }
  const dur = (t) => t.ms.map((q) => Math.max(20, q || 100));
  function frameOf(t, ms, loop) { const d = dur(t), all = d.reduce((x, y) => x + y, 0); if (!loop && ms >= all) return -1; let q = ms % all; for (let i = 0; i < d.length; i++) { q -= d[i]; if (q < 0) return i; } return 0; }
  function sprite(g, t, frame, px, py, X, Y) { const im = strip(t, px, py); if (!im) return false; const w = t.w * T, h = t.h * T, cols = Math.max(1, Math.round(im.naturalWidth / w)); g.drawImage(im, frame % cols * w, Math.floor(frame / cols) * h, w, h, (X + 1) * T - w, (Y + 1) * T - h, w, h); return true; }
  const NINE = (dx, dy) => { const d = S.STEP[S.dirTo([0, 0], [dx, dy])]; return [d[0] + 1, d[1] + 1]; };
  function tick() {
    const cv = $('sd-stage'); if (!cv || cv.offsetParent === null) { if (!cv || $('modal-backdrop').classList.contains('hidden')) { clearInterval(st.timer); st.timer = 0; } return; }
    const g = cv.getContext('2d'), now = performance.now(), list = steps(), sent = (st.out && st.out.play && st.out.play.steps) || null, last = Math.max(0, ...list.map((q) => q.atMs), ...(sent || []).map((q) => q[q.length - 1])), cycle = last + 1700, t = (now - st.from) % cycle, at = (v) => v + MID;
    g.imageSmoothingEnabled = false;
    for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) { g.fillStyle = (x + y) % 2 ? '#2b2724' : '#322d29'; g.fillRect(x * T, y * T, T, T); }
    const editing = st.s.shape === 'drawn', still = editing && (st.paint || st.hold > now);
    const cells = still ? [{ atMs: 0, tiles: editTiles(), mult: 1, warn: st.s.frames[st.frame].warn }] : list;
    for (const q of cells) { const age = still ? 100 : t - q.atMs; if (age < 0 || age > 650) continue; g.globalAlpha = still ? 0.55 : 0.6 * (1 - age / 650); g.fillStyle = q.warn ? '#e8c54a' : '#d0522f'; for (const [x, y] of q.tiles) g.fillRect(at(x) * T + 1, at(y) * T + 1, T - 2, T - 2); }
    g.globalAlpha = 0.35; g.strokeStyle = '#d0522f'; g.lineWidth = 1; for (const [x, y] of new Map(list.flatMap((q) => q.tiles).map((c) => [c.join(), c])).values()) g.strokeRect(at(x) * T + 1.5, at(y) * T + 1.5, T - 3, T - 3); g.globalAlpha = 1;
    if (st.s.shape === 'chain') { g.globalAlpha = 0.25; g.fillStyle = '#d0522f'; for (const [x, y] of S.disc(...target(), st.s.jumpRadius || 3)) g.fillRect(at(x) * T + 1, at(y) * T + 1, T - 2, T - 2); g.globalAlpha = 1; }
    const c = editing ? (isSelf(st.s) ? [0, 0] : target()) : null; if (c) { g.fillStyle = '#d8a24a'; g.beginPath(); g.arc(at(c[0]) * T + 16, at(c[1]) * T + 16, 4, 0, 7); g.fill(); }
    body(g, at(0), at(0), '#8a94a8'); const tg = target(); if (!isSelf(st.s) || dist() > 1) body(g, at(tg[0]), at(tg[1]), '#b08d74');
    if (!still && sent) for (const q of sent) {
      if (q[0] === 'e') { const age = t - q[4], th = age >= 0 && pic('effects', q[1]); if (th) { const f = frameOf(th, age, false); if (f >= 0) sprite(g, th, f, mod(q[2], th.px), mod(q[3], th.py), at(q[2]), at(q[3])); } }
      else if (q[0] === 'm') { const age = t - q[6], far = Math.hypot(q[4] - q[2], q[5] - q[3]), fly = Math.max(80, 150 * Math.sqrt(far)), th = age >= 0 && age < fly && pic('missiles', q[1]); if (th) { const u = age / fly, [px, py] = NINE(q[4] - q[2], q[5] - q[3]); sprite(g, th, frameOf(th, now, true), Math.min(px, th.px - 1), Math.min(py, th.py - 1), at(q[2] + (q[4] - q[2]) * u), at(q[3] + (q[5] - q[3]) * u)); } }
      else { const age = t - q[2], th = age >= 0 && pic('effects', q[1]); if (th) { const f = frameOf(th, age, false); if (f >= 0) for (const s of list) for (const [x, y] of s.tiles) sprite(g, th, f, 0, 0, at(x), at(y)); } }
    }
  }
  const mod = (a, n) => ((a % n) + n) % n;
  function body(g, x, y, col) { g.fillStyle = 'rgba(0,0,0,.35)'; g.beginPath(); g.ellipse(x * T + 16, y * T + 22, 11, 5, 0, 0, 7); g.fill(); g.fillStyle = '#4e463f'; g.fillRect(x * T + 9, y * T, 13, 20); g.fillStyle = col; g.fillRect(x * T + 11, y * T - 8, 9, 9); }
  function minis() { // the small moving pictures beside the names
    for (const [k, kind, , thing] of [...ART, ...OLD]) { const el = st.d && box() && box().querySelector(`[data-pic=${k}]`); if (!el) continue; const row = st.d.names[kind][st.s[k]]; if (!row) { el.innerHTML = ''; continue; } const t = pic(thing, row[0]); if (!t) { el.textContent = `#${row[0]}`; continue; } const x = thing === 'missiles' ? Math.min(2, t.px - 1) : 0, y = thing === 'missiles' ? Math.min(1, t.py - 1) : 0; el.innerHTML = `<img alt="" title="#${row[0]}" src="/api/pair/strip?kind=${thing}&id=${row[0]}&x=${x}&y=${y}&first=1">`; }
  }

  // ---------------------------------------------------------------- painting
  /** the page's tile from the centre, back to how the frame is drawn (facing north) */
  function back(x, y) { const c = isSelf(st.s) ? [0, 0] : target(), dx = x - c[0], dy = y - c[1]; if (!st.s.turn) return [dx, dy]; const s = S.STEP[st.dir]; return s[1] < 0 ? [dx, dy] : s[1] > 0 ? [-dx, -dy] : s[0] > 0 ? [dy, -dx] : [-dy, dx]; }
  const cellsNow = () => S.drawn(st.s.frames[st.frame].rows) || [];
  const editTiles = () => S.timeline({ ...st.s, frames: [{ ...st.s.frames[st.frame], atMs: 0 }] }, [0, 0], isSelf(st.s) ? null : target(), st.dir).flatMap((q) => q.tiles);
  function put(cells) { st.s.frames[st.frame].rows = S.rowsOf(cells.filter(([x, y]) => Math.max(Math.abs(x), Math.abs(y)) <= 7)); st.hold = performance.now() + 900; }
  function brush(e, first) {
    const cv = $('sd-stage'), r = cv.getBoundingClientRect(), x = Math.floor((e.clientX - r.left) / r.width * N) - MID, y = Math.floor((e.clientY - r.top) / r.height * N) - MID, [dx, dy] = back(x, y); if (Math.max(Math.abs(dx), Math.abs(dy)) > 7) return;
    const m = new Map(cellsNow().map((c) => [c.join(), c])); if (first) st.paint = m.has(`${dx},${dy}`) ? 'off' : 'on';
    for (const c of st.mirror ? [[dx, dy], [-dx, dy]] : [[dx, dy]]) if (st.paint === 'on') m.set(c.join(), c); else m.delete(c.join());
    put([...m.values()]);
  }

  // ---------------------------------------------------------------- the server's answer
  const payload = () => ({ id: st.d.id, spec: st.s, attrs: st.a, t5: st.t5, cls: st.cls, dir: st.dir });
  const soon = () => { clearTimeout(st.wait); st.wait = setTimeout(ask, 300); };
  async function ask() { const mine = ++st.asked, { ok, data } = await B().api('/api/spelldraw/look', { method: 'POST', body: payload(), allowError: true }); if (mine !== st.asked) return; st.out = ok ? data : { problems: [data.error], notes: [], changed: [] }; show(); }
  function show() {
    const o = st.out, notes = $('sd-notes'); if (!notes) return; const bad = !o || o.problems.length > 0, say = $('sd-say'), save = box().querySelector('[data-do=save]'), test = box().querySelector('[data-do=try]');
    save.disabled = test.disabled = bad || !o.changed.length || !!st.job; box().querySelector('[data-do=remake]').disabled = !!st.job;
    $('sd-count').textContent = !o ? 'Conferindo.' : o.problems.length ? '' : o.changed.length ? `${o.changed.length} ${o.changed.length === 1 ? 'arquivo muda' : 'arquivos mudam'}` : 'Nada mudou';
    notes.innerHTML = !o ? '' : `${o.problems.length ? `<ul class="obj-bad">${o.problems.map((p) => `<li>${esc(p)}</li>`).join('')}</ul>` : ''}${o.notes.length ? `<ul class="obj-info muted">${o.notes.map((p) => `<li>${esc(p)}</li>`).join('')}</ul>` : ''}`;
    say.textContent = !o || !o.play ? '' : o.play.why || `Os efeitos são os que o servidor envia no par ${o.play.pair}. Vermelho é dano, amarelo é aviso.`;
    const t5 = box().querySelector('[data-sd=t5]'); if (t5 && o && o.t5 && document.activeElement !== t5) { t5.value = st.t5 === null ? '' : st.t5; t5.placeholder = String(o.t5); }
    const e = o && o.estimate; $('sd-table').innerHTML = !e ? '' : `<table class="sd-table"><thead><tr><th>Nível</th><th>Um golpe</th><th title="Um lançamento num alvo parado">1 alvo</th><th title="Um lançamento num grupo de cinco">5 alvos</th><th title="Contra a magia mais forte da classe num grupo de cinco, sem as supremas">Da melhor</th></tr></thead><tbody>${e.rows.map((r) => { const up = (a, b) => (a === b ? '' : ` <small class="${a > b ? 'lf-ok-t' : 'lf-bad-t'}">${a > b ? '+' : ''}${b ? Math.round((a / b - 1) * 100) : 0}%</small>`); return `<tr><td>${r.level}</td><td>${fmt(r.min)} a ${fmt(r.max)}</td><td>${fmt(r.cast)}${up(r.cast, r.was)}</td><td>${fmt(r.cast5)}${up(r.cast5, r.was5)}</td><td${r.rate !== null && r.rate < 0.6 ? ' class="lf-bad-t" title="Abaixo de 60% da melhor"' : ''}>${r.rate === null ? '' : Math.round(r.rate * 100) + '%'}</td></tr>`; }).join('')}</tbody></table><p class="muted">Conta feita para um personagem comum da classe. É estimativa, não medição.</p>`;
    minis();
  }
  async function follow(job, words) {
    st.job = job.id; show(); B().pollJobs();
    for (;;) {
      await new Promise((r) => setTimeout(r, 1000)); const { data: j } = await B().api(`/api/jobs/${st.job}`), out = $('sd-job'); if (!out) { st.job = null; return; }
      if (j.status === 'running' || j.status === 'queued') { out.innerHTML = `<p>${words}, ${Math.round(j.elapsed)} s. Prontos: ${(j.steps || []).length}.</p>`; continue; }
      st.job = null; const rows = (j.result && j.result.checks) || [], red = rows.filter((r) => r.status === 'failed'), old = rows.filter((r) => r.before);
      out.innerHTML = `<p class="${red.length ? 'lf-bad-t' : 'lf-ok-t'}">${red.length ? `${red.length} de ${rows.length} não passaram.` : `Tudo passou: ${rows.length}.`}${old.length ? ` ${old.length} já falhavam antes da mudança.` : ''}${j.result && j.result.moved ? ` Arquivos refeitos: ${j.result.moved.length}.${j.result.moved.some((f) => /digest/.test(f)) ? ' A rotação recomendada de alguma classe mudou: confira em Auto setup.' : ''}` : ''}</p>${red.map((r) => `<details><summary>${esc(r.label)}</summary><pre class="ops-log mono">${esc(r.output)}</pre></details>`).join('')}`; show(); return;
    }
  }
  function free() { // what the current shape hits, as frames drawn facing north
    const self = isSelf(st.s) || ['wave', 'line', 'dash', 'bend'].includes(st.s.shape), turn = ['wave', 'line', 'dash', 'bend'].includes(st.s.shape), c = self ? [0, 0] : [0, -dist()], byTime = new Map(); seed = 0;
    for (const q of S.timeline(st.s, [0, 0], [0, -dist()], 0, rng)) { const k = byTime.get(q.atMs) || { atMs: q.atMs, cells: [], mult: q.mult, warn: q.warn }; k.cells.push(...q.tiles.map(([x, y]) => [x - c[0], y - c[1]])); byTime.set(q.atMs, k); }
    const list = [...byTime.values()].sort((a, b) => a.atMs - b.atMs).slice(0, 12).map((q) => ({ atMs: q.atMs, rows: S.rowsOf(q.cells), ...(q.warn ? { warn: true } : q.mult !== 1 ? { mult: q.mult } : {}) }));
    shape('drawn'); st.s.frames = list; st.s.at = self ? 'self' : 'target'; if (turn) st.s.turn = true; else delete st.s.turn; st.frame = 0;
  }
  function shape(k) {
    const old = st.s, { fields, at } = st.d; for (const f of new Set(Object.values(fields).flat())) if (!fields[k].includes(f)) delete old[f];
    old.shape = k; if (!at.includes(k)) delete old.at;
    for (const f of fields[k]) if (old[f] === undefined) { if (f === 'phases') old.phases = [{ atMs: 0, radius: 1 }, { atMs: 500, radius: 2 }]; else if (f === 'frames') old.frames = [{ atMs: 0, rows: ['###', '#O#', '###'] }]; else if (FIELD[f] && f !== 'width') old[f] = FIELD[f][3]; }
    if (k === 'delayed' && !old.warnFx) old.warnFx = Object.keys(st.d.names.fx).find((n) => /rune|warn/.test(n)) || Object.keys(st.d.names.fx)[0]; if (k === 'around') delete old.range; st.frame = 0;
  }
  const doing = {
    again: () => { st.from = performance.now(); }, reset: () => start(st.d), free: () => { free(); draw(); ask(); },
    padd: () => { const p = st.s.phases, q = p[p.length - 1]; p.push({ ...q, atMs: Math.min(6000, q.atMs + 500) }); draw(); ask(); },
    fadd: () => { const l = st.s.frames, q = l[l.length - 1]; l.push({ rows: st.s.frames[st.frame].rows.slice(), atMs: Math.min(6000, q.atMs + 400) }); st.frame = l.length - 1; draw(); ask(); },
    fdel: () => { st.s.frames.splice(st.frame, 1); st.frame = Math.max(0, st.frame - 1); draw(); ask(); }, clear: () => { put([]); ask(); },
    grow: () => { const m = new Map(); for (const [x, y] of cellsNow()) for (const [a, b] of [[0, 0], [1, 0], [-1, 0], [0, 1], [0, -1]]) m.set(`${x + a},${y + b}`, [x + a, y + b]); put([...m.values()]); ask(); },
    rot: () => { put(cellsNow().map(([x, y]) => [-y, x])); ask(); },
    try: async () => follow((await B().api('/api/spelldraw/try', { method: 'POST', body: payload() })).data, 'Testando numa cópia: refaz os gerados e roda as checagens das magias. Leva alguns minutos'),
    remake: async () => { await follow((await B().api('/api/spelldraw/remake', { method: 'POST', body: {} })).data, 'Refazendo os arquivos das magias'); B().refreshAll(); },
    save: async () => { const body = payload(), { data } = await B().api('/api/spelldraw/diff', { method: 'POST', body }); B().openDiffModal(data, async () => {
      const res = await B().api('/api/spelldraw/save', { method: 'POST', body: { ...body, sha: data.sha }, allowError: true }); if (!res.ok) { B().toast(res.data.error, true); return; }
      B().closeModals(); B().toast('Magia gravada com backup. Desfazer volta atrás. Falta refazer os gerados.'); await B().refreshAll(); if (window.ForgeSpells && window.ForgeSpells.reload) await window.ForgeSpells.reload(st.d.id); open(st.d.id); }); },
  };
  function wire() {
    const el = box(), each = (q, fn) => el.querySelectorAll(q).forEach(fn), again = () => { draw(); ask(); };
    each('[data-do]', (b) => { b.onclick = () => go(doing[b.dataset.do]); });
    each('[data-sd]', (i) => { i.oninput = () => { const v = i.value === '' ? null : Number(i.value), [w, k, n] = i.dataset.sd.split('.'); if (w === 't5') st.t5 = v; else if (w === 's') { if (v === null) delete st.s[k]; else st.s[k] = v; } else if (w === 'a') st.a[k] = v; else if (w === 'p') st.s.phases[k][n] = v; else st.s.frames[st.frame][k] = v; soon(); }; if (/^[fp]\./.test(i.dataset.sd)) i.onchange = () => setTimeout(() => { if (!el.contains(document.activeElement) || document.activeElement === document.body) draw(); }, 0); });
    el.querySelector('[data-shape]').onchange = (e) => { const k = e.target.value; if (k === 'drawn' && st.s.shape !== 'chain') free(); else shape(k); again(); };
    each('[data-at]', (b) => { b.onclick = () => { if (b.dataset.at === 'self') { st.s.at = 'self'; } else if (st.d.spec.at) st.s.at = 'target'; else delete st.s.at; if (st.s.at !== 'self' && !st.s.range) st.s.range = 5; again(); }; });
    each('[data-flag]', (i) => { i.onchange = () => { st.s[i.dataset.flag] = i.checked; soon(); }; });
    each('[data-dir]', (b) => { b.onclick = () => { st.dir = Number(b.dataset.dir); each('[data-dir]', (q) => q.classList.toggle('active', q === b)); st.from = performance.now(); ask(); }; });
    each('[data-ring]', (i) => { i.onchange = () => { const p = st.s.phases[i.dataset.ring], v = p.ring !== undefined ? p.ring : p.radius; delete p.ring; delete p.radius; p[i.value] = v; again(); }; });
    each('[data-pdel]', (b) => { b.onclick = () => { st.s.phases.splice(Number(b.dataset.pdel), 1); again(); }; });
    each('[data-fr]', (b) => { b.onclick = () => { st.frame = Number(b.dataset.fr); st.hold = performance.now() + 1200; draw(); }; });
    const w = el.querySelector('[data-warn]'); if (w) w.onchange = () => { const f = st.s.frames[st.frame]; if (w.checked) { f.warn = true; delete f.mult; if (!st.s.warnFx) st.s.warnFx = Object.keys(st.d.names.fx).find((n) => /rune|warn/.test(n)) || Object.keys(st.d.names.fx)[0]; } else delete f.warn; again(); };
    const m = el.querySelector('[data-mirror]'); if (m) m.onchange = () => { st.mirror = m.checked; };
    each('[data-art]', (i) => { i.onchange = () => { const v = i.value.trim(); if (v) st.s[i.dataset.art] = v; else delete st.s[i.dataset.art]; minis(); ask(); }; });
    el.querySelector('[data-cls]').onchange = (e) => { st.cls = e.target.value; ask(); }; el.querySelector('[data-more]').ontoggle = (e) => { st.more = e.target.open; }; el.querySelector('[data-oldart]').ontoggle = (e) => { st.old = e.target.open; };
    const cv = $('sd-stage'); cv.onpointerdown = (e) => { if (st.s.shape !== 'drawn') return; e.preventDefault(); cv.setPointerCapture(e.pointerId); brush(e, true); }; cv.onpointermove = (e) => { if (st.paint) brush(e); }; cv.onpointerup = cv.onpointercancel = () => { if (st.paint) { st.paint = null; st.hold = performance.now() + 900; soon(); } };
  }
  window.ForgeSpellDraw = { open, state: st, pic, sprite, frameOf };
})();
