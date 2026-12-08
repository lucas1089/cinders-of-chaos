Cinders of Chaos: map editor
============================

The map editor with everything it needs to open the Cinders of Chaos map: the game's sprites and the map itself.
No game client, no server, no database. Extract the whole zip to a folder of your own (for example C:\ChaosMap) and
run open-map-editor.bat.

open-map-editor.bat     starts the editor set up for the game: the 10.98 client folder is client\ of this folder,
                        the map in world\ is first under "Recent maps" (its path is on the clipboard too), and our
                        area generator is the script of Tools > Lua Scripts. Give it another .otbm (drag the file
                        onto it) to open that map instead.
CindersMapEditor.exe    the editor: our build of a free program under the GNU AGPL-3.0 (LICENSE, NOTICE; the
                        source zip of exactly this program is in source\). CHANGES.txt says which build it is and
                        what the package changed. Its updater (start window) installs newer builds of the editor
                        and keeps the game's lists (update-keep.txt).
client\                 the game's 10.98 client data: Tibia.dat, Tibia.spr (one single .spr: the editor cannot read
                        the client's sprite shards), Tibia.otfi (keep it next to Tibia.dat: without it the items show
                        as black boxes or stripes) and items.otb
data\1098\              the editor's 10.98 data with the game's items.xml, creatures.xml (every monster and NPC) and
                        our grounds, border sets and palettes ("Cinders ...")
world\                  the map as the server loads it: the .otbm with its -spawn.xml and -house.xml. Keep them
                        together: the editor reads and saves them with the map
cinders\                our area generator and the compiled area plans for Tools > Lua Scripts (cinders\README.txt)
worldgen\               File > New world: the world generator, with its own Python and luajit (when the build
                        packaged it)
PACKAGE_INFO.txt        which commit and run built this zip

The map in world\ is a copy. A map you edit goes back to the game server through the map master
(docs/MAP_GUIDE.md "Editing the live map"); never save over the live server's map while the server runs.
A newer map or newer sprites come with a newer download (Releases, CindersOfChaos-MapEditor.zip).
