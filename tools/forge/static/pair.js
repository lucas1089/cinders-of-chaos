/* Cinders Forge: the whole sprite pair (O1074): every id, playing, with its flags and who uses it. Read only. */
(() => {
  'use strict';
  const B = () => window.ForgeBridge, $ = (id) => document.getElementById(id), esc = (s) => B().esc(String(s === undefined || s === null ? '' : s));
  const st = { kind: 'outfits', q: '', only: 'all', flag: '', page: 1, data: null, sel: null, zoom: 2, bound: false, timers: [], asked: 0 };
  const ONLY = { all: 'Todos', moves: 'Com animação', free: 'Sem uso', noxml: 'Sem items.xml', blank: 'Vazios' };
  const DIRS = ['Norte', 'Leste', 'Sul', 'Oeste'];
  const src = (kind, id, o = {}) => `/api/pair/strip?${new URLSearchParams({ kind, id, ...o })}`;
  const thumb = (kind, id) => src(kind, id, { first: 1, x: kind === 'outfits' ? 2 : 0 });

  async function load(page = 1) {
    st.page = page; const mine = ++st.asked;
    const { ok, data } = await B().api(`/api/pair/browse?${new URLSearchParams({ kind: st.kind, q: st.q, only: st.only, flag: st.flag, page, size: 60 })}`, { allowError: true });
    if (mine !== st.asked) return; if (!ok) { B().toast(data.error || 'O par não abriu.', true); return; }
    st.data = data; draw();
  }
  function draw() {
    const d = st.data, ready = d.pair_status && d.pair_status.available;
    document.querySelectorAll('[data-pkind]').forEach((b) => b.classList.toggle('active', b.dataset.pkind === st.kind));
    $('spr-pair-only').innerHTML = Object.entries(ONLY).filter(([k]) => k !== 'noxml' || st.kind === 'items').map(([k, t]) => `<button type="button" class="btn-chip${st.only === k ? ' active' : ''}" data-ponly="${k}">${k === 'free' && /effects|missiles/.test(st.kind) ? 'Sem nome' : t} <span class="mono">${d.counts[k]}</span></button>`).join('');
    $('spr-pair-only').querySelectorAll('[data-ponly]').forEach((b) => { b.onclick = () => { st.only = b.dataset.ponly; load(1); }; });
    const f = $('spr-pair-flag'); f.innerHTML = `<option value="">Qualquer flag</option>${d.flags.map((q) => `<option value="${esc(q.key)}"${q.key === st.flag ? ' selected' : ''}>${esc(q.text)}</option>`).join('')}`; f.classList.toggle('hidden', !d.flags.length);
    $('spr-pair-grid').innerHTML = !ready ? `<p class="muted">Aponte a pasta do par em Ajustes para ver as sprites. ${esc((d.pair_status || {}).reason)}</p>` : d.items.map((it) => `<button type="button" class="pair-cell${st.sel === it.id ? ' active' : ''}" data-pid="${it.id}" title="${esc(it.name || 'sem nome')}">
      ${it.drawn ? `<img src="${thumb(st.kind, it.id)}" alt="" loading="lazy">` : '<div class="pair-ph mono">vazio</div>'}<span class="mr-name">${esc(it.name || (it.count ? 'sem nome' : 'sem uso'))}</span><span class="item-card-id">#${it.id}${it.phases > 1 ? ` · ${it.phases} quadros` : ''}</span></button>`).join('') || '<p class="muted">Nada com esse filtro.</p>';
    $('spr-pair-grid').querySelectorAll('[data-pid]').forEach((b) => { b.onclick = () => show(st.kind, Number(b.dataset.pid)); });
    $('spr-pair-pg').textContent = `${d.page}/${d.total_pages} (${d.total})`;
  }

  // ---------------------------------------------------------------- one thing, playing
  function stop() { st.timers.forEach(clearInterval); st.timers = []; }
  function play(el, g, zoom) {
    const w = g.w * 32, h = g.h * 32, rows = Math.ceil(g.phases / g.cols), all = g.ms.reduce((a, b) => a + Math.max(20, b), 0) || 1, from = performance.now(); let was = -1;
    Object.assign(el.style, { width: `${w * zoom}px`, height: `${h * zoom}px`, backgroundSize: `${g.cols * w * zoom}px ${rows * h * zoom}px` });
    if (g.phases < 2) return;
    st.timers.push(setInterval(() => { // the frame of the clock, so every direction stays in step
      if (!el.isConnected) return; let t = (performance.now() - from) % all, i = 0; while (i < g.phases - 1 && t >= Math.max(20, g.ms[i])) { t -= Math.max(20, g.ms[i]); i++; }
      if (i !== was) { was = i; el.style.backgroundPosition = `${-(i % g.cols) * w * zoom}px ${-Math.floor(i / g.cols) * h * zoom}px`; }
    }, 20));
  }
  async function show(kind, id) {
    const { ok, data: d } = await B().api(`/api/pair/thing?${new URLSearchParams({ kind, id })}`, { allowError: true });
    if (!ok) { B().toast(d.error || 'Não achei esse id.', true); return; }
    st.sel = id; stop(); $('spr-pair-grid').querySelectorAll('[data-pid]').forEach((b) => b.classList.toggle('active', Number(b.dataset.pid) === id));
    const box = $('spr-pair-one'), out = kind === 'outfits';
    const cells = d.groups.flatMap((g, gi) => { const list = []; for (let z = 0; z < Math.min(g.pz, 2); z++) for (let y = 0; y < (out ? Math.min(g.py, 3) : g.py); y++) for (let x = 0; x < g.px; x++) if (list.length < 32) list.push({ g, gi, x, y, z }); return list; });
    const title = (c) => (out ? `${d.groups.length > 1 ? (c.gi ? 'Andando' : 'Parado') + ', ' : ''}${(DIRS[c.x] || c.x).toString().toLowerCase()}${c.y ? `, addon ${c.y}` : ''}${c.z ? ', montado' : ''}` : d.groups[0].px * d.groups[0].py > 1 ? `padrão ${c.x + 1}, ${c.y + 1}` : '');
    const g0 = d.groups[0], ms = [...new Set(d.groups.flatMap((g) => (g.phases > 1 ? g.ms : [])))];
    box.classList.remove('hidden');
    box.innerHTML = `<div class="card-title-row"><span class="card-title">${esc(d.name || 'Sem nome')} <span class="mono muted">#${id}</span></span><span class="chip-row">${[1, 2, 3, 4, 6].map((z) => `<button type="button" class="btn-chip${z === st.zoom ? ' active' : ''}" data-pzoom="${z}">${z}x</button>`).join('')}<button type="button" class="btn-chip" data-pstep="-1" title="Id anterior">◀</button><button type="button" class="btn-chip" data-pstep="1" title="Próximo id">▶</button></span></div>
      <div class="pair-play">${cells.map((c, i) => `<figure><div class="pair-anim" data-pcell="${i}" style="background-image:url('${src(kind, id, { group: c.gi, x: c.x, y: c.y, z: c.z })}')"></div><figcaption class="muted">${esc(title(c))}</figcaption></figure>`).join('')}</div>
      <div class="pair-facts"><div><b>Tamanho</b> ${g0.w} x ${g0.h} tiles</div><div><b>Quadros</b> ${d.groups.map((g) => g.phases).join(' parado, ')}${d.groups.length > 1 ? ' andando' : ''}</div>${ms.length ? `<div><b>Tempo</b> ${ms.slice(0, 6).join(', ')} ms${d.groups.some((g) => g.phases > 1 && !g.timed) ? ', o padrão do cliente' : ''}</div>` : ''}<div><b>Sprites</b> ${d.groups.reduce((a, g) => a + g.sprites, 0)}</div>${kind === 'items' ? `<div><b>Id no cliente</b> ${id}</div>` : ''}</div>
      <div class="chip-row">${d.flags.map((f) => `<span class="badge" title="${esc(f.key)}">${esc(f.text)}${f.value ? ` ${esc(f.value)}` : ''}</span>`).join('') || '<span class="muted">Sem flags.</span>'}</div>
      <div class="pair-users">${d.users.map((u) => (u.id ? `<button type="button" class="btn-chip" data-pitem="${u.id}">#${u.id} ${esc(u.name || 'sem nome')}${u.xml ? '' : ' · sem items.xml'}</button>` : `<span class="badge">${esc(u.what)}: ${esc(u.name)}</span>`)).join('') || `<span class="muted">${kind === 'items' ? 'Nenhum item do servidor usa esta sprite.' : 'Não achei quem use.'}</span>`}</div>`;
    box.querySelectorAll('[data-pcell]').forEach((el) => play(el, cells[Number(el.dataset.pcell)].g, st.zoom));
    box.querySelectorAll('[data-pzoom]').forEach((b) => { b.onclick = () => { st.zoom = Number(b.dataset.pzoom); show(kind, id); }; });
    box.querySelectorAll('[data-pstep]').forEach((b) => { b.onclick = () => { const n = id + Number(b.dataset.pstep); if (n >= st.data.first && n <= st.data.last) show(kind, n); }; });
    box.querySelectorAll('[data-pitem]').forEach((b) => { b.onclick = () => window.ForgeItems.openId(Number(b.dataset.pitem)); });
  }
  // ---------------------------------------------------------------- beside another pair (O1345)
  const HOW = { new: 'Novas', gone: 'Sumiram', art: 'Desenho mudou', form: 'Flags ou tempo' }, vs = { folder: '', sum: null, how: '', page: 1, asked: 0 };
  async function compare() {
    const folder = $('pv-folder').value.trim(); if (!folder) throw new Error('Escreva a pasta do outro par.'); localStorage.setItem('forge.pair.vs', folder);
    const { data: rec } = await B().api('/api/pair/compare', { method: 'POST', body: { folder } });
    for (;;) {
      await new Promise((r) => setTimeout(r, 400)); const d = (await B().api('/api/jobs/' + rec.id, { allowError: true })).data, j = d.job || d; if ($('pv-say')) $('pv-say').textContent = `Comparando: ${j.progress || 0}%`;
      if (j.status === 'running' || j.status === 'pending') continue; if (j.status !== 'passed') { $('pv-say').textContent = ''; throw new Error((j.output || 'A comparação falhou.').split('\n').pop().replace(/^\w+Error: /, '')); }
      Object.assign(vs, { sum: j.result, how: '', page: 1 }); return beside();
    }
  }
  async function beside() {
    const box = $('spr-pair-vs-box'), mine = ++vs.asked, sum = vs.sum, n = sum && sum.kinds[st.kind], d = sum ? (await B().api(`/api/pair/differs?${new URLSearchParams({ kind: st.kind, how: vs.how, page: vs.page })}`)).data : null; if (mine !== vs.asked) return;
    const pic = (id, other) => `<img src="${thumb(st.kind, id)}${other ? '&other=1' : ''}" alt="${other ? 'no outro' : 'no aberto'}" loading="lazy">`, none = '<div class="pair-ph mono">vazio</div>';
    box.innerHTML = `<form id="pv-form" class="form-actions" style="gap:6px;justify-content:flex-start"><input class="input mono" id="pv-folder" style="width:360px" placeholder="Pasta com Tibia.dat e Tibia.spr" value="${esc(vs.folder || (sum && sum.folder) || localStorage.getItem('forge.pair.vs') || '')}"><button class="btn btn-secondary btn-sm" type="submit">Comparar</button><span class="muted" id="pv-say"></span></form>
      ${d ? `<div class="chip-row">${Object.entries(HOW).map(([k, t]) => `<button type="button" class="btn-chip${vs.how === k ? ' active' : ''}" data-how="${k}">${t} <span class="mono">${n[k]}</span></button>`).join('')}${d.total_pages > 1 ? `<button type="button" class="btn-chip" data-vstep="-1">←</button><span class="mono muted">${d.page}/${d.total_pages}</span><button type="button" class="btn-chip" data-vstep="1">→</button>` : ''}</div>
      <p class="muted">À esquerda o outro par, à direita o aberto.</p><div class="spr-pair-grid">${d.items.map((q) => `<button type="button" class="pair-cell" data-vid="${q.id}" title="${esc(q.name || 'sem nome')}"><span class="pair-two">${q.how === 'new' ? none : pic(q.id, true)}${q.how === 'gone' ? none : pic(q.id)}</span><span class="mr-name">${esc(q.name || HOW[q.how])}</span><span class="item-card-id">#${q.id}</span></button>`).join('') || '<p class="muted">Nenhuma diferença aqui.</p>'}</div>` : ''}`;
    $('pv-form').onsubmit = (ev) => { ev.preventDefault(); vs.folder = ''; compare().catch((e) => B().toast(e.message, true)); }; $('pv-folder').oninput = (ev) => { vs.folder = ev.target.value; };
    box.querySelectorAll('[data-how]').forEach((b) => { b.onclick = () => { vs.how = vs.how === b.dataset.how ? '' : b.dataset.how; vs.page = 1; beside(); }; });
    box.querySelectorAll('[data-vstep]').forEach((b) => { b.onclick = () => { vs.page += Number(b.dataset.vstep); beside(); }; });
    box.querySelectorAll('[data-vid]').forEach((b) => { b.onclick = () => show(st.kind, Number(b.dataset.vid)); });
  }
  function bind() {
    if (st.bound) return; st.bound = true; let wait = 0; $('spr-pair-vs').ontoggle = () => { if ($('spr-pair-vs').open) beside().catch((e) => B().toast(e.message, true)); };
    document.querySelectorAll('[data-pkind]').forEach((b) => { b.onclick = () => { if (st.kind === b.dataset.pkind) return; Object.assign(st, { kind: b.dataset.pkind, only: 'all', flag: '', sel: null }); stop(); $('spr-pair-one').classList.add('hidden'); vs.how = ''; vs.page = 1; load(1); if (vs.sum) beside(); }; });
    $('spr-pair-search').oninput = (e) => { st.q = e.target.value; clearTimeout(wait); wait = setTimeout(() => load(1), 200); };
    $('spr-pair-flag').onchange = (e) => { st.flag = e.target.value; load(1); };
    $('btn-spr-pair-prev').onclick = () => { if (st.page > 1) load(st.page - 1); };
    $('btn-spr-pair-next').onclick = () => { if (st.data && st.page < st.data.total_pages) load(st.page + 1); };
  }
  /** the pair view, on one thing when asked */
  async function open(o = {}) { bind(); if (o.kind) Object.assign(st, { kind: o.kind, only: o.only || 'all', q: '', flag: '' }); $('spr-pair-search').value = st.q; await load(1); if (o.id) await show(st.kind, o.id); }
  window.ForgePair = { open, thumb, stop };
})();
