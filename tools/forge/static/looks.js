/* Cinders Forge — Phase 7: Looks browser, 4-color mask tinting, addons & reverse lookup. */
(() => {
  'use strict';

  const B = () => window.ForgeBridge;
  const $ = (id) => document.getElementById(id);

  const st = {
    booted: false,
    overview: null,
    kind: 'all',
    q: '',
    onlyUsed: false,
    onlyIdle: false,
    page: 1,
    totalPages: 1,
    selected: null,
    detail: null,
    mode: 'stand',
    phase: 0,
    zoom: 2,
    addons: 0,
    showMask: false,
    paletteTarget: 'head',
    colors: { head: 78, body: 69, legs: 58, feet: 76 },
    timer: null,
  };

  function stopTimer() {
    if (st.timer) { clearInterval(st.timer); st.timer = null; }
  }

  function startTimer() {
    stopTimer();
    if (st.mode !== 'walk') { st.phase = 0; renderStage(); return; }
    st.timer = setInterval(() => {
      const pm = st.detail && st.detail.pair_meta;
      const phases = Math.max(2, (pm && pm.phases) || 4);
      st.phase = (st.phase + 1) % phases;
      renderStage();
    }, 180);
  }

  async function activate() {
    if (!st.booted) { bind(); st.booted = true; }
    if (!st.overview) await loadOverview();
    await loadList(st.page);
    if (!st.selected) {
      await selectLook(128, 'outfit');
    } else {
      renderStage();
    }
  }

  async function loadOverview() {
    const { data } = await B().api('/api/looks/overview');
    st.overview = data;
    const c = data.counts || {};
    const chips = [
      ['all', `Todos ${c.all || 0}`],
      ['outfit', `Outfits ${c.outfit || 0}`],
      ['mount', `Mounts ${c.mount || 0}`],
      ['wings', `Asas ${c.wings || 0}`],
      ['shader', `Shaders ${c.shader || 0}`],
    ];
    const row = $('looks-kind-chips');
    if (row) {
      row.innerHTML = chips.map(([k, lbl]) =>
        `<button class="btn-chip ${st.kind === k ? 'active' : ''}" data-lkind="${k}" type="button">${B().esc(lbl)}</button>`
      ).join('');
      row.querySelectorAll('[data-lkind]').forEach((b) => {
        b.addEventListener('click', () => {
          st.kind = b.dataset.lkind;
          row.querySelectorAll('[data-lkind]').forEach((x) => x.classList.toggle('active', x === b));
          loadList(1);
        });
      });
    }
    renderPalette();
  }

  async function loadList(page = 1) {
    st.page = page;
    const qs = new URLSearchParams({
      kind: st.kind,
      q: st.q,
      only_used: st.onlyUsed ? '1' : '0',
      only_idle: st.onlyIdle ? '1' : '0',
      page: String(page),
      page_size: '48',
    });
    const { data } = await B().api(`/api/looks/list?${qs}`);
    st.totalPages = data.total_pages || 1;
    const avail = !!(data.pair_status && data.pair_status.available);
    const listEl = $('looks-list');
    if (listEl) {
      listEl.innerHTML = (data.items || []).map((it) => {
        const active = st.selected && st.selected.id === it.id && st.selected.kind === it.kind;
        const canImg = avail && (it.kind === 'outfit' || it.kind === 'mount' || it.kind === 'wings');
        const imgUrl = canImg ? `/api/sprite/outfit?look=${it.id}&dir=s&phase=0` : '';
        const badges = [];
        if (it.used_monsters > 0) badges.push(`${it.used_monsters}M`);
        if (it.used_npcs > 0) badges.push(`${it.used_npcs}N`);
        if (it.idle) badges.push('idle');
        return `<button class="monster-row ${active ? 'active' : ''}" data-lid="${it.id}" data-lkind="${it.kind}" type="button">
          <div class="look-row-wrap">
            ${imgUrl ? `<img class="look-mini" data-lpid="${it.id}" src="${imgUrl}" alt="#${it.id}" loading="lazy">` : `<span class="look-mini-ph mono">${it.kind === 'shader' ? 'SH' : '#' + it.id}</span>`}
            <div class="look-row-txt">
              <div class="mr-top"><span class="mr-name">${B().esc(it.name)}</span><span class="badge mono">#${it.id}</span></div>
              <div class="mr-sub muted">${B().esc(it.kind)}${badges.length ? ' · ' + B().esc(badges.join(' · ')) : ''}</div>
            </div>
          </div>
        </button>`;
      }).join('') || '<div class="empty-state">Nenhum look encontrado.</div>';
      listEl.querySelectorAll('img[data-lpid]').forEach((img) => {
        img.addEventListener('error', () => {
          const sp = document.createElement('span');
          sp.className = 'look-mini-ph mono';
          sp.textContent = `#${img.dataset.lpid || '?'}`;
          img.replaceWith(sp);
        }, { once: true });
      });
      listEl.querySelectorAll('[data-lid]').forEach((btn) => {
        btn.addEventListener('click', () => selectLook(Number(btn.dataset.lid), btn.dataset.lkind));
      });
    }
    const cnt = $('looks-count');
    if (cnt) cnt.textContent = `${data.total} looks · ${data.page}/${st.totalPages}`;
  }

  async function selectLook(lookId, kind = 'outfit') {
    st.selected = { id: Number(lookId), kind };
    const { data } = await B().api(`/api/looks/detail?id=${encodeURIComponent(lookId)}&kind=${encodeURIComponent(kind)}`);
    st.detail = data;
    if (kind === 'outfit' && (data.head || data.body || data.legs || data.feet)) {
      st.colors = {
        head: Number(data.head || 0),
        body: Number(data.body || 0),
        legs: Number(data.legs || 0),
        feet: Number(data.feet || 0),
      };
    }
    $('looks-list').querySelectorAll('[data-lid]').forEach((b) => {
      b.classList.toggle('active', Number(b.dataset.lid) === Number(lookId) && b.dataset.lkind === kind);
    });
    renderDetail();
    renderStage();
    renderPalette();
  }

  function renderDetail() {
    const d = st.detail;
    if (!d) return;
    $('looks-title').textContent = d.name;
    const badges = [`<span class="badge mono">${B().esc(d.kind)} #${d.id}</span>`];
    if (d.size) badges.push(`<span class="badge">${B().esc(d.size)}</span>`);
    const pm = d.pair_meta;
    if (pm) {
      badges.push(`<span class="badge">${pm.w}×${pm.h} (${pm.w * 32}px)</span>`);
      badges.push(`<span class="badge ${pm.has_mask ? 'badge-ok' : ''}">${pm.has_mask ? 'máscara 4 cores' : 'sem máscara'}</span>`);
      if (pm.has_addons) badges.push(`<span class="badge badge-ok">addons (py=${pm.py})</span>`);
      badges.push(`<span class="badge">${pm.phases}q</span>`);
    } else if (d.kind === 'shader') {
      badges.push(`<span class="badge mono">${B().esc((d.extra && d.extra.shader) || '')}</span>`);
    }
    if (d.idle_info && d.idle_info.idle) badges.push(`<span class="badge badge-ok">idle</span>`);
    $('looks-meta-badges').innerHTML = badges.join('');

    updateXmlSnippet();

    // Reverse lookup panel
    const ub = d.used_by || { monsters: [], npcs: [], scripts: [] };
    const mHtml = (ub.monsters || []).map((m) =>
      `<button class="btn-chip" data-jmp-mon="${B().esc(m.id)}" type="button">${B().esc(m.name)}${m.level ? ` (${m.level})` : ''}</button>`
    ).join('') || '<span class="muted">Nenhum monstro usa este look.</span>';
    const nHtml = (ub.npcs || []).map((n) =>
      `<button class="btn-chip" data-jmp-npc="${B().esc(n.id)}" type="button">${B().esc(n.name)}</button>`
    ).join('') || '<span class="muted">Nenhum NPC usa este look.</span>';
    const sHtml = (ub.scripts || []).map((s) =>
      `<div class="mono muted" style="font-size:11px;word-break:break-all">${B().esc(s)}</div>`
    ).join('') || '<span class="muted">Nenhuma referência em tabela/script.</span>';

    const revEl = $('looks-used-by');
    if (revEl) {
      revEl.innerHTML = `
        <div class="card"><div class="card-title">Monstros (${ub.monsters.length})</div><div class="chip-row">${mHtml}</div></div>
        <div class="card"><div class="card-title">NPCs (${ub.npcs.length})</div><div class="chip-row">${nHtml}</div></div>
        <div class="card"><div class="card-title">Scripts e tabelas (${ub.scripts.length})</div><div>${sHtml}</div></div>`;
      revEl.querySelectorAll('[data-jmp-mon]').forEach((b) => {
        b.addEventListener('click', () => B().jumpTo('monsters', b.dataset.jmpMon));
      });
      revEl.querySelectorAll('[data-jmp-npc]').forEach((b) => {
        b.addEventListener('click', () => B().jumpTo('npcs', b.dataset.jmpNpc));
      });
    }
  }

  function updateXmlSnippet() {
    const d = st.detail;
    if (!d) return;
    const sn = `<look type="${d.id}" head="${st.colors.head}" body="${st.colors.body}" legs="${st.colors.legs}" feet="${st.colors.feet}" addons="${st.addons}" />`;
    const el = $('looks-xml-snippet');
    if (el) el.value = sn;
  }

  function renderStage() {
    const stage = $('looks-stage');
    if (!stage || !st.detail) return;
    const d = st.detail;
    const avail = !!(st.overview && st.overview.pair_status && st.overview.pair_status.available);
    const sz = Math.max(48, Math.min(160, 48 * st.zoom));
    const dirs = [['n', 'N Costas'], ['e', 'L Direita'], ['s', 'S Frente'], ['w', 'O Esquerda']];
    if (d.kind === 'shader' || !avail) {
      stage.innerHTML = dirs.map(([_dc, lbl]) =>
        `<div class="look-stage-cell" style="min-height:${sz + 24}px"><div class="look-dir">${lbl}</div><div class="pair-ph mono">${d.kind === 'shader' ? 'SH #' + d.id : '#' + d.id}</div></div>`
      ).join('');
      return;
    }
    const qsBase = `look=${d.id}&phase=${st.phase}&head=${st.colors.head}&body=${st.colors.body}&legs=${st.colors.legs}&feet=${st.colors.feet}&addons=${st.addons}&mask=${st.showMask ? 1 : 0}`;
    stage.innerHTML = dirs.map(([dc, lbl]) =>
      `<div class="look-stage-cell" style="min-height:${sz + 24}px">
        <div class="look-dir">${lbl}</div>
        <img src="/api/sprite/outfit?${qsBase}&dir=${dc}" data-lsdir="${dc}" style="width:${sz}px;height:${sz}px;image-rendering:pixelated;object-fit:contain" alt="${lbl}">
      </div>`
    ).join('');
    stage.querySelectorAll('img[data-lsdir]').forEach((img) => {
      img.addEventListener('error', () => {
        const ph = document.createElement('div');
        ph.className = 'pair-ph mono';
        ph.textContent = `#${d.id}`;
        img.replaceWith(ph);
      }, { once: true });
    });
    const phEl = $('looks-phase-lbl');
    if (phEl) phEl.textContent = `q${st.phase + 1}`;
  }

  function renderPalette() {
    const pal = (st.overview && st.overview.outfit_palette) || [];
    const targetRow = $('looks-pal-targets');
    if (targetRow) {
      const labels = [['head', 'Cabeça (Y)'], ['body', 'Corpo (R)'], ['legs', 'Pernas (G)'], ['feet', 'Pés (B)']];
      targetRow.innerHTML = labels.map(([k, lbl]) => {
        const hex = pal[st.colors[k]] || '#888';
        return `<button class="btn-chip ${st.paletteTarget === k ? 'active' : ''}" data-lpt="${k}" type="button">
          <span class="swatch-dot" style="background:${hex}"></span>${lbl} <span class="mono">${st.colors[k]}</span>
        </button>`;
      }).join('');
      targetRow.querySelectorAll('[data-lpt]').forEach((b) => {
        b.addEventListener('click', () => { st.paletteTarget = b.dataset.lpt; renderPalette(); });
      });
    }
    const grid = $('looks-pal-grid');
    if (grid) {
      const curIdx = st.colors[st.paletteTarget];
      grid.innerHTML = pal.map((hex, i) =>
        `<button class="pal-cell ${i === curIdx ? 'active' : ''}" data-lpi="${i}" type="button" style="background:${hex}" title="${i}: ${hex}"></button>`
      ).join('');
      grid.querySelectorAll('[data-lpi]').forEach((b) => {
        b.addEventListener('click', () => {
          st.colors[st.paletteTarget] = Number(b.dataset.lpi);
          updateXmlSnippet();
          renderPalette();
          renderStage();
        });
      });
    }
  }

  function bind() {
    $('looks-search').addEventListener('input', (e) => { st.q = e.target.value; loadList(1); });
    $('btn-looks-used').addEventListener('click', (e) => {
      st.onlyUsed = !st.onlyUsed;
      e.currentTarget.classList.toggle('active', st.onlyUsed);
      loadList(1);
    });
    $('btn-looks-idle').addEventListener('click', (e) => {
      st.onlyIdle = !st.onlyIdle;
      e.currentTarget.classList.toggle('active', st.onlyIdle);
      loadList(1);
    });
    $('btn-looks-prev').addEventListener('click', () => { if (st.page > 1) loadList(st.page - 1); });
    $('btn-looks-next').addEventListener('click', () => { if (st.page < st.totalPages) loadList(st.page + 1); });
    document.querySelectorAll('[data-lkmode]').forEach((b) => {
      b.addEventListener('click', () => {
        st.mode = b.dataset.lkmode;
        document.querySelectorAll('[data-lkmode]').forEach((x) => x.classList.toggle('active', x === b));
        startTimer();
      });
    });
    document.querySelectorAll('[data-lkaddon]').forEach((b) => {
      b.addEventListener('click', () => {
        st.addons = Number(b.dataset.lkaddon);
        document.querySelectorAll('[data-lkaddon]').forEach((x) => x.classList.toggle('active', x === b));
        updateXmlSnippet();
        renderStage();
      });
    });
    $('btn-looks-mask').addEventListener('click', (e) => {
      st.showMask = !st.showMask;
      e.currentTarget.classList.toggle('active', st.showMask);
      renderStage();
    });
    $('btn-looks-zoom').addEventListener('click', () => {
      st.zoom = st.zoom === 1 ? 2 : (st.zoom === 2 ? 3 : 1);
      $('btn-looks-zoom').textContent = `${st.zoom}×`;
      renderStage();
    });
    $('btn-looks-copy-xml').addEventListener('click', () => {
      const txt = $('looks-xml-snippet').value;
      if (navigator.clipboard) navigator.clipboard.writeText(txt).catch(() => {});
      B().toast('Tag <look> copiada.');
    });
  }

  window.ForgeLooks = { activate, selectLook, stopTimer };
})();
