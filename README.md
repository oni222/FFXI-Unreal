# Rill • Unreal Engine 5.9

The goal of this project is to make a new client for FFXI classic style servers like HorizonXI and Phoenix.
Raytracing and DLSS 5 support among addon support like Ashita/Windower are planned but for now focusing on making things work.


## Desktop client

Double-click **FFXI Unreal - AirSkyBoat** on the Windows desktop. The shortcut starts the local server and opens the sign-in screen in Unreal. A cold server start can take several minutes. Launch the desktop shortcut again and sign in with a separate account to play with a second local client on this PC.

1. Choose **Create account** on first launch. Use a unique local password, 8–31 printable ASCII characters without spaces.
2. Choose **New character** to create a male Hume. Use one capital followed by 2–13 lowercase letters. The optional materials are for the starter quests.
3. Choose your character's name to enter Southern San d'Oria. Subsequent launches use **Sign in**.
4. Exit the client with Alt+F4. The server stays available for the next launch.

Run 'powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\Install-Shortcut.ps1' in the project directory to recreate the shortcut after moving the project. The shortcut uses the pythonw executable bundled with UE 5.9. The plugin binary matches the UE build recorded in Plugins/RillLogin/Binaries/Win64/UnrealEditor.modules. For a different engine build, recompile the plugin from source using Build-Login.ps1. Play-Local.cmd remains available as the console fallback.

## Southern San d'Oria on local AirSkyBoat

Play-Local.cmd opens /Game/Sandy/SouthernSanDoria after character selection. Play.cmd continues to run the offline training ground. Every Hume starts at the same gate approach (X 0, Z 42 in server coordinates). The movement bridge uses a separate test character inside xi_map. It does not update the saved world location or create a normal multiplayer session.

The local server publishes NPC and enemy snapshots for active training areas. Unreal reserves six slots for other players and can show up to 26 nearby residents and enemies with installed models. Movement, spawn status and health come from the map server. Coverage varies by area and by which DAT models are installed. See [World setup and validation](Server/World.md) for terrain, map pages, Ultra settings and coverage checks.

### Character menus

**M** opens or closes the character menu. **P** opens status, **I** opens inventory and **K** opens equipment. Use the mouse or Up and Down to select, Left and Right to page, Enter to choose or confirm, and Q to go back. When confirming gear that fits several slots, Left and Right change the destination. Combat continues while a panel is open.

Use the arrow keys to navigate the 4 by 4 equipment grid. The local client reads job levels, skills, learned spells, currencies, quest and mission logs and key items at login. Inventory Auto and Manual sorting change the display order for this session.

**N** opens the map. Left and Right change zoom. On a zoomed page use numpad 2, 4, 6 and 8 to pan by half a grid square. Home centers the view again. Select Markers to place or remove a session pin at your position, Wide Scan to toggle nearby actors from the local feed, or Change Map to browse floors and connected areas. The compass uses camera heading and the default AirSkyBoat time epoch. Map positions use DAT sprite origins and calibrated landmarks. The current grid square appears below the map header. Jaggedy-Eared Jack and Goliath Beetle are static reference annotations on the West Ronfaure map. Wide Scan uses the live actor feed. West Ronfaure uses 32 pixels per 160 world units with the outpost and city gate as reference points.

**V** opens the target commands. Use Tab to select a living enemy in a field. You can move and cycle targets with the target, Magic or Abilities menu open. **Config** on the second Commands page toggles the compass and name labels during this session.

**Field actions** become available when the server reports a live battle session. Use V and select Abilities, then Job Abilities. Choose an action and press Enter. Use Tab before opening the menu for an enemy target. Self-targetable actions default to yourself. Select a party member for ally-only actions such as Cover. A new character can start as a White Mage with Cure. Use V, Magic, White Magic and Cure. The server checks the action and handles the effects. A start message does not guarantee completion.

**Synthesis** is on the first M page. Select Recipes to list combinations available from the current inventory. Check the ingredients and press Enter on the recipe to consume materials and resolve the attempt on the server. Synthesis resolves immediately and can fail. The optional starter kit supplies a wind crystal and an arrowwood log for one attempt.

**Chat** under V or **Communication** on the second M page opens Say. Enter sends to the other player within 20 m in the same area. Escape cancels. Messages are transient.

**Trade** with a player within 6 m. Choose one unequipped stack, review both sides and select Confirm. Either player can give a gift. Both players must confirm the same revision before the server transfers the items. Changing an offer clears both confirmations. Each recipient needs a free slot. Rare, exclusive, reserved and bazaar items are excluded. For NPC shops and handoffs, use T to select a resident and E to interact.

**Search** lists nearby players and residents. **Help Desk** covers controls. The **Macros** page assigns session menu shortcuts to F6 through F9. Left and Right cycle destinations. Enter opens a one-line macro editor. Try `/ws "Combo" <t>`, `/ja "Mighty Strikes" <me>` or `/ma "Cure" <p1>` with a character that has the action. The same commands work in V > Chat. **Log Out** returns to character selection in the desktop client.

For up to six local players, launch the desktop shortcut once per player and sign in with separate accounts. In the same field, stand within 20 meters and open Party and use Left or Right to select a player for invitations, trading or shopping. The recipient can accept or decline. Once grouped, select the ally with Left or Right for friendly spells. Leaving the field ends the party.

**Bazaar** on the second Commands page opens your inventory. Choose an eligible unequipped stack, enter its unit price in gil and press Enter. Zero removes a listing. Left or Right switches to the other player's listings within six meters. Select a stack, use the arrows to adjust quantity, review the zone tax and total, then press Enter again to buy. Q cancels. The map server verifies the current quote and transfers gil and the selected quantity in one transaction. This implementation requires a free slot and excludes Rare and Exclusive items. The buyer pays the zone tax rounded down to whole gil. The seller receives the subtotal.

**Linkshell** lists memberships at login. Left and Right switch between shells. Press Enter to compose a message. In Chat, `/l message` and `/linkshell message` use the first active shell. Both players need a corresponding shell, sack or pearl. The server checks membership when sending. This group channel works beyond Say range. There is no offline delivery, shell creation or moderation UI. Status also shows Job Points and Unity Accolades.

### Remote players

This experimental mode is for up to six trusted PCs with the same client build and an existing Windows OpenSSH setup. It requires the host's Windows account to have access to the running local AirSkyBoat instance. The guest uses an SSH alias with key authentication and a previously verified host key. Only use an account you already trust with this access. The scripts do not set up SSH or change firewall rules.

1. Start the desktop client on the host first. Leave one free seat per guest. Ensure the host's SSH command environment can run `Rill-Seat.cmd` from this checkout by name.
2. On the other PC run `.\Play-Remote.ps1 -SshAlias my-game-host` with your configured alias. Sign in with a different game account on the host.
3. Meet in the same zone. The remote seat uses the same chat, party, movement and trade rules. Close the game to release the seat.

With the server ready and all seats free, run `& $python Server/test_group.py` for six local sessions or `& $python Server/test_seat_ssh.py --group` for one host and five loopback SSH guests. The SSH fixture uses asyncssh in Saved/seat-test-deps. Both tests use disposable accounts and check chat, partial purchases, tax debits, party formation and departures. They expect a zero tax rate by default. For a server already configured with a different rate, set RILL_EXPECT_TAX to the expected number of basis points (2000 for 20%). This setting only changes the test assertion.

For a local test of the stream without an SSH server, run `& $python Server/test_pair.py --stream` after loading Engine.ps1. To run two Unreal processes use `& $python Server/test_pair.py $editor $project --stream`. Both use disposable game accounts. For a Windows OpenSSH loopback test, install the test-only dependency with `& $python -m pip install --target Saved/seat-test-deps --only-binary=:all: asyncssh==2.25.0`, then run `& $python Server/test_seat_ssh.py`. Add `$editor $project` to exercise two Unreal processes. The temporary server accepts the test key only, listens on loopback and runs only the seat command. Separate PCs are required to verify remote setup and latency.

**Weapon Skills** lists actions available with current gear. Engage first, earn 1,000 TP, then choose V, Abilities, Weapon Skills and an attack. The animation importer in Tools/import_field_actions.py joins upper and lower DAT tracks. The client plays these motions on server acknowledgement. The playback is approximate. Casting and synthesis use projected sparkles timed to each animation phase. These effects are provisional.

**View House** opens a container. Auto sorts the active pane by item ID. Manual moves a selected stack within the displayed order. These sort changes last until the window closes. Left and Right switch panes, Up and Down choose an item, and Enter twice confirms moving the entire stack. Q cancels. The map server validates each move. Accessible satchels, sacks, cases and wardrobes require available capacity. Wardrobes accept unequipped gear. Safes, furniture storage and lockers are view-only outside the Mog House. Rebuild the local map server after updating the bridge in Server/rill_training.h. Inventory, equipment and vitals update during play. The two message windows display local game feedback. Public matchmaking and larger groups are unavailable. Choose a bag item to equip or remove it, or select one of the 16 equipment slots to browse compatible items. AirSkyBoat checks the requested item and slot, applies modifiers and saves the loadout. Item details show base damage and delay where available and selected static bonuses. Conditional effects and augments are not fully described. The playable male Hume swaps head, body, hands, legs, feet and weapon meshes when the server confirms equipment. The initial catalog maps 434 item IDs to shared DAT parts. Unmapped items leave the slot visually empty or show its base clothing. Accessories affect stats only. The face stays the same under helmets, so hair may clip.

Tools/HumeWardrobe.json records the item, slot and DAT mapping. To extend it, run Tools/export_wardrobe.py with the local archive path and any extra numeric item IDs using the project Python environment, then run Tools/import_wardrobe.py and Tools/import_weapon_motion.py with Unreal's Python commandlet. Run the motion pass last when rebuilding the gameplay poses. Use Server/check.py with the editor and project arguments and --travel --gear to test swapping and persistence, or --travel --fight --armed to exercise the Onion Sword in West Ronfaure. Add --reference to capture the menus at 2560 by 1440 and exercise the target menu in the fight test.

Character data is supplied by the local map module. The launcher exports a separate public gear catalog from the local database. Content/Python/character_state.py handles the local format, while character_menu.py draws the menus and sends gear requests. This development adapter supports up to six local seats. It requires the modified local AirSkyBoat server. Never expose the file bridge or database to the Internet. Stock LandSandBoat and production HorizonXI connections still require a separate network implementation.

For a disposable test that checks the armor defense change and sword persistence after zoning, use the following in PowerShell with the local game closed and server ready.

    . .\Engine.ps1
    & $python Server/check.py $editor $project --travel --gear

### Solo melee in West Ronfaure

Use **Tab** to cycle through living enemies within 25 m. **Z** attacks your target or the nearest enemy. Press **Z** again to disengage. Move within melee range using WASD. The Hume faces the enemy during engagement. AirSkyBoat can reject an attack just after zoning or disengaging. Wait for the weapon delay and try again. Disengaging does not clear enemy hate.

The map server runs detection, melee, damage, skills, XP, solo treasure distribution and respawn timers. The overlay shows current job XP, HP and inventory gains. Attacks use the Hume's DAT melee motion and available monster attack clips. Main-hand skill selects a stance and two alternating strikes. Mappings beyond the starter sword are provisional. Dual-wield sequences, ranged attacks and Raise controls remain unavailable. If knocked out, close the menus and press **Home** to return to Southern San d'Oria with HP and MP restored. The server blocks transfers to other destinations during KO. Use a test character since database changes persist.

For a disposable character test, run the following in PowerShell from the project folder with the local server ready and the game closed.

    . .\Engine.ps1
    & $python Server/check.py $editor $project --travel --fight

Tools/Population.json supplements NPC230.json and TravelNPCs.json with 917 spawn and NPC records. Shared looks reuse assets in manifest order. Northern San d'Oria has no enemy spawns in this database. The runtime filters server-hidden entities, doors, effect anchors, signs and invisible event markers. The three younger Northern residents use inferred equipment variants from the child DAT lists. In these two areas only Aaveleon and Guilerme support the existing quest controls. The other residents are visual. Interiors and door interactions remain unavailable. Collision uses the rendered triangles and may catch on decorative surfaces.

After changing the native server code, rebuild the local map executable through Server/Setup.ps1 with the local game closed. Server/check.py with the editor executable, project path and --travel exercises both delivery routes and visits a Northern crowd and a West Ronfaure enemy group on a disposable character. This test moves to each checkpoint directly.

### Zone travel

**Search → Zones** lists installed destinations. Use the arrow keys or Page Up and Page Down, then press Enter twice to transfer. The local training command `/zone 35` goes directly to the Garden of Ru’Hmet. Direct travel bypasses normal quest and instance progression. Each PC needs the terrain cache for the destination.

Use **G** to cycle navigation targets. The distance and direction point straight toward the target, without routing around walls. Approach the gate until **F** appears, then press it once. Travel uses the local database's paired zone entrances and loads a new Unreal map. The server checks proximity and the current training zone. Each login begins in Southern San d'Oria.

* Northern San d'Oria connects at Victory Arch, near the starting position. Follow the guide to Guilerme and return through the same gate.
* West Ronfaure connects at the western gate in Southern San d'Oria. Follow the guide to Aaveleon, then cycle back to the gate.
* To rebuild the exteriors use Tools/Build-City.ps1 with -Region Northern or -Region West and the same -Archive parameter as below. The sources are ROM/1/32.DAT and ROM/0/120.DAT. West is split into 586 mesh parts to preserve geometry and collision on the SM5 renderer. Tools/TravelNPCs.json adds Guilerme's look and reuses Ephauge's matching appearance for Aaveleon.

### Talking, buying and starting quests

Launch **Play-Local.cmd**. At spawn, press **E** to talk to Aubejart. A marker appears beside the selected name. Walk within six meters and press **T** to cycle nearby residents. **E** advances dialogue. **Q** closes the menu without confirming. Walking away also closes it.

* At a standard merchant, use **Up/Down** to highlight stock, **E** to review one item and **Enter** to pay. The server checks current stock, range, inventory and gil again. Quotes expire after 60 seconds. Fresh characters have zero gil. No selling or guild transactions yet.
* Speak to the giver and press **Enter** on the last page to accept. Talk again with **E** to review the required items and inventory count. Press **Enter** to confirm the displayed trade or **Q** to cancel. Keep one inventory slot free for item rewards. For local testing you can opt into a starter supply of four flint stones and three sheepskins when creating a new Hume. Existing characters keep their inventories.
* **Legata** accepts four flint stones for Starting a Flame. **Hanaa Punaa** takes three sheepskins for The Seamstress. Both allow repeat trades with reduced fame.
* **Glenne** gives ointment for A Sentry's Peril. Trade it directly to Aaveleon in West Ronfaure. Return to Glenne and trade the case for the reward.
* **Rosel** gives a receipt for Rosel the Armorer. Talk to Guilerme in Northern San d'Oria, select Pieuje or Trion with the arrow keys and confirm. Report back to Rosel for payment. Choosing the wrong prince reduces the payment.
* These deliveries require the correct zone and NPC. The server checks range, inventory and quest state. These NPC trades are limited to scripted turn-ins.
* The local map server runs NPC Lua triggers through a restricted player adapter. For the four quests it runs the relevant section checks, trigger or trade handlers and event finish callbacks. Quest flags, items and gil persist in the local character database. Use a test character. Inventory and payment are separate native operations, so avoid stopping the server during a purchase.
* Server/dialog.py builds the local rill-dialog.json cache on first play from the supplied all files.zip at C:\HorizonXI\Game\SquareEnix\FINAL FANTASY XI and the running database. This extracts linear text from zone events. Branches, speaker changes, dynamic substitutions and cutscenes are incomplete. Some NPC scripts need unsupported player or mission state.
* After a server code update, stop the local services and rebuild with Server/Setup.ps1. With the server running, use the Python interpreter from Engine.ps1 and run Server/check.py --talk to test purchases, quest turn-ins and repeat rewards on a disposable character. Add --wrong-prince to test the reduced payment. Close any local game first.

To regenerate the exterior with Noesis, run Tools/Build-City.ps1 with -Archive pointing to the supplied ZIP and -Noesis pointing to Noesis64.exe. The source is ROM/1/31.DAT. The importer splits the textured geometry into 44 static meshes and skips an untextured group. Keep the original archive outside the repository. The imported level is already included.

Double-click **Play-Local.cmd**. On first use, enter a new local account name, answer Y and use a unique test password. Create a male Hume such as Rowan and type the number shown beside his name. For later logins, answer N to use your existing account. Wait for the map server to finish loading before signing in. The terminal displays the motion changes acknowledged by the map server. Close Unreal before running **Stop-Local.cmd**, which terminates the four local training processes and requests a clean MariaDB shutdown.

The console launcher authenticates over loopback TLS with xi_connect. It reads the selected account's Hume roster from the local database and issues a two-hour training ticket. Only one session is supported. BP_Hume reports its transform and locomotion state when started with -RillLocal. The launcher sends snapshots through local files at up to 20 Hz. The modified xi_map maintains a separate CCharEntity and stores the current motion ID in RillMotion. It returns the accepted sequence, position in meters, rotation and motion to the launcher. Rendering and blending stay in Unreal. Only West Ronfaure registers the character with zone AI. The bridge does not create a retail network session. The launcher is trusted with local database access. Keep this setup on a single-user test PC.

To set up a fresh checkout, install Git, UE 5.9, PowerShell 7 and VS 2022 Build Tools with the C++ workload, Windows SDK and CMake. Run `pwsh -File .\Server\Setup.ps1` once. It uses AirSkyBoat commit 6aaefe352ad86e5b876b839a498bb78873709152 and MariaDB 11.4.14 in %LOCALAPPDATA%\RillASB. Keep that directory private. The local certificate lasts one year. With services stopped, run Server/Certificate.ps1 in PowerShell 7 to renew it. Server logs live alongside the server directory. The optional navigation and visibility mesh submodules are unused in training.

To run the automated test in PowerShell with no active session, use

    . .\Engine.ps1
    & .\Server\Start.ps1
    & $python Server/check.py $editor $project

The test creates a temporary account, checks that an incorrect password fails, selects the second of two Humes and checks the map's replies during scripted Unreal input. It removes the temporary records on exit.

## Southern San d'Oria residents

![Ephauge and Aubejart in Unreal](Residents.png)

Tools/NPC230.json maps 140 server IDs to the appearance records and DATs used for this build. Identical looks share the first mesh for that look in manifest order. Preserve the order when editing. The original archive remains outside Git. The client uses the local AirSkyBoat snapshot for names, visibility, position and facing. Appearance changes in SQL require a new export. Locations update on the server time tick. Movement selects a walk clip when available. The other four models have only idle clips. The three special animation 34 records (Gizel, Melledanne and Moozo-Koozo) fall back to their model-specific idle. The six younger residents use the child equipment lists with inferred variants. Unmapped IDs, invisible triggers, doors and fireworks are omitted.

To rebuild in a clean checkout with Noesis64 in .pipeline/noesis and Pillow in .pipeline, use the UE Python interpreter from Engine.ps1 to run Tools/export_npcs.py with the path to all files.zip. Run Tools/import_npcs.py through the Unreal Python commandlet, then Tools/npc_sources.py in the external interpreter. Run Tools/bind_npcs.py and Tools/check_npcs.py through the commandlet. Check the logs for BIND_FAIL and RESIDENT_AUDIT. The export and import steps reuse existing outputs.

Reference data came from [xi-tools appearance and gear tables](https://github.com/vekien/xi-tools/tree/main/src/xi/gear) and [AltanaViewer character lists](https://github.com/CAProjects/AltanaViewer/tree/main/List/PC).

## Play the Hume

Double-click **Play.cmd** or open Rill.uproject and press Play on the TrainingGround map. Click inside the game window for mouse capture. WASD moves relative to the camera, mouse movement orbits, holding Left Shift runs and Space jumps. Alt+F4 closes the standalone game. In the editor, Escape stops play.

![Running in the training ground](Playable.png)

This offline level uses the character Blueprint at Content/Player/BP_Hume. The spring arm follows the player and shortens around obstacles. Movement speed selects idle, walk or run, and falling selects jump until landing. ABP_Hume crossfades with cubic easing. Starting takes 0.16 s and stopping takes 0.22 s. Walk and run share the FootCycle sync group, with 0.22 s into running and 0.24 s back to walking. Jump resets on takeoff and fades in over 0.10 s, then fades out over 0.17 s on landing. Walk and run add arm swing to the lower-body tracks. Jump combines both source tracks with vertical movement controlled by Unreal physics. The original sequences are unchanged.

Test-Player.ps1 runs an automated input sequence in Unreal and checks the transitions in Saved/PlayerTest.log. Build-Player.ps1 regenerates the gameplay assets and level from Tools/build_player.py, Tools/player_poses.py and Tools/Player.dsl. Tools/build_blends.py reads Tools/Locomotion.dsl and Tools/LocomotionUpdate.dsl to regenerate ABP_Hume. The build uses the editor-only BlueprintToolsets and AnimBlueprintToolset plugins. Rebuilding overwrites generated content and is unnecessary for play.

**Replay.cmd** opens the earlier looping 24-second offline demo. Engine.ps1 detects the registered engine or uses UE59_ROOT.

![Offline scene](Preview.png)

## Private AirSkyBoat observer

The observer displays players already logged in through an existing client. It reads a local file and never sends commands. It does not implement authentication, character selection, movement input, zone geometry, inventory or combat. No HorizonXI services or installed game files are used.

The integration targets [AirSkyBoat staging at 6aaefe3](https://github.com/AirSkyBoat/AirSkyBoat/tree/6aaefe352ad86e5b876b839a498bb78873709152). Use one map process hosting the selected zone on the same PC. Run the following from the project folder in PowerShell, substituting your actual AirSkyBoat source directory.

    .\InstallObserver.ps1 -ServerRoot C:\AirSkyBoat -Zone 230

This adds modules/rill.lua and registers it in modules/init.txt. Restart the map server with the server root as its working directory. Enter the selected zone using a test account. Look for rill-state.tsv in that working directory. Then run

    .\Observe.ps1 -ServerRoot C:\AirSkyBoat

Stay in the editor viewport on Entry. Do not press Play or save Entry. The camera starts near the first player. Hold right mouse and use WASD to navigate. Look for Rill in the Output Log. The display clears after 15 seconds without updates. The TSV contains player IDs, positions and stats. Keep it private. To remove the integration, remove the rill.lua line from modules/init.txt, restart the map server and remove the module and snapshot.

## Models

Import a supplied GLB or FBX and its textures in the Unreal Content Browser. Put the mesh object path in Config/Models.json and restart Observe.ps1. Example for an asset you import as /Game/Models/Scout, with an optional override by character ID

    {
      "default": {"asset": "/Game/Models/Scout", "scale": 1, "lift_cm": 0, "yaw_degrees": 0},
      "41": {"asset": "/Game/Models/Guide", "scale": 1}
    }

Use centimeters, with the pivot at the feet. Skeletal meshes use their reference pose. No original game models or upscaled textures are included. Model selection only affects the observer. The offline scene uses generated markers.

## Verification

Run .\Test.ps1 for LuaJIT mock server tests, binary record tests and a headless Unreal actor check. The Lua tests use lupa in .testdeps. To install on another machine run

    . .\Engine.ps1
    & $python -m pip install --target .testdeps --only-binary=:all: lupa

Smoke.ps1 runs the offline scene and captures a screenshot under Saved/Screenshots. Generate.ps1 rebuilds the generated map, materials and sequence, overwriting changes to those assets. Tools/records.py decodes individual 0x05B position and 0x0DF health records. The demo pairs synthetic records by sample index. Its sequence numbering, world scale and axis mapping are assumptions for visualization. It does not process network datagrams. The live observer uses the Lua snapshot directly.

The Lua harness substitutes the server API. A real map process, real character models and end-to-end gameplay have not been tested.

## Automated asset import

See [Export importer](Exports/README.md) for the watched folder, 4× texture processing, Unreal import and audit reports.


## Hume sample from the supplied archive

Run Preview-Hume.cmd for the standalone preview. The map /Game/HumePreview uses a 100x actor scale and a 180 degree pitch correction for the Noesis FBX. The raw asset retains its source transform. Animation playback uses one combined 87.77 second sequence. Use WASD and mouse to fly. Alt+F4 closes it.

The Noesis sample scene used only 27/82, 27/87, 27/103, 28/7, 28/52, 28/84, 28/116 and 29/20 from 27 28 29.zip. Five skinned parts and five diffuse textures were present. No separate weapon or helmet mesh appeared. The preview now uses /Game/HumePolished/HumeSmooth with preserved vertex normals, two-sided masked face/hair and tunic, and separate roughness and specular settings for all five parts. The preview does not replace the server observer or the offline causeway demo.

Exports/Hume01 holds the repaired FBX and original-resolution PNGs. Saved/Prepared/Hume01_ba41f696120c holds the 4x versions. The Unreal packages are in Content/Exports/Hume01_ba41f696120c.

## Individual Hume actions

Open Rill.uproject and navigate to Content > HumePolished > Actions. Double-click a sequence such as A_Walk_wlk0 or A_Run_run0. Select HumeSmooth as the preview mesh if the editor offers the original. The standalone preview retains the combined sequence and the placement corrections described above.

[HumeActions.csv](HumeActions.csv) catalogs the 130 source records in order. Start is the zero-based first sample, count includes both endpoints, speed is the sequence Rate Scale, and seconds is duration after that adjustment. The 30 Hz source samples are kept intact. Descriptive names are inferred from the source codes. Short poses, facial animation and partial motions may require layering. The playable Blueprint uses four movement states. Other actions remain available for editing.

Tools/HumeFrames.json stores the boundaries and speed fields for this archive. Tools/hume_materials.py updates the separate smooth mesh and materials. Tools/hume_actions.py builds missing clips and checks them. Tools/check_hume.py compares the individual samples to the original in Unreal. These scripts are for the Unreal Python commandlet with this specific imported character.

## Project recovery

The main branch contains the Unreal project, source, character files and tools. The full local terrain, model imports, source DAT files and test captures are separate from the Git checkout. The owner keeps a private recovery release with an archive manifest, SHA-256 checksums and a restore tool. A normal Git push does not update those files. For a fresh import using your local archive, see [World setup and validation](Server/World.md).

Service passwords, logins, pairing files and private keys stay out of the recovery release. Use the local server setup on a new computer to create an independent database and credentials.

Before committing on a new clone, configure the local Git filter for the generated Unreal Android security token using Git for Windows in PowerShell.

    git config --local filter.strip-ue-token.clean "sed '/^SecurityToken=/d'"
    git config --local filter.strip-ue-token.required true

## Working with a second development PC

Run `python Tools/check_worker.py` in each checkout to check for the editor, UnrealBuildTool, Git, the game plugin, terrain files, maps and item help. Use Python 3.11 or newer. Set `UE59_ROOT` to the folder containing `Engine` for a custom installation. The Windows SDK check looks for headers. A successful build and a live zone run are separate tests. A source checkout can be used for code review while generated data is missing.

For local Qwen reviews, use an authorized loopback connection to Ollama. With RustDesk, the example uses temporary local port `21434` forwarded to `localhost` port `11434` on the other PC. Keep the forwarding window open during review. Close the tunnel when finished. To use a local Ollama instance directly, add `--port 11434`.

    python Tools/qwen_review.py "Review missing floor handling and propose a regression test." Content/Python/client_navigation.py Tools/test_map_pages.py

The review tool sends the task and the selected source files to `qwen4:latest`. Use only files you have checked for sensitive data. It prints a proposal and leaves both checkouts unchanged. Review the proposal, apply the changes locally, verify the relevant tests, then send the next assignment. If a reply is truncated, narrow the task or increase `--max-tokens`.

For an eight-hour batch, review the fixed source lists in `Tools/qwen_queue.py` and run the following from the project root.

    python Tools/qwen_queue.py ../RillReviews --hours 8

The queue snapshots the selected source in memory, sends one task at a time and saves Markdown drafts and a `status.json` file. Keep both computers awake and the tunnel open. Create an empty file named `STOP` in the results directory to pause after the current request. Remove that file and rerun the command to resume. Use one process per results directory. A changed source set gets a new identifier. Treat drafts as unverified until reviewed and tested.
