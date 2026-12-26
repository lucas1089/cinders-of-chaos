/* Cinders Forge: the newest version of the Forge and the newest files of the game (O1184). */
(() => {
  'use strict';
  const B = () => window.ForgeBridge, $ = (id) => document.getElementById(id), esc = (s) => B().esc(String(s === undefined || s === null ? '' : s));
  const st = { s: null, job: null, timer: 0, closing: false };
  const HOUR = 3600000;
  const call = async (path, body) => { const { ok, data } = await B().api(path, { method: 'POST', body: body || {}, allowError: true }); if (!ok) throw new Error(data.error || 'Não deu certo.'); return data; };
  const guard = async (fn) => { try { await fn(); } catch (e) { B().toast(e.message, true); } };
  const day = (t) => { const d = new Date(typeof t === 'number' ? t * 1000 : t); return t && !Number.isNaN(d.getTime()) ? d.toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'short' }) : ''; };
  const busy = () => !!st.job && st.job.status === 'running';
  const hasNew = () => !!st.s && (st.s.forge.behind > 0 || !!st.s.files.new);

  async function load(fresh) { st.s = (await B().api(`/api/sync/state${fresh ? '?fresh=1' : ''}`)).data; mark(); }
  function mark() {
    const b = $('btn-sync'), news = hasNew();
    b.classList.toggle('btn-primary', news); b.classList.toggle('btn-secondary', !news);
    b.textContent = news ? '⟳ Novo' : '⟳';
  }
  function jobBox() {
    const j = st.job; if (!j) return '';
    return `<div class="play-job ${esc(j.status)}">${busy() ? `<progress max="100" value="${j.progress}"></progress>` : ''}<span>${esc(j.output)}</span>${busy() ? '<button type="button" class="btn btn-ghost" data-sync="cancel">Parar</button>' : ''}</div>`;
  }
  function forgeBox() {
    const f = st.s.forge, off = busy() ? ' disabled' : '';
    if (!f.git) return '<p class="muted">Esta pasta não é uma cópia do git, então a Forge não se atualiza sozinha. Baixe o projeto com git clone.</p>';
    const news = f.news.length ? `<ul>${f.news.map((n) => `<li>${esc(n)}</li>`).join('')}</ul>` : '';
    return `<p>${f.behind ? `<span class="badge badge-warn">${f.behind} mudança(s) nova(s)</span>` : '<span class="badge">na versão mais nova</span>'} <span class="muted">versão ${esc(f.commit)}, de ${esc(day(f.at))}</span></p>
      ${news}
      <label class="pub-gen"><input type="checkbox" id="sync-auto"${st.s.auto ? ' checked' : ''}${off}> Atualizar sozinha ao abrir</label>
      ${f.on_main ? '' : `<p class="muted">Você está no ramo ${esc(f.branch)}, com mudanças suas. Aqui ela só atualiza quando você pede.</p>`}
      ${f.behind ? `<div class="play-row"><button type="button" class="btn btn-secondary" data-sync="code"${off}>Atualizar só a Forge</button></div>` : ''}`;
  }
  function filesBox() {
    const f = st.s.files, off = busy() ? ' disabled' : '';
    const now = f.have ? `<span class="badge">pacote ${f.have}, de ${esc(day(f.at))}</span>` : f.own ? '<span class="badge">pastas suas</span>' : '<span class="badge badge-warn">faltam os arquivos do jogo</span>';
    return `<p>${now}${f.new ? ` <span class="badge badge-warn">pacote ${f.new.n} disponível, ${esc(f.new.size)}</span>` : ''}</p>
      <p class="muted">Mapa, itens, monstros, NPCs, montarias e o par de sprites, do pacote mais novo do GitHub. Um mapa que você abriu no editor não muda.</p>
      <div class="play-row">${f.new ? `<button type="button" class="btn btn-secondary" data-sync="files"${off}>Baixar só os arquivos</button>` : ''}
      ${f.back ? `<button type="button" class="btn btn-ghost" data-sync="back"${off}>Voltar às pastas de antes</button>` : ''}</div>`;
  }
  function toolsBox() {
    const miss = st.s.tools.filter((t) => !t.have);
    if (!miss.length) return '<p><span class="badge">todos os programas estão aqui</span></p>';
    return `<table class="data-table"><tbody>${miss.map((t) => `<tr><td><strong>${esc(t.name)}</strong></td><td>${esc(t.use)}</td><td class="mono">${esc(t.how)}</td></tr>`).join('')}</tbody></table>`;
  }
  function draw() {
    const s = st.s, el = $('sync-body'); if (!s) return;
    if (st.closing) { el.innerHTML = '<p>Reabrindo a Forge com a versão nova. Esta página volta sozinha.</p>'; return; }
    el.innerHTML = `
      <div class="play-row"><button type="button" class="btn btn-primary" data-sync="all"${busy() || !hasNew() ? ' disabled' : ''}>Buscar tudo</button>
        <button type="button" class="btn btn-ghost" data-sync="look"${busy() ? ' disabled' : ''}>Procurar de novo</button><span class="muted">visto em ${esc(day(s.checked))}</span></div>
      ${s.errors.map((e) => `<p class="badge badge-warn">${esc(e)}</p>`).join('')}
      ${jobBox()}
      <h3>Forge</h3>${forgeBox()}
      <h3>Arquivos do jogo</h3>${filesBox()}
      <h3>Programas que faltam</h3>${toolsBox()}`;
    el.querySelectorAll('[data-sync]').forEach((b) => { b.onclick = () => guard(() => ACT[b.dataset.sync]()); });
    const auto = $('sync-auto'); if (auto) auto.onchange = () => guard(async () => { await call('/api/config', { auto_update: auto.checked }); st.s.auto = auto.checked; });
  }
  async function go(what) {
    const open = B().unsaved();
    if (what !== 'files' && open.length) throw new Error('Grave ou desfaça o que está aberto antes de atualizar a Forge.');
    st.job = await call('/api/sync/run', { what }); draw(); loop();
  }
  const ACT = {
    all: () => go(st.s.files.new ? (st.s.forge.behind ? 'all' : 'files') : 'code'), code: () => go('code'), files: () => go('files'),
    async look() { $('sync-body').querySelectorAll('button').forEach((b) => { b.disabled = true; }); try { await load(true); } finally { draw(); } },
    async back() { st.s = await call('/api/sync/back'); await B().refreshAll(); mark(); draw(); },
    async cancel() { await call(`/api/jobs/${st.job.id}/cancel`); },
  };
  async function again() {
    if (B().unsaved().length) { B().toast('Versão nova pronta. Grave o que está aberto, depois feche e abra a Forge.', true); return; }
    const { boot } = await call('/api/sync/restart');
    st.closing = true; draw();
    for (let i = 0; i < 120; i += 1) {
      await new Promise((r) => { setTimeout(r, 1000); });
      try {
        const r = await fetch('/api/sync/boot', { cache: 'no-store' });
        if (r.ok && (await r.json()).boot !== boot) { window.location.reload(); return; }
      } catch (e) { /* between the two programs */ }
    }
    st.closing = false; throw new Error('A Forge não voltou. Abra de novo pelo atalho de sempre.');
  }
  function loop() {
    clearTimeout(st.timer);
    st.timer = setTimeout(() => guard(async () => {
      st.job = (await B().api(`/api/jobs/${st.job.id}`)).data;
      if (busy()) { draw(); loop(); return; }
      const r = st.job.result || {};
      await load(); draw();
      if (r.files) await B().refreshAll();
      if (r.restart && st.job.status === 'passed') await again();
    }), 700);
  }
  async function open() { if (!busy()) st.job = null; $('sync-body').innerHTML = '<p>Procurando o que há de novo.</p>'; B().openModal('modal-sync'); await load(); draw(); }
  $('btn-sync').onclick = () => guard(open);
  setTimeout(() => load().catch(() => {}), 4000);
  setInterval(() => { if (!busy() && !st.closing) load(true).catch(() => {}); }, HOUR);
  window.ForgeSync = { open };
})();
