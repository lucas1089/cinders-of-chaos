"""The effects and missiles of the new spells of the Monk line (O982 lot 6, docs/NOVAS_MAGIAS.md 9): Monk, Shadowfist, Iron Sage.
Drawn by client/tools/sprites/gen_new_spell_fx.py (read its text for the row fields and the recipes). This line's blocks: effects
9629-9692, missiles 404-411; the rows take them in order, effects and missiles apart. Names nsf_monk_<word>. After a change:
python3 -I gen_new_spell_fx.py table Monk, then ids, then check.

A row, for example:
    {'name': 'nsf_monk_example', 'kind': 'effect', 'recipe': 'burst', 'element': 'physical', 'w': 2, 'h': 2, 'phases': 8,
     'ms': 100, 'seed': 1, 'dx': 0, 'dy': 0, 'size': 0.8, 'note': 'what it shows, in words'},
"""
LINE = 'Monk'
ROWS = [
]
