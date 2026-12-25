/* Cinders Forge map editor, the panel "Enviar mapa ao jogo" (O1145): the open map checked by the server's rules (core/send_map.py), written into the
   repository, published, and the world built with it. */
(() => {
  'use strict';
  /** the short name of a map: small letters, numbers, - */
  const slug = (s) => s.normalize('NFKD').replace(/[̀-ͯ]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 40).replace(/-+$/, '');
  if (typeof module !== 'undefined' && module.exports) { module.exports = { slug }; return; }

  const E = window.ForgeEd, U = E.ui, { $ } = E, { esc, H, field, opts, on, panels } = U, nf = (n) => Math.round(n).toLocaleString('pt-BR');
  const S = { map: '', name: '', name_en: '', id: '', city: '', lo: 50, hi: 100, entry: null, got: null, world: null };
  const say = (r) => `<button type="button" class="ed-item" ${r.pos ? `data-at="${r.pos.join()}"` : 'disabled'}><span>${esc(r.text)}</span>${r.pos ? `<small class="muted mono">${r.pos.join(', ')}</small>` : ''}</button>`;
  const read = () => {
    S.name = $('sd-name').value.trim(); S.name_en = $('sd-name_en').value.trim(); S.city = $('sd-city').value;
    S.lo = U.num($('sd-lo').value, 1); S.hi = U.num($('sd-hi').value, 1);
  };

  function result() {
    const g = S.got; if (!g) return '';
    return `<p class="${g.bad ? 'ed-bad' : 'ed-good'}">${g.bad ? `${nf(g.bad)} ${g.bad === 1 ? 'problema impede' : 'problemas impedem'} o envio.` : 'O mapa passou em todas as regras do servidor.'}</p>
      ${g.errors.length ? `<div class="ed-list">${g.errors.map(say).join('')}</div>` : ''}
      ${g.warnings.length ? `<h3>Avisos</h3><p class="muted">${nf(g.warned)} no total. Não impedem o envio.</p><div class="ed-list ed-short">${g.warnings.map(say).join('')}</div>` : ''}
      <p class="muted">${nf(g.tiles)} tiles, ${nf(g.monsters)} criaturas, ${nf(g.houses)} casas e ${nf(g.mechs)} mecanismos. A partir da chegada se anda em ${nf(g.reached)} de ${nf(g.walk)} tiles livres.</p>`;
  }
  function worldBox(d) {
    const w = S.world, run = w && w.run, on2 = w ? d.sent.filter((m) => w.on_main.includes(m.id)) : [];
    return `<h3>3. Montar o mundo</h3><p class="muted">Depois que o pedido for aceito, o GitHub monta o mundo da campanha já com o seu mapa. Leva cerca de meia hora.</p>
      ${!w ? '<button class="btn btn-secondary" type="button" id="sd-world">Ver se já dá para montar</button>' : `<p>${on2.length ? `Prontos para montar: ${on2.map((m) => esc(m.name)).join(', ')}.` : 'Nenhum mapa enviado foi aceito ainda.'}</p>
        ${run ? `<p class="muted">Última montagem: ${run.status !== 'completed' ? 'rodando agora' : run.conclusion === 'success' ? 'deu certo' : 'falhou'}, ${new Date(run.at).toLocaleString('pt-BR')}. <a href="${esc(run.url)}" target="_blank" rel="noopener">Abrir</a></p>` : ''}
        ${w.gh ? `<button class="btn btn-primary" type="button" id="sd-build"${on2.length ? '' : ' disabled'}>Montar o mundo</button>` : `<a class="btn btn-secondary" href="${esc(w.url)}" target="_blank" rel="noopener">Abrir o World release no GitHub</a>`}`}
      <h3>4. Pôr no servidor</h3><p class="muted">No app admin: Comandos > Ações rápidas > Mapa e conteúdo > Mundo gerado. Toque em Baixar mundo, Conferir mundo e Instalar mundo.</p>`;
  }

  panels.send = async () => {
    H('ed-panel', '<p class="muted">Lendo...</p>');
    const d = await E.api('send'); if (E.T.panel !== 'send') return;
    if (S.map !== E.map.open) {
      const id = slug(E.map.open), had = d.sent.find((m) => m.id === id && !m.error);
      Object.assign(S, { map: E.map.open, name: had ? had.name : E.map.open, name_en: had ? had.name_en : '', id, city: had ? had.city : d.cities[0].id, lo: had ? had.level[0] : 50, hi: had ? had.level[1] : 100, entry: had ? had.entry : null, got: null });
    }
    H('ed-panel', `<p class="muted">Põe o mapa aberto no mundo da campanha, num lugar só dele. Os jogadores entram por um portal na cidade que você escolher e voltam por outro perto da chegada. Nada da campanha muda.</p>
      ${d.missing ? `<p class="ed-bad">${esc(d.missing)}</p>` : ''}
      <h3>1. Conferir</h3>${field('Nome do lugar', `<input class="input" id="sd-name" maxlength="40" value="${esc(S.name)}">`)}${field('Nome em inglês', `<input class="input" id="sd-name_en" maxlength="40" value="${esc(S.name_en)}">`)}
      ${field('Portal na cidade', `<select class="select" id="sd-city">${opts(d.cities.map((c) => [c.id, c.name]), S.city)}</select>`)}
      <div class="ed-row">${field('Nível, de', `<input class="input" type="number" id="sd-lo" min="1" max="2500" value="${S.lo}">`)}${field('até', `<input class="input" type="number" id="sd-hi" min="1" max="2500" value="${S.hi}">`)}</div>
      <div class="ed-row"><button class="btn btn-secondary" type="button" id="sd-entry">Chegada no tile selecionado</button><button type="button" class="btn-chip mono" id="sd-see"${S.entry ? '' : ' disabled'}>${S.entry ? S.entry.join(', ') : 'sem chegada'}</button></div>
      <button class="btn btn-primary" type="button" id="sd-check"${d.missing ? ' disabled' : ''}>Conferir o mapa</button>${result()}
      <h3>2. Enviar</h3><p class="muted">Guarda o mapa no projeto e abre o painel Publicar, que cria o pedido no GitHub.</p><button class="btn btn-primary" type="button" id="sd-go"${S.got && !S.got.bad ? '' : ' disabled'}>Enviar</button>
      ${worldBox(d)}
      ${d.sent.length ? `<h3>Mapas enviados</h3><div class="ed-list ed-short">${d.sent.map((m) => `<div class="ed-item"><span>${esc(m.name || m.id)}${m.error ? `<br><small class="ed-bad">${esc(m.error)}</small>` : ''}</span><small class="muted">${m.level ? `nível ${m.level[0]} a ${m.level[1]}` : ''}</small><button type="button" class="btn-chip" data-drop="${esc(m.id)}">Tirar</button></div>`).join('')}</div>` : ''}`);
    const root = $('ed-panel'), again = () => panels.send();
    ['name', 'name_en', 'city', 'lo', 'hi'].forEach((k) => { $('sd-' + k).onchange = read; });
    root.querySelectorAll('[data-at]').forEach((b) => { b.onclick = () => E.go(...b.dataset.at.split(',').map(Number)); });
    on('sd-see', () => E.go(...S.entry));
    on('sd-entry', async () => { read(); if (E.sel.size !== 1) throw new Error('Selecione um só tile, onde o jogador vai aparecer.'); S.entry = E.C.unkey([...E.sel][0]); S.got = null; await again(); });
    const ask = async (write) => {
      read(); if (!S.entry) throw new Error('Marque antes a chegada.');
      S.got = await U.job('send', { entry: S.entry, write, id: S.id, name: S.name, name_en: S.name_en, city: S.city, level: [S.lo, S.hi] }, write ? 'Enviando' : 'Conferindo'); await again(); return S.got;
    };
    on('sd-check', () => ask(false));
    on('sd-go', async () => {
      const g = await ask(true); if (!g.written) return;
      const city = d.cities.find((c) => c.id === S.city).name;
      await window.ForgePublish.open({ title: `Mapa enviado: ${S.name}`, body: `${S.name}, nível ${S.lo} a ${S.hi}, com portal em ${city}. ${nf(g.tiles)} tiles, ${nf(g.monsters)} criaturas e ${nf(g.houses)} casas.` });
    });
    if ($('sd-world')) on('sd-world', async () => { S.world = (await window.ForgeBridge.api('/api/publish/world')).data; await again(); });
    if ($('sd-build')) on('sd-build', async () => {
      const { ok, data } = await window.ForgeBridge.api('/api/publish/world', { method: 'POST', body: {}, allowError: true }); if (!ok) throw new Error(data.error);
      E.toast('Pedido aceito. O mundo está sendo montado no GitHub.'); setTimeout(async () => { S.world = (await window.ForgeBridge.api('/api/publish/world')).data; if (E.T.panel === 'send') again(); }, 6000);
    });
    root.querySelectorAll('[data-drop]').forEach((b) => { b.onclick = U.run(async () => { if (await U.ask('Tirar este mapa do próximo mundo? O mapa do editor continua com você. Casas e itens que os jogadores deixaram nele se perdem quando o mundo novo entrar.', [], 'Tirar')) { await E.api('send-drop', { id: b.dataset.drop }); S.world = null; await again(); } }); });
  };
})();
