/* Cinders Forge: the maker of uniques (O1156). A piece of the packs, a level, the classes, the numbers, one effect of its own, the text and who
   drops it. The words and the strength come from the server's own scripts (core/uniques_store.py); this page only shows them. */
(() => {
  'use strict';
  const B = () => window.ForgeBridge, M = () => window.ForgeMaker, $ = (id) => document.getElementById(id), esc = (s) => B().esc(String(s === undefined || s === null ? '' : s)), go = (fn) => M().go(fn);
  const nf = (n) => String(Math.round(n * 100) / 100).replace('.', ',');
  const KIND = { sword: 'Espadas', axe: 'Machados', club: 'Maças', bow: 'Arcos', crossbow: 'Bestas', wand: 'Cajados', fist: 'Armas de punho', shield: 'Escudos', spellbook: 'Livros', helmet: 'Elmos', armor: 'Armaduras', legs: 'Pernas', boots: 'Botas', amulet: 'Amuletos', ring: 'Anéis' };
  const LINE = { W: 'Warrior', R: 'Ranger', M: 'Mystic', T: 'Thief', K: 'Monk', N: 'Necromancer', P: 'Templar' }, SHORT = { war: 'Warrior', ran: 'Ranger', mys: 'Mystic', thi: 'Thief', mon: 'Monk', nec: 'Necromancer', tem: 'Templar' };
  const ATTR = { attack: 'Ataque', defense: 'Defesa', extradef: 'Defesa extra', armor: 'Armadura', range: 'Alcance', hitChance: 'Chance de acerto', attackspeed: 'Intervalo do ataque (ms)', speed: 'Velocidade', skillSword: 'Espada', skillAxe: 'Machado', skillClub: 'Maça', skillDist: 'Distância', skillFist: 'Punho', skillShield: 'Escudo',
    magicPoints: 'Nível mágico', magiclevelpoints: 'Nível mágico da arma', elementFire: 'Dano de fogo', elementIce: 'Dano de gelo', elementEarth: 'Dano de terra', elementEnergy: 'Dano de energia', elementHoly: 'Dano sagrado', elementDeath: 'Dano de morte', criticalHitChance: 'Chance de crítico (%)', criticalHitAmount: 'Dano crítico (%)',
    lifeLeechChance: 'Chance de roubar vida (%)', lifeLeechAmount: 'Vida roubada (%)', manaLeechChance: 'Chance de roubar mana (%)', manaLeechAmount: 'Mana roubada (%)', maxHitPoints: 'Vida máxima', maxManaPoints: 'Mana máxima', absorbPercentPhysical: 'Resistência física (%)', absorbPercentFire: 'Resistência a fogo (%)',
    absorbPercentIce: 'Resistência a gelo (%)', absorbPercentEarth: 'Resistência a terra (%)', absorbPercentEnergy: 'Resistência a energia (%)', absorbPercentHoly: 'Resistência ao sagrado (%)', absorbPercentDeath: 'Resistência à morte (%)', absorbPercentPoison: 'Resistência a veneno (%)', absorbPercentDrown: 'Resistência a afogamento (%)' };
  const FAMILY = { convert: 'Troca o dano por um elemento', attune: 'Reforça um elemento', lowlife: 'Mais dano com pouca vida', overflow: 'Mais dano com muita mana', opener: 'Mais dano em alvo cheio ou quase morto', focus: 'Mais dano no mesmo alvo', statscale: 'Dano que cresce com um atributo', critrule: 'Regra de crítico', crowd: 'Dano pelo número de monstros', extra: 'O golpe pula para outro alvo',
    ward: 'Escudo que absorve dano', spread: 'Espalha o dano contínuo', stacks: 'Acúmulos por morte ou crítico', feast: 'Cura ao matar', hitcap: 'Limite por golpe recebido', immunity: 'Imune a um dano contínuo', riposte: 'Revida golpes fortes', panic: 'Defesa com pouca vida', manashield: 'A mana paga parte do dano', mend: 'Cura o grupo na luta', mark: 'Marca os alvos', nova: 'Explosão em volta',
    minionPact: 'Reforça os servos', healburn: 'A cura queima monstros', frosttrail: 'Rastro de gelo', minionburst: 'Servos explodem', leechswap: 'O roubo de vida vira mana', overkill: 'O dano que sobra pula', echo: 'O golpe se repete', corpseblast: 'O monstro morto explode', deathward: 'Sobrevive a um golpe fatal', overheal: 'A cura que sobra vira barreira', delay: 'O dano chega aos poucos', sharepain: 'Divide o dano do grupo', chillfire: 'O fogo deixa lento' };
  const FIELD = { alone: 'Perda sozinho (%)', at: 'A partir de (%)', base: 'Dano base', below: 'Abaixo de (% da vida)', bonus: 'Bônus (%)', bonusPer: 'Bônus por passo (%)', cap: 'Limite (%)', capBase: 'Limite base', capPerLevel: 'Limite por nível', capPerSec: 'Limite por segundo (%)', cost: 'O que custa', costPct: 'Custo (%)', crit: 'Dano do crítico (%)', dealtLess: 'Dano a menos (%)', decayAfterMs: 'Some depois de (ms)',
    decayPct: 'Some por segundo (%)', delayMs: 'Espera (ms)', elem: 'Elemento', every: 'A cada quantos golpes', fightMs: 'Tempo de luta (ms)', first: 'Perda no primeiro golpe (%)', from: 'Conta acima de', heal: 'Cura (%)', healIcdMs: 'Intervalo da cura (ms)', healLess: 'Cura recebida a menos (%)', health: 'Vida dos servos (%)', hit: 'Dano dos servos (%)', icdMs: 'Intervalo (ms)', kind: 'Dano contínuo', malus: 'Perda (%)',
    malusAt: 'Perda a partir de (%)', many: 'Muitos são', max: 'Máximo', maxTiles: 'Passos com gelo', minHealth: 'Só acima de (% da vida)', minHit: 'Golpe mínimo (% da vida)', mode: 'Modo', more: 'Dano direto a mais (%)', ms: 'Duração (ms)', on: 'Quando', onHit: 'Por golpe (%)', onKill: 'Por morte (%)', origin: 'Tipo de golpe', other: 'Outros golpes a menos (%)', own: 'Suas magias a menos (%)', pct: 'Parte do dano (%)',
    per: 'A cada', perLevel: 'Dano por nível', perStack: 'Por acúmulo (%)', plain: 'Golpe comum a menos (%)', radius: 'Raio', ratio: 'Conversão (%)', recentMs: 'Marca recente (ms)', reduce: 'Dano a menos (%)', reflect: 'Dano devolvido (%)', res: 'Recupera', reserve: 'Mana guardada (%)', resetMs: 'Zera depois de (ms)', selfCost: 'Custo em vida (%)', selfLess: 'Dano a menos em você (%)', share: 'Parte (%)', side: 'Lado',
    slow: 'Lentidão (%)', slowMs: 'Lentidão por (ms)', stat: 'Atributo', takenMore: 'Dano recebido a mais (%)', takenPerStack: 'Dano recebido por acúmulo (%)', targets: 'Alvos', tickMs: 'Passo (ms)', ticks: 'Passos', trigger: 'Ganha com', unmarked: 'Sem marca a menos (%)', windowMs: 'Dura (ms)' };
  const WORD = { fire: 'Fogo', ice: 'Gelo', energy: 'Energia', earth: 'Terra', poison: 'Veneno', death: 'Morte', holy: 'Sagrado', physical: 'Físico', bleed: 'Sangramento', drown: 'Afogamento', kill: 'Ao matar', crit: 'No crítico', hurt: 'Ao levar um golpe forte', above: 'Alvo com muita vida', below: 'Alvo com pouca vida', pack: 'Muitos monstros', duel: 'Um só monstro', health: 'Vida', mana: 'Mana',
    any: 'Qualquer', melee: 'De perto', ranged: 'De longe', spell: 'Magia', maxMana: 'Mana máxima', maxHealth: 'Vida máxima', magicLevel: 'Nível mágico', shield: 'Escudo', speed: 'Velocidade', level: 'Nível' };
  const st = { d: null, u: null, out: null, force: null, kind: 'sword', q: '', asked: 0, wait: 0, stale: false, busy: false, was: 0 };
  const box = () => $('um-body'), piece = () => st.d.pieces.find((p) => p.id === st.u.id), pic = (i) => `<img src="/api/sprite/item?id=${Number(i)}" alt="" loading="lazy">`;
  const opts = (rows, v) => rows.map(([k, t]) => `<option value="${esc(k)}"${String(k) === String(v) ? ' selected' : ''}>${esc(t)}</option>`).join('');
  const field = (label, inner) => `<label class="obj-f"><span>${esc(label)}</span>${inner}</label>`;

  const me = window.ForgeBridge.page({ tab: 'items', name: 'Montar único', modal: 'modal-uniques', draft: () => st.u, loaded: () => st.d, reload: () => open(st.was) });
  async function open(id) {
    me.base(); clearTimeout(st.wait); st.asked += 1; B().openModal('modal-uniques'); box().innerHTML = '<p class="muted">Lendo as peças e as regras dos itens.</p>';
    st.d = await M().load('unique'); const old = st.d.mine.find((u) => u.id === id);
    Object.assign(st, { u: old ? JSON.parse(JSON.stringify(old)) : null, was: old ? id : 0, out: null, force: null, q: '' });
    me.base(); if (old) st.kind = piece().kind;
    draw(); if (old) await ask();
  }
  /** a piece is chosen: the game's own numbers for it, a level of its own */
  async function start(id) {
    const p = st.d.pieces.find((q) => q.id === id), keep = st.u || { name: '', article: 'the', text: '', textPt: '', tier: 'boss', chance: 10, passive: { name: '', namePt: '', family: 'mark', set: {} } };
    st.u = { ...keep, id, level: Math.max(8, p.level), lines: p.lines, attributes: [], monsters: [] }; st.was = 0; await numbers(); draw();
  }
  async function numbers() { const u = st.u, sent = { id: u.id, level: u.level, lines: u.lines }, r = await M().must('unique', 'suggest', sent); if (st.u !== u || u.id !== sent.id || u.level !== sent.level || u.lines !== sent.lines) return; u.attributes = r.attributes; u.monsters = r.monsters; st.from = r.from; st.force = null; await ask(); }

  function draw() {
    const d = st.d, u = st.u, mine = d.mine.length ? `<div class="chip-row">${d.mine.map((q) => `<button type="button" class="btn-chip${u && u.id === q.id ? ' active' : ''}" data-mine="${q.id}">${esc(q.name)}, nível ${q.level}</button>`).join('')}</div>` : '';
    box().innerHTML = `${mine}<details class="um-pick"${u ? '' : ' open'}><summary>1. A peça ${u ? `<span class="muted">${esc(piece().name)}</span>` : ''}</summary>
        <div class="chip-row">${Object.entries(KIND).map(([k, t]) => `<button type="button" class="btn-chip${st.kind === k ? ' active' : ''}" data-kind="${k}">${t}</button>`).join('')}</div>
        <input class="input" id="um-q" type="search" placeholder="Filtrar por nome ou nível" value="${esc(st.q)}"><div class="lp-items" id="um-pieces"></div></details>${u ? form() : '<p class="muted">Escolha uma peça livre. Ela dá o visual, o tipo e o peso do item.</p>'}`;
    pieces(); wire(box()); if (u) { rows(); effect(); who(); show(); }
  }
  function pieces() {
    const q = st.q.toLowerCase(), list = st.d.pieces.filter((p) => p.kind === st.kind && (!q || p.name.toLowerCase().includes(q) || String(p.level) === q));
    $('um-pieces').innerHTML = list.map((p) => `<button type="button" class="lp-item${st.u && st.u.id === p.id ? ' active' : ''}" data-piece="${p.id}"${p.used && !(st.u && st.u.id === p.id) ? ' disabled' : ''}>${pic(p.id)}<span>${esc(p.name)}</span><small>nível ${p.level}</small></button>`).join('') || '<p class="muted">Nenhuma peça com esse nome.</p>';
    $('um-pieces').querySelectorAll('[data-piece]').forEach((b) => { b.onclick = () => go(() => start(Number(b.dataset.piece))); });
    $('um-pieces').querySelectorAll('img').forEach((i) => { i.onerror = () => i.remove(); });
  }
  function form() {
    const u = st.u, p = piece(), own = ['sword', 'axe', 'club', 'bow', 'crossbow', 'wand', 'fist'].includes(p.kind);
    return `<div class="um-two"><div>
      <section><h4>2. Quem usa</h4><div class="obj-nums">${field('Nível', `<input class="input" type="number" min="8" max="2500" data-u="level" value="${u.level}">`)}${field('Artigo', `<select class="select" data-u="article">${opts([['', 'nenhum'], ['a', 'a'], ['an', 'an'], ['the', 'the'], ['a pair of', 'a pair of']], u.article)}</select>`)}</div>
        ${field('Nome em inglês', `<input class="input" data-u="name" maxlength="40" value="${esc(u.name)}">`)}
        <div class="chip-row">${Object.entries(LINE).map(([k, t]) => `<button type="button" class="btn-chip${u.lines.includes(k) ? ' active' : ''}" aria-pressed="${u.lines.includes(k)}" data-line="${k}"${own && !p.lines.includes(k) ? ' disabled' : ''}>${t}</button>`).join('')}</div>
        ${field('Texto em inglês', `<textarea class="input" rows="2" maxlength="170" data-u="text">${esc(u.text)}</textarea>`)}${field('Texto em português', `<textarea class="input" rows="2" maxlength="170" data-u="textPt">${esc(u.textPt)}</textarea>`)}</section>
      <section><div class="lp-tools"><h4>3. Números</h4><button type="button" class="btn-chip" data-do="numbers">Sugerir para o nível ${u.level}</button></div><div id="um-rows"></div></section>
      <section><h4>4. O que ele faz de especial</h4><div id="um-effect"></div></section>
      <section><h4>5. Quem larga</h4><div class="obj-nums">${field('Cai de', `<select class="select" data-u="tier">${opts(Object.entries(st.d.tiers), u.tier)}</select>`)}${field('Chance (em 10 mil)', `<input class="input" type="number" min="1" max="60" data-u="chance" value="${u.chance}">`)}</div><div id="um-who"></div></section></div>
      <aside class="um-see" aria-live="polite"><div id="um-card"></div><div id="um-force"></div></aside></div>
      <div id="um-job"></div><div class="lf-bar"><span class="lf-count" id="um-count"></span>${st.was ? '<button type="button" class="btn btn-ghost" data-do="remove">Tirar do jogo</button>' : ''}<button type="button" class="btn btn-secondary" data-do="judge">Medir a força</button><button type="button" class="btn btn-secondary" data-do="try">Testar numa cópia</button><button type="button" class="btn btn-primary" data-do="save">Ver e gravar</button></div>`;
  }
  const mods = () => { const a = st.u.attributes.find((q) => q.key === 'mods'); return a ? a.value.split(',').filter(Boolean).map((q) => { const i = q.indexOf(':'); return [q.slice(0, i), q.slice(i + 1)]; }) : []; };
  const setMods = (l) => { const rest = st.u.attributes.filter((q) => q.key !== 'mods'); st.u.attributes = l.length ? [...rest, { key: 'mods', value: l.map((q) => q.join(':')).join(',') }] : rest; };
  const title = (k) => (k.startsWith('mods.') ? (st.d.mods[k.slice(5)] || {}).labelPt || k.slice(5) : ATTR[k] || k);
  function rows() {
    const u = st.u, list = [...u.attributes.filter((a) => a.key in ATTR).map((a) => [a.key, a.value]), ...mods().map(([k, v]) => [`mods.${k}`, v])], has = new Set(list.map((q) => q[0]));
    const free = Object.keys(ATTR).filter((k) => k in st.d.numbers && !has.has(k)).map((k) => [k, ATTR[k]]), more = Object.entries(st.d.mods).filter(([k]) => !has.has(`mods.${k}`)).map(([k, m]) => [`mods.${k}`, m.power ? `Poder: ${m.labelPt}` : m.labelPt]).sort((a, b) => a[1].localeCompare(b[1]));
    $('um-rows').innerHTML = `<table class="um-table"><thead><tr><th>Bônus</th><th>Valor</th><th>Nos únicos parecidos</th><th></th></tr></thead><tbody>${list.map(([k, v]) => `<tr><td>${esc(title(k))}</td><td><input class="input" type="number" data-val="${esc(k)}" aria-label="${esc(title(k))}" value="${esc(v)}"></td><td data-near="${esc(k)}"></td><td><button type="button" class="btn-chip" data-less="${esc(k)}" aria-label="Tirar ${esc(title(k))}">×</button></td></tr>`).join('')}</tbody></table>
      <select class="select" id="um-add" aria-label="Pôr mais um bônus"><option value="">Pôr mais um bônus</option><optgroup label="Atributos">${opts(free, '')}</optgroup><optgroup label="Modificadores e poderes">${opts(more, '')}</optgroup></select>`;
    const put = (k, v) => { if (k.startsWith('mods.')) setMods(mods().map((q) => (q[0] === k.slice(5) ? [q[0], v] : q))); else st.u.attributes.find((a) => a.key === k).value = v; };
    $('um-rows').querySelectorAll('[data-val]').forEach((i) => { i.oninput = () => { put(i.dataset.val, i.value); soon(); }; });
    $('um-rows').querySelectorAll('[data-less]').forEach((b) => { b.onclick = () => { const k = b.dataset.less; if (k.startsWith('mods.')) setMods(mods().filter((q) => q[0] !== k.slice(5))); else st.u.attributes = st.u.attributes.filter((a) => a.key !== k); rows(); soon(); }; });
    $('um-add').onchange = (e) => { const k = e.target.value; if (!k) return; if (k.startsWith('mods.')) setMods([...mods(), [k.slice(5), '5']]); else st.u.attributes.push({ key: k, value: '1' }); rows(); soon(); };
    near();
  }
  const near = () => { const n = Object.fromEntries(((st.out && st.out.numbers) || []).map((q) => [q.key, q])); box().querySelectorAll('[data-near]').forEach((c) => { const q = n[c.dataset.near]; c.innerHTML = !q ? '' : `${q.many ? (q.low === q.top ? nf(q.top) : `${nf(q.low)} a ${nf(q.top)}`) : '<span class="muted">nenhum tem</span>'}${q.over ? ' <b class="lf-bad-t">acima</b>' : ''}`; }); };
  function effect() {
    const p = st.u.passive, base = st.d.families[p.family] || {}, val = (k) => (p.set[k] === undefined ? base[k] : p.set[k]);
    $('um-effect').innerHTML = `${field('Efeito', `<select class="select" data-fam>${opts(Object.keys(st.d.families).map((k) => [k, FAMILY[k] || k]).sort((a, b) => a[1].localeCompare(b[1])), p.family)}</select>`)}
      <div class="obj-nums">${field('Nome do efeito em inglês', `<input class="input" data-pn="name" maxlength="40" value="${esc(p.name)}">`)}${field('Nome em português', `<input class="input" data-pn="namePt" maxlength="40" value="${esc(p.namePt)}">`)}</div>
      <div class="obj-nums">${Object.keys(base).map((k) => field(FIELD[k] || k, k in st.d.choices ? `<select class="select" data-set="${k}">${opts(st.d.choices[k].map((v) => [v, WORD[v] || v]), val(k))}</select>` : `<input class="input" type="number" step="any" min="0" data-set="${k}" value="${esc(val(k))}">`)).join('')}</div>`;
    const el = $('um-effect'); el.querySelector('[data-fam]').onchange = (e) => { p.family = e.target.value; p.set = {}; effect(); soon(); };
    el.querySelectorAll('[data-pn]').forEach((i) => { i.oninput = () => { p[i.dataset.pn] = i.value; soon(); }; });
    el.querySelectorAll('[data-set]').forEach((i) => { i.oninput = () => { p.set[i.dataset.set] = i.tagName === 'SELECT' ? i.value : Number(i.value); soon(); }; });
  }
  function who() {
    const u = st.u, lv = Object.fromEntries(st.d.monsters.map((m) => [m.name, m.level])), list = st.d.monsters.filter((m) => (u.tier !== 'boss' || m.boss) && !u.monsters.includes(m.name));
    $('um-who').innerHTML = `<div class="chip-row">${u.monsters.map((m) => `<button type="button" class="btn-chip active" data-out="${esc(m)}" title="Tirar">${esc(m)}, nível ${esc(lv[m] || '?')} ×</button>`).join('') || '<span class="muted">Ninguém ainda.</span>'}</div>
      <input class="input" id="um-mon" list="um-mons" placeholder="Pôr um monstro pelo nome" aria-label="Pôr um monstro pelo nome"><datalist id="um-mons">${list.map((m) => `<option value="${esc(m.name)}">nível ${m.level}</option>`).join('')}</datalist>`;
    $('um-who').querySelectorAll('[data-out]').forEach((b) => { b.onclick = () => { u.monsters = u.monsters.filter((m) => m !== b.dataset.out); who(); soon(); }; });
    $('um-mon').onchange = (e) => { if (list.some((m) => m.name === e.target.value)) { u.monsters.push(e.target.value); who(); soon(); } };
  }

  const soon = () => { st.stale = true; st.asked += 1; st.force = null; show(); clearTimeout(st.wait); st.wait = setTimeout(() => go(ask), 400); };
  async function ask() {
    st.stale = true; const mine = ++st.asked, { ok, data } = await M().post('unique', 'play', st.u); if (mine !== st.asked) return;
    st.stale = false; st.out = ok ? data : { ...(st.out || { numbers: [], gain: {}, limit: [], like: [], notes: [], en: '', pt: '' }), problems: [data.error] }; if ($('um-card')) { near(); show(); }
  }
  function show() {
    const u = st.u, o = st.out, wait = !o || st.stale; if (!$('um-card') || !u) return;
    for (const k of ['save', 'try', 'judge']) box().querySelector(`[data-do=${k}]`).disabled = wait || st.busy || (o.problems.length > 0 && k !== 'judge');
    $('um-count').textContent = wait ? 'Conferindo.' : o.problems.length ? `${o.problems.length} para resolver` : 'Pronto para gravar';
    const a = u.attributes.filter((q) => q.key in ATTR && Number(q.value)), said = (label, words, effect, lang) => `<p lang="${lang}"><b>${label}</b> ${esc(words)}</p>${effect ? `<p class="um-effect" lang="${lang}">${esc(effect)}</p>` : ''}`;
    const gain = o ? Object.entries(o.gain) : [];
    $('um-card').innerHTML = `<div class="um-card">${pic(u.id)}<h3>${esc(u.name || 'Sem nome')}</h3><p class="muted">Nível ${esc(u.level)}. ${u.lines.length === 7 ? 'Todas as classes' : [...u.lines].map((k) => LINE[k]).join(', ')}.</p>
      <ul>${a.map((q) => `<li>${esc(ATTR[q.key])}: <b>${esc(q.value)}</b></li>`).join('')}${mods().map(([k, v]) => `<li class="um-mod">${esc(title(`mods.${k}`))}: <b>${esc(v)}</b></li>`).join('')}</ul>
      ${said('PT', u.textPt, o && o.pt, 'pt-BR')}${said('EN', u.text, o && o.en, 'en')}</div>
      ${o && o.problems.length ? `<div class="val-list">${o.problems.slice(0, 12).map((t) => `<div class="val-row err">✗ ${esc(t)}</div>`).join('')}</div>` : ''}${o ? o.notes.map((t) => `<p class="muted">${esc(t)}</p>`).join('') : ''}
      ${gain.length ? `<h4>Quanto o efeito rende</h4><p>${gain.map(([k, v]) => `${SHORT[k]} <b>${nf(v)}x</b>`).join(', ')}. O jogo aceita de ${nf(o.limit[0])}x a ${nf(o.limit[1])}x.</p>` : ''}`;
    $('um-card').querySelectorAll('img').forEach((i) => { i.onerror = () => i.remove(); });
    const f = st.force, WHAT = { over: ['lf-bad-t', 'Mais forte que todos os únicos parecidos.'], under: ['lf-bad-t', 'Mais fraco que todos os únicos parecidos.'], fits: ['lf-ok-t', 'Na faixa dos únicos parecidos.'], none: ['muted', 'Não há único parecido nesta faixa para comparar.'] };
    $('um-force').innerHTML = f ? `<h4>Força contra a faixa</h4><p class="${WHAT[f.verdict][0]}">${WHAT[f.verdict][1]}</p><table class="um-table"><thead><tr><th>Quem veste</th><th>Um alvo</th><th>Cinco</th><th>Vida</th><th>Total</th></tr></thead><tbody>${f.rows.map((r) => `<tr><td>${esc(r.class)}</td><td>${nf(r.one)}x</td><td>${nf(r.five)}x</td><td>${nf(r.life)}x</td><td><b>${nf(r.value)}x</b></td></tr>`).join('')}${f.near.map((r) => `<tr class="muted"><td>${esc(r.name)}, nível ${r.level}</td><td></td><td></td><td></td><td>${nf(r.value)}x</td></tr>`).join('')}</tbody></table>
      <p class="muted">1x é a peça comum do nível. A conta é a do laboratório de builds e não inclui o efeito especial${f.rows[0].left.length ? ' nem estes bônus: ' + esc(f.rows[0].left.map((k) => (k in ATTR ? ATTR[k] : title(`mods.${k}`))).join(', ')) : ''}.</p>` : '';
  }
  async function work(fn) { st.busy = true; show(); try { await fn(); } finally { st.busy = false; show(); } }
  const remake = () => work(async () => { await M().follow(await M().must('unique', 'remake', {}), $('um-job') || box(), 'Refazendo o que lê os itens'); });
  const doing = {
    numbers: () => work(async () => { await numbers(); draw(); }), judge: () => work(async () => { $('um-force').innerHTML = '<p class="muted">Fazendo as contas.</p>'; const mine = st.asked, r = await M().must('unique', 'judge', st.u); if (mine === st.asked) st.force = r; }), // an edit since then: the answer is for another item
    try: () => work(async () => { await M().follow(await M().must('unique', 'try', st.u), $('um-job'), 'Testando numa cópia'); }),
    save: () => M().save('unique', st.u, async () => { const id = st.u.id; await open(id); await remake(); }),
    remove: () => { B().toast('Quem já tem o item fica com ele. Ele só para de cair.'); return M().save('unique', { id: st.u.id, remove: true }, async () => { await open(0); await remake(); }); },
  };
  function wire(el) {
    const every = (q, fn) => el.querySelectorAll(q).forEach(fn);
    every('[data-do]', (b) => { b.onclick = () => go(doing[b.dataset.do]); }); every('[data-kind]', (b) => { b.onclick = () => { st.kind = b.dataset.kind; every('[data-kind]', (q) => q.classList.toggle('active', q === b)); pieces(); }; }); every('[data-mine]', (b) => { b.onclick = () => { if (me.leave()) go(() => open(Number(b.dataset.mine))); }; });
    every('#um-q', (i) => { i.oninput = () => { st.q = i.value.trim(); pieces(); }; });
    every('[data-line]', (b) => { b.onclick = () => { const k = b.dataset.line, u = st.u; u.lines = Object.keys(LINE).filter((q) => (q === k) !== u.lines.includes(q)).join(''); b.classList.toggle('active', u.lines.includes(k)); b.setAttribute('aria-pressed', u.lines.includes(k)); soon(); }; });
    every('[data-u]', (i) => { i.oninput = () => { const k = i.dataset.u; st.u[k] = i.type === 'number' ? Number(i.value) : i.value; if (k === 'tier') who(); if (k === 'level') box().querySelector('[data-do=numbers]').textContent = `Sugerir para o nível ${st.u.level}`; soon(); }; });
  }
  window.ForgeUniques = { open, state: st };
  document.addEventListener('DOMContentLoaded', () => { $('btn-unique-make').addEventListener('click', () => go(() => open(0))); });
})();
