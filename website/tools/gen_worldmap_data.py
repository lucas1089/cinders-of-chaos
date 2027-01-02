#!/usr/bin/env python3
"""Generates website/overlay/plugins/chaos/worldmap/worldmap_data.json, the names of the public world map (O1351,
page?plugin=chaos&p=worldmap; website/README.md "World map (O1351)"), from the game's own files:

  - server/tools/areaplan/world/examples/campaign_world.json     the continents, cities, hunts with their level bands, bosses
  - server/data/lib/campaign_place_names_en.csv                  the English name of every place (the spec's names are pt-BR)
  - server/data/monster/boss_names_pt.csv                        the pt-BR names of the bosses
  - client/overlay/modules/game_campaign/campaignview.lua        the English names of the continents (V.CONTINENTS)
  - website/tools/worldmap_source.json                           the only hand-written file: the switch `enabled`, the acts whose
                                                                 bosses are shown, the NPCs and portals worth a marker, their lines

It holds no position: where a place stands depends on the installed world, and server/tools/gen_public_map.py adds that on the
server. The refs (`id`) are the contract between the two: hunt.<zone>, city.<city>, boss.<zone>, portal.<spot>, npc.<slug>.

What is not in this file never reaches a public file. Left out on purpose: the bosses of every act not in `openBossActs` (the
page would spoil the story), the clues and chests of the tales, gathering spots, the gates of the Ashen Chronicle, the seasonal
portals, the copies of the hunts.

  python3 -I website/tools/gen_worldmap_data.py [--check]
"""
import csv
import json
import os
import re
import sys

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(REPO, "website", "overlay", "plugins", "chaos", "worldmap", "worldmap_data.json")
SPEC = "server/tools/areaplan/world/examples/campaign_world.json"
PLACES = "server/data/lib/campaign_place_names_en.csv"
BOSSES = "server/data/monster/boss_names_pt.csv"
VIEW = "client/overlay/modules/game_campaign/campaignview.lua"
PORTALS = "server/data/scripts/chaos/cityportals_config.lua"
SOURCE = "website/tools/worldmap_source.json"
KINDS = ("city", "hunt", "dungeon", "boss", "npc", "portal")


def path(rel):
    return os.path.join(REPO, *rel.split("/"))


def read(rel):
    with open(path(rel), encoding="utf-8") as f:
        return f.read()


def table(rel, key, value):
    with open(path(rel), encoding="utf-8", newline="") as f:
        return {r[key]: r[value] for r in csv.DictReader(f)}


def slug(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def continents_en(text):
    m = re.search(r"V\.CONTINENTS\s*=\s*\{([^}]*)\}", text)
    return dict(re.findall(r"(\w+)\s*=\s*'([^']*)'", m.group(1))) if m else {}


def build(spec, places_en, boss_pt, cont_en, src, portal_spots, npc_exists):
    """-> (data, problems)"""
    problems, places, regions = [], [], []

    def bi(name):
        if name not in places_en:
            problems.append("no English name of %r in %s" % (name, PLACES))
        return {"en": places_en.get(name, name), "pt-BR": name}

    def add(kind, ref, name, line, level=None):
        row = {"id": "%s.%s" % (kind if kind != "dungeon" else "portal", ref), "kind": kind, "name": name, "line": line}
        if level:
            row["level"] = level
        places.append(row)

    open_acts = set(src["openBossActs"])
    acts = [a for c in spec["campaign"]["continents"] for a in c["acts"]]
    for a in sorted(open_acts - {a["id"] for a in acts}):
        problems.append("openBossActs names no act: " + a)
    for cont in spec["campaign"]["continents"]:
        if cont["id"] not in cont_en:
            problems.append("no English name of the continent %s in %s" % (cont["id"], VIEW))
        regions.append({"id": cont["id"], "name": {"en": cont_en.get(cont["id"], cont["name"]), "pt-BR": cont["name"]}})
    for act in acts:
        label = bi(act["name"])
        if act.get("city"):
            add("city", act["city"]["id"], bi(act["city"]["name"]),
                {"en": "Safe city with a temple, shops and a waypoint. %s." % label["en"],
                 "pt-BR": "Cidade segura, com templo, lojas e waypoint. %s." % label["pt-BR"]})
        for z in act["zones"]:
            lo, hi = z["level"]
            name = bi(z["name"])
            add("hunt", z["id"], name, {"en": "Hunt for levels %d to %d. %s." % (lo, hi, label["en"]),
                                        "pt-BR": "Caçada para os níveis %d a %d. %s." % (lo, hi, label["pt-BR"])}, [lo, hi])
            boss = z.get("boss")
            boss = boss.get("name") if isinstance(boss, dict) else boss
            if boss and act["id"] in open_acts:
                if boss not in boss_pt:
                    problems.append("no pt-BR name of the boss %r in %s" % (boss, BOSSES))
                add("boss", z["id"], {"en": boss, "pt-BR": boss_pt.get(boss, boss)},
                    {"en": "Level %d boss. Place: %s." % (hi, name["en"]),
                     "pt-BR": "Chefe de nível %d. Fica em: %s." % (hi, name["pt-BR"])}, [hi, hi])
    for p in src["portals"]:
        if p["spot"] not in portal_spots:
            problems.append("the portal %r is not in %s" % (p["spot"], PORTALS))
        add(p["kind"], p["spot"], p["name"], p["line"])
    for n in src["npcs"]:
        if not npc_exists(n["name"]):
            problems.append("no NPC file for %r in server/data/npc" % n["name"])
        add("npc", slug(n["name"]), {"en": n["name"], "pt-BR": n["name"]}, n["line"])
        places[-1]["npc"] = n["name"]
    seen = set()
    for p in places:
        if p["id"] in seen:
            problems.append("two places with the id " + p["id"])
        seen.add(p["id"])
        if p["kind"] not in KINDS:
            problems.append("%s: unknown kind %r" % (p["id"], p["kind"]))
        for field in ("name", "line"):
            if not all(p[field].get(l) for l in ("en", "pt-BR")):
                problems.append("%s: %s needs en and pt-BR" % (p["id"], field))
    if not isinstance(src.get("enabled"), bool):
        problems.append("`enabled` is true or false")
    places.sort(key=lambda p: KINDS.index(p["kind"]) if p["kind"] in KINDS else 99)
    return {"generatedBy": "website/tools/gen_worldmap_data.py (do not edit by hand)",
            "enabled": src.get("enabled") is True, "regions": regions, "places": places}, problems


def load():
    spots = set(re.findall(r"^\t\t\t(\w+) = \d+, -- ", read(PORTALS), re.M)) | \
        {m for m in re.findall(r'place = "portal\.(\w+)", field = "gate"', read(PORTALS))}
    return build(json.loads(read(SPEC)), table(PLACES, "name", "en"), table(BOSSES, "name", "pt"), continents_en(read(VIEW)),
                 json.loads(read(SOURCE)), spots, lambda n: os.path.isfile(path("server/data/npc/%s.xml" % n)))


def render(data):
    return json.dumps(data, ensure_ascii=False, indent=1) + "\n"


def main(argv):
    data, problems = load()
    for p in problems:
        print("worldmap: " + p, file=sys.stderr)
    if problems:
        return 1
    text = render(data)
    if "--check" in argv:
        have = ""
        if os.path.isfile(OUT):
            with open(OUT, encoding="utf-8") as f:
                have = f.read()
        if have != text:
            print("worldmap: %s is out of date; run python3 -I website/tools/gen_worldmap_data.py" % os.path.relpath(OUT, REPO),
                  file=sys.stderr)
            return 1
        print("worldmap: up to date")
        return 0
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    print("worldmap: wrote %d places" % len(data["places"]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
