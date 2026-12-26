/* Cinders Forge: the sounds of the game (O1091). Every sound plays as loud as in the game; its volume and its wait change here, a file takes
   another recording, a monster takes another voice. Cuts are made by the generators' own code; nothing is written before the save. */
(() => {
  'use strict';
  const B = () => window.ForgeBridge, M = () => window.ForgeMaker, $ = (id) => document.getElementById(id), esc = (s) => String(s === undefined || s === null ? '' : s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]), go = (fn) => M().go(fn);
  const PARTS = [['combat', 'Combate'], ['spells', 'Magias'], ['monsters', 'Monstros'], ['world', 'Mundo'], ['events', 'Eventos'], ['ui', 'Janelas'], ['steps', 'Passos'], ['loops', 'Música e ambiente'], ['voices', 'Voz de cada monstro']];
  const NAME = { hit: 'Golpe', crit: 'Golpe crítico', hurt: 'Você apanha', dodge: 'Esquiva', block: 'Bloqueio', kill: 'Morte do alvo', heavy: 'Peso do golpe', warn: 'Aviso de chefe', potion: 'Poção', fire: 'Fogo', ice: 'Gelo', energy: 'Energia', holy: 'Sagrado', death: 'Morte', earth: 'Terra', physical: 'Físico', heal: 'Cura',
    levelup: 'Subir de nível', loot_rare: 'Saque raro', loot_great: 'Saque ótimo', loot_unique: 'Saque único', goal: 'Meta cumprida', player_death: 'Você morre', quest_step: 'Passo de missão', quest_done: 'Missão completa', npc_buy: 'Compra no NPC', npc_sell: 'Venda no NPC', ui_open: 'Abrir janela', ui_close: 'Fechar janela', ui_click: 'Clique',
    door_wood_open: 'Abrir porta de madeira', door_wood_close: 'Fechar porta de madeira', door_iron_open: 'Abrir porta de ferro', door_iron_close: 'Fechar porta de ferro', door_stone_open: 'Abrir porta de pedra', door_stone_close: 'Fechar porta de pedra', door_fence_open: 'Abrir cerca', door_fence_close: 'Fechar cerca', door_curtain: 'Cortina',
    chest: 'Baú', crate: 'Caixote', drawer: 'Gaveta', coffin: 'Caixão', lever: 'Alavanca', animal_cow: 'Vaca', animal_pig: 'Porco', animal_sheep: 'Ovelha', animal_chicken: 'Galinha', animal_turkey: 'Peru', animal_bison: 'Bisão', animal_bees: 'Abelhas' };
  const FAM = { undead: 'Morto-vivo', ghost: 'Fantasma', beast: 'Fera', insect: 'Inseto', demon: 'Demônio', dragon: 'Dragão', fire: 'Fogo', ice: 'Gelo', earth: 'Terra', energy: 'Energia', humanoid: 'Humano', golem: 'Golem', slime: 'Gosma' };
  const EV = { attack: 'Ataque', hurt: 'Dor', death: 'Morte', idle: 'Parado' };
  const GROUND = { stone: 'Pedra', wood: 'Madeira', grass: 'Grama', dirt: 'Terra', sand: 'Areia', snow: 'Neve', water: 'Água', mud: 'Lama', metal: 'Metal', marble: 'Mármore', cloud: 'Nuvem', lavarock: 'Rocha de lava' };
  const LOOP = { arena: 'arena', boss: 'chefe', dungeon: 'masmorra', hunt: 'caçada', login: 'entrada', town: 'cidade', cave: 'caverna', crypt: 'cripta', desert: 'deserto', forest: 'floresta', hell: 'inferno', lava: 'lava', plains: 'planície', shore: 'praia', sky: 'céu', snow: 'neve', swamp: 'pântano', void: 'vazio' };
  // a fight as the game would play it: ms, set
  const FIGHT = [[0, 'hit'], [120, 'm_humanoid_hurt'], [650, 'hit'], [900, 'fire'], [980, 'm_undead_hurt'], [1300, 'hurt'], [1700, 'crit'], [1700, 'heavy'], [1900, 'm_undead_attack'], [2300, 'energy'], [2550, 'dodge'], [2900, 'heal'], [3300, 'hit'], [3500, 'kill'], [3500, 'heavy'], [3560, 'm_undead_death'], [4200, 'm_beast_attack'], [4500, 'ice'], [4900, 'block'], [5300, 'kill'], [5340, 'm_beast_death'], [6000, 'loot_unique']];
  const st = { d: null, part: 'combat', q: '', ed: null, pick: '', up: null, cut: null, from: 0, len: 600, own: false, title: '', url: '', cc0: false, on: new Set(), timers: [], more: 60, near: 3, busy: false };
  const blank = () => ({ sets: {}, events: {}, voices: {}, swaps: {} }), num = (v) => esc(String(v).replace('.', ','));
  const many = () => ['sets', 'events', 'voices', 'swaps'].reduce((n, k) => n + Object.keys(st.ed[k]).length, 0), body = () => ({ ...st.ed, swaps: Object.fromEntries(Object.entries(st.ed.swaps).map(([k, s]) => [k, { cut: s.cut, origin: s.origin }])) });

  const me = window.ForgeBridge.page({ tab: 'sounds', dirty: () => many() || st.up || st.cut, loaded: () => st.d, reload: async () => { stop(); await open(); } });
  async function activate() {
    if (me.fresh(st.d)) return; if (!st.d) new MutationObserver(() => { if ($('view-sounds').classList.contains('hidden')) stop(); }).observe($('view-sounds'), { attributes: true, attributeFilter: ['class'] });
    $('so-body').innerHTML = '<p class="muted">Lendo os sons.</p>'; await open();
  }
  async function open() { st.d = await M().load('sounds'); st.ed = blank(); st.up = st.cut = null; draw(); }

  // ---------------------------------------------------------------- the rows: a set, or an event of every monster family
  function rows() {
    if (st.part === 'monsters') return st.d.families.flatMap((f) => Object.keys(st.d.events).map((e) => ({ id: `m_${f}_${e}`, where: 'events', key: e, name: `${FAM[f]}: ${EV[e].toLowerCase()}`, files: Object.keys(st.d.files).filter((k) => new RegExp(`^monsters/${f}_${e}(_\\d+)?$`).test(k)) }))).filter((r) => r.files.length);
    if (st.part === 'steps') return st.d.steps.map((s) => ({ id: s.id, name: GROUND[s.id] || s.id, files: s.files, gain: s.gain }));
    if (st.part === 'loops') return Object.keys(st.d.files).filter((k) => /^(music|ambience)\//.test(k)).map((k) => { const n = k.split(/_/).pop(); return { id: k, name: `${k.startsWith('music') ? 'Música' : 'Ambiente'}: ${LOOP[n] || n}`, files: [k], loop: true }; });
    return st.d.sets.filter((s) => s.group === st.part).map((s) => ({ id: s.id, where: 'sets', key: s.id, name: NAME[s.id] || s.id, files: s.files }));
  }
  const base = (r) => (r.where === 'events' ? st.d.events[r.key] : st.d.sets.find((s) => s.id === r.key)), value = (r) => (r.where ? st.ed[r.where][r.key] || { db: base(r).db, gap: base(r).gap } : null);
  /** the set a name of the fight means */
  function named(id) {
    if (!id.startsWith('m_')) { const s = st.d.sets.find((q) => q.id === id); return { where: 'sets', key: id, files: s.files }; }
    const m = /^m_([a-z]+)_([a-z]+)$/.exec(id); return { where: 'events', key: m[2], files: Object.keys(st.d.files).filter((k) => new RegExp(`^monsters/${m[1]}_${m[2]}(_\\d+)?$`).test(k)) };
  }

  // ---------------------------------------------------------------- playing: the gain the client gives (soundlogic.lua fileGain), times how near the page listens
  function stop() { st.timers.forEach(clearTimeout); st.timers = []; st.on.forEach((a) => a.pause()); st.on.clear(); mark(); }
  function sound(url, db, level, key) {
    const a = new Audio(url), gain = db === null || level === null || level === undefined ? 0.5 : Math.min(0.7, 10 ** ((db - level) / 20));
    a.volume = Math.min(1, gain * st.near); a.dataset.key = key; st.on.add(a); const end = () => { st.on.delete(a); mark(); }; a.onended = end; a.onerror = end; a.play().then(mark, (e) => { end(); if (e.name === 'NotAllowedError') B().toast('O navegador bloqueou o som desta página.', true); });
  }
  function hear(key, r) {
    const s = st.ed.swaps[key], f = st.d.files[key];
    let db = value(r) ? value(r).db : null; if (key.startsWith('steps/')) { const c = st.d.steps.find((x) => x.files.includes(key)); db = f.level + 20 * Math.log10(c.gain * 0.6 ** 1.5); }
    sound(s ? `/api/sound/file?cut=${s.cut}` : `/api/sound/file?key=${encodeURIComponent(key)}`, db, s ? s.level : f.level, key);
  }
  const any = (l) => l[Math.floor(Math.random() * l.length)];
  function mark() { const on = new Set([...st.on].map((a) => a.dataset.key)); document.querySelectorAll('#so-body [data-hear]').forEach((b) => b.classList.toggle('on', on.has(b.dataset.hear))); }

  // ---------------------------------------------------------------- the frame
  function draw() {
    $('so-body').innerHTML = `<div class="tr-bar"><div class="chip-row" id="so-parts">${PARTS.map(([k, t]) => `<button type="button" class="btn-chip" data-part="${k}">${t}</button>`).join('')}</div>
        <input class="input" id="so-q" type="search" placeholder="Buscar" aria-label="Buscar um som"><label class="so-near">Volume de escuta <input type="range" id="so-near" min="0.5" max="6" step="0.1" value="${esc(st.near)}"></label>
        <button type="button" class="btn btn-secondary" data-do="fight">Ouvir uma luta</button><button type="button" class="btn btn-secondary" data-do="stop">Parar</button></div>
      <div class="sz-two"><div id="so-list"></div><aside class="sz-side" id="so-side"></aside></div><div id="so-job"></div>
      <div class="lf-bar"><span class="lf-count" id="so-count"></span><button type="button" class="btn btn-secondary" data-do="drop">Largar as mudanças</button><button type="button" class="btn btn-secondary" data-do="try">Testar numa cópia</button><button type="button" class="btn btn-primary" data-do="save">Ver diferença e gravar</button></div>`;
    const el = $('so-body'); el.querySelectorAll('[data-do]').forEach((b) => { b.onclick = () => go(doing[b.dataset.do]); });
    el.querySelectorAll('[data-part]').forEach((b) => { b.onclick = () => { st.part = b.dataset.part; st.more = 60; list(); }; });
    $('so-q').value = st.q; $('so-q').oninput = (e) => { st.q = e.target.value; st.more = 60; list(); }; $('so-near').oninput = (e) => { st.near = Number(e.target.value); };
    list(); side();
  }
  function list() {
    $('so-parts').querySelectorAll('[data-part]').forEach((b) => { b.classList.toggle('active', b.dataset.part === st.part); b.setAttribute('aria-pressed', b.dataset.part === st.part); });
    const q = st.q.toLowerCase(), el = $('so-list');
    if (st.part === 'voices') {
      const all = st.d.voices.filter((v) => !q || v.name.toLowerCase().includes(q) || FAM[v.family].toLowerCase().includes(q));
      el.innerHTML = `<p class="muted">Cada monstro usa os sons de uma família. ${all.length} monstros.</p><div class="so-voices">${all.slice(0, st.more).map((v) => { const f = st.ed.voices[v.name] || v.family; return `<div class="so-voice ${st.ed.voices[v.name] ? 'moved' : ''}"><button type="button" class="so-play" data-voice="${esc(v.name)}" aria-label="Ouvir ${esc(v.name)}">▶</button><span>${esc(v.name)}</span><select class="input" data-family="${esc(v.name)}" aria-label="Voz de ${esc(v.name)}">${st.d.families.map((x) => `<option value="${esc(x)}" ${x === f ? 'selected' : ''}>${esc(FAM[x])}</option>`).join('')}</select></div>`; }).join('')}</div>${all.length > st.more ? '<button type="button" class="btn btn-secondary" data-more>Mostrar mais</button>' : ''}`;
      el.querySelectorAll('[data-family]').forEach((s) => { s.onchange = () => { const n = s.dataset.family, was = st.d.voices.find((v) => v.name === n).family; if (s.value === was) delete st.ed.voices[n]; else st.ed.voices[n] = s.value; s.parentElement.classList.toggle('moved', s.value !== was); count(); }; });
      el.querySelectorAll('[data-voice]').forEach((b) => { b.onclick = () => { const n = b.dataset.voice, f = st.ed.voices[n] || st.d.voices.find((v) => v.name === n).family, r = named(`m_${f}_attack`); stop(); hear(any(r.files), r); }; });
      const more = el.querySelector('[data-more]'); if (more) more.onclick = () => { st.more += 120; list(); };
      count(); return;
    }
    const all = rows().filter((r) => !q || r.name.toLowerCase().includes(q) || r.files.some((f) => f.includes(q)));
    const note = { monsters: 'O volume e a espera de cada momento valem para todas as famílias.', steps: 'Todos os chãos soam com a mesma força. A Forge acerta o ganho de um chão quando um passo dele muda.', loops: 'As músicas e os ambientes são feitos por código. Aqui eles só tocam.', spells: 'O elemento da magia escolhe o som.' }[st.part];
    el.innerHTML = `${note ? `<p class="muted">${note}</p>` : ''}${all.map((r) => { const v = value(r), moved = r.where && st.ed[r.where][r.key]; return `<div class="so-row ${moved ? 'moved' : ''}" data-row="${esc(r.id)}"><button type="button" class="so-play" data-any aria-label="Ouvir ${esc(r.name)}">▶</button><b>${esc(r.name)}</b>
        <div class="so-files">${r.files.map((k) => `<button type="button" class="btn-chip ${k === st.pick ? 'active' : ''} ${st.ed.swaps[k] ? 'so-new' : ''}" data-hear="${esc(k)}">${esc(k.split('/')[1])}</button>`).join('')}</div>
        ${v ? `<label class="so-db">Volume <input type="range" min="-34" max="-12" step="0.5" value="${esc(v.db)}" data-db><output>${num(v.db)} dB</output></label><label class="so-gap">Espera <input class="input" type="number" min="10" max="60000" step="10" value="${esc(v.gap)}" data-gap> ms</label>` : ''}</div>`; }).join('') || '<p class="muted">Nenhum som com esse nome.</p>'}`;
    el.querySelectorAll('[data-row]').forEach((node) => {
      const r = all.find((x) => x.id === node.dataset.row); node.querySelector('[data-any]').onclick = () => { stop(); hear(any(r.files), r); };
      node.querySelectorAll('[data-hear]').forEach((b) => { b.onclick = () => { stop(); hear(b.dataset.hear, r); if (st.pick !== b.dataset.hear) { st.pick = b.dataset.hear; st.up = st.cut = null; el.querySelectorAll('[data-hear]').forEach((x) => x.classList.toggle('active', x === b)); side(); } }; });
      const db = node.querySelector('[data-db]'), gap = node.querySelector('[data-gap]'); if (!db) return;
      const set = () => { const v = { db: Number(db.value), gap: Number(gap.value) }, b = base(r); if (v.db === b.db && v.gap === b.gap) delete st.ed[r.where][r.key]; else st.ed[r.where][r.key] = v; node.querySelector('output').textContent = `${num(v.db)} dB`; node.classList.toggle('moved', Boolean(st.ed[r.where][r.key])); count(); };
      db.oninput = set; db.onchange = () => { set(); stop(); hear(any(r.files), r); if (r.where === 'events') list(); }; gap.onchange = () => { set(); if (r.where === 'events') list(); };
    });
    count(); mark();
  }
  function count() { const n = many(); $('so-count').textContent = n ? `${n} ${n === 1 ? 'mudança' : 'mudanças'}` : 'Nada mudou'; for (const k of ['drop', 'try', 'save']) $('so-body').querySelector(`.lf-bar [data-do="${k}"]`).disabled = !n || st.busy; }

  // ---------------------------------------------------------------- the file at the side
  function side() {
    const f = st.d.files[st.pick], el = $('so-side'), box = (h) => { el.innerHTML = `<div class="sz-card">${h}</div>`; };
    if (!f) { box('<h3>Um som</h3><p class="muted">Clique no nome de um arquivo para ouvir e trocar.</p>'); return; }
    const s = st.ed.swaps[st.pick], o = f.source, name = esc(st.pick.split('/')[1]);
    if (!o) { box(`<h3>${name}</h3><p>${num(f.seconds)} s. Feito por código.</p>`); return; }
    const from = s ? `${esc(s.origin.title)}, ${s.origin.own ? 'gravação sua' : 'do Freesound'}` : `${esc(o.title)}${o.author ? `, de ${esc(o.author)}` : ''}${o.own ? ', gravação sua' : ''}`;
    box(`<h3>${name}</h3><p>${from}. ${num(s ? s.seconds : f.seconds)} s.</p>${s ? '<button type="button" class="btn-chip" data-side="back">Voltar ao som de antes</button><br>' : ''}
      ${st.d.ffmpeg ? '<label class="btn btn-secondary so-up">Escolher outra gravação<input type="file" accept="audio/*" id="so-file"></label><p class="muted">Pode ser WAV, OGG, MP3, FLAC ou M4A. O arquivo fica neste computador.</p>' : '<p class="muted">Para trocar um arquivo, instale o ffmpeg neste computador.</p>'}
      ${st.up ? `<canvas id="so-wave" width="560" height="140" tabindex="0" aria-label="Gravação. Arraste para escolher o trecho."></canvas>
        <div class="field-row"><label class="sz-f"><span>Começo, ms</span><input class="input" type="number" min="0" step="10" id="so-from" value="${esc(st.from)}"></label><label class="sz-f"><span>Duração, ms</span><input class="input" type="number" min="40" max="${f.most * 1000}" step="10" id="so-len" value="${esc(st.len)}"></label></div>
        <button type="button" class="btn btn-secondary" data-side="cut">Cortar e ouvir</button><p class="muted">Este som tem no máximo ${num(f.most)} s.</p>
        <label class="lf-bool"><input type="checkbox" id="so-own" ${st.own ? 'checked' : ''}> A gravação é minha</label><label class="sz-f"><span>Nome da gravação</span><input class="input" id="so-title" value="${esc(st.title)}"></label>
        ${st.own ? '' : `<label class="sz-f"><span>Página no Freesound</span><input class="input" id="so-url" placeholder="https://freesound.org/people/autor/sounds/123/" value="${esc(st.url)}"></label><label class="lf-bool"><input type="checkbox" id="so-cc0" ${st.cc0 ? 'checked' : ''}> A página diz Creative Commons 0</label>`}
        <button type="button" class="btn btn-primary" data-side="use" ${st.cut ? '' : 'disabled'}>Usar este som</button>` : ''}`);
    el.querySelectorAll('[data-side]').forEach((b) => { b.onclick = () => go(at[b.dataset.side]); });
    const file = $('so-file'); if (file) file.onchange = () => go(() => take(file.files[0]));
    if (!st.up) return;
    for (const [id, k, box2] of [['so-title', 'title'], ['so-url', 'url'], ['so-cc0', 'cc0', true]]) if ($(id)) $(id).oninput = (e) => { st[k] = box2 ? e.target.checked : e.target.value; };
    $('so-own').onchange = (e) => { st.own = e.target.checked; side(); };
    $('so-from').onchange = (e) => trim(Number(e.target.value), st.len); $('so-len').onchange = (e) => trim(st.from, Number(e.target.value));
    wave(); const c = $('so-wave'), ms = (e) => { const r = c.getBoundingClientRect(); return Math.max(0, Math.min(1, (e.clientX - r.left) / r.width)) * st.up.seconds * 1000; }; let a = null;
    c.onpointerdown = (e) => { a = ms(e); c.setPointerCapture(e.pointerId); }; c.onpointermove = (e) => { if (a === null) return; const b = ms(e); if (Math.abs(b - a) > 20) trim(Math.min(a, b), Math.abs(b - a), true); }; c.onpointerup = (e) => { if (a !== null && Math.abs(ms(e) - a) <= 20) trim(a, st.len); a = null; };
    c.onkeydown = (e) => { const d = { ArrowLeft: -20, ArrowRight: 20 }[e.key]; if (d) { e.preventDefault(); if (e.shiftKey) trim(st.from, st.len + d); else trim(st.from + d, st.len); } };
  }
  function trim(from, len) {
    const all = Math.floor(st.up.seconds * 1000), most = st.d.files[st.pick].most * 1000;
    st.len = Math.round(Math.max(40, Math.min(len || 40, most, all))); st.from = Math.round(Math.max(0, Math.min(from || 0, all - st.len))); st.cut = null;
    $('so-from').value = st.from; $('so-len').value = st.len; const use = $('so-side').querySelector('[data-side="use"]'); if (use) use.disabled = true; wave();
  }
  function wave() {
    const c = $('so-wave'), g = c.getContext('2d'), p = st.up.peaks, w = c.width / p.length, all = st.up.seconds * 1000, x0 = st.from / all * c.width, x1 = (st.from + st.len) / all * c.width, top = Math.max(0.05, ...p);
    g.fillStyle = '#0b0908'; g.fillRect(0, 0, c.width, c.height); g.fillStyle = '#e07a3c33'; g.fillRect(x0, 0, x1 - x0, c.height);
    p.forEach((v, i) => { const x = i * w, h = Math.max(1, v / top * (c.height - 12)); g.fillStyle = x >= x0 && x <= x1 ? '#f0a44a' : '#6b5a48'; g.fillRect(x, (c.height - h) / 2, Math.max(1, w - 0.4), h); });
  }
  async function take(file) {
    if (!file) return; const r = await fetch('/api/sound/upload', { method: 'POST', body: file }), data = await r.json(); if (!r.ok) throw new Error(data.error);
    st.up = data; st.cut = null; st.title = file.name.replace(/\.[^.]+$/, '').replace(/[*<>|"\\]/g, ' ').slice(0, 80); st.url = ''; st.cc0 = false; const loud = Math.max(...data.peaks), first = data.peaks.findIndex((v) => v > loud * 0.12);
    st.from = Math.max(0, Math.round(first / data.peaks.length * data.seconds * 1000) - 10); st.len = Math.round(Math.min(st.d.files[st.pick].seconds * 1000, data.seconds * 1000 - st.from)); side(); trim(st.from, st.len);
  }
  const at = {
    cut: async () => { const key = st.pick; st.cut = await M().must('sounds', 'cut', { key, id: st.up.id, start: st.from, length: st.len }); if (st.pick !== key) return; $('so-side').querySelector('[data-side="use"]').disabled = false; stop(); sound(`/api/sound/file?cut=${st.cut.id}`, null, null, key); },
    use: async () => {
      const key = st.pick, origin = st.own ? { own: true, title: st.title } : { title: st.title, url: st.url, cc0: st.cc0 }, swaps = { [key]: { cut: st.cut.id, origin } };
      await M().must('sounds', 'play', { ...blank(), swaps }); st.ed.swaps[key] = { cut: st.cut.id, origin, level: st.cut.level, seconds: st.cut.seconds }; st.up = st.cut = null; list(); side(); B().toast('Trocado aqui. Ouça uma luta e depois grave.');
    },
    back: () => { delete st.ed.swaps[st.pick]; list(); side(); },
  };
  const work = async (fn) => { st.busy = true; count(); try { await fn(); } finally { st.busy = false; count(); } };
  const doing = {
    stop, fight: () => { stop(); st.timers = FIGHT.map(([ms, id]) => setTimeout(() => { const r = named(id); if (r.files.length) hear(any(r.files), r); }, ms)); },
    drop: () => { if (window.confirm('Largar todas as mudanças desta página?')) { stop(); st.ed = blank(); list(); side(); } },
    try: () => work(async () => { await M().follow(await M().must('sounds', 'try', body()), $('so-job'), 'Testando os sons numa cópia'); }),
    save: () => M().save('sounds', body(), async () => { stop(); await open(); await work(async () => { await M().follow(await M().must('sounds', 'remake', {}), $('so-job'), 'Refazendo níveis, vozes e créditos'); }); st.d = await M().load('sounds'); }),
  };
  window.ForgeSounds = { activate, choose: async (part, q) => { await activate(); st.part = part; st.q = q || ''; draw(); } };
})();
