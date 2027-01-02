#!/usr/bin/env python3
"""python3 -I website/tools/gen_worldmap_data_test.py: the names of the public world map (gen_worldmap_data.py, O1351): what is listed, what
is left out, the faults that stop it, and the real repository files."""
import copy
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_worldmap_data as g  # noqa: E402

failed = 0


def check(ok, what):
    global failed
    if not ok:
        failed += 1
        print("FAIL: " + what)


bi = {"en": "x", "pt-BR": "y"}
SPEC = {"campaign": {"continents": [{"id": "land", "name": "Terra", "acts": [
    {"id": "a1", "name": "Ato I", "city": {"id": "vila", "name": "Vila"}, "zones": [
        {"id": "mata", "name": "Mata", "level": [1, 9], "boss": "First"}]},
    {"id": "a2", "name": "Ato II", "zones": [{"id": "trono", "name": "Trono", "level": [10, 20], "boss": {"name": "Last"}}]}]}]}}
EN = {"Vila": "Village", "Mata": "Woods", "Trono": "Throne", "Ato I": "Act I", "Ato II": "Act II"}
SRC = {"enabled": True, "openBossActs": ["a1"], "npcs": [{"name": "Old Ann", "line": bi}],
       "portals": [{"spot": "raid", "kind": "dungeon", "name": bi, "line": bi}]}


def run(spec=SPEC, en=EN, boss={"First": "Primeiro"}, cont={"land": "Land"}, src=SRC, spots=("raid",), npc=lambda n: True):
    return g.build(spec, en, boss, cont, src, spots, npc)


d, bad = run()
check(not bad, "a good world has no fault: %r" % bad)
by = {p["id"]: p for p in d["places"]}
check(list(by) == ["city.vila", "hunt.mata", "hunt.trono", "portal.raid", "boss.mata", "npc.old-ann"], "the places, by kind: %r" % list(by))
check(by["hunt.mata"]["level"] == [1, 9] and by["hunt.mata"]["line"]["en"] == "Hunt for levels 1 to 9. Act I.", "a hunt has its level band")
check(by["boss.mata"]["name"] == {"en": "First", "pt-BR": "Primeiro"} and by["boss.mata"]["line"]["en"] == "Level 9 boss. Place: Woods.", "an open boss")
check("Last" not in g.render(d), "a later boss is in no text")
check(d["regions"] == [{"id": "land", "name": {"en": "Land", "pt-BR": "Terra"}}], "the regions")
for what, kw in (("no English name", {"en": {k: v for k, v in EN.items() if k != "Trono"}}), ("no pt-BR name", {"boss": {}}),
                 ("English name of the continent", {"cont": {}}), ("the portal", {"spots": ()}), ("no NPC file", {"npc": lambda n: False}),
                 ("openBossActs", {"src": dict(SRC, openBossActs=["zz"])}), ("enabled", {"src": dict(SRC, enabled="yes")}),
                 ("two places", {"src": dict(SRC, npcs=SRC["npcs"] * 2)}),
                 ("needs en and pt-BR", {"src": dict(SRC, npcs=[{"name": "Old Ann", "line": {"en": "x"}}])})):
    _, p = run(**kw)
    check(any(what in x for x in p), "a fault is named: %s (%r)" % (what, p))
off, bad = run(src=dict(copy.deepcopy(SRC), enabled=False))
check(off["enabled"] is False and not bad, "the switch goes to the page")

real, bad = g.load()
check(not bad, "the repository: %r" % bad)
with open(g.OUT, encoding="utf-8") as f:
    text = f.read()
check(text == g.render(real), "the committed file is up to date")
check([p["name"]["en"] for p in real["places"] if p["kind"] == "boss"] == ["The Well Ghoul", "Grael"], "the bosses of the opening only")
for name in ("Velkara", "Ithrael", "Malchior", "Thraxas", "Caelith", "Vharzul", "Orvhast", "Serravine", "Threnmaw", "Noctivar"):
    check(name not in text, name + " is not on the public map")
for word in ("harvest", "chronicle", "tale.", "gather.", "\u2014", "missão"):
    check(word not in text, "%r is not in the file" % word)

print("gen_worldmap_data_test: %s" % ("%d FAILED" % failed if failed else "OK"))
sys.exit(1 if failed else 0)
