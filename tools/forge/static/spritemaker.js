/* Cinders Forge: the sprite and tile maker (O1144, core/maker_store.py). Words and colours, the request with its cost, the designs of the answer, one of
   them kept as an object of the next pair. The server cuts, measures and draws; this page only asks. */
(() => {
  'use strict';
  const B = () => window.ForgeBridge, $ = (id) => document.getElementById(id), esc = (s) => B().esc(String(s === undefined || s === null ? '' : s)), box = () => $('spr-view-maker');
  const st = { view: null, kind: 'item', words: '', size: 0, palette: '', ref: true, run: null, pick: -1, turn: 0, wait: '', form: {}, said: {} };
  const go = (fn) => (ev) => Promise.resolve().then(() => fn(ev)).catch((e) => B().toast(e.message, true));
  const post = async (act, body) => { const { ok, data } = await B().api(`/api/maker/${act}`, { method: 'POST', body, allowError: true }); if (!ok) throw new Error(data.error); return data; };
  const AS = { item: [['pickup', 'Item que se pega'], ['stack', 'Item que empilha']], decor: [['solid', 'Enfeite que bloqueia'], ['decor', 'Enfeite no chão'], ['tall', 'Árvore ou pilar'], ['top', 'Por cima de quem passa'], ['wall', 'Pendurado na parede']] };
  const kindOf = (k) => st.view.kinds.find((q) => q.key === k), stamp = (r) => `${r.ts}${r.light ? 1 : 0}${r.snap ? 1 : 0}${r.palette}${r.sent}${st.turn}`;

  async function open() { const turn = ++st.turn, { ok, data } = await B().api('/api/maker', { allowError: true }); if (turn !== st.turn) return; if (!ok) { box().innerHTML = `<p class="lf-bad-t">${esc(data.error)}</p>`; return; } st.view = data; if (st.run) st.run = data.runs.find((r) => r.id === st.run.id) || null; draw(); }
  function use(run) { st.run = run; st.pick = run && run.options.length ? run.options.reduce((a, b) => (b.good / b.of > a.good / a.of ? b : a)).n : -1; st.form = {}; }

  const chip = (on, attr, text, off) => `<button type="button" class="btn-chip${on ? ' active' : ''}" ${attr}${off ? ' disabled' : ''}>${esc(text)}</button>`;
  const colours = (p) => `<span class="mk-ramp">${p.colours.map((c) => `<i style="background:#${esc(c)}"></i>`).join('')}</span>`;
  function draw() {
    const k = kindOf(st.kind), L = k.learned; if (!k.sizes.includes(st.size)) st.size = k.sizes[Math.min(1, k.sizes.length - 1)];
    box().innerHTML = `<div class="mk-grid"><section class="card-block">
        <div class="card-title">O que criar</div><div class="chip-row">${st.view.kinds.map((q) => chip(q.key === st.kind, `data-mk="${q.key}"`, q.label)).join('')}${chip(false, 'id="mk-figure"', 'Personagem ou monstro')}</div>
        <label class="field"><span>Descreva</span><textarea class="textarea" id="mk-words" rows="4" maxlength="600" placeholder="${esc(k.hint)}">${esc(st.words)}</textarea></label>
        ${k.sizes.length > 1 ? `<div class="rf-lab">Tamanho máximo</div><div class="chip-row">${k.sizes.map((n) => chip(n === st.size, `data-ms="${n}"`, `${n} x ${n}`)).join('')}</div>` : ''}
        <div class="rf-lab">Cores</div><div class="mk-pals"><button type="button" class="mk-pal${st.palette ? '' : ' active'}" data-mp="">Livres</button>${st.view.palettes.map((p) => `<button type="button" class="mk-pal${st.palette === p.key ? ' active' : ''}" data-mp="${esc(p.key)}"><b>${esc(p.label)}</b>${colours(p)}</button>`).join('')}</div>
        ${k.ref ? `<label class="lf-bool"><input type="checkbox" id="mk-ref"${st.ref ? ' checked' : ''}> Mandar uma folha de estilo com a nossa arte</label>` : ''}
        <button class="btn btn-primary" type="button" id="mk-draft">Preparar o pedido</button><p class="muted rf-small">Nada é enviado ainda. Uma imagem traz ${k.designs} opções.</p>
        <p class="muted rf-small">Aprendido com ${L.pieces} peças nossas${L.kept ? ` e ${L.kept} que você guardou` : ''}: a luz e o número de cores entram no pedido e no acabamento.</p>
        ${st.view.runs.length ? `<div class="rf-lab">Criações</div>${st.view.runs.map((r) => `<button type="button" class="rf-run${st.run && st.run.id === r.id ? ' active' : ''}" data-mr="${r.id}"><b>${esc(kindOf(r.kind).label)}</b><span>${esc(r.words)}</span><span>${r.busy ? 'gerando' : r.options.length ? `${r.options.length} opções` : 'pedido não enviado'}</span></button>`).join('')}` : ''}
      </section><section class="card-block" id="mk-run"></section></div>`;
    const on = (sel, fn) => box().querySelectorAll(sel).forEach((b) => { b.onclick = go(() => fn(b)); });
    on('[data-mk]', (b) => { st.kind = b.dataset.mk; st.size = 0; draw(); }); on('[data-ms]', (b) => { st.size = Number(b.dataset.ms); draw(); }); on('[data-mp]', (b) => { st.palette = b.dataset.mp; draw(); });
    $('mk-words').oninput = (ev) => { st.words = ev.target.value; }; if ($('mk-ref')) $('mk-ref').onchange = (ev) => { st.ref = ev.target.checked; };
    on('#mk-figure', async () => { await window.ForgeSprites.show('struct_human_base'); B().toast('Uma figura nasce no Refinar: Redesenhar com o gerador, Criar variação.'); });
    on('#mk-draft', async (b) => { b.disabled = true; try { use(await post('draft', { kind: st.kind, words: st.words, size: st.size, palette: st.palette, ref: st.ref })); } finally { await open(); } });
    on('[data-mr]', (b) => { if (!st.run || st.run.id !== b.dataset.mr) use(st.view.runs.find((r) => r.id === b.dataset.mr)); draw(); }); show();
  }

  function show() {
    const el = $('mk-run'), r = st.run; if (!r) { el.innerHTML = '<p class="muted">Descreva uma peça e prepare o pedido, ou abra uma criação.</p>'; return; }
    const has = r.options.length > 0, o = r.options.find((q) => q.n === st.pick), flat = r.kind === 'ground' || r.kind === 'wall', wait = r.busy || st.wait === r.id;
    const pal = st.view.palettes, f = Object.assign({ pt: '', en: '', as: (AS[r.kind] || [['']])[0][0], solid: false }, st.form);
    el.innerHTML = `<div class="card-title-row"><span class="card-title">${esc(r.words)}</span>${wait ? '' : chip(false, 'id="mk-drop"', 'Jogar fora')}</div>
      ${wait ? '<p class="muted" id="mk-wait">Trabalhando. Leva cerca de um minuto.</p>' : ''}
      ${has ? `<div class="mk-opts">${r.options.map((q) => `<button type="button" class="mk-opt${q.n === st.pick ? ' active' : ''}" data-mo="${q.n}" title="${esc(q.off.join(', '))}"><img src="/api/maker/picture?id=${r.id}&name=opt/${q.n}&v=${stamp(r)}" alt="Opção ${q.n + 1}" style="width:${q.side * (flat ? 2 : q.side > 64 ? 1 : 2)}px"><small>${r.kept[q.n] ? 'guardada' : `${q.good} de ${q.of}`}</small></button>`).join('')}</div>
        <p class="muted rf-small">O número é quantas medidas de acabamento batem com a nossa arte.</p>
        <div class="chip-row"><label class="lf-bool"><input type="checkbox" id="mk-light"${r.light ? ' checked' : ''}> Luz como na nossa arte</label><label class="lf-bool"><input type="checkbox" id="mk-snap"${r.snap ? ' checked' : ''}> Trocar para as cores</label>
          <select class="select" id="mk-pal2" aria-label="Cores"><option value="">nenhuma</option>${pal.map((p) => `<option value="${esc(p.key)}"${p.key === r.palette ? ' selected' : ''}>${esc(p.label)}</option>`).join('')}</select></div>` : ''}
      ${o ? `<div class="mk-one"><img id="mk-scene" src="/api/maker/scene?id=${r.id}&n=${o.n}&v=${stamp(r)}" alt="Como fica no mapa"><div>
          ${o.off.length ? `<p class="muted">Fora da nossa faixa: ${esc(o.off.join(', '))}.</p>` : '<p class="lf-ok-t">Todas as medidas estão na nossa faixa.</p>'}
          ${o.seam > 1.3 ? '<p class="lf-bad-t">A emenda aparece um pouco. Olhe a figura antes de guardar.</p>' : ''}
          ${r.kept[o.n] ? `<p class="lf-ok-t">Guardada como ${esc(r.kept[o.n])}.</p>` : `<label class="obj-f"><span>Nome em português</span><input class="input" id="mk-pt" maxlength="40" value="${esc(f.pt)}"></label><label class="obj-f"><span>Nome em inglês</span><input class="input" id="mk-en" maxlength="40" value="${esc(f.en)}"></label>
          ${AS[r.kind] ? `<label class="obj-f"><span>Como funciona</span><select class="select" id="mk-as">${AS[r.kind].map(([v, t]) => `<option value="${v}"${v === f.as ? ' selected' : ''}>${t}</option>`).join('')}</select></label>` : ''}
          ${r.kind === 'ground' ? `<label class="lf-bool"><input type="checkbox" id="mk-solid"${f.solid ? ' checked' : ''}> Ninguém pisa nele</label>` : ''}
          <button class="btn btn-primary" type="button" id="mk-keep">${flat ? 'Guardar peças e pincel' : 'Guardar no próximo par'}</button>`}
          <a class="btn-chip" href="/api/maker/picture?id=${r.id}&name=opt/${o.n}" download="${esc(r.kind)}_${o.n + 1}.png">Baixar PNG</a></div></div>` : ''}
      <details${has ? '' : ' open'}><summary>O pedido</summary>${r.ref ? `<p class="muted rf-small">Folha de estilo que vai junto:</p><img class="mk-ref" src="/api/maker/picture?id=${r.id}&name=ref" alt="Folha de estilo">` : '<p class="muted rf-small">Só o texto é enviado, nenhuma imagem.</p>'}
        <textarea class="textarea mono" id="mk-prompt" rows="10" maxlength="6000">${esc(st.said[r.id] === undefined ? r.prompt : st.said[r.id])}</textarea>
        ${st.view.key_ready ? '' : `<p class="lf-bad-t">Falta a chave do gerador. Defina <span class="mono">${esc(st.view.key_env)}</span> no ambiente do computador e abra a Forge de novo. A Forge não pede nem guarda a chave.</p>`}
        <div class="chip-row"><button class="btn ${has ? 'btn-secondary' : 'btn-primary'}" type="button" id="mk-send"${wait || !st.view.key_ready ? ' disabled' : ''}>${has ? 'Gerar outra resposta: 1 imagem' : 'Gerar: 1 imagem'}</button><button class="btn btn-secondary" type="button" id="mk-copy">Copiar o pedido</button><button class="btn btn-secondary" type="button" id="mk-take"${wait ? ' disabled' : ''}>Usar uma resposta que já tenho</button><input type="file" id="mk-file" class="hidden" accept="image/png,image/jpeg,image/webp"></div>
        <p class="muted rf-small">Cada imagem é cobrada na sua conta do gerador (${esc(r.model)}), mesmo quando não serve. ${r.sent ? `Já foram ${r.sent}.` : ''} Sem chave, copie o pedido, gere na página do Gemini e traga a imagem aqui.</p></details>`;
    const on = (id, ev, fn) => { const q = $(id); if (q) q[ev] = go(fn); }, keepForm = () => { st.form = { pt: $('mk-pt') ? $('mk-pt').value : '', en: $('mk-en') ? $('mk-en').value : '', as: $('mk-as') ? $('mk-as').value : f.as, solid: !!($('mk-solid') && $('mk-solid').checked) }; };
    el.querySelectorAll('[data-mo]').forEach((b) => { b.onclick = () => { keepForm(); st.pick = Number(b.dataset.mo); show(); }; });
    const again = async () => { keepForm(); const n = st.pick, run = await post('finish', { id: r.id, light: $('mk-light').checked, snap: $('mk-snap').checked, palette: $('mk-pal2').value }); st.turn++; if (st.run && st.run.id === r.id) { st.run = run; st.pick = n; show(); } };
    on('mk-light', 'onchange', again); on('mk-snap', 'onchange', again); on('mk-pal2', 'onchange', again);
    on('mk-drop', 'onclick', async () => { if (r.sent && !window.confirm(`Esta criação já usou ${r.sent} ${r.sent === 1 ? 'imagem' : 'imagens'}. Jogar fora mesmo assim?`)) return; await post('drop', { id: r.id }); delete st.said[r.id]; use(null); await open(); });
    $('mk-prompt').oninput = (ev) => { st.said[r.id] = ev.target.value; }; for (const k of ['pt', 'en', 'as', 'solid']) if ($(`mk-${k}`)) $(`mk-${k}`).addEventListener('input', keepForm);
    on('mk-copy', 'onclick', async () => { await navigator.clipboard.writeText($('mk-prompt').value); B().toast('Pedido copiado.'); });
    on('mk-take', 'onclick', () => $('mk-file').click()); on('mk-file', 'onchange', async (ev) => { if (ev.target.files[0]) await bring(r, ev.target.files[0]); });
    on('mk-send', 'onclick', () => send(r, $('mk-prompt').value)); on('mk-keep', 'onclick', () => { keepForm(); return keep(r, o); });
  }
  /** an answer made on the generator's own page */
  async function bring(r, file) {
    const png = await new Promise((yes, no) => { const q = new FileReader(); q.onload = () => yes(q.result); q.onerror = () => no(new Error('Não deu para ler o arquivo.')); q.readAsDataURL(file); }); await work(r, () => post('take', { id: r.id, png }));
  }
  /** a long step of a run: the page says so, and shows what came when the run is still open */
  async function work(r, fn) { st.wait = r.id; show(); try { await fn(); } finally { st.wait = ''; const mine = st.run && st.run.id === r.id; await open(); if (mine && st.run) { const form = st.form; use(st.run); st.form = form; draw(); } } }
  async function send(r, prompt) {
    if (!window.confirm('Enviar 1 imagem para o gerador? Isso é cobrado na sua conta.')) return;
    await work(r, async () => {
      let job = await post('send', { id: r.id, prompt, pay: 1 }); B().pollJobs();
      while (job.status === 'running' || job.status === 'pending') { await new Promise((q) => setTimeout(q, 1200)); job = (await B().api(`/api/jobs/${job.id}`)).data; if ($('mk-wait') && st.run && st.run.id === r.id) $('mk-wait').textContent = `${job.output || 'Gerando'}, ${Math.round(job.elapsed)} s.`; }
      if (job.status === 'failed') throw new Error(job.output || 'O gerador parou.'); if (st.said[r.id] === prompt) delete st.said[r.id]; // sent: the server has it now
    });
  }
  async function keep(r, o) {
    const f = st.form, got = await post('keep', { id: r.id, n: o.n, name: f.en, name_pt: f.pt, as: f.as, solid: f.solid }); if (got.library) await window.ForgeAtelier.learn(got.library);
    B().toast(got.brush ? `Guardado no par ${got.pair}, com o pincel ${got.brush} em Minhas, no mapa.` : `Guardado: ${got.key}, id ${got.id} no par ${got.pair}.`); st.form = {}; await B().refreshAll(); await open();
  }
  document.addEventListener('forge:undo', go(async () => { if (st.view && !box().classList.contains('hidden')) await open(); }));
  window.ForgeSpriteMaker = { open, take: (file) => go(() => { if (!st.run) throw new Error('Abra uma criação antes de trazer a resposta.'); return bring(st.run, file); })() };
})();
