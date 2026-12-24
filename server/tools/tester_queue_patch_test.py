#!/usr/bin/env python3
"""Guard for engine src-patch 0115: a tester bot never waits in the login waiting list.

Patch 0059 asked Player::isChaosTester() there, but the list is asked before the character's storages are loaded, so the
answer was always no: on a full server a bot took a place in the list. The list asks the database now. Reads the patch and
applies it on its own context. SRC_TREE=DIR (a base server folder with every src-patch applied): the real waiting list code
runs with stubs, with the patch and with the question of 0059.
Run: python3 -I server/tools/tester_queue_patch_test.py"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import engine_patch_check as epc  # noqa: E402
import login_queue_expiry_patch_test as queue  # noqa: E402  (the stubs and the cut of the waiting list code)

CASES = r'''
}

static int bad = 0;
static void want(bool ok, const char* what) { if (!ok) { bad = 1; std::printf("FAIL %s\n", what); } }

// 2 of 2 places taken
int main()
{
	const Player bot{900, false}, ana{101, false}, bia{102, true};
	want(clientLogin(bot) == 0, "a bot is let in on a full server");
	want(waitList.empty() && priorityWaitList.empty(), "and is not in the list");
	want(clientLogin(ana) == 1, "a player waits");
	want(clientLogin(bot) == 0 && clientLogin(bia) == 1 && clientLogin(ana) == 2, "players keep their order");
	want(waitList.size() + priorityWaitList.size() == 2, "two players in the list");
	fakeNow += 5000;
	g_game.online = 1;
	want(clientLogin(bia) == 0, "a free place goes to the first player, not to a bot before her");
	// a server with room never asks the database
	waitList.clear();
	asked = 0;
	want(clientLogin(ana) == 0 && asked == 0, "no query while there is room");
	return bad;
}
'''

t = epc.Test('0115-tester-never-queues.patch', epc.testskip.given('SRC_TREE', 'the real waiting list code with stubs'))
t.check(sorted(t.files) == ['src/iologindata.cpp', 'src/iologindata.h', 'src/protocolgame.cpp'], 'files: %s' % sorted(t.files))
rule = epc.function(t.added, 'bool IOLoginData::isChaosTester(uint32_t guid)')
t.check('`player_id` = {:d} AND `key` = {:d}", guid, CHAOS_TESTER_STORAGE)' in rule and 'chaosIsTesterStorage(true, ' in rule,
        'the rule of chaostesters.h on the stored value')
t.check('if (IOLoginData::isChaosTester(player.getGUID())) {' in t.added and 'if (player.isChaosTester()) {' in t.removed,
        'the list asks the database')
if t.tree:
    source = t.source('src/protocolgame.cpp')
    login = epc.function(source, 'void ProtocolGame::login(')
    t.check(0 < login.find('clientLogin(*player)') < login.find('IOLoginData::loadPlayerById('), 'the list comes before the storages')
    old = 'static bool isChaosTester(uint32_t) { return false; }'
    stubs = t.undo(queue.STUBS_CPP, old, 'static bool isChaosTester(uint32_t guid) { ++asked; return guid == 900; }')
    stubs = t.undo(stubs, 'struct IOLoginData {', 'static int asked = 0;\nstruct IOLoginData {')
    t.program('the real waiting list', stubs + queue.queue_code(source) + CASES)
    before = t.undo(source, 'IOLoginData::isChaosTester(player.getGUID())', 'player.isChaosTester()')
    t.program('the question of 0059', stubs + queue.queue_code(before) + CASES, good=False)
sys.exit(t.done())
