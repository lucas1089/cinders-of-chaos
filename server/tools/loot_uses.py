"""The description of the flasks and keys that do something (O1104): read from brews_config.lua and vaultkeys_config.lua, so the text on
the item is the number the script uses. The pt-BR of each sentence is in i18n_strings.lua (itemdesc_i18n_core.lua swaps it). Used by
install_loot_icons.py and install_loot_icons2.py; tests/brews_test.lua holds the sentences to their translation."""
import os
import re

SCRIPTS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data', 'scripts', 'chaos')


def _read(name):
    with open(os.path.join(SCRIPTS, name), encoding='utf-8') as f:
        return re.sub(r'(?m)^\s*--.*$', '', f.read())


def _ints(text):
    return [int(x) for x in re.findall(r'\d+', text)]


def uses():
    """server id -> description"""
    out = {}
    t = _read('brews_config.lua')
    minutes = int(re.search(r'minutes = (\d+)', t).group(1))
    grades = [tuple(map(int, g)) for g in re.findall(r'\{level = (\d+), refill = (\d+), empty = (\d+)\}', t)]
    for ids, bonus, text in re.findall(r'ids = \{([^}]*)\}, bonus = \{([^}]*)\}.*?text = "([^"]+)"', t, re.S):
        for sid, b, (level, _gold, _empty) in zip(_ints(ids), _ints(bonus), grades):
            out[sid] = 'Drink it: %s for %d minutes. One brew works at a time. (Requires level %d.)' % (text % b, minutes, level)
    for _level, gold, sid in grades:
        out[sid] = 'Use it to fill it with a random brew for %d gold.' % gold
    for sid, text in re.findall(r'\{id = (\d+), level.*?text = "([^"]+)"\}', _read('vaultkeys_config.lua')):
        out[int(sid)] = 'Use it beside an unsealed cursed chest. It adds %s.' % text
    return out
