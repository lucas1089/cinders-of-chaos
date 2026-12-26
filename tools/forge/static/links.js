/* Cinders Forge: the map of links (O1157). One item, monster or NPC in the middle, every place of the game that names it, and what stands beside
   it there; a neighbour becomes the middle with a click. Reads only. */
(() => {
  'use strict';
  const B = () => window.ForgeBridge, $ = (id) => document.getElementById(id), esc = (s) => B().esc(String(s === undefined || s === null ? '' : s)), wait = (ms) => new Promise((r) => setTimeout(r, ms));
  const KIND = { item: 'Item', monster: 'Monstro', npc: 'NPC' }, SHOW = 14;
  const st = { d: null, way: [], q: '', hits: [], turn: 0, all: new Set(), busy: false };
  const plural = (n, one, many) => `${B().fmtNum(n)} ${n === 1 ? one : many}`;

  async function activate() { if (!$('ln-q')) draw(); }
  async function open(kind, key, back) {
    const mine = ++st.turn; st.busy = true; const { ok, data } = await B().api('/api/links', { method: 'POST', body: { kind, key }, allowError: true });
    if (mine !== st.turn) return; st.busy = false; if (!ok) throw new Error(data.error);
    st.d = data; st.all = new Set(); st.hits = []; st.q = ''; const t = data.thing;
    if (back === undefined) { st.way = st.way.filter((q) => q.kind !== t.kind || q.name !== t.name).slice(-7); st.way.push(t); }
    draw();
  }
  function draw() {
    const d = st.d;
    $('links-body').innerHTML = `<p class="muted">Procure um item, um monstro ou um NPC. A lista mostra tudo que depende dele nos arquivos do jogo. Nada aqui muda o jogo.</p>
      <div class="ln-find"><input class="input" id="ln-q" type="search" autocomplete="off" placeholder="Nome ou número" aria-label="Procurar um item, monstro ou NPC" value="${esc(st.q)}"><div id="ln-hits"></div></div>
      ${st.way.length > 1 ? `<nav class="ln-way" aria-label="Por onde passei">${st.way.map((t, i) => `<button type="button" class="btn-chip${d && t.kind === d.thing.kind && t.name === d.thing.name ? ' active' : ''}" data-way="${i}">${esc(t.name)}</button>`).join('')}</nav>` : ''}${d ? thing(d) : ''}`;
    wire();
  }
  function thing(d) {
    const t = d.thing, need = d.places.filter((p) => p.need && p.sure), files = new Set(need.map((p) => p.file)).size, maybe = d.places.filter((p) => !p.sure), sure = d.places.filter((p) => p.sure);
    const pic = t.kind === 'item' ? `<img class="ln-pic" src="/api/sprite/item?id=${Number(t.id)}" alt="">` : '';
    return `<div class="ln-top"><div>${pic}<h2>${esc(t.name)}</h2><p class="muted">${KIND[t.kind]}${t.kind === 'item' ? ` ${esc(t.id)}` : ''}${t.stock ? `, feito sobre ${esc(t.stock)}` : ''}</p>
      <p>${need.length ? `<b>Se ele sair do jogo</b>, ${plural(need.length, 'lugar precisa', 'lugares precisam')} de ajuste, em ${plural(files, 'arquivo', 'arquivos')}.` : 'Nenhuma regra do jogo depende dele.'}${d.texts ? ` ${plural(d.texts, 'texto cita', 'textos citam')} o nome.` : ''}${d.more ? ' A lista parou nos primeiros 400 lugares.' : ''}</p>
      ${t.kind !== 'npc' || t.id ? '<button type="button" class="btn btn-secondary" data-self>Abrir no editor</button>' : ''}</div>${web(d)}</div>
      ${Object.entries(d.groups).map(([k, title]) => rows(k, title, sure.filter((p) => p.group === k))).join('')}${maybe.length ? rows('maybe', 'Talvez: o mesmo número, sem certeza de que é este item', maybe) : ''}`;
  }
  /** the middle and up to twenty neighbours round it */
  function web(d) {
    const list = d.near.slice(0, 20); if (!list.length) return '<p class="muted">Ninguém aparece junto dele.</p>';
    const W = 760, H = 330, cx = W / 2, cy = H / 2, spot = list.map((_, i) => { const a = (2 * Math.PI * (i + 0.5)) / list.length - Math.PI / 2, r = i % 2 && list.length > 10 ? 0.66 : 1; return [cx + Math.cos(a) * 205 * r, cy + Math.sin(a) * 138 * r]; });
    const short = (s) => (s.length > 20 ? `${s.slice(0, 19)}…` : s);
    return `<svg class="ln-web" viewBox="0 0 ${W} ${H}" role="group" aria-label="Quem aparece junto dele">${spot.map(([x, y]) => `<line x1="${cx}" y1="${cy}" x2="${x.toFixed(1)}" y2="${y.toFixed(1)}"/>`).join('')}
      ${list.map((n, i) => { const [x, y] = spot[i], left = x < cx - 20, mid = Math.abs(x - cx) <= 20; return `<g data-to="${i}" tabindex="0" role="button" aria-label="${esc(n.name)}"><title>${KIND[n.kind]}: ${esc(n.name)}</title><circle class="k-${n.kind}" cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="${7 + Math.min(5, n.count)}"/><text x="${(mid ? x : x + (left ? -15 : 15)).toFixed(1)}" y="${(mid ? y + (y < cy ? -15 : 22) : y + 4).toFixed(1)}" text-anchor="${mid ? 'middle' : left ? 'end' : 'start'}">${esc(short(n.name))}</text></g>`; }).join('')}
      <circle class="me k-${d.thing.kind}" cx="${cx}" cy="${cy}" r="16"/></svg>`;
  }
  function rows(key, title, list) {
    if (!list.length) return ''; const n = st.all.has(key) ? list.length : SHOW, index = (p) => st.d.places.indexOf(p);
    return `<section class="ln-sec"><h3>${esc(title)} <span class="muted">${list.length}</span></h3><table class="ln-rows"><tbody>${list.slice(0, n).map((p) => `<tr><td>${esc(p.record || p.what)}<small>${esc([p.what, p.field].filter(Boolean).join(', '))}</small></td><td>${p.beside.slice(0, 6).map((b) => `<button type="button" class="btn-chip" data-kind="${b.kind}" data-key="${esc(b.id || b.name)}">${esc(b.name)}</button>`).join('')}${p.beside.length > 6 ? `<span class="muted">e mais ${p.beside.length - 6}</span>` : ''}<small>${esc(p.file.replace(/^server\//, ''))}${p.line ? `:${p.line}` : ''}</small></td><td>${tool(p) ? `<button type="button" class="btn-chip" data-open="${index(p)}">Abrir</button>` : ''}</td></tr>`).join('')}</tbody></table>${list.length > n ? `<button type="button" class="btn btn-ghost btn-xs" data-all="${key}">Ver os ${list.length}</button>` : ''}</section>`;
  }
  // which tool of the Forge edits a file
  const base = (f) => f.split('/').pop();
  function tool(p) {
    const f = base(p.file), of = (s) => () => B().switchTab(s);
    if (/data\/npc\/[^/]+\.xml$/.test(p.file)) return () => npc(f);
    if (/data\/monster\/monsters\/chaos\//.test(p.file)) return () => B().jumpTo('monsters', `xml:${p.file.split('/monsters/chaos/')[1]}`);
    if (f === 'chaos_items.xml' || f === 'chaos_unique_items.lua' || f === 'unique_passives_config.lua') return st.d.thing.kind === 'item' ? () => item(st.d.thing.id) : of('items');
    if (f === 'campaign_world.json') return of('campaign'); if (f === 'forge_loot_config.lua') return () => { B().switchTab('items'); return window.ForgeLootPlan.open(''); };
    if (/^(tales|tales_campaign|mainquest)_config\.lua$/.test(f)) return of('quests'); if (f === 'boss_mechanics_config.lua') return of('monsters'); if (/^(raid|invasion|minievents)_config\.lua$/.test(f)) return of('groups');
    if (/areaplan\/plans\//.test(p.file)) return () => B().jumpTo('map', f.replace(/\.json$/, ''));
    return /^server\/data\/(scripts\/chaos|lib)\/[^/]+\.lua$/.test(p.file) && /_config\.lua$/.test(f) ? async () => { B().switchTab('credits'); await window.ForgeOps.openConfig(f); } : null;
  }
  const npc = async (id) => { B().switchTab('npcs'); await wait(400); return B().jumpTo('npcs', id); }, item = async (id) => { B().switchTab('items'); return window.ForgeItems.openId(Number(id)); };
  const go = (fn) => Promise.resolve().then(fn).catch((e) => B().toast(e.message, true));

  let timer = 0;
  function wire() {
    const el = $('links-body'), each = (q, fn) => el.querySelectorAll(q).forEach(fn), q = $('ln-q');
    q.oninput = () => { st.q = q.value; clearTimeout(timer); timer = setTimeout(() => go(look), 200); };
    q.onkeydown = (e) => { if (e.key === 'Enter' && st.hits[0]) go(() => open(st.hits[0].kind, st.hits[0].id || st.hits[0].name)); if (e.key === 'Escape') { st.hits = []; hits(); } };
    each('[data-way]', (b) => { b.onclick = () => go(() => { const t = st.way[Number(b.dataset.way)]; return open(t.kind, t.id || t.name, true); }); });
    each('[data-kind]', (b) => { b.onclick = () => go(() => open(b.dataset.kind, b.dataset.key)); }); each('[data-all]', (b) => { b.onclick = () => { st.all.add(b.dataset.all); draw(); }; });
    each('[data-to]', (g) => { const n = st.d.near[Number(g.dataset.to)], act = () => go(() => open(n.kind, n.id || n.name)); g.onclick = act; g.onkeydown = (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); act(); } }; });
    each('[data-open]', (b) => { b.onclick = () => go(tool(st.d.places[Number(b.dataset.open)])); }); each('.ln-pic', (i) => { i.onerror = () => i.remove(); });
    each('[data-self]', (b) => { b.onclick = () => go(() => { const t = st.d.thing; if (t.kind === 'item') return item(t.id); if (t.kind === 'npc') return npc(t.id); if (!t.id) throw new Error('Este monstro é do jogo base. Ele não tem ficha na Forge.'); return B().jumpTo('monsters', t.id); }); });
  }
  async function look() { const asked = st.q.trim(); const { data } = asked.length > 1 ? await B().api(`/api/links/search?q=${encodeURIComponent(asked)}`) : { data: { items: [] } }; if (asked !== st.q.trim()) return; st.hits = data.items; hits(); }
  function hits() {
    $('ln-hits').innerHTML = st.hits.length ? `<div class="ln-hits">${st.hits.map((h, i) => `<button type="button" data-hit="${i}"><span>${esc(h.name)}</span><span class="muted">${KIND[h.kind]}${h.kind === 'item' ? ` ${esc(h.id)}` : ''}</span></button>`).join('')}</div>` : st.q.trim().length > 1 ? '<div class="ln-hits"><p class="muted">Ninguém com esse nome.</p></div>' : '';
    $('ln-hits').querySelectorAll('[data-hit]').forEach((b) => { b.onclick = () => { const h = st.hits[Number(b.dataset.hit)]; go(() => open(h.kind, h.id || h.name)); }; });
  }
  window.ForgeLinks = { activate, open: async (kind, key) => { B().switchTab('links'); await open(kind, key); } };
})();
