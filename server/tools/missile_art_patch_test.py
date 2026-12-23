#!/usr/bin/env python3
"""Guard for engine src-patch 0107: the send offset of a missile's art, decided per connection (F2, owner 2026-12-22).

Without a source tree: the files the patch touches, that it only adds lines (so every function that sent a missile before is
the same text), symmetric hunks, and the patch applied to files rebuilt from its own context, in pure Python and with the
patch program (--fuzz=0) when there is one.
SRC_TREE=DIR (a base server folder with 0001-0106, 0107 applied or not; ci.yml, job live-pair, makes one from windows-assets)
also cuts the real functions out of that tree (Game::addDistanceEffect, the missile swap of 0045, the fallbacks of 0094,
Player / ProtocolGame::sendDistanceShoot, the two Lua methods), compiles them with stubs in place of the network, the map and
Lua, and reads the packets:
  - every plain send (8 headings, both kinds of client, one-byte and wide ids, swapped ids, one viewer) writes the same bytes
    before and after the patch;
  - one shot of sendMissileArt seen by both kinds of client: the missile on the moved line for one, the fallback on the plain
    line for the other.
The compiler is g++, or cl on Windows (run it from a Visual Studio prompt).

Run: python3 -I server/tools/missile_art_patch_test.py
"""
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(os.path.join(HERE, '..', '..', 'tools', 'ci'))
import testskip  # noqa: E402

PATCHES = os.path.join(HERE, '..', 'src-patches')
NAME = '0107-missile-art-offset.patch'
FILES = ['src/game.h', 'src/game.cpp', 'src/player.h', 'src/protocolgame.h', 'src/protocolgame.cpp', 'src/luascript.h',
         'src/luascript.cpp', 'src/chaosmissileart.h']
FAILS = []


def check(ok, what):
    if not ok:
        FAILS.append(what)
        print('FAIL:', what, file=sys.stderr)


def read(path):
    with open(path, encoding='utf-8', newline='') as f:
        return f.read()


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)


def parse(text):
    """{file: [(old lines, new lines, kinds)]} of the patch"""
    out, hunk = {}, None
    for line in text[text.index('diff --git'):].splitlines():
        m = re.match(r'diff --git a/(\S+) b/\S+$', line)
        if m:
            out[m.group(1)], hunk = [], None
            cur = out[m.group(1)]
        elif line.startswith('@@ '):
            hunk = ([], [], [])
            cur.append(hunk)
        elif hunk is not None:
            hunk[2].append(line[:1])
            if line[:1] in (' ', '-'):
                hunk[0].append(line[1:])
            if line[:1] in (' ', '+'):
                hunk[1].append(line[1:])
    return out


def swap(text, hunks, back=False):
    """text with each hunk applied (or taken back) at its one exact match; None when a hunk has no match or more than one"""
    lines = text.split('\n')
    for old, new, _ in hunks:
        if back:
            old, new = new, old
        at = [i for i in range(len(lines) - len(old) + 1) if lines[i:i + len(old)] == old]
        if len(at) != 1:
            return None
        lines[at[0]:at[0] + len(old)] = new
    return '\n'.join(lines)


# ---------------------------------------------------------------------------------------------------- the real code
STUBS = r"""
#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <map>
#include <string>
#include <vector>
#include "chaoswidemissile.h"
#ifdef PATCHED
#include "chaosmissileart.h"
#endif

struct Position {
	uint16_t x = 0, y = 0;
	uint8_t z = 0;
	Position() = default;
	Position(uint16_t x, uint16_t y, uint8_t z) : x(x), y(y), z(z) {}
};
enum ShootType_t : uint16_t {};

struct NetworkMessage {
	std::string bytes;
	void addByte(uint8_t v) { bytes += static_cast<char>(v); }
	template <typename T> void add(T v) { for (std::size_t i = 0; i < sizeof(T); ++i) addByte(static_cast<uint8_t>(v >> (8 * i))); }
	void addPosition(const Position& p) { add<uint16_t>(p.x); add<uint16_t>(p.y); addByte(p.z); }
};

struct ProtocolGame {
	bool chaosWideMissiles = false;
	std::vector<std::string> out;
	void writeToOutputBuffer(const NetworkMessage& msg) { out.push_back(msg.bytes); }
	void sendDistanceShoot(const Position& from, const Position& to, uint16_t type);
#ifdef PATCHED
	void sendDistanceShoot(const Position& from, const Position& to, uint16_t type, const ChaosMissileArt::Art& art);
#endif
};

struct Player;
struct Creature {
	virtual ~Creature() = default;
	virtual Player* getPlayer() { return nullptr; }
};
struct Player : Creature {
	ProtocolGame* client = nullptr;
	Player* getPlayer() override { return this; }
@PLAYER@
};

struct SpectatorVec : std::vector<Creature*> {
	void addSpectators(const SpectatorVec& other)
	{
		for (Creature* c : other) {
			if (std::find(begin(), end(), c) == end()) {
				push_back(c);
			}
		}
	}
};
struct Map {
	SpectatorVec all;
	std::vector<Position> asked;
	void getSpectators(SpectatorVec& out, const Position& pos, bool, bool)
	{
		asked.push_back(pos);
		out.addSpectators(all);
	}
};
struct Game {
	Map map;
	void addDistanceEffect(const Position& fromPos, const Position& toPos, uint16_t effect);
	static void addDistanceEffect(const SpectatorVec& spectators, const Position& fromPos, const Position& toPos, uint16_t effect);
#ifdef PATCHED
	void addDistanceEffect(const Position& fromPos, const Position& toPos, uint16_t effect, const ChaosMissileArt::Art& art);
	static void addDistanceEffect(const SpectatorVec& spectators, const Position& fromPos, const Position& toPos, uint16_t effect,
	                              const ChaosMissileArt::Art& art);
#endif
	static void setMissileOverride(uint16_t stock, uint16_t missile, int8_t dx, int8_t dy);
	static bool setMissileFallback(int64_t id, int64_t fallback);
	static uint16_t getMissileFallback(uint16_t id);
} g_game;

// the Lua stack: positions, numbers, a player
struct Value {
	Position pos;
	double num = 0;
	Player* player = nullptr;
	bool isNum = false;
	Value(const Position& p) : pos(p) {}
	Value(double n) : num(n), isNum(true) {}
	Value(int n) : num(n), isNum(true) {}
	Value(Player* p) : player(p) {}
};
struct lua_State { std::vector<Value> args; };
static int lua_gettop(lua_State* L) { return static_cast<int>(L->args.size()); }
static bool isNumber(lua_State* L, int i) { return i <= lua_gettop(L) && L->args[i - 1].isNum; }
template <typename T> T getNumber(lua_State* L, int i) { return static_cast<T>(static_cast<int64_t>(L->args.at(i - 1).num)); }
static const Position& getPosition(lua_State* L, int i) { return L->args.at(i - 1).pos; }
static Player* getPlayer(lua_State* L, int i) { return L->args.at(i - 1).player; }
static void pushBoolean(lua_State*, bool) {}
struct LuaScriptInterface {
	static int luaPositionSendDistanceEffect(lua_State* L);
	static int luaPositionSendMissileArt(lua_State* L);
};
"""

MAIN = r"""
static ProtocolGame wideClient, byteClient;
static Player wide, narrow, offline;

static std::string hex(const std::string& s)
{
	std::string out;
	char b[4];
	for (unsigned char c : s) {
		std::snprintf(b, sizeof(b), "%02x", c);
		out += b;
	}
	return out;
}

// what each client got since the last call
static std::string take()
{
	std::string out = "wide";
	for (const std::string& p : wideClient.out) out += " " + hex(p);
	out += " byte";
	for (const std::string& p : byteClient.out) out += " " + hex(p);
	wideClient.out.clear();
	byteClient.out.clear();
	return out;
}

static std::string plain(const Position& from, const Position& to, int id, Player* who = nullptr)
{
	lua_State L{{from, to, id}};
	if (who) L.args.push_back(who);
	LuaScriptInterface::luaPositionSendDistanceEffect(&L);
	return take();
}

static const int STEP[8][2] = {{0, -1}, {1, 0}, {0, 1}, {-1, 0}, {-1, 1}, {1, 1}, {-1, -1}, {1, -1}};

#ifdef PATCHED
static int fails = 0;
static void eq(const std::string& a, const std::string& b, const std::string& what)
{
	if (a != b) {
		++fails;
		std::fprintf(stderr, "FAIL: %s: got %s, want %s\n", what.c_str(), a.c_str(), b.c_str());
	}
}

static std::string art(const Position& from, const Position& to, int id, double dx, double dy, int fb, Player* who = nullptr)
{
	lua_State L{{from, to, id, dx, dy, fb}};
	if (who) L.args.push_back(who);
	LuaScriptInterface::luaPositionSendMissileArt(&L);
	return take();
}

static std::string packet(const Position& from, const Position& to, int id, bool word)
{
	NetworkMessage m;
	m.addByte(0x85);
	m.addPosition(from);
	m.addPosition(to);
	if (word) m.add<uint16_t>(static_cast<uint16_t>(id)); else m.addByte(static_cast<uint8_t>(id));
	return hex(m.bytes);
}

static Position by(const Position& p, int d) { return Position(static_cast<uint16_t>(p.x + d), static_cast<uint16_t>(p.y + d), p.z); }

static void patched()
{
	// one shot, both kinds of client looking, every heading, next to the origin and 7 tiles off, on any origin
	Game::setMissileFallback(299, 36);
	for (const Position& from : {Position(1000, 1000, 7), Position(32000, 200, 12), Position(20, 20, 0)}) {
		for (int d = 0; d < 8; ++d) {
			for (int far : {1, 2, 7}) {
				const Position to(static_cast<uint16_t>(from.x + STEP[d][0] * far), static_cast<uint16_t>(from.y + STEP[d][1] * far), from.z);
				g_game.map.asked.clear();
				eq(art(from, to, 299, 1, 1, 36), "wide " + packet(by(from, 1), by(to, 1), 299, true) + " byte " + packet(from, to, 36, false),
				   "one shot, two viewers, heading " + std::to_string(d));
				if (g_game.map.asked.size() != 2 || g_game.map.asked[0].x != from.x || g_game.map.asked[1].x != to.x || g_game.map.asked[1].y != to.y) {
					eq("other", "the plain line", "the viewers");
				}
				eq(art(from, to, 299, 0, 0, 0), plain(from, to, 299), "no offset is the plain send");
				eq(art(from, to, 12, 0, 0, 0), plain(from, to, 12), "no offset is the plain send, one-byte id");
				eq(art(from, to, 299, 1, 1, 36, &wide), "wide " + packet(by(from, 1), by(to, 1), 299, true) + " byte", "one viewer, wide");
				eq(art(from, to, 299, 1, 1, 36, &narrow), "wide byte " + packet(from, to, 36, false), "one viewer, one byte");
			}
		}
	}
	const Position a(100, 100, 7), b(105, 103, 7);
	// an id up to 255 is drawn by every client, so both get the offset
	eq(art(a, b, 200, 1, 1, 0), "wide " + packet(by(a, 1), by(b, 1), 200, true) + " byte " + packet(by(a, 1), by(b, 1), 200, false), "a one-byte id");
	// the fallback: the send's own first, else the table; none at all: nothing. The table is never written
	eq(art(a, b, 299, 1, 1, 11, &narrow), "wide byte " + packet(a, b, 11, false), "the fallback of the send");
	eq(art(a, b, 299, 1, 1, 0, &narrow), "wide byte " + packet(a, b, 36, false), "the table's fallback");
	eq(art(a, b, 300, 1, 1, 0, &narrow), "wide byte", "no fallback: dropped");
	eq(art(a, b, 300, 1, 1, 9, &narrow), "wide byte " + packet(a, b, 9, false), "a fallback for one send");
	eq(art(a, b, 300, 1, 1, 0, &narrow), "wide byte", "is gone after it");
	eq(std::to_string(Game::getMissileFallback(299)), "36", "the table is as it was");
	// the edge of the map: both ends or none
	for (const auto& ends : {std::make_pair(Position(65534, 50, 7), Position(65530, 50, 7)), std::make_pair(Position(65530, 50, 7), Position(65534, 50, 7)),
	                         std::make_pair(Position(50, 65530, 7), Position(50, 65534, 7)), std::make_pair(Position(65535, 65535, 7), Position(65530, 65530, 7))}) {
		eq(art(ends.first, ends.second, 299, 1, 1, 36), plain(ends.first, ends.second, 299), "an end off the map: the plain send");
	}
	eq(art(Position(65533, 9, 7), Position(65530, 9, 7), 299, 1, 1, 36, &wide),
	   "wide " + packet(Position(65534, 10, 7), Position(65531, 10, 7), 299, true) + " byte", "65534 is on the map");
	eq(art(a, b, 299, 40000, 1, 36), plain(a, b, 299), "an offset no art has");
	// a missile swapped by 0045 is another picture: the swap's offset, not this one's
	Game::setMissileOverride(299, 301, -1, 0);
	Game::setMissileFallback(301, 5);
	eq(art(a, b, 299, 1, 1, 36), plain(a, b, 299), "a swapped missile goes the plain way");
	eq(plain(a, b, 299), "wide " + packet(Position(99, 100, 7), Position(104, 103, 7), 301, true) + " byte " + packet(Position(99, 100, 7), Position(104, 103, 7), 5, false), "the swap");
	Game::setMissileOverride(299, 0, 0, 0);
}
#endif

int main()
{
	wideClient.chaosWideMissiles = true;
	wide.client = &wideClient;
	narrow.client = &byteClient;
	static Creature monster;
	g_game.map.all.push_back(&monster);
	g_game.map.all.push_back(&wide);
	g_game.map.all.push_back(&narrow);
	g_game.map.all.push_back(&offline);
	const int ids[] = {1, 12, 200, 255, 256, 299, 338, 419, 443, 65535};
	for (int state = 0; state < 3; ++state) {
		if (state == 1) {
			for (int id : {256, 299, 338, 443}) Game::setMissileFallback(id, id % 50 + 1);
		} else if (state == 2) {
			Game::setMissileOverride(12, 299, 1, 1);   // a stock missile swapped for a wide one
			Game::setMissileOverride(200, 40, -1, 0);  // and for a one-byte one
			Game::setMissileOverride(338, 339, 0, 1);  // a wide one swapped
		}
		for (const Position& from : {Position(1000, 1000, 7), Position(0, 0, 0), Position(65535, 65535, 15)}) {
			for (int d = 0; d < 8; ++d) {
				for (int far : {1, 5}) {
					const Position to(static_cast<uint16_t>(from.x + STEP[d][0] * far), static_cast<uint16_t>(from.y + STEP[d][1] * far), from.z);
					for (int id : ids) {
						std::printf("%d %d %s\n", state, id, plain(from, to, id).c_str());
						std::printf("%s\n", plain(from, to, id, &wide).c_str());
						std::printf("%s\n", plain(from, to, id, &narrow).c_str());
						g_game.addDistanceEffect(from, to, static_cast<uint16_t>(id)); // as combat and monsters call it
						std::printf("%s\n", take().c_str());
					}
				}
			}
		}
	}
#ifdef PATCHED
	Game::setMissileOverride(12, 0, 0, 0);
	Game::setMissileOverride(200, 0, 0, 0);
	Game::setMissileOverride(338, 0, 0, 0);
	patched();
	return fails ? 1 : 0;
#else
	return 0;
#endif
}
"""


def cut(source, head, tail, count=1):
    """the pieces of source from each line starting with head to the first tail after it"""
    out, at = [], 0
    while True:
        i = source.find(head, at)
        if i < 0:
            break
        at = source.index(tail, i) + len(tail)
        out.append(source[i:at])
    check(len(out) == count, '%d of %r in the tree (got %d)' % (count, head.strip(), len(out)))
    return '\n'.join(out)


def real_code(src, patched):
    """one C++ file: the stubs with the real functions of the tree"""
    n = 2 if patched else 1
    game, end = src['src/game.cpp'], '\n}\n'
    space = game[game.index('struct ChaosFxOverride {'):game.index('\n}\n}\n', game.index('Position chaosShifted(')) + 5]
    player = cut(src['src/player.h'], '\t\tvoid sendDistanceShoot(', '\n\t\t}\n', n)
    body = ['namespace {', space]
    for head in ('void Game::setMissileOverride(', 'bool Game::setMissileFallback(', 'uint16_t Game::getMissileFallback('):
        body.append(cut(game, head, end))
    body.append(cut(game, 'void Game::addDistanceEffect(', end, 2 * n))
    body.append(cut(src['src/protocolgame.cpp'], 'void ProtocolGame::sendDistanceShoot(', end, n))
    body.append(cut(src['src/luascript.cpp'], 'int LuaScriptInterface::luaPositionSendDistanceEffect(', end))
    if patched:
        body.append(cut(src['src/luascript.cpp'], 'int LuaScriptInterface::luaPositionSendMissileArt(', end))
    return ('#define PATCHED\n' if patched else '') + STUBS.replace('@PLAYER@', player) + '\n'.join(body) + MAIN


def run_real(code, headers, td, name, compiler):
    """(exit code, stdout, stderr); exit 2 = does not compile"""
    d = os.path.join(td, name)
    for path, text in headers.items():
        write(os.path.join(d, path), text)
    write(os.path.join(d, 'main.cpp'), code)
    exe = os.path.join(d, 'main.exe')
    if compiler.lower().replace('.exe', '').endswith('g++'):
        cmd = ['g++', '-std=c++17', '-Wall', '-Wextra', '-Werror', '-Wno-unused-function', '-pedantic', 'main.cpp', '-o', exe]
    else:
        cmd = ['cl', '/nologo', '/std:c++17', '/EHsc', '/W3', '/WX', '/wd4505', '/utf-8', 'main.cpp', '/Fe:' + exe]
    r = subprocess.run(cmd, cwd=d, capture_output=True, text=True, errors='replace')
    if r.returncode:
        return 2, r.stdout, r.stderr
    r = subprocess.run([exe], capture_output=True, text=True)
    return r.returncode, r.stdout, r.stderr


def check_tree(tree, parts):
    before, after = {}, {}
    for path in FILES[:-1]:
        text = read(os.path.join(tree, *path.split('/')))
        new = swap(text, parts[path])
        if new is not None and '0107' not in text:
            before[path], after[path] = text, new
        else:
            before[path], after[path] = swap(text, parts[path], back=True), text
        check(before[path] is not None, 'SRC_TREE: %s neither takes the patch nor holds it' % path)
    if FAILS:
        return
    check(all('0107' not in t for t in before.values()), 'SRC_TREE: nothing of 0107 before the patch')
    # no other place writes the missile packet, so nothing goes round the per-client choice
    writers = [f for f in sorted(os.listdir(os.path.join(tree, 'src'))) if f.endswith(('.cpp', '.h'))
               and 'msg.addByte(0x85)' in read(os.path.join(tree, 'src', f))]
    check(writers == ['protocolgame.cpp'], 'one writer of packet 0x85 (got %s)' % writers)
    compiler = testskip.which('g++', 'cl', part='the real code before and after')
    if not compiler:
        return
    headers = {'chaoswidemissile.h': read(os.path.join(tree, 'src', 'chaoswidemissile.h'))}
    with tempfile.TemporaryDirectory() as td:
        rc, old, err = run_real(real_code(before, False), headers, td, 'before', compiler)
        check(rc == 0, 'real code before the patch (exit %d): %s' % (rc, old[-2000:] + err if rc == 2 else err))
        headers['chaosmissileart.h'] = '\n'.join(parts[FILES[-1]][0][1]) + '\n'
        rc, new, err = run_real(real_code(after, True), headers, td, 'after', compiler)
        check(rc == 0, 'real code after the patch (exit %d): %s' % (rc, new[-2000:] + err if rc == 2 else err))
    lines = old.splitlines()
    check(len(lines) == 3 * 3 * 8 * 2 * 10 * 4 and sum(' 85' in l for l in lines) > len(lines) * 0.8, 'the plain sends were made (%d)' % len(lines))
    check(old == new, 'every plain send writes the same bytes before and after the patch')
    if not FAILS:
        print('real missile code compiled and run: %d plain sends byte for byte the same, the moved ones per client' % len(lines))


def main():
    found = sorted(f for f in os.listdir(PATCHES) if f.startswith('0107-'))
    check(found == [NAME], 'only %s has number 0107 (got %s)' % (NAME, found))
    path = os.path.join(PATCHES, NAME)
    text = read(path)
    check('\r' not in text, 'LF line endings')
    parts = parse(text)
    check(list(parts) == FILES, 'the files the patch touches (got %s)' % list(parts))
    for name, hunks in parts.items():
        for old, new, kinds in hunks:
            check('-' not in kinds, '%s: the patch only adds lines, so no missile sent before changes' % name)
            if name == FILES[-1]:
                continue
            lead = next(i for i, k in enumerate(kinds) if k != ' ')
            trail = next(i for i, k in enumerate(reversed(kinds)) if k != ' ')
            check(lead == trail >= 2, '%s: symmetric context (%d, %d)' % (name, lead, trail))
    header = '\n'.join(parts[FILES[-1]][0][1])
    check('#include "' not in header, 'chaosmissileart.h includes no engine header (pure)')
    lua = '\n'.join(parts['src/luascript.cpp'][0][1])
    check('registerMethod("Position", "sendMissileArt", LuaScriptInterface::luaPositionSendMissileArt);' in lua,
          'the method the door asks for (data/lib/chaos_new_spell_fx.lua)')
    door = read(os.path.join(HERE, '..', 'data', 'lib', 'chaos_new_spell_fx.lua'))
    check('sendMissileArt(to, id, dx, dy, m.fb)' in door, 'the door calls it with the arguments in the order the engine reads')

    # the patch on files rebuilt from its own context
    with tempfile.TemporaryDirectory() as td:
        want = {}
        for name, hunks in parts.items():
            if name == FILES[-1]:
                want[name] = '\n'.join(hunks[0][1]) + '\n'
                continue
            base = ''.join('// filler %d\n%s\n' % (i, '\n'.join(h[0])) for i, h in enumerate(hunks)) + '// end\n'
            want[name] = swap(base, hunks)
            check(want[name] is not None and swap(want[name], hunks, back=True) == base, name + ': applies on its own context and comes off again')
            write(os.path.join(td, *name.split('/')), base)
        if testskip.which('patch', part='the patch program on the rebuilt files'):
            r = subprocess.run(['patch', '-d', td, '-p1', '--fuzz=0', '--binary', '-s', '-i', os.path.abspath(path)], capture_output=True, text=True)
            check(r.returncode == 0, 'applies with --fuzz=0: ' + r.stdout + r.stderr)
            if r.returncode == 0:
                check(all(read(os.path.join(td, *n.split('/'))) == t for n, t in want.items()), 'the patch program gives the same files')

    tree = testskip.given('SRC_TREE', 'the run on the real server tree')
    if tree:
        check_tree(tree, parts)

    if FAILS:
        print('%d failure(s)' % len(FAILS))
        return 1
    print('missile_art_patch_test: OK')
    return 0


if __name__ == '__main__':
    sys.exit(main())
