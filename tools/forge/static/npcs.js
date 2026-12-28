(() => {
  'use strict';

  const B = () => window.ForgeBridge;
  const $ = (id) => document.getElementById(id);

  const FILTERS = [['all', 'Todos'], ['with_script', 'Com script'], ['shop', 'Com loja'], ['spawned', 'Spawnados']];
  const SUBTABS = [['general', 'Geral e Look'], ['messages', 'Falas'], ['shop', 'Loja e Keywords'], ['raw', 'XML isolado']];

  const state = {
    loaded: false,
    q: '',
    filter: 'all',
    items: [],
    counts: {},
    selectedId: null,
    detail: null,
    origEntry: null,
    entry: null,
    subtab: 'general',
    dirty: false,
    rawEdit: false,
    rawText: '',
    validation: { ok: true, errors: [], warnings: [] },
  };

  function esc(s) { return B().esc(s); }

  function syncSaveButton() {
    if (B().state.tab !== 'npcs') return;
    $('btn-save').disabled = !state.detail || !state.dirty || !state.validation.ok;
  }

  function markDirty() {
    state.dirty = true;
    $('npc-dirty-badge').classList.remove('hidden');
    $('btn-npc-revert').classList.remove('hidden');
    validateLive();
    syncSaveButton();
    renderPreview();
  }

  async function validateLive() {
    if (!state.entry) return;
    try {
      const { data } = await B().api('/api/npcs/validate', { method: 'POST', body: { entry: state.entry } });
      state.validation = data;
      renderValidation();
      syncSaveButton();
    } catch (_) {}
  }

  function renderValidation() {
    const el = $('npc-validation-list');
    const errs = state.validation.errors || [];
    const warns = state.validation.warnings || [];
    if (!errs.length && !warns.length) {
      el.innerHTML = '<div class="val-row ok">✓ Nenhum erro nas regras locais do NPC.</div>';
      return;
    }
    el.innerHTML = errs.map((e) => `<div class="val-row err">✗ ${esc(e.message)}</div>`).join('')
      + warns.map((w) => `<div class="val-row warn">⚠ ${esc(w.message)}</div>`).join('');
  }

  function renderFilters() {
    const el = $('npc-filter-chips');
    el.innerHTML = FILTERS.map(([k, lbl]) => {
      const c = state.counts[k] !== undefined ? state.counts[k] : '';
      return `<button type="button" class="btn-chip ${state.filter === k ? 'active' : ''}" data-nf="${k}">${esc(lbl)}${c !== '' ? ` <span class="mono muted">${c}</span>` : ''}</button>`;
    }).join('');
    el.querySelectorAll('[data-nf]').forEach((btn) => {
      btn.addEventListener('click', () => { state.filter = btn.dataset.nf; loadList(); });
    });
  }

  function renderList() {
    $('npc-list-count').textContent = `${state.items.length} ${state.items.length === 1 ? 'NPC' : 'NPCs'}`;
    const el = $('npc-list');
    el.innerHTML = state.items.map((n) => `
      <button type="button" class="monster-row ${state.selectedId === n.id ? 'active' : ''}" data-nid="${esc(n.id)}">
        ${B().rowPic('outfit', n.look_type, B().lookTint(n.look))}
        <div class="mr-main">
          <span class="mr-name">${esc(n.name)}</span>
          <span class="mr-meta mono">${esc(n.script || '(sem script)')}</span>
        </div>
        <div class="mr-right">${n.gold_loops > 0 ? '<span class="badge badge-warn">loop!</span>' : `<span class="mono muted">look ${esc(n.look_type)}</span>`}</div>
      </button>
    `).join('') || '<div class="muted" style="padding:12px">Nenhum NPC encontrado.</div>';
    el.querySelectorAll('[data-nid]').forEach((btn) => {
      btn.addEventListener('click', () => { if (me.leave()) selectNpc(btn.dataset.nid); });
    });
  }

  async function loadList() {
    const p = new URLSearchParams({ q: state.q, filter: state.filter });
    const { data } = await B().api(`/api/npcs/list?${p.toString()}`);
    state.items = data.items || [];
    state.counts = data.counts || {};
    renderFilters();
    renderList();
  }

  const me = window.ForgeBridge.page({ tab: 'npcs', dirty: () => state.dirty, loaded: () => state.loaded, now: true, reload: () => reload() });
  async function selectNpc(id) {
    const mine = state.asked = (state.asked || 0) + 1, { data } = await B().api(`/api/npcs/detail?id=${encodeURIComponent(id)}`);
    if (mine !== state.asked) return; // another NPC was chosen meanwhile
    state.selectedId = id;
    state.detail = data;
    state.origEntry = JSON.parse(JSON.stringify(data.entry));
    state.entry = JSON.parse(JSON.stringify(data.entry));
    state.rawText = data.raw_xml || '';
    state.rawEdit = false;
    state.dirty = false;
    state.validation = { ok: true, errors: [], warnings: [] };
    renderList();
    renderEditor();
    renderPreview();
    renderValidation();
    syncSaveButton();
  }

  function renderPreview() {
    if (!state.detail || !state.entry) return;
    const params = state.entry.parameters || [];
    const greet = (params.find((p) => p.key === 'message_greet') || {}).value || '(sem message_greet)';
    $('npc-greet-preview').innerHTML = `<div class="ingame-line"><strong>${esc(state.entry.name)}:</strong> ${esc(greet)}</div>`;
    const lk = state.entry.look || {};
    $('npc-look-summary').textContent = `type=${lk.type || 0} · head=${lk.head || 0} body=${lk.body || 0} legs=${lk.legs || 0} feet=${lk.feet || 0} addons=${lk.addons || 0}`;
    const sp = state.detail.spawns || [];
    $('npc-spawn-list').innerHTML = sp.length
      ? sp.map((s) => `<div class="used-row"><span class="mono">${esc(s)}</span></div>`).join('')
      : '<div class="muted" style="font-size:11.5px">Spawn via mapa ou script auxiliar.</div>';
  }

  function renderSubtabs() {
    const el = $('npc-subtabs');
    el.innerHTML = SUBTABS.map(([k, lbl]) =>
      `<button type="button" class="subtab ${state.subtab === k ? 'active' : ''}" data-nst="${k}">${esc(lbl)}</button>`
    ).join('');
    el.querySelectorAll('[data-nst]').forEach((btn) => {
      btn.addEventListener('click', () => { state.subtab = btn.dataset.nst; renderSubtabs(); renderBody(); });
    });
  }

  function renderEditor() {
    if (!state.detail) {
      $('npc-editor-empty').classList.remove('hidden');
      $('npc-editor-content').classList.add('hidden');
      return;
    }
    $('npc-editor-empty').classList.add('hidden');
    $('npc-editor-content').classList.remove('hidden');
    $('npc-title').textContent = state.entry.name;
    $('npc-file').textContent = state.detail.file;
    $('npc-dirty-badge').classList.toggle('hidden', !state.dirty);
    $('btn-npc-revert').classList.toggle('hidden', !state.dirty);
    const made = /^forge_(\w+)\.lua$/.exec(state.entry.script || '');
    $('btn-npc-maker').classList.toggle('hidden', !made);
    $('btn-npc-maker').onclick = () => window.ForgeNpcMaker.open(made[1]);
    const loops = state.detail.gold_loops || [];
    const lb = $('npc-loop-badge');
    lb.classList.toggle('hidden', !loops.length);
    if (loops.length) lb.textContent = `${loops.length} laço(s) de ouro`;
    renderSubtabs();
    renderBody();
  }

  function renderBody() {
    const body = $('npc-editor-body');
    const e = state.entry;
    const d = state.detail;

    if (state.subtab === 'general') {
      const lk = e.look || {};
      const scripts = d.available_scripts || [];
      body.innerHTML = `<div class="form-grid">
        <div class="field-row">
          <label class="field"><span>Nome</span><input class="input" data-nfld="name" value="${esc(e.name)}"></label>
          <label class="field"><span>Script Lua</span>
            <select class="select mono" data-nfld="script">
              <option value="${esc(e.script)}">${esc(e.script || '(vazio)')}</option>
              ${scripts.filter((s) => s !== e.script).map((s) => `<option value="${esc(s)}">${esc(s)}</option>`).join('')}
            </select>
          </label>
        </div>
        <div class="field-row">
          <label class="field"><span>walkinterval (ms)</span><input class="input mono" type="number" min="0" data-nfld="walkinterval" value="${esc(e.walkinterval)}"></label>
          <label class="field"><span>floorchange</span><input class="input mono" type="number" min="0" max="1" data-nfld="floorchange" value="${esc(e.floorchange)}"></label>
        </div>
        <div class="field-row-3">
          <label class="field"><span>look type</span><input class="input mono" type="number" min="0" data-nlk="type" value="${esc(lk.type || '0')}"></label>
          <label class="field"><span>addons (0..3)</span><input class="input mono" type="number" min="0" max="3" data-nlk="addons" value="${esc(lk.addons || '0')}"></label>
          <label class="field"><span>mount</span><input class="input mono" type="number" min="0" data-nlk="mount" value="${esc(lk.mount || '')}"></label>
        </div>
        <div class="field-row-4">
          <label class="field"><span>head</span><input class="input mono" type="number" min="0" max="132" data-nlk="head" value="${esc(lk.head || '0')}"></label>
          <label class="field"><span>body</span><input class="input mono" type="number" min="0" max="132" data-nlk="body" value="${esc(lk.body || '0')}"></label>
          <label class="field"><span>legs</span><input class="input mono" type="number" min="0" max="132" data-nlk="legs" value="${esc(lk.legs || '0')}"></label>
          <label class="field"><span>feet</span><input class="input mono" type="number" min="0" max="132" data-nlk="feet" value="${esc(lk.feet || '0')}"></label>
        </div>
      </div>`;
      body.querySelectorAll('[data-nfld]').forEach((el) => {
        el.addEventListener('input', () => { e[el.dataset.nfld] = el.value; $('npc-title').textContent = e.name; markDirty(); });
      });
      body.querySelectorAll('[data-nlk]').forEach((el) => {
        el.addEventListener('input', () => { e.look[el.dataset.nlk] = el.value; markDirty(); });
      });
      return;
    }

    if (state.subtab === 'messages') {
      const params = e.parameters || [];
      body.innerHTML = `<div class="form-grid">
        ${params.map((p, i) => `
          <label class="field">
            <span class="mono">${esc(p.key)}</span>
            <input class="input" data-pidx="${i}" value="${esc(p.value)}">
          </label>
        `).join('') || '<div class="muted">Sem &lt;parameters&gt; neste NPC.</div>'}
      </div>`;
      body.querySelectorAll('[data-pidx]').forEach((el) => {
        el.addEventListener('input', () => {
          e.parameters[Number(el.dataset.pidx)].value = el.value;
          markDirty();
        });
      });
      return;
    }

    if (state.subtab === 'shop') {
      const kws = d.keywords || [];
      const buy = d.buy || [];
      const sell = d.sell || [];
      const loops = d.gold_loops || [];
      body.innerHTML = `<div class="form-grid">
        ${loops.length ? `<div class="val-row err">✗ Laços de ouro detectados: ${loops.map((l) => `${esc(l.name)} (venda ${l.sell_price} >= compra ${l.buy_price})`).join(' · ')}</div>`
          : '<div class="val-row ok">✓ Nenhum laço de ouro (venda &gt;= compra) detectado neste NPC.</div>'}
        <div class="field"><span>Palavras-chave detectadas no Lua (${kws.length})</span>
          <div class="voc-check-grid">${kws.map((k) => `<span class="badge mono">${esc(k)}</span>`).join('') || '<span class="muted">(nenhuma)</span>'}</div>
        </div>
        <div class="field"><span>Itens de compra (${buy.length}) e venda (${sell.length})</span>
          <div class="matrix-wrap"><table class="matrix-table">
            <thead><tr><th>Tipo</th><th style="text-align:left">Item</th><th>ID</th><th>Preço (gp)</th><th>Fonte</th></tr></thead>
            <tbody>${buy.concat(sell).map((s) => `<tr>
              <td class="mono">${s.kind === 'buy' ? 'compra' : 'venda'}</td>
              <td style="text-align:left">${esc(s.name)}</td>
              <td class="mono">${s.item_id}</td>
              <td class="mono">${B().fmtNum(s.price)}</td>
              <td class="mono muted">${esc(s.source)}</td>
            </tr>`).join('') || '<tr><td colspan="5" class="muted" style="text-align:center">Sem lista fixa de loja (ou loja dinâmica por script).</td></tr>'}</tbody>
          </table></div>
        </div>
      </div>`;
      return;
    }

    if (state.subtab === 'raw') {
      body.innerHTML = `<div class="form-grid">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:10px">
          <span class="muted">XML de <code>${esc(d.file)}</code>. Comentários intactos fora do bloco alterado.</span>
          <label class="btn-chip" style="cursor:pointer;white-space:nowrap;display:inline-flex;align-items:center;gap:5px;flex-shrink:0"><input id="npc-raw-toggle" type="checkbox" ${state.rawEdit ? 'checked' : ''}>Editar XML à mão</label>
        </div>
        <textarea id="npc-raw-area" class="input raw-xml-area" ${state.rawEdit ? '' : 'readonly'}>${esc(state.rawText)}</textarea>
      </div>`;
      const tg = $('npc-raw-toggle');
      tg.addEventListener('change', () => { state.rawEdit = tg.checked; $('npc-raw-area').readOnly = !state.rawEdit; if (state.rawEdit) markDirty(); });
      $('npc-raw-area').addEventListener('input', (ev) => { state.rawText = ev.target.value; if (state.rawEdit) markDirty(); });
    }
  }

  async function openDiffAndSave() {
    if (!state.selectedId || !state.dirty) return;
    const payload = state.rawEdit ? { id: state.selectedId, raw_xml: state.rawText } : { id: state.selectedId, entry: state.entry };
    const { data } = await B().api('/api/npcs/diff', { method: 'POST', body: payload });
    state.validation = data.validation;
    renderValidation();
    B().openDiffModal(data, async () => {
      const res = await B().api('/api/npcs/save', { method: 'POST', body: payload, allowError: true });
      if (!res.ok || !res.data.ok) { B().toast(res.data.error || 'Erro ao gravar NPC.', true); return; }
      B().closeModals();
      B().toast('NPC gravado com backup.');
      await B().refreshAll();
      await loadList();
      await selectNpc(state.selectedId);
    });
  }

  async function activate() {
    if (!state.loaded) {
      state.loaded = true;
      $('npc-search').addEventListener('input', (e) => { state.q = e.target.value; loadList(); });
      $('btn-npc-revert').addEventListener('click', () => {
        if (!state.origEntry) return;
        state.entry = JSON.parse(JSON.stringify(state.origEntry));
        state.rawText = state.detail.raw_xml || '';
        state.rawEdit = false;
        state.dirty = false;
        state.validation = { ok: true, errors: [], warnings: [] };
        renderEditor(); renderPreview(); renderValidation(); syncSaveButton();
      });
      $('btn-npc-run-ci').addEventListener('click', async () => {
        const { data } = await B().api('/api/checks/run', { method: 'POST', body: { target: 'npcs' } });
        B().toast(`Checagens de NPCs iniciadas (${data.id})`);
        B().pollJobs();
      });
      await loadList();
      if (state.items.length) await selectNpc(state.items[0].id);
    } else {
      syncSaveButton();
    }
  }

  async function reload() {
    if (!state.loaded) return;
    await loadList();
    const all = (await B().api('/api/npcs/list')).data.items || [];
    const left = all.some((n) => n.id === state.selectedId) ? state.selectedId : all.length && state.selectedId ? all[0].id : null; // an undo can take the open NPC away
    if (left) await selectNpc(left);
  }

  window.ForgeNpcs = { current: () => state.entry, activate, reload, syncSaveButton, openDiffAndSave };
})();
