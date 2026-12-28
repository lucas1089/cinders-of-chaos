/* Cinders Forge: content health (O1081). Bars of hunts per level band and the lists of what is missing, unused or broken; a row opens
   the tool that fixes it. Marking a row as fine only hides it on this machine. */
(() => {
  'use strict';
  const B = () => window.ForgeBridge, $ = (id) => document.getElementById(id), esc = (s) => B().esc(String(s === undefined || s === null ? '' : s));
  const st = { data: null, open: new Set(['bands']), all: new Set(), fine: false, q: '', at: 0 }, SHOW = 40;
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));

  async function activate() { if (!st.data || Date.now() - st.at > 60000) await load(); else draw(); }
  async function load() {
    if (!st.data) $('health-body').innerHTML = '<p class="muted">Lendo o conteúdo do jogo.</p>';
    st.data = (await B().api('/api/health')).data; st.at = Date.now(); draw();
  }
  function bars() {
    const top = Math.max(...st.data.bands.map((b) => Math.max(b.today.length, b.campaign.length)));
    return `<figure class="hl-bars"><figcaption><span><i class="hl-a"></i>Mapa de hoje</span><span><i class="hl-b"></i>Mundo da campanha</span></figcaption>${st.data.bands.map((b) => `<div class="hl-band"><span>${b.from} a ${b.to}</span><div>${[['today', 'a'], ['campaign', 'b']].map(([k, c]) => `<div title="${esc(b[k].join(', ') || 'Nenhuma caçada')}"><b class="hl-${c}" style="width:${(b[k].length / top) * 100}%"></b><em class="${b[k].length < st.data.few ? 'lf-bad-t' : ''}">${b[k].length}</em></div>`).join('')}</div></div>`).join('')}</figure>`;
  }
  function draw() {
    const q = st.q.toLowerCase(), hit = (r) => (st.fine || !r.fine) && (!q || `${r.name} ${r.note}`.toLowerCase().includes(q)), secs = st.data.sections.map((s) => ({ ...s, list: s.rows.filter(hit) }));
    $('health-body').innerHTML = `<div class="hl-tiles">${secs.map((s) => `<button type="button" class="hl-tile${s.open ? '' : ' ok'}" data-go="${s.key}"><b>${s.why ? '?' : B().fmtNum(s.open)}</b><span>${esc(s.title)}</span></button>`).join('')}</div>
      ${secs.map((s) => (q && !s.list.length ? '' : `<section class="hl-sec" id="hl-${s.key}"><button type="button" class="hl-head" data-sec="${s.key}" aria-expanded="${st.open.has(s.key) || !!q}"><h2>${esc(s.title)}</h2><span class="muted">${esc(s.what)}</span><b>${s.why ? '?' : s.list.length}</b></button>${st.open.has(s.key) || q ? `<div>${s.key === 'bands' && !q ? bars() : ''}${s.why ? `<p class="lf-bad-t">${esc(s.why)}</p>` : s.list.length ? table(s) : '<p class="lf-ok-t">Nada a fazer aqui.</p>'}</div>` : ''}</section>`)).join('')}`;
    bind();
  }
  const table = (s) => { const n = st.all.has(s.key) ? s.list.length : SHOW; return `<ul class="hl-rows">${s.list.slice(0, n).map((r) => `<li class="${r.fine ? 'fine' : ''}">${r.look ? `<img alt="" loading="lazy" src="/api/sprite/monster?m=${encodeURIComponent(r.name)}&look=${r.look}">` : '<i></i>'}<div><b class="${r.bad ? 'lf-bad-t' : ''}">${esc(r.name)}</b>${r.kind ? ` <span class="badge">${esc(r.kind)}</span>` : ''}<span class="muted">${esc(r.note)}</span></div>${r.tab ? `<button type="button" class="btn btn-secondary btn-xs" data-open="${s.key}:${s.rows.indexOf(r)}">${OPEN[r.tab] || 'Abrir'}</button>` : ''}<button type="button" class="btn btn-ghost btn-xs" data-fine="${s.key}:${s.rows.indexOf(r)}">${r.fine ? 'Voltar a contar' : 'Está certo assim'}</button></li>`).join('')}</ul>${s.list.length > n ? `<button type="button" class="btn-chip" data-all="${s.key}">Mostrar os ${s.list.length}</button>` : ''}`; };
  const OPEN = { loot: 'Distribuir', boss: 'Montar a luta', map: 'Abrir o mapa', texts: 'Traduzir' };
  async function show(r) {
    if (r.tab === 'boss') { B().switchTab('monsters'); return window.ForgeBossFight.open(r.at); }
    if (r.tab === 'loot') { B().switchTab('items'); return window.ForgeLootPlan.open(r.at); }
    if (r.tab === 'items') { B().switchTab('items'); await window.ForgeItems.openId(Number(r.at)); return undefined; }
    if (r.tab === 'spells') { B().switchTab('spells'); return window.ForgeSpells.openId(Number(r.at)); }
    if (r.tab === 'texts') { B().switchTab('texts'); return window.ForgeTexts.find(r.source, r.at); }
    if (r.tab === 'npcs') { B().switchTab('npcs'); await wait(400); }
    return B().jumpTo(r.tab, r.at);
  }
  function bind() {
    const el = $('health-body'), each = (q, fn) => el.querySelectorAll(q).forEach(fn), rowOf = (v) => { const [k, i] = v.split(':'); return [k, st.data.sections.find((s) => s.key === k).rows[Number(i)]]; };
    each('[data-go]', (b) => { b.onclick = () => { st.open.add(b.dataset.go); draw(); $(`hl-${b.dataset.go}`).scrollIntoView({ block: 'start' }); }; });
    each('[data-sec]', (b) => { b.onclick = () => { const k = b.dataset.sec; if (st.open.has(k)) st.open.delete(k); else st.open.add(k); draw(); }; }); each('[data-all]', (b) => { b.onclick = () => { st.all.add(b.dataset.all); draw(); }; });
    each('[data-open]', (b) => { b.onclick = () => Promise.resolve(show(rowOf(b.dataset.open)[1])).catch((e) => B().toast(e.message, true)); });
    each('[data-fine]', (b) => { b.onclick = async () => { const [k, r] = rowOf(b.dataset.fine), { ok, data } = await B().api('/api/health/mark', { method: 'POST', body: { section: k, key: r.key, fine: !r.fine }, allowError: true }); if (!ok) { B().toast(data.error, true); return; } r.fine = data.fine; const s = st.data.sections.find((q) => q.key === k); s.open = s.rows.filter((q) => !q.fine).length; draw(); }; });
    const s = $('health-search'); s.oninput = () => { st.q = s.value.trim(); draw(); }; $('health-fine').onchange = (e) => { st.fine = e.target.checked; draw(); }; $('btn-health').onclick = () => load().catch((e) => B().toast(e.message, true));
  }
  window.ForgeHealth = { activate, load };
})();
