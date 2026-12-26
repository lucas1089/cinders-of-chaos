/* Cinders Forge: the build lab (O1155). Two characters side by side on the server's balance models: damage, life and the time of each boss.
   Nothing is saved in the game; the two builds stay in this browser. */
(() => {
  'use strict';
  const B = () => window.ForgeBridge, $ = (id) => document.getElementById(id), esc = (s) => B().esc(String(s === undefined || s === null ? '' : s)), nf = (n) => Number(n).toLocaleString('pt-BR');
  const KEEP = 'forge.buildlab', ROT = { default: 'Automática', single: 'Um alvo', pack: 'Grupo', alt: 'Alternativa', alt2: 'Alternativa 2' };
  const SLOT = { weapon: 'Arma', shield: 'Escudo ou livro', helmet: 'Elmo', armor: 'Armadura', legs: 'Pernas', boots: 'Botas', amulet: 'Amuleto', ring: 'Anel' };
  const EL = { fire: 'fogo', ice: 'gelo', earth: 'terra', energy: 'energia', holy: 'sagrado', death: 'morte', drown: 'afogamento', physical: 'físico' };
  const STAT = { strength: 'força', intelligence: 'inteligência', dexterity: 'destreza', vitality: 'vitalidade', spirit: 'espírito', attackSpeed: 'velocidade', absorbAllElements: 'resistência', absorbPhysical: 'defesa física', incrementHealth: 'cura' };
  const st = { d: null, two: null, opt: [null, null], r: null, busy: false, error: '', turn: 0, wait: null, best: null, look: 0 };
  const fresh = (cls, level) => ({ class: cls, level, tree: '', rotation: 'default', spells: [], keystones: [], cards: {}, jewels: [], gear: {} });
  const keep = () => { try { localStorage.setItem(KEEP, JSON.stringify(st.two)); } catch { /* private window */ } };
  const ask = async (act, body) => { const { ok, data } = await B().api(`/api/build-lab/${act}`, { method: 'POST', body, allowError: true }); if (!ok) throw new Error(data.error || 'Não deu certo.'); return data; };
  const secs = (s) => (s === null || s === undefined ? 'não vence' : s < 60 ? `${nf(s)} s` : s < 3600 ? `${Math.floor(s / 60)} min ${s % 60 ? `${s % 60} s` : ''}`.trim() : `${nf(+(s / 3600).toFixed(1))} h`);
  const diff = (a, b) => { const p = a ? 100 * (b - a) / a : 0; return Math.abs(p) < 0.5 ? 'igual' : `${p > 0 ? '+' : '-'}${nf(Math.abs(p) < 10 ? +Math.abs(p).toFixed(1) : Math.round(Math.abs(p)))}%`; };

  async function activate() {
    if (!st.d) {
      $('buildlab-body').innerHTML = '<p class="muted">Lendo as classes e os itens.</p>';
      st.d = (await B().api('/api/build-lab')).data; let old = null; try { old = JSON.parse(localStorage.getItem(KEEP)); } catch { /* none */ }
      const known = (b) => b && st.d.classes.some((c) => c.name === b.class) && Number.isInteger(b.level);
      st.two = Array.isArray(old) && old.length === 2 && old.every(known) ? old.map((b) => ({ ...fresh(b.class, b.level), ...b })) : [fresh('Warrior', 500), { ...fresh('Warrior', 500), rotation: 'single' }];
    }
    draw(); await Promise.all([0, 1].map(open)); await run();
  }
  /** what the character of one side can pick; the picks it can no longer hold fall away */
  async function open(i) {
    const b = st.two[i], twin = st.opt[1 - i]; let o;
    if (twin && twin.class === b.class && twin.level === b.level && st.opt[i] !== null) o = twin; else o = await ask('options', { class: b.class, level: b.level });
    if (st.two[i] !== b && (st.two[i].class !== b.class || st.two[i].level !== b.level)) return;
    st.opt[i] = o; const q = st.two[i], has = (l, k) => l.some((x) => (x.key || x.name) === k);
    if (!has(o.trees, q.tree)) q.tree = ''; if (q.rotation !== 'own' && !o.rotations[q.rotation]) q.rotation = 'default';
    q.spells = q.spells.filter((s) => has(o.spells, s)); q.keystones = q.keystones.filter((k) => has(o.keystones, k)); q.jewels = q.jewels.filter((k) => has(o.jewels, k));
    q.cards = Object.fromEntries(Object.entries(q.cards).filter(([s, e]) => o.cards.some((c) => c.spell === s && c.elements.includes(e))));
    q.gear = Object.fromEntries(Object.entries(q.gear).filter(([s, id]) => fits(i, s).some((g) => g.id === id))); side(i);
  }
  const fits = (i, slot) => { const b = st.two[i], line = st.d.classes.find((c) => c.name === b.class).line, kind = st.opt[i] && st.opt[i].kind; return st.d.gear.filter((g) => g.slot === slot && g.level <= b.level && (!g.lines.length || g.lines.includes(line) || g.lines.includes(b.class)) && (slot !== 'weapon' || !kind || g.kind === kind)); };
  const soon = () => { keep(); clearTimeout(st.wait); st.wait = setTimeout(run, 450); };
  async function run() {
    const turn = ++st.turn; st.busy = true; result(); let r = null, error = '';
    const send = st.two.map((b) => ({ ...b, spells: b.rotation === 'own' ? b.spells : [], rotation: b.rotation === 'own' ? '' : b.rotation }));
    try { r = await ask('run', { builds: send }); } catch (e) { error = e.message; }
    if (turn !== st.turn) return; st.busy = false; st.error = error; if (r) st.r = r; result();
  }

  // ---------------------------------------------------------------- the two sides
  function draw() {
    $('buildlab-body').innerHTML = `<p class="muted bl-lead">Escolha as peças de cada lado. O que você não escolher fica como o personagem comum do nível. Nada aqui muda o jogo.</p>
      <div class="bl-two"><section class="bl-side" id="bl-0" aria-label="Build A"></section><section class="bl-side" id="bl-1" aria-label="Build B"></section></div><div id="bl-result" aria-live="polite"></div><div id="bl-best"></div>`;
    side(0); side(1); result();
  }
  const opts = (rows, v) => rows.map(([k, t]) => `<option value="${esc(k)}"${String(k) === String(v) ? ' selected' : ''}>${esc(t)}</option>`).join('');
  const field = (label, inner) => `<label class="field"><span>${label}</span>${inner}</label>`;
  function side(i) {
    const el = $(`bl-${i}`), b = st.two[i], o = st.opt[i]; if (!el) return;
    const head = `<div class="bl-head"><h2>Build ${'AB'[i]}</h2><button type="button" class="btn-chip" data-do="copy">Copiar da ${'BA'[i]}</button><button type="button" class="btn-chip" data-do="clear">Limpar</button></div>
      <div class="bl-who">${field('Classe', `<select class="select" data-k="class">${opts(st.d.classes.map((c) => [c.name, c.name]), b.class)}</select>`)}${field('Nível', `<input class="input" type="number" min="8" max="2500" data-k="level" value="${esc(b.level)}">`)}</div>`;
    if (!o) { el.innerHTML = `${head}<p class="muted">Lendo o que esta classe pode usar.</p>`; wire(el, i); return; }
    const tree = o.trees.find((t) => t.key === b.tree), rot = b.rotation === 'own' ? b.spells : o.rotations[b.rotation] || [];
    const worn = Object.keys(b.gear).length, cards = Object.keys(b.cards).length;
    el.innerHTML = `${head}
      ${field('Árvore de passivas', `<select class="select" data-k="tree">${opts([['', 'A do meio da classe'], ...o.trees.map((t) => [t.key, `${t.name}, ${t.points} pontos`])], b.tree)}</select>`)}
      ${tree ? `<p class="muted bl-note">${Object.entries(tree.stats).filter(([k]) => STAT[k]).sort((x, y) => y[1] - x[1]).slice(0, 4).map(([k, v]) => `${STAT[k]} ${nf(v)}`).join(', ')}</p>` : ''}
      ${field('Magias', `<select class="select" data-k="rotation">${opts([...Object.keys(o.rotations).map((k) => [k, ROT[k] || k]), ['own', 'Escolher uma a uma']], b.rotation)}</select>`)}
      ${b.rotation === 'own' ? `<div class="bl-spells">${o.spells.map((s) => `<label><input type="checkbox" data-spell="${esc(s.name)}"${b.spells.includes(s.name) ? ' checked' : ''}${!b.spells.includes(s.name) && b.spells.length >= o.most.spells ? ' disabled' : ''}> ${esc(s.name)} <em>${EL[s.element] || ''}, ${nf(s.cd)} s${s.area ? ', área' : ''}</em></label>`).join('')}</div>` : `<p class="muted bl-note">${rot.map(esc).join(', ')}</p>`}
      <details${b.keystones.length ? ' open' : ''}><summary>Pedras-chave <em>${b.keystones.length} de ${o.most.keystones}</em></summary><div class="chip-row bl-chips">${o.keystones.map((k) => `<button type="button" class="btn-chip${b.keystones.includes(k.key) ? ' active' : ''}" aria-pressed="${b.keystones.includes(k.key)}" data-stone="${esc(k.key)}">${esc(k.name)}</button>`).join('')}</div></details>
      <details${cards ? ' open' : ''}><summary>Cartas <em>${cards} de ${o.most.cards}</em></summary>${o.cards.map((c) => field(esc(c.spells.join(', ')), `<select class="select" data-card="${esc(c.spell)}">${opts([['', 'Sem carta'], ...c.elements.map((e) => [e, `Vira ${EL[e] || e}`])], b.cards[c.spell] || '')}</select>`)).join('') || '<p class="muted">Esta classe não tem carta de elemento neste nível.</p>'}<p class="muted">${o.need} do mesmo elemento fecham o conjunto.</p></details>
      <details${b.jewels.length ? ' open' : ''}><summary>Joias da árvore <em>${b.jewels.length} de ${o.most.jewels}</em></summary><div class="bl-jewels">${Array.from({ length: o.most.jewels }, (_, n) => `<select class="select" data-jewel="${n}" aria-label="Joia ${n + 1}">${opts([['', 'Vazio'], ...o.jewels.map((j) => [j.key, `${j.name}: ${Object.entries(j.stats).map(([k, v]) => `${STAT[k] || k} +${v}`).join(', ')}`])], b.jewels[n] || '')}</select>`).join('')}</div></details>
      <details${worn ? ' open' : ''}><summary>Itens únicos <em>${worn} de ${st.d.slots.length}</em></summary>${st.d.slots.map((s) => { const l = fits(i, s); return l.length ? field(SLOT[s], `<select class="select" data-slot="${s}">${opts([['', 'O comum do nível'], ...l.slice().reverse().map((g) => [g.id, `${g.name}, nível ${g.level}`])], b.gear[s] || '')}</select>`) : ''; }).join('')}</details>`;
    wire(el, i);
  }
  function wire(el, i) {
    const b = st.two[i], all = (q, fn) => el.querySelectorAll(q).forEach(fn), again = (fn) => () => { fn(); side(i); soon(); };
    const other = async (q) => { st.two[i] = q; st.best = null; best(); keep(); side(i); try { await open(i); } catch (e) { B().toast(e.message, true); } await run(); };
    all('[data-k]', (s) => { s.onchange = () => {
      const k = s.dataset.k, v = k === 'level' ? Math.round(Number(s.value)) : s.value; if (k === 'level' && !(v >= 8 && v <= 2500)) { B().toast('O nível vai de 8 a 2500.', true); s.value = b.level; return; }
      if (k === 'class') { st.opt[i] = null; other(fresh(v, b.level)); } else if (k === 'level') other({ ...b, level: v });
      else again(() => { if (k === 'rotation' && v === 'own' && !b.spells.length) b.spells = (st.opt[i].rotations[b.rotation] || []).slice(); b[k] = v; })();
    }; });
    all('[data-spell]', (s) => { s.onchange = again(() => { const n = s.dataset.spell; b.spells = s.checked ? [...b.spells, n] : b.spells.filter((q) => q !== n); }); });
    all('[data-stone]', (s) => { s.onclick = again(() => { const n = s.dataset.stone; if (b.keystones.includes(n)) b.keystones = b.keystones.filter((q) => q !== n); else if (b.keystones.length < st.opt[i].most.keystones) b.keystones = [...b.keystones, n]; else B().toast('São no máximo três por vez.', true); }); });
    all('[data-card]', (s) => { s.onchange = again(() => { const n = s.dataset.card; if (!s.value) delete b.cards[n]; else if (b.cards[n] || Object.keys(b.cards).length < st.opt[i].most.cards) b.cards[n] = s.value; else B().toast('São no máximo cinco cartas ligadas.', true); }); });
    all('[data-jewel]', (s) => { s.onchange = again(() => { const l = b.jewels.slice(); l[s.dataset.jewel] = s.value; b.jewels = l.filter(Boolean); }); });
    all('[data-slot]', (s) => { s.onchange = again(() => { if (s.value) b.gear[s.dataset.slot] = Number(s.value); else delete b.gear[s.dataset.slot]; }); });
    all('[data-do]', (s) => { s.onclick = () => { if (s.dataset.do === 'copy') { st.opt[i] = st.opt[1 - i]; other(JSON.parse(JSON.stringify(st.two[1 - i]))); } else other(fresh(b.class, b.level)); }; });
  }

  // ---------------------------------------------------------------- the numbers
  const ROWS = [['one', 'Dano por segundo num alvo', nf, 1], ['five', 'Dano por segundo em cinco alvos', nf, 1], ['pool', 'Vida que segura a pancada', nf, 1], ['heal', 'Cura por segundo', nf, 1], ['taken', 'Dano que passa por segundo na caçada', nf, -1]];
  function result() {
    const el = $('bl-result'); if (!el) return;
    if (st.error) { el.innerHTML = `<div class="val-row error">${esc(st.error)}</div>`; return; }
    if (!st.r) { el.innerHTML = '<p class="muted">Fazendo as contas.</p>'; return; }
    const [a, b] = st.r.builds, v = [a, b].map((q) => 100 * (q.value - 1)), same = Math.abs(a.value - b.value) < 0.01;
    const who = a.class !== b.class || a.level !== b.level ? 'As duas builds não são da mesma classe e nível. Compare linha a linha.' : same ? 'As duas builds valem o mesmo.' : `A build ${a.value > b.value ? 'A' : 'B'} é ${diff(Math.min(a.value, b.value), Math.max(a.value, b.value)).slice(1)} melhor no conjunto.`;
    const tell = (q, n) => (Math.abs(v[n]) < 0.5 ? `${q.class} ${'AB'[n]}: igual ao personagem comum da classe.` : `${q.class} ${'AB'[n]}: ${diff(1, q.value)} contra o personagem comum da classe.`);
    const cell = (q, k, f) => `<td>${f(q[k])}</td>`, tone = (x, y, up) => { const p = x ? (y - x) / x : 0; return Math.abs(p) < 0.005 ? '' : (p > 0) === (up > 0) ? 'good' : 'bad'; };
    const left = [...new Set([...a.left, ...b.left])];
    el.innerHTML = `<div class="ec-say${st.busy ? ' busy' : ''}"><strong>${who}</strong><span class="muted">${tell(a, 0)} ${tell(b, 1)} O conjunto junta o dano com a metade do peso da vida, como nas regras do servidor.</span></div>
      <table class="hl-tab bl-tab"><thead><tr><th></th><th>Build A</th><th>Build B</th><th>B contra A</th></tr></thead><tbody>
      ${ROWS.map(([k, t, f, up]) => `<tr><th scope="row">${t}</th>${cell(a, k, f)}${cell(b, k, f)}<td class="${tone(a[k], b[k], up)}">${diff(a[k], b[k])}</td></tr>`).join('')}
      <tr><th scope="row">Vive sem cura na caçada do nível</th>${[a, b].map((q) => `<td>${q.known ? secs(Math.round(q.burst)) : 'sem medida'}</td>`).join('')}<td class="${tone(a.burst, b.burst, 1)}">${a.known && b.known ? diff(a.burst, b.burst) : ''}</td></tr>
      <tr><th scope="row">Mana dura</th>${[a, b].map((q) => `<td>${q.mana === null ? 'sem fim' : secs(q.mana)}</td>`).join('')}<td></td></tr></tbody></table>
      <div class="bl-bars">${[a, b].map((q, n) => bars(q, n)).join('')}</div>${bosses(a, b)}
      ${[a, b].some((q) => q.stones.some((s) => s.kind !== 'model' && s.kind !== 'measured')) ? '<div class="val-row warn">! Alguma pedra-chave escolhida só ajuda em grupo ou tem efeito suposto, então o número dela é menos certo.</div>' : ''}
      ${left.length ? `<div class="val-row warn">! Estes efeitos de item não entram na conta: ${esc(left.join(', '))}.</div>` : ''}
      <p class="muted bl-foot">São contas dos modelos do servidor, não medidas no jogo. O personagem comum já tem equipamento raro, grau de magia e passivas do nível. Um item único troca a peça comum, e o que ele tem a mais ou a menos é o que muda. As passivas próprias dos itens únicos ficam de fora.</p>`;
    el.querySelectorAll('[data-look]').forEach((t) => { t.onclick = () => { st.look = Number(t.dataset.look); result(); }; }); best();
  }
  function bars(q, n) {
    const rows = Object.entries(q.shares).sort((x, y) => y[1][st.look] - x[1][st.look]), most = Math.max(1, ...rows.map((r) => r[1][st.look]));
    return `<div><h3>Magias da build ${'AB'[n]}</h3><div class="chip-row">${['Um alvo', 'Cinco alvos'].map((t, i) => `<button type="button" class="btn-chip${st.look === i ? ' active' : ''}" aria-pressed="${st.look === i}" data-look="${i}">${t}</button>`).join('')}</div>${rows.map(([k, v]) => `<div class="bl-bar"><span>${esc(k)}</span><i style="width:${(v[st.look] / most * 100).toFixed(1)}%"></i><b>${nf(v[st.look])}%</b></div>`).join('')}<p class="muted">Fatia do dano das magias. ${q.gap > 2.05 ? `Fica até ${nf(q.gap)} s sem ter o que usar.` : 'Sempre há uma magia pronta.'}</p></div>`;
  }
  function bosses(a, b) {
    const top = Math.max(a.level, b.level), rows = st.d.bosses.filter((q) => q.level <= top * 1.15 && q.level >= top * 0.55), out = rows.length ? rows : st.d.bosses.slice(0, 6);
    const t = (q, r) => { const s = q.bosses[r.key], late = r.limit && (s === null || s === undefined || s > r.limit); return `<td class="${late ? 'bad' : ''}">${secs(s)}${late && s ? ', passa do tempo' : ''}</td>`; };
    return `<h3>Tempo em cada chefe perto do nível</h3>${out.length ? `<table class="hl-tab bl-tab"><thead><tr><th>Chefe</th><th>Nível</th><th>Pessoas</th><th>Build A</th><th>Build B</th><th>Limite</th></tr></thead><tbody>${out.map((r) => `<tr><th scope="row">${esc(r.name)}</th><td>${nf(r.level)}</td><td>${r.players}</td>${t(a, r)}${t(b, r)}<td>${r.limit ? secs(r.limit) : ''}</td></tr>`).join('')}</tbody></table><p class="muted">Quando o chefe é para várias pessoas, a conta supõe um grupo inteiro de personagens iguais.</p>` : '<p class="muted">Nenhum chefe com luta própria.</p>'}`;
  }

  // ---------------------------------------------------------------- the best of a class
  function best() {
    const el = $('bl-best'); if (!el) return; const r = st.best, o = r && st.opt[r.side];
    const name = (list, k) => (list.find((q) => q.key === k) || { name: k }).name;
    el.innerHTML = `<h3>Melhores combinações</h3><p class="muted">Testa toda árvore pronta, com toda rotação e uma pedra-chave.</p><div class="chip-row">${[0, 1].map((i) => `<button type="button" class="btn btn-secondary btn-sm" data-best="${i}">Procurar para ${esc(st.two[i].class)}, nível ${st.two[i].level}</button>`).join('')}</div>
      ${r && r.wait ? '<p class="muted">Procurando.</p>' : r && o ? `<table class="hl-tab bl-tab"><thead><tr><th>Árvore</th><th>Magias</th><th>Pedra-chave</th><th>Um alvo</th><th>Cinco alvos</th><th>Contra a comum</th><th></th></tr></thead><tbody>${r.rows.map((q, n) => `<tr><th scope="row">${esc(name(o.trees, q.tree))}</th><td>${ROT[q.rotation] || esc(q.rotation)}</td><td>${q.keystone ? esc(name(o.keystones, q.keystone)) : 'nenhuma'}</td><td>${nf(q.one)}</td><td>${nf(q.five)}</td><td>${diff(1, q.value)}</td><td><button type="button" class="btn-chip" data-use="${n}">Usar na ${'AB'[r.side]}</button></td></tr>`).join('')}</tbody></table><p class="muted">${nf(r.tried)} combinações. A pior ficou em ${diff(1, r.last)}.</p>` : ''}`;
    el.querySelectorAll('[data-best]').forEach((t) => { t.onclick = async () => { const i = Number(t.dataset.best), q = st.two[i]; st.best = { side: i, wait: true }; best(); try { const got = await ask('best', { class: q.class, level: q.level }); st.best = st.two[i].class === q.class && st.two[i].level === q.level ? { ...got, side: i } : null; } catch (e) { st.best = null; B().toast(e.message, true); } best(); }; });
    el.querySelectorAll('[data-use]').forEach((t) => { t.onclick = () => { const q = r.rows[t.dataset.use], b = st.two[r.side]; Object.assign(b, { tree: q.tree, rotation: q.rotation, keystones: q.keystone ? [q.keystone] : [] }); side(r.side); soon(); $('buildlab-body').scrollIntoView({ block: 'start' }); }; });
  }
  window.ForgeBuildLab = { activate };
})();
