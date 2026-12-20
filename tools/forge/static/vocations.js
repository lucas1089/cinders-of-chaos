(() => {
  'use strict';

  const B = () => window.ForgeBridge;
  const $ = (id) => document.getElementById(id);

  const SUBTABS = [
    ['cards', 'Cartões das 21 Classes'],
    ['compare', 'Comparador e Gráficos'],
    ['systems', 'Sistemas do Cinders'],
  ];

  const METRICS = [
    ['dps_1t', 'DPS 1 alvo'],
    ['dps_5t', 'DPS 5 alvos'],
    ['hp', 'Vida (HP)'],
    ['mana', 'Mana'],
    ['cap', 'Cap (oz)'],
    ['base_dmg_pct', 'Base DMG %'],
  ];

  const state = {
    loaded: false,
    subtab: 'cards',
    levels: [50, 100, 200, 500, 1000, 2000, 3000, 5000],
    metric: 'dps_1t',
    activeLines: new Set(['Warrior', 'Ranger', 'Mystic', 'Thief', 'Monk', 'Necromancer', 'Templar']),
    overview: null,
    systems: [],
  };

  function esc(s) { return B().esc(s); }
  function fmt(n) { return B().fmtNum(n); }

  function renderSubtabs() {
    const el = $('voc-subtabs');
    el.innerHTML = SUBTABS.map(([k, lbl]) =>
      `<button type="button" class="subtab ${state.subtab === k ? 'active' : ''}" data-vt="${k}">${esc(lbl)}</button>`
    ).join('');
    el.querySelectorAll('[data-vt]').forEach((btn) => {
      btn.addEventListener('click', () => {
        state.subtab = btn.dataset.vt;
        renderSubtabs();
        renderBody();
      });
    });
  }

  async function loadOverview() {
    const { data } = await B().api(`/api/vocations/overview?levels=${encodeURIComponent(state.levels.join(','))}`);
    state.overview = data;
    state.levels = data.levels || state.levels;
  }

  async function loadSystems() {
    const { data } = await B().api('/api/vocations/systems');
    state.systems = data.systems || [];
  }

  function renderCards() {
    const ov = state.overview;
    if (!ov) return '<div class="muted">Carregando...</div>';
    return (ov.lines || []).map((line) => {
      const vocs = (ov.vocations || []).filter((v) => v.line === line.key);
      return `<div class="line-group">
        <div class="line-group-head">
          <span class="line-dot" style="background:${esc(line.color)}"></span>
          <span>${esc(line.label)}</span>
          <span class="muted mono" style="font-size:11px">(${vocs.length})</span>
        </div>
        <div class="voc-cards-row">
          ${vocs.map((v) => `<div class="voc-card">
            <div class="voc-card-head">
              <span class="voc-card-name">${esc(v.name)}</span>
              <span class="badge mono">#${v.id}${v.is_base ? ' · base' : ''}</span>
            </div>
            <div class="voc-kv-grid">
              <div class="voc-kv"><span>HP / lv</span><strong>+${v.gain_hp}</strong></div>
              <div class="voc-kv"><span>Mana / lv</span><strong>+${v.gain_mana}</strong></div>
              <div class="voc-kv"><span>Cap / lv</span><strong>+${v.gain_cap}</strong></div>
              <div class="voc-kv"><span>Atk Spd</span><strong>${v.attack_speed}ms</strong></div>
              <div class="voc-kv"><span>Base 500</span><strong>${v.base_dmg_500}%</strong></div>
              <div class="voc-kv"><span>Base 1000</span><strong>${v.base_dmg_1000}%</strong></div>
            </div>
            <div class="muted mono" style="font-size:11px">
              Regen ${v.regen_hp_amount}/${v.regen_hp_ticks}s HP · ${v.regen_mana_amount}/${v.regen_mana_ticks}s MP · vel ${v.base_speed}
            </div>
            <div class="muted mono" style="font-size:11px">
              melee ${v.formula.meleeDamage} · dist ${v.formula.distDamage} · def ${v.formula.defense} · arm ${v.formula.armor}
            </div>
          </div>`).join('')}
        </div>
      </div>`;
    }).join('');
  }

  function buildMultiLineSvg(ov, metric) {
    const lvls = ov.levels || [];
    const vocs = (ov.vocations || []).filter((v) => state.activeLines.has(v.line));
    const W = 980, H = 310, PL = 64, PR = 20, PT = 18, PB = 34;
    const iw = W - PL - PR, ih = H - PT - PB;
    let maxVal = 1;
    vocs.forEach((v) => {
      lvls.forEach((lv) => {
        const val = (ov.matrix[v.name] && ov.matrix[v.name][String(lv)] && ov.matrix[v.name][String(lv)][metric]) || 0;
        if (val > maxVal) maxVal = val;
      });
    });
    lvls.forEach((lv) => {
      const m = (ov.medians[String(lv)] && ov.medians[String(lv)][metric]) || 0;
      if (m > maxVal) maxVal = m;
    });
    maxVal *= 1.08;

    const xAt = (i) => lvls.length <= 1 ? PL + iw / 2 : PL + (i / (lvls.length - 1)) * iw;
    const yAt = (v) => PT + ih - (Math.max(0, v) / maxVal) * ih;

    let grid = '';
    for (let g = 0; g <= 4; g++) {
      const y = PT + (g / 4) * ih;
      const val = Math.round(maxVal * (1 - g / 4));
      grid += `<line x1="${PL}" y1="${y.toFixed(1)}" x2="${W - PR}" y2="${y.toFixed(1)}" stroke="#2e2823" stroke-width="1"/>`;
      grid += `<text x="${PL - 8}" y="${(y + 4).toFixed(1)}" fill="#9a8f82" font-size="10.5" font-family="monospace" text-anchor="end">${fmt(val)}</text>`;
    }
    let xlabels = '';
    lvls.forEach((lv, i) => {
      xlabels += `<text x="${xAt(i).toFixed(1)}" y="${H - 10}" fill="#9a8f82" font-size="10.5" font-family="monospace" text-anchor="middle">${lv}</text>`;
    });

    let paths = '';
    vocs.forEach((v, idx) => {
      const pts = lvls.map((lv, i) => {
        const val = (ov.matrix[v.name] && ov.matrix[v.name][String(lv)] && ov.matrix[v.name][String(lv)][metric]) || 0;
        return `${xAt(i).toFixed(1)},${yAt(val).toFixed(1)}`;
      }).join(' ');
      const dash = v.is_base ? '' : (idx % 2 === 1 ? 'stroke-dasharray="4,2"' : '');
      paths += `<polyline fill="none" stroke="${esc(v.line_color)}" stroke-width="${v.is_base ? '2.1' : '1.4'}" stroke-opacity="0.88" ${dash} points="${pts}"><title>${esc(v.name)}</title></polyline>`;
    });

    const medPts = lvls.map((lv, i) => {
      const val = (ov.medians[String(lv)] && ov.medians[String(lv)][metric]) || 0;
      return `${xAt(i).toFixed(1)},${yAt(val).toFixed(1)}`;
    }).join(' ');
    const medLine = `<polyline fill="none" stroke="#d6a24a" stroke-width="2.6" stroke-dasharray="7,4" points="${medPts}"><title>Mediana (21 classes)</title></polyline>`;

    return `<svg class="chart-svg" viewBox="0 0 ${W} ${H}" role="img" aria-label="Comparativo multi-classe">${grid}${xlabels}${paths}${medLine}</svg>`;
  }

  function renderCompare() {
    const ov = state.overview;
    if (!ov) return '<div class="muted">Carregando...</div>';
    const metricTitle = (METRICS.find(([k]) => k === state.metric) || [null, state.metric])[1];
    const lvls = ov.levels || [];
    const vocs = (ov.vocations || []).filter((v) => state.activeLines.has(v.line));

    return `<div class="chart-card">
      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:8px">
        <div class="level-chips">
          <span class="muted" style="font-size:12px">Níveis:</span>
          ${lvls.map((lv) => `<span class="lvl-chip">${lv}${lvls.length > 2 ? `<button type="button" data-rm-lvl="${lv}" aria-label="Remover">×</button>` : ''}</span>`).join('')}
          <input id="voc-add-lvl" class="input mono" type="number" min="1" max="10000" placeholder="ex: 1500" style="width:92px;padding:3px 6px;font-size:11.5px">
          <button id="btn-voc-add-lvl" class="btn btn-secondary btn-xs" type="button">+ adicionar nível</button>
        </div>
        <select id="voc-metric" class="select" style="width:160px">
          ${METRICS.map(([k, lbl]) => `<option value="${k}" ${state.metric === k ? 'selected' : ''}>${esc(lbl)}</option>`).join('')}
        </select>
      </div>
      <div class="voc-check-grid" style="margin-bottom:8px">
        ${(ov.lines || []).map((ln) => `<button type="button" class="voc-pill ${state.activeLines.has(ln.key) ? 'active' : ''}" data-line="${esc(ln.key)}"><span style="color:${esc(ln.color)}">●</span> ${esc(ln.label)}</button>`).join('')}
      </div>
      ${buildMultiLineSvg(ov, state.metric)}
      <div class="chart-legend">
        <span class="legend-item"><span class="legend-swatch" style="background:#d6a24a"></span>Mediana (tracejado dourado)</span>
        ${(ov.lines || []).filter((l) => state.activeLines.has(l.key)).map((l) => `<span class="legend-item"><span class="legend-swatch" style="background:${esc(l.color)}"></span>${esc(l.label)}</span>`).join('')}
      </div>
    </div>
    <div class="matrix-wrap">
      <table class="matrix-table">
        <thead><tr><th>Classe (${esc(metricTitle)})</th>${lvls.map((lv) => `<th>Lv ${lv}</th>`).join('')}</tr></thead>
        <tbody>
          <tr class="median-row"><td>Mediana (21)</td>${lvls.map((lv) => `<td class="mono">${fmt((ov.medians[String(lv)] || {})[state.metric] || 0)}</td>`).join('')}</tr>
          ${vocs.map((v) => `<tr>
            <td><span style="color:${esc(v.line_color)};margin-right:4px">●</span>${esc(v.name)}</td>
            ${lvls.map((lv) => {
              const val = (ov.matrix[v.name] && ov.matrix[v.name][String(lv)] && ov.matrix[v.name][String(lv)][state.metric]) || 0;
              const med = (ov.medians[String(lv)] && ov.medians[String(lv)][state.metric]) || 0;
              let cls = '';
              if (med > 0 && (state.metric === 'dps_1t' || state.metric === 'dps_5t')) {
                if (val > med * 1.25) cls = 'hi';
                else if (val < med * 0.75) cls = 'lo';
              }
              return `<td class="mono ${cls}">${fmt(val)}</td>`;
            }).join('')}
          </tr>`).join('')}
        </tbody>
      </table>
    </div>`;
  }

  function renderSystems() {
    return `<div class="systems-grid">
      ${state.systems.map((s) => `<div class="sys-card">
        <div class="sys-card-head">
          <h3>${esc(s.name)}</h3>
          <span class="badge mono">${esc(s.stat || '—')}</span>
        </div>
        <div class="muted" style="font-size:12.5px">${esc(s.summary)}</div>
        <div class="muted mono" style="font-size:11px">
          ${s.config_exists ? '✓' : '✗'} ${esc(s.config_file)} (${s.config_lines} linhas)
        </div>
        <div class="muted mono" style="font-size:11px">
          ${s.model_exists ? '✓' : '✗'} ${esc(s.model_file)}
        </div>
        <div style="margin-top:4px;display:flex;gap:6px">
          ${s.check_key ? `<button type="button" class="btn btn-secondary btn-xs" data-run-sys="${esc(s.check_key)}">Rodar modelo</button>`
            : '<span class="muted" style="font-size:11px">Sem --check dedicado</span>'}
        </div>
      </div>`).join('')}
    </div>`;
  }

  function bindBody() {
    const body = $('voc-body');
    body.querySelectorAll('[data-rm-lvl]').forEach((btn) => {
      btn.addEventListener('click', async () => {
        const rm = Number(btn.dataset.rmLvl);
        state.levels = state.levels.filter((x) => x !== rm);
        await loadOverview();
        renderBody();
      });
    });
    const addBtn = $('btn-voc-add-lvl');
    if (addBtn) {
      addBtn.addEventListener('click', async () => {
        const val = Number($('voc-add-lvl').value || 0);
        if (val >= 1 && val <= 10000 && !state.levels.includes(val)) {
          state.levels.push(val);
          state.levels.sort((a, b) => a - b);
          await loadOverview();
          renderBody();
        }
      });
    }
    const ms = $('voc-metric');
    if (ms) {
      ms.addEventListener('change', () => { state.metric = ms.value; renderBody(); });
    }
    body.querySelectorAll('[data-line]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const k = btn.dataset.line;
        if (state.activeLines.has(k) && state.activeLines.size > 1) state.activeLines.delete(k);
        else state.activeLines.add(k);
        renderBody();
      });
    });
    body.querySelectorAll('[data-run-sys]').forEach((btn) => {
      btn.addEventListener('click', async () => {
        const target = btn.dataset.runSys;
        const { data } = await B().api('/api/checks/run', { method: 'POST', body: { target } });
        B().toast(`Modelo iniciado (${target} · ${data.id})`);
        B().pollJobs();
      });
    });
  }

  function renderBody() {
    const body = $('voc-body');
    if (state.subtab === 'cards') body.innerHTML = renderCards();
    else if (state.subtab === 'compare') body.innerHTML = renderCompare();
    else body.innerHTML = renderSystems();
    bindBody();
  }

  async function activate() {
    if (!state.loaded) {
      state.loaded = true;
      $('btn-voc-run-ci').addEventListener('click', async () => {
        const { data } = await B().api('/api/checks/run', { method: 'POST', body: { target: 'vocations' } });
        B().toast(`Modelos iniciados (${data.id})`);
        B().pollJobs();
      });
      await Promise.all([loadOverview(), loadSystems()]);
    }
    renderSubtabs();
    renderBody();
  }

  window.ForgeVocations = { activate };
})();
