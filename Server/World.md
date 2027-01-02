# World setup and validation

## Restore or prepare the world

On Windows, use Unreal Engine 5.9 and the local AirSkyBoat setup in this project. A restored checkout with the converted assets already installed can skip the DAT export. Set up fresh local server credentials on each PC. Keep the generated data and the original installation private.

For a fresh import, place Noesis64 at `.pipeline/noesis/Noesis64.exe` and install Pillow into `.pipeline` for the Python bundled with Unreal. Use a local ZIP with the ROM folders and FTABLE.DAT and VTABLE.DAT at its root. The optional reference is the unscaled 2560 by 1440 Abilities capture with Activate selected. The importer checks its icon strip before using it.

    .\Prepare-World.ps1 -Archive 'D:\Game\all files.zip' -Zones 35 -AbilityReference 'D:\Refs\Kurotenshi_2026.12.25_225504.png'
    .\Prepare-World.ps1 -Archive 'D:\Game\all files.zip' -Models

The first command prepares the Garden terrain, all map pages and action help. The second prepares the entire terrain catalog and resident models. Allow space for more than 72 GiB of terrain alone. Use -SkipTerrain with -Models to refresh only the menus, maps and models. Model imports require the full host checkout and server setup. Run them with the game closed. The extra 240 common models are selected by spawn count. The Game directory needs its own installed assets on every guest.

The Garden export runs in batches to avoid stalling on the full model tree. Its merged OBJ keeps the original texture coordinates. The client looks for an unobstructed floor at the server entrance, then searches nearby surfaces if that point is blocked. Cities 230 and 231 and West Ronfaure use dedicated Unreal maps. Other zones use the local Saved/ZoneCache folder. Variants without a gate can share an entrance when the exported geometry matches. For destinations without an entrance in the database, the importer also has a short list of known landing points.

## Play

Start the local game and press M. Under **Search**, select **Zones**, choose a destination and press Enter twice. In chat, `/zone 35` travels to the Garden of Ru'Hmet. These training transfers can enter areas without a story unlock or an active instance. Normal connections use G to show directions and F to cross at the gate. New sessions begin in Southern San d'Oria.

Press N to open the map. Change Map cycles through floors and available neighbouring areas. The Garden uses four quadrants. Overlapping floors elsewhere may need manual selection. Of 651 pages in 236 zones, 637 have position offsets. The 14 transport charts show routes without a live position. Pirate ships share the corresponding ferry charts. Four Dynamis variants share the map of the matching city geometry. The remaining 62 destinations display an unavailable message. Markers and Wide Scan require a positioned current page.

Standalone games use Ultra by default. The project sets all eleven scalability groups to level 4, 100 percent screen resolution and a 1024 MiB ray tracing geometry pool. This preset is independent of whether ray tracing is supported on the GPU. Set RILL_PRESET to engine before launching to leave these overrides off. Editor sessions and import commandlets keep their own settings.

### Inventory and storage

Press I to inspect your inventory. Page Up and Page Down turn pages. The top and bottom halves of a scrollbar also turn pages. Choose Auto to sort by ID or Manual to pick a destination for a selected row. These orders are local to the current menu session. In View House, select a container and use Left or Right to switch panes. Select a row again or press Enter to review a move. Confirm moves with Enter. Q or right-click cancels. Some house containers are read-only in the field.

Delete in Inventory opens the Recycle Bin. It does not move an item by itself. Depositing a stack requires a separate confirmation. **Retrieve any items you want to keep before the character reloads.** The server clears the bin when it loads the character. A full bin rejects deposits. A server built before the bin update needs the map rebuild below.

Run Prepare-World.ps1 with -SkipTerrain to regenerate the English item text, supplementary icon sheets and Rare/Ex badges from your local DAT archive. The client uses the server names and attributes when text is unavailable. A guest needs to run the same preparation locally.

## Repeat the checks

Close any local clients before using the disposable account tests. The full tour takes considerably longer than a short list of destinations.

    .\Test-LiveZones.ps1 -Zones 35,77,28,54,176,101,232,230 -CheckEnemies 35,28,54,176,101
    .\Test-LiveZones.ps1 -Zones 35,77,297 -Walk -CheckEnemies 35 -EnemyName Awghrah
    .\Test-LiveZones.ps1 -Walk

The tour uses a temporary level 75 Warrior and visits the real server destinations through training travel. It samples the character movement mode after landing, captures a gameplay PNG and checks Ultra settings. With -Walk the character must travel at least 25 cm with one keyboard input and land in walking mode. It tries other directions if blocked, records failures and continues to the remaining zones. An optional enemy check moves the character near a live spawn and checks that Unreal assigned a visible mesh. Direct jumps leave gate traversal, quest progression and complete population coverage untested.

The logs go to Saved/LiveLogs. A full audit creates Saved/LiveZones.json. Subsets have a separate report. Combine logs in chronological order to repeat failed zones without discarding other results. A newer failed transfer invalidates its older result.

    . .\Engine.ps1
    & $python Tools/check_live.py first.log retry.log --require-walk
    & $python Tools/check_population.py
    & $python Tools/check_map_gates.py
    & $python Server/check.py --recycle
    & $python Server/check.py $editor $project --travel --bags --reference
    & $python Server/check.py $editor $project --travel --field --kit
    & $python Server/check.py $editor $project --travel --burst
    & $python Server/check.py $editor $project --travel --home
    & $python Server/test_tax.py

The population audit compares saved server frames to local Unreal mesh and idle packages. Visible markers, portals, missing effects, alternate forms and unimported character looks can lack meshes. The field test checks the Cure and synthesis sequence in West Ronfaure, including the server-side crystal debit. The remaining action art and effects still need individual verification.


The map check compares gate coordinates against the projection and page bounds. It cannot validate every landmark. The bag test uses a disposable character with 35 of 60 inventory slots and 43 of 43 Wardrobe 3 slots filled. It records seven 2560 by 1440 captures and verifies recovery of a stack of six Wind Crystals. The burst test exercises Mighty Strikes and builds TP for Combo in West Ronfaure. Weapon effects use a weapon-family attack clip with a custom trail. Save the field and burst test logs to run Tools/check_field.py and Tools/check_burst.py against their captures.

The Windows Bazaar test creates temporary MariaDB and map services on loopback. It checks a 12.5% rate with two live local sessions, including rounding, insufficient funds, stale prices and remaining quantities. It leaves your normal zone tax settings alone. It does not test a second computer.

The Home check uses a low-health character to test KO recovery, rejection of a different transfer and subsequent travel. The local map service uses a ten-second watchdog for world updates while Unreal is loading terrain. Login, search and world services retain their two-second timeout.

When only the training header changes, close the local clients and stop the project’s xi_map process before rebuilding just the map service. Use the full setup procedure for a new server.

    . .\Engine.ps1
    & $python Server/local.py build --map-only
    .\Server\Start.ps1
