"""items_xml.py (O793): the shared items.xml reader of the map tools. A self-closing item right before a door or a
teleport is not that door or teleport; fromid / toid entries give the whole range; and each of the five tools that read
items.xml (area_import, install_content_areas, audit_map_tiles, audit_hunt_transitions, check_hunt_returns) gives the
same ids on the same file."""
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), 'tools', 'map'))
import items_xml as X  # noqa: E402

fails = 0


def check(cond, what):
    global fails
    if not cond:
        fails += 1
        print('FAIL: ' + what)


# the self-closing items 100, 102, 104 and 120 stand right before a typed entry: the old pattern gave them its type
SAMPLE = '''<?xml version="1.0"?>
<items>
<item id="100" name="rope spot" />
<item id="101" name="gate"><attribute key="type" value="teleport" /></item>
<item id="102" article="a" name="stone" />
<item id="103" name="door">
\t<attribute key="type" value="door" />
</item>
<item id="104" name="plain"/>
<item fromid="110" toid="112" name="gates">
\t<attribute key="type" value="teleport" />
</item>
<item id="120" name="x" />
<item fromid="130" toid="131" name="doors"><attribute key="type" value="door"/></item>
<item id="140" name="plain with a body">
\t<attribute key="weight" value="100" />
</item>
<item id="150" name="levelled door">
\t<attribute key="type" value="door" />
\t<attribute key="levelDoor" value="1000" />
</item>
</items>
'''
TELE = {101, 110, 111, 112}
DOOR = {103, 130, 131, 150}


def write(path, text):
    with open(path, 'w', encoding='latin-1') as f:
        f.write(text)


tmp = tempfile.mkdtemp()
try:
    xml = os.path.join(tmp, 'items.xml')
    write(xml, SAMPLE)
    check(X.teleport_ids(xml) == TELE, 'teleports: %s' % sorted(X.teleport_ids(xml)))
    check(X.door_ids(xml) == DOOR, 'doors: %s' % sorted(X.door_ids(xml)))
    check(X.ids_of_type(xml, 'depot') == set(), 'no depot')
    check(X.teleport_ids(None) == set() and X.teleport_ids(os.path.join(tmp, 'none.xml')) == set(), 'no file: empty')
    # a changed file is read again (the cache is keyed by the file's time and size)
    write(xml, SAMPLE.replace('value="teleport" /></item>', 'value="door" /></item>'))
    check(X.teleport_ids(xml) == {110, 111, 112} and X.door_ids(xml) == DOOR | {101}, 'a changed file is read again')
    write(xml, SAMPLE)

    # ---- every tool gives the same ids
    import numpy as np
    import area_import
    import audit_map_tiles
    import audit_hunt_transitions
    import check_hunt_returns
    import install_content_areas
    import audit_map_synth as S
    check(area_import.xml_teleports(xml) == TELE, 'area_import.xml_teleports: %s' % sorted(area_import.xml_teleports(xml)))
    check(audit_map_tiles.xml_type_ids(xml, 'teleport') == TELE, 'audit_map_tiles teleports: %s'
          % sorted(audit_map_tiles.xml_type_ids(xml, 'teleport')))
    check(audit_map_tiles.xml_type_ids(xml, 'door') == DOOR, 'audit_map_tiles doors: %s'
          % sorted(audit_map_tiles.xml_type_ids(xml, 'door')))
    check(check_hunt_returns.xml_teleport_ids(xml) == TELE, 'check_hunt_returns: %s'
          % sorted(check_hunt_returns.xml_teleport_ids(xml)))

    class DB:
        group = np.zeros(200, np.int64)
    DB.group[50] = audit_hunt_transitions.TELEPORT_GROUP
    got = audit_hunt_transitions.teleport_ids(DB(), xml)
    check(got == TELE | {50}, 'audit_hunt_transitions: otb group 7 and items.xml, ranges too: %s' % sorted(got))
    check(audit_hunt_transitions.teleport_ids(DB(), None) == {50}, 'audit_hunt_transitions without items.xml')

    # install_content_areas.item_kinds: a synthetic items.otb (ground 1, otb teleport 50), then the sample items.xml
    data = os.path.join(tmp, 'data')
    S.write_items(os.path.join(data, 'items'), {1: dict(group=1), 50: dict(group=7), 100: {}, 101: {}, 102: {},
                                                103: {}, 104: {}, 120: {}, 140: {}})
    write(os.path.join(data, 'items', 'items.xml'), SAMPLE)
    grounds, tele = install_content_areas.item_kinds(data, log=lambda *_: None)
    check(grounds == {1} and tele == TELE | {50}, 'install_content_areas.item_kinds: %s %s' % (grounds, sorted(tele)))
finally:
    shutil.rmtree(tmp, ignore_errors=True)

print('items_xml_test: %s' % ('ok' if not fails else '%d FAILED' % fails))
sys.exit(1 if fails else 0)
