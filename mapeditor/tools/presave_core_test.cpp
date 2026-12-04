// Test of the check-before-save core of the map editor: cinderspresave.h (with cindersjson.h and cinderstilecore.h
// of patch 0040; cindersmaplint.h of patch 0044 for its code lists). Each rule, the sorting, the three verdicts,
// bad input named.

#include "cindersmaplint.h"
#include "cinderspresave.h"

#include <cstdio>
#include <string>

static int fails = 0;
#define CHECK(cond, what)                                                                                              \
    do {                                                                                                               \
        if (!(cond)) {                                                                                                 \
            ++fails;                                                                                                   \
            std::printf("FAIL %s (line %d)\n", std::string(what).c_str(), __LINE__);                                    \
        }                                                                                                              \
    } while (0)

namespace P = cinders_presave;

static const P::Row *find(const P::Report &r, const std::string &code)
{
    for (const auto &row : r.rows)
        if (row.code == code) return &row;
    return nullptr;
}

int main()
{
    // 1. nothing found: ready
    {
        const P::Report r = P::check(P::Inputs());
        CHECK(r.rows.empty() && r.verdict == 0, "empty is ready");
        CHECK(P::text(r, false) == "Ready to save\n" && P::text(r, true) == "Pronto para salvar\n", "ready text");
        P::Inputs in;
        in.lint["DUP_ITEM"] = 0;
        in.pockets = {0};
        CHECK(P::check(in).rows.empty(), "zero counts give no row");
    }

    // 2. every maplint code has a rule with both texts and a fix
    {
        for (const auto &c : cinders_maplint::tileCodes()) {
            auto it = P::lintRules().find(c);
            CHECK(it != P::lintRules().end() && *it->second.what.pt && *it->second.fix.en && *it->second.fix.pt, "rule for " + c);
        }
        for (const auto &c : cinders_maplint::houseCodes())
            CHECK(P::lintRules().count(c) == 1, "rule for " + c);
        CHECK(P::lintRules().size() == cinders_maplint::tileCodes().size() + cinders_maplint::houseCodes().size(),
              "no extra rule");
    }

    // 3. each rule
    {
        P::Inputs in;
        in.lint = {{"UNKNOWN_ID", 4}, {"DUP_ITEM", 9}, {"ROOF_NO_SUPPORT", 2}, {"NEW_CODE", 1}};
        const P::Report r = P::check(in);
        CHECK(find(r, "UNKNOWN_ID") && find(r, "UNKNOWN_ID")->severity == P::Severity::Error, "unknown id is an error");
        CHECK(find(r, "DUP_ITEM") && find(r, "DUP_ITEM")->severity == P::Severity::Warning, "dup is a warning");
        CHECK(find(r, "ROOF_NO_SUPPORT") && find(r, "ROOF_NO_SUPPORT")->severity == P::Severity::Info, "roof is info");
        CHECK(find(r, "NEW_CODE") && find(r, "NEW_CODE")->severity == P::Severity::Warning &&
                  find(r, "NEW_CODE")->en == "Map check NEW_CODE",
              "unknown code is a named warning");

        P::Inputs pk;
        pk.pockets = {120, 60, 10, 4, 2, 1};
        const P::Report rp = P::check(pk);
        CHECK(find(rp, "POCKET_LARGE") && find(rp, "POCKET_LARGE")->count == 2 &&
                  find(rp, "POCKET_LARGE")->en == "Large unreachable areas (biggest 120 tiles)",
              "large pockets are errors");
        CHECK(find(rp, "POCKET") && find(rp, "POCKET")->count == 2 && find(rp, "POCKET")->severity == P::Severity::Warning, "pockets");
        CHECK(find(rp, "POCKET_SMALL") && find(rp, "POCKET_SMALL")->count == 2 &&
                  find(rp, "POCKET_SMALL")->severity == P::Severity::Info,
              "small pockets are info");

        P::Inputs dz;
        dz.zones = {{"Wolf Den", 2.1, 300}, {"Imp Hollow", 4.5, 200}, {"Ember Pit", 7.25, 120}, {"Old Mine", 9.0, 50}, {"Void", 0, 0}};
        const P::Report rd = P::check(dz);
        CHECK(find(rd, "DENSITY_SPARSE") && find(rd, "DENSITY_SPARSE")->count == 1 &&
                  find(rd, "DENSITY_SPARSE")->en == "Sparse hunt zones: Wolf Den 2.1",
              "sparse");
        CHECK(find(rd, "DENSITY_PACKED") && find(rd, "DENSITY_PACKED")->count == 2 &&
                  find(rd, "DENSITY_PACKED")->pt == "Zonas de caça cheias: Ember Pit 7.2, Old Mine 9.0",
              find(rd, "DENSITY_PACKED") ? find(rd, "DENSITY_PACKED")->pt : "packed");
        CHECK(find(rd, "DENSITY_PACKED") && find(rd, "DENSITY_PACKED")->fixEn == "Thin the spawns to 6.0 per 100 tiles or less",
              "packed fix");
        CHECK(find(rd, "ZONE_EMPTY") && find(rd, "ZONE_EMPTY")->severity == P::Severity::Info, "empty zone");
        P::Thresholds wide;
        wide.sparse = 1.0;
        wide.packed = 10.0;
        CHECK(!find(P::check(dz, wide), "DENSITY_SPARSE") && !find(P::check(dz, wide), "DENSITY_PACKED"), "own band");

        P::Inputs other;
        other.housesWithProblems = 3;
        other.unnamedItems = 7;
        other.itemsNoGround = 5;
        const P::Report ro = P::check(other);
        CHECK(find(ro, "HOUSES") && find(ro, "HOUSES")->severity == P::Severity::Warning, "houses");
        CHECK(find(ro, "UNNAMED") && find(ro, "UNNAMED")->severity == P::Severity::Warning, "unnamed warning by default");
        CHECK(find(ro, "ITEMS_NO_GROUND") && find(ro, "ITEMS_NO_GROUND")->severity == P::Severity::Error, "no ground error");
        P::Thresholds strict;
        strict.unnamedError = 5;
        CHECK(find(P::check(other, strict), "UNNAMED")->severity == P::Severity::Error, "unnamed error over the limit");
    }

    // 4. sorting and verdicts
    {
        P::Inputs in;
        in.lint = {{"DUP_ITEM", 3}, {"WALL_MISMATCH", 30}, {"ROOF_NO_SUPPORT", 50}, {"BLOCKED_DOOR", 2}, {"NO_GROUND", 8}};
        in.itemsNoGround = 8;
        const P::Report r = P::check(in);
        std::string order;
        for (const auto &row : r.rows) order += row.code + " ";
        CHECK(order == "ITEMS_NO_GROUND NO_GROUND BLOCKED_DOOR WALL_MISMATCH DUP_ITEM ROOF_NO_SUPPORT ", order);
        CHECK(r.errors == 3 && r.warnings == 2 && r.infos == 1 && r.verdict == 2, "fix errors first");
        CHECK(P::text(r, false).find("Fix errors first\nerror  ITEMS_NO_GROUND  8  Tiles with items but no ground - Paint a ground") == 0,
              P::text(r, false));
        CHECK(P::text(r, true).find("Corrija os erros antes\nerro  ITEMS_NO_GROUND  8  Tiles com itens e sem chão") == 0,
              P::text(r, true));

        P::Inputs w;
        w.lint = {{"DUP_ITEM", 3}, {"ROOF_NO_SUPPORT", 1}};
        const P::Report rw = P::check(w);
        CHECK(rw.verdict == 1 && std::string(P::verdictLabel(rw.verdict).en) == "Save with warnings", "save with warnings");
        CHECK(std::string(P::verdictLabel(rw.verdict).pt) == "Salvar com avisos", "pt warnings verdict");
        P::Inputs i;
        i.lint = {{"ROOF_NO_SUPPORT", 4}};
        i.pockets = {1, 2};
        CHECK(P::check(i).verdict == 0 && P::check(i).infos == 2, "info only is ready");
    }

    // 5. bad input named, not crashed
    {
        P::Inputs in;
        in.lint = {{"DUP_ITEM", -2}};
        in.pockets = {-5};
        in.zones = {{"Odd", -1.0, 10}};
        in.housesWithProblems = -1;
        P::Thresholds t;
        t.sparse = 8.0;
        t.packed = 2.0;
        t.pocketInfo = 0;
        const P::Report r = P::check(in, t);
        CHECK(r.notes.size() == 6, "six notes, got " + std::to_string(r.notes.size()));
        CHECK(r.notes.size() == 6 && r.notes[0] == "density band 8.0-2.0 taken as 3.0-6.0", r.notes.empty() ? "" : r.notes[0]);
        CHECK(r.infos == 6 && r.verdict == 0 && find(r, "BAD_INPUT"), "bad input rows are info");
        CHECK(std::string(P::panelTitle().pt) == "Verificar antes de salvar", "pt title");
    }

    if (fails) {
        std::printf("%d check(s) failed\n", fails);
        return 1;
    }
    std::printf("presave core: all checks passed\n");
    return 0;
}
