#!/usr/bin/env python3
"""python3 -I patch_saelith_star_test.py : the star's level and attack on synthetic files, twice, dry run, the base's own entries."""
import contextlib
import io
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import patch_saelith_star as P  # noqa: E402

FILES = {'items/items.xml': '<items>\n\t<item id="25525" name="a" />\n\t<item id="25526" article="a" name="throwing star of Saelith">\n'
                            '\t\t<attribute key="attack" value="250" />\n\t</item>\n\t<item id="25527" name="b">\n'
                            '\t\t<attribute key="attack" value="9" />\n\t</item>\n</items>\n',
         'movements/movements.xml': '<movements>\n</movements>\n', 'weapons/weapons.xml': '<weapons>\n</weapons>\n'}


def read(d):
    return {k: open(os.path.join(d, k)).read() for k in FILES}


def run(*a):
    with contextlib.redirect_stdout(io.StringIO()) as out:
        return P.main(list(a)), out.getvalue()


with tempfile.TemporaryDirectory() as d:
    for k, v in FILES.items():
        os.makedirs(os.path.dirname(os.path.join(d, k)), exist_ok=True)
        open(os.path.join(d, k), 'w').write(v)
    assert run(d, '--dry-run')[0] == 0 and read(d) == FILES
    assert run(d)[0] == 0
    one = read(d)
    assert 'value="165"' in one['items/items.xml'] and 'value="9"' in one['items/items.xml'] and '250' not in one['items/items.xml']
    assert 'itemid="25526" slot="hand" level="2400"' in one['movements/movements.xml']
    assert '<distance id="25526" level="2400"' in one['weapons/weapons.xml']
    assert run(d)[0] == 0 and read(d) == one, 'a second run changes nothing'
    base = {'movements/movements.xml': '<movements>\n\t<movevent event="DeEquip" itemid="25526" slot="hand" />\n'
                                       '\t<movevent event="Equip" itemid="25526" slot="hand" function="onEquipItem" />\n</movements>\n',
            'weapons/weapons.xml': '<weapons>\n\t<distance id="25526" level="1" breakchance="6"></distance>\n</weapons>\n'}
    for k, v in base.items():
        open(os.path.join(d, k), 'w').write(v)
    assert run(d)[0] == 0
    two = read(d)
    assert two['movements/movements.xml'] == base['movements/movements.xml'].replace('"onEquipItem"', '"onEquipItem" level="2400"')
    assert two['weapons/weapons.xml'] == base['weapons/weapons.xml'].replace('level="1"', 'level="2400"')
    assert run(d)[0] == 0 and read(d) == two, 'the base entries, a second run changes nothing'
print('patch_saelith_star tests: ok')
