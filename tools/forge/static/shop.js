/* Cinders Forge: the store and the pass (O1160): every offer with its price and its look on a character, the weekly rotation, the sales, what
   is off the shelf. The server's own store rules answer every change (core/shop_store.py). */
(() => {
  'use strict';
  const B = () => window.ForgeBridge, M = () => window.ForgeMaker, $ = (id) => document.getElementById(id), esc = (s) => B().esc(String(s === undefined || s === null ? '' : s)), nf = (n) => Number(n).toLocaleString('pt-BR'), copy = (v) => JSON.parse(JSON.stringify(v));
  const st = { d: null, tab: 'front', cat: 'Outfits', find: '', prices: {}, front: null, r: null, error: '', turn: 0, wait: 0, pick: null, dir: 's', body: 128 };
  const CATS = { Starter: 'Iniciante', 'Founder Pack': 'Pacote de fundador', Bundles: 'Conjuntos', 'Premium Time': 'Tempo de Premium', 'Storage & Slots': 'Espaço e vagas', 'Season Pass': 'Passe de temporada', Services: 'Serviços', Blessings: 'Bênçãos', Potions: 'Poções', Runes: 'Runas', Training: 'Treino', 'Everfull Potions': 'Poções Everfull', Convenience: 'Conveniência',
    Outfits: 'Trajes', Costumes: 'Fantasias', 'Outfit Addons': 'Addons', Mounts: 'Montarias', Wings: 'Asas', Auras: 'Auras', 'Head Accessories': 'Acessórios de cabeça', Capes: 'Capas antigas', 'Head Pieces': 'Peças de cabeça', 'Cloaks and Capes': 'Mantos e capas', 'Outfit Shaders': 'Brilhos de traje', Footprints: 'Pegadas', Outlines: 'Contornos', 'Orbiting Auras': 'Auras em órbita',
    'Level-up Effects': 'Efeitos de nível', 'Rare Loot Effects': 'Efeitos de achado raro', 'Kill Effects': 'Efeitos de abate', 'Spell Effects': 'Efeitos de magia', 'Loot Labels': 'Rótulos de saque', 'Chat Colours': 'Cores de conversa', 'Name Plates': 'Placas de nome', Pets: 'Mascotes', Appearances: 'Aparências', 'Portal Styles': 'Estilos de portal', 'Hideout Decorations': 'Decoração do esconderijo', 'Themed Sets': 'Conjuntos temáticos', Cosmetics: 'Aparência', Consumables: 'Consumíveis', 'Premium & Services': 'Premium e serviços' };
  const GAIN = { supply: 'Ajuda em combate', death: 'Menos perda ao morrer', train: 'Treino' }, cat = (c) => CATS[c] || c, now = () => (st.r || st.d).shop, find = (key) => now().offers.find((o) => o.key === key) || st.d.shop.offers.find((o) => o.key === key), title = (o, key) => (o ? o.name || `${cat(o.cat)} ${String(o.key).split(':')[1] || ''}` : key);
  const kind = (o) => (st.d.gain[o.cat] ? GAIN[st.d.gain[o.cat]] : o.parent === 'Cosmetics' || o.cat === 'Themed Sets' ? 'Só aparência' : o.kind === 'bundle' ? 'Pacote' : 'Conforto'), changed = () => JSON.stringify(st.front) !== JSON.stringify(st.d.front), dirty = () => Object.keys(st.prices).length + (changed() ? 1 : 0), body = () => ({ prices: st.prices, front: changed() ? st.front : {} });
  const pic = (o, dir = 's') => (!o || !o.look ? '' : o.look.kind === 'outfit' || o.look.kind === 'addons' || o.look.kind === 'mount' || o.look.kind === 'subject' ? `/api/sprite/outfit?look=${o.look.id}&dir=${dir}&addons=${o.look.kind === 'outfit' || o.look.kind === 'addons' ? 3 : 0}` : `/api/shop/wear?look=${o.look.id}&kind=${o.look.kind}&dir=${dir}&body=${st.body}`);

  const me = window.ForgeBridge.page({ tab: 'shop', dirty: () => dirty(), loaded: () => st.d, reload: () => load() });
  async function activate() { if (!me.fresh(st.d)) { $('shop-body').innerHTML = '<p class="muted">Montando a loja com as regras do servidor.</p>'; await load(); } else draw(); }
  async function load() { clearTimeout(st.wait); st.turn += 1; st.d = await M().load('shop'); st.prices = {}; st.front = copy(st.d.front); st.r = null; st.error = ''; draw(); }
  async function run() {
    const mine = ++st.turn; if (!dirty()) { st.r = null; st.error = ''; note(); if (st.tab === 'front') weeks(); else tags(); return; }
    const { ok, data } = await M().post('shop', 'play', body()); if (mine !== st.turn) return; st.error = ok ? '' : data.error; if (ok) st.r = data; note(); if (st.tab === 'front') weeks(); else tags();
  }
  const soon = () => { note(); clearTimeout(st.wait); st.wait = setTimeout(run, 400); };

  function draw() {
    $('shop-body').innerHTML = `<div class="cf-pick" role="group" aria-label="Loja">${[['front', 'Vitrine'], ['offers', 'Ofertas e preços'], ['pass', 'Passe']].map(([k, n]) => `<button type="button" class="btn-chip${k === st.tab ? ' active' : ''}" data-tab="${k}">${n}</button>`).join('')}</div>
      <div id="sh-main">${st.tab === 'front' ? front() : st.tab === 'pass' ? pass() : offers()}</div>
      <div class="cf-bar"><div id="sh-note" role="status"></div><button type="button" class="btn btn-ghost" id="sh-back">Descartar</button><button type="button" class="btn btn-secondary" id="sh-try">Testar numa cópia</button><button type="button" class="btn btn-primary" id="sh-save">Ver diferença e gravar</button></div><div id="sh-job"></div>`;
    wire(); note(); if (st.tab === 'front') weeks(); else tags();
  }
  function note() {
    const el = $('sh-note'), n = dirty(), rules = (st.r || st.d).rules; if (!el) return;
    el.innerHTML = st.error ? `<p class="cf-up">${esc(st.error)}</p>` : `<p>${n ? (n === 1 ? '1 mudança.' : `${nf(n)} mudanças.`) : 'Nada mudou.'} ${((st.r && st.r.linked) || []).map(esc).join(' ')} ${rules.length ? '' : '<span class="cf-down">A loja cumpre as regras de preço do servidor.</span>'}</p>${rules.length ? `<p class="cf-up"><b>Quebra as regras da loja:</b></p><ul>${rules.slice(0, 6).map((r) => `<li>${esc(r.replace(/^store model: /, ''))}</li>`).join('')}</ul>` : ''}`;
    $('sh-back').disabled = !n; ['sh-try', 'sh-save'].forEach((id) => { $(id).disabled = !n || Boolean(st.error); });
  }

  /* ------------------------------------------------------------ offers */
  function offers() {
    const cats = [...new Map(st.d.shop.offers.map((o) => [o.cat, o.parent || ''])).entries()], groups = [...new Set(cats.map(([, p]) => p))];
    return `<div class="sh-tools"><label class="field"><span>Categoria</span><select class="input" id="sh-cat">${groups.map((g) => { const list = cats.filter(([, p]) => p === g).map(([c]) => `<option value="${esc(c)}"${c === st.cat ? ' selected' : ''}>${esc(cat(c))}</option>`).join(''); return g ? `<optgroup label="${esc(cat(g))}">${list}</optgroup>` : list; }).join('')}<option value="*"${st.cat === '*' ? ' selected' : ''}>Tudo o que não é só aparência</option></select></label>
      <label class="field"><span>Procurar em toda a loja</span><input class="input" id="sh-find" value="${esc(st.find)}"></label></div><p class="muted">O preço de uma aparência muda livre, de 80 a 800 coins. Os outros foram aprovados por você, e um teste do servidor guarda o valor: trocar um deles pede mudar o teste também.</p><div class="sh-split"><div id="sh-list" class="sh-list">${list()}</div><aside id="sh-room" class="sh-room">${room()}</aside></div>`;
  }
  function list() {
    const q = st.find.trim().toLowerCase(), rows = st.d.shop.offers.filter((o) => (q ? `${title(o)} ${o.key} ${cat(o.cat)}`.toLowerCase().includes(q) : st.cat === '*' ? kind(o) !== 'Só aparência' : o.cat === st.cat)), off = q ? [] : st.front.retired.filter((k) => !st.d.shop.offers.some((o) => o.key === k) && st.cat === { wings: 'Wings', outfit: 'Outfits', mount: 'Mounts', aura: 'Auras' }[k.split(':')[0]]);
    return (rows.length ? rows.slice(0, 160).map(card).join('') : '<p class="muted">Nada com este nome na loja.</p>') + off.map((k) => `<article class="sh-card off"><h3>${esc(k)}</h3><p class="muted">Fora da loja</p><button type="button" class="btn-chip" data-off="${esc(k)}">Voltar à loja</button></article>`).join('');
  }
  function card(o) {
    const p = st.d.places[o.key], v = o.key in st.prices ? st.prices[o.key] : p ? p.value : o.cost, off = st.front.retired.includes(o.key), src = pic(o), why = !p ? (o.made ? 'Soma das peças, com o desconto do conjunto.' : o.cat === 'Runes' ? 'Segue o preço da runa no NPC.' : 'Segue o pacote de 100.') : p.locked ? 'Vem da tabela da arte.' : p.shared > 1 ? `${p.shared} ofertas dividem este preço.` : '';
    return `<article class="sh-card${off ? ' off' : ''}${st.pick === o.key ? ' on' : ''}">${src ? `<button type="button" class="sh-pic" data-pick="${esc(o.key)}" aria-label="Vestir ${esc(title(o))}"><img src="${src}" alt="" loading="lazy" onerror="this.remove()"></button>` : ''}<h3>${esc(title(o))}</h3><p class="muted">${esc(kind(o))}${o.rotation ? ', só na rotação' : ''}${kind(o) === 'Só aparência' || !p || p.locked ? '' : ', preço aprovado por você'}${o.soon ? ', ainda sem data' : ''}</p>
      ${p && !p.locked ? `<label class="sh-price"><input class="input${o.key in st.prices ? ' cf-changed' : ''}" type="number" min="1" max="20000" step="1" data-price="${esc(o.key)}" value="${v}" aria-label="Preço de ${esc(title(o))}"> coins</label>` : `<p class="sh-price"><b>${nf(o.cost)}</b> coins</p>`}<p class="sh-tags" data-tags="${esc(o.key)}"></p>${why ? `<p class="muted">${esc(why)}</p>` : ''}${o.parts && o.parts.length ? `<p class="muted">${esc(o.parts.join(', '))}. Separado custa ${nf(o.sum)}.</p>` : ''}
      <button type="button" class="btn-chip" data-off="${esc(o.key)}">${off ? 'Voltar à loja' : 'Tirar da loja'}</button></article>`;
  }
  function tags() {
    document.querySelectorAll('[data-tags]').forEach((el) => { const o = now().offers.find((q) => q.key === el.dataset.tags); el.innerHTML = !o ? '' : `${o.was ? `<b>${nf(o.price)} hoje</b> ` : ''}${(o.tags || []).map((t) => `<span class="sh-tag">${esc(t)}</span>`).join(' ')}`; });
  }
  function room() {
    const o = st.pick && find(st.pick); if (!o) return '<h2>Provador</h2><p class="muted">Escolha a figura de uma oferta para ver no personagem.</p>';
    return `<h2>Provador</h2><div class="sh-stage"><img src="${pic(o, st.dir)}" alt="${esc(title(o))}" onerror="this.replaceWith(document.createTextNode('Sem figura. Aponte o par do cliente em Configurações.'))"></div><div class="cf-pick" role="group" aria-label="Direção">${[['n', 'Costas'], ['e', 'Direita'], ['s', 'Frente'], ['w', 'Esquerda']].map(([k, n]) => `<button type="button" class="btn-chip${st.dir === k ? ' active' : ''}" data-dir="${k}">${n}</button>`).join('')}</div>
      <label class="field"><span>Traje do personagem</span><select class="input" id="sh-who">${[[128, 'Cidadão'], [136, 'Cidadã'], ...st.d.shop.offers.filter((q) => q.kind === 'outfit' && q.look).slice(0, 80).map((q) => [q.look.id, title(q)])].map(([id, n]) => `<option value="${id}"${id === st.body ? ' selected' : ''}>${esc(n)}</option>`).join('')}</select></label><p><b>${esc(title(o))}</b></p><p class="muted">${esc(o.desc || '')}</p>`;
  }

  /* ------------------------------------------------------------ the front */
  function front() {
    const f = st.front, today = new Date(Date.now() - 3 * 3600e3).toISOString().slice(0, 16).replace('T', ' ');
    const sale = (r, i, k) => { const last = k === 'sales' ? 'to' : 'until', over = r[last] && r[last] <= today, what = [...(r.categories || []).map(cat), ...(r.offers || []).map((q) => title(find(q), q)), ...(r.kinds || [])];
      return `<div class="sh-sale${over ? ' off' : ''}">${k === 'sales' ? `<label class="field"><span>Nome, em inglês</span><input class="input" data-row="${k}:${i}:tag" value="${esc(r.tag || '')}"></label><label class="field"><span>Desconto (%)</span><input class="input" type="number" min="1" max="90" data-row="${k}:${i}:pct" value="${r.pct}"></label><label class="field"><span>Começa</span><input class="input" type="datetime-local" data-row="${k}:${i}:from" value="${esc(String(r.from || '').replace(' ', 'T'))}"></label>` : ''}<label class="field"><span>${k === 'sales' ? 'Termina' : 'Até'}</span><input class="input" type="datetime-local" data-row="${k}:${i}:${last}" value="${esc(String(r[last] || '').replace(' ', 'T'))}"></label>
        <div class="sh-what"><p>${what.map((w, n) => `<button type="button" class="btn-chip" data-cut="${k}:${i}:${n}" aria-label="Tirar ${esc(w)}">${esc(w)} ×</button>`).join(' ')}</p><label class="field"><span>Incluir</span><select class="input" data-put="${k}:${i}"><option value="">Escolha</option>${[...new Set(st.d.shop.offers.map((o) => o.cat))].map((c) => `<option value="c:${esc(c)}">${esc(cat(c))}, tudo</option>`).join('')}${st.d.shop.offers.filter((o) => o.kind !== 'item').map((o) => `<option value="o:${esc(o.key)}">${esc(title(o))}</option>`).join('')}</select></label></div>
        <p>${over ? '<b>Já terminou.</b> ' : ''}<button type="button" class="btn-chip" data-gone="${k}:${i}">Tirar</button></p></div>`; };
    return `<h2>Destaques da semana</h2><p class="muted">Toda segunda, às ${st.d.hour} h, o servidor sorteia outros destes itens. A lista abaixo já é a que os jogadores vão ver.</p><div class="sh-tools"><label class="field"><span>Quantos</span><input class="input" type="number" min="0" max="12" id="sh-count" value="${f.count}"></label><label class="field"><span>Desconto (%)</span><input class="input" type="number" min="1" max="90" id="sh-pct" value="${f.pct}"></label></div><div id="sh-weeks" class="sh-weeks"></div>
      <details><summary>Itens do sorteio (${nf(f.pool.length)}, mais os conjuntos temáticos)</summary><p class="sh-pool">${f.pool.map((k) => `<button type="button" class="btn-chip" data-pool="${esc(k)}" aria-label="Tirar ${esc(title(find(k), k))}">${esc(title(find(k), k))} ×</button>`).join(' ')}</p><label class="field"><span>Incluir no sorteio</span><select class="input" id="sh-pool"><option value="">Escolha</option>${st.d.shop.offers.filter((o) => (o.parent === 'Cosmetics') && !o.rotation && !f.pool.includes(o.key)).map((o) => `<option value="${esc(o.key)}">${esc(cat(o.cat))}: ${esc(title(o))}</option>`).join('')}</select></label></details>
      <h2>Promoções</h2><p class="muted">Um desconto não soma com outro. Vale o maior. Conjuntos e pacotes ficam fora.</p>${f.sales.map((r, i) => sale(r, i, 'sales')).join('') || '<p class="muted">Nenhuma promoção.</p>'}<button type="button" class="btn btn-secondary" data-more="sales">Nova promoção</button>
      <h2>Marca de novidade</h2>${f.new.map((r, i) => sale(r, i, 'new')).join('') || '<p class="muted">Nada marcado como novo.</p>'}<button type="button" class="btn btn-secondary" data-more="new">Marcar novidade</button>`;
  }
  function weeks() {
    const el = $('sh-weeks'); if (!el) return; const day = (s) => s.split('-').reverse().slice(0, 2).join('/');
    el.innerHTML = now().weeks.map((w, i) => `<section><h3>${i ? `Semana de ${day(w.start)}` : 'Esta semana'}</h3>${w.items.map((q) => { const o = find(q.key), src = pic(o); return `<p>${src ? `<img src="${src}" alt="" loading="lazy" onerror="this.remove()">` : ''}<span>${esc(title(o, q.key))}<small>${q.price ? `${nf(q.price)} coins` : 'fora da loja'}</small></span></p>`; }).join('') || '<p class="muted">Sem destaques.</p>'}</section>`).join('');
  }
  function pass() {
    const list = st.d.shop.offers.filter((o) => o.cat === 'Season Pass');
    return `<h2>Passe de temporada</h2><p class="muted">O que se compra na loja. A trilha, os desafios e os prêmios ficam na aba Temporada.</p><div class="sh-list">${list.map(card).join('')}</div><p><button type="button" class="btn btn-secondary" id="sh-season">Abrir a Temporada</button></p>`;
  }

  /* ------------------------------------------------------------ hands */
  const again = () => { const top = $('view-shop').scrollTop; draw(); $('view-shop').scrollTop = top; soon(); };
  function cards() {
    const el = $('sh-main'), each = (q, fn) => el.querySelectorAll(q).forEach(fn);
    each('[data-price]', (i) => { i.oninput = () => { const k = i.dataset.price, p = st.d.places[k], v = i.value === '' ? NaN : Number(i.value); if (v === p.value) delete st.prices[k]; else st.prices[k] = v; i.classList.toggle('cf-changed', k in st.prices); soon(); }; });
    each('[data-off]', (b) => { b.onclick = () => { const k = b.dataset.off, l = st.front.retired; st.front.retired = l.includes(k) ? l.filter((q) => q !== k) : [...l, k]; again(); }; });
    each('[data-pick]', (b) => { b.onclick = () => { st.pick = b.dataset.pick; el.querySelectorAll('.sh-card').forEach((c) => c.classList.toggle('on', c.contains(b))); fit(); }; });
  }
  function fit() {
    const el = $('sh-room'); if (!el) return; el.innerHTML = room(); el.querySelectorAll('[data-dir]').forEach((b) => { b.onclick = () => { st.dir = b.dataset.dir; fit(); }; });
    if ($('sh-who')) $('sh-who').onchange = (e) => { st.body = Number(e.target.value); fit(); };
  }
  function wire() {
    const el = $('shop-body'), each = (q, fn) => el.querySelectorAll(q).forEach(fn), f = st.front, at = (s) => { const [k, i, w] = s.split(':'); return [f[k], Number(i), w]; };
    each('[data-tab]', (b) => { b.onclick = () => { st.tab = b.dataset.tab; draw(); }; }); cards(); fit();
    if ($('sh-cat')) { $('sh-cat').onchange = (e) => { st.cat = e.target.value; st.find = ''; $('sh-find').value = ''; $('sh-list').innerHTML = list(); cards(); tags(); }; $('sh-find').oninput = (e) => { st.find = e.target.value; $('sh-list').innerHTML = list(); cards(); tags(); }; }
    [['sh-count', 'count'], ['sh-pct', 'pct']].forEach(([id, k]) => { if ($(id)) $(id).oninput = (e) => { f[k] = Number(e.target.value); soon(); }; });
    each('[data-pool]', (b) => { b.onclick = () => { f.pool = f.pool.filter((q) => q !== b.dataset.pool); again(); $('sh-main').querySelector('details').open = true; }; }); if ($('sh-pool')) $('sh-pool').onchange = (e) => { f.pool = [...f.pool, e.target.value]; again(); $('sh-main').querySelector('details').open = true; };
    each('[data-row]', (i) => { i.onchange = () => { const [l, n, w] = at(i.dataset.row), v = i.type === 'datetime-local' ? i.value.replace('T', ' ') : i.type === 'number' ? Number(i.value) : i.value.trim(); if (v === '') delete l[n][w]; else l[n][w] = v; soon(); }; });
    each('[data-cut]', (b) => { b.onclick = () => { const [l, n, w] = at(b.dataset.cut), r = l[n]; let left = Number(w); ['categories', 'offers', 'kinds'].forEach((p) => { const len = (r[p] || []).length; if (left >= 0 && left < len) { r[p].splice(left, 1); if (!r[p].length) delete r[p]; left = -1; } else left -= len; }); again(); }; });
    each('[data-put]', (s) => { s.onchange = () => { const [l, n] = at(s.dataset.put), p = s.value[0] === 'c' ? 'categories' : 'offers', v = s.value.slice(2); if (!(l[n][p] || []).includes(v)) l[n][p] = [...(l[n][p] || []), v]; again(); }; });
    each('[data-gone]', (b) => { b.onclick = () => { const [l, n] = at(b.dataset.gone); l.splice(n, 1); again(); }; });
    each('[data-more]', (b) => { b.onclick = () => { const day = (n) => `${new Date(Date.now() + n * 864e5).toISOString().slice(0, 10)} 06:00`; if (b.dataset.more === 'sales') f.sales.push({ categories: ['Mounts'], pct: 20, from: day(1), to: day(8), tag: 'Sale' }); else f.new.push({ categories: ['Outfits'], until: day(14) }); again(); }; });
    if ($('sh-season')) $('sh-season').onclick = () => B().switchTab('season');
    $('sh-back').onclick = () => { st.prices = {}; st.front = copy(st.d.front); st.r = null; st.error = ''; draw(); };
    $('sh-try').onclick = () => M().go(async () => { await M().follow(await M().must('shop', 'try', body()), $('sh-job'), 'Testando numa cópia'); });
    $('sh-save').onclick = () => M().go(() => M().save('shop', body(), async () => { await load(); await M().follow(await M().must('shop', 'remake', {}), $('sh-job'), 'Refazendo o que lê a loja'); }));
  }
  window.ForgeShop = { activate, state: st };
})();
