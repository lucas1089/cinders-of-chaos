/* Cinders Forge: the quest editor (O1073). A quest is the part of its config it lives in, shown as a form; new steps and new tales are
   filled in here and go to the server as plain values. */
(() => {
  'use strict';
  const B = () => window.ForgeBridge, U = () => window.ForgeLua, esc = (s) => B().esc(String(s === undefined || s === null ? '' : s)), $ = (id) => document.getElementById(id);
  const FILE = { mainquest: 'mainquest_config.lua', tales: 'tales_config.lua', campaign: 'campaign_config.lua', spellquest: 'spellquest_config.lua', ascension: 'ascension_quest_config.lua' };
  const kid = (n, k) => (n && n.items || []).find((c) => c.k === k), val = (n, k) => { const c = kid(n, k); return c ? c.v : undefined; };
  /** the keys of the quest files in plain words */
  const WORDS = { key: 'Chave', slot: 'Lugar nos storages', minLevel: 'Nível mínimo', band: 'Níveis da história', faction: 'Facção', requires: 'Só depois de', saga: 'Saga', chapter: 'Capítulo da saga', name: 'Nome', story: 'História', steps: 'Passos', rewards: 'Recompensas', reward: 'Recompensas', outro: 'Fala do fim', kind: 'O que fazer', count: 'Quantos', monsters: 'Monstros', mons: 'Monstros', monster: 'Monstro', text: 'Texto', texts: 'Textos', pos: 'Posição', radius: 'Raio em tiles', npc: 'NPC', reply: 'Resposta do NPC', items: 'Itens', xpLevels: 'Experiência, em níveis', gold: 'Ouro', rep: 'Reputação', book: 'Livro', en: 'Inglês', pt: 'Português', ch: 'Capítulo', level: 'Nível', mins: 'Minutos de caça', conds: 'Condições', title: 'Título', hint: 'Dica', done: 'Fala ao terminar', where: 'Onde', target: 'Meta', label: 'Marca no mapa', item: 'Item', itemId: 'Id do item', lore: 'Descrição', chapters: 'Capítulos', intro: 'Abertura', from: 'Do nível', to: 'Até o nível', boss: 'Chefe', messages: 'Mensagens', quests: 'Missões', levelHint: 'Aviso de nível', id: 'Id', enabled: 'Ligado', kills: 'Mortes', stat: 'Contador' };
  /** the plain table inside a step written as place("...", {...}) */
  const inner = (n) => (n.t === 'call' ? n.items.find((c) => c.t === 'table') || n : n);

  /** the part of the file a quest lives in */
  function nodesOf(doc, group, key) {
    const m = U().main(doc);
    if (group === 'tales') { const t = kid(m, 'tales').items.find((q) => val(q, 'key') === key); return t ? t.items : []; }
    if (group === 'mainquest') return ['steps', 'chapters', 'reward', 'boss', 'texts'].map((k) => kid(m, k)).filter(Boolean);
    if (group === 'campaign') return ['quests', 'levelHint', 'messages'].map((k) => kid(m, k)).filter(Boolean);
    if (group === 'spellquest') { const q = kid(m, 'quests'), one = q && q.items[Number(key.slice(1)) - 1]; return [...(one ? one.items : []), ...['reward', 'lines'].map((k) => kid(m, k)).filter(Boolean)]; }
    return m.items.filter((n) => n.k !== 'storage');
  }

  // ---------------------------------------------------------------- what a new step asks: [key, label, kind of field, value]
  const POS = ['pos', 'Posição no mapa (x, y, z)', 'pos', ''], SAY = (pt, en) => ['text', 'O que o jogador lê', 'two', { pt, en }];
  const TALE = {
    kill: ['Matar monstros', [['count', 'Quantos', 'num', 40], ['monsters', 'Monstros, separados por vírgula', 'monsters', ''], SAY('Mate 40 ...', 'Slay 40 ...')]],
    elite: ['Enfrentar um elite', [['monster', 'Monstro de base', 'monster', ''], ['name', 'Nome do elite, diferente do monstro', 'text', ''], POS, ['radius', 'Raio em tiles', 'num', 8], SAY('Encontre ... (marcado no seu mapa) e acabe com ele', 'Find ... (marked on your map) and end it')]],
    visit: ['Visitar um lugar', [POS, ['radius', 'Raio em tiles', 'num', 6], SAY('Visite ... (marcado no seu mapa)', 'Visit ... (marked on your map)')]],
    talk: ['Falar com um NPC', [['npc', 'NPC', 'npc', ''], SAY('Pergunte a ... sobre a história', 'Ask ... about the tale'), ['reply', 'O que o NPC responde', 'two', { pt: '', en: '' }]]],
    deliver: ['Entregar itens à Arquivista', [['items', 'Itens, um por linha: id x quantidade nome', 'items', ''], SAY('Entregue ... à Arquivista', 'Hand ... to the Archivist')]],
    report: ['Voltar à Arquivista', [SAY('Conte à Arquivista o que você viu', 'Tell the Archivist what you saw')]],
  };
  const MARK = [['label', 'Nome da marca no mapa, em inglês', 'text', '']];
  const MAIN = {
    count: ['Matar monstros', [['mons', 'Monstros, separados por vírgula', 'monsters', ''], ['target', 'Quantos', 'num', 30], ...MARK, POS]],
    collect: ['Coletar itens de monstros', [['mons', 'Monstros que deixam cair', 'monsters', ''], ['target', 'Quantos', 'num', 6], ['itemId', 'Id do item no servidor', 'num', ''], ['item', 'Nome do item', 'two', { pt: '', en: '' }], ['lore', 'Descrição do item', 'two', { pt: '', en: '' }], ...MARK, POS]],
    visit: ['Visitar um lugar', [POS, ['radius', 'Raio em tiles', 'num', 6], ...MARK]],
    talk: ['Falar com a Guardiã Ysolde', []],
    stat: ['Alcançar uma marca do jogo', [['stat', 'Contador', 'stat', ''], ['target', 'Valor', 'num', 1], ['window', 'Janela que o botão Ir abre', 'window', '']]],
    flag: ['Abrir ou usar algo', [['flagkey', 'O que', 'flag', ''], ['window', 'Janela que o botão Ir abre', 'window', '']]],
  };

  function control([k, text, kind, v], lists) {
    const id = `qf-${k}`, opts = (l, cur) => l.map((q) => `<option value="${esc(q[0])}"${String(q[0]) === String(cur) ? ' selected' : ''}>${esc(q[1])}</option>`).join('');
    const one = (sub, ph, value) => `<textarea class="input" rows="2" data-qf="${k}" data-sub="${sub}" placeholder="${ph}" aria-label="${esc(text)}, ${ph}">${esc(value)}</textarea>`;
    let field;
    if (kind === 'two') field = `<div class="qf-two">${one('pt', 'português', v.pt)}${one('en', 'inglês', v.en)}</div>`;
    else if (kind === 'items') field = `<textarea class="input mono" id="${id}" rows="2" data-qf="${k}" placeholder="29856 x 3 Orb of Upheaval">${esc(v)}</textarea>`;
    else if (kind === 'pick') field = `<select class="select" id="${id}" data-qf="${k}">${opts(v, lists[k])}</select>`;
    else if (kind === 'window' || kind === 'flag' || kind === 'stat') field = `<select class="select" id="${id}" data-qf="${k}">${opts(lists[kind], v)}</select>`;
    else field = `<input class="input${kind === 'num' ? ' lf-num mono' : ''}" id="${id}" data-qf="${k}" value="${esc(v)}" autocomplete="off"${kind === 'monster' || kind === 'monsters' ? ' list="qf-monsters"' : kind === 'npc' ? ' list="qf-npcs"' : ''}${kind === 'pos' ? ' placeholder="33225, 33493, 7"' : ''}>`;
    return `<label class="qf-row"><span>${esc(text)}</span>${field}</label>`;
  }
  /** reads the panel; says in words what is missing */
  function read(box, fields) {
    const out = {}, miss = (t) => { throw new Error(`Falta preencher: ${t}.`); };
    for (const [k, text, kind] of fields) {
      const els = [...box.querySelectorAll(`[data-qf="${k}"]`)], v = els[0].value.trim();
      if (kind === 'two') { const q = Object.fromEntries(els.map((e) => [e.dataset.sub, e.value.trim()])); if (!q.pt || !q.en) miss(`${text}, nos dois idiomas`); if (/\.\.\./.test(q.pt + q.en)) throw new Error(`Troque os "..." em: ${text}.`); out[k] = { en: q.en, pt: q.pt }; continue; }
      if (!v && kind !== 'optional') miss(text);
      if (kind === 'num') { const n = Number(v.replace(',', '.')); if (!Number.isFinite(n) || n < 0) throw new Error(`${text}: não é um número.`); out[k] = n; }
      else if (kind === 'pos') { const p = v.split(/[^0-9]+/).filter(Boolean).map(Number); if (p.length !== 3 || p[2] > 15 || p[0] > 65535 || p[1] > 65535) throw new Error('A posição tem três números: x, y e z.'); out[k] = { x: p[0], y: p[1], z: p[2] }; }
      else if (kind === 'monsters') out[k] = v.split(',').map((q) => q.trim()).filter(Boolean);
      else if (kind === 'items') out[k] = v.split('\n').filter((l) => l.trim()).map((l) => { const m = l.trim().match(/^(\d+)\s*x\s*(\d+)\s+(.+)$/i); if (!m) throw new Error(`Item não entendido: "${l.trim()}". Escreva: 29856 x 3 Orb of Upheaval`); return { id: Number(m[1]), count: Number(m[2]), name: m[3] }; });
      else out[k] = v;
    }
    const known = B().state.monsters || [], names = new Set(known.map((m) => String(m.name).toLowerCase()));
    if (names.size) for (const [k, , kind] of fields) if (kind === 'monster' || kind === 'monsters') for (const n of [].concat(out[k])) if (!names.has(n.toLowerCase())) out.unsure = (out.unsure || []).concat(n);
    return out;
  }

  /** one edited quest. ui: {el, group, key, done()} */
  async function edit(ui) {
    const doc = await U().open(FILE[ui.group]), m = U().main(doc), steps = () => (ui.group === 'tales' ? kid(kid(m, 'tales').items.find((q) => val(q, 'key') === ui.key) || { items: [] }, 'steps') : kid(m, 'steps'));
    const canAdd = ui.group === 'tales' || ui.group === 'mainquest';
    ui.el.innerHTML = `<datalist id="lf-names">${doc.data.tree.items.filter((n) => n.t === 'num').map((n) => `<option value="${esc(n.k)}">${esc(n.v)}</option>`).join('')}</datalist><datalist id="qf-monsters">${(B().state.monsters || []).map((q) => `<option value="${esc(q.name)}">`).join('')}</datalist><datalist id="qf-npcs"></datalist>
      ${canAdd ? '<div class="ops-btn-row"><button class="btn btn-secondary btn-sm" type="button" id="qf-step">+ Novo passo</button></div>' : ''}<div id="qf-panel"></div><div id="qf-new"></div><div class="lf" id="qf-form"></div><div id="qf-bar"></div><div id="qf-out"></div>`;
    B().api('/api/npcs/list?q=').then(({ data }) => { const l = $('qf-npcs'); if (l) l.innerHTML = (data.items || []).map((q) => `<option value="${esc(q.name)}">`).join(''); }).catch(() => {});
    let paint = () => {};
    const draw = () => { U().draw($('qf-form'), doc, { nodes: nodesOf(doc, ui.group, ui.key), words: WORDS, onChange: () => paint() }); fresh(); };
    function fresh() {
      $('qf-new').innerHTML = doc.added.map((a, i) => `<div class="lf-row"><span class="lf-key">Passo novo</span><span class="lf-val">${esc(a.said)}</span><span class="lf-tools"><button class="btn-chip" type="button" data-off="${i}">Tirar</button></span></div>`).join('');
      $('qf-new').querySelectorAll('[data-off]').forEach((b) => { b.onclick = () => { doc.added.splice(Number(b.dataset.off), 1); fresh(); paint(); }; });
    }
    draw(); paint = U().wire(doc, { bar: $('qf-bar'), out: $('qf-out'), redraw: draw, saved: () => ui.done() });
    if (canAdd) $('qf-step').onclick = () => (ui.group === 'tales' ? taleStep() : mainStep());

    const push = (index, value, said) => { doc.added = doc.added.filter((a) => a.index !== index || a.value !== value); doc.added.push({ at: steps().at, op: 'add', index, value, said }); panel(''); fresh(); paint(); };
    const panel = (html) => { $('qf-panel').innerHTML = html; };
    const warn = (v) => { if (v.unsure) B().toast(`Não achei nos monstros da Forge: ${v.unsure.join(', ')}. Confira o nome.`, true); delete v.unsure; return v; };
    function form(kinds, kind, extra, lists, go) {
      const fields = [...extra(kind), ...kinds[kind][1]];
      panel(`<div class="card qf"><div class="card-title">Novo passo</div><label class="qf-row"><span>O que o jogador faz</span><select class="select" id="qf-kind">${Object.entries(kinds).map(([k, q]) => `<option value="${k}"${k === kind ? ' selected' : ''}>${esc(q[0])}</option>`).join('')}</select></label>${fields.map((f) => control(f, lists)).join('')}<div class="ops-btn-row"><button class="btn btn-primary btn-sm" type="button" id="qf-ok">Pôr na missão</button><button class="btn btn-ghost btn-sm" type="button" id="qf-no">Cancelar</button></div></div>`);
      $('qf-kind').onchange = (e) => form(kinds, e.target.value, extra, lists, go); $('qf-no').onclick = () => panel('');
      $('qf-ok').onclick = () => { try { go(kind, warn(read($('qf-panel'), fields))); } catch (e) { B().toast(e.message, true); } };
    }
    function taleStep() {
      const list = steps().items, n = list.length, last = n && val(inner(list[n - 1]), 'kind'), spots = list.map((q, i) => [i, `antes do passo ${i + 1}: ${U().nameOf({ items: [kid(inner(q), 'text')].map((t) => t && Object.assign({}, t, { k: 'title' })).filter(Boolean) }).slice(0, 60)}`]).concat([[n, 'no fim']]);
      form(TALE, 'kill', () => [['where', 'Lugar na história', 'pick', spots]], { where: ['report', 'deliver'].includes(last) ? n - 1 : n }, (kind, v) => {
        const at = Number(v.where); delete v.where; if (at === n && !['report', 'deliver'].includes(kind)) throw new Error('O último passo é sempre voltar à Arquivista ou entregar itens. Ponha este antes.');
        push(at, Object.assign({ kind }, v), `${TALE[kind][0]}: ${v.text.pt}`);
      });
    }
    function mainStep() {
      const list = steps().items, chapters = kid(m, 'chapters').items, end = Number(val(chapters[chapters.length - 1], 'n')), seen = (f) => [...new Map(list.flatMap(f).filter(Boolean)).entries()].sort((a, b) => a[1].localeCompare(b[1]));
      const conds = (q) => (kid(q, 'conds') || { items: [] }).items, lists = { ch: end,
        stat: seen((q) => conds(q).filter((c) => val(c, 'c') === 'stat').map((c) => [val(c, 'stat'), val(c, 'stat')])), flag: (kid(m, 'flags') || { items: [] }).items.map((c) => [c.v, c.v]),
        window: seen((q) => { const w = kid(q, 'where'); return w && val(w, 'k') === 'window' ? [[`${val(w, 'm')}|${val(w, 'f')}`, `${val(w, 'm').replace(/^game_|^client_chaos_/, '')} (${val(w, 'f')})`]] : []; }) };
      const common = () => [['ch', 'Capítulo', 'pick', chapters.map((c) => [val(c, 'n'), `${val(c, 'n')}. ${U().nameOf(c)}${Number(val(c, 'n')) === end ? '' : ' (só antes de haver jogador: muda a conta dos passos)'}`])], ['key', 'Chave do passo, só dele', 'text', ''], ['level', 'Nível', 'num', val(list[list.length - 1], 'level') || 8], ['mins', 'Minutos de caça que ele paga', 'num', 3],
        ['title', 'Título', 'two', { pt: '', en: '' }], ['hint', 'Dica', 'two', { pt: '', en: '' }], ['done', 'Fala quando termina', 'two', { pt: '', en: '' }]];
      form(MAIN, 'count', common, lists, (kind, v) => {
        if (!/^[a-z][a-z0-9_]*$/.test(v.key)) throw new Error('A chave usa letras minúsculas, números e _.'); if (list.some((q) => val(q, 'key') === v.key) || doc.added.some((a) => a.value.key === v.key)) throw new Error(`A chave ${v.key} já existe.`);
        const cond = { c: kind === 'collect' ? 'count' : kind }; for (const k of ['mons', 'pos', 'radius', 'stat', 'target', 'label', 'item', 'itemId', 'lore']) if (v[k] !== undefined && !(k === 'pos' && kind !== 'visit')) cond[k] = v[k]; if (kind === 'flag') cond.key = v.flagkey;
        const where = kind === 'talk' ? { k: 'npc', name: 'Warden Ysolde' } : v.window ? { k: 'window', m: v.window.split('|')[0], f: v.window.split('|')[1] } : { k: 'pos', pos: v.pos, label: v.label };
        const ch = Number(v.ch), at = list.reduce((a, q, i) => (Number(val(q, 'ch')) === ch ? i + 1 : a), list.length);
        push(ch === end ? list.length : at, { key: v.key, ch, level: v.level, mins: v.mins, items: [], conds: [cond], title: v.title, hint: v.hint, done: v.done, where }, `${MAIN[kind][0]}: ${v.title.pt}`);
      });
    }
    return doc;
  }

  /** a new tale: its first step and the return to the Archivist; the rest is added in the editor */
  async function newTale(el, done) {
    const doc = await U().open(FILE.tales), m = U().main(doc), tales = kid(m, 'tales'), st = kid(m, 'storage'), slot = Math.max(0, ...tales.items.map((q) => Number(val(q, 'slot')))) + 1, most = Number(val(st, 'slots')) + Number(val(kid(st, 'ext'), 'count'));
    if (slot > most) throw new Error(`Os ${most} lugares de história estão em uso. É preciso um bloco novo de storages.`);
    const factions = [...new Set(tales.items.map((q) => val(q, 'faction')))].map((f) => [f, f]), head = [['key', 'Chave, só dela', 'text', ''], ['name', 'Nome', 'two', { pt: '', en: '' }], ['minLevel', 'Nível mínimo', 'num', 100], ['top', 'Nível até onde a experiência conta', 'num', 199], ['faction', 'Facção', 'pick', factions], ['requires', 'Só depois da história', 'pick', [['-', 'nenhuma'], ...tales.items.map((q) => [val(q, 'key'), U().nameOf(q)])]], ['story', 'A história que a Arquivista conta', 'two', { pt: '', en: '' }]];
    const tail = [['outro', 'O que ela diz no fim', 'two', { pt: '', en: '' }], ['xpLevels', 'Experiência, em partes do próximo nível', 'num', 0.4], ['gold', 'Ouro no banco', 'num', 100000], ['rep', 'Reputação com a facção', 'num', 500]], step = TALE.kill[1];
    el.innerHTML = `<datalist id="qf-monsters">${(B().state.monsters || []).map((q) => `<option value="${esc(q.name)}">`).join('')}</datalist><div class="card qf"><div class="card-title">Nova história, lugar ${slot} de ${most}</div>${head.map((f) => control(f, { faction: factions[0][0], requires: '-' })).join('')}<h3>Primeiro passo: matar monstros</h3>${step.map((f) => control(f, {})).join('')}<h3>Fim e recompensa</h3>${tail.map((f) => control(f, {})).join('')}<p class="muted">Ela já nasce com o passo de voltar à Arquivista. Os outros passos você põe depois de gravar.</p><div id="qf-bar"></div><div id="qf-out"></div></div>`;
    const fill = () => {
      const v = read(el, [...head, ...step, ...tail]); if (!/^[a-z][a-z0-9_]*$/.test(v.key)) throw new Error('A chave usa letras minúsculas, números e _.'); if (tales.items.some((q) => val(q, 'key') === v.key)) throw new Error(`A chave ${v.key} já existe.`); if (v.top < v.minLevel) throw new Error('O nível máximo é menor que o mínimo.');
      if (v.unsure) B().toast(`Não achei nos monstros da Forge: ${v.unsure.join(', ')}. Confira o nome.`, true);
      const t = { key: v.key, slot, minLevel: v.minLevel, band: [v.minLevel, v.top], faction: v.faction }; if (v.requires !== '-') t.requires = v.requires;
      doc.added = [{ at: tales.at, op: 'add', index: tales.items.length, value: Object.assign(t, { name: v.name, story: v.story, steps: [{ kind: 'kill', count: v.count, monsters: v.monsters, text: v.text }, { kind: 'report', text: { en: 'Tell the Archivist what you saw', pt: 'Conte à Arquivista o que você viu' } }], rewards: { xpLevels: v.xpLevels, gold: v.gold, rep: v.rep }, outro: v.outro }) }];
    };
    const bar = $('qf-bar'); let key = '';
    const paint = U().wire(doc, { bar, out: $('qf-out'), redraw: () => done(''), saved: () => done(key) });
    bar.addEventListener('click', (e) => { if (!e.target.closest('[data-lf]') || e.target.closest('[data-lf=drop]')) return; try { fill(); key = doc.added[0].value.key; } catch (x) { e.stopPropagation(); e.preventDefault(); B().toast(x.message, true); } }, true);
    doc.added = [{ at: tales.at, value: {} }]; paint(); // the buttons work from the start: they read the form when pressed
  }

  window.ForgeQuestForm = { edit, newTale, nodesOf, FILE, TALE, MAIN };
})();
