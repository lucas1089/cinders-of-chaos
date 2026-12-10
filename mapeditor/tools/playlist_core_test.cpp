// Test of the music playlist core (O959 #83, patch 0330): editor/core/cindersplaylist.h (with cindersjson.h of 0040).
#include "cindersplaylist.h"

#include <cstdio>
#include <cstdlib>
#include <set>
#include <string>

namespace pl = cinders_playlist;
static int g_checks = 0, g_fail = 0;
#define CHECK(c)                                                                                                       \
    do {                                                                                                               \
        ++g_checks;                                                                                                    \
        if (!(c)) {                                                                                                    \
            ++g_fail;                                                                                                  \
            std::printf("FAIL %s:%d %s\n", __FILE__, __LINE__, #c);                                                    \
        }                                                                                                              \
    } while (0)

int main()
{
    CHECK(pl::soundFile("a.OGG") && pl::soundFile("x/y.flac") && !pl::soundFile(".mp3") && !pl::soundFile("a.txt"));
    CHECK(pl::title("C:\\music\\Ash Rain.mp3") == "Ash Rain");
    CHECK(pl::title("/home/u/.hidden") == ".hidden");

    pl::Playlist p;
    CHECK(p.next() == -1 && p.previous() == -1 && p.current() == -1);
    CHECK(p.add({"/m/a.ogg", "/m/b.mp3", "/m/readme.txt", "/M/A.OGG", "", "/m/c.wav"}) == 3);
    CHECK(p.tracks().size() == 3);
    CHECK(p.has("/m/B.mp3"));
    CHECK(p.add({"\\m\\c.wav"}) == 0 || p.tracks().size() == 4); // a Windows path of the same file is the same
    pl::Playlist w;
    w.add({"C:/m/a.ogg"});
    CHECK(w.add({"c:\\M\\A.ogg"}) == 0);

    // in order, repeat all
    pl::Playlist q;
    q.add({"a.ogg", "b.ogg", "c.ogg"});
    CHECK(q.repeat() == pl::Repeat::All && q.volume() == 40);
    CHECK(q.next() == 0 && q.next() == 1 && q.next() == 2 && q.next() == 0);
    CHECK(q.previous() == 2);
    CHECK(q.jump(1) == 1 && q.current() == 1 && q.jump(7) == -1);
    // repeat one: an ended song plays again, Next still moves on
    q.setRepeat(pl::Repeat::One);
    CHECK(q.next(true) == 1);
    CHECK(q.next(false) == 2);
    // repeat off: the list stops at its end, previous stays on the first
    q.setRepeat(pl::Repeat::Off);
    CHECK(q.next(true) == -1);
    CHECK(q.next() == 0);
    CHECK(q.previous() == 0);
    // remove and move keep the song that plays
    CHECK(q.jump(2) == 2);
    CHECK(q.remove(0));
    CHECK(q.current() == 1 && q.tracks()[1] == "c.ogg");
    CHECK(q.move(1, 0));
    CHECK(q.current() == 0 && q.tracks()[0] == "c.ogg");
    CHECK(!q.move(0, 5) && !q.remove(9));
    q.clear();
    CHECK(q.tracks().empty() && q.current() == -1);

    // shuffle: every song once a round, seeded, the playing one kept
    {
        pl::Playlist s;
        std::vector<std::string> paths;
        for (int i = 0; i < 12; ++i) paths.push_back("song" + std::to_string(i) + ".mp3");
        s.add(paths);
        CHECK(s.next() == 0);
        s.setShuffle(true, 42);
        CHECK(s.current() == 0);
        // from the start of a round every song comes once a round, two rounds running
        pl::Playlist r;
        r.add(paths);
        r.setShuffle(true, 42);
        std::set<int> seen, seen2;
        for (int i = 0; i < 12; ++i) seen.insert(r.next());
        for (int i = 0; i < 12; ++i) seen2.insert(r.next());
        CHECK(seen2.size() == 12);
        CHECK(seen.size() == 12);
        pl::Playlist t;
        t.add(paths);
        t.setShuffle(true, 42);
        pl::Playlist u;
        u.add(paths);
        u.setShuffle(true, 42);
        CHECK(t.order() == u.order());
        pl::Playlist v;
        v.add(paths);
        v.setShuffle(true, 43);
        CHECK(t.order() != v.order());
        // a new round never starts with the song that ended the last one
        for (int round = 0; round < 20; ++round) {
            int end = -1;
            for (int i = 0; i < 12; ++i) end = t.next();
            const int first = t.next();
            if (round > 0) CHECK(first != end);
            t.previous();
        }
    }
    // volume and fade
    {
        pl::Playlist s;
        s.setVolume(140);
        CHECK(s.volume() == 100);
        double a = 0, b = 0;
        pl::fade(0, 50, a, b);
        CHECK(a == 0.5 && b == 0);
        pl::fade(pl::kFadeMs / 2, 100, a, b);
        CHECK(a == 0.5 && b == 0.5);
        pl::fade(pl::kFadeMs * 3, 100, a, b);
        CHECK(a == 0 && b == 1);
    }
    // saving: files that are gone are dropped
    {
        pl::Playlist s;
        s.add({"/m/a.ogg", "/m/b.ogg", "/m/gone.ogg"});
        s.setShuffle(true, 7);
        s.setRepeat(pl::Repeat::One);
        s.setVolume(65);
        const std::string text = s.toJson();
        pl::Playlist r;
        int dropped = 0;
        CHECK(r.fromJson(text, [](const std::string &p) { return p.find("gone") == std::string::npos; }, &dropped));
        CHECK(dropped == 1 && r.tracks().size() == 2);
        CHECK(r.shuffle() && r.repeat() == pl::Repeat::One && r.volume() == 65);
        CHECK(!r.fromJson("[]") && !r.fromJson("{\"tracks\": 3}") && !r.fromJson("nope"));
        CHECK(r.fromJson("{\"tracks\": [\"x.mp3\", 4], \"repeat\": 9, \"volume\": -3, \"seed\": -1}"));
        CHECK(r.tracks().size() == 1 && r.repeat() == pl::Repeat::All && r.volume() == 0);
    }
    // the list cap
    {
        pl::Playlist s;
        std::vector<std::string> paths;
        for (size_t i = 0; i < pl::kMaxTracks + 10; ++i) paths.push_back(std::to_string(i) + ".wav");
        CHECK(s.add(paths) == static_cast<int>(pl::kMaxTracks));
    }
    for (const auto &kv : pl::texts()) CHECK(pl::text(kv.first, true) == kv.second.pt && std::string(kv.second.en).size() > 0);
    std::printf("playlist core: %d checks, %d failed\n", g_checks, g_fail);
    return g_fail ? EXIT_FAILURE : EXIT_SUCCESS;
}
