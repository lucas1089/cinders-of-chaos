(() => {
  'use strict';

  const B = () => window.ForgeBridge;
  const $ = (id) => document.getElementById(id);

  const FILTER_CHIPS = [
    ['all', 'Todos'],
    ['attack', 'Ataque'],
    ['healing', 'Cura'],
    ['support', 'Suporte'],
    ['monster', 'Monstro'],
    ['has_forms', 'Forms'],
    ['has_awakened', 'Despertar'],
    ['has_preview', 'Prévia'],
  ];

  const SUBTABS = [
    ['xml', 'XML'],
    ['forms', 'Forms'],
    ['awakened', 'Despertar'],
    ['fx', 'Efeitos'],
    ['raw', 'XML isolado'],
  ];

  const ELEM_COLORS = {
    fire: '#e07a5f',
    ice: '#6cc4e8',
    energy: '#b78be0',
    earth: '#7fbf5f',
    death: '#9b72cf',
    holy: '#f0cf65',
    physical: '#d4c9bc',
    drown: '#5aa9e6',
    water: '#5aa9e6',
    healing: '#5fbf77',
    arcane: '#a991f7',
  };

  const FLAG_ATTRS = [
    ['needtarget', 'Alvo obrigatório'],
    ['selftarget', 'Auto-alvo'],
    ['blockwalls', 'Bloqueia parede'],
    ['direction', 'Direcional'],
    ['params', 'Recebe nome'],
    ['needweapon', 'Exige arma'],
    ['aggressive', 'Agressiva'],
    ['premium', 'Premium'],
    ['needlearn', 'Exige aprender'],
  ];

  const state = {
    loaded: false,
    meta: null,
    filter: { q: '', key: 'all', vocation: 'all', sort: 'id', page: 1, page_size: 80 },
    list: [],
    counts: {},
    total: 0,
    totalPages: 1,
    selected: null,
    detail: null,
    origEntry: null,
    entry: null,
    subtab: 'xml',
    dirty: false,
    rawEdit: false,
    rawText: '',
    validation: { ok: true, errors: [], warnings: [] },
    stagePlaying: true,
    stageTimer: null,
    stageMs: 0,
    stageMaxMs: 1200,
    searchTimer: null,
    dmgTimer: null,
  };

  function esc(s) { return B().esc(s); }

  function syncSaveButton() {
    if (B().state.tab !== 'spells') return;
    const editable = !!(state.detail && state.detail.editable);
    $('btn-save').disabled = !editable || !state.dirty || !state.validation.ok;
  }

  function markDirty() {
    state.dirty = true;
    $('sp-dirty-badge').classList.remove('hidden');
    $('btn-sp-revert').classList.remove('hidden');
    validateLive();
    syncSaveButton();
  }

  async function validateLive() {
    if (!state.detail || !state.detail.editable || !state.entry) {
      state.validation = { ok: true, errors: [], warnings: [] };
      renderValidation();
      return;
    }
    try {
      const { data } = await B().api('/api/spells/validate', {
        method: 'POST',
        body: { entry: state.entry, is_new: false },
      });
      state.validation = data;
      renderValidation();
      syncSaveButton();
    } catch (_) {}
  }

  function renderValidation() {
    const el = $('sp-validation-list');
    if (!el) return;
    const errs = state.validation.errors || [];
    const warns = state.validation.warnings || [];
    if (!errs.length && !warns.length) {
      el.innerHTML = '<div class="val-row ok">✓ Nenhum erro nas regras locais de magia.</div>';
      return;
    }
    el.innerHTML = errs.map((e) => `<div class="val-row err">✗ ${esc(e.message)}</div>`).join('')
      + warns.map((w) => `<div class="val-row warn">⚠ ${esc(w.message)}</div>`).join('');
  }

  function renderFilterChips() {
    const el = $('spell-filter-chips');
    el.innerHTML = FILTER_CHIPS.map(([k, lbl]) => {
      const c = state.counts[k] !== undefined ? state.counts[k] : '';
      return `<button type="button" class="btn-chip ${state.filter.key === k ? 'active' : ''}" data-sf="${k}">${esc(lbl)}${c !== '' ? ` <span class="mono muted">${c}</span>` : ''}</button>`;
    }).join('');
    el.querySelectorAll('[data-sf]').forEach((btn) => {
      btn.addEventListener('click', () => {
        state.filter.key = btn.dataset.sf;
        state.filter.page = 1;
        loadList();
      });
    });
  }

  function renderList() {
    $('spell-list-count').textContent = `${state.total} magias`;
    $('spell-page-info').textContent = `pág ${state.filter.page}/${state.totalPages}`;
    $('btn-spell-prev').disabled = state.filter.page <= 1;
    $('btn-spell-next').disabled = state.filter.page >= state.totalPages;
    const el = $('spell-list');
    if (!state.list.length) {
      el.innerHTML = '<div class="muted" style="padding:12px">Nenhuma magia encontrada.</div>';
      return;
    }
    el.innerHTML = state.list.map((sp) => {
      const active = state.selected && state.selected.source === sp.source && String(state.selected.id) === String(sp.source === 'monster' ? sp.name : sp.id);
      const col = ELEM_COLORS[sp.element] || '#9a8f82';
      const right = sp.source === 'monster'
        ? `<span class="badge">${sp.monster_uses}×</span>`
        : `<span class="mono muted">lv ${sp.level}</span>`;
      return `<button type="button" class="monster-row ${active ? 'active' : ''}" data-src="${sp.source}" data-id="${esc(sp.source === 'monster' ? sp.name : sp.id)}">
        <div class="mr-main">
          <span class="mr-name"><span style="color:${col};margin-right:4px">●</span>${esc(sp.name)}</span>
          <span class="mr-meta mono">${sp.source === 'monster' ? 'builtin' : `#${sp.id} · ${esc(sp.words || sp.group)}`}</span>
        </div>
        <div class="mr-right">${right}</div>
      </button>`;
    }).join('');
    el.querySelectorAll('[data-id]').forEach((btn) => {
      btn.addEventListener('click', () => { if (me.leave()) selectSpell(btn.dataset.id, btn.dataset.src); });
    });
  }

  async function loadMeta() {
    if (state.meta) return;
    const { data } = await B().api('/api/spells/meta');
    state.meta = data;
    const vocs = data.vocations || [];
    $('spell-voc-filter').innerHTML = '<option value="all">Todas as classes</option>' + vocs.map((v) => `<option value="${esc(v)}">${esc(v)}</option>`).join('');
    $('sp-calc-voc').innerHTML = vocs.map((v) => `<option value="${esc(v)}">${esc(v)}</option>`).join('');
  }

  async function loadList() {
    const p = new URLSearchParams({
      q: state.filter.q,
      filter: state.filter.key,
      vocation: state.filter.vocation,
      sort: state.filter.sort,
      page: String(state.filter.page),
      page_size: String(state.filter.page_size),
    });
    const { data } = await B().api(`/api/spells/list?${p.toString()}`);
    state.list = data.items || [];
    state.counts = data.counts || {};
    state.total = data.total || 0;
    state.totalPages = data.total_pages || 1;
    renderFilterChips();
    renderList();
  }

  const me = window.ForgeBridge.page({ tab: 'spells', dirty: () => state.dirty, loaded: () => state.loaded, now: true, reload: () => reload() });
  async function selectSpell(id, source = 'player') {
    const mine = state.asked = (state.asked || 0) + 1, { data } = await B().api(`/api/spells/detail?id=${encodeURIComponent(id)}&source=${encodeURIComponent(source)}`);
    if (mine !== state.asked) return; // another spell was chosen meanwhile
    state.selected = { id, source };
    state.detail = data;
    state.origEntry = JSON.parse(JSON.stringify(data.entry));
    state.entry = JSON.parse(JSON.stringify(data.entry));
    state.dirty = false;
    state.rawEdit = false;
    state.rawText = data.entry.raw_block || '';
    state.validation = { ok: true, errors: [], warnings: [] };
    renderList();
    renderEditor();
    renderValidation();
    if (data.source === 'player') {
      const vocHint = (data.entry.vocations && data.entry.vocations[0]) || 'Warrior';
      $('sp-calc-voc').value = vocHint;
      const lvlHint = Math.max(100, Number((data.entry.attrs && data.entry.attrs.level) || 500));
      $('sp-calc-lvl').value = String(lvlHint);
      $('sp-calc-ml').value = String(Math.max(10, Math.round(lvlHint * 0.16)));
      renderDamageBox(data.damage_sample);
    } else {
      $('sp-dmg-box').innerHTML = '<span class="muted">Magia interna de monstro (sem fórmula de jogador).</span>';
    }
    setupStage(data.preview, data.element);
    syncSaveButton();
  }

  function renderSubtabs() {
    const el = $('spell-subtabs');
    el.innerHTML = SUBTABS.map(([k, lbl]) => {
      let badge = '';
      if (k === 'forms' && state.detail && state.detail.forms.length) badge = ` <span class="mono muted">${state.detail.forms.length}</span>`;
      if (k === 'awakened' && state.detail && state.detail.awakened.length) badge = ` <span class="mono muted">${state.detail.awakened.length}</span>`;
      return `<button type="button" class="subtab ${state.subtab === k ? 'active' : ''}" data-sst="${k}">${esc(lbl)}${badge}</button>`;
    }).join('');
    el.querySelectorAll('[data-sst]').forEach((btn) => {
      btn.addEventListener('click', () => {
        state.subtab = btn.dataset.sst;
        renderSubtabs();
        renderSubtabBody();
      });
    });
  }

  function renderEditor() {
    if (!state.detail) {
      $('spell-editor-empty').classList.remove('hidden');
      $('spell-editor-content').classList.add('hidden');
      return;
    }
    $('spell-editor-empty').classList.add('hidden');
    $('spell-editor-content').classList.remove('hidden');
    const a = state.entry.attrs || {};
    $('sp-title').textContent = a.name || `Spell #${state.entry.spellid}`;
    $('sp-source-badge').textContent = state.detail.source === 'player' ? `spellid #${state.entry.spellid}` : 'XML_BUILTIN';
    $('sp-group-badge').textContent = a.group || 'attack';
    $('sp-file').textContent = state.detail.file || '';
    $('sp-dirty-badge').classList.toggle('hidden', !state.dirty);
    $('btn-sp-revert').classList.toggle('hidden', !state.dirty);
    $('btn-sp-draw').classList.toggle('hidden', !(state.detail && state.detail.drawable));
    $('sp-readonly-banner').classList.toggle('hidden', state.detail.editable);
    renderSubtabs();
    renderSubtabBody();
  }

  function renderSubtabBody() {
    const body = $('spell-editor-body');
    const d = state.detail;
    const ro = !d.editable;

    if (state.subtab === 'xml') {
      const a = state.entry.attrs || {};
      if (!d.editable) {
        const uses = d.monster_uses || [];
        body.innerHTML = `<div class="form-grid">
          <div class="muted">Usada por <strong>${uses.length}</strong> monstros no repositório:</div>
          <div class="used-list">${uses.slice(0, 60).map((u) =>
            `<div class="used-row"><button type="button" class="used-link" data-jump-m="${esc(u.id)}">${esc(u.name)}</button><span class="muted mono">${esc(u.bucket)}</span></div>`
          ).join('') || '<div class="muted">(sem ocorrências diretas nos XMLs carregados)</div>'}</div>
        </div>`;
        body.querySelectorAll('[data-jump-m]').forEach((btn) => {
          btn.addEventListener('click', () => {
            B().switchTab('monsters');
            B().selectMonster(btn.dataset.jumpM);
          });
        });
        return;
      }

      const vocs = (state.meta && state.meta.vocations) || [];
      const activeVocs = new Set(state.entry.vocations || []);
      body.innerHTML = `<div class="form-grid">
        <div class="field-row">
          <label class="field"><span>Nome</span><input class="input" data-sa="name" value="${esc(a.name || '')}"></label>
          <label class="field"><span>Palavras (incantation)</span><input class="input mono" data-sa="words" value="${esc(a.words || '')}"></label>
        </div>
        <div class="field-row-3">
          <label class="field"><span>Grupo</span><select class="select" data-sa="group">
            ${['attack', 'healing', 'support'].map((g) => `<option value="${g}" ${a.group === g ? 'selected' : ''}>${g}</option>`).join('')}
          </select></label>
          <label class="field"><span>Nível</span><input class="input mono" type="number" min="1" max="10000" data-sa="level" value="${esc(a.level || '1')}"></label>
          <label class="field"><span>Mana</span><input class="input mono" type="number" min="0" max="100000" data-sa="mana" value="${esc(a.mana || '0')}"></label>
        </div>
        <div class="field-row-3">
          <label class="field"><span>Cooldown (ms)</span><input class="input mono" type="number" min="0" data-sa="cooldown" value="${esc(a.cooldown || '2000')}"></label>
          <label class="field"><span>Group CD (ms)</span><input class="input mono" type="number" min="0" data-sa="groupcooldown" value="${esc(a.groupcooldown || '2000')}"></label>
          <label class="field"><span>Alcance (range)</span><input class="input mono" type="number" min="0" max="12" data-sa="range" value="${esc(a.range || '')}" placeholder="(vazio)"></label>
        </div>
        <label class="field"><span>Script Lua</span><input class="input mono" data-sa="script" value="${esc(a.script || '')}"></label>
        <div class="field">
          <span>Flags do XML</span>
          <div class="voc-check-grid">
            ${FLAG_ATTRS.map(([fk, fl]) => {
              const on = a[fk] === '1';
              return `<button type="button" class="voc-pill ${on ? 'active' : ''}" data-sflag="${fk}">${esc(fl)}</button>`;
            }).join('')}
          </div>
        </div>
        <div class="field">
          <span>Vocações permitidas (${activeVocs.size})</span>
          <div class="voc-check-grid">
            ${vocs.map((v) => `<button type="button" class="voc-pill ${activeVocs.has(v) ? 'active' : ''}" data-svoc="${esc(v)}">${esc(v)}</button>`).join('')}
          </div>
        </div>
        ${d.script_meta && d.script_meta.formula_excerpt ? `
          <div class="field">
            <span>Fórmula no script (${esc(d.script_meta.area || 'sem área')} · ${esc(d.element || '—')})</span>
            <pre class="lua-excerpt">${esc(d.script_meta.formula_excerpt)}</pre>
          </div>` : ''}
      </div>`;

      body.querySelectorAll('[data-sa]').forEach((inp) => {
        inp.addEventListener('input', () => {
          const k = inp.dataset.sa;
          if (inp.value.trim() === '' && k === 'range') {
            delete state.entry.attrs[k];
          } else {
            state.entry.attrs[k] = inp.value;
          }
          $('sp-title').textContent = state.entry.attrs.name || `Spell #${state.entry.spellid}`;
          $('sp-group-badge').textContent = state.entry.attrs.group || 'attack';
          markDirty();
        });
      });
      body.querySelectorAll('[data-sflag]').forEach((btn) => {
        btn.addEventListener('click', () => {
          const k = btn.dataset.sflag;
          if (state.entry.attrs[k] === '1') {
            delete state.entry.attrs[k];
            btn.classList.remove('active');
          } else {
            state.entry.attrs[k] = '1';
            btn.classList.add('active');
          }
          markDirty();
        });
      });
      body.querySelectorAll('[data-svoc]').forEach((btn) => {
        btn.addEventListener('click', () => {
          const v = btn.dataset.svoc;
          const set = new Set(state.entry.vocations || []);
          if (set.has(v)) { set.delete(v); btn.classList.remove('active'); }
          else { set.add(v); btn.classList.add('active'); }
          state.entry.vocations = Array.from(set);
          markDirty();
        });
      });
      return;
    }

    if (state.subtab === 'forms') {
      const rows = d.forms || [];
      if (!rows.length) {
        body.innerHTML = '<div class="muted">Esta magia não possui entradas em <code>forms.csv</code>.</div>';
        return;
      }
      body.innerHTML = `<div class="matrix-wrap"><table class="matrix-table">
        <thead><tr><th>Tier</th><th>Pick</th><th>Nome (PT / EN)</th><th>Kind</th><th>Elemento</th><th>Over</th></tr></thead>
        <tbody>${rows.map((r) => `<tr>
          <td class="mono">${esc(r.tier)}</td>
          <td class="mono">${esc(r.pick)}</td>
          <td style="text-align:left"><strong>${esc(r.name_pt || r.name_en)}</strong><div class="muted" style="font-size:11px">${esc(r.name_en)}</div></td>
          <td class="mono">${esc(r.kind)}</td>
          <td class="mono">${esc(r.element || '—')}</td>
          <td class="mono" style="text-align:left;white-space:normal">${esc(r.over || '—')}</td>
        </tr>`).join('')}</tbody>
      </table></div>`;
      return;
    }

    if (state.subtab === 'awakened') {
      const rows = d.awakened || [];
      if (!rows.length) {
        body.innerHTML = '<div class="muted">Esta magia não possui entradas em <code>awakened.csv</code>.</div>';
        return;
      }
      body.innerHTML = rows.map((r) => `<div class="voc-card" style="margin-bottom:8px">
        <div class="voc-card-head">
          <strong>${esc(r.name_pt || r.name_en)}</strong>
          <span class="badge mono">${esc(r.kind)} · cd ${esc(r.cooldown)}s</span>
        </div>
        <div class="muted">${esc(r.name_en)} · elemento <code>${esc(r.element || '—')}</code> · forma <code>${esc(r.shape || '—')}</code></div>
        <pre class="lua-excerpt">${esc((r.over || '—').split(';').join('\n'))}</pre>
      </div>`).join('');
      return;
    }

    if (state.subtab === 'fx') {
      const sm = d.script_meta || {};
      const fx = sm.fx || [];
      const viab = d.viability || [];
      body.innerHTML = `<div class="form-grid">
        <div class="voc-card">
          <div class="voc-card-head"><strong>Metadados do script Lua</strong><span class="mono muted">${esc(sm.path || '—')}</span></div>
          <div class="muted">Combate: <code>${esc(sm.combat_const || '—')}</code> · Área: <code>${esc(sm.area || '—')}</code> · Elemento: <code>${esc(d.element || '—')}</code></div>
        </div>
        <div class="field"><span>Efeitos usados via <code>Fx(...)</code> (${fx.length})</span>
          ${fx.length ? `<div class="used-list">${fx.map((f) => `<div class="used-row"><span class="mono">${esc(f.name)}</span><span class="muted mono">${esc(f.element || '—')} · ${esc(f.fallback || '')}</span></div>`).join('')}</div>`
            : '<div class="muted">Nenhum efeito nomeado via <code>Fx()</code> detectado.</div>'}
        </div>
        ${d.rotation ? `<div class="voc-card">
          <strong>Linha em <code>rotation_model.csv</code></strong>
          <div class="mono" style="font-size:12px">dmg = ${esc(d.rotation.dmg || '—')} · t5 = ${esc(d.rotation.t5 || '—')} · flags = ${esc(d.rotation.flags || '—')}</div>
        </div>` : ''}
        ${viab.length ? `<div class="field"><span>Notas de viabilidade</span>
          ${viab.map((v) => `<div class="banner banner-info">${esc(v.class)}: ${esc(v.reason)}</div>`).join('')}
        </div>` : ''}
      </div>`;
      return;
    }

    if (state.subtab === 'raw') {
      body.innerHTML = `<div class="form-grid">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:10px">
          <span class="muted">Edição isolada em <code>server/data/spells/chaos/spells_chaos.xml</code>. Vizinhos ficam intactos.</span>
          ${!ro ? `<label class="btn-chip" style="cursor:pointer;white-space:nowrap;display:inline-flex;align-items:center;gap:5px;flex-shrink:0"><input id="sp-raw-toggle" type="checkbox" ${state.rawEdit ? 'checked' : ''}>Editar XML à mão</label>` : ''}
        </div>
        <textarea id="sp-raw-area" class="input raw-xml-area" ${state.rawEdit && !ro ? '' : 'readonly'}>${esc(state.rawText || d.entry.raw_block || '')}</textarea>
      </div>`;
      const tg = $('sp-raw-toggle');
      if (tg) {
        tg.addEventListener('change', () => {
          state.rawEdit = tg.checked;
          $('sp-raw-area').readOnly = !state.rawEdit;
          if (state.rawEdit) markDirty();
        });
      }
      const area = $('sp-raw-area');
      if (area) {
        area.addEventListener('input', () => {
          state.rawText = area.value;
          if (state.rawEdit) markDirty();
        });
      }
    }
  }

  function renderDamageBox(sample) {
    const el = $('sp-dmg-box');
    if (!sample) {
      el.innerHTML = '<span class="muted">Sem fórmula registrada em <code>rotation_model.csv</code>.</span>';
      return;
    }
    const fmt = B().fmtNum;
    const hasHit = sample.hit_avg !== null && sample.hit_avg !== undefined;
    const ratio = sample.class_vs_median_ratio;
    const pctPos = ratio !== null && ratio !== undefined ? Math.max(2, Math.min(98, (ratio - 0.5) / 1.0 * 100)) : 50;
    const bandColor = sample.band_status === 'ok' ? 'var(--ok)' : (sample.band_status === 'out_of_band' ? 'var(--err)' : 'var(--accent)');
    el.innerHTML = `
      ${sample.formula ? `<div class="mono muted" style="font-size:11px;word-break:break-all">${esc(sample.formula)}</div>` : ''}
      ${hasHit ? `<div class="dmg-stats"><span>Min ${fmt(sample.hit_min)}</span><strong style="color:var(--accent)">Méd ${fmt(sample.hit_avg)}</strong><span>Max ${fmt(sample.hit_max)}</span></div>
      <div class="muted mono" style="font-size:11px">DPS da magia: ${fmt(sample.spell_dps)} (cd ${(sample.cooldown_ms / 1000).toFixed(1)}s)</div>`
        : '<div class="muted" style="font-size:11px">Sem fórmula direta de dano para esta magia (ex.: suporte/passiva).</div>'}
      ${sample.median_dps_1t ? `
        <div style="margin-top:4px;font-size:11px" class="muted">
          ${esc(sample.vocation)} lv ${sample.level}: <strong class="mono" style="color:${bandColor}">${fmt(sample.class_dps_1t)}</strong> vs mediana <span class="mono">${fmt(sample.median_dps_1t)}</span>
          (${ratio !== null ? `${((ratio - 1) * 100).toFixed(1)}%` : '—'})
        </div>
        <div class="band-track" title="Faixa ±25% da mediana">
          <div class="band-zone" style="left:25%;width:50%"></div>
          <div class="band-mid" style="left:50%"></div>
          <div class="band-marker" style="left:${pctPos}%;background:${bandColor}"></div>
        </div>` : ''}
    `;
  }

  async function refreshDamage() {
    if (!state.detail || state.detail.source !== 'player') return;
    try {
      const { data } = await B().api('/api/spells/damage', {
        method: 'POST',
        body: {
          id: state.detail.entry.spellid,
          level: Number($('sp-calc-lvl').value || 500),
          magic_level: Number($('sp-calc-ml').value || 80),
          vocation: $('sp-calc-voc').value || 'Warrior',
        },
      });
      renderDamageBox(data);
    } catch (_) {}
  }

  function setupStage(preview, element) {
    clearInterval(state.stageTimer);
    state.stageMs = 0;
    const steps = (preview && preview.steps) || [];
    state.stageMaxMs = Math.max(900, ...steps.map((s) => (s.ms || 0) + 450));
    $('sp-stage-legend').textContent = steps.length
      ? `${steps.length} etapas · alvo a ${preview.dist} sqm · loop ${state.stageMaxMs} ms`
      : 'Sem prévia em spellpreview_data.lua (mostrando palco base).';
    drawStage(preview, element);
    if (state.stagePlaying && steps.length) {
      state.stageTimer = setInterval(() => {
        state.stageMs = (state.stageMs + 60) % state.stageMaxMs;
        drawStage(preview, element);
      }, 60);
    }
  }

  function drawStage(preview, element) {
    const cv = $('spell-stage-canvas');
    if (!cv) return;
    const ctx = cv.getContext('2d');
    const W = cv.width, H = cv.height;
    const tile = 28;
    const originX = 96;
    const originY = Math.floor(H / 2) - Math.floor(tile / 2);

    ctx.fillStyle = '#120f0d';
    ctx.fillRect(0, 0, W, H);
    // Floor tile grid (9 x 5 visible tiles)
    for (let gx = -3; gx <= 6; gx++) {
      for (let gy = -2; gy <= 2; gy++) {
        const px = originX + gx * tile;
        const py = originY + gy * tile;
        ctx.fillStyle = (gx + gy) % 2 === 0 ? '#1b1714' : '#211c18';
        ctx.fillRect(px, py, tile - 1, tile - 1);
      }
    }

    const dist = (preview && preview.dist) || 3;
    // Caster
    ctx.fillStyle = '#d6a24a';
    ctx.fillRect(originX + 6, originY + 5, tile - 13, tile - 11);
    ctx.fillStyle = '#14110f';
    ctx.font = 'bold 9px monospace';
    ctx.fillText('C', originX + 11, originY + 18);

    // Target
    const tx = originX + dist * tile;
    ctx.fillStyle = '#e0574f';
    ctx.fillRect(tx + 6, originY + 5, tile - 13, tile - 11);
    ctx.fillStyle = '#fff';
    ctx.fillText('T', tx + 11, originY + 18);

    const steps = (preview && preview.steps) || [];
    const t = state.stageMs;
    const baseCol = ELEM_COLORS[element] || '#d6a24a';
    steps.forEach((s) => {
      const dt = t - (s.ms || 0);
      if (dt < 0 || dt > 420) return;
      const alpha = Math.max(0.15, 1 - dt / 420);
      const col = ELEM_COLORS[s.element] || baseCol;
      ctx.save();
      ctx.globalAlpha = alpha;
      if (s.kind === 'e') {
        const px = originX + s.x * tile + tile / 2;
        const py = originY + s.y * tile + tile / 2;
        ctx.strokeStyle = col;
        ctx.fillStyle = col;
        ctx.lineWidth = 2;
        const rad = 5 + (dt / 420) * 10;
        ctx.beginPath();
        ctx.arc(px, py, rad, 0, Math.PI * 2);
        ctx.globalAlpha = alpha * 0.45;
        ctx.fill();
        ctx.globalAlpha = alpha;
        ctx.stroke();
      } else if (s.kind === 'm') {
        const p = Math.min(1, dt / 260);
        const fx = originX + s.fx * tile + tile / 2;
        const fy = originY + s.fy * tile + tile / 2;
        const mx = originX + s.tx * tile + tile / 2;
        const my = originY + s.ty * tile + tile / 2;
        const cx = fx + (mx - fx) * p;
        const cy = fy + (my - fy) * p;
        ctx.strokeStyle = col;
        ctx.lineWidth = 2.5;
        ctx.beginPath();
        ctx.moveTo(fx, fy);
        ctx.lineTo(cx, cy);
        ctx.stroke();
        ctx.fillStyle = '#fff';
        ctx.beginPath();
        ctx.arc(cx, cy, 3, 0, Math.PI * 2);
        ctx.fill();
      } else if (s.kind === 'a') {
        ctx.strokeStyle = col;
        ctx.lineWidth = 2;
        ctx.strokeRect(originX - tile, originY - tile, tile * 3, tile * 3);
      }
      ctx.restore();
    });
    $('sp-stage-info').textContent = steps.length ? `${t}ms` : 'sem fx';
  }

  async function openDiffAndSave() {
    if (!state.detail || !state.detail.editable || !state.dirty) return;
    const payload = state.rawEdit
      ? { id: state.entry.spellid, raw_xml: state.rawText }
      : { id: state.entry.spellid, entry: state.entry };
    const { data } = await B().api('/api/spells/diff', { method: 'POST', body: payload });
    state.validation = data.validation;
    renderValidation();
    B().openDiffModal(data, async () => {
      const res = await B().api('/api/spells/save', { method: 'POST', body: payload, allowError: true });
      if (!res.ok || !res.data.ok) {
        B().toast(res.data.error || 'Erro ao gravar magia.', true);
        return;
      }
      B().closeModals();
      B().toast('Magia gravada com backup.');
      await B().refreshAll();
      await loadList();
      await selectSpell(state.entry.spellid, 'player');
    });
  }

  async function openCreateSpellModal() {
    const { data } = await B().api('/api/spells/next-id');
    $('scr-id').value = String(data.next_spell_id || 445);
    $('scr-name').value = '';
    $('scr-words').value = '';
    $('scr-level').value = '100';
    $('scr-mana').value = '120';
    $('scr-cd').value = '6000';
    $('scr-script').value = '';
    $('scr-comment').value = 'criada no Cinders Forge';
    $('scr-error').classList.add('hidden');
    $('scr-diff').classList.add('hidden');
    B().openModal('modal-spell-create');
  }

  async function submitCreateSpell(dryRun) {
    $('scr-error').classList.add('hidden');
    const entry = {
      spellid: Number($('scr-id').value || 0),
      attrs: {
        group: $('scr-group').value,
        name: $('scr-name').value.trim(),
        words: $('scr-words').value.trim(),
        level: $('scr-level').value.trim(),
        mana: $('scr-mana').value.trim(),
        premium: '0',
        cooldown: $('scr-cd').value.trim(),
        groupcooldown: '2000',
        needlearn: '0',
        script: $('scr-script').value.trim(),
      },
      vocations: [],
    };
    const { ok, data } = await B().api('/api/spells/create', {
      method: 'POST',
      body: { entry, comment: $('scr-comment').value.trim(), dry_run: dryRun },
      allowError: true,
    });
    if (!ok || !data.ok) {
      $('scr-error').textContent = data.error || (data.validation && data.validation.errors.map((e) => e.message).join(' · ')) || 'Erro ao criar.';
      $('scr-error').classList.remove('hidden');
      return;
    }
    if (dryRun) {
      $('scr-diff').innerHTML = B().renderDiffHtml(data.diff);
      $('scr-diff').classList.remove('hidden');
      return;
    }
    B().closeModals();
    B().toast(`Magia #${data.id} criada.`);
    await B().refreshAll();
    await loadList();
    await selectSpell(data.id, 'player');
  }

  function bindOnce() {
    $('spell-search').addEventListener('input', (e) => {
      clearTimeout(state.searchTimer);
      state.searchTimer = setTimeout(() => {
        state.filter.q = e.target.value;
        state.filter.page = 1;
        loadList();
      }, 180);
    });
    $('spell-voc-filter').addEventListener('change', (e) => {
      state.filter.vocation = e.target.value;
      state.filter.page = 1;
      loadList();
    });
    $('spell-sort').addEventListener('change', (e) => {
      state.filter.sort = e.target.value;
      state.filter.page = 1;
      loadList();
    });
    $('btn-spell-prev').addEventListener('click', () => {
      if (state.filter.page > 1) { state.filter.page -= 1; loadList(); }
    });
    $('btn-spell-next').addEventListener('click', () => {
      if (state.filter.page < state.totalPages) { state.filter.page += 1; loadList(); }
    });
    $('btn-spell-new').addEventListener('click', openCreateSpellModal);
    $('btn-scr-preview').addEventListener('click', () => submitCreateSpell(true));
    $('btn-scr-confirm').addEventListener('click', () => submitCreateSpell(false));
    $('btn-sp-draw').addEventListener('click', () => {
      if (state.dirty) { B().toast('Grave ou reverta a ficha antes de desenhar.', true); return; }
      window.ForgeSpellDraw.open(state.selected.id);
    });
    $('btn-sp-revert').addEventListener('click', () => {
      if (!state.origEntry) return;
      state.entry = JSON.parse(JSON.stringify(state.origEntry));
      state.rawText = state.origEntry.raw_block || '';
      state.rawEdit = false;
      state.dirty = false;
      state.validation = { ok: true, errors: [], warnings: [] };
      renderEditor();
      renderValidation();
      syncSaveButton();
    });
    $('btn-sp-play').addEventListener('click', () => {
      state.stagePlaying = !state.stagePlaying;
      $('btn-sp-play').textContent = state.stagePlaying ? 'Play' : 'Pausa';
      $('btn-sp-play').classList.toggle('active', state.stagePlaying);
      if (state.detail) setupStage(state.detail.preview, state.detail.element);
    });
    ['sp-calc-lvl', 'sp-calc-ml', 'sp-calc-voc'].forEach((id) => {
      $(id).addEventListener('input', () => {
        clearTimeout(state.dmgTimer);
        state.dmgTimer = setTimeout(refreshDamage, 180);
      });
    });
    $('btn-sp-run-ci').addEventListener('click', async () => {
      const { data } = await B().api('/api/checks/run', { method: 'POST', body: { target: 'spells' } });
      B().toast(`Checagens de magias iniciadas (${data.id})`);
      B().pollJobs();
    });
  }

  /** the first opening picks a spell of its own: whoever asks for one waits for it */
  let first = null;
  const activate = () => (state.loaded ? Promise.resolve(first).then(syncSaveButton) : (first = opened()));
  async function opened() {
    if (!state.loaded) {
      state.loaded = true;
      bindOnce();
      await loadMeta();
      await loadList();
      if (state.list.length) {
        const first = state.list.find((s) => s.source === 'player' && s.has_preview) || state.list[0];
        await selectSpell(first.source === 'monster' ? first.name : first.id, first.source);
      }
    } else {
      syncSaveButton();
    }
  }

  async function reload() {
    if (!state.loaded) return;
    await loadList();
    if (state.selected) {
      await selectSpell(state.selected.id, state.selected.source);
    }
  }

  window.ForgeSpells = { current: () => state.entry, values: () => { const a = state.entry.attrs || {}; return { name: a.name, words: a.words, level: Number(a.level) || 0, cls: (state.entry.vocations || [])[0] }; }, activate, reload, syncSaveButton, openDiffAndSave, openId: async (id) => { await activate(); if (me.leave()) await selectSpell(id); } };
})();
