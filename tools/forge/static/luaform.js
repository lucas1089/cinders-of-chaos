/* Cinders Forge: a Lua data file as a form (O1073). The server sends the file as a tree of values with their places; the page sends back
   only places and plain values. Used by the configs and by the quest editor. */
(() => {
  'use strict';
  const B = () => window.ForgeBridge, esc = (s) => B().esc(String(s === undefined || s === null ? '' : s));
  const SCALAR = new Set(['num', 'sum', 'str', 'bool', 'ref']);
  const simple = (n) => SCALAR.has(n.t) || n.t === 'nil' || (n.t === 'code' && n.v.length < 60);
  let spoken = {}; // key -> its name in plain words, set by the form that is drawn (the quest editor)
  const label = (k) => { const q = k.replace(/^[A-Z]\w{0,2}\./, ''); return spoken[q] ? `<span class="lf-said" title="${esc(q)}">${esc(spoken[q])}</span>` : esc(q); };
  const plain = (k) => esc(spoken[k.replace(/^[A-Z]\w{0,2}\./, '')] || k.replace(/^[A-Z]\w{0,2}\./, ''));

  /** one open file: its tree, what the owner changed and the buttons' work */
  class Doc {
    constructor(data) { this.take(data); }
    take(data) { this.data = data; this.name = data.name; this.sha = data.sha; this.set = new Map(); this.marks = new Map(); this.added = []; this.by = new Map(); const go = (n) => { this.by.set(n.at || '', n); (n.items || []).forEach((c) => { c.up = n.at || ''; go(c); }); }; go(data.tree); }
    get dirty() { return this.set.size + this.marks.size + this.added.length; }
    put(at, value) { const n = this.by.get(at); if (n.t !== 'bool' && n.t !== 'str' ? String(n.v) === String(value) : n.v === value) this.set.delete(at); else this.set.set(at, value); }
    value(n) { return this.set.has(n.at) ? this.set.get(n.at) : n.v; }
    mark(at, op) { if (this.marks.get(at) === op) this.marks.delete(at); else this.marks.set(at, op); }
    edits() {
      const gone = [...this.marks].filter(([, op]) => op === 'del').map(([at]) => at), inside = (at) => gone.some((g) => at === g || at.startsWith(g + '/'));
      return [...[...this.set].filter(([at]) => !inside(at)).map(([at, value]) => ({ at, value })), ...[...this.marks].filter(([at, op]) => op === 'del' ? !gone.some((g) => at !== g && at.startsWith(g + '/')) : !inside(at)).map(([at, op]) => ({ at, op })), ...this.added.filter((e) => !inside(e.at))];
    }
    call(what) { return B().api(`/api/configs/${what}`, { method: 'POST', body: { name: this.name, sha: this.sha, edits: this.edits() }, allowError: true }).then(({ ok, data }) => { if (!ok || data.ok === false) throw new Error(data.error || 'Não deu certo.'); return data; }); }
  }
  const open = async (name) => { const { ok, data } = await B().api(`/api/configs/tree?name=${encodeURIComponent(name)}`, { allowError: true }); if (!ok) throw new Error(data.error || 'O arquivo não abriu.'); return new Doc(data); };

  // ---------------------------------------------------------------- fields
  function input(doc, n) {
    const v = doc.value(n), on = doc.set.has(n.at) ? ' lf-new' : '';
    if (n.t === 'bool') return `<label class="lf-bool${on}"><input type="checkbox" data-at="${n.at}"${v ? ' checked' : ''}> ${v ? 'ligado' : 'desligado'}</label>`;
    if (n.t === 'num' || n.t === 'sum' || n.t === 'ref') return `<input class="input lf-num mono${on}"${n.t === 'ref' ? ' list="lf-names" title="Um número, ou um nome dado no começo do arquivo"' : ''} data-at="${n.at}" value="${esc(v)}" inputmode="decimal" autocomplete="off" aria-label="${plain(n.k)}">`;
    if (n.t === 'str') return String(v).length > 70 || String(v).includes('\n') ? `<textarea class="input lf-text${on}" data-at="${n.at}" rows="${Math.min(6, Math.ceil(String(v).length / 80) + 1)}" aria-label="${plain(n.k)}">${esc(v)}</textarea>` : `<input class="input lf-str${on}" data-at="${n.at}" value="${esc(v)}" autocomplete="off" aria-label="${plain(n.k)}">`;
    return `<code class="lf-code" title="Código: mude no arquivo, linha ${n.line}">${esc(n.t === 'nil' ? 'nil' : n.v)}</code>`;
  }
  /** what a row calls itself: its pt-BR title, name or key */
  function nameOf(n) {
    for (const k of ['title', 'name', 'label', 'key', 'id', 'kind', 'c']) { const c = (n.items || []).find((q) => q.n && q.k === k); if (!c) continue; if (c.t === 'str') return c.v; const pt = c.t === 'call' ? c.items[1] || c.items[0] : (c.items || []).find((q) => q.k === 'pt') || (c.items || [])[0]; if (pt && pt.t === 'str') return pt.v; }
    return '';
  }
  const words = (n) => (n.c ? `<small class="muted lf-words">${esc(n.c)}</small>` : '');
  /** a list whose rows have the same few plain fields shows as a table */
  function columns(n) {
    if (n.items.length < 2 || n.items.some((r) => r.n || r.t !== 'table' || !r.items.length || r.items.length > 9 || !r.items.every(simple))) return null;
    const keys = []; for (const r of n.items) for (const c of r.items) if (!keys.includes(c.k)) keys.push(c.k);
    return keys.length <= 9 ? keys : null;
  }
  const rowTools = (doc, n) => (n.n ? '' : `<span class="lf-tools"><button class="btn-chip${doc.marks.get(n.at) === 'copy' ? ' active' : ''}" type="button" data-mark="copy" data-to="${n.at}" title="Uma cópia desta linha entra logo abaixo">Copiar</button><button class="btn-chip${doc.marks.get(n.at) === 'del' ? ' active' : ''}" type="button" data-mark="del" data-to="${n.at}">Tirar</button></span>`);
  const count = (n) => { let c = 0; const go = (q) => { if (SCALAR.has(q.t)) c++; (q.items || []).forEach(go); }; go(n); return c; };
  function field(doc, n, deep) {
    const cls = doc.marks.get(n.at) === 'del' ? ' lf-gone' : '';
    if (simple(n) || n.t === 'code') return `<div class="lf-row${cls}"><span class="lf-key mono" title="Linha ${n.line}">${n.n ? label(n.k) : '#' + esc(n.k)}</span><span class="lf-val">${input(doc, n)}${words(n)}</span>${rowTools(doc, n)}</div>`;
    const kids = n.items || [];
    if (n.t === 'table' && kids.length && kids.length <= 12 && kids.every((c) => !c.n && simple(c))) return `<div class="lf-row${cls}"><span class="lf-key mono" title="Linha ${n.line}">${n.n ? label(n.k) : '#' + esc(n.k)}</span><span class="lf-val lf-line">${kids.map((c) => input(doc, c)).join('')}${words(n)}</span>${rowTools(doc, n)}</div>`;
    if (!kids.length) return `<div class="lf-row"><span class="lf-key mono">${label(n.k)}</span><span class="lf-val muted">vazio${words(n)}</span></div>`;
    const open = deep === 0 || doc.shown.has(n.at), of = nameOf(n);
    return `<details class="lf-group${cls}" data-group="${n.at}"${open ? ' open' : ''}><summary><span class="mono">${n.n ? label(n.k) : '#' + esc(n.k)}</span>${of ? ` <b>${esc(of)}</b>` : ''} <span class="badge mono">${count(n)}</span>${n.f ? ` <span class="muted mono">${esc(n.f)}()</span>` : ''}${rowTools(doc, n)}${words(n)}</summary><div class="lf-body">${open ? body(doc, n) : ''}</div></details>`;
  }
  function body(doc, n) {
    const cols = columns(n);
    if (cols) return `<div class="lf-scroll"><table class="data-table lf-table"><thead><tr><th>#</th>${cols.map((k) => `<th class="mono">${esc(k)}</th>`).join('')}<th></th></tr></thead><tbody>${n.items.slice(0, 400).map((r) => `<tr class="${doc.marks.get(r.at) === 'del' ? 'lf-gone' : ''}"><td class="mono muted">${esc(r.k)}</td>${cols.map((k) => { const c = r.items.find((q) => q.k === k); return `<td>${c ? input(doc, c) : ''}</td>`; }).join('')}<td>${rowTools(doc, r)}</td></tr>`).join('')}</tbody></table></div>${n.items.length > 400 ? `<p class="muted">Mais ${n.items.length - 400} linhas: use a busca.</p>` : ''}`;
    return n.items.map((c) => field(doc, c, 1)).join('');
  }
  /** the values that answer a search, with their way */
  function found(doc, q) {
    const out = [], go = (n, way) => { for (const c of n.items || []) { const of = c.n || !c.items ? '' : nameOf(c), here = c === main(doc) ? way : [...way, c.n ? c.k.replace(/^[A-Z]\w{0,2}\./, '') : of || '#' + c.k]; if (simple(c)) { if (`${here.join('.')} ${c.c || ''} ${c.v === undefined ? '' : c.v}`.toLowerCase().includes(q)) out.push([here, c]); } else go(c, here); } };
    go(doc.data.tree, []); return out;
  }

  /** shows `nodes` (or the search's answers) of a doc in `el` and keeps the changes in the doc */
  function draw(el, doc, o) {
    spoken = (o && o.words) || {};
    doc.shown = doc.shown || new Set(); const q = ((o && o.q) || '').trim().toLowerCase(), nodes = (o && o.nodes) || top(doc);
    if (q) { const hits = found(doc, q); el.innerHTML = hits.slice(0, 300).map(([way, n]) => `<div class="lf-row"><span class="lf-key mono" title="Linha ${n.line}">${esc(way.join(' › '))}</span><span class="lf-val">${input(doc, n)}${words(n)}</span></div>`).join('') + (hits.length > 300 ? `<p class="muted">Mais ${hits.length - 300} valores. Escreva mais.</p>` : hits.length ? '' : '<p class="muted">Nada com essas palavras.</p>'); }
    else el.innerHTML = nodes.map((n) => field(doc, n, (o && o.open) ? 0 : 1)).join('') || '<p class="muted">Este arquivo só tem código.</p>';
    const said = () => { if (o && o.onChange) o.onChange(); };
    el.oninput = (e) => { // no change event: it would redraw the bar under the pressed mouse
      const t = e.target, at = t.dataset && t.dataset.at; if (at === undefined) return; const n = doc.by.get(at);
      doc.put(at, n.t === 'bool' ? t.checked : t.value); const box = n.t === 'bool' ? t.parentElement : t; box.classList.toggle('lf-new', doc.set.has(at)); if (n.t === 'bool') box.lastChild.textContent = t.checked ? ' ligado' : ' desligado';
      t.classList.toggle('lf-bad', n.t === 'num' && !/^-?(0x[0-9a-f]+|\d+([.,]\d*)?|[.,]\d+)(e[+-]?\d+)?$/i.test(t.value.trim())); said();
    };
    el.onclick = (e) => { const b = e.target.closest('[data-mark]'); if (!b) return; e.preventDefault(); doc.mark(b.dataset.to, b.dataset.mark); draw(el, doc, o); said(); };
    el.ontoggle = null; el.querySelectorAll('details[data-group]').forEach(watch);
    function watch(d) { d.addEventListener('toggle', () => { const at = d.dataset.group; if (d.open) doc.shown.add(at); else doc.shown.delete(at); const inner = d.lastElementChild; if (d.open && !inner.innerHTML) { inner.innerHTML = body(doc, doc.by.get(at)); inner.querySelectorAll('details[data-group]').forEach(watch); } }); }
  }
  /** what a file shows first: the fields of its one table, and the named values around it */
  const main = (doc) => { const all = doc.data.tree.items, back = all.find((n) => n.k === 'return'); return back && back.t === 'table' ? back : back && all.find((n) => n.t === 'table' && n.items.length && n.k === back.v); };
  function top(doc) {
    const all = doc.data.tree.items, one = main(doc), loose = all.filter((n) => n !== one && !(n.k === 'return') && !(n.t === 'table' && !n.items.length) && n.t !== 'code');
    return [...(one ? one.items : []), ...loose];
  }

  // ---------------------------------------------------------------- the bar under a form
  const KIND = { teste: 'teste', modelo: 'modelo de equilíbrio', gerado: 'arquivo gerado', checagem: 'checagem' }, ST = { passed: ['ok', 'passou'], failed: ['bad', 'falhou'], skipped: ['', 'não contou'], canceled: ['', 'cancelado'] };
  const bar = (doc) => `<div class="lf-bar"><span class="lf-count">${doc.dirty ? `${doc.dirty} ${doc.dirty === 1 ? 'mudança' : 'mudanças'}` : 'Nada mudou'}</span><button class="btn btn-secondary btn-sm" type="button" data-lf="diff"${doc.dirty ? '' : ' disabled'}>Ver diferença</button><button class="btn btn-secondary btn-sm" type="button" data-lf="try"${doc.dirty && doc.data.checks.length ? '' : ' disabled'} title="Roda numa cópia do projeto. O arquivo não muda.">Testar antes (${doc.data.checks.length})</button><button class="btn btn-primary btn-sm" type="button" data-lf="save"${doc.dirty ? '' : ' disabled'}>Gravar</button><button class="btn btn-ghost btn-sm" type="button" data-lf="drop"${doc.dirty ? '' : ' disabled'}>Descartar</button></div>`;
  /** the line of an output that says what is wrong */
  function why(r) {
    if (r.status !== 'failed') return ''; const l = (r.output || '').split('\n').map((q) => q.trim()).filter(Boolean), lua = l.find((q) => /^\S*lua\S*: /.test(q));
    return (lua ? lua.replace(/^\S*lua\S*: /, '') : l.find((q) => /FAIL|out of date|error/i.test(q)) || l[l.length - 1] || '').slice(0, 260);
  }
  function results(rows, going) {
    const bad = rows.filter((r) => r.status === 'failed'), old = rows.filter((r) => r.kind === 'gerado' && r.status === 'failed');
    return `<div class="lf-res"><p>${going ? `Testando numa cópia do projeto: ${rows.length} prontos.` : bad.length ? `<b class="lf-bad-t">${bad.length} de ${rows.length} não passaram.</b> O arquivo real não mudou.` : `<b class="lf-ok-t">Tudo passou</b> (${rows.length}). Pode gravar.`}</p>${rows.map((r) => `<details class="ci-step ${r.status}"><summary>[${ST[r.status] ? ST[r.status][1] : esc(r.status)}] ${esc(r.label)}${r.kind ? ` <span class="muted">${esc(KIND[r.kind] || r.kind)}</span>` : ''}${r.before ? ' <span class="muted">já falhava antes desta mudança</span>' : ''}${why(r) ? `<span class="lf-why">${esc(why(r))}</span>` : ''}</summary><pre>${esc(r.output || '(sem saída)')}</pre></details>`).join('')}${old.length && !going ? `<p>Depois de gravar, refaça os arquivos gerados:</p><pre class="ops-log mono">${old.map((r) => esc(r.command)).join('\n')}</pre>` : ''}</div>`;
  }
  /** wires the bar. ui: {bar, out} elements, redraw(), saved(data) */
  function wire(doc, ui) {
    const paint = () => { ui.bar.innerHTML = bar(doc); ui.bar.querySelectorAll('[data-lf]').forEach((b) => { b.onclick = () => run(b.dataset.lf).catch((e) => B().toast(e.message, true)); }); };
    async function run(what) {
      if (what === 'drop') { doc.set.clear(); doc.marks.clear(); doc.added = []; ui.out.innerHTML = ''; ui.redraw(); paint(); return; }
      if (what === 'diff') { const d = await doc.call('diff'); ui.out.innerHTML = B().renderDiffHtml ? `<div class="diff-view">${B().renderDiffHtml(d.diff)}</div>` : `<pre class="ops-log mono">${esc(d.diff)}</pre>`; return; }
      if (what === 'save') { const d = await doc.call('save'); B().toast(d.changed ? 'Gravado. Desfazer volta o arquivo.' : d.message); B().refreshAll(); if (d.detail) doc.take(d.detail); ui.saved(d); paint(); return; }
      const job = await doc.call('try'); B().pollJobs(); ui.out.innerHTML = results([], true);
      for (;;) { await new Promise((r) => setTimeout(r, 500)); const { data } = await B().api(`/api/jobs/${job.id}`); if (!ui.out.isConnected) return; const live = data.status === 'running'; ui.out.innerHTML = data.result ? results(data.result.checks, live) : live ? results(data.steps, true) : `<p class="lf-bad-t">${esc(data.output || 'O teste parou.')}</p>`; if (!live) return; }
    }
    paint(); return paint;
  }

  window.ForgeLua = { nameOf, main, open, draw, wire, top, Doc, simple };
})();
