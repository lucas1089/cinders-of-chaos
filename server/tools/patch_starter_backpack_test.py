#!/usr/bin/env python3
"""Tests for server/tools/patch_starter_backpack.py."""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import patch_starter_backpack as P  # noqa: E402

SAMPLE = """<?xml version="1.0" encoding="UTF-8"?>
<items>
\t<item id="1988" article="a" name="backpack">
\t\t<attribute key="weight" value="1800" />
\t\t<attribute key="containerSize" value="20" />
\t\t<attribute key="slotType" value="backpack" />
\t</item>
\t<item id="1998" article="a" name="green backpack">
\t\t<attribute key="containerSize" value="20" />
\t</item>
</items>
"""


def run():
    with open(P.CONFIG, encoding='utf-8') as f:
        bid, slots = P.read_config(f.read())
    assert bid == 1988, bid
    assert slots == 50, slots

    out, changed = P.patch_text(SAMPLE, 1988, 50)
    assert changed is True
    assert '<item id="1988" article="a" name="backpack">' in out
    assert '<attribute key="containerSize" value="50" />' in out
    assert '<attribute key="weight" value="1800" />' in out
    assert '<attribute key="slotType" value="backpack" />' in out
    # other backpacks untouched
    assert '<item id="1998" article="a" name="green backpack">\n\t\t<attribute key="containerSize" value="20" />' in out

    # idempotent
    out2, changed2 = P.patch_text(out, 1988, 50)
    assert changed2 is False and out2 == out

    # inserts containerSize when absent
    bare = '<items>\n\t<item id="1988" name="backpack">\n\t\t<attribute key="weight" value="1800" />\n\t</item>\n</items>\n'
    out3, changed3 = P.patch_text(bare, 1988, 50)
    assert changed3 is True and '<attribute key="containerSize" value="50" />' in out3

    # CLI check / dry-run / apply / idempotency
    with tempfile.TemporaryDirectory() as tmp:
        items_dir = os.path.join(tmp, 'items')
        os.makedirs(items_dir)
        xml = os.path.join(items_dir, 'items.xml')
        with open(xml, 'w', encoding='utf-8') as f:
            f.write(SAMPLE)
        assert P.main([tmp, '--check']) == 1
        assert P.main([tmp, '--dry-run']) == 0
        with open(xml, encoding='utf-8') as f:
            assert 'value="20"' in f.read()
        assert P.main([tmp]) == 0
        assert P.main([tmp, '--check']) == 0
        assert P.main([tmp]) == 0
    print('patch_starter_backpack_test OK')


if __name__ == '__main__':
    run()
