(() => {
  'use strict';

  const B = () => window.ForgeBridge;
  const $ = (id) => document.getElementById(id);

  const SUBTABS = [
    ['storages', 'Storages'],
    ['opcodes', 'Opcodes'],
    ['aids', 'Action / Unique IDs'],
    ['scaffold', 'Novo Revscript'],
    ['calendar', 'Raids e Eventos'],
  ];

  const state = {
    loaded: false,
    subtab: 'storages',
    overview: null,
    calendar: null,
    scaffoldPreview: null,
  };

  function esc(s) { return B().esc(s); }

  function renderSubtabs() {
    const el = $('ids-subtabs');
    el.innerHTML = SUBTABS.map(([k, lbl]) =>
      `<button type="button" class="subtab ${state.subtab === k ? 'active' : ''}" data-ist="${k}">${esc(lbl)}</button>`
    ).join('');
    el.querySelectorAll('[data-ist]').forEach((b) => {
      b.addEventListener('click', () => { state.subtab = b.dataset.ist; renderSubtabs(); renderBody(); });
    });
  }

  function renderStorages() {
    const ov = state.overview;
    const cols = ov.storage_collisions || [];
    return `<div class="kpi-grid" style="margin-bottom:10px">
      <div class="kpi-card"><div class="kpi-label">Faixa reservada</div><div class="kpi-val" style="font-size:15px">${esc(ov.storage_range)}</div><div class="kpi-sub mono">${ov.storages.length} blocos no README</div></div>
      <div class="kpi-card"><div class="kpi-label">Próx. bloco (10)</div><div class="kpi-val">${ov.next_storage_10}</div><button class="btn btn-secondary btn-xs" type="button" data-copy="${ov.next_storage_10}">Copiar</button></div>
      <div class="kpi-card"><div class="kpi-label">Próx. bloco (20)</div><div class="kpi-val">${ov.next_storage_20}</div><button class="btn btn-secondary btn-xs" type="button" data-copy="${ov.next_storage_20}">Copiar</button></div>
      <div class="kpi-card"><div class="kpi-label">Colisões</div><div class="kpi-val" style="color:${cols.length ? 'var(--err)' : 'var(--ok)'}">${cols.length}</div><div class="kpi-sub">${cols.length ? 'revisar sobreposição' : 'nenhuma sobreposição'}</div></div>
    </div>
    <div class="matrix-wrap"><table class="matrix-table">
      <thead><tr><th>Início</th><th>Fim</th><th>Tam.</th><th style="text-align:left">Descrição</th></tr></thead>
      <tbody>${ov.storages.map((b) => `<tr>
        <td class="mono">${b.start}</td>
        <td class="mono">${b.end}</td>
        <td class="mono muted">${b.size}</td>
        <td style="text-align:left;white-space:normal;font-size:11.5px">${b.umbrella ? '<span class="badge">macro</span> ' : ''}${esc(b.desc)}</td>
      </tr>`).join('')}</tbody>
    </table></div>`;
  }

  function renderOpcodes() {
    const ov = state.overview;
    const cols = ov.opcode_collisions || [];
    return `<div class="kpi-grid" style="margin-bottom:10px">
      <div class="kpi-card"><div class="kpi-label">Opcodes registrados</div><div class="kpi-val">${ov.opcodes.length}</div><div class="kpi-sub mono">chaos_constants.lua</div></div>
      <div class="kpi-card"><div class="kpi-label">Próximo livre</div><div class="kpi-val">${ov.next_opcode}</div><button class="btn btn-secondary btn-xs" type="button" data-copy="${ov.next_opcode}">Copiar</button></div>
      <div class="kpi-card"><div class="kpi-label">Colisões</div><div class="kpi-val" style="color:${cols.length ? 'var(--err)' : 'var(--ok)'}">${cols.length}</div><div class="kpi-sub">${cols.length ? 'duplicados encontrados' : 'zero duplicados'}</div></div>
      <div class="kpi-card"><div class="kpi-label">Protocolo</div><div class="kpi-val">JSON</div><div class="kpi-sub">chunked acima de 8192 B</div></div>
    </div>
    <div class="matrix-wrap"><table class="matrix-table">
      <thead><tr><th>Opcode</th><th style="text-align:left">Nome</th><th style="text-align:left">Nota</th></tr></thead>
      <tbody>${ov.opcodes.map((o) => `<tr>
        <td class="mono">${o.opcode}</td>
        <td class="mono" style="text-align:left"><strong>${esc(o.name)}</strong></td>
        <td style="text-align:left;white-space:normal;font-size:11.5px" class="muted">${esc(o.note)}</td>
      </tr>`).join('')}</tbody>
    </table></div>`;
  }

  function renderAids() {
    const ov = state.overview;
    return `<div class="kpi-card" style="margin-bottom:10px;display:flex;justify-content:space-between;align-items:center">
      <div><div class="kpi-label">Próximo bloco sugerido de Action ID (faixa 47xxx)</div><div class="kpi-val">${ov.next_aid} – ${ov.next_aid + 9}</div></div>
      <button class="btn btn-secondary btn-sm" type="button" data-copy="${ov.next_aid}">Copiar ${ov.next_aid}</button>
    </div>
    <div class="matrix-wrap"><table class="matrix-table">
      <thead><tr><th>Valor / Faixa</th><th>Chave</th><th style="text-align:left">Arquivo</th></tr></thead>
      <tbody>${ov.aids.map((a) => `<tr>
        <td class="mono">${esc(a.value)}</td>
        <td class="mono">${esc(a.key)}</td>
        <td class="mono muted" style="text-align:left">${esc(a.file)}</td>
      </tr>`).join('')}</tbody>
    </table></div>`;
  }

  function renderScaffold() {
    const prev = state.scaffoldPreview;
    return `<div class="panel" style="padding:12px">
      <div class="field-row-3" style="align-items:end">
        <label class="field"><span>Slug (snake_case)</span><input id="scf-slug" class="input mono" type="text" placeholder="ember_trial" value="${esc(prev ? prev.slug : 'ember_trial')}"></label>
        <label class="field"><span>Tamanho do bloco de storage</span>
          <select id="scf-size" class="select mono"><option value="10">10</option><option value="20">20</option><option value="50">50</option></select>
        </label>
        <label class="btn-chip" style="height:34px;display:inline-flex;align-items:center;gap:6px;white-space:nowrap"><input id="scf-op" type="checkbox" checked>Reservar opcode estendido</label>
      </div>
      <div style="display:flex;gap:8px;margin-top:10px">
        <button id="btn-scf-preview" class="btn btn-secondary btn-sm" type="button">Prévia dry-run (4 arquivos)</button>
        <button id="btn-scf-create" class="btn btn-primary btn-sm" type="button">Criar arquivos no repo</button>
      </div>
      <div id="scf-msg" class="muted" style="margin-top:8px;font-size:12px"></div>
    </div>
    ${prev && prev.files ? prev.files.map((f) => `<div class="chart-card">
      <div class="card-head"><span class="mono" style="font-size:12px"><strong>${esc(f.rel)}</strong></span></div>
      <pre class="lua-excerpt">${esc(f.content)}</pre>
    </div>`).join('') : ''}`;
  }

  function renderCalendar() {
    const c = state.calendar;
    if (!c) return '<div class="muted">Carregando...</div>';
    return `<div class="kpi-grid" style="margin-bottom:10px">
      <div class="kpi-card"><div class="kpi-label">Fuso horário</div><div class="kpi-val" style="font-size:16px">${esc(c.timezone)}</div><div class="kpi-sub">${esc(c.timezone_name)}</div></div>
      <div class="kpi-card"><div class="kpi-label">Mini-eventos / dia</div><div class="kpi-val">${c.minievents_slots.length}</div><div class="kpi-sub mono">${esc(c.minievents_slots.slice(0, 4).join(', '))}...</div></div>
      <div class="kpi-card"><div class="kpi-label">Tipos na rotação</div><div class="kpi-val">${c.minievents_rotation.length}</div><div class="kpi-sub mono">${esc(c.minievents_rotation.join(', '))}</div></div>
      <div class="kpi-card"><div class="kpi-label">Eventos no calendário</div><div class="kpi-val">${c.events.length}</div><div class="kpi-sub">calendar_data.json</div></div>
    </div>
    <div class="chart-card" style="margin-bottom:10px">
      <h2 class="card-title">Horários fixos de mini-eventos (${esc(c.label)})</h2>
      <div class="voc-check-grid">${c.minievents_slots.map((s) => `<span class="badge mono">${esc(s)} BRT</span>`).join('')}</div>
    </div>
    <div class="systems-grid">${c.events.map((ev) => `<div class="sys-card">
      <div class="sys-card-head"><h3>${esc((ev.title && (ev.title['pt-BR'] || ev.title.en)) || ev.id)}</h3><span class="badge mono">${esc(ev.kind || 'event')}</span></div>
      <div class="muted" style="font-size:12px">${esc((ev.text && (ev.text['pt-BR'] || ev.text.en)) || '')}</div>
      <div class="muted mono" style="font-size:11px">status: ${esc(ev.status || '—')} ${ev.date ? `· ${esc(ev.date)}` : ''}</div>
    </div>`).join('')}</div>`;
  }

  function bindBody() {
    $('ids-body').querySelectorAll('[data-copy]').forEach((b) => {
      b.addEventListener('click', () => B().copyText(b.dataset.copy));
    });
    const bp = $('btn-scf-preview');
    const bc = $('btn-scf-create');
    if (bp) {
      bp.addEventListener('click', async () => {
        const { ok, data } = await B().api('/api/ids/scaffold', {
          method: 'POST',
          body: {
            slug: $('scf-slug').value.trim(),
            storage_size: Number($('scf-size').value || 10),
            need_opcode: $('scf-op').checked,
            dry_run: true,
          },
          allowError: true,
        });
        if (!ok || !data.ok) { $('scf-msg').textContent = data.error || 'Erro'; return; }
        state.scaffoldPreview = data;
        renderBody();
        $('scf-msg').textContent = `Prévia pronta: storage ${data.storage_block}${data.opcode ? `, opcode ${data.opcode}` : ''}.`;
      });
    }
    if (bc) {
      bc.addEventListener('click', async () => {
        const { ok, data } = await B().api('/api/ids/scaffold', {
          method: 'POST',
          body: {
            slug: $('scf-slug').value.trim(),
            storage_size: Number($('scf-size').value || 10),
            need_opcode: $('scf-op').checked,
            dry_run: false,
          },
          allowError: true,
        });
        if (!ok || !data.ok) { B().toast(data.error || 'Erro ao criar.', true); return; }
        state.scaffoldPreview = data;
        renderBody();
        B().toast(`4 arquivos criados para ${data.slug}.`);
        await B().refreshAll();
      });
    }
  }

  function renderBody() {
    const el = $('ids-body');
    if (state.subtab === 'storages') el.innerHTML = renderStorages();
    else if (state.subtab === 'opcodes') el.innerHTML = renderOpcodes();
    else if (state.subtab === 'aids') el.innerHTML = renderAids();
    else if (state.subtab === 'scaffold') el.innerHTML = renderScaffold();
    else el.innerHTML = renderCalendar();
    bindBody();
  }

  async function activate() {
    if (!state.loaded) {
      state.loaded = true;
      $('btn-ids-run-ci').addEventListener('click', async () => {
        const { data } = await B().api('/api/checks/run', { method: 'POST', body: { target: 'ids' } });
        B().toast(`Checagens iniciadas (${data.id})`);
        B().pollJobs();
      });
      const [ov, cal] = await Promise.all([B().api('/api/ids/overview'), B().api('/api/ids/calendar')]);
      state.overview = ov.data;
      state.calendar = cal.data;
    }
    renderSubtabs();
    renderBody();
  }

  window.ForgeIds = { activate };
})();
