/* Cinders Forge: the season on one screen (O1090): name and length, the pass, the challenges, the reward track, the powers and the draft of
   the next season. The rules are the server's (season.lua, season_gain.py). Nothing is written before the save. */
(() => {
  'use strict';
  const B = () => window.ForgeBridge, M = () => window.ForgeMaker, $ = (id) => document.getElementById(id), esc = (s) => B().esc(String(s === undefined || s === null ? '' : s)), go = (fn) => M().go(fn);
  const PARTS = [['pass', 'Passe'], ['season', 'Temporada'], ['goals', 'Desafios'], ['track', 'Marcos'], ['powers', 'Poderes']];
  const KIND = { coins: 'Moedas', item: 'Ouro ou poções', title: 'Título', mount: 'Montaria', outfit: 'Visual', shader: 'Brilho', portal: 'Portal', frame: 'Moldura', transmog: 'Aparência', cosmetic: 'Enfeite' };
  const DOT = { coins: '#f0c04a', item: '#9c8b74', title: '#e07a3c', mount: '#5f9f63', outfit: '#4f86c6', shader: '#a06bd0', portal: '#59b8b0', frame: '#c65f8a', transmog: '#7f8fd0', cosmetic: '#d0a27f' };
  const GOLD = [[2152, 'Moedas de platina'], [2160, 'Moedas de cristal'], [7590, 'Poção de mana grande'], [8472, 'Poção de espírito grande'], [8473, 'Poção de vida suprema'], [26031, 'Poção de espírito suprema']];
  const STAT = { kill: 'Matar monstros', exp: 'Experiência, em % de nível', bounty: 'Contratos de bounty', rift: 'Rifts', rift8: 'Rifts de tier 8 ou mais', boss: 'Chefes', goblin: 'Treasure goblins', invasion: 'Invasões' };
  const MARK = { level: 'Nível do personagem', bounty: 'Contratos de bounty', rift: 'Tier de rift', worldboss: 'Chefes mundiais', goblin: 'Treasure goblins' };
  const SOURCE = { exp: 'Experiência', boss: 'Chefes', bounty: 'Contratos', rift: 'Rifts', goblin: 'Treasure goblins', invasion: 'Invasões', minievent: 'Mini-eventos' };
  const st = { d: null, one: null, shared: null, track: null, part: 'pass', tier: 0, side: 1, past: [], base: '', out: null, gain: null, asked: 0, wait: 0, busy: false };
  const copy = (v) => JSON.parse(JSON.stringify(v)), body = () => ({ one: st.one, shared: st.shared, track: st.track }), now = () => JSON.stringify(body()), dirty = () => now() !== st.base;
  const num = (v) => String(v).replace('.', ',');

  const me = window.ForgeBridge.page({ tab: 'season', dirty: () => st.d && dirty(), loaded: () => st.d, reload: () => open(st.one && st.one.id) });
  async function activate() { if (me.fresh(st.d)) return; $('sz-body').innerHTML = '<p class="muted">Lendo a temporada.</p>'; await open(); }
  async function open(id) {
    clearTimeout(st.wait); st.asked += 1; st.d = await M().load('season'); st.shared = copy(st.d.shared); st.track = copy(st.d.track); st.past = [];
    st.one = copy(st.d.seasons.find((s) => s.id === id) || st.d.seasons[0]); st.base = now(); st.gain = null; draw(); await check();
  }
  /** a change: remembered for the way back, then drawn and judged */
  function change(fn, still) { st.past.push(now()); if (st.past.length > 200) st.past.shift(); fn(); if (still) notes(); else paint(); clearTimeout(st.wait); st.wait = setTimeout(() => go(check), 250); }
  async function check() {
    const n = ++st.asked, { ok, data } = await M().post('season', 'play', body()); if (n !== st.asked) return;
    st.out = ok ? data : { problems: [data.error], warnings: [], changed: [] }; notes();
  }

  // ---------------------------------------------------------------- the frame
  function draw() {
    const ids = st.d.seasons.map((s) => s.id);
    $('sz-body').innerHTML = `<div class="tr-bar"><select class="input" id="sz-which" aria-label="Temporada">${st.d.seasons.map((s) => `<option value="${s.id}">${esc(s.season.name)}</option>`).join('')}${ids.includes(st.one.id) ? '' : `<option value="${st.one.id}">${esc(st.one.season.name)} (rascunho)</option>`}</select>
        <div class="chip-row" id="sz-parts">${PARTS.map(([k, t]) => `<button type="button" class="btn-chip" data-part="${k}">${t}</button>`).join('')}</div>
        <span class="sz-next"><select class="input" id="sz-theme" aria-label="Tema da próxima temporada">${Object.entries(st.d.themes).map(([k, t]) => `<option value="${k}">${esc(t)}</option>`).join('')}</select><button type="button" class="btn btn-secondary" data-do="next">Criar próxima temporada</button></span></div>
      <div id="sz-notes"></div><div id="sz-job"></div><div id="sz-part"></div>
      <div class="lf-bar"><span class="lf-count" id="sz-count"></span><button type="button" class="btn btn-secondary" data-do="undo">Voltar uma mudança</button><button type="button" class="btn btn-secondary" data-do="try">Testar numa cópia</button><button type="button" class="btn btn-primary" data-do="save">Ver diferença e gravar</button></div>`;
    const el = $('sz-body'); el.querySelectorAll('[data-do]').forEach((b) => { b.onclick = () => go(doing[b.dataset.do]); });
    el.querySelectorAll('[data-part]').forEach((b) => { b.onclick = () => { st.part = b.dataset.part; paint(); }; });
    $('sz-which').value = st.one.id; $('sz-which').onchange = (e) => go(async () => {
      const id = Number(e.target.value); if (id === st.one.id) return;
      if (dirty() && !window.confirm('As mudanças que você não gravou serão perdidas. Trocar de temporada?')) { e.target.value = st.one.id; return; } await open(id);
    });
    paint();
  }
  function paint() {
    $('sz-parts').querySelectorAll('[data-part]').forEach((b) => { b.classList.toggle('active', b.dataset.part === st.part); b.setAttribute('aria-pressed', b.dataset.part === st.part); });
    const el = $('sz-part'); el.innerHTML = view[st.part](); wire(el); notes();
  }
  function notes() {
    if (!$('sz-notes')) return; const o = st.out, d = dirty();
    $('sz-notes').innerHTML = o ? `${o.pace ? `<p class="muted sz-pace">O passe pede ${o.pace.xp.toLocaleString('pt-BR')} de XP. Quem faz só os desafios termina em ${num(o.pace.quests)} semanas, quem joga tudo termina em ${num(o.pace.most)}, e a temporada dura ${num(o.pace.weeks)}. A trilha premium devolve ${o.back} moedas.</p>` : ''}
      ${o.problems.map((t) => `<div class="val-row err">${esc(t)}</div>`).join('')}${o.warnings.map((t) => `<div class="val-row warn">${esc(t)}</div>`).join('')}` : '';
    $('sz-count').textContent = d ? (o && o.changed.length ? `Mudam: ${o.changed.join(', ')}` : 'Há mudanças para gravar') : 'Nada mudou';
    const bad = !o || o.problems.length > 0; for (const [k, off] of [['undo', !st.past.length], ['try', !d || bad || st.busy], ['save', !d || bad || st.busy]]) $('sz-body').querySelector(`.lf-bar [data-do="${k}"]`).disabled = off;
  }

  // ---------------------------------------------------------------- small pieces; data-set names the place of the value
  const at = (path) => path.split('.').reduce((o, k) => (o === null || o === undefined ? o : o[k]), st);
  const put = (path, v) => { const k = path.split('.'), last = k.pop(); k.reduce((o, i) => o[i], st)[last] = v; };
  const box = (label, path, kind = 'text', more = '') => `<label class="sz-f"><span>${esc(label)}</span><input class="input" type="${kind}" data-set="${path}" value="${esc(at(path))}" ${more}></label>`;
  const pick = (label, path, rows, more = '') => `<label class="sz-f"><span>${esc(label)}</span><select class="input" data-set="${path}" ${more}>${rows.map(([v, t]) => `<option value="${esc(v)}" ${String(v) === String(at(path)) ? 'selected' : ''}>${esc(t)}</option>`).join('')}</select></label>`;
  const say = (r) => (r.kind === 'coins' ? `${r.amount} moedas` : r.kind === 'item' ? `${r.count} × ${(GOLD.find((g) => g[0] === r.id) || [0, r.name])[1]}` : r.kind === 'title' ? r.title : (r.name || KIND[r.kind]));
  function wire(el) {
    el.querySelectorAll('[data-set]').forEach((i) => {
      i.onchange = () => { let v = i.value; if (i.type === 'number') { v = v === '' ? null : Number(v); } else if (typeof at(i.dataset.set) === 'number') v = Number(v); const live = i.tagName === 'SELECT' || i.dataset.live !== undefined; change(() => put(i.dataset.set, v), !live); if (!live) small(); };
    });
    el.querySelectorAll('[data-act]').forEach((b) => { b.onclick = () => go(() => act[b.dataset.act](b.dataset)); });
    el.querySelectorAll('[data-cell]').forEach((b) => {
      b.onclick = () => { [st.tier, st.side] = b.dataset.cell.split(',').map(Number); paint(); const same = $('sz-part').querySelector(`[data-cell="${b.dataset.cell}"]`); if (same) same.focus(); };
      b.ondragstart = (e) => { e.dataTransfer.setData('text/plain', b.dataset.cell); e.dataTransfer.effectAllowed = 'move'; }; b.ondragover = (e) => { e.preventDefault(); b.classList.add('over'); }; b.ondragleave = () => b.classList.remove('over');
      b.ondrop = (e) => { e.preventDefault(); const [t, s] = e.dataTransfer.getData('text/plain').split(',').map(Number), [t2, s2] = b.dataset.cell.split(',').map(Number); if (s !== s2 || t === t2) { b.classList.remove('over'); if (s !== s2) B().toast('Um prêmio troca de lugar dentro da mesma trilha.', true); return; } change(() => { const r = st.one.pass.tiers, x = r[t][s]; r[t][s] = r[t2][s]; r[t2][s] = x; [st.tier, st.side] = [t2, s]; }); };
    });
    const ed = el.querySelector('[data-kind]'); if (ed) ed.onchange = () => change(() => { st.one.pass.tiers[st.tier][st.side] = fresh(ed.value); });
  }
  /** after a typed value only the words around it move, so the focus stays */
  function small() { const c = $('sz-part').querySelector(`[data-cell="${st.tier},${st.side}"] span`); if (c && st.part === 'pass') c.textContent = say(st.one.pass.tiers[st.tier][st.side]); }
  const fresh = (k) => ({ coins: { kind: 'coins', amount: 5 }, item: { kind: 'item', id: 2152, count: 20 }, title: { kind: 'title', title: 'New Title', color: '#ff9a3c' }, mount: { kind: 'mount', id: 1, clientid: 368, name: 'New mount' }, outfit: { kind: 'outfit', male: 128, female: 136, addons: 0, name: 'New outfit' } }[k]);

  // ---------------------------------------------------------------- the parts
  const view = {
    pass() {
      const p = st.one.pass, r = p.tiers[st.tier][st.side], path = `one.pass.tiers.${st.tier}.${st.side}`, moves = !['coins', 'item', 'title', 'mount', 'outfit'].includes(r.kind);
      const cell = (t, s) => { const q = p.tiers[t][s]; return `<button type="button" draggable="true" class="sz-cell ${t === st.tier && s === st.side ? 'active' : ''}" data-cell="${t},${s}" style="--dot:${DOT[q.kind]}" title="${esc(KIND[q.kind])}"><span ${q.kind === 'title' ? `style="color:${esc(q.color)}"` : ''}>${esc(say(q))}</span></button>`; };
      const kinds = (st.side ? ['coins', 'title', 'mount', 'outfit'] : ['item', 'title', 'mount', 'outfit']).map((k) => [k, KIND[k]]);
      return `<div class="sz-two"><div class="sz-tiers" role="group" aria-label="Níveis do passe">${p.tiers.map((_, t) => `<div class="sz-tier"><b>${t + 1}</b>${cell(t, 0)}${cell(t, 1)}</div>`).join('')}</div>
        <aside class="sz-side"><div class="sz-card"><h3>Nível ${st.tier + 1}, trilha ${st.side ? 'premium' : 'grátis'}</h3>
          ${moves ? `<p>${esc(say(r))}</p><p class="muted">Este prêmio é ligado a outro arquivo. Ele troca de lugar, mas não muda aqui.</p>` : `<label class="sz-f"><span>Prêmio</span><select class="input" data-kind>${kinds.map(([k, t]) => `<option value="${k}" ${k === r.kind ? 'selected' : ''}>${t}</option>`).join('')}</select></label>
          ${r.kind === 'coins' ? box('Moedas', `${path}.amount`, 'number', 'min="1"') : r.kind === 'item' ? pick('O que', `${path}.id`, GOLD) + box('Quantidade', `${path}.count`, 'number', 'min="1" max="100"') : r.kind === 'title' ? box('Título em inglês', `${path}.title`) + box('Cor', `${path}.color`, 'color', 'data-live') : r.kind === 'mount' ? box('Nome', `${path}.name`) + box('Número da montaria', `${path}.id`, 'number') + box('Visual', `${path}.clientid`, 'number') : box('Nome', `${path}.name`) + box('Visual masculino', `${path}.male`, 'number') + box('Visual feminino', `${path}.female`, 'number') + box('Addons, de 0 a 3', `${path}.addons`, 'number', 'min="0" max="3"')}`}
          <p class="muted">Arraste um prêmio sobre outro da mesma trilha para trocar os dois de lugar.</p></div>
          <div class="sz-card"><h3>O passe</h3>${box('Nome em inglês', 'one.pass.name')}${box('Preço em moedas', 'one.pass.price', 'number')}${box('XP do primeiro nível', 'shared.tierXp.base', 'number')}${box('XP a mais por nível', 'shared.tierXp.step', 'number')}${box('Moedas devolvidas por semana, no máximo', 'shared.coinWeekCap', 'number')}
          ${p.packs.length ? `<p class="muted">Pacotes: ${p.packs.map(esc).join(', ')}. O conteúdo deles muda na página Configs.</p>` : '<p class="muted">Esta temporada não tem pacotes.</p>'}</div></aside></div>`;
    },
    season() {
      const m = st.one.season.modifier;
      return `<div class="sz-grid"><div class="sz-card"><h3>A temporada</h3>${box('Nome em inglês', 'one.season.name')}${box('Marca no nome', 'one.season.tag')}${box('Duração em dias', 'one.season.lengthDays', 'number', 'min="14" max="364"')}
          ${pick('Mecânica', 'one.season.mechanic', [['', 'Nenhuma'], ['altar', 'Altar de cinzas']], st.d.seasons.some((s) => s.id === st.one.id && s.season.mechanic) ? 'disabled' : '')}
          ${pick('Passe à venda na loja', 'shared.storeSeason', [...new Set([...st.d.seasons.map((s) => s.id), st.one.id])].map((i) => [i, `Temporada ${i}`]))}<p class="muted">Uma temporada começa no dia seguinte ao fim da anterior. As datas se acertam sozinhas.</p></div>
        <div class="sz-card"><h3>Modificador</h3>${m ? `${box('Nome em inglês', 'one.season.modifier.name')}<label class="sz-f"><span>Experiência a mais, em %</span><input class="input" type="number" min="0" max="50" id="sz-mult" value="${Math.round((m.expMult - 1) * 1000) / 10}"></label><p class="muted">Vale para os personagens da temporada.</p>` : '<p class="muted">Esta temporada não tem modificador.</p><button type="button" class="btn btn-secondary" data-act="mod">Pôr um modificador</button>'}</div></div>`;
    },
    goals() {
      const xp = { daily: 'dailyXp', weekly: 'weeklyXp' }, name = { daily: 'Por dia', weekly: 'Por semana' };
      const words = (c) => { const g = st.d.goals[c.stat]; return (st.d.words[c.text] && !c.fresh && c.text) ? st.d.words[c.text] : g[c.target === 1 ? 0 : 1].replace('{n}', c.target); };
      return `<p class="muted">Cada vaga sorteia um dos seus desafios. O texto em inglês e em português sai do alvo.</p><div class="sz-grid">${['daily', 'weekly'].map((k) => `<div class="sz-card"><h3>${name[k]}</h3>${box('XP de cada desafio', `shared.${xp[k]}`, 'number')}
        ${st.shared[k].map((slot, i) => `<fieldset class="sz-slot"><legend>Vaga ${i + 1}</legend>${slot.map((c, j) => `<div class="sz-goal"><select class="input" data-goal="${k}.${i}.${j}" aria-label="O que fazer">${Object.entries(STAT).map(([v, t]) => `<option value="${v}" ${v === c.stat ? 'selected' : ''}>${t}</option>`).join('')}</select><input class="input" type="number" min="1" data-goal="${k}.${i}.${j}" value="${esc(c.target)}" aria-label="Quantos"><span class="muted">${esc(words(c))}</span><button type="button" class="btn-chip" data-act="less" data-k="${k}" data-i="${i}" data-j="${j}" ${slot.length < 2 ? 'disabled' : ''} aria-label="Tirar este desafio">Tirar</button></div>`).join('')}<button type="button" class="btn-chip" data-act="more" data-k="${k}" data-i="${i}">Pôr um desafio</button></fieldset>`).join('')}</div>`).join('')}
        <div class="sz-card"><h3>XP por jogar, teto por dia</h3>${Object.keys(st.shared.caps).map((k) => box(SOURCE[k] || st.d.sources[k], `shared.caps.${k}`, 'number')).join('')}</div></div>`;
    },
    track() {
      return `<p class="muted">Os marcos valem para toda temporada e ficam com a conta. O título sai em inglês.</p><div class="sz-grid">${st.track.map((m, i) => { const r = m.reward, p = `track.${i}.reward`; return `<div class="sz-card"><h3>Marco ${i + 1}</h3>${pick('O que fazer', `track.${i}.stat`, Object.entries(MARK))}${box('Alvo', `track.${i}.value`, 'number', 'min="1"')}
        ${r.kind === 'title' ? box('Título', `${p}.title`) : r.kind === 'mount' ? box('Montaria', `${p}.name`) + box('Número da montaria', `${p}.id`, 'number') : box('Visual', `${p}.name`) + box('Masculino', `${p}.male`, 'number') + box('Feminino', `${p}.female`, 'number') + (r.kind === 'addon' ? box('Addons', `${p}.addons`, 'number', 'min="1" max="3"') : '')}
        <button type="button" class="btn-chip" data-act="unmark" data-i="${i}" ${st.track.length < 2 ? 'disabled' : ''}>Tirar o marco</button></div>`; }).join('')}<div class="sz-card"><h3>Novo marco</h3><button type="button" class="btn btn-secondary" data-act="mark">Pôr um marco</button></div></div>`;
    },
    powers() {
      const f = st.d.facts, name = (i) => (f.spells.find((s) => s.id === i) || { name: `Magia ${i}` }).name;
      return `<p class="muted">Até ${st.d.maxPowers} poderes por temporada, cada um com até ${st.d.cap}%. Um poder só levanta o que quase ninguém usa.</p><div class="sz-grid">${st.one.powers.map((p, i) => `<div class="sz-card"><h3>${esc(p.name_pt || p.name)}</h3>${box('Nome em inglês', `one.powers.${i}.name`)}${box('Nome em português', `one.powers.${i}.name_pt`)}
          <label class="sz-f"><span>Vale para</span><select class="input" data-power="${i}"><option value="element" ${p.kind === 'element' ? 'selected' : ''}>Um elemento</option><option value="spells" ${p.kind === 'spells' ? 'selected' : ''}>Algumas magias</option></select></label>
          ${p.kind === 'element' ? pick('Elemento', `one.powers.${i}.target`, [...new Set([...f.low, p.target])].map((e) => [e, `${st.d.elements[e]}, em ${f.counts[e]} rotações`])) : `<div class="chip-row">${p.spells.map((s) => `<button type="button" class="btn-chip active" data-act="unspell" data-i="${i}" data-s="${s}" title="Tirar">${esc(name(s))} ×</button>`).join('')}</div><label class="sz-f"><span>Pôr uma magia sem uso</span><select class="input" data-spell="${i}"><option value="">Escolha</option>${f.spells.filter((s) => !p.spells.includes(s.id)).map((s) => `<option value="${s.id}">${esc(s.name)}, ${esc(s.classes.join(', '))}</option>`).join('')}</select></label>`}
          ${box('Dano a mais, em %', `one.powers.${i}.bonus`, 'number', `min="1" max="${st.d.cap}"`)}<button type="button" class="btn-chip" data-act="unpower" data-i="${i}">Tirar o poder</button></div>`).join('')}
        ${st.one.powers.length < st.d.maxPowers ? '<div class="sz-card"><h3>Novo poder</h3><button type="button" class="btn btn-secondary" data-act="power">Pôr um poder</button></div>' : ''}</div>
        <div class="sz-card"><h3>Quanto cada classe ganha</h3><button type="button" class="btn btn-secondary" data-act="gain">Calcular</button>${st.gain ? table() : ''}</div>`;
    },
  };
  function table() {
    const by = {}; for (const r of st.gain) (by[r.class] = by[r.class] || {})[r.level] = r.gain;
    return `<table class="sz-gain"><thead><tr><th>Classe</th><th>Nível 500</th><th>Nível 1000</th></tr></thead><tbody>${Object.entries(by).filter(([, v]) => v[500] || v[1000]).sort((a, b) => Math.max(b[1][500], b[1][1000]) - Math.max(a[1][500], a[1][1000])).map(([c, v]) => `<tr><td>${esc(c)}</td>${[500, 1000].map((l) => `<td class="${v[l] > st.d.classCap ? 'lf-bad-t' : ''}">${num(v[l].toFixed(1))}%</td>`).join('')}</tr>`).join('')}</tbody></table><p class="muted">O teto é ${st.d.classCap}% por classe. Classes que não ganham nada ficam fora da lista.</p>`;
  }

  const act = {
    mod: () => change(() => { st.one.season.modifier = { name: 'Season Blessing', description: '', expMult: 1.1 }; }),
    more: ({ k, i }) => change(() => { const slot = st.shared[k][i], used = st.shared[k].flat().map((c) => `${c.stat}${c.target}`); let n = k === 'daily' ? 400 : 4000; while (used.includes(`kill${n}`)) n += 100; slot.push({ stat: 'kill', target: n, fresh: true }); }),
    less: ({ k, i, j }) => change(() => { st.shared[k][i].splice(j, 1); }),
    mark: () => change(() => { let v = 1000; while (st.track.some((m) => m.stat === 'level' && m.value === v)) v += 50; st.track.push({ stat: 'level', value: v, reward: { kind: 'title', title: 'New Title' } }); }),
    unmark: ({ i }) => change(() => { st.track.splice(i, 1); }),
    power: () => change(() => { let n = st.one.powers.length + 1; while (st.one.powers.some((p) => p.key === `power_${n}`)) n += 1; st.one.powers.push({ key: `power_${n}`, kind: 'element', target: st.d.facts.low[0], bonus: 6, name: 'New Power', name_pt: 'Poder novo' }); st.gain = null; }),
    unpower: ({ i }) => change(() => { st.one.powers.splice(i, 1); st.gain = null; }),
    unspell: ({ i, s }) => change(() => { const p = st.one.powers[i]; p.spells = p.spells.filter((x) => x !== Number(s)); st.gain = null; }),
    gain: async () => { const data = await M().must('season', 'gain', { powers: st.one.powers }); st.gain = data.rows; if (st.part === 'powers') paint(); },
  };
  // what a plain value cannot say
  document.addEventListener('change', (e) => {
    const t = e.target; if (!t.closest || !t.closest('#sz-part')) return;
    if (t.dataset.goal) { const [k, i, j] = t.dataset.goal.split('.'); change(() => { const c = st.shared[k][i][j]; if (t.tagName === 'SELECT') c.stat = t.value; else c.target = Number(t.value); c.fresh = true; }); }
    if (t.dataset.power) change(() => { const p = st.one.powers[t.dataset.power]; p.kind = t.value; if (p.kind === 'element') { delete p.spells; p.target = st.d.facts.low[0]; } else { delete p.target; p.spells = [st.d.facts.spells[0].id]; } st.gain = null; });
    if (t.dataset.spell && t.value) change(() => { st.one.powers[t.dataset.spell].spells.push(Number(t.value)); st.gain = null; });
    if (t.id === 'sz-mult') change(() => { st.one.season.modifier.expMult = Math.round((1 + Number(t.value) / 100) * 1000) / 1000; }, true);
  });
  const work = async (fn) => { st.busy = true; notes(); try { await fn(); } finally { st.busy = false; notes(); } };
  const doing = {
    undo: () => { Object.assign(st, JSON.parse(st.past.pop())); st.gain = null; draw(); return check(); },
    try: () => work(async () => { await M().follow(await M().must('season', 'try', body()), $('sz-job'), 'Testando a temporada numa cópia'); }),
    next: async () => {
      if (dirty() && !window.confirm('As mudanças que você não gravou serão perdidas. Criar a próxima temporada?')) return;
      const one = await M().must('season', 'next', { theme: $('sz-theme').value }); st.shared = copy(st.d.shared); st.track = copy(st.d.track); st.one = copy(st.d.seasons[0]); st.base = now(); st.past = []; st.one = one; st.part = 'pass'; st.tier = 0; st.gain = null; draw(); await check();
    },
    save: () => M().save('season', body(), async () => { const id = st.one.id, part = st.part; await open(id); st.part = part; paint(); await work(async () => { await M().follow(await M().must('season', 'remake', {}), $('sz-job'), 'Refazendo o que lê a temporada'); }); }),
  };
  window.ForgeSeason = { activate, choose: async (part) => { await activate(); st.part = part; paint(); } };
})();
