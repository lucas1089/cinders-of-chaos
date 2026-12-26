/* Cinders Forge: achievements, titles and tales (O1161): the list in both languages, new achievements that wait for a monster, a zone of the
   campaign or a tale, every title with the system that gives it, and the tales (core/feats_store.py). */
(() => {
  'use strict';
  const B = () => window.ForgeBridge, M = () => window.ForgeMaker, $ = (id) => document.getElementById(id), esc = (s) => B().esc(String(s === undefined || s === null ? '' : s)), nf = (n) => Number(n).toLocaleString('pt-BR'), low = (s) => String(s).normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
  const st = { d: null, tab: 'list', cat: '*', find: '', edit: {}, add: [], drop: [], pick: null, error: '', told: [], turn: 0, wait: 0, seq: 0, twins: true };
  const KIND = { monster: 'Abater um monstro', zone: 'Chegar a uma zona da campanha', tale: 'Terminar um conto' }, SHORT = { monster: 'Monstro', zone: 'Zona', tale: 'Conto' };
  const FROM = { achievement: 'Conquista', category: 'Categoria completa', pass: 'Passe de temporada', leaderboard: 'Ranking', faction: 'Facção', records: 'Recordes', pvpseason: 'Temporada de PvP', collection: 'Coleção', streak: 'Dias seguidos', soulalbum: 'Álbum de almas', descent: 'Descida', mentor: 'Mentor', season: 'Temporada', community: 'Meta da comunidade', mainquest: 'Missão principal', marches: 'As Marches', anniversary: 'Aniversário', siege: 'Cerco', journey: 'Jornada da temporada' };
  const STEP = { kill: 'matar', report: 'voltar e contar', talk: 'conversar', elite: 'inimigo marcado', deliver: 'entregar', visit: 'visitar' };
  const cat = (k) => (st.d.cats.find((c) => c.key === k) || {}).pt || k, target = (k, key) => (st.d.targets[k] || []).find((t) => t.key === key), count = () => Object.keys(st.edit).length + st.add.length + st.drop.length;
  const send = (a) => ({ ...a, items: a.items.map((i) => ({ id: i.id, count: i.count })), gold: a.gold || 0 }), body = () => ({ edit: Object.fromEntries(Object.entries(st.edit).map(([k, a]) => [k, send(a)])), add: st.add.map((a) => send(a)), drop: st.drop });
  const form = (a) => ({ name: a.name, desc: a.desc, pt: { ...a.pt }, points: a.points, target: a.target || 1, title: a.title || '', hidden: Boolean(a.hidden), gold: a.gold || 0, items: a.items.map((i) => ({ ...i })) });
  const now = (a) => st.edit[a.id] || a, cur = () => (st.pick === null ? null : typeof st.pick === 'number' ? st.add.find((a) => a.n === st.pick) : st.edit[st.pick] || st.d.list.find((a) => a.id === st.pick));

  const me = window.ForgeBridge.page({ tab: 'feats', dirty: () => count(), loaded: () => st.d, reload: () => load() });
  async function activate() { if (!me.fresh(st.d)) { $('feats-body').innerHTML = '<p class="muted">Lendo as conquistas.</p>'; await load(); } else draw(); }
  async function load() { clearTimeout(st.wait); st.turn += 1; st.d = await M().load('feats'); clear(); draw(); }
  function clear() { Object.assign(st, { edit: {}, add: [], drop: [], pick: null, error: '', told: [] }); }
  async function run() {
    const mine = ++st.turn; if (!count()) { st.error = ''; st.told = []; note(); return; }
    const { ok, data } = await M().post('feats', 'diff', body()); if (mine !== st.turn) return; st.error = ok ? '' : data.error; note();
  }
  const soon = () => { clearTimeout(st.wait); st.wait = setTimeout(run, 500); note(); };

  function draw() {
    $('feats-body').innerHTML = `<div class="cf-pick" role="group" aria-label="Parte">${[['list', 'Conquistas'], ['titles', 'Títulos'], ['tales', 'Contos']].map(([k, n]) => `<button type="button" class="btn-chip${k === st.tab ? ' active' : ''}" data-tab="${k}">${n}</button>`).join('')}</div>
      <div id="ft-main">${st.tab === 'list' ? list() : st.tab === 'titles' ? titles() : tales()}</div>
      ${st.tab === 'list' ? '<div class="cf-bar"><div id="ft-note" role="status"></div><button type="button" class="btn btn-ghost" id="ft-back">Descartar</button><button type="button" class="btn btn-secondary" id="ft-try">Testar numa cópia</button><button type="button" class="btn btn-primary" id="ft-save">Ver diferença e gravar</button></div><div id="ft-job"></div>' : ''}`;
    wire(); note();
  }
  function note() {
    const el = $('ft-note'), n = count(); if (!el) return;
    el.innerHTML = st.error ? `<p class="cf-up">${esc(st.error)}</p>` : `<p>${n ? (n === 1 ? '1 mudança.' : `${nf(n)} mudanças.`) : 'Nada mudou.'}</p>`;
    $('ft-back').disabled = !n; ['ft-try', 'ft-save'].forEach((id) => { $(id).disabled = !n || Boolean(st.error); });
  }

  /* ------------------------------------------------------------ the list */
  function list() {
    const points = st.d.list.reduce((s, a) => s + a.points, 0);
    return `<p class="muted">${nf(st.d.list.length)} conquistas, ${nf(points)} pontos. O jogador ganha a conquista na hora, com aviso na tela.</p>
      <div class="sh-tools"><label class="field"><span>Categoria</span><select class="input" id="ft-cat"><option value="*">Todas</option><option value="own"${st.cat === 'own' ? ' selected' : ''}>Feitas na Forge</option>${st.d.cats.map((c) => `<option value="${esc(c.key)}"${c.key === st.cat ? ' selected' : ''}>${esc(c.pt)}</option>`).join('')}</select></label><label class="field"><span>Procurar</span><input class="input" type="search" id="ft-find" value="${esc(st.find)}"></label></div>
      <div class="lp-tools">${Object.entries(KIND).map(([k, n]) => `<button type="button" class="btn btn-secondary btn-sm" data-new="${k}">Nova: ${esc(n.toLowerCase())}</button>`).join('')}</div>
      <div class="ft-split"><div id="ft-rows">${rows()}</div><aside class="ft-edit" id="ft-edit">${side()}</aside></div>`;
  }
  function rows() {
    const q = low(st.find.trim()), fits = (a) => !q || low(`${a.name} ${a.desc} ${a.pt.name} ${a.pt.desc} ${a.title || ''}`).includes(q);
    const mine = st.add.filter(fits), old = st.d.list.filter((a) => (st.cat === '*' || (st.cat === 'own' ? a.watch : a.cat === st.cat)) && fits(now(a)));
    const one = (key, a, base) => `<tr class="${st.pick === key ? 'on' : ''}${st.drop.includes(key) ? ' gone' : ''}"><td><button type="button" class="ft-name" data-pick="${esc(key)}">${esc(a.pt.name || a.name || 'Sem nome')}</button><small>${esc(a.pt.desc || a.desc)}</small></td><td class="ft-far">${esc(cat(base.cat))}</td><td>${a.points}</td><td class="ft-far">${esc(a.title || '')}</td><td class="ft-far">${a.gold ? `${nf(a.gold)} gold` : ''}${a.items.map((i) => `<small>${i.count} ${esc(i.name)}</small>`).join('')}</td></tr>`;
    const shown = [...mine.map((a) => one(a.n, a, a)), ...old.map((a) => one(a.id, now(a), a))];
    return shown.length ? `<table class="ft-table"><thead><tr><th>Conquista</th><th class="ft-far">Categoria</th><th>Pontos</th><th class="ft-far">Título</th><th class="ft-far">Recompensa</th></tr></thead><tbody>${shown.join('')}</tbody></table>` : '<p class="muted">Nada com esse nome.</p>';
  }
  function side() {
    const a = cur(); if (!a) return '<h2>Editar</h2><p class="muted">Escolha uma conquista da lista, ou crie uma nova acima.</p>';
    const fresh = typeof st.pick === 'number', base = fresh ? a : st.d.list.find((q) => q.id === st.pick), kind = fresh ? a.kind : (base.watch || {}).kind, kept = (base.kept || []).length > 0, many = !base.all && kind !== 'zone' && kind !== 'tale', gone = st.drop.includes(st.pick);
    const text = (k, label, most) => `<div class="ft-row"><label class="field"><span>${label}, em português</span><input class="input" data-pt="${k}" maxlength="${most}" value="${esc(a.pt[k])}"></label><label class="field"><span>${label}, em inglês</span><input class="input" data-f="${k}" maxlength="${most}" value="${esc(a[k])}"></label></div>`;
    return `<h2>${fresh ? 'Conquista nova' : esc(a.pt.name || a.name)}</h2>
      ${fresh ? `<label class="field"><span>${KIND[kind]}</span><input class="input" id="ft-key" list="ft-keys" value="${esc(a.key ? (target(kind, a.key) || {}).pt : '')}" placeholder="Digite para procurar"><datalist id="ft-keys">${st.d.targets[kind].map((t) => `<option value="${esc(t.pt)}">${t.level ? `Nível ${t.level}` : ''}${t.pt !== t.en ? ` ${esc(t.en)}` : ''}</option>`).join('')}</datalist></label><label class="field"><span>Categoria</span><select class="input" id="ft-of">${st.d.cats.map((c) => `<option value="${esc(c.key)}"${c.key === a.cat ? ' selected' : ''}>${esc(c.pt)}</option>`).join('')}</select></label>` : kind ? `<p>${SHORT[kind]}: <b>${esc((target(kind, base.watch.name) || { pt: base.watch.name }).pt)}</b></p>` : `<p class="muted">Conta: ${esc(base.all ? `${base.all.length} metas juntas` : base.stat)}</p>`}
      ${text('name', 'Nome', 40)}${text('desc', 'Frase', 140)}
      <div class="ft-row">${many ? `<label class="field"><span>Quantas vezes</span><input class="input" type="number" min="1" max="1000000" data-n="target" value="${a.target || 1}"></label>` : ''}<label class="field"><span>Pontos</span><select class="input" id="ft-points">${st.d.points.map((p) => `<option${p === a.points ? ' selected' : ''}>${p}</option>`).join('')}</select></label></div>
      <label class="field"><span>Título para o jogador, em inglês (opcional)</span><input class="input" data-f="title" maxlength="${st.d.most}" value="${esc(a.title || '')}"></label><p id="ft-twin" class="cf-up">${twin(a)}</p>
      <label class="lf-bool"><input type="checkbox" id="ft-hidden"${a.hidden ? ' checked' : ''}> Secreta até ser ganha</label>
      ${kept ? '<p class="muted">A recompensa traz uma aparência e só muda no arquivo.</p>' : `<label class="field"><span>Gold</span><input class="input" type="number" min="0" max="20000000" step="1000" data-n="gold" value="${a.gold || 0}"></label>${a.items.map((i, n) => `<div class="ft-item"><span>${esc(i.name)}</span><input class="input" type="number" min="1" max="100" data-count="${n}" value="${i.count}" aria-label="Quantidade de ${esc(i.name)}"><button type="button" class="btn-chip" data-less="${n}" aria-label="Tirar ${esc(i.name)}">×</button></div>`).join('')}<label class="field"><span>Dar um item</span><input class="input" id="ft-item" list="ft-items" placeholder="Nome do item"><datalist id="ft-items"></datalist></label>`}
      ${fresh ? '<p><button type="button" class="btn btn-ghost btn-sm" id="ft-gone">Desistir desta</button></p>' : base.watch ? `<p><button type="button" class="btn btn-ghost btn-sm" id="ft-gone">${gone ? 'Manter na lista' : 'Tirar da lista'}</button></p><p class="muted">Quem já ganhou guarda os pontos.</p>` : ''}`;
  }
  function twin(a) { const t = a.title && st.d.titles.find((q) => low(q.text) === low(a.title.trim())), by = t ? t.by.filter((q) => q.id === undefined || q.id !== st.pick) : []; return by.length ? `Este título já existe: ${esc(by.map((q) => FROM[q.from] || q.from).join(', '))}.` : ''; }
  function words(a) {
    const t = target(a.kind, a.key); if (!t || a.own) return; const n = a.target || 1;
    if (a.kind === 'monster') Object.assign(a, { desc: n > 1 ? `Slay ${t.en} ${nf(n).replace(/\./g, ',')} times.` : `Slay ${t.en}.`, name: `Bane of ${t.en}`.slice(0, 40), pt: { name: `Algoz de ${t.pt}`, desc: n > 1 ? `Abata ${t.pt} ${nf(n)} vezes.` : `Abata ${t.pt}.` } });
    else if (a.kind === 'zone') Object.assign(a, { name: `Trail of ${t.en}`.slice(0, 40), desc: `Set foot in ${t.en}.`, pt: { name: `Trilha: ${t.pt}`, desc: `Chegue a ${t.pt}.` } });
    else Object.assign(a, { name: `Told: ${t.en}`.slice(0, 40), desc: `Finish the tale ${t.en}.`, pt: { name: `Contado: ${t.pt}`, desc: `Termine o conto ${t.pt}.` } });
  }
  function fresh(kind, key) { const a = { n: ++st.seq, kind, key: key || '', cat: kind === 'monster' ? 'monsters' : 'explore', name: '', desc: '', pt: { name: '', desc: '' }, points: 10, target: kind === 'monster' ? 100 : 1, title: '', hidden: false, gold: 0, items: [], own: false }; words(a); st.add.unshift(a); st.pick = a.n; st.tab = 'list'; st.find = ''; draw(); soon(); }

  /* ------------------------------------------------------------ titles and tales */
  function titles() {
    const twins = st.d.titles.filter((t) => t.by.length > 1), q = low(st.find.trim()), shown = (st.twins && !q ? twins : st.d.titles).filter((t) => !q || low(t.text).includes(q));
    return `<p class="muted">${nf(st.d.titles.length)} títulos diferentes. ${twins.length} saem de mais de um sistema, então dois jogadores mostram o mesmo título por feitos diferentes.</p><div class="sh-tools"><label class="field"><span>Procurar</span><input class="input" type="search" id="ft-find" value="${esc(st.find)}"></label><label class="lf-bool"><input type="checkbox" id="ft-twins"${st.twins ? ' checked' : ''}> Só os repetidos</label></div>
      <table class="ft-table"><thead><tr><th>Título</th><th>De onde vem</th></tr></thead><tbody>${shown.map((t) => `<tr><td><b>${esc(t.text)}</b></td><td>${t.by.map((b) => (b.id ? `<button type="button" class="btn-chip" data-go="${esc(b.id)}">Conquista: ${esc(b.name)}</button>` : esc(FROM[b.from] || b.from))).join(', ')}</td></tr>`).join('')}</tbody></table>`;
  }
  function tales() {
    const q = low(st.find.trim()), by = (k) => st.d.list.filter((a) => a.watch && a.watch.kind === 'tale' && a.watch.name === k), shown = st.d.tales.filter((t) => !q || low(`${t.name.pt} ${t.name.en}`).includes(q)).sort((a, b) => (a.level || 0) - (b.level || 0));
    return `<p class="muted">${st.d.tales.length} contos. Um conto novo nasce na aba Nova caçada, com a zona e os monstros dele.</p><div class="sh-tools"><label class="field"><span>Procurar</span><input class="input" type="search" id="ft-find" value="${esc(st.find)}"></label><button type="button" class="btn btn-secondary btn-sm" id="ft-hunt">Criar um conto novo</button></div>
      <table class="ft-table"><thead><tr><th>Conto</th><th>Nível</th><th class="ft-far">Passos</th><th>Conquista</th></tr></thead><tbody>${shown.map((t) => `<tr><td><b>${esc(t.name.pt)}</b><small>${esc(t.name.en)}</small></td><td>${t.level || ''}</td><td class="ft-far">${t.steps.map((s) => STEP[s] || s).join(', ')}</td><td>${by(t.key).map((a) => `<button type="button" class="btn-chip" data-go="${esc(a.id)}">${esc(a.pt.name || a.name)}</button>`).join('') || `<button type="button" class="btn-chip" data-give="${esc(t.key)}">Dar uma conquista</button>`}</td></tr>`).join('')}</tbody></table>`;
  }

  /* ------------------------------------------------------------ hands */
  function touch() { if (typeof st.pick === 'string' && !st.edit[st.pick]) st.edit[st.pick] = form(st.d.list.find((a) => a.id === st.pick)); return cur(); }
  function same() { const k = st.pick; if (typeof k === 'string' && st.edit[k] && JSON.stringify(st.edit[k]) === JSON.stringify(form(st.d.list.find((a) => a.id === k)))) delete st.edit[k]; }
  function again(all) { same(); $('ft-rows').innerHTML = rows(); picks(); if (all) { $('ft-edit').innerHTML = side(); hands(); } soon(); }
  function picks() { $('ft-rows').querySelectorAll('[data-pick]').forEach((b) => { b.onclick = () => { const k = b.dataset.pick; st.pick = /^\d+$/.test(k) ? Number(k) : k; $('ft-rows').innerHTML = rows(); picks(); $('ft-edit').innerHTML = side(); hands(); if (window.innerWidth <= 860) $('ft-edit').scrollIntoView({ block: 'start' }); }; }); }
  function hands() {
    const el = $('ft-edit'), each = (q, fn) => el.querySelectorAll(q).forEach(fn); if (!cur()) return;
    each('[data-f]', (i) => { i.oninput = () => { const a = touch(); a[i.dataset.f] = i.value; a.own = a.own === undefined ? undefined : a.own || i.dataset.f !== 'title'; if (i.dataset.f === 'title') $('ft-twin').innerHTML = twin(a); again(); }; });
    each('[data-pt]', (i) => { i.oninput = () => { const a = touch(); a.pt[i.dataset.pt] = i.value; if (a.own !== undefined) a.own = true; again(); }; });
    each('[data-n]', (i) => { i.onchange = () => { const a = touch(); a[i.dataset.n] = Math.round(Number(i.value) || 0); if (a.kind) words(a); again(true); }; });
    each('[data-count]', (i) => { i.onchange = () => { touch().items[Number(i.dataset.count)].count = Math.round(Number(i.value) || 0); again(); }; });
    each('[data-less]', (b) => { b.onclick = () => { touch().items.splice(Number(b.dataset.less), 1); again(true); }; });
    $('ft-points').onchange = (e) => { touch().points = Number(e.target.value); again(); }; $('ft-hidden').onchange = (e) => { touch().hidden = e.target.checked; again(); };
    if ($('ft-of')) $('ft-of').onchange = (e) => { cur().cat = e.target.value; again(); };
    if ($('ft-key')) $('ft-key').onchange = (e) => { const a = cur(), v = low(e.target.value.trim()), t = st.d.targets[a.kind].find((q) => low(q.pt) === v || low(q.en) === v); if (!t) { B().toast('Escolha um nome da lista.', true); return; } a.key = t.key; words(a); again(true); };
    if ($('ft-gone')) $('ft-gone').onclick = () => { if (typeof st.pick === 'number') { st.add = st.add.filter((a) => a.n !== st.pick); st.pick = null; } else { delete st.edit[st.pick]; st.drop = st.drop.includes(st.pick) ? st.drop.filter((k) => k !== st.pick) : [...st.drop, st.pick]; } again(true); };
    const item = $('ft-item'); if (item) {
      let found = [], wait = 0;
      item.oninput = () => { clearTimeout(wait); const v = item.value.trim(), hit = found.find((q) => `${q.name} (${q.id})` === v); if (hit) { const a = touch(); if (!a.items.some((q) => q.id === hit.id)) a.items.push({ id: hit.id, name: hit.name, count: 1 }); again(true); return; } if (v.length > 1) wait = setTimeout(async () => { const { data } = await B().api(`/api/items?q=${encodeURIComponent(v)}&limit=40`); found = data.items || data.results || data; if ($('ft-items')) $('ft-items').innerHTML = found.map((q) => `<option value="${esc(q.name)} (${q.id})"></option>`).join(''); }, 250); };
    }
  }
  function wire() {
    const el = $('feats-body'), each = (q, fn) => el.querySelectorAll(q).forEach(fn);
    each('[data-tab]', (b) => { b.onclick = () => { st.tab = b.dataset.tab; st.find = ''; draw(); }; }); each('[data-new]', (b) => { b.onclick = () => fresh(b.dataset.new); }); each('[data-give]', (b) => { b.onclick = () => fresh('tale', b.dataset.give); });
    each('[data-go]', (b) => { b.onclick = () => { st.tab = 'list'; st.cat = '*'; st.find = ''; st.pick = b.dataset.go; draw(); }; });
    $('ft-find').oninput = (e) => { st.find = e.target.value; if (st.tab === 'list') { $('ft-rows').innerHTML = rows(); picks(); } else { draw(); const i = $('ft-find'); i.focus(); i.setSelectionRange(i.value.length, i.value.length); } };
    if ($('ft-hunt')) $('ft-hunt').onclick = () => B().switchTab('hunt'); if ($('ft-twins')) $('ft-twins').onchange = (e) => { st.twins = e.target.checked; draw(); };
    if (st.tab !== 'list') return; picks(); hands();
    $('ft-cat').onchange = (e) => { st.cat = e.target.value; $('ft-rows').innerHTML = rows(); picks(); };
    $('ft-back').onclick = () => { clear(); draw(); };
    $('ft-try').onclick = () => M().go(async () => { await M().follow(await M().must('feats', 'try', body()), $('ft-job'), 'Testando numa cópia'); });
    $('ft-save').onclick = () => M().go(() => M().save('feats', body(), async () => { await load(); await M().follow(await M().must('feats', 'remake', {}), $('ft-job'), 'Refazendo o que lê as conquistas'); }));
  }
  window.ForgeFeats = { activate, state: st };
})();
