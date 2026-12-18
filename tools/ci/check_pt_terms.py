#!/usr/bin/env python3
"""pt-BR text guard (O1037).

1. Every pt-BR value of the two locale files (client pt_br.lua, server i18n_strings.lua) is free of the English or
   old words the owner replaced (glossary of 2026-12-16): "level", "gold coins", "Seus magias", "fenda",
   "Presságio", "missão", "masmorra", "calabouço", "passe de temporada", and the old English menu paths
   ("Economy >", "Adventure >", "Character >", "Hunt >", "Trade >", "System >", "Hero >", "Options >").
2. Every live key the server scripts send (Chaos.t, ChaosI18n.npcText and the NPC scripts' t(cid, ...) with a
   literal text) has a pt-BR entry ["key"] = somewhere under server/data.

Exit 1 with one line per problem. Run from the repository root: python3 -I tools/ci/check_pt_terms.py
"""
import glob
import os
import re
import sys

LOCALE_FILES = ('client/overlay/modules/client_chaos_locale/pt_br.lua', 'server/data/scripts/chaos/i18n_strings.lua')
BANNED = (
    (re.compile(r'\blevels?\b'), 'English "level" (nível)'),
    (re.compile(r'\bgold coins?\b'), 'English "gold coins" (moedas de ouro)'),
    (re.compile(r'\bSeus magias\b'), '"Seus magias" (Suas magias)'),
    (re.compile(r'\b[Ff]endas?\b'), '"fenda" (Rift, owner 2026-12-16)'),
    (re.compile(r'Pressági'), '"Presságio" (Omen, owner 2026-12-16)'),
    (re.compile(r'\b[Mm]iss(?:ão|ões)\b'), '"missão" (quest, owner 2026-12-16)'),
    (re.compile(r'\b[Mm]asmorras?\b|\b[Cc]alabouços?\b'), '"masmorra" (dungeon, owner 2026-12-16)'),
    (re.compile(r'\b[Pp]asse de [Tt]emporada\b'), '"passe de temporada" (Season Pass, owner 2026-12-16)'),
    (re.compile(r'\b(?:Economy|Adventure|Character|Hunt|Trade|System|Hero|Options) > '), 'an English menu path'),
)
LIT = re.compile(r'"((?:[^"\\\n]|\\.)*)"')
PAIR = re.compile(r'^\s*\["((?:[^"\\]|\\.)*)"\]\s*=\s*(.*)$')
KEY = re.compile(r'\["((?:[^"\\\n]|\\.)*)"\]\s*=')
SEND = re.compile(r'(?:Chaos\.t|ChaosI18n\.npcText|(?<![\w.:])t)\(\s*(?:cid|player|p|owner|target|online|self|pl|creature)\s*,'
                  r'\s*"((?:[^"\\\n]|\\.)*)"\s*[,)]')


def pt_values(text):
    """(line number, value) of every pt-BR value of a locale file: the string after `["key"] =`, also on the lines
    after it while they are joined with `..`"""
    out = []
    lines = text.split('\n')
    i = 0
    while i < len(lines):
        m = PAIR.match(lines[i])
        if not m:
            i += 1
            continue
        rest, n = m.group(2), i
        while True:
            for v in LIT.findall(rest):
                out.append((n + 1, v))
            joined = rest.rstrip().endswith('..') or rest.strip() == ''
            if not joined or n + 1 >= len(lines):
                break
            n += 1
            rest = lines[n]
        i = n + 1
    return out


def term_problems(path, text):
    probs = []
    for line, value in pt_values(text):
        for rx, why in BANNED:
            m = rx.search(value)
            if m:
                probs.append('%s:%d: %s: ...%s...' % (path, line, why, value[max(0, m.start() - 30):m.end() + 30]))
    return probs


def known_keys(texts):
    keys = set()
    for text in texts:
        keys.update(KEY.findall(text))
    return keys


def missing_keys(sources, keys):
    """[(file, key)] of the live texts with no entry"""
    out = []
    for path, text in sources:
        for line in text.split('\n'):
            if line.lstrip().startswith('--'):
                continue
            for k in SEND.findall(line):
                if k not in keys and re.search('[A-Za-z]{3}', k):
                    out.append((path, k))
    return out


def main(root='.'):
    probs = []
    for f in LOCALE_FILES:
        probs += term_problems(f, open(os.path.join(root, f), encoding='utf-8').read())
    data = [(f, open(f, encoding='utf-8', errors='replace').read())
            for f in sorted(glob.glob(os.path.join(root, 'server/data/**/*.lua'), recursive=True))]
    keys = known_keys(t for _, t in data)
    senders = [(f, t) for f, t in data if '/scripts/chaos/' in f or '/npc/scripts/' in f]
    for f, k in missing_keys(senders, keys):
        probs.append('%s: live text with no pt-BR entry: "%s"' % (os.path.relpath(f, root), k))
    for p in probs:
        print(p)
    print('pt terms: %s' % ('OK' if not probs else '%d problems' % len(probs)))
    return 1 if probs else 0


if __name__ == '__main__':
    sys.exit(main())
