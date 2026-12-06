# Terminus (TTF)

- File: `TerminusTTF-4.49.3.ttf` ("Terminus (TTF)" Medium, Version 4.49.3), from `latest.zip` of the Terminus TTF
  project page https://files.ax86.net/terminus-ttf/ (fetched 2026-12-06; zip SHA-256
  0ead921d98d99a4590ffe6cd66dc037fc0a2ceea1c735d866ba73fe058257577). Upstream bitmap font: http://terminus-font.sourceforge.net/
- Copyright (c) 2010 Dimitar Toshkov Zhekov, with Reserved Font Name "Terminus Font"; Copyright (c) 2011-2023 Tilman
  Blumenbach, with Reserved Font Name "Terminus (TTF)". Licence: SIL Open Font License 1.1, `OFL.txt` (the zip's
  `COPYING`). The bitmap font made from it carries neither reserved name (`chaos-mono-12px`).
- SHA-256: f668ad7884635e112bcfa2ced6ccb9550128f643bf539cb049bd90bd8afbf4b3
- Used for: `chaos-mono-12px` (O888), a monospaced sheet for chat and terminal numbers. It ships in
  `data/fonts-extra/` and is not loaded at start: the client has no chat font option and the font atlas has no free
  slot (client/MANIFEST.md "OFL fonts"). See `client/tools/make_ofl_fonts.sh`.
