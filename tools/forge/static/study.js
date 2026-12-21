(() => {
  'use strict';

  const B = () => window.ForgeBridge;
  const $ = (id) => document.getElementById(id);

  const st = {
    booted: false,
    domains: [],
    activeDomain: 'maps',
    data: null,
    jobPoll: null,
  };

  async function activate(domainOpt) {
    if (!st.booted) {
      bind();
      st.booted = true;
    }
    if (domainOpt) st.activeDomain = domainOpt;
    await loadOverview();
    await loadDomain(st.activeDomain, false);
  }

  async function reload() {
    if (!st.booted) return;
    await loadOverview();
    await loadDomain(st.activeDomain, true);
  }

  async function loadOverview() {
    try {
      const { data } = await B().api('/api/study/overview');
      st.domains = data.domains || [];
      renderDomainTabs();
    } catch (e) {
      B().toast(`Estudar: ${e.message}`, true);
    }
  }

  function renderDomainTabs() {
    const bar = $('study-domain-tabs');
    if (!bar) return;
    const isEn = B().state.lang === 'en';
    bar.innerHTML = st.domains.map((d) =>
      `<button type="button" class="btn-chip ${d.id === st.activeDomain ? 'active' : ''}" data-sdom="${B().esc(d.id)}">
        ${B().esc(isEn ? d.en : d.pt)} <span class="muted mono">${d.anomalies_count || 0}</span>
      </button>`
    ).join('');
    bar.querySelectorAll('[data-sdom]').forEach((b) => {
      b.addEventListener('click', () => loadDomain(b.dataset.sdom, false));
    });
  }

  const DOMAIN_ACCEPT = {
    maps: '.otbm,.png,.webp',
    sprites: '.png,.webp,.obd,.dat,.spr,.otb',
    art_ui: '.png,.webp,.otui',
    audio: '.ogg,.wav,.mp3',
  };

  function updateImportControl() {
    const btn = $('btn-study-import');
    const inp = $('study-import-input');
    const hint = $('study-drop-hint');
    const accept = DOMAIN_ACCEPT[st.activeDomain] || '';
    if (btn) {
      btn.disabled = !accept;
      btn.title = accept ? `Aceitos: ${accept}` : 'Este domínio lê apenas os arquivos do repositório.';
    }
    if (inp && accept) inp.setAttribute('accept', accept);
    if (hint) {
      hint.innerHTML = accept
        ? `Arraste <code>${B().esc(accept.split(',').join(', '))}</code> aqui ou clique em <strong>Importar arquivos</strong> (fica local, fora do git).`
        : 'Este domínio analisa apenas os dados internos do repositório.';
    }
  }

  async function loadDomain(domain, fresh = false) {
    st.activeDomain = domain;
    renderDomainTabs();
    updateImportControl();
    try {
      const { data } = await B().api(`/api/study/domain?domain=${encodeURIComponent(domain)}&fresh=${fresh ? '1' : '0'}`);
      st.data = data;
      renderSources();
      renderBands();
      renderAnomalies();
    } catch (e) {
      B().toast(`Estudar (${domain}): ${e.message}`, true);
    }
  }

  function renderSources() {
    const el = $('study-sources');
    const hdr = $('study-profile-path');
    if (hdr && st.data) {
      const statusTxt = st.data.profile_saved_exists ? 'salvo' : 'não gravado';
      const statusCls = st.data.profile_saved_exists ? 'badge-ok' : '';
      hdr.innerHTML = `<span class="study-path-file">${B().esc(st.data.profile_file)}</span> <span class="badge ${statusCls}" style="white-space:nowrap">${statusTxt}</span>`;
    }
    if (!el || !st.data) return;
    const srcs = st.data.sources || [];
    el.innerHTML = srcs.map((s) => `
      <div class="study-src-row">
        <div class="mr-main">
          <span class="mr-name mono">${B().esc(s.name)}</span>
          <span class="mr-meta">${B().esc(s.category || '')} · ${s.priority === 'lower' ? 'menor prioridade' : 'principal'}${s.pickupable_ignored ? ` · ${s.pickupable_ignored} pegáveis ign.` : ''}</span>
        </div>
        <div style="display:flex;align-items:center;gap:4px">
          <span class="badge ${s.badge === 'aprendido' ? 'badge-ok' : ''}">${B().esc(s.badge || 'aprendido')}</span>
          ${s.deletable ? `<button type="button" class="btn-chip imp-del-btn" title="Remover arquivo importado" data-sdel-bucket="${B().esc(s.bucket || st.activeDomain)}" data-sdel-name="${B().esc(s.name)}">×</button>` : ''}
        </div>
      </div>
    `).join('') || '<div class="muted" style="padding:8px">Nenhuma fonte analisada.</div>';
    el.querySelectorAll('[data-sdel-name]').forEach((b) => {
      b.addEventListener('click', () => deleteImported(b.dataset.sdelBucket, b.dataset.sdelName));
    });
  }

  async function uploadFiles(fileList, bucketOpt) {
    const bucket = bucketOpt || st.activeDomain;
    if (!DOMAIN_ACCEPT[bucket]) {
      B().toast('Use Mapas, Sprites, Artes/UI ou Áudio para importar arquivos.', true);
      return;
    }
    const files = Array.from(fileList || []);
    if (!files.length) return;
    let okCount = 0;
    const errs = [];
    for (const file of files) {
      try {
        const url = `/api/study/import?bucket=${encodeURIComponent(bucket)}&filename=${encodeURIComponent(file.name)}`;
        const resp = await fetch(url, { method: 'POST', body: file });
        const data = await resp.json().catch(() => ({}));
        if (!resp.ok || !data.ok) errs.push(`${file.name}: ${data.error || resp.statusText}`);
        else okCount += 1;
      } catch (e) {
        errs.push(`${file.name}: ${e.message}`);
      }
    }
    if (okCount) B().toast(`${okCount} arquivo(s) importado(s) em ${bucket}. Analisando...`);
    if (errs.length) B().toast(errs[0], true);
    if (okCount) {
      st.activeDomain = bucket;
      updateImportControl();
      await runStudyJob();
    }
  }

  async function deleteImported(bucket, name) {
    const { ok, data } = await B().api('/api/study/import/delete', {
      method: 'POST',
      body: { bucket, name },
      allowError: true,
    });
    if (!ok || !data.ok) { B().toast(data.error || 'Erro ao remover arquivo.', true); return; }
    B().toast(`Removido: ${name}`);
    await loadOverview();
    await loadDomain(st.activeDomain, true);
  }

  function renderBandSvg(b) {
    const vals = [b.house_p10, b.house_p50, b.house_p90, b.ref_p10, b.ref_p50, b.ref_p90].map(Number);
    const minV = Math.min(...vals);
    const maxV = Math.max(...vals);
    const span = Math.max(0.0001, maxV - minV);
    const W = 420;
    const pad = 16;
    const toX = (v) => pad + ((v - minV) / span) * (W - pad * 2);
    const r1 = toX(b.ref_p10);
    const r2 = Math.max(r1 + 3, toX(b.ref_p90));
    const rm = toX(b.ref_p50);
    const h1 = toX(b.house_p10);
    const h2 = Math.max(h1 + 3, toX(b.house_p90));
    const hm = toX(b.house_p50);
    return `
      <div class="band-card">
        <div class="band-head">
          <strong>${B().esc(b.label)}</strong>
          <span class="mono muted">${b.house_p10} / <span style="color:var(--accent)">${b.house_p50}</span> / ${b.house_p90} ${B().esc(b.unit)}</span>
        </div>
        <svg viewBox="0 0 ${W} 42" class="band-svg" role="img" aria-label="${B().esc(b.label)}">
          <line x1="${pad}" y1="21" x2="${W - pad}" y2="21" stroke="#2e2823" stroke-width="1"/>
          <rect x="${r1}" y="9" width="${r2 - r1}" height="8" rx="4" fill="#6f665d" opacity="0.72"/>
          <circle cx="${rm}" cy="13" r="4" fill="#ece4d8"/>
          <rect x="${h1}" y="24" width="${h2 - h1}" height="9" rx="4" fill="#d6a24a"/>
          <circle cx="${hm}" cy="28.5" r="4.5" fill="#fff2d6" stroke="#14110f" stroke-width="1.2"/>
        </svg>
        <div class="band-legend muted mono">
          <span>■ Cinza: referência (${b.ref_p10}–${b.ref_p90})</span>
          <span style="color:var(--accent)">■ Dourado: Cinders (mediana ${b.house_p50})</span>
        </div>
      </div>
    `;
  }

  function renderBands() {
    const kpi = $('study-kpis');
    const wrap = $('study-bands');
    if (!st.data) return;
    if (kpi) {
      kpi.innerHTML = (st.data.summary || []).map((k) => `
        <div class="kpi-card">
          <div class="kpi-label">${B().esc(k.label)}</div>
          <div class="kpi-val">${B().esc(k.value)}</div>
        </div>
      `).join('');
    }
    if (wrap) {
      wrap.innerHTML = (st.data.bands || []).map(renderBandSvg).join('') || '<div class="muted">Sem faixas numéricas neste domínio.</div>';
    }
  }

  function renderAnomalies() {
    const el = $('study-anomalies');
    if (!el || !st.data) return;
    const rows = st.data.anomalies || [];
    el.innerHTML = rows.map((a, idx) => {
      const cls = a.severity === 'error' ? 'err' : (a.severity === 'warn' ? 'warn' : 'ok');
      const canJump = a.jump_tab && a.jump_tab !== 'study';
      return `<div class="anom-card ${cls}">
        <div class="anom-head">
          <strong>${B().esc(a.title)}</strong>
          ${canJump ? `<button type="button" class="btn-chip" data-sjump="${idx}">Abrir</button>` : ''}
        </div>
        <div class="muted" style="font-size:11.5px">${B().esc(a.reason)}</div>
        <div style="font-size:11px;color:var(--text)">${B().esc(a.hint)}</div>
      </div>`;
    }).join('') || '<div class="val-row ok">✓ Nenhuma anomalia encontrada neste domínio.</div>';
    el.querySelectorAll('[data-sjump]').forEach((b) => {
      b.addEventListener('click', () => {
        const a = rows[Number(b.dataset.sjump)];
        if (a && B().jumpTo) B().jumpTo(a.jump_tab, a.jump_id || '');
      });
    });
  }

  async function runStudyJob() {
    const dom = st.activeDomain;
    const { ok, data } = await B().api('/api/study/run', {
      method: 'POST',
      body: { domain: dom },
      allowError: true,
    });
    if (!ok) { B().toast(data.error || 'Erro ao iniciar estudo.', true); return; }
    B().toast(`Estudando ${dom}...`);
    B().pollJobs();
    clearTimeout(st.jobPoll);
    const tick = async () => {
      try {
        const { data: job } = await B().api(`/api/jobs/${data.id}`);
        if (job.status === 'running' || job.status === 'pending') {
          st.jobPoll = setTimeout(tick, 450);
          return;
        }
        if (job.status === 'passed' && job.result) {
          st.data = job.result;
          renderSources();
          renderBands();
          renderAnomalies();
          await loadOverview();
          B().toast(`Estudo de ${job.result.pt} atualizado.`);
        } else if (job.status === 'failed') {
          B().toast(job.output || 'Estudo falhou.', true);
        }
        B().pollJobs();
      } catch (_e) {}
    };
    st.jobPoll = setTimeout(tick, 400);
  }

  async function saveProfileWithDiff() {
    const dom = st.activeDomain;
    const { ok, data } = await B().api('/api/study/profile/diff', {
      method: 'POST',
      body: { domain: dom },
      allowError: true,
    });
    if (!ok) { B().toast(data.error || 'Erro ao gerar diff.', true); return; }
    B().openDiffModal({
      changed: data.changed,
      diff: data.diff || data.after_preview || '(sem mudanças)',
      validation: { ok: true, errors: [], warnings: [] },
    }, async () => {
      const { ok: sok, data: sdata } = await B().api('/api/study/profile/save', {
        method: 'POST',
        body: { domain: dom },
        allowError: true,
      });
      if (!sok || !sdata.ok) { B().toast(sdata.error || 'Erro ao gravar perfil.', true); return; }
      B().closeModals();
      B().toast(`Perfil salvo: ${sdata.profile_file}`);
      await B().refreshAll();
      await loadDomain(dom, false);
    });
  }

  function bind() {
    const btnImp = $('btn-study-import');
    const inpImp = $('study-import-input');
    if (btnImp && inpImp) {
      btnImp.addEventListener('click', () => {
        updateImportControl();
        if (!btnImp.disabled) {
          inpImp.value = '';
          inpImp.click();
        }
      });
      inpImp.addEventListener('change', () => uploadFiles(inpImp.files));
    }
    const pane = $('study-sources-pane');
    if (pane) {
      pane.addEventListener('dragover', (e) => {
        if (!DOMAIN_ACCEPT[st.activeDomain]) return;
        e.preventDefault();
        pane.classList.add('drop-active');
      });
      pane.addEventListener('dragleave', () => pane.classList.remove('drop-active'));
      pane.addEventListener('drop', (e) => {
        e.preventDefault();
        pane.classList.remove('drop-active');
        if (e.dataTransfer && e.dataTransfer.files) uploadFiles(e.dataTransfer.files);
      });
    }
    $('btn-study-run').addEventListener('click', runStudyJob);
    $('btn-study-rescan').addEventListener('click', () => loadDomain(st.activeDomain, true));
    $('btn-study-save-profile').addEventListener('click', saveProfileWithDiff);
    $('btn-study-run-ci').addEventListener('click', async () => {
      await B().api('/api/checks/run', { method: 'POST', body: { target: 'study' } });
      B().toast('Checagens de estudo iniciadas.');
      B().pollJobs();
    });
  }

  window.ForgeStudy = { activate, reload, loadDomain, uploadFiles };
})();
