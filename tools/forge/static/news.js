/* Cinders Forge: the news for the players (O1092). What changed since the last note becomes a draft in both languages; the note is written
   side by side, checked by the game's own rules, kept as a draft only the team sees or published. */
(() => {
  'use strict';
  const B = () => window.ForgeBridge, M = () => window.ForgeMaker, $ = (id) => document.getElementById(id), esc = (s) => String(s === undefined || s === null ? '' : s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]), go = (fn) => M().go(fn), copy = (o) => JSON.parse(JSON.stringify(o));
  const WORD = { pt: 'Português', en: 'Inglês' }, HEAD_EN = { new: 'New', changes: 'Changes', fixes: 'Fixes', balance: 'Balance' }, TAG = { server: 'Servidor', client: 'Cliente', content: 'Conteúdo', website: 'Site' };
  const FACT = { zone: 'Caçada', monster: 'Monstro', boss: 'Chefe', spell: 'Magia', unique: 'Item único', npc: 'NPC', gone: 'Magia que saiu', health: 'Vida' };
  const st = { d: null, note: null, was: '', first: '', mat: null, from: '', side: 'preview', lang: 'pt', q: '', turn: 0, timer: 0, busy: false, res: null };
  const day = (s) => s.slice(0, 10).split('-').reverse().join('/') + (s.length > 10 ? `, nota ${s.slice(11)}` : ''), item = (pt, en, level) => ({ level: level || 1, pt: { lead: '', text: pt || '' }, en: { lead: '', text: en || '' } });
  const section = (k) => { let s = st.note.sections.find((x) => x.kind === k); if (!s) { s = { kind: k, items: [] }; st.note.sections.push(s); const o = Object.keys(st.d.kinds); st.note.sections.sort((a, b) => o.indexOf(a.kind) - o.indexOf(b.kind)); } return s; };
  const moved = () => Boolean(st.note) && JSON.stringify(st.note) !== st.first, body = () => ({ note: st.note, was: st.was });
  const leave = () => !moved() || window.confirm('Largar o que foi escrito nesta nota?');

  const me = window.ForgeBridge.page({ tab: 'news', dirty: () => moved(), loaded: () => st.d, reload: () => load() });
  async function activate() { if (me.fresh(st.d)) return; $('nw-body').innerHTML = '<p class="muted">Lendo as notas.</p>'; await load(); }
  /** the notes of the files; the open one is read again, or closed when it is gone */
  async function load() {
    clearTimeout(st.timer); st.turn += 1; const first = !st.d; st.d = await M().load('news'); if (first) st.from = st.d.last;
    const n = st.was && st.d.notes.find((x) => x.name === st.was && !x.why); st.note = null; if (n) pick(n); else { st.was = ''; draw(); }
  }
  const pick = (n) => open({ id: n.id, draft: n.draft, head: n.head, title: n.title, intro: n.intro, sections: n.sections }, n.name);
  function open(note, was) { st.note = copy(note); st.was = was; st.first = was ? JSON.stringify(st.note) : ''; st.res = null; draw(); check(); }

  function draw() {
    const rows = st.d.notes.map((n) => `<button type="button" class="nw-note ${n.name === st.was ? 'active' : ''}" data-note="${esc(n.name)}"><b>${esc(day(n.id))}</b>${n.draft ? '<i>rascunho</i>' : ''}<span>${esc(n.title.pt)}</span></button>`).join('');
    $('nw-body').innerHTML = `<div class="nw-start"><label>Mudanças depois de <input class="input" type="date" id="nw-from" value="${esc(st.from)}" max="${esc(st.d.today)}"></label><button type="button" class="btn btn-primary" data-do="draft">Montar rascunho</button><button type="button" class="btn btn-secondary" data-do="blank">Começar em branco</button></div>
      <div class="nw-three"><nav class="nw-notes" aria-label="Notas">${rows}</nav><div id="nw-edit"></div><aside class="sz-side" id="nw-side"></aside></div><div id="nw-job"></div>
      <div class="lf-bar"><span class="lf-count" id="nw-count"></span><button type="button" class="btn btn-secondary" data-do="try">Testar numa cópia</button><button type="button" class="btn btn-primary" data-do="save">Ver diferença e gravar</button></div>`;
    $('nw-body').querySelectorAll('[data-do]').forEach((b) => { b.onclick = () => go(doing[b.dataset.do]); });
    $('nw-from').onchange = (e) => { if (e.target.value) st.from = e.target.value; };
    $('nw-body').querySelectorAll('[data-note]').forEach((b) => { b.onclick = () => { const n = st.d.notes.find((x) => x.name === b.dataset.note); if (n.why) { B().toast(n.why, true); return; } if (leave()) pick(n); }; });
    edit(); side(); count();
  }

  // ---------------------------------------------------------------- the note, both languages side by side
  const area = (path, v, label, rows) => `<textarea class="input" rows="${rows}" data-at="${esc(path)}" aria-label="${label}" placeholder="${label}">${esc(v)}</textarea>`;
  function edit() {
    const el = $('nw-edit'), n = st.note;
    if (!n) { el.innerHTML = '<div class="nw-empty"><p>Monte um rascunho com o que mudou, ou abra uma nota da lista.</p></div>'; return; }
    const pair = (path, get, what, rows) => ['pt', 'en'].map((la) => area(`${path}.${la}`, get(la), `${what} em ${WORD[la].toLowerCase()}`, rows)).join('');
    el.innerHTML = `<div class="nw-meta"><label>Data <input class="input" id="nw-id" value="${esc(n.id)}" size="13"></label><label class="lf-bool"><input type="checkbox" id="nw-draft" ${n.draft ? 'checked' : ''}> Rascunho, só a equipe vê</label></div>
      <div class="nw-pair nw-langs"><span>Português</span><span>Inglês</span></div><div class="nw-pair">${pair('title', (la) => n.title[la], 'Título', 2)}</div>
      ${n.intro.map((p, i) => `<div class="nw-item"><div class="nw-pair">${pair(`intro.${i}`, (la) => p[la], 'Abertura', 3)}</div><div class="nw-tools"><button type="button" data-act="nointro" data-i="${i}" aria-label="Tirar este parágrafo">✕</button></div></div>`).join('')}
      <button type="button" class="btn-chip" data-act="intro">Mais um parágrafo de abertura</button>
      ${Object.entries(st.d.kinds).map(([k, name]) => { const s = n.sections.find((x) => x.kind === k), si = n.sections.indexOf(s); return `<section class="nw-sec"><h3>${name}</h3>${(s ? s.items : []).map((x, i) => `<div class="nw-item ${x.level === 2 ? 'nw-sub' : ''}"><div class="nw-pair">${['pt', 'en'].map((la) => `<div><input class="input nw-lead" data-at="sections.${si}.items.${i}.${la}.lead" value="${esc(x[la].lead)}" placeholder="Destaque" aria-label="Destaque em ${WORD[la].toLowerCase()}">${area(`sections.${si}.items.${i}.${la}.text`, x[la].text, `Texto em ${WORD[la].toLowerCase()}`, Math.min(9, Math.max(2, Math.ceil(x[la].text.length / 48))))}</div>`).join('')}</div>
        <div class="nw-tools"><button type="button" data-act="up" data-s="${si}" data-i="${i}" aria-label="Subir" ${i ? '' : 'disabled'}>▲</button><button type="button" data-act="down" data-s="${si}" data-i="${i}" aria-label="Descer" ${i < s.items.length - 1 ? '' : 'disabled'}>▼</button><select data-move="${si}.${i}" aria-label="Mudar de seção">${Object.entries(st.d.kinds).map(([q, t]) => `<option value="${q}" ${q === k ? 'selected' : ''}>${t}</option>`).join('')}</select><button type="button" data-act="cut" data-s="${si}" data-i="${i}" aria-label="Tirar este item">✕</button></div></div>`).join('')}<button type="button" class="btn-chip" data-act="add" data-k="${k}">Mais um item</button></section>`; }).join('')}`;
    el.querySelectorAll('[data-at]').forEach((t) => { t.oninput = () => { const way = t.dataset.at.split('.'), last = way.pop(); let o = n; for (const w of way) o = o[w]; o[last] = t.value; later(); }; });
    $('nw-id').onchange = (e) => { n.id = e.target.value.trim(); later(); }; $('nw-draft').onchange = (e) => { n.draft = e.target.checked; later(); };
    el.querySelectorAll('[data-move]').forEach((s) => { s.onchange = () => { const [a, i] = s.dataset.move.split('.').map(Number), [x] = n.sections[a].items.splice(i, 1); section(s.value).items.push(x); edit(); later(); }; });
    el.querySelectorAll('[data-act]').forEach((b) => { b.onclick = () => {
      const i = Number(b.dataset.i), s = b.dataset.s === undefined ? null : n.sections[Number(b.dataset.s)], a = b.dataset.act;
      if (a === 'intro') n.intro.push({ pt: '', en: '' }); else if (a === 'nointro') n.intro.splice(i, 1); else if (a === 'add') section(b.dataset.k).items.push(item()); else if (a === 'cut') s.items.splice(i, 1);
      else { const j = i + (a === 'up' ? -1 : 1); [s.items[i], s.items[j]] = [s.items[j], s.items[i]]; }
      edit(); later();
    }; });
  }

  // ---------------------------------------------------------------- beside it: how it reads, and what changed
  function side() {
    const el = $('nw-side'); if (!st.note) { el.innerHTML = ''; return; }
    el.innerHTML = `<div class="chip-row">${[['preview', 'No jogo'], ['facts', 'Conteúdo novo'], ['changes', 'Mudanças']].map(([k, t]) => `<button type="button" class="btn-chip ${st.side === k ? 'active' : ''}" data-side="${k}" aria-pressed="${st.side === k}">${t}</button>`).join('')}</div><div id="nw-rules"></div><div id="nw-pane"></div>`;
    el.querySelectorAll('[data-side]').forEach((b) => { b.onclick = () => { st.side = b.dataset.side; side(); }; });
    rules(); pane();
  }
  function rules() { const el = $('nw-rules'), r = st.res; if (el) el.innerHTML = r ? [...r.problems.map((t) => ['err', t]), ...r.warnings.map((t) => ['warn', t])].slice(0, 12).map(([c, t]) => `<div class="val-row ${c}">${esc(t)}</div>`).join('') : ''; }
  function pane() {
    const el = $('nw-pane'), n = st.note, la = st.lang; if (!el) return;
    if (st.side === 'preview') {
      el.innerHTML = `<div class="nw-game"><div class="chip-row">${['pt', 'en'].map((x) => `<button type="button" class="btn-chip ${x === la ? 'active' : ''}" data-lang="${x}">${WORD[x]}</button>`).join('')}</div><h4>${esc(n.title[la] || 'Sem título')}</h4><small>${esc(n.id)}</small>${n.intro.map((p) => `<p>${esc(p[la])}</p>`).join('')}
        ${n.sections.filter((s) => s.items.length).map((s) => `<h5 class="nw-${s.kind}">${la === 'pt' ? st.d.kinds[s.kind] : HEAD_EN[s.kind]}</h5><ul>${s.items.map((x) => `<li class="${x.level === 2 ? 'nw-sub' : ''}">${x[la].lead ? `<b>${esc(x[la].lead)}${/[.!?:,]$/.test(x[la].lead) || !/^[A-ZÀ-Ú]/.test(x[la].text) ? '' : '.'}</b> ` : ''}${esc(x[la].text)}</li>`).join('')}</ul>`).join('')}</div>`;
      el.querySelectorAll('[data-lang]').forEach((b) => { b.onclick = () => { st.lang = b.dataset.lang; pane(); }; }); return;
    }
    if (!st.mat) { el.innerHTML = '<p class="muted">Monte um rascunho para ver o que mudou. A nota aberta fica como está.</p><button type="button" class="btn btn-secondary" id="nw-look">Ver o que mudou</button>'; $('nw-look').onclick = () => go(async () => { st.mat = await M().must('news', 'draft', { since: st.from, id: st.note.id }); pane(); }); return; }
    const q = st.q.toLowerCase(), facts = st.side === 'facts', all = (facts ? st.mat.facts : st.mat.changes).filter((x) => !q || JSON.stringify(x).toLowerCase().includes(q));
    el.innerHTML = `<p class="muted">Depois de ${esc(day(st.from))}.${st.mat.whole ? '' : ' Esta cópia do git não vai até essa data, então a lista começa depois.'} Um clique põe na nota.${facts ? ' Confira se o conteúdo já está ligado no servidor.' : ' Escreva para o jogador e complete a outra língua.'}</p><input class="input" type="search" id="nw-q" placeholder="Buscar" aria-label="Buscar mudança" value="${esc(st.q)}">
      <div class="nw-mat">${all.slice(0, 120).map((x, i) => `<button type="button" data-put="${i}">${facts ? `<i>${FACT[x.kind]}</i><b>${esc(x.pt)}</b><span>${x.kind === 'health' ? `${x.old} para ${x.new}` : x.level ? `nível ${x.level}${x.to ? ` a ${x.to}` : ''}` : ''}</span>` : `<i>${esc(day(x.date))} ${x.tags.map((t) => esc(TAG[t] || t)).join(', ')}</i><b>${esc(x.text)}</b><span>${esc(x.body)}</span>`}</button>`).join('') || '<p class="muted">Nada aqui.</p>'}</div>${all.length > 120 ? `<p class="muted">Mostrando 120 de ${all.length}. Use a busca.</p>` : ''}`;
    $('nw-q').oninput = (e) => { st.q = e.target.value; const at = e.target.selectionStart; pane(); $('nw-q').focus(); $('nw-q').setSelectionRange(at, at); };
    el.querySelectorAll('[data-put]').forEach((b) => { b.onclick = () => {
      const x = all[Number(b.dataset.put)], lv = (w, to) => (x.level ? ` (${w} ${x.level}${x.to ? ` ${to} ${x.to}` : ''})` : '');
      if (!facts) section(/^(fix|corrig)/i.test(x.text) ? 'fixes' : 'changes').items.push(/[ãçõáéíóú]|\b(de|do|da|os|as|com)\b/i.test(x.text) ? item(x.text, '') : item('', x.text));
      else if (x.kind === 'health') section('balance').items.push(item(`${x.pt}: a vida vai de ${x.old.toLocaleString('pt-BR')} para ${x.new.toLocaleString('pt-BR')}.`, `${x.en}: health goes from ${x.old.toLocaleString('en')} to ${x.new.toLocaleString('en')}.`));
      else if (x.kind === 'gone') section('changes').items.push(item(`A magia ${x.pt} saiu.`, `The spell ${x.en} is gone.`));
      else { const it = item(); it.pt.lead = x.pt + lv('nível', 'a'); it.en.lead = x.en + lv('level', 'to'); section('new').items.push(it); }
      b.classList.add('on'); edit(); later();
    }; });
  }

  // ---------------------------------------------------------------- the rules answer while one writes
  function later() { count(); if (st.side === 'preview') pane(); clearTimeout(st.timer); st.timer = setTimeout(() => go(check), 350); }
  async function check() { const t = ++st.turn, { ok, data } = await M().post('news', 'play', body()); if (t !== st.turn || !st.note) return; st.res = ok ? data : { problems: [data.error], warnings: [], changed: true }; rules(); count(); }
  function count() {
    if (!$('nw-count')) return; const bad = st.res ? st.res.problems.length : 0;
    $('nw-count').textContent = !st.note ? 'Nenhuma nota aberta' : !moved() ? 'Nada mudou' : bad ? `${bad} ${bad === 1 ? 'coisa' : 'coisas'} para corrigir` : 'Pronta para gravar';
    for (const k of ['try', 'save']) $('nw-body').querySelector(`.lf-bar [data-do="${k}"]`).disabled = !st.note || st.busy || bad > 0 || !moved();
  }
  const work = async (fn) => { st.busy = true; count(); try { await fn(); } finally { st.busy = false; count(); } };
  const doing = {
    draft: async () => { if (!leave()) return; const from = st.from, d = await M().must('news', 'draft', { since: from, id: free(st.d.today) }); st.mat = d; st.side = 'preview'; open(d.note, ''); B().toast(`${d.facts.length} novidades no conteúdo e ${d.changes.length} mudanças desde ${day(from)}.`); },
    blank: () => { if (leave()) open({ id: free(st.d.today), draft: true, head: ['Kind: news'], title: { pt: '', en: '' }, intro: [{ pt: '', en: '' }], sections: [{ kind: 'new', items: [item()] }] }, ''); },
    try: () => work(async () => { await M().follow(await M().must('news', 'try', body()), $('nw-job'), 'Testando a nota numa cópia'); }),
    save: () => M().save('news', body(), async () => {
      const name = (st.note.draft ? '_' : '') + st.note.id; st.d = await M().load('news'); const n = st.d.notes.find((x) => x.name === name); st.was = name; st.note = copy({ id: n.id, draft: n.draft, head: n.head, title: n.title, intro: n.intro, sections: n.sections }); st.first = JSON.stringify(st.note); draw(); await check();
      await work(async () => { await M().follow(await M().must('news', 'remake', {}), $('nw-job'), 'Refazendo as novidades do site'); });
    }),
  };
  /** the first free name of a day */
  function free(id) { let n = 1, out = id; while (st.d.notes.some((x) => x.id === out)) { n += 1; out = `${id}-${n}`; } return out; }
  window.ForgeNews = { activate };
})();
