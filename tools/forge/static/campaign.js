/* Cinders Forge: the campaign on one page (O1085). Chapters and zones on the left, the world's layout and the chosen zone on the right,
   the audit below. The layout, the monsters and every verdict come from the world generator (campaign_check.py); this page only shows them. */
(() => {
  'use strict';
  const B = () => window.ForgeBridge, M = () => window.ForgeMaker, $ = (id) => document.getElementById(id), esc = (s) => B().esc(String(s === undefined || s === null ? '' : s)), go = (fn) => M().go(fn);
  const st = { d: null, spec: null, at: null, out: null, asked: 0, wait: 0, stale: false, busy: '', made: {}, floor: 0, q: '', view: null, audit: null }, HUES = ['#d9a441', '#6fb7d6', '#b56fd6', '#6fd68b', '#d66f6f', '#d6cf6f', '#6f86d6', '#d68fb8', '#8fd6c6', '#c78a5a', '#9ad66f', '#a79bd9'];
  const acts = () => st.spec.campaign.continents.flatMap((c) => c.acts), zones = () => acts().flatMap((a) => a.zones), actOf = (id) => acts().find((a) => a.zones.some((z) => z.id === id)), zone = (id) => zones().find((z) => z.id === id), pick = () => zone(st.at) || null;
  const slug = (s) => { const base = s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, '_').replace(/^[^a-z]+|_+$/g, '').slice(0, 28) || 'zona'; const used = new Set([...zones().map((z) => z.id), ...acts().flatMap((a) => [a.id, a.city && a.city.id])]); let id = base.length < 3 ? `${base}_zona` : base; for (let n = 2; used.has(id); n += 1) id = `${base}_${n}`; return id; };
  const fact = (id) => ((st.out && st.out.facts.zones) || {})[id] || null, hue = (act) => HUES[acts().findIndex((a) => a.id === act) % HUES.length], copy = (v) => JSON.parse(JSON.stringify(v));
  /** the English name of every place, by id: it stays with the place while its own name is written */
  const places = () => acts().flatMap((a) => [a, ...a.zones, ...(a.city ? [a.city] : [])]), english = () => { st.en = Object.fromEntries(places().map((p) => [p.id, st.d.en[p.name] || ''])); };

  const me = window.ForgeBridge.page({ tab: 'campaign', dirty: () => st.stale || (st.out && st.out.changed), loaded: () => st.d, reload: async () => { await load(); draw(); } });
  async function activate(id) { if (!me.fresh(st.d)) await load(); if (id && zone(id)) st.at = id; draw(); }
  async function load() {
    clearTimeout(st.wait); st.asked += 1; $('cp-body').innerHTML = '<p class="muted">Montando o mundo da campanha.</p>'; st.d = await M().load('campaign');
    st.spec = copy(st.d.spec); english(); st.out = { problems: [], facts: st.d.facts, changed: false, notes: [] }; st.stale = false; st.made = {}; st.audit = st.d.audit; if (!zone(st.at)) st.at = zones()[0].id;
  }
  function draw() {
    $('cp-body').innerHTML = `<div class="cp-grid"><nav id="cp-tree" class="cp-tree" aria-label="Capítulos e zonas"></nav><div class="cp-main"><div class="cp-map"><canvas id="cp-canvas" aria-label="Mapa das zonas"></canvas><p class="muted">Cada cor é um capítulo. Os traços mostram por onde se chega em cada zona. Clique numa zona.</p></div><section id="cp-zone"></section></div></div>
      <div id="cp-notes"></div><section id="cp-audit"></section>
      <div class="lf-bar"><span class="lf-count" id="cp-count"></span><button type="button" class="btn btn-secondary" data-do="undo">Descartar</button><button type="button" class="btn btn-secondary" data-do="try">Testar numa cópia</button><button type="button" class="btn btn-primary" data-do="save">Gravar campanha</button></div><div id="cp-job" aria-live="polite"></div>`;
    tree(); sheet(); map(); audit(); wire($('cp-body').querySelector('.lf-bar')); show();
  }
  function tree() {
    const el = $('cp-tree'); if (!el) return; const q = st.q.toLowerCase(), keep = el.scrollTop, focus = document.activeElement && document.activeElement.id === 'cp-q';
    el.innerHTML = `<input id="cp-q" class="input" type="search" placeholder="Achar zona ou monstro" aria-label="Achar zona ou monstro" value="${esc(st.q)}">${st.spec.campaign.continents.map((c) => `<h3>${esc(c.name)}</h3>${c.acts.map((a) => { const list = a.zones.filter((z) => !q || `${z.name} ${z.boss || ''} ${((fact(z.id) || {}).monsters || []).map((m) => m.name).join(' ')}`.toLowerCase().includes(q)); return q && !list.length ? '' : `<div class="cp-act"><button type="button" class="cp-act-h" data-act="${a.id}" style="--h:${hue(a.id)}">${esc(a.name)}<small>${a.zones[0].level[0]} a ${a.zones[a.zones.length - 1].level[1]}</small></button>${a.city ? `<span class="cp-city">Cidade: ${esc(a.city.name)}</span>` : ''}<ul>${list.map((z) => { const f = fact(z.id), bad = f && f.bad.length; return `<li><button type="button" class="${z.id === st.at ? 'active' : ''}" data-zone="${z.id}"><span>${esc(z.name)}</span><small>${z.level[0]} a ${z.level[1]}${z.boss ? ', chefe' : ''}</small>${bad ? '<b class="lf-bad-t" title="Tem algo para ver">!</b>' : ''}</button></li>`; }).join('')}</ul>${q ? '' : `<button type="button" class="btn-chip" data-add="${a.id}">+ Zona</button>`}</div>`; }).join('')}`).join('')}<button type="button" class="btn-chip" data-do="chapter">+ Capítulo no fim</button>`;
    el.scrollTop = keep; wire(el); if (focus) { const i = $('cp-q'); i.focus(); i.setSelectionRange(i.value.length, i.value.length); }
  }
  // ---------------------------------------------------------------- the layout
  function map() {
    const c = $('cp-canvas'); if (!c) return; const boxes = (st.out && st.out.facts.boxes) || {}, keys = Object.keys(boxes), wide = (() => { c.style.width = '0'; return c.parentElement.clientWidth - 2; })();
    if (!keys.length) { c.height = 0; return; }
    const x1 = Math.min(...keys.map((k) => boxes[k].box[0])), y1 = Math.min(...keys.map((k) => boxes[k].box[1])), x2 = Math.max(...keys.map((k) => boxes[k].box[2])), y2 = Math.max(...keys.map((k) => boxes[k].box[3])), high = 360, s = Math.min(wide / (x2 - x1 + 20), high / (y2 - y1 + 20)), r = window.devicePixelRatio || 1;
    c.width = wide * r; c.height = high * r; c.style.width = `${wide}px`; c.style.height = `${high}px`; const g = c.getContext('2d'); g.scale(r, r); const ox = (wide - (x2 - x1) * s) / 2, oy = (high - (y2 - y1) * s) / 2, at = (b) => [ox + (b[0] - x1) * s, oy + (b[1] - y1) * s, (b[2] - b[0] + 1) * s, (b[3] - b[1] + 1) * s], mid = (b) => { const q = at(b); return [q[0] + q[2] / 2, q[1] + q[3] / 2]; };
    g.lineWidth = 1.5; g.strokeStyle = '#6b6152'; for (const k of keys) { const f = boxes[k].from; if (!f) continue; g.beginPath(); g.moveTo(...mid(boxes[k].box)); g.lineTo(...mid(boxes[f].box)); g.stroke(); }
    st.view = [];
    for (const k of keys) {
      const b = boxes[k], q = at(b.box), z = zone(k), f = fact(k), h = hue(b.act); st.view.push([k, ...q]); g.fillStyle = z ? `${h}66` : `${h}cc`; g.fillRect(...q); g.lineWidth = k === st.at ? 3 : 1; g.strokeStyle = k === st.at ? '#fff' : f && f.bad.length ? '#e06c5a' : h; g.strokeRect(...q);
      if (z && z.boss) { const m = mid(b.box); g.fillStyle = '#fff'; g.beginPath(); g.arc(m[0], m[1], 2.6, 0, 7); g.fill(); }
    }
    c.onclick = (e) => { const p = c.getBoundingClientRect(), x = e.clientX - p.left, y = e.clientY - p.top, hit = st.view.find((v) => zone(v[0]) && x >= v[1] && y >= v[2] && x <= v[1] + v[3] && y <= v[2] + v[4]); if (hit) choose(hit[0]); };
  }
  function choose(id) { st.at = id; st.floor = 0; tree(); sheet(); map(); }
  // ---------------------------------------------------------------- one zone
  const biome = (b) => st.d.biomes[b] || b, STEPS = { ok: 'Suave', warn: 'Sente', danger: 'Forte', extreme: 'Forte demais' };
  function sheet() {
    const el = $('cp-zone'), z = pick(); if (!el || !z) return;
    const a = actOf(z.id), f = fact(z.id), last = a.zones[a.zones.length - 1] === z, i = a.zones.indexOf(z), own = z.monsters || [], got = f ? f.monsters : own.map((n) => ({ name: n, level: (st.d.monsters.find((m) => m.name.toLowerCase() === n.toLowerCase()) || {}).level || '?' })), L = st.d.limits;
    const num = (k, label, v, lo, hi) => `<label class="obj-f"><span>${label}</span><input class="input" type="number" data-f="${k}" min="${lo}" max="${hi}" value="${v}"></label>`, flag = (k, label) => `<label class="lf-bool"><input type="checkbox" data-flag="${k}"${z[k] ? ' checked' : ''}> ${label}</label>`;
    el.innerHTML = `<div class="cp-head"><input class="input cp-name" data-f="name" maxlength="60" value="${esc(z.name)}" aria-label="Nome da zona"><input class="input cp-name" data-en="${z.id}" maxlength="60" value="${esc(st.en[z.id] || '')}" placeholder="Nome em inglês" aria-label="Nome da zona em inglês"><span class="muted">${esc(a.name)}</span><span class="cp-move"><button type="button" class="btn-chip" data-move="-1"${i === 0 || last ? ' disabled' : ''}>Subir</button><button type="button" class="btn-chip" data-move="1"${i >= a.zones.length - 2 ? ' disabled' : ''}>Descer</button><button type="button" class="btn-chip" data-do="drop"${a.zones.length < 2 || last ? ' disabled' : ''}>Tirar</button></span></div>
      <div class="obj-nums cp-nums">${num('level0', 'Do nível', z.level[0], 1, 2500)}${num('level1', 'Até o nível', z.level[1], 1, 2500)}${num('w', 'Largura', z.size[0], ...L.size)}${num('h', 'Altura', z.size[1], ...L.size)}${num('floors', 'Andares', z.floors || 1, 1, L.floors)}${num('minutes', 'Minutos', z.minutes || '', 1, 600)}</div>
      <div class="cp-two"><label class="obj-f"><span>Bioma</span><select class="input" data-f="biome">${Object.keys(st.d.biomes).sort((p, q) => biome(p).localeCompare(biome(q))).map((b) => `<option value="${b}"${z.biome[0] === b ? ' selected' : ''}>${esc(biome(b))}</option>`).join('')}</select></label>
        ${last ? `<label class="obj-f"><span>Chefe</span><input class="input" data-f="boss" list="cp-bosses" value="${esc(z.boss || '')}"></label><datalist id="cp-bosses">${st.d.monsters.filter((m) => m.boss).map((m) => `<option value="${esc(m.name)}">Nível ${m.level}</option>`).join('')}</datalist>` : ''}</div>
      <div class="lp-tools">${flag('water', 'Rio ou lago')}${flag('plateaus', 'Platôs')}${flag('waterfalls', 'Cachoeira')}<label class="obj-f cp-ruins"><span>Casas em ruínas</span><input class="input" type="number" min="0" max="12" data-f="ruins" value="${z.ruins || 0}"></label></div>
      <h4>Monstros</h4><div class="cp-mons">${got.map((m) => mon(m, own.length > 0)).join('')}</div>
      <div class="lp-tools">${own.length ? `<input class="input" id="cp-mon" list="cp-monlist" placeholder="Pôr um monstro"${own.length >= L.monsters ? ' disabled' : ''}><datalist id="cp-monlist">${near(z).map((m) => `<option value="${esc(m.name)}">Nível ${m.level}</option>`).join('')}</datalist><button type="button" class="btn-chip" data-do="auto"${a.post ? ' disabled title="Os capítulos dos Confins pedem os monstros pelo nome"' : ''}>Deixar o jogo escolher</button>` : '<span class="muted">Escolhidos pelo nível e pelo tema da zona.</span><button type="button" class="btn-chip" data-do="own">Escolher eu mesmo</button>'}</div>
      ${f ? `<dl class="cp-dl"><div><dt>Golpe mais forte</dt><dd>${f.onehit === null ? 'sem medida' : `${f.onehit}% da vida`}</dd></div><div><dt>Passagem da zona anterior</dt><dd>${STEPS[f.step] || esc(f.step)}</dd></div><div><dt>Jogadores ao mesmo tempo</dt><dd>${f.capacity} em ${f.copies} ${f.copies === 1 ? 'cópia' : 'cópias'}</dd></div></dl>${f.wanted !== f.biome ? `<p class="muted">O par de arte de hoje ainda não tem ${esc(biome(f.wanted))}. Entra ${esc(biome(f.biome))}.</p>` : ''}${f.bad.map((b) => `<div class="val-row ${b.stop ? 'err' : 'warn'}">${b.stop ? '✗' : '!'} ${esc(b.text)}</div>`).join('')}` : ''}
      <div class="lp-tools"><button type="button" class="btn btn-secondary btn-sm" data-do="make">Montar esta zona</button><button type="button" class="btn btn-secondary btn-sm" data-do="makeact">Montar o capítulo inteiro</button><span class="muted">Gera o mapa de verdade e conta os monstros. Leva segundos.</span></div><div id="cp-made">${made(z.id)}</div>`;
    wire(el); paint();
  }
  const near = (z) => { const lo = z.level[0] * 0.7 - 5, hi = z.level[1] * 1.35 + 5; return st.d.monsters.filter((m) => !m.boss && m.level >= lo && m.level <= hi); };
  const look = (n) => (st.d.monsters.find((m) => m.name.toLowerCase() === n.toLowerCase()) || {}).look || 0, mon = (m, can) => `<span class="cp-mon"><img alt="" loading="lazy" src="/api/sprite/monster?m=${encodeURIComponent(m.name)}&look=${look(m.name)}"><span>${esc(m.name)}<small>Nível ${m.level}</small></span>${can ? `<button type="button" class="btn-chip" data-less="${esc(m.name)}" aria-label="Tirar ${esc(m.name)}">×</button>` : ''}</span>`;
  const made = (id) => { const r = st.made[id]; if (!r) return ''; const p = r.pictures; return `<div class="cp-made"><div><canvas id="cp-pic"></canvas>${p.length > 1 ? `<div class="chip-row">${p.map((q, k) => `<button type="button" class="btn-chip${k === st.floor ? ' active' : ''}" data-floor="${k}">Andar ${k + 1}</button>`).join('')}</div>` : ''}</div><div><p class="${r.told.length ? 'lf-bad-t' : 'lf-ok-t'}">${r.told.length ? 'Não passou na auditoria.' : 'Passou na auditoria.'}${r.old ? ' A zona mudou depois disso.' : ''}</p>${r.told.map((t) => `<div class="val-row err">✗ ${esc(t)}</div>`).join('')}<dl class="cp-dl"><div><dt>Chão para andar</dt><dd>${B().fmtNum(r.walkable)} casas</dd></div><div><dt>Monstros</dt><dd>${r.monsters_per_copy}, ${String(r.per100).replace('.', ',')} a cada 100 casas</dd></div><div><dt>Volta completa</dt><dd>${r.sweep} s</dd></div></dl><p class="cp-key"><i style="background:#8d7f68"></i>chão <i style="background:#4a6b57"></i>zona segura <i style="background:#e0a23c"></i>monstros <i style="background:#e0523c"></i>chefe</p></div></div>`; };
  function paint() {
    const c = $('cp-pic'), r = st.made[st.at]; if (!c || !r) return; const p = r.pictures[Math.min(st.floor, r.pictures.length - 1)], w = Math.max(...p.rows.map((q) => q.length)), h = p.rows.length, k = Math.max(2, Math.floor(420 / Math.max(w, h))), col = { '.': '#8d7f68', '~': '#4a6b57', '#': '#3a332b', m: '#e0a23c', B: '#e0523c' }; c.width = w * k; c.height = h * k; const g = c.getContext('2d');
    p.rows.forEach((q, y) => { for (let x = 0; x < q.length; x += 1) if (col[q[x]]) { g.fillStyle = col[q[x]]; g.fillRect(x * k, y * k, k, k); } });
  }
  // ---------------------------------------------------------------- the audit of the whole world
  function audit() {
    const el = $('cp-audit'); if (!el) return; const a = st.audit, red = a ? a.rows.filter((r) => r.told.length) : [];
    el.innerHTML = `<div class="lp-tools"><h3>Auditoria do mundo</h3><button type="button" class="btn btn-secondary btn-sm" data-do="audit">Auditar o mundo inteiro</button><span class="muted">Monta os continentes, as cidades e todas as zonas. A primeira vez demora vários minutos, as próximas refazem só o que mudou.</span></div>
      ${a ? `<p>${esc(a.when)}. <b class="${red.length || a.world.length ? 'lf-bad-t' : 'lf-ok-t'}">${red.length || a.world.length ? `${red.length} de ${a.rows.length} zonas não passaram${a.world.length ? ` e ${a.world.length} avisos do mundo` : ''}.` : `As ${a.rows.length} zonas passaram.`}</b>${a.same && !(st.out && st.out.changed) ? '' : ' A campanha mudou depois disso.'}</p>${a.world.map((t) => `<div class="val-row err">✗ ${esc(t)}</div>`).join('')}<div class="lf-scroll"><table class="lp-table cp-table"><thead><tr><th>Zona</th><th>Nível</th><th>Chão</th><th>Monstros</th><th>Densidade</th><th>Volta</th><th>Golpe</th><th>Jogadores</th></tr></thead><tbody>${[...red, ...a.rows.filter((r) => !r.told.length)].map((r) => `<tr><td><button type="button" class="link-btn" data-zone="${esc(r.zone)}">${esc((zone(r.zone) || {}).name || r.zone)}</button>${r.told.map((t) => `<small class="lf-bad-t">${esc(t)}</small>`).join('')}</td><td>${r.level.join(' a ')}</td><td>${B().fmtNum(r.walkable)}</td><td>${r.monsters_per_copy}</td><td>${String(r.per100).replace('.', ',')}</td><td>${r.sweep} s</td><td>${r.onehit === null ? '?' : `${Math.round(r.onehit * 100)}%`}</td><td>${r.capacity}</td></tr>`).join('')}</tbody></table></div>` : '<p class="muted">Ainda não foi feita neste computador.</p>'}`;
    wire(el);
  }
  // ---------------------------------------------------------------- asking and showing
  const body = () => ({ spec: st.spec, en: Object.fromEntries(places().map((p) => [p.name, st.en[p.id] || ''])) }), soon = () => { st.stale = true; show(); clearTimeout(st.wait); st.wait = setTimeout(() => go(ask), 600); };
  function touched(id) { if (st.made[id]) st.made[id].old = true; soon(); }
  async function ask() {
    const mine = ++st.asked, { ok, data } = await M().post('campaign', 'play', body()); if (mine !== st.asked || !$('cp-count')) return;
    st.stale = false; const kept = st.out.facts; st.out = ok ? data : { ...st.out, problems: [data.error], changed: true, notes: [] }; if (!Object.keys(st.out.facts.boxes).length) st.out.facts = { ...kept, ...(Object.keys(st.out.facts.zones).length ? { zones: st.out.facts.zones } : {}) };
    tree(); map(); if (!$('cp-zone').contains(document.activeElement) || !document.activeElement.matches('input, select')) sheet(); else late = true; show();
  }
  let late = false;
  function show() {
    const o = st.out, wait = st.stale, all = zones(); if (!$('cp-count')) return;
    for (const k of ['save', 'try']) $('cp-body').querySelector(`[data-do=${k}]`).disabled = wait || !!st.busy || o.problems.length > 0 || !o.changed; $('cp-body').querySelector('[data-do=undo]').disabled = !o.changed && !wait;
    $('cp-body').querySelectorAll('[data-do=audit], [data-do=make], [data-do=makeact]').forEach((b) => { b.disabled = wait || !!st.busy || o.problems.length > 0; });
    $('cp-count').textContent = st.busy || (wait ? 'Conferindo.' : o.problems.length ? `${o.problems.length} para resolver` : o.changed ? 'Pronto para gravar' : 'Nada mudou');
    $('cp-facts').textContent = `${acts().length} capítulos, ${all.length} zonas, ${acts().filter((a) => a.city).length} cidades, ${all.filter((z) => z.boss).length} chefes`;
    const soft = all.flatMap((z) => ((fact(z.id) || {}).bad || []).filter((b) => !b.stop).map((b) => `${z.name}: ${b.text}`));
    $('cp-notes').innerHTML = wait ? '' : `<div class="val-list">${o.problems.slice(0, 12).map((t) => `<div class="val-row err">✗ ${esc(t)}${t.includes('encaixe') ? ' <button type="button" class="btn-chip" data-do="fit">Procurar outro encaixe</button>' : ''}</div>`).join('')}${[...soft, ...o.notes].slice(0, 12).map((t) => `<div class="val-row warn">! ${esc(t)}</div>`).join('')}</div>`; wire($('cp-notes'));
  }
  async function job(kind, more, words) {
    const out = $('cp-job'), j0 = await M().must('campaign', kind, { ...body(), ...more }); st.busy = words; show(); B().pollJobs();
    try {
      for (;;) {
        await new Promise((r) => setTimeout(r, 1000)); const { data: j } = await B().api(`/api/jobs/${j0.id}`);
        if (j.status === 'running' || j.status === 'pending') { out.innerHTML = `<p>${esc(words)} ${Math.round(j.elapsed)} s. <span class="muted">${esc((j.output || '').replace(/^.*?\ds\s+/, ''))}</span></p>`; continue; }
        out.innerHTML = ''; if (j.status !== 'passed') throw new Error(j.status === 'canceled' ? 'Parado.' : (j.output || j.error || 'Não terminou.').slice(-400)); return j.result;
      }
    } finally { st.busy = ''; show(); }
  }
  const make = async (ids) => { const r = await job('zones', { ids }, `Montando ${ids.length === 1 ? 'a zona' : `${ids.length} zonas`}.`); for (const z of r.zones) st.made[z.zone] = z; st.floor = 0; sheet(); const bad = r.zones.filter((z) => z.told.length); B().toast(bad.length ? `${bad.length} de ${r.zones.length} não passaram.` : ids.length === 1 ? 'A zona passou na auditoria.' : 'Todas passaram na auditoria.', bad.length > 0); };
  const renew = () => { tree(); sheet(); soon(); };
  const doing = {
    fit: async () => { st.busy = 'Procurando um encaixe.'; show(); try { st.spec.seed = (await M().must('campaign', 'seed', body())).seed; } finally { st.busy = ''; } soon(); },
    make: () => make([st.at]), makeact: () => make(actOf(st.at).zones.map((z) => z.id)), audit: async () => { st.audit = { ...(await job('audit', {}, 'Auditando o mundo.')), same: !st.out.changed }; audit(); show(); },
    undo: () => { st.spec = copy(st.d.spec); english(); st.out = { problems: [], facts: st.d.facts, changed: false, notes: [] }; st.asked += 1; clearTimeout(st.wait); st.stale = false; st.made = {}; if (!zone(st.at)) st.at = zones()[0].id; draw(); },
    try: async () => { await M().follow(await M().must('campaign', 'try', body()), $('cp-job'), 'Testando numa cópia'); }, save: () => M().save('campaign', body(), async () => { await load(); draw(); }),
    own: () => { pick().monsters = fact(st.at).monsters.map((m) => m.name).slice(0, st.d.limits.monsters); renew(); }, auto: () => { delete pick().monsters; renew(); },
    drop: () => { const a = actOf(st.at), i = a.zones.findIndex((z) => z.id === st.at); a.zones.splice(i, 1); st.at = a.zones[Math.max(0, i - 1)].id; renew(); },
    chapter: () => { const c = st.spec.campaign.continents[st.spec.campaign.continents.length - 1], n = c.acts.length + 1, top = c.acts[c.acts.length - 1].zones.slice(-1)[0].level[1], lo = Math.min(top, 2400), z = fresh(`Fim do capítulo ${n}`, [lo, Math.min(2500, lo + 100)]); c.acts.push({ id: slug(`${c.id}${n}`), name: `Capítulo ${n}`, post: true, zones: [z] }); st.en[c.acts[c.acts.length - 1].id] = `Chapter ${n}`; st.en[z.id] = `End of Chapter ${n}`; st.at = z.id; renew(); },
  };
  const fresh = (name, level, like) => { const m = near({ level }).sort((p, q) => Math.abs(p.level - (level[0] + level[1]) / 2) - Math.abs(q.level - (level[0] + level[1]) / 2)).slice(0, 3).map((q) => q.name); return { id: slug(name), name, level, biome: like ? copy(like.biome) : ['waste'], size: like ? [...like.size] : [160, 130], minutes: 45, monsters: m }; };
  const set = { name: (z, v) => { z.name = v; }, level0: (z, v) => { z.level[0] = v; }, level1: (z, v) => { z.level[1] = v; }, w: (z, v) => { z.size[0] = v; }, h: (z, v) => { z.size[1] = v; }, floors: (z, v) => { if (v > 1) z.floors = v; else delete z.floors; }, minutes: (z, v) => { if (v) z.minutes = v; else delete z.minutes; }, ruins: (z, v) => { if (v) z.ruins = v; else delete z.ruins; }, biome: (z, v) => { z.biome = [v]; }, boss: (z, v) => { if (v.trim()) z.boss = v.trim(); else delete z.boss; } };
  function wire(el) {
    const every = (q, fn) => el.querySelectorAll(q).forEach(fn);
    every('[data-do]', (b) => { b.onclick = () => go(doing[b.dataset.do]); }); every('[data-zone]', (b) => { b.onclick = () => { if (zone(b.dataset.zone)) { choose(b.dataset.zone); $('cp-zone').scrollIntoView({ block: 'nearest' }); } }; }); every('[data-act]', (b) => { b.onclick = () => rename(b); });
    every('[data-add]', (b) => { b.onclick = () => { const a = acts().find((q) => q.id === b.dataset.add), end = a.zones[a.zones.length - 1], from = a.zones[a.zones.length - 2] || end, z = fresh('Zona nova', [from.level[0], Math.max(from.level[1], end.level[0])], from); a.zones.splice(a.zones.length - 1, 0, z); st.at = z.id; st.floor = 0; renew(); const i = $('cp-zone').querySelector('.cp-name'); i.focus(); i.select(); }; });
    every('[data-move]', (b) => { b.onclick = () => { const a = actOf(st.at), i = a.zones.findIndex((z) => z.id === st.at), [z] = a.zones.splice(i, 1); a.zones.splice(i + Number(b.dataset.move), 0, z); renew(); }; });
    every('[data-f]', (i) => { const f = i.dataset.f, text = ['name', 'biome', 'boss'].includes(f); i.oninput = () => { const z = pick(), was = z.id; set[f](z, text ? i.value : Math.round(Number(i.value) || 0)); if (f === 'name') { const en = st.en[was]; if (!st.d.spec.campaign.continents.some((c) => c.acts.some((a) => a.zones.some((q) => q.id === was)))) { z.id = ''; z.id = slug(i.value); st.at = z.id; delete st.en[was]; st.en[z.id] = en; el.querySelectorAll('[data-en]').forEach((e) => { e.dataset.en = z.id; }); } } touched(z.id); }; i.onblur = () => { if (late) { late = false; setTimeout(() => { if (!$('cp-zone').contains(document.activeElement) || !document.activeElement.matches('input, select')) sheet(); else late = true; }, 0); } }; });
    every('[data-en]', (i) => { i.oninput = () => { st.en[i.dataset.en] = i.value; soon(); }; });
    every('[data-flag]', (c) => { c.onchange = () => { const z = pick(), k = c.dataset.flag; if (c.checked) z[k] = true; else delete z[k]; if (k === 'waterfalls' && c.checked && !z.plateaus) z.plateaus = true; if (k === 'plateaus' && !c.checked) delete z.waterfalls; sheet(); touched(z.id); }; });
    every('[data-less]', (b) => { b.onclick = () => { const z = pick(); if (z.monsters.length < 2) { B().toast('A zona precisa de um monstro.', true); return; } z.monsters = z.monsters.filter((m) => m.toLowerCase() !== b.dataset.less.toLowerCase()); renew(); }; });
    every('#cp-mon', (i) => { i.onchange = () => { const z = pick(), m = st.d.monsters.find((q) => q.name.toLowerCase() === i.value.trim().toLowerCase()); if (!m) { B().toast('Escolha um monstro da lista.', true); return; } if (!z.monsters.some((q) => q.toLowerCase() === m.name.toLowerCase())) z.monsters.push(m.name); renew(); }; });
    every('[data-floor]', (b) => { b.onclick = () => { st.floor = Number(b.dataset.floor); sheet(); }; }); every('#cp-q', (i) => { i.oninput = () => { st.q = i.value.trim(); tree(); }; });
  }
  /** a chapter's and its city's name, edited where it stands */
  function rename(b) {
    const a = acts().find((q) => q.id === b.dataset.act), box = b.parentElement, form = document.createElement('div'); form.className = 'cp-form';
    form.innerHTML = `<label class="obj-f"><span>Capítulo</span><input class="input" maxlength="60" data-k="name" value="${esc(a.name)}"></label><label class="obj-f"><span>Capítulo em inglês</span><input class="input" maxlength="60" data-e="${a.id}" value="${esc(st.en[a.id] || '')}"></label>${a.city ? `<label class="obj-f"><span>Cidade</span><input class="input" maxlength="60" data-k="city" value="${esc(a.city.name)}"></label><label class="obj-f"><span>Cidade em inglês</span><input class="input" maxlength="60" data-e="${a.city.id}" value="${esc(st.en[a.city.id] || '')}"></label><label class="obj-f"><span>Casas</span><input class="input" type="number" min="1" max="200" data-k="houses" value="${a.city.houses || 4}"></label><label class="obj-f"><span>Lojas</span><input class="input" type="number" min="0" max="4" data-k="shops" value="${a.city.shops === undefined ? 2 : a.city.shops}"></label>` : `<button type="button" class="btn-chip" data-k="found">Dar uma cidade a este capítulo</button>`}<button type="button" class="btn-chip" data-k="ok">Fechar</button>`;
    b.replaceWith(form); form.querySelectorAll('input').forEach((i) => { i.oninput = () => { const k = i.dataset.k; if (i.dataset.e) st.en[i.dataset.e] = i.value; else if (k === 'name') a.name = i.value; else if (k === 'city') a.city.name = i.value; else a.city[k] = Math.round(Number(i.value) || 0); st.stale = true; show(); }; }); const first = form.querySelector('input'); first.focus();
    form.querySelectorAll('button').forEach((q) => { q.onclick = () => { if (q.dataset.k === 'found') { const name = `Cidade de ${a.name.replace(/^.*?: /, '')}`; a.city = { id: slug(name), name: name.slice(0, 60), size: [110, 96], plaza: [40, 40], shops: 1, houses: 6, biome: ['forest'] }; } renew(); }; }); if (!box) renew();
  }
  window.ForgeCampaign = { activate, state: st };
  window.addEventListener('resize', () => { if (st.d && !$('view-campaign').classList.contains('hidden')) map(); });
})();
