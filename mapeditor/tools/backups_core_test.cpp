// Test of the Backup history of the map editor: cindersbackups.h (patch 0304, O956) with cindersbeforeafter.h (0193),
// cindersmapdiff.h (0077), cinderstilecore.h and cindersjson.h (0040). Point names and their reasons, the list of a
// folder (XML files counted with their point, foreign files left out), index.tsv, the count and size caps, the timed
// rule, free names in one second, compare through the Before / After core, the restore plan with locks and a box, and
// the texts in English and pt-BR. Run from the repository root.

#include "cindersbackups.h"

#include <cstdio>
#include <string>
#include <vector>

static int fails = 0;
#define CHECK(cond, what)                                                                                              \
    do {                                                                                                               \
        if (!(cond)) {                                                                                                 \
            ++fails;                                                                                                   \
            std::printf("FAIL %s (line %d)\n", std::string(what).c_str(), __LINE__);                                    \
        }                                                                                                              \
    } while (0)

namespace K = cinders_backups;
namespace D = cinders_mapdiff;

static D::TileRec rec(int x, int y, int z, int ground, std::vector<int> items = {})
{
    D::TileRec t;
    t.x = x;
    t.y = y;
    t.z = z;
    t.ground = ground;
    t.items = std::move(items);
    return t;
}

int main()
{
    // names
    {
        const K::Stamp s{2026, 12, 10, 14, 30, 5};
        CHECK(K::stampText(s) == "20261210-143005", K::stampText(s));
        CHECK(K::baseName(s, K::Reason::Save) == "20261210-143005_save", "base");
        CHECK(K::baseName(s, K::Reason::Timed, 3) == "20261210-143005_timed_3", "same second");
        K::Stamp p;
        K::Reason r;
        std::string base;
        CHECK(K::parseName("20261210-143005_save.otbm", p, r, &base) && r == K::Reason::Save && p.order() == s.order() && base == "20261210-143005_save",
              "parse");
        CHECK(K::parseName("20261210-143005_restore_2", p, r) && r == K::Reason::Restore, "parse with a number");
        CHECK(!K::parseName("20261210-143005_bogus.otbm", p, r), "unknown reason");
        CHECK(!K::parseName("20261310-143005_save.otbm", p, r), "month 13");
        CHECK(!K::parseName("world.otbm", p, r), "the map itself");
        CHECK(!K::parseName("20261210-143005_save_x.otbm", p, r), "bad number");
        CHECK(K::timeText(s) == "2026-12-10 14:30:05", "time text");
    }

    // the list of a folder
    const std::vector<K::FileEntry> files = {
        {"20261210-140000_timed.otbm", 3 * 1024 * 1024}, {"20261210-140000_timed.spawn.xml", 2048}, {"20261210-140000_timed.house.xml", 1024},
        {"20261210-141000_save.otbm", 3 * 1024 * 1024},  {"20261210-142000_manual.otbm", 2 * 1024 * 1024},
        {"20261209-230000_timed.otbm", 4 * 1024 * 1024}, {"notes.txt", 10},
        {"index.tsv", 50},
    };
    const auto index = K::parseIndex("20261210-140000_timed\t120\n20261210-141000_save\t7\r\nbad line\n20261210-142000_manual\tx\n");
    const std::vector<K::Point> points = K::listPoints(files, index);
    {
        CHECK(index.size() == 2, "index lines");
        CHECK(points.size() == 4, "four points");
        CHECK(points[0].base == "20261210-142000_manual" && points[3].base == "20261209-230000_timed", "newest first");
        CHECK(points[2].bytes == 3 * 1024 * 1024 + 3072 && points[2].files.size() == 3, "XML files with their point");
        CHECK(points[2].changed == 120 && points[1].changed == 7 && points[0].changed == -1, "counts from the index");
        const std::string again = K::writeIndex(points);
        CHECK(again == "20261210-140000_timed\t120\n20261210-141000_save\t7\n", again);
    }

    // caps
    {
        K::Settings s;
        s.keep = 2;
        std::vector<std::string> drop = K::prune(points, s);
        CHECK(drop.size() == 2 && drop[0] == "20261209-230000_timed" && drop[1] == "20261210-140000_timed", "count cap: oldest first");
        s.keep = 20;
        s.maxMb = 16;
        CHECK(K::prune(points, s).empty(), "under the size cap");
        std::vector<K::Point> big = points;
        for (K::Point &p : big) p.bytes = 10LL * 1024 * 1024;
        drop = K::prune(big, s);
        CHECK(drop.size() == 3, "size cap keeps the newest");
        big.resize(1);
        big[0].bytes = 900LL * 1024 * 1024;
        CHECK(K::prune(big, s).empty(), "the newest point is never removed");
        s.keep = 0;
        CHECK(K::clampSettings(s).keep == 1, "keep at least one");
    }

    // timed rule and free names
    {
        K::Settings s;
        s.minutes = 10;
        CHECK(K::timedDue(1000, -1, 5, s), "first point once there are edits");
        CHECK(!K::timedDue(1000, -1, 0, s), "no edits, no point");
        CHECK(!K::timedDue(1000 + 599, 1000, 5, s) && K::timedDue(1000 + 600, 1000, 5, s), "ten minutes");
        s.enabled = false;
        CHECK(!K::timedDue(99999, 0, 5, s), "off");
        const K::Stamp st{2026, 12, 10, 14, 10, 0};
        CHECK(K::freeBase(points, st, K::Reason::Save) == "20261210-141000_save_2", "same second, same reason");
        CHECK(K::freeBase(points, st, K::Reason::Manual) == "20261210-141000_manual", "free");
    }

    // compare through the Before / After core
    {
        const std::vector<D::TileRec> point = {rec(10, 10, 7, 100), rec(11, 10, 7, 100, {200}), rec(50, 50, 7, 100)};
        const std::vector<D::TileRec> now = {rec(10, 10, 7, 100), rec(11, 10, 7, 100), rec(12, 10, 7, 101), rec(50, 50, 7, 999)};
        const cinders_beforeafter::Box box = cinders_beforeafter::fit(0, 0, 20, 20, 7);
        const cinders_beforeafter::Count c = K::compareBox(point, now, box);
        CHECK(c.changed == 2, "two tiles changed in the box (the one outside left out): " + std::to_string(c.changed));
    }

    // restore plan
    {
        const std::vector<K::TileHash> point = {{1, 1, 7, 11}, {2, 1, 7, 22}, {3, 1, 7, 33}, {9, 9, 7, 99}};
        const std::vector<K::TileHash> now = {{4, 1, 7, 44}, {2, 1, 7, 22}, {1, 1, 7, 12}, {9, 9, 7, 98}};
        K::RestorePlan rp = K::restorePlan(point, now);
        CHECK(rp.write.size() == 3 && rp.clear.size() == 1 && rp.same == 1 && rp.locked == 0, "whole map");
        CHECK(rp.clear[0].x == 4, "a tile the point has not is cleared");
        rp = K::restorePlan(point, now, [](int x, int, int) { return x == 1; });
        CHECK(rp.write.size() == 2 && rp.locked == 1, "locked tile stays");
        rp = K::restorePlan(point, now, {}, [](int x, int y, int) { return x <= 5 && y <= 5; });
        CHECK(rp.write.size() == 2 && rp.clear.size() == 1, "the box only");
        CHECK(K::fnv("") != 0 && K::fnv("a") != K::fnv("b"), "hash");
        CHECK(K::restoreReport(rp, false, false) == "Restore: 2 tiles written, 1 cleared, 0 locked kept.", K::restoreReport(rp, false, false));
        CHECK(K::restoreReport(rp, true, true) == "Restaurado: 2 tiles escritos, 1 apagados, 0 travados mantidos.", K::restoreReport(rp, true, true));
    }

    // texts
    {
        CHECK(K::sizeText(1500) == "2 KB" && K::sizeText(3 * 1024 * 1024 + 3072) == "3.0 MB", K::sizeText(3 * 1024 * 1024 + 3072));
        const std::string row = K::rowText(points[2], false);
        CHECK(row == "2026-12-10 14:00:00, timed, 120 tiles changed, 3.0 MB", row);
        CHECK(K::rowText(points[0], true) == "2026-12-10 14:20:00, manual, mudanças ?, 2.0 MB", K::rowText(points[0], true));
        CHECK(K::word("restore", true) == "Restaurar" && K::word("zz", true) == "zz", "words");
        CHECK(std::string(K::menuLabel().pt).size() <= 40, "menu label fits");
    }

    if (fails) {
        std::printf("%d failure(s)\n", fails);
        return 1;
    }
    std::printf("backups core: ok\n");
    return 0;
}
