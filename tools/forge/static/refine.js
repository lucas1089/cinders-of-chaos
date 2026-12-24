/* Cinders Forge: refinement of a sprite (O1088, core/refine_store.py): by code on this computer, or redrawn by the image model after a look at the request and its cost. */
(() => {
  'use strict';
  const B = () => window.ForgeBridge, $ = (id) => document.getElementById(id), esc = (s) => B().esc(String(s === undefined || s === null ? '' : s));
  const DIRS = ['N', 'E', 'S', 'W'], WORD = { N: 'Norte', E: 'Leste', S: 'Sul', W: 'Oeste' };
  const st = { slug: '', item: null, view: null, way: 'code', mode: 'improve', ops: new Set(), asks: new Set(), note: '', dirs: new Set(DIRS), run: null, part: 'walk', timer: null, frame: 0, turn: 0 };
  const go = (fn) => Promise.resolve().then(fn).catch((e) => B().toast(e.message, true));
  const post = async (act, body) => { const { ok, data } = await B().api(`/api/refine/${act}`, { method: 'POST', body, allowError: true }); if (!ok) throw new Error(data.error); return data; };
  const pics = (n) => `${n} ${n === 1 ? 'imagem' : 'imagens'}`;

  async function open(item) {
    const same = item.slug === st.slug, turn = ++st.turn;
    st.item = item;
    if (!same) { Object.assign(st, { slug: item.slug, view: null, run: null, ops: new Set(), asks: new Set(), note: '', dirs: new Set(DIRS), mode: 'improve' }); show(null); $('spr-refine-box').innerHTML = '<p class="muted">Abrindo.</p>'; }
    const { ok, data } = await B().api(`/api/refine?slug=${encodeURIComponent(item.slug)}`, { allowError: true });
    if (turn !== st.turn) return;
    if (!ok) { $('spr-refine-box').innerHTML = `<p class="lf-bad-t">${esc(data.error)}</p>`; return; }
    st.view = data; if (!same && !data.can_send) st.way = 'code';
    if (st.run) { st.run = data.runs.find((r) => r.id === st.run.id) || null; show(st.run); }
    draw();
  }

  const chip = (on, attr, text, tip = '', off = false) => `<button type="button" class="btn-chip${on ? ' active' : ''}" ${attr} title="${esc(tip)}"${off ? ' disabled' : ''}>${esc(text)}</button>`;
  function draw() {
    const v = st.view, box = $('spr-refine-box'), code = st.way === 'code', all = window.ForgeSprites.shortcuts().filter((s) => v.asks.includes(s.id));
    const dirs = `<div class="rf-lab">Direções</div><div class="chip-row">${DIRS.map((d) => chip(st.dirs.has(d), `data-rfd="${d}"`, WORD[d], '', !code && st.mode === 'variation')).join('')}</div>`;
    box.innerHTML = `<div class="chip-row">${chip(code, 'data-rfw="code"', 'Por código, sem custo')}${chip(!code, 'data-rfw="redraw"', 'Redesenhar com o gerador', v.why, !v.can_send)}</div>
      ${v.can_send ? '' : `<p class="muted rf-small">${esc(v.why)}</p>`}
      ${code ? `<div class="chip-row">${v.code.map((c) => chip(st.ops.has(c.id), `data-rfo="${c.id}"`, c.label, c.hint)).join('')}</div>${dirs}
        <button class="btn btn-primary" type="button" id="rf-code"${st.ops.size ? '' : ' disabled'}>Consertar e comparar</button>`
    : `<div class="chip-row">${chip(st.mode === 'improve', 'data-rfm="improve"', 'Melhorar')}${chip(st.mode === 'variation', 'data-rfm="variation"', 'Criar variação', 'A mesma figura com outra roupa e outras cores')}</div>
        <div class="chip-row">${all.map((s) => chip(st.asks.has(s.id), `data-rfs="${s.id}"`, s.label)).join('')}</div>
        <label class="field"><span>${st.mode === 'variation' ? 'O que a figura veste e segura' : 'O que mudar'}</span><textarea id="rf-note" class="textarea" rows="3" maxlength="800" placeholder="${st.mode === 'variation' ? 'Ex.: manto cinza com runas verdes, cajado de osso na mão direita' : 'Ex.: capuz mais escuro, lanterna maior'}">${esc(st.note)}</textarea></label>
        <p class="muted rf-small">A marca da caneta vermelha no palco também entra no pedido.</p>${dirs}
        <button class="btn btn-primary" type="button" id="rf-draft">Preparar o pedido</button><p class="muted rf-small">Nada é enviado ainda.</p>`}
      ${v.runs.length ? `<div class="rf-lab">Refinos desta sprite</div>${v.runs.map((r) => `<button type="button" class="rf-run${st.run && st.run.id === r.id ? ' active' : ''}" data-rfr="${r.id}"><b>${r.way === 'code' ? 'Por código' : r.mode === 'variation' ? 'Variação' : 'Redesenho'}</b><span>${r.accepted ? `guardado: ${esc(r.accepted)}` : r.busy ? 'gerando' : r.ready ? (r.left.length ? `faltam ${r.left.map((d) => WORD[d].toLowerCase()).join(', ')}` : 'pronto para comparar') : 'pedido não enviado'}</span></button>`).join('')}` : ''}`;
    const on = (sel, fn) => box.querySelectorAll(sel).forEach((b) => b.addEventListener('click', () => go(() => fn(b))));
    const flip = (set, k) => { if (set.has(k)) set.delete(k); else set.add(k); };
    on('[data-rfw]', (b) => { st.way = b.dataset.rfw; draw(); }); on('[data-rfm]', (b) => { st.mode = b.dataset.rfm; if (st.mode === 'variation') st.dirs = new Set(DIRS); draw(); });
    on('[data-rfo]', (b) => { flip(st.ops, b.dataset.rfo); draw(); }); on('[data-rfs]', (b) => { flip(st.asks, b.dataset.rfs); draw(); });
    on('[data-rfd]', (b) => { flip(st.dirs, b.dataset.rfd); draw(); }); on('[data-rfr]', (b) => { st.run = st.view.runs.find((r) => r.id === b.dataset.rfr); draw(); show(st.run); $('spr-refine-view').scrollIntoView({ block: 'nearest' }); });
    const note = $('rf-note'); if (note) note.addEventListener('input', () => { st.note = note.value; });
    // the answer belongs to the sprite that asked: when another one is open by then, its list shows it later
    const ask = async (act, body) => { const slug = st.slug; try { const run = await post(act, { slug, ...body }); if (st.slug === slug) st.run = run; } finally { if (st.slug === slug && st.item) await open(st.item); } };
    on('#rf-code', async (b) => { b.disabled = true; b.textContent = 'Consertando'; await ask('code', { ops: [...st.ops], dirs: [...st.dirs] }); });
    on('#rf-draft', async (b) => { b.disabled = true; await ask('draft', { mode: st.mode, shortcuts: [...st.asks], note: st.note, dirs: [...st.dirs], mark: window.ForgeSprites.mark() }); });
  }

  /** the open run under the stage: the request, or before and after */
  function show(run) {
    const el = $('spr-refine-view'); clearInterval(st.timer); el.classList.toggle('hidden', !run); if (!run) { el.innerHTML = ''; return; }
    const ask = run.way === 'redraw' && run.left.length > 0 && !run.accepted, first = run.left.includes('S') && !run.done.length && run.dirs.length > 1;
    el.innerHTML = `<div class="card-title-row"><span class="card-title">${run.ready ? 'Antes e depois' : 'O pedido'}</span><div class="chip-row">${run.ready ? chip(st.part === 'walk', 'data-rfp="walk"', 'Andando') + chip(st.part === 'idle', 'data-rfp="idle"', 'Parado') : ''}${run.busy ? '' : chip(false, 'id="rf-drop"', 'Jogar fora')}${chip(false, 'id="rf-shut"', 'Fechar')}</div></div>
      ${run.ready ? `<div class="rf-pair"><figure><canvas id="rf-a"></canvas><figcaption>Antes</figcaption></figure><figure><canvas id="rf-b"></canvas><figcaption>Depois</figcaption></figure></div>
        <div class="rf-report">${run.report.map((r) => `<div class="val-row ${r.ok ? 'ok' : 'warn'}">${esc(r.text)}</div>`).join('')}</div>${run.note && run.way === 'code' ? `<p class="muted rf-small">${esc(run.note)}</p>` : ''}
        ${run.accepted ? `<p class="lf-ok-t">Guardado no catálogo como ${esc(run.accepted)}. <button class="btn-chip" type="button" id="rf-go">Abrir</button></p>`
    : `<div class="rf-keep"><input id="rf-name" class="input" maxlength="60" placeholder="Nome no catálogo" value="${esc(`${st.item.name} refinado`)}"><button class="btn btn-primary" type="button" id="rf-keep">Guardar no catálogo</button></div><p class="muted rf-small">Fica neste computador, pendente. Depois de aprovar, use Montar como roupa do jogo.${st.item.format === 'class_redraw' ? ' As máscaras de cor e os addons desta folha não vão junto.' : ''}</p>`}` : ''}
      ${ask ? `<div class="rf-lab">Falta gerar: ${run.left.map((d) => WORD[d].toLowerCase()).join(', ')}</div>
        ${run.left.map((d) => `<details${d === (run.left.includes('S') ? 'S' : run.left[0]) ? ' open' : ''}><summary>${WORD[d]}</summary><div class="rf-ask"><img src="/api/refine/picture?id=${run.id}&name=ref_${d}" alt="Folha que vai para o gerador, ${WORD[d]}"><textarea class="textarea mono" rows="9" maxlength="6000" data-rft="${d}">${esc(run.prompts[d])}</textarea></div></details>`).join('')}
        ${st.view && !st.view.key_ready ? `<p class="lf-bad-t">Falta a chave do gerador. Defina <span class="mono">${esc(st.view.key_env)}</span> no ambiente do computador e abra a Forge de novo. A Forge não pede nem guarda a chave.</p>` : ''}
        <div class="chip-row">${first ? `<button class="btn btn-primary" type="button" data-rfsend="S"${run.busy ? ' disabled' : ''}>Gerar só o sul primeiro: ${pics(1)}</button>` : ''}<button class="btn ${first ? 'btn-secondary' : 'btn-primary'}" type="button" data-rfsend="${run.left.join('')}"${run.busy ? ' disabled' : ''}>Gerar ${run.left.length > 1 ? 'todas' : WORD[run.left[0]].toLowerCase()}: ${pics(run.left.length)}</button></div>
        <p class="muted rf-small">Cada imagem é cobrada na sua conta do gerador (${esc(run.model)}), mesmo quando o resultado não serve. ${run.sent ? `Já foram ${pics(run.sent)}.` : ''}</p>` : ''}
      <div id="rf-out"></div>`;
    const on = (sel, fn) => el.querySelectorAll(sel).forEach((b) => b.addEventListener('click', () => go(() => fn(b))));
    on('#rf-shut', () => { st.run = null; show(null); draw(); }); on('[data-rfp]', (b) => { st.part = b.dataset.rfp; show(run); });
    on('#rf-drop', async () => { if (run.sent && !run.accepted && !window.confirm(`Este refino já usou ${pics(run.sent)}. Jogar fora mesmo assim?`)) return; await post('drop', { id: run.id }); st.run = null; show(null); await open(st.item); });
    on('#rf-go', () => window.ForgeSprites.show(run.accepted));
    on('#rf-keep', async (b) => { b.disabled = true; const r = await post('accept', { id: run.id, name: $('rf-name').value }); B().toast(`Guardado como ${r.slug}.`); await B().refreshAll(); await window.ForgeSprites.show(r.slug); });
    on('[data-rfsend]', (b) => send(run, [...b.dataset.rfsend]));
    if (run.ready) play(run);
  }

  async function send(run, dirs) {
    if (!window.confirm(`Enviar ${pics(dirs.length)} para o gerador? Isso é cobrado na sua conta.`)) return;
    const prompts = {}; document.querySelectorAll('[data-rft]').forEach((t) => { prompts[t.dataset.rft] = t.value; });
    let job = await post('send', { id: run.id, dirs, prompts, pay: dirs.length }); const slug = st.slug; B().pollJobs();
    document.querySelectorAll('[data-rfsend]').forEach((b) => { b.disabled = true; });
    while (job.status === 'running' || job.status === 'pending') {
      await new Promise((r) => setTimeout(r, 1200)); job = (await B().api(`/api/jobs/${job.id}`)).data;
      const out = $('rf-out'); if (out && st.slug === slug) out.innerHTML = `<p>${esc(job.output || 'Gerando')}, ${Math.round(job.elapsed)} s.</p>`;
    }
    if (st.slug !== slug) return;
    await open(st.item);
    if (job.status === 'failed') { const out = $('rf-out'); if (out) out.innerHTML = `<p class="lf-bad-t">${esc(job.output || 'Não terminou.')}</p>`; B().toast('O refino parou. O motivo está na tela.', true); }
  }

  /** both strips (a row a direction, a column a frame) playing side by side, four directions each */
  async function play(run) {
    const load = (side) => new Promise((ok, no) => { const i = new Image(); i.onload = () => ok(i); i.onerror = () => no(new Error('Não deu para ler o resultado.')); i.src = `/api/refine/strip?id=${run.id}&side=${side}&part=${st.part}&v=${run.done.join('')}`; });
    const [a, b] = await Promise.all([load('before'), load('after')]); if (!st.run || st.run.id !== run.id || !$('rf-a')) return;
    const paint = (cv, img, n) => { const c = img.height / 4, z = Math.max(1, Math.floor(150 / c)), g = cv.getContext('2d'), side = c * z; if (cv.width !== side * 2) { cv.width = side * 2; cv.height = side * 2; } g.imageSmoothingEnabled = false; g.clearRect(0, 0, cv.width, cv.height); const f = n % (img.width / c); for (let d = 0; d < 4; d++) g.drawImage(img, f * c, d * c, c, c, (d % 2) * side, (d >> 1) * side, side, side); };
    const step = () => { if (!$('rf-a')) { clearInterval(st.timer); return; } st.frame += 1; paint($('rf-a'), a, st.frame); paint($('rf-b'), b, st.frame); };
    clearInterval(st.timer); step(); st.timer = setInterval(step, st.part === 'walk' ? 110 : 300);
  }

  /** another sprite was chosen and is loading: nothing of the one before may be clicked */
  function wait() { st.turn += 1; Object.assign(st, { slug: '', item: null, view: null, run: null }); show(null); $('spr-refine-box').innerHTML = '<p class="muted">Abrindo.</p>'; }

  window.ForgeRefine = { open: (item) => go(() => open(item)), wait };
})();
