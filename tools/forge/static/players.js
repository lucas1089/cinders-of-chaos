/* Cinders Forge: what the players did (O1149). The owner pastes the line of the admin app (chaos-ctl.sh forge-data); the lists name the hunts
   nobody visits, the bosses nobody beats and the spells nobody casts, and the deaths and hunting time land on the open map. */
(() => {
  'use strict';
  const B = () => window.ForgeBridge, $ = (id) => document.getElementById(id), esc = (s) => B().esc(String(s === undefined || s === null ? '' : s)), nf = (n) => n.toLocaleString('pt-BR');
  const st = { d: null, open: new Set(['places', 'hunts']), all: new Set(), paste: false, heat: '', from: '', top: {} }, SHOW = 25;
  const FLAG = { empty: 'Vazia', deadly: 'Mortal', wait: 'Cedo para dizer', wall: 'Ninguém vence', alone: 'Ninguém vence', soft: 'Fácil', absent: 'Não apareceu', unused: 'Sem uso' }, TELL = ['empty', 'deadly', 'wall', 'alone', 'soft', 'unused'];
  const HEAT = { deaths: ['Mortes', '232,84,70', 3], hours: ['Tempo caçando', '86,156,232', 4] };
  const guard = async (fn) => { try { await fn(); } catch (e) { B().toast(e.message, true); } };
  const send = async (path, body) => { const { ok, data } = await B().api(path, { method: 'POST', body, allowError: true }); if (!ok) throw new Error(data.error || 'Não deu certo.'); return data; };

  async function activate() { if (!st.d) take((await B().api('/api/players')).data); else draw(); }
  function take(d) {
    st.d = d; st.top = {}; if (d.at) for (const k in HEAT) st.top[k] = Math.max(1, ...d.squares.map((s) => s[HEAT[k][2]])); if (!d.at) st.heat = '';
    draw(); if (window.ForgeEd && window.ForgeEd.map) window.ForgeEd.redraw();
  }

  const SECS = [
    ['places', 'Onde mais morrem', 'Os quadrados do mapa com mais mortes, fora de fendas e masmorras.', ['Lugar', 'Mortes', 'Horas caçando ali', ''], (r) => [`${esc(r.near || 'Longe de caçadas')}<span class="muted mono">${r.x}, ${r.y}, ${r.z}</span>`, bar(r.deaths, st.d.places[0].deaths), nf(r.hours), `<button type="button" class="btn-chip" data-at="${r.x},${r.y},${r.z}">Ver no mapa</button>`]],
    ['hunts', 'Caçadas', 'Quanto cada caçada foi usada.', ['Caçada', 'Horas', 'Monstros por hora', 'Mortes por hora', ''], (r) => [`${esc(r.name)}<span class="muted">${r.level ? `Nível ${r.level[0]} a ${r.level[1]}. ` : ''}${esc(r.note)}</span>`, bar(r.hours, Math.max(...st.d.hunts.map((h) => h.hours))), nf(r.kills), nf(r.rate), `${flag(r)}${r.at ? ` <button type="button" class="btn-chip" data-at="${r.at.join(',')}">Ver no mapa</button>` : ''}`]],
    ['bosses', 'Chefes', 'Quantas vezes apareceram, caíram e mataram.', ['Chefe', 'Apareceu', 'Caiu', 'Matou', ''], (r) => [`${esc(r.pt || r.name)}<span class="muted">${r.level ? `Nível ${r.level}. ` : ''}${esc(r.note)}</span>`, nf(r.seen), nf(r.kills), nf(r.fallen), `${flag(r)}${r.id ? ` <button type="button" class="btn-chip" data-mon="${esc(r.id)}">Abrir</button>` : ''}`]],
    ['spells', 'Magias', 'Usos por hora jogada pelas classes que podem usar.', ['Magia', 'Usos por hora', 'Usos', ''], (r) => [`${esc(r.name)}<span class="muted">Nível ${r.level}, ${esc(r.who.join(', ')) || 'todas as classes'}. ${esc(r.note)}</span>`, nf(r.rate), nf(r.casts), `${flag(r)} <button type="button" class="btn-chip" data-spell="${r.id}">Abrir</button>`]],
    ['killers', 'Quem mais mata', 'Os monstros que mais matam jogadores.', ['Quem', 'Mortes', ''], (r) => [`${esc(r.name)}${r.level ? `<span class="muted">Nível ${r.level}</span>` : ''}`, bar(r.deaths, st.d.killers[0].deaths), r.id ? `<button type="button" class="btn-chip" data-mon="${esc(r.id)}">Abrir</button>` : '']],
  ];
  const bar = (n, top) => `<span class="pl-bar" title="${nf(n)}"><i style="width:${top ? Math.max(n ? 2 : 0, Math.round(100 * n / top)) : 0}%"></i></span>${nf(n)}`;
  const flag = (r) => (r.flag ? `<span class="pl-flag ${TELL.includes(r.flag) ? 'tell' : ''}">${FLAG[r.flag]}</span>` : '');
  const hit = (r) => { const q = $('players-search').value.trim().toLowerCase(); return !q || Object.values(r).join(' ').toLowerCase().includes(q); };

  function draw() {
    const d = st.d, el = $('players-body'); if (!d) return;
    const tiles = d.at ? [['hunts', d.hunts.filter((r) => r.flag === 'empty').length, 'caçadas vazias'], ['hunts', d.hunts.filter((r) => r.flag === 'deadly').length, 'caçadas mortais'], ['bosses', d.bosses.filter((r) => r.flag === 'wall' || r.flag === 'alone').length, 'chefes que ninguém vence'], ['spells', d.spells.filter((r) => r.flag === 'unused').length, 'magias sem uso']] : [];
    el.innerHTML = `${!d.at || st.paste ? `<div class="pl-paste"><p>No app admin, abra Painel, depois Saúde do jogo, e toque em Copiar para o Forge. No app do computador, abra Jogadores, depois Saúde do jogo, e use Dados para o Forge. Cole o texto aqui.</p><textarea id="pl-text" class="input mono" rows="4" spellcheck="false" aria-label="Texto copiado do app admin"></textarea><div class="play-row"><button type="button" class="btn btn-primary" id="pl-go">Ler os dados</button>${d.at ? '<button type="button" class="btn btn-ghost" id="pl-no">Cancelar</button>' : ''}</div><p class="muted">São só somas: nenhum nome, conta ou número de pessoas vem junto. O texto fica neste computador.</p></div>` : ''}
      ${!d.at ? '' : `<div class="play-row"><label class="field"><span>Leitura</span><select id="pl-which" class="select">${d.have.map((h) => `<option value="${esc(h.id)}"${h.id === d.at ? ' selected' : ''}>${esc(h.when)}, ${h.days} ${h.days === 1 ? 'dia' : 'dias'}</option>`).join('')}</select></label><button type="button" class="btn btn-ghost" id="pl-forget">Apagar esta leitura</button></div>
      <p class="muted">${nf(d.played)} horas jogadas em ${d.days} ${d.days === 1 ? 'dia' : 'dias'}${d.world.name || d.world.map ? `, no mapa ${esc(d.world.name || d.world.map)}` : ''}.</p>
      <div class="hl-tiles">${tiles.map(([k, n, t]) => `<button type="button" class="hl-tile${n ? '' : ' ok'}" data-go="${k}"><b>${nf(n)}</b><span>${t}</span></button>`).join('')}</div>
      <div class="pl-heat"><h2>No mapa</h2><p class="muted">Abra no Editor o mapa que está no servidor, ou um mapa que você enviou, e escolha o que pintar. Cada quadrado tem ${d.cell} por ${d.cell} passos.</p>
        <div class="chip-row">${[['', 'Nada'], ...Object.entries(HEAT).map(([k, v]) => [k, v[0]])].map(([k, t]) => `<button type="button" class="btn-chip${st.heat === k ? ' active' : ''}" data-heat="${k}" aria-pressed="${st.heat === k}">${t}</button>`).join('')}</div>
        <label class="field"><span>O mapa aberto é</span><select id="pl-from" class="select"><option value="">O mapa do servidor</option>${d.sent.map((s, i) => `<option value="${i}"${String(i) === st.from ? ' selected' : ''}>O mapa enviado ${esc(s.name)}</option>`).join('')}</select></label>
        ${st.heat ? `<p class="pl-key"><span>1</span><i style="background:linear-gradient(90deg,rgba(${HEAT[st.heat][1]},.18),rgba(${HEAT[st.heat][1]},.8))"></i><span>${st.heat === 'hours' ? `${nf(Math.round(st.top.hours / 360) / 10)} horas` : `${nf(st.top.deaths)} mortes`}</span></p>` : ''}
        ${d.left ? `<p class="muted">Ficaram de fora ${nf(d.left)} quadrados com pouco movimento.</p>` : ''}</div>
      ${SECS.map(([k, t, what, head, cells]) => { const rows = d[k].filter(hit), open = st.open.has(k); return `<section class="hl-sec" id="pl-${k}"><button type="button" class="hl-head" data-sec="${k}" aria-expanded="${open}"><h2>${t}</h2><span class="muted">${what}</span><b>${nf(rows.length)}</b></button>${open ? `<div>${rows.length ? `<table class="robots-tab pl-tab"><thead><tr>${head.map((h) => `<th>${h}</th>`).join('')}</tr></thead><tbody>${(st.all.has(k) ? rows : rows.slice(0, SHOW)).map((r) => `<tr>${cells(r).map((c) => `<td>${c}</td>`).join('')}</tr>`).join('')}</tbody></table>${rows.length > SHOW && !st.all.has(k) ? `<button type="button" class="btn btn-ghost" data-all="${k}">Mostrar os ${nf(rows.length)}</button>` : ''}` : '<p class="muted">Nada para mostrar.</p>'}</div>` : ''}</section>`; }).join('')}`}`;
    bind(el);
  }
  function bind(el) {
    const on = (id, fn, ev) => { const q = $(id); if (q) q[ev || 'onclick'] = () => guard(() => fn(q)); }, each = (q, fn) => el.querySelectorAll(q).forEach((b) => { b.onclick = () => guard(() => fn(b)); });
    on('pl-go', async () => { const d = await send('/api/players/paste', { text: $('pl-text').value }); st.paste = false; take(d); }); on('pl-no', () => { st.paste = false; draw(); });
    on('btn-players', () => { st.paste = true; draw(); $('pl-text').focus(); }); on('pl-forget', async () => take(await send('/api/players/forget', { id: st.d.at })));
    on('pl-which', async (q) => take((await B().api(`/api/players?id=${encodeURIComponent(q.value)}`)).data), 'onchange'); on('pl-from', (q) => { st.from = q.value; draw(); if (window.ForgeEd.map) window.ForgeEd.redraw(); }, 'onchange');
    on('players-search', draw, 'oninput');
    each('[data-go]', (b) => { st.open.add(b.dataset.go); draw(); $(`pl-${b.dataset.go}`).scrollIntoView({ block: 'start' }); }); each('[data-sec]', (b) => { const k = b.dataset.sec; if (!st.open.delete(k)) st.open.add(k); draw(); }); each('[data-all]', (b) => { st.all.add(b.dataset.all); draw(); });
    each('[data-heat]', (b) => { st.heat = b.dataset.heat; draw(); if (window.ForgeEd.map) window.ForgeEd.redraw(); });
    each('[data-at]', (b) => { if (!st.heat) st.heat = 'deaths'; look(b.dataset.at.split(',').map(Number)); }); each('[data-mon]', (b) => B().jumpTo('monsters', b.dataset.mon)); each('[data-spell]', (b) => { B().switchTab('spells'); return window.ForgeSpells.openId(Number(b.dataset.spell)); });
  }
  function look([x, y, z]) { // a place of the world on the open map; inside a sent map's square that map is meant
    const E = window.ForgeEd, i = st.d.sent.findIndex((s) => x >= s.box[0] && x <= s.box[2] && y >= s.box[1] && y <= s.box[3]);
    if (!E || !E.map) throw new Error(i >= 0 ? `Abra no Editor o mapa enviado ${st.d.sent[i].name} primeiro.` : 'Abra no Editor o mapa que está no servidor primeiro.');
    st.from = i >= 0 ? String(i) : ''; const [ox, oy] = shift(); B().switchTab('editor'); E.go(x - ox, y - oy, z); E.redraw();
  }
  const shift = () => (st.from !== '' && st.d.sent[Number(st.from)] ? st.d.sent[Number(st.from)].offset : [0, 0]);

  // the squares on the open map, one colour, stronger where it is more
  const layer = (g, x0, y0, x1, y1, s, z) => {
    const d = st.d, E = window.ForgeEd; if (!st.heat || !d || !d.at || E.view.players === false) return;
    const [, rgb, at] = HEAT[st.heat], [ox, oy] = shift(), c = d.cell, top = st.top[st.heat];
    for (const q of d.squares) {
      const x = q[0] * c - ox, y = q[1] * c - oy; if (q[2] !== z || !q[at] || x > x1 || y > y1 || x + c <= x0 || y + c <= y0) continue;
      const [X, Y] = E.screen(x, y); g.fillStyle = `rgba(${rgb},${(0.18 + 0.62 * Math.sqrt(q[at] / top)).toFixed(2)})`; g.fillRect(X, Y, s * c, s * c);
      if (s * c >= 56) { const t = at === 3 ? nf(q[3]) : `${nf(Math.round(q[4] / 360) / 10)} h`; g.font = '600 13px sans-serif'; g.lineWidth = 3; g.strokeStyle = 'rgba(0,0,0,.75)'; g.fillStyle = '#fff'; g.textAlign = 'left'; g.textBaseline = 'top'; g.strokeText(t, X + 5, Y + 5); g.fillText(t, X + 5, Y + 5); g.lineWidth = 1; }
    }
  };
  if (window.ForgeEd && window.ForgeEd.marks) window.ForgeEd.marks.push(layer);
  window.ForgePlayers = { activate };
})();
