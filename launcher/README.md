# Cinders of Chaos launcher (O314)

A small Rust program that runs before the game. It updates the files the in-game updater never touches: `Chaos.exe`,
its DLLs and `chaos.pack`. Then the player presses **Jogar** and the game starts. Before it, every engine patch meant
a new download of the client from the website (`min_package`). Now the launcher fetches the change.

Status: done in code and tests (Linux). Not run on Windows. Open: code-signing certificate (owner), install path.

## What it does

1. Starts before the game (`CindersLauncher.exe`, the entry point of the separate client download).
2. Fetches the same Ed25519-signed `manifest.json` as the in-game updater (`client/MANIFEST.md` "Signed updater") and
   checks the signature with the same public key. Wrong key, bad signature, other product, older version: nothing runs.
3. Reads the manifest's `native` section (the in-game updater ignores it). Compares each file with the install by
   SHA-256 (cache by size and mtime in `.cinders_launcher/hashcache.txt`).
4. Downloads what changed into `.cinders_launcher/stage/`. A cut download resumes with a `Range` request, 5 retries
   with backoff. Every file is checked against the signed hash before anything in the install changes.
5. Swaps the files in one transaction: journal, old file to `backup/`, staged file in place, `.exe` last. A failure
   puts the old files back. A crash in the middle is undone at the next start from the journal.
6. Updates itself: a new launcher is staged as `CindersLauncher.new` plus `CindersLauncher.new.sha256`. At its next
   start the launcher checks the hash, renames itself to `CindersLauncher.old`, puts the new one in place and starts it
   again. The same staged rename as the desktop admin app (`crates/selfupdate`).
7. Shows progress and errors in pt-BR or en (`CINDERS_LANG`, `LC_ALL`, `LANG`; pt-BR when none is set), with the
   buttons Jogar, Tentar de novo and Jogar assim mesmo. When the server is unreachable the player can still play.
8. Shows the News and the Changelog as one carousel of cards (tag, picture, build, date, text), from the website's launcher feed. See "News and Changelog" below.
9. The in-game Lua updater stays for module-only updates (`files` of the manifest). The two do not overlap: the
   launcher never touches `modules/`, `data/` and so on, the Lua updater never touches native files.

The launcher never replaces a file the manifest does not name, and only `.exe`, `.dll` and `.pack` in the install
folder itself (no sub-folders). It never deletes files. It refuses a manifest older than `baseline` of
`launcher.json` or than the last one it applied.

## Install from an empty folder, chunks, repair (O552 phase B)

A folder with `launcher.json` and `CindersLauncher.exe` and nothing else becomes a full client at the first run: the main manifest's `native`
section holds `Chaos.exe`, its DLLs and `chaos.pack` (the modules, data and sprite shards are inside the pack), so there is no other file to fetch.
What phase B added around that (`src/chunked.rs`, `src/install.rs`, `src/manifest.rs`, `src/net.rs`):

- **Chunk hashes.** A native file over one piece may carry `chunk` (bytes, 1 to 128 MiB, the publisher's default is 32 MiB) and `chunks` (the SHA-256 of
  every piece), inside the signed payload (`make_update_manifest.py build --native-chunk BYTES`, `CHAOS_NATIVE_CHUNK` of the publish script, 0 off). The
  published blob stays one plain file. The launcher refuses a manifest whose list has the wrong number of pieces, a bad hash or one of the two keys only.
  An older launcher ignores both keys and downloads the whole file as before; a manifest without them installs as before.
- **Parallel pieces.** The pieces come four at a time (`Options::parallel`) with `curl -r START-END`, each into `stage/<sha>.chunks/c<i>`, each checked
  against its own hash before it counts. A cut or corrupt piece is fetched again (5 tries with backoff); a piece that is on disk and right is kept, so
  resume works piece by piece. The pieces are joined into `stage/<sha>.part` (each removed as it is appended, so the extra disk use stays near one piece)
  and the whole file is checked against the signed hash before the swap, which is unchanged (journal, backup, rollback).
- **Repair and small updates.** The installed file seeds the pieces: a piece of the old file at the same place that hashes to the new value is copied
  locally. So "Verify files" (settings card, `--verify`: the hash cache is ignored, every file is hashed again) downloads only the damaged pieces of a
  pack, and a new pack that changed one piece costs one piece. A change that shifts the pack (a file grows in the middle) moves every later piece:
  there is no content-defined delta, owner decision 2026-11-13.
- **Disk space.** Before the first byte the run needs what is still to fetch (what the stage folder already holds is not counted again) plus 256 MiB;
  less free space is `Error::NoSpace` ("Falta espaço em disco: precisa de 2,4 GB, tem 1,1 GB"). The figure comes from `fs2::available_space`; an unknown
  figure never blocks.
- **Files done.** `Event::Files { done, total }` drives "1/12 arquivos" in the bar. Settings also has "Limpar cache de download" (the stage folder only).
- Tests: `tests/chunked_install.rs` (first install into an empty folder with a 4-piece pack, a quiet second run, a flipped byte the cache hides found by
  verify and repaired with one Range, one changed piece, a cut and a corrupt piece, a full disk, staged pieces not counted again, a wrong piece hash
  installs nothing, a manifest without chunks), `manifest.rs` (the chunk rules), `make_update_manifest_test.py` (`test_chunk_hashes_for_the_big_files`).

## Self-installing setup (O552 phase C)

Owner 2026-11-13: the launcher installs itself, no admin rights, `%LOCALAPPDATA%\CindersOfChaos`, shortcuts, an uninstall entry. There is no
separate installer program: the website's download is the launcher exe itself, published as `Cinders-of-Chaos-Setup.exe` (+ `.sha256`) by
`publish_client_update.sh` (`$CHAOS_SITE_DIR/download/`, `CHAOS_SETUP_DIR`) whenever it publishes the launcher's native files. The website's downloads page links its Windows button to that file by itself (size, SHA-256 and the setup text shown; `website/README.md` "Launcher setup (O552)").

- **Facts built in.** `launcher/embedded.json` (gitignored) is the text of a `launcher.json`; `build.rs` compiles it in (`setup::EMBEDDED`, empty when the
  file is missing). `windows-package.yml` writes it before `cargo build` from the workflow inputs `update_manifest` and `update_public_key`
  (`set_launcher_config.py --embed embedded.json --manifest URL --public-key HEX`, also `GAME_DIR --embed FILE` beside the normal `launcher.json`).
- **Mode** (`setup::mode`). `launcher.json` beside the program: the normal launcher. No `launcher.json` but good facts built in (and no `--dir`): the setup
  screen. Neither: the old error. The zip's launcher sits beside its `launcher.json`, so it never shows the setup.
- **Screen** (`src/setup_ui.rs`, same look). Folder field (default `%LOCALAPPDATA%\CindersOfChaos`, `setup::default_dir`), "Escolher pasta..." (folder dialog,
  Windows only; a non-empty folder gets a `CindersOfChaos` sub-folder), the size from the signed manifest (`setup::download_size`, plus 256 MiB of margin) against the free
  space of that folder, two shortcut boxes, INSTALAR. `setup::check_dir` refuses an empty path, a relative one, a drive root, a system folder, a file and a folder
  that holds other files (an earlier install of ours is fine), and only warns for Program Files and network paths.
- **Install** (`setup::install`). Copies itself as `CindersLauncher.exe` (a temporary name, then a rename), writes `launcher.json` from the built-in facts,
  makes the shortcuts (desktop and Start menu, optional, a failure is not fatal) and the entries `HKCU\Software\Microsoft\Windows\CurrentVersion\Uninstall\CindersOfChaos`
  (`UninstallString` = `"...\CindersLauncher.exe" --uninstall`) and `HKCU\Software\CindersOfChaos\InstallDir`, then starts the copy with `--first-run`. The copy runs the
  ordinary update, which downloads the whole client (see the section above).
- **Uninstall** (`--uninstall`, `setup::uninstall`). Asks once, then removes only what the launcher owns: the native files of `owned.json`, `.cinders_launcher/`,
  `chaos_update/`, `unity/`, `launcher.json`, what a self-update leaves (`CindersLauncher.old`, a staged `.new` and its `.sha256`), the shortcuts and the registry
  entries, and the program itself after it exits (`cmd` delayed delete, the folder only if it is then empty). Files the player put in the folder stay.
- **Windows side.** `src/winshell.rs` (only on Windows): `winreg`, `mslnk` and `rfd`, behind the traits `Shell` and `Registry`; everything else is tested on Linux with
  fakes (`setup.rs` tests, `tests/setup_install.rs`: setup to full install to uninstall against the fake server). `cargo check --target x86_64-pc-windows-gnu
  --all-targets` type-checks the Windows code here; it was never run on Windows.

## Start ticket: the game starts only through the launcher (O552 phase D)

Owner 2026-11-13 (pt-BR): "onde não dá pra lançar o jogo via o exe, tem que lançar pelo launcher". Owner decisions: the check is in the client only (no
server rule), Unity is exempt for now. **A deterrent, not security**: the key is in the launcher and in the game, only obfuscated; whoever reads the launcher
can mint a ticket and whoever patches the game skips the check. It stops the double click on `Chaos.exe` and the old habit of playing on stale files. The
real gate stays the game server's client guard.

- **Ticket** (`src/ticket.rs`). `t1.<build>.<launcher>.<expiry>.<nonce>.<mac>`: the client build (the manifest's `native.package` the run applied, or the one
  `state.json` saved, `install::saved_package`), the launcher's number (`Cargo.toml` 0.2.0 is 200), the Unix time it ends (30 s ahead), 16 random bytes
  (`getrandom`), and `mac = HMAC-SHA256(sub_key, "t1|build|launcher|expiry|nonce")`. `sub_key = HKDF-SHA256(CHAOS_CLIENT_KEY, "cinders-launcher-ticket-v1")`:
  the launcher never holds the key the game proves itself to the server with (HKDF is one way), so a leak of the launcher cannot answer the login challenge.
  It goes to the game in the environment variable `CINDERS_TICKET`, only to the game process (`launch::start` also removes a ticket from its own environment).
- **Key.** `build.rs` reads `CHAOS_CLIENT_KEY` (the GitHub secret, 64 hex digits) at build time, derives the sub key, and writes it shuffled and XOR-masked into
  `OUT_DIR/ticket_key.rs`. The secret is never printed, never cached beyond cargo's `rerun-if-env-changed`, never in a test: the tests use a TEST key (32 bytes
  of 0x11) and the vector `tests/data/ticket_vector.json`. Without the variable the public development key of the client's CMake is used (a cargo warning), so a
  development launcher and a development client agree. `windows-package.yml` builds the launcher with the secret.
- **One vector, three implementations.** `ticket.rs` (Rust), `src/client/chaosticket.h` (C++, OpenSSL, client base patch 0198) and
  `client/tools/ticket_vector_test.py` (Python hmac and hashlib) read the same vector; the Python test also fails when the constants of
  `client/tools/chaosticket_test.cpp` drift. HMAC and HKDF are in `crates/selfupdate` (`hash.rs`, RFC 4231 and 5869 vectors), no new crate.
- **The game's side** (base patch 0198, client/BASE.md): checks the ticket in `main()` before anything else. No ticket, a wrong or an old one: "Abra o jogo pelo
  Launcher." and the launcher starts (`CindersLauncher.exe --play`, which the launcher takes as nothing special). A restart of the game after an update mints its own
  60 s ticket. Compiled only with `-DCHAOS_REQUIRE_LAUNCHER=ON` (the Windows release workflows); Android, Linux and development builds have no check.
- **`--play-local [--build N] [--dir DIR]`.** Starts the game of a folder with a ticket and nothing else: no manifest, no update, no network, no `launcher.json`. The build
  is `--build`, else `chaos_build.txt` beside the game, else the last update's state. The full one-PC package's `start-client.bat` uses it (the exe is no longer
  started by hand there either).
- Tests: `src/ticket.rs` (the vector, a changed field breaks the mac, malformed text, the built-in key's tickets pass the rules, the key is not a plain literal, the build
  script's sub key is the spec's), `tests/launch_ticket.rs` (a fake game sees exactly the ticket, none when none is given even if the launcher's own environment has one,
  the build from the run or from `state.json`, `--play-local` in all its forms), `chaosticket_test.cpp`, `chaoslauncher_test.cpp`, `ticket_vector_test.py`,
  `tools/ci/check_launcher_only.py` (the release wiring).

## Client choice (Unity client beta, O433 phase 16)

**On hold (O833, owner 2026-12-02).** `client/tools/set_launcher_config.py` writes `"unity_manifest": ""`, so the choice below is not offered to players and a saved "unity" choice opens the main client. The code stays; drop that key to offer it again.

Owner 2026-11-07 (pt-BR): "Quero que os jogadores consigam jogar em ambos os clientes." The window has a row "Cliente: Cliente principal | Cliente Unity (beta)"
(`Client:` / `Main client` / `Unity client (beta)` in English) above the status card. It is there only when the Unity manifest address is known. The choice is
saved in `.cinders_launcher/settings.json` (`{"client": "unity"}`; missing or odd means the main client) and the next start opens on it. Changing it while an
update runs is not possible; changing it starts the update of the other client at once. `--client main|unity` picks one for a run of `--cli` or the window
(not saved).

- **Same code.** The Unity client goes through `Updater` like the main one: the same Ed25519 key and envelope, the same `native` section rules for hashes and
  sizes, resumed downloads, journaled swap, rollback and crash recovery. `choice::update` is the one entry point (`src/choice.rs`).
- **Own folder, own manifest.** Unity lives in `unity/` inside the game folder, with its own `.cinders_launcher/` state (version counter, hash cache, stage,
  backup, journal). Its manifest is `updates/unity/manifest.json` of the same site, written by `publish_client_update.sh --unity`. The address is derived from
  `manifest` of `launcher.json` (`.../updates/live/manifest.json` becomes `.../updates/unity/manifest.json`); optional keys `unity_manifest` (an https address;
  `""` hides the choice) and `unity_game` (default `ChaosUnity.exe`). Nothing in `launcher.json` is written by the launcher.
- **Tree layout.** The main client's `native` section is plain names (`.exe`, `.dll`, `.pack`, no sub-folders). The Unity player is a tree, so its section says
  `"layout": "tree"` and lists relative paths (`manifest.rs` `Layout::Tree`, `check_tree_path`, the same rules as `client/tools/make_unity_manifest.py`): at most
  4096 files and 12 folders deep, names of ASCII letters, digits and `. _ - space`, no device names, no script or shortcut endings, `.exe` only in the root.
  A manifest of one layout is refused as the other. Folders are made when a file goes in, and removed when the last file of an old release leaves them
  (a folder the player filled, like `unity/things/`, stays; the launcher only removes files an earlier manifest listed).
- **The launcher still updates itself.** The Unity manifest has no launcher entry. After the Unity update the launcher reads the main manifest in `launcher_only` mode
  (best effort, silent): only `CindersLauncher.exe` is looked at, nothing else is hashed, downloaded or installed, no state is saved. A player who only uses
  Unity still gets a new launcher; a dead main manifest never stops the Unity update.
- **What Unity needs on the player's side.** Nothing by hand (O433 phase 17, unity/README.md "Sprite pair"): the unity channel carries the sprite pair as the main
  client's encrypted blobs (`things_enc/*.chub`, installed like any file), and the player also finds the main client's `chaos.pack` one folder up. The window shows a
  note under the choice.
- **Channel not published (O494).** The choice is offered whenever the Unity address is known, even before the owner has run "Publicar client Unity". The manifest then
  answers 404 (or 410). The launcher tells that apart from a network failure: `net::FetchError` carries the HTTP status (`curl -w %{http_code}`, with curl's own
  "returned error: NNN" text as a fallback; `--fail` makes curl exit 22 for every status of 400 or more, so the exit code alone is not the status), and
  `install::manifest_fetch_error` maps it. For Unity, 404 or 410 is `Error::UnityNotPublished`: "The Unity client has not been published yet. Use the main client."
  (pt-BR "O cliente Unity ainda não foi publicado. Use o cliente principal."), no curl tail. The box has one button, "Use the main client", which saves the choice
  and updates the main client; "Play anyway" stays only when `unity/<unity_game>` exists. `--cli --client unity` prints the same text, exits 1 and starts nothing
  (no fallback to the main client). Rule: `choice::buttons`.

Error table (the manifest fetch):

| Answer | Error | Text (en) | Buttons |
|---|---|---|---|
| no answer (curl 6, 7, 28, 35, 60) | `Network` | Could not reach the update server. Check your internet and try again. | Try again, Play anyway |
| HTTP 400 or more, main client | `Http(status)` | The update server answered with an error (HTTP 404). Try again in a few minutes. | Try again, Play anyway |
| HTTP 404 / 410, Unity client | `UnityNotPublished` | The Unity client has not been published yet. Use the main client. | Use the main client (+ Play anyway if installed) |
| HTTP other than 404 / 410, Unity client | `Http(status)` | as for the main client | Try again, Play anyway |

The news feed and the launcher's own update are not louder: the feed falls back to the saved copy or to "could not be loaded" on any failure, a 404 included, and shows no
error; the launcher's own file is fetched inside the update, and in a Unity run its manifest read is silent.
- **Dev packages.** A Unity package built without the client key says `"dev": true` in its `native` section (`Native::dev`, absent means false). The launcher installs
  nothing of it and shows "The published Unity client is a development build ... not offered to players" (`Error::DevPackage`); testers run `--allow-dev-unity`
  (or `CINDERS_ALLOW_DEV_UNITY=1`). Only the Unity layout is checked; the main client's manifest never carries the flag.
- Tests: `src/manifest.rs`, `src/config.rs`, `src/i18n.rs` (unit), `tests/unity_update.rs` (12 cases against the local HTTP server: nested first install and no-op,
  change and removal with the player's files kept, a hand-changed file, rollback at every step, bad hash and signature, paths out of the folder, the wrong
  client's manifest, own version counter, the choice, the launcher's self-update from a Unity run, no address, the saved choice) and `tests/vector.rs`
  (a Unity manifest signed by `make_unity_manifest_test.py`). Phase 17 added the dev flag: `manifest.rs` (boolean, default false), `unity_update.rs` (a dev package refused with
  nothing installed and no state saved, allowed with `allow_dev`, a keyed one with `dev` false or absent).

## Look (O339, new look O552)

Owner, 2026-10-30 (pt-BR): "faça um launcher mais bonito". Owner, 2026-11-13: a launcher like the one in a reference picture, then "mude um
pouco o visual pra não ficar igual": the layout is our own, built from the game's ornate skin. Design record: `DESIGN.md`.

- **Window.** Borderless, fixed 1280x800 canvas (`src/layout.rs`, every rectangle in one place, unit tested for overlaps), own title bar:
  ember dot, name, version, PT | EN pill, settings gear, minimize, close; the bar drags the window. A screen smaller than the canvas
  gets `layout::scale_for` (a 1366x768 laptop draws at 0.90). Not resizable.
- **Art.** The login art as the background, the brand logo in the middle, the game skin's corner ornaments and crest, an iron plate with a
  gold rim for the link rail and the small buttons (nine-sliced, tiled 1:1). The corners, the crest and the plate are drawn by
  `client/tools/gen_skin.py` at twice the size the window shows them (O705, "Owner report 2026-11-21" below), not copied from the game's
  44 px pictures. All of it is embedded from `assets/`, made by `tools/gen_launcher_art.py`
  from `client/overlay/data/images/chaos/`, `docs/brand/` and `client/fonts-src/` (`--check` in CI: skin pieces and pictures within
  2 of 255). Fonts: Cinzel weight 700 for titles, Alegreya Sans for text (both OFL, in `docs/CREDITS.md`).
- **Rail, left.** Discord, Site, Wiki, Conta from `launcher.json` `links` (`config::parse_links`: a key left out derives from the site of the
  manifest as `/`, `/wiki`, `/register`, Discord has no default; `""` or a non-https link hides the button). `set_launcher_config.py`
  `--discord URL --site URL --wiki URL --signup URL` writes them.
- **News strip, below the logo.** The feed's News and Changelog merged by date (`Feed::cards`, 12 at most), four cards on the strip with
  an arrow pair, a counter and dots (`src/carousel.rs`, 8 s auto-advance, paused while the mouse is on the strip or a panel is open, 24 s rest
  after a click). A card: picture, tag chip (`ATUALIZAÇÃO`, `NOTÍCIA`, `EVENTO`, `MANUTENÇÃO`, `AVISO`), title, "Build N · há 2 dias"
  (`fmt::relative`), two lines of text. A click opens the reading panel (full text, "Abrir no site"). Pictures: the item's `image` (https,
  at most 400 KB, 2000x1000, PNG or JPEG, decoded on a thread, `src/images.rs`), else the default art of its tag. See "News and Changelog".
- **Bottom bar.** Status dot and line (ember working, gold ready, red on error), the client chip (`Cliente principal · 47 ▾`, a menu with
  the two clients when the Unity address is known, disabled while updating), the progress bar (eased, ember to gold), bytes and files
  (`24,3 MB de 1,1 GB · 1/12 arquivos`), speed over 3 s and time left (`fmt::Speed`), and JOGAR (cold while updating, absent after an error,
  where "Tentar de novo" / "Jogar assim mesmo" / "Usar o cliente principal" take the progress place by the same `choice::buttons` rule).
- **Settings (gear).** Game folder with "Abrir pasta", "Fechar o launcher ao jogar" (on by default, else it minimizes), language, version.
  Saved in `.cinders_launcher/settings.json` (`config::Settings`: `client`, `lang`, `close_on_play`).
- **Exe icon** is the brand icon too: `assets/app.ico` (9 sizes, bitmap frames up to 48 px, PNG from 64 px, `tools/gen_launcher_art.py`), linked as a resource by `build.rs` on Windows (MSVC). The setup program, the installed launcher and its shortcuts show it. `windows-package.yml` checks the built exe (`client/tools/check_pe_icon.py`, O705).
- **Window icon** is the brand icon (`with_icon`), and the same icon is drawn in the title bar of the window, which has no frame of its own. No icon pack and no SVG: the other icons are painter shapes (`theme.rs`).
- Look at it without Windows: build with the default features and run under `xvfb-run` (needs `libxkbcommon-x11-0` and Mesa), then take the
  root window with ImageMagick `import -window root shot.png`.

## Login with Google or Discord (O903)

`src/sociallogin.rs`: the launcher asks `chaos_oauth.php?a=providers` next to its feed (https only, 8 s, 16 KiB) and shows "Entrar com Google" / "Entrar com Discord" under the rail for the providers the site lists (none when the site has no keys or does not answer; main client only, live when the install is ready). A click starts the game like Play, with `CINDERS_SOCIAL=google|discord` beside the start ticket; the game (`client_chaos_sociallogin`) runs the browser login itself. The launcher never sees a password, a token or a provider secret. Tests: `sociallogin.rs` (endpoint, parse, quiet failure, the keys held equal to the Lua core), `tests/launch_ticket.rs` (the variable at start), `layout.rs` (button rectangles). Design: server/README.md "Login with Google or Discord (O903)".

## Files

- `launcher.json` (beside the exe, written by `client/tools/set_launcher_config.py` from the `Services.update`
  settings of `init.lua`, so the key, the manifest URL and the baseline cannot differ from the game's):
  `{"manifest": "https://.../updates/live/manifest.json", "public_key": "<64 hex>", "baseline": 47, "game": "Chaos.exe"}`.
  Optional `unity_manifest`, `unity_game`: the Unity client beta, see "Client choice".
  Optional `args`: extra arguments for the game. `feed`: URL of the website's launcher feed. The tool writes
  `https://<site>/chaos_launcher_feed.php` (the site of the manifest); `--feed URL` sets another, `--no-feed` writes
  `""`. An old `launcher.json` without `feed` gets the same address derived from the manifest URL (when it has
  `/updates/` in it, else no panels). An empty, non-https or odd `feed` hides the panels and is never an error.
- `.cinders_launcher/` in the install folder: `state.json`, `hashcache.txt`, `feed.json` (last good feed), `settings.json` (the client choice), and
  while a run is on `stage/`, `backup/`, `journal.json`. `unity/.cinders_launcher/` holds the same for the Unity client.
- `src/`: `manifest.rs` (envelope, signature, `native` rules), `install.rs` (diff, download, swap, rollback, recovery),
  `selfupdate.rs`, `net.rs` (the system `curl`, built into Windows 10 and 11), `config.rs` (also the client choice), `choice.rs` (update the chosen client),
  `feed.rs` (News and Changelog), `i18n.rs`, `launch.rs`,
  `main.rs` (egui window, or `--cli [--no-start] [--dir DIR] [--lang pt|en] [--client main|unity] [--allow-dev-unity]` for tests and scripts).
- `theme.rs` (colours, skin, icons, drawing helpers), `ui.rs` (the window), `layout.rs`, `carousel.rs`, `fmt.rs`, `images.rs` (pure and tested), `assets/` (embedded art), `tools/gen_launcher_art.py` (makes the art).
- `../crates/selfupdate/`: SHA-256, version compare and the staged rename, shared with `desktop/`.

## News and Changelog

The website serves one small public JSON, `chaos_launcher_feed.php` (website/README.md "Launcher feed"): the latest
news of the site (ZnoteX news, the front page's) and the changelog, which is the weekly patch notes
(`server/data/patchnotes/*.md` and their `.pt-br.md` twins), in pt-BR and en. There is no second source to keep.

- **Fetch.** `feed.rs` uses the same system `curl` (`Fetch::get_small`): 5 s to connect, 10 s in all, 128 KiB at most.
  It runs on its own thread after the window opens. It never gates the update, `Jogar` or `Jogar assim mesmo`, and a
  retry of the update fetches it again only when the panels show no fresh feed.
- **Cache.** A good feed is saved as `.cinders_launcher/feed.json` (temporary file, rename). When the fetch fails or
  the answer is broken, too big, not JSON or not format 1, the saved copy is shown with the note "Sem conexão com o
  site. Mostrando a última cópia salva." With no copy the panel says that the news could not be loaded and that the
  player can still play. No error dialog, no log to the player.
- **Plain text.** Everything is shown as text: control, direction and zero-width characters are removed, spaces
  squeezed, counts (10 items, 12 lines) and lengths capped. An item of the wrong shape is dropped, the rest is shown.
  The window has no HTML or Markdown rendering.
- **Links.** "Abrir no site" opens the item's page in the browser (egui `open_url`). Only `https://` addresses
  without spaces, non-ASCII or `user@` open (a loopback `http://` only in tests); any other link is dropped from the item.
- **Card fields (O552).** Optional per item: `tag` (`update`, `news`, `event`, `maintenance`, `notice`; anything else is `news`, a changelog
  entry without one is `update`), `build` (digits, shown as "Build N") and `image` (an https address). The site writes them from the
  header lines `Tag:`, `Build:` and `Image:` of a patch note (a plain file name under `assets/launcher/` of the site, jpg or png), see
  website/README.md "Launcher feed". The Discord bot's `/patch` command takes an optional `imagem` and writes that line and the picture
  (872x400 JPEG under 300 KB, copied to the site's `assets/launcher/`; server/deploy/discord_bot/README.md "A imagem do launcher").
- **Language.** The same pick as the rest of the window (`CINDERS_LANG`, `LC_ALL`, `LANG`; pt-BR when none).
  The feed has one block per language; a missing block falls back to the other one.

## The manifest side

`client/tools/make_update_manifest.py build ... --native-dir DIR --native-package N [--native-game Chaos.exe]
[--native-launcher CindersLauncher.exe]` adds a `native` section to the signed payload and publishes the files as
plain blobs in `updates/live/native/<sha[:2]>/<sha>` (the package ships them plain anyway; `chaos.pack` is already
ciphertext). Old clients read `files` only and ignore the new key, so they keep working. `publish_client_update.sh`
passes it by itself when the client zip holds `CindersLauncher.exe`. Details: `client/MANIFEST.md` "Game launcher".

## Release steps

A new launcher or a new engine build goes out like any client release. No manual upload of the exe.

1. Raise the client build number if the exe or the pack format changed (workflow input `client_build`, also
   `min_package`). Raise `version` in `launcher/Cargo.toml` when the launcher changed, and run `cargo build` once so
   `Cargo.lock` follows. Commit.
2. Run the workflow "Windows package" (`windows-package.yml`, manual). The client job builds `CindersLauncher.exe`
   (Rust, `--locked`, static C runtime) and puts it in the client folder. The download job writes `launcher.json`
   from the `init.lua` settings and packs. Needs the repository inputs `update_manifest` and `update_public_key`
   (a package without them has its updater off and gets no launcher). The inputs come from the private branch
   `windows-assets` as before. Never push to that branch from a launcher change.
3. Publish: admin app (phone or PC), tab Comandos, card "Site e update do client", field "Release do client"
   (winpkg-N), button "Publicar update". Shell fallback on the VPS: `chaos-ctl.sh publish-update winpkg-N`. The publisher adds the `native` section because the zip holds the
   launcher. Players with the launcher get the new exe, DLLs and pack at their next start, with no website download.
4. Check: `python3 -I client/tools/make_update_manifest.py verify /var/www/chaos/updates/live --public <key>` prints
   the native file count and package.
5. Players with an old client (no launcher) still see "A new client download is required" for a new `min_package`.
   Their one manual download is the zip that has the launcher.

The feed is tested in `src/feed.rs` (parsing, both languages, size limit, odd items, link rules, cache fallback) and in
`tests/mass_update.rs` (the feed served by the local HTTP server: fresh, 404, server down, oversize, HTML, and a dead
feed that leaves the update untouched).

Local checks: `cd launcher && cargo fmt --check && cargo clippy --locked --all-targets -- -D warnings && cargo test
--locked`. The test `tests/mass_update.rs` serves a fake manifest and files from `127.0.0.1` and updates a fake install
120 rounds in a row with random trouble, plus single cases for each failure. It needs `curl`. `tests/vector.rs` reads
a manifest signed by the Python tool (`launcher/tests/data/python_manifest.json`; rewrite it with
`UPDATE_LAUNCHER_VECTOR=1 python3 -I client/tools/make_update_manifest_test.py`).

Run in a window: `cargo run --release -- --dir PATH_WITH_launcher.json`. Without a window:
`cargo run --release -- --cli --no-start --dir PATH`.

## Open

- **Code-signing certificate (owner, O591).** No workflow signs a Windows exe with Authenticode today. An unsigned exe that
  downloads and swaps programs is what antivirus tools and SmartScreen distrust. What is ready: the release signatures that do
  not need a certificate (the Ed25519 update manifest the launcher and the client check, `desktop/tools/sign_release.py` for
  `cinders-admin.exe`, the release keystore secrets for both Android apps), the exes are built in one place each, and
  the update manifest is made on the VPS from the finished release zip (`publish_client_update.sh`), so a signature added in the
  build is covered by its hashes. What the owner supplies: one code-signing certificate (OV, or EV for an instant SmartScreen reputation; a cloud
  signing service works too) as repository secrets, for example `WINDOWS_CODESIGN_PFX_B64` (the .pfx, base64) and
  `WINDOWS_CODESIGN_PASS`, or the service's own token and profile. No secret is in the repository. Then one step (`signtool sign
  /fd SHA256 /tr TIMESTAMP_URL /td SHA256`, run on the `windows-2025` runner) goes in these files, before the exe is packed:
  `Chaos.exe` (`windows-package.yml` after the client build, `windows-client.yml` `out/exe/Chaos.exe`), `CindersLauncher.exe`
  (`windows-package.yml`, the `cp ... CindersLauncher.exe` step), `ChaosServer.exe` (server job), `cinders-admin.exe`
  (`admin-desktop.yml`, before `sign_release.py`, because its `.sig` covers the exe bytes), and the map editor exes
  (`mapeditor-build.yml`). The launcher has no installer exe: `CindersLauncher.exe` is the setup (its setup screen), so signing it is the
  installer signing. Not done on purpose: the step needs the secret to exist, and a run without it must keep working.
- **Install path.** The launcher writes into its own folder. A folder where the player has no write rights (for
  example `C:\Program Files`) fails with a disk error; the setup (above) installs into `%LOCALAPPDATA%\CindersOfChaos`, which needs none, and warns for Program Files.
- **Not run on Windows.** The swap on Windows (renaming a loaded exe and DLL, a locked file while the game runs) and
  `curl.exe` there are untested. Close the game before the launcher runs. The Linux tests cover the logic.
- **Pack size.** `chaos.pack` is one file of about 0.9 GB. When it changes, the whole file is downloaded (resumable).
  A release that only changes Lua still reaches players through the in-game updater, not the pack.
- **Rollback of a bad launcher.** `CindersLauncher.old` stays after a self-update, until the uninstall. A launcher that does not start
  needs the old file renamed back by hand.

## Credits

Crates that ship: eframe and egui, serde_json, sha2 (the shared crate), ed25519-compact (MIT), and their dependencies.
Listed in `docs/CREDITS.md`.

## Owner report 2026-11-21 (O705)

Four things the owner saw. Each has its cause, what changed and what was measured. Not run on Windows (no Windows machine here): what the
Linux run, the GNU type check and the checks of CI can show is below, the rest is named.

**1. "The icons' background is low resolution, so is the gold detail in the corner."**
Cause. The button background was `login/btn_normal.png` of the game's login screen, 54 x 30 px (a picture of a purchased UI kit, see
`docs/CREDITS.md`), nine-sliced with its 12 px corner shown at 0.6 and loaded with nearest-neighbour: the corner was thrown away to 7 px by
picking pixels (the blocks in the owner's picture), the middle stretched. The gold corners (`orn_corner_*`, 44 px) were drawn at 54 points
by picking pixels too; the crest (84 x 30) at 132 x 47. Fix. The three pieces are now drawn at twice the size they are shown at, by
our own script (`client/tools/gen_skin.py`, `ornament_corner(px=)`, `ornament_crest(px=)`, `button_face(rim_w=)`; the client's own art
is byte for byte the same, a default `px` of 1), by `launcher/tools/gen_launcher_art.py`: corner 108 px, crest 264 x 94 px, plate 160 x 120 px with a
14 px corner. A 2x screen shows every pixel, a 1x screen shrinks by exactly 2 with linear filtering. The plate's edges and middle are tiled
at the same density (`theme::nine`, `axis_spans`), never stretched. The kit's button is gone from the launcher, so it no longer ships a
copy of purchased art. The 1280x800 background and the 560 px logo are unchanged (the owner named the icons' background and the corner).

**2. "The launcher has no icon."**
Found. `build.rs` links `assets/app.ico` as the exe's icon resource on Windows MSVC, and the release builds on `windows-2025` (MSVC), so the
resource is meant to be there. `llvm-cvtres` accepts the `.res` that `build.rs` writes (9 frames, one group). What was missing: the window has no
frame (`with_decorations(false)`), and its title bar drew a gold dot, not the icon; every frame of the `.ico` was PNG-compressed (some shell
paths, small sizes of a shortcut and the notification area, read only bitmap frames there); and nothing checked that the finished exe has the
resource. Fix. The title bar (launcher and setup) draws the brand icon; `app.ico` has bitmap frames up to 48 px and PNG from 64 px
(`--check` holds it); `windows-package.yml` runs `client/tools/check_pe_icon.py` on the built exe (the RT_GROUP_ICON, every frame it names, a
frame of 32 px or less and one of 48 px or more) and fails the run without it; the unit test puts the real `app.ico` into a synthetic PE.
Not seen on a Windows desktop: if the owner's exe still shows the generic icon after the next package, the new check says whether the
resource is in the file.

**3. "An installer from the site that installs the game and makes a desktop shortcut."**
What exists end to end (all of it read, none run on Windows): `windows-package.yml` builds `CindersLauncher.exe` with the setup facts; `publish_client_update.sh`
copies it to `$CHAOS_SITE_DIR/download/Cinders-of-Chaos-Setup.exe` with its `.sha256`; the downloads page shows that file as the Windows button (size,
SHA-256, pt-BR text, `website/overlay/layouts/chaos/views/downloads.php`, `tests/chaos_downloads_page_test.php`); the setup (`setup.rs`, `setup_ui.rs`,
`winshell.rs`) asks for a folder, copies the launcher there, writes `launcher.json`, makes the desktop and Start menu shortcuts and the uninstall entry, and
starts the copy, which downloads the game files. Gaps closed. (a) The desktop and Start menu folders were guessed from `OneDrive\Desktop` and
`USERPROFILE\Desktop`: on a pt-BR Windows or a OneDrive-redirected desktop ("Area de Trabalho") the shortcut was silently not made. `winshell.rs` now asks Explorer's
own answer first (`HKCU\...\Explorer\Shell Folders`: `Desktop`, `Programs`) and keeps the old guesses as the fallback. (b) A launcher built without its setup facts
(an empty `update_manifest` input) would show every new player "launcher.json is missing": the build step now checks that the manifest address is inside the exe.
(c) This file said a per-user installer was not built (it is). What the owner runs: the workflow "Windows package" (defaults are the live values), then the admin app,
tab Comandos > card "Site e update do client" > field "Release do client" (winpkg-N) > "Publicar update"; the site's button is the installer from then on.

**4. "After Play the game takes about 10 s to open."**
Measured here (Linux, release build, 4 cores): the launcher's own Play path (ticket plus starting the program) 0.30 ms median over 30 starts, 1.3 ms worst;
`ticket::for_launch` is a HMAC and 12 random bytes. The launcher does not hash on Play: the update check at its start uses the size + mtime cache
(`hashcache.txt`), and hashing is 1.15 GB/s (SHA-256 of 256 MB in 0.22 s, so 0.8 s for the whole pack on a change, once). So the 10 s is the client's own start: it reads
`chaos.pack` (about 0.9 GB), GCM-decrypts it and inflates it into one buffer before any window exists (`chaospack.h`, base patch 0102). Lua is not it: compiling all 494 module files (8.1 MB)
takes 0.22 s in LuaJIT. The HD atlases (612 KB) and the minimap swatches (3.8 MB) are decoded when first used. The pack read, decrypt and inflate were done chunk after chunk on one thread:
read + decrypt + inflate. Two fixes, both ours: (a) the launcher reads the game's big files (`*.pack`, the program) into the operating system's file cache once the update check
is done and the Play button is live (`launch::warm`, 4 MB reads on a thread of its own, stopped when Play is pressed, `CINDERS_NO_WARM=1` turns it off), so the client's read is a
memory copy; (b) the client reads and decrypts on one thread and inflates on another (client base patch 0206, `chaospack.h`), so the start takes the longer of the two. Numbers (the
engine's pack code on a 200 MB sprite-like ZIP, 58 MB pack, per run, `client/tools/chaospack_test.cpp` built with `-pthread`): disk at 120 MB/s 1.32 s -> 0.70 s; disk at 400 MB/s 0.88 s -> 0.74 s;
file in the cache 0.72 s -> 0.75 s (nothing to overlap). Scaled to the real pack (about 4.5 s of inflate at this speed): a cold hard disk 8.1 s -> 4.5 s, with the launcher's warm-up and a
warm cache the read part goes to about 0 and the start is the inflate alone. Not measured, named: the real chaos.pack (not here), the time of the Lua modules' init and of the OTUI windows in the real
client, the antivirus scan of a 0.9 GB file. What would cut the rest: a pack whose parts inflate independently (a format change: the inflate is the floor now) and showing the window before the
modules load (engine start order; needs a client build to measure).
