#!/bin/bash
# Regenerates the shipped bitmap fonts (client/overlay/data/fonts/chaos/) from the OFL fonts in client/fonts-src/
# with tools/make_fonts.py:  bash client/tools/make_ofl_fonts.sh
# tools/assemble_client.sh checks that they fit the client's font atlas (make_fonts.py --atlas-check) after it has
# removed the unused stock fonts that make the room. The names are by role, not by family: the OFL does not let a
# converted font carry a Reserved Font Name, and the client code asks for roles (client_chaos_theme
# ChaosTheme.fonts). See client/MANIFEST.md "OFL fonts".
set -euo pipefail
HERE="$(cd "$(dirname "$0")/.." && pwd)"
SRC="$HERE/fonts-src"
OUT="$HERE/overlay/data/fonts/chaos"
MK=(python3 -I "$HERE/tools/make_fonts.py")
CINZEL="$SRC/Cinzel/Cinzel-VariableFont_wght.ttf"
rm -f "$OUT"/chaos-*.otfont "$OUT"/chaos-*.png
mkdir -p "$OUT"
# title: window titles (Cinzel Decorative Bold since O888: Cinzel's capitals with swash forms, its lower case is small
# capitals; the same 512 slot of the font atlas as the Cinzel Bold sheet it replaced)
"${MK[@]}" "$SRC/CinzelDecorative/CinzelDecorative-Bold.ttf" --name chaos-title --sizes 15 --shadow 1,1 --out "$OUT"
# Every font holds the glyphs 32..255 (cp1252: accents, € – — “ ” …), the client draws a string byte by byte.
# splash: the login "PRESS ANY KEY TO START" (upper case; with the whole range for the pt-BR "APERTE QUALQUER TECLA
# PARA COMEÇAR": a 512 slot of the font atlas, the room of the dropped outline 12 px below)
"${MK[@]}" "$CINZEL" --weight 700 --name chaos-splash --sizes 20 --outline 1 --shadow 1,1 --out "$OUT"
# Desktop Dungeons titles. The canonical titles use ASCII and the window can fall back to the full-range splash face.
"${MK[@]}" "$CINZEL" --weight 700 --name chaos-dungeon-title --sizes 40 --last 126 --tight --outline 1 --shadow 1,1 --out "$OUT"
# subtitle and heading: the Codex page title / crafting item name, the Codex section headings (Alegreya SC Bold;
# its own space is 0.17 em, 2 px at these sizes; the heading --tight: its sheet then fits a 256 slot)
ASC="$SRC/AlegreyaSC/AlegreyaSC-Bold.ttf"
"${MK[@]}" "$ASC" --name chaos-subtitle --sizes 16 --shadow 1,1 --space-width 4 --out "$OUT"
"${MK[@]}" "$ASC" --name chaos-heading --sizes 14 --tight --shadow 1,1 --space-width 4 --out "$OUT"
# dialogue: what NPCs say (IM Fell English Roman; plain, the bubble's plate is dark)
"${MK[@]}" "$SRC/IMFellEnglish/IMFeENrm28P.ttf" --name chaos-dialogue --sizes 15 --space-width 4 --out "$OUT"
# body: a trial body font, off by default (Alegreya Sans Medium)
"${MK[@]}" "$SRC/AlegreyaSans/AlegreyaSans-Medium.ttf" --name chaos-body --sizes 12,13 --space-width 3 --out "$OUT"
# outline: small text drawn straight over the game picture (the login scene's name plates): Alegreya Sans Medium 11
# with an antialiased round 1 px border (--border), so it reads on light and dark ground alike. The per mille sign and
# the em dash are squeezed (--max-cell-width) so it keeps a 256 slot of the font atlas. (A 12 px size had no user;
# its slot went to the full-range splash.)
ASM="$SRC/AlegreyaSans/AlegreyaSans-Medium.ttf"
"${MK[@]}" "$ASM" --name chaos-outline --sizes 11 --border 1.0 --space-width 3 --max-cell-width 14 --out "$OUT"
# display: big captions over the game picture (the login scene's place name, the character list's hero name): Cinzel
# Bold 16 with the border and a shadow; glyphs space..~ only (ASCII: place and character names are never accented),
# which keeps the sheet in a 256 slot (the whole range needs a 512 the font atlas does not have)
"${MK[@]}" "$CINZEL" --weight 700 --name chaos-display --sizes 16 --last 126 --border 1.0 --shadow 1,1 \
  --space-width 5 --out "$OUT"
# ui: replacements of the small stock UI fonts whose sheets lack the pt-BR letters (verdana-9px, -9px-bold and
# -9px-rounded hold cp1250: "ê" drew "ę", "ã" "ă"; verdana-11px-rounded squashes the accented capitals to lower case
# height; verdana-8px-rounded has its own order past "~"). PT Sans Regular, hinted monochrome pixels (--mono) like the
# stock sheets, the accents as pixel marks (--pixel-accents), a pixel bold (--embolden 1) and the stock "rounded" dark
# rim (--outline 1 --cross-outline). Each keeps the stock font's name and geometry (glyph cell, baseline row, height,
# y-offset, line advance, space): its .otfont replaces the stock file of that name in data/fonts/ (the stock sheet
# is then never loaded) and the sheet keeps the stock sheet's 256 atlas slot. The digit-only verdana-cap-bold (item
# counts) stays stock.
PTS="$SRC/PTSans/PT_Sans-Web-Regular.ttf"
UI=("${MK[@]}" "$PTS" --mono --pixel-accents --out "$OUT" --otfont-out "$OUT/..")
RIM=(--outline 1 --cross-outline --outline-color 0,0,0,255 --embolden 1)
NOTE='Cinders of Chaos: replaces the stock font of this name (its sheet lacks the pt-BR letters) with a sheet made\nfrom PT Sans (SIL OFL 1.1, data/fonts/chaos/OFL-PTSans.txt) by tools/make_ofl_fonts.sh, same name and geometry.'
"${UI[@]}" --name chaos-ui --sizes 10 --font-name verdana-9px --cell 13,13 --baseline 9 --height 13 --line 9 \
  --space-width 3 --comment "$NOTE"
# body and caption (O1097): the two fonts of nearly every text of the interface. The hinted 1 bit pixels with their hard
# black rim and 2 px between letters read as noise, so both are antialiased with a soft 1 px border (--border: still
# readable over the map), 1 px tighter,
# the half-covered pixels filled up (--ink-gamma) and the word space 4 px on screen. Same line advance, height and 256 slot; no string gets wider.
SOFT=("${MK[@]}" "$PTS" --border 1.0 --ink-gamma 0.7 --letter-spacing -1 --out "$OUT" --otfont-out "$OUT/..")
"${SOFT[@]}" --name chaos-ui-soft --sizes 11 --font-name verdana-9px-rounded --cell 13,14 --baseline 10 \
  --height 12 --line 12 --space-width 5 --comment "$NOTE"
"${SOFT[@]}" --name chaos-ui-soft --sizes 13 --font-name verdana-11px-rounded --cell 16,16 --baseline 11 \
  --height 16 --y-offset -2 --line 13 --space-width 5 --comment "$NOTE"
# counts, key names and the text on progress bars: the caption with fuller stems
"${MK[@]}" "$PTS" --border 1.0 --ink-gamma 0.45 --letter-spacing -1 --out "$OUT" --otfont-out "$OUT/.." \
  --name chaos-ui-strong --sizes 11 --font-name verdana-9px-bold --cell 13,14 --baseline 10 \
  --height 12 --line 12 --space-width 5 --comment "$NOTE"
# the "lowspace" stock font was the 11 px one 1 px tighter; the body font is that tight itself now: the same sheet and spacing
"${SOFT[@]}" --name chaos-ui-soft --sizes 13 --font-name verdana-11px-rounded-lowspace --cell 16,16 --baseline 11 \
  --height 16 --y-offset -2 --line 13 --space-width 5 --comment "$NOTE"
# the stock 8 px sheet has no space-width, so the client gives its space the cell width (12): kept
"${UI[@]}" --name chaos-ui-rounded --sizes 8 "${RIM[@]}" --font-name verdana-8px-rounded --cell 12,12 --baseline 8 \
  --height 12 --line 12 --space-width 11 --comment "$NOTE"
# chaos-outline-12px is gone (its atlas room went to the splash): an install updated over an older one keeps the old
# chaos-outline-12px.png, and that sheet loaded as well would fill the font atlas (fatal at start). This stub carries
# the name of a font loaded before it, so the client skips it (FontManager::importFont), like the replaced stock fonts.
cat > "$OUT/chaos-outline-12px.otfont" <<'OTF'
// Cinders of Chaos: chaos-outline-12px was dropped (client/MANIFEST.md "OFL fonts"). This stub replaces the old file
// of an updated install with the name of a font loaded before it, so the client skips it and its old sheet takes no
// font atlas slot.
Font
  name: Icon-VBold-11px
  texture: /data/fonts/Icon-VBold-11px
  height: 15
  glyph-size: 22 15
  space-width: 4
OTF
rm -f "$OUT/chaos-outline-12px.png"
# the OFL wants its text (with the copyright line) in every copy that ships the fonts
for f in Cinzel CinzelDecorative AlegreyaSC IMFellEnglish AlegreyaSans PTSans; do cp "$SRC/$f/OFL.txt" "$OUT/OFL-$f.txt"; done
# mono (O888): Terminus TTF 12 px, hinted monochrome, for chat and terminal numbers. Not loaded at start: data/fonts-extra/
# is outside data/fonts/ (client_styles imports only that), because the font atlas has no free 256 slot and the client
# has no chat font option; a module that wants it imports it (g_fonts.importFont) once a slot is free.
EXTRA="$HERE/overlay/data/fonts-extra"
mkdir -p "$EXTRA"
rm -f "$EXTRA"/chaos-mono-*.otfont "$EXTRA"/chaos-mono-*.png
"${MK[@]}" "$SRC/Terminus/TerminusTTF-4.49.3.ttf" --name chaos-mono --sizes 12 --mono --out "$EXTRA"
cp "$SRC/Terminus/OFL.txt" "$EXTRA/OFL-Terminus.txt"
