(() => {
  'use strict';

  const B = () => window.ForgeBridge;
  const $ = (id) => document.getElementById(id);

  const istate = {
    initialized: false,
    meta: null,
    viewMode: 'list', // list | grid
    filter: 'all',
    sort: 'id',
    query: '',
    page: 1,
    pageSize: 48,
    listData: null,
    selected: null, // {id, source}
    detail: null,
    origEntry: null,
    entry: null,
    rawXml: '',
    rawEdited: false,
    subtab: 'attrs', // attrs | bonus | equip | xml | used
    dirty: false,
    validation: { ok: true, errors: [], warnings: [] },
  };

  function itemIconSvg(category, size = 36) {
    const map = {
      weapons: { bg: '#2c1e16', fg: '#d6a24a', path: 'M20 5l-1.5 5.5L11 18l-2-2-2 2 3 3-3 3 2 2 3-3 3 3 2-2-2-2 7.5-7.5L27 12l-7-7z' },
      armor: { bg: '#1b222c', fg: '#7aa2d4', path: 'M16 4L6 8v6c0 7 4.2 12.2 10 14 5.8-1.8 10-7 10-14V8l-10-4z' },
      containers: { bg: '#261e16', fg: '#c48f52', path: 'M7 10h18v16H7V10zm4-3a5 5 0 0 1 10 0v3h-2V7a3 3 0 0 0-6 0v3h-2V7z' },
      other: { bg: '#201c1a', fg: '#9a8f82', path: 'M16 5l9 6v10l-9 6-9-6V11l9-6zm0 4.5L11 13v6l5 3.5L21 19v-6l-5-3.5z' },
    };
    const c = map[category] || map.other;
    return `<svg width="${size}" height="${size}" viewBox="0 0 32 32" aria-hidden="true">
      <rect width="32" height="32" rx="6" fill="${c.bg}" stroke="#3a312a"/>
      <path d="${c.path}" fill="${c.fg}" opacity="0.92"/>
    </svg>`;
  }

  function attrsMap() {
    const out = {};
    for (const a of (istate.entry && istate.entry.attributes) || []) {
      if (a.key) out[a.key] = String(a.value ?? '');
    }
    return out;
  }

  function setAttr(key, value) {
    if (!istate.entry) return;
    istate.entry.attributes = istate.entry.attributes || [];
    const idx = istate.entry.attributes.findIndex((a) => a.key === key);
    if (value === '' || value == null) {
      if (idx >= 0) istate.entry.attributes.splice(idx, 1);
    } else if (idx >= 0) {
      istate.entry.attributes[idx].value = String(value);
    } else {
      istate.entry.attributes.push({ key, value: String(value) });
    }
    markDirty();
  }

  function syncSaveButton() {
    const btn = $('btn-save');
    if (B().state.tab !== 'items') return;
    btn.disabled = !(istate.detail && istate.detail.editable) || !istate.dirty || !istate.validation.ok;
  }

  function markDirty() {
    if (!istate.detail || !istate.detail.editable) return;
    const structDirty = JSON.stringify(istate.entry) !== JSON.stringify(istate.origEntry);
    istate.dirty = istate.rawEdited || structDirty;
    $('it-dirty-badge').classList.toggle('hidden', !istate.dirty);
    $('btn-it-revert').classList.toggle('hidden', !istate.dirty);
    syncSaveButton();
    renderLiveTooltip();
    scheduleValidate();
  }

  let valTimer = null;
  function scheduleValidate() {
    clearTimeout(valTimer);
    valTimer = setTimeout(async () => {
      if (!istate.entry || !istate.detail || !istate.detail.editable) return;
      try {
        if (istate.rawEdited) {
          const { data } = await B().api('/api/items/diff', {
            method: 'POST',
            body: { id: istate.entry.id, raw_xml: istate.rawXml },
            allowError: true,
          });
          if (data.validation) istate.validation = data.validation;
          else istate.validation = { ok: false, errors: [{ field: 'xml', code: 'xml', message: data.error || 'XML inválido' }], warnings: [] };
        } else {
          const { data } = await B().api('/api/items/validate', {
            method: 'POST',
            body: { entry: istate.entry, is_new: false },
          });
          istate.validation = data;
        }
        renderValidation();
        syncSaveButton();
      } catch (e) {
        console.error(e);
      }
    }, 180);
  }

  async function loadMeta() {
    const { data } = await B().api('/api/items/meta');
    istate.meta = data;
  }

  async function loadList() {
    const params = new URLSearchParams({
      q: istate.query,
      filter: istate.filter,
      sort: istate.sort,
      page: String(istate.page),
      page_size: String(istate.pageSize),
    });
    const { data } = await B().api(`/api/items/list?${params.toString()}`);
    istate.listData = data;
    renderFilterChips();
    renderList();
  }

  function renderFilterChips() {
    const c = (istate.listData && istate.listData.counts) || {};
    const defs = [
      ['all', `Todos (${c.all || 0})`],
      ['unique', `Únicos (${c.unique || 0})`],
      ['csv', `CSVs (${c.csv || 0})`],
      ['weapons', `Armas (${c.weapons || 0})`],
      ['armor', `Armaduras (${c.armor || 0})`],
      ['containers', `Containers (${c.containers || 0})`],
      ['forge_used', `Usados (${c.forge_used || 0})`],
      ['missing_xml', `Fora XML (${c.missing_xml || 0})`],
    ];
    const el = $('item-filter-chips');
    el.innerHTML = defs.map(([k, lbl]) =>
      `<button type="button" class="btn-chip ${istate.filter === k ? 'active' : ''}" data-ifk="${k}">${B().esc(lbl)}</button>`
    ).join('') + [['noxml', 'Sem items.xml'], ['free', 'Sprites livres']].map(([k, t]) => `<button type="button" class="btn-chip" data-ipair="${k}" title="Abre no navegador do par">${t} ↗</button>`).join('');
    el.querySelectorAll('[data-ipair]').forEach((b) => { b.onclick = async () => { await B().switchTab('sprites'); window.ForgeSprites.openPair({ kind: 'items', only: b.dataset.ipair }); }; });
    el.querySelectorAll('[data-ifk]').forEach((btn) => {
      btn.addEventListener('click', () => {
        istate.filter = btn.dataset.ifk;
        istate.page = 1;
        loadList();
      });
    });
  }

  function renderList() {
    const d = istate.listData;
    const el = $('item-list');
    if (!d) { el.innerHTML = ''; return; }
    $('item-list-count').textContent = `${d.total} itens`;
    $('item-page-label').textContent = `${d.page}/${d.total_pages}`;
    $('btn-item-prev').disabled = d.page <= 1;
    $('btn-item-next').disabled = d.page >= d.total_pages;

    const esc = B().esc;
    if (istate.viewMode === 'grid') {
      el.className = 'monster-list item-grid';
      el.innerHTML = d.items.map((it) => {
        const active = istate.selected && istate.selected.id === it.id && istate.selected.source === it.source ? 'active' : '';
        return `<button type="button" class="item-card ${active}" data-iid="${it.id}" data-isrc="${esc(it.source)}" title="${esc(it.name)}">
          <span class="item-card-pic" data-cat="${esc(it.category)}"><img src="/api/sprite/item?id=${it.id}" alt="" loading="lazy"></span>
          <div class="item-card-name">${esc(it.name)}</div>
          <div class="item-card-id">#${it.id} · ${esc(it.source)}</div>
        </button>`;
      }).join('');
    } else {
      el.className = 'monster-list';
      el.innerHTML = d.items.map((it) => {
        const active = istate.selected && istate.selected.id === it.id && istate.selected.source === it.source ? 'active' : '';
        const badges = [];
        if (it.source === 'unique') badges.push('<span class="mr-tag boss">único</span>');
        else if (it.source === 'csv') badges.push('<span class="mr-tag">csv</span>');
        else badges.push('<span class="mr-tag">base</span>');
        if (it.used_count > 0) badges.push(`<span class="mr-tag">${it.used_count} uso</span>`);
        return `<button type="button" class="monster-row ${active}" data-iid="${it.id}" data-isrc="${esc(it.source)}">
          ${B().rowPic('item', it.id)}
          <div style="min-width:0">
            <div class="mr-name">${esc(it.name)}${badges.join('')}</div>
            <div class="mr-sub">${esc(it.category)}${it.set ? ' · set:' + esc(it.set) : ''}${it.level ? ' · lv ' + it.level : ''}</div>
          </div>
          <div class="mr-lv">#${it.id}</div>
        </button>`;
      }).join('');
    }
    el.querySelectorAll('.item-card-pic img').forEach((img) => img.addEventListener('error', () => { const box = img.parentElement; box.innerHTML = itemIconSvg(box.dataset.cat, 36); }, { once: true }));
    el.querySelectorAll('[data-iid]').forEach((btn) => {
      btn.addEventListener('click', () => { if (!(istate.dirty && istate.selected.id === Number(btn.dataset.iid) && istate.selected.source === btn.dataset.isrc)) selectItem(Number(btn.dataset.iid), btn.dataset.isrc); });
    });
  }

  async function selectItem(id, source = 'unique') {
    if (istate.dirty && (!istate.selected || istate.selected.id !== id || istate.selected.source !== source)) {
      if (!confirm('Existem alterações não gravadas neste item. Descartar?')) return;
    }
    const mine = istate.asked = (istate.asked || 0) + 1, { data } = await B().api(`/api/items/detail?id=${encodeURIComponent(id)}&source=${encodeURIComponent(source)}`);
    if (mine !== istate.asked) return; // another item was chosen meanwhile
    istate.selected = { id: data.id, source: data.source };
    istate.detail = data;
    istate.origEntry = JSON.parse(JSON.stringify(data.entry));
    istate.entry = JSON.parse(JSON.stringify(data.entry));
    istate.rawXml = data.entry.raw_block || '';
    istate.rawEdited = false;
    istate.dirty = false;
    istate.validation = data.validation || { ok: true, errors: [], warnings: [] };
    $('item-editor-empty').classList.add('hidden');
    $('item-editor-content').classList.remove('hidden');
    renderList();
    renderEditor();
    renderSpritePreview();
    renderLiveTooltip();
    renderValidation();
    syncSaveButton();
  }

  function renderSubtabs() {
    const tabs = [
      ['attrs', 'Atributos'],
      ['bonus', 'Bônus Cinders'],
      ['equip', 'Regras de equipar'],
      ['xml', 'XML isolado'],
      ['used', 'Usado em'],
    ];
    const el = $('item-subtabs');
    el.innerHTML = tabs.map(([id, lbl]) =>
      `<button type="button" class="subtab ${istate.subtab === id ? 'active' : ''}" data-isub="${id}">${B().esc(lbl)}</button>`
    ).join('');
    el.querySelectorAll('[data-isub]').forEach((b) => {
      b.addEventListener('click', () => {
        istate.subtab = b.dataset.isub;
        renderSubtabs();
        renderEditorBody();
      });
    });
  }

  function renderEditor() {
    const d = istate.detail;
    if (!d) return;
    $('it-title').textContent = istate.entry.name || d.entry.name;
    $('it-source-badge').textContent = d.source.toUpperCase();
    $('it-source-badge').className = 'badge ' + (d.editable ? 'badge-gold' : '');
    $('it-id-badge').textContent = `#${d.id}${d.client_id ? ' / c:' + d.client_id : ''}`;
    $('it-file').textContent = d.file;
    $('it-readonly-banner').classList.toggle('hidden', d.editable);
    $('btn-it-copy-attrs').classList.toggle('hidden', !d.editable);
    $('it-dirty-badge').classList.toggle('hidden', !istate.dirty);
    $('btn-it-revert').classList.toggle('hidden', !istate.dirty);
    renderSubtabs();
    renderEditorBody();
  }

  function renderEditorBody() {
    const body = $('item-editor-body');
    if (!istate.detail || !istate.entry) { body.innerHTML = ''; return; }
    const esc = B().esc;
    const ro = istate.detail.editable ? '' : 'disabled';
    const sub = istate.subtab;
    const meta = istate.meta || { attr_keys: [], weapon_types: [], slot_types: [], class_lines: {}, mod_keys: [] };
    const amap = attrsMap();

    if (sub === 'attrs') {
      const attrs = istate.entry.attributes || [];
      body.innerHTML = `
        <div class="section-box">
          <div class="section-head"><h3 class="section-title">Identidade</h3></div>
          <div class="field-row">
            <label class="field"><span>Artigo</span><input class="input" id="it-inp-article" value="${esc(istate.entry.article || '')}" placeholder="a / an" ${ro}></label>
            <label class="field"><span>Nome</span><input class="input" id="it-inp-name" value="${esc(istate.entry.name || '')}" ${ro}></label>
          </div>
          ${istate.detail.price ? `<div class="field-hint mono">Preço NPC base: ${B().fmtNum(istate.detail.price)} gp${istate.detail.price_rule ? ' · regra: ' + esc(istate.detail.price_rule.category || '') : ''}</div>` : ''}
        </div>
        <div class="section-box">
          <div class="section-head">
            <h3 class="section-title">Atributos (${attrs.length})</h3>
            <button type="button" class="btn btn-secondary btn-xs" id="btn-it-add-attr" ${ro}>+ Adicionar</button>
          </div>
          <table class="data-table">
            <thead><tr><th>Chave</th><th>Valor</th><th></th></tr></thead>
            <tbody>
              ${attrs.map((a, i) => `<tr>
                <td style="width:42%">
                  <select class="select mono" data-attr-i="${i}" data-attr-k="key" ${ro}>
                    ${!meta.attr_keys.includes(a.key) ? `<option value="${esc(a.key)}" selected>${esc(a.key)}</option>` : ''}
                    ${meta.attr_keys.map((k) => `<option value="${esc(k)}" ${a.key === k ? 'selected' : ''}>${esc(k)}</option>`).join('')}
                  </select>
                </td>
                <td><input class="input mono" data-attr-i="${i}" data-attr-k="value" value="${esc(a.value)}" ${ro}></td>
                <td style="width:36px"><button type="button" class="btn btn-danger btn-xs" data-del-attr="${i}" ${ro}>×</button></td>
              </tr>`).join('') || '<tr><td colspan="3" class="muted">Sem atributos.</td></tr>'}
            </tbody>
          </table>
        </div>
      `;
    } else if (sub === 'bonus') {
      const keys = meta.cinders_bonus_keys || [];
      const modLabels = {};
      (meta.mod_keys || []).forEach((m) => { modLabels[m.key] = m.label; });
      const activeConvs = (istate.entry.attributes || []).filter((a) => keys.includes(a.key));
      body.innerHTML = `
        <div class="section-box">
          <div class="section-head">
            <h3 class="section-title">Bônus do Cinders e conversão efetiva</h3>
            <button type="button" class="btn btn-secondary btn-xs" id="btn-it-add-bonus" ${ro}>+ Bônus</button>
          </div>
          <div class="form-grid">
            ${activeConvs.map((a) => {
              const txt = previewConversion(a.key, a.value, modLabels);
              return `<div class="field-row" style="align-items:center">
                <label class="field"><span>${esc(a.key)}</span><input class="input mono" data-bonus-k="${esc(a.key)}" value="${esc(a.value)}" ${ro}></label>
                <div style="padding-top:16px"><span class="conv-badge">${esc(txt || '—')}</span></div>
              </div>`;
            }).join('') || '<span class="muted">Nenhum bônus especial configurado neste item.</span>'}
          </div>
        </div>
        <div class="section-box">
          <div class="section-head"><h3 class="section-title">Modificadores (mods)</h3></div>
          <label class="field">
            <span>Formato <code>chave:valor,chave2:valor2</code></span>
            <input class="input mono" id="it-inp-mods" value="${esc(amap.mods || '')}" placeholder="bossdamage:10,attackspeed:6" ${ro}>
          </label>
          <div class="field-hint">Chaves conhecidas: ${(meta.mod_keys || []).slice(0, 18).map((m) => `<code>${esc(m.key)}</code>`).join(' ')}</div>
        </div>
      `;
    } else if (sub === 'equip') {
      const selLines = new Set((amap.equipLines || '').split(',').map((s) => s.trim()).filter(Boolean));
      const lineNames = Object.keys(meta.class_lines || {});
      const resultingClasses = [];
      lineNames.forEach((ln) => { if (selLines.has(ln)) resultingClasses.push(...meta.class_lines[ln]); });
      const na = istate.detail.not_asked;
      body.innerHTML = `
        <div class="section-box">
          <div class="section-head">
            <h3 class="section-title">Regras de equipar (chaos_unique_equip.lua / movements.xml)</h3>
            <button type="button" class="btn btn-danger btn-xs" id="btn-it-clear-equip" ${ro}>Remover regra</button>
          </div>
          ${na ? `<div class="val-row warn">⚠ <span>Este item está em <code>unique_level_not_asked.csv</code> (nível único ${na.unique_level}, base ${na.equip_entry_level}/${na.weapon_entry_level}). Não defina equipLevel/equipLines próprios.</span></div>` : ''}
          <div class="field-row">
            <label class="field"><span>slotType</span>
              <select class="select mono" id="it-eq-slot" ${ro}>
                <option value="">(nenhum)</option>
                ${(meta.slot_types || []).map((s) => `<option value="${esc(s)}" ${amap.slotType === s ? 'selected' : ''}>${esc(s)}</option>`).join('')}
              </select>
            </label>
            <label class="field"><span>equipLevel</span><input class="input mono" type="number" min="0" id="it-eq-level" value="${esc(amap.equipLevel || '')}" ${ro}></label>
          </div>
          <div>
            <div class="field-hint" style="margin-bottom:6px">Linhas de vocação (7 linhas → 21 classes):</div>
            <div class="flag-pills">
              ${lineNames.map((ln) => `<button type="button" class="flag-pill ${selLines.has(ln) ? 'on' : ''}" data-eq-line="${esc(ln)}" ${ro}>${esc(ln)}</button>`).join('')}
            </div>
            <div class="field-hint" style="margin-top:8px">Vocações efetivas: ${resultingClasses.length ? resultingClasses.map(esc).join(', ') : 'todas as classes'}</div>
          </div>
        </div>
      `;
    } else if (sub === 'xml') {
      const xmlText = istate.rawEdited ? istate.rawXml : (istate.detail.entry.raw_block || renderLocalXmlPreview());
      body.innerHTML = `
        <div class="section-box">
          <div class="section-head">
            <h3 class="section-title">XML isolado (gera .bak ao gravar)</h3>
            ${istate.detail.editable ? `<button type="button" class="btn btn-secondary btn-xs" id="btn-it-toggle-raw">${istate.rawEdited ? 'Voltar ao formulário' : 'Editar XML à mão'}</button>` : ''}
          </div>
          ${istate.rawEdited
            ? `<textarea id="it-raw-xml" class="textarea raw-xml-area">${esc(istate.rawXml)}</textarea>`
            : `<pre class="diff-view mono">${esc(xmlText || '(item de CSV/base: não há bloco XML em chaos_items.xml)')}</pre>`}
          <div class="field-hint">Apenas este bloco <code>&lt;item id="${istate.detail.id}"&gt;</code> é reescrito em <code>chaos_items.xml</code>.</div>
        </div>
      `;
    } else if (sub === 'used') {
      const u = istate.detail.used_in || { monsters: [], recipes: [], npcs: [], quests: [] };
      body.innerHTML = `
        <div class="section-box">
          <h3 class="section-title">Monstros (${u.monsters.length})</h3>
          <button type="button" class="btn-chip" data-links>Ver no mapa de ligações</button>
          <div class="used-list">
            ${u.monsters.map((m) => `<div class="used-row">
              ${m.id ? `<button type="button" class="used-link" data-jump-mon="${esc(m.id)}">${esc(m.name)}</button>` : `<span>${esc(m.name)}</span>`}
              <span class="muted mono">${esc(m.source)} · ${m.chance} (${(m.chance / 1000).toFixed(2)}%)</span>
            </div>`).join('') || '<span class="muted">Nenhum monstro dropa este item.</span>'}
          </div>
        </div>
        <div class="section-box">
          <h3 class="section-title">Receitas (${u.recipes.length})</h3>
          <div class="used-list">
            ${u.recipes.map((r) => `<div class="used-row"><span>${esc(r.role)} · ${esc(r.book)} (lv ${r.level})</span><span class="muted mono">${esc(r.detail)}</span></div>`).join('') || '<span class="muted">Não usado em receitas.</span>'}
          </div>
        </div>
        <div class="section-box">
          <h3 class="section-title">NPCs / Lojas (${u.npcs.length})</h3>
          <div class="used-list">
            ${u.npcs.map((n) => `<div class="used-row"><span>${esc(n.name)} (${esc(n.role)})</span><span class="muted mono">${n.price ? B().fmtNum(n.price) + ' gp' : ''}</span></div>`).join('') || '<span class="muted">Não listado em NPCs.</span>'}
          </div>
        </div>
        <div class="section-box">
          <h3 class="section-title">Missões (${u.quests.length})</h3>
          <div class="used-list">
            ${u.quests.map((q) => `<div class="used-row"><span>${esc(q.file)}</span><span class="muted mono">${esc(q.role)}</span></div>`).join('') || '<span class="muted">Não listado nas configs de missão.</span>'}
          </div>
        </div>
      `;
    }

    wireBodyEvents(body);
  }

  function renderLocalXmlPreview() {
    if (!istate.entry) return '';
    const esc = B().esc;
    const art = istate.entry.article ? ` article="${esc(istate.entry.article)}"` : '';
    const lines = [`\t<item id="${istate.entry.id}"${art} name="${esc(istate.entry.name)}">`];
    for (const a of istate.entry.attributes || []) {
      lines.push(`\t\t<attribute key="${esc(a.key)}" value="${esc(a.value)}" />`);
    }
    lines.push('\t</item>');
    return lines.join('\n');
  }

  function previewConversion(key, val, modLabels) {
    const v = String(val || '').trim();
    if (!v) return '';
    if (key === 'attackSpeed' || key === 'attackspeed') {
      const n = Number(v);
      return n >= 100 ? `${(1000 / n).toFixed(2)} atk/s` : `+${n}% vel. ataque`;
    }
    if (key === 'criticalHitChance') return `${v}% chance crítico`;
    if (key === 'criticalHitAmount') return `+${v}% dano crítico`;
    if (key === 'lifeLeechChance') return `${v}% chance leech HP`;
    if (key === 'lifeLeechAmount') return `${v}% dano → HP`;
    if (key === 'manaLeechChance') return `${v}% chance leech MP`;
    if (key === 'manaLeechAmount') return `${v}% dano → MP`;
    if (key.startsWith('absorbPercent')) return `${v}% resist ${key.slice(13).toLowerCase()}`;
    if (key.startsWith('element')) return `+${v} dano ${key.slice(7).toLowerCase()}`;
    if (key.startsWith('skill')) return `+${v} skill ${key.slice(5).toLowerCase()}`;
    if (key === 'magicPoints' || key === 'magiclevelpoints') return `+${v} magic level`;
    if (key === 'mods') return v.split(',').map((t) => {
      const [mk, mv] = t.trim().split(':');
      return `${modLabels[mk] || mk}: ${mv || ''}`;
    }).join(' · ');
    return `+${v}`;
  }

  function wireBodyEvents(body) {
    const na = $('it-inp-name');
    if (na) na.addEventListener('input', () => { istate.entry.name = na.value; $('it-title').textContent = na.value; markDirty(); });
    const ar = $('it-inp-article');
    if (ar) ar.addEventListener('input', () => { istate.entry.article = ar.value; markDirty(); });

    const addA = $('btn-it-add-attr');
    if (addA) addA.addEventListener('click', () => {
      istate.entry.attributes.push({ key: 'attack', value: '10' });
      markDirty();
      renderEditorBody();
    });
    body.querySelectorAll('[data-attr-i]').forEach((el) => {
      el.addEventListener('input', () => {
        istate.entry.attributes[Number(el.dataset.attrI)][el.dataset.attrK] = el.value;
        markDirty();
      });
    });
    body.querySelectorAll('[data-del-attr]').forEach((btn) => {
      btn.addEventListener('click', () => {
        istate.entry.attributes.splice(Number(btn.dataset.delAttr), 1);
        markDirty();
        renderEditorBody();
      });
    });

    const addB = $('btn-it-add-bonus');
    if (addB) addB.addEventListener('click', () => {
      istate.entry.attributes.push({ key: 'criticalHitChance', value: '5' });
      markDirty();
      renderEditorBody();
    });
    body.querySelectorAll('[data-bonus-k]').forEach((el) => {
      el.addEventListener('input', () => { setAttr(el.dataset.bonusK, el.value); });
    });
    const modsInp = $('it-inp-mods');
    if (modsInp) modsInp.addEventListener('input', () => setAttr('mods', modsInp.value.trim()));

    const eqSlot = $('it-eq-slot');
    if (eqSlot) eqSlot.addEventListener('change', () => setAttr('slotType', eqSlot.value));
    const eqLv = $('it-eq-level');
    if (eqLv) eqLv.addEventListener('input', () => setAttr('equipLevel', eqLv.value.trim()));
    body.querySelectorAll('[data-eq-line]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const ln = btn.dataset.eqLine;
        const cur = new Set((attrsMap().equipLines || '').split(',').map((x) => x.trim()).filter(Boolean));
        if (cur.has(ln)) cur.delete(ln); else cur.add(ln);
        setAttr('equipLines', Array.from(cur).join(','));
        renderEditorBody();
      });
    });
    const clrEq = $('btn-it-clear-equip');
    if (clrEq) clrEq.addEventListener('click', () => {
      setAttr('equipLevel', '');
      setAttr('equipLines', '');
      renderEditorBody();
    });

    const togRaw = $('btn-it-toggle-raw');
    if (togRaw) togRaw.addEventListener('click', () => {
      if (!istate.rawEdited) {
        istate.rawXml = renderLocalXmlPreview();
        istate.rawEdited = true;
      } else {
        istate.rawEdited = false;
      }
      markDirty();
      renderEditorBody();
    });
    const rawArea = $('it-raw-xml');
    if (rawArea) rawArea.addEventListener('input', () => {
      istate.rawXml = rawArea.value;
      markDirty();
    });

    const links = body.querySelector('[data-links]');
    if (links) links.addEventListener('click', () => window.ForgeLinks.open('item', istate.detail.id).catch((e) => B().toast(e.message, true)));
    body.querySelectorAll('[data-jump-mon]').forEach((btn) => {
      btn.addEventListener('click', () => {
        B().switchTab('monsters');
        B().selectMonster(btn.dataset.jumpMon);
      });
    });
  }

  function renderSpritePreview() {
    if (!istate.detail) return;
    const d = istate.detail;
    const pairOk = B().state.status && B().state.status.sprites && B().state.status.sprites.available;
    const amap = attrsMap();
    const cat = amap.weaponType ? 'weapons' : (amap.containerSize ? 'containers' : ((amap.armor || ['head', 'body', 'legs', 'feet', 'ring', 'necklace'].includes(amap.slotType)) ? 'armor' : 'other'));
    const stage = $('item-sprite-stage');
    stage.innerHTML = pairOk
      ? `<img src="/api/sprite/item?id=${d.id}" width="64" height="64" style="image-rendering:pixelated;object-fit:contain" alt="#${d.id}">`
      : itemIconSvg(cat, 64);
    const img = stage.querySelector('img');
    if (img) {
      img.addEventListener('error', () => { stage.innerHTML = itemIconSvg(cat, 64); }, { once: true });
    }
    $('item-sprite-meta').textContent = `serverId ${d.id}${d.client_id ? ' · clientId ' + d.client_id : ''}${pairOk ? '' : ' · sem par (ícone)'}`;
  }

  function renderLiveTooltip() {
    if (!istate.entry || !istate.detail) return;
    const esc = B().esc;
    const amap = attrsMap();
    const stats = [];
    if (amap.attack) stats.push(`Atk:${amap.attack}`);
    if (amap.defense) stats.push(`Def:${amap.defense}`);
    if (amap.armor) stats.push(`Arm:${amap.armor}`);
    if (amap.range) stats.push(`Range:${amap.range}`);
    if (amap.containerSize) stats.push(`Vol:${amap.containerSize}`);
    const title = `You see ${istate.entry.article ? istate.entry.article + ' ' : ''}${istate.entry.name}${stats.length ? ' (' + stats.join(', ') + ')' : ''}.`;
    const tt = istate.detail.tooltip || {};
    const weight = Number(amap.weight || 0) > 0 ? `It weighs ${(Number(amap.weight) / 100).toFixed(2)} oz.` : '';
    const req = [amap.equipLevel ? `level ${amap.equipLevel}` : '', amap.equipLines ? `lines: ${amap.equipLines}` : ''].filter(Boolean).join(' · ');
    $('item-tooltip-box').innerHTML = `
      <div class="tt-title">${esc(title)}</div>
      ${weight ? `<div class="muted mono">${esc(weight)}</div>` : ''}
      ${amap.description ? `<div>${esc(amap.description)}</div>` : ''}
      ${tt.passive_en ? `<div class="tt-passive">${esc(tt.passive_en)}</div>` : ''}
      ${req ? `<div class="tt-req">Requer: ${esc(req)}</div>` : ''}
      ${tt.description_pt || tt.passive_pt ? `<div class="tt-pt">${esc(tt.description_pt || '')}${tt.passive_pt ? ' ' + esc(tt.passive_pt) : ''}</div>` : ''}
    `;
  }

  function renderValidation() {
    const v = istate.validation || { ok: true, errors: [], warnings: [] };
    const esc = B().esc;
    const rows = [];
    if (v.ok && !v.warnings.length) rows.push('<div class="val-row ok">✓ Nenhum erro nas regras locais.</div>');
    for (const e of v.errors || []) rows.push(`<div class="val-row err">✗ <span>[${esc(e.code)}] ${esc(e.message)}</span></div>`);
    for (const w of v.warnings || []) rows.push(`<div class="val-row warn">⚠ <span>[${esc(w.code)}] ${esc(w.message)}</span></div>`);
    $('item-validation-list').innerHTML = rows.join('');
  }

  async function openDiffAndSave() {
    if (!istate.detail || !istate.detail.editable || !istate.dirty) return;
    const body = istate.rawEdited
      ? { id: istate.entry.id, raw_xml: istate.rawXml }
      : { id: istate.entry.id, entry: istate.entry };
    const { ok, data } = await B().api('/api/items/diff', { method: 'POST', body, allowError: true });
    if (!ok) { B().toast(data.error || 'Erro ao gerar diff', true); return; }
    B().openDiffModal(data, async () => {
      const saveRes = await B().api('/api/items/save', { method: 'POST', body, allowError: true });
      if (!saveRes.ok || !saveRes.data.ok) { B().toast(saveRes.data.error || 'Falha ao gravar', true); return; }
      B().closeModals();
      B().toast(`Item #${istate.entry.id} gravado com backup .bak.`);
      await B().refreshAll();
      await loadList();
      await selectItem(istate.entry.id, 'unique');
    });
  }

  async function openCreateModal() {
    const { data } = await B().api('/api/items/next-id');
    $('icr-id').value = data.next_server_id || 50000;
    $('icr-article').value = 'a';
    $('icr-name').value = '';
    $('icr-comment').value = '';
    $('icr-error').classList.add('hidden');
    $('icr-diff').classList.add('hidden');
    B().openModal('modal-item-create');
  }

  async function submitCreate(dryRun) {
    $('icr-error').classList.add('hidden');
    const body = {
      entry: {
        id: Number($('icr-id').value || 0),
        article: $('icr-article').value.trim(),
        name: $('icr-name').value.trim(),
        attributes: [{ key: 'weight', value: '1000' }, { key: 'showattributes', value: '1' }],
      },
      comment: $('icr-comment').value.trim(),
      dry_run: dryRun,
    };
    const { ok, data } = await B().api('/api/items/create', { method: 'POST', body, allowError: true });
    if (!ok || !data.ok) {
      $('icr-error').textContent = data.error || (data.validation && data.validation.errors.map((e) => e.message).join(' · ')) || 'Erro';
      $('icr-error').classList.remove('hidden');
      return;
    }
    if (dryRun) {
      $('icr-diff').innerHTML = B().renderDiffHtml(data.diff);
      $('icr-diff').classList.remove('hidden');
      return;
    }
    B().closeModals();
    B().toast(`Único #${data.id} criado em chaos_items.xml.`);
    await B().refreshAll();
    istate.filter = 'unique';
    await loadList();
    await selectItem(data.id, 'unique');
  }

  function openCopyAttrsModal() {
    $('icp-search').value = '';
    renderCopyResults('');
    B().openModal('modal-item-copy');
  }

  async function renderCopyResults(q) {
    const { data } = await B().api(`/api/items/list?filter=unique&q=${encodeURIComponent(q)}&page_size=24`);
    const el = $('icp-results');
    el.innerHTML = (data.items || []).map((it) =>
      `<button type="button" class="cmdk-row" data-cp-id="${it.id}"><span>${B().esc(it.name)}</span><span class="muted mono">#${it.id}</span></button>`
    ).join('') || '<div class="muted" style="padding:8px">Nenhum único encontrado.</div>';
    el.querySelectorAll('[data-cp-id]').forEach((btn) => {
      btn.addEventListener('click', async () => {
        const { data: src } = await B().api(`/api/items/detail?id=${btn.dataset.cpId}&source=unique`);
        istate.entry.attributes = (src.entry.attributes || []).map((a) => ({ key: a.key, value: a.value }));
        istate.rawEdited = false;
        B().closeModals();
        markDirty();
        renderEditorBody();
        B().toast(`Atributos copiados de #${src.id}.`);
      });
    });
  }

  async function runItemChecks() {
    const { data } = await B().api('/api/checks/run', { method: 'POST', body: { target: 'items' } });
    B().toast(`Checks de itens iniciados (${data.id})`);
    B().pollJobs();
  }

  function wireStatic() {
    let stimer = null;
    $('item-search').addEventListener('input', (e) => {
      clearTimeout(stimer);
      stimer = setTimeout(() => { istate.query = e.target.value; istate.page = 1; loadList(); }, 160);
    });
    $('item-sort').addEventListener('change', (e) => { istate.sort = e.target.value; istate.page = 1; loadList(); });
    $('btn-item-view-list').addEventListener('click', () => {
      istate.viewMode = 'list';
      $('btn-item-view-list').classList.add('active');
      $('btn-item-view-grid').classList.remove('active');
      renderList();
    });
    $('btn-item-view-grid').addEventListener('click', () => {
      istate.viewMode = 'grid';
      $('btn-item-view-grid').classList.add('active');
      $('btn-item-view-list').classList.remove('active');
      renderList();
    });
    $('btn-item-prev').addEventListener('click', () => { if (istate.page > 1) { istate.page--; loadList(); } });
    $('btn-item-next').addEventListener('click', () => { if (istate.listData && istate.page < istate.listData.total_pages) { istate.page++; loadList(); } });
    $('btn-item-new').addEventListener('click', openCreateModal);
    $('btn-item-next-id').addEventListener('click', async () => {
      const { data } = await B().api('/api/items/next-id');
      B().toast(`Próx. server_id: ${data.next_server_id} · client_id: ${data.next_client_id}`);
    });
    $('btn-it-copy-id').addEventListener('click', () => istate.detail && B().copyText(String(istate.detail.id)));
    $('btn-it-copy-attrs').addEventListener('click', openCopyAttrsModal);
    $('btn-it-revert').addEventListener('click', () => {
      istate.entry = JSON.parse(JSON.stringify(istate.origEntry));
      istate.rawXml = istate.detail.entry.raw_block || '';
      istate.rawEdited = false;
      istate.dirty = false;
      istate.validation = istate.detail.validation || { ok: true, errors: [], warnings: [] };
      renderEditor();
      renderLiveTooltip();
      renderValidation();
      syncSaveButton();
    });
    $('btn-icr-preview').addEventListener('click', () => submitCreate(true));
    $('btn-icr-confirm').addEventListener('click', () => submitCreate(false));
    $('icp-search').addEventListener('input', (e) => renderCopyResults(e.target.value));
    $('btn-run-item-ci').addEventListener('click', runItemChecks);
  }

  /** the first opening picks an item of its own: whoever asks for one waits for it */
  let first = null;
  async function reload() { if (istate.initialized) { await loadList(); if (istate.selected) await selectItem(istate.selected.id, istate.selected.source); } }
  window.ForgeBridge.page({ tab: 'items', dirty: () => istate.dirty, loaded: () => istate.initialized, now: true, reload });
  const activate = () => (istate.initialized ? Promise.resolve(first).then(syncSaveButton) : (first = opened()));
  async function opened() {
    if (!istate.initialized) {
      istate.initialized = true;
      wireStatic();
      await loadMeta();
      await loadList();
      if (istate.listData && istate.listData.items.length) {
        await selectItem(istate.listData.items[0].id, istate.listData.items[0].source);
      }
    }
    syncSaveButton();
  }

  /** opens an item by its id alone */
  async function openId(id) {
    for (const source of ['unique', 'csv', 'base']) {
      const { ok } = await B().api(`/api/items/detail?id=${id}&source=${source}`, { allowError: true });
      if (ok) { B().switchTab('items'); await activate(); await selectItem(id, source); return; }
    }
    B().toast(`O item ${id} não tem linha nos arquivos de itens.`, true);
  }
  window.ForgeItems = {
    current: () => istate.selected,
    openId,
    activate,
    syncSaveButton,
    openDiffAndSave,
    selectItem,
    reload,
  };
})();
