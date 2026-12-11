"""The effects and missiles of the new spells of the Templar line (O982 lot 7, docs/NOVAS_MAGIAS.md 9): Templar, Inquisitor, Sentinel.
Drawn by client/tools/sprites/gen_new_spell_fx.py (read its text for the row fields and the recipes). This line's blocks: effects
9693-9756, missiles 412-419; the rows take them in order, effects and missiles apart. Names nsf_templar_<word>. After a change:
python3 -I gen_new_spell_fx.py table Templar, then ids, then check.

A row, for example:
    {'name': 'nsf_templar_example', 'kind': 'effect', 'recipe': 'burst', 'element': 'fire', 'w': 2, 'h': 2, 'phases': 8,
     'ms': 100, 'seed': 1, 'dx': 0, 'dy': 0, 'size': 0.8, 'note': 'what it shows, in words'},
"""
LINE = 'Templar'
ROWS = [
]
