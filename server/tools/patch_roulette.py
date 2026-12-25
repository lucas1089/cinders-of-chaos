#!/usr/bin/env python3
"""The roulettes' prize pools come from data/scripts/chaos/boss_roulette_config.lua and roulette_{exercise,premium,
crystal}_config.lua (idempotent). install_all.py step `roulette`.

usage: python3 -I patch_roulette.py DATA_DIR [--dry-run] [--check]

server/README.md "Boss Roulette" (O148) and "Roulette prizes against token drops" (O151). Beta 2026-10-23: "I spun it twice. One reward was the golden deck, the other a boat.
The roulette also shows lots of card rewards." The base pool was nine Furious badges, four legendary cards and (before the
prizes step) two decks and a ship. This tool replaces the `prizePool = { ... }` of the base boss roulette script (found by
its "Boss Roulette requires" text) with the lines of the config: crafting orbs and sockets, gold (scaled to the winner's
level by prizes.lua), a unique chest, badges and catalysts and two cards. It also sets the broadcast threshold of the
script to the config's `rareThreshold`.

The config is read with patterns, one entry per line:
    {id = 29851, name = "Orb of Awakening", count = {1, 3}, chance = 5200, kind = "orb"},
The tool refuses a pool that holds an id of the config's `retired` list (decks, ships, belts, gloves: nothing can wear
them), and one of the fixed base gear 28373-28393 (O151). The written lines carry the mark; a second run changes
nothing, a changed config is written again.

O151: the other four roulettes get their pools the same way: the exercise roulette (actionId 18563), the premium roulette
(18564) and the two crystal token roulettes (18565, 18566; one pool for both). A script is matched to its config by the
`actionId` of its `config` table (`actionIds` in the config); the boss script also by its "Boss Roulette requires" text.
A script whose playItem is not the config's token is left alone. The two crystal scripts are copies of the premium and
the exercise ones and still said "Premium Roulette" / "Exercise Roulette" (messages, broadcast, the label ChaosPrizes
gets): they are named the Crystal Roulette. --check changes nothing and exits 1 when something is still to do. Line
endings (LF or CRLF) are kept.

O987: on a generated world the base map's tiles of a roulette's strip are not there. The `roulettePositions = { ... }` of
each script becomes a call that returns the world place roulette.<actionId> `strip` (world_campaign.py lays the lever
and the strip in the main city; data/lib/chaos_place.lua ChaosPlace.positions) and the base list itself on the old map:
    roulettePositions = (...).positions("roulette.18562", "strip", { -- Chaos: world strip (patch_roulette.py)
    Position(32539, 32198, 7),
    ...
    })

The belt (server/README.md "The roulettes' belt"): the base moved real items over the strip, paid what lay on the winning
tile (100 crystal coins dropped there were paid as 23 million gold), left copies of the prize on the ground and stopped for
ever when a character stood on the strip. Every roulette script with a readable lever, also one without a config of ours,
    - hands its lever over: `casinoRoulette.onUse` calls ChaosRoulette.pull (data/scripts/chaos/roulette_belt.lua) with the
      winning tile, the label and the name of the script; without that file the lever does nothing (the base body below the
      call never runs again);
    - loses its onMoveItem callback, which returned `false` for a move onto the strip: the engine reads a number there and
      false is 0, "allowed". It writes its strip to ChaosRouletteStrips instead, and
data/events/scripts/player.lua asks ChaosRoulette.onMoveItem first in Player:onMoveItem (as the other move rules do). That
hook goes in before any script is changed; a player.lua or a lever this tool cannot read is an error (exit 1), not a skip.
"""
import os
import re
import sys

sys.dont_write_bytecode = True

MARK = 'Chaos: boss roulette pool (patch_roulette.py)'  # the boss one; the others say their title instead of "boss"
CONFIGS = ('boss_roulette_config.lua', 'roulette_exercise_config.lua', 'roulette_premium_config.lua',
           'roulette_crystal_config.lua')
CONFIG = os.path.join('scripts', 'chaos', CONFIGS[0])  # the one that has to be there
ACTION_ID = re.compile(r'^[ \t]*actionId[ \t]*=[ \t]*(\d+)', re.M)
PLAY_ITEM = re.compile(r'playItem[ \t]*=[ \t]*\{[^}]*?itemId[ \t]*=[ \t]*(\d+)', re.S)
# the crystal scripts are copies of the premium / exercise ones
WRONG_NAME = re.compile(r'\b(?:Premium|Exercise) Roulette\b')
WRONG_BROADCAST = re.compile(r'from the (?:premium|exercise) roulette!')
WRONG_LABEL = re.compile(r'(rouletteReward\([^\n]*, )"(?:premium|exercise)"\)')
ENTRY = re.compile(r'^[ \t]*\{id = (\d+), name = "([^"]*)", count = \{(\d+), (\d+)\}, chance = (\d+), kind = "(\w+)"\},?'
                   r'[ \t]*$', re.M)
THRESHOLD = re.compile(r'(rareItemChance_broadcastThreshold[ \t]*=[ \t]*)(\d+)')
STRIP_MARK = 'Chaos: world strip (patch_roulette.py)'
STRIP = re.compile(r'^([ \t]*)roulettePositions[ \t]*=[ \t]*\{[ \t]*\n((?:[ \t]*Position\([^)\n]*\),?[ \t]*\n)+)([ \t]*)\}',
                   re.M)
PLACE_CALL = ('((ChaosPlace and ChaosPlace.positions) and ChaosPlace or (function() local ok, P = pcall(dofile, '
              '"data/lib/chaos_place.lua") return ok and type(P) == "table" and P.positions and P or '
              '{positions = function(_, _, p) return p end} end)()).positions')
BELT_MARK = 'Chaos: the belt runs in roulette_belt.lua (patch_roulette.py)'
ON_USE = re.compile(r'^function casinoRoulette\.onUse\(player, item, fromPosition, target, toPosition, isHotkey\)[ \t]*\n',
                    re.M)
REWARD_HEAD = 'local function rewardPlayer(playerId, leverPosition)'
WIN_TILE = re.compile(r'(?:rouletteReward\(playerId, config, |Tile\()config\.roulettePositions\[([^\]\n]+)\]')
WIN_LABEL = re.compile(r'from the (\w+) roulette!')
NAME = re.compile(r'"(\w+ Roulette) (?:is currently in progress|requires)\b')
MOVE_GUARD = re.compile(r'^local (\w+) = EventCallback[ \t]*\n\s*^\1\.onMoveItem = function\([^\n]*\n.*?^end[ \t]*\n\s*'
                        r'^\1:register\(\)[ \t]*$', re.M | re.S)
PLAYER_FILE = os.path.join('events', 'scripts', 'player.lua')
HOOK_MARK = "-- Chaos: the roulettes' belt (patch_roulette.py)"
HOOK = (
    '\t' + HOOK_MARK + '\n'
    '\tif ChaosRoulette and ChaosRoulette.onMoveItem then\n'
    '\t\tlocal chaosBeltRet = ChaosRoulette.onMoveItem(self, item, count, fromPosition, toPosition)\n'
    '\t\tif chaosBeltRet and chaosBeltRet ~= RETURNVALUE_NOERROR then\n'
    '\t\t\treturn chaosBeltRet\n'
    '\t\tend\n'
    '\tend\n'
)
MOVE_HEADER = re.compile(r'function Player:onMoveItem\(item, count, fromPosition, toPosition, fromCylinder, toCylinder\)[ \t]*'
                         r'(\r?\n)')
POOL = re.compile(r'^([ \t]*)prizePool = \{[^\n]*\n(.*?)^\1\},?[ \t]*\n', re.M | re.S)


def read(path):
    with open(path, encoding='utf-8', errors='surrogateescape', newline='') as f:
        return f.read()


def write(path, text):
    with open(path, 'w', encoding='utf-8', errors='surrogateescape', newline='') as f:
        f.write(text)


def parse_config(text):
    """-> (entries, rare threshold, retired ids); entries = [(id, name, lo, hi, chance, kind)]"""
    entries = [(int(m.group(1)), m.group(2), int(m.group(3)), int(m.group(4)), int(m.group(5)), m.group(6))
               for m in ENTRY.finditer(text)]
    t = re.search(r'rareThreshold = (\d+)', text)
    r = re.search(r'retired = \{([^}]*)\}', text)
    retired = [int(x) for x in re.findall(r'\d+', r.group(1))] if r else []
    return entries, int(t.group(1)) if t else None, retired


def parse_meta(text):
    """-> (actionIds, title, token); empty / None when the config has none"""
    a = re.search(r'actionIds = \{([^}]*)\}', text)
    t = re.search(r'^[ \t]*title = "(\w+)"', text, re.M)
    k = re.search(r'^[ \t]*token = (\d+)', text, re.M)
    return ([int(x) for x in re.findall(r'\d+', a.group(1))] if a else [], t.group(1) if t else 'boss',
            int(k.group(1)) if k else None)


# the fixed base gear of the old crystal pool: no roulette gives it again (its ids are transmog set looks, so the range is
# here and not in a config)
FIXED_GEAR = range(28373, 28394)


def check_entries(entries, retired):
    """problems of a pool (empty list = fine)"""
    out = []
    if not entries:
        out.append('no pool lines in the config')
    for i, name, lo, hi, chance, kind in entries:
        if i in retired:
            out.append('%s (%d) is retired' % (name, i))
        if i in FIXED_GEAR:
            out.append('%s (%d) is fixed base gear that does not scale with the level' % (name, i))
        if lo < 1 or hi < lo:
            out.append('%s: bad count' % name)
        if not 0 < chance <= 10000:
            out.append('%s: chance %d out of 1..10000' % (name, chance))
    return out


def mark(title='boss'):
    return MARK.replace('boss roulette', '%s roulette' % title)


def block(indent, entries, title='boss'):
    inner = indent + ('\t' if indent.startswith('\t') else '    ')
    lines = ['%sprizePool = { -- %s' % (indent, mark(title))]
    for i, name, lo, hi, chance, kind in entries:
        lines.append('%s{itemId = %d, count = {%d, %d}, chance = %d}, -- %s' % (inner, i, lo, hi, chance, name))
    lines.append('%s},' % indent)
    return '\n'.join(lines) + '\n'


def is_roulette(text):
    return 'prizePool' in text and REWARD_HEAD in text


def rename(text):
    """the crystal scripts' copied names -> Crystal Roulette; (new text, number of changes)"""
    n = 0
    text, k = WRONG_NAME.subn('Crystal Roulette', text)
    n += k
    text, k = WRONG_BROADCAST.subn('from the crystal roulette!', text)
    n += k
    text, k = WRONG_LABEL.subn(r'\1"crystal")', text)
    return text, n + k


def patch(text, entries, threshold, title='boss'):
    """(new text, number of changes); -1 when the script cannot be read"""
    m = POOL.search(text)
    if not m:
        return text, -1
    n = 0
    new = block(m.group(1), entries, title)
    if text[m.start():m.end()] != new:
        text = text[:m.start()] + new + text[m.end():]
        n += 1
    if threshold is not None:
        t = THRESHOLD.search(text)
        if t and int(t.group(2)) != threshold:
            text = text[:t.start(2)] + str(threshold) + text[t.end(2):]
            n += 1
    if title == 'crystal':
        text, k = rename(text)
        n += k
    text, k = strip(text)
    return text, n + k


def strip(text):
    """O987: the base list of roulettePositions -> the world place of the script's action id, the list as the old
    map's value; (new text, 1 or 0). A script with no actionId or no plain Position list is left alone"""
    if STRIP_MARK in text:
        return text, 0
    a = ACTION_ID.search(text)
    m = STRIP.search(text)
    if not a or not m:
        return text, 0
    head = '%sroulettePositions = %s("roulette.%s", "strip", { -- %s\n' % (m.group(1), PLACE_CALL, a.group(1), STRIP_MARK)
    return text[:m.start()] + head + m.group(2) + m.group(3) + '})' + text[m.end():], 1


def belt(text):
    """the lever goes to ChaosRoulette.pull and the move callback goes away; (new text, number of changes), -1 when the
    lever, the winning tile, the label or the name cannot be read"""
    n = 0
    if BELT_MARK not in text:
        a = ACTION_ID.search(text)
        use = ON_USE.search(text)
        win = WIN_TILE.search(text, text.index(REWARD_HEAD))
        label, name = WIN_LABEL.search(text), NAME.search(text)
        if not (a and use and win and label and name):
            return text, -1
        call = ('    -- %s: the server draws the prize, the items on the strip are a picture\n'
                '    if ChaosRoulette and ChaosRoulette.pull then\n'
                '        return ChaosRoulette.pull(player, item, toPosition, config, %s, "%s", "%s")\n'
                '    end\n'
                '    do print("[ChaosRoulette] roulette_belt.lua is not loaded: the lever %s does nothing") return true end\n'
                % (BELT_MARK, win.group(1).strip(), label.group(1), name.group(1), a.group(1)))
        text = text[:use.end()] + call + text[use.end():]
        n += 1
    text, k = MOVE_GUARD.subn("-- %s: Player:onMoveItem guards the strip\n"
                              'ChaosRouletteStrips = ChaosRouletteStrips or {}\n'
                              'ChaosRouletteStrips[config.actionId] = config.roulettePositions' % BELT_MARK, text)
    return text, n + k


def patch_player(text):
    """the hook at the top of Player:onMoveItem; (new text, 1 or 0), -1 when the function is not there"""
    if HOOK_MARK in text:
        return text, 0
    m = MOVE_HEADER.search(text)
    if not m:
        return text, -1
    return text[:m.end()] + HOOK.replace('\n', m.group(1)) + text[m.end():], 1


def files(root):
    for d, _sub, fs in sorted(os.walk(root)):
        for f in sorted(fs):
            if f.endswith('.lua'):
                yield os.path.join(d, f)


def load_configs(data):
    """-> (list of {name, entries, threshold, retired, ids, title, token}, problems)"""
    out, problems = [], []
    for name in CONFIGS:
        path = os.path.join(data, 'scripts', 'chaos', name)
        if not os.path.isfile(path):
            if name == CONFIGS[0]:
                return [], ['no config']
            continue
        entries, threshold, retired = parse_config(read(path))
        ids, title, token = parse_meta(read(path))
        bad = check_entries(entries, retired)
        problems += ['%s: %s' % (name, p) for p in bad]
        out.append({'name': name, 'entries': entries, 'threshold': threshold, 'ids': ids, 'title': title,
                    'token': token})
    return out, problems


def pick(configs, text):
    """the config of a roulette script: by the actionId of its config table, else the boss one by its text"""
    a = ACTION_ID.search(text)
    if a:
        for c in configs:
            if int(a.group(1)) in c['ids']:
                return c
    if 'Boss Roulette requires' in text:
        return configs[0]
    return None


def run(data, dry=False):
    """-> (lines of the report, how many files change, problems)"""
    report, levers = [], 0
    if not os.path.isfile(os.path.join(data, CONFIG)):
        return ['%s not found: install the chaos scripts first' % CONFIG.replace(os.sep, '/')], 0, ['no config']
    configs, problems = load_configs(data)
    if problems:
        return ['config: ' + p for p in problems], 0, problems
    found, out = 0, []
    for path in files(os.path.join(data, 'scripts')):
        if os.sep + 'chaos' + os.sep in path:
            continue
        raw = read(path)
        text = raw.replace('\r\n', '\n')
        if not is_roulette(text):
            continue
        rel = os.path.relpath(path, data).replace(os.sep, '/')
        cfg = pick(configs, text)
        new, n = text, 0
        if cfg:
            found += 1
            play = PLAY_ITEM.search(text)
            if cfg['token'] and play and int(play.group(1)) != cfg['token']:
                report.append('%s: its token is %s, the config says %d (its pool is left alone)' % (
                    rel, play.group(1), cfg['token']))
            else:
                new, n = patch(text, cfg['entries'], cfg['threshold'], cfg['title'])
                if n < 0:
                    report.append('%s: a %s roulette this tool cannot read (its pool is left alone)' % (rel, cfg['title']))
                    new, n = text, 0
                elif patch(new, cfg['entries'], cfg['threshold'], cfg['title'])[1]:
                    raise SystemExit('%s: not idempotent' % path)
        new, k = belt(new)
        if k < 0:
            problems.append('%s: the lever cannot be handed over to the belt (its onUse, winning tile, label or name is '
                            'not as in the base): this roulette would pay what lies on its tile' % rel)
            continue
        if belt(new)[1]:
            raise SystemExit('%s: not idempotent' % path)
        n += k
        if n:
            report.append('%s: %s roulette, %d change(s)' % (rel, cfg['title'] if cfg else 'other', n))
            out.append((path, new.replace('\n', '\r\n') if '\r\n' in raw else new))
        levers += 1
    if levers or problems:
        player = os.path.join(data, PLAYER_FILE)
        text, k = patch_player(read(player)) if os.path.isfile(player) else ('', -1)
        if k < 0:
            problems.append('%s: Player:onMoveItem(item, count, fromPosition, toPosition, fromCylinder, toCylinder) not '
                            'found, the items on the strips would not be guarded' % PLAYER_FILE.replace(os.sep, '/'))
        elif k:
            report.append('%s: the belt asks first in Player:onMoveItem' % PLAYER_FILE.replace(os.sep, '/'))
            out.insert(0, (player, text))
    if problems:
        return ['ERROR ' + p for p in problems] + report, 0, problems
    changed = len(out)
    if not dry:
        for path, text in out:
            write(path, text)
    if not found:
        report.append('no roulette script found (skipped)')
    return report, changed, []


def main(argv):
    dry = '--dry-run' in argv or '--check' in argv
    args = [a for a in argv if not a.startswith('--')]
    if len(args) != 1:
        print(__doc__)
        return 1
    report, changed, problems = run(args[0], dry)
    for line in report:
        print(line)
    if problems:
        return 1
    verb = 'would change' if dry else 'changed'
    print('roulette: %d file(s) %s' % (changed, verb) if changed else 'roulette: nothing to change')
    return 1 if ('--check' in argv and changed) else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
