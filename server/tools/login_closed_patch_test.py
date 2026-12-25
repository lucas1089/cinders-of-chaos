#!/usr/bin/env python3
"""Guard for engine src-patch 0112: a login whose connection closed during the password check makes no character.

The check runs on the login worker (patch 0014) and its callback calls ProtocolGame::login(). A client that left in that
time had already run release(), so nothing ever took the new character's dead client away again. Reads the patch and applies
it on its own context. SRC_TREE=DIR (a base server folder with every src-patch applied): the real login(), connect() and
release() run with stubs (login_flow_stubs.py), as they are and without each of the two checks.
Run: python3 -I server/tools/login_closed_patch_test.py"""
import os
import re
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import engine_patch_check as epc  # noqa: E402
import login_flow_stubs as flow  # noqa: E402

# close(true): the connection object is gone; close(false): closed, release() ran, its last packets are still going out
CASES = r'''
	auto& autosend = OutputMessagePool::getInstance().autosend;
	for (const bool gone : {true, false}) { // the client leaves while the password is checked, then the callback runs
		fresh();
		auto a = client(), b = client();
		a->close(gone);
		g_scheduler.run(10);
		login(a);
		want(g_game.players.empty() && !a->player, "a login whose client left makes no character");
		want(autosend.empty() && a->net.challenges == 0, "and nothing is sent to it");
		g_scheduler.run(2000);
		login(b);
		g_scheduler.run(60000);
		want(playing(b) && b->net.refused.empty() && g_game.players.size() == 1, "the next login of that character works");
	}
	{ // the connection is gone and release() still waits in the queue
		fresh();
		auto a = client();
		a->close(true);
		login(a);
		want(g_game.players.empty(), "gone, before release()");
	}
	for (const bool gone : {true, false}) { // the client leaves during the 1 s wait of a takeover
		fresh();
		auto a = client(), b = client(), c = client();
		login(a);
		g_scheduler.run(5000);
		login(b);
		g_scheduler.run(500);
		b->close(gone);
		g_scheduler.run(1000);
		Player* ana = g_game.players.at(0);
		want(!ana->client && !b->player && !ana->isConnecting, "a takeover whose client left gives the character no client");
		login(c);
		g_scheduler.run(60000);
		want(playing(c) && g_game.players.size() == 1, "and the next login takes it");
	}
'''

t = epc.Test('0112-login-closed-connection.patch', epc.testskip.given('SRC_TREE', 'the real login code with stubs'))
t.check(sorted(t.files) == ['src/protocolgame.cpp', 'src/protocolgame.h', 'src/protocollogin.cpp'], 'files: %s' % sorted(t.files))
t.check(t.removed.strip() == 'if (isConnectionExpired()) {', 'one line replaced: %s' % t.removed)
game = '\n'.join('\n'.join(n) for _, n in t.files['src/protocolgame.cpp'])
t.check(re.search(r'void ProtocolGame::release\(\)\n\{\n\s*//dispatcher thread\n\s*released = true;', game), 'release() says that it ran')
t.check(0 < game.find('if (released || isConnectionExpired()) {\n\t\treturn;') < game.find('if (!clientGuardLogin('), 'login() asks first of all')
t.check(game.count('if (released || isConnectionExpired()) {') == 2, 'login() and connect() ask the same')
login = '\n'.join('\n'.join(n) for _, n in t.files['src/protocollogin.cpp'])
t.check(0 < login.find('if (isConnectionExpired()) {\n\t\treturn;') < login.find('if (!checkedAccount) {'),
        'the account login stops before it takes a sprite pair key')
if t.tree:
    source = t.source('src/protocolgame.cpp')
    account = epc.function(t.source('src/protocollogin.cpp'), 'void ProtocolLogin::getCharacterList(')
    t.check(0 < account.find('if (isConnectionExpired()) {') < account.find('pairKeyLimiter().record('), 'no pair key for a client that left')
    t.program('the real login code', flow.program(source, CASES))
    ask = 'if (released || isConnectionExpired()) {'
    login_at = source.index(ask)
    t.program('login() without the check', flow.program(source[:login_at] + 'if (false) {' + source[login_at + len(ask):], CASES), good=False)
    at = source.index(ask, login_at + 1)
    t.program('connect() as before', flow.program(source[:at] + 'if (isConnectionExpired()) {' + source[at + len(ask):], CASES), good=False)
sys.exit(t.done())
