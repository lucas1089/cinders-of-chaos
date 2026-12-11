"""The effects and missiles of the new spells of the Mystic line (O982 lot 3, docs/NOVAS_MAGIAS.md 9): Mystic, Elementalist, Illusionist.
Drawn by client/tools/sprites/gen_new_spell_fx.py (read its text for the row fields and the recipes). This line's blocks: effects
9437-9500, missiles 380-387; the rows take them in order, effects and missiles apart. Names nsf_mystic_<word>. After a change:
python3 -I gen_new_spell_fx.py table Mystic, then ids, then check.

A row, for example:
    {'name': 'nsf_mystic_example', 'kind': 'effect', 'recipe': 'burst', 'element': 'ice', 'w': 2, 'h': 2, 'phases': 8,
     'ms': 100, 'seed': 1, 'dx': 0, 'dy': 0, 'size': 0.8, 'note': 'what it shows, in words'},
"""
LINE = 'Mystic'
ROWS = [
]
