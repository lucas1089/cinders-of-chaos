(() => {
  'use strict';

  const B = () => window.ForgeBridge;
  const $ = (id) => document.getElementById(id);

  const DIRS = [
    ['N', 'N Costas'],
    ['E', 'L Direita'],
    ['S', 'S Frente'],
    ['W', 'O Esquerda'],
  ];

  const EXPORT_BUTTONS = [
    ['obd', '.obd'],
    ['csv_row', 'CSV import'],
    ['sheet_full', 'Sheet completa'],
    ['sheet_small', 'Sheet 256×192'],
    ['staircase', 'Escadinha PNG'],
    ['gif', 'Preview GIF'],
    ['mp4', 'Preview MP4'],
    ['preset', 'Preset JSON'],
    ['metadata', 'Metadata JSON'],
    ['html', 'Apresentação HTML'],
  ];

  const st = {
    booted: false,
    subview: 'studio', // studio | pair
    overview: null,
    items: [],
    filter: { q: '', status: 'all', category: 'all', group: false, archived: false },
    selectedSlug: null,
    detail: null,
    stageMode: 'walk', // stand | walk | sheet | staircase
    stageView: '4dir', // 4dir | N | E | S | W
    zoom: 2,
    bg: 'grid', // grid | floor | dark
    playing: true,
    frame: 0,
    timer: null,
    penActive: false,
    penDrawing: false,
    penDirty: false,
    refineMode: 'improve',
    refineShortcuts: new Set(),
    pairKind: 'outfits',
    pairQuery: '',
    pairPage: 1,
    pairData: null,
    gatePoll: null,
  };

  async function activate(slugOpt = null) {
    if (!st.booted) {
      bind();
      st.booted = true;
    }
    await loadOverview();
    await loadList(slugOpt || st.selectedSlug);
    startTimer();
  }

  async function reload() {
    if (!st.booted) return;
    await loadOverview();
    await loadList(st.selectedSlug);
  }

  function startTimer() {
    clearInterval(st.timer);
    if (st.playing && (st.stageMode === 'walk' || st.stageMode === 'stand')) {
      const ms = st.stageMode === 'walk' ? 130 : 280;
      st.timer = setInterval(() => {
        if (B().state.tab !== 'sprites' || st.subview !== 'studio' || !st.detail) return;
        const n = st.stageMode === 'walk' ? Math.max(1, st.detail.walk_frames || 8) : Math.max(1, st.detail.idle_frames || 1);
        st.frame = (st.frame + 1) % n;
        updateStageImages();
      }, ms);
    }
  }

  async function loadOverview() {
    try {
      const { data } = await B().api('/api/sprites/overview');
      st.overview = data;
      populateCategorySelect();
      populateExecutors();
      renderShortcuts();
      renderPairOverview();
    } catch (e) {
      B().toast(`Sprites: ${e.message}`, true);
    }
  }

  async function loadList(keepSlug = null) {
    try {
      const qs = new URLSearchParams({
        status: st.filter.status,
        category: st.filter.category,
        q: st.filter.q,
        archived: st.filter.archived ? '1' : '0',
      });
      const { data } = await B().api(`/api/sprites/list?${qs}`);
      st.items = data.items || [];
      renderStatusChips(data.counts || {});
      renderCatalog();
      const target = keepSlug && st.items.some((x) => x.slug === keepSlug)
        ? keepSlug
        : (st.items.find((x) => x.slug === 'necromancer_m') || st.items.find((x) => x.slug === 'ember_cultist_full') || st.items[0] || {}).slug;
      if (target) await selectSprite(target);
      else {
        st.detail = null;
        renderDetail();
      }
    } catch (e) {
      B().toast(`Catálogo: ${e.message}`, true);
    }
  }

  function renderStatusChips(counts) {
    const row = $('spr-status-chips');
    if (!row) return;
    const defs = [
      ['all', `Todos ${counts.all || 0}`],
      ['approved', `✓ Aprovados ${counts.approved || 0}`],
      ['rejected', `✗ Desaprovados ${counts.rejected || 0}`],
      ['pending', `Pendentes ${counts.pending || 0}`],
    ];
    row.innerHTML = defs.map(([k, lbl]) =>
      `<button type="button" class="btn-chip ${st.filter.status === k ? 'active' : ''}" data-spst="${k}">${B().esc(lbl)}</button>`
    ).join('');
    row.querySelectorAll('[data-spst]').forEach((b) => {
      b.addEventListener('click', () => {
        st.filter.status = b.dataset.spst;
        loadList(st.selectedSlug);
      });
    });
  }

  function populateCategorySelect() {
    const sel = $('spr-cat-filter');
    const editSel = $('sped-cat');
    if (!st.overview) return;
    const cats = st.overview.categories || [];
    if (sel) {
      const prev = st.filter.category;
      sel.innerHTML = '<option value="all">Todas categorias</option>' +
        cats.map((c) => `<option value="${B().esc(c)}">${B().esc(c)}</option>`).join('');
      sel.value = cats.includes(prev) ? prev : 'all';
    }
    if (editSel) {
      editSel.innerHTML = cats.map((c) => `<option value="${B().esc(c)}">${B().esc(c)}</option>`).join('');
    }
  }

  function populateExecutors() {
    const sel = $('spr-refine-exec');
    if (!sel || !st.overview) return;
    sel.innerHTML = (st.overview.executors || []).map((ex) =>
      `<option value="${B().esc(ex.id)}">${B().esc(ex.label)}</option>`
    ).join('');
  }

  function renderShortcuts() {
    const wrap = $('spr-shortcuts');
    if (!wrap || !st.overview) return;
    wrap.innerHTML = (st.overview.shortcuts || []).map((sc) =>
      `<button type="button" class="btn-chip ${st.refineShortcuts.has(sc.id) ? 'active' : ''} ${sc.group === 'cinders' ? 'spr-sc-cinders' : ''}" data-spsc="${B().esc(sc.id)}">${B().esc(sc.label)}</button>`
    ).join('');
    wrap.querySelectorAll('[data-spsc]').forEach((b) => {
      b.addEventListener('click', () => {
        const id = b.dataset.spsc;
        if (st.refineShortcuts.has(id)) st.refineShortcuts.delete(id);
        else st.refineShortcuts.add(id);
        renderShortcuts();
      });
    });
  }

  function cardHtml(it) {
    const gateBadge = it.gate
      ? `<span class="badge ${it.gate.pass ? 'badge-ok' : 'badge-err'}">${it.gate.pass ? 'PASS' : 'FAIL'}</span>`
      : '';
    const refLabel = it.format === 'struct_ref' ? '§3.8.2' : '§3.8.1';
    const refBadge = it.golden_ref ? '<span class="badge badge-gold">ref</span>' : (it.approved_method_ref ? `<span class="badge badge-gold">${refLabel}</span>` : '');
    const statusCls = it.status === 'approved' ? 'spr-approved' : (it.status === 'rejected' ? 'spr-rejected' : '');
    const sw = (it.swatches || []).map((c) => `<span class="spr-sw" style="background:${B().esc(c)}" title="${B().esc(c)}"></span>`).join('');
    const thumbUrl = `/api/sprites/frame?slug=${encodeURIComponent(it.slug)}&mode=stand&dir=S&frame=0`;
    const rosaTxt = it.magenta_px === 0 ? '✓ 0 rosa' : `⚠ ${it.magenta_px} rosa`;
    return `
      <div class="spr-card ${it.slug === st.selectedSlug ? 'active' : ''} ${statusCls}" data-spcard="${B().esc(it.slug)}">
        <div class="spr-card-top">
          <div class="spr-thumb"><img src="${thumbUrl}" alt="${B().esc(it.name)}" loading="lazy"></div>
          <div class="mr-main">
            <div class="spr-card-title">
              <span class="mr-name">${B().esc(it.name)}</span>
              ${refBadge} ${gateBadge}
            </div>
            <div class="mr-meta mono">${B().esc(it.slug)} · ${B().esc(it.category)}</div>
            <div class="spr-sw-row">${sw}</div>
          </div>
        </div>
        <div class="spr-card-foot mono">
          <span>${B().esc(it.base)} · ${rosaTxt} · (${it.anchor[0]},${it.anchor[1]})</span>
        </div>
        <div class="spr-card-actions">
          <button type="button" class="btn-chip" data-spact="copy" data-slug="${B().esc(it.slug)}" title="Copiar caminho">Copiar</button>
          <button type="button" class="btn-chip ${it.status === 'approved' ? 'active' : ''}" data-spact="approve" data-slug="${B().esc(it.slug)}" title="Aprovar">✓</button>
          <button type="button" class="btn-chip" data-spact="reject" data-slug="${B().esc(it.slug)}" title="Desaprovar">✗</button>
          <button type="button" class="btn-chip" data-spact="edit" data-slug="${B().esc(it.slug)}" title="Renomear / Categoria">✎</button>
          <button type="button" class="btn-chip" data-spact="archive" data-slug="${B().esc(it.slug)}" title="Arquivar / Excluir">🗑</button>
        </div>
      </div>`;
  }

  function renderCatalog() {
    const el = $('spr-catalog');
    const cnt = $('spr-list-count');
    if (cnt) cnt.textContent = `${st.items.length} ${st.items.length === 1 ? 'sprite' : 'sprites'}`;
    if (!el) return;
    if (!st.items.length) {
      el.innerHTML = '<div class="muted" style="padding:10px">Nenhuma sprite encontrada.</div>';
      return;
    }
    if (st.filter.group) {
      const groups = {};
      st.items.forEach((it) => {
        (groups[it.category] = groups[it.category] || []).push(it);
      });
      el.innerHTML = Object.entries(groups).sort().map(([cat, list]) =>
        `<div class="spr-group-hdr mono">${B().esc(cat)} (${list.length})</div>` + list.map(cardHtml).join('')
      ).join('');
    } else {
      el.innerHTML = st.items.map(cardHtml).join('');
    }
    el.querySelectorAll('[data-spcard]').forEach((card) => {
      card.addEventListener('click', (e) => {
        if (e.target.closest('[data-spact]')) return;
        selectSprite(card.dataset.spcard);
      });
    });
    el.querySelectorAll('[data-spact]').forEach((btn) => {
      btn.addEventListener('click', (e) => {
        e.stopPropagation();
        handleCardAction(btn.dataset.spact, btn.dataset.slug);
      });
    });
  }

  async function handleCardAction(act, slug) {
    const item = st.items.find((x) => x.slug === slug);
    if (!item) return;
    if (act === 'copy') {
      B().copyText(item.rel_path);
      return;
    }
    if (act === 'edit') {
      $('sped-slug').value = slug;
      $('sped-name').value = item.name;
      $('sped-cat').value = item.category;
      B().openModal('modal-sprite-edit');
      return;
    }
    const body = { slug };
    if (act === 'approve') body.status = 'approved';
    else if (act === 'reject') body.status = 'rejected';
    else if (act === 'archive') body.archived = !item.archived;
    const { ok, data } = await B().api('/api/sprites/catalog/update', { method: 'POST', body, allowError: true });
    if (!ok || !data.ok) { B().toast(data.error || 'Erro ao atualizar.', true); return; }
    B().toast(`${slug}: ${act === 'approve' ? 'aprovado' : act === 'reject' ? 'desaprovado' : 'arquivado'}.`);
    await loadOverview();
    await loadList(slug);
    await B().refreshAll();
  }

  async function selectSprite(slug) {
    const switched = st.selectedSlug !== slug;
    st.selectedSlug = slug;
    st.frame = 0;
    st.penDirty = false;
    clearPenCanvas();
    if (switched) {
      const out = $('spr-export-out');
      if (out) {
        out.textContent = '';
        out.classList.add('hidden');
      }
    }
    document.querySelectorAll('[data-spcard]').forEach((c) => {
      c.classList.toggle('active', c.dataset.spcard === slug);
    });
    try {
      const { data } = await B().api(`/api/sprites/detail?slug=${encodeURIComponent(slug)}`);
      st.detail = data;
      renderDetail();
    } catch (e) {
      B().toast(`Detalhe: ${e.message}`, true);
    }
  }

  function frameSrc(slug, mode, dir, frame) {
    return `/api/sprites/frame?slug=${encodeURIComponent(slug)}&mode=${mode}&dir=${dir}&frame=${frame}`;
  }

  function renderStage() {
    const stage = $('spr-stage');
    if (!stage || !st.detail) return;
    stage.className = `spr-stage spr-bg-${st.bg}`;
    const baseSz = st.zoom === 1 ? 72 : (st.zoom === 2 ? 120 : 168);
    const pxSize = baseSz;
    const mode = st.stageMode === 'stand' ? (st.detail.has_idle ? 'idle' : 'stand') : st.stageMode;

    if (mode === 'sheet') {
      stage.innerHTML = `<div class="spr-stage-single"><img id="spr-img-main" src="${frameSrc(st.detail.slug, 'sheet', 'S', 0)}" style="max-height:310px;width:auto" alt="Sheet completa"></div>`;
    } else if (mode === 'staircase') {
      const dir = st.stageView === '4dir' ? 'S' : st.stageView;
      stage.innerHTML = `<div class="spr-stage-single"><img id="spr-img-main" src="${frameSrc(st.detail.slug, 'staircase', dir, 0)}" style="max-width:100%;height:${Math.min(160, pxSize)}px" alt="Escadinha PNG"></div>`;
    } else if (st.stageView === '4dir') {
      stage.innerHTML = `<div class="spr-stage-4dir">` + DIRS.map(([d, lbl]) => `
        <div class="spr-stage-cell">
          <span class="spr-dir-lbl mono">${lbl}</span>
          <img data-sdir="${d}" src="${frameSrc(st.detail.slug, mode, d, st.frame)}" style="width:${pxSize}px;height:${pxSize}px" alt="${lbl}">
        </div>`).join('') + `</div>`;
    } else {
      const lbl = (DIRS.find(([d]) => d === st.stageView) || ['S', 'S Frente'])[1];
      stage.innerHTML = `<div class="spr-stage-single">
        <span class="spr-dir-lbl mono">${lbl}</span>
        <img data-sdir="${st.stageView}" src="${frameSrc(st.detail.slug, mode, st.stageView, st.frame)}" style="width:${Math.min(280, pxSize * 1.5)}px;height:${Math.min(280, pxSize * 1.5)}px" alt="${lbl}">
      </div>`;
    }
    syncPenSize();
  }

  function updateStageImages() {
    if (!st.detail) return;
    if (st.stageMode === 'sheet' || st.stageMode === 'staircase') return;
    const mode = st.stageMode === 'stand' ? (st.detail.has_idle ? 'idle' : 'stand') : 'walk';
    document.querySelectorAll('#spr-stage img[data-sdir]').forEach((img) => {
      img.src = frameSrc(st.detail.slug, mode, img.dataset.sdir, st.frame);
    });
    const fLbl = $('spr-frame-lbl');
    if (fLbl) fLbl.textContent = `q${st.frame + 1}`;
  }

  function renderDetail() {
    if (!st.detail) {
      $('spr-title').textContent = 'Selecione uma sprite';
      $('spr-path').textContent = '';
      return;
    }
    const d = st.detail;
    $('spr-title').textContent = d.name;
    $('spr-path').textContent = d.rel_path;
    const metaEl = $('spr-tech-meta');
    if (metaEl) {
      const sw = (d.swatches || []).map((c) => `<span class="spr-sw-lg" style="background:${B().esc(c)}" title="${B().esc(c)}"></span>`).join('');
      metaEl.innerHTML = `
        <span class="badge">${B().esc(d.base)}</span>
        <span class="badge">${d.cell}×${d.cell} px</span>
        <span class="badge ${d.magenta_px === 0 ? 'badge-ok' : 'badge-err'}">${d.magenta_px === 0 ? '✓ 0 rosa' : `⚠ ${d.magenta_px} rosa`}</span>
        <span class="badge mono">âncora (${d.anchor[0]},${d.anchor[1]})</span>
        <span class="badge mono">${d.walk_frames}q walk · ${d.idle_frames}q idle</span>
        ${d.has_annotation ? '<span class="badge badge-gold">✎ anotada</span>' : ''}
        <span class="spr-sw-row">${sw}</span>
      `;
    }
    renderStage();
    renderExports();
    renderGateCard();
    renderRevisions();
    startTimer();
  }

  function renderExports() {
    const grid = $('spr-export-grid');
    if (!grid || !st.detail) return;
    grid.innerHTML = EXPORT_BUTTONS.map(([k, lbl]) =>
      `<button type="button" class="btn btn-secondary spr-exp-btn" data-spexp="${k}">${B().esc(lbl)}</button>`
    ).join('');
    grid.querySelectorAll('[data-spexp]').forEach((btn) => {
      btn.addEventListener('click', () => runExport(btn.dataset.spexp));
    });
    const listEl = $('spr-exports-list');
    if (listEl) {
      const exps = st.detail.exports || [];
      listEl.innerHTML = exps.map((ex) =>
        `<a class="btn-chip spr-dl-link" href="/api/sprites/export-file?slug=${encodeURIComponent(st.detail.slug)}&kind=${encodeURIComponent(ex.kind)}" download>${B().esc(ex.file)} (${B().fmtNum(ex.size)} B)</a>`
      ).join('') || '<span class="muted" style="font-size:11px">Nenhum arquivo exportado ainda.</span>';
    }
  }

  async function runExport(kind) {
    if (!st.detail) return;
    const { ok, data } = await B().api('/api/sprites/export', {
      method: 'POST',
      body: { slug: st.detail.slug, kind },
      allowError: true,
    });
    if (!ok || !data.ok) {
      B().toast(data.error || `Falha ao exportar ${kind}.`, true);
      return;
    }
    const out = $('spr-export-out');
    if (out) {
      if (kind === 'csv_row' && data.text) {
        out.textContent = data.text;
        out.classList.remove('hidden');
      } else if (kind === 'obd' && data.meta) {
        out.textContent = `.obd v2 OK: ${data.file} (${data.size} B, ${data.meta.sprite_count} tiles 32×32, ${data.meta.pattern_x} dir)`;
        out.classList.remove('hidden');
      } else {
        out.textContent = `Exportado: ${data.file} (${data.size} B)`;
        out.classList.remove('hidden');
      }
    }
    B().toast(`Exportado: ${data.file}`);
    await selectSprite(st.detail.slug);
  }

  function renderGateCard() {
    const el = $('spr-gate-card');
    if (!el || !st.detail) return;
    const g = st.detail.gate;
    if (!g) {
      el.innerHTML = '<div class="muted" style="font-size:11.5px">Clique em <strong>Rodar sprite_gate.py</strong> para auditar paleta, inclinação, eixo e animação.</div>';
      return;
    }
    const m = g.metrics || {};
    const lean = m.lean || {};
    const fails = (g.fails || []).map((f) => `<div class="val-row err">✗ ${B().esc(f)}</div>`).join('');
    const warns = (g.warns || []).map((w) => `<div class="val-row warn">⚠ ${B().esc(w)}</div>`).join('');
    el.innerHTML = `
      <div class="val-row ${g.pass ? 'ok' : 'err'}" style="justify-content:space-between;align-items:center;flex-wrap:wrap">
        <strong style="white-space:nowrap">${g.pass ? '✓ sprite_gate PASS' : '✗ sprite_gate FAIL'}</strong>
        <span class="mono" style="white-space:nowrap">${m.colours_walk_S ?? '?'} cores · lean S ${lean.S ?? '?'} px</span>
      </div>
      <div class="spr-gate-kv mono muted">
        <span>Eixo S: ${m.axis_deg ? m.axis_deg.S : '?'}°</span>
        <span>lit_x: ${m.lit_x_S ?? '?'}</span>
        <span>luma_p95: ${m.luma_p95_S ?? '?'}</span>
        <span>rim_dark: ${m.rim_dark_S ?? '?'}</span>
      </div>
      ${fails}${warns}
    `;
  }

  function renderRevisions() {
    const el = $('spr-revisions');
    if (!el || !st.detail) return;
    const revs = st.detail.revisions || [];
    el.innerHTML = revs.map((r) => `
      <div class="rev-card">
        <div class="rev-head mono">
          <span class="badge badge-gold">${B().esc(r.mode === 'variation' ? 'variação' : 'melhoria')}</span>
          <span>${B().esc(r.executor)}</span>
          ${r.has_mask ? '<span class="badge">✎ máscara</span>' : ''}
        </div>
        ${r.note ? `<div style="font-size:11.5px">${B().esc(r.note)}</div>` : ''}
        <div class="mono muted" style="font-size:10px;word-break:break-all">${B().esc(r.command)}</div>
      </div>
    `).join('') || '<div class="muted" style="font-size:11.5px">Nenhuma revisão enfileirada.</div>';
  }

  async function runGateJob() {
    if (!st.detail) return;
    const slug = st.detail.slug;
    const { ok, data } = await B().api('/api/sprites/gate', { method: 'POST', body: { slug }, allowError: true });
    if (!ok) { B().toast(data.error || 'Erro ao rodar gate.', true); return; }
    B().toast(`Auditando ${slug} com sprite_gate.py...`);
    B().pollJobs();
    clearTimeout(st.gatePoll);
    const tick = async () => {
      const { data: job } = await B().api(`/api/jobs/${data.id}`);
      if (job.status === 'running' || job.status === 'pending') {
        st.gatePoll = setTimeout(tick, 450);
        return;
      }
      await loadList(slug);
      B().pollJobs();
      B().toast(job.output || 'Gate concluído.', job.status === 'failed');
    };
    st.gatePoll = setTimeout(tick, 400);
  }

  async function submitRefine() {
    if (!st.detail) return;
    const payload = {
      slug: st.detail.slug,
      mode: st.refineMode,
      executor: $('spr-refine-exec').value,
      shortcuts: Array.from(st.refineShortcuts),
      note: $('spr-refine-note').value.trim(),
      direction: st.stageView === '4dir' ? 'west' : ({ N: 'north', E: 'east', S: 'south', W: 'west' }[st.stageView] || 'west'),
      has_mask: st.penDirty || st.detail.has_annotation,
    };
    const { ok, data } = await B().api('/api/sprites/refine', { method: 'POST', body: payload, allowError: true });
    if (!ok || !data.ok) { B().toast(data.error || 'Falha ao enfileirar.', true); return; }
    $('spr-refine-note').value = '';
    st.refineShortcuts.clear();
    renderShortcuts();
    B().toast('Refino enfileirado no histórico (OWN_ART).');
    await selectSprite(st.detail.slug);
    await B().refreshAll();
  }

  // Red-pen annotation canvas helpers
  function syncPenSize() {
    const cv = $('spr-pen-canvas');
    const wrap = $('spr-stage-wrap');
    if (!cv || !wrap) return;
    const rect = wrap.getBoundingClientRect();
    if (rect.width > 0 && rect.height > 0 && (cv.width !== Math.round(rect.width) || cv.height !== Math.round(rect.height))) {
      cv.width = Math.round(rect.width);
      cv.height = Math.round(rect.height);
    }
  }

  function clearPenCanvas() {
    const cv = $('spr-pen-canvas');
    if (!cv) return;
    const ctx = cv.getContext('2d');
    ctx.clearRect(0, 0, cv.width, cv.height);
    st.penDirty = false;
  }

  async function savePenAnnotation() {
    if (!st.detail) return;
    const cv = $('spr-pen-canvas');
    if (!cv || !st.penDirty) {
      B().toast('Desenhe algo no palco com a caneta vermelha primeiro.', true);
      return;
    }
    const url = cv.toDataURL('image/png');
    const { ok, data } = await B().api('/api/sprites/annotate', {
      method: 'POST',
      body: { slug: st.detail.slug, data_url: url },
      allowError: true,
    });
    if (!ok || !data.ok) { B().toast(data.error || 'Erro ao salvar máscara.', true); return; }
    B().toast(`Anotação salva (${data.size} B).`);
    await selectSprite(st.detail.slug);
  }

  // Pair browser
  function renderPairOverview() {
    if (!st.overview) return;
    const pst = st.overview.pair_status || {};
    const statusEl = $('spr-pair-status');
    if (statusEl) {
      const extra = [];
      if (pst.otb_found) extra.push('OTB ok');
      if (pst.counts) extra.push(`${pst.counts.outfits} outfits · ${pst.counts.items} itens`);
      statusEl.innerHTML = pst.available
        ? `<span class="badge badge-ok">Par carregado</span>${extra.length ? ` <span class="badge">${B().esc(extra.join(' · '))}</span>` : ''} <span class="mono muted">${B().esc(pst.pair_dir || '')}</span>`
        : `<span class="badge">Somente leitura · sem par local</span> <span class="muted">${B().esc(pst.reason || '')}</span>`;
    }
    const scEl = $('spr-build-scripts');
    if (scEl) {
      scEl.innerHTML = (st.overview.build_pair_scripts || []).map((s) => `<span class="badge mono">${B().esc(s)}</span>`).join('') || '<span class="muted">—</span>';
    }
    const fEl = $('spr-facing-tbody');
    if (fEl) {
      fEl.innerHTML = (st.overview.facing_rows || []).map((r) => `
        <tr>
          <td class="mono">${B().esc(r.dir)}</td>
          <td class="mono">${B().esc(r.eyes)}</td>
          <td>${B().esc(r.open || '✓ fechado')}</td>
        </tr>`).join('') || '<tr><td colspan="3" class="muted">Sem entradas.</td></tr>';
    }
  }

  async function loadPair(page = 1) {
    st.pairPage = page;
    const qs = new URLSearchParams({ kind: st.pairKind, q: st.pairQuery, page: String(page), page_size: '36' });
    const { data } = await B().api(`/api/sprites/pair?${qs}`);
    st.pairData = data;
    const grid = $('spr-pair-grid');
    if (grid) {
      const avail = !!(data.pair_status && data.pair_status.available);
      grid.innerHTML = (data.items || []).map((it) => {
        let imgUrl = '';
        if (avail) {
          if (it.kind === 'outfit') imgUrl = `/api/sprite/outfit?look=${it.id}&dir=s&phase=0`;
          else if (it.kind === 'item') imgUrl = `/api/sprite/item?id=${it.id}`;
          else if (it.kind === 'effect') imgUrl = `/api/sprite/effect?id=${it.id}&phase=0`;
          else if (it.kind === 'missile') imgUrl = `/api/sprite/missile?id=${it.id}&dir=s`;
        }
        return `<div class="pair-cell">
          ${imgUrl ? `<img src="${imgUrl}" data-pid="${B().esc(String(it.id))}" alt="${B().esc(it.name)}" loading="lazy">` : `<div class="pair-ph mono">#${it.id}</div>`}
          <div class="mr-name" style="font-size:11px" title="${B().esc(it.name)}">${B().esc(it.name)}</div>
        </div>`;
      }).join('') || '<div class="muted">Nenhum item encontrado.</div>';
      grid.querySelectorAll('img[data-pid]').forEach((img) => {
        img.addEventListener('error', () => {
          const ph = document.createElement('div');
          ph.className = 'pair-ph mono';
          ph.textContent = `#${img.dataset.pid || '?'}`;
          img.replaceWith(ph);
        }, { once: true });
      });
    }
    const pgEl = $('spr-pair-pg');
    if (pgEl) pgEl.textContent = `${data.page}/${data.total_pages} (${data.total})`;
  }

  function switchSubview(sv) {
    st.subview = sv;
    $('spr-view-studio').classList.toggle('hidden', sv !== 'studio');
    $('spr-view-pair').classList.toggle('hidden', sv !== 'pair');
    $('btn-spr-sv-studio').classList.toggle('active', sv === 'studio');
    $('btn-spr-sv-pair').classList.toggle('active', sv === 'pair');
    if (sv === 'pair') loadPair(1);
  }

  function bind() {
    $('btn-spr-sv-studio').addEventListener('click', () => switchSubview('studio'));
    $('btn-spr-sv-pair').addEventListener('click', () => switchSubview('pair'));
    const btnSprImp = $('btn-spr-import');
    const inpSprImp = $('spr-import-input');
    if (btnSprImp && inpSprImp) {
      btnSprImp.addEventListener('click', () => { inpSprImp.value = ''; inpSprImp.click(); });
      inpSprImp.addEventListener('change', async () => {
        const files = Array.from(inpSprImp.files || []);
        if (!files.length) return;
        let okCount = 0;
        const errs = [];
        for (const file of files) {
          try {
            const url = `/api/study/import?bucket=sprites&filename=${encodeURIComponent(file.name)}`;
            const resp = await fetch(url, { method: 'POST', body: file });
            const data = await resp.json().catch(() => ({}));
            if (!resp.ok || !data.ok) errs.push(`${file.name}: ${data.error || resp.statusText}`);
            else okCount += 1;
          } catch (e) {
            errs.push(`${file.name}: ${e.message}`);
          }
        }
        if (errs.length) B().toast(errs[0], true);
        if (okCount) {
          B().toast(`${okCount} referência(s) importada(s). Abrindo Estudar > Sprites...`);
          B().switchTab('study');
          if (window.ForgeStudy && window.ForgeStudy.activate) {
            await window.ForgeStudy.activate('sprites');
            const runBtn = $('btn-study-run');
            if (runBtn) runBtn.click();
          }
        }
      });
    }
    $('btn-spr-jump-study').addEventListener('click', () => {
      B().switchTab('study');
      if (window.ForgeStudy && window.ForgeStudy.loadDomain) window.ForgeStudy.loadDomain('sprites', false);
    });
    $('spr-search').addEventListener('input', (e) => { st.filter.q = e.target.value; loadList(st.selectedSlug); });
    $('spr-cat-filter').addEventListener('change', (e) => { st.filter.category = e.target.value; loadList(st.selectedSlug); });
    $('btn-spr-group').addEventListener('click', (e) => {
      st.filter.group = !st.filter.group;
      e.currentTarget.classList.toggle('active', st.filter.group);
      renderCatalog();
    });
    $('btn-spr-add-cat').addEventListener('click', () => {
      $('spcat-name').value = '';
      B().openModal('modal-sprite-cat');
    });
    $('btn-spcat-save').addEventListener('click', async () => {
      const nm = $('spcat-name').value.trim();
      const { ok, data } = await B().api('/api/sprites/category/add', { method: 'POST', body: { name: nm }, allowError: true });
      if (!ok || !data.ok) { B().toast(data.error || 'Categoria inválida.', true); return; }
      B().closeModals();
      await loadOverview();
      B().toast(`Categoria criada: ${data.category}`);
    });
    $('btn-sped-save').addEventListener('click', async () => {
      const slug = $('sped-slug').value;
      const { ok, data } = await B().api('/api/sprites/catalog/update', {
        method: 'POST',
        body: { slug, display_name: $('sped-name').value.trim(), category: $('sped-cat').value },
        allowError: true,
      });
      if (!ok || !data.ok) { B().toast(data.error || 'Erro ao editar.', true); return; }
      B().closeModals();
      await loadOverview();
      await loadList(slug);
      B().toast('Sprite atualizada.');
    });

    // Stage controls
    document.querySelectorAll('[data-spmode]').forEach((b) => {
      b.addEventListener('click', () => {
        st.stageMode = b.dataset.spmode;
        st.frame = 0;
        document.querySelectorAll('[data-spmode]').forEach((x) => x.classList.toggle('active', x === b));
        renderStage();
        startTimer();
      });
    });
    document.querySelectorAll('[data-spdir]').forEach((b) => {
      b.addEventListener('click', () => {
        st.stageView = b.dataset.spdir;
        document.querySelectorAll('[data-spdir]').forEach((x) => x.classList.toggle('active', x === b));
        renderStage();
      });
    });
    document.querySelectorAll('[data-spbg]').forEach((b) => {
      b.addEventListener('click', () => {
        st.bg = b.dataset.spbg;
        document.querySelectorAll('[data-spbg]').forEach((x) => x.classList.toggle('active', x === b));
        renderStage();
      });
    });
    $('btn-spr-zoom').addEventListener('click', () => {
      st.zoom = st.zoom === 1 ? 2 : (st.zoom === 2 ? 3 : 1);
      $('btn-spr-zoom').textContent = `${st.zoom}×`;
      renderStage();
    });
    $('btn-spr-play').addEventListener('click', (e) => {
      st.playing = !st.playing;
      e.currentTarget.textContent = st.playing ? 'Pausar' : 'Tocar';
      startTimer();
    });

    // Red-pen canvas
    const cv = $('spr-pen-canvas');
    const togglePen = $('btn-spr-pen');
    togglePen.addEventListener('click', () => {
      st.penActive = !st.penActive;
      togglePen.classList.toggle('active', st.penActive);
      cv.classList.toggle('pen-on', st.penActive);
      syncPenSize();
    });
    $('btn-spr-pen-clear').addEventListener('click', clearPenCanvas);
    $('btn-spr-pen-save').addEventListener('click', savePenAnnotation);
    if (cv) {
      const ctx = cv.getContext('2d');
      const pos = (e) => {
        const r = cv.getBoundingClientRect();
        return [e.clientX - r.left, e.clientY - r.top];
      };
      cv.addEventListener('pointerdown', (e) => {
        if (!st.penActive) return;
        st.penDrawing = true;
        st.penDirty = true;
        const [x, y] = pos(e);
        ctx.strokeStyle = '#ff3b30';
        ctx.lineWidth = 3;
        ctx.lineCap = 'round';
        ctx.beginPath();
        ctx.moveTo(x, y);
        cv.setPointerCapture(e.pointerId);
      });
      cv.addEventListener('pointermove', (e) => {
        if (!st.penDrawing) return;
        const [x, y] = pos(e);
        ctx.lineTo(x, y);
        ctx.stroke();
      });
      cv.addEventListener('pointerup', () => { st.penDrawing = false; });
      cv.addEventListener('pointercancel', () => { st.penDrawing = false; });
    }

    // Refine & Gate
    document.querySelectorAll('[data-sprefm]').forEach((b) => {
      b.addEventListener('click', () => {
        st.refineMode = b.dataset.sprefm;
        document.querySelectorAll('[data-sprefm]').forEach((x) => x.classList.toggle('active', x === b));
      });
    });
    $('btn-spr-gate').addEventListener('click', runGateJob);
    $('btn-spr-refine').addEventListener('click', submitRefine);
    $('btn-spr-run-ci').addEventListener('click', async () => {
      await B().api('/api/checks/run', { method: 'POST', body: { target: 'sprites' } });
      B().toast('Checagens de sprites iniciadas.');
      B().pollJobs();
    });

    // Pair browser controls
    document.querySelectorAll('[data-pkind]').forEach((b) => {
      b.addEventListener('click', () => {
        st.pairKind = b.dataset.pkind;
        document.querySelectorAll('[data-pkind]').forEach((x) => x.classList.toggle('active', x === b));
        loadPair(1);
      });
    });
    $('spr-pair-search').addEventListener('input', (e) => { st.pairQuery = e.target.value; loadPair(1); });
    $('btn-spr-pair-prev').addEventListener('click', () => { if (st.pairPage > 1) loadPair(st.pairPage - 1); });
    $('btn-spr-pair-next').addEventListener('click', () => {
      if (st.pairData && st.pairPage < st.pairData.total_pages) loadPair(st.pairPage + 1);
    });
  }

  window.ForgeSprites = { activate, reload, selectSprite };
})();
