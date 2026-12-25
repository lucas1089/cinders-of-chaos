#!/usr/bin/env python3
"""Guard for engine src-patch 0114: one event is one line of the client guard log, whatever a client typed.

ClientGuard::log wrote the account and character names of an unchecked login packet raw: a new line in a name made a line
of the sender's choice on the console and in clientGuardLogFile. Reads the patch, applies it on its own context and runs
ClientGuard::logText from the patch. SRC_TREE=DIR (a base server folder with every src-patch applied): the real log()
writes its console line and its file, with the patch and without it.
Run: python3 -I server/tools/log_text_patch_test.py"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import engine_patch_check as epc  # noqa: E402

TEXT = r'''
#include <cstdio>
#include <string>
%s
static int bad = 0;
static void want(const std::string& got, const std::string& expected) {
	if (got != expected) { bad = 1; std::printf("FAIL got '%%s', not '%%s'\n", got.c_str(), expected.c_str()); }
}
int main()
{
	want(logText("Victim 01", 64), "Victim 01");
	want(logText("a\r\nb\tc", 64), "a\\x0d\\x0ab\\x09c");
	want(logText("\x1B[2J\x7F", 64), "\\x1b[2J\\x7f");
	want(logText("v\xC3\xAD" "ctim", 64), "v\\xc3\\xadctim");
	want(logText(std::string("a\0b", 3), 64), "a\\x00b");
	want(logText(std::string(64, 'a'), 64), std::string(64, 'a'));
	want(logText(std::string(5000, 'a'), 64), std::string(64, 'a') + "...");
	return bad;
}
'''
# the real log() with stubs; a small format that knows only {:s} and {:d}, all this function uses
LOG = r'''
#include <cstdint>
#include <cstdio>
#include <ctime>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <mutex>
#include <sstream>
#include <string>
namespace fmt {
static void put(std::string&) {}
template <typename T, typename... A> void put(std::string& s, const T& v, const A&... rest) {
	std::ostringstream one; one << v;
	const auto at = s.find('\x02');
	s.replace(at, 1, one.str());
	put(s, rest...);
}
template <typename... A> std::string format(std::string s, const A&... a) {
	for (const char* mark : {"{:s}", "{:d}"}) { for (auto at = s.find(mark); at != s.npos; at = s.find(mark)) { s.replace(at, 4, 1, '\x02'); } }
	put(s, a...);
	return s;
}
}
struct ConfigManager { enum { CLIENT_GUARD_LOG_FILE }; std::string getString(int) const { return "guard/clientguard.log"; } } g_config;
static std::string convertIPToString(uint32_t) { return "10.0.0.1"; }
static bool isOfficialClientId(uint32_t id) { return id >> 16 == 0x4343; }
static int buildOf(uint32_t id) { return id & 0xFFFF; }
static std::mutex logLock;
%s
%s
static int lines(const std::string& text) { int n = 0; for (char c : text) { n += c == '\n'; } return n; }
int main(int, char** argv)
{
	std::filesystem::current_path(std::filesystem::path(argv[0]).parent_path());
	std::ostringstream console;
	auto* old = std::cout.rdbuf(console.rdbuf());
	log("login refused", 1, "x\n[Error - Forged] a line of the sender", "Ana\n[ClientGuard] kicked", 1098, "wrong client");
	log("kicked", 1, "ana", "Ana Lua", 0x434300AF, "no answer");
	std::cout.rdbuf(old);
	std::ifstream in("guard/clientguard.log");
	std::stringstream file; file << in.rdbuf();
	const bool ok = lines(console.str()) == 2 && file.str() == console.str()
		&& console.str().find("ip=10.0.0.1 account=ana character=Ana Lua build 175: no answer\n") != std::string::npos;
	if (!ok) { std::printf("FAIL two events are not two lines:\n%%s", console.str().c_str()); }
	return !ok;
}
'''

t = epc.Test('0114-guard-log-one-line.patch', epc.testskip.given('SRC_TREE', 'the real log function with stubs'))
t.check(sorted(t.files) == ['src/clientguard.cpp', 'src/clientguard.h'], 'files: %s' % sorted(t.files))
helper = epc.function(t.added, 'inline std::string logText(')
t.program('logText', TEXT % helper)
for name in ('account', 'character', 'detail'):
    t.check('logText(%s, ' % name in t.added, 'the log line holds logText(%s)' % name)
if t.tree:
    real = epc.function(t.source('src/clientguard.cpp'), 'void log(const std::string& event')
    t.program('the real log line', LOG % (helper, real))
    t.program('the names as they came', LOG % (t.undo(helper, 'if (c >= 0x20 && c < 0x7F) {', 'if (true) {'), real), good=False)
sys.exit(t.done())
