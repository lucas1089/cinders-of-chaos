// Test of the map error rules of the editor's error panel (O837): cindersmaplint.h, cut from
// mapeditor/patches/0044-map-lint-core.patch (with cindersjson.h and cinderstilecore.h of 0040), on the shared
// vectors mapeditor/tools/map_lint_vectors.json. map_lint_vectors_test.py runs the Python audits
// (server/tools/audit_map_tiles.py, audit_houses.py) on the same file, so both sides find the same things.
// Run from the repository root.

#include "cindersjson.h"
#include "cindersmaplint.h"

#include <cstdio>
#include <fstream>
#include <sstream>
#include <string>

static int fails = 0;
#define CHECK(cond, what)                                                                                              \
    do {                                                                                                               \
        if (!(cond)) {                                                                                                 \
            ++fails;                                                                                                   \
            std::printf("FAIL %s (line %d)\n", std::string(what).c_str(), __LINE__);                                    \
        }                                                                                                              \
    } while (0)

namespace J = cinders_json;
namespace L = cinders_maplint;

static std::string readFile(const std::string &path)
{
    std::ifstream f(path, std::ios::binary);
    std::stringstream ss;
    ss << f.rdbuf();
    return ss.str();
}

static std::string joined(const std::vector<std::string> &v)
{
    std::string s;
    for (const auto &x : v) s += x + "; ";
    return s;
}

int main()
{
    J::Value vec;
    std::string err;
    CHECK(J::parse(readFile("mapeditor/tools/map_lint_vectors.json"), vec, &err), "the vectors parse: " + err);

    L::MemoryItems items;
    if (const J::Value *facts = vec.get("facts"))
        for (const auto &kv : facts->obj) {
            L::ItemFacts f;
            f.known = kv.second.boolOr("known", false);
            f.ground = kv.second.boolOr("ground", false);
            f.solid = kv.second.boolOr("solid", false);
            f.door = kv.second.boolOr("door", false);
            f.teleport = kv.second.boolOr("teleport", false);
            f.roof = kv.second.boolOr("roof", false);
            f.dup = kv.second.boolOr("dup", false);
            items.facts_[std::stoi(kv.first)] = f;
        }
    CHECK(items.facts_.size() >= 10, "the item facts are there");

    L::Tables tables;
    if (const J::Value *t = vec.get("tables")) {
        for (const auto &row : t->get("borders")->arr) {
            L::Tables::Piece p;
            p.name = row.arr[1].str;
            for (const auto &g : row.arr[2].arr) p.overGrounds.insert(g.asInt());
            tables.borders[row.arr[0].asInt()].push_back(p);
        }
        for (const auto &row : t->get("walls")->arr) tables.walls[row.arr[0].asInt()] = {row.arr[1].str, row.arr[2].str};
    }

    int cases = 0, findings = 0;
    std::vector<std::string> codesSeen;
    for (const auto &c : vec.get("cases")->arr) {
        ++cases;
        const std::string name = c.stringOr("name", "?");
        L::MemoryTiles tiles;
        for (const auto &row : c.get("tiles")->arr) {
            const J::Value *at = row.get("at");
            L::LintTile &t = tiles.put(at->arr[0].asInt(), at->arr[1].asInt(), at->arr[2].asInt());
            for (const auto &i : row.get("items")->arr) t.items.push_back(i.asInt());
            t.house = row.intOr("house", 0);
            t.flags = static_cast<uint32_t>(row.intOr("flags", 0));
            if (const J::Value *tele = row.get("tele"))
                for (const auto &tp : tele->arr)
                    t.teleports.emplace_back(tp.arr[0].asInt(), tp.arr[1].asInt(), tp.arr[2].asInt(), tp.arr[3].asInt());
        }
        L::Linter lint(tiles, items, tables);
        std::vector<std::string> got;
        for (const L::Finding &f : lint.lintTiles()) got.push_back(L::line(f));
        std::sort(got.begin(), got.end());
        std::vector<std::string> want;
        for (const auto &e : c.get("expect")->arr) want.push_back(e.str);
        CHECK(got == want, name + ": C++ found [" + joined(got) + "], the vectors say [" + joined(want) + "]");
        findings += static_cast<int>(got.size());
        for (const auto &s : got) codesSeen.push_back(s.substr(0, s.find(' ')));
        if (const J::Value *hs = c.get("houses")) {
            std::vector<L::HouseRow> rows;
            for (const auto &h : hs->arr) {
                L::HouseRow r;
                r.id = h.intOr("id", 0);
                r.name = h.stringOr("name", "");
                r.ex = h.get("entry")->arr[0].asInt();
                r.ey = h.get("entry")->arr[1].asInt();
                r.ez = h.get("entry")->arr[2].asInt();
                rows.push_back(r);
            }
            std::vector<std::string> hg;
            for (const L::HouseFinding &f : lint.lintHouses(rows)) hg.push_back(f.code + " house=" + std::to_string(f.house));
            std::sort(hg.begin(), hg.end());
            std::vector<std::string> hw;
            for (const auto &e : c.get("expect_houses")->arr) hw.push_back(e.str);
            CHECK(hg == hw, name + ": houses [" + joined(hg) + "], the vectors say [" + joined(hw) + "]");
            findings += static_cast<int>(hg.size());
            for (const auto &s : hg) codesSeen.push_back(s.substr(0, s.find(' ')));
        }
        // the box filter keeps the findings inside it only
        if (name == "tile_faults") {
            const auto boxed = lint.lintTiles([](int x, int, int) { return x >= 140 && x <= 144; });
            CHECK(boxed.size() == 1 && boxed[0].code == "DUP_ITEM", "a box keeps one finding");
            const auto all = lint.lintTiles();
            bool ordered = true;
            for (size_t i = 1; i < all.size(); ++i)
                if (std::make_tuple(all[i].z, all[i].y, all[i].x) < std::make_tuple(all[i - 1].z, all[i - 1].y, all[i - 1].x))
                    ordered = false;
            CHECK(ordered && all.front().z == 6, "findings come by floor, then y, then x");
            CHECK(all.front().fix == "support-or-remove-roof", "a finding carries its fix class");
        }
    }
    CHECK(cases == 4 && findings == 33, "4 cases, 33 findings: " + std::to_string(cases) + ", " + std::to_string(findings));
    for (const auto &c : L::tileCodes())
        CHECK(std::find(codesSeen.begin(), codesSeen.end(), c) != codesSeen.end(), "code covered: " + c);
    for (const auto &c : L::houseCodes())
        CHECK(std::find(codesSeen.begin(), codesSeen.end(), c) != codesSeen.end(), "code covered: " + c);
    for (const auto &c : L::tileCodes())
        CHECK(std::string(L::labelOf(c).en).size() > 5 && std::string(L::labelOf(c).pt).size() > 5 && !L::fixOf(c).empty(),
              "label and fix: " + c);
    for (const auto &c : L::houseCodes())
        CHECK(std::string(L::labelOf(c).pt).size() > 5, "pt-BR label: " + c);
    L::Finding tp{"BLOCKED_TELEPORT", 1, 2, 7, 400, (7LL << 32) | (3000LL << 16) | 3000, ""};
    CHECK(L::idsText(tp) == "400>3000,3000,7", "the teleport ids text");

    if (fails) {
        std::printf("%d failure(s)\n", fails);
        return 1;
    }
    std::printf("map lint core: %d cases, %d findings as the Python audits give them\n", cases, findings);
    return 0;
}
