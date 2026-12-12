"""The effects and missiles of the new spells of the Warrior line (O982 lot 1, docs/NOVAS_MAGIAS.md 9): Warrior, Juggernaut, Berserker.
Drawn by client/tools/sprites/gen_new_spell_fx.py (read its text for the row fields and the recipes). This line's blocks: effects
9309-9372, missiles 364-371; the rows take them in order, effects and missiles apart. Names nsf_warrior_<word>. After a change:
python3 -I gen_new_spell_fx.py table Warrior, then ids, then check.

A row, for example:
    {'name': 'nsf_warrior_example', 'kind': 'effect', 'recipe': 'burst', 'element': 'physical', 'w': 2, 'h': 2, 'phases': 8,
     'ms': 100, 'seed': 1, 'dx': 0, 'dy': 0, 'size': 0.8, 'note': 'what it shows, in words'},
"""
LINE = 'Warrior'
ROWS = [
]
