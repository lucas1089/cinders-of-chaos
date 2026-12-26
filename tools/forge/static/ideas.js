/* Cinders Forge: tasks and ideas (O1162): a board with the owner's own tasks and what the players reported, pasted from the admin app. A card
   opens the tool that fits it (core/ideas_store.py finds the names in its text). */
(() => {
  'use strict';
  const B = () => window.ForgeBridge, $ = (id) => document.getElementById(id), esc = (s) => B().esc(String(s === undefined || s === null ? '' : s)), low = (s) => String(s).normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
  const st = { d: null, typed: {}, add: { title: '', text: '' }, list: '', open: null, paste: false, find: '', kind: '', fresh: false, no: false }, MAIN = ['new', 'todo', 'doing', 'done'];
  const go = (fn) => Promise.resolve().then(fn).catch((e) => B().toast(e.message, true));
  const ask = async (act, body) => { const { ok, data } = await B().api(`/api/ideas/${act}`, { method: 'POST', body, allowError: true }); if (!ok) throw new Error(data.error || 'Não deu certo.'); st.d = data; draw(); return data; };
  const tabName = (id) => { const t = B().tabs().find((q) => q.id === id); return t ? t.pt : id; }, wait = (ms) => new Promise((r) => setTimeout(r, ms));

  async function activate() { if (!st.d) $('ideas-body').innerHTML = '<p class="muted">Abrindo o quadro.</p>'; st.d = (await B().api('/api/ideas')).data; draw(); }

  /** the field the person is in, by its own name, and the caret: the board is drawn again under it */
  function held() {
    const a = document.activeElement; if (!a || !$('ideas-body').contains(a)) return null;
    const k = ['data-f', 'data-to', 'data-open'].find((q) => a.hasAttribute(q)), find = a.id ? `#${a.id}` : k ? `[${k}="${a.getAttribute(k)}"]` : ''; let at = null; try { at = a.selectionStart; } catch (_) { /* a field without a caret */ }
    return find && { find, at, to: a.selectionEnd, top: a.scrollTop };
  }
  function back(h) {
    const i = h && $('ideas-body').querySelector(h.find); if (!i) return; i.focus({ preventScroll: true });
    if (typeof h.at === 'number' && i.setSelectionRange) try { i.setSelectionRange(h.at, h.to); } catch (_) { /* a field without a caret */ } i.scrollTop = h.top;
  }
  /** what the card's field shows: what was typed and is not saved yet, else the card */
  const said = (c, f) => (st.typed[c.id] && f in st.typed[c.id] ? st.typed[c.id][f] : c[f]);

  function draw() {
    const mine = held();
    const q = low(st.find.trim()), hit = (c) => (!st.kind || c.kind === st.kind) && (!q || low(`${c.title} ${c.text} ${c.note} ${c.who}`).includes(q)), list = (k) => st.d.cards.filter((c) => c.col === k && hit(c)).sort((a, b) => b.id - a.id), no = list('no'), any = st.d.cards.length > 0;
    $('ideas-body').innerHTML = `<div class="id-top"><button type="button" class="btn btn-primary" id="id-add">Nova tarefa</button><button type="button" class="btn btn-secondary" id="id-paste">Colar relatos dos jogadores</button>
        ${any ? `<label class="field"><span>Procurar</span><input class="input" type="search" id="id-find" value="${esc(st.find)}"></label><label class="field"><span>Tipo</span><select class="input" id="id-kind"><option value="">Todos</option>${Object.entries(st.d.kinds).map(([k, n]) => `<option value="${k}"${k === st.kind ? ' selected' : ''}>${esc(n)}</option>`).join('')}</select></label>` : ''}</div>
      ${st.fresh ? `<form class="id-paste" id="id-new"><label class="field"><span>O que fazer</span><input class="input" id="id-title" maxlength="120" value="${esc(st.add.title)}" required></label><label class="field"><span>Detalhes (opcional)</span><textarea class="input" id="id-text" rows="3" maxlength="4000">${esc(st.add.text)}</textarea></label><div class="lp-tools"><button type="submit" class="btn btn-primary btn-sm">Criar</button><button type="button" class="btn btn-ghost btn-sm" data-shut="fresh">Cancelar</button></div></form>` : ''}
      ${st.paste ? `<div class="id-paste"><p>No app admin, abra Painel, depois Bugs e sugestões, e toque em Copiar tudo. Vêm os relatos feitos no jogo, os bugs e as sugestões do Discord, sem nome de jogador. Cole o texto aqui. O que já está no quadro só se atualiza.</p><textarea class="input mono" id="id-list" rows="6" aria-label="Texto copiado do app">${esc(st.list)}</textarea><div class="lp-tools"><button type="button" class="btn btn-primary btn-sm" id="id-read">Ler</button><button type="button" class="btn btn-ghost btn-sm" data-shut="paste">Cancelar</button></div></div>` : ''}
      ${any ? `<div class="id-board">${MAIN.map((k) => { const rows = list(k); return `<section class="id-col" data-col="${k}"><h2>${esc(st.d.cols[k])} <span>${rows.length}</span></h2>${rows.map(card).join('') || '<p class="muted">Nada aqui.</p>'}</section>`; }).join('')}</div>
        ${no.length ? `<details class="id-no"${st.no ? ' open' : ''}><summary>${esc(st.d.cols.no)} (${no.length})</summary>${no.map(card).join('')}</details>` : ''}` : '<p class="muted">O quadro está vazio. Crie uma tarefa ou cole os relatos dos jogadores. Tudo fica só neste computador.</p>'}`;
    wire(); back(mine);
  }
  function card(c) {
    const on = st.open === c.id, bug = c.ref > 900000000, sub = [st.d.kinds[c.kind], c.from === 'game' ? c.who : c.from === 'discord' ? c.who.replace(/^Discord #(\d+) /, 'Discord $1, ') : '', c.when ? c.when.split('-').reverse().slice(0, 2).join('/') : ''].filter(Boolean).join('. ');
    const tool = (t, i) => `<button type="button" class="btn-chip" data-tool="${c.id}:${i}">${esc(tabName(t.tab))}${t.tab === 'editor' && t.at ? ` ${esc(t.at)}` : t.name ? `: ${esc(t.name)}` : ''}</button>`;
    return `<article class="id-card" draggable="${on ? 'false' : 'true'}" data-id="${c.id}"><button type="button" class="id-name" data-open="${c.id}" aria-expanded="${on}">${esc(c.title)}</button><span class="id-sub">${esc(sub)}</span>${on || !c.text ? '' : `<p class="muted">${esc(c.text.length > 130 ? `${c.text.slice(0, 127)}...` : c.text)}</p>`}
      ${c.tools.length ? `<div class="id-tools">${c.tools.map(tool).join('')}</div>` : ''}
      ${on ? `<div class="id-more"><label class="field"><span>Título</span><input class="input" data-f="title" maxlength="120" value="${esc(said(c, 'title'))}"></label><label class="field"><span>Texto</span><textarea class="input" data-f="text" rows="4" maxlength="4000">${esc(said(c, 'text'))}</textarea></label><label class="field"><span>Anotação sua</span><textarea class="input" data-f="note" rows="2" maxlength="4000">${esc(said(c, 'note'))}</textarea></label>
        <label class="field"><span>Tipo</span><select class="input" data-f="kind">${Object.entries(st.d.kinds).map(([k, n]) => `<option value="${k}"${k === c.kind ? ' selected' : ''}>${esc(n)}</option>`).join('')}</select></label>
        <label class="field"><span>Ferramenta que resolve</span><select class="input" data-f="tab"><option value="">A Forge escolhe pelo texto</option>${B().tabs().filter((t) => t.g !== 'foot' && t.id !== 'ideas').map((t) => `<option value="${t.id}"${c.tool && c.tool.tab === t.id ? ' selected' : ''}>${esc(t.pt)}</option>`).join('')}</select></label>
        ${bug && c.col === 'done' ? `<button type="button" class="btn btn-secondary btn-sm" data-send="${c.id}">Publicar a correção</button><p class="muted">Quando o servidor atualizar, o bot fecha o bug e responde aos jogadores no Discord.</p>` : ''}
        <button type="button" class="btn btn-ghost btn-sm" data-gone="${c.id}">Apagar do quadro</button></div>` : ''}
      <select class="input" data-to="${c.id}" aria-label="Coluna de ${esc(c.title)}">${Object.entries(st.d.cols).map(([k, n]) => `<option value="${k}"${k === c.col ? ' selected' : ''}>${esc(n)}</option>`).join('')}</select></article>`;
  }

  /* ------------------------------------------------------------ opening the tool */
  async function show(t) {
    if (t.tab === 'editor' && t.at) {
      const E = window.ForgeEd, [x, y, z] = t.at.split(',').map(Number); if (!E || !E.map) { B().switchTab('editor'); throw new Error(`Abra no Editor o mapa que está no servidor. O lugar é ${t.at}.`); }
      B().switchTab('editor'); E.go(x, y, z); E.redraw(); return undefined;
    }
    if (t.tab === 'links' && t.at) { const [k, ...n] = t.at.split(':'); return window.ForgeLinks.open(k, n.join(':')); }
    if (t.at && t.tab === 'items') { B().switchTab('items'); return window.ForgeItems.openId(Number(t.at)); }
    if (t.at && t.tab === 'spells') { B().switchTab('spells'); return window.ForgeSpells.openId(Number(t.at)); }
    if (t.at && t.tab === 'npcs') { B().switchTab('npcs'); await wait(400); }
    return t.at && t.tab !== 'campaign' ? B().jumpTo(t.tab, t.at) : B().switchTab(t.tab);
  }

  /* ------------------------------------------------------------ hands */
  function wire() {
    const el = $('ideas-body'), each = (q, fn) => el.querySelectorAll(q).forEach(fn), of = (id) => st.d.cards.find((c) => c.id === Number(id));
    $('id-add').onclick = () => { st.fresh = !st.fresh; st.paste = false; draw(); if ($('id-title')) $('id-title').focus(); }; $('id-paste').onclick = () => { st.paste = !st.paste; st.fresh = false; draw(); if ($('id-list')) $('id-list').focus(); };
    each('[data-shut]', (b) => { b.onclick = () => { st[b.dataset.shut] = false; if (b.dataset.shut === 'fresh') st.add = { title: '', text: '' }; else st.list = ''; draw(); }; });
    for (const [id, put] of [['id-title', (v) => { st.add.title = v; }], ['id-text', (v) => { st.add.text = v; }], ['id-list', (v) => { st.list = v; }]]) if ($(id)) $(id).oninput = (e) => put(e.target.value);
    if ($('id-new')) $('id-new').onsubmit = (e) => { e.preventDefault(); go(async () => { const body = { title: $('id-title').value, text: $('id-text').value }; st.fresh = false; try { await ask('add', body); st.add = { title: '', text: '' }; } catch (x) { st.fresh = true; throw x; } }); };
    if ($('id-read')) $('id-read').onclick = () => go(async () => { const d = await ask('paste', { text: $('id-list').value }); st.paste = false; st.list = ''; draw(); B().toast(`${d.told.read} relatos lidos: ${d.told.new} novos, ${d.told.moved} encerrados.`); });
    if ($('id-find')) { $('id-find').oninput = (e) => { st.find = e.target.value; draw(); const i = $('id-find'); i.focus(); i.setSelectionRange(i.value.length, i.value.length); }; $('id-kind').onchange = (e) => { st.kind = e.target.value; draw(); }; }
    each('[data-open]', (b) => { b.onclick = () => { const id = Number(b.dataset.open); st.open = st.open === id ? null : id; draw(); }; });
    each('[data-to]', (s) => { s.onchange = () => go(() => ask('set', { id: Number(s.dataset.to), col: s.value })); });
    each('.id-more [data-f]', (i) => {
      const f = i.dataset.f, id = st.open; if (i.tagName !== 'SELECT') i.oninput = () => { st.typed[id] = { ...st.typed[id], [f]: i.value }; };
      i.onchange = () => { const v = i.value; go(async () => { await ask('set', { id, [f]: v }); if (st.typed[id] && st.typed[id][f] === v) delete st.typed[id][f]; }); };
    });
    each('[data-tool]', (b) => { b.onclick = () => go(() => { const [id, n] = b.dataset.tool.split(':'); return show(of(id).tools[Number(n)]); }); });
    each('[data-gone]', (b) => { b.onclick = () => { if (confirm('Apagar este cartão do quadro?')) go(() => ask('remove', { id: Number(b.dataset.gone) })); }; });
    each('[data-send]', (b) => { b.onclick = () => go(() => { const c = of(b.dataset.send); return window.ForgePublish.open({ title: `Corrige: ${c.title}`.slice(0, 110), body: `${c.text}\n\nFixes-Discord-Bug: ${c.ref - 900000000}` }); }); });
    const no = el.querySelector('.id-no'); if (no) no.ontoggle = () => { st.no = no.open; };
    each('.id-card', (a) => { a.ondragstart = (e) => { e.dataTransfer.setData('text/plain', a.dataset.id); e.dataTransfer.effectAllowed = 'move'; }; });
    each('.id-col', (s) => { s.ondragover = (e) => { e.preventDefault(); s.classList.add('over'); }; s.ondragleave = () => s.classList.remove('over'); s.ondrop = (e) => { e.preventDefault(); s.classList.remove('over'); const c = of(e.dataTransfer.getData('text/plain')); if (c && c.col !== s.dataset.col) go(() => ask('set', { id: c.id, col: s.dataset.col })); }; });
  }
  window.ForgeIdeas = { activate, state: st };
})();
