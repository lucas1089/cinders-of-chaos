// Test of the View and Tools menus in groups of the map editor: cindersmenus.h (patch 0197). The layout rules (keys
// unique, every parent a submenu, both languages, labels at most 40 characters, at most 18 entries a menu, no empty
// submenu, separators only between entries), every hotkey command of the two menus before the change still has its
// row, the labels in one language, the palette's lookup by either language and "English (pt-BR)", and short top
// levels. With --tree LANG it prints both menus as indented lines (the README's mock picture is drawn from them).

#include "cindersmenus.h"

#include <cstdio>
#include <cstring>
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

namespace M = cinders_menus;

int main(int argc, char **argv)
{
    if (argc == 3 && std::strcmp(argv[1], "--tree") == 0) {
        for (const char *root : {"view", "tools"}) {
            std::printf("%s\n", M::text(root, argv[2]).c_str());
            for (const std::string &line : M::tree(root, argv[2])) std::printf("  %s\n", line.c_str());
        }
        return 0;
    }

    // the layout rules
    for (const std::string &p : M::problems()) CHECK(false, p);

    // every hotkey command the two menus had before the change (MainMenuBar.qml up to patch 0196)
    const char *commands[] = {
        "dungeon_generator", "terrain_generator", "ground_prefab_generator", "scenario_panel", "auto_complete_selection",
        "auto_organize_selection", "auto_rules_while_painting", "apply_auto_rules_selection", "learn_sample_selection",
        "fill_selection_example", "furnish_room", "map_errors", "auto_brushes", "edit_spawns_selection", "check_reach",
        "fill_spawns", "water_brush", "raise_plateau", "mirror_painting", "smooth_ground_edges", "light_area",
        "thin_decoration", "cinders_fill_enclosed", "cinders_select_enclosed", "floor_links", "make_house",
        "replace_swap_items", "map_statistics", "hunt_zones", "safe_spots", "action_unique_ids", "compare_map_file",
        "portal_graph", "plan_hunt_route", "check_towns", "cinders_measure", "cinders_empty_only",
        "tileset_brush_manager", "command_palette", "cinders_tools", "cinders_bookmarks", "cinders_notes", "show_notes",
        "cinders_room_library", "cinders_region_locks", "cinders_before_after", "show_palette", "show_fps",
        "show_work_timer", "zoom_in", "zoom_out", "zoom_normal", "show_animation", "show_light", "show_light_sources",
        "show_light_strength", "cinders_show_all", "show_minimap", "in_game_preview_window", "show_shade",
        "show_lower_floors", "shade_floors_above", "placement_effect", "show_grid", "show_client_box", "show_tooltips",
        "show_waypoints", "show_wall_outlines", "show_pathing", "show_creatures", "animate_creatures",
        "show_creature_names", "show_spawns", "show_houses", "show_special_zones", "always_show_zones"};
    for (const char *c : commands) {
        const M::Row *r = M::row(c);
        CHECK(r && r->kind == M::Kind::Item, std::string("command kept: ") + c);
    }
    // the entries with no hotkey command, by their key
    for (const char *k : {"numbered_zones", "procedural_brush", "tile_map_generator", "custom_map_generator",
                          "lua_scripts", "learn_from_map", "fill_hunts", "auto_analyze", "add_hunt_zone",
                          "extract_hunts", "generate_in_zone", "hang_wall_pieces", "cave_hunt", "new_ground",
                          "new_wall", "hint_chips", "item_names_pt", "done_sound", "zone_grid", "reload_auto_rules",
                          "weather_preview", "weather_settings", "activity", "show_locks", "spawn_heat",
                          "light_coverage", "tile_card", "item_labels", "selection_size", "live_monsters",
                          "show_numbered_zones", "light_style_both", "light_style_ring", "light_style_number",
                          "heat_low_1", "heat_high_12", "light_target_20", "light_target_70"})
        CHECK(M::row(k) != nullptr, std::string("entry kept: ") + k);

    // short top levels: a handful of entries and the groups
    size_t viewTop = 0, toolsTop = 0;
    for (const M::Row *r : M::children("view")) viewTop += r->kind == M::Kind::Sep ? 0 : 1;
    for (const M::Row *r : M::children("tools")) toolsTop += r->kind == M::Kind::Sep ? 0 : 1;
    CHECK(viewTop <= 16 && toolsTop <= 10, "top levels: " + std::to_string(viewTop) + " / " + std::to_string(toolsTop));
    size_t items = 0;
    for (const M::Row &r : M::rows()) items += r.kind == M::Kind::Item ? 1 : 0;
    CHECK(items >= 110, "every entry has a row: " + std::to_string(items));
    CHECK(M::row("show_grid") && std::string(M::row("show_grid")->parent) == "view_layers", "the grid under Map layers");
    CHECK(M::row("check_reach") && std::string(M::row("check_reach")->parent) == "tools_hunts", "reach under Hunts");
    CHECK(M::row("menu_lang_pt") && std::string(M::row("menu_lang_pt")->parent) == "menu_language", "the language");

    // one language at a time
    CHECK(M::text("show_grid", "en") == "Show grid" && M::text("show_grid", "pt-BR") == "Mostrar grade", "grid words");
    CHECK(M::text("tools_hunts", "pt") == "Hunts" && M::text("view_layers", "pt_BR") == "Camadas do mapa", "titles");
    CHECK(M::text("no_such_key", "pt-BR") == "no_such_key", "unknown key as it is");
    CHECK(M::text("map_statistics", "") == "Map statistics...", "English by default");

    // the palette finds an entry by either language and by the old "English (pt-BR)"
    M::Words w = M::find("Mostrar grade");
    CHECK(w.en == "Show grid" && w.pt == "Mostrar grade", "found by pt-BR");
    w = M::find("Map statistics...");
    CHECK(w.en == "Map statistics" && w.pt == "Estatísticas do mapa", "found by English, dots dropped");
    w = M::find("Map statistics... (Estatísticas do mapa...)");
    CHECK(w.en.empty(), "the old two-language form with dots inside is not a label: " + w.en);
    w = M::find("Hunt zones (Zonas de hunt)");
    CHECK(w.en == "Hunt zones" && w.pt == "Zonas de hunt", "the old two-language form");
    w = M::find("Procedural brush…");
    CHECK(w.en == "Procedural brush" && w.pt == "Pincel procedural", "ellipsis dropped");
    w = M::find("Camadas do mapa");
    CHECK(w.en == "Map layers", "a submenu title");
    CHECK(M::find("").en.empty() && M::find("Nothing like this").en.empty(), "nothing found");
    CHECK(M::trimDots(" Weather settings... ") == "Weather settings" && M::trimDots("Activity…") == "Activity", "dots");

    // the width rule counts characters, not bytes
    CHECK(M::width("Preencher área fechada") == 22 && M::width("Seleção") == 7, "UTF-8 width");

    // the tree
    const std::vector<std::string> t = M::tree("tools", "en");
    CHECK(!t.empty() && t.front() == "Numbered zones..." && t[1] == "---" && t[2] == "> Generate" && t[3] == "  Procedural brush…",
          "tools tree: " + (t.size() > 3 ? t[3] : std::string()));
    const std::vector<std::string> v = M::tree("view", "pt-BR");
    bool layers = false;
    for (const std::string &line : v) layers = layers || line == "> Camadas do mapa";
    CHECK(layers, "view tree in pt-BR");

    if (fails) {
        std::printf("%d failed\n", fails);
        return 1;
    }
    std::printf("menus core: ok (%zu entries, View %zu / Tools %zu at the top)\n", items, viewTop, toolsTop);
    return 0;
}
