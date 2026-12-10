// Test of the structural Auto learn of the map editor: cindersautolearn.h (patch 0300, O956) with cindersautoanalyze.h
// (0172), cindershuntzone.h (0073), cinderstilecore.h and cindersjson.h (0040). Ground kinds by item name as the world
// learner has them, the chunk rules and their order, the confidence, hunts by monsters, regions joined by their sides,
// the suggested prompts in English and pt-BR, the overlay colours and the texts. Run from the repository root.

#include "cindersautolearn.h"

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

namespace A = cinders_autolearn;

// fills chunk (cx, cy, z) with ground tiles; every k-th tile (k > 0) gets the feature set by `mark`
template <typename F>
static void fill(A::Accum &acc, int cx, int cy, int z, A::Ground g, int every, F mark, int count = A::kChunk * A::kChunk)
{
    int i = 0;
    for (int y = 0; y < A::kChunk; ++y)
        for (int x = 0; x < A::kChunk; ++x, ++i) {
            if (i >= count) return;
            A::Tile t;
            t.x = cx * A::kChunk + x;
            t.y = cy * A::kChunk + y;
            t.z = z;
            t.ground = true;
            t.kind = g;
            if (every > 0 && i % every == 0) mark(t);
            acc.add(t);
        }
}
static void plain(A::Accum &acc, int cx, int cy, int z, A::Ground g, int count = A::kChunk * A::kChunk)
{
    fill(acc, cx, cy, z, g, 0, [](A::Tile &) {}, count);
}

int main()
{
    // ground kinds by the items.xml name, first match
    {
        CHECK(A::groundKind("lava", false) == A::Ground::Lava, "lava");
        CHECK(A::groundKind("sewer floor", false) == A::Ground::Sewer, "sewer before built");
        CHECK(A::groundKind("swamp", false) == A::Ground::Swamp, "swamp");
        CHECK(A::groundKind("water", true) == A::Ground::WaterDeep, "deep water blocks");
        CHECK(A::groundKind("shallow water", false) == A::Ground::WaterShallow, "shallow water");
        CHECK(A::groundKind("rock face", false) == A::Ground::Mountain, "rock face");
        CHECK(A::groundKind("cobblestone", false) == A::Ground::Road, "road");
        CHECK(A::groundKind("muddy floor", false) == A::Ground::Cave, "cave before built");
        CHECK(A::groundKind("wooden floor", false) == A::Ground::Built, "built");
        CHECK(A::groundKind("grass", false) == A::Ground::Plain, "plain");
        CHECK(A::groundKind("", false) == A::Ground::Plain, "no name");
        CHECK(A::groundKind("Mudslide", false) == A::Ground::Plain, "whole words only");
        CHECK(A::isTree("an oak tree") && !A::isTree("treeless"), "trees");
        CHECK(A::isMountainWall("rocks") && A::isWall("stone wall") && !A::isWall("wallet"), "walls");
    }

    // one chunk per rule
    {
        A::ChunkCounts c;
        c.n = 1024;
        c.f[A::FHouse] = 52; // 5.1 %
        A::Verdict v = A::classify(c, 7);
        CHECK(v.cls == A::Cls::City && v.kind == A::Kind::City, "city by houses");
        CHECK(v.conf > 0.55 && v.conf < 0.6, "just over the threshold: about 0.55");
        c.f[A::FHouse] = 700;
        v = A::classify(c, 7);
        CHECK(v.cls == A::Cls::HouseBlock && v.conf > 0.99, "house block, sure");
        c.f[A::FHouse] = 52;
        v = A::classify(c, 8);
        CHECK(v.cls == A::Cls::Cave && v.kind == A::Kind::Cave, "city rules are for the surface only");
        c.f[A::FTemple] = 30;
        CHECK(A::classify(c, 7).cls == A::Cls::Temple, "temple first");

        A::ChunkCounts f;
        f.n = 1024;
        f.f[A::FTree] = 200;
        v = A::classify(f, 6);
        CHECK(v.cls == A::Cls::Forest && v.kind == A::Kind::Biome, "forest above the ground floor too");
        A::ChunkCounts p;
        p.n = 1024;
        v = A::classify(p, 7);
        CHECK(v.cls == A::Cls::Plain && v.conf > 0.64 && v.conf < 0.66, "plain fallback 0.35 + 0.3");
        A::ChunkCounts e;
        e.n = 40; // under 5 %
        CHECK(A::classify(e, 7).kind == A::Kind::Void, "void");
        A::ChunkCounts s;
        s.n = 1024;
        s.f[A::FWet] = 200;
        s.f[A::FBuilt] = 300;
        CHECK(A::classify(s, 9).cls == A::Cls::Sewer, "sewer by wet and built under");
        CHECK(A::classify(s, 7).cls == A::Cls::Dungeon || A::classify(s, 7).cls == A::Cls::Plain, "no sewer above");
        A::ChunkCounts small;
        small.n = 128;
        const double a = A::classify(small, 7).conf;
        CHECK(a < A::classify(p, 7).conf, "fewer ground tiles, less sure");
    }

    // hunts: monsters outside a city
    {
        A::ChunkCounts c;
        c.n = 1024;
        c.monsters = 8;
        A::Verdict v = A::classify(c, 7);
        CHECK(v.kind == A::Kind::Hunt && v.cls == A::Cls::Plain, "a hunt keeps its class");
        CHECK(v.conf > 0.84 && v.conf < 0.86, "0.45 + 0.05 a monster");
        A::Options o;
        o.huntMin = 10;
        CHECK(A::classify(c, 7, o).kind == A::Kind::Biome, "huntMin");
        c.f[A::FPz] = 400;
        CHECK(A::classify(c, 7).kind == A::Kind::City, "no hunt in a city");
    }

    // a small world: a town, a forest hunt beside a plain, a cave below
    {
        A::Accum acc;
        fill(acc, 10, 10, 7, A::Ground::Built, 3, [](A::Tile &t) { t.house = true; });
        fill(acc, 11, 10, 7, A::Ground::Road, 2, [](A::Tile &t) { t.pz = true; });
        fill(acc, 12, 10, 7, A::Ground::Plain, 5, [](A::Tile &t) { t.tree = true; });
        fill(acc, 13, 10, 7, A::Ground::Plain, 5, [](A::Tile &t) { t.tree = true; });
        plain(acc, 14, 10, 7, A::Ground::Plain);
        plain(acc, 15, 10, 7, A::Ground::Plain);
        plain(acc, 12, 12, 7, A::Ground::Plain, 20); // void: too little ground
        for (int i = 0; i < 6; ++i) acc.add(A::Monster{12 * 32 + 3 * i, 10 * 32 + 5, 7, "Dragon", 60});
        acc.add(A::Monster{13 * 32 + 1, 10 * 32 + 1, 7, "Dragon Lord", 140});
        acc.add(A::Monster{13 * 32 + 2, 10 * 32 + 1, 7, "Dragon", 60});
        acc.add(A::Monster{13 * 32 + 3, 10 * 32 + 1, 7, "Dragon", 60});
        plain(acc, 12, 10, 8, A::Ground::Cave);
        plain(acc, 12, 11, 8, A::Ground::Cave);
        fill(acc, 13, 10, 8, A::Ground::Lava, 1, [](A::Tile &) {});
        const A::Result r = A::learn(acc);
        CHECK(r.chunks == 10, "chunks read: " + std::to_string(r.chunks));
        CHECK(r.counts[0] == 1, "one city (houses and protection zone joined)");
        CHECK(r.counts[1] == 1, "one hunt");
        CHECK(r.counts[2] == 2, "two caves: cave and lava apart");
        CHECK(r.counts[3] == 1, "one biome: the two plain chunks");
        CHECK(r.regions.size() == 5, "five rows");
        const A::Region &city = r.regions[0];
        CHECK(city.kind == A::Kind::City && city.chunks == 2 && city.town, "city first, two chunks, town builder");
        CHECK(city.x0 == 320 && city.x1 == 383 && city.y0 == 320 && city.y1 == 351, "city box");
        CHECK(city.promptEn == "open trade town" && city.promptPt == "cidade comercial aberta", "city prompt");
        const A::Region &hunt = r.regions[1];
        CHECK(hunt.kind == A::Kind::Hunt && hunt.chunks == 2 && hunt.cls == A::Cls::Forest, "hunt of two forest chunks");
        CHECK(hunt.monsters == 9 && hunt.topMonsters.size() == 2 && hunt.topMonsters[0].first == "Dragon" && hunt.topMonsters[0].second == 8,
              "hunt monsters");
        CHECK(hunt.levelKnown && hunt.levelLo == 50 && hunt.levelHi == 80, "band of the auto-analyze: " + std::to_string(hunt.levelLo) + "-" +
                                                                              std::to_string(hunt.levelHi));
        CHECK(hunt.promptEn == "forest hunt dragon level 65", "hunt prompt: " + hunt.promptEn);
        CHECK(hunt.promptPt == "caça floresta dragon nível 65", "hunt prompt pt: " + hunt.promptPt);
        CHECK(!hunt.town, "hunts go to the scenario panel");
        const A::Region &cave = r.regions[2];
        CHECK(cave.kind == A::Kind::Cave && cave.chunks == 2 && cave.cls == A::Cls::Cave && cave.promptEn == "cave" && cave.promptPt == "caverna",
              "cave of two chunks");
        const A::Region &lava = r.regions[3];
        CHECK(lava.cls == A::Cls::Lava && lava.promptEn == "cave with lava" && lava.promptPt == "caverna com lava", "lava cave");
        const A::Region &biome = r.regions[4];
        CHECK(biome.kind == A::Kind::Biome && biome.chunks == 2 && biome.promptEn == "grass" && biome.promptPt == "grama", "plain biome");
        CHECK(biome.conf > 0.6 && biome.conf <= 1.0, "confidence");

        // overlay: outline at the edge to another structure, fill on the diagonal, nothing in a void chunk
        const uint32_t edge = A::overlayColour(r, 12 * 32, 10 * 32 + 1, 7);
        CHECK((edge & 0xffffff) == A::kindRgb(A::Kind::Hunt) && (edge >> 24) >= 0x30, "hunt outline next to the city");
        CHECK(A::overlayColour(r, 12 * 32 + 5, 10 * 32 + 2, 7) == 0, "inside, off the diagonal");
        CHECK(A::overlayColour(r, 12 * 32 + 4, 10 * 32 + 4, 7) != 0, "fill");
        CHECK(A::overlayColour(r, 12 * 32 + 31, 10 * 32 + 6, 7) == 0, "no outline between two chunks of one hunt");
        CHECK(A::overlayColour(r, 12 * 32 + 4, 12 * 32 + 4, 7) == 0, "void chunk");
        CHECK(A::overlayColour(r, 900, 900, 7) == 0, "outside");

        CHECK(A::summary(r, false) == "Auto learn: 10 chunks, 1 city, 1 hunt, 2 caves, 1 biome.", A::summary(r, false));
        CHECK(A::summary(r, true) == "Aprendizado automático: 10 blocos, 1 cidade, 1 caça, 2 cavernas, 1 bioma.", A::summary(r, true));
        const std::string row = A::rowText(hunt, false);
        CHECK(row.rfind("Hunt, forest, floor 7, 2 chunks, ", 0) == 0 && row.find(": Dragon x8, Dragon Lord x1 (level 50-80)") != std::string::npos,
              row);
        CHECK(A::rowText(hunt, true).rfind("Caça, floresta, andar 7, 2 blocos, ", 0) == 0, A::rowText(hunt, true));

        // the same input, the same rows
        const A::Result again = A::learn(acc);
        CHECK(again.regions.size() == r.regions.size() && again.regions[1].keys == r.regions[1].keys, "deterministic");
    }

    // a hunt with no known level, an empty map
    {
        A::Accum acc;
        plain(acc, 0, 0, 7, A::Ground::Plain);
        for (int i = 0; i < 4; ++i) acc.add(A::Monster{i, i, 7, "Thing", 0});
        const A::Result r = A::learn(acc);
        CHECK(r.regions.size() == 1 && r.regions[0].kind == A::Kind::Hunt && !r.regions[0].levelKnown, "hunt with no level");
        CHECK(r.regions[0].promptEn == "grass hunt thing", r.regions[0].promptEn);
        const A::Result none = A::learn(A::Accum{});
        CHECK(none.regions.empty() && none.chunks == 0, "empty map");
    }

    // texts
    {
        CHECK(A::word("open", true) == "Abrir no gerador" && A::word("open", false) == "Open in generator", "words");
        CHECK(A::word("nope", false) == "nope", "unknown word");
        CHECK(std::string(A::menuLabel().pt).size() <= 40, "menu label fits");
    }

    if (fails) {
        std::printf("%d failure(s)\n", fails);
        return 1;
    }
    std::printf("autolearn core: ok\n");
    return 0;
}
