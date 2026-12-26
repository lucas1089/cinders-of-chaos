/* Cinders Forge map editor, the panel "Mecanismos" (O1147): levers and the walls they open, chests, locked doors, hidden passages, traps and ambushes. They
   live beside the map (core/mechs.py, mechs.json) and go to the server with "Enviar mapa ao jogo". The rules are server/tools/map_mechs.py. */
(() => {
  'use strict';
  const KINDS = {
    lever: ['Alavanca', '#e0b04a', 'Abre uma ou mais paredes.'], wall: ['Parede que abre', '#b9a58c', 'Some por um tempo quando as alavancas dela são puxadas.'], chest: ['Baú', '#ffd27a', 'Dá um prêmio, uma vez por personagem.'],
    door: ['Porta trancada', '#d98b4a', 'Só passa quem tem o item, abriu o baú ou chegou ao nível.'], passage: ['Passagem secreta', '#9ad7ff', 'Usar o objeto leva a outro lugar.'],
    trap: ['Armadilha', '#ff7a6e', 'Tira parte da vida de quem pisa. Nunca mata.'], ambush: ['Emboscada', '#d487e8', 'Chama monstros quando alguém pisa.'],
  };
  const ELEMENTS = [['physical', 'físico'], ['fire', 'fogo'], ['ice', 'gelo'], ['energy', 'energia'], ['earth', 'terra'], ['holy', 'sagrado'], ['death', 'morte']];
  const say = (t) => { throw new Error(t); };
  /** "2400, 7618 x5" -> [[2400, 1], [7618, 5]] */
  const parseItems = (t) => String(t).split(/[,;\n]+/).map((s) => s.trim()).filter(Boolean).map((s) => { const m = /^(\d{3,5})(?:\s*[x:*]\s*(\d{1,3}))?$/i.exec(s); return m ? [Number(m[1]), Number(m[2] || 1)] : say(`Não entendi "${s}". Escreva o id e a quantidade, como 7618 x5.`); });
  /** "Rat x2, Cave Rat" -> [['Rat', 2], ['Cave Rat', 1]] */
  const parseWho = (t) => String(t).split(/[,;\n]+/).map((s) => s.trim()).filter(Boolean).map((s) => { const m = /^(.+?)(?:\s+x\s*(\d{1,2}))?$/i.exec(s); return [m[1].trim(), Number(m[2] || 1)]; });
  const parseNums = (t) => [...new Set((String(t).match(/\d+/g) || []).map(Number))];
  const nextN = (list) => list.reduce((a, m) => Math.max(a, m.n), 0) + 1;
  const freePlace = (list, most) => { const had = new Set(list.filter((m) => m.k === 'chest').map((m) => m.i)); for (let i = 0; i < most; i++) if (!had.has(i)) return i; return say(`Um mapa tem no máximo ${most} baús.`); };
  /** the gold of an hour of hunting at a level, on the lines between the points of the server's curve */
  const hourGold = (points, level) => { if (level <= points[0][0]) return points[0][1]; for (let i = 1; i < points.length; i++) { const [a, x] = points[i - 1], [b, y] = points[i]; if (level <= b) return x + ((y - x) * (level - a)) / (b - a); } return points[points.length - 1][1]; };
  const worth = (rules, m) => m.gold + m.items.reduce((a, [i, n]) => a + (rules.prices[i] || 0) * n, 0);
  if (typeof module !== 'undefined' && module.exports) { module.exports = { KINDS, parseItems, parseWho, parseNums, nextN, freePlace, hourGold, worth }; return; }

  const E = window.ForgeEd, U = E.ui, C = E.C, { $ } = E, { esc, H, on, opts, field, panels } = U, nf = (n) => Math.round(n).toLocaleString('pt-BR');
  let rules = null;
  const at = (m) => m.at || m.tiles[0], label = (m) => `${KINDS[m.k][0]} ${m.n}`, byN = (n) => E.mechs.find((m) => m.n === n);
  const itemName = (id) => E.cat.fact(id).n || `item ${id}`;
  async function keep(list) { const had = E.mechs; E.mechs = list; try { await E.api('mechs', { mechs: list }); } catch (e) { E.mechs = had; throw e; } E.redraw(); if (E.T.panel === 'mechs') await panels.mechs(); }
  const chosen = (most, what) => { const l = U.floorSel().map((k) => C.unkey(k)); if (!l.length || l.length > most) say(most === 1 ? `Selecione um só tile, ${what}.` : `Selecione de 1 a ${most} tiles, ${what}.`); return l; };

  function about(m) {
    if (m.k === 'lever') { const w = E.mechs.filter((q) => q.k === 'wall' && q.levers.includes(m.n)); return w.length ? `abre ${w.map(label).join(', ').toLowerCase()}` : 'não abre nada ainda'; }
    if (m.k === 'wall') return `${m.tiles.length} tiles, alavancas ${m.levers.join(', ') || 'nenhuma'}${m.ordered ? ' nesta ordem' : ''}, aberta por ${m.secs} s`;
    if (m.k === 'chest') return `${[m.gold ? `${nf(m.gold)} de ouro` : '', ...m.items.map(([i, n]) => `${n}x ${itemName(i)}`)].filter(Boolean).join(', ') || 'vazio'}, nível ${m.level}`;
    if (m.k === 'door') return m.need.item ? `pede ${m.need.item[1]}x ${itemName(m.need.item[0])}${m.need.take ? ', que é gasto' : ''}` : m.need.chest ? `pede o baú ${m.need.chest}` : `pede nível ${m.need.level}`;
    if (m.k === 'passage') return m.to ? `sai em ${m.to.join(', ')}` : 'falta marcar a saída';
    if (m.k === 'trap') return `${m.tiles.length} tiles, ${m.pct}% da vida, ${ELEMENTS.find(([k]) => k === m.element)[1]}`;
    return `${m.tiles.length} tiles, ${m.m.map(([n, c]) => `${c}x ${n}`).join(', ')}, a cada ${Math.round(m.secs / 60)} min`;
  }

  // ---------------------------------------------------------------- the questions of each kind: asked again with what was typed when something is wrong
  const YES = [['nao', 'não'], ['sim', 'sim']];
  const FORMS = {
    wall: { ask: (m) => [['levers', 'Números das alavancas', m.levers.join(', ')], ['ordered', 'A ordem das alavancas vale', m.ordered ? 'sim' : 'nao', YES], ['secs', 'Segundos aberta (10 a 3600)', m.secs, 'number']],
      take: (m, v) => { const levers = parseNums(v.levers); levers.forEach((n) => { if ((byN(n) || {}).k !== 'lever') say(`Não há alavanca ${n}.`); }); if (!levers.length) say('Escreva o número de pelo menos uma alavanca.'); return { levers, ordered: v.ordered === 'sim', secs: U.num(v.secs, 60) }; } },
    chest: { ask: (m) => [['gold', 'Ouro, que vai para o banco', m.gold, 'number'], ['items', 'Itens, com a quantidade depois de x (7618 x5, 2400)', m.items.map(([i, n]) => (n > 1 ? `${i} x${n}` : i)).join(', ')], ['level', 'Nível mínimo', m.level, 'number']],
      take: (m, v) => {
        const got = { gold: Math.max(0, U.num(v.gold, 0)), items: parseItems(v.items), level: U.num(v.level, 1) }, most = (hourGold(rules.gold, got.level) * rules.minutes) / 60, odd = got.items.find(([i]) => !rules.prices[i]); if (odd) say(`${itemName(odd[0])} não pode ir em um baú. Moedas, chaves, orbes, itens de missão, da loja e únicos ficam de fora.`);
        if (!got.gold && !got.items.length) say('Ponha ouro ou pelo menos um item.'); if (worth(rules, got) > most) say(`O prêmio vale ${nf(worth(rules, got))} de ouro. O limite no nível ${got.level} é ${nf(most)}, ${rules.minutes} minutos de caçada.`); return got;
      } },
    door: { ask: (m) => [['by', 'Quem passa', m.need.item ? 'item' : m.need.chest ? 'chest' : 'level', [['item', 'quem tem um item'], ['chest', 'quem abriu um baú deste mapa'], ['level', 'quem chegou a um nível']]], ['what', 'Id do item, número do baú ou nível', m.need.item ? m.need.item[0] : m.need.chest || m.need.level || '', 'number'], ['count', 'Quantos do item', m.need.item ? m.need.item[1] : 1, 'number'], ['take', 'O item é gasto', m.need.take ? 'sim' : 'nao', YES]],
      take: (m, v) => { const n = U.num(v.what, 0); if (n < 1) say('Escreva o id, o número do baú ou o nível.'); if (v.by === 'chest' && (byN(n) || {}).k !== 'chest') say(`Não há baú ${n}.`); return { need: v.by === 'item' ? { item: [n, U.num(v.count, 1)], take: v.take === 'sim' } : { [v.by]: n } }; } },
    trap: { ask: (m) => [['pct', 'Quanto da vida, em % (1 a 30)', m.pct, 'number'], ['element', 'Elemento', m.element, ELEMENTS], ['secs', 'Segundos até valer de novo para a mesma pessoa', m.secs, 'number']], take: (m, v) => ({ pct: U.num(v.pct, 10), element: v.element, secs: U.num(v.secs, 3) }) },
    ambush: { ask: (m) => [['who', 'Monstros, até 8 (Rat x2, Cave Rat)', m.m.map(([n, c]) => (c > 1 ? `${n} x${c}` : n)).join(', ')], ['r', 'A que distância surgem (1 a 5)', m.r, 'number'], ['min', 'Minutos até poder repetir (no mínimo 5)', Math.round(m.secs / 60), 'number']],
      take: (m, v) => { const who = parseWho(v.who), all = who.reduce((a, q) => a + q[1], 0); if (!who.length || all > 8) say('Escolha de 1 a 8 monstros.'); const know = new Map(E.cat.raw.creatures.map((c) => [c.name.toLowerCase(), c])); return { m: who.map(([n, c]) => { const k = know.get(n.toLowerCase()); if (k && k.boss) say(`${k.name} é um chefe e não entra em emboscada.`); return [k ? k.name : n, c]; }), r: U.num(v.r, 2), secs: Math.max(300, U.num(v.min, 5) * 60) }; } },
  };
  async function form(m) {
    const f = FORMS[m.k]; if (!f) return m;
    for (let now = f.ask(m); ;) {
      const v = await U.ask(label(m), now, 'Guardar'); if (!v) return null;
      try { return Object.assign({}, m, f.take(m, v)); } catch (e) { E.fail(e); now = now.map((q) => [q[0], q[1], v[q[0]], q[3]]); }
    }
  }

  // ---------------------------------------------------------------- a new one on the selected tiles
  const START = {
    lever: () => ({}), wall: () => ({ levers: E.mechs.filter((m) => m.k === 'lever' && !E.mechs.some((w) => w.k === 'wall' && w.levers.includes(m.n))).map((m) => m.n), ordered: false, secs: 60 }),
    chest: () => ({ i: freePlace(E.mechs, rules.chests), u: 1 + Math.floor(Math.random() * 2147483646), level: 50, gold: 1000, items: [] }), door: () => ({ need: { level: 50 } }), passage: () => ({ to: null }),
    trap: () => ({ pct: 10, element: 'fire', secs: 3 }), ambush: () => ({ m: [], r: 2, secs: 300 }),
  };
  const PUT = { lever: 1945, chest: 8587, passage: 8587 };
  const WHERE = { lever: 'onde fica a alavanca', chest: 'onde fica o baú', door: 'onde fica a porta', passage: 'onde fica o objeto que se usa', wall: 'os que somem', trap: 'onde se pisa', ambush: 'onde se pisa' };
  async function add(k) {
    const one = ['lever', 'chest', 'door', 'passage'].includes(k), tiles = chosen(one ? 1 : 60, WHERE[k]), keys = tiles.map((t) => C.key(...t)); await U.ready(keys, 3);
    const things = tiles.map((t) => (E.world.get(...t) || [0, 0, []])[2]); if (things.some((l) => !l.length)) say('Há tile sem chão na seleção.');
    const taken = E.mechs.find((m) => (m.at ? [m.at] : m.tiles).some((t) => t[2] === tiles[0][2] && tiles.some((q) => q[0] === t[0] && q[1] === t[1])) && (one ? m.at : m.tiles)); if (taken && (one || taken.k === k)) say(`Já existe ${label(taken).toLowerCase()} aí.`);
    if (k === 'wall' && things.some((l) => !l.some((i) => E.cat.fact(C.idOf(i)).b))) say('Selecione só tiles com algo que feche a passagem, como uma parede ou uma pedra.');
    const m = await form(Object.assign({ k, n: nextN(E.mechs) }, one ? { at: tiles[0] } : { tiles }, START[k]())); if (!m) return;
    if (one) {
      const tx = E.tx(KINDS[k][0]), t = tx.get(...tiles[0]), top = t[2].some((i) => E.cat.fact(C.idOf(i)).o > 1);
      if (k === 'door') { if (!t[2].some((i) => /door/i.test(E.cat.fact(C.idOf(i)).n || ''))) { C.placeDoor(tx, keys[0], C.rng(1)); if (!tx.changes.size) say('Selecione uma porta, ou um trecho reto de parede para virar porta.'); } } else if (!top) { await E.facts([PUT[k]]); tx.set(...tiles[0], [t[0], t[1], [...t[2], PUT[k]]]); }
      if (tx.changes.size) E.commit(tx);
    }
    await keep([...E.mechs, m]);
  }

  panels.mechs = async () => {
    if (!rules) { H('ed-panel', '<p class="muted">Lendo...</p>'); rules = await E.api('mech-rules'); if (E.T.panel !== 'mechs') return; }
    const l = E.mechs;
    await E.facts([...new Set(l.flatMap((m) => [...(m.items || []).map(([i]) => i), ...(m.need && m.need.item ? [m.need.item[0]] : [])]))]);
    H('ed-panel', `<p class="muted">Selecione os tiles no mapa e escolha o que eles fazem. Tudo funciona no jogo depois de Enviar mapa ao jogo.</p>
      <div class="ed-list">${Object.entries(KINDS).map(([k, [n, c, t]]) => `<button type="button" class="ed-item" data-add="${k}"><i class="ed-mech" style="background:${c}"></i><span><b>${esc(n)}</b><br><small class="muted">${esc(t)}</small></span></button>`).join('')}</div>
      <h3>Neste mapa</h3>${l.length ? `<div class="ed-list">${l.map((m) => `<div class="ed-item"><i class="ed-mech" style="background:${KINDS[m.k][1]}">${m.n}</i><button type="button" class="ed-mech-go" data-go="${m.n}" title="Ver no mapa"><b>${esc(KINDS[m.k][0])}</b><small class="muted">${esc(about(m))}</small></button>${m.k === 'passage' ? `<button type="button" class="btn-chip" data-to="${m.n}" title="Selecione o tile da saída antes">Sai aqui</button>` : m.k === 'lever' ? '' : `<button type="button" class="btn-chip" data-ed="${m.n}">Mudar</button>`}<button type="button" class="btn-chip" data-rm="${m.n}">Tirar</button></div>`).join('')}</div>` : '<p class="muted">Nenhum ainda.</p>'}`);
    const root = $('ed-panel'), each = (what, fn) => root.querySelectorAll(`[data-${what}]`).forEach((b) => { b.onclick = U.run(() => fn(b.dataset[what], b)); });
    each('add', add);
    each('go', (n) => E.go(...at(byN(Number(n))).slice(0, 3)));
    each('ed', async (n) => { const m = await form(byN(Number(n))); if (m) await keep(E.mechs.map((q) => (q.n === m.n ? m : q))); });
    each('to', async (n) => { const [t] = chosen(1, 'onde a passagem sai'); await keep(E.mechs.map((q) => (q.n === Number(n) ? Object.assign({}, q, { to: t }) : q))); });
    each('rm', async (n) => {
      const m = byN(Number(n)), used = E.mechs.filter((q) => (q.k === 'wall' && q.levers.includes(m.n)) || (q.k === 'door' && q.need.chest === m.n)); if (used.length) say(`${used.map(label).join(', ')} ${used.length > 1 ? 'dependem' : 'depende'} disto. Mude antes.`);
      if (await U.ask(`Tirar ${label(m).toLowerCase()}? O objeto fica no mapa.`, [], 'Tirar')) await keep(E.mechs.filter((q) => q.n !== m.n));
    });
  };

  // ---------------------------------------------------------------- the marks on the map
  E.marks.push((g, x0, y0, x1, y1, s, z, box) => {
    if (E.view.mechs === false) return;
    const mid = (t) => { const [X, Y] = E.screen(t[0], t[1]); return [X + s / 2, Y + s / 2]; };
    for (const m of E.mechs) {
      const c = KINDS[m.k][1], list = m.at ? [m.at] : m.tiles;
      if (m.k === 'wall') for (const n of m.levers) { const q = byN(n); if (q && q.at[2] === z && list[0][2] === z) { g.strokeStyle = c; g.setLineDash([3, 5]); g.beginPath(); g.moveTo(...mid(q.at)); g.lineTo(...mid(list[0])); g.stroke(); g.setLineDash([]); } }
      if (m.to) { if (m.to[2] === z) box(g, m.to[0], m.to[1], s, null, c); if (m.to[2] === z && m.at[2] === z) { g.strokeStyle = c; g.setLineDash([3, 5]); g.beginPath(); g.moveTo(...mid(m.at)); g.lineTo(...mid(m.to)); g.stroke(); g.setLineDash([]); } }
      list.forEach((t, i) => {
        if (t[2] !== z || t[0] < x0 || t[0] > x1 || t[1] < y0 || t[1] > y1) return;
        box(g, t[0], t[1], s, c + '33', c); if (i || s < 14) return;
        const [X, Y] = E.screen(t[0], t[1]), txt = String(m.n); g.fillStyle = 'rgba(14,12,10,.85)'; g.fillRect(X, Y, g.measureText(txt).width + 6, 14); g.fillStyle = c; g.fillText(txt, X + 3, Y + 1);
      });
    }
  });
})();
