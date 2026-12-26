/* Cinders Forge: cutscenes on a timeline (O1151). The stage plays the scene with the client's own maths (cutscene_play.js), over the map open
   in the editor when there is one. Nothing is written before the save. */
(() => {
  'use strict';
  const B = () => window.ForgeBridge, M = () => window.ForgeMaker, P = window.ForgeScenePlay, $ = (id) => document.getElementById(id), esc = (s) => B().esc(String(s === undefined || s === null ? '' : s)), go = (fn) => M().go(fn);
  const W = 15, H = 11, MX = 7, MY = 5, T = 32, Z = 2, SNAP = 50, SIDE = ['Norte', 'Leste', 'Sul', 'Oeste'], DIR = ['n', 'e', 's', 'w'], copy = (v) => JSON.parse(JSON.stringify(v));
  const KIND = { bars: 'Faixas pretas', fade: 'Escurecer', shake: 'Tremer', camera: 'Câmera vai até', follow: 'Câmera volta', text: 'Legenda', actor: 'Figura aparece', move: 'Anda até', face: 'Vira', say: 'Fala', clear: 'Some', effect: 'Efeito' };
  const LANE = { bars: 'screen', fade: 'screen', shake: 'screen', camera: 'camera', follow: 'camera', text: 'text', effect: 'effect' }, HAS = { ms: ['fade', 'text', 'camera', 'move', 'shake'], place: ['camera', 'actor', 'move', 'effect'], who: ['move', 'face', 'say'] };
  const ON = [['', 'Só pelo comando /cutscene'], ['login', 'Na primeira entrada do personagem'], ['level', 'Ao chegar num nível'], ['zone', 'Ao descobrir uma zona'], ['act', 'Ao terminar um ato'], ['boss', 'Ao vencer o chefe de um ato']];
  const end = (t) => [{ t, k: 'follow' }, { t: t + 600, k: 'bars', on: false }], seer = { type: 130, head: 95, body: 94, legs: 114, feet: 114 };
  const MODEL = {
    empty: ['Vazia', () => [{ t: 0, k: 'bars', on: true }, ...end(4000)]],
    place: ['Chegada a um lugar', () => [{ t: 0, k: 'bars', on: true }, { t: 0, k: 'fade', to: 1, ms: 1 }, { t: 200, k: 'fade', to: 0, ms: 900 }, { t: 700, k: 'text', ms: 3200, text: 'You have reached the old gate.', pt: 'Você chegou ao velho portão.' }, { t: 1400, k: 'camera', dx: 0, dy: -4, ms: 1800 }, ...end(5000)]],
    talk: ['Alguém fala com você', () => [{ t: 0, k: 'bars', on: true }, { t: 500, k: 'actor', id: 'stranger', look: { ...seer }, dx: 4, dy: 0, dir: 3 }, { t: 900, k: 'move', id: 'stranger', dx: 2, dy: 0, ms: 1200 }, { t: 2300, k: 'say', id: 'stranger', text: 'I was waiting for you.', pt: 'Eu esperava por você.' }, { t: 5600, k: 'clear', id: 'stranger' }, ...end(5800)]],
    boss: ['O chefe aparece', () => [{ t: 0, k: 'bars', on: true }, { t: 300, k: 'shake', ms: 900, px: 4 }, { t: 500, k: 'text', ms: 2600, text: 'The ground shakes.', pt: 'O chão treme.' }, { t: 900, k: 'camera', dx: 0, dy: -3, ms: 900 }, { t: 2000, k: 'actor', id: 'boss', look: { type: 35 }, dx: 0, dy: -4, dir: 2 }, { t: 2600, k: 'say', id: 'boss', text: 'Kneel.', pt: 'Ajoelhe-se.' }, { t: 5400, k: 'clear' }, ...end(5600)]],
  };
  const st = { d: null, s: null, id: '', fresh: false, base: '', past: [], pick: -1, t: 0, run: true, last: 0, loop: 0, out: null, asked: 0, wait: 0, busy: false, floor: null, lang: 'pt' };
  const now = () => JSON.stringify(st.s), dirty = () => st.s && (st.fresh || now() !== st.base), body = () => ({ id: st.id, fresh: st.fresh, data: st.s }), total = () => P.length(st.s.steps), step = () => st.s.steps[st.pick];
  const sec = (ms) => `${(ms / 1000).toFixed(1).replace('.', ',')} s`, leave = () => !dirty() || window.confirm('As mudanças que você não gravou serão perdidas. Continuar?');

  const me = window.ForgeBridge.page({ tab: 'scenes', dirty: () => dirty(), loaded: () => st.d, reload: () => load() });
  async function activate() { if (!me.fresh(st.d)) { $('cs-body').innerHTML = '<p class="muted">Lendo as cenas.</p>'; await load(); } if (!st.loop) st.loop = requestAnimationFrame(frame); }
  async function load(id) { clearTimeout(st.wait); st.asked += 1; st.d = await M().load('cutscene'); const s = st.d.scenes.find((q) => q.id === (id || st.id)) || st.d.scenes[0]; if (s) open(s, false); else fresh('empty'); }
  function open(s, isNew) { Object.assign(st, { s: copy(s), id: s.id, fresh: isNew, past: [], pick: -1, t: 0, out: null, run: true }); st.base = now(); draw(); go(check); }
  function fresh(model) { let n = 1; while (st.d.scenes.some((q) => q.id === `scene_${n}`)) n += 1; open({ id: `scene_${n}`, name: 'New Scene', skip: true, once: true, steps: MODEL[model][1]() }, true); }
  /** a change: remembered for the way back, sorted, drawn and checked */
  function change(fn, still) {
    st.past.push(now()); if (st.past.length > 200) st.past.shift(); const keep = step(); fn(); const mine = st.pickNew || keep; st.pickNew = null;
    st.s.steps.forEach((q, i) => { q.n = i; }); st.s.steps.sort((a, b) => a.t - b.t || a.n - b.n); st.s.steps.forEach((q) => { delete q.n; }); st.pick = mine ? st.s.steps.indexOf(mine) : -1;
    if (!still) paint(); else lanes(); notes(); clearTimeout(st.wait); st.wait = setTimeout(() => go(check), 300);
  }
  async function check() { const n = ++st.asked, { ok, data } = await M().post('cutscene', 'play', body()); if (n !== st.asked) return; st.out = ok ? data : { problems: [data.error], warnings: [], changed: [] }; notes(); }

  // ---------------------------------------------------------------- the frame
  function draw() {
    $('cs-body').innerHTML = `<div class="cs-top"><label class="sz-next"><span class="muted">Cena</span> <select class="select" id="cs-pick">${st.fresh ? `<option value="">${esc(st.s.name)}</option>` : ''}${st.d.scenes.map((q) => `<option value="${esc(q.id)}"${!st.fresh && q.id === st.id ? ' selected' : ''}>${esc(q.name)}</option>`).join('')}</select></label>
        <label class="sz-next"><span class="muted">Nova cena</span> <select class="select" id="cs-new"><option value="">Escolha um modelo</option>${Object.entries(MODEL).map(([k, [t]]) => `<option value="${k}">${t}</option>`).join('')}</select></label></div>
      <div id="cs-notes" role="status"></div><div id="cs-job"></div>
      <div class="cs-grid"><div class="cs-main"><canvas id="cs-stage" width="${W * T * Z}" height="${H * T * Z}" aria-label="Palco da cena"></canvas>
        <div class="cs-play"><button type="button" class="btn btn-secondary btn-sm" data-do="run"></button><button type="button" class="btn btn-secondary btn-sm" data-do="again">Do começo</button><span id="cs-clock"></span>
          <span class="chip-row">${[['pt', 'Português'], ['en', 'Inglês']].map(([k, t]) => `<button type="button" class="btn-chip" data-lang="${k}">${t}</button>`).join('')}<button type="button" class="btn-chip" data-do="floor">Sobre o mapa aberto</button></span></div></div>
        <div id="cs-side"></div></div>
      <div class="chip-row cs-add"><span class="muted">Pôr no ponto da linha:</span>${Object.entries(KIND).map(([k, t]) => `<button type="button" class="btn-chip" data-add="${k}">${t}</button>`).join('')}</div>
      <div id="cs-lanes" class="cs-lanes"></div>
      <div class="lf-bar"><span class="lf-count" id="cs-count"></span><button type="button" class="btn btn-ghost" data-do="drop">Tirar a cena</button><button type="button" class="btn btn-secondary" data-do="undo">Voltar uma mudança</button><button type="button" class="btn btn-secondary" data-do="try">Testar numa cópia</button><button type="button" class="btn btn-primary" data-do="save">Comparar e gravar</button></div>`;
    const el = $('cs-body'); $('cs-pick').onchange = (e) => { const s = st.d.scenes.find((q) => q.id === e.target.value); if (s && leave()) open(s, false); else draw(); }; $('cs-new').onchange = (e) => { if (e.target.value && leave()) fresh(e.target.value); else e.target.value = ''; };
    el.querySelectorAll('[data-do]').forEach((b) => { b.onclick = () => go(doing[b.dataset.do]); }); el.querySelectorAll('[data-lang]').forEach((b) => { b.onclick = () => { st.lang = b.dataset.lang; chips(); }; }); el.querySelectorAll('[data-add]').forEach((b) => { b.onclick = () => go(() => add(b.dataset.add)); });
    $('cs-stage').onpointerdown = place; chips(); paint(); notes();
  }
  const paint = () => { side(); lanes(); };
  function chips() { const el = $('cs-body'); el.querySelectorAll('[data-lang]').forEach((b) => { b.classList.toggle('active', b.dataset.lang === st.lang); b.setAttribute('aria-pressed', b.dataset.lang === st.lang); }); const f = el.querySelector('[data-do="floor"]'); f.classList.toggle('active', !!st.floor); f.setAttribute('aria-pressed', !!st.floor); el.querySelector('[data-do="run"]').textContent = st.run ? 'Parar' : 'Tocar'; }
  function notes() {
    if (!$('cs-notes')) return; const o = st.out, d = dirty(), bad = !o || o.problems.length > 0;
    $('cs-notes').innerHTML = o ? o.problems.map((t) => `<div class="val-row err">✗ ${esc(t)}</div>`).join('') + o.warnings.map((t) => `<div class="val-row warn">${esc(t)}</div>`).join('') : '';
    $('cs-count').textContent = !d ? 'Nada mudou' : bad ? (o ? `${o.problems.length} para resolver` : 'Conferindo.') : 'Pronto para gravar';
    for (const [k, off] of [['undo', !st.past.length], ['drop', st.fresh || st.busy], ['try', !d || bad || st.busy], ['save', !d || bad || st.busy]]) $('cs-body').querySelector(`.lf-bar [data-do="${k}"]`).disabled = off;
  }

  // ---------------------------------------------------------------- the form beside the stage
  const num = (k, label, v, lo, hi, by = 1) => `<label class="sz-f"><span>${label}</span><input class="input" type="number" data-n="${k}" min="${lo}" max="${hi}" step="${by}" value="${v === undefined || v === null ? '' : v}"></label>`;
  const pick = (k, label, rows, v) => `<label class="sz-f"><span>${label}</span><select class="input" data-p="${k}">${rows.map(([q, t]) => `<option value="${esc(q)}"${String(q) === String(v === undefined ? '' : v) ? ' selected' : ''}>${esc(t)}</option>`).join('')}</select></label>`;
  const words = (k, label, v, more = '') => `<label class="cs-words"><span>${label}</span><input class="input" type="text" maxlength="240" data-w="${k}" value="${esc(v)}" ${more}></label>`, tick = (k, label, v, off) => `<label class="lf-bool"><input type="checkbox" data-c="${k}"${v ? ' checked' : ''}${off ? ' disabled' : ''}> ${label}</label>`;
  const names = () => [...new Set(st.s.steps.filter((q) => q.k === 'actor').map((q) => q.id))];
  function side() {
    const el = $('cs-side'), q = step(), s = st.s, w = s.when || {}, m = st.d.moments;
    if (!q) {
      el.innerHTML = `<h3>A cena</h3>${words('name', 'Nome, em inglês', s.name)}${st.fresh ? words('id', 'Chave da cena', s.id) : ''}
        ${pick('when', 'Quando toca', ON, w.on)}${w.on === 'level' ? num('of', 'Nível', w.of, 2, 2500) : m[w.on] ? pick('of', { zone: 'Zona', act: 'Ato', boss: 'Chefe' }[w.on], [['', 'Escolha'], ...m[w.on]], w.of) : ''}
        ${w.on ? '<p class="muted">Toca uma vez por personagem, 3 segundos depois do momento. Numa luta, espera ela acabar.</p>' : ''}${tick('once', 'Uma vez por personagem', s.once, !!w.on)}${tick('skip', 'O jogador pode pular com Esc', s.skip)}<p class="muted">Clique num bloco da linha do tempo para mudar o passo.</p>`;
    } else {
      const look = q.look || {}, fx = q.k === 'effect' && st.d.effects.find((r) => r[0] === q.fx);
      el.innerHTML = `<h3>${KIND[q.k]}</h3>${num('t', 'Começa em, segundos', q.t / 1000, 0, 60, 0.1)}${HAS.ms.includes(q.k) ? num('ms', 'Dura, segundos', (q.ms || 0) / 1000, 0, 60, 0.1) : ''}
        ${q.k === 'bars' ? tick('on', 'Faixas na tela', q.on) : ''}${q.k === 'fade' ? pick('to', 'Vai para', [[1, 'Preto'], [0, 'Claro']], q.to) : ''}${q.k === 'shake' ? num('px', 'Força', q.px, 1, 12) : ''}
        ${HAS.who.includes(q.k) ? pick('id', 'Figura', names().map((n) => [n, n]), q.id) : ''}${q.k === 'clear' ? pick('id', 'Figura', [['', 'Todas'], ...names().map((n) => [n, n])], q.id) : ''}
        ${q.k === 'actor' ? words('actor', 'Nome da figura na cena', q.id) + `<label class="cs-words"><span>Aparência de</span><input class="input" list="cs-looks" id="cs-look" placeholder="Monstro ou NPC"></label><datalist id="cs-looks">${st.d.looks.map((r) => `<option value="${esc(r.name)}"></option>`).join('')}</datalist>${num('look.type', 'Aparência', look.type, 1, 65535)}<details><summary>Cores</summary>${[['head', 'Cabeça'], ['body', 'Corpo'], ['legs', 'Pernas'], ['feet', 'Pés']].map(([k, t]) => num(`look.${k}`, t, look[k], 0, 132)).join('')}${num('look.addons', 'Complementos', look.addons, 0, 3)}</details>` : ''}
        ${q.k === 'actor' || q.k === 'face' ? pick('dir', 'Olha para', SIDE.map((t, i) => [i, t]), q.dir) : ''}
        ${q.k === 'effect' ? `<label class="cs-words"><span>Efeito</span><input class="input" list="cs-fx" id="cs-fx-in" value="${esc(fx ? `${fx[0]} ${fx[1]}` : q.fx)}"></label><datalist id="cs-fx">${st.d.effects.map(([i, n]) => `<option value="${i} ${esc(n)}"></option>`).join('')}</datalist>` : ''}
        ${q.k === 'text' || q.k === 'say' ? words('text', 'Em inglês', q.text) + words('pt', 'Em português', q.pt) : ''}
        ${HAS.place.includes(q.k) ? `<p class="muted">Clique no palco para escolher o lugar. Agora: ${q.dx} e ${q.dy} do jogador.</p>` : ''}
        <div class="chip-row"><button type="button" class="btn-chip" data-side="del">Tirar o passo</button><button type="button" class="btn-chip" data-side="twin">Repetir depois</button><button type="button" class="btn-chip" data-side="scene">Ver a cena</button></div>`;
    }
    wire(el);
  }
  function wire(el) {
    const q = step(), s = st.s;
    el.querySelectorAll('[data-n]').forEach((i) => { i.onchange = () => change(() => { const k = i.dataset.n, v = i.value === '' ? null : Number(i.value); if (k === 'of') s.when.of = v; else if (k === 't' || k === 'ms') q[k] = Math.max(0, Math.round((v || 0) * 1000)); else if (k.startsWith('look.')) { if (v === null) delete q.look[k.slice(5)]; else q.look[k.slice(5)] = v; } else q[k] = v; }); });
    el.querySelectorAll('[data-p]').forEach((i) => { i.onchange = () => change(() => { const k = i.dataset.p, v = i.value; if (k === 'when') { if (v) { s.when = v === 'login' ? { on: v } : { on: v, of: v === 'level' ? 100 : '' }; s.once = true; } else delete s.when; } else if (k === 'of') s.when.of = v; else if (k === 'id') { if (v) q.id = v; else delete q.id; } else q[k] = Number(v); }); });
    el.querySelectorAll('[data-c]').forEach((i) => { i.onchange = () => change(() => { (q || s)[i.dataset.c] = i.checked; }); });
    el.querySelectorAll('[data-w]').forEach((i) => { i.onchange = () => change(() => { const k = i.dataset.w, v = i.value.trim(); if (k === 'actor') { const was = q.id; for (const p of s.steps) if (p.id === was) p.id = v; } else (q || s)[k] = v; }); });
    const l = $('cs-look'); if (l) l.onchange = () => { const r = st.d.looks.find((x) => x.name.toLowerCase() === l.value.trim().toLowerCase()); if (r) change(() => { q.look = copy(r.look); }); };
    const f = $('cs-fx-in'); if (f) f.onchange = () => { const v = f.value.trim().toLowerCase(), r = st.d.effects.find(([i, n]) => String(i) === v.split(' ')[0] || n === v); if (r) change(() => { q.fx = r[0]; }); else { B().toast('Não conheço este efeito.', true); side(); } };
    el.querySelectorAll('[data-side]').forEach((b) => { b.onclick = () => { if (b.dataset.side === 'scene') { st.pick = -1; paint(); } else if (b.dataset.side === 'del') remove(); else change(() => { const c = { ...copy(q), t: q.t + Math.max(500, q.ms || 0) }; s.steps.push(c); st.pickNew = c; }); }; });
  }
  const remove = () => { if (step()) change(() => { st.s.steps.splice(st.pick, 1); st.pick = -1; }); };
  function add(k) {
    const t = Math.round(st.t / SNAP) * SNAP, shown = P.at(st.s.steps, t).actors, who = shown.length ? shown[shown.length - 1] : null; if (HAS.who.includes(k) && !who) throw new Error('Ponha uma figura na cena antes deste ponto.');
    const free = () => { let n = 1; while (names().includes(`figure_${n}`)) n += 1; return `figure_${n}`; };
    const q = { t, k, ...{ bars: { on: true }, fade: { to: 1, ms: 500 }, shake: { ms: 500, px: 3 }, camera: { dx: 0, dy: -3, ms: 1000 }, follow: {}, text: { ms: 3000, text: '', pt: '' }, actor: { id: free(), look: { ...seer }, dx: 2, dy: 0, dir: 3 }, move: { id: who && who.id, dx: 1, dy: 0, ms: 1000 }, face: { id: who && who.id, dir: 2 }, say: { id: who && who.id, text: '', pt: '' }, clear: {}, effect: { fx: 11, dx: 0, dy: -2 } }[k] };
    st.run = false; change(() => { st.s.steps.push(q); st.pickNew = q; }); chips();
  }

  // ---------------------------------------------------------------- the timeline
  const span = () => Math.max(5000, total() + 1000);
  function lanes() {
    const el = $('cs-lanes'), all = span(), rows = [['screen', 'Tela'], ['camera', 'Câmera'], ['text', 'Legenda'], ...names().map((n) => [`a:${n}`, n]), ['effect', 'Efeitos']], laneOf = (q) => LANE[q.k] || (q.id ? `a:${q.id}` : 'screen');
    const label = (q) => (q.k === 'text' || q.k === 'say' ? q[st.lang === 'pt' ? 'pt' : 'text'] || KIND[q.k] : q.k === 'bars' ? (q.on ? KIND.bars : 'Sem faixas') : q.k === 'fade' ? (q.to ? KIND.fade : 'Clarear') : q.k === 'clear' && !q.id ? 'Todas somem' : KIND[q.k]);
    el.innerHTML = `<div class="cs-lane cs-rule"><span></span><div>${Array.from({ length: Math.floor(all / 1000) + 1 }, (_q, i) => `<i style="left:${i * 100000 / all}%">${i}</i>`).join('')}</div></div>${rows.map(([key, name]) => { const list = st.s.steps.map((q, i) => [q, i]).filter(([q]) => laneOf(q) === key), ends = []; return `<div class="cs-lane"><span>${esc(name)}</span><div>${list.map(([q, i]) => { const wide = Math.max(q.ms || 0, q.k === 'say' ? P.sayFor(q.text || '') : 0, all * 0.075); let r = ends.findIndex((e) => e <= q.t); if (r < 0) r = ends.length; ends[r] = q.t + wide; return `<button type="button" class="cs-block cs-${q.k}${i === st.pick ? ' active' : ''}" data-i="${i}" style="left:${q.t * 100 / all}%;width:${wide * 100 / all}%;top:${r * 26 + 2}px" title="${esc(`${sec(q.t)} ${label(q)}`)}">${esc(label(q))}${HAS.ms.includes(q.k) ? '<b data-grip></b>' : ''}</button>`; }).join('')}<em style="height:${Math.max(1, ends.length) * 26 + 2}px"></em></div></div>`; }).join('')}<u id="cs-now"></u>`;
    el.onpointerdown = grab; el.onkeydown = (e) => { const q = step(); if (!q || !e.target.dataset.i) return; if (e.key === 'Delete') { e.preventDefault(); remove(); } else if (e.key === 'ArrowLeft' || e.key === 'ArrowRight') { e.preventDefault(); change(() => { q.t = Math.max(0, q.t + (e.key === 'ArrowLeft' ? -100 : 100)); }); focus(); } };
    el.onclick = (e) => { const b = e.target.closest('[data-i]'); if (b && e.detail === 0) { st.pick = Number(b.dataset.i); paint(); focus(); } }; cursor();
  }
  const focus = () => { const b = $('cs-lanes').querySelector('.active'); if (b) b.focus(); };
  const track = () => $('cs-lanes').querySelector('.cs-rule > div').getBoundingClientRect();
  function cursor() { const u = $('cs-now'), l = $('cs-lanes'); if (!u) return; const r = track(), o = l.getBoundingClientRect(); u.style.left = `${r.left - o.left + l.scrollLeft + r.width * Math.min(1, st.t / span())}px`; }
  function grab(e) {
    const r = track(), all = span(), b = e.target.closest('[data-i]'), time = (x) => ((x - r.left) / r.width) * all; if (e.clientX < r.left) return; e.preventDefault();
    if (!b) { st.run = false; chips(); const set = (q) => { st.t = Math.max(0, Math.min(all, time(q.clientX))); cursor(); }; set(e); return follow(set); }
    st.pick = Number(b.dataset.i); const q = step(), was = q.t, ms = q.ms || 0, from = time(e.clientX), grip = e.target.dataset.grip !== undefined; st.run = false; st.t = q.t; chips(); paint(); focus(); let moved = false;
    return follow((x) => { const d = Math.round((time(x.clientX) - from) / SNAP) * SNAP; if (!d && !moved) return; if (!moved) { moved = true; st.past.push(now()); } if (grip) q.ms = Math.max(SNAP, ms + d); else { q.t = Math.max(0, was + d); st.t = q.t; } const el = $('cs-lanes').querySelector(`[data-i="${st.pick}"]`); if (el) { el.style.left = `${q.t * 100 / all}%`; if (grip) el.style.width = `${Math.max(q.ms, all * 0.075) * 100 / all}%`; } cursor(); }, () => { if (moved) { const mark = st.past.pop(); change(() => {}); st.past[st.past.length - 1] = mark; } });
  }
  function follow(move, done) { const up = () => { window.removeEventListener('pointermove', move); window.removeEventListener('pointerup', up); window.removeEventListener('pointercancel', up); if (done) done(); }; window.addEventListener('pointermove', move); window.addEventListener('pointerup', up); window.addEventListener('pointercancel', up); }

  // ---------------------------------------------------------------- the stage
  function place(e) {
    const q = step(); if (!q || !HAS.place.includes(q.k)) return; const r = e.currentTarget.getBoundingClientRect(), cam = P.at(st.s.steps, st.t).cam, x = Math.floor((e.clientX - r.left) / r.width * W) - MX + cam[0], y = Math.floor((e.clientY - r.top) / r.height * H) - MY + cam[1];
    if (Math.abs(x) > st.d.limits.x || Math.abs(y) > st.d.limits.y) { B().toast('Este lugar fica fora do mapa que o cliente tem.', true); return; } change(() => { q.dx = x; q.dy = y; });
  }
  const faces = new Map();
  function face(look, dir, phase) { const k = `look=${look.type}&dir=${DIR[dir]}&phase=${phase}${['head', 'body', 'legs', 'feet', 'addons'].map((c) => (look[c] === undefined ? '' : `&${c}=${look[c]}`)).join('')}`; if (!faces.has(k)) { const im = new Image(); im.src = `/api/sprite/outfit?${k}`; faces.set(k, im); } const im = faces.get(k); return im.complete && im.naturalWidth ? im : null; }
  function figure(g, a, X, Y, t) { const im = face(a.look, a.dir, a.walking ? 1 + Math.floor(t / 100) % 8 : 0) || face(a.look, a.dir, 0); if (im) g.drawImage(im, X + T - im.naturalWidth, Y + T - im.naturalHeight); else { g.fillStyle = '#8a94a8'; g.fillRect(X + 9, Y, 14, 26); } return im ? im.naturalHeight : T; }
  function words2(g, text, x, y, colour, most) { g.font = '600 12px system-ui, sans-serif'; g.textAlign = 'center'; const lines = []; let l = ''; for (const w of text.split(' ')) { if (l && g.measureText(`${l} ${w}`).width > most) { lines.push(l); l = w; } else l = l ? `${l} ${w}` : w; } lines.push(l); g.lineWidth = 3; g.strokeStyle = '#000'; g.fillStyle = colour; lines.forEach((q, i) => { const Y = y - (lines.length - 1 - i) * 15; g.strokeText(q, x, Y); g.fillText(q, x, Y); }); }
  function frame(time) {
    st.loop = 0; const cv = $('cs-stage'); if (!cv || cv.offsetParent === null || !st.s) return; st.loop = requestAnimationFrame(frame); // another tab stops the clock; activate starts it again
    const dt = Math.min(100, time - st.last); st.last = time; const len = total(); if (st.run) { st.t += dt; if (st.t > len + 800) st.t = 0; } const t = st.t, v = P.at(st.s.steps, t), g = cv.getContext('2d'), [cx, cy] = v.cam, sx = (x) => (x + MX - cx) * T, sy = (y) => (y + MY - cy) * T;
    g.setTransform(Z, 0, 0, Z, 0, 0); g.imageSmoothingEnabled = false; g.fillStyle = '#000'; g.fillRect(0, 0, W * T, H * T); g.translate(...v.shake);
    if (st.floor && window.ForgeEd && window.ForgeEd.piece) window.ForgeEd.piece(g, st.floor.x + cx - MX, st.floor.y + cy - MY, st.floor.z, W, H, T, time);
    else for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) { g.fillStyle = (x + cx + y + cy) % 2 ? '#2b2724' : '#322d29'; g.fillRect(x * T, y * T, T, T); }
    const q = step(); if (q && HAS.place.includes(q.k)) { g.strokeStyle = '#dfa64a'; g.lineWidth = 2; g.strokeRect(sx(q.dx) + 1, sy(q.dy) + 1, T - 2, T - 2); }
    const tall = new Map(); for (const a of [{ look: { type: 128, head: 78, body: 69, legs: 58, feet: 76 }, x: 0, y: 0, dir: 2 }, ...v.actors].sort((a, b) => a.y - b.y || a.x - b.x)) tall.set(a.id, figure(g, a, sx(a.x), sy(a.y), t));
    const D = window.ForgeSpellDraw; if (D) for (const e of v.effects) { const th = D.pic('effects', e.fx); if (!th) continue; const f = D.frameOf(th, e.age, false); if (f >= 0) D.sprite(g, th, f, 0, 0, e.x + MX - cx, e.y + MY - cy); }
    const said = (o) => (st.lang === 'pt' ? o.pt : o.text) || ''; for (const o of v.says) words2(g, said(o), Math.max(70, Math.min(W * T - 70, sx(o.x) + 16)), Math.max(58, sy(o.y) - (tall.get(o.id) || T) + 24), '#f0813c', 190);
    g.setTransform(Z, 0, 0, Z, 0, 0); if (v.fade > 0) { g.globalAlpha = v.fade; g.fillStyle = '#000'; g.fillRect(0, 0, W * T, H * T); g.globalAlpha = 1; } if (v.bars) { g.fillStyle = '#000'; g.fillRect(0, 0, W * T, 38); g.fillRect(0, H * T - 38, W * T, 38); }
    if (v.caption) words2(g, said(v.caption), W * T / 2, H * T - 14, '#f2e6d0', W * T - 60); $('cs-clock').textContent = `${sec(Math.min(t, len))} de ${sec(len)}`; if (st.run) cursor();
  }

  const work = async (fn) => { st.busy = true; notes(); try { await fn(); } finally { st.busy = false; notes(); } };
  const doing = {
    run: () => { st.run = !st.run; if (st.run && st.t >= total()) st.t = 0; chips(); }, again: () => { st.t = 0; st.run = true; chips(); },
    floor: async () => { if (st.floor) st.floor = null; else { st.floor = window.ForgeEditor ? await window.ForgeEditor.spot() : null; if (!st.floor) throw new Error('Abra um mapa no Editor e olhe para o lugar da cena.'); } chips(); },
    undo: () => { const v = st.past.pop(); if (v) { st.s = JSON.parse(v); st.pick = -1; paint(); notes(); go(check); } },
    try: () => work(async () => { await M().follow(await M().must('cutscene', 'try', body()), $('cs-job'), 'Testando numa cópia'); }),
    save: () => M().save('cutscene', body(), () => load(st.s.id)),
    drop: () => M().save('cutscene', { id: st.id, drop: true }, () => load()),
  };
  window.ForgeCutscenes = { activate, state: st };
})();
