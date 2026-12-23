(() => {
  'use strict';

  const B = () => window.ForgeBridge;
  const $ = (id) => document.getElementById(id);

  const FILTERS = [
    ['all', 'Todos'],
    ['missing', 'Faltando'],
    ['same_as_en', 'Igual ao EN'],
    ['placeholder_err', 'Erro %'],
    ['has_placeholders', 'Com %/{}'],
  ];

  const state = {
    loaded: false,
    source: 'server',
    filter: 'all',
    q: '',
    page: 1,
    page_size: 40,
    items: [],
    counts: {},
    total: 0,
    totalPages: 1,
    searchTimer: null,
  };

  function esc(s) { return B().esc(s); }

  function renderToolbar() {
    $('txt-toolbar').innerHTML = `
      <div style="display:flex;gap:6px;flex-wrap:wrap;align-items:center">
        <button type="button" class="btn-chip ${state.source === 'server' ? 'active' : ''}" data-tsrc="server">Servidor <span class="mono muted">${state.counts.server_total || 0}</span></button>
        <button type="button" class="btn-chip ${state.source === 'client' ? 'active' : ''}" data-tsrc="client">Cliente <span class="mono muted">${state.counts.client_total || 0}</span></button>
        <span style="width:1px;height:18px;background:var(--border);margin:0 4px"></span>
        ${FILTERS.map(([k, lbl]) => {
          const c = state.counts[k] !== undefined ? state.counts[k] : '';
          return `<button type="button" class="btn-chip ${state.filter === k ? 'active' : ''}" data-tf="${k}">${esc(lbl)}${c !== '' ? ` <span class="mono muted">${c}</span>` : ''}</button>`;
        }).join('')}
      </div>
      <input id="txt-search" class="input" type="search" placeholder="🔎 buscar chave EN ou tradução PT..." value="${esc(state.q)}" style="width:280px">
    `;
    $('txt-toolbar').querySelectorAll('[data-tsrc]').forEach((b) => {
      b.addEventListener('click', () => { state.source = b.dataset.tsrc; state.page = 1; loadList(); });
    });
    $('txt-toolbar').querySelectorAll('[data-tf]').forEach((b) => {
      b.addEventListener('click', () => { state.filter = b.dataset.tf; state.page = 1; loadList(); });
    });
    $('txt-search').addEventListener('input', (e) => {
      clearTimeout(state.searchTimer);
      state.searchTimer = setTimeout(() => { state.q = e.target.value; state.page = 1; loadList(); }, 180);
    });
  }

  function renderTable() {
    $('txt-table-wrap').innerHTML = `<table class="matrix-table">
      <thead><tr><th style="width:52px">Linha</th><th style="width:42%;text-align:left">Inglês (EN)</th><th style="text-align:left">Português (PT-BR)</th><th style="width:90px">Ação</th></tr></thead>
      <tbody>${state.items.map((r, i) => `<tr>
        <td class="mono muted">${r.line}</td>
        <td style="text-align:left;white-space:normal;font-size:12px">${esc(r.key)}</td>
        <td style="text-align:left;white-space:normal">
          <input class="input" data-tpt="${i}" value="${esc(r.pt)}" style="font-size:12px;padding:4px 7px">
          ${r.placeholder_err ? `<div class="val-row err" style="margin-top:3px">✗ ${esc(r.placeholder_err)}</div>` : ''}
        </td>
        <td><button type="button" class="btn btn-secondary btn-xs" data-tsave="${i}">Diff/Salvar</button></td>
      </tr>`).join('') || '<tr><td colspan="4" class="muted" style="text-align:center">Nenhum texto encontrado.</td></tr>'}</tbody>
    </table>`;
    $('txt-table-wrap').querySelectorAll('[data-tsave]').forEach((btn) => {
      btn.addEventListener('click', async () => {
        const idx = Number(btn.dataset.tsave);
        const item = state.items[idx];
        const newPt = $('txt-table-wrap').querySelector(`[data-tpt="${idx}"]`).value;
        const { data } = await B().api('/api/texts/diff', {
          method: 'POST',
          body: { source: state.source, key: item.key, pt: newPt, is_new: false },
        });
        B().openDiffModal(data, async () => {
          const res = await B().api('/api/texts/save', {
            method: 'POST',
            body: { source: state.source, key: item.key, pt: newPt, is_new: false },
            allowError: true,
          });
          if (!res.ok || !res.data.ok) { B().toast(res.data.error || 'Erro ao gravar texto.', true); return; }
          B().closeModals();
          B().toast('Texto gravado com backup.');
          await loadList();
        });
      });
    });

    $('txt-pager').innerHTML = `
      <span class="muted mono">${state.total} entradas · pág ${state.page}/${state.totalPages}</span>
      <div style="display:flex;gap:6px">
        <button id="btn-txt-prev" class="btn btn-secondary btn-xs" type="button" ${state.page <= 1 ? 'disabled' : ''}>‹ Anterior</button>
        <button id="btn-txt-next" class="btn btn-secondary btn-xs" type="button" ${state.page >= state.totalPages ? 'disabled' : ''}>Próxima ›</button>
      </div>
    `;
    $('btn-txt-prev').addEventListener('click', () => { if (state.page > 1) { state.page -= 1; loadList(); } });
    $('btn-txt-next').addEventListener('click', () => { if (state.page < state.totalPages) { state.page += 1; loadList(); } });
  }

  async function loadList() {
    const p = new URLSearchParams({
      source: state.source,
      filter: state.filter,
      q: state.q,
      page: String(state.page),
      page_size: String(state.page_size),
    });
    const { data } = await B().api(`/api/texts/list?${p.toString()}`);
    state.items = data.items || [];
    state.counts = data.counts || {};
    state.total = data.total || 0;
    state.totalPages = data.total_pages || 1;
    renderToolbar();
    renderTable();
  }

  async function activate() {
    if (!state.loaded) {
      state.loaded = true;
      $('btn-txt-new').addEventListener('click', () => {
        $('tcr-src').value = state.source;
        $('tcr-en').value = '';
        $('tcr-pt').value = '';
        $('tcr-error').classList.add('hidden');
        B().openModal('modal-text-new');
      });
      $('btn-tcr-preview').addEventListener('click', async () => {
        const src = $('tcr-src').value;
        const en = $('tcr-en').value;
        const pt = $('tcr-pt').value;
        const { data } = await B().api('/api/texts/diff', { method: 'POST', body: { source: src, key: en, pt, is_new: true } });
        if (!data.validation.ok) {
          $('tcr-error').textContent = data.validation.errors.map((e) => e.message).join(' · ');
          $('tcr-error').classList.remove('hidden');
          return;
        }
        B().openDiffModal(data, async () => {
          const res = await B().api('/api/texts/save', { method: 'POST', body: { source: src, key: en, pt, is_new: true }, allowError: true });
          if (!res.ok || !res.data.ok) { B().toast(res.data.error || 'Erro ao adicionar texto.', true); return; }
          B().closeModals();
          B().toast('Texto adicionado com backup.');
          state.source = src;
          await loadList();
        });
      });
      $('btn-txt-run-ci').addEventListener('click', async () => {
        const { data } = await B().api('/api/checks/run', { method: 'POST', body: { target: 'texts' } });
        B().toast(`Checagens de textos iniciadas (${data.id})`);
        B().pollJobs();
      });
      await loadList();
    }
  }

  async function reload() {
    if (!state.loaded) return;
    await loadList();
  }

  window.ForgeTexts = { activate, reload, find: async (source, key) => { state.source = source; state.q = key; state.page = 1; await activate(); const s = $('txt-search'); if (s) s.value = key; await loadList(); } };
})();
