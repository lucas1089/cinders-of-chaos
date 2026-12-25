#!/usr/bin/env python3
"""Guard for engine src-patch 0113: the failed-login limit counts an account once, however its name is typed.

accounts.name is compared without case, accents or spaces at the end, so "victim", "victim  " and "víctim" are one
account; the limiter of patch 0047 gave each spelling a count of its own. Reads the patch, applies it on its own context
and runs loginlimit_test.cpp and the cases below on the header of 0047 with 0113 on it (the header of 0047 alone must fail
them). SRC_TREE=DIR (a base server folder with every src-patch applied) also reads the two login handlers.
Run: python3 -I server/tools/login_name_patch_test.py"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import engine_patch_check as epc  # noqa: E402

CASES = r'''
#include "loginlimit.h"
#include <cstdio>
#include <string>
static int bad = 0;
static void want(bool ok, const char* what) { if (!ok) { bad = 1; std::printf("FAIL %s\n", what); } }

int main()
{
	LoginLimit::Settings s; // 10 an address, 50 an account
	LoginLimit::Limiter l;
	// 60 addresses guess one account, each with another number of spaces after the name
	uint32_t refused = 0;
	for (uint32_t i = 0; i < 60; ++i) {
		const std::string typed = (i % 2 ? "Victim" : "victim") + std::string(i, ' ');
		if (l.blockedFor(1000 + i, typed, 100 + i, s)) {
			++refused;
		} else {
			l.record(1000 + i, typed, false, 100 + i, s);
		}
	}
	want(refused == 10, "the 51st guess of an account is refused, spaces or not");
	want(l.blockedFor(9, "victim", 200, s) > 0 && l.blockedFor(9, "victim2", 200, s) == 0, "that account only");
	// a login that worked clears the count of every spelling
	LoginLimit::Limiter c;
	for (int i = 0; i < 49; ++i) { c.record(2000 + i, "victim ", false, 100, s); }
	c.record(1, "VICTIM", true, 101, s);
	want(c.record(3000, "victim", false, 102, s).empty(), "a good login clears the count");
	want(LoginLimit::Limiter::key(std::string(70, ' ') + "x").size() == LoginLimit::Limiter::MAX_NAME, "a long name is cut");
	want(LoginLimit::Limiter::key("   ").empty() && LoginLimit::Limiter::key("").empty(), "no name");
	want(LoginLimit::Limiter::key(" a b ") == " a b", "only the spaces at the end go");
#ifdef VALID
	want(LoginLimit::validName("Victim01") && LoginLimit::validName("") && LoginLimit::validName("a b~!"), "printable ASCII passes");
	const char* odd[] = {"v\xC3\xAD" "ctim", "v\xED" "ctim", "victim\x01", "vic\ntim", "victim\x7F", "\x1B[2Jvictim", "victim\xC2\xA0"};
	for (const char* name : odd) { want(!LoginLimit::validName(name), "a spelling the database could match is refused"); }
	want(!LoginLimit::validName(std::string("victim\0", 7)), "a zero byte is refused");
#endif
	return bad;
}
'''

t = epc.Test('0113-login-name-one-count.patch', epc.testskip.given('SRC_TREE', 'the login handlers of the real source'))
t.check(sorted(t.files) == ['src/loginlimit.h', 'src/protocolgame.cpp', 'src/protocollogin.cpp'], 'files: %s' % sorted(t.files))
base = epc.new_file('0047-login-failure-limit.patch', 'src/loginlimit.h')
fixed = epc.swap(base, t.files['src/loginlimit.h'])
if t.tree:
    t.check(t.source('src/loginlimit.h') == fixed, 'SRC_TREE holds the header of 0047 with 0113')
with open(os.path.join(epc.HERE, 'loginlimit_test.cpp'), encoding='utf-8') as f:
    t.program('loginlimit_test.cpp', f.read(), {'loginlimit.h': fixed})
t.program('one count for every spelling', '#define VALID\n' + CASES, {'loginlimit.h': fixed})
t.program('the header before the patch', CASES, {'loginlimit.h': base}, good=False)

# both handlers answer such a name like a wrong password, before the limit and before the database is asked
for name in ('protocolgame', 'protocollogin'):
    path = 'src/%s.cpp' % name
    codes = ['\n'.join('\n'.join(n) for _, n in t.files[path])]
    if t.tree:
        codes.append(t.source(path))
    for code in codes:
        ask = code.find('if (!LoginLimit::validName(accountName)) {\n\t\tdisconnectClient("Account name or password is not correct."')
        t.check(0 < ask < code.find('LoginLimit::global().blockedFor(clientIp, accountName'), '%s: refused before the limit' % path)
        t.check(code.count('LoginLimit::validName(') == 1, '%s: asked once' % path)
sys.exit(t.done())
