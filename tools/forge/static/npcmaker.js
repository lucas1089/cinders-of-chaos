/* Cinders Forge: the NPC maker (O1082). Look, place, greeting, the conversation as a tree, the shop, and a talk with the NPC on the page.
   The answers of the talk come from the game's own script (npctalk.lua); this page only shows them. */
(() => {
  'use strict';
  const B = () => window.ForgeBridge, $ = (id) => document.getElementById(id), esc = (s) => B().esc(String(s === undefined || s === null ? '' : s)), copy = (v) => JSON.parse(JSON.stringify(v));
  const go = (fn) => Promise.resolve().then(fn).catch((e) => B().toast(e.message, true)), box = () => $('nm-body');
  const FRESH = {
    npc: { name: '', place: { town: 2 }, nodes: [{ words: ['job', 'trabalho'], say: 'I keep watch here.' }] }, look: { type: 128, head: 114, body: 95, legs: 114, feet: 114, addons: 0 }, walks: false, buy: [], sell: [],
    messages: { greet: 'Welcome, |PLAYERNAME|. Ask about my {job}.', farewell: 'Safe roads, |PLAYERNAME|.', walkaway: 'Safe roads.' },
    words: { 'I keep watch here.': 'Eu vigio este lugar.', 'Welcome, |PLAYERNAME|. Ask about my {job}.': 'Bem-vindo, |PLAYERNAME|. Pergunte do meu {trabalho}.', 'Safe roads, |PLAYERNAME|.': 'Boa viagem, |PLAYERNAME|.', 'Safe roads.': 'Boa viagem.' },
  };
  const ACTS = { '': 'Só fala', travel: 'Leva o jogador', heal: 'Cura toda a vida', give: 'Dá itens', window: 'Abre uma janela' };
  const PARTS = [['head', 'Cabelo'], ['body', 'Roupa'], ['legs', 'Calça'], ['feet', 'Botas']], MSG = [['greet', 'Saudação'], ['farewell', 'Despedida'], ['walkaway', 'Se o jogador vai embora']];
  const st = { key: '', d: null, pick: [], out: null, asked: 0, wait: 0, stale: false, job: null, lines: ['oi'], who: { lang: 'pt-BR', level: 100, gold: 1000, fight: false, items: {} }, names: {}, list: null };

  const me = window.ForgeBridge.page({ tab: 'npcs', name: 'Montar NPC', modal: 'modal-npcmaker', draft: () => st.d, loaded: () => st.d, reload: () => open(st.key) });
  async function open(key) {
    me.base(); clearTimeout(st.wait); st.asked += 1; B().openModal('modal-npcmaker'); box().innerHTML = '<p class="muted">Abrindo o NPC.</p>';
    st.list = (await B().api('/api/npcmaker/list')).data;
    if (key) { const { ok, data } = await B().api(`/api/npcmaker?key=${encodeURIComponent(key)}`, { allowError: true }); if (!ok) { box().innerHTML = `<p>${esc(data.error)}</p>`; return; } start(key, data); } else start('', { ...copy(FRESH), windows: st.list.windows });
  }
  function start(key, d) {
    Object.assign(st, { key, d, was: copy(d), pick: d.npc.nodes.length ? [0] : [], out: null, lines: ['oi'], job: null });
    for (const r of [...d.buy, ...d.sell]) st.names[r.id] = r.name;
    draw(); me.base(); ask(); names();
  }
  const at = (path) => { let list = st.d.npc.nodes, n = null; for (const i of path) { n = list && list[i]; if (!n) return null; list = n.nodes; } return n; };
  const siblings = (path) => { const up = path.slice(0, -1); return up.length ? at(up).nodes : st.d.npc.nodes; };
  const each = (fn, list = st.d.npc.nodes, path = []) => list.forEach((n, i) => { fn(n, [...path, i]); if (n.nodes) each(fn, n.nodes, [...path, i]); });

  // ---------------------------------------------------------------- the page
  const num = (k, v, label, lo, hi, tip = '') => `<label class="obj-f"><span>${label}</span><input class="input" type="number" data-n="${k}" min="${lo}" max="${hi}" value="${v || v === 0 ? esc(v) : ''}" placeholder="${esc(tip)}"></label>`;
  const line = (k, v, label, tip = '') => `<label class="obj-f obj-wide"><span>${label}</span><input class="input" data-t="${k}" value="${esc(v)}" maxlength="240" placeholder="${esc(tip)}"></label>`;
  const both = (k, v, label) => line(`en:${k}`, v || '', `${label}, em inglês`) + line(`pt:${k}`, st.d.words[v] || '', `${label}, em português`);
  function draw() {
    const { d } = st, p = d.npc.place, where = p.town ? 'town' : 'tile';
    $('nm-title').textContent = st.key ? `NPC: ${d.npc.name}` : 'Montar NPC';
    box().innerHTML = `<div class="nm-top"><img id="nm-look" alt="Aparência do NPC">
        <div class="nm-head"><div class="obj-nums nm-row"><label class="obj-f nm-name"><span>Nome</span><input class="input" data-t="name" value="${esc(d.npc.name)}" maxlength="29" placeholder="Old Ferryman"${st.key ? ' disabled' : ''}></label>
          ${num('look.type', d.look.type, 'Aparência', 1, 65535)}${PARTS.map(([k, l]) => num(`look.${k}`, d.look[k], `Cor: ${l}`, 0, 132)).join('')}${num('look.addons', d.look.addons, 'Addons', 0, 3)}</div>
        <div class="obj-nums nm-row"><label class="obj-f"><span>Onde fica</span><select class="select" data-where><option value="tile"${where === 'tile' ? ' selected' : ''}>Num ponto do mapa</option><option value="town"${where === 'town' ? ' selected' : ''}>Ao lado de um templo</option></select></label>
          ${where === 'town' ? num('place.town', p.town, 'Número da cidade', 1, 1000) : num('place.x', p.x, 'x', 1, 65535) + num('place.y', p.y, 'y', 1, 65535) + num('place.z', p.z, 'z', 0, 15)}
          <label class="obj-f"><span>Só neste mapa</span><input class="input" data-t="place.map" value="${esc(p.map || '')}" placeholder="qualquer mapa" maxlength="60"></label>
          ${where === 'tile' ? '<button type="button" class="btn-chip" data-do="spot">Usar o ponto do editor de mapas</button>' : ''}<label class="lf-bool"><input type="checkbox" data-walks${d.walks ? ' checked' : ''}> Anda por perto</label></div></div></div>
      <details class="nm-says"${st.key ? '' : ' open'}><summary>Saudação e despedida</summary><div class="nm-pairs">${MSG.map(([k, l]) => both(`msg.${k}`, d.messages[k], l)).join('')}</div></details>
      <div class="nm-grid"><section><h4>Conversa</h4><div id="nm-tree"></div></section><section id="nm-form"></section><section class="nm-talk"><h4>Conversar com ele</h4><div id="nm-who"></div><div id="nm-chat" aria-live="polite"></div>
        <form id="nm-say"><input class="input" id="nm-line" placeholder="Escreva como o jogador" maxlength="200" autocomplete="off"><button class="btn btn-secondary" type="submit">Falar</button></form><div class="chip-row"><button type="button" class="btn-chip" data-do="again">Começar de novo</button></div></section></div>
      <section><h4>Loja</h4><div class="nm-shop" id="nm-shop"></div></section><div id="nm-notes"></div><div id="nm-job"></div>
      <div class="lf-bar"><span class="lf-count" id="nm-count"></span>${st.key ? '<button type="button" class="btn btn-ghost" data-do="drop">Apagar NPC</button>' : ''}<button type="button" class="btn btn-ghost" data-do="reset">Voltar ao começo</button><button type="button" class="btn btn-secondary" data-do="try">Testar numa cópia</button><button type="button" class="btn btn-primary" data-do="save">Gravar NPC</button></div>`;
    tree(); form(); shop(); who(); look(); wire(box()); show();
    $('nm-say').onsubmit = (e) => { e.preventDefault(); const v = $('nm-line').value.trim(); if (v) say(v); $('nm-line').value = ''; };
  }
  function look() { const l = st.d.look, im = $('nm-look'); im.src = `/api/sprite/outfit?look=${l.type}&dir=s&phase=0&head=${l.head}&body=${l.body}&legs=${l.legs}&feet=${l.feet}&addons=${l.addons}`; im.onerror = () => { im.removeAttribute('src'); }; }
  function tree() {
    const rows = []; each((n, path) => { const cost = [n.level && `nível ${n.level}`, n.gold && `${B().fmtNum(n.gold)} de ouro`, n.items && 'itens'].filter(Boolean).join(', ');
      rows.push(`<button type="button" class="nm-node${path.join() === st.pick.join() ? ' active' : ''}" style="margin-left:${(path.length - 1) * 18}px" data-node="${path.join()}"><b>${esc(n.words.join(', ') || 'sem palavra')}</b><span>${esc(st.d.words[n.say] || n.say || 'sem fala')}</span>${n.does || cost ? `<em>${esc([n.does && ACTS[n.does.act], cost].filter(Boolean).join(', '))}</em>` : ''}</button>`); });
    $('nm-tree').innerHTML = (rows.join('') || '<p class="muted">Nenhuma resposta ainda.</p>') + '<div class="chip-row"><button type="button" class="btn-chip" data-do="add">+ Assunto</button></div>'; wire($('nm-tree'));
  }
  const bag = (k, list) => `<div class="obj-f obj-wide"><span>${k === 'items' ? 'Itens que ele pede' : 'Itens que ele dá'}</span><div class="nm-bag">${(list || []).map((r, i) => `<span class="nm-item"><i data-item="${r[0]}">${esc(st.names[r[0]] || `item ${r[0]}`)}</i><input class="input" type="number" min="1" max="100" aria-label="Quantidade" data-many="${k}:${i}" value="${r[1]}"><button type="button" class="btn-chip" data-less="${k}:${i}" aria-label="Tirar">×</button></span>`).join('')}${finder(k)}</div></div>`;
  const finder = (k) => `<span class="nm-find"><input class="input" data-find="${k}" placeholder="Buscar item" autocomplete="off"><span class="nm-found" data-found="${k}"></span></span>`;
  function form() {
    const n = at(st.pick), el = $('nm-form'); if (!n) { el.innerHTML = '<p class="muted">Escolha uma resposta, ou crie um assunto.</p>'; return; }
    const d = n.does || {}, act = d.act || '';
    el.innerHTML = `<h4>Resposta</h4><label class="obj-f obj-wide"><span>O jogador diz (inglês e português, com vírgulas)</span><input class="input" data-words value="${esc(n.words.join(', '))}" placeholder="passage, passagem"></label>${both('say', n.say, 'O NPC responde')}
      <p class="muted">Ponha a palavra entre chaves para o jogador poder clicar nela: {yes} e {sim}.</p>
      <div class="obj-nums nm-row">${num('n.level', n.level, 'Nível mínimo', 1, 2500, 'livre')}${num('n.gold', n.gold, 'Preço em ouro', 1, 100000000, 'grátis')}</div>${bag('items', n.items)}
      ${n.level || n.gold || n.items ? both('refuse', n.refuse, 'Se falta o nível ou o preço') : ''}
      <label class="obj-f obj-wide"><span>E então</span><select class="select" data-act>${Object.entries(ACTS).map(([k, l]) => `<option value="${k}"${k === act ? ' selected' : ''}>${l}</option>`).join('')}</select></label>
      ${act === 'travel' ? `<div class="obj-nums nm-row">${num('d.x', d.x, 'x', 1, 65535)}${num('d.y', d.y, 'y', 1, 65535)}${num('d.z', d.z, 'z', 0, 15)}</div><div class="chip-row"><button type="button" class="btn-chip" data-do="goal">Usar o ponto do editor de mapas</button></div>` : ''}${act === 'give' ? bag('give', d.items) : ''}
      ${act === 'window' ? `<label class="obj-f obj-wide"><span>Janela</span><select class="select" data-window>${Object.entries(st.d.windows).map(([k, l]) => `<option value="${esc(k)}"${k === d.window ? ' selected' : ''}>${esc(WINDOW[k] || k)} (como ${esc(l)})</option>`).join('')}</select></label>` : ''}
      <div class="chip-row"><button type="button" class="btn-chip" data-do="below">+ Resposta depois desta</button><button type="button" class="btn-chip" data-do="ask">+ Pergunta de sim ou não</button><button type="button" class="btn-chip" data-do="up">Subir</button><button type="button" class="btn-chip" data-do="del">Tirar</button></div>`;
    wire(el);
  }
  const WINDOW = { stash: 'Depósito de suprimentos', pocketboss: 'Chefes de bolso', banker: 'Banco', broker: 'Casas', services: 'Serviços' };
  function shop() {
    const side = (k, title) => `<div><h5>${title}</h5>${st.d[k].map((r, i) => `<div class="nm-item"><input class="input nm-label" aria-label="Nome na loja" data-label="${k}:${i}" value="${esc(r.name)}" maxlength="40" placeholder="nome em inglês"><input class="input" type="number" min="1" max="1000000000" aria-label="Preço" data-price="${k}:${i}" value="${r.price}"><button type="button" class="btn-chip" data-less="${k}:${i}" aria-label="Tirar">×</button></div>`).join('')}${finder(k)}</div>`;
    $('nm-shop').innerHTML = side('buy', 'Ele vende') + side('sell', 'Ele compra'); wire($('nm-shop'));
  }
  function who() {
    const w = st.who; $('nm-who').innerHTML = `<div class="obj-nums nm-row"><label class="obj-f"><span>Língua</span><select class="select" data-lang><option value="pt-BR"${w.lang === 'pt-BR' ? ' selected' : ''}>Português</option><option value="en"${w.lang === 'en' ? ' selected' : ''}>Inglês</option></select></label>${num('w.level', w.level, 'Nível', 1, 2500)}${num('w.gold', w.gold, 'Ouro', 0, 1000000000)}</div>
      <div class="chip-row"><label class="lf-bool"><input type="checkbox" data-fight${w.fight ? ' checked' : ''}> Em luta</label><button type="button" class="btn-chip" data-do="rich">Dar o que ele pede</button></div>`; wire($('nm-who'));
  }
  async function names() { // the names of the items the answers use
    const ids = new Set(); each((n) => { for (const r of [...(n.items || []), ...((n.does || {}).items || [])]) if (!st.names[r[0]]) ids.add(r[0]); });
    for (const id of ids) { const { data } = await B().api(`/api/items?q=${id}&limit=5`), it = (data.items || []).find((q) => q.id === id); if (it) st.names[id] = it.name; }
    if (ids.size) form();
  }

  // ---------------------------------------------------------------- the talk
  const say = (v) => { st.lines.push(v); ask(); };
  const bubble = (t) => esc(t).replace(/\{([^}]+)\}/g, (_m, w) => `<button type="button" class="nm-word" data-word="${w}">${w}</button>`);
  const EVENT = { took: (r) => `Entregou ${r.more} x ${esc(st.names[r.text] || r.text)}`, gave: (r) => `Recebeu ${r.more} x ${esc(st.names[r.text] || r.text)}`, paid: (r) => `Pagou ${B().fmtNum(Number(r.text))} de ouro`, travel: (r) => `Foi para ${esc(r.text)}`, heal: () => 'Vida cheia', window: () => 'Abriu a janela', shop: () => 'Abriu a loja', silent: () => 'Ele não responde a isso' };
  function chat() {
    const el = $('nm-chat'), o = st.out; if (!el || !o) return;
    el.innerHTML = o.talk.map((r) => (r.kind === 'player' ? `<p class="nm-me">${esc(r.text)}</p>` : r.kind === 'npc' ? `<p class="nm-npc">${bubble(r.text)}</p>` : `<p class="nm-did">${EVENT[r.kind](r)}</p>`)).join('') + `<p class="nm-did">Ouro: ${B().fmtNum(o.gold)}</p>`;
    el.scrollTop = el.scrollHeight; el.querySelectorAll('[data-word]').forEach((b) => { b.onclick = () => say(b.dataset.word); });
  }

  // ---------------------------------------------------------------- the server's answer
  const payload = () => { const { npc, look: l, walks, messages, buy, sell, words } = st.d; return { key: st.key, npc, look: l, walks, messages, buy, sell, words, who: st.who, lines: st.lines }; };
  const soon = () => { st.stale = true; $('nm-count').textContent = 'Conferindo.'; for (const k of ['save', 'try']) box().querySelector(`[data-do=${k}]`).disabled = true; clearTimeout(st.wait); st.wait = setTimeout(() => go(ask), 350); };
  async function ask() {
    st.stale = true; const mine = ++st.asked, { ok, data } = await B().api('/api/npcmaker/play', { method: 'POST', body: payload(), allowError: true });
    if (mine !== st.asked || !$('nm-count')) return; st.stale = false; if (ok) st.out = data; else st.out = { ...(st.out || { talk: [], gold: st.who.gold }), problems: [data.error], changed: [] }; show(); chat();
  }
  function show() {
    const o = st.out, el = $('nm-notes'); if (!el) return; const bad = !o || st.stale || o.problems.length > 0;
    for (const k of ['save', 'try']) box().querySelector(`[data-do=${k}]`).disabled = bad || !o.changed.length || !!st.job;
    $('nm-count').textContent = !o || st.stale ? 'Conferindo.' : o.problems.length ? `${o.problems.length} para resolver` : o.changed.length ? `${o.changed.length} ${o.changed.length === 1 ? 'arquivo muda' : 'arquivos mudam'}` : 'Nada mudou';
    el.innerHTML = o && o.problems.length ? `<div class="val-list">${o.problems.map((t) => `<div class="val-row err">✗ ${esc(t)}</div>`).join('')}</div>` : '';
  }
  async function follow(job, words) {
    st.job = job.id; show(); B().pollJobs();
    for (;;) {
      await new Promise((r) => setTimeout(r, 1000)); const { data: j } = await B().api(`/api/jobs/${st.job}`), out = $('nm-job'); if (!out) { st.job = null; return; }
      if (j.status === 'running' || j.status === 'queued') { out.innerHTML = `<p>${words}, ${Math.round(j.elapsed)} s. Prontos: ${(j.steps || []).length}.</p>`; continue; }
      st.job = null; const rows = (j.result && j.result.checks) || [], red = rows.filter((r) => r.status === 'failed');
      out.innerHTML = `<p class="${red.length || j.status === 'failed' ? 'lf-bad-t' : 'lf-ok-t'}">${red.length ? `${red.length} de ${rows.length} não passaram.` : `Tudo passou: ${rows.length}.`}</p>${red.map((r) => `<details open><summary>${esc(r.label)}</summary><pre class="diff-view">${esc(r.output)}</pre></details>`).join('')}`; show(); return;
    }
  }
  const spot = async () => { const p = window.ForgeEditor && await window.ForgeEditor.spot(); if (!p) throw new Error('Abra um mapa no editor de mapas e olhe para o lugar. Depois volte aqui.'); return { x: p.x, y: p.y, z: p.z }; };
  const redo = () => { tree(); form(); soon(); };
  async function store(body, done) {
    const { ok, data } = await B().api('/api/npcmaker/diff', { method: 'POST', body, allowError: true }); if (!ok) { B().toast(data.error, true); return; }
    B().openDiffModal(data, async () => { const res = await B().api('/api/npcmaker/save', { method: 'POST', body: { ...body, sha: data.sha }, allowError: true }); if (!res.ok) { B().toast(res.data.error, true); return; } B().closeModals(); await B().refreshAll(); await done(res.data); });
  }
  const doing = {
    add: () => { st.d.npc.nodes.push({ words: [], say: '' }); st.pick = [st.d.npc.nodes.length - 1]; redo(); }, reset: () => start(st.key, copy(st.was)), again: () => { st.lines = ['oi']; ask(); },
    below: () => { const n = at(st.pick); (n.nodes = n.nodes || []).push({ words: [], say: '' }); st.pick = [...st.pick, n.nodes.length - 1]; redo(); },
    ask: () => { const n = at(st.pick), w = st.d.words; n.nodes = [...(n.nodes || []), { words: ['yes', 'sim'], say: 'Very well.' }, { words: ['no', 'não'], say: 'As you wish.' }]; w['Very well.'] = w['Very well.'] || 'Muito bem.'; w['As you wish.'] = w['As you wish.'] || 'Como quiser.';
      if (n.say && !/\{yes\}/.test(n.say)) { const pt = w[n.say]; n.say += ' {yes} or {no}?'; if (pt && !w[n.say]) w[n.say] = `${pt} {sim} ou {não}?`; } redo(); },
    del: () => { siblings(st.pick).splice(st.pick[st.pick.length - 1], 1); const up = st.pick.slice(0, -1), over = at(up); if (over && !over.nodes.length) delete over.nodes; st.pick = up.length ? up : st.d.npc.nodes.length ? [0] : []; redo(); },
    up: () => { const l = siblings(st.pick), i = st.pick[st.pick.length - 1]; if (i) { l.splice(i - 1, 0, l.splice(i, 1)[0]); st.pick = [...st.pick.slice(0, -1), i - 1]; redo(); } },
    spot: async () => { st.d.npc.place = { ...(st.d.npc.place.map ? { map: st.d.npc.place.map } : {}), ...await spot() }; draw(); soon(); }, goal: async () => { Object.assign(at(st.pick).does, await spot()); redo(); },
    rich: () => { let gold = 0, level = 1; const items = {}; each((n) => { gold += n.gold || 0; level = Math.max(level, n.level || 1); for (const [id, k] of n.items || []) items[id] = (items[id] || 0) + k; }); Object.assign(st.who, { gold: Math.max(st.who.gold, gold), level: Math.max(st.who.level, level), items }); who(); ask(); },
    try: async () => follow((await B().api('/api/npcmaker/try', { method: 'POST', body: payload() })).data, 'Testando numa cópia'),
    save: () => store(payload(), async (r) => { B().toast('NPC gravado com backup. Desfazer volta atrás.'); await open(r.key); await follow((await B().api('/api/npcmaker/remake', { method: 'POST', body: {} })).data, 'Refazendo os roteiros dos bots'); }),
    drop: () => store({ key: st.key, delete: true }, async () => { B().toast('NPC apagado. Desfazer traz de volta.'); }),
  };
  /** a new English line keeps the Portuguese of the line it replaces until it gets its own */
  function english(k, v) { const n = at(st.pick), msg = k.startsWith('msg.') && k.slice(4), o = msg ? st.d.messages : n, f = msg || k, w = st.d.words; if (w[o[f]] && !w[v]) w[v] = w[o[f]]; o[f] = v; }
  function wire(el) {
    const every = (q, fn) => el.querySelectorAll(q).forEach(fn), list = (k) => (k === 'give' ? at(st.pick).does.items : k === 'items' ? at(st.pick).items : st.d[k]);
    every('[data-do]', (b) => { b.onclick = () => go(doing[b.dataset.do]); }); every('[data-node]', (b) => { b.onclick = () => { st.pick = b.dataset.node.split(',').map(Number); tree(); form(); }; });
    every('[data-n]', (i) => { i.oninput = () => { const v = i.value === '' ? null : Number(i.value), [g, k] = i.dataset.n.split('.'), o = { look: st.d.look, place: st.d.npc.place, n: at(st.pick), d: (at(st.pick) || {}).does, w: st.who }[g];
      const had = g === 'n' && !!(o.level || o.gold || o.items); if (v === null && g === 'n') delete o[k]; else o[k] = v || 0; if (g === 'look') look(); if (g === 'n' && had !== !!(o.level || o.gold || o.items)) { form(); const again = $('nm-form').querySelector(`[data-n="n.${k}"]`); again.focus(); } if (g === 'n') tree(); soon(); }; });
    every('[data-t]', (i) => { i.oninput = () => { const v = i.value, [lang, k] = i.dataset.t.split(':'); if (lang === 'name') st.d.npc.name = v; else if (lang === 'place.map') { if (v.trim()) st.d.npc.place.map = v.trim(); else delete st.d.npc.place.map; }
      else if (lang === 'en') { english(k, v); } else { const en = k.startsWith('msg.') ? st.d.messages[k.slice(4)] : at(st.pick)[k]; if (en) st.d.words[en] = v; } if (k === 'say') tree(); soon(); }; });
    every('[data-words]', (i) => { i.oninput = () => { at(st.pick).words = i.value.split(',').map((w) => w.trim().toLowerCase()).filter(Boolean); tree(); soon(); }; });
    every('[data-where]', (s) => { s.onchange = () => { const map = st.d.npc.place.map; st.d.npc.place = { ...(s.value === 'town' ? { town: 2 } : { x: 0, y: 0, z: 7 }), ...(map ? { map } : {}) }; draw(); soon(); }; });
    every('[data-walks]', (c) => { c.onchange = () => { st.d.walks = c.checked; soon(); }; }); every('[data-fight]', (c) => { c.onchange = () => { st.who.fight = c.checked; ask(); }; }); every('[data-lang]', (s) => { s.onchange = () => { st.who.lang = s.value; ask(); }; });
    every('[data-act]', (s) => { s.onchange = () => { const n = at(st.pick); if (!s.value) delete n.does; else n.does = { act: s.value, ...(s.value === 'travel' ? { x: 0, y: 0, z: 7 } : s.value === 'give' ? { items: [] } : s.value === 'window' ? { window: Object.keys(st.d.windows)[0] } : {}) }; redo(); }; });
    every('[data-window]', (s) => { s.onchange = () => { at(st.pick).does.window = s.value; soon(); }; });
    every('[data-many]', (i) => { i.oninput = () => { const [k, n] = i.dataset.many.split(':'); list(k)[n][1] = Number(i.value) || 0; soon(); }; }); every('[data-price]', (i) => { i.oninput = () => { const [k, n] = i.dataset.price.split(':'); list(k)[n].price = Number(i.value) || 0; soon(); }; });
    every('[data-label]', (i) => { i.oninput = () => { const [k, n] = i.dataset.label.split(':'); list(k)[n].name = i.value.trim(); soon(); }; });
    every('[data-less]', (b) => { b.onclick = () => { const [k, n] = b.dataset.less.split(':'); list(k).splice(Number(n), 1); if (k === 'items' && !list(k).length) delete at(st.pick).items; if (k === 'items' || k === 'give') redo(); else { shop(); soon(); } }; });
    every('[data-find]', (i) => { let wait = 0, asked = 0; const k = i.dataset.find, out = i.parentElement.querySelector('[data-found]'); i.oninput = () => { clearTimeout(wait); wait = setTimeout(() => go(async () => {
      const v = i.value.trim(), mine = ++asked; if (!v) { out.innerHTML = ''; return; } const { data } = await B().api(`/api/items?q=${encodeURIComponent(v)}&limit=12`); if (mine !== asked) return;
      out.innerHTML = (data.items || []).map((r) => `<button type="button" data-id="${r.id}" data-price-of="${r.price || 0}" data-name="${esc(r.name || '')}">${esc(r.name || 'sem nome')} <em>${r.id}</em></button>`).join('') || '<em>Nada com esse nome.</em>';
      out.querySelectorAll('button').forEach((b) => { b.onclick = () => { const id = Number(b.dataset.id), name = b.dataset.name, price = Number(b.dataset.priceOf) || 1; if (name) st.names[id] = name;
        if (k === 'items') { const n = at(st.pick); (n.items = n.items || []).push([id, 1]); redo(); } else if (k === 'give') { at(st.pick).does.items.push([id, 1]); redo(); } else { st.d[k].push({ id, name, price: k === 'buy' ? Math.max(1, price * 3) : price }); shop(); soon(); } }; }); }), 250); }; });
  }
  window.ForgeNpcMaker = { open, state: st };
  document.addEventListener('DOMContentLoaded', () => { $('btn-npc-new').addEventListener('click', () => go(() => open(''))); });
})();
