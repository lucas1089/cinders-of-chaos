// Test of "Fix walls and doors (Corrigir paredes e portas)" of the map editor: cinderswalljoin.h (patch 0100, O861) with
// cinderswallfix.h (0095) and cindersjson.h (0040). The family of a brush name, which neighbours join a wall in each
// mode (same brush; related walls, doors and poles; every wall), the door table (type, open, locked), the line a door
// wants from its neighbours, its twin of the other line (same state first, else the same open state), a door with no
// twin, a whole wall with a door and a pillar of another brush fixed on a grid, the counts and the texts in English and
// pt-BR. Run from the repository root.

#include "cinderswalljoin.h"

#include <cstdio>
#include <map>
#include <string>
#include <utility>
#include <vector>

static int fails = 0;
#define CHECK(cond, what)                                                                                              \
    do {                                                                                                               \
        if (!(cond)) {                                                                                                 \
            ++fails;                                                                                                   \
            std::printf("FAIL %s (line %d)\n", std::string(what).c_str(), __LINE__);                                    \
        }                                                                                                              \
    } while (0)

namespace J = cinders_walljoin;
namespace W = cinders_wallfix;

static const char *kBrushes = R"({
  "walls": {
    "stone wall": {"items": {"6": [[100, 10]], "9": [[101, 10]], "3": [[102, 10]], "0": [[103, 10]], "5": [[104, 10]], "12": [[105, 10]], "15": [[106, 10]], "7": [[107, 10]], "11": [[108, 10]], "13": [[109, 10]], "14": [[110, 10]], "10": [[111, 10]]}},
    "damaged stone wall": {"items": {"6": [[200, 10]], "9": [[201, 10]], "3": [[202, 10]], "0": [[203, 10]]}},
    "stone wall2": {"items": {"6": [[300, 10]], "9": [[301, 10]]}},
    "wood wall": {"items": {"6": [[400, 10]], "9": [[401, 10]], "3": [[402, 10]], "0": [[403, 10]]}},
    "hedge": {"items": {"6": [[500, 10]], "9": [[501, 10]]}}
  },
  "doors": {
    "600": {"to": 602, "open": false, "brush": "stone wall", "align": 6, "type": "normal", "locked": true},
    "601": {"to": 602, "open": false, "brush": "stone wall", "align": 6, "type": "normal", "locked": false},
    "602": {"to": 601, "open": true, "brush": "stone wall", "align": 6, "type": "normal", "locked": false},
    "610": {"to": 612, "open": false, "brush": "stone wall", "align": 9, "type": "normal", "locked": false},
    "612": {"to": 610, "open": true, "brush": "stone wall", "align": 9, "type": "normal", "locked": false},
    "620": {"open": false, "brush": "stone wall", "align": 6, "type": "window"},
    "630": {"open": false, "brush": "wood wall", "align": 6, "type": "normal"},
    "640": {"brush": "no such wall", "align": 9, "type": "normal"},
    "x": {"brush": "stone wall", "align": 9}
  }
})";

int main()
{
    cinders_json::Value root;
    std::string err;
    CHECK(cinders_json::parse(kBrushes, root, &err), "parse " + err);
    W::Table t;
    CHECK(t.fromBrushes(root, &err), "table " + err);
    J::Doors doors;
    doors.fromBrushes(root, t);
    const int stone = t.find("stone wall"), damaged = t.find("damaged stone wall"), stone2 = t.find("stone wall2"), wood = t.find("wood wall"),
              hedge = t.find("hedge");
    CHECK(stone >= 0 && damaged >= 0 && stone2 >= 0 && wood >= 0 && hedge >= 0, "brushes");

    // families
    CHECK(J::family("stone wall") == "stone wall", "plain");
    CHECK(J::family("Damaged Stone Wall") == "stone wall", "damaged, upper case");
    CHECK(J::family("stone wall2") == "stone wall" && J::family("stone wall 12") == "stone wall", "a number at the end");
    CHECK(J::family("old worn  brick wall") == "brick wall", "two dropped words, two spaces");
    CHECK(J::family("wood wall") != J::family("stone wall") && J::family("").empty(), "other families");

    // joins
    CHECK(J::joins(t, stone, 100, J::Same) && !J::joins(t, stone, 200, J::Same) && J::joins(t, stone, 600, J::Same),
          "same brush: its own door joins (0095)");
    CHECK(!J::joins(t, stone, 630, J::Same), "same: another brush's door does not");
    CHECK(J::joins(t, stone, 200, J::Related) && J::joins(t, stone, 300, J::Related), "related: the family joins");
    CHECK(J::joins(t, stone, 630, J::Related), "related: a door of any wall");
    CHECK(J::joins(t, stone, 403, J::Related), "related: a pole of any wall");
    CHECK(!J::joins(t, stone, 400, J::Related) && !J::joins(t, stone, 500, J::Related), "related: another family's line does not");
    CHECK(J::joins(t, stone, 400, J::Any) && J::joins(t, stone, 500, J::Any), "any wall");
    CHECK(!J::joins(t, stone, 9999, J::Any) && !J::joins(t, -1, 100, J::Any), "not a wall");

    // the door table
    CHECK(doors.list.size() == 7, "seven doors with a brush: " + std::to_string(doors.list.size()));
    const J::Door *d600 = doors.of(600);
    CHECK(d600 && d600->brush == stone && d600->align == 6 && d600->type == "normal" && !d600->open && d600->locked, "door 600");
    CHECK(doors.of(640) == nullptr && doors.of(9999) == nullptr, "unknown brush or id");
    CHECK(doors.twin(601, 9) == 610, "closed to closed");
    CHECK(doors.twin(602, 9) == 612, "open to open");
    CHECK(doors.twin(600, 9) == 610, "a locked door: the closed one of the other line");
    CHECK(doors.twin(610, 6) == 601, "the unlocked closed door of line 6 first");
    CHECK(doors.twin(620, 9) == 0 && doors.twin(630, 9) == 0, "no twin of the type or the brush");
    CHECK(doors.twin(601, -1) == 0 && doors.twin(12345, 9) == 0, "no line, no door");

    // the line a door wants
    CHECK(J::doorAlign(W::kWest | W::kEast) == 6 && J::doorAlign(W::kWest) == 6 && J::doorAlign(W::kEast) == 6, "west-east");
    CHECK(J::doorAlign(W::kNorth | W::kSouth) == 9 && J::doorAlign(W::kSouth) == 9, "north-south");
    CHECK(J::doorAlign(W::kWest | W::kEast | W::kNorth) == 6, "a full west-east line wins");
    CHECK(J::doorAlign(W::kNorth | W::kSouth | W::kEast) == 9, "a full north-south line wins");
    CHECK(J::doorAlign(0) == -1 && J::doorAlign(15) == -1 && J::doorAlign(W::kNorth | W::kWest) == -1, "unsure");

    {
        const J::DoorDecision a = J::decideDoor(doors, 601, W::kNorth | W::kSouth);
        CHECK(a.act == J::DoorAct::Turn && a.id == 610 && a.want == 9, "turn 601 to 610");
        const J::DoorDecision b = J::decideDoor(doors, 601, W::kWest | W::kEast);
        CHECK(b.act == J::DoorAct::Kept, "in line");
        const J::DoorDecision c = J::decideDoor(doors, 620, W::kNorth);
        CHECK(c.act == J::DoorAct::NoTwin, "a window with no twin");
        const J::DoorDecision e = J::decideDoor(doors, 601, 0);
        CHECK(e.act == J::DoorAct::Unsure, "alone");
        CHECK(J::decideDoor(doors, 100, 6).act == J::DoorAct::Kept, "not a door");
    }

    // a grid: a north-south stone wall at x 5, y 0..4, its door at y 2 drawn west-east (601), a pole of the wood wall
    // north of it at y -1 and a damaged stone wall piece at y 5
    {
        std::map<std::pair<int, int>, int> grid;
        grid[{5, -1}] = 403;
        grid[{5, 0}] = 100;  // wrong: line 6
        grid[{5, 1}] = 101;
        grid[{5, 2}] = 601;
        grid[{5, 3}] = 101;
        grid[{5, 4}] = 100;  // wrong
        grid[{5, 5}] = 201;
        auto bitsAt = [&](int x, int y, int brush, int mode) {
            auto holds = [&](int nx, int ny) {
                const auto it = grid.find({nx, ny});
                return it != grid.end() && J::joins(t, brush, it->second, mode);
            };
            return W::bits(holds(x, y - 1), holds(x - 1, y), holds(x + 1, y), holds(x, y + 1));
        };
        J::Counts same, related;
        std::map<std::pair<int, int>, int> fixedSame, fixedRelated;
        for (int mode : {static_cast<int>(J::Same), static_cast<int>(J::Related)}) {
            J::Counts &c = mode == J::Same ? same : related;
            auto &out = mode == J::Same ? fixedSame : fixedRelated;
            for (const auto &[pos, id] : grid) {
                const W::Piece p = t.of(id);
                if (p.brush != stone) continue;
                const int bits = bitsAt(pos.first, pos.second, p.brush, mode);
                if (p.door) {
                    const J::DoorDecision d = J::decideDoor(doors, id, bits);
                    J::countDoor(c, d.act, true);
                    if (d.act == J::DoorAct::Turn) out[pos] = d.id;
                    continue;
                }
                if (mode != J::Same && bits != bitsAt(pos.first, pos.second, p.brush, J::Same)) ++c.joinedOther;
                const W::Decision d = W::decide(t, id, bits, 1, pos.first, pos.second, 7);
                W::count(c.walls, d.act);
                if (d.act == W::Act::Swap) out[pos] = d.id;
            }
        }
        auto at = [](const std::map<std::pair<int, int>, int> &m, int x, int y) {
            const auto it = m.find({x, y});
            return it == m.end() ? 0 : it->second;
        };
        // same brush: y 0 has only the south neighbour (bits 8: no node, fallback 0: the pole 103), y 4 only north (1 -> 9)
        CHECK(at(fixedSame, 5, 0) == 103, "same: the top end becomes a pole");
        CHECK(at(fixedSame, 5, 4) == 101, "same: the bottom end a north-south line");
        CHECK(at(fixedSame, 5, 2) == 610, "the door turned to the wall's line");
        CHECK(same.joinedOther == 0 && same.doorsTurned == 1 && same.walls.walls == 4, "same counts");
        // related: the wood pole north and the damaged piece south join, so both ends are lines
        CHECK(at(fixedRelated, 5, 0) == 101, "related: the top end joins the pole");
        CHECK(at(fixedRelated, 5, 4) == 101, "related: the bottom end joins the damaged wall");
        CHECK(related.joinedOther == 2, "two pieces joined to another brush: " + std::to_string(related.joinedOther));
    }

    // texts
    {
        J::Counts c;
        c.walls.walls = 4;
        c.walls.swapped = 2;
        c.joinedOther = 1;
        c.doors = 3;
        c.doorsTurn = 2;
        c.doorsNoTwin = 1;
        CHECK(J::summary(c, false) == "2 of 4 wall pieces swapped (1 joined to another brush), 3 doors, 2 out of line, 1 with no door of the other line.",
              J::summary(c, false));
        c.doorsTurned = 2;
        CHECK(J::summary(c, true) == "2 de 4 peças de parede trocadas (1 unidas a outro pincel), 3 portas, 2 viradas, 1 sem a porta do outro alinhamento.",
              J::summary(c, true));
        CHECK(J::confirmText(1, false) == "Turn 1 door out of line to the line of their walls?", J::confirmText(1, false));
        CHECK(J::confirmText(3, true) == "Virar 3 portas fora do alinhamento para o alinhamento das paredes?", J::confirmText(3, true));
        CHECK(std::string(J::menuLabel().pt) == "Corrigir paredes e portas" && std::string(J::joinLabel(J::Any).en) == "Every wall joins"
                  && std::string(J::joinLabel(J::Same).pt) == "Só o mesmo pincel",
              "labels");
    }

    if (fails) {
        std::printf("walljoin core: %d check(s) failed\n", fails);
        return 1;
    }
    std::printf("walljoin core: all checks passed\n");
    return 0;
}
