#!/usr/bin/env python3
"""Boss mechanics, seasons and events of the server, for the Forge map editor (O1068): reads the server's own Lua configs with luajit or
lua5.3 and writes tools/forge/data/mechanics.json (and boss_shape_vectors.json, the server's
own answers the editor's shapes are tested against), so the editor needs no Lua on the owner's computer.

Usage: python3 -I tools/forge/gen_mechanics.py [--check]"""
from __future__ import annotations

import csv
import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List

FORGE = Path(__file__).resolve().parent
REPO = FORGE.parent.parent
OUT = FORGE / "data" / "mechanics.json"
VECTORS = FORGE / "data" / "boss_shape_vectors.json"

DUMP = r"""
local P = "data/scripts/chaos/"
local function esc(s) return (s:gsub('[%c"\\]', function(c) return string.format("\\u%04x", c:byte()) end)) end
local function num(v) if v == math.floor(v) and math.abs(v) < 2 ^ 53 then return string.format("%d", v) end return string.format("%.6g", v) end
local function json(v, deep)
  local t = type(v)
  if t == "number" then return num(v) elseif t == "boolean" then return tostring(v) elseif t == "string" then return '"' .. esc(v) .. '"' end
  if t ~= "table" or deep > 9 then return "null" end
  local out, n = {}, 0
  for _ in pairs(v) do n = n + 1 end
  if n == #v then for _, q in ipairs(v) do out[#out + 1] = json(q, deep + 1) end return "[" .. table.concat(out, ",") .. "]" end
  local keys = {}
  for k in pairs(v) do keys[#keys + 1] = k end
  table.sort(keys, function(a, b) return tostring(a) < tostring(b) end)
  for _, k in ipairs(keys) do if type(v[k]) ~= "function" then out[#out + 1] = '"' .. esc(tostring(k)) .. '":' .. json(v[k], deep + 1) end end
  return "{" .. table.concat(out, ",") .. "}"
end
local out = {}
for name in ("boss_mechanics bosslair campaign_bosses invasion minievents rift altar season season_powers xmas_decor harvest_event carnaval "
  .. "easter_event aniversario pinnacle pocketboss treasure_goblin cursedchest"):gmatch("%S+") do
  local ok, got = pcall(dofile, P .. name .. "_config.lua")
  if ok and type(got) == "table" then out[name] = got else io.stderr:write("skipped " .. name .. ": " .. tostring(got) .. "\n") end
end
dofile("data/lib/chaos_speed.lua")
dofile(P .. "boss_mechanics_core.lua")
local G = ChaosBossMechCore
out.steps = {}
for lv = 0, 2500, 50 do local a = G.stepCosts({refLevel = math.max(8, lv)}); out.steps[#out.steps + 1] = a end
-- the marks of every attack of every boss in a 19 x 17 room with a rock in it
local seed = 11
local function rand(a, b) if not b then a, b = 1, a end seed = (seed * 1103515 + 12345) % 2147483647 return a + seed % (b - a + 1) end
local list = {}
for y = 1, 17 do for x = 1, 19 do if not (x > 12 and x < 15 and y > 11 and y < 14) then list[#list + 1] = {x = x, y = y, z = 7} end end end
local names = {}
for k in pairs(out.boss_mechanics.profiles) do names[#names + 1] = k end
table.sort(names)
out.vectors = {}
for _, k in ipairs(names) do
  local p = out.boss_mechanics.profiles[k]
  for i, t in ipairs(p.telegraphs or {}) do
    local boss, players = {x = 9 + i % 3, y = 8 + i % 2, z = 7}, {}
    for n = 1, 4 do players[n] = list[rand(1, #list)] end
    local from, marks = seed, {}
    local got = G.shape(G.scaleShape(t, p.size), {list = list, boss = boss, size = p.size, target = players[1], players = players, rand = rand})
    for _, q in ipairs(got) do marks[#marks + 1] = (q.y - 1) * 19 + q.x - 1 end
    local flat = {}
    for n = 1, 4 do flat[#flat + 1] = players[n].x flat[#flat + 1] = players[n].y end
    out.vectors[#out.vectors + 1] = {boss = k, i = i - 1, seed = from, at = {boss.x, boss.y}, players = flat, marks = marks,
      warn = G.warnMs(t, p.difficulty, out.boss_mechanics.fair)}
  end
end
print(json(out, 0))
"""


def lua(script: str) -> str:
    exe = shutil.which("luajit") or shutil.which("lua5.3")
    if not exe:
        raise SystemExit("gen_mechanics.py needs luajit or lua5.3")
    r = subprocess.run([exe, "-"], input=script, capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=REPO / "server", timeout=60)
    if r.returncode:
        raise SystemExit(r.stderr)
    if r.stderr:
        print(r.stderr.strip(), file=sys.stderr)
    return r.stdout


def pick(row: Dict[str, Any], names: str) -> Dict[str, Any]:
    return {k: row[k] for k in names.split() if row.get(k) not in (None, [], {})}


SHAPE = ("key label kind radius length spread inner outer halfWidth count perPlayer maxCount onPlayers stepMs bounce followMs warnMs safe at share element "
         "phases fixedSize below every")
TIMED = ("key label kind channelMs hideMs radius total min missShare every below share pillars totemName totemHealth groupOnly phases element")


def build(raw: Dict[str, Any]) -> Dict[str, Any]:
    bm = raw["boss_mechanics"]
    where: Dict[str, Dict[str, Any]] = {}
    for q in raw["bosslair"]["lairs"]:
        where[q["monster"].lower()] = {"from": "covil", "level": q["healthLevel"], "minLevel": q["minLevel"], "respawn": q["respawn"], "place": q["name"], "name": q["monster"]}
    for q in raw["campaign_bosses"]["bosses"]:
        where[q["name"].lower()] = {"from": "campanha", "level": q["level"], "place": q["zone"], "name": q["name"]}
    with (REPO / "server/data/monster/boss_names_pt.csv").open(encoding="utf-8", newline="") as fh:
        pt = {r["name"].lower(): (r["name"], r["pt"]) for r in csv.DictReader(fh)}
    bosses: List[Dict[str, Any]] = []
    for key, p in sorted(bm["profiles"].items()):
        fair = {**bm["fair"], **(p.get("fair") or {})}
        b = {"key": key, "label": p.get("label", key), "size": p.get("size", 1), "radius": p.get("radius", 8), "difficulty": p.get("difficulty", 0),
             "every": p.get("every", 10000), "refLevel": fair.get("refLevel", 300), "reactionMs": fair.get("reactionMs", 500), **pick(p, "element")}
        b["telegraphs"] = [pick(t, SHAPE) for t in p.get("telegraphs") or []]
        b["timed"] = [pick(t, TIMED) for t in p.get("timed") or []]
        b["adds"] = [pick(t, "at mode name count perPlayer health reduce perAdd") for t in p.get("adds") or []]
        b["phases"] = [pick(t, "at element") for t in p.get("phases") or []]
        b.update(pick(p, "softEnrage debuff"))
        b["ref"] = pick(p.get("ref") or {}, "health players solo limit")
        b.update(where.get(key, {}))
        if key in pt:
            b["name"], b["pt"] = pt[key]
        bosses.append(b)
    inv, mini, rift, altar, season = raw["invasion"], raw["minievents"], raw["rift"], raw["altar"], raw["season"]
    s1 = season["seasons"][0]
    powers = raw["season_powers"]["seasons"]
    rows = powers[0] if isinstance(powers, list) else powers["1"]
    xmas, harvest = raw["xmas_decor"], raw["harvest_event"]
    return {
        "v": 1,
        "fair": {**bm["fair"], "minWarnMs": 1500, "maxWarnMs": 3000, "steps": raw["steps"]},
        "bosses": bosses,
        "factions": {k: {"name": f["name"], "color": f.get("color"), "monsters": [[m["name"], m["level"]] for m in f["monsters"]],
                         "bosses": [[m["name"], m["level"], m.get("rename") or m["name"]] for m in f.get("bosses") or []]} for k, f in inv["factions"].items()},
        "invasion": {"waves": inv["waves"], "timeLimitMinutes": inv["timeLimitMinutes"], "templeRadius": inv["templeRadius"], "minLevel": inv["minLevel"]},
        "minievents": {"kinds": {k: pick(v, "name minutes text minLevel") for k, v in mini["kinds"].items()}, "slots": mini["slots"], "huntBands": mini["huntBands"]},
        "rift": {"families": sorted((rift["looks"]["families"]))},
        "altar": {"enabled": altar["enabled"], "spawn": altar["spawn"], "offer": altar["offer"]},
        "season": {"name": s1["name"], "days": s1["lengthDays"], "mechanic": s1.get("mechanic"), "modifier": s1["modifier"],
                   "powers": [pick(q, "key kind target bonus name name_pt text text_pt") for q in rows],
                   "modes": [pick(q, "key name warning") for q in season["modes"]["list"]]},
        "windows": {"xmas": xmas["window"], "harvest": harvest["window"], "carnaval": raw["carnaval"]["window"], "easter": raw["easter_event"]["window"],
                    "anniversary": {"days": raw["aniversario"]["days"]}},
        "harvestBoss": pick(harvest["boss"], "name phases"),
        "easterBoss": pick(raw["easter_event"].get("ancestral") or {}, "name"),
        "cursedChest": pick(raw["cursedchest"]["event"], "joinRadius leaveRadius totalSec aliveCap hordeTimerSec"),
    }


def texts() -> Dict[Path, str]:
    raw = json.loads(lua(DUMP))
    vectors = raw.pop("vectors")

    def write(v: Any) -> str:
        return json.dumps(v, ensure_ascii=False, separators=(",", ":"), sort_keys=True) + "\n"
    return {OUT: write(build(raw)), VECTORS: write(vectors)}


def main() -> int:
    bad = 0
    for path, want in texts().items():
        if "--check" not in sys.argv[1:]:
            path.write_text(want, encoding="utf-8")
            print(f"{path}: {len(want) // 1024} KB")
        elif not path.is_file() or path.read_text(encoding="utf-8") != want:
            print(f"{path.name} is stale: run python3 -I tools/forge/gen_mechanics.py")
            bad = 1
        else:
            print(f"{path.name}: OK")
    return bad


if __name__ == "__main__":
    raise SystemExit(main())
