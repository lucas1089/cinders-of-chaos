#!/usr/bin/env python3
"""Guard for engine src-patch 0116: a forced logout (Player::kickPlayer) runs every logout event.

raid.lua and descent.lua refuse a logout in a fight, in an event that runs before all the others. A kick does not mind the
refusal, but it used to stop at it: no clean-up and no last writes. Applies the patch on its own context and compiles
CreatureEvents::playerLogout with stubs, out of the patch or, with SRC_TREE=DIR (a base server folder with every src-patch
applied), out of the real source; without the fix the same cases must fail.
Run: python3 -I server/tools/forced_logout_patch_test.py"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import engine_patch_check as epc  # noqa: E402

CODE = r'''
#include <iostream>
#include <map>
#include <string>
#include <vector>
struct Player {};
enum CreatureEventType_t { CREATURE_EVENT_LOGIN, CREATURE_EVENT_LOGOUT };
static std::vector<std::string> ran;
struct CreatureEvent {
	std::string name; CreatureEventType_t type; bool loaded, answer;
	CreatureEventType_t getEventType() const { return type; }
	bool isLoaded() const { return loaded; }
	bool executeOnLogout(Player*) const { ran.push_back(name); return answer; }
};
struct CreatureEvents {
	bool playerLogout(Player* player, bool forced = false) const;
	std::map<std::string, CreatureEvent> creatureEvents;
};
%s
static int bad = 0;
static void want(bool ok, const char* what) { if (!ok) { ++bad; std::cout << "FAIL " << what << "\n"; } }
int main()
{
	Player p;
	CreatureEvents e;
	auto add = [&](const char* n, CreatureEventType_t t, bool loaded, bool answer) { e.creatureEvents[n] = {n, t, loaded, answer}; };
	add("PlayerLogout", CREATURE_EVENT_LOGOUT, true, true);
	add("ChaosItemModsLogout", CREATURE_EVENT_LOGOUT, true, true);
	add("ChaosLogin", CREATURE_EVENT_LOGIN, true, true);
	add("ChaosOld", CREATURE_EVENT_LOGOUT, false, true);
	add("AAChaosRaidLogoutGate", CREATURE_EVENT_LOGOUT, true, false);
	want(!e.playerLogout(&p), "a client that asks, or a dropped connection, is refused");
	want(ran == std::vector<std::string>{"AAChaosRaidLogoutGate"}, "and no event after the refusal ran");
	ran.clear();
	want(e.playerLogout(&p, true), "a forced logout goes on");
	want(ran == std::vector<std::string>{"AAChaosRaidLogoutGate", "ChaosItemModsLogout", "PlayerLogout"}, "every loaded logout event ran, by name");
	ran.clear();
	e.creatureEvents.at("AAChaosRaidLogoutGate").answer = true;
	want(e.playerLogout(&p) && ran.size() == 3, "nobody refuses: every event, as before");
	return bad ? 1 : 0;
}
'''

t = epc.Test('0116-forced-logout.patch', epc.testskip.given('SRC_TREE', 'the real playerLogout() with stubs'))
t.check(sorted(t.files) == ['src/creatureevent.cpp', 'src/creatureevent.h', 'src/player.cpp'], 'files: %s' % sorted(t.files))
START = 'bool CreatureEvents::playerLogout('
KICK = 'g_creatureEvents->playerLogout(this, true);'
if t.tree:
    logout = epc.function(t.source('src/creatureevent.cpp'), START)
    player = t.source('src/player.cpp')
    t.check(KICK in epc.function(player, 'void Player::kickPlayer('), 'a kick is forced')
    t.check('if (!g_creatureEvents->playerLogout(this)) {' in epc.function(player, 'void Player::sendPing('), 'a dropped connection still asks')
    t.check('if (!g_creatureEvents->playerLogout(player)) {' in epc.function(t.source('src/protocolgame.cpp'), 'void ProtocolGame::logout('),
            'a client that asks still asks')
else:
    new = '\n'.join(t.files['src/creatureevent.cpp'][0][1])
    logout = new[new.index(START):] + '\n\t}\n\treturn true;\n}\n'
    t.check(KICK in '\n'.join(t.files['src/player.cpp'][0][1]), 'a kick is forced')
t.program('playerLogout()', CODE % logout)
t.program('playerLogout() as before', CODE % t.undo(logout, ' && !forced').replace('bool forced /*= false*/', 'bool'), good=False)
sys.exit(t.done())
