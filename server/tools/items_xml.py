"""The one items.xml reader of the map tools (O793): the item ids of a given type (door, teleport).

An entry with a body is `<item id=".." ...> ... </item>` (or fromid / toid for a range); its type is an
`<attribute key="type" value=".."/>` in the body. A self-closing `<item id=".." ... />` has no body: it must not be
read as the start of an entry, or the body of the NEXT item (a door, a teleport) lands on its id. O791 fixed this in
area_import.py; install_content_areas.py, audit_map_tiles.py, audit_hunt_transitions.py and check_hunt_returns.py read
the same way now. Python 3 standard library only.
"""
import os
import re

# an entry with a body: the tag is not closed by "/>" (lookbehind), then everything up to the first </item>
ENTRY = re.compile(r'<item\b([^>]*?)(?<!/)>(.*?)</item>', re.S)
ATTR = re.compile(r'(\w+)="([^"]*)"')

_cache = {}


def _text(path):
    st = os.stat(path)
    key = (os.path.abspath(path), st.st_mtime_ns, st.st_size)
    if key not in _cache:
        _cache.clear()
        with open(path, encoding='latin-1') as f:
            _cache[key] = f.read()
    return _cache[key]


def ids_of_type(path, type_name):
    """set of the item ids whose items.xml entry has type = type_name; a fromid / toid entry gives the whole range.
    An empty set when path is None or not a file."""
    out = set()
    if not path or not os.path.isfile(path):
        return out
    want = re.compile(r'key="type"\s+value="%s"' % re.escape(type_name))
    for m in ENTRY.finditer(_text(path)):
        if not want.search(m.group(2)):
            continue
        a = dict(ATTR.findall(m.group(1)))
        try:
            if 'id' in a:
                out.add(int(a['id']))
            elif 'fromid' in a and 'toid' in a:
                out.update(range(int(a['fromid']), int(a['toid']) + 1))
        except ValueError:
            continue
    return out


def teleport_ids(path):
    return ids_of_type(path, 'teleport')


def door_ids(path):
    return ids_of_type(path, 'door')
