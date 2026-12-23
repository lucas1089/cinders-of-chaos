/* Cinders Forge: publish what changed (O1077). Files in plain words, the checks that fit, commit, push and the pull request. */
(() => {
  'use strict';
  const B = () => window.ForgeBridge, $ = (id) => document.getElementById(id), esc = (s) => B().esc(String(s === undefined || s === null ? '' : s));
  const KIND = { new: 'novo', changed: 'mudado', removed: 'removido', conflict: 'conflito' };
  const PR = { open: 'aberto', merged: 'já entrou no jogo', closed: 'fechado' };
  const st = { s: null, off: new Set(), title: '', body: '', touched: false, gen: true, job: null, timer: 0, open: null, diff: null };
  const picked = () => st.s.files.filter((f) => !f.stop && !st.off.has(f.path));
  const call = async (path, body) => { const { ok, data } = await B().api(path, { method: 'POST', body: body || {}, allowError: true }); if (!ok) throw new Error(data.error || 'Não deu certo.'); return data; };
  const guard = async (fn) => { try { await fn(); } catch (e) { B().toast(e.message, true); } };

  async function load() {
    st.s = (await B().api('/api/publish/state')).data;
    if (!st.touched) { st.title = st.s.files.length ? st.s.suggest.title : ''; st.body = st.s.suggest.body; }
  }
  function prBox() {
    const p = st.s.pr; if (!p) return '';
    const c = p.checks, line = !c ? '' : c.bad.length ? `${c.bad.length} checagem(ns) com erro: ${c.bad.slice(0, 5).map((q) => `<a href="${esc(q.url)}" target="_blank" rel="noopener">${esc(q.name)}</a>`).join(', ')}` : c.running ? `${c.total - c.running} de ${c.total} checagens prontas, sem erro até aqui` : `todas as ${c.total} checagens passaram`;
    return `<div class="play-job ${c && c.bad.length ? 'failed' : ''}"><span><a href="${esc(p.url)}" target="_blank" rel="noopener">PR #${p.number}</a>: ${esc(p.title)} <span class="badge">${p.draft && p.state === 'open' ? 'rascunho' : PR[p.state]}</span><br><span class="muted">${line}</span></span></div>`;
  }
  function jobBox() {
    const j = st.job; if (!j) return ''; const busy = j.status === 'running', r = j.result || {};
    const steps = j.steps.slice().sort((a, b) => (a.status === 'failed' ? 0 : 1) - (b.status === 'failed' ? 0 : 1));
    return `<div class="play-job ${esc(j.status)}">${busy ? `<progress max="100" value="${j.progress}"></progress>` : ''}<span>${esc(j.output)}</span>${r.url ? `<a class="btn btn-primary" href="${esc(r.url)}" target="_blank" rel="noopener">${r.number ? `Abrir o PR #${r.number}` : 'Criar o PR no GitHub'}</a>` : ''}${busy ? '<button type="button" class="btn btn-ghost" data-pub="cancel">Cancelar</button>' : ''}</div>
      ${steps.length ? `<details${j.status === 'failed' ? ' open' : ''}><summary>${steps.length} checagens${steps.some((q) => q.status === 'failed') ? `, ${steps.filter((q) => q.status === 'failed').length} com erro` : ''}</summary>${steps.map((q) => `<details class="ci-step ${esc(q.status)}"${q.status === 'failed' ? ' open' : ''}><summary>${esc({ passed: 'passou', failed: 'erro', skipped: 'pulada' }[q.status])}: ${esc(q.label)}</summary><pre>${esc(q.output || 'sem saída')}</pre></details>`).join('')}</details>` : ''}`;
  }
  function draw() {
    const s = st.s, el = $('publish-body'); if (!s) return; const busy = st.job && st.job.status === 'running', n = picked().length, groups = {};
    s.files.forEach((f) => { (groups[f.label] = groups[f.label] || []).push(f); });
    const can = n || (!s.on_main && s.unsent);
    el.innerHTML = `
      <div class="play-top"><span class="badge">${s.on_main ? 'cria um ramo novo' : `ramo ${esc(s.branch)}`}</span>${s.behind ? `<span class="badge badge-warn">${s.behind} mudança(s) nova(s) no projeto</span>` : ''}${s.unsent && !s.on_main ? `<span class="badge">${s.unsent} commit(s) para enviar</span>` : ''}
        <button type="button" class="btn btn-ghost" data-pub="update"${busy ? ' disabled' : ''}>Atualizar com a versão mais nova</button></div>
      ${prBox()}
      ${s.files.length ? `<div class="pub-files">${Object.entries(groups).map(([g, list]) => `<fieldset><legend><label><input type="checkbox" data-pubg="${esc(g)}"${list.every((f) => f.stop || !st.off.has(f.path)) ? ' checked' : ''}${busy ? ' disabled' : ''}> ${esc(g)} <span class="muted">${list.length}</span></label></legend>
        ${list.map((f) => `<div class="pub-row"><label><input type="checkbox" data-pubf="${esc(f.path)}"${!f.stop && !st.off.has(f.path) ? ' checked' : ''}${f.stop || busy ? ' disabled' : ''}> <span class="pub-k ${f.kind}">${KIND[f.kind]}</span> <span class="mono">${esc(f.path)}</span></label><button type="button" class="btn-chip" data-pubd="${esc(f.path)}">${st.open === f.path ? 'Fechar' : 'Ver'}</button>${f.stop || f.warn ? `<div class="${f.stop ? 'field-error' : 'muted'}">${esc(f.stop || f.warn)}</div>` : ''}${st.open === f.path && st.diff ? `${st.diff.note ? `<div class="muted">${esc(st.diff.note)}</div>` : ''}<pre class="diff-view pub-diff">${B().renderDiffHtml(st.diff.diff)}</pre>` : ''}</div>`).join('')}</fieldset>`).join('')}</div>` : '<p class="muted">Nada mudou desde a última publicação.</p>'}
      ${can ? `<label class="field"><span>Título</span><input id="pub-title" class="input" maxlength="120" value="${esc(st.title)}"${busy ? ' disabled' : ''}></label>
        <label class="field"><span>O que mudou e por quê</span><textarea id="pub-text" class="input" rows="5"${busy ? ' disabled' : ''}>${esc(st.body)}</textarea></label>
        <label class="pub-gen"><input type="checkbox" id="pub-gen"${st.gen ? ' checked' : ''}${busy ? ' disabled' : ''}> Atualizar antes os arquivos gerados, como o Codex e a lista de magias</label>
        <div class="play-row"><button type="button" class="btn btn-primary" data-pub="go"${busy ? ' disabled' : ''}>Checar e publicar</button>${n ? `<button type="button" class="btn btn-secondary" data-pub="local"${busy ? ' disabled' : ''}>Só guardar neste computador</button>` : ''}</div>
        <p class="muted">Publicar abre um pedido de mudança em rascunho no GitHub. O jogo só muda depois que ele é aceito e o servidor é atualizado.${s.gh ? '' : ' Sem o programa gh, o último passo é um clique na página do GitHub.'}</p>` : ''}
      ${jobBox()}`;
    bind(el);
  }
  function bind(el) {
    const on = (id, ev, fn) => { const q = $(id); if (q) q[ev] = () => fn(q); };
    on('pub-title', 'oninput', (q) => { st.title = q.value; st.touched = true; }); on('pub-text', 'oninput', (q) => { st.body = q.value; st.touched = true; }); on('pub-gen', 'onchange', (q) => { st.gen = q.checked; });
    el.querySelectorAll('[data-pubf]').forEach((c) => { c.onchange = () => { st.off[c.checked ? 'delete' : 'add'](c.dataset.pubf); draw(); }; });
    el.querySelectorAll('[data-pubg]').forEach((c) => { c.onchange = () => { st.s.files.filter((f) => f.label === c.dataset.pubg).forEach((f) => st.off[c.checked ? 'delete' : 'add'](f.path)); draw(); }; });
    el.querySelectorAll('[data-pubd]').forEach((b) => { b.onclick = () => guard(async () => { const p = b.dataset.pubd; if (st.open === p) st.open = null; else { st.diff = (await B().api(`/api/publish/diff?path=${encodeURIComponent(p)}`)).data; st.open = p; } draw(); }); });
    el.querySelectorAll('[data-pub]').forEach((b) => { b.onclick = () => guard(() => ACT[b.dataset.pub]()); });
  }
  const start = async (send) => {
    if (B().state.dirty && !confirm('Há mudanças que você ainda não gravou. Elas não vão junto. Continuar?')) return;
    st.job = await call('/api/publish/go', { title: st.title, body: st.body, files: picked().map((f) => f.path), generate: st.gen, send }); draw(); loop();
  };
  const ACT = {
    go: () => start(true), local: () => start(false),
    async update() { st.job = await call('/api/publish/update'); draw(); loop(); },
    async cancel() { await call(`/api/jobs/${st.job.id}/cancel`); },
  };
  const askPr = async () => { const { ok, data } = await B().api('/api/publish/pr', { allowError: true }); if (ok && st.s) st.s.pr = data.pr; };
  function loop() {
    clearTimeout(st.timer);
    if ($('modal-publish').classList.contains('hidden')) return;
    const busy = st.job && st.job.status === 'running';
    st.timer = setTimeout(async () => {
      try {
        const typing = /INPUT|TEXTAREA/.test((document.activeElement || {}).tagName || '') && document.activeElement.closest('#publish-body');
        if (busy) {
          st.job = (await B().api(`/api/jobs/${st.job.id}`)).data;
          if (st.job.status !== 'running') { if (st.job.status === 'passed') { st.touched = false; st.off.clear(); st.open = null; } await load(); await B().refreshAll(); }
          draw();
        } else { await askPr(); if (!typing) draw(); }
      } catch (e) { /* the Forge is closing */ }
      loop();
    }, busy ? 700 : 20000);
  }
  /** given: {title, body} of a maker that just saved */
  async function open(given) { st.open = null; if (given && given.title) { st.title = given.title; st.body = given.body || ''; st.touched = true; } if (st.job && st.job.status !== 'running') st.job = null; await load(); B().openModal('modal-publish'); draw(); loop(); askPr().then(() => { if (!/INPUT|TEXTAREA/.test((document.activeElement || {}).tagName || '')) draw(); }); }
  $('btn-commit').onclick = () => guard(() => open());
  window.ForgePublish = { open };
})();
