#!/usr/bin/env python3
"""Guard for engine src-patch 0111: a login that takes over a connected character passes the client guard.

Such a login waits 1 s for ProtocolGame::connect(), and nothing it sends is read before (acceptPackets). The challenge of
patch 0021 went out at once, so the answer was thrown away and "enforce" kicked the player at clientGuardTimeout. Reads the
patch and applies it on its own context. SRC_TREE=DIR (a base server folder with every src-patch applied): the real login()
and connect() run with stubs (login_flow_stubs.py), as they are and with the challenge sent at once again.
Run: python3 -I server/tools/guard_takeover_patch_test.py"""
import os
import re
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import engine_patch_check as epc  # noqa: E402
import login_flow_stubs as flow  # noqa: E402

CASES = r'''
	const int64_t minute = 60000;
	{ // the usual login: the challenge at once, and the character stays
		fresh();
		auto a = client();
		login(a);
		want(a->net.challenges == 1 && a->net.challengedAt == g_scheduler.now, "a login is challenged at once");
		g_scheduler.run(minute);
		want(playing(a) && a->guardState == GuardState::Verified && a->net.challenges == 1, "a login that answers plays on");
	}
	{ // the same character from a second client while the first is connected
		fresh();
		auto a = client(), b = client();
		login(a);
		g_scheduler.run(5000);
		const int64_t at = g_scheduler.now;
		login(b);
		want(b->net.challenges == 0, "no challenge while nothing is read");
		g_scheduler.run(1500);
		want(b->net.challenges == 1 && b->net.challengedAt == at + 1000, "the challenge comes with the takeover");
		want(b->guardState == GuardState::Verified, "the answer of a takeover is read");
		g_scheduler.run(minute);
		want(playing(b) && b->net.refused.empty(), "a takeover is not kicked at the timeout");
		want(!a->player && g_game.players.size() == 1, "one character, and the first client let it go");
	}
	{ // a takeover that never answers still meets the clock, counted from its challenge
		fresh();
		auto a = client(), b = client();
		b->net.answers = false;
		login(a);
		g_scheduler.run(5000);
		login(b);
		g_scheduler.run(10900);
		want(playing(b), "not kicked before the time is up");
		g_scheduler.run(200);
		want(!playing(b) && b->net.refused == ClientGuard::refusalMessage(), "kicked without an answer");
	}
	{ // a character left without a client (lost connection): taken over at once, one challenge
		fresh();
		auto a = client(), b = client();
		login(a);
		g_scheduler.run(5000);
		a->close(true);
		g_scheduler.run(10);
		login(b);
		want(b->net.challenges == 1 && playing(b), "a character without a client is taken over at once");
		g_scheduler.run(minute);
		want(playing(b) && b->guardState == GuardState::Verified && b->net.challenges == 1, "and plays on");
	}
	{ // two logins of one character in the same second: one plays, the other is refused without a challenge
		fresh();
		auto a = client(), b = client(), c = client();
		login(a);
		g_scheduler.run(5000);
		login(b);
		login(c);
		g_scheduler.run(minute);
		want(playing(b) && !playing(c) && c->net.challenges == 0 && g_game.players.size() == 1, "two takeovers at once");
	}
	{ // what the modules send before the answer waits for it
		fresh();
		auto a = client();
		login(a);
		a->receive(50, "early");
		want(g_game.opcodes.empty(), "an early opcode is held back");
		g_scheduler.run(200);
		want(g_game.opcodes == std::vector<uint8_t>{50}, "and handed over after the answer");
	}
	{ // not our client
		fresh();
		auto a = client();
		a->guardClientId = 0;
		login(a);
		want(g_game.players.empty() && a->net.refused == ClientGuard::refusalMessage(), "another client is refused");
	}
'''

t = epc.Test('0111-guard-takeover.patch', epc.testskip.given('SRC_TREE', 'the real login code with stubs'))
t.check(sorted(t.files) == ['src/protocolgame.cpp', 'src/protocolgame.h'], 'files: %s' % sorted(t.files))
new = '\n'.join('\n'.join(n) for _, n in t.files['src/protocolgame.cpp'])
t.check(re.search(r'if \(guardState == GuardState::Pending && !waitsForTakeover\) \{\s*clientGuardChallenge\(\);', new),
        'login() leaves the challenge to connect() when it waits')
t.check(re.search(r'if \(guardState == GuardState::Pending && guardEvent == 0\) \{\s*acceptPackets = true;\s*clientGuardChallenge\(\);', new),
        'connect() reads packets, then sends the challenge, once')
if t.tree:
    source = t.source('src/protocolgame.cpp')
    t.program('the real login code', flow.program(source, CASES))
    t.program('the challenge sent at once, as before the patch',
              flow.program(t.undo(source, 'GuardState::Pending && !waitsForTakeover', 'GuardState::Pending'), CASES), good=False)
sys.exit(t.done())
