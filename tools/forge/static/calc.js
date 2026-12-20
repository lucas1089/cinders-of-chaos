(() => {
  'use strict';

  const B = () => window.ForgeBridge;
  const $ = (id) => document.getElementById(id);

  const state = {
    loaded: false,
    vocations: [],
    className: 'Juggernaut',
    level: 500,
    magicLevel: 70,
    packSize: 5,
    monsterId: '',
    last: null,
  };

  function esc(s) { return B().esc(s); }
  function fmt(n) { return B().fmtNum(n); }

  function renderControls() {
    const monsters = (B().state.monsters || []).slice(0, 400);
    $('calc-controls').innerHTML = `
      <label class="field"><span>Classe</span>
        <select id="cc-class" class="select">${state.vocations.map((v) => `<option value="${esc(v)}" ${v === state.className ? 'selected' : ''}>${esc(v)}</option>`).join('')}</select>
      </label>
      <label class="field"><span>Nível (<strong class="mono" id="cc-lvl-lbl">${state.level}</strong>)</span>
        <div style="display:flex;gap:8px;align-items:center">
          <input id="cc-lvl-range" type="range" min="50" max="5000" step="10" value="${Math.min(5000, state.level)}" style="flex:1">
          <input id="cc-lvl" class="input mono" type="number" min="1" max="10000" value="${state.level}" style="width:82px">
        </div>
      </label>
      <label class="field"><span>Magic Level</span><input id="cc-ml" class="input mono" type="number" min="0" max="1000" value="${state.magicLevel}"></label>
      <label class="field"><span>Pack</span><input id="cc-pack" class="input mono" type="number" min="1" max="12" value="${state.packSize}"></label>
      <label class="field"><span>Monstro</span>
        <select id="cc-monster" class="select">
          <option value="" ${state.monsterId === '' ? 'selected' : ''}>(mais próximo do nível)</option>
          ${monsters.map((m) => `<option value="${esc(m.id)}" ${m.id === state.monsterId ? 'selected' : ''}>${esc(m.name)} (lv ${m.level})</option>`).join('')}
        </select>
      </label>
      <button id="btn-cc-run" class="btn btn-primary" type="button">Simular</button>
    `;

    $('cc-class').addEventListener('change', (e) => { state.className = e.target.value; simulate(); });
    $('cc-lvl-range').addEventListener('input', (e) => {
      state.level = Number(e.target.value);
      $('cc-lvl').value = String(state.level);
      $('cc-lvl-lbl').textContent = String(state.level);
    });
    $('cc-lvl-range').addEventListener('change', simulate);
    $('cc-lvl').addEventListener('change', (e) => {
      state.level = Math.max(1, Math.min(10000, Number(e.target.value || 500)));
      $('cc-lvl-range').value = String(Math.min(5000, state.level));
      $('cc-lvl-lbl').textContent = String(state.level);
      simulate();
    });
    $('cc-ml').addEventListener('change', (e) => { state.magicLevel = Number(e.target.value || 0); simulate(); });
    $('cc-pack').addEventListener('change', (e) => { state.packSize = Math.max(1, Math.min(12, Number(e.target.value || 5))); simulate(); });
    $('cc-monster').addEventListener('change', (e) => { state.monsterId = e.target.value; simulate(); });
    $('btn-cc-run').addEventListener('click', simulate);
  }

  function svgDpsChart(curves, color, className) {
    const W = 540, H = 230, PL = 56, PR = 16, PT = 16, PB = 30;
    const iw = W - PL - PR, ih = H - PT - PB;
    const maxV = Math.max(1, ...curves.map((c) => Math.max(c.class_dps_1t, c.band_high))) * 1.1;
    const xAt = (i) => PL + (i / Math.max(1, curves.length - 1)) * iw;
    const yAt = (v) => PT + ih - (Math.max(0, v) / maxV) * ih;

    let grid = '';
    for (let g = 0; g <= 4; g++) {
      const y = PT + (g / 4) * ih;
      grid += `<line x1="${PL}" y1="${y.toFixed(1)}" x2="${W - PR}" y2="${y.toFixed(1)}" stroke="#2e2823" stroke-width="1"/>`;
      grid += `<text x="${PL - 6}" y="${(y + 4).toFixed(1)}" fill="#9a8f82" font-size="10" font-family="monospace" text-anchor="end">${fmt(Math.round(maxV * (1 - g / 4)))}</text>`;
    }
    const xl = curves.map((c, i) => `<text x="${xAt(i).toFixed(1)}" y="${H - 8}" fill="#9a8f82" font-size="9.5" font-family="monospace" text-anchor="middle">${c.level}</text>`).join('');
    const bandTop = curves.map((c, i) => `${xAt(i).toFixed(1)},${yAt(c.band_high).toFixed(1)}`);
    const bandBot = curves.slice().reverse().map((c, i) => `${xAt(curves.length - 1 - i).toFixed(1)},${yAt(c.band_low).toFixed(1)}`);
    const bandPoly = `<polygon fill="rgba(95,191,119,0.16)" points="${bandTop.concat(bandBot).join(' ')}"/>`;
    const medPts = curves.map((c, i) => `${xAt(i).toFixed(1)},${yAt(c.median_dps_1t).toFixed(1)}`).join(' ');
    const clsPts = curves.map((c, i) => `${xAt(i).toFixed(1)},${yAt(c.class_dps_1t).toFixed(1)}`).join(' ');

    return `<div class="chart-card">
      <div class="card-head"><h2 class="card-title">DPS 1 alvo: ${esc(className)} vs Mediana (±25%)</h2></div>
      <svg class="chart-svg" viewBox="0 0 ${W} ${H}">${grid}${xl}${bandPoly}
        <polyline fill="none" stroke="#d6a24a" stroke-width="2" stroke-dasharray="6,3" points="${medPts}"/>
        <polyline fill="none" stroke="${esc(color)}" stroke-width="2.5" points="${clsPts}"/>
      </svg>
      <div class="chart-legend">
        <span class="legend-item"><span class="legend-swatch" style="background:${esc(color)}"></span>${esc(className)}</span>
        <span class="legend-item"><span class="legend-swatch" style="background:#d6a24a"></span>Mediana</span>
        <span class="legend-item"><span class="legend-swatch" style="background:rgba(95,191,119,0.6)"></span>Faixa ±25%</span>
      </div>
    </div>`;
  }

  function svgSurvivalChart(curves) {
    const W = 540, H = 230, PL = 46, PR = 16, PT = 16, PB = 30;
    const iw = W - PL - PR, ih = H - PT - PB;
    const maxV = Math.max(10, ...curves.map((c) => Math.max(c.burst_s, c.ttk_1t))) * 1.1;
    const xAt = (i) => PL + (i / Math.max(1, curves.length - 1)) * iw;
    const yAt = (v) => PT + ih - (Math.max(0, v) / maxV) * ih;

    let grid = '';
    for (let g = 0; g <= 4; g++) {
      const y = PT + (g / 4) * ih;
      grid += `<line x1="${PL}" y1="${y.toFixed(1)}" x2="${W - PR}" y2="${y.toFixed(1)}" stroke="#2e2823" stroke-width="1"/>`;
      grid += `<text x="${PL - 6}" y="${(y + 4).toFixed(1)}" fill="#9a8f82" font-size="10" font-family="monospace" text-anchor="end">${Math.round(maxV * (1 - g / 4))}s</text>`;
    }
    const xl = curves.map((c, i) => `<text x="${xAt(i).toFixed(1)}" y="${H - 8}" fill="#9a8f82" font-size="9.5" font-family="monospace" text-anchor="middle">${c.level}</text>`).join('');
    const burstPts = curves.map((c, i) => `${xAt(i).toFixed(1)},${yAt(c.burst_s).toFixed(1)}`).join(' ');
    const ttkPts = curves.map((c, i) => `${xAt(i).toFixed(1)},${yAt(c.ttk_1t).toFixed(1)}`).join(' ');

    return `<div class="chart-card">
      <div class="card-head"><h2 class="card-title">Sobrevivência (Burst) vs TTK (1 alvo)</h2></div>
      <svg class="chart-svg" viewBox="0 0 ${W} ${H}">${grid}${xl}
        <polyline fill="none" stroke="#5fbf77" stroke-width="2.4" points="${burstPts}"/>
        <polyline fill="none" stroke="#e07a5f" stroke-width="2.4" points="${ttkPts}"/>
      </svg>
      <div class="chart-legend">
        <span class="legend-item"><span class="legend-swatch" style="background:#5fbf77"></span>Burst (s sem cura)</span>
        <span class="legend-item"><span class="legend-swatch" style="background:#e07a5f"></span>TTK 1 alvo (s)</span>
      </div>
    </div>`;
  }

  function renderResult(d) {
    const p = d.player, m = d.monster, c = d.combat;
    const bandTxt = p.band_status === 'ok' ? 'dentro ±25%' : 'fora da faixa ±25%';
    const bandCol = p.band_status === 'ok' ? 'var(--ok)' : 'var(--err)';
    const survCol = c.verdict === 'seguro' ? 'var(--ok)' : (c.verdict === 'atenção' ? 'var(--warn)' : 'var(--err)');

    $('calc-kpis').innerHTML = `
      <div class="kpi-card">
        <div class="kpi-label">Vida / Mana (${esc(d.class_name)} lv ${d.level})</div>
        <div class="kpi-val">${fmt(p.hp)}</div>
        <div class="kpi-sub mono">Mana ${fmt(p.mana)} · Cap ${fmt(p.cap)} oz</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">DPS 1 alvo vs Mediana</div>
        <div class="kpi-val" style="color:${bandCol}">${fmt(p.dps_1t)}</div>
        <div class="kpi-sub mono">Med ${fmt(p.median_dps_1t)} · ${bandTxt} (${((p.ratio_1t - 1) * 100).toFixed(1)}%)</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Sobrevivência (pack ${d.pack_size})</div>
        <div class="kpi-val" style="color:${survCol}">${c.burst_seconds}s</div>
        <div class="kpi-sub mono">${esc(c.verdict)} · recebe ${fmt(c.dps_taken_pack)}/s · máx ${fmt(m.max_hit)}</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">TTK &amp; Rendimento / hora</div>
        <div class="kpi-val">${c.ttk_1t}s</div>
        <div class="kpi-sub mono">${fmt(c.xp_per_hour)} XP/h · ${fmt(c.gold_per_hour)} gp/h</div>
      </div>
    `;

    $('calc-charts').innerHTML = svgDpsChart(d.curves || [], d.line_color || '#6c9be0', d.class_name) + svgSurvivalChart(d.curves || []);

    const atks = m.attacks || [];
    const rots = d.rotations || [];
    $('calc-details').innerHTML = `
      <div class="chart-card">
        <h2 class="card-title">Monstro: ${esc(m.name)} (lv ${m.level} · HP ${fmt(m.hp)})</h2>
        <div class="muted mono" style="font-size:11.5px;margin-bottom:6px">XP ${fmt(m.xp)} · Ouro esperado ${fmt(m.expected_gold)}/kill · DPS bruto ${fmt(m.dps_raw)}</div>
        <div class="matrix-wrap"><table class="matrix-table">
          <thead><tr><th>Ataque</th><th>Min</th><th>Max</th><th>Intervalo</th><th>Chance</th><th>DPS</th></tr></thead>
          <tbody>${atks.map((a) => `<tr><td>${esc(a.name)}</td><td class="mono">${fmt(a.min)}</td><td class="mono">${fmt(a.max)}</td><td class="mono">${a.interval_ms}ms</td><td class="mono">${a.chance_pct}%</td><td class="mono">${fmt(a.dps)}</td></tr>`).join('')
            || '<tr><td colspan="6" class="muted" style="text-align:center">Sem ataques detalhados no XML.</td></tr>'}</tbody>
        </table></div>
      </div>
      <div class="chart-card">
        <h2 class="card-title">Rotações (${esc(d.class_name)})</h2>
        <div class="matrix-wrap"><table class="matrix-table">
          <thead><tr><th>Lv</th><th>Rotação</th><th>1T</th><th>5T</th><th>Magias</th></tr></thead>
          <tbody>${rots.slice(0, 12).map((r) => `<tr>
            <td class="mono">${r.level}</td>
            <td class="mono">${esc(r.rotation)}</td>
            <td class="mono">${fmt(r.dps_1t)}</td>
            <td class="mono">${fmt(r.dps_5t)}</td>
            <td style="text-align:left;white-space:normal;font-size:11px">${esc((r.spells || []).join(', '))}</td>
          </tr>`).join('') || '<tr><td colspan="5" class="muted" style="text-align:center">Sem rotações registradas.</td></tr>'}</tbody>
        </table></div>
        <div class="muted" style="font-size:11px;margin-top:6px">${esc(d.note || '')}</div>
      </div>
    `;
  }

  async function simulate() {
    const { data } = await B().api('/api/calc/simulate', {
      method: 'POST',
      body: {
        class_name: state.className,
        level: state.level,
        magic_level: state.magicLevel,
        monster_id: state.monsterId,
        pack_size: state.packSize,
      },
    });
    state.last = data;
    renderResult(data);
  }

  async function activate() {
    if (!state.loaded) {
      state.loaded = true;
      const { data } = await B().api('/api/spells/meta');
      state.vocations = data.vocations || ['Juggernaut', 'Elementalist', 'Deadeye'];
      renderControls();
    }
    await simulate();
  }

  window.ForgeCalc = { activate };
})();
