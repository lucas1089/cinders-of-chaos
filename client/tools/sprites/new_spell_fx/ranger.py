"""The effects and missiles of the new spells of the Ranger line (O982 lot 2, docs/NOVAS_MAGIAS.md 9): Ranger, Deadeye, Beastmaster.
Drawn by client/tools/sprites/gen_new_spell_fx.py (read its text for the row fields and the recipes). This line's blocks: effects
9373-9436, missiles 372-379; the rows take them in order, effects and missiles apart. Names nsf_ranger_<word>. After a change:
python3 -I gen_new_spell_fx.py table Ranger, then ids, then check.

A row, for example:
    {'name': 'nsf_ranger_example', 'kind': 'effect', 'recipe': 'burst', 'element': 'energy', 'w': 2, 'h': 2, 'phases': 8,
     'ms': 100, 'seed': 1, 'dx': 0, 'dy': 0, 'size': 0.8, 'note': 'what it shows, in words'},
"""
LINE = 'Ranger'
ROWS = [
]
