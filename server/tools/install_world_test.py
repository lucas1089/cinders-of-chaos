"""Test of install_world.py and the world step of install_all.py on a synthetic world folder and a fake server folder
(run: python3 -I server/tools/install_world_test.py). No real map, no world_gen.py run: the world is written with the
map audits' synthetic writer (audit_map_synth.py) in the layout world_gen.py writes."""
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools', 'ci'))
import testskip  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
SERVER = os.path.dirname(HERE)
ROOT = os.path.dirname(SERVER)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, 'tools', 'map'))
import audit_map_synth as S  # noqa: E402
import install_world as W  # noqa: E402

fails = 0


def ok(cond, what):
    global fails
    if not cond:
        fails += 1
        print('FAIL', what)


ITEMS = {351: dict(name='cave floor', group=1), 101: dict(name='earth', group=1), 200: dict(name='table'),
         400: dict(name='magic forcefield', group=7)}
OX, OY, Z = 31000, 31000, 7


def make_world(folder, wid='new_world', ox=OX, oy=OY, extra=None, qa=None, audit=True, spawn_name=None, npc=True):
    os.makedirs(folder, exist_ok=True)
    tiles = {(ox + dx, oy + dy, Z): dict(items=[351]) for dx in range(10) for dy in range(10)}
    tiles[(ox + 2, oy + 2, Z)] = dict(items=[351, 200])
    tiles[(ox + 5, oy + 5, Z)] = dict(items=[351, (400, {'tele': (ox + 8, oy + 8, Z)})])
    for pos, t in (extra or {}).items():
        tiles[pos] = t
    S.write_map(os.path.join(folder, wid + '.otbm'), tiles, houses_file=wid + '-house.xml',
                spawn_file=spawn_name or (wid + '-spawn.xml'), towns=[(1, 'Hold', (ox + 1, oy + 1, Z))])
    with open(os.path.join(folder, wid + '-spawn.xml'), 'w') as f:
        f.write('<?xml version="1.0"?>\n<spawns>\n\t<spawn centerx="%d" centery="%d" centerz="7" radius="2">\n'
                '\t\t<npc name="Keeper Test" x="0" y="0" z="7" spawntime="60" />\n\t</spawn>\n</spawns>\n' % (ox + 3, oy + 3))
    S.write_houses(os.path.join(folder, wid + '-house.xml'), [])
    man = dict(schema='chaos-world/1', id=wid, name='New World', seed=1, continents=[
        dict(id='terra', rect=[ox, oy, ox + 9, oy + 9], z=Z)], qa=qa or [dict(level='INFO', message='fine')])
    if audit:
        man['audit'] = {} if audit is True else audit
    with open(os.path.join(folder, wid + '.json'), 'w') as f:
        json.dump(man, f)
    open(os.path.join(folder, wid + '-notes.txt'), 'w').write('notes\n')
    if npc:
        os.makedirs(os.path.join(folder, 'npc', 'scripts'), exist_ok=True)
        open(os.path.join(folder, 'npc', 'Keeper Test.xml'), 'w').write('<?xml version="1.0"?>\n<npc name="Keeper Test" />\n')
        open(os.path.join(folder, 'npc', 'scripts', 'keeper_test.lua'), 'w').write('-- npc\n')
        os.makedirs(os.path.join(folder, 'scripts', 'chaos_world'), exist_ok=True)
        open(os.path.join(folder, 'scripts', 'chaos_world', wid + '_quests.lua'), 'w').write('-- quests\n')
    return folder


def make_server(folder, items=True):
    os.makedirs(os.path.join(folder, 'data', 'world'), exist_ok=True)
    with open(os.path.join(folder, 'config.lua'), 'w') as f:
        f.write('-- test config\nserverName = "Test"\nmapName = "forgotten"\nmapAuthor = "x"\n')
    S.write_map(os.path.join(folder, 'data', 'world', 'forgotten.otbm'),
                {(32000 + dx, 32000, 7): dict(items=[351]) for dx in range(3)}, houses_file='forgotten-house.xml',
                spawn_file='forgotten-spawn.xml')
    open(os.path.join(folder, 'data', 'world', 'forgotten-spawn.xml'), 'w').write('<spawns />\n')
    S.write_houses(os.path.join(folder, 'data', 'world', 'forgotten-house.xml'), [])
    if items:
        S.write_items(os.path.join(folder, 'data', 'items'), ITEMS)
    return folder


def tree(folder):
    out = {}
    for dp, _dn, fns in os.walk(folder):
        for fn in fns:
            p = os.path.join(dp, fn)
            out[os.path.relpath(p, folder)] = open(p, 'rb').read()
    return out


def mapname(server):
    return W.map_name(open(os.path.join(server, 'config.lua')).read())


tmp = tempfile.mkdtemp(prefix='install_world_')
try:
    world = make_world(os.path.join(tmp, 'w1'))
    srv = make_server(os.path.join(tmp, 'srv'))
    base_map = open(os.path.join(srv, 'data', 'world', 'forgotten.otbm'), 'rb').read()

    # ---- dry run: every check, nothing written
    before = tree(srv)
    rc, lines = W.install(srv, world, dry=True)
    ok(rc == 0, 'dry run passes: %s' % lines)
    ok(tree(srv) == before, 'the dry run writes nothing')
    ok(any('would write data/world/new_world.otbm' in l for l in lines) and any('would set config.lua' in l for l in lines),
       'the dry run names the map and the config change: %s' % lines)
    ok(any("audits run with the server's items.otb: clean" in l for l in lines), 'the audits run with the server items: %s' % lines)

    # ---- install: copies, config, marker
    open(os.path.join(srv, 'data', 'world', 'new_world-spawn.xml'), 'w').write('<spawns><!-- an older one --></spawns>\n')
    rc, lines = W.install(srv, world, stamp='T1')
    ok(rc == 0, 'install passes: %s' % lines)
    ok(mapname(srv) == 'new_world', 'config.lua mapName is the world: %s' % mapname(srv))
    cfg = open(os.path.join(srv, 'config.lua')).read()
    ok('serverName = "Test"' in cfg and 'mapAuthor = "x"' in cfg, 'the other config lines stay')
    for rel, src in (('data/world/new_world.otbm', 'new_world.otbm'), ('data/world/new_world-spawn.xml', 'new_world-spawn.xml'),
                     ('data/world/new_world-house.xml', 'new_world-house.xml'), ('data/world/new_world.json', 'new_world.json'),
                     ('data/npc/Keeper Test.xml', 'npc/Keeper Test.xml'), ('data/npc/scripts/keeper_test.lua', 'npc/scripts/keeper_test.lua'),
                     ('data/scripts/chaos_world/new_world_quests.lua', 'scripts/chaos_world/new_world_quests.lua')):
        p = os.path.join(srv, rel)
        ok(os.path.isfile(p) and open(p, 'rb').read() == open(os.path.join(world, src), 'rb').read(), 'copied byte for byte: %s' % rel)
    ok(not os.path.exists(os.path.join(srv, 'data', 'world', 'new_world-notes.txt')), 'the notes stay in the world folder')
    ok(open(os.path.join(srv, 'data', 'world', 'forgotten.otbm'), 'rb').read() == base_map, 'the base map keeps every byte')
    bk = os.path.join(srv, 'world-backups', 'T1')
    ok(open(os.path.join(bk, 'config.lua')).read().count('mapName = "forgotten"') == 1, 'config.lua backed up before the change')
    ok('an older one' in open(os.path.join(bk, 'data', 'world', 'new_world-spawn.xml')).read(), 'a replaced file is backed up')
    ok(any(l.startswith('backup=') for l in lines), 'the backup folder is printed')
    m = W.read_marker(srv)
    ok(m and m['world'] == 'new_world' and m['previous_map'] == 'forgotten' and 'data/world/new_world.otbm' in m['files']
       and m['map_sha256'] == W.sha256(os.path.join(world, 'new_world.otbm')), 'the marker: %s' % m)
    ok(W.installed_world(srv)['world'] == 'new_world', 'installed_world names the world')
    ok(not [f for f in os.listdir(os.path.join(srv, 'data', 'world')) if f.endswith('.tmp')], 'no temporary file left')
    wpl = os.path.join(srv, 'data', 'lib', 'chaos_world_places.lua')
    ok(os.path.isfile(wpl) and 'world = "new_world"' in open(wpl).read() and 'chaos-world-places/1' in open(wpl).read(),
       'the world places file (O969) is written for the world')

    # ---- idempotent
    before = tree(srv)
    rc, lines = W.install(srv, world, stamp='T2')
    ok(rc == 0 and any('nothing to do' in l for l in lines), 'a second run has nothing to do: %s' % lines)
    ok(tree(srv) == before, 'a second run changes nothing (no new backup either)')

    # ---- the NPC files are patched by later install steps (potions, bankpayments): kept, not backed up and written again
    npc = os.path.join(srv, 'data', 'npc', 'Keeper Test.xml')
    fresh = open(npc, 'rb').read()
    open(npc, 'ab').write(b'<!-- patched by a later step -->\n')
    before = tree(srv)
    rc, lines = W.install(srv, world, stamp='T2b')
    ok(rc == 0 and tree(srv) == before and any('1 NPC file(s)' in l for l in lines), 'a patched NPC file stays, no backup: %s' % lines)
    world_n = make_world(os.path.join(tmp, 'w1n'))
    open(os.path.join(world_n, 'npc', 'Keeper Test.xml'), 'ab').write(b'<!-- a new source -->\n')
    rc, lines = W.install(srv, world_n, stamp='T2c')
    ok(rc == 0 and open(npc, 'rb').read() == fresh + b'<!-- a new source -->\n'
       and b'later step' in open(os.path.join(srv, 'world-backups', 'T2c', 'data', 'npc', 'Keeper Test.xml'), 'rb').read(),
       'a changed source is written over it, the old file backed up: %s' % lines)
    spawn = os.path.join(srv, 'data', 'world', 'new_world-spawn.xml')
    open(spawn, 'ab').write(b'<!-- a stray edit -->\n')
    rc, lines = W.install(srv, world, stamp='T2d')
    ok(rc == 0 and open(npc, 'rb').read() == fresh and b'stray' not in open(spawn, 'rb').read(), 'a world file with other bytes is written again: %s' % lines)

    # ---- a new build of the same world: the old map goes to the backup
    world_b = make_world(os.path.join(tmp, 'w1b'), extra={(OX + 9, OY + 9, Z): dict(items=[101])})
    rc, lines = W.install(srv, world_b, stamp='T3')
    ok(rc == 0, 'a new build installs: %s' % lines)
    ok(os.path.isfile(os.path.join(srv, 'world-backups', 'T3', 'data', 'world', 'new_world.otbm'))
       and open(os.path.join(srv, 'world-backups', 'T3', 'data', 'world', 'new_world.otbm'), 'rb').read()
       == open(os.path.join(world, 'new_world.otbm'), 'rb').read(), 'the replaced world map is in the backup')
    ok(W.read_marker(srv)['previous_map'] == 'forgotten', 'previous_map stays the base map')

    # ---- status and revert
    out = io.StringIO()
    sys_stdout, sys.stdout = sys.stdout, out
    try:
        W.main([srv, '--status'])
    finally:
        sys.stdout = sys_stdout
    ok(out.getvalue().strip() == 'world=new_world map=new_world', 'status: %r' % out.getvalue())
    rc, lines = W.revert(srv, stamp='T4')
    ok(rc == 0 and mapname(srv) == 'forgotten' and W.read_marker(srv) is None, 'revert: mapName back, marker gone: %s' % lines)
    ok(os.path.isfile(os.path.join(srv, 'data', 'world', 'new_world.otbm')), 'revert keeps the world files')
    ok(W.revert(srv)[0] == 1, 'a second revert is refused (no world)')

    # ---- refusals: nothing written
    def refused(world_dir, server, word, what):
        before_ = tree(server)
        rc_, lines_ = W.install(server, world_dir, stamp='TX')
        ok(rc_ == 1 and any(word in l for l in lines_), '%s refused: %s' % (what, lines_))
        ok(tree(server) == before_, '%s: nothing written' % what)

    srv2 = make_server(os.path.join(tmp, 'srv2'))
    refused(make_world(os.path.join(tmp, 'bad_id'), extra={(OX + 4, OY + 4, Z): dict(items=[351, 9999])}), srv2,
            'audit UNKNOWN_ID', 'an unknown item (map tile audit)')
    refused(make_world(os.path.join(tmp, 'bad_ground'), extra={(OX + 4, OY + 4, Z): dict(items=[200])}), srv2,
            'audit NO_GROUND', 'a tile with no ground')
    refused(make_world(os.path.join(tmp, 'bad_tele'), extra={(OX + 6, OY + 6, Z): dict(items=[351, (400, {'tele': (OX + 50, OY + 50, Z)})])},
                       ), srv2, 'audit BLOCKED_TELEPORT', 'a teleport to nowhere')
    bw = make_world(os.path.join(tmp, 'bad_house'))
    S.write_houses(os.path.join(bw, 'new_world-house.xml'), [dict(id=7, name='Ghost', entry=(OX + 1, OY + 1, Z))])
    refused(bw, srv2, 'audit HOUSE_', 'a house of the XML that is not on the map (house audit)')
    # O1145: in a world with sent maps their region may have an odd look, nothing worse
    def sent_world(name, spot, bad=None, extras=True):
        ox, oy = spot
        fl = make_world(os.path.join(tmp, name), extra={(ox, oy, Z): dict(items=[351] + (bad or []))})
        m = json.load(open(os.path.join(fl, 'new_world.json')))
        m.update(extras=[dict(id='ilha')] if extras else [])
        json.dump(m, open(os.path.join(fl, 'new_world.json'), 'w'))
        return fl

    import audit_map_tiles as AMT
    real, at = AMT.audit, []

    def odd(w, **kw):       # the audit with one finding on the look at each place of `at`
        f = real(w, **kw)
        count, rows = f.count, f.rows
        f.count = lambda c: len(at) if c == 'ORPHAN_BORDER' else count(c)
        f.rows = lambda c: [(x, y, Z, '351') for x, y in at] if c == 'ORPHAN_BORDER' else rows(c)
        return f
    sx, sy = W.SENT_REGION[0] + 5, W.SENT_REGION[1] + 5
    AMT.audit = odd
    try:
        at[:] = [(sx, sy)]
        srvx = make_server(os.path.join(tmp, 'srvx'))
        rc, lines = W.install(srvx, sent_world('sent_ok', (sx, sy)), stamp='X1')
        ok(rc == 0 and any('1 finding(s) on the look of the sent maps' in l for l in lines), 'an odd look on a sent map installs: %s' % lines)
        refused(sent_world('sent_none', (sx, sy), extras=False), srv2, 'audit ORPHAN_BORDER', 'the same with no sent map in the world')
        at[:] = [(OX + 1, OY + 1)]
        refused(sent_world('sent_out', (sx, sy)), srv2, 'audit ORPHAN_BORDER', 'an odd look outside the sent maps')
        at[:] = []
        refused(sent_world('sent_bad', (sx, sy), bad=[9999]), srv2, 'audit UNKNOWN_ID', 'an unknown item on a sent map')
    finally:
        AMT.audit = real
    tw = make_world(os.path.join(tmp, 'trunc'))
    raw = open(os.path.join(tw, 'new_world.otbm'), 'rb').read()
    open(os.path.join(tw, 'new_world.otbm'), 'wb').write(raw[:len(raw) // 2])
    refused(tw, srv2, 'map does not parse', 'a cut-off map')
    refused(make_world(os.path.join(tmp, 'names'), spawn_name='other-spawn.xml'), srv2, 'header names the spawn file',
            'a header naming another spawn file')
    refused(make_world(os.path.join(tmp, 'grid'), ox=2010, oy=2010), srv2, 'instance grid tower', 'a world on the Tower grid')
    refused(make_world(os.path.join(tmp, 'qa'), qa=[dict(level='ERROR', message='hunt h3 unreached')]), srv2,
            'manifest QA ERROR: hunt h3', 'a manifest with a QA error')
    refused(make_world(os.path.join(tmp, 'forg'), wid='forgotten'), srv2, 'never overwritten', 'a world named like the base map')
    nm = make_world(os.path.join(tmp, 'noman'))
    os.remove(os.path.join(nm, 'new_world.json'))
    refused(nm, srv2, 'world manifests', 'a folder without a manifest')

    # ---- a server without items.otb: the manifest's audits stand in
    srv3 = make_server(os.path.join(tmp, 'srv3'), items=False)
    refused(make_world(os.path.join(tmp, 'noaudit'), audit=False), srv3, 'manifest holds no audit', 'a --no-audit world')
    refused(make_world(os.path.join(tmp, 'manaudit'), audit={'ORPHAN_BORDER': 2}), srv3, 'audit ORPHAN_BORDER: 2 finding(s) (manifest)',
            'a manifest audit finding')
    rc, lines = W.install(srv3, world, stamp='T5')
    ok(rc == 0 and any('WARNING: no data/items/items.otb' in l for l in lines), 'a clean manifest audit installs with a WARNING: %s' % lines)

    # ---- campaign data (O965): <id>-campaign.json copied, data/lib/chaos_campaign.lua written for campaign.lua
    def campaign(**over):
        c = dict(schema='chaos-campaign/1', id='new_world', name='New World', seed=1, gate_block=[47110, 47129],
                 acts=[dict(id='a1', name='Act One', zones=['z1']), dict(id='a2', name='Act "Two"', zones=['z2'])],
                 zones=[dict(id='z1', name='Ash Fields', act='a1', level=[8, 20], start=[OX + 1, OY + 1, Z],
                             boss=dict(name='The Rot King', room=[OX, OY, OX + 4, OY + 4, Z], at=[OX + 2, OY + 2, Z]),
                             stairs=[dict(down=[OX + 3, OY + 3, Z], up=[OX + 3, OY + 3, Z + 1], room=[OX, OY, OX + 4, OY + 4])],
                             copies=[dict(copy=0, area='z1', dx=0, dy=0, box=[OX, OY, OX + 4, OY + 4], start=[OX + 1, OY + 1, Z],
                                          waypoint=[OX + 3, OY + 2, Z], cap=50, junk='dropped')]),
                        dict(id='z2', name='Varn', act='a2', level=[20, 40], start=[OX + 6, OY + 6, Z],
                             copies=[dict(copy=0, area='z2', dx=0, dy=0, box=[OX + 5, OY + 5, OX + 9, OY + 9], start=[OX + 6, OY + 6, Z], cap=50)])],
                 gates=[dict(id='g1', aid=47110, kind='portal', at=[OX + 4, OY + 4, Z], to=[OX + 6, OY + 6, Z], boss='The Rot King',
                             from_act='a1', to_act='a2')],
                 entries=[dict(id='a1_to_a2', act='a2', from_act='a1', at=[OX + 5, OY + 5, Z], sign=[OX + 5, OY + 7, Z],
                               sign_id=1438, text='Act "Two": nível 20-40', tiles=[[OX + 5, OY + 5, Z]])],
                 cities=[dict(id='hold', name='Hold', act='a1', temple=[OX + 1, OY + 1, Z],
                              tp_portals=[dict(at=[OX + 3, OY + 1, Z], target='z1', kind='zone')])],
                 shops=[dict(npc='Cantor Velith', city='hold', town=1, trade='lore', stall='stall_velith',
                             at=[OX + 3, OY + 3, Z], talk=[[OX + 3, OY + 4, Z]], sign=[OX + 4, OY + 4, Z],
                             sign_id=5338, text='Coro Velado de Velith', placer='junk')],
                 npcs=[dict(kind='gambler', npc='Mordecai Ashwager', name='Mordecai Ashwager', at=[OX + 2, OY + 3, Z],
                            city='hold', acts=['a1'])])
        c.update(over)
        return c

    def with_campaign(folder, c, raw=None):
        make_world(folder)
        with open(os.path.join(folder, 'new_world-campaign.json'), 'w', encoding='utf-8') as f:
            f.write(raw if raw is not None else json.dumps(c))
        return folder

    srvc = make_server(os.path.join(tmp, 'srvc'))
    cw = with_campaign(os.path.join(tmp, 'camp'), campaign())
    rc, lines = W.install(srvc, cw, dry=True)
    ok(rc == 0 and any('would write data/lib/chaos_campaign.lua' in l for l in lines), 'dry run names the campaign Lua: %s' % lines)
    ok(not os.path.exists(os.path.join(srvc, 'data', 'lib', 'chaos_campaign.lua')), 'the dry run writes no campaign Lua')
    rc, lines = W.install(srvc, cw, stamp='C1')
    lua = os.path.join(srvc, 'data', 'lib', 'chaos_campaign.lua')
    ok(rc == 0 and os.path.isfile(lua) and any('campaign data for the server' in l for l in lines), 'a campaign world installs: %s' % lines)
    ok(open(os.path.join(srvc, 'data', 'world', 'new_world-campaign.json'), 'rb').read()
       == open(os.path.join(cw, 'new_world-campaign.json'), 'rb').read(), 'the campaign JSON is copied byte for byte')
    text = open(lua, encoding='utf-8').read()
    ok('junk' not in text and 'The Rot King' in text and '47110' in text, 'the Lua holds what the server reads only')
    for lj in ('luajit', 'lua5.3'):
        if testskip.which(lj):
            probe = ('local t = dofile(arg[1]); assert(t.world == "new_world"); assert(#t.zones == 2); '
                     'assert(t.zones[1].copies[1].cap == 50); '
                     # O1216: the seal of a hunt never reached the server, so nothing opened on it
                     'local w = t.zones[1].copies[1].waypoint; assert(w and w[1] == %d and w[2] == %d and w[3] == %d); '
                     'assert(t.gates[1].aid == 47110); '
                     'local st = t.zones[1].stairs[1]; assert(st.down[3] + 1 == st.up[3] and #st.room == 4); '
                     'assert(t.acts[2].name == \'Act "Two"\'); '
                     'assert(t.entries[1].act == "a2" and t.entries[1].sign_id == 1438 and t.entries[1].tiles == nil); '
                     'assert(t.entries[1].text == \'Act "Two": nível 20-40\'); assert(t.cities[1].tp_portals[1].target == "z1"); '
                     'assert(t.npcs[1].npc == "Mordecai Ashwager" and t.npcs[1].at[3] == %d and t.npcs[1].acts == nil); '
                     'dofile(arg[2]); local k = ChaosCampaignCore; local idx = {shops = k.shopPlan(t)}; '
                     'local e = assert(k.shopFor(idx, "Cantor Velith", nil, 1)); '
                     'assert(e.city == "hold" and e.stall == "stall_velith" and e.trade == "lore"); '
                     'assert(e.pos.x == %d and e.talk[1].y == %d and e.sign.z == %d); '
                     'assert(e.signId == 5338 and e.text == "Coro Velado de Velith"); '
                     'print("ok")' % (OX + 3, OY + 2, Z, Z, OX + 3, OY + 4, Z))
            pf = os.path.join(tmp, 'probe.lua')
            open(pf, 'w').write(probe + '\n')
            p = subprocess.run([lj, pf, lua, os.path.join(SERVER, 'data', 'scripts', 'chaos', 'campaign_core.lua')],
                               stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                               universal_newlines=True, timeout=60)
            ok(p.stdout.strip() == 'ok', 'the campaign Lua loads in %s: %s' % (lj, p.stdout))
    before = tree(srvc)
    rc, lines = W.install(srvc, cw, stamp='C2')
    ok(rc == 0 and any('nothing to do' in l for l in lines) and tree(srvc) == before, 'a campaign world a second time: nothing to do')
    refused(with_campaign(os.path.join(tmp, 'camp_bad'), None, raw='{not json'), srvc, 'does not parse', 'a campaign file that does not parse')
    refused(with_campaign(os.path.join(tmp, 'camp_aid'), campaign(gates=[dict(id='g', aid=47200, from_act='a1')])), srvc,
            'outside 47110-47129', 'a gate outside the gate block')
    refused(with_campaign(os.path.join(tmp, 'camp_act'), campaign(gates=[dict(id='g', aid=47111, from_act='a9')])), srvc,
            'unknown act', 'a gate after an unknown act')
    refused(with_campaign(os.path.join(tmp, 'camp_entry'), campaign(entries=[dict(id='e', act='a9', at=[OX, OY, Z])])), srvc,
            'act entry', 'an act entry of an unknown act')
    refused(with_campaign(os.path.join(tmp, 'camp_cp'), campaign(zones=[dict(id='z1', act='a1', copies=[])])), srvc,
            'has no copy', 'a zone without a copy')
    refused(with_campaign(os.path.join(tmp, 'camp_id'), campaign(id='other')), srvc, 'names the world', 'a campaign of another world')
    refused(with_campaign(os.path.join(tmp, 'camp_schema'), campaign(schema='x/1')), srvc, 'schema', 'a campaign without its schema')
    rc, lines = W.install(srvc, make_world(os.path.join(tmp, 'nocamp')), stamp='C3')
    ok(rc == 0 and not os.path.exists(lua) and any('remove data/lib/chaos_campaign.lua' in l for l in lines),
       'a world without campaign removes the old Lua: %s' % lines)
    ok(os.path.isfile(os.path.join(srvc, 'world-backups', 'C3', 'data', 'lib', 'chaos_campaign.lua')), 'the old campaign Lua is backed up')

    # ---- mechanisms of the sent maps (O1147): data/lib/chaos_map_mechs.lua from the manifest, gone with the world that had them
    with_mechs = make_world(os.path.join(tmp, 'mechs'))
    mp = os.path.join(with_mechs, 'new_world.json')
    man = json.load(open(mp, encoding='utf-8'))
    man['extras'] = [dict(id='ilha', slot=2, level=[50, 80], mechs=[dict(k='lever', n=1, at=[OX, OY, Z], id=1945)]), dict(id='vale', slot=3, level=[8, 20])]
    json.dump(man, open(mp, 'w', encoding='utf-8'))
    ml = os.path.join(srvc, 'data', 'lib', 'chaos_map_mechs.lua')
    rc, lines = W.install(srvc, with_mechs, stamp='M1')
    text = open(ml, encoding='utf-8').read() if os.path.isfile(ml) else ''
    ok(rc == 0 and 'id = "ilha"' in text and '"vale"' not in text and 'slot = 2' in text and 'level = 50' in text, 'the mechanisms file: %s %s' % (lines, text))
    rc, lines = W.install(srvc, with_mechs, stamp='M2')
    ok(rc == 0 and any('nothing to do' in l for l in lines), 'a second time: nothing to do')
    rc, lines = W.install(srvc, make_world(os.path.join(tmp, 'nomechs')), stamp='M3')
    ok(rc == 0 and not os.path.exists(ml) and any('remove data/lib/chaos_map_mechs.lua' in l for l in lines), 'a world without mechanisms removes it: %s' % lines)

    # ---- install_all: the step only when asked, the old map steps skipped on a generated world
    def install_all(*args, env=None):
        e = dict(os.environ)
        e.pop('CHAOS_WORLD_DIR', None)
        e.update(env or {})
        p = subprocess.run([sys.executable, '-I', os.path.join(HERE, 'install_all.py')] + list(args), stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, universal_newlines=True, env=e)
        return p.returncode, p.stdout

    srv4 = make_server(os.path.join(tmp, 'srv4'))
    rc, text = install_all(srv4, '--only', 'world', '--no-sql')
    ok(rc == 1 and '--only world needs the world folder' in text, '--only world without a folder fails: %s' % text[-400:])
    rc, text = install_all(srv4, '--only', 'world', '--no-sql', '--dry-run', '--world', world)
    ok(rc == 0 and mapname(srv4) == 'forgotten' and 'DRY RUN on a temporary copy' in text and 'would change' in text, 'install_all --dry-run --world: %s' % text[-600:])
    rc, text = install_all(srv4, '--only', 'world,towns', '--no-sql', env={'CHAOS_WORLD_DIR': world})
    ok(rc == 0 and mapname(srv4) == 'new_world', 'install_all --only world,towns with CHAOS_WORLD_DIR installs: %s' % text[-800:])
    ok('WARNING: towns skipped on the generated world new_world' in text and '1 base map step(s) skipped (towns)' in text,
       'towns is skipped with a WARNING: %s' % text[-800:])
    rc, text = install_all(srv4, '--only', 'houses', '--no-sql')
    ok(rc == 0 and 'WARNING: houses skipped on the generated world new_world' in text,
       'a later run without --world still skips the base map steps (marker): %s' % text[-600:])
    srv5 = make_server(os.path.join(tmp, 'srv5'))
    rc, text = install_all(srv5, '--only', 'world', '--no-sql')
    ok(rc == 1, 'without a folder --only world fails')
    # ---- a real world of world_gen.py (one small continent on the base map's spot), when luajit is there
    if testskip.which('luajit'):
        spec = dict(schema='chaos-world/1', id='tiny_world', name='Tiny World', seed=7, sea=20, origin=[31000, 31000],
                    continents=[dict(id='terra', name='Terra', theme='earth', coast=10,
                                     city=dict(size=[64, 72], plaza=[40, 40], shops=1, houses=2), sewer=dict(size=[36, 30]),
                                     hunts=dict(count=2, size=[48, 44], level=[8, 120], gap=14))])
        sp = os.path.join(tmp, 'tiny.json')
        json.dump(spec, open(sp, 'w'))
        tw = os.path.join(tmp, 'tiny')
        p = subprocess.run([sys.executable, '-I', os.path.join(HERE, 'world_gen.py'), sp, '--out', tw, '--quiet'],
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
        ok(p.returncode == 0, 'world_gen.py builds the tiny world: %s' % p.stdout[-400:])
        srv6 = make_server(os.path.join(tmp, 'srv6'), items=False)
        rc, lines = W.install(srv6, tw, stamp='T6')
        ok(rc == 0 and mapname(srv6) == 'tiny_world', 'the tiny world installs: %s' % lines[-6:])
        ok(os.path.isfile(os.path.join(srv6, 'data', 'world', 'tiny_world-house.xml'))
           and any(f.endswith('.xml') for f in os.listdir(os.path.join(srv6, 'data', 'npc'))), 'its house file and NPC files are in')
        rc, lines = W.install(srv6, tw, stamp='T7')
        ok(rc == 0 and any('nothing to do' in l for l in lines), 'the tiny world a second time: nothing to do')
    import install_all as IA  # noqa: E402
    ok(all(k in IA.STEPS for k in IA.OLD_MAP_STEPS), 'every OLD_MAP_STEPS name is a step')
    ok(IA.STEPS.index('world') > IA.STEPS.index('pair50items') and IA.STEPS.index('world') < IA.STEPS.index('spawns'),
       'world runs after the item steps and before the spawn steps')
finally:
    shutil.rmtree(tmp, ignore_errors=True)

print('install_world_test: %s' % ('OK' if not fails else '%d FAIL(S)' % fails))
sys.exit(1 if fails else 0)
