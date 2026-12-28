/* Cinders Forge: loot in bulk (O1084). Choose idle items, hand them out over the monsters of a level range, see what each hour of hunting gains.
   The gold comes from the server's own rules (lootplan.lua); this page only shows it. */
(() => {
  'use strict';
  const B = () => window.ForgeBridge, M = () => window.ForgeMaker, $ = (id) => document.getElementById(id), esc = (s) => B().esc(String(s === undefined || s === null ? '' : s)), go = (fn) => M().go(fn);
  const st = { d: null, cat: '', pick: new Set(), rows: [], prices: {}, out: null, q: '', idle: true, many: 60, asked: 0, wait: 0, stale: false, busy: false, opt: { from: 1, to: 2500, each: 3, chance: 1, share: 1, families: [], bosses: false, world: false } };
  const SHOW = 120, box = () => $('lp-body'), name = (i) => { const c = st.items[i]; return c ? c.pt || c.name : `item ${i}`; }, pc = (v) => String(Math.round(v * 100) / 100).replace('.', ',');

  const me = window.ForgeBridge.page({ tab: 'items', name: 'Saque em massa', modal: 'modal-lootplan', draft: () => [st.rows, st.prices], loaded: () => st.d, reload: () => open(st.cat) });
  async function open(cat) {
    me.base(); clearTimeout(st.wait); st.asked += 1; B().openModal('modal-lootplan'); box().innerHTML = '<p class="muted">Lendo os itens e os monstros.</p>';
    st.d = await M().load('lootplan'); st.items = Object.fromEntries(st.d.items.map((c) => [c.id, c])); st.who = Object.fromEntries(st.d.monsters.map((m) => [m.name, m]));
    Object.assign(st, { rows: JSON.parse(JSON.stringify(st.d.rows)), prices: {}, out: null, pick: new Set(), q: '', many: 60, cat: cat && st.d.categories.some((c) => c.key === cat) ? cat : st.d.categories[0].key });
    me.base(); draw(); await ask();
  }
  const shown = () => st.d.items.filter((c) => c.category === st.cat && (!st.idle || !(count(c.id) || c.elsewhere)));
  const count = (i) => st.rows.reduce((n, r) => n + r.items.filter((it) => it[0] === i).length, 0);

  function draw() {
    const o = st.opt, c = st.d.categories.find((q) => q.key === st.cat);
    const num = (k, label, lo, hi, step = 1) => `<label class="obj-f"><span>${label}</span><input class="input" type="number" data-o="${k}" min="${lo}" max="${hi}" step="${step}" value="${o[k]}"></label>`;
    box().innerHTML = `<div class="lp-grid"><section><h4>1. Itens</h4><div class="chip-row">${st.d.categories.map((q) => `<button type="button" class="btn-chip${q.key === st.cat ? ' active' : ''}" data-cat="${q.key}">${esc(q.title)} <em>${q.count}</em></button>`).join('')}</div>
        <div class="lp-tools"><label class="lf-bool"><input type="checkbox" data-idle${st.idle ? ' checked' : ''}> Só os parados</label><button type="button" class="btn-chip" data-do="all">Marcar todos</button><button type="button" class="btn-chip" data-do="none">Desmarcar</button></div><div id="lp-items" class="lp-items"></div></section>
      <section><h4>2. Quem recebe</h4><div class="obj-nums lp-opts">${num('from', 'Do nível', 1, 2500)}${num('to', 'Até o nível', 1, 2500)}${num('each', 'Monstros por item', 1, 20)}${num('chance', 'Chance (%)', 0.02, 100, 0.1)}${num('share', 'Ouro por item (% da hora)', 0.05, 5, 0.05)}</div>
        <div class="chip-row"><button type="button" class="btn-chip${o.families.length ? '' : ' active'}" data-fam="">Pelo tema do item</button>${st.d.families.map((f) => `<button type="button" class="btn-chip${o.families.includes(f) ? ' active' : ''}" data-fam="${esc(f)}">${esc(FAMILY[f] || f)}</button>`).join('')}</div>
        <div class="lp-tools"><label class="lf-bool"><input type="checkbox" data-flag="world"${o.world ? ' checked' : ''}> Só monstros do mundo da campanha</label><label class="lf-bool"><input type="checkbox" data-flag="bosses"${o.bosses ? ' checked' : ''}> Chefes também</label></div>
        <p class="muted">O preço de um item novo sai do ouro por item. Um item que já tem preço cai com menos chance. Nenhum monstro passa de ${pc(st.d.maxShare)}% do ouro da hora.</p>
        <button type="button" class="btn btn-primary" data-do="deal" id="lp-deal">Distribuir</button></section></div>
      <section><div class="lp-tools"><h4>3. Conferir</h4><input class="input" id="lp-q" type="search" placeholder="Filtrar por monstro ou item" value="${esc(st.q)}"><button type="button" class="btn-chip" data-do="wipe">Tirar todos</button></div><div id="lp-sum"></div><div id="lp-rows"></div></section><div id="lp-notes"></div><div id="lp-job" aria-live="polite"></div>
      <div class="lf-bar"><span class="lf-count" id="lp-count"></span><button type="button" class="btn btn-secondary" data-do="try">Testar numa cópia</button><button type="button" class="btn btn-primary" data-do="save">Gravar saque</button></div>`;
    items(); table(); wire(box()); show();
  }
  const FAMILY = { beast: 'Feras', demon: 'Demônios', dragon: 'Dragões', earth: 'Terra', energy: 'Energia', fire: 'Fogo', ghost: 'Fantasmas', golem: 'Golems', humanoid: 'Humanoides', ice: 'Gelo', insect: 'Insetos', slime: 'Gosmas', undead: 'Mortos-vivos' };
  function items() {
    const list = shown();
    $('lp-items').innerHTML = list.map((c) => { const n = count(c.id); return `<button type="button" class="lp-item${st.pick.has(c.id) ? ' active' : ''}" data-item="${c.id}" aria-pressed="${st.pick.has(c.id)}" title="${esc(`${name(c.id)}. ${n ? `${n} monstros` : 'Parado'}${c.level ? `. Nível ${c.level}` : ''}`)}"><img alt="" loading="lazy" src="/api/sprite/item?id=${c.id}"><span>${esc(name(c.id))}</span>${n ? `<em>${n}</em>` : ''}</button>`; }).join('') || '<p class="muted">Nenhum item parado aqui.</p>';
    $('lp-items').querySelectorAll('[data-item]').forEach((b) => { b.onclick = () => { const i = Number(b.dataset.item); if (st.pick.has(i)) st.pick.delete(i); else st.pick.add(i); b.classList.toggle('active', st.pick.has(i)); b.setAttribute('aria-pressed', st.pick.has(i)); deal(); }; });
    deal();
  }
  const deal = () => { const b = $('lp-deal'); b.disabled = !st.pick.size || st.busy; b.textContent = st.pick.size ? `Distribuir ${st.pick.size} ${st.pick.size === 1 ? 'item' : 'itens'}` : 'Escolha os itens primeiro'; };
  const gain = (s) => (s ? `<span class="${s.share > st.d.maxShare ? 'lf-bad-t' : ''}">${pc(s.share)}%</span><small>${B().fmtNum(s.gold)} ${s.boss ? 'por morte' : 'por hora'}</small>` : '');
  /** while a field is being typed in only the numbers beside it move */
  const beside = () => { box().querySelectorAll('[data-gain]').forEach((c) => { c.innerHTML = gain((st.out.sums || {})[c.dataset.gain]); }); box().querySelectorAll('[data-price]').forEach((i) => { if (i !== document.activeElement) i.value = st.prices[i.dataset.price] || st.out.prices[i.dataset.price] || i.value; }); };
  const hits = () => { const q = st.q.toLowerCase(); return st.rows.filter((r) => !q || r.monster.toLowerCase().includes(q) || r.items.some((it) => name(it[0]).toLowerCase().includes(q))); };
  function table() {
    const list = hits(), sums = (st.out && st.out.sums) || {}, price = (i) => st.prices[i] || (st.out && st.out.prices[i]) || st.items[i].price || '';
    const all = Object.values(sums), top = all.length ? Math.max(...all.map((s) => s.share)) : 0, mid = all.length ? all.map((s) => s.share).sort((a, b) => a - b)[Math.floor(all.length / 2)] : 0;
    $('lp-sum').innerHTML = st.rows.length ? `<p class="lp-facts"><b>${st.rows.length}</b> monstros, <b>${new Set(st.rows.flatMap((r) => r.items.map((it) => it[0]))).size}</b> itens. Ouro a mais por hora: <b>${pc(mid)}%</b> no monstro do meio, <b>${pc(top)}%</b> no maior.</p>` : '<p class="muted">Nada distribuído ainda.</p>';
    $('lp-rows').innerHTML = list.length ? `<table class="lp-table"><thead><tr><th>Monstro</th><th>Itens: chance em % e preço</th><th>Ouro a mais</th></tr></thead><tbody>${list.slice(0, st.many).map((r) => { const s = sums[r.monster], w = st.who[r.monster] || {}; return `<tr><td><img alt="" loading="lazy" src="/api/sprite/monster?m=${encodeURIComponent(r.monster)}&look=${w.look || 0}"><b>${esc(r.monster)}</b><small>${w.boss ? 'Chefe, nível' : 'Nível'} ${w.level || '?'}</small></td><td>${r.items.map((it, k) => `<span class="lp-drop"><img alt="" loading="lazy" src="/api/sprite/item?id=${it[0]}"><i>${esc(name(it[0]))}</i><input class="input" type="number" min="0.02" max="100" step="0.01" aria-label="Chance de ${esc(name(it[0]))} em %" data-chance="${esc(r.monster)}:${k}" value="${it[1] / 1000}"><input class="input" type="number" min="1" max="1000000" aria-label="Preço de ${esc(name(it[0]))}" data-price="${it[0]}" value="${price(it[0])}"><button type="button" class="btn-chip" data-less="${esc(r.monster)}:${k}" aria-label="Tirar ${esc(name(it[0]))}">×</button></span>`).join('')}</td><td data-gain="${esc(r.monster)}">${gain(s)}</td></tr>`; }).join('')}</tbody></table>${list.length > st.many ? `<button type="button" class="btn-chip" data-do="more">Mostrar mais ${Math.min(SHOW, list.length - st.many)} de ${list.length - st.many}</button>` : ''}` : '';
    wire($('lp-rows'));
  }
  const body = () => ({ rows: st.rows, prices: st.prices, share: st.opt.share });
  const soon = () => { st.stale = true; show(); clearTimeout(st.wait); st.wait = setTimeout(() => go(ask), 400); };
  async function ask() {
    st.stale = true; const mine = ++st.asked, { ok, data } = await M().post('lootplan', 'play', body()); if (mine !== st.asked || !$('lp-count')) return;
    st.stale = false; st.out = ok ? data : { ...(st.out || { sums: {}, prices: {} }), problems: [data.error], changed: [] }; if (document.activeElement.matches('.lp-drop input')) beside(); else table(); show();
  }
  function show() {
    const o = st.out, wait = !o || st.stale; if (!$('lp-count')) return;
    for (const k of ['save', 'try']) box().querySelector(`[data-do=${k}]`).disabled = wait || st.busy || o.problems.length > 0 || !o.changed.length;
    $('lp-count').textContent = wait ? 'Conferindo.' : o.problems.length ? `${o.problems.length} para resolver` : o.changed.length ? 'Pronto para gravar' : 'Nada mudou';
    $('lp-notes').innerHTML = !wait && o.problems.length ? `<div class="val-list">${o.problems.slice(0, 12).map((t) => `<div class="val-row err">✗ ${esc(t)}</div>`).join('')}</div>` : ''; deal();
  }
  async function work(fn) { st.busy = true; show(); try { await fn(); } finally { st.busy = false; show(); } }
  const rowOf = (v) => { const at = v.lastIndexOf(':'); return [st.rows.find((r) => r.monster === v.slice(0, at)), Number(v.slice(at + 1))]; };
  const doing = {
    all: () => { shown().forEach((c) => st.pick.add(c.id)); items(); }, none: () => { st.pick.clear(); items(); }, more: () => { st.many += SHOW; table(); }, wipe: () => { st.rows = []; st.prices = {}; items(); table(); soon(); },
    deal: () => work(async () => { const o = st.opt, sent = JSON.stringify(body()), r = await M().must('lootplan', 'suggest', { ...body(), ids: [...st.pick], from: o.from, to: o.to, each: o.each, chance: Math.round(o.chance * 1000), families: o.families, bosses: o.bosses, world: o.world });
      if (JSON.stringify(body()) !== sent) { B().toast('Você mudou o plano durante a conta. Nada foi distribuído, peça de novo.', true); return; }
      st.asked += 1; st.rows = r.rows.map((q) => ({ monster: q.monster, items: q.items })); st.out = r; st.stale = false; st.pick = new Set(r.left); items(); table(); B().toast(r.left.length ? `${r.left.length} itens ficaram de fora: falta monstro nesse nível e tema.` : 'Itens distribuídos. Confira e grave.'); }),
    try: () => work(async () => { await M().follow(await M().must('lootplan', 'try', { ...body(), prices: st.out.prices }), $('lp-job'), 'Testando numa cópia'); }),
    save: () => M().save('lootplan', { ...body(), prices: st.out.prices }, async () => { await open(st.cat); await work(async () => { await M().follow(await M().must('lootplan', 'remake', {}), $('lp-job'), 'Refazendo a tabela de preços'); }); }),
  };
  function wire(el) {
    const every = (q, fn) => el.querySelectorAll(q).forEach(fn);
    every('[data-do]', (b) => { b.onclick = () => go(doing[b.dataset.do]); }); every('[data-cat]', (b) => { b.onclick = () => { st.cat = b.dataset.cat; draw(); }; });
    every('[data-idle]', (c) => { c.onchange = () => { st.idle = c.checked; items(); }; }); every('[data-flag]', (c) => { c.onchange = () => { st.opt[c.dataset.flag] = c.checked; }; });
    every('[data-o]', (i) => { i.oninput = () => { st.opt[i.dataset.o] = Number(i.value) || 0; }; });
    every('[data-fam]', (b) => { b.onclick = () => { const f = b.dataset.fam, l = st.opt.families; st.opt.families = !f ? [] : l.includes(f) ? l.filter((q) => q !== f) : [...l, f]; draw(); }; });
    every('[data-chance]', (i) => { i.oninput = () => { const [r, k] = rowOf(i.dataset.chance); r.items[k][1] = Math.round((Number(i.value) || 0) * 1000); soon(); }; });
    every('[data-price]', (i) => { i.oninput = () => { st.prices[i.dataset.price] = Math.round(Number(i.value) || 0); soon(); }; });
    every('[data-less]', (b) => { b.onclick = () => { const [r, k] = rowOf(b.dataset.less); r.items.splice(k, 1); st.rows = st.rows.filter((q) => q.items.length); items(); table(); soon(); }; });
    every('#lp-q', (i) => { i.oninput = () => { st.q = i.value.trim(); st.many = 60; table(); }; });
  }
  window.ForgeLootPlan = { open, state: st };
  document.addEventListener('DOMContentLoaded', () => { $('btn-loot-bulk').addEventListener('click', () => go(() => open(''))); });
})();
