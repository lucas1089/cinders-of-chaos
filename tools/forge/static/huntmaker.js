/* Cinders Forge: a whole hunt in one go (O1086). Six steps: the idea (a sentence can fill all of them,
   O1152), the place, the loot, the tale, an NPC and a scene, the check. Nothing is written before
   the last one. What is right or wrong comes from core/hunt_store.py, which asks the world generator and the server's own rules. */
(() => {
  'use strict';
  const B = () => window.ForgeBridge, M = () => window.ForgeMaker, $ = (id) => document.getElementById(id), esc = (s) => B().esc(String(s === undefined || s === null ? '' : s)), go = (fn) => M().go(fn), copy = (v) => JSON.parse(JSON.stringify(v));
  const st = { d: null, b: null, out: null, step: 0, wait: 0, asked: 0, stale: false, busy: '', made: null, floor: 0, own: new Set(), fit: '', saved: null, error: '' };
  const STEPS = ['Ideia', 'Lugar', 'Saque', 'Missão', 'NPC e cena', 'Conferir'], LAST = 5;
  // the page's own drafts: {z} the zone, {l} the foe at the end
  const DRAFTS = [
    { name: ['O silêncio de {z}', 'The Silence of {z}'], story: ['Os últimos que voltaram de {z} não falam mais. Eles só apontam para o sul e escrevem o mesmo nome no chão: {l}. Abra caminho entre as criaturas de lá e descubra o que fez tanta gente calar.', 'The last ones to come back from {z} no longer speak. They only point south and write the same name on the ground: {l}. Cut a way through the creatures there and learn what made so many go quiet.'], outro: ['Hoje um deles falou. Disse o seu nome. Vou escrever os dois na mesma página.', 'Today one of them spoke. They said your name. I will write both on the same page.'] },
    { name: ['A dívida de {l}', 'The Debt of {l}'], story: ['Tenho um registro antigo de {z}, assinado por {l}. Ele prometeu guardar o lugar e deixou entrar tudo o que devia ficar do lado de fora. Limpe a passagem e cobre a promessa.', 'I hold an old record of {z}, signed by {l}. It was a promise to guard the place, and everything that should stay outside was let in. Clear the way and collect on that promise.'], outro: ['Risquei a assinatura. A página ficou mais leve, e {z} também.', 'I have struck the signature out. The page is lighter for it, and so is {z}.'] },
    { name: ['Cinzas de {z}', 'Ashes of {z}'], story: ['O vento trouxe cinza de {z} por três noites, e não há fogo lá. É {l} que respira assim. As criaturas em volta já aprenderam a caçar nessa névoa. Aprenda mais rápido que elas.', 'For three nights the wind has carried ash from {z}, and there is no fire there. It is {l}, breathing. The creatures around it have learned to hunt in that haze. Learn faster than they did.'], outro: ['O vento de hoje cheira a chuva. Faz anos que não escrevo essa frase.', 'Today the wind smells of rain. I have not written that sentence in years.'] },
  ];
  // who speaks of the hunt in the nearest city and the scene on finding the place; {a} and {b} are its levels
  const FOLK = ['Maelis Thorne', 'Corvin Ashby', 'Ysolde Marr', 'Bram Holloway', 'Ilva Greymantle', 'Teodric Vale', 'Sunniva Crane', 'Osric Dunmore', 'Petra Winlow', 'Aldous Fenn', 'Runa Coldwell', 'Jorah Pike'];
  const DRESS = [{ type: 130, head: 95, body: 94, legs: 114, feet: 114 }, { type: 128, head: 114, body: 95, legs: 114, feet: 115 }, { type: 136, head: 78, body: 88, legs: 114, feet: 114 }, { type: 134, head: 57, body: 79, legs: 95, feet: 95 }];
  const TALK = {
    greet: ['Que bom ver gente viva, |PLAYERNAME|. Pergunte do {lugar} ou do {perigo}.', 'Good to see a living face, |PLAYERNAME|. Ask me of the {place} or the {danger}.'], farewell: ['Volte inteiro, |PLAYERNAME|.', 'Come back whole, |PLAYERNAME|.'], walkaway: ['Outro que sai correndo.', 'Another one who runs off.'],
    place: ['{z} fica longe das estradas boas. Quem tem do nível {a} ao {b} encontra caça lá. A Arquivista paga por notícias do lugar.', '{z} lies far from the good roads. Those of level {a} to {b} find prey there. The Archivist pays for word of it.'], foe: ['Chamam aquilo de {l}. Não vá até o fundo antes de aprender como as crias dele atacam.', 'They call it {l}. Do not go to the bottom before you learn how its brood fights.'],
  };
  const TOLD = { title: ['{z}', '{z}'], line: ['Mais um que veio para ficar.', 'One more who came to stay.'] };
  const LORDS = ['Old {w}', 'Gravemaw of the {w}', '{w} the Unburied', 'The {w} Warden'];
  const low = (s) => String(s || '').toLowerCase(), z = () => st.b.zone, q = () => st.b.quest, mon = (n) => st.d.monsters.find((m) => low(m.name) === low(n)), old = () => (z().id ? st.d.acts.flatMap((a) => a.zones).find((v) => v.id === z().id) : null);
  const band = () => (old() ? old().level : z().level), zoneName = () => (old() ? old().name : z().name.trim()), zoneEn = () => (old() ? old().en : (z().en || '').trim()) || zoneName();
  function worth(level) {
    const c = st.d.curve; let i = c.findIndex((r) => level <= r[0]); if (i < 0) return c[c.length - 1].slice(1); if (i === 0) return c[0].slice(1);
    const a = c[i - 1], b = c[i], f = (level - a[0]) / (b[0] - a[0]); return [1, 2, 3].map((k) => a[k] + (b[k] - a[k]) * f);
  }
  const nice = (v) => { const n = Math.floor(v), s = 10 ** Math.max(0, String(n).length - 2); return Math.floor(n / s) * s; };
  /** the chapter whose levels hold the band best, a later one when two do */
  function chapter(level) { const mid = (level[0] + level[1]) / 2; return st.d.acts.slice().sort((a, b) => (mid < a.level[0] ? a.level[0] - mid : mid > a.level[1] ? mid - a.level[1] : 0) - (mid < b.level[0] ? b.level[0] - mid : mid > b.level[1] ? mid - b.level[1] : 0))[0].id; }
  const near = () => { const [a, b] = band(); return st.d.monsters.filter((m) => m.level >= a * 0.7 - 5 && m.level <= b * 1.35 + 5); };
  function blank() {
    return { zone: { act: '', name: '', en: '', level: [100, 140], biome: 'cave', size: [168, 140], floors: 1, monsters: [] }, items: [], chance: 1000, each: 1, seed: undefined,
      quest: { name: { pt: '', en: '' }, story: { pt: '', en: '' }, outro: { pt: '', en: '' }, faction: 'vigil', count: 60, lord: '', lordOf: '', xpLevels: 0, gold: 0, rep: 0, level: 0 } };
  }
  // ---------------------------------------------------------------- what the page fills in until the person does
  function fill() {
    if (!old()) {
      if (!st.own.has('act')) z().act = chapter(z().level);
      if (!st.own.has('monsters')) { const mid = (band()[0] + band()[1]) / 2, fams = new Map(), pick = []; for (const m of near().sort((a, b) => Math.abs(a.level - mid) - Math.abs(b.level - mid))) { if (pick.length > 2) break; if ((fams.get(m.family) || 0) < 1 || pick.length < 1) { pick.push(m.name); fams.set(m.family, (fams.get(m.family) || 0) + 1); } } z().monsters = pick; }
    }
    const lives = monsters(), [gold, xp, rep] = worth(q().level || band()[0]);
    if (!st.own.has('gold')) q().gold = nice(gold); if (!st.own.has('xpLevels')) q().xpLevels = Math.floor(xp * 100) / 100; if (!st.own.has('rep')) q().rep = nice(rep);
    if (!lives.some((m) => low(m) === low(q().lordOf))) q().lordOf = lives.slice().sort((a, b) => ((mon(b) || {}).level || 0) - ((mon(a) || {}).level || 0))[0] || '';
    if (!st.own.has('lord') && q().lordOf) { const w = q().lordOf.split(' ').pop(); q().lord = LORDS[zoneName().length % LORDS.length].replace('{w}', w.charAt(0).toUpperCase() + w.slice(1)); }
    if (!st.own.has('text') && zoneName()) draft(zoneName().length % DRAFTS.length);
    if (st.b.npc && !st.own.has('npc')) Object.assign(st.b.npc, told(TALK)); if (st.b.scene && !st.own.has('scene')) Object.assign(st.b.scene, told(TOLD));
  }
  const told = (t) => Object.fromEntries(Object.entries(t).map(([k, two2]) => { const put = (s, name) => s.replaceAll('{z}', name).replaceAll('{l}', q().lord).replaceAll('{a}', band()[0]).replaceAll('{b}', band()[1]); return [k, { pt: put(two2[0], zoneName()), en: put(two2[1], ascii(zoneEn())) }]; }));
  const ascii = (s) => s.normalize('NFD').replace(/[^\x20-\x7e]/g, '');
  function someone() { const free = FOLK.filter((n) => !st.d.folk.includes(low(n))), n = zoneName().length; return { name: free[n % Math.max(1, free.length)] || '', look: { ...DRESS[n % DRESS.length] } }; }
  const draft = (n) => { const put = (t, name) => t.replaceAll('{z}', name).replaceAll('{l}', q().lord); st.draft = n; for (const k of ['name', 'story', 'outro']) q()[k] = { pt: put(DRAFTS[n][k][0], zoneName()), en: put(DRAFTS[n][k][1], zoneEn()) }; };
  const monsters = () => (old() ? (st.out && st.out.zone === old().id && st.out.fact.monsters ? st.out.fact.monsters.map((m) => m.name) : []) : z().monsters);
  // ---------------------------------------------------------------- asking
  const land = () => JSON.stringify({ ...z(), en: '' }), shape = () => land() + st.b.seed;
  const ready = () => zoneName().length > 2 && (old() || z().monsters.length > 0);
  function soon() { fill(); st.stale = true; if (st.made) st.made.old = st.made.key !== shape(); side(); clearTimeout(st.wait); st.wait = setTimeout(() => go(ask), 600); }
  async function ask() {
    if (!ready()) { st.stale = false; st.out = null; side(); return; }
    const mine = ++st.asked, { ok, data } = await M().post('hunt', 'play', st.b); if (mine !== st.asked || !$('hm-side')) return;
    st.error = ok ? '' : data.error; if (ok) st.out = data; st.stale = false;
    if (ok && old() && !q().lordOf) { fill(); if (q().lordOf) { soon(); return; } }
    const key = land();
    if (ok && data.problems.some((t) => t.includes('encaixe')) && st.fit !== key) { st.fit = key; await fit(); return; }
    side(); if (st.step === 1 || st.step === 2 || st.step === LAST) { const a = document.activeElement; if (!a || !$('hm-step').contains(a) || !a.matches('input, select, textarea')) step(); }
  }
  /** another place on the map for every area, looked for once by itself for each new shape of the zone */
  async function fit() { st.busy = 'Procurando lugar no mapa.'; side(); try { st.b.seed = (await M().must('hunt', 'seed', st.b)).seed; st.busy = ''; await ask(); } catch (e) { B().toast(e.message, true); } finally { st.busy = ''; side(); } }
  // ---------------------------------------------------------------- the frame
  function draw() {
    $('hm-facts').textContent = `${st.d.hunts.length} caçadas feitas aqui, lugar para mais ${st.d.left}`;
    $('hm-body').innerHTML = `<div class="hm-steps" role="tablist">${STEPS.map((s, i) => `<button type="button" role="tab" data-step="${i}">${i + 1}. ${s}</button>`).join('')}</div><div class="hm-two"><div id="hm-step"></div><aside id="hm-side"></aside></div>`;
    $('hm-body').querySelectorAll('[data-step]').forEach((b) => { b.onclick = () => { st.step = Number(b.dataset.step); step(); side(); }; }); step(); side();
  }
  const PLACE = /encaixe|zona|Zona|nível|nome à|tema|tamanho|capítulo|monstro|sem nome em inglês/;
  function side() {
    const el = $('hm-side'); if (!el) return; const o = st.out, n = zoneName(), bad = st.error ? [st.error] : o ? o.problems : [], can = ready() && !st.stale && !st.busy && !bad.length;
    $('hm-body').querySelectorAll('[data-step]').forEach((b) => { const on = Number(b.dataset.step) === st.step; b.classList.toggle('active', on); b.setAttribute('aria-selected', on); });
    const act = st.d.acts.find((a) => (old() ? a.zones.some((v) => v.id === z().id) : a.id === z().act));
    el.innerHTML = `<h3>${esc(n || 'Sem nome ainda')}</h3><dl class="cp-dl"><div><dt>Níveis</dt><dd>${band().join(' a ')}</dd></div><div><dt>Capítulo</dt><dd>${esc(act ? act.name : '')}</dd></div><div><dt>Monstros</dt><dd>${esc(monsters().join(', ') || 'nenhum')}</dd></div><div><dt>Saque novo</dt><dd>${st.b.items.length ? `${st.b.items.length} itens` : 'nenhum'}</dd></div><div><dt>Inimigo do fim</dt><dd>${esc(q().lord || 'sem nome')}</dd></div><div><dt>Missão</dt><dd>${esc(q().name.pt || 'sem nome')}</dd></div></dl>
      <p class="${st.busy || st.stale ? 'muted' : bad.length ? 'lf-bad-t' : can ? 'lf-ok-t' : 'muted'}">${esc(st.busy || (!ready() ? 'Falta o nome do lugar.' : st.stale ? 'Conferindo.' : bad.length ? `${bad.length} para resolver` : 'Tudo certo até aqui.'))}</p>
      <div class="val-list">${st.stale || st.busy ? '' : bad.map((t) => `<div class="val-row err">✗ ${esc(t)}${t.includes('encaixe') ? ' <button type="button" class="btn-chip" data-hm="fit">Procurar de novo</button>' : ''}</div>`).join('')}</div>
      <div class="lp-tools">${st.step ? '<button type="button" class="btn btn-ghost btn-sm" data-hm="back">Voltar</button>' : ''}${st.step < LAST ? '<button type="button" class="btn btn-primary btn-sm" data-hm="next">Próximo passo</button>' : ''}</div>`;
    el.querySelectorAll('[data-hm]').forEach((b) => { b.onclick = () => go(doing[b.dataset.hm]); });
    $('hm-body').querySelectorAll('[data-need]').forEach((b) => { b.disabled = !can; });
  }
  // ---------------------------------------------------------------- the steps
  const num = (path, label, v, lo, hi, step1) => `<label class="obj-f"><span>${label}</span><input class="input" type="number" data-n="${path}" min="${lo}" max="${hi}"${step1 ? ` step="${step1}"` : ''} value="${v}"></label>`;
  const pic = (n) => `<img alt="" loading="lazy" src="/api/sprite/monster?m=${encodeURIComponent(n)}&look=${(mon(n) || {}).look || 0}">`;
  const two = (k, label, area) => `<fieldset class="hm-two-lang"><legend>${label}</legend>${[['pt', 'Português'], ['en', 'Inglês']].map(([n, t]) => `<label class="obj-f"><span>${t}</span>${area ? `<textarea class="input" rows="4" data-t="${k}.${n}">${esc(q()[k][n])}</textarea>` : `<input class="input" maxlength="60" data-t="${k}.${n}" value="${esc(q()[k][n])}">`}</label>`).join('')}</fieldset>`;
  const VIEW = [
    () => `<h2>Que caçada é esta?</h2>
      <div class="hm-words"><label class="obj-f"><span>Descreva numa frase</span><textarea class="input" id="hm-text" rows="2" maxlength="600" placeholder="Pântano amaldiçoado, nível 300 a 350, com mortos-vivos e um rio, chefe Old Mirethroat">${esc(st.text || '')}</textarea></label>
        <div class="lp-tools"><button type="button" class="btn btn-secondary btn-sm" data-hm="words">Montar pela frase</button><span class="muted">Preenche tudo: lugar, monstros, missão, NPC e cena. Depois você muda o que quiser.</span></div>
        ${st.read ? `<dl class="cp-dl">${st.read.said.map(([k, v]) => `<div><dt>${esc(k)}</dt><dd>${esc(v)}</dd></div>`).join('')}</dl>${st.read.missed.length ? `<div class="val-row warn">! Não usei estas palavras: ${esc(st.read.missed.join(', '))}.</div>` : ''}` : ''}</div>
      <label class="obj-f"><span>Onde ela acontece</span><select class="input" id="hm-where"><option value="">Num lugar novo</option>${st.d.acts.map((a) => `<optgroup label="${esc(a.name)}">${a.zones.map((v) => `<option value="${v.id}"${v.id === z().id ? ' selected' : ''}>${esc(v.name)}, nível ${v.level.join(' a ')}</option>`).join('')}</optgroup>`).join('')}</select></label>
      ${old() ? '<p class="muted">O lugar e os monstros já existem e não mudam. Você acrescenta o saque e a missão.</p>' : `<label class="obj-f"><span>Nome do lugar</span><input class="input" id="hm-name" maxlength="60" placeholder="Brejo das Vozes" value="${esc(z().name)}"></label>
      <label class="obj-f"><span>Nome em inglês</span><input class="input" id="hm-en" maxlength="60" placeholder="Mire of Voices" value="${esc(z().en)}"></label>
      <div class="obj-nums cp-nums">${num('level0', 'Do nível', z().level[0], 1, 2500)}${num('level1', 'Até o nível', z().level[1], 1, 2500)}</div>
      <label class="obj-f"><span>Tema</span><select class="input" id="hm-biome">${Object.entries(st.d.biomes).sort((a, b) => a[1].localeCompare(b[1])).map(([k, t]) => `<option value="${k}"${k === z().biome ? ' selected' : ''}>${esc(t)}</option>`).join('')}</select></label>`}
      ${st.d.hunts.length ? `<h3>Caçadas feitas aqui</h3><ul class="hm-made">${st.d.hunts.map((h) => `<li><span><b>${esc(h.name.pt)}</b><small>${esc(h.zoneName)}, nível ${h.level}. Inimigo: ${esc(h.lord.name)}</small></span><button type="button" class="btn-chip" data-edit="${h.key}">Mudar</button><button type="button" class="btn-chip" data-drop="${h.key}">Tirar a missão</button></li>`).join('')}</ul>` : ''}`,
    () => { if (old()) return `<h2>Lugar</h2><p>${esc(old().name)} já está no mundo. Para mudar o mapa ou os monstros, use a aba Campanha.</p><div class="cp-mons">${monsters().map((n) => `<span class="cp-mon">${pic(n)}<span>${esc(n)}</span></span>`).join('')}</div>`;
      const L = st.d.limits, f = (st.out && st.out.fact) || {}, lives = z().monsters;
      return `<h2>Lugar e monstros</h2><div class="obj-nums cp-nums">${num('w', 'Largura', z().size[0], ...L.size)}${num('h', 'Altura', z().size[1], ...L.size)}${num('floors', 'Andares', z().floors, 1, L.floors)}<label class="obj-f"><span>Capítulo</span><select class="input" id="hm-act">${st.d.acts.map((a) => `<option value="${a.id}"${a.id === z().act ? ' selected' : ''}>${esc(a.name)}, ${a.level.join(' a ')}</option>`).join('')}</select></label></div>
      <div class="lp-tools">${[['water', 'Rio ou lago'], ['plateaus', 'Platôs']].map(([k, t]) => `<label class="lf-bool"><input type="checkbox" data-flag="${k}"${z()[k] ? ' checked' : ''}> ${t}</label>`).join('')}</div>
      <h3>Monstros</h3><div class="cp-mons">${lives.map((n) => `<span class="cp-mon">${pic(n)}<span>${esc(n)}<small>Nível ${(mon(n) || {}).level || '?'}</small></span><button type="button" class="btn-chip" data-less="${esc(n)}" aria-label="Tirar ${esc(n)}">×</button></span>`).join('')}</div>
      <div class="lp-tools"><input class="input" id="hm-mon" list="hm-mons" placeholder="Pôr um monstro"${lives.length >= L.monsters ? ' disabled' : ''}><datalist id="hm-mons">${near().map((m) => `<option value="${esc(m.name)}">Nível ${m.level}</option>`).join('')}</datalist></div>
      ${(f.bad || []).map((b) => `<div class="val-row ${b.stop ? 'err' : 'warn'}">${b.stop ? '✗' : '!'} ${esc(b.text)}</div>`).join('')}
      <div class="lp-tools"><button type="button" class="btn btn-secondary btn-sm" data-hm="make" data-need>Montar o mapa</button><span class="muted">Gera o mapa de verdade e audita. Leva segundos.</span></div><div id="hm-job"></div><div id="hm-map">${made()}</div>`; },
    () => { const has = new Set(st.b.items), o = st.out, fams = new Set(monsters().map((n) => (mon(n) || {}).family)), cats = st.d.categories, fits = (i) => { const c = cats.find((k) => k.key === i.category); return !c || !c.theme.length || c.theme.some((f) => fams.has(f)); };
      const word = low(st.word), list = st.d.items.filter((i) => !has.has(i.id) && (word ? low(`${i.name} ${i.pt}`).includes(word) : fits(i))).sort((a, b) => Math.abs((a.level || band()[0]) - band()[0]) - Math.abs((b.level || band()[0]) - band()[0]) || a.id - b.id).slice(0, 60), it = (i, on) => `<button type="button" class="hm-item${on ? ' active' : ''}" data-item="${i.id}" title="${esc(i.name)}"><img alt="" loading="lazy" src="/api/sprite/item?id=${i.id}"><span>${esc(i.pt || i.name)}</span></button>`;
      return `<h2>Saque</h2><p class="muted">Só aparecem itens que nenhum monstro derruba hoje. O preço sai do ouro de uma hora de caça. Este passo é opcional.</p><div class="lp-tools"><button type="button" class="btn btn-secondary btn-sm" data-hm="loot">Escolher por mim</button>${st.b.items.length ? '<button type="button" class="btn-chip" data-hm="noloot">Tirar tudo</button>' : ''}</div><div class="obj-nums cp-nums">${num('chance', 'Chance, em %', st.b.chance / 1000, 0.02, 100, 0.01)}${num('each', 'Monstros por item', st.b.each, 1, 6)}</div>
      ${st.b.items.length ? `<h3>Escolhidos</h3><div class="hm-items">${st.d.items.filter((i) => has.has(i.id)).map((i) => it(i, true)).join('')}</div>` : ''}
      ${o && st.b.items.length && !st.stale ? `<div class="lf-scroll"><table class="lp-table"><thead><tr><th>Monstro</th><th>Derruba</th><th>Ouro a mais por hora</th></tr></thead><tbody>${o.drops.map((r) => { const s = o.sums[r.monster]; return `<tr><td>${esc(r.monster)}</td><td>${r.items.map(([i, c]) => { const d = st.d.items.find((v) => v.id === i); return `${esc(d ? d.pt || d.name : i)} <small>${String(c / 1000).replace('.', ',')}%, ${B().fmtNum(o.prices[i] || 0)} de ouro</small>`; }).join('<br>')}</td><td>${s ? `${B().fmtNum(s.gold)} <small>${String(s.share).replace('.', ',')}% da hora</small>` : ''}</td></tr>`; }).join('')}</tbody></table></div>` : ''}
      <h3>Itens parados</h3><input class="input" id="hm-word" type="search" placeholder="Procurar item" value="${esc(st.word || '')}"><div class="hm-items">${list.map((i) => it(i, false)).join('') || '<p class="muted">Nada com esse nome.</p>'}</div>`; },
    () => `<h2>Missão da Arquivista</h2><p class="muted">O jogador mata as criaturas do lugar, enfrenta o inimigo do fim no ponto marcado e volta para contar. O inimigo é uma versão forte e com nome de um monstro da zona. Chefe com luta própria se faz na aba Campanha, no fim de um capítulo.</p>
      <div class="obj-nums cp-nums"><label class="obj-f"><span>Inimigo do fim</span><input class="input" data-t="lord" maxlength="40" value="${esc(q().lord)}"></label><label class="obj-f"><span>Feito de</span><select class="input" id="hm-lord">${monsters().map((n) => `<option${low(n) === low(q().lordOf) ? ' selected' : ''}>${esc(n)}</option>`).join('')}</select></label>${num('count', 'Quantos matar', q().count, 10, 200)}${num('qlevel', 'Nível mínimo', q().level || band()[0], ...band())}<label class="obj-f"><span>Facção</span><select class="input" id="hm-faction">${Object.entries(st.d.factions).map(([k, t]) => `<option value="${k}"${k === q().faction ? ' selected' : ''}>${esc(t)}</option>`).join('')}</select></label></div>
      <div class="lp-tools"><button type="button" class="btn btn-secondary btn-sm" data-hm="draft">Outro rascunho de texto</button><span class="muted">Os textos abaixo são um começo. Reescreva à vontade.</span></div>${two('name', 'Nome')}${two('story', 'História', true)}${two('outro', 'Fala do fim', true)}
      <h3>Recompensa</h3><div class="obj-nums cp-nums">${num('gold', 'Ouro no banco', q().gold, 0, 99999999)}${num('xpLevels', 'Partes do próximo nível', q().xpLevels, 0, 5, 0.05)}${num('rep', 'Reputação', q().rep, 0, 99999)}</div>${st.out ? `<p class="muted">As histórias deste nível pagam perto de ${B().fmtNum(st.out.worth.gold)} de ouro, ${String(st.out.worth.xpLevels).replace('.', ',')} do próximo nível e ${B().fmtNum(st.out.worth.rep)} de reputação.</p>` : ''}`,
    () => { const n = st.b.npc, s = st.b.scene, pair = (o, k, label, area, most) => `<fieldset class="hm-two-lang"><legend>${label}</legend>${[['pt', 'Português'], ['en', 'Inglês']].map(([g, t]) => `<label class="obj-f"><span>${t}</span>${area ? `<textarea class="input" rows="3" maxlength="${most}" data-more="${o}.${k}.${g}">${esc(st.b[o][k][g])}</textarea>` : `<input class="input" maxlength="${most}" data-more="${o}.${k}.${g}" value="${esc(st.b[o][k][g])}">`}</label>`).join('')}</fieldset>`;
      return `<h2>NPC e cena</h2><p class="muted">Os dois são opcionais. Depois de gravar, cada um se muda na sua aba: NPCs e Cutscenes.</p>
      <label class="lf-bool"><input type="checkbox" data-part="npc"${n ? ' checked' : ''}> Alguém na cidade mais perto fala do lugar</label>
      ${n ? `<div class="hm-folk"><img alt="Aparência do NPC" src="/api/sprite/outfit?look=${n.look.type}&dir=s&phase=0&head=${n.look.head}&body=${n.look.body}&legs=${n.look.legs}&feet=${n.look.feet}"><label class="obj-f"><span>Nome do NPC</span><input class="input" id="hm-folk" maxlength="30" value="${esc(n.name)}"></label><button type="button" class="btn-chip" data-hm="dress">Outra aparência</button></div>${pair('npc', 'greet', 'Saudação', true, 240)}${pair('npc', 'place', 'Sobre o lugar', true, 240)}${pair('npc', 'foe', 'Sobre o inimigo', true, 240)}${pair('npc', 'farewell', 'Despedida', false, 240)}${pair('npc', 'walkaway', 'Se o jogador vai embora', false, 240)}` : ''}
      <label class="lf-bool"><input type="checkbox" data-part="scene"${s ? ' checked' : ''}> Uma cena quando o jogador descobre o lugar</label>
      ${s ? `<p class="muted">A tela escurece, a câmera sobe, o inimigo do fim aparece, fala e some. Dura 10 segundos e pode ser pulada.</p>${pair('scene', 'title', 'Legenda', false, 240)}${pair('scene', 'line', 'Fala do inimigo', false, 240)}` : ''}`; },
    () => { const o = st.out, W = { 'campaign_world.json': 'o mundo da campanha', 'forge_hunts_config.lua': 'a missão', 'forge_loot_config.lua': 'o saque', 'item_price_rules.csv': 'os preços', 'cutscene_config.lua': 'a cena', 'forge_npcs_config.lua': 'o NPC' }, SMALL = /campaign_place_names|chaos_place_names|i18n_strings|data\/npc\//;
      return `<h2>Conferir e gravar</h2>${o ? `<p>Vai mudar: ${o.changed.filter((r) => !SMALL.test(r)).map((r) => W[r.split('/').pop()] || esc(r)).join(', ') || 'nada'}.</p>${o.notes.map((t) => `<div class="val-row warn">! ${esc(t)}</div>`).join('')}` : ''}${o && o.moved ? (st.made && !st.made.old ? (st.made.told.length ? '<div class="val-row err">✗ O mapa não passou na auditoria. Veja o passo Lugar.</div>' : '<div class="val-row ok">✓ O mapa do lugar passou na auditoria.</div>') : '<div class="val-row warn">! O mapa do lugar ainda não foi montado. <button type="button" class="btn-chip" data-hm="make" data-need>Montar agora</button></div>') : ''}
      <div class="lp-tools"><button type="button" class="btn btn-secondary" data-hm="try" data-need>Testar numa cópia</button><button type="button" class="btn btn-primary" data-hm="save" data-need>Ver e gravar tudo</button></div><div id="hm-job"></div>
      ${st.saved ? `<div class="hm-done"><h3>Gravado</h3><p>A missão aparece no jogo quando o mundo novo da campanha for instalado. Antes disso ela fica guardada e ninguém a vê.</p><div class="lp-tools"><button type="button" class="btn btn-primary" data-hm="publish">Publicar</button><button type="button" class="btn btn-ghost" data-hm="again">Fazer outra caçada</button></div></div>` : ''}`; },
  ];
  function made() {
    const r = st.made; if (!r) return ''; const p = r.pictures;
    return `<div class="cp-made"><div><canvas id="hm-pic"></canvas>${p.length > 1 ? `<div class="chip-row">${p.map((v, k) => `<button type="button" class="btn-chip${k === st.floor ? ' active' : ''}" data-floor="${k}">Andar ${k + 1}</button>`).join('')}</div>` : ''}</div><div><p class="${r.told.length ? 'lf-bad-t' : 'lf-ok-t'}">${r.told.length ? 'Não passou na auditoria.' : 'Passou na auditoria.'}${r.old ? ' O lugar pode ter mudado depois disso.' : ''}</p>${r.told.map((t) => `<div class="val-row err">✗ ${esc(t)}</div>`).join('')}<dl class="cp-dl"><div><dt>Chão para andar</dt><dd>${B().fmtNum(r.walkable)} casas</dd></div><div><dt>Monstros</dt><dd>${r.monsters_per_copy}</dd></div><div><dt>Volta completa</dt><dd>${r.sweep} s</dd></div></dl></div></div>`;
  }
  function paint() {
    const c = $('hm-pic'); if (!c || !st.made) return; const p = st.made.pictures[Math.min(st.floor, st.made.pictures.length - 1)], w = Math.max(...p.rows.map((r) => r.length)), h = p.rows.length, k = Math.max(2, Math.floor(420 / Math.max(w, h))), col = { '.': '#8d7f68', '~': '#4a6b57', '#': '#3a332b', m: '#e0a23c', B: '#e0523c' }, g = c.getContext('2d'); c.width = w * k; c.height = h * k;
    p.rows.forEach((r, y) => { for (let x = 0; x < r.length; x += 1) if (col[r[x]]) { g.fillStyle = col[r[x]]; g.fillRect(x * k, y * k, k, k); } });
  }
  const NUM = { level0: (v) => { z().level[0] = v; }, level1: (v) => { z().level[1] = v; }, w: (v) => { z().size[0] = v; }, h: (v) => { z().size[1] = v; }, floors: (v) => { z().floors = v; }, chance: (v) => { st.b.chance = Math.round(v * 1000); }, each: (v) => { st.b.each = v; }, count: (v) => { q().count = v; }, qlevel: (v) => { q().level = v; }, gold: (v) => { q().gold = v; }, xpLevels: (v) => { q().xpLevels = v; }, rep: (v) => { q().rep = v; } };
  function step() {
    const el = $('hm-step'); if (!el) return; const job = $('hm-job') ? $('hm-job').innerHTML : '', at = window.scrollY; el.innerHTML = VIEW[st.step](); if (st.busy && $('hm-job')) $('hm-job').innerHTML = job; window.scrollTo(0, at); paint();
    const every = (s, fn) => el.querySelectorAll(s).forEach(fn), on = (id, fn, ev) => { const i = $(id); if (i) i[ev || 'onchange'] = () => fn(i.value); }, again = () => { soon(); step(); };
    every('[data-hm]', (b) => { b.onclick = () => go(doing[b.dataset.hm]); });
    every('[data-n]', (i) => { i.oninput = () => { const k = i.dataset.n, v = Number(i.value) || 0; if (['gold', 'xpLevels', 'rep'].includes(k)) st.own.add(k); NUM[k](['chance', 'xpLevels'].includes(k) ? v : Math.round(v)); soon(); }; });
    every('[data-t]', (i) => { i.oninput = () => { const [k, n] = i.dataset.t.split('.'); if (n) { q()[k][n] = i.value; st.own.add('text'); } else { q()[k] = i.value; st.own.add(k); } soon(); }; });
    every('[data-more]', (i) => { i.oninput = () => { const [o, k, n] = i.dataset.more.split('.'); st.b[o][k][n] = i.value; st.own.add(o); soon(); }; });
    every('[data-part]', (c) => { c.onchange = () => { const k = c.dataset.part; if (c.checked) { st.b[k] = k === 'npc' ? someone() : {}; st.own.delete(k); } else delete st.b[k]; again(); }; });
    on('hm-folk', (v) => { st.b.npc.name = v; soon(); }, 'oninput'); on('hm-text', (v) => { st.text = v; }, 'oninput');
    every('[data-flag]', (c) => { c.onchange = () => { if (c.checked) z()[c.dataset.flag] = true; else delete z()[c.dataset.flag]; soon(); }; });
    every('[data-less]', (b) => { b.onclick = () => { st.own.add('monsters'); z().monsters = z().monsters.filter((n) => n !== b.dataset.less); again(); }; });
    every('[data-item]', (b) => { b.onclick = () => { const i = Number(b.dataset.item); st.b.items = st.b.items.includes(i) ? st.b.items.filter((v) => v !== i) : [...st.b.items, i]; again(); }; });
    every('[data-floor]', (b) => { b.onclick = () => { st.floor = Number(b.dataset.floor); step(); }; });
    every('[data-edit]', (b) => { b.onclick = () => edit(b.dataset.edit); }); every('[data-drop]', (b) => { b.onclick = () => go(() => M().save('hunt', { drop: b.dataset.drop }, renew)); });
    on('hm-where', (v) => { for (const k of ['gold', 'xpLevels', 'rep', 'monsters', 'act']) st.own.delete(k); st.b.zone = v ? { id: v } : blank().zone; st.b.items = []; st.b.key = undefined; st.b.seed = undefined; q().level = 0; q().lordOf = ''; st.out = null; st.made = null; again(); });
    on('hm-name', (v) => { z().name = v; soon(); }, 'oninput'); on('hm-en', (v) => { z().en = v; soon(); }, 'oninput'); on('hm-biome', (v) => { z().biome = v; soon(); }); on('hm-act', (v) => { z().act = v; st.own.add('act'); soon(); }); on('hm-lord', (v) => { q().lordOf = v; soon(); }); on('hm-faction', (v) => { q().faction = v; soon(); });
    on('hm-mon', (v) => { const m = mon(v.trim()); if (!m) { B().toast('Escolha um monstro da lista.', true); return; } st.own.add('monsters'); if (!z().monsters.includes(m.name)) z().monsters.push(m.name); again(); });
    on('hm-word', (v) => { st.word = v.trim(); step(); const i = $('hm-word'); i.focus(); i.setSelectionRange(i.value.length, i.value.length); }, 'oninput');
    side();
  }
  function edit(key) {
    const h = st.d.hunts.find((v) => v.key === key), r = h.rewards; st.b = { ...blank(), key, zone: { id: h.zone }, quest: { name: copy(h.name), story: copy(h.story), outro: copy(h.outro), faction: h.faction, count: h.kill.count, kill: h.kill.monsters, lord: h.lord.name, lordOf: h.lord.monster, level: h.level, top: h.top, xpLevels: r.xpLevels, gold: r.gold, rep: r.rep } }; st.kept = JSON.stringify(st.b);
    st.own = new Set(['text', 'lord', 'gold', 'xpLevels', 'rep']); st.out = null; st.made = null; st.saved = null; st.step = 3; go(async () => { await ask(); step(); });
  }
  async function make() {
    const key = shape(), job = await M().must('campaign', 'zones', { spec: st.out.spec, ids: [st.out.zone] }); st.busy = 'Montando o mapa.'; side(); B().pollJobs();
    try {
      for (;;) {
        await new Promise((r) => setTimeout(r, 1000)); const { data: j } = await B().api(`/api/jobs/${job.id}`);
        if (j.status === 'running' || j.status === 'pending') { if ($('hm-job')) $('hm-job').innerHTML = `<p>Montando o mapa, ${Math.round(j.elapsed)} s.</p>`; continue; }
        if (j.status !== 'passed') throw new Error((j.output || 'Não terminou.').slice(-300)); [st.made] = j.result.zones; st.made.key = key; st.floor = 0; break;
      }
    } finally { st.busy = ''; if ($('hm-job')) $('hm-job').innerHTML = ''; step(); }
    B().toast(st.made.told.length ? 'O mapa não passou na auditoria.' : 'O mapa passou na auditoria.', st.made.told.length > 0);
  }
  const renew = async () => { st.d = await M().load('hunt'); draw(); };
  const doing = {
    fit, make, back: () => { st.step -= 1; step(); side(); $('hm-body').scrollIntoView({ block: 'nearest' }); }, next: () => { if (!st.step && !ready() && zoneName().length < 3) { B().toast('Dê um nome ao lugar.', true); if ($('hm-name')) $('hm-name').focus(); return; } st.step += 1; step(); side(); $('hm-body').scrollIntoView({ block: 'nearest' }); },
    loot: () => { const fams = new Set(monsters().map((n) => (mon(n) || {}).family)), fit1 = st.d.items.filter((i) => { const c = st.d.categories.find((k) => k.key === i.category); return c && c.theme.some((f) => fams.has(f)) && (!i.level || (i.level >= band()[0] * 0.7 && i.level <= band()[1] * 1.3)); }), n = Math.min(6, monsters().length * 2), from = zoneName().length * 7, got = []; for (let k = 0; k < fit1.length && got.length < n; k += 1) got.push(fit1[(from + k * 11) % fit1.length].id); st.b.items = [...new Set(got)]; if (!got.length) B().toast('Nenhum item parado combina com estes monstros. Procure pelo nome.', true); soon(); step(); },
    words: async () => {
      if (!(st.text || '').trim()) throw new Error('Escreva a frase primeiro.'); const d = await M().must('hunt', 'read', { text: st.text }); if (d.problems.length) throw new Error(d.problems[0]);
      Object.assign(st, { b: { ...blank(), zone: { act: '', name: '', en: '', ...d.zone } }, own: new Set(['monsters']), out: null, made: null, saved: null, error: '', fit: '', read: d }); if (d.count) q().count = d.count; if (d.lord) { q().lord = d.lord; st.own.add('lord'); }
      st.b.npc = someone(); st.b.scene = {}; soon(); step();
    },
    dress: () => { const i = DRESS.findIndex((v) => v.type === st.b.npc.look.type); st.b.npc.look = { ...DRESS[(i + 1) % DRESS.length] }; soon(); step(); },
    noloot: () => { st.b.items = []; soon(); step(); }, draft: () => { st.own.delete('text'); draft(((st.draft || 0) + 1) % DRAFTS.length); st.own.add('text'); soon(); step(); },
    try: async () => { await M().follow(await M().must('hunt', 'try', st.b), $('hm-job'), 'Testando numa cópia'); },
    save: () => { const loot = st.b.items.length > 0, name = zoneName(), quest = q().name.pt, moved = st.out.moved, n = st.b.items.length; return M().save('hunt', st.b, async () => { st.kept = JSON.stringify(st.b); st.saved = { title: `Caçada nova: ${name}`.slice(0, 110), body: `${moved ? `O lugar ${name} entrou na campanha, nível ${band().join(' a ')}.` : `A caçada usa o lugar ${name}, que já existia.`}\n${loot ? `${n} itens que ninguém derrubava saem dos monstros de lá.\n` : ''}A Arquivista conta a missão "${quest}", com ${q().lord} no fim.` }; const at = st.d.hunts.length; st.d = await M().load('hunt'); st.step = LAST; draw(); if (loot || st.b.npc) await M().follow(await M().must('hunt', 'remake', {}), $('hm-job'), 'Refazendo a tabela de preços'); if (st.d.hunts.length === at && !st.b.key) await renew(); await B().refreshAll(); }); },
    publish: () => window.ForgePublish.open(st.saved), again: () => { Object.assign(st, { b: blank(), kept: '', own: new Set(), out: null, made: null, saved: null, step: 0, error: '', fit: '', read: null, text: '' }); draw(); },
  };
  window.ForgeBridge.page({ tab: 'hunt', dirty: () => st.b && JSON.stringify(st.b) !== (st.kept || JSON.stringify(blank())), loaded: () => st.d, keeps: true, reload: async () => { await activate(); await ask(); } });
  async function activate() { if (!st.b) st.b = blank(); if (!st.d) $('hm-body').innerHTML = '<p class="muted">Lendo a campanha e os itens.</p>'; st.d = await M().load('hunt'); draw(); }
  window.ForgeHunt = { activate, state: st };
})();
