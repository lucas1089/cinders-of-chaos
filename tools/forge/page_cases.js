/* What went wrong on the Forge's pages once, a case each, on the real page and a real server (page_dom.js). Started by the tests of the
   pages (page_run.py): node page_cases.js URL CASE... ; every case starts a fresh page. A write is answered by the case, never made. */
'use strict';
const assert = require('assert');
const { fire, sleep, openPage } = require('./page_dom.js');
const same = (a, b, why) => assert.strictEqual(JSON.stringify(a), JSON.stringify(b), why); // arrays of the page are not Node's own
const later = (ms, answer) => async (u, body, real) => { await sleep(ms); return answer ? answer(u, body) : real(); };
const text = (p, s) => p.$(s).textContent;
const G = 36300;
/** the map editor with a map of three floors: a two-floor house (id 3) at 1000..1003, its chest, and a second piece of ground far east */
async function editor(p, extra) {
  const { w } = p, tiles = [], E = await (async () => { await p.tab('editor', '#ed-canvas'); return p.until(() => w.ForgeEd.cat && w.ForgeEd.ui && w.ForgeEd.canvas && w.ForgeEd, 'the editor'); })(); E.view.flash = false;
  E.reset(await E.api('new', { name: 'caso' + Date.now() % 1e7, width: 2048, height: 2048 }));
  for (const z of [6, 7, 8]) for (let y = 990; y < 1030; y++) for (let x = 990; x < 1030; x++) { const home = z < 8 && x >= 1000 && x < 1004 && y >= 1000 && y < 1004; tiles.push([x, y, z, 0, home ? 3 : 0, x === 1001 && y === 1001 && z === 7 ? [G, { i: 1740, a: 5000, c: [{ i: 1987, a: 77, c: [{ i: 2148, n: 50 }] }] }] : [G]]); }
  for (let y = 990; y < 1030; y++) for (let x = 1190; x < 1230; x++) tiles.push([x, y, 7, 0, 0, [G]]);
  await E.api('apply', Object.assign({ open: E.map.open, tiles, houses: [{ id: 3, name: 'Casa', entry: [1000, 1000, 7], rent: 0, town: 1 }] }, extra)); await E.api('save', {}); E.reset(await E.api('state'));
  const ed = { E, C: E.C, go: async (x, y, z) => { E.go(x, y, z); await E.ensure(x - 16, y - 12, x + 16, y + 12, z, z, 0); }, key: (k, o) => w.tell('keydown', Object.assign({ key: k, code: '', ctrlKey: false, shiftKey: false, altKey: false, preventDefault() {}, stopImmediatePropagation() {} }, o)),
    srv: async (x, y, z) => { await E.flush(); const d = await E.api('chunks', { chunks: [[x >> 5, y >> 5, z]] }), r = d.chunks[0][3].find((q) => q[0] === (y & 31) * 32 + (x & 31)); return r ? r.slice(1) : null; },
    sel: (x0, y0, x1, y1, z) => { E.sel = new Set(E.C.rectKeys(x0, y0, x1, y1, z)); }, rest: () => (E.inTurn ? E.inTurn(() => {}) : sleep(1500)),
    at: (type, x, y) => { const [X, Y] = E.screen(x, y); fire(E.canvas, type, { clientX: X + 2, clientY: Y + 2, pointerId: 1, button: 0 }); } };
  return ed;
}
const RAT = (x, y, name) => ({ x, y, z: 7, r: 3, m: [[name || 'Rat', 0, 0, 60, 0, 2]] });
const cases = {
  /** O1348: the loot of the open monster is rolled with its unsaved changes; two monsters stand side by side */
  async monster_lab(p) {
    const { w } = p, B = w.ForgeBridge; await p.until(() => B.state.monsters && B.state.monsters.length > 9, 'the monsters'); const hunt = B.state.monsters.filter((m) => m.source === 'xml' && m.category === 'hunt');
    await B.selectMonster(hunt[0].id); await p.until(() => p.$('[data-sub="loot"]'), 'the tabs'); p.$('[data-sub="loot"]').click(); const text = () => p.$('#ml-out').innerHTML; await p.until(() => /mortes/.test(text()), 'the run');
    const was = text(); p.$('#ml-again').click(); assert.notStrictEqual(text(), was, 'a new roll gave the same kills'); B.state.model.loot = [{ id: '2160', chance: '100000', countmax: '1' }]; B.state.detail.added_loot = []; w.ForgeMonLab.paint(); assert.match(text(), /10\.000\.000/);
    p.$('#btn-moncompare').click(); await p.until(() => /Nível/.test(p.$('#mc-body').innerHTML), 'the window'); p.type(p.$('#mc-pick'), hunt[1].name); await p.until(() => p.$('[data-mc-add]'), 'the monster found'); p.$('[data-mc-add]').click(); await p.until(() => p.$('[data-mc-drop]'), 'the second column'); assert.strictEqual(w.ForgeMonLab.chosen.others.length, 1);
  },
  /** 31: an undo changes the files; a page that holds them reads again, and asks before unsaved work goes */
  async undo(p) {
    const { w } = p; await p.tab('shop', '#sh-count'); let reads = 0;
    p.route(/^\/api\/plan\/shop$/, async (u, b, real) => { reads++; return real(); }); p.route(/^\/api\/undo$/, () => ({ ok: true, restored: ['x.lua'] }));
    const n = Number(p.$('#sh-count').value); p.type(p.$('#sh-count'), String(n + 1)); fire(p.$('#sh-count'), 'change'); await sleep(800); p.$('#btn-undo').disabled = false;
    w.answer = false; p.$('#btn-undo').click(); await sleep(300); assert.strictEqual(p.asked.length, 1, 'the undo asked nothing'); assert.ok(!p.calls.some(([u]) => u === '/api/undo'), 'the undo ran against the answer');
    w.answer = true; p.$('#btn-undo').disabled = false; p.$('#btn-undo').click(); await p.until(() => reads > 0, 'the page to read its file again'); await p.until(() => Number(p.$('#sh-count').value) === n, 'the value of the file');
  },
  /** 32, 72, 73: the comparison lies over the maker, and closing it brings the maker back with what was typed */
  async cancel_the_comparison(p) {
    const { w } = p; w.ForgeUniques.open(); await p.until(() => p.$('#um-pieces [data-piece]:not([disabled])'), 'the pieces', 90000); p.$('#um-pieces [data-piece]:not([disabled])').click();
    await p.until(() => p.$('[data-u=name]'), 'the form', 90000); p.type(p.$('[data-u=name]'), 'Edge of Dusk');
    w.ForgeBridge.openDiffModal({ ok: true, changed: true, diff: '+ a', validation: { ok: true, errors: [], warnings: [] } }, async () => {}); assert.ok(p.open('modal-diff') && !p.open('modal-uniques'));
    p.$('#modal-diff [data-close-modal]').click(); await sleep(50); assert.ok(p.open('modal-uniques'), 'the maker is gone'); assert.strictEqual(p.$('[data-u=name]').value, 'Edge of Dusk');
    w.answer = false; const asked = p.asked.length; p.$('#modal-uniques [data-close-modal]').click(); assert.strictEqual(p.asked.length, asked + 1, 'the maker closed without a question'); assert.ok(p.open('modal-uniques'));
    w.answer = true; p.$('#modal-uniques [data-close-modal]').click(); assert.ok(!p.open('modal-uniques'));
  },
  /** 80: a save the file refused can be tried again */
  async refused_save(p) {
    const { w } = p, b = p.$('#btn-confirm-save'); let n = 0;
    w.ForgeBridge.openDiffModal({ ok: true, changed: true, diff: '+ a', validation: { ok: true, errors: [], warnings: [] } }, async () => { n++; await sleep(60); if (n === 1) throw new Error('em uso'); w.ForgeBridge.closeModals(); });
    b.click(); b.click(); await sleep(150); assert.strictEqual(n, 1, 'two clicks saved twice'); assert.ok(p.open('modal-diff') && !b.disabled); b.click(); await sleep(150); assert.strictEqual(n, 2); assert.ok(!p.open('modal-diff'));
  },
  /** 71: closing the browser asks while any page holds unsaved work */
  async leave_the_browser(p) {
    const leave = () => { const ev = { type: 'beforeunload', no: false, preventDefault() { ev.no = true; } }; p.w.tell('beforeunload', ev); return ev.no; };
    assert.ok(!leave()); await p.tab('texts', '#txt-table-wrap [data-tpt]'); assert.ok(!leave()); p.type(p.$('[data-tpt]'), 'outra coisa'); assert.ok(leave(), 'the typed text is not counted');
  },
  /** 74: the second click wins, also when the first answer comes last; the page keeps a dirty row */
  async late_answers(p) {
    await p.tab('npcs', '#npc-list [data-nid]'); const l = p.all('#npc-list [data-nid]'), [a, b] = [l[1].dataset.nid, l[2].dataset.nid], row = (id) => p.all('#npc-list [data-nid]').find((q) => q.dataset.nid === id);
    p.route(/^\/api\/npcs\/detail/, async (u, body, real) => { if (decodeURIComponent(u).endsWith('=' + a)) await sleep(400); return real(); });
    row(a).click(); await sleep(20); row(b).click(); await sleep(900); assert.strictEqual(p.$('#npc-list .active').dataset.nid, b); assert.strictEqual(p.$('#npc-list .active').dataset.nid, b);
  },
  /** 33: a field the person is in is never drawn again under them */
  async windows_field(p) {
    await p.tab('windows', '#windows-body textarea[data-w=text][data-l=pt]'); const T = (l) => p.$(`#windows-body textarea[data-w=text][data-l=${l}]`); await sleep(500);
    p.type(T('pt'), 'Masmorras da brasa'); fire(T('pt'), 'change'); const en = T('en'); p.type(en, 'Dungeons of'); await sleep(1500); assert.ok(en.isConnected, 'the field was drawn again'); assert.strictEqual(p.document.activeElement, en); p.type(en, 'Dungeons of the ember'); fire(en, 'change');
    await p.until(() => JSON.stringify(p.w.ForgeWindows.state.edits).includes('Dungeons of the ember') && JSON.stringify(p.w.ForgeWindows.state.edits).includes('Masmorras da brasa'), 'both texts');
  },
  /** 34: the numbers found for one dungeon never land on another */
  async fit_of_another(p) {
    const G = p.w.ForgeGroups; await p.tab('groups', '#gr-part [data-set]'); await p.until(() => p.$('[data-act=fit]') && !p.$('[data-act=fit]').disabled, 'the button');
    p.route(/\/api\/plan\/groups\/fit$/, later(700, (u, b) => Object.assign({}, b.data, { name: 'DUNGEON A', data: Object.assign({}, b.data, { name: 'DUNGEON A' }) }))); p.$('[data-act=fit]').click(); await sleep(100);
    const s = p.$('#gr-pick select'), other = s.options[3].value; p.change(s, other); await sleep(1500); assert.strictEqual(G.state.id, other); assert.ok(!JSON.stringify(G.state.data).includes('DUNGEON A'), 'the dungeon took the numbers of another');
  },
  /** 36: the board is drawn again by an answer: the field, its text and a task half written stay */
  async ideas_typing(p) {
    const cols = { new: 'Novas', todo: 'A fazer', doing: 'Fazendo', done: 'Feitas', no: 'Não fazer' }, card = { id: 1, col: 'new', kind: 'task', title: 'Probe', text: '', note: '', who: '', from: 'own', tools: [], ref: 0, when: 0, tab: '' };
    const board = () => ({ cards: [Object.assign({}, card)], cols, kinds: { task: 'Tarefa', bug: 'Bug', idea: 'Ideia' }, told: {} }); p.route(/^\/api\/ideas$/, board); p.route(/^\/api\/ideas\/set$/, later(150, (u, b) => { Object.assign(card, b); return board(); }));
    await p.tab('ideas', '.id-card .id-name'); p.$('.id-card .id-name').click(); p.type(p.$('.id-more [data-f=title]'), 'Probe two'); fire(p.$('.id-more [data-f=title]'), 'change'); p.type(p.$('.id-more [data-f=text]'), 'The door of the crypt'); await sleep(500);
    assert.strictEqual(card.title, 'Probe two'); assert.strictEqual(p.$('.id-more [data-f=text]').value, 'The door of the crypt'); assert.strictEqual(p.document.activeElement, p.$('.id-more [data-f=text]'));
    p.$('#id-add').click(); p.type(p.$('#id-title'), 'A long new task'); p.type(p.$('#id-text'), 'Half an hour of notes'); p.type(p.$('#id-find'), 'Probe'); await sleep(50); assert.strictEqual(p.$('#id-title').value, 'A long new task'); assert.strictEqual(p.$('#id-text').value, 'Half an hour of notes');
  },
  /** 37: the words of a request corrected by hand stay when the page is drawn again */
  async maker_words(p) {
    const run = { id: 'r1', ts: 1, kind: 'item', words: 'lantern', prompt: 'the request', options: [], sent: 0, busy: false, light: false, snap: false, palette: '', ref: false, designs: 9 };
    p.route(/^\/api\/maker$/, async (u, b, real) => Object.assign(JSON.parse(await (await real()).text()), { runs: [run] })); p.w.ForgeBridge.switchTab('sprites'); await sleep(300); p.$('#btn-spr-sv-maker').click(); (await p.until(() => p.$('[data-mr]'), 'the request')).click();
    p.type(await p.until(() => p.$('#mk-prompt'), 'the form'), 'the request, the flame is blue'); p.all('[data-mp]')[1].click(); await sleep(50); assert.ok(p.$('#mk-prompt').value.includes('the flame is blue'), 'the correction is gone'); p.$('[data-mr]').click(); await sleep(50); assert.ok(p.$('#mk-prompt').value.includes('the flame is blue'));
  },
  /** 38: the picture of before a change cannot be saved as the one of now */
  async studio_old_picture(p) {
    p.route(/^\/api\/studio\/picture$/, later(300, () => ({ image: 'data:image/png;base64,AA==', off: [], notes: [] }))); await p.tab('studio', '[data-w=title]'); await p.until(() => !p.$('#su-save').disabled, 'the first picture');
    p.type(p.$('[data-w=title]'), 'TITULO CERTO'); fire(p.$('[data-w=title]'), 'change'); assert.ok(p.$('#su-save').disabled, 'the old picture can be saved'); await p.until(() => !p.$('#su-save').disabled, 'the new picture');
    const last = p.calls.filter(([u]) => u === '/api/studio/picture').pop()[1]; assert.ok(JSON.stringify(last).includes('TITULO CERTO'));
  },
  /** 39: a verdict made with the numbers of before is not shown */
  async judge_old_numbers(p) {
    const { w } = p; w.ForgeUniques.open(); await p.until(() => p.$('#um-pieces [data-piece]:not([disabled])'), 'the pieces', 90000); p.$('#um-pieces [data-piece]:not([disabled])').click(); await p.until(() => p.$('[data-val]') && !p.$('[data-do=judge]').disabled, 'the numbers', 90000);
    let done = false; p.route(/\/api\/plan\/unique\/judge$/, async (u, b, real) => { const r = await real(); await sleep(300); done = true; return r; }); p.$('[data-do=judge]').click(); await sleep(50); const i = p.$('[data-val]'); p.type(i, String(Number(i.value) + 1)); fire(i, 'change');
    await p.until(() => done, 'the verdict', 90000); await sleep(200); assert.ok(!w.ForgeUniques.state.force, 'the verdict of other numbers is on the page');
  },
  /** 40: a number changed and put back shows the lists of that number */
  async shop_there_and_back(p) {
    await p.tab('shop', '#sh-count'); const n = Number(p.$('#sh-count').value), count = () => p.all('#sh-weeks section')[0].querySelectorAll('p').filter((q) => !q.classList.contains('muted')).length, was = await p.until(count, 'the week');
    p.type(p.$('#sh-count'), String(n + 1)); fire(p.$('#sh-count'), 'change'); await p.until(() => count() === was + 1, 'one more'); p.type(p.$('#sh-count'), String(n)); fire(p.$('#sh-count'), 'change'); await p.until(() => count() === was, 'the list of before', 5000);
  },
  /** 81: what was typed in a row stays through the search and the filters */
  async texts_typed(p) {
    await p.tab('texts', '#txt-table-wrap [data-tpt]'); const T = p.$('[data-tpt="0"]'), was = T.value; p.type(T, 'texto que ainda não gravei'); const find = p.$('#txt-search'); p.type(find, 'zzzz nada'); await p.until(() => !p.$('[data-tpt]'), 'the empty list');
    p.type(find, ''); await p.until(() => p.$('[data-tpt="0"]'), 'the list'); assert.strictEqual(p.$('[data-tpt="0"]').value, 'texto que ainda não gravei', 'was ' + was); assert.ok(text(p, '#txt-table-wrap').includes('Não gravado'));
  },
  /** 68: an undo far from the screen loads its tiles; the rest of their block is not written empty */
  async editor_undo_far(p) {
    const { E, C, srv, go } = await editor(p), tx = (await go(1200, 1000, 7), E.tx('x')); tx.set(1200, 1000, 7, null); E.commit(tx); await E.flush(); E.reload(); await go(1000, 1000, 7); assert.ok(!E.world.has(1200, 1000, 7));
    await E.doUndo(); assert.ok(E.world.get(1201, 1000, 7), 'the block of the undone tile was not loaded'); same(E.world.get(1200, 1000, 7)[2], [G]); assert.ok(await srv(1200, 1000, 7));
    p.route(/editor\/chunks/, () => ({ error: 'sem servidor' })); E.reload(); await E.doRedo(); assert.strictEqual(E.redo.length, 1, 'a step that could not be read is gone'); assert.ok(C);
  },
  /** 69: a place off the map is refused in the field, and one bad tile or list never holds the others back */
  async editor_bad_value(p) {
    const { E, go, srv, sel } = await editor(p); await go(1001, 1001, 7); sel(1001, 1001, 1001, 1001, 7); E.ui.panelTo('props'); const f = p.$('[data-k=to]'); f.value = '10, 10, 70'; fire(f, 'change'); assert.ok(!JSON.stringify(E.world.get(1001, 1001, 7)).includes('to'), 'a floor 70 was stored');
    let tx = E.tx('bad'); tx.set(1010, 1010, 7, [0, 0, [{ i: 1387, to: [10, 10, 70] }]]); E.commit(tx, { houses: [{ id: 1 }] }); tx = E.tx('good'); tx.set(1011, 1010, 7, [0, 0, [36456]]); E.commit(tx);
    same((await srv(1011, 1010, 7))[2], [36456]); assert.strictEqual(E.aside.size, 2); await E.save(''); assert.ok(!E.saved, 'the page says it is all saved'); await E.doUndo(); await E.doUndo(); await E.save(''); assert.strictEqual(E.aside.size, 0); assert.ok(E.saved);
  },
  /** 70, 79: a move or a turn that cannot be whole changes nothing; one that can takes its creatures */
  async editor_move(p) {
    const { E, go, key, sel, rest, srv, at } = await editor(p, { spawns: [RAT(1001, 1002)] }); await go(1003, 1003, 7); E.ui.panelTo('mini'); E.T.tool = 'sel'; sel(1000, 1000, 1003, 1003, 7);
    const drag = async (dx) => { at('pointerdown', 1001, 1001); at('pointermove', 1002, 1001); at('pointermove', 1001 + dx, 1001); at('pointerup', 1001 + dx, 1001); await rest(); };
    E.locks = [{ map: E.map.open, x0: 1009, y0: 990, x1: 1011, y1: 1020, z: 7 }]; await drag(7); assert.ok(E.world.get(1001, 1001, 7)[2][1], 'the chest left for a locked place'); assert.strictEqual(E.undo.length, 0);
    E.locks = []; await drag(7); assert.strictEqual((await srv(1008, 1001, 7))[2][1].i, 1740); assert.strictEqual(await srv(1001, 1001, 7), null); same(E.spawns.map((s) => [s.x, s.y]), [[1008, 1002]]);
    sel(1007, 1000, 1012, 1003, 7); key('r'); await rest(); assert.ok(/giro/.test(p.$('#toast').textContent)); assert.ok(await srv(1007, 1005, 7)); same(E.spawns.map((s) => [s.x, s.y]), [[1008, 1002]]);
    sel(1007, 1000, 1010, 1003, 7); key('r'); await rest(); same(E.spawns.map((s) => [s.x, s.y, s.m[0][5]]), [[1008, 1001, 3]]); assert.strictEqual((await srv(1009, 1001, 7))[2][1].i, 1740);
  },
  /** O1346: a line through points, a ring with Shift, a round selection over the floors, the view of one's own changes */
  async editor_draw(p) {
    const { E, C, go, key, rest, srv, at } = await editor(p), N = p.w.ForgeRegion; await go(1012, 1012, 7); E.ui.setTool('line'); const click = (x, y) => { at('pointerdown', x, y); at('pointerup', x, y); };
    E.T.line.what = 'river'; E.T.line.wide = 3; E.T.line.rough = 0; click(1006, 1010); click(1012, 1014); click(1018, 1010); assert.strictEqual(E.T.line.pts.length, 3); assert.strictEqual(E.undo.length, 0, 'the line changed the map before its end');
    key('Enter'); await p.until(() => E.undo.length === 1, 'the river'); for (const [x, y] of [[1006, 1010], [1012, 1014], [1018, 1010]]) assert.strictEqual(E.cat.groundName(E.world.get(x, y, 7)), 'water_deep'); assert.strictEqual(E.T.line.pts.length, 0);
    click(1006, 1020); key('Escape'); assert.strictEqual(E.T.line.pts.length, 0); assert.strictEqual(E.T.tool, 'line'); await E.doUndo(); assert.notStrictEqual(E.cat.groundName(E.world.get(1012, 1014, 7)), 'water_deep');
    E.ui.setTool('ground'); E.T.ground = 'cinders fine sand'; E.T.box = 'anel'; E.T.size = 1; fire(E.canvas, 'pointerdown', Object.assign(((q) => ({ clientX: q[0] + 2, clientY: q[1] + 2 }))(E.screen(1006, 1006)), { pointerId: 1, button: 0, shiftKey: true })); at('pointermove', 1014, 1014); at('pointerup', 1014, 1014); await p.until(() => E.undo.length === 1, 'the ring');
    assert.strictEqual(E.cat.groundName(E.world.get(1010, 1006, 7)), 'cinders fine sand'); assert.notStrictEqual(E.cat.groundName(E.world.get(1010, 1010, 7)), 'cinders fine sand'); assert.notStrictEqual(E.cat.groundName(E.world.get(1006, 1006, 7)), 'cinders fine sand');
    E.ui.setTool('sel'); E.T.box = 'circulo'; E.T.deep = 'todos'; at('pointerdown', 1000, 1016); at('pointermove', 1008, 1024); at('pointerup', 1008, 1024); const one = N.shape('circulo', 1000, 1016, 1008, 1024, 7).length; await p.until(() => E.sel.size === one * 3, 'the floors above and below');
    E.T.deep = 'um'; E.T.box = 'cheio'; E.setView('changed', true); E.setView('faulty', true); E.setView('counts', true); await rest(); E.redraw(); await rest(); for (const k of ['changed', 'faulty', 'counts']) E.setView(k, false);
    E.ui.panelTo('gen'); p.change(p.$('#gn-kind'), 'regiao'); const d = await p.until(() => p.$('[data-dial="agua"]'), 'the dials'); d.value = '0.9'; d.onchange(); assert.strictEqual(E.T.gen.region.agua, 0.9);
  },
  /** 75: copy, cut and paste load what they read and where they write; a paste right after a cut waits for it */
  async editor_clipboard(p) {
    const { E, C, go, key, rest, srv } = await editor(p), ctrl = { ctrlKey: true }; await go(1000, 1000, 7); assert.ok(!E.world.has(1000, 1000, 6)); E.sel = new Set([...C.rectKeys(1000, 1000, 1003, 1003, 6), ...C.rectKeys(1000, 1000, 1003, 1003, 7)]);
    E.hover = [1204, 1004]; key('x', ctrl); key('v', ctrl); await rest(); E.cam.z = 6; assert.strictEqual(E.T.clip.tiles.length, 32, 'the floor that was not loaded was left out'); E.ui.movePaste(); const [X, Y] = E.screen(1204, 1004); fire(E.canvas, 'pointerdown', { clientX: X + 2, clientY: Y + 2, pointerId: 1 }); await sleep(50); await rest();
    assert.strictEqual((await srv(1204, 1004, 6))[1], 3, 'the upper floor was not pasted'); assert.strictEqual((await srv(1205, 1005, 7))[2][1].i, 1740); assert.strictEqual(await srv(1000, 1000, 6), null);
  },
  /** 76: a deleted house leaves no tile behind on a floor never shown, comes back whole, and its number is not given to another */
  async editor_house(p) {
    const { E, C, go, srv } = await editor(p, { houses: [{ id: 2, name: 'Dois', entry: [1000, 1000, 7], rent: 0, town: 1 }] }); await go(1000, 1000, 7); E.ui.panelTo('world'); const form = async (sel) => { const f = await p.until(() => p.$('#ed-ask'), 'the form'); if (sel) p.change(f.querySelector('[name=gone]'), 'sim'); fire(f, 'submit'); };
    p.$('#hs-new').click(); await form(); await p.until(() => E.houses.length === 2, 'the house'); assert.strictEqual(E.houses[1].id, 4, 'the new house took the number of tiles that stand on the map'); await E.doUndo();
    const tx = E.tx('x'); C.setHouse(tx, [C.key(1000, 1000, 7)], 3); E.commit(tx, { houses: [...E.houses, { id: 3, name: 'Tres', entry: [1000, 1000, 7], rent: 0, town: 1 }] }); E.ui.panelTo('world'); p.$('[data-he="3"]').click(); await form(true); await p.until(() => E.houses.length === 1, 'the house to go');
    assert.strictEqual((await srv(1001, 1001, 6))[1], 0, 'a floor never shown keeps the number'); await E.doUndo(); same(E.houses.map((h) => h.id), [2, 3]); assert.strictEqual((await srv(1001, 1001, 6))[1], 3);
  },
  /** 78: a loaded XML is a step of the undo */
  async editor_xml(p) {
    const { E } = await editor(p, { spawns: [RAT(1001, 1002)] }), xml = '<?xml version="1.0"?><spawns><spawn centerx="1005" centery="1005" centerz="7" radius="2"><monster name="Wolf" x="0" y="0" z="7" spawntime="60"/></spawn></spawns>', f = new Blob([xml]); f.name = 'a.xml';
    fire(E.canvas, 'drop', { dataTransfer: { files: [f] } }); await p.until(() => E.spawns[0].x === 1005, 'the XML'); await E.doUndo(); assert.strictEqual(E.spawns[0].x, 1001); await E.flush(); assert.strictEqual((await E.api('state')).spawns[0].x, 1001); await E.doRedo(); assert.strictEqual(E.spawns[0].m[0][0], 'Wolf');
  },
  /** 82, 83: another map takes the active house and the bar of a draft away */
  async editor_other_map(p) {
    const { E, C, go, srv, at } = await editor(p); await go(1008, 1008, 7); E.T.tool = 'house'; E.T.house = 3; await E.ui.draft('Prévia', () => { const tx = E.tx('p'); tx.set(1010, 1010, 7, null); return { tx, keys: [C.key(1010, 1010, 7)] }; }, 1); assert.ok(p.open('ed-draft'));
    E.reset(Object.assign(await E.api('state'), { houses: [] })); assert.ok(!p.open('ed-draft'), 'the bar of the other map stays'); p.$('#ed-draft [data-ok]') && p.$('#ed-draft [data-ok]').click(); await go(1008, 1008, 7); E.T.house = 3; at('pointerdown', 1008, 1008); await sleep(50); assert.strictEqual(E.undo.length, 0); assert.strictEqual((await srv(1008, 1008, 7))[1], 0);
  },
  /** 84: what is drawn while the map is being written is not called saved */
  async editor_save(p) {
    const { E, go } = await editor(p); await go(1008, 1008, 7); const draw = (x) => { const tx = E.tx('x'); tx.set(x, 1008, 7, null); E.commit(tx); }; p.route(/editor\/save/, async (u, b, real) => { const r = await real(); draw(1009); await E.flush(); return r; });
    draw(1008); await E.save(''); assert.ok(!E.saved, 'an edit made during the save is called saved'); p.routes.pop(); await E.save(''); assert.ok(E.saved);
  },
  /** 41, the other panel: the check of a map to send ends while another panel is open */
  async send_panel(p) {
    const { E, sel } = await editor(p); sel(1001, 1002, 1001, 1002, 7); let ready = false; p.route(/editor\/send$/, async (u, b, real) => Object.assign(JSON.parse(await (await real()).text()), { missing: '' })); p.route(/editor\/job$/, () => ({ id: 'probe', status: 'running' }));
    p.route(/jobs\/probe/, () => (ready ? { id: 'probe', status: 'passed', result: { bad: 0, errors: [], warnings: [], warned: 0, tiles: 1, monsters: 0, houses: 0, mechs: 0, reached: 1, walk: 1 } } : { id: 'probe', status: 'running', progress: 1 }));
    E.ui.panelTo('send'); (await p.until(() => p.$('#sd-entry'), 'the panel')).click(); await sleep(200); p.type(p.$('#sd-name_en'), 'Probe Place'); fire(p.$('#sd-name_en'), 'change'); p.$('#sd-check').click(); await sleep(200); assert.ok(p.calls.some(([u]) => /job$/.test(u)), 'the check did not run'); E.ui.panelTo('notes'); const was = p.$('#ed-panel').innerHTML; ready = true; await sleep(900); assert.strictEqual(p.$('#ed-panel').innerHTML, was, 'the panel was drawn over');
  },
  /** 41: an answer that comes when another panel is open does not draw over it */
  async editor_panels(p) {
    const { E } = await editor(p); p.route(/editor\/job$/, () => ({ id: 'probe', status: 'running' })); let ready = false; p.route(/jobs\/probe/, () => (ready ? { id: 'probe', status: 'passed', result: { items: 1, groups: [{ kind: 'ground', name: 'x', ids: [G], twins: [], had: 0 }], same: [] } } : { id: 'probe', status: 'running', progress: 1 }));
    E.ui.panelTo('looks'); (await p.until(() => p.$('#lk-go'), 'the panel')).click(); await sleep(100); E.ui.panelTo('notes'); const was = p.$('#ed-panel').innerHTML; ready = true; await sleep(900); assert.strictEqual(p.$('#ed-panel').innerHTML, was, 'the panel was drawn over');
  },
};
(async () => {
  let bad = 0;
  for (const n of process.argv.slice(3)) { try { if (!cases[n]) throw new Error('no such case'); const p = await openPage(process.argv[2]); await cases[n](p); console.log('ok ' + n); } catch (e) { bad++; console.log(`FAIL ${n}: ${String(e.stack || e).split('\n').slice(0, 6).join('\n')}`); } }
  process.exit(bad ? 1 : 0);
})();
process.on('unhandledRejection', () => {});
