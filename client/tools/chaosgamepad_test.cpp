// The controller reader (O1118, client base patch 0271, src/client/chaosgamepad.h). CI cuts the header out of the patch:
// g++ -std=c++17 -Wall -Wextra -Werror -I DIR client/tools/chaosgamepad_test.cpp
// The axis and button numbers, the two Linux layouts, the flat answer, and the real reader on a named pipe that plays the
// kernel's joystick device: events, a quiet moment, unplugged, plugged in again.
#include "chaosgamepad.h"
#include <cstdio>
#include <cstdlib>
#include <sys/stat.h>
using namespace chaos::gamepad;
static int fails = 0, checks = 0;
static void eq(long a, long b, const char* what)
{
    ++checks;
    if (a != b) { ++fails; std::printf("FAIL %s: %ld != %ld\n", what, a, b); }
}
static void put(int fd, int type, int number, int value)
{
    js_event e{};
    e.type = static_cast<__u8>(type); e.number = static_cast<__u8>(number); e.value = static_cast<__s16>(value);
    if (write(fd, &e, sizeof(e)) != sizeof(e)) std::abort();
}
int main()
{
    eq(axis(0), 0, "middle"); eq(axis(32767), 1000, "full right"); eq(axis(-32768), -1000, "full left"); eq(axis(-16384), -500, "half");
    Joystick x;
    for (int n = 0; n < 11; ++n) x.button(n, true);
    eq(x.s.buttons, A | B | X | Y | LB | RB | Back | Start | L3 | R3, "every button of the usual layout");
    x.button(0, false); x.button(40, true); x.button(-1, true);
    eq(x.s.buttons & A, 0, "let go");
    Joystick d;
    d.sony = true;
    d.button(3, true);
    eq(d.s.buttons, X, "square is X"); d.button(2, true); eq(d.s.buttons, X | Y, "triangle is Y"); d.button(9, true); eq(d.s.buttons & Start, Start, "options");
    d.button(6, true); eq(d.s.buttons & Back, 0, "L2 is an axis, not a button");
    d.axisMoved(2, -32767); eq(d.s.lt, 0, "trigger at rest"); d.axisMoved(2, 32767); eq(d.s.lt, 1000, "trigger down");
    d.axisMoved(6, -32767); d.axisMoved(7, 32767); eq(d.s.buttons & (Up | Down | Left | Right), Left | Down, "the cross");
    d.axisMoved(6, 0); eq(d.s.buttons & (Left | Right), 0, "the cross back");
    eq(Joystick::isSony("Sony Interactive Entertainment Wireless Controller"), 1, "a Sony name"); eq(Joystick::isSony("Microsoft X-Box 360 pad"), 0, "another");
    eq(static_cast<long>(flat(State()).size()), 0, "nothing plugged in: nothing");

    char dir[] = "/tmp/padXXXXXX";
    if (!mkdtemp(dir)) return 2;
    const std::string base = std::string(dir) + "/js", node = base + "1";
    Reader r(base);
    eq(r.read(0).connected, 0, "no device");
    mkfifo(node.c_str(), 0600);
    eq(r.read(500).connected, 0, "not looked for again at once");
    int w = open(node.c_str(), O_RDWR);
    put(w, JS_EVENT_BUTTON | JS_EVENT_INIT, 0, 0); put(w, JS_EVENT_BUTTON, 5, 1); put(w, JS_EVENT_AXIS, 1, -32767);
    State s = r.read(kLookEveryMs);
    eq(s.connected, 1, "found in the second place"); eq(s.buttons, RB, "RB"); eq(s.ly, axis(-32767), "the stick up");
    s = r.read(kLookEveryMs + 16);
    eq(s.connected && s.buttons == RB, 1, "a quiet moment keeps the state");
    const std::vector<int> f = flat(s);
    eq(static_cast<long>(f.size()), 7, "seven numbers"); eq(f[0], RB, "the buttons first"); eq(f[2], s.ly, "then the left stick");
    close(w);
    unlink(node.c_str());
    s = r.read(kLookEveryMs + 32);
    eq(s.connected, 0, "unplugged"); eq(s.buttons, 0, "and nothing stays pressed");
    rmdir(dir);
    std::printf("chaosgamepad_test: %d checks, %d failures\n", checks, fails);
    return fails != 0;
}
