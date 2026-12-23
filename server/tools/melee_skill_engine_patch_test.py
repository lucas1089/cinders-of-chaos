#!/usr/bin/env python3
"""Guard for engine src-patch 0108: a sword, club or axe hits with the best of the three melee skills (O1099).

The engine rolled a weapon hit with the skill of the weapon's own type and took the monster's armour off that roll; only
then weapon_styles.lua multiplied the rest up to the best skill, so a Warrior with a trained sword hit too low with an axe.
This test checks that
  * it is the only patch numbered 0108, touches luascript.cpp/.h and player.cpp/.h only, and no later patch undoes it,
  * Player::getWeaponSkill, compiled out of the patch with stubs (g++; SKIP without it), gives the best melee skill for a
    sword, a club and an axe, and leaves distance alone,
  * player:getMeleeSkill() is registered: the capability weapon_styles.lua reads to leave out its own multiplier,
  * with SRC_TREE=<source tree with 0001-0108 applied> the whole real getWeaponSkill is compiled instead of the hunk.
Run: python3 -I server/tools/melee_skill_engine_patch_test.py (standard library)."""
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(os.path.join(HERE, '..', '..', 'tools', 'ci'))
import testskip  # noqa: E402

PATCHES = os.path.join(HERE, '..', 'src-patches')
NAME = '0108-one-melee-skill.patch'
STYLES = os.path.join(HERE, '..', 'data', 'scripts', 'chaos', 'weapon_styles.lua')
fails = 0


def check(cond, what):
    global fails
    if not cond:
        fails += 1
        print('FAIL ' + what)


STUBS = r'''
#include <algorithm>
#include <cstdint>
#include <cstdio>
enum { SKILL_FIST, SKILL_CLUB, SKILL_SWORD, SKILL_AXE, SKILL_DISTANCE };
enum WeaponType_t { WEAPON_NONE, WEAPON_SWORD, WEAPON_CLUB, WEAPON_AXE, WEAPON_SHIELD, WEAPON_DISTANCE };
struct Item { WeaponType_t t; WeaponType_t getWeaponType() const { return t; } };
struct Player {
	uint16_t s[5];
	uint16_t getSkillLevel(uint8_t k) const { return s[k]; }
	int32_t getMeleeSkill() const;
	int32_t getWeaponSkill(const Item* item) const;
};
'''
MAIN = r'''
int main() {
	Player p{{11, 12, 80, 10, 55}};
	for (WeaponType_t t : {WEAPON_SWORD, WEAPON_CLUB, WEAPON_AXE, WEAPON_DISTANCE, WEAPON_SHIELD}) {
		Item i{t};
		std::printf("%d ", p.getWeaponSkill(&i));
	}
	std::printf("%d ", p.getWeaponSkill(nullptr));
	Player q{{11, 90, 80, 70, 55}};
	std::printf("%d\n", q.getMeleeSkill());
}
'''


def function(source, head):
    """a function from its head to the closing brace in the first column"""
    at = source.index(head)
    return source[at:source.index('\n}\n', at) + 3]


def new_side(patch, path):
    """the new text of a file's hunks"""
    part = patch[patch.index('+++ b/' + path):]
    lines = []
    for line in part.splitlines()[1:]:
        if line.startswith('--- a/'):
            break
        if line[:1] in ('+', ' '):
            lines.append(line[1:])
        elif line.startswith('@@'):
            lines.append('')
    return '\n'.join(lines) + '\n'


files = sorted(f for f in os.listdir(PATCHES) if f.endswith('.patch'))
check([f for f in files if f.startswith('0108-')] == [NAME], 'one patch numbered 0108')
text = open(os.path.join(PATCHES, NAME), encoding='utf-8').read()
check(re.findall(r'^\+\+\+ b/(\S+)', text, re.M) ==
      ['src/luascript.cpp', 'src/luascript.h', 'src/player.cpp', 'src/player.h'], 'the files the patch touches')
check('registerMethod("Player", "getMeleeSkill"' in text, 'the Lua method is registered')
check('type(Player.getMeleeSkill) == "function"' in open(STYLES, encoding='utf-8').read(),
      'weapon_styles.lua reads the capability')
for f in files:
    if f > NAME:
        body = open(os.path.join(PATCHES, f), encoding='utf-8').read().splitlines()
        check(not any(l.startswith('-') and 'getMeleeSkill' in l for l in body), 'no later patch undoes it: ' + f)

tree = testskip.given('SRC_TREE', 'the getWeaponSkill of the real engine tree')
player = new_side(text, 'src/player.cpp')
if tree:
    player = open(os.path.join(tree, 'src', 'player.cpp'), encoding='utf-8').read().replace('\r\n', '\n')
    weapon = function(player, 'int32_t Player::getWeaponSkill(')
else:
    # the hunks hold the switch up to the axe; close it
    at = player.index('int32_t Player::getWeaponSkill(')
    weapon = player[at:].replace('\tif (!item) {\n', '\tif (!item) { return getSkillLevel(SKILL_FIST); }\n\tint32_t attackSkill;\n', 1)
    weapon = weapon.rstrip() + '\n\t\tcase WEAPON_DISTANCE: attackSkill = getSkillLevel(SKILL_DISTANCE); break;\n' \
        '\t\tdefault: attackSkill = 0;\n\t}\n\treturn attackSkill;\n}\n'
if testskip.which('g++', part='the compiled part'):
    with tempfile.TemporaryDirectory() as d:
        src, exe = os.path.join(d, 't.cpp'), os.path.join(d, 't')
        with open(src, 'w', encoding='utf-8') as f:
            f.write(STUBS + function(player, 'int32_t Player::getMeleeSkill(') + weapon + MAIN)
        r = subprocess.run(['g++', '-std=c++17', '-o', exe, src], capture_output=True, text=True)
        check(r.returncode == 0, 'the patched functions compile: ' + r.stderr[-800:])
        if r.returncode == 0:
            out = subprocess.run([exe], capture_output=True, text=True).stdout.split()
            check(out == ['80', '80', '80', '55', '0', '11', '90'],
                  'sword / club / axe / distance / shield / fist / best: %s' % out)
elif tree:
    check(False, 'SRC_TREE needs g++')

print('melee_skill_engine_patch_test: ' + ('OK' if not fails else '%d failed' % fails))
sys.exit(1 if fails else 0)
