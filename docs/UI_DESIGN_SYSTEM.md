# UI design system

The rules the interface revamp follows. One kit, one set of tokens, one way to build a window.
Art: `client/tools/gen_ui_kit.py` (pieces under `data/images/chaos/kit/`, `--check` in CI).
Styles: `client_chaos_theme/chaos_kit.otui` (prefix `ChaosKit`). Lua: `ChaosKit` (`kit_tokens.lua`, generated).
Test: `client/tools/gen_ui_kit_test.py` holds this file's tables, the styles and the pieces together.
Status: tokens and base components exist. Batch 1 (the HUD core) uses them; the old `Chaos*` styles stay working until their batch.

## 1. Direction

Dark, quiet, flat. The game picture is the show; the interface is a tool laid over it.
Players are mostly Brazilian, many on Android phones at 960 x 540 logical px. pt-BR first.

Principles:

1. **Readable at 1x on a phone.** Flat colour, 1 px lines; no gradients and no glow inside a working window (the one exception: the stage art of a destination window, section 12). One frame a window: an inner panel has no rim. Text never under 11 px on mobile.
2. **Few colours.** Neutrals carry the layout. Colour is meaning, never decoration.
3. **One accent per meaning.** Ember = the one main action of the screen, and progress. Bone (`text.primary`) = focus and selection. Red = loss. Green = done. Yellow = attention. Blue = information.
4. **Same place every time.** Title left, close right, primary action bottom right, safe action left of it.
5. **Generous spacing.** A 4 px grid; 12 px window padding; 8 px between controls; 16 px between groups.
6. **States are visible.** Every interactive piece draws normal, hover, pressed, disabled and focus. Nothing reacts only by cursor.
7. **One modal at a time.** Esc closes the top window. A click outside a modal does nothing.
8. **Short words.** Labels are pt-BR verbs of one or two words. No paragraph inside a window.
9. **Generated, not painted.** Every piece is drawn by code from the tokens, so a token change re-skins the kit.
10. **Fits the engine as it is.** Nine-slice images, state blocks, `$mobile`. No engine patch needed.

The ornate iron and gold skin (`gen_skin.py`) stays for the old windows until each one moves to the kit.
Ornament is allowed in one place only: the hub and login art. Never inside a working window.

## 2. Colour tokens

OTUI has no variables. The tokens live once in `gen_ui_kit.py` `TOKENS`.
`chaos_kit.otui` writes their hex and nothing else (the test fails on any other hex).
Lua reads `ChaosKit.color('accent')`. Shades inside a piece (bevel lines) are derived in the generator.

| Token | Hex | Use |
|---|---|---|
| `surface.base` | `#161310` | window body |
| `surface.title` | `#2a231d` | title bar, toast |
| `surface.inset` | `#0c0a08` | wells: panel, slot, input, tracks |
| `surface.raised` | `#26201b` | secondary button, hovered row, card |
| `surface.raisedHover` | `#302821` | hovered secondary button |
| `surface.raisedPressed` | `#191512` | pressed raised things |
| `surface.selected` | `#3a1d0e` | selected row of a window not yet moved to bone (ember tint) |
| `surface.active` | `#332b23` | checked tab, selected row of the kit (warm neutral, bone line) |
| `surface.tooltip` | `#110e0c` | tooltip body |
| `surface.disabled` | `#1a1714` | disabled control fill |
| `scrim` | `#000000a0` | behind a modal |
| `border.outer` | `#050403` | 1 px ring that lifts a window off the map |
| `border.subtle` | `#2f2821` | dividers, wells, tab baseline |
| `border.strong` | `#4d4237` | window border, secondary button, hovered well |
| `border.disabled` | `#26211c` | disabled control edge |
| `highlight` | `#3a3129` | 1 px top light of a raised surface |
| `text.primary` | `#f0e4d0` | titles, values, labels |
| `text.secondary` | `#b5a68e` | descriptions, idle tabs |
| `text.muted` | `#9b8c77` | hints, captions, placeholders |
| `text.disabled` | `#5e5348` | disabled text only |
| `text.onAccent` | `#1e1006` | text on ember, green, blue fills |
| `accent` | `#ec8233` | the primary button, progress, a count to act on |
| `accent.hover` | `#fa9d50` | hovered primary |
| `accent.pressed` | `#c86b25` | pressed primary |
| `accent.edge` | `#7c3a0f` | edge of ember fills |
| `danger` | `#a8321f` | destructive button, error toast, alert badge |
| `danger.hover` | `#b8382a` | hovered destructive |
| `danger.pressed` | `#86271b` | pressed destructive |
| `danger.edge` | `#5e1a13` | edge of red fills |
| `danger.text` | `#f07a66` | error text on dark |
| `success` | `#5fb35a` | done, gained |
| `warning` | `#e3c04f` | attention, gold amounts |
| `info` | `#5c93d9` | news, neutral notices |
| `rarity.common` | `#c8c8c8` | item rarity 1 |
| `rarity.uncommon` | `#5ccf5c` | item rarity 2 |
| `rarity.magic` | `#4a90ff` | item rarity 3 |
| `rarity.rare` | `#a35cf0` | item rarity 4 |
| `rarity.legendary` | `#ffd040` | item rarity 5 |
| `rarity.divine` | `#c8e8ff` | item rarity 10 |
| `rarity.unique` | `#e07b24` | unique items |
| `rarity.set` | `#58c878` | set items |
| `bar.health` | `#b3261e` | health fill |
| `bar.mana` | `#2f5fc4` | mana fill |
| `bar.xp` | `#3fb8a8` | experience fill |
| `bar.shield` | `#9a92ff` | energy shield fill |
| `class.warrior` | `#d9743a` | Warrior, Juggernaut, Berserker name |
| `class.ranger` | `#6fbf5a` | Ranger, Deadeye, Beastmaster name |
| `class.mystic` | `#5a9be0` | Mystic, Elementalist, Illusionist name |
| `class.rogue` | `#a77be0` | Thief, Ninja, Samurai name |
| `class.monk` | `#e0b84a` | Monk, Shadowfist, Iron Sage name |
| `class.necro` | `#4fc2b0` | Necromancer, Lich, Bone Lord name |
| `class.templar` | `#f0e0a0` | Templar, Inquisitor, Sentinel name |
| `class.none` | `#9a9088` | no class yet |
| `tint.chaos` | `#e080d0` | chaos orb mods, corrupted rolls |
| `tint.veiled` | `#b48cff` | veiled mods, Omen guardians, channel casts |
| `element.fire` | `#ec6232` | Fire spells: name in the Spellbook, area grid |
| `element.ice` | `#7fd3f0` | Ice spells: name in the Spellbook, area grid |
| `element.energy` | `#b070ff` | Energy spells: name in the Spellbook, area grid |
| `element.earth` | `#5fbf3a` | Earth spells: name in the Spellbook, area grid |
| `element.holy` | `#f6e27a` | Holy spells: name in the Spellbook, area grid |
| `element.death` | `#bc6ad4` | Death spells: name in the Spellbook, area grid |
| `element.physical` | `#b0a090` | Physical spells: name in the Spellbook, area grid |
| `element.healing` | `#4fd07f` | Healing spells: name in the Spellbook, area grid |
| `element.lifedrain` | `#ea5a72` | Life drain spells: name in the Spellbook, area grid |
| `element.manadrain` | `#5c88e8` | Mana drain spells: name in the Spellbook, area grid |
| `element.drown` | `#4aa0d0` | Drown spells: name in the Spellbook, area grid |
| `element.arcane` | `#d070e0` | Arcane spells: name in the Spellbook, area grid |
| `chart.spell` | `#a8432a` | meter bar: spells |
| `chart.rune` | `#7a4bb0` | meter bar: runes, keystone notes |
| `chart.weapon` | `#7c6228` | meter bar: weapons, players hit by you |
| `chart.dot` | `#367028` | meter bar: damage over time |
| `chart.potion` | `#286892` | meter bar: potions |
| `chart.item` | `#a03e62` | meter bar: items and procs |
| `chart.summon` | `#2c725c` | meter bar: summons |
| `chart.other` | `#6b5e50` | meter bar: other, environment |
| `chart.heal` | `#2a7034` | meter bar: every healing row |
| `tree.nodeIdle` | `#6f6f6f` | passive tree: tint of a node not allocated |
| `tree.planned` | `#7fd8ff` | passive tree: ring of a planned node, planned bonus lines |
| `tree.plannedTint` | `#cfefff` | passive tree: body tint of a planned node |
| `tree.mastery` | `#e6c27a` | passive tree: ring of a mastery node |
| `tree.masteryOn` | `#ffd98a` | passive tree: ring of an allocated mastery |
| `tree.match` | `#e8c25a` | passive tree: frame of a search match |
| `tree.matchCurrent` | `#ff7a2a` | passive tree: frame of the current search match |
| `tree.primary` | `#e8c860` | passive tree: Primary stat frame and text |
| `tree.secondary` | `#b8c0c8` | passive tree: Secondary stat frame and text |
| `tree.veil` | `#ffffffaa` | passive tree: the backdrop art at two thirds |
| `role.tank` | `#7fb8e8` | Group window: the Tank role (slot, applicant, want) |
| `role.healer` | `#6fd8a8` | Group window: the Healer role |
| `role.dps` | `#e8846a` | Group window: the DPS role |
| `role.support` | `#c08ae8` | Group window: the Support role |
| `rank.gold` | `#e8b84a` | Leaderboards: the first place |
| `rank.silver` | `#a8b4c8` | Leaderboards: the second place |
| `rank.bronze` | `#c87a3a` | Leaderboards: the third place |
| `bar.run` | `#8a3a10` | endgame HUDs: the run bar (Rift, Descent, Raid progress) |
| `bar.boss` | `#8a1010` | endgame HUDs: the boss bar |
| `bar.bossEnraged` | `#c01010` | endgame HUDs: the boss bar once the boss rages |
| `bar.guardian` | `#6a2ab0` | Rift HUD: the bar while the guardian waits |
| `atlas.nodeReach` | `#9a9090` | Rift Atlas map: tint of a node you can take |
| `atlas.nodeIdle` | `#6f6f6f` | Rift Atlas map: tint of a node out of reach |
| `bar.good` | `#2a6a26` | PvP, event and season bars: high health, a done goal, a safe breach |
| `bar.mid` | `#7a5208` | PvP, event and season bars: half health, a goal under way, a rising breach |
| `bar.low` | `#8a1010` | PvP, event and season bars: low health, a breach about to fall, a full ember pouch |
| `bar.event` | `#6a2ab0` | event and faction bars: the horde slain, a weekly goal |
| `bar.embers` | `#8a4a10` | the embers carried in the Scorched Marches, the season pass XP |
| `white` | `#ffffff` | tint base of the white pieces |

Rules:

- Rarity colours mark items only: the item name and the slot rim. Never a button, tab or frame.
- Class colours mark a character's name only (party frames). Tints mark item text only.
- Element colours mark a spell's name and its area grid (Spellbook, Spell Supports), and the element split of the damage taken (Death Recap, Trainer DPS).
- Chart colours fill the bars of a meter only (DPS meter, Combat Log, Trainer DPS). Text over a bar is `text.primary` (4.5:1, held by the test).
- Tree colours tint the passive tree map only: node frames, the search and Stats frames, the backdrop veil. `tree.primary` and `tree.secondary` also mark the Stats list (4.5:1, held by the test).
- Role colours mark a group role only: a slot, an applicant's role, a want of the Group window. Rank colours mark the first three places of a leaderboard only (4.5:1, held by the test).
- Endgame bar colours fill the run, boss and guardian bars of the endgame HUDs only. Text over them is `text.primary` (4.5:1, held by the test). Atlas colours tint the Rift Atlas map nodes only.
- PvP and event bar colours (`bar.good`, `bar.mid`, `bar.low`, `bar.event`, `bar.embers`) fill the bars of the batch 11 windows and HUDs only. Text over them is `text.primary` (4.5:1, held by the test).
- The colour-blind palettes of `client_chaos_access` replace the rarity values at runtime; the kit tints by `image-color`, so they apply.
- Contrast (WCAG, held by the test): `text.primary` 7:1 on every surface; secondary, muted and meaning colours 4.5:1; button labels 4.5:1 on their fill.
- `text.disabled` is below 3:1 on purpose: disabled must look off.

## 3. Spacing, size, shape

Spacing scale (logical px): `xxs` 2, `xs` 4, `s` 8, `m` 12, `l` 16, `xl` 24, `xxl` 32.
Window padding `m`. Between controls `s`. Between groups `l`. Label to its control `xs`.

Component sizes, desktop / mobile (`$mobile`):

| Size | Desktop | Mobile |
|---|---|---|
| `titleBar` | 28 | 36 |
| `button` | 24 | 32 |
| `iconButton` | 24 | 32 |
| `close` | 24 | 32 |
| `tab` | 28 | 36 |
| `row` | 24 | 36 |
| `slot` | 36 | 44 |
| `input` | 24 | 32 |
| `checkbox` | 16 | 24 |
| `scrollbar` | 8 | 12 |
| `sliderKnob` | 12 | 16 |
| `progress` | 12 | 16 |
| `badge` | 16 | 18 |

Shape: no radius in the engine, so corners are chamfered in the art.
Controls cut 1 px per corner; windows, tooltips and toasts cut 2 px (a diagonal border). Badges cut 3 px (a pill).
Borders are 1 px. Depth is one line: a top `highlight` on raised things, a top shade inside wells.

## 4. Type

Only fonts the overlay ships (`client/overlay/data/fonts`). Roles:

| Role | Font | Use |
|---|---|---|
| display | `chaos-subtitle-16px` | hub and page titles; window titles on mobile |
| title | `chaos-heading-14px` | window titles, section headings |
| body | `verdana-11px-rounded` | all UI text, rows, inputs and their placeholder |
| label | `chaos-body-12px` | button labels (no black rim, crisp on every fill) |
| labelMobile | `chaos-body-13px` | button labels on mobile |
| caption | `verdana-9px-rounded` | hints on desktop only; body on mobile |
| count | `verdana-9px-bold` | badge numbers, stack counts, bar values |
| overGame | `chaos-outline-11px` | text drawn on the game picture |

`chaos-dialogue-15px` stays for NPC speech only. No other font in a kit window.
All carry cp1252, so pt-BR accents render. Numbers in pt-BR group with a dot (`ChaosLocale`).

## 5. Components

Every interactive piece is a vertical state sheet. Cells top to bottom: normal, hover, pressed, disabled, focus.
Tabs add checked; rows add selected; check boxes have off and on halves.
The style picks a cell with `image-clip`. Pieces are 9-slice: `image-border` keeps edges and tiles the middle.

| Component | Style | Piece (1x) | Size | States | Notes |
|---|---|---|---|---|---|
| Window frame | `ChaosKitWindow`, `ChaosKitMainWindow` | `window` 98 x 72, `window_mobile` 114 x 80 | 400 x 320 default | one | borders left / right 41, top 34, bottom 22 (49 / 42 / 22 mobile); padding 43 / 12 (51 mobile); title offset 45 11 (53 14); six ornament children (section 11) |
| Title bar | part of the window | | 28 (36) | | title left 12 px in, `title` font |
| Close | `ChaosKitCloseButton` | `close` 24 cell, `close_mobile` 32 cell | 24 (32) | 5 | ghost; hover turns red; 4 px from the right and top edge, in the socket of the right corner block |
| Tabs | `ChaosKitTab` | `tab` 32 x 28 cells | h 28 (36) | 5 + checked | underline: 2 px bone line on checked |
| Primary button | `ChaosKitPrimaryButton` | `button_primary` 24 cells | 96 x 24 (120 x 32) | 5 | one per window; ember fill, dark text |
| Secondary button | `ChaosKitButton` | `button_secondary` | same | 5 | default action look |
| Danger button | `ChaosKitDangerButton` | `button_danger` | same | 5 | only for loss: delete, drop, leave |
| Icon button | `ChaosKitIconButton` | `icon_button` | 24 (32) | 5 | ghost; glyph child 16 x 16 (`chevron` sheet); `chevron_side`: two cells, left then right, for a side edge button (game_rightpaneltoggle) |
| List row | `ChaosKitRow` | `row` 16 x 24 cells | h 24 (36) | 5 + selected (`$checked` / `$on`) | 2 px bone bar left when selected |
| Slot | `ChaosKitSlot` (UIItem) | `slot` 36 cells | 36 (44) | 5 | rarity: child `ChaosKitSlotRarity`, `image-color` = rarity token |
| Tooltip | `ChaosKitTooltip` | `tooltip` 16 | auto | one | padding 6 / 10; first line item name in rarity colour |
| Toast | `ChaosKitToast*` Info, Success, Warning, Danger | `toast` 4 cells | h 32 (40) | by meaning | 3 px left bar in the meaning colour |
| Progress bar | `ChaosKitProgressBar` (+ Health, Mana, Xp) in `ChaosKitProgressTrack` | `progress_frame`, `progress_track` | h 12 (16) | one | fill is `background-color` |
| Input | `ChaosKitTextEdit` | `input` 24 cells | 160 x 24 (h 32) | 5 | focus = bone border |
| Combo box | `ChaosKitComboBox` (list: `ChaosKitComboBoxPopupMenu`, rows `...PopupMenuButton`) | `input` 24 cells, `chevron` | 160 x 24 (h 32) | 5 | chevron right; the list is a tooltip plate of 24 px rows (36) |
| Check box | `ChaosKitCheckBox` | `checkbox` 16 x 128, `checkbox_mobile` 24 x 192 | row 24 (32) | 4 off + 4 on | the whole row is the hit area |
| Mini window | base `MiniWindow` (overlay `data/styles/30-miniwindow.otui`) | `miniwindow` | 19 px band | one | the kit frame of the base side windows (Skills, containers); their 12 px title buttons stay base |
| Slider | `ChaosKitSlider` (UIScrollBar, horizontal) | `slider_track`, `slider_knob` | h 16 (24) | 5 knob | track is a child; no arrows |
| Scroll bar | `ChaosKitScrollBar` | `scroll_track`, `scroll_thumb` | w 8 (12) | 4 | no arrows: drag or wheel |
| Badge | `ChaosKitBadge`, `ChaosKitBadgeDanger`, `ChaosKitBadgeInfo` | `badge` (white pill) | h 16 (18) | one | ember = count to act on; red = problem; blue = news |
| Empty state | `ChaosKitEmptyIcon`, `ChaosKitEmptyTitle`, `ChaosKitEmptyHint` | `empty` 32; `empty_<window>` 32 | | | pixel art glyph, what is missing, how to get it. Own glyphs: `empty_guild`, `empty_market`, `empty_orb_exchange`, `empty_supply_stash`, `empty_loot_splitter`, `empty_nemesis`, `empty_death_recap`, `empty_chronicle` |
| Confirm dialog | `ChaosKitDialog` | `window` | 320 x 152 (400 x 184) | | question title, one or two lines, Cancel left, action right |
| Panel / card | `ChaosKitPanel`, `ChaosKitCard` | `panel`, `card` | | | panel = well (lists, grids); card = raised group |
| Separator, scrim | `ChaosKitSeparator`, `ChaosKitScrim` | none | 1 px | | `border.subtle`; `scrim` behind a modal |

State look, for all:

- **normal**: the resting look.
- **hover**: one step lighter (fill or edge). Text of idle tabs goes to `text.primary`.
- **pressed**: one step darker, a 1 px shade on top, label down 1 px.
- **disabled**: `surface.disabled`, `border.disabled`, `text.disabled`. No hover. Cursor stays an arrow.
- **focus**: bone edge (`text.primary`); on a filled button an inner ring. Keyboard users always see where they are.

## 6. Layout

- **Window grid.** Widths in steps of 40: 240, 320, 400, 480, 560, 640, 800. Heights fit the content on the 8 px grid.
- **Where windows open.** Desktop: the first window right of the centre column, top under the HUD; the next one left of it. Mobile: centred.
  A window that needs more than two thirds of the phone height opens as a sheet: centred, 8 px margins.
- **One modal at a time.** A modal (dialog, confirm) brings the scrim and locks input to itself. A second modal replaces the first.
- **Esc** closes the top window, then the next. Enter runs the primary button of a dialog.
- **Buttons.** Bottom row, 8 px apart. Primary at the right edge, secondary left of it. Danger never sits where primary does by default.
- **Tabs** at the top of the body, under the title bar, full width line under them.
- **Touch.** Every target at least 32 logical px on mobile (the test holds it). A small check box or scroll thumb is fine when its row is the target.
- **Desktop hit size** at least 20 px.
- **Lists** scroll inside a panel; the window never scrolls as a whole.
- **No hidden actions.** Every right click or drag has a visible button or menu entry as well.

## 7. Motion

The engine animates opacity and position from Lua; keep it small.

| What | How | Time |
|---|---|---|
| Window open | fade in 0 to 1 | 120 ms |
| Window close | fade out | 80 ms |
| Tooltip | appears after 300 ms hover, no fade | 0 |
| Toast | fade in, stays 4 s (errors 6 s), fades out | 150 ms in, 300 ms out |
| Scrim | fades with its modal | 120 ms |
| Hover, press | instant | 0 |
| Progress fill | moves to the new value | 200 ms |

Nothing bounces, pulses or loops in a window. Motion never blocks input.

## 8. Writing

- pt-BR first; every text through `tr()` with its pt-BR entry (`check_locales.py`).
- Buttons: one verb, maybe an object. "Equipar", "Vender", "Descartar item". Not "Clique aqui para equipar".
- Titles: the noun of the window. "Inventário", "Forja". No "Janela de".
- Confirm: the question as title ("Descartar item?"), the consequence in one line, the action verb on the button. Never "OK" / "Sim" on a destructive button.
- Empty states: what is missing, then how to get it. "Nada aqui ainda." / "Itens que você pegar aparecem aqui."
- Errors: what happened and what to do, one line each. No codes.
- Numbers: pt-BR groups (12.480), units after the number.
- At most two lines of text in a row; longer text goes to a help card (`game_howitworks`), not into the window.
- Labels fit their buttons in both languages (`check_text_fit.py`).

## 9. How it fits the engine

- **Styles.** `chaos_kit.otui` is imported by `client_chaos_theme` after `styles.otui` and `compat.otui`. A module uses `ChaosKitButton` like any style.
- **Nine-slice.** `image-source` + `image-border` (or per side). The engine keeps the corners, tiles the edges and the middle.
  The kit is flat, so tiling and stretching look the same.
- **State sheets.** `image-clip` per state block. A state block is not undone when the state ends: every property a state sets has a base value in the style.
  Blocks match in the order written; the kit writes focus, hover, pressed, disabled so the later wins.
- **Mobile.** `$mobile` sets the bigger size. When it swaps a sheet (close, check box), every state block that sets a clip has a `$mobile <state>` twin after it (the test holds this).
- **Tinting.** White pieces (`badge`, `slot_rarity`) take `image-color`. One piece serves every meaning and every rarity.
- **Progress bars.** The engine draws `background-color` clipped to the percent, then the image. So the bar's image is a frame with a clear middle; the opaque well is the `ChaosKitProgressTrack` parent.
- **Scroll bars and sliders.** `UIScrollBar` looks up its two arrow buttons, so the kit keeps them as zero-size phantoms.
- **2x pieces.** `kit/x2/` holds each piece drawn at twice the size (borders x2). Today the UI scale (`game_chaosuiscale`) stretches the 1x pieces with hard edges, which keeps them sharp.
  The x2 set is for a future path that picks `x2/` at scale 2 and draws it at half size; glyphs are finer there.
- **Lua.** `ChaosKit.color(name)`, `ChaosKit.size(name, mobile)`, `ChaosKit.fonts.title`, `ChaosKit.images`. Generated with the pieces; never hand-edited.
- **Skins.** The kit has one look in every interface skin for now: Forja de Brasas (section 11). The look of before stays drawable as `plain`.
- **Style children.** The engine makes a style's children before the widget's own, so content draws over them. They draw over the window title text too: no child lies under the title.
  Children anchored to the parent sit inside its padding, so their margins are the wanted place minus the padding (43 / 12, mobile 51 / 12).

## 10. Moving a window to the kit

1. Swap the window style to `ChaosKitWindow` and its close control to `ChaosKitCloseButton` (`check_window_close.py` accepts it).
2. Swap controls one for one (Button to `ChaosKitButton`, the main action to `ChaosKitPrimaryButton`).
3. Set paddings and gaps from the spacing scale; size on the 40 px grid.
4. Add `$mobile` sizes or rely on the kit's; run `check_mobile_layout.py`.
5. Move painted colours in Lua to `ChaosKit.color`.
6. Check pt-BR fit (`check_text_fit.py`) and look at it at 1280 x 720 and 960 x 540.

Preview sheets: `python3 -I client/tools/gen_ui_kit.py --preview DIR` writes `kit_states.png` (every component, every state) and two inventory mocks built from kit pieces only (`mock_1280x720.png`, `mock_960x540.png`). Never committed.

## 11. Forja de Brasas (the live look)

Owner 2026-12-07: direction A, Forja de Brasas, made strong, is the live look. `TOKENS` hold its values.
The look of before is the set `plain`: same piece names, sizes and borders, so `chaos_kit.otui` fits both.

- **Body calm.** The window body is a hammered texture within 6 L* of `surface.base`. Primary text keeps 7:1 on its lightest pixel. All weight sits on the frame and the header.
- **Frame.** 6 px of blackened iron, a two-tone bevel lit top left, rivets along the strips. A bottom bracket in each lower corner.
- **Corner blocks.** Forged blocks of 33 px (41 mobile) in the top corners. The right one holds the socket of the close X (24 px at 4, 4; 32 mobile).
- **Title plate.** A hammered iron sign with angled ends, baked into the window piece. Its text rows are flat along x, so the 9-slice stretch keeps it. Title at 45, 11 (53, 14 mobile).
- **Bronze seam.** Under the plate (`ornament_band`) and along the frame joints. Quiet bronze: ember is left to the main action.
- **Slabs.** The primary button is the one hot ember slab. A checked tab and a selected row are `surface.active` with a bone line.
- **Cards.** `card` 6 px border with riveted corners; `card_hover` adds a bronze underline (hub cards `$hover`).
- **Slots.** A forged inset; `slot_rarity` is a soft white glow tinted by `image-color`.
- **HUD pieces.** `portrait_ring` 56 (72 mobile): the portrait in a riveted iron ring with an ember glow. `x2/orb_frame` 152: drawn at 2x over the orb ring, the opening kept. `plaque` 64 high (76 mobile): the monster bar's riveted plaque with spiked ends, 3-slice of 18 px ends.

Window children (`ChaosKitWindow`, all `phantom: true`, `image-repeated: true`):

| Child | Piece | Place (desktop) |
|---|---|---|
| `kitGrain` | `surface_grain` 64 | the body under the plate, inside the frame |
| `kitBand` | `ornament_band` 48 x 6 | the bronze seam under the plate, between the blocks |
| `kitEdgeTop` | `ornament_edge_t` | top frame between the blocks |
| `kitEdgeBottom` | `ornament_edge_b` | bottom frame |
| `kitEdgeLeft`, `kitEdgeRight` | `ornament_edge_l` / `_r` 6 x 48 | side frames below the blocks |

- **Rules.** Every stretched window row and column stays one colour (the test holds it). The style borders equal `WINDOW_GEOM` (the test holds it). Hard alpha, except glyphs and `slot_rarity`.
- **Preview.** `gen_ui_kit.py --preview DIR` draws the live set.
- **Roll back.** Set `DEFAULT_VARIANT = 'plain'`, put the values below back into `TOKENS`, rerun the generator. The children then lay clear pieces.

Token values of the `plain` look (every other token keeps the value of section 2):

| Set | Token | Value |
|---|---|---|
| plain | `surface.base` | `#131117` |
| plain | `surface.title` | `#1a171f` |
| plain | `surface.inset` | `#0c0b0f` |
| plain | `surface.raised` | `#221e28` |
| plain | `surface.raisedHover` | `#2c2733` |
| plain | `surface.raisedPressed` | `#18151c` |
| plain | `surface.selected` | `#2a1d14` |
| plain | `surface.tooltip` | `#0f0d12` |
| plain | `surface.disabled` | `#18161b` |
| plain | `border.outer` | `#050406` |
| plain | `border.subtle` | `#2b2731` |
| plain | `border.strong` | `#433c4a` |
| plain | `border.disabled` | `#24212a` |
| plain | `highlight` | `#2f2a36` |
| plain | `text.primary` | `#ece5d8` |
| plain | `text.secondary` | `#aaa192` |
| plain | `text.muted` | `#8a8176` |
| plain | `text.disabled` | `#5a534b` |
| plain | `text.onAccent` | `#1c1208` |
| plain | `accent` | `#e58a3a` |
| plain | `accent.hover` | `#f4a35c` |
| plain | `accent.pressed` | `#b86a26` |
| plain | `accent.edge` | `#8a4a16` |

## 12. Destination windows

Owner 2026-12-29: Dungeons follows the "boss stage" model. A destination window (Dungeons; Raid and Season when they are redrawn) may show one stage picture with soft light and gradients behind the boss. The exception covers that picture only: frame, buttons, text and lists stay flat kit pieces. Ember stays on the one main action.

Owner 2027-01-02 ("Pode fazer todos"): boss and reward windows wear the dragon crest (O1361). Styles `ChaosKitDragonCrest`, `ChaosKitDragonVineLeft` and `ChaosKitDragonVineRight` of `client_chaos_theme/dragon_crest.otui`, put last in the window. They take no room, no clicks and no focus. Worn by Raid, Boss Spawns, Dungeons, Rewards and Unveil. A working window (bag, market, skills) never wears it. The title stays left of the crest: at 1x it may reach 120 px before the middle. Art: `client/tools/gen_dragon_crest.py`.
