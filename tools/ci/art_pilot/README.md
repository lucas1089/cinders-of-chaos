# Cinders art pilot

The film uses the main Linux client, a throwaway server and a temporary
copy of the sprite pair. The server sends visual effects only. No damage,
spell balance, production data or player accounts are changed.

## Sprgen W8

Run `python3 -I tools/ci/art_pilot/prepare.py NEW_DIRECTORY` at the repository
root. The default fixture is the project's Warborn body, converted to W8
and back with a pixel identity check. No external service receives it.
For an owned export append `--strip PATH/strip.png`. Use a transparent,
aligned 576x256 strip with one idle and eight walking frames per direction,
ordered south, north, east, west. Check ownership, perspective, the feet and
the four poses before using new artwork. The film uses a single layer on
look 1551. No gallery asset is included.

## Effects

The three grid PNGs are offline renders of octopus7/rustlab, sfxlab
(https://github.com/octopus7/rustlab/tree/main/sfxlab, MIT, see LICENSE-SFX.txt).
Cinder Shower uses the sparks function alone. Fireball omits the floor
and its reflection. Chain Lightning omits the studio background.
Each effect has twelve 128px frames, rendered at yaw 0, pitch 34, zoom
0.92 from t=0.1 in 0.075s steps. Coverage is cut to 0, 144 and 255.
The demo maps effect IDs 7, 11 and 5 only for the second half.
The game needs no Rust runtime. Record with the Art pilot workflow.

Rebuild from [rustlab 87ede4e](https://github.com/octopus7/rustlab/tree/87ede4ee19c52bc41bd80ef0ffe1dff2d383757a/sfxlab)
using its locked dependencies. Run from this directory with NumPy and Pillow.
The committed reference uses llvmpipe, Pillow 13 and NumPy 2.3.5.
GPU rendering can vary across machines.

```sh
python3 -I render.py /path/to/sfxlab /path/to/sfxlab/target/debug/sfxlab new-grids
sha256sum -c SHA256SUMS
```

For a replacement, inspect new-grids on light and dark floors before updating
the three grids and their checksums. Only the film workflow installs them.
