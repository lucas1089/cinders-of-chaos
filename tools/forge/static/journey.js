/* Cinders Forge: the player's journey (O1158). Every level where something opens, on a line of levels or of hours, and the long stretches with
   nothing new. Reads only; the hours are the server's own levelling model. */
(() => {
  'use strict';
  const B = () => window.ForgeBridge, $ = (id) => document.getElementById(id), esc = (s) => B().esc(String(s === undefined || s === null ? '' : s)), nf = (n) => Number(n).toLocaleString('pt-BR');
  const st = { d: null, world: 'campaign', voc: '', axis: 'hours', least: 20, use: null, band: 0 };
  const BANDS = [1, 20, 50, 100, 200, 300, 500, 800, 1000, 1250, 1500, 1750, 2000, 2250], name = (e) => (document.documentElement.lang === 'en' ? e.en : e.pt);
  const time = (h) => (h < 1 ? `${Math.round(h * 60)} min` : `${nf(+h.toFixed(h < 10 ? 1 : 0))} h`);

  async function activate() {
    if (!st.d) $('journey-body').innerHTML = '<p class="muted">Lendo os níveis do servidor.</p>';
    st.d = (await B().api('/api/journey')).data; if (!st.use) st.use = new Set(st.d.count); draw();
  }
  const mine = () => st.d.events.filter((e) => (e.world || st.world) === st.world && (e.kind !== 'spell' || e.voc === st.voc));
  /** the stretches between one new thing and the next */
  function gaps(list) {
    const h = st.d.hours, top = h.length - 1, at = [...new Set([1, top, ...list.filter((e) => st.use.has(e.kind) && !e.off).map((e) => Math.min(e.level, top))])].sort((a, b) => a - b);
    return at.slice(1).map((b, i) => ({ from: at[i], to: b, hours: h[b] - h[at[i]] })).filter((g) => g.hours >= st.least).sort((a, b) => b.hours - a.hours);
  }
  function draw() {
    const d = st.d, list = mine(), dry = gaps(list), kinds = Object.entries(d.kinds).filter(([k]) => k !== 'spell' || st.voc);
    $('journey-body').innerHTML = `<p class="muted">Do nível 1 ao ${nf(d.hours.length - 1)} são ${time(d.hours[d.hours.length - 1])} de caça, pelo modelo de níveis do servidor para um jogador comum sozinho. Nada aqui muda o jogo.</p>
      <div class="jr-tools">
        <label class="field"><span>Mundo</span><select class="select" id="jr-world">${Object.entries(d.worlds).map(([k, t]) => `<option value="${k}"${k === st.world ? ' selected' : ''}>${esc(t)}</option>`).join('')}</select></label>
        <label class="field"><span>Classe</span><select class="select" id="jr-voc"><option value="">Qualquer uma, sem as magias</option>${d.vocations.map((v) => `<option${v === st.voc ? ' selected' : ''}>${esc(v)}</option>`).join('')}</select></label>
        <label class="field"><span>Régua</span><select class="select" id="jr-axis"><option value="hours"${st.axis === 'hours' ? ' selected' : ''}>Horas de jogo</option><option value="level"${st.axis === 'level' ? ' selected' : ''}>Níveis</option></select></label>
        <label class="field"><span>Trecho longo, em horas</span><input class="input" type="number" min="1" max="200" id="jr-least" value="${st.least}"></label></div>
      <div class="jr-kinds" role="group" aria-label="O que conta como novidade">${kinds.map(([k, t]) => `<button type="button" class="btn-chip${st.use.has(k) ? ' active' : ''}" aria-pressed="${st.use.has(k)}" data-kind="${k}">${esc(t)}</button>`).join('')}</div>
      <div class="jr-chart">${chart(list, dry, kinds)}</div>
      <h2>${dry.length ? `Trechos sem novidade: ${dry.length}` : 'Nenhum trecho longo sem novidade'}</h2>
      ${dry.length ? `<table class="jr-table"><thead><tr><th>Níveis</th><th>Tempo</th><th>Chega em</th><th>Última novidade</th><th>Próxima novidade</th><th></th></tr></thead><tbody>${dry.map((g) => `<tr><td>${nf(g.from)} a ${nf(g.to)}</td><td>${time(g.hours)}</td><td>${time(d.hours[g.from])}</td><td>${esc(few(news(list, g.from)) || 'O começo do jogo')}${quiet(list, g) ? `<br><small class="muted">${esc(quiet(list, g))}</small>` : ''}</td><td>${esc(few(news(list, g.to)) || 'O último nível')}</td><td><button type="button" class="btn-chip" data-show="${g.from}">Ver em volta</button></td></tr>`).join('')}</tbody></table>` : ''}
      <h2>O que abre em cada nível</h2><div class="jr-kinds">${BANDS.map((b, i) => `<button type="button" class="btn-chip${i === st.band ? ' active' : ''}" data-band="${i}">${nf(b)} a ${nf((BANDS[i + 1] || st.d.hours.length) - 1)}</button>`).join('')}</div><div id="jr-band">${band(list, kinds)}</div>
      ${d.unnamed.length || d.missing.length ? `<p class="callout">Sem leitura: ${esc([...d.unnamed, ...d.missing].join(', '))}. Acrescente em tools/forge/journey.lua.</p>` : ''}`;
    wire();
  }
  const news = (list, lv) => list.filter((e) => e.level === lv && st.use.has(e.kind) && !e.off).map(name), few = (q) => q.slice(0, 2).join(', ') + (q.length > 2 ? ` +${q.length - 2}` : '');
  /** what is there inside a stretch and does not count as new */
  function quiet(list, g) {
    const inside = list.filter((e) => e.level > g.from && e.level < g.to), off = inside.filter((e) => e.off).map(name), other = [...new Set(inside.filter((e) => !e.off).map((e) => st.d.kinds[e.kind]))];
    return [other.length ? `No meio, ${other.join(', ').toLowerCase()}.` : '', off.length ? `Desligado hoje: ${off.join(', ')}.` : ''].filter(Boolean).join(' ');
  }
  function chart(list, dry, kinds) {
    const W = 1080, L = 190, R = 14, row = 26, h = st.d.hours, top = h.length - 1, H = kinds.length * row + 34, max = st.axis === 'hours' ? h[top] : top;
    const val = (lv) => (st.axis === 'hours' ? h[Math.min(lv, top)] : Math.min(lv, top)), x = (lv) => +(L + (W - L - R) * val(lv) / max).toFixed(1), marks = [1, 300, 500, 800, 1000, 1250, 1500, 1750, 2000, 2250, 2500].filter((v) => v <= top);
    return `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Novidades por nível, uma linha por tipo">${dry.map((g) => `<rect class="dry" x="${x(g.from)}" y="4" width="${Math.max(1, x(g.to) - x(g.from)).toFixed(1)}" height="${kinds.length * row}"><title>${nf(g.from)} a ${nf(g.to)}: ${time(g.hours)}</title></rect>`).join('')}
      ${kinds.map(([k, t], i) => { const y = 4 + row * i + row / 2, at = new Map(); list.filter((e) => e.kind === k).forEach((e) => { const p = x(e.level); at.set(p, [...(at.get(p) || []), e]); });
        return `<g class="${st.use.has(k) ? '' : 'quiet'}"><text x="0" y="${y + 4}">${esc(t)}</text><line class="lane" x1="${L}" x2="${W - R}" y1="${y}" y2="${y}"/>${[...at].map(([p, es]) => `<circle class="${es.every((e) => e.off) ? 'off' : 'dot'}" cx="${p}" cy="${y}" r="${Math.min(7, 3 + es.length * 0.6)}"><title>${esc(es.slice(0, 8).map((e) => `${e.level}: ${name(e)}`).join('\n'))}</title></circle>`).join('')}</g>`; }).join('')}
      ${marks.map((v) => (st.axis === 'hours' && v > 1 && x(v) - x(marks[marks.indexOf(v) - 1]) < 26 ? '' : `<text x="${x(v)}" y="${H - 12}" text-anchor="${v === top ? 'end' : 'middle'}">${nf(v)}</text>`)).join('')}</svg>`;
  }
  function band(list, kinds) {
    const lo = BANDS[st.band], hi = (BANDS[st.band + 1] || Infinity) - 1, here = list.filter((e) => e.level >= lo && e.level <= hi);
    return `<p class="muted">${time(st.d.hours[Math.min(hi + 1, st.d.hours.length - 1)] - st.d.hours[lo])} de jogo nesta faixa.</p><div class="jr-list">${kinds.map(([k, t]) => { const es = here.filter((e) => e.kind === k); return es.length ? `<section><h3>${esc(t)}</h3>${es.map((e) => `<p><b>${nf(e.level)}</b>${esc(name(e))}${e.to ? ` <span class="muted">${nf(e.level)} a ${nf(e.to)}</span>` : ''}${e.off ? ' <span class="muted">desligado</span>' : ''}</p>`).join('')}</section>` : ''; }).join('') || '<p class="muted">Nada abre nesta faixa.</p>'}</div>`;
  }
  function wire() {
    const el = $('journey-body'), each = (q, fn) => el.querySelectorAll(q).forEach(fn);
    $('jr-world').onchange = (e) => { st.world = e.target.value; draw(); }; $('jr-voc').onchange = (e) => { st.voc = e.target.value; draw(); }; $('jr-axis').onchange = (e) => { st.axis = e.target.value; draw(); };
    $('jr-least').onchange = (e) => { st.least = Math.min(200, Math.max(1, Number(e.target.value) || 20)); draw(); };
    each('[data-kind]', (b) => { b.onclick = () => { const k = b.dataset.kind; if (st.use.has(k)) st.use.delete(k); else st.use.add(k); draw(); el.querySelector(`[data-kind="${k}"]`).focus(); }; });
    const show = (i) => { st.band = i; draw(); };
    each('[data-band]', (b) => { b.onclick = () => show(Number(b.dataset.band)); });
    each('[data-show]', (b) => { b.onclick = () => { const lv = Number(b.dataset.show); let i = 0; BANDS.forEach((q, j) => { if (q <= lv) i = j; }); show(i); $('jr-band').scrollIntoView({ block: 'center' }); }; });
  }
  window.ForgeJourney = { activate, gaps: (d, opts) => { Object.assign(st, { d }, opts); return gaps(mine()); } };
})();
