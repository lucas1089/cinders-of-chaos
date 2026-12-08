#!/usr/bin/env bash
# The map editor folder of the Windows packages (windows-package.yml), one code path for both downloads that carry it:
#   CindersOfChaos-Windows.zip     mapeditor\ of the whole game (job package)
#   CindersOfChaos-MapEditor.zip   the editor alone with the game's sprite pair and map (job package, or job editor
#                                  when the run's input editor_only is ticked)
# Run from the job's workspace, with the repository checked out in chaos/ (this script finds it by its own path).
# Subcommands, in the order the jobs call them:
#   fetch ENV_OUT            get the editor's release zips into editordl/ (input map_editor: ours, else upstream) and
#                            build the script pack cinderspack/ (server/tools/gen_editor_scripts.py); writes the
#                            key=value lines the workflow takes as step outputs (kind, tag, version, repo, windows,
#                            source, the sha256s, for ours upstream / patches / commit) to ENV_OUT.
#                            Needs MAP_EDITOR, EDITOR_TAG, GITHUB_REPOSITORY and GH_TOKEN.
#   things ASSETS OUT        the merged pair of windows-assets (things/things-1098.tar.xz.partNN) unpacked into OUT,
#                            its Tibia.dat held to client_pair.py PAIR_ASSETS
#   folder ED SERVER ENV     the editor folder ED from the release zip of `fetch` (ENV its key=value file) and the
#                            game's server folder SERVER: updater rule, source zip, settings key, CHANGES.txt, our
#                            brushes, creatures.xml, items.xml / items.otb, cinders\, worldgen\ (best effort)
#   pair ED THINGS           the pair's files (Tibia.dat, the single Tibia.spr: the editor cannot read shards) moved
#                            from THINGS into ED\client, and the editors' Tibia.otfi written from them
#   bundle ED WORLD OUT      the editor download's folder OUT (hard links): everything of ED, WORLD (the server's
#                            data\world: the .otbm with its spawn and house files) as world\, open-map-editor.bat,
#                            map-editor-settings.ps1, README.txt (tools/windows/mapeditor-package/) and PACKAGE_INFO.txt
set -euo pipefail

CHAOS=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)

die() { echo "::error::$*"; exit 1; }
crlf() { sed 's/\r$//; s/$/\r/' "$1" > "$2"; }
ev() {  # key, env file: the value of key=... (first one)
  sed -n "s/^$1=//p" "$2" | head -n 1
}

cmd_fetch() {
  local out=$1 src kind tag ok try pack_pid repo
  sudo apt-get update -qq
  sudo apt-get install -y -qq luajit
  (python3 -I "$CHAOS/server/tools/gen_editor_scripts.py" cinderspack > cinderspack.log 2>&1) &
  pack_pid=$!
  src=$(python3 -I "$CHAOS/tools/windows/editor_release.py" repo)
  kind=${MAP_EDITOR:-ours}
  tag=
  if [ "$kind" = ours ]; then
    if gh release list -R "$GITHUB_REPOSITORY" --limit 200 --json tagName,createdAt,isDraft > releases.json &&
       tag=$(python3 -I "$CHAOS/tools/windows/editor_release.py" latest-tag releases.json); then
      echo "map editor: our build, release $tag of $GITHUB_REPOSITORY"
      ok=
      for try in 1 2 3; do
        rm -rf editordl
        mkdir editordl
        gh release download "$tag" -R "$GITHUB_REPOSITORY" -D editordl -p '*-windows-x64.zip' \
          -p '*-source.zip' -p SHA256SUMS.txt -p BUILD_INFO.txt || { sleep 30; continue; }
        if python3 -I "$CHAOS/tools/windows/editor_release.py" verify editordl --ours > editor.env; then
          ok=1
          break
        fi
        echo "::warning::our map editor download $try does not match its SHA256SUMS.txt"
        sleep 30
      done
      if [ -z "$ok" ]; then
        echo "::warning::our map editor release $tag failed its checks: this package ships the upstream release"
        kind=upstream
      fi
    else
      echo "::warning::no mapeditor-* release of our build yet (run the workflow Map editor build on main): this package ships the upstream release"
      kind=upstream
    fi
  fi
  if [ "$kind" = upstream ]; then
    tag=$EDITOR_TAG
    echo "map editor: upstream $src, release $tag"
    ok=
    for try in 1 2 3; do
      rm -rf editordl
      mkdir editordl
      gh release download "$tag" -R "$src" -D editordl -p '*-windows-x64.zip' -p '*-source.zip' \
        -p SHA256SUMS.txt -p update-manifest.json || { sleep 60; continue; }
      if python3 -I "$CHAOS/tools/windows/editor_release.py" verify editordl > editor.env; then
        ok=1
        break
      fi
      echo "::warning::map editor download $try does not match its SHA256SUMS.txt (the release is being updated?)"
      sleep 60
    done
    [ -n "$ok" ] || die "the map editor's release files do not match SHA256SUMS.txt"
  fi
  cat editor.env
  # the upstream repository (the one our build was made from, else the credits): the settings key of the upstream
  # program is named after it; ours since O388 has its own (Software\Cinders\CindersMapEditor, editor_release.py)
  repo=$(ev upstream_repo editor.env)
  {
    grep -v '^upstream_repo=' editor.env
    echo "repo=${repo:-$src}"
    echo "kind=$kind"
    echo "tag=$tag"
  } > "$out"
  if ! wait "$pack_pid"; then
    tail -n 40 cinderspack.log
    die "the editor script pack failed"
  fi
  tail -n 3 cinderspack.log
  test -f cinderspack/generate_area.lua
  test -f cinderspack/plans/index.txt
}

cmd_things() {
  local assets=$1 out=$2 want have
  (cd "$assets" && sha256sum --ignore-missing -c SHA256SUMS.parts)
  mkdir -p "$out"
  # the pair is one archive cut in 95 MB parts since pair 36 (GitHub refuses files over 100 MB)
  cat "$assets"/things/things-1098.tar.xz.part* | xz -d -T0 | tar -xf - -C "$out"
  if ! test -f "$out/Tibia.dat" || ! test -f "$out/Tibia.spr"; then
    die "the pair archive has no Tibia.dat / Tibia.spr"
  fi
  # the server job recorded client_pair.py PAIR_ASSETS (prepare_server.sh); the dat must be that pair
  want=$(python3 -I "$CHAOS/server/tools/client_pair.py" assets-md5)
  have=$(md5sum "$out/Tibia.dat" | cut -d' ' -f1)
  [ "$have" = "$want" ] ||
    die "Tibia.dat md5 $have is not pair $(python3 -I "$CHAOS/server/tools/client_pair.py" assets) ($want): raise PAIR_ASSETS / PAIR_ASSETS_DAT_MD5 in server/tools/client_pair.py"
}

cmd_folder() {
  local ED=$1 server=$2 env=$3 kind top updater n exe wg_rc
  local wg_py_url wg_np_url wg_lj_commit
  kind=$(ev kind "$env")
  # the map editor (O381, O387): its release zip (ours or upstream, fetch) unpacked into ED (one folder in the zip:
  # the program, its DLLs, qml\, data\ with one folder per client version, LICENSE, NOTICE; ours also
  # BUILD_INFO.txt), checked by fetch against SHA256SUMS.txt.
  # Kept as it is, but for the package changes listed in CHANGES.txt: the 10.98 creature and item lists are the
  # game's, and the self-updater:
  #   - our build with its updater (Cinders Map Editor, patch 0009, O388): kept. It updates from the releases of
  #     this repository (rolling release mapeditor-latest) and never overwrites the files listed in
  #     update-keep.txt (the game's data\1098 lists).
  #   - upstream, or an older build of ours: left out (it would replace this folder with the upstream release).
  mkdir -p "$ED" editorzip
  unzip -q "editordl/$(ev windows "$env")" -d editorzip
  top=$(find editorzip -mindepth 1 -maxdepth 1 -type d)
  [ "$(echo "$top" | wc -l)" -eq 1 ] || die "the map editor zip does not hold one folder"
  cp -a "$top"/. "$ED/"
  rm -rf editorzip
  updater=removed
  if [ "$kind" = ours ] && [ -f "$ED/CindersMapEditor.exe" ] && [ -f "$ED/CindersMapEditorUpdater.exe" ]; then
    updater=kept
    printf '%s\r\n' "# The editor's updater never overwrites these files (the game's lists, windows-package.yml)." \
      "data/1098/creatures.xml" "data/1098/items.xml" > "$ED/update-keep.txt"
  else
    find "$ED" -maxdepth 1 -iname '*updater*.exe' -print -delete
  fi
  echo "map editor self-updater: $updater"
  n=$(find "$ED" -maxdepth 1 -iname '*.exe' ! -iname '*updater*.exe' | wc -l)
  [ "$n" -eq 1 ] || die "the map editor folder holds $n programs besides the updater (open-map-editor.bat needs one)"
  exe=$(find "$ED" -maxdepth 1 -iname '*.exe' ! -iname '*updater*.exe')
  if ! test -f "$ED/LICENSE" || ! test -f "$ED/NOTICE" || ! test -d "$ED/data/1098"; then
    die "the map editor zip has no LICENSE, NOTICE or data/1098"
  fi
  # the source of exactly this program (AGPL-3.0: we pass on the binary, so its source goes with it)
  mkdir -p "$ED/source"
  cp "editordl/$(ev source "$env")" "$ED/source/"
  # where the editor keeps its settings (HKCU), read from the program (ours first, then the upstream names);
  # open-map-editor.bat presets them from it
  if python3 -I "$CHAOS/tools/windows/editor_release.py" settings-key "$exe" "$(ev repo "$env")" \
      > "$ED/settings-key.txt"; then
    sed -i 's/$/\r/' "$ED/settings-key.txt"
  else
    rm -f "$ED/settings-key.txt"
    echo "::warning::the map editor's settings key was not found in the program: open-map-editor.bat presets nothing"
  fi
  # shellcheck disable=SC2028  # the backslashes are Windows paths, written as they are (bash's echo expands nothing)
  {
    echo "Map editor of this package"
    echo
    if [ "$kind" = ours ]; then
      echo "Program: our build of https://github.com/$(ev repo "$env"): upstream commit"
      echo "  $(ev upstream "$env") + our patches $(ev patches "$env")"
      echo "  (mapeditor/patches of Cinders of Chaos commit $(ev commit "$env");"
      echo "  GitHub release $(ev tag "$env") of $GITHUB_REPOSITORY, BUILD_INFO.txt in this folder)."
      echo "  Licence GNU AGPL-3.0: LICENSE and NOTICE in this folder. zip sha256"
      echo "  $(ev windows_sha256 "$env")"
      echo "Source: source\\$(ev source "$env") (the same release): the patched source of this"
      echo "  program, our patches and the pin in its folder cinders-patches. sha256"
      echo "  $(ev source_sha256 "$env")"
      echo
      echo "Changed by the Cinders of Chaos package (the program is the build above):"
    else
      echo "Program: version $(ev version "$env") of https://github.com/$(ev repo "$env")"
      echo "  (GitHub release $(ev tag "$env")), licence GNU AGPL-3.0: LICENSE and NOTICE in this folder."
      echo "  zip sha256 $(ev windows_sha256 "$env")"
      echo "Source: source\\$(ev source "$env") (the same release), sha256"
      echo "  $(ev source_sha256 "$env")"
      echo
      echo "Changed by the Cinders of Chaos package (the program itself is unchanged):"
    fi
    if [ "$updater" = kept ]; then
      echo "  - update-keep.txt: the self-updater (Cinders Map Editor, start window) installs newer builds of"
      echo "    ours from $GITHUB_SERVER_URL/$GITHUB_REPOSITORY/releases and never overwrites the files listed"
      echo "    there (the two lists below). After an update BUILD_INFO.txt names the new build; its source is"
      echo "    the -source.zip of that release."
    else
      echo "  - the self-updater program is left out, so the editor stays at this version (it would replace"
      echo "    this folder, the lists below included). A newer editor comes with a newer package."
    fi
    echo "  - data\\1098\\creatures.xml: every monster and NPC of the game (tools/windows/editor_creatures.py)"
    echo "  - data\\1098\\items.xml: the game server's items.xml (open-map-editor.bat copies it again)"
    echo "  - data\\1098\\brushes.json, tilesets.json: our grounds with their border sets (brush names \"cinders ...\")"
    echo "    and the palettes Cinders (terrain) and Cinders objects / Cinders border pieces (RAW), added to the"
    echo "    editor's own entries (mapeditor/tools/merge_brushes.py); nothing of the editor's was removed"
    echo "Added (not part of the editor):"
    echo "  - client\\: the game's 10.98 Tibia.dat, Tibia.spr, Tibia.otfi and items.otb"
    echo "  - cinders\\: our scripts for Tools > Lua Scripts (cinders\\README.txt)"
    echo "  - settings-key.txt: where the editor keeps its settings (open-map-editor.bat presets them)"
  } | sed 's/$/\r/' > "$ED/CHANGES.txt"
  mkdir -p "$ED/client" "$ED/data/1098"
  # our grounds, border sets and palettes (O514). Our build's zip has them already (mapeditor-build.yml); this
  # covers the upstream fallback and an older build of ours. Idempotent.
  python3 -I "$CHAOS/mapeditor/tools/merge_brushes.py" "$ED/data/1098" ||
    echo "::warning::our brushes were not merged into the map editor (O514): the palette Cinders is missing"
  # the 10.98 profile reads data\1098\creatures.xml: Chaos monsters first (a name there wins), then every
  # monster and NPC of the packaged server (without them their spawns are empty grey squares, owner 2026-11-03)
  python3 -I "$CHAOS/tools/windows/editor_creatures.py" "$ED/data/1098/creatures.xml" \
    "$CHAOS/server/data/monster/monsters/chaos" "$server/data/monster" "$server/data/npc"
  cp "$server/data/items/items.xml" "$ED/data/1098/items.xml"
  # it reads items.otb from the client folder, next to Tibia.dat / Tibia.spr (pair)
  cp "$server/data/items/items.otb" "$ED/client/items.otb"
  # our area generator and plans for its Lua scripts (built by fetch)
  cp -a cinderspack "$ED/cinders"
  # File > New world (O856, mapeditor patch 0096): the world generator next to the editor, worldgen\: its files
  # with the repository layout (mapeditor/worldgen_files.txt), an embeddable Python 3.12 with numpy (the audits) and
  # luajit.exe (the area planner) cross-built from a pinned commit. Every download is checked against the pins of
  # mapeditor/tools/pack_worldgen.py. The editor's updater never removes it (it only copies the files of its
  # release zip).
  # best effort: the editor ships without worldgen\ when this part fails (the dialog then writes the spec and the
  # command), so a fault here never stops the package; a plain subshell (not an `if` condition, where bash ignores
  # set -e) with the shell's -e off around it
  set +e
  (
    set -e
    sudo apt-get install -y -qq gcc-mingw-w64-x86-64
    wg_py_url=$(python3 -I "$CHAOS/mapeditor/tools/pack_worldgen.py" pins | awk '$1 == "python" {print $2}')
    wg_np_url=$(python3 -I "$CHAOS/mapeditor/tools/pack_worldgen.py" pins | awk '$1 == "numpy" {print $2}')
    wg_lj_commit=$(python3 -I "$CHAOS/mapeditor/tools/pack_worldgen.py" pins | awk '$1 == "luajit" {print $3}')
    mkdir -p wgdl
    curl -fsSL --retry 3 -o wgdl/python-embed.zip "$wg_py_url"
    curl -fsSL --retry 3 -o "wgdl/$(basename "$wg_np_url")" "$wg_np_url"
    git init -q wgdl/luajit
    git -C wgdl/luajit fetch -q --depth 1 https://github.com/LuaJIT/LuaJIT "$wg_lj_commit"
    git -C wgdl/luajit checkout -q FETCH_HEAD
    if ! make -C wgdl/luajit -j"$(nproc)" HOST_CC=gcc CROSS=x86_64-w64-mingw32- TARGET_SYS=Windows \
        BUILDMODE=static > wgdl/luajit.log 2>&1; then
      tail -n 40 wgdl/luajit.log
      echo "luajit.exe for the world generator did not build"
      exit 1
    fi
    python3 -I "$CHAOS/mapeditor/tools/pack_worldgen.py" files "$ED/worldgen"
    python3 -I "$CHAOS/mapeditor/tools/pack_worldgen.py" runtime "$ED/worldgen" --python wgdl/python-embed.zip \
      --numpy "wgdl/$(basename "$wg_np_url")" --luajit wgdl/luajit/src/luajit.exe
    sed 's/\r$//; s/$/\r/' wgdl/luajit/COPYRIGHT > "$ED/worldgen/luajit/COPYRIGHT.txt"
    printf '%s\r\n' "Added (not part of the editor): worldgen\\ for File > New world (O856): the world generator of" \
      "  Cinders of Chaos (server/tools/world_gen.py and the files it reads), Python 3.12 embeddable with numpy," \
      "  luajit.exe; FILES.txt lists every file with its sha256" >> "$ED/CHANGES.txt"
  )
  wg_rc=$?
  set -e
  if [ "$wg_rc" -ne 0 ]; then
    echo "::warning::worldgen for File > New world was not packaged; the editor ships without it"
    rm -rf "$ED/worldgen"
  fi
  rm -rf wgdl
}

cmd_pair() {
  local ED=$1 things=$2
  mkdir -p "$ED/client"
  find "$things" -maxdepth 1 -type f -name 'Tibia.*' -exec mv -t "$ED/client/" {} +
  test -f "$ED/client/Tibia.dat"
  test -f "$ED/client/Tibia.spr"
  # the editors' sprite info file: without a .otfi beside the dat a map editor takes transparency as off and reads
  # our RGBA spr as RGB (black boxes and stripes in the item palette, owner 2026-11-02); read from the spr
  python3 -I "$CHAOS/tools/windows/editor_versions.py" "$ED/client" --otfi "$ED/client/Tibia.otfi"
  grep -q 'transparency: true' "$ED/client/Tibia.otfi"
}

cmd_bundle() {
  local ED=$1 world=$2 out=$3 f
  for f in Tibia.dat Tibia.spr Tibia.otfi items.otb; do
    test -f "$ED/client/$f" || die "the map editor folder has no client/$f (run pair first)"
  done
  ls "$world"/*.otbm > /dev/null 2>&1 || die "no .otbm in $world"
  mkdir -p "$out"
  # hard links: the same files as the editor folder, no second copy of the pair on the disk
  cp -al "$ED"/. "$out/"
  cp -al "$world" "$out/world"
  # cmd needs CRLF line endings for its labels (goto); the repository keeps them as LF
  for f in "$CHAOS"/tools/windows/mapeditor-package/*; do
    crlf "$f" "$out/$(basename "$f")"
  done
  crlf "$CHAOS/tools/windows/package/map-editor-settings.ps1" "$out/map-editor-settings.ps1"
  {
    echo "chaos commit: ${GITHUB_SHA:-unknown}"
    if [ -d assets/.git ]; then
      echo "assets: ${ASSETS_REF:-} @ $(git -C assets rev-parse HEAD)"
    fi
    echo "map: $(find "$out/world" -maxdepth 1 -name '*.otbm' -printf '%f ')"
    echo "built: $(date -u +%Y-%m-%dT%H:%MZ) by run ${GITHUB_RUN_ID:-local}"
  } | sed 's/$/\r/' > "$out/PACKAGE_INFO.txt"
  for f in LICENSE NOTICE CHANGES.txt open-map-editor.bat map-editor-settings.ps1 README.txt client/Tibia.dat \
      client/Tibia.spr client/Tibia.otfi client/items.otb data/1098/items.xml data/1098/creatures.xml cinders; do
    test -e "$out/$f" || die "map editor download: no $f"
  done
  ls "$out"/source/*.zip > /dev/null 2>&1 || die "map editor download: no source zip in source\\"
  du -sh "$out"
}

[ $# -ge 1 ] || { sed -n '2,27p' "$0"; exit 2; }
sub=$1
shift
case "$sub" in
  fetch) [ $# -eq 1 ] || die "usage: fetch ENV_OUT"; cmd_fetch "$@" ;;
  things) [ $# -eq 2 ] || die "usage: things ASSETS OUT"; cmd_things "$@" ;;
  folder) [ $# -eq 3 ] || die "usage: folder ED SERVER ENV"; cmd_folder "$@" ;;
  pair) [ $# -eq 2 ] || die "usage: pair ED THINGS"; cmd_pair "$@" ;;
  bundle) [ $# -eq 3 ] || die "usage: bundle ED WORLD OUT"; cmd_bundle "$@" ;;
  *) die "unknown subcommand $sub (fetch, things, folder, pair, bundle)" ;;
esac
