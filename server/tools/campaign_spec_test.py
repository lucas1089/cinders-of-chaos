#!/usr/bin/env python3
"""The committed campaign world (areaplan/world/examples/campaign_world.json) held to its rules without a build (seconds; the build and the
audit of every zone: campaign_audit.py --check). The Forge's campaign editor runs it on a copy before a save (O1085), so the rules
name no fixed number of zones: what the story, the storages of campaign_config.lua and the bosses need, not what is there today."""
import copy
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import area_plan_core as C  # noqa: E402
import world_campaign as WC  # noqa: E402
import world_gen as WG  # noqa: E402

FAILS = []


def ok(cond, what):
    if not cond:
        FAILS.append(what)
        print('FAIL ' + what)


# the full example (campaign_world.json): checked without a build (a build takes minutes: python3 -I world_gen.py
# areaplan/world/examples/campaign_world.json --out DIR)
full = json.load(open(os.path.join(HERE, 'areaplan', 'world', 'examples', 'campaign_world.json'), encoding='utf-8'))
ok(WG.spec_errors(full) == [] and WC.layout_errors(full) == [], 'the campaign example is valid: %s %s' % (
    WG.spec_errors(full)[:3], WC.layout_errors(full)[:3]))
fc = full['campaign']['continents']
flat = [a for c in fc for a in c['acts']]
ok([c['theme'] for c in fc] == ['earth', 'sky', 'hell', 'earth'] and [len(c['acts']) for c in fc[:3]] == [3, 2, 2] and
   [a.get('post') is True for a in flat] == [False] * 7 + [True] * (len(flat) - 7),
   'the example: Terra (prologue, I, II), Ceu (III, IV), Inferno (V, VI), the Reaches (the post chapters)')
cfg = open(os.path.join(HERE, '..', 'data', 'scripts', 'chaos', 'campaign_config.lua'), encoding='utf-8').read()
bits = int(re.search(r'waypointKeys = (\d+)', cfg).group(1)) * int(re.search(r'bitsPerKey = (\d+)', cfg).group(1))
ok(sum(len(a['zones']) for a in flat) <= bits and len(flat) <= 30, 'every zone has a waypoint bit (%d) and every act a boss bit' % bits)
# O1083: the Reaches cover 400 to 2500: each chapter opens where the one before ends, no level without a hunt, a boss at each end
rz = [(a, z) for a in fc[3]['acts'] for z in a['zones']]
ok(all(any(z['level'][0] <= lv <= z['level'][1] for _a, z in rz) for lv in range(400, 2501)),
   'every level from 400 to 2500 has a hunt of its band in the Reaches')
ok(all(0 <= b['zones'][-1]['level'][1] - a['zones'][0]['level'][0] <= 10 for b, a in zip(fc[3]['acts'], fc[3]['acts'][1:])),
   'a chapter opens at the level the one before ends')
ok(all(z['level'][0] >= y['level'][0] for (_a, y), (_b, z) in zip(rz, rz[1:])), 'the hunts of the Reaches climb')
ok(all([bool(z.get('boss')) for z in a['zones']] == [False] * (len(a['zones']) - 1) + [True] for a in fc[3]['acts']),
   'the last hunt of every chapter holds its boss, no other one does')
import world_continent as WCN  # noqa: E402
_lay = WCN.grow_layout(dict(full, _seed=full['seed']), WC.districts_of, WC.DISTRICT_SIZE, WCN.continent_knobs(WCN.load_profile()))
ok(WCN.cut_ways(_lay['boxes'], _lay['meta'], _lay['anchor'], _lay['order']) == [], 'every act of the campaign world is one piece')
ok(WC.layout_errors(full) == [], 'the layout of the campaign world: %s' % WC.layout_errors(full)[:2])
for lo, hi in ((700, 999), (1000, 1249), (1250, 1499), (1500, 1749), (1750, 1999), (2000, 2249), (2250, 2500)):
    ok(sum(1 for _a, z in rz if z['level'][0] <= hi and z['level'][1] >= lo) >= 3, 'three hunts or more in %d-%d' % (lo, hi))
mlv = C.monsters()
ok(all(z['level'][0] - 60 <= mlv[m.lower()]['level'] <= z['level'][1] + 60 for a, z in rz if a['id'] != 'confins1' for m in z['monsters']),
   'every monster of chapters II to V is of its hunt\'s band: %s' % [
       (z['id'], m) for a, z in rz if a['id'] != 'confins1' for m in z['monsters']
       if not z['level'][0] - 60 <= mlv[m.lower()]['level'] <= z['level'][1] + 60][:4])
# O1052: the post-campaign act (The Reaches): last, three copies, a spawn block per 4 players, old hunts' monsters
dfl = WC.act_defaults(full)
ok(dfl['confins1'] == (WC.POST_COPIES, 0.25) and dfl['prologo'][0] == 8 and
   dfl[full['campaign']['continents'][2]['acts'][-1]['id']][0] == WC.LAST_COPIES == 3,
   'post act: 3 copies; the last story act 3 copies (150 players, 1 copy refused the 51st): %s' % dfl)
ok(all(z.get('monsters') for a in fc[3]['acts'] for z in a['zones']), 'every zone of the Reaches names its monsters')
bad = copy.deepcopy(full)
bad['campaign']['continents'].insert(0, bad['campaign']['continents'].pop())
ok(any('first act is a post-campaign act' in e for e in WC.campaign_errors(bad)), 'a post act first is refused')
bad = copy.deepcopy(full)
bad['campaign']['continents'][3]['acts'].append(copy.deepcopy(bad['campaign']['continents'][0]['acts'][0]))
bad['campaign']['continents'][3]['acts'][-1]['id'] = 'late_story'
ok(any('late_story come after a post-campaign act' in e for e in WC.campaign_errors(bad)), 'a story act after a post act is refused')
bad = copy.deepcopy(full)
z0 = bad['campaign']['continents'][3]['acts'][0]['zones'][0]
z0['monsters'] = [z0['monsters'][0], z0['monsters'][0].upper()]
ok(any('monster named twice' in e for e in WC.campaign_errors(bad)), 'a monster named twice in a zone is refused')
bad = copy.deepcopy(full)
z0 = bad['campaign']['continents'][3]['acts'][0]['zones'][0]
z0['retired'] = [z0['monsters'][0].upper()]
ok(any('a monster the zone still names' in e for e in WC.campaign_errors(bad)), 'a retired monster the zone still names is refused')
ok({'brenmoor', 'ostenvale', 'o_mirante', 'bastiao_dos_irredentos'} <= {c['id'] for _c, _a, c in WC.city_specs(full)}, 'the cities of the story')
ost = next(c for _c, _a, c in WC.city_specs(full) if c['id'] == 'ostenvale')
ok(ost['houses'] >= 100 and len(WC.districts_of(ost)) >= 2 and ost.get('wandering_paths'),
   'Ostenvale: %d houses in a core and %d districts, the Guia das Sendas' % (ost['houses'], len(WC.districts_of(ost))))
ad = WC.act_defaults(full)
ok([ad[a]['copies'] if isinstance(ad[a], dict) else ad[a][0] for a in ('prologo', 'ato1', 'ato2', 'ato3', 'ato6')] == [8, 8, 4, 2, 3],
   'copies: prologue and act I 8, act II 4, later 2, the endgame 3')
ok(all(WC.zone_copies(full, a, z) * WC.PLAYERS_PER_COPY >= 100 for c in fc for a in c['acts'] for z in a['zones']),
   'the example: every zone holds 100 players at once')
ok(all(WC.zone_copies(full, a, z) * WC.PLAYERS_PER_COPY >= 400 for c in fc for a in c['acts'][:2] if c['id'] == 'terra'
       for z in a['zones']), 'the example: every prologue and act I zone holds 400 players')
ok(WC.missing_bosses(full) == [], 'the example\'s bosses all have a monster file (O966, O1083): %s' % WC.missing_bosses(full))

if FAILS:
    print('%d FAILED' % len(FAILS))
    sys.exit(1)
print('campaign_spec_test: all passed')
