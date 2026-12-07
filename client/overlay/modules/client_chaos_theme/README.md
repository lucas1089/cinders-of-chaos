# client_chaos_theme

Cinders of Chaos dark-fantasy UI theme (blackened iron, dried blood red, ember gold) for the OTClient 10.98 setup.
Autoloads before the game modules (`autoload-priority: 500`) and imports `styles.otui`, `compat.otui` and `chaos_kit.otui`, so any other module can use the `Chaos*` and `ChaosKit*` styles.
It also adds two widget helpers some modules expect and this engine lacks: `UIWidget:parseColoredText` (`[color=#rrggbb]...[/color]` markup) and `UIWidget:setExtendedTooltip` (shown as a plain multi-line tooltip).

## Files

| Path (under `client/overlay/`) | What |
|---|---|
| `modules/client_chaos_theme/chaos_theme.otmod`, `chaos_theme.lua`, `styles.otui` | The theme module and all styles |
| `modules/client_chaos_topbar/` | Menu bar at the top of the game window with drop-downs by category (otmod, lua, otui) |
| `data/images/chaos/` | All generated art (PNG, 80 files) |
| `../tools/gen_theme_art.py` | Icons and `chaos/background.png`: `python3 -I client/tools/gen_theme_art.py [icons] [background]` |
| `../tools/gen_login_art.py` | Login screen and the "Cinders of Chaos" logo (`logo`, `logo_small`, `ui/logo.png`, cut out of the login artwork): `python3 -I client/tools/gen_login_art.py [bg] [ui] [logo]` |
| `../tools/gen_skin.py` | Frames, controls, ornaments, HUD and in-place stock images: `python3 client/tools/gen_skin.py --base <base-client-dir>` |

`client/tools/assemble_client.sh` copies the overlay into the client; the login background and logo are plain images (`data/images/title.png`, `data/images/ui/logo.png`) used by the stock `client_background`. The login screen layout is the module `client_chaos_login` (art: `client/tools/gen_login_art.py`, `data/images/title.png` and `data/images/chaos/login/`).

## Styles (styles.otui)

`ChaosWindow` (+ `ChaosMainWindow`, `ChaosStaticWindow`, `ChaosStaticMainWindow`), `ChaosPanel`, `ChaosPanelDark`, `ChaosPanelHighlight`,
`ChaosTitlePlate`, `ChaosLabel`, `ChaosLabelDim`, `ChaosTitle`, `ChaosBloodLabel`, `ChaosButton` (normal/hover/pressed/disabled),
`ChaosTextEdit` (+ Password / Multiline), `ChaosTabButton` (normal/hover/checked), `ChaosProgressBar` (blood red; `ChaosHealthBar`, `ChaosManaBar` dark blue),
`ChaosScrollBar` (+ `ChaosScrollBarSlider`, vertical only), `ChaosCheckBox`, `ChaosComboBox`, `ChaosSeparator`, `ChaosItemSlot`.

Palette: OTUI has no variables, so the hex values are listed once in the header comment of `styles.otui` and mirrored in
`ChaosTheme.palette` (Lua). Every style uses only those values.

Window 9-slice: `image-border: 18`, `image-border-top: 34` (title band is part of the top border; the title text is drawn at `text-offset: 0 9`).

## Art (data/images/chaos)

`window`, `button_{normal,hover,pressed,disabled}`, `panel`, `panel_dark`, `panel_highlight`, `title_plate`, `textedit(_focus)`, `tab_{normal,hover,active}`,
`progress_frame`, `itemslot`, `scroll_*`, `checkbox` (16x32 sheet), `combobox`, `separator`, `topbar_bg`,
`background` (1920x1080), `logo` (1168x740, the logo), `logo_small` (584x370),
`topbutton_<name>[_hover]` (64x64) and `small/topbutton_<name>[_hover]` (32x32) for: inventory, skills, battlelist, vip, spells, quests, market, bank, stash,
autoloot, daily, battlepass, passivetree, dungeons, events, infinitytower, minimap, options, notifications, help, logout, admin, ranking.

## Ornate skin (gen_skin.py)

`client/tools/gen_skin.py` draws the frame and control art of `data/images/chaos/` (same sizes and borders as listed above),
the new `data/images/chaos/skin/` set (main window, button and tab sheets, corner ornaments, crest, tooltip, menu bar, HUD plate)
and redraws stock images in place. `chaos_theme.lua` adds the corner ornaments and crest to windows whose style sets
`&chaosOrnate: true` (`Window`, `NewWindow`, `ChaosWindow`; `&chaosTitleY`, `&chaosOrnInset`, `&chaosCrestUp` tune them) and skins tooltips.
See client/MANIFEST.md, section "Ornate UI skin".

## Interface skins

Options > Interface > Interface skin: classic (this module's look), forge, abyss. `skin_core.lua` (logic, `skin_core_test.lua`),
`skin_boot.lua` (run by init.lua at start, base patch 0159; copies the chosen skin's images from `data/skins/<id>/` in front of the
client's files), `ChaosTheme.palette` (the active skin's colours), `ChaosTheme.showSkinMenu`. Applies at the next start. Art:
`client/tools/gen_skin_variants.py`. See client/MANIFEST.md "Interface skins".

## Stock interface reskin

The base client's own chrome (windows, mini windows, panels, buttons, scroll bars, tabs, console, action bar,
inventory, minimap frame, login window) is recoloured to the same palette: `client/tools/gen_ui_reskin.py
<base-client-dir>` maps every grey pixel of those textures by brightness onto blackened iron, dried blood, bronze and
parchment, keeps saturated pixels (icons, bars, flags) and keeps size, alpha and layout, so no .otui changes. It writes
`overlay/data/images/<same path>` and lists the files in `overlay/data/images/RESKIN_FILES.txt` (rerun it after
updating the base client; files not in that list are our own art and are never overwritten). Base patch
`0013-chaos-text-colors.patch` turns the stock text colours to parchment tones to match.

## Menu bar (client_chaos_topbar)

By default (O550) the menu is six small hub badges (Hero, Hunt, Adventure, Trade, Social, System; System at the right end) and the player's pins; a badge
opens one window with tabs and cards (client/MANIFEST.md "Menu hubs (O550)"). Options > Graphics "Menu in hubs" and the text menu's "Menu Style" entry switch to the text menu described next, which is also the
fallback when the hub code fails. A module's `addEntry` call is the same for both: its `text` must have a card in
`client_chaos_topbar/topbar_tree.lua` and `topbar_cards.lua` (`tools/ci/check_topbar_tree.py` fails the build for one that has not).

Category buttons at the top of the game window: Character, Hunt, Adventure, Economy, Social, System and Admin (admins only).
Each opens a drop-down of at most ten entries; rarely used windows sit in a "More" sub-menu at the end of the drop-down
(System has a "Developer" one for the console and the DAT offset studio). The most used windows have hotkeys shown beside
the entry and bound while in game: Alt+S Spellbook, Alt+P Passive Tree, Alt+H Hunt Tracker, Alt+B Bestiary, Alt+J
Dungeons, Alt+C Crafting Bench, Alt+G Guild, Alt+L Party Finder (its own entry, added by `game_partyfinder`). It replaces the icon grid of the stock `game_sidebuttons` window, which is
closed on login, and the stock top strip of `client_topmenu`. An entry is listed only when its module is loaded and exposes
a known call (`toggle`, `vipToggle`, ...); calls are `pcall`-guarded, so a missing module never breaks the menu. A base
window a Chaos one replaces (spell list, hunt analyser) is listed only when the Chaos module is missing.
Every player command of the server is in the menu: the commands that only print text or take a short argument open a page
of the Info & Services window (`game_chaosinfo`).
The admin category shows when the local player has GM access or a script calls `modules.client_chaos_topbar.ChaosTopBar.setAdmin(true)`.
Other modules can add entries with `ChaosTopBar.addEntry('adventure', { text = ..., icon = ..., modules = {...}, fns = {...}, key = ... })`
(a third argument, e.g. `'More'`, puts it in that sub-menu); `ChaosTopBar.available()` lists what the menu shows,
`ChaosTopBar.run(text)` runs an entry and `ChaosTopBar.open(id)` opens a drop-down (useful for checks).

## Notes

- Loaded and checked in the Linux build of the client (see `client/LINUX.md`).
- Whether the engine draws `ChaosProgressBar` fill under or over the frame image (the frame has a translucent track, so either order is usable but the fill may look slightly dimmed).
- Fonts: the Chaos bitmap fonts by role (`ChaosTheme.fonts`, `ChaosTheme.font(role)`, `applyFont`): window titles in
  Cinzel, Codex / crafting headings in Alegreya SC, NPC dialogue in IM Fell English, a trial body font (off); see
  client/MANIFEST.md "OFL fonts". Other text uses `verdana-11px-antialised` and `verdana-11px-rounded`.
- `image-border-left/right` on `ChaosSeparator`/`ChaosComboBox` and `image-border-top` on windows are standard OTClient properties but unverified on your fork.
- `modules.<name>` function names (`toggle` etc.) come from reading the overlay sources; several of those modules (bank, battlepass, notifications, game_admin, game_guide, game_highscore) have no
  confirmed toggle, so their icon may stay hidden. `game_admin` does not exist in the overlay yet.
- The top bar overlays the top 44 px of the game map (it is a centred, auto-width strip, not a full-width bar) and does not shift the map panel.
- The stock combo popup menu, tooltips and message boxes are not restyled.
- Art is hand-tuned by eye from contact sheets only; the 32x32 icons were not checked at 1:1 in a client.
- Everything is original procedural art (no third-party assets), so there is no licence issue with the PNGs.

## Design system kit (chaos_kit.otui)

The base components of `docs/UI_DESIGN_SYSTEM.md`: `ChaosKitWindow`, `ChaosKitButton` (+ Primary, Danger, Icon, Close),
`ChaosKitTab`, `ChaosKitRow`, `ChaosKitSlot`, `ChaosKitTooltip`, `ChaosKitToast*`, `ChaosKitProgressBar`, `ChaosKitTextEdit`,
`ChaosKitCheckBox`, `ChaosKitSlider`, `ChaosKitScrollBar`, `ChaosKitBadge`, the empty state, dialog, panel, card, separator and scrim.
Art in `data/images/chaos/kit/` and the token table `kit_tokens.lua` (`ChaosKit`) come from `client/tools/gen_ui_kit.py`
(`--check` in CI, test `gen_ui_kit_test.py`). No window uses the kit yet.
