/* Cinders Forge: visual history (O1154). A content file as it was beside what it is now, cut into named parts; the marked ones go back through
   the same difference, backup and undo as every save. */
(() => {
  'use strict';
  const B = () => window.ForgeBridge, M = () => window.ForgeMaker, $ = (id) => document.getElementById(id), esc = (s) => B().esc(String(s === undefined || s === null ? '' : s)), nf = (n) => Number(n).toLocaleString('pt-BR');
  const st = { d: null, area: '', text: '', found: null, f: null, pick: new Set(), open: new Set(), wait: null, turn: 0, out: '' };
  const KIND = { new: 'Entrou', changed: 'Mudou', removed: 'Saiu' }, when = (t) => new Date(t * 1000).toLocaleString('pt-BR', { day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit' });
  const go = (fn) => M().go(fn), ask = (act, body) => M().must('history', act, body);

  window.ForgeBridge.page({ tab: 'history', loaded: () => st.d, reload: () => activate() });
  async function activate() { const d = await M().load('history'); st.d = d; list(); if (st.f) await open(st.f.path); else file(); }
  async function show(path, before) { B().switchTab('history'); await open(path, before); }

  const fits = (f) => !st.area || f.area === st.area;
  const row = (f, sha) => `<button type="button" class="hy-row${st.f && st.f.path === f.path ? ' on' : ''}" data-path="${esc(f.path)}" data-sha="${sha || ''}" title="${esc(f.path)}"><span>${esc(f.name)}</span>${f.kind === 'changed' ? '' : `<em>${KIND[f.kind] || ''}</em>`}</button>`;
  function list() {
    const el = $('hy-list'), d = st.d;
    el.innerHTML = `<input id="hy-find" class="input" type="search" placeholder="Buscar pelo nome do arquivo" aria-label="Buscar pelo nome do arquivo" value="${esc(st.text)}">
      <div class="chip-row">${[['', 'Tudo'], ...d.areas].map(([k, t]) => `<button type="button" class="btn-chip${st.area === k ? ' active' : ''}" data-area="${k}">${esc(t)}</button>`).join('')}</div><div id="hy-rows"></div>`;
    $('hy-find').oninput = (e) => { st.text = e.target.value; clearTimeout(st.wait); st.wait = setTimeout(() => go(async () => { const turn = ++st.turn, r = st.text.trim() ? (await ask('find', { text: st.text })).files : null; if (turn === st.turn) { st.found = r; rows(); } }), 250); };
    el.querySelectorAll('[data-area]').forEach((b) => { b.onclick = () => { st.area = b.dataset.area; list(); }; }); rows();
  }
  function rows() {
    const d = st.d, el = $('hy-rows'), some = (files, sha) => files.filter(fits).map((f) => row(f, sha)).join('');
    if (st.found) el.innerHTML = some(st.found) || '<p class="muted">Nenhum arquivo com este nome.</p>';
    else {
      const mine = some(d.mine);
      el.innerHTML = `${mine ? `<h2>Ainda não publicado</h2>${mine}` : ''}${d.log.map((c) => { const s = some(c.files, c.sha); return s ? `<h2 title="${esc(c.what)}">${esc(c.what)}</h2><p class="muted">${when(c.at)}${c.more ? `, e mais ${nf(c.more)} arquivos` : ''}</p>${s}` : ''; }).join('')}${d.end ? '' : '<button type="button" id="hy-more" class="btn btn-secondary btn-sm">Ver mais antigos</button>'}`;
      if ($('hy-more')) $('hy-more').onclick = () => go(async () => { const r = await ask('recent', { skip: d.skip }); d.log.push(...r.log); d.skip = r.skip; d.end = r.end; rows(); });
    }
    el.querySelectorAll('[data-path]').forEach((b) => { b.onclick = () => go(() => open(b.dataset.path, b.dataset.sha)); });
  }

  async function open(path, before) {
    let f; try { f = await ask('versions', { path, before: before || '' }); } catch (e) { st.f = null; file(); throw e; }
    st.f = f; st.pick = new Set(); st.open = new Set(); st.out = ''; rows(); file();
  }
  async function from(id) { const f = st.f; f.at = id; f.compare = await ask('compare', { path: f.path, from: id }); st.pick = new Set(); st.open = new Set(); st.out = ''; file(); }

  /** both texts with what differs marked, word by word */
  function words(a, b) {
    const cut = (s) => s.match(/\s+|[\wÀ-ÿ']+|[^\s\wÀ-ÿ]/g) || [], x = cut(a), y = cut(b); if (x.length * y.length > 400000 || !a || !b) return [esc(a), esc(b)];
    const t = Array.from({ length: x.length + 1 }, () => new Uint32Array(y.length + 1)); for (let i = x.length - 1; i >= 0; i -= 1) for (let j = y.length - 1; j >= 0; j -= 1) t[i][j] = x[i] === y[j] ? t[i + 1][j + 1] + 1 : Math.max(t[i + 1][j], t[i][j + 1]);
    const l = [], r = [], put = (o, s, m) => { const q = o[o.length - 1]; if (q && q[1] === m) q[0] += s; else o.push([s, m]); }; let i = 0, j = 0;
    while (i < x.length || j < y.length) { if (i < x.length && j < y.length && x[i] === y[j]) { put(l, x[i], 0); put(r, y[j], 0); i += 1; j += 1; } else if (j >= y.length || (i < x.length && t[i + 1][j] >= t[i][j + 1])) { put(l, x[i], 1); i += 1; } else { put(r, y[j], 1); j += 1; } }
    return [l, r].map((o) => o.map(([s, m]) => (m ? `<mark>${esc(s)}</mark>` : esc(s))).join(''));
  }
  const less = (s) => { const q = s.replace(/\n$/, '').split('\n'), k = Math.min(...q.filter((t) => t.trim()).map((t) => t.length - t.trimStart().length)); return q.map((t) => t.slice(Number.isFinite(k) ? k : 0)).join('\n'); };
  const look = (n, t) => (n ? `<figure><img alt="${t}" src="/api/sprite/outfit?look=${n}&dir=s&phase=0"><figcaption>${t}: ${n}</figcaption></figure>` : '');
  function part(p, i) {
    const wide = p.fields.length ? `<table class="hy-fields"><thead><tr><th>Campo</th><th>Antes</th><th>Agora</th></tr></thead><tbody>${p.fields.map(([k, a, b]) => `<tr><td>${esc(k)}</td><td>${esc(a)}</td><td>${esc(b)}</td></tr>`).join('')}</tbody></table>`
      : (() => { const [a, b] = words(less(p.old), less(p.new)); return `<div class="hy-two">${p.old ? `<div><b>Antes</b><pre>${a}</pre></div>` : ''}${p.new ? `<div><b>Agora</b><pre>${b}</pre></div>` : ''}</div>`; })();
    const names = Object.entries(p.items).map(([id, n]) => `${esc(n)} (${id})`).join(', ');
    return `<div class="hy-part${st.pick.has(i) ? ' on' : ''}"><label><input type="checkbox" data-pick="${i}"${st.pick.has(i) ? ' checked' : ''}><b>${esc(p.where.join(' > ')) || 'Começo do arquivo'}</b><span class="muted">${KIND[p.kind]}, linha ${nf(p.line)}</span></label>
      ${p.looks ? `<div class="hy-looks">${look(p.looks[0], 'Antes')}${look(p.looks[1], 'Agora')}</div>` : ''}${wide}${names ? `<p class="muted">${names}</p>` : ''}</div>`;
  }
  function file() {
    const el = $('hy-file'), f = st.f;
    if (!f) { el.innerHTML = '<p class="muted">Escolha um arquivo ao lado. Ele abre com o que mudou desde a versão anterior.</p>'; return; }
    const c = f.compare, src = (v) => `/api/history/file?path=${encodeURIComponent(f.path)}&v=${encodeURIComponent(v)}&m=${c.mark.slice(0, 8)}`, whole = f.form !== 'text' || c.whole || !f.here, free = !c.made && c.had && !c.same, n = st.pick.size;
    const media = (v, t, there) => `<figure><figcaption>${t}</figcaption>${there ? (f.form === 'picture' ? `<img alt="${t}" src="${src(v)}">` : `<audio controls preload="none" src="${src(v)}"></audio>`) : '<p class="muted">O arquivo não existia.</p>'}</figure>`;
    el.innerHTML = `<h2 class="hy-name">${esc(f.name)}</h2><p class="muted hy-path">${esc(f.path)}</p>
      <label class="field"><span>Comparar com</span><select id="hy-at" class="select">${f.versions.map((v) => `<option value="${esc(v.id)}"${v.id === f.at ? ' selected' : ''}>${when(v.at)}, ${v.kind === 'save' ? 'antes de uma gravação da Forge' : esc(v.what)}</option>`).join('')}</select></label>
      ${c.same ? (f.versions.length === 1 ? '<p>O arquivo não mudou desde que entrou no jogo.</p>' : '<p>Esta versão é igual ao arquivo de agora.</p>') : ''}${c.made ? '<div class="val-row warn">! Este arquivo é feito por um gerador. Para voltar, volte o arquivo de onde ele sai.</div>' : ''}${c.had ? '' : '<div class="val-row warn">! O arquivo ainda não existia nesta versão.</div>'}${f.here ? '' : '<div class="val-row warn">! O arquivo não existe mais. Dá para trazer ele de volta inteiro.</div>'}${c.whole ? `<div class="val-row warn">! ${esc(c.whole)}</div>` : ''}
      ${f.form !== 'text' && !c.same ? `<div class="hy-media">${media(f.at, 'Antes', c.had)}${media('now', 'Agora', f.here)}</div>` : ''}
      ${c.parts.length ? `<p>${c.parts.length + c.more === 1 ? 'Uma parte mudou.' : `${nf(c.parts.length + c.more)} partes mudaram.`}${free ? ' Marque o que deve voltar.' : ''}</p>${c.parts.map(part).join('')}` : ''}${c.more ? `<p class="muted">E mais ${nf(c.more)} partes. Escolha uma versão mais nova para ver menos.</p>` : ''}
      ${free ? `<div class="hy-bar">${whole ? '' : `<button type="button" class="btn btn-secondary" data-do="try" ${n ? '' : 'disabled'}>Testar numa cópia</button><button type="button" class="btn btn-primary" data-do="save" ${n ? '' : 'disabled'}>${n === 1 ? 'Voltar a parte marcada' : n ? `Voltar ${n} partes` : 'Voltar as marcadas'}</button>`}<button type="button" class="btn ${whole ? 'btn-primary' : 'btn-ghost'}" data-do="all">Voltar o arquivo inteiro</button></div>` : ''}<div id="hy-out"></div>`;
    $('hy-at').onchange = (e) => go(() => from(e.target.value));
    if (!free) el.querySelectorAll('[data-pick]').forEach((i) => { i.closest('label').classList.add('off'); i.remove(); });
    el.querySelectorAll('[data-pick]').forEach((i) => { i.onchange = () => { const k = Number(i.dataset.pick); if (i.checked) st.pick.add(k); else st.pick.delete(k); const at = el.closest('.view-single').scrollTop; file(); el.closest('.view-single').scrollTop = at; const q = el.querySelector(`[data-pick="${k}"]`); if (q) q.focus({ preventScroll: true }); }; });
    const body = (all) => ({ path: f.path, from: f.at, mark: c.mark, ...(all ? { all: true } : { parts: [...st.pick] }) }), save = (all) => M().save('history', body(all), async () => { st.d = await M().load('history'); list(); await open(f.path); await B().filesChanged(); });
    const DO = { save: () => save(false), all: () => save(true), try: async () => M().follow(await ask('try', body(false)), $('hy-out'), 'Testando numa cópia') };
    el.querySelectorAll('[data-do]').forEach((b) => { b.onclick = () => go(DO[b.dataset.do]); });
  }
  window.ForgeHistory = { activate, show };
})();
