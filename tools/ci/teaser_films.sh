#!/usr/bin/env bash
# Record the teaser films of the beta countdown (O1114, server/README.md "Teaser films (O1114)") from the MAIN client: 1280x720, 30 fps, no sound.
#
# usage: UL_TFS_LOG=TFS_LOG tools/ci/teaser_films.sh GAME_DIR OUT_DIR FILMS RANGER_ENV PLACES_ENV
#   GAME_DIR    the assembled and built client (chaos-client), RSA key set
#   OUT_DIR     gets FILM.mp4, films-report.txt (what the server measured and the length of each film) and client-log-*.txt (secrets cut out)
#   FILMS       comma list of ranger-after, ranger-before, brenmoor, varn, grael (client test_cliptour/cliptourlogic.lua L.FILMS)
#   RANGER_ENV  film-ranger.env, PLACES_ENV film-places.env of `tools/ci/unity_live_check.sh --serve-only` with UL_FILM=1
# Each film is a client session of its own through tools/ci/clip_tour.sh. The after take of the ranger runs before the before take, whatever the list says.
set -euo pipefail

GAME=${1:?game dir}
OUT=${2:?out dir}
FILMS=${3:?films}
RANGER_ENV=${4:?ranger env}
PLACES_ENV=${5:?places env}
TFS_LOG=${UL_TFS_LOG:?the server log}
HERE=$(cd "$(dirname "$0")" && pwd)

mkdir -p "$OUT"
REPORT="$OUT/films-report.txt"
: > "$REPORT"
rc=0
bad=0 # the last film failed
film() {
  local name=$1 envf=$2 shots=$3 work
  bad=0
  work=$(mktemp -d)
  # the character of the session before may still be leaving, and the entry is then cut: one more try, told in the report
  if ! CLIP_WIDTH=1280 CLIP_HEIGHT=720 CLIP_SHOTS="$shots" bash "$HERE/clip_tour.sh" "$GAME" "$envf" "$work"; then
    echo "$name: the first session failed, one more try" >> "$REPORT"
    sleep "${FILM_RETRY_WAIT:-20}"
    CLIP_WIDTH=1280 CLIP_HEIGHT=720 CLIP_SHOTS="$shots" bash "$HERE/clip_tour.sh" "$GAME" "$envf" "$work" || { rc=1; bad=1; }
  fi
  find "$work" -maxdepth 1 -name '*.mp4' -exec mv -t "$OUT" {} +
  if [ -f "$work/client-log.txt" ]; then mv "$work/client-log.txt" "$OUT/client-log-$name.txt"; fi
  rm -rf "$work"
}
for f in ranger-after ranger-before; do
  if [[ ",$FILMS," == *",$f,"* ]]; then
    # the two films show the usual end of each side; a take that ended the other way is recorded again, and the report counts it
    if [ "$f" = ranger-after ]; then want='%, alive;'; else want='died at'; fi
    for take in 1 2 3; do
      film "$f" "$RANGER_ENV" "$f"
      if [ "$bad" = 1 ]; then break; fi
      if grep -a -F '[film] report' "$TFS_LOG" | tail -1 | grep -q -F "$want"; then break; fi
      echo "$f: take $take ended the other way" >> "$REPORT"
    done
  fi
done
for f in brenmoor varn grael; do
  if [[ ",$FILMS," == *",$f,"* ]]; then film "$f" "$PLACES_ENV" "$f"; fi
done
{
  echo "Films: $FILMS"
  for f in "$OUT"/*.mp4; do
    [ -f "$f" ] || continue
    echo "$(basename "$f"): $(ffprobe -v error -select_streams v -show_entries stream=width,height,r_frame_rate:format=duration -of csv=p=0 "$f" | tr '\n' ' ')"
  done
  echo "What the server measured:"
  grep -a -F '[film]' "$TFS_LOG" || echo "no line of the film stage"
} >> "$REPORT"
cat "$REPORT"
exit "$rc"
