"""The effects and missiles of the new spells of the Thief line (O982 lot 4, docs/NOVAS_MAGIAS.md 9): Thief, Ninja, Samurai.
Drawn by client/tools/sprites/gen_new_spell_fx.py (read its text for the row fields and the recipes). This line's blocks: effects
9501-9564, missiles 388-395; the rows take them in order, effects and missiles apart. Names nsf_thief_<word>. After a change:
python3 -I gen_new_spell_fx.py table Thief, then ids, then check.

A row, for example:
    {'name': 'nsf_thief_example', 'kind': 'effect', 'recipe': 'burst', 'element': 'death', 'w': 2, 'h': 2, 'phases': 8,
     'ms': 100, 'seed': 1, 'dx': 0, 'dy': 0, 'size': 0.8, 'note': 'what it shows, in words'},
"""
LINE = 'Thief'
ROWS = [
]
