/* Cinders Forge — Phase 7: Credits, Audio & QA, Packaging (dry-run), Client & Site, Configs Lua & Admin Ref. */
(() => {
  'use strict';

  const B = () => window.ForgeBridge;
  const $ = (id) => document.getElementById(id);

  const st = {
    booted: false,
    sub: 'credits',
    data: null,
    creditQ: '',
    modFilter: 'all',
    modQ: '',
    cfgQ: '',
    cfgDoc: null,
    cfgFind: '',
    adminQ: '',
    lastJobId: null,
    pollTimer: null,
  };

  async function activate(subview) {
    if (!st.booted) { bind(); st.booted = true; }
    if (subview) st.sub = subview;
    if (!st.data) await loadOverview();
    renderSubtabs();
    renderBody();
  }

  async function loadOverview() {
    const { data } = await B().api('/api/ops/overview');
    st.data = data;
    const sum = $('ops-summary');
    if (sum) {
      sum.textContent = `${data.credits.entries_count} créditos · ${data.client_summary.modules} módulos · ${data.website_plugins.length} plugins site · ${data.configs_total} configs · ${data.admin_actions.length} ações admin`;
    }
  }

  async function runWhitelistedJob(jobKey, targetOutId) {
    const { ok, data } = await B().api('/api/ops/run', { method: 'POST', body: { job_key: jobKey }, allowError: true });
    if (!ok) { B().toast(data.error || 'Erro ao iniciar job.', true); return; }
    B().toast(`Job iniciado: ${data.label}`);
    B().pollJobs();
    if (st.pollTimer) clearInterval(st.pollTimer);
    st.lastJobId = data.id;
    const outEl = $(targetOutId || 'ops-job-out');
    if (outEl) outEl.textContent = `Executando ${data.label}...`;
    st.pollTimer = setInterval(async () => {
      const { ok: jok, data: jd } = await B().api(`/api/jobs/${data.id}`, { allowError: true });
      if (!jok) return;
      const el = $(targetOutId || 'ops-job-out');
      if (el) {
        el.textContent = `[${jd.status.toUpperCase()}] ${jd.label}\n${jd.output || ''}`;
      }
      if (jd.status !== 'running') {
        clearInterval(st.pollTimer);
        st.pollTimer = null;
        B().toast(`${jd.label}: ${jd.status}`, jd.status === 'failed');
      }
    }, 600);
  }

  function renderSubtabs() {
    const tabs = [
      ['credits', 'Créditos'],
      ['audio_qa', 'Áudio & QA'],
      ['packaging', 'Empacotamento'],
      ['client_site', 'Cliente & Site'],
      ['configs', 'Configs Lua'],
      ['admin', 'Admin Ref'],
    ];
    const el = $('ops-subtabs');
    if (!el) return;
    el.innerHTML = tabs.map(([id, lbl]) =>
      `<button class="btn-chip ${st.sub === id ? 'active' : ''}" data-opsub="${id}" type="button">${lbl}</button>`
    ).join('');
    el.querySelectorAll('[data-opsub]').forEach((b) => {
      b.addEventListener('click', () => {
        st.sub = b.dataset.opsub;
        renderSubtabs();
        renderBody();
      });
    });
  }

  function renderCredits() {
    const cr = st.data.credits;
    const q = st.creditQ.trim().toLowerCase();
    const genHtml = (cr.generated_files || []).map((g) =>
      `<span class="badge ${g.exists ? 'badge-ok' : 'badge-err'} mono">${g.exists ? '✓' : '✗'} ${B().esc(g.path)}</span>`
    ).join(' ');
    const btnsHtml = (cr.jobs || []).map((j) =>
      `<button class="btn btn-secondary btn-sm" data-opsjob="${j.key}" type="button" title="${B().esc(j.desc)}">${B().esc(j.label)}</button>`
    ).join(' ');
    let secHtml = '';
    for (const sec of (cr.sections || [])) {
      const entries = (sec.entries || []).filter((e) => {
        if (!q) return true;
        return `${e.name} ${e.author} ${e.licence} ${e.use} ${e.source}`.toLowerCase().includes(q);
      });
      if (!entries.length) continue;
      const rows = entries.map((e) => `
        <div class="credit-row">
          <div class="credit-head">
            <strong>${B().esc(e.name)}</strong>
            ${e.author ? `<span class="muted">· ${B().esc(e.author)}</span>` : ''}
            ${e.licence ? `<span class="badge">${B().esc(e.licence)}</span>` : ''}
            ${e.soon ? `<span class="badge">em breve</span>` : ''}
            ${e.source ? `<button class="btn btn-ghost btn-xs" data-copy-txt="${B().esc(e.source)}" type="button">Copiar fonte</button>` : ''}
          </div>
          ${e.use ? `<div class="muted" style="font-size:12px">${B().esc(e.use)}</div>` : ''}
          ${e.credit ? `<div class="mono" style="font-size:11px;color:var(--accent)">Crédito: ${B().esc(e.credit)}</div>` : ''}
        </div>`).join('');
      secHtml += `<div class="card"><div class="card-title">${B().esc(sec.pt || sec.title)} (${entries.length})</div>${rows}</div>`;
    }
    return `
      <div class="ops-toolbar">
        <input id="ops-credit-q" class="input" type="search" placeholder="🔎 buscar crédito, autor, licença..." value="${B().esc(st.creditQ)}">
        <div class="ops-btn-row">${btnsHtml}</div>
      </div>
      <div class="ops-gen-row">${genHtml}</div>
      <pre id="ops-job-out" class="ops-log mono">Clique em check_credits.py ou gen_credits.py --check para validar docs/CREDITS.md.</pre>
      <div class="ops-stack">${secHtml || '<div class="muted">Nenhum crédito encontrado.</div>'}</div>`;
  }

  function renderAudioQa() {
    const audioJobs = (st.data.jobs.audio || []).map((j) =>
      `<button class="btn btn-secondary btn-sm" data-opsjob="${j.key}" type="button">${B().esc(j.label)}</button>`
    ).join(' ');
    const qaJobs = (st.data.jobs.qa || []).map((j) =>
      `<button class="btn btn-secondary btn-sm" data-opsjob="${j.key}" type="button">${B().esc(j.label)}</button>`
    ).join(' ');
    const audioRows = (st.data.audio_scripts || []).map((s) =>
      `<tr><td class="mono">${B().esc(s.name)}</td><td>${B().esc(s.desc)}</td><td><span class="badge ${s.exists ? 'badge-ok' : ''}">${s.exists ? 'ok' : 'ausente'}</span></td></tr>`
    ).join('');
    const qaRows = (st.data.qa_catalog || []).map((s) =>
      `<tr>
        <td class="mono">${B().esc(s.path)}</td>
        <td>${B().esc(s.desc)}</td>
        <td><button class="btn btn-ghost btn-xs" data-copy-txt="${B().esc(s.cmd)}" type="button">Copiar</button></td>
      </tr>`
    ).join('');
    return `
      <div class="card">
        <div class="card-title">Áudio — validações e testes locais</div>
        <div class="ops-btn-row">${audioJobs}</div>
      </div>
      <div class="card">
        <div class="card-title">QA e CI — checagens em 1 clique</div>
        <div class="ops-btn-row">${qaJobs}</div>
      </div>
      <pre id="ops-job-out" class="ops-log mono">Saída do último job aparecerá aqui.</pre>
      <div class="ops-grid-2">
        <div class="card"><div class="card-title">Pipeline de áudio (client/tools/)</div>
          <table class="data-table"><thead><tr><th>Script</th><th>Função</th><th>Status</th></tr></thead><tbody>${audioRows}</tbody></table>
        </div>
        <div class="card"><div class="card-title">Tours, vídeos e saúde (terminal)</div>
          <table class="data-table"><thead><tr><th>Arquivo</th><th>Descrição</th><th>Cmd</th></tr></thead><tbody>${qaRows}</tbody></table>
        </div>
      </div>`;
  }

  function renderPackaging() {
    const pkJobs = (st.data.jobs.packaging || []).map((j) =>
      `<button class="btn btn-secondary btn-sm" data-opsjob="${j.key}" type="button">${B().esc(j.label)}</button>`
    ).join(' ');
    const rows = (st.data.packaging_tools || []).map((t) =>
      `<tr>
        <td class="mono">${B().esc(t.path)}</td>
        <td>${B().esc(t.desc)}</td>
        <td class="mono" style="font-size:11px">${B().esc(t.cmd)}</td>
        <td><button class="btn btn-ghost btn-xs" data-copy-txt="${B().esc(t.cmd)}" type="button">Copiar</button></td>
      </tr>`
    ).join('');
    return `
      <div class="card">
        <div class="card-title">Empacotamento do cliente (somente local / dry-run)</div>
        <p class="muted" style="font-size:12px">Nenhum deploy ou publicação roda pela Forge. Use apenas pré-checagens e testes descartáveis.</p>
        <div class="ops-btn-row">${pkJobs}</div>
      </div>
      <pre id="ops-job-out" class="ops-log mono">Clique em encrypt_pair.py selftest para validar cifragem em memória.</pre>
      <div class="card">
        <div class="card-title">Ferramentas de pacote</div>
        <table class="data-table"><thead><tr><th>Script</th><th>Função</th><th>Exemplo seguro</th><th></th></tr></thead><tbody>${rows}</tbody></table>
      </div>`;
  }

  function renderClientSite() {
    const cs = st.data.client_summary;
    const q = st.modQ.trim().toLowerCase();
    const mods = (st.data.client_modules || []).filter((m) => {
      if (st.modFilter === 'missing' && m.missing_pt === 0) return false;
      if (q && !m.name.toLowerCase().includes(q)) return false;
      return true;
    });
    const mRows = mods.slice(0, 120).map((m) => `
      <tr>
        <td class="mono">${B().esc(m.name)}</td>
        <td class="mono">${m.lua}</td>
        <td class="mono">${m.otui}</td>
        <td class="mono">${m.tr_keys}</td>
        <td><span class="badge ${m.missing_pt > 0 ? 'badge-warn' : 'badge-ok'} mono">${m.missing_pt > 0 ? m.missing_pt + ' faltando' : '100%'}</span></td>
      </tr>`).join('');
    const wRows = (st.data.website_plugins || []).map((w) => `
      <tr>
        <td class="mono">${B().esc(w.name)}</td>
        <td class="mono">${w.files}</td>
        <td class="mono">${w.php}</td>
        <td class="mono">${w.tests}</td>
      </tr>`).join('');
    return `
      <div class="ops-toolbar">
        <input id="ops-mod-q" class="input" type="search" placeholder="🔎 buscar módulo do cliente..." value="${B().esc(st.modQ)}">
        <button class="btn-chip ${st.modFilter === 'missing' ? 'active' : ''}" id="btn-ops-mod-miss" type="button">Só faltando pt-BR (${cs.missing_modules})</button>
        <button class="btn btn-secondary btn-sm" id="btn-ops-run-cs-ci" type="button">Checar módulos e locales</button>
      </div>
      <div class="ops-grid-2">
        <div class="card">
          <div class="card-title">Módulos do cliente (${mods.length}/${cs.modules} · ${cs.tr_keys} chaves tr())</div>
          <table class="data-table"><thead><tr><th>Módulo</th><th>Lua</th><th>OTUI</th><th>tr()</th><th>pt-BR</th></tr></thead><tbody>${mRows}</tbody></table>
        </div>
        <div class="card">
          <div class="card-title">Site (website/overlay/plugins/chaos/ · ${st.data.website_plugins.length})</div>
          <table class="data-table"><thead><tr><th>Plugin</th><th>Arq</th><th>PHP</th><th>Testes</th></tr></thead><tbody>${wRows}</tbody></table>
        </div>
      </div>`;
  }

  function renderConfigs() {
    const q = st.cfgQ.trim().toLowerCase();
    const list = (st.data.configs || []).filter((c) => !q || c.name.toLowerCase().includes(q));
    const listHtml = list.map((c) => `
      <button class="monster-row ${st.cfgDoc && st.cfgDoc.name === c.name ? 'active' : ''}" data-cfgname="${B().esc(c.name)}" type="button">
        <div class="mr-top"><span class="mr-name mono" style="font-size:12px">${B().esc(c.name)}</span></div>
        <div class="mr-sub muted">${c.lines} linhas${c.model_hint ? ' · modelo' : ''}</div>
      </button>`).join('');
    const d = st.cfgDoc;
    const detHtml = !d ? '<div class="empty-state">Selecione um arquivo *_config.lua à esquerda.</div>' : `
        <div class="card lf-card">
          <div class="card-title">${B().esc(d.data.rel_path)}</div>
          ${d.data.about ? `<details class="lf-about"><summary class="muted">O que é este arquivo</summary><p class="muted">${B().esc(d.data.about)}</p></details>` : ''}
          <input id="ops-cfg-find" class="input" type="search" placeholder="🔎 buscar um valor por nome, texto ou número" value="${B().esc(st.cfgFind)}">
          <div id="ops-cfg-form" class="lf"></div>
          <div id="ops-cfg-bar"></div>
          <div id="ops-cfg-out"></div>
        </div>`;
    return `
      <div class="ops-cfg-split">
        <div class="card">
          <input id="ops-cfg-q" class="input" type="search" placeholder="🔎 buscar *_config.lua..." value="${B().esc(st.cfgQ)}" style="margin-bottom:8px">
          <div class="ops-cfg-list">${listHtml}</div>
        </div>
        <div class="ops-stack">${detHtml}</div>
      </div>`;
  }

  function renderAdminRef() {
    const q = st.adminQ.trim().toLowerCase();
    const rows = (st.data.admin_actions || []).filter((a) =>
      !q || `${a.title} ${a.app_path} ${a.terminal_cmd}`.toLowerCase().includes(q)
    ).map((a) => `
      <tr>
        <td><strong>${B().esc(a.title)}</strong></td>
        <td>${B().esc(a.app_path)}</td>
        <td class="mono" style="font-size:11px">${B().esc(a.terminal_cmd)}</td>
        <td>${a.terminal_cmd && a.terminal_cmd !== '—' ? `<button class="btn btn-ghost btn-xs" data-copy-txt="${B().esc(a.terminal_cmd)}" type="button">Copiar</button>` : ''}</td>
      </tr>`).join('');
    return `
      <div class="card">
        <div class="card-title">Referência Cinders Admin (somente leitura · sem conexão VPS)</div>
        <p class="muted" style="font-size:12px">A Forge nunca fala com a VPS. Ordem oficial: primeiro o caminho no app Android (aba &gt; cartão &gt; botão), depois o comando alternativo em <code>chaos-ctl.sh</code>.</p>
        <input id="ops-admin-q" class="input" type="search" placeholder="🔎 buscar ação admin ou comando chaos-ctl..." value="${B().esc(st.adminQ)}">
      </div>
      <div class="card">
        <table class="data-table">
          <thead><tr><th>Ação</th><th>App Admin (preferido)</th><th>Terminal (alternativa)</th><th></th></tr></thead>
          <tbody>${rows || '<tr><td colspan="4" class="muted">Nenhuma ação encontrada.</td></tr>'}</tbody>
        </table>
      </div>`;
  }

  function wireConfig(doc) {
    const form = $('ops-cfg-form'), find = $('ops-cfg-find');
    let paint = () => {};
    const draw = () => window.ForgeLua.draw(form, doc, { q: st.cfgFind, onChange: () => paint() });
    draw();
    paint = window.ForgeLua.wire(doc, { bar: $('ops-cfg-bar'), out: $('ops-cfg-out'), redraw: draw, saved: draw });
    find.addEventListener('input', () => { st.cfgFind = find.value; draw(); });
  }
  // a taken back file is read again
  window.ForgeBridge.page({ tab: 'credits', dirty: () => st.cfgDoc.dirty, loaded: () => st.cfgDoc, now: true, reload: async () => {
    try { st.cfgDoc = await window.ForgeLua.open(st.cfgDoc.name); if (st.sub === 'configs') renderBody(); } catch (_) { st.cfgDoc = null; }
  } });

  function renderBody() {
    const el = $('ops-body');
    if (!el || !st.data) return;
    if (st.sub === 'credits') el.innerHTML = renderCredits();
    else if (st.sub === 'audio_qa') el.innerHTML = renderAudioQa();
    else if (st.sub === 'packaging') el.innerHTML = renderPackaging();
    else if (st.sub === 'client_site') el.innerHTML = renderClientSite();
    else if (st.sub === 'configs') el.innerHTML = renderConfigs();
    else if (st.sub === 'admin') el.innerHTML = renderAdminRef();

    el.querySelectorAll('[data-opsjob]').forEach((b) => {
      b.addEventListener('click', () => runWhitelistedJob(b.dataset.opsjob));
    });
    el.querySelectorAll('[data-copy-txt]').forEach((b) => {
      b.addEventListener('click', () => {
        if (navigator.clipboard) navigator.clipboard.writeText(b.dataset.copyTxt).catch(() => {});
        B().toast('Copiado.');
      });
    });
    const cq = $('ops-credit-q');
    if (cq) cq.addEventListener('input', (e) => { st.creditQ = e.target.value; renderBody(); const x = $('ops-credit-q'); if (x) { x.focus(); x.setSelectionRange(x.value.length, x.value.length); } });
    const mq = $('ops-mod-q');
    if (mq) mq.addEventListener('input', (e) => { st.modQ = e.target.value; renderBody(); const x = $('ops-mod-q'); if (x) { x.focus(); x.setSelectionRange(x.value.length, x.value.length); } });
    const mm = $('btn-ops-mod-miss');
    if (mm) mm.addEventListener('click', () => { st.modFilter = st.modFilter === 'missing' ? 'all' : 'missing'; renderBody(); });
    const csCi = $('btn-ops-run-cs-ci');
    if (csCi) csCi.addEventListener('click', async () => {
      await B().api('/api/checks/run', { method: 'POST', body: { target: 'client_site' } });
      B().toast('Checagens do cliente iniciadas.');
      B().pollJobs();
    });
    const fq = $('ops-cfg-q');
    if (fq) fq.addEventListener('input', (e) => { st.cfgQ = e.target.value; renderBody(); const x = $('ops-cfg-q'); if (x) { x.focus(); x.setSelectionRange(x.value.length, x.value.length); } });
    el.querySelectorAll('[data-cfgname]').forEach((b) => {
      b.addEventListener('click', async () => {
        if (st.cfgDoc && st.cfgDoc.dirty && !window.confirm('Há mudanças não gravadas neste arquivo. Descartar?')) return;
        try { st.cfgDoc = await window.ForgeLua.open(b.dataset.cfgname); st.cfgFind = ''; renderBody(); } catch (e) { B().toast(e.message, true); }
      });
    });
    if ($('ops-cfg-form') && st.cfgDoc) wireConfig(st.cfgDoc);
    const aq = $('ops-admin-q');
    if (aq) aq.addEventListener('input', (e) => { st.adminQ = e.target.value; renderBody(); const x = $('ops-admin-q'); if (x) { x.focus(); x.setSelectionRange(x.value.length, x.value.length); } });
  }

  function bind() {
    // Subview buttons are bound dynamically in renderSubtabs/renderBody.
  }

  /** a config opened in its form, from another tab */
  async function openConfig(name) { await activate('configs'); if (st.cfgDoc && st.cfgDoc.dirty && !window.confirm('Há mudanças não gravadas neste arquivo. Descartar?')) return; st.cfgDoc = await window.ForgeLua.open(name); st.cfgFind = ''; st.cfgQ = name; renderBody(); }
  window.ForgeOps = { activate, openConfig };
})();
