(() => {
  'use strict';

  const B = () => window.ForgeBridge;
  const $ = (id) => document.getElementById(id);

  const st = {
    booted: false,
    overview: null,
    plans: [],
    filter: { q: '', source: 'all', biome: 'all' },
    selectedId: null,
    detail: null,
    origModel: null,
    model: null,
    dirty: false,
    subtab: 'styles',
    preview: null,
    activeFloor: 0,
    upperGhost: false,
    zoom: 2,
    seeds: null,
    jobPoll: null,
    activeJobKind: '',
  };

  function markDirty(val = true) {
    st.dirty = val;
    syncSaveButton();
    const badge = $('map-dirty-badge');
    if (badge) badge.classList.toggle('hidden', !val);
  }

  function syncSaveButton() {
    if (B().state.tab !== 'map') return;
    const btn = $('btn-save');
    if (!btn) return;
    btn.disabled = !(st.detail && st.detail.editable && st.dirty);
  }

  async function activate(keepId = null) {
    if (!st.booted) {
      bind();
      st.booted = true;
    }
    await loadAll(keepId || st.selectedId);
    syncSaveButton();
  }

  async function reload() {
    if (!st.booted) return;
    await loadAll(st.selectedId);
  }

  async function loadAll(keepId = null) {
    try {
      const [ov, pl] = await Promise.all([
        B().api('/api/map/overview'),
        B().api('/api/map/plans'),
      ]);
      st.overview = ov.data;
      st.plans = pl.data.items || [];
      renderSourceChips();
      populateBiomeFilter();
      renderSubtabs();
      renderPlanList();
      const target = keepId && st.plans.some((p) => p.id === keepId)
        ? keepId
        : (st.plans.find((p) => p.id === 'crypt_boss') || st.plans[0] || {}).id;
      if (target) await selectPlan(target);
      else renderSubtabContent();
    } catch (e) {
      B().toast(`Mapa: ${e.message}`, true);
    }
  }

  function renderSourceChips() {
    const c = (st.overview && st.overview.counts) || {};
    const chips = [
      ['all', `Todos ${c.total || 0}`],
      ['plan', `Planos ${c.plan || 0}`],
      ['example', `Exemplos ${c.example || 0}`],
      ['world', `Mundo ${c.world || 0}`],
    ];
    const row = $('map-source-chips');
    if (!row) return;
    row.innerHTML = chips.map(([k, lbl]) =>
      `<button type="button" class="btn-chip ${st.filter.source === k ? 'active' : ''}" data-msrc="${k}">${B().esc(lbl)}</button>`
    ).join('');
    row.querySelectorAll('[data-msrc]').forEach((b) => {
      b.addEventListener('click', () => {
        st.filter.source = b.dataset.msrc;
        renderSourceChips();
        renderPlanList();
      });
    });
  }

  function populateBiomeFilter() {
    const sel = $('map-biome-filter');
    if (!sel || !st.overview) return;
    const prev = st.filter.biome;
    sel.innerHTML = '<option value="all">Todos os biomas</option>' +
      (st.overview.biomes || []).map((b) => `<option value="${B().esc(b.id)}">${B().esc(b.id)}</option>`).join('');
    sel.value = prev;
  }

  function filteredPlans() {
    const q = st.filter.q.trim().toLowerCase();
    return st.plans.filter((p) => {
      if (st.filter.source !== 'all' && p.source !== st.filter.source) return false;
      if (st.filter.biome !== 'all' && p.biome !== st.filter.biome) return false;
      if (q) {
        const hay = `${p.id} ${p.name} ${p.biome} ${p.style}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }

  function renderPlanList() {
    const list = filteredPlans();
    const countEl = $('map-list-count');
    if (countEl) countEl.textContent = `${list.length} ${list.length === 1 ? 'plano' : 'planos'}`;
    const el = $('map-list');
    if (!el) return;
    el.innerHTML = list.map((p) => {
      const sz = (p.size && p.size[0]) ? `${p.size[0]}×${p.size[1]}` : `${p.floors}f`;
      return `<button type="button" class="monster-row ${p.id === st.selectedId ? 'active' : ''}" data-mpid="${B().esc(p.id)}">
        <span class="mr-main">
          <span class="mr-name">${B().esc(p.name)}</span>
          <span class="mr-meta mono">${B().esc(p.biome || p.source)} · ${B().esc(sz)}${p.has_boss ? ' · boss' : ''}</span>
        </span>
        <span class="mr-right mono">${B().esc(p.source)}</span>
      </button>`;
    }).join('') || '<div class="muted" style="padding:10px">Nenhum plano encontrado.</div>';
    el.querySelectorAll('[data-mpid]').forEach((b) => {
      b.addEventListener('click', () => selectPlan(b.dataset.mpid));
    });
  }

  async function selectPlan(planId) {
    st.selectedId = planId;
    renderPlanList();
    try {
      const { data } = await B().api(`/api/map/plan?id=${encodeURIComponent(planId)}`);
      st.detail = data;
      st.origModel = JSON.parse(JSON.stringify(data.model || {}));
      st.model = JSON.parse(JSON.stringify(data.model || {}));
      st.seeds = data.last_seeds || null;
      st.preview = null;
      st.activeFloor = 0;
      const metaEl = $('map-preview-meta');
      if (metaEl) metaEl.textContent = '';
      renderFloorTabs();
      markDirty(false);
      renderHeader();
      renderSubtabContent();
      renderValidation();
      renderSeeds();
      drawPreview();
    } catch (e) {
      B().toast(`Plano: ${e.message}`, true);
    }
  }

  function renderHeader() {
    if (!st.detail) return;
    const m = st.detail.meta;
    $('map-title').textContent = m.name;
    $('map-path').textContent = m.rel_path;
    const ro = $('map-ro-badge');
    if (ro) ro.classList.toggle('hidden', !!st.detail.editable);
  }

  function renderSubtabs() {
    const bar = $('map-subtabs');
    if (!bar || !st.overview) return;
    const isEn = B().state.lang === 'en';
    bar.innerHTML = (st.overview.subtabs || []).map((t) =>
      `<button type="button" class="btn-chip ${st.subtab === t.id ? 'active' : ''}" data-mst="${B().esc(t.id)}">${B().esc(isEn ? t.en : t.pt)}</button>`
    ).join('');
    bar.querySelectorAll('[data-mst]').forEach((b) => {
      b.addEventListener('click', () => {
        st.subtab = b.dataset.mst;
        renderSubtabs();
        renderSubtabContent();
      });
    });
  }

  function renderFieldEditor(fieldKey) {
    if (!st.model) return '';
    const spec = ((st.overview && st.overview.subtabs) || [])
      .flatMap((s) => s.fields || [])
      .find((f) => f.key === fieldKey) || { key: fieldKey, type: 'mixed', description: '' };
    const val = st.model[fieldKey];
    const desc = spec.description ? `<div class="muted" style="font-size:11px;margin-top:2px">${B().esc(spec.description)}</div>` : '';
    const isEditable = st.detail && st.detail.editable;
    const dis = isEditable ? '' : 'disabled';

    if (fieldKey === 'biome') {
      const opts = ((st.overview && st.overview.biomes) || []).map((b) =>
        `<option value="${B().esc(b.id)}" ${b.id === val ? 'selected' : ''}>${B().esc(b.id)} (${B().esc(b.kind)})</option>`
      ).join('');
      return `<label class="field"><span>biome</span><select class="select mono" data-mf="${fieldKey}" ${dis}>${opts}</select>${desc}</label>`;
    }
    if (typeof val === 'boolean') {
      return `<label class="field map-bool-row"><input type="checkbox" data-mf-bool="${fieldKey}" ${val ? 'checked' : ''} ${dis}><span>${B().esc(fieldKey)}</span></label>${desc}`;
    }
    if (typeof val === 'number') {
      return `<label class="field"><span>${B().esc(fieldKey)}</span><input type="number" class="input mono" data-mf-num="${fieldKey}" value="${B().esc(val)}" ${dis}>${desc}</label>`;
    }
    if (typeof val === 'string' || val === undefined || val === null) {
      const isSimple = spec.type === 'string' || spec.type === 'integer' || fieldKey === 'style' || fieldKey === 'notes';
      if (isSimple) {
        return `<label class="field"><span>${B().esc(fieldKey)}</span><input type="text" class="input mono" data-mf="${fieldKey}" value="${B().esc(val == null ? '' : val)}" placeholder="(vazio)" ${dis}>${desc}</label>`;
      }
    }
    const jsonTxt = val === undefined ? '' : JSON.stringify(val, null, 2);
    return `<label class="field">
      <span>${B().esc(fieldKey)} <span class="muted mono">(${B().esc(Array.isArray(spec.type) ? spec.type.join('|') : spec.type)})</span></span>
      <textarea class="textarea mono map-json-box" data-mf-json="${fieldKey}" rows="${jsonTxt ? Math.min(10, Math.max(3, jsonTxt.split('\n').length)) : 2}" placeholder="(não definido — informe JSON válido)" ${dis}>${B().esc(jsonTxt)}</textarea>
      ${desc}
    </label>`;
  }

  function bindFieldEditors(container) {
    container.querySelectorAll('[data-mf]').forEach((el) => {
      el.addEventListener('input', () => {
        const k = el.dataset.mf;
        const v = el.value;
        if (v === '' && (k === 'style' || k === 'notes')) delete st.model[k];
        else st.model[k] = v;
        markDirty(true);
      });
    });
    container.querySelectorAll('[data-mf-bool]').forEach((el) => {
      el.addEventListener('change', () => {
        st.model[el.dataset.mfBool] = el.checked;
        markDirty(true);
      });
    });
    container.querySelectorAll('[data-mf-num]').forEach((el) => {
      el.addEventListener('input', () => {
        const k = el.dataset.mfNum;
        if (el.value === '') delete st.model[k];
        else st.model[k] = Number(el.value);
        markDirty(true);
      });
    });
    container.querySelectorAll('[data-mf-json]').forEach((el) => {
      el.addEventListener('change', () => {
        const k = el.dataset.mfJson;
        const raw = el.value.trim();
        if (!raw) {
          delete st.model[k];
          el.classList.remove('input-err');
          markDirty(true);
          return;
        }
        try {
          st.model[k] = JSON.parse(raw);
          el.classList.remove('input-err');
          markDirty(true);
        } catch (_e) {
          el.classList.add('input-err');
          B().toast(`JSON inválido em ${k}`, true);
        }
      });
    });
  }

  function renderStylesSubtab() {
    const ov = st.overview || {};
    const srcs = ov.style_sources || [];
    const cats = ov.categories || ['hunts', 'cidades', 'casas', 'quests', 'cavernas', 'navios'];
    const agg = ov.png_aggregate || {};
    const metrics = agg.metrics || {};
    const palTop = ov.palette_top || [];
    const catOpts = cats.map((c) => `<option value="${B().esc(c)}">${B().esc(c)}</option>`).join('');

    const palHtml = palTop.length
      ? `<div class="chip-row" style="margin-top:4px">${palTop.map((p) => `<span class="badge mono" style="gap:5px"><span class="swatch-dot" style="background:${B().esc(p.hex)};width:10px;height:10px"></span>${B().esc(p.hex)} ${Math.round((p.share || 0) * 100)}%</span>`).join('')}</div>`
      : '';
    const aggHtml = (metrics.mean_luma || palTop.length)
      ? `<div class="card-block" style="gap:6px">
          <div class="card-title">Perfil aprendido (imagens e mapas importados)</div>
          <div class="chip-row mono">
            ${metrics.mean_luma ? `<span class="badge">Luma p50: ${metrics.mean_luma.p50}</span>` : ''}
            ${metrics.floor_wall_contrast ? `<span class="badge">Contraste: ${metrics.floor_wall_contrast.p50}</span>` : ''}
            ${metrics.open_share_est ? `<span class="badge">Área aberta: ${Math.round(metrics.open_share_est.p50 * 100)}%</span>` : ''}
            ${metrics.light_points_per100 ? `<span class="badge">Luzes/100: ${metrics.light_points_per100.p50}</span>` : ''}
          </div>
          ${palHtml}
        </div>`
      : '';

    const rowsHtml = srcs.map((s) => `
      <tr>
        <td class="mono">${B().esc(s.name)}</td>
        <td><span class="badge">${B().esc(s.category)}</span></td>
        <td><span class="badge ${s.priority === 'primary' ? 'badge-gold' : ''}">${s.priority === 'primary' ? 'principal' : 'menor prioridade'}</span></td>
        <td class="mono num">${B().fmtNum(s.tiles)}</td>
        <td class="mono num">${B().fmtNum(s.crops_est)}</td>
        <td class="mono num">${B().fmtNum(s.pickupable_ignored)}</td>
        <td style="white-space:nowrap">
          <span class="badge ${s.badge === 'aprendido' ? 'badge-ok' : ''}">${B().esc(s.badge)}</span>
          ${s.deletable ? `<button type="button" class="btn-chip imp-del-btn" title="Remover importado" data-mdel-name="${B().esc(s.name)}">×</button>` : ''}
        </td>
      </tr>
    `).join('');

    return `
      <div id="map-import-drop" class="card-block">
        <div class="card-title-row">
          <span class="card-title">Biblioteca mista de estilos (.otbm + .png/.webp)</span>
          <span class="muted mono" style="white-space:nowrap">${ov.imported_count || 0} importado(s) · ${ov.configured_dirs || 0} pasta(s)</span>
        </div>
        <p class="muted" style="font-size:12px;margin:0">
          Importe arquivos <code>.otbm</code>, <code>.png</code> ou <code>.webp</code> direto aqui (salvos localmente em <code>tools/forge/data/imports/maps</code>, fora do git), ou adicione pastas somente leitura em <code>map_style_dirs</code>.
          Cortes <code>.otbm</code> filtram itens pegáveis; imagens entram com menor prioridade.
        </p>
        <div class="map-learn-bar">
          <input id="map-import-input" type="file" multiple class="hidden" accept=".otbm,.png,.webp">
          <select id="map-import-cat" class="select" style="width:auto">${catOpts}</select>
          <button id="btn-map-import" class="btn btn-primary" type="button">Importar mapa/imagem</button>
          <label class="field-inline"><span>.png sqm</span><input id="map-learn-sqm" class="input mono" type="number" min="8" max="128" value="32" style="width:68px"><span>px</span></label>
          <label class="field-inline"><input id="map-learn-main" type="checkbox"><span>usar mapa principal</span></label>
          <button id="btn-map-rescan" class="btn btn-secondary" type="button">Reescanear</button>
          <button id="btn-map-learn" class="btn btn-secondary" type="button">Aprender</button>
        </div>
        <div class="import-dropzone">Arraste <code>.otbm</code>, <code>.png</code> ou <code>.webp</code> para este cartão para importar e aprender automaticamente.</div>
        <div class="chip-row">${cats.map((c) => `<span class="badge">${B().esc(c)}</span>`).join('')}</div>
      </div>
      ${aggHtml}
      <div class="card-block">
        ${renderFieldEditor('style')}
      </div>
      <div class="card-block table-wrap">
        <table class="data-table">
          <thead><tr><th>Fonte</th><th>Tipo</th><th>Prioridade</th><th>Tiles</th><th>Recortes</th><th>Pegáveis ign.</th><th>Status</th></tr></thead>
          <tbody>${rowsHtml || '<tr><td colspan="7" class="muted">Nenhuma fonte encontrada.</td></tr>'}</tbody>
        </table>
      </div>
    `;
  }

  function renderBiomesSubtab() {
    const biomes = (st.overview && st.overview.biomes) || [];
    const cards = biomes.map((b) => `
      <div class="sys-card">
        <div class="sys-card-head">
          <span style="display:flex;align-items:center;gap:8px">
            <span class="swatch-dot" style="background:${B().esc(b.color)}"></span>
            <strong class="mono">${B().esc(b.id)}</strong>
          </span>
          <span class="badge">${B().esc(b.kind || 'area')} · z${B().esc(b.z ?? '?')}</span>
        </div>
        <div class="muted" style="font-size:11.5px">${B().esc(b.desc || b.theme || '')}</div>
        <div class="mono muted" style="font-size:10.5px">${B().esc((b.families || []).join(', '))}</div>
      </div>
    `).join('');
    return `
      <div class="card-block">${renderFieldEditor('biome')}</div>
      <div class="systems-grid">${cards}</div>
    `;
  }

  function renderMonstersSubtab() {
    const spawns = (st.model && Array.isArray(st.model.spawns)) ? st.model.spawns : [];
    const names = {};
    spawns.forEach((sp) => {
      const m = sp.monster || sp.name || '?';
      names[m] = (names[m] || 0) + (Number(sp.count) || 1);
    });
    const boss = st.model && st.model.boss ? st.model.boss : null;
    const rows = Object.entries(names).sort((a, b) => b[1] - a[1]).map(([n, c]) =>
      `<tr><td>${B().esc(n)}</td><td class="mono num">${c}</td></tr>`
    ).join('');
    return `
      <div class="card-block">
        <div class="card-title">Monstros do plano</div>
        ${boss ? `<div class="val-row ok" style="margin-bottom:8px">Boss: <strong>${B().esc(boss.monster || '?')}</strong> ${boss.title ? `— ${B().esc(boss.title)}` : ''}</div>` : ''}
        <table class="data-table">
          <thead><tr><th>Monstro</th><th>Quantidade</th></tr></thead>
          <tbody>${rows || '<tr><td colspan="2" class="muted">Nenhum monstro registrado nos spawns.</td></tr>'}</tbody>
        </table>
      </div>
    `;
  }

  function renderRulesSubtab() {
    const rules = (st.overview && st.overview.rules) || [];
    const prefabs = (st.overview && st.overview.prefabs) || [];
    return `
      <div class="card-block">
        <div class="card-title">Regras de forma e qualidade (docs/MAP_GUIDE.md)</div>
        <ul class="help-list">
          <li>Nenhum item pegável solto no chão.</li>
          <li>Todo ID gerado possui sprite válida no par.</li>
          <li>Todo buraco ou escada tem retorno no andar inferior.</li>
          <li>Casas fechadas e hunts alcançáveis a partir da entrada.</li>
          <li>Nenhum recorte literal copiado de mapa de referência.</li>
        </ul>
      </div>
      <div class="card-block">
        <div class="card-title">Limites de silhueta (shape_rules.json)</div>
        <table class="data-table">
          <thead><tr><th>Regra</th><th>Limite</th></tr></thead>
          <tbody>${rules.map((r) => `<tr><td class="mono">${B().esc(r.key)}</td><td class="mono">${B().esc(r.value)}</td></tr>`).join('') || '<tr><td colspan="2" class="muted">—</td></tr>'}</tbody>
        </table>
      </div>
      <div class="card-block">
        <div class="card-title">Prefabs e salas (${prefabs.length})</div>
        <div class="chip-row">${prefabs.map((p) => `<span class="badge mono">${B().esc(p.name)}</span>`).join('')}</div>
      </div>
    `;
  }

  function renderSubtabContent() {
    const body = $('map-editor-body');
    if (!body) return;
    if (!st.model) {
      body.innerHTML = '<div class="muted">Selecione um plano à esquerda.</div>';
      return;
    }
    if (st.subtab === 'styles') {
      body.innerHTML = renderStylesSubtab();
      bindFieldEditors(body);
      const btnRescan = $('btn-map-rescan');
      const btnLearn = $('btn-map-learn');
      const btnImp = $('btn-map-import');
      const inpImp = $('map-import-input');
      const dropCard = $('map-import-drop');
      if (btnRescan) btnRescan.addEventListener('click', () => runLearnJob());
      if (btnLearn) btnLearn.addEventListener('click', () => runLearnJob());
      if (btnImp && inpImp) {
        btnImp.addEventListener('click', () => { inpImp.value = ''; inpImp.click(); });
        inpImp.addEventListener('change', () => uploadMapFiles(inpImp.files));
      }
      if (dropCard) {
        dropCard.addEventListener('dragover', (e) => { e.preventDefault(); dropCard.classList.add('drop-active'); });
        dropCard.addEventListener('dragleave', () => dropCard.classList.remove('drop-active'));
        dropCard.addEventListener('drop', (e) => {
          e.preventDefault();
          dropCard.classList.remove('drop-active');
          if (e.dataTransfer && e.dataTransfer.files) uploadMapFiles(e.dataTransfer.files);
        });
      }
      body.querySelectorAll('[data-mdel-name]').forEach((b) => {
        b.addEventListener('click', () => deleteImportedMap(b.dataset.mdelName));
      });
      return;
    }
    if (st.subtab === 'biomes') {
      body.innerHTML = renderBiomesSubtab();
      bindFieldEditors(body);
      return;
    }
    if (st.subtab === 'monsters') {
      body.innerHTML = renderMonstersSubtab();
      return;
    }
    if (st.subtab === 'rules') {
      body.innerHTML = renderRulesSubtab();
      return;
    }
    const stInfo = ((st.overview && st.overview.subtabs) || []).find((x) => x.id === st.subtab);
    const fields = stInfo ? (stInfo.fields || []) : [];
    const html = `
      <div class="card-block">
        <div class="card-title">${B().esc(stInfo ? stInfo.pt : st.subtab)}</div>
        <div class="form-grid">${fields.map((f) => renderFieldEditor(f.key)).join('') || '<div class="muted">Sem campos editáveis nesta sub-aba.</div>'}</div>
      </div>
    `;
    body.innerHTML = html;
    bindFieldEditors(body);
  }

  function renderValidation() {
    const el = $('map-validation');
    if (!el || !st.detail) return;
    const v = st.detail.validation || { ok: true, errors: [], warnings: [] };
    const rows = [];
    if (st.preview) {
      rows.push(`<div class="val-row ok" style="display:block">Nota seed: <strong class="mono">${st.preview.score}/100</strong> · <span class="mono">${B().fmtNum((st.preview.stats || {}).walkable || 0)}</span> tiles</div>`);
      (st.preview.qa || []).forEach((q) => {
        const cls = q.level === 'ERROR' ? 'err' : 'warn';
        rows.push(`<div class="val-row ${cls}">${q.level === 'ERROR' ? '✗' : '⚠'} ${B().esc(q.message)}</div>`);
      });
    }
    (v.errors || []).forEach((e) => rows.push(`<div class="val-row err">✗ ${B().esc(e)}</div>`));
    (v.warnings || []).forEach((w) => rows.push(`<div class="val-row warn">⚠ ${B().esc(w)}</div>`));
    if (!rows.length) rows.push('<div class="val-row ok">✓ Plano válido no schema.</div>');
    el.innerHTML = rows.join('');
  }

  async function renderLivePreview(seedOverride = null) {
    if (!st.selectedId || !st.detail) return;
    if (st.detail.meta.source === 'world') {
      B().toast('Prévia disponível apenas para planos de área.', true);
      return;
    }
    const btn = $('btn-map-preview');
    if (btn) btn.disabled = true;
    try {
      const { ok, data } = await B().api('/api/map/preview', {
        method: 'POST',
        body: { id: st.selectedId, seed: seedOverride, model: st.model },
        allowError: true,
      });
      if (!ok) {
        B().toast(data.error || 'Falha na prévia.', true);
        return;
      }
      st.preview = data;
      st.activeFloor = 0;
      renderFloorTabs();
      drawPreview();
      renderValidation();
      B().toast(`Prévia pronta (seed ${data.seed}, nota ${data.score}).`);
    } finally {
      if (btn) btn.disabled = false;
    }
  }

  function renderFloorTabs() {
    const bar = $('map-floor-tabs');
    if (!bar) return;
    if (!st.preview || !(st.preview.floors || []).length) {
      bar.innerHTML = '';
      return;
    }
    bar.innerHTML = st.preview.floors.map((f, idx) =>
      `<button type="button" class="btn-chip ${idx === st.activeFloor ? 'active' : ''}" data-mfl="${idx}">F${f.floor} (z${f.z})</button>`
    ).join('');
    bar.querySelectorAll('[data-mfl]').forEach((b) => {
      b.addEventListener('click', () => {
        st.activeFloor = Number(b.dataset.mfl);
        renderFloorTabs();
        drawPreview();
      });
    });
  }

  function drawPreview() {
    const canvas = $('map-canvas');
    const empty = $('map-canvas-empty');
    if (!canvas) return;
    if (!st.preview || !(st.preview.floors || []).length) {
      canvas.classList.add('hidden');
      if (empty) empty.classList.remove('hidden');
      return;
    }
    canvas.classList.remove('hidden');
    if (empty) empty.classList.add('hidden');
    const fl = st.preview.floors[st.activeFloor] || st.preview.floors[0];
    const upper = st.upperGhost ? st.preview.floors[st.activeFloor + 1] : null;
    const scale = st.zoom;
    canvas.width = fl.w * scale;
    canvas.height = fl.h * scale;
    const ctx = canvas.getContext('2d');
    const pal = {
      '0': '#0e0c0a',
      '1': st.preview.biome_color || '#6f624e',
      '2': '#2f2924',
      '3': '#3d6b8e',
      '4': '#24547a',
      '5': '#b84522',
      '6': '#161214',
      '7': '#8c7a5b',
      '8': '#a17f47',
      '9': '#d6a24a',
    };
    ctx.fillStyle = pal['0'];
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    for (let y = 0; y < fl.h; y++) {
      const row = fl.rows[y] || '';
      for (let x = 0; x < fl.w; x++) {
        const ch = row[x] || '0';
        if (ch === '0') continue;
        ctx.fillStyle = pal[ch] || '#6f624e';
        ctx.fillRect(x * scale, y * scale, scale, scale);
      }
    }
    if (upper) {
      ctx.save();
      ctx.globalAlpha = 0.42;
      for (let y = 0; y < Math.min(fl.h, upper.h); y++) {
        const row = upper.rows[y] || '';
        for (let x = 0; x < Math.min(fl.w, upper.w); x++) {
          const ch = row[x] || '0';
          if (ch === '0') continue;
          ctx.fillStyle = pal[ch] || '#8c7a5b';
          ctx.fillRect(x * scale, y * scale, scale, scale);
        }
      }
      ctx.restore();
    }
    const markerColors = {
      entry: '#5fbf77',
      exit: '#e0a43a',
      boss: '#e0574f',
      chest: '#d6a24a',
      npc: '#5aa9e6',
      spawn: '#f0b8a8',
    };
    (fl.markers || []).forEach((m) => {
      ctx.fillStyle = markerColors[m.kind] || '#ece4d8';
      const r = m.kind === 'spawn' ? Math.max(1, scale * 0.65) : Math.max(3, scale * 1.4);
      ctx.fillRect(m.x * scale - r / 2, m.y * scale - r / 2, r, r);
    });
    const meta = $('map-preview-meta');
    if (meta) {
      meta.textContent = `seed ${st.preview.seed} · z${fl.z} · ${fl.w}×${fl.h} · nota ${st.preview.score}`;
    }
  }

  function renderSeeds() {
    const grid = $('map-seeds-grid');
    if (!grid) return;
    if (!st.seeds || !(st.seeds.cards || []).length) {
      grid.innerHTML = '<div class="muted" style="font-size:11.5px;grid-column:1/-1">Clique em <strong>8 seeds</strong> para ranquear variações.</div>';
      return;
    }
    grid.innerHTML = st.seeds.cards.map((c) => `
      <button type="button" class="seed-card" data-mseed="${c.seed}">
        <canvas class="seed-thumb" data-sk="${c.k}" width="${c.thumb_w || 1}" height="${c.thumb_h || 1}"></canvas>
        <div class="seed-meta mono">
          <span>#${c.k} · ${c.score}</span>
          <span class="muted">${c.seed}</span>
        </div>
      </button>
    `).join('');
    grid.querySelectorAll('.seed-thumb').forEach((cv) => {
      const k = Number(cv.dataset.sk);
      const card = st.seeds.cards.find((x) => x.k === k);
      if (!card || !card.thumb_w) return;
      const ctx = cv.getContext('2d');
      const bc = card.biome_color || '#6f624e';
      for (let y = 0; y < card.thumb_h; y++) {
        const row = card.thumb_rows[y] || '';
        for (let x = 0; x < card.thumb_w; x++) {
          const ch = row[x] || '0';
          ctx.fillStyle = ch === '0' ? '#0e0c0a' : ch === '2' ? '#2f2924' : ch === '3' ? '#3d6b8e' : ch === '9' ? '#d6a24a' : bc;
          ctx.fillRect(x, y, 1, 1);
        }
      }
    });
    grid.querySelectorAll('[data-mseed]').forEach((btn) => {
      btn.addEventListener('click', async () => {
        const seed = Number(btn.dataset.mseed);
        if (st.model && st.detail && st.detail.editable) {
          st.model.seed = seed;
          markDirty(true);
          renderSubtabContent();
        }
        await renderLivePreview(seed);
      });
    });
  }

  function pollJob(jobId, kind) {
    clearTimeout(st.jobPoll);
    st.activeJobKind = kind;
    B().pollJobs();
    const tick = async () => {
      try {
        const { data } = await B().api(`/api/jobs/${jobId}`);
        if (data.status === 'running' || data.status === 'pending') {
          st.jobPoll = setTimeout(tick, 600);
          return;
        }
        if (data.status === 'passed' && data.result) {
          if (kind === 'seeds') {
            st.seeds = data.result;
            renderSeeds();
            B().toast(`8 seeds avaliadas para ${st.selectedId}.`);
          } else if (kind === 'compile') {
            B().toast(`Compilado: ${data.result.out_dir} (pegáveis: ${data.result.pickupable_report.pickupable_ignored})`);
          } else if (kind === 'learn') {
            B().toast(`Biblioteca: ${data.result.learned} novo(s), ${data.result.reused} em cache.`);
            await loadAll(st.selectedId);
          }
        } else if (data.status === 'failed') {
          B().toast(data.output || 'Job falhou.', true);
        }
        B().pollJobs();
      } catch (_e) {}
    };
    st.jobPoll = setTimeout(tick, 500);
  }

  async function runSeedsJob() {
    if (!st.selectedId) return;
    const { ok, data } = await B().api('/api/map/seeds', {
      method: 'POST',
      body: { id: st.selectedId, count: 8 },
      allowError: true,
    });
    if (!ok) { B().toast(data.error || 'Erro ao iniciar seeds.', true); return; }
    B().toast('Avaliando 8 seeds em segundo plano...');
    pollJob(data.id, 'seeds');
  }

  async function runCompileJob() {
    if (!st.selectedId) return;
    const { ok, data } = await B().api('/api/map/compile', {
      method: 'POST',
      body: { id: st.selectedId, seed: st.model ? st.model.seed : null },
      allowError: true,
    });
    if (!ok) { B().toast(data.error || 'Erro ao compilar.', true); return; }
    B().toast('Compilando .otbm em tools/forge/out/...');
    pollJob(data.id, 'compile');
  }

  async function runLearnJob() {
    const sqm = Number(($('map-learn-sqm') && $('map-learn-sqm').value) || 32);
    const inc = !!($('map-learn-main') && $('map-learn-main').checked);
    const { ok, data } = await B().api('/api/map/learn', {
      method: 'POST',
      body: { sqm_px: sqm, include_main_map: inc },
      allowError: true,
    });
    if (!ok) { B().toast(data.error || 'Erro ao aprender estilos.', true); return; }
    B().toast('Escaneando biblioteca de estilos...');
    pollJob(data.id, 'learn');
  }

  async function uploadMapFiles(fileList) {
    const files = Array.from(fileList || []);
    if (!files.length) return;
    const cat = ($('map-import-cat') && $('map-import-cat').value) || 'hunts';
    let okCount = 0;
    const errs = [];
    for (const file of files) {
      try {
        const url = `/api/study/import?bucket=maps&category=${encodeURIComponent(cat)}&filename=${encodeURIComponent(file.name)}`;
        const resp = await fetch(url, { method: 'POST', body: file });
        const data = await resp.json().catch(() => ({}));
        if (!resp.ok || !data.ok) errs.push(`${file.name}: ${data.error || resp.statusText}`);
        else okCount += 1;
      } catch (e) {
        errs.push(`${file.name}: ${e.message}`);
      }
    }
    if (okCount) {
      B().toast(`${okCount} mapa/imagem importado(s). Aprendendo...`);
      await runLearnJob();
    }
    if (errs.length) B().toast(errs[0], true);
  }

  async function deleteImportedMap(name) {
    const { ok, data } = await B().api('/api/study/import/delete', {
      method: 'POST',
      body: { bucket: 'maps', name },
      allowError: true,
    });
    if (!ok || !data.ok) { B().toast(data.error || 'Erro ao remover mapa.', true); return; }
    B().toast(`Removido: ${name}`);
    await loadAll(st.selectedId);
  }

  async function openDiffAndSave() {
    if (!st.selectedId || !st.detail || !st.detail.editable || !st.dirty) return;
    const { ok, data } = await B().api('/api/map/diff', {
      method: 'POST',
      body: { id: st.selectedId, model: st.model },
      allowError: true,
    });
    if (!ok) { B().toast(data.error || 'Falha no diff.', true); return; }
    B().openDiffModal(data, async () => {
      const { ok: sok, data: sdata } = await B().api('/api/map/save', {
        method: 'POST',
        body: { id: st.selectedId, model: st.model },
        allowError: true,
      });
      if (!sok || !sdata.ok) { B().toast(sdata.error || 'Erro ao gravar plano.', true); return; }
      B().closeModals();
      B().toast(`Plano salvo (${sdata.backup}).`);
      await B().refreshAll();
      await loadAll(st.selectedId);
    });
  }

  function openNewModal(dupSource = '') {
    $('mcr-id').value = '';
    $('mcr-source').innerHTML = '<option value="">(template padrão)</option>' +
      st.plans.filter((p) => p.source !== 'world').map((p) =>
        `<option value="${B().esc(p.id)}" ${p.id === dupSource ? 'selected' : ''}>${B().esc(p.name)}</option>`
      ).join('');
    $('mcr-error').classList.add('hidden');
    B().openModal('modal-map-new');
    setTimeout(() => $('mcr-id').focus(), 20);
  }

  async function confirmCreate() {
    const id = $('mcr-id').value.trim().toLowerCase();
    const src = $('mcr-source').value;
    const { ok, data } = await B().api('/api/map/create', {
      method: 'POST',
      body: { id, source_id: src },
      allowError: true,
    });
    if (!ok || !data.ok) {
      $('mcr-error').textContent = data.error || 'Erro ao criar plano.';
      $('mcr-error').classList.remove('hidden');
      return;
    }
    B().closeModals();
    B().toast(`Plano criado: ${data.id}`);
    await B().refreshAll();
    await loadAll(data.id);
  }

  function bind() {
    $('map-search').addEventListener('input', (e) => { st.filter.q = e.target.value; renderPlanList(); });
    $('map-biome-filter').addEventListener('change', (e) => { st.filter.biome = e.target.value; renderPlanList(); });
    $('btn-map-new').addEventListener('click', () => openNewModal(''));
    $('btn-map-dup').addEventListener('click', () => openNewModal(st.selectedId || ''));
    $('btn-mcr-confirm').addEventListener('click', confirmCreate);
    $('btn-map-preview').addEventListener('click', () => renderLivePreview(null));
    $('btn-map-seeds').addEventListener('click', runSeedsJob);
    $('btn-map-compile').addEventListener('click', runCompileJob);
    $('btn-map-run-ci').addEventListener('click', async () => {
      await B().api('/api/checks/run', { method: 'POST', body: { target: 'map' } });
      B().toast('Checagens de mapa iniciadas.');
      B().pollJobs();
    });
    $('map-upper-ghost').addEventListener('change', (e) => { st.upperGhost = e.target.checked; drawPreview(); });
    $('btn-map-zoom').addEventListener('click', () => {
      st.zoom = st.zoom === 1 ? 2 : (st.zoom === 2 ? 3 : 1);
      $('btn-map-zoom').textContent = `${st.zoom}×`;
      drawPreview();
    });
  }

  window.ForgeMap = { activate, reload, syncSaveButton, openDiffAndSave, selectPlan };
})();
