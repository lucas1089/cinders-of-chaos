#!/usr/bin/env python3
"""Tests of tools/gen_bounty_pool.py on a synthetic data folder (no base server needed):
python3 -I server/tools/gen_bounty_pool_test.py
O1046: a type registered under one name whose file shows the name of another type ("Demon (Goblin)", demon_(goblin).xml, named
"Demon") stays out of the pool; its line would land on that other type."""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_bounty_pool as G  # noqa: E402

fails = 0


def check(cond, what):
    global fails
    if not cond:
        fails += 1
        print("FAIL " + what)


def monster(name, exp, hp):
    return ('<?xml version="1.0"?>\n<monster name="%s" experience="%d">\n\t<health now="%d" max="%d" />\n'
            '\t<look type="35" />\n\t<flags>\n\t\t<flag attackable="1" />\n\t\t<flag hostile="1" />\n\t</flags>\n</monster>\n'
            % (name, exp, hp, hp))


with tempfile.TemporaryDirectory() as tmp:
    mdir = os.path.join(tmp, "monster", "monsters")
    os.makedirs(mdir)
    files = {"demon.xml": monster("Demon", 6000, 8200), "demon_(goblin).xml": monster("Demon", 25, 50),
             "nomad.xml": monster("Nomad", 60, 160), "nomad_blue.xml": monster("Nomad", 60, 160),
             "troll.xml": monster("Troll", 20, 50)}
    for f, text in files.items():
        with open(os.path.join(mdir, f), "w", encoding="utf-8") as fh:
            fh.write(text)
    with open(os.path.join(tmp, "monster", "monsters.xml"), "w", encoding="utf-8") as fh:
        fh.write('<monsters>\n\t<monster name="Demon (Goblin)" file="monsters/demon_(goblin).xml" />\n'
                 '\t<monster name="Demon" file="monsters/demon.xml" />\n'
                 '\t<monster name="Nomad (Blue)" file="monsters/nomad_blue.xml" />\n'
                 '\t<monster name="Troll" file="monsters/troll.xml" />\n</monsters>\n')
    spawn = os.path.join(tmp, "spawn.xml")
    with open(spawn, "w", encoding="utf-8") as fh:
        fh.write("<spawns>\n" + "".join('<monster name="%s" x="0" y="0" z="7" spawntime="60" />\n' % n
                                         for n in ["Demon"] * 8 + ["Demon (Goblin)"] * 8 + ["Nomad (Blue)"] * 8
                                         + ["Troll"] * 8) + "</spawns>\n")
    hunt, bosses, rows = G.build(tmp, spawn)
    names = [e["name"] for e in hunt]
    check(names.count("Demon") == 1, "one Demon line %s" % names)
    demon = [e for e in hunt if e["name"] == "Demon"]
    check(demon and demon[0]["exp"] == 6000, "the Demon line is the type the engine has under that name %s" % demon)
    why = [r[-1] for r in rows if r[1] == G.estimate_level({"minLevel": 0, "maxLevel": 0, "exp": 25, "health": 50})
           and r[0] == "Demon"]
    check(why and why[0].startswith("shows the name of the type Demon (registered as Demon (Goblin))"), "the reason %s" % why)
    # a variant whose shown name no registered type has keeps its line, under that shown name
    check("Nomad" in names and "Troll" in names, "variants without a namesake stay %s" % names)

if fails:
    print("%d failed" % fails)
    sys.exit(1)
print("gen_bounty_pool ok")
