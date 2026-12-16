#!/usr/bin/env python3
"""Every NPC a quest mark can name stands in an NPC file, and every quest system that marks NPCs is known (O1031).

The marks over NPC heads (poi.lua action npcmarks of opcode 153, O415 / O1031) name NPCs by name. The names come from
the quest configs, never from a hand list: the tale giver and the NPC of every talk step (tales_config.lua), the spell
quest giver (spellquest_config.lua), the ascension giver (ascension_quest_config.lua) and the main quest keeper
(mainquest_config.lua boss.keeper). Each must be the name of an NPC file in server/data/npc/ (<npc name="...">), so a
renamed or removed NPC does not leave a mark nobody can see. The campaign act quests (campaign.lua) name the `quest`
NPC of each city of the generated world: those NPCs are written with the world (world_campaign.py), not here; this check
only holds that `quest` is one of the campaign's NPC kinds.

Also: every server Lua file that registers a mark source (`ChaosPoi.markSources.NAME =`) is one of SOURCES, and every
one of SOURCES registers, so a new quest system that gives quests through NPCs is named here with its configs.

Run from the repository root: python3 -I tools/ci/check_quest_npcs.py (needs luajit or lua5.3)."""
import os
import re
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SERVER = os.path.join(ROOT, 'server')

# mark source name -> the file that registers it
SOURCES = {
    'tales': 'tales.lua',
    'spellquest': 'spellquest.lua',
    'ascension': 'ascension_quest.lua',
    'mainquest': 'mainquest.lua',
    'campaign': 'campaign.lua',
}

DUMP = r'''
local function cfg(f)
  local ok, t = pcall(dofile, "data/scripts/chaos/" .. f)
  if not ok or type(t) ~= "table" then
    io.write("ERROR\t" .. f .. "\t" .. tostring(t) .. "\n")
    return {}
  end
  return t
end
local function out(src, name)
  io.write("NPC\t" .. src .. "\t" .. tostring(name) .. "\n")
end
local t = cfg("tales_config.lua")
out("tales giver", (t.npc or {}).name)
for _, tale in ipairs(t.tales or {}) do
  for i, s in ipairs(tale.steps or {}) do
    if s.kind == "talk" then out("tales " .. tostring(tale.key) .. " step " .. i, s.npc) end
  end
end
out("spellquest giver", (cfg("spellquest_config.lua").npc or {}).name)
out("ascension giver", (cfg("ascension_quest_config.lua").npc or {}).name)
out("mainquest keeper", (cfg("mainquest_config.lua").boss or {}).keeper)
local kinds = ((cfg("campaign_config.lua").npcs) or {}).kinds or {}
local has = false
for _, k in ipairs(kinds) do if k == "quest" then has = true end end
io.write("CAMPAIGN\t" .. (has and "quest" or "none") .. "\n")
'''

NAME_RE = re.compile(r'<npc\b[^>]*\bname\s*=\s*"([^"]+)"', re.I)
SOURCE_RE = re.compile(r'^\s*ChaosPoi\.markSources\.(\w+)\s*=', re.M)


def npc_names(npc_dir):
    names = set()
    for f in sorted(os.listdir(npc_dir)):
        if f.lower().endswith('.xml'):
            with open(os.path.join(npc_dir, f), encoding='utf-8') as fh:
                m = NAME_RE.search(fh.read())
            if m:
                names.add(m.group(1).lower())
    return names


def registered(script_dir):
    """mark source name -> files that register it"""
    out = {}
    for base, _, files in os.walk(script_dir):
        for f in sorted(files):
            if f.endswith('.lua'):
                with open(os.path.join(base, f), encoding='utf-8') as fh:
                    for name in SOURCE_RE.findall(fh.read()):
                        out.setdefault(name, []).append(f)
    return out


def lua():
    for exe in ('luajit', 'lua5.3', 'lua'):
        if shutil.which(exe):
            return exe
    return None


def dump(server_dir):
    exe = lua()
    if not exe:
        return None, ['no luajit or lua5.3 on PATH']
    r = subprocess.run([exe, '-'], input=DUMP, cwd=server_dir, capture_output=True, text=True)
    if r.returncode != 0:
        return None, ['the config dump failed: ' + r.stderr.strip()]
    rows, errors = [], []
    for line in r.stdout.splitlines():
        parts = line.split('\t')
        if parts[0] == 'NPC' and len(parts) == 3:
            rows.append((parts[1], parts[2]))
        elif parts[0] == 'CAMPAIGN':
            rows.append(('campaign kinds', parts[1]))
        elif parts[0] == 'ERROR':
            errors.append('cannot read ' + parts[1] + ': ' + parts[2])
    return rows, errors


def problems(rows, names, sources):
    out = []
    for src, name in rows:
        if src == 'campaign kinds':
            if name != 'quest':
                out.append('campaign_config.lua npcs.kinds has no "quest": the act quests have no giver to mark')
            continue
        if name in ('nil', ''):
            out.append(src + ': no NPC named')
        elif name.lower() not in names:
            out.append(src + ': NPC "' + name + '" has no file in server/data/npc/')
    for name, files in sorted(sources.items()):
        if name not in SOURCES:
            out.append('mark source "' + name + '" (' + ', '.join(files) + ') is not in SOURCES of this check: name it '
                       'and the configs its NPCs come from')
        elif SOURCES[name] not in files:
            out.append('mark source "' + name + '" registered by ' + ', '.join(files) + ', expected ' + SOURCES[name])
    for name, f in sorted(SOURCES.items()):
        if name not in sources:
            out.append(f + ' no longer registers the mark source "' + name + '"')
    return out


def main():
    rows, errors = dump(SERVER)
    if rows is None:
        for e in errors:
            print('check_quest_npcs: ' + e)
        return 1
    bad = errors + problems(rows, npc_names(os.path.join(SERVER, 'data', 'npc')),
                            registered(os.path.join(SERVER, 'data', 'scripts')))
    for line in bad:
        print('check_quest_npcs: ' + line)
    if bad:
        return 1
    print('check_quest_npcs: %d quest NPC names, %d mark sources OK' % (len(rows) - 1, len(SOURCES)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
