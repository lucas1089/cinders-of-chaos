(() => {
  'use strict';

  const B = () => window.ForgeBridge;
  const $ = (id) => document.getElementById(id);

  const GROUPS = [
    ['all', 'Todas'],
    ['mainquest', 'Principal'],
    ['tales', 'Tales'],
    ['campaign', 'Campanha'],
    ['spellquest', 'Magias'],
    ['ascension', 'Ascensão'],
  ];

  const state = { loaded: false, group: 'all', q: '', items: [], counts: {}, selected: null, detail: null, doc: null };
  function esc(s) { return B().esc(s); }

  function renderChips() {
    const el = $('quest-filter-chips');
    el.innerHTML = GROUPS.map(([k, lbl]) => {
      const c = state.counts[k] !== undefined ? state.counts[k] : '';
      return `<button type="button" class="btn-chip ${state.group === k ? 'active' : ''}" data-qg="${k}">${esc(lbl)}${c !== '' ? ` <span class="mono muted">${c}</span>` : ''}</button>`;
    }).join('');
    el.querySelectorAll('[data-qg]').forEach((b) => {
      b.addEventListener('click', () => { state.group = b.dataset.qg; loadList(); });
    });
  }

  function renderList() {
    $('quest-list-count').textContent = `${state.items.length} missões`;
    const el = $('quest-list');
    el.innerHTML = state.items.map((q) => `
      <button type="button" class="monster-row ${state.selected === q.id ? 'active' : ''}" data-qid="${esc(q.id)}" data-grp="${esc(q.group)}" data-key="${esc(q.key)}">
        <div class="mr-main">
          <span class="mr-name">${esc(q.name)}</span>
          <span class="mr-meta mono">${esc(q.group)} · ${q.steps_count} passos</span>
        </div>
        <div class="mr-right"><span class="mono muted">${q.min_level > 0 ? `lv ${q.min_level}` : ''}</span></div>
      </button>
    `).join('') || '<div class="muted" style="padding:12px">Nenhuma missão encontrada.</div>';
    el.querySelectorAll('[data-qid]').forEach((b) => {
      b.addEventListener('click', () => selectQuest(b.dataset.grp, b.dataset.key, b.dataset.qid));
    });
  }

  async function loadList() {
    const p = new URLSearchParams({ group: state.group, q: state.q });
    const { data } = await B().api(`/api/quests/list?${p.toString()}`);
    state.items = data.items || [];
    state.counts = data.counts || {};
    renderChips();
    renderList();
  }

  const leave = () => !state.doc || !state.doc.dirty || window.confirm('Há mudanças não gravadas nesta missão. Descartar?');
  async function startEdit() {
    const { group, key } = state.detail;
    $('btn-qst-edit').textContent = 'Voltar a ler';
    try { state.doc = await window.ForgeQuestForm.edit({ el: $('qst-body'), group, key, done: async () => { state.doc = null; await loadList(); await selectQuest(group, key); await startEdit(); } }); } catch (e) { B().toast(e.message, true); }
  }
  async function startNew() {
    if (!leave()) return;
    state.doc = null; state.selected = null; renderList();
    $('quest-editor-empty').classList.add('hidden'); $('quest-editor-content').classList.remove('hidden');
    $('qst-title').textContent = 'Nova história'; $('qst-group-badge').textContent = 'tales'; $('qst-storage').textContent = ''; $('qst-warning').classList.add('hidden'); $('btn-qst-edit').classList.add('hidden');
    try { await window.ForgeQuestForm.newTale($('qst-body'), async (key) => { await loadList(); if (key) { await selectQuest('tales', key); await startEdit(); } else if (state.items.length) await selectQuest(state.items[0].group, state.items[0].key, state.items[0].id); }); } catch (e) { B().toast(e.message, true); }
  }

  async function selectQuest(group, key, fullId) {
    if (!leave()) return;
    state.doc = null; $('btn-qst-edit').textContent = 'Editar'; $('btn-qst-edit').classList.remove('hidden');
    const { data } = await B().api(`/api/quests/detail?group=${encodeURIComponent(group)}&key=${encodeURIComponent(key)}`);
    state.selected = fullId || `${group}:${key}`;
    state.detail = data;
    renderList();
    $('quest-editor-empty').classList.add('hidden');
    $('quest-editor-content').classList.remove('hidden');
    $('qst-title').textContent = data.name;
    $('qst-group-badge').textContent = data.group;
    $('qst-storage').textContent = data.storage_block || '';
    const wb = $('qst-warning');
    wb.classList.toggle('hidden', !data.warning);
    wb.textContent = data.warning || '';
    $('qst-file').textContent = data.file || '';
    $('qst-rewards').textContent = JSON.stringify(data.rewards || {}, null, 2);

    const steps = data.steps || [];
    $('qst-body').innerHTML = `<div class="matrix-wrap"><table class="matrix-table" style="table-layout:fixed">
      <thead><tr><th style="width:36px">#</th><th style="width:28%;text-align:left">Passo / Chave</th><th style="width:38px">Lv</th><th style="text-align:left">Texto (PT / EN)</th><th style="width:94px;text-align:left">Storage</th></tr></thead>
      <tbody>${steps.slice(0, 140).map((s) => {
        const pt = (s.text && s.text.pt) || '';
        const en = (s.text && s.text.en) || '';
        return `<tr>
        <td class="mono">${s.index}</td>
        <td style="text-align:left;white-space:normal"><strong>${esc((s.title && (s.title.pt || s.title.en)) || s.key)}</strong><div class="muted mono" style="font-size:10.5px">${esc(s.key)}${s.chapter_name ? ` · ${esc(s.chapter_name)}` : ''}</div></td>
        <td class="mono">${s.level || '—'}</td>
        <td style="text-align:left;white-space:normal;font-size:11.5px">${esc(pt || en || '—')}${pt && en && pt !== en ? `<div class="muted" style="font-size:10.5px;margin-top:2px">${esc(en)}</div>` : ''}</td>
        <td class="mono muted" style="text-align:left;white-space:normal;font-size:10.5px">${esc(s.storage || '—')}</td>
      </tr>`;
      }).join('') || '<tr><td colspan="5" class="muted" style="text-align:center">Sem passos.</td></tr>'}</tbody>
    </table></div>`;
  }

  window.ForgeBridge.page({ tab: 'quests', dirty: () => state.doc.dirty, loaded: () => state.loaded, now: true, reload: async () => {
    state.doc = null; await loadList(); const q = state.items.find((x) => x.id === state.selected) || state.items[0]; if (q) await selectQuest(q.group, q.key, q.id);
  } });
  async function activate() {
    if (!state.loaded) {
      state.loaded = true;
      $('quest-search').addEventListener('input', (e) => { state.q = e.target.value; loadList(); });
      $('btn-qst-edit').addEventListener('click', () => (state.doc ? selectQuest(state.detail.group, state.detail.key) : startEdit()));
      $('btn-qst-new').addEventListener('click', startNew);
      $('btn-qst-run-ci').addEventListener('click', async () => {
        const { data } = await B().api('/api/checks/run', { method: 'POST', body: { target: 'check_quest_npcs' } });
        B().toast(`check_quest_npcs iniciado (${data.id})`);
        B().pollJobs();
      });
      await loadList();
      if (state.items.length) {
        const mq = state.items.find((x) => x.group === 'mainquest') || state.items[0];
        await selectQuest(mq.group, mq.key, mq.id);
      }
    }
  }

  window.ForgeQuests = { activate };
})();
