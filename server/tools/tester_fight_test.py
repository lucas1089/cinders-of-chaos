#!/usr/bin/env python3
"""python3 -I server/tools/tester_fight_test.py : tester_fight.py on synthetic fights; the spell and monster readers on the repo's
own files (client spelldata.lua, server data/monster)."""
import os, sys, tempfile, types

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import tester_fight as F  # noqa: E402

failed = 0


def check(ok, what):
    global failed
    if not ok:
        failed += 1
        print('FAIL:', what)


def foe(i, x, y, hp=100, on=False, res=None, name='Ghoul'):
    return {'id': i, 'name': name, 'x': x, 'y': y, 'z': 7, 'dist': max(abs(x - 10), abs(y - 10)), 'hp': hp, 'onMe': on or None,
            'res': res or {}}


def main():
    # heal ladder
    check(F.heal_mode(30, (70, 50)) == 'emergency', 'at 30 % an emergency')
    check(F.heal_mode(48, (70, 50), falling=True) == 'emergency', 'falling fast under 50 % an emergency')
    check(F.heal_mode(80, (70, 50), ['poison'], cure={'words': 'x'}) == 'dispel', 'poisoned with a cure: dispel')
    check(F.heal_mode(80, (70, 50), ['poison']) is None, 'no cure spell: no dispel')
    check(F.heal_mode(60, (70, 50)) == 'routine', 'under the mark: routine')
    check(F.heal_mode(90, (70, 50)) is None and F.heal_mode(None, (70, 50)) is None, 'healthy: nothing')
    sp = [{'name': 'Mend', 'level': 1}, {'name': 'Purifying Wellspring', 'level': 20}]
    check(F.cure_spell(sp, 30)['name'] == 'Purifying Wellspring' and F.cure_spell(sp, 10) is None, 'cure by name and level')

    # spell order by resistance and hits
    data = {'fire1': {'element': 'fire', 'shape': 'single', 'size': None},
            'ice_area': {'element': 'ice', 'shape': 'circle', 'size': 3},
            'holy1': {'element': 'holy', 'shape': 'single', 'size': None}}
    rot = [{'words': 'sup', 'group': 'support'}, {'words': 'fire1', 'group': 'attack'},
           {'words': 'ice_area', 'group': 'attack'}, {'words': 'holy1', 'group': 'attack'}]
    t = foe(1, 11, 10, res={'fire': 80, 'holy': -20})
    pack = [t, foe(2, 12, 11, res={'fire': 80}), foe(3, 13, 12, res={'fire': 80})]
    order = [s['words'] for s in F.order_spells(rot, data, pack, t)]
    check(order[0] == 'sup', 'support first')
    check(order[1] == 'ice_area', 'the area spell over three foes first: %s' % order)
    check(order[-1] == 'fire1', 'a spell resisted by 80 %% last: %s' % order)
    order = [s['words'] for s in F.order_spells(rot, data, [t], t)]
    check(order[1] == 'holy1', 'a weak spot first on one foe: %s' % order)
    check(F.order_spells(rot, data, [], None) == rot, 'no foes: the rotation as it was')
    book = {'ghoul': {'fire': 60}}
    plain = foe(4, 11, 10)
    check(F.foe_resists(plain, book) == {'fire': 60}, 'the book when the answer has no resistances')

    # targeting with a hold
    tg = F.Targeting()
    a, b = foe(1, 11, 10, hp=90), foe(2, 15, 10, hp=100)
    check(tg.pick([a, b], 0.0)['id'] == 1, 'the near one first')
    low = foe(2, 11, 11, hp=5, on=True)
    check(tg.pick([a, low], 0.5)['id'] == 1, 'held for the hold time')
    check(tg.pick([a, low], 6.0)['id'] == 2, 'then a much better target is taken')
    check(F.hold_for(1) == 1.0 and F.hold_for(2) == 5.0 and F.hold_for(20) == 1.5, 'hold by crowd size')
    check(tg.pick([], 7.0) is None, 'no foes: no target')
    # a boss's adds and totems first (boss_mechanics_config.lua), the nearest, held while it lives
    check({'Tithe Coffer', 'Pyre Censer', 'War Banner', 'Hellforge Anvil', 'Faceless Idol'} <= F.BOSS_ADDS,
          'the act bosses\' adds and totems are read from boss_mechanics_config.lua')
    boss = dict(foe(5, 11, 10, hp=40, on=True), name='Grael')
    c1, c2 = dict(foe(6, 14, 10), name='Tithe Coffer'), dict(foe(7, 12, 10), name='Tithe Coffer')
    tb = F.Targeting()
    check(tb.pick([boss], 0.0, F.BOSS_ADDS)['id'] == 5, 'the boss alone')
    check(tb.pick([boss, c1, c2], 0.2, F.BOSS_ADDS)['id'] == 7, 'a coffer comes: the nearest coffer at once, no hold')
    check(tb.pick([boss, dict(c1, dist=1), dict(c2, dist=2)], 0.4, F.BOSS_ADDS)['id'] == 7, 'held while it lives (within ADD_FAR)')
    check(tb.pick([boss, dict(c1, dist=2), dict(c2, dist=6)], 0.5, F.BOSS_ADDS)['id'] == 6, 'a far add gives way to a nearer one')
    tb.cur = 7
    check(tb.pick([boss, c1], 0.6, F.BOSS_ADDS)['id'] == 6, 'then the next coffer')
    check(tb.pick([boss], 0.8, F.BOSS_ADDS)['id'] == 5, 'then the boss again')

    # lure exits
    check(F.lure_exit([foe(i, 10, 11, on=True) for i in range(7)], 90) == 'pack of 7', 'too many on it')
    check(F.lure_exit([foe(i, 10, 11, on=True) for i in range(3)], 40) is not None, 'three on it at low health')
    check(F.lure_exit([foe(i, 10, 11, on=True) for i in range(3)], 80) is None, 'three on it at good health: stays')

    # kite
    def free(x, y):
        return 0 <= x <= 20 and 0 <= y <= 20 and (x, y) != (9, 9)
    pos = (10, 10)
    step = F.kite_step(pos, [foe(1, 11, 10)], free, trail=[(8, 10), (9, 10)])
    check(step == (-1, 0), 'back along the trail: %s' % (step,))
    step = F.kite_step(pos, [foe(1, 11, 10)], free)
    check(step is not None and 10 + step[0] < 10, 'away from the foe without a trail: %s' % (step,))
    check(F.kite_step(pos, [foe(1, 14, 10)], free) is None, 'no foe at its side: no step')
    walled = F.kite_step((0, 0), [foe(1, 1, 1)], lambda x, y: (x, y) in {(0, 1), (1, 0)})
    check(walled is None, 'no step into a dead end')
    tr = []
    for p in [(1, 1), (1, 1), (2, 1)] + [(i, 0) for i in range(20)]:
        F.push_trail(tr, p)
    check(len(tr) == F.TRAIL and tr[-1] == (19, 0), 'the trail keeps the last positions')

    # rounds
    check(F.refill_due({'health': 3, 'mana': 50}, 300, 4) == 'health potions 3 under 5', 'few potions')
    check(F.refill_due({'health': 30, 'mana': 50}, 20, 4).startswith('capacity'), 'little capacity')
    check(F.refill_due({'health': 30, 'mana': 50}, 300, 50) == '50 rounds', 'the round limit')
    check(F.refill_due({'health': 30}, None, 3) is None, 'all fine')
    s1 = F.hunt_score(100000, 100000, 0, 300, 0, 1)
    s2 = F.hunt_score(20000, 100000, 2, 30, 4, 0.2)
    check(s1 == 100 and 0 <= s2 < 30, 'hunt score: %s %s' % (s1, s2))

    # the repo's files
    data = F.load_spell_data(os.path.join(ROOT, 'client', 'overlay', 'modules', 'game_chaosspells', 'spelldata.lua'))
    check(len(data) > 100 and data.get('kah pyr vesh', {}).get('element') == 'fire', 'spelldata read: %d spells' % len(data))
    d = tempfile.mkdtemp()
    with open(os.path.join(d, 'm.xml'), 'w') as f:
        f.write('<monster name="Ash Wight">\n<elements>\n<element firePercent="20"/>\n<element holyPercent="-15"/>\n'
                '<element icePercent="0"/>\n</elements>\n</monster>\n')
    book = F.load_resists([d])
    check(book == {'ash wight': {'fire': 20, 'holy': -15}}, 'monster resistances read: %s' % book)
    real = F.load_resists([os.path.join(ROOT, 'server', 'data', 'monster')])
    check(len(real) > 20, 'the repo monsters read: %d' % len(real))

    print('tester_fight_test: %s' % ('OK' if not failed else '%d failure(s)' % failed))
    return 1 if failed else 0


# ------------------------------------------------------------------------------------------------ the wiring in testers.py
def wiring():
    import asyncio
    import testers as T
    import tester_nav as N
    import tester_nav_test as NT
    import check_dead_holes as CD

    class Conn:
        def __init__(self):
            self.out = []

        def send(self, b):
            self.out.append(bytes(b))

    class Res:
        def __init__(self):
            self.lines = []

        def log(self, bot, kind, text):
            self.lines.append((kind, text))

        def behaviour(self, *a):
            pass

    b = T.TesterBot.__new__(T.TesterBot)
    b.name, b.index, b.cls, b.level, b.conn, b.results = 'Tester Abc', 3, 'Ranger', 50, Conn(), Res()
    b.helper, b.ready, b.tally, b.stay, b.alive, b.died = {}, {}, {}, False, True, False
    b.health, b.health_hist, b.heal_at, b.mana = 80, [], (70, 50), 500
    b.all_spells = [{'name': 'Purifying Wellspring', 'words': 'saen vas aquen', 'level': 20, 'mana': 95, 'group': 'healing',
                     'cooldown': 6000, 'groupcooldown': 2000}]
    b.fight_tg, b.trail, b.foes_ask, b.foes_at = F.Targeting(), [], 0.0, 0.0
    b.nav_bl, b.nav_stats = N.Blacklist(), N.NavStats()
    said = []
    b.say = lambda text, kind=1: said.append(text)
    b.mark_act = lambda label: None
    b.in_fight = lambda now: True
    b.video = lambda: False
    b.casting = lambda now: False
    now = 100.0
    T.FIGHT['on'] = True
    # the foes answer is asked in a fight and read while fresh
    check(b.fight_view(now) is None and said[-1] == '!tester foes', 'a fight asks for the foes')
    b.helper['foes'] = {'foes': [{'id': 9, 'name': 'Ghoul', 'x': 11, 'y': 10, 'z': 7, 'dist': 1, 'hp': 60, 'onMe': True,
                                  'res': {'fire': 80}}], 'conds': ['poison']}
    b.foes_at = now
    view = b.fight_view(now + 1)
    check(view is not None, 'a fresh answer is read')
    mode, marks = b.heal_ladder(now + 1, view)
    check(mode == 'dispel' and said[-1] == 'saen vas aquen' and b.tally.get('cast:cure') == 1, 'poisoned: the cure is cast')
    b.health = 30
    mode, marks = b.heal_ladder(now + 2, view)
    check(mode == 'emergency' and marks == (101, 101), 'an emergency heals with both at once')
    b.health, b.health_hist = 65, []   # O1266: the story's melee class with potions drinks first, its mana goes into its attack spells
    b.args = types.SimpleNamespace(only='story', foot_campaign=True)
    for role, pots, want in (('melee', {'health': 7618}, (50, 75)), ('melee', {}, (70, 50)), ('shield', {'health': 7618}, (70, 50))):
        b.mana_role, b.helper['info'] = (lambda role=role: role), {'potions': pots}
        check(b.heal_ladder(now + 3, {'conds': []})[1] == want, 'heal marks of the story: %s, potions %s' % (role, bool(pots)))
    # O1266: a story shield bot does not cure the poison of monsters that go on poisoning it (85 cures of 95 mana in 15 min); it cures the rest
    b.health, b.ready = 80, {}
    on, off = [dict(f, onMe=me) for f in b.helper['foes']['foes'] for me in (True,)], []
    for role, conds, foes, want in (('shield', ['poison'], on, None), ('shield', ['poison'], off, 'dispel'), ('shield', ['poison', 'fire'], on, 'dispel'),
                                    ('caster', ['poison'], on, 'dispel')):
        b.mana_role, b.ready = (lambda role=role: role), {}
        check(b.heal_ladder(now + 30, {'conds': conds, 'foes': foes})[0] == want, 'cure of a story bot: %s, %s, %d on it' % (role, conds, len(foes)))
    del b.args, b.mana_role, b.helper['info']
    b.health = 80
    T.FIGHT['data'] = {'a_fire': {'element': 'fire', 'shape': 'single', 'size': None},
                       'a_ice': {'element': 'ice', 'shape': 'single', 'size': None}}
    b.rotation = [{'words': 'a_fire', 'group': 'attack'}, {'words': 'a_ice', 'group': 'attack'}]
    rot = b.fight_rotation(view, now + 3)
    check([s['words'] for s in rot] == ['a_ice', 'a_fire'], 'ice before the fire the ghoul resists')
    check(b.conn.out and b.conn.out[-1][0] == 0xA1, 'the bot targets the monster itself')
    # a held bot (the world walk) keeps the helper's aim, except on a boss's add or totem
    b.stay, sent = True, len(b.conn.out)
    b.fight_tg = F.Targeting()
    b.fight_rotation({'foes': [dict(view['foes'][0], id=10, name='Grael')]}, now + 4)
    check(len(b.conn.out) == sent, 'held: no own target on the boss (the helper aims)')
    b.fight_rotation({'foes': [dict(view['foes'][0], id=10, name='Grael'), dict(view['foes'][0], id=11, name='Tithe Coffer', dist=3)]}, now + 5)
    check(len(b.conn.out) == sent + 1 and b.conn.out[-1][0] == 0xA1 and b.fight_tg.cur == 11, 'held: the coffer is targeted all the same')
    b.fight_rotation({'foes': []}, now + 6)
    check(b.fight_tg.cur is None, 'no foes in view (a step back): the target choice is cleared')
    b.fight_rotation({'foes': [dict(view['foes'][0], id=10, name='Grael'), dict(view['foes'][0], id=11, name='Tithe Coffer', dist=3)]}, now + 7)
    check(len(b.conn.out) == sent + 2 and b.conn.out[-1][0] == 0xA1, 'the coffer seen again is targeted again (0xA1 sent once more)')
    # F5: the held bot of the rift combat check aims for itself, at the guardian first once it knows it
    b.fight_tg, b.rift_attempt, sent = F.Targeting(), {}, len(b.conn.out)
    pack = [dict(view['foes'][0], id=20, name='crypt reaper'), dict(view['foes'][0], id=21, name='abyssal sovereign', dist=3, onMe=False)]
    b.fight_rotation({'foes': pack}, now + 8)
    check(len(b.conn.out) == sent + 1 and b.fight_tg.cur == 20, 'rift combat: held, the bot clicks the monster itself')
    b.rift_attempt = {'boss_name': 'abyssal sovereign'}
    b.fight_rotation({'foes': pack}, now + 9)
    check(len(b.conn.out) == sent + 2 and b.fight_tg.cur == 21, 'rift combat: the guardian before its pack')
    b.stay, b.rift_attempt = False, None
    # kite on a bot map: a ranged class steps off the ghoul at its side
    tiles = {(x, y, 7): [NT.GRASS] for x in range(0, 20) for y in range(0, 20)}
    T.NAV.nav = N.NavMap.build(NT.KINDS, CD.World(tiles), list(tiles))
    b.last_pos = (10, 10, 7)
    b.trail = [(9, 10), (10, 10)]
    n0 = len(b.conn.out)
    check(b.fight_moves(now + 4, view) and b.conn.out[n0] == bytes([T.STEP_BYTES[(-1, 0)]]), 'a kite step back along the trail')
    check(not b.fight_moves(now + 4.2, view), 'one kite step in 0.6 s')
    b.cls = 'Berserker'
    check(not b.fight_moves(now + 9, view), 'a melee class does not kite one foe')
    many = {'foes': [{'id': i, 'x': 11, 'y': 10 + (i % 2), 'z': 7, 'dist': 1, 'hp': 90, 'onMe': True} for i in range(8)]}
    check(b.fight_moves(now + 10, many) and b.tally.get('move:lure_exit') == 1, 'any class backs out of a pack it does not hold')
    check(T.NV_goal('pos 1 2 7') == (1, 2, 7) and T.NV_goal('npc Ilsa') is None, 'the goal of a walk')
    lines = T.nav_report_lines({'map': 'ready', 'regions': 3, 'ways': 4, 'plans': 2, 'fight': {'move:kite': 5}})
    check(len(lines) == 4 and 'kite steps 5' in lines[3], 'report lines: %s' % lines)

    # a planned trip across floors on the synthetic map of tester_nav_test (the ladder up, the stair down)
    tiles = NT.build()
    T.NAV.nav = N.NavMap.build(NT.KINDS, CD.World(tiles), list(tiles), teleports=[((6, 9, 8), NT.TP, (1, 1, 7))])
    b.last_pos = (1, 5, 7)
    b.nav_stats = N.NavStats()
    walked = []

    async def plain(args, clock):
        walked.append(args)
        x, y, z = (int(v) for v in args.split()[1:4])
        b.last_pos = (x, y, z)   # the fake helper moves the bot where it asked to go (on another floor: the way it took)
        return 'foot'

    async def says(command, kind, wait=4.0):
        return {'pos': {'x': b.last_pos[0], 'y': b.last_pos[1], 'z': b.last_pos[2]}}
    b.walk_to_plain, b.helper_says = plain, says
    got = asyncio.run(b.walk_to('pos 18 7 7', {'stop': False}))
    check(got == 'foot' and b.last_pos == (18, 7, 7), 'the planned trip arrives: %s %s' % (got, walked))
    check(b.nav_stats.n['portals'] == 2 and any(a.endswith(' 6') for a in walked), 'two ways taken, by floor 6: %s' % walked)
    # a route of a route CSV walked row by row (wait rows sleep; here 0 s)
    rows = [dict(seq=1, kind='walk', pos=(1, 5, 7), arg='', line=2), dict(seq=2, kind='portal', pos=(2, 2, 7), arg='', line=3),
            dict(seq=3, kind='wait', pos=(3, 2, 6), arg='0', line=4), dict(seq=4, kind='walk', pos=(18, 7, 7), arg='', line=5)]
    b.last_pos = (1, 5, 7)
    done, bad = asyncio.run(b.run_route(rows, {'stop': False}))
    check(done == 4 and bad is None and b.last_pos == (18, 7, 7), 'a route walked: %s %s' % (done, bad))
    rows[1] = dict(seq=2, kind='portal', pos=(15, 15, 7), arg='', line=3)
    done, bad = asyncio.run(b.run_route(rows, {'stop': False}))
    check(done == 1 and bad['line'] == 3, 'a route row with no way there fails and is named')
    T.NAV.nav = None



def in_reach():
    """O1300: a melee class casts no spell round itself where nobody stands"""
    gyre, slam, hit, heal = (dict(words=w, group=g) for w, g in (('gyre', 'attack'), ('kah grund krak', 'attack'), ('bone', 'attack'), ('salve', 'healing')))
    data = {'gyre': dict(shape='around', size=1), 'kah grund krak': dict(shape='around', size=1), 'bone': dict(shape='single'), 'salve': dict(shape='around', size=1)}
    turn = [gyre, slam, hit, heal]
    for what, foes, want in (('four tiles off', [dict(dist=4)], [hit, heal]), ('two tiles off', [dict(dist=2), dict(dist=5)], [slam, hit, heal]),
                             ('beside it', [dict(dist=1)], turn), ('beside it, unseen', [dict(dist=1, unseen=True)], [hit, heal]), ('nobody', [], [hit, heal]),
                             ('no fresh look', None, turn)):
        got = F.in_reach(turn, data, foes)
        check(got == want, 'in reach, %s: %s' % (what, [s['words'] for s in got]))


if __name__ == '__main__':
    main()
    in_reach()
    wiring()
    print('tester_fight_test wiring: %s' % ('OK' if not failed else '%d failure(s)' % failed))
    sys.exit(1 if failed else 0)
