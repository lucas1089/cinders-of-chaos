#!/usr/bin/env python3
"""The Slagborer, the Slagborer Queen and Vharzul the Verdant Eye redrawn (O1135): the three move to their outfits 3796-3798 once the
client has pair 124. install_all.py step `monsterredrawlooks`.

usage: python3 -I install_monster_redraw_looks.py DATA_DIR [--dry-run] [--map CSV]

Owner 2026-12-24: "Aprovar os três". Client pair 124 holds the three outfits, the lot 124 of the pair object assembler
(client/tools/sprites/forge_objects.py, art_import/forge_objects/objects.json). server/data/monster/monster_redraw_looks.csv names, for
each, the look its file has and its new look. The repository and base files keep the old look, so a server whose client is on an older
pair draws what it always did. The work is the one of install_monster_donor2_looks.py (its docstring): only when config.lua
chaosClientPair is 124 or more (client_pair.py PAIR_REDRAW), the monster files and the rows of the installed bounty pool, the boss row
of Vharzul too, get the new look; another look in a file stops the step; a second run changes nothing; --dry-run writes nothing.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import client_pair  # noqa: E402
import install_monster_donor2_looks as M  # noqa: E402

MAP = os.path.join(M.MAP_DIR, 'monster_redraw_looks.csv')
STEP = 'monsterredrawlooks'
EARLIER = M.EARLIER + (M.MAP,)


def read_map(path=MAP):
    """[(monster, old look, new look)]"""
    return M.read_map(path)


def main(argv=None):
    return M.main(argv, path=MAP, need=client_pair.PAIR_REDRAW, step=STEP, before=EARLIER, doc=__doc__)


if __name__ == '__main__':
    sys.exit(main())
