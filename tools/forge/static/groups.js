/* Cinders Forge: dungeons, the raid, invasions and mini-events (O1150): rooms, waves, bosses and prizes, drawn and timed by the server's own
   rules (groupplay.lua). Nothing is written before the save. */
(() => {
  'use strict';
  const B = () => window.ForgeBridge, M = () => window.ForgeMaker, $ = (id) => document.getElementById(id), esc = (s) => B().esc(String(s === undefined || s === null ? '' : s)), go = (fn) => M().go(fn);
  const PARTS = [['dungeon', 'Masmorras'], ['raid', 'Raide'], ['invasion', 'Invasões'], ['mini', 'Mini-eventos']];
  const MECH = { sunder: ['Troca de tank', 'cada golpe acumula mais dano no tank'], cleave: ['Cone na frente', 'saia da frente do chefe'], sweep: ['Cone atrás', 'ninguém fica atrás'], soak: ['Círculo dividido', 'o grupo divide o dano dentro dele'],
    adds: ['Ajudantes', 'reduzem o dano no chefe e o curam'], marks: ['Círculo em cada um', 'saia do seu círculo'], totem: ['Efígies', 'acumulam dano em todos até cair'], hex: ['Maldição', 'tire a tempo ou ela explode'] };
  const THEME = { crucible: 'Forja', marrow: 'Cripta de ossos', ossuary: 'Ossuário', sanctum: 'Santuário', throne: 'Corte de fogo', vault: 'Cofre de pedra' };
  const EVENT = { emberrush: ['Ember Rush', '#e07a3c'], champion: ['Champion Hunt', '#c65f8a'], gathering: ['Gathering Race', '#5f9f63'], ffa: ['Arena Free-for-all', '#a06bd0'], surge: ['Profession Surge', '#4f86c6'], survival: ['Soot Swarm', '#8f8a94'], safetiles: ['Safe Ground', '#4fae8a'], firerain: ['Fire Rain', '#d9534f'] };
  const st = { d: null, part: 'dungeon', id: '', data: null, words: {}, fresh: false, out: null, base: '', past: [], asked: 0, wait: 0, busy: false, boss: 0, faction: '', area: '', players: 5 };
  const copy = (v) => JSON.parse(JSON.stringify(v)), now = () => JSON.stringify([st.data, st.words]), dirty = () => st.fresh || now() !== st.base;
  const body = () => ({ part: st.part, id: st.id, data: st.data, fresh: st.fresh, words: st.words, faction: st.faction, area: st.area, players: st.players });
  const time = (s) => `${Math.floor(s / 60)}min${String(Math.round(s) % 60).padStart(2, '0')}`, fmt = (v) => B().fmtNum(v);

  const me = window.ForgeBridge.page({ tab: 'groups', dirty: () => st.data && dirty(), loaded: () => st.d, reload: () => load() });
  async function activate() { if (me.fresh(st.d)) return; $('gr-body').innerHTML = '<p class="muted">Lendo as masmorras e os eventos.</p>'; await load(); }
  async function load(id) {
    clearTimeout(st.wait); st.asked += 1; st.d = await M().load('groups'); const f = Object.keys(st.d.invasion.factions); if (!f.includes(st.faction)) st.faction = f[0];
    const open = st.d.invasion.areas.filter((a) => a.enabled); if (!open.some((a) => a.key === st.area)) st.area = open[0].key;
    await choose(st.part, id || st.id);
  }
  async function choose(part, id) {
    Object.assign(st, { part, fresh: false, past: [], words: {}, out: null });
    if (part === 'dungeon') { const g = st.d.dungeons.find((q) => q.id === id) || st.d.dungeons[0]; st.id = g.id; st.data = copy(g); } else { st.id = ''; st.data = copy(st.d[part]); }
    st.base = now(); draw(); await check();
  }
  const leave = () => !dirty() || window.confirm('As mudanças que você não gravou serão perdidas. Continuar?');
  /** a change: remembered for the way back, then drawn and played */
  function change(fn, still) { st.past.push(now()); if (st.past.length > 200) st.past.shift(); fn(); if (!still) paint(); notes(); clearTimeout(st.wait); st.wait = setTimeout(() => go(check), 300); }
  async function check() {
    const n = ++st.asked, { ok, data } = await M().post('groups', 'play', body()); if (n !== st.asked) return;
    st.out = ok ? data : { problems: [data.error], warnings: [], changed: [], got: st.out && st.out.got }; shown(); notes();
  }

  // ---------------------------------------------------------------- the frame
  function draw() {
    $('gr-body').innerHTML = `<div class="tr-bar"><div class="chip-row">${PARTS.map(([k, t]) => `<button type="button" class="btn-chip${k === st.part ? ' active' : ''}" data-part="${k}" aria-pressed="${k === st.part}">${t}</button>`).join('')}</div><span id="gr-pick" class="sz-next"></span></div>
      <div id="gr-notes" role="status"></div><div id="gr-job"></div><div id="gr-part"></div>
      <div class="lf-bar"><span class="lf-count" id="gr-count"></span><button type="button" class="btn btn-secondary" data-do="undo">Voltar uma mudança</button><button type="button" class="btn btn-secondary" data-do="try">Testar numa cópia</button><button type="button" class="btn btn-primary" data-do="save">Comparar e gravar</button></div>`;
    $('gr-body').querySelectorAll('[data-part]').forEach((b) => { b.onclick = () => go(async () => { if (b.dataset.part !== st.part && leave()) await choose(b.dataset.part, st.id); }); });
    $('gr-body').querySelectorAll('[data-do]').forEach((b) => { b.onclick = () => go(doing[b.dataset.do]); });
    paint();
  }
  function paint() { $('gr-pick').innerHTML = pickers[st.part](); $('gr-part').innerHTML = view[st.part](); wire($('gr-pick')); wire($('gr-part')); shown(); notes(); }
  function shown() { const el = $('gr-shown'); if (!el) return; const g = st.out && st.out.got; el.innerHTML = g ? shows[st.part](g) : '<p class="muted">Calculando.</p>'; wire(el); }
  function notes() {
    if (!$('gr-notes')) return; const o = st.out, d = dirty(), bad = !o || o.problems.length > 0;
    $('gr-notes').innerHTML = o ? o.problems.map((t) => `<div class="val-row err">✗ ${esc(t)}</div>`).join('') + o.warnings.map((t) => `<div class="val-row warn">${esc(t)}</div>`).join('') : '';
    $('gr-count').textContent = !d ? 'Nada mudou' : bad ? (o ? `${o.problems.length} para resolver` : 'Conferindo.') : 'Pronto para gravar';
    for (const [k, off] of [['undo', !st.past.length], ['try', !d || bad || st.busy], ['save', !d || bad || st.busy]]) $('gr-body').querySelector(`.lf-bar [data-do="${k}"]`).disabled = off;
  }

  // ---------------------------------------------------------------- small pieces; data-set names the place of the value
  const at = (path) => path.split('.').reduce((o, k) => (o === null || o === undefined ? o : o[k]), st);
  const put = (path, v) => { const k = path.split('.'), last = k.pop(); k.reduce((o, i) => o[i], st)[last] = v; };
  const num = (label, path, scale = 1, step = '1') => `<label class="sz-f"><span>${esc(label)}</span><input class="input" type="number" step="${step}" data-set="${esc(path)}" data-scale="${scale}" value="${Math.round(at(path) * scale * 10000) / 10000}"></label>`;
  const text = (label, path, more = '') => `<label class="sz-f"><span>${esc(label)}</span><input class="input" type="text" data-set="${esc(path)}" value="${esc(at(path))}" ${more}></label>`;
  const two = (label, path) => `<div class="sz-f"><span>${esc(label)}</span><span class="gr-two">${[0, 1].map((i) => `<input class="input" type="number" data-set="${esc(path)}.${i}" value="${esc(at(path)[i])}" aria-label="${esc(label)}, ${i ? 'maior' : 'menor'}">`).join('')}</span></div>`;
  const options = (rows, v) => rows.map(([k, t]) => `<option value="${esc(k)}"${String(k) === String(v) ? ' selected' : ''}>${esc(t)}</option>`).join('');
  const pick = (label, path, rows) => `<label class="sz-f"><span>${esc(label)}</span><select class="input" data-set="${esc(path)}">${options(rows, at(path))}</select></label>`;
  const who = (rows) => rows.map((m) => [m.name, `${m.name}${m.level ? `, nível ${esc(m.level)}` : ''}`]);
  const card = (title, inner) => `<section class="sz-card"><h3>${esc(title)}</h3>${inner}</section>`;
  /** a text of the game: English and its pt-BR side by side */
  const said = (label, path, most) => { const en = at(path); return `<div class="gr-said"><label><span>${esc(label)}, em inglês</span><input class="input" type="text" maxlength="${most}" data-set="${esc(path)}" value="${esc(en)}"></label><label><span>Em português</span><input class="input" type="text" data-word="${esc(en)}" value="${esc(st.words[en] || st.d.words[en] || '')}"></label></div>`; };
  function wire(el) {
    el.querySelectorAll('[data-set]').forEach((i) => { i.onchange = () => { const v = i.type === 'number' ? Math.round(Number(i.value) / Number(i.dataset.scale || 1) * 10000) / 10000 : i.value, still = i.type === 'number'; change(() => put(i.dataset.set, v), still); }; });
    el.querySelectorAll('[data-word]').forEach((i) => { i.onchange = () => change(() => { st.words[i.dataset.word] = i.value; }, true); });
    el.querySelectorAll('[data-act]').forEach((b) => { const run = () => go(() => act[b.dataset.act](b.dataset, b)); if (b.tagName === 'SELECT' || b.tagName === 'INPUT') b.onchange = run; else b.onclick = run; });
  }

  // ---------------------------------------------------------------- the four parts
  const pickers = {
    dungeon: () => `<select class="input" data-act="open" aria-label="Masmorra">${options(st.d.dungeons.map((g) => [g.id, `${g.name}, nível ${g.dungeon.level}`]), st.fresh ? '' : st.id)}${st.fresh ? '<option value="" selected>Masmorra nova</option>' : ''}</select><button type="button" class="btn btn-secondary" data-act="fresh"${st.d.free ? '' : ' disabled'}>Nova masmorra</button><button type="button" class="btn btn-secondary" data-act="fit">Ajustar sozinho</button>`,
    raid: () => '', mini: () => '',
    invasion: () => '<button type="button" class="btn btn-secondary" data-act="faction">Nova facção</button>',
  };
  const view = {
    dungeon() {
      const g = st.data, mine = g.forge || st.fresh, ours = who(st.d.hunters);
      return `<div class="gr-play"><div id="gr-shown"></div></div><div class="sz-grid">
        ${card('A masmorra', `${mine ? (st.fresh ? text('Nome em inglês', 'data.name', 'maxlength="40"') : '') + num('Nível', 'data.dungeon.level') : `<p class="muted">Nível ${g.dungeon.level}. É fixo: conquistas, textos e balanço dependem dele.</p>`}${pick('Tema', 'data.theme', st.d.themes.map((t) => [t, THEME[t] || t]))}${num('Semente do desenho', 'data.seed')}<button type="button" class="btn-chip" data-act="seed">Outro desenho</button>`)}
        ${card('Salas', two('Quantas', 'data.layout.rooms') + two('Tamanho', 'data.layout.room') + num('Espaço entre elas', 'data.layout.gap') + num('Largura do corredor', 'data.layout.corridor') + two('Caminhos a mais', 'data.layout.loops') + num('Sala do chefe', 'data.layout.bossRoom'))}
        ${card('Monstros', `${g.spawns.monsters.map((r, i) => `<div class="gr-row"><select class="input" data-set="data.spawns.monsters.${i}.0" aria-label="Monstro ${i + 1}">${options(ours, r[0])}</select><input class="input" type="number" data-set="data.spawns.monsters.${i}.1" value="${esc(r[1])}" aria-label="Peso do monstro ${i + 1}"><button type="button" class="btn-chip" data-act="less" data-list="data.spawns.monsters" data-i="${i}" aria-label="Tirar ${esc(r[0])}"${g.spawns.monsters.length < 4 ? ' disabled' : ''}>Tirar</button></div>`).join('')}<button type="button" class="btn-chip" data-act="monster"${g.spawns.monsters.length > 7 ? ' disabled' : ''}>Mais um monstro</button><p class="muted">O número ao lado é o peso: quanto maior, mais ele aparece.</p>${num('Monstros por 100 pisos', 'data.spawns.density', 1, 'any')}${num('Menor grupo', 'data.spawns.packMin')}${num('Maior grupo', 'data.spawns.packMax')}${num('Limite por sala', 'data.spawns.roomCap')}`)}
        ${card('Chefe', pick('Monstro', 'data.boss.monster', ours) + text('Nome que aparece', 'data.boss.name', 'maxlength="40"') + num('Vida, vezes a da ficha', 'data.boss.healthMult', 1, 'any') + num('Dano, vezes o da ficha', 'data.boss.damageMult', 1, 'any'))}
        ${card('Dificuldades', `<table class="gr-table"><thead><tr><th></th>${[1, 2, 3, 4, 5, 6].map((n) => `<th>${n}</th>`).join('')}</tr></thead><tbody>${[['trashHealth', 'Vida dos monstros, %'], ['bossHealth', 'Vida do chefe, %']].map(([k, t]) => `<tr><th>${t}</th>${g.dungeon[k].map((v, i) => `<td><input class="input" type="number" data-set="data.dungeon.${k}.${i}" value="${v}" aria-label="${t}, dificuldade ${i + 1}"></td>`).join('')}</tr>`).join('')}</tbody></table>`)}
        ${card('Prêmios', `${g.dungeon.chest ? num('Ouro do baú do chefe', 'data.dungeon.chest.gold') : '<p class="muted">Esta masmorra não tem baú.</p>'}${g.dungeon.loot.map((r, i) => (r.id === 2160 ? num('Moedas de cristal na vitrine', `data.dungeon.loot.${i}.count`) : num(`Item ${r.id} na vitrine`, `data.dungeon.loot.${i}.count`))).join('')}<p class="muted">O equipamento sai da ficha do chefe e cresce com a dificuldade.</p>`)}</div>`;
    },
    raid() {
      const g = st.data, b = g.bosses[st.boss], p = `data.bosses.${st.boss}`, foes = st.d.trash.map((t) => [t, t]);
      return `<div class="gr-play"><div id="gr-shown"></div></div><h2 class="gr-title">${esc(b.name)}</h2><div class="sz-grid">
        ${card('A luta', `${num('Fúria, em segundos', `${p}.enrageAt`)}${said('História', `${p}.intro`, 220)}${said('Composição', `${p}.roles`, 220)}<button type="button" class="btn-chip" data-act="sheet">Ver a ficha: vida e ataques</button>`)}
        ${b.phases.map((f, i) => card(`Fase ${i + 1}`, `${i ? num('Começa com esta vida, %', `${p}.phases.${i}.at`, 100) : '<p class="muted">Começa com a vida cheia.</p>'}${said('Nome', `${p}.phases.${i}.name`, 40)}${said('Grito', `${p}.phases.${i}.yell`, 120)}<div class="gr-mechs">${st.d.mechs.map((m) => { const on = f.mech.includes(m), off = m === 'adds' && !b.add || m === 'totem' && !b.totem; return `<button type="button" class="btn-chip${on ? ' active' : ''}" aria-pressed="${on}" data-act="mech" data-i="${i}" data-m="${m}" title="${esc(MECH[m][1])}"${off ? ' disabled' : ''}>${MECH[m][0]}</button>`; }).join('')}</div>${i ? `<button type="button" class="btn-chip" data-act="less" data-list="${esc(p)}.phases" data-i="${i}">Tirar a fase</button>` : ''}`)).join('')}
        ${b.phases.length < 4 ? card('Mais uma fase', '<button type="button" class="btn-chip" data-act="phase">Criar fase</button>') : ''}
        ${card('Corredor antes dele', `${g.trash[st.boss].packs.map((k, i) => `<div class="gr-pack"><b>Grupo ${i + 1}</b>${k.map((m, j) => `<select class="input" data-set="data.trash.${st.boss}.packs.${i}.${j}" aria-label="Monstro ${j + 1} do grupo ${i + 1}">${options(foes, m)}</select>`).join('')}${g.trash[st.boss].packs.length > 1 ? `<button type="button" class="btn-chip" data-act="less" data-list="data.trash.${st.boss}.packs" data-i="${i}">Tirar</button>` : ''}</div>`).join('')}${g.trash[st.boss].packs.length < 3 ? '<button type="button" class="btn-chip" data-act="pack">Mais um grupo</button>' : ''}`)}
        ${card('Equipamento dele', `<div class="gr-mechs">${st.d.gear.map((q) => { const on = b.gear.includes(q.id); return `<button type="button" class="btn-chip${on ? ' active' : ''}" aria-pressed="${on}" data-act="gear" data-id="${esc(q.id)}">${esc(q.name || `item ${esc(q.id)}`)}</button>`; }).join('')}</div>`)}</div>
        <h2 class="gr-title">Todos os chefes</h2><div class="sz-grid">
        ${[['boss', 'Prêmio de cada chefe'], ['final', 'Prêmio do último chefe']].map(([k, t]) => card(t, `${num('Ouro', `data.loot.${k}.gold`)}${g.loot[k].orbs.map((o, i) => num(ORB[o.id] || `Orbe ${o.id}`, `data.loot.${k}.orbs.${i}.count`)).join('')}${num('Peças de equipamento', `data.loot.${k}.gearRolls`)}${num('Chance de único, %', `data.loot.${k}.uniqueChance`, 0.01, 'any')}${num('Marcas do Sepulcro', `data.loot.${k}.marks`)}`)).join('')}
        ${card('Monstros dos corredores', num('Monstros por grupo', 'data.trashPack.base') + num('Um a mais a cada tantos jogadores', 'data.trashPack.perPlayers') + num('No máximo', 'data.trashPack.max') + num('Mágicos, %', 'data.trashTiers.magic') + num('Raros, %', 'data.trashTiers.rare') + num('Lendários, %', 'data.trashTiers.legendary'))}</div>`;
    },
    invasion() {
      const g = st.data, f = g.factions[st.faction], p = `data.factions.${st.faction}`, foes = who(st.d.invaders);
      const rows = (k, one) => f[k].map((m, i) => `<div class="gr-row"><select class="input" data-act="foe" data-k="${k}" data-i="${i}" aria-label="${one} ${i + 1}">${options(foes, m.name)}</select><input class="input" type="number" data-set="${esc(p)}.${k}.${i}.level" value="${esc(m.level)}" aria-label="Nível de ${esc(m.name)}"><button type="button" class="btn-chip" data-act="less" data-list="${esc(p)}.${k}" data-i="${i}" aria-label="Tirar ${esc(m.name)}"${f[k].length <= (k === 'monsters' ? 3 : 1) ? ' disabled' : ''}>Tirar</button>${k === 'bosses' ? `<input class="input gr-wide" type="text" maxlength="40" placeholder="Nome próprio, se quiser" data-set="${esc(p)}.bosses.${i}.rename" value="${esc(m.rename || '')}" aria-label="Nome próprio de ${esc(m.name)}">` : ''}</div>`).join('');
      return `<div class="tr-bar"><label class="gr-l">Facção<select class="input" data-act="side">${options(Object.entries(g.factions).map(([k, q]) => [k, q.name]), st.faction)}</select></label><label class="gr-l">Lugar<select class="input" data-act="area">${options(st.d.invasion.areas.map((a) => [a.key, `${a.name}, nível ${a.level}${a.enabled ? '' : ', desligado'}`]), st.area)}</select></label><label class="gr-l">Defensores<input class="input" type="number" min="1" max="50" data-act="players" value="${esc(st.players)}"></label></div>
        <div class="gr-play"><div id="gr-shown"></div></div><div class="sz-grid">
        ${card('A facção', `${text('Nome em inglês', `${p}.name`, 'maxlength="40"')}<label class="sz-f"><span>Cor</span><input class="input" type="color" data-set="${esc(p)}.color" value="${esc(f.color)}"></label>${st.d.invasion.factions[st.faction] ? '' : '<p class="muted">Uma facção nova entra no sorteio das invasões assim que o servidor atualizar. Ela não dá reputação.</p>'}`)}
        ${card('Monstros', `${rows('monsters', 'Monstro')}<button type="button" class="btn-chip" data-act="invader">Mais um monstro</button>`)}${card('Comandantes', `${rows('bosses', 'Comandante')}<button type="button" class="btn-chip" data-act="lord">Mais um comandante</button><p class="muted">Vem o mais forte que não passa do nível do lugar.</p>`)}</div>
        <h2 class="gr-title">Todas as invasões</h2><div class="sz-grid">
        ${card('Ondas', num('Quantas', 'data.waves.count') + num('Monstros na primeira', 'data.waves.base') + num('A mais por onda', 'data.waves.perWave') + two('Tamanho do grupo', 'data.waves.packSize') + num('A próxima vem quando sobra, %', 'data.waves.nextAtLeft', 100) + num('Ou depois destes segundos', 'data.waves.maxWaveSeconds'))}
        ${card('Monstros especiais', `<table class="gr-table"><thead><tr><th></th><th>Onda 1, %</th><th>A mais por onda</th></tr></thead><tbody>${[['magic', 'Mágicos'], ['rare', 'Raros'], ['legendary', 'Lendários']].map(([k, t]) => `<tr><th>${t}</th>${[0, 1].map((i) => `<td><input class="input" type="number" data-set="data.tiers.${k}.${i}" value="${g.tiers[k][i]}" aria-label="${t}, ${i ? 'a mais por onda' : 'onda 1'}"></td>`).join('')}</tr>`).join('')}</tbody></table>`)}
        ${card('Comandante e prêmios', num('Vida por nível do lugar', 'data.boss.hpPerLevel') + num('Vida mínima', 'data.boss.minHealth') + num('Ouro de todos, por nível', 'data.rewards.goldBase') + num('Ouro dividido, por nível', 'data.rewards.goldPool') + num('Chance de único, %', 'data.rewards.uniqueChance', 0.01, 'any'))}</div>`;
    },
    mini() {
      const g = st.data, foes = who(st.d.invaders);
      return `<div class="gr-play"><div id="gr-shown"></div></div><div class="sz-grid">
        ${card('Ordem dos eventos', `${g.rotation.map((k, i) => `<div class="gr-order"><i style="--dot:${EVENT[k][1]}"></i><span>${esc(EVENT[k][0])}</span><button type="button" class="btn-chip" data-act="up" data-i="${i}"${i ? '' : ' disabled'} aria-label="Subir ${EVENT[k][0]}">Subir</button></div>`).join('')}<p class="muted">Horários: ${g.slots.join(', ')}. O Calendário mostra os outros eventos do dia.</p>${num('Eventos com prêmio por dia', 'data.dailyRewards')}`)}
        ${Object.keys(EVENT).map((k) => card(EVENT[k][0], num('Duração, em minutos', `data.kinds.${k}.minutes`) + num('Ouro, vezes o normal', `data.kinds.${k}.goldMult`, 1, 'any') + num('Pontos para ganhar', `data.kinds.${k}.minScore`) + (g.kinds[k].goblins ? num('Goblins no começo', `data.kinds.${k}.goblins.count`) + num('A mais por jogador', `data.kinds.${k}.goblins.perPlayer`) + num('No máximo', `data.kinds.${k}.goblins.max`) + num('Voltam a cada, segundos', `data.kinds.${k}.goblins.waveSeconds`) + num('Raio', `data.kinds.${k}.goblins.radius`) : ''))).join('')}
        ${card('Lugares da caça e campeões', `${g.huntBands.map((b, i) => `<div class="gr-row"><select class="input" data-set="data.huntBands.${i}.area" aria-label="Lugar ${i + 1}">${options(st.d.places.map((p) => [p.key, p.name]), b.area)}</select><input class="input" type="number" data-set="data.huntBands.${i}.level" value="${esc(b.level)}" aria-label="Nível do lugar ${i + 1}"><button type="button" class="btn-chip" data-act="less" data-list="data.huntBands" data-i="${i}" aria-label="Tirar o lugar ${i + 1}"${g.huntBands.length < 3 ? ' disabled' : ''}>Tirar</button><select class="input gr-wide" data-set="data.huntBands.${i}.champion" aria-label="Campeão do lugar ${i + 1}">${options(foes, b.champion)}</select></div>`).join('')}<button type="button" class="btn-chip" data-act="band"${g.huntBands.length > 7 ? ' disabled' : ''}>Mais um lugar</button>`)}</div>`;
    },
  };
  const ORB = { 29856: 'Orbs of Upheaval', 29857: 'Orbs of Fate', 29855: 'Orbs of Grafting' };

  // ---------------------------------------------------------------- what the server says of it
  const shows = {
    dungeon(g) {
      let floor = ''; g.rows.forEach((r, y) => { for (const m of r.matchAll(/\.+/g)) floor += `<rect x="${m.index}" y="${y}" width="${m[0].length}" height="1.04"/>`; });
      const [x1, y1, x2, y2] = g.bossRoom, top = Math.max(...g.runs.map((r) => r.total), 900);
      return `<div class="gr-dungeon"><figure><svg viewBox="-1 -1 ${g.w + 2} ${g.h + 2}" role="img" aria-label="Desenho da masmorra: ${g.rooms} salas, ${g.packs} grupos, ${g.monsters} monstros"><g class="gr-floor">${floor}</g><rect class="gr-lair" x="${x1}" y="${y1}" width="${x2 - x1 + 1}" height="${y2 - y1 + 1}"/>${g.spots.map(([x, y, n, who2]) => `<circle class="gr-spot" cx="${x + 0.5}" cy="${y + 0.5}" r="${0.7 + n * 0.18}"><title>${n} × ${esc(who2)}</title></circle>`).join('')}<circle class="gr-start" cx="${g.start[0] + 0.5}" cy="${g.start[1] + 0.5}" r="1.6"><title>Entrada</title></circle><circle class="gr-boss" cx="${g.boss[0] + 0.5}" cy="${g.boss[1] + 0.5}" r="2.2"><title>${esc(st.data.boss.name)}</title></circle></svg>
        <figcaption><span><i class="gr-start"></i>Entrada</span><span><i class="gr-spot"></i>Grupo de monstros</span><span><i class="gr-boss"></i>Chefe</span></figcaption></figure>
        <div><p class="lp-facts"><b>${g.rooms}</b> salas, <b>${g.packs}</b> grupos, <b>${g.monsters}</b> monstros.</p><table class="gr-runs"><caption>Tempo de uma corrida sozinho, por dificuldade</caption><thead><tr><th>Dif.</th><th>Total</th><th></th><th>Chefe</th></tr></thead><tbody>${g.runs.map((r, i) => `<tr><td>${i + 1}</td><td>${time(r.total)}</td><td><span class="gr-bar" style="width:${Math.min(100, r.total / top * 100)}%"></span></td><td>${time(r.boss)}</td></tr>`).join('')}</tbody></table><p class="muted">O limite do jogo é de 15 minutos. O relógio sai das regras do servidor para um personagem típico do nível.</p></div></div>`;
    },
    raid(g) {
      const last = g.rects[g.rects.length - 1], w = last[2] + last[4];
      const boss = g.bosses[st.boss], most = Math.max(...boss.times, st.data.bosses[st.boss].enrageAt);
      return `<svg class="gr-raid" viewBox="-1 -1 ${w + 2} ${last[5] + 2}" role="group" aria-label="Salas da raide">${g.rects.map(([k, i, x, y, rw, rh]) => (k === 'room' ? `<g class="gr-room${i - 1 === st.boss ? ' active' : ''}" data-act="boss" data-i="${i - 1}" tabindex="0" role="button" aria-label="${esc(st.data.bosses[i - 1].name)}"><rect x="${x}" y="${y}" width="${rw}" height="${rh}"/><text x="${x + rw / 2}" y="${y + rh / 2 + 3}">${i}</text></g>` : `<rect class="gr-hall" x="${x}" y="${y}" width="${rw}" height="${rh}"/>`)).join('')}</svg>
        <div class="chip-row">${st.data.bosses.map((b, i) => `<button type="button" class="btn-chip${i === st.boss ? ' active' : ''}" data-act="boss" data-i="${i}" aria-pressed="${i === st.boss}">${i + 1}. ${esc(b.name)}</button>`).join('')}</div>
        <table class="gr-runs"><caption>Tempo para vencer com a vida da ficha (${fmt(boss.health)})</caption><thead><tr><th>Jogadores</th><th>Tempo</th><th></th><th>Grupo no corredor</th></tr></thead><tbody>${[1, 5, 10, 15].map((n, i) => `<tr><td>${n}</td><td>${time(boss.times[i])}</td><td><span class="gr-bar" style="width:${boss.times[i] / most * 100}%"></span></td><td>${g.packs[i]} monstros</td></tr>`).join('')}<tr><td>Fúria</td><td>${time(st.data.bosses[st.boss].enrageAt)}</td><td><span class="gr-bar gr-line" style="width:${st.data.bosses[st.boss].enrageAt / most * 100}%"></span></td><td></td></tr></tbody></table>`;
    },
    invasion(g) {
      const most = Math.max(...g.waves.map((w) => w.count));
      return `<p class="lp-facts">Ondas de <b>${esc(st.data.factions[st.faction].name)}</b> no nível <b>${g.level}</b>, com ${esc(st.players)} ${st.players === 1 ? 'defensor' : 'defensores'}.</p><table class="gr-runs"><thead><tr><th>Onda</th><th>Monstros</th><th></th><th>Quem vem</th></tr></thead><tbody>${g.waves.map((w, i) => `<tr><td>${i + 1}</td><td>${w.count}</td><td><span class="gr-bar" style="width:${w.count / most * 100}%"></span></td><td>${Object.entries(w.names).sort((a, b) => b[1] - a[1]).map(([n, c]) => `${c} ${esc(n)}`).join(', ')}</td></tr>`).join('')}</tbody></table>${g.boss ? `<p>Na última onda vem <b>${esc(g.boss.rename || g.boss.name)}</b>, com ${fmt(g.boss.health)} de vida.</p>` : ''}`;
    },
    mini(g) {
      const place = (k) => (st.d.places.find((p) => p.key === k) || { name: k }).name;
      return `<div class="gr-scroll"><table class="gr-days"><caption>Cinco dias seguidos, no horário de Brasília</caption><thead><tr><th>Dia</th>${st.data.slots.map((s) => `<th>${s}</th>`).join('')}</tr></thead><tbody>${g.days.map((d, i) => `<tr><th>${i + 1}</th>${d.map((e) => `<td style="--dot:${EVENT[e.kind][1]}"><b>${esc(EVENT[e.kind][0])}</b>${e.band ? `<span>${esc(place(e.band))}</span>` : ''}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;
    },
  };

  // ---------------------------------------------------------------- what the buttons do
  const act = {
    open: async (d, el) => { if (!el.value || !leave()) { paint(); return; } await choose('dungeon', el.value); },
    fresh: async () => {
      if (!leave()) return; const g = copy(st.d.dungeons[st.d.dungeons.length - 1]);
      Object.assign(g, { name: 'The New Delve', seed: 1 + Math.floor(Math.random() * 99999), forge: true }); g.boss.name = 'Name of the Boss'; g.dungeon.level = Math.min(2500, g.dungeon.level + 100);
      Object.assign(st, { part: 'dungeon', id: '', data: g, fresh: true, past: [], out: null }); draw(); await check();
    },
    fit: () => work(async () => {
      const sent = [st.part, st.id, now()].join('|'), { data } = await M().must('groups', 'fit', body()); // the answer is for this dungeon with these numbers
      if ([st.part, st.id, now()].join('|') !== sent) { B().toast('Você mudou a masmorra durante a conta. Nada foi ajustado, peça de novo.', true); return; }
      change(() => { st.data = data; }); B().toast('Desenho, vida do chefe e vida dos monstros ajustados');
    }),
    seed: () => change(() => { st.data.seed = 1 + Math.floor(Math.random() * 99999); }),
    less: ({ list, i }) => change(() => { at(list).splice(Number(i), 1); }),
    monster: () => change(() => { const l = st.data.spawns.monsters, used = l.map((r) => r[0]), lv = st.data.dungeon.level, near = st.d.hunters.filter((m) => !m.boss && m.level && !used.includes(m.name)).sort((a, b) => Math.abs(a.level - lv) - Math.abs(b.level - lv))[0]; l.push([near.name, 2]); }),
    boss: ({ i }) => { st.boss = Number(i); paint(); },
    sheet: () => { const m = st.d.sheets[st.data.bosses[st.boss].name]; if (m) B().selectMonster(m); },
    mech: ({ i, m }) => change(() => { const l = st.data.bosses[st.boss].phases[i].mech, k = l.indexOf(m); if (k < 0) l.push(m); else l.splice(k, 1); }),
    phase: () => change(() => { const l = st.data.bosses[st.boss].phases, last = l[l.length - 1]; l.push({ at: Math.round(last.at * 50) / 100, name: 'Last Stand', mech: [...last.mech], yell: 'YOU WILL NOT LEAVE!' }); }),
    pack: () => change(() => { st.data.trash[st.boss].packs.push([st.d.trash[0], st.d.trash[1]]); }),
    gear: ({ id }) => change(() => { const l = st.data.bosses[st.boss].gear, k = l.indexOf(Number(id)); if (k < 0) l.push(Number(id)); else l.splice(k, 1); }),
    side: async (d, el) => { st.faction = el.value; paint(); await check(); }, area: async (d, el) => { st.area = el.value; await check(); },
    players: async (d, el) => { st.players = Math.max(1, Math.min(50, Math.round(Number(el.value)) || 1)); await check(); },
    foe: ({ k, i }, el) => change(() => { const m = st.data.factions[st.faction][k][i], f = st.d.invaders.find((q) => q.name === el.value); m.name = f.name; m.level = Math.max(1, f.level || m.level); }),
    invader: () => add('monsters'), lord: () => add('bosses'),
    faction: () => {
      const name = window.prompt('Nome da facção, em inglês'); if (!name) return; const key = name.toLowerCase().normalize('NFD').replace(/[^a-z0-9]+/g, '_').replace(/^_+|_+$/g, '').slice(0, 20);
      if (st.data.factions[key]) { B().toast('Esta facção já existe.', true); return; }
      change(() => { st.data.factions[key] = { name, color: '#c86a3c', like: st.faction, monsters: copy(st.data.factions[st.faction].monsters), bosses: copy(st.data.factions[st.faction].bosses) }; st.faction = key; });
    },
    up: ({ i }) => change(() => { const l = st.data.rotation, k = Number(i); [l[k - 1], l[k]] = [l[k], l[k - 1]]; }),
    band: () => change(() => { const l = st.data.huntBands, last = l[l.length - 1], free = st.d.places.find((p) => !l.some((b) => b.area === p.key)); if (free) l.push({ area: free.key, level: Math.min(2500, last.level + 100), champion: last.champion }); }),
  };
  const add = (k) => change(() => { const l = st.data.factions[st.faction][k], top = l[l.length - 1].level, m = st.d.invaders.find((q) => q.level >= top && !l.some((x) => x.name === q.name)) || st.d.invaders.find((q) => !l.some((x) => x.name === q.name)); l.push({ name: m.name, level: Math.max(1, m.level) }); });
  const work = async (fn) => { st.busy = true; notes(); try { await fn(); } finally { st.busy = false; notes(); } };
  const doing = {
    undo: () => { [st.data, st.words] = JSON.parse(st.past.pop()); if (st.part === 'invasion' && !st.data.factions[st.faction]) st.faction = Object.keys(st.data.factions)[0]; paint(); return check(); },
    try: () => work(async () => { await M().follow(await M().must('groups', 'try', body()), $('gr-job'), 'Testando numa cópia'); }),
    save: () => M().save('groups', body(), async () => { const id = st.out.id; await load(id); await work(async () => { await M().follow(await M().must('groups', 'remake', {}), $('gr-job'), 'Refazendo o que lê as masmorras e os eventos'); }); }),
  };
  document.addEventListener('keydown', (e) => { const g = e.target.closest && e.target.closest('.gr-room'); if (g && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); act.boss(g.dataset); } });
  window.ForgeGroups = { activate, choose: async (part, id) => { await activate(); if (leave()) await choose(part, id); }, state: st };
})();
