# Pearl Harbor gameplay: dod_ph_hickam, dod_ph_battleshiprow, air raid, AA guns, Imperial Japan

Claude. Round 1 2026-12-14, rounds 2 to 4 2026-12-15, round 5 2026-12-16.

Rounds 1 to 4 are merged, by Tim's word ("Merge to main and continue", 2026-12-16):
- dod-gc `main`: merge commit **c781e15** (5 Pearl Harbor commits on top of the Imperial Japan merge #205), pushed.
- xash3d-gc `master`: merge commit **ba9ee34f43** (one engine commit on top of #579), pushed.

Round 5 is on local branches only:
- dod-gc `claude/ph-round5` (worktree `/dev/shm/ph-r5`, off c781e15).
- xash3d-gc `claude/ph-round5-engine` (worktree `/dev/shm/eng-merge`, off ba9ee34f43): one disc-builder fix.

## Discs (all `--japan` discs, no bots, no grunts)

`/mnt/datasets/ph-gameplay-claude/`
- **`dodgc-pearlharbor-round5.iso`** (131 MB): one disc with all three maps. It boots on Hickam Field with the pad
  menu open (below). Built with `tools/ph_gameplay/pearlharbor.cfg`.
- DOL: `dodgc-ph-round5.dol`.
- The round-4 single-map discs are kept as `*-round4.iso`; older discs and DOLs as `*-round1.*` to `*-round3.*`.

## Round 5 (2026-12-16)

**Hickam hangar roof fire: seen.** `ph_probe_fires 1` now bombs four Hickam roofs at raid start, and the defender
looks at the nearest fire until the first plane comes. Three roof fires logged at z 416; black smoke over the
hangar roofs (screenshot 34).

**Third map: `dod_ph_wheeler` (Wheeler Field).**
- The cinematic's Wheeler runway is island scale (850 x 170 units), too small to play. So the map is built
  procedurally like Hickam: `tools/ph_gameplay/build_wheeler_map.py`.
- Contents: grass field, concrete flight line, 4 hangars, a tower, barracks, water tower, fuel dump, 2 revetments,
  3 control points, 3 gun pits. 102 brushes, 40 entities, 1.5 MB.
- 8 parked fighters on the flight line (`ph_parked_plane`, P-40B / P-36C cards cut from the project's captures by
  `build_parked_plane_sprites.py`). Strafers go for them on half their runs, or on every run with no defender in
  reach. A wrecked fighter switches to a burnt card, explodes and burns 40-60 s. Players cannot shoot their own.
- The score screen adds "Fighters lost on the ground".
- Numbers (Dolphin):
  - fps: 67-98 in the raid probes; 34-36 right after a change of level from the menu.
  - Run wh3 (no autogunner): 13 runs, 2 fighters destroyed by strafing.
  - Raid sprites: 10-12 submitted a frame, none rejected.

**Period sounds (stock DoD sounds only, cut by `setup_private.sh` to 8-bit 11 kHz, 16 KB or less):**

| Sound | Source (stock DoD) | Used for |
|---|---|---|
| `ph/drone.wav` | `flyby.wav` 2.3 s + 1.4 s | engine drone every 1.3 s per plane (Zero 108, Val 96, Kate 86 pitch) |
| `ph/dive.wav` | `fd_flyby2` 9.9 s + 1.4 s | dive whine once per run (Zero, Val; not the Kate) |
| `ph/bombfall.wav` | `mortar_incoming` 0.85 s + 1.45 s | whistle at the landing point as a bomb drops |
| `ph/splash.wav` | `explodewater` | bombs in the harbour |
| `ph/burn.wav` | `burning1` | crackle from fires every 2.6-3.6 s |
| `ph/flak.wav` | `aa3` | distant flak near planes during a wave |
| `ph/hitmetal.wav` | `hit_metal1` | every 5th bullet on a deck |

- AA guns and the Thompson keep their stock DoD sounds (30cal and Thompson).
- In Dolphin, drone, dive, flak and metal-hit load and play. No `ph/` sound failed to load in any run.

**Foley list for Tim (gaps; nothing synthesised):**
1. A real dive-bomber dive whine. The stock flyby is pitched up as a stand-in.
2. A falling-bomb whistle. The mortar's incoming-shell whistle is the stand-in.
3. A steady aero-engine drone at altitude. The stand-in is a cut from a low flyby.
4. Japanese aircraft engines: a Zero (Sakae radial), a Val and a Kate. All three use the same American-sounding
   flyby now.
5. A distant air-raid siren recorded outdoors. The current siren is the stock one.
6. Ship sounds: a burning ship, secondary explosions, a ship's horn or klaxon.
7. P-40/P-36 engine start-up and taxi, for Wheeler.

**One disc, pad menu (`ph_menu`).** The D-pad already reaches the game as commands, so the menu lives in the game
DLL and needs no engine change.
- The menu offers six choices: Hickam Field, Battleship Row and Wheeler Field, each as an air raid or as "take
  the points" (objective play).
- Controls:
  - D-pad up/down chooses.
  - D-pad right plays: the menu sets `ph_airraid` and changes level.
  - D-pad left closes the menu.
  - In play, D-pad right twice opens it again.
- Dolphin: the menu opens on Hickam, and the pick (probe `ph_probe_menu 3`) loads Wheeler in about 2 s of guest
  time. The raid starts at once: 4 runs and 4 strafe hits in the first wave. Screenshots 37-39.
- The disc stages all of our maps: `stage-lean-dod.sh` now copies `maps/` from the extra content, and the disc
  builder makes a world texture pack for each (3 packs, 1 MiB).
- After a change of level the player is asked for a side again. The side menu works with the pad.

**Engine (local branch `claude/ph-round5-engine`, 910611fd3f).** Master's new prop-pack check stopped every
Pearl Harbor disc: their maps have no props, so there is no pack. A map whose bake finds nothing to draw now passes;
a failed bake still fails the build. Until this is merged, set `DODGC_ALLOW_MISSING_PROPPACK=1` to build these
discs from master.

**M2 view:** firing from the M2 showed the Thompson studio model under the card. A sprite view model now skips the
landmark fallback. The change is in the merged engine but **not yet checked on screen**.

## Round 4 (2026-12-15)

- **Dark slab in the sky: fixed.** It was a sticky shot mark. `GC_CapFacesSeedLeanDecals` (`vid_gamecube.c`) put a
  flat 28,22,16 quad 96 units out along the view when its trace hit nothing; aiming the AA gun up left one hanging in
  the sky. Now a miss leaves no mark. Found by skipping draw phases one at a time until only the world-list pass was
  left. Screenshot 27.
- **North quay: not a render flip.** The probe player walked off the south edge into the channel (water z 0 to -320)
  and sank to the seabed, whose faces the map build strips, so the view showed sky below. Two fixes:
  - the engine now veils the view in murky teal when the eye is in water, even on maps with no packed water faces
    (`GC_EyeInWater` + `R_GXDrawUnderwaterFog`). Screenshot 29.
  - three US spawns and a sixth AA gun on the north quay, set 250 units back from the water (screenshot 28).
- **fps measured**: 59-76 guest fps on the AA gun with planes up (Battleship Row), 65-88 on Hickam; the raid's
  own status line said 62-67. This is CPU-side guest time per 300 presents under Dolphin; real hardware is unknown.
  ceres load was 189-204 on 32 cores. Top CPU users during the run: `zl_dino_qc.py` (186%), Blender
  `fixtures_max.py` (147%), two `gopex_production_registry.py sync-takes` (~140% each), devkitPPC `cc1` (dod network
  build), `gate_video_integrity`, ComfyUI on :8226 (86%), two Zeroline `gate.py`, animusic Dolphin captures,
  `rustc` (aura_offline_client), `ltx_spoken.py`, two dod-gc multiplayer Dolphins.
- **M2 first-person view for the AA gunner.** No studio compiler is on ceres, so it is a sprite card: frame 08 of
  the M2 capture (from behind, 20 degrees up), cropped to 128x108 (`tools/ph_gameplay/build_m2_fp_sprite.py`,
  `sprites/ph_m2_fp.spr`). The gun's view model is that sprite; the engine draws a sprite view model as a HUD card,
  bottom on the screen edge, muzzle on the crosshair (`CL_GCDrawSpriteViewModel` in `cl_game.c`), and drops the
  studio gun under it. 2D pics now turn the depth test off (`r_gx_world.c`); before that the deck showed through the
  card. Screenshot 30.
- **Bomb and strafe hits on ships and hangars.** A bomb or crash that lands on a deck or roof (more than 64 units
  above the arena floor) starts a fire: flames flicker and black smoke rolls off for 26-36 s. A hit next to a fire
  feeds it. Bombs in the harbour throw up spray instead of landing on the seabed. Strafing on decks and roofs
  sparks, and 1 burst in 40 starts a small fire (10-16 s). At most 10 fires, all as temp entities (no edicts).
  The blast trace now starts 1400 units up, so superstructure and roofs are what a bomb lands on.
  Logged as `AIRRAID FIRE` / `AIRRAID SPLASH`. Screenshots 31, 32.
- **Engine: the sprite cap was 8 a frame on the world display lists.** The six AA gun cards and the aircraft used
  every slot, so no explosion, smoke or fire sprite had ever drawn on these maps. Now 32 (`r_main.c`).
- Hickam: a 170 s probe raid had no roof hits (bombs aim at the defender, who stands on the apron), so the hangar
  fire there is only proven by the shared code path, not on screen.

## Round 3 (2026-12-15)

- **Japan heap on Battleship Row: lowest free 4-6 KB -> 71 KB** (87 KB without weapon switches), Japan pack stock.
  Cause: a view model loaded into one of the two 128 KB view-model slots was then copied into a heap block (mesh +
  4 KB pad), so the Japan guns cost heap twice; four late precaches took 165 KB. Fix in `mod_studio.c`: a model that
  fits its slot stays there (`Mod_GCVMSlotGrow`), and the trim step skips slot-resident models. Probe: a control
  point walk that switches knife, grenade and rifle at each stop; all three views draw after slot eviction.
  The heap now logs every drop of 16 KB or more.
- **Battleship Row lightmaps compacted**: the lighting lump keeps only the lightmaps of the 5,548 kept faces
  (1,958,886 -> 1,255,773 bytes; BSP 2.39 MB). It did not change the heap, but it is a smaller disc.
- **M2 card is 64 px** (was 128 px), drawn at scale 1.52.
- **Tracers draw now, and `ph_raid_tracers` is on by default.** They had never drawn on GameCube: the lean disc has
  no `sprites/dot.spr`, the colour table stayed black until a cvar changed, and the width axis came from a
  projection matrix GX never fills (zero-width quads). Fix in `r_part.c`: particle texture fallback, colours filled on
  first use, and a world-space width axis. Screenshot 21 is a red-colour test.
- **The "dark quad" from round 2 is not a tracer.** (Fixed in round 4: a sticky shot mark.)
- **North quay**: looked upside down facing south (screenshots 23, 24). Round 4: the player had sunk to the seabed.
- **fps**: not measured in round 3 (load 107-122); measured in round 4.

## What works (seen in Dolphin)

- **Val and Kate fly their own cards** (`ph_raid_cards 3`, now the default). The garble was an engine bug: the
  GameCube texture region grows down from base + capacity in 32-byte steps, but its top was not 32-byte aligned, so
  every card block sat 8 bytes off and GX read neighbouring bytes as stripes. Fix in `mem_gamecube.c`
  (`GC_TexRegionNoteArena` trims the capacity to a 32-byte top). After it every card pointer is 32-aligned and the
  Val and Kate draw clean (screenshots 09, 19).
- **Round structure**: `ph_raid_waves 8` waves (0 = endless), then a **THE RAID IS OVER** score screen: waves
  survived, planes shot down of planes launched, times killed, and a rating (Navy Cross / Silver Star / Bronze Star /
  Purple Heart). A new raid starts 20 s later (screenshot 12).
- **Manned AA guns** (`ph_aa_gun`): .50 cal guns in sandbag pits, drawn as an 8-view card made from the project's
  own M2 Browning capture (`tools/ph_gameplay/build_aa_gun_sprite.py`). +use mounts the gun (first-person M2 card
  since round 4), +use again leaves it. About 550 rounds a minute, 30 damage a hit, about 7 s of fire
  and then a 3 s overheat. Four pits on Hickam; five on Battleship Row (two on the quay, three on battleship decks).
- **`dod_ph_battleshiprow`**: the film's Battleship Row stage (`ph_full_attack`, December 7th capture lane) as a
  playable map: Ford Island quay, four battleships, harbour water, and the film's compiled lighting.
  `tools/ph_gameplay/build_battleshiprow_map.py`:
  - embeds the 9 WAD textures;
  - drops the film's camera trains, crowd cards and the out-of-reach under-water set (10,795 surfaces down to 5,548);
  - adds spawns (US at the west end of the quay, Axis at the east end), 3 control points, the raid arena and the guns.
- **Centre prints now draw** on GameCube. The lean client HUD drops the TextMsg message, and the engine's own
  centre print had no font on that route. Engine fix: centre prints use the HudText credits font, with a dark
  backing box, and the raid sends its prints the engine way. DoD's own centre prints (round wins, "That class is
  full") still go through TextMsg, so they are not fixed by this. Not checked.
- **Imperial Japan objective play**: with `ph_airraid 0`, picking Imperial Japan spawns a Japan-pack rifleman.
  Standing on a point captures it: the probe captured all three, with Hinomaru icons on the HUD (screenshot 15).
  It works on both maps (Hickam: screenshot 16).
- **Sounds**: existing recordings only, nothing synthesized. Each cut is listed in `setup_private.sh`: .30 cal fire
  and MG overheat for the AA gun, plus flyby, crash, siren and explosion.

## Numbers

Measured in Dolphin under Xvfb while ceres ran other jobs (load average 88-154 on 32 cores). The fps column is
frames per game second, counted by the server think. Real-hardware fps is still unknown.

| Run | fps during waves | heap free at spawn | heap lowest |
|---|---|---|---|
| Hickam raid, manned gun (h1) | 77-114 | 709 KB | 37 KB |
| Battleship Row raid, manned gun (b6) | 83-101 | 482 KB | 69 KB (46 KB in b5) |
| Hickam, Imperial Japan objective (j2) | - | 709 KB | 12 KB |
| Battleship Row, Imperial Japan objective (j4) | - | 482 KB | **3 KB** |
| Round 3: Battleship Row, Japan objective, no switches (m13) | - | 482 KB | 87 KB |
| Round 3: same, knife/grenade/rifle switches + a death (m15-m17) | - | 482 KB | **71 KB** |
| Round 3: Battleship Row raid disc (fin_air, 90 s) | - | 481 KB | 135 KB |

There were no allocation failures in any run, and every run played to the end. The Japan pack costs about 70 KB
more heap than the US models. ARAM: 7.9 MB free with the Japan pack.

## Screenshots

`~/Desktop/dodpt-gc/claude-ph-gameplay/screenshots/` (round 1: 01-08)
- `09-val-kate-cards-fixed.png`: the Val and Kate on their own cards after the alignment fix.
- `10-battleshiprow-aa-gun-mount.png`, `18-hickam-m2-aa-gun.png`: manning a gun.
- `11-battleshiprow-kate-shot-down.png`, `19-hickam-val-shot-down.png`: kills, with centre prints.
- `12-raid-over-score-screen.png`: the score screen.
- `13-battleshiprow-raid-title.png`: the Battleship Row title card.
- Imperial Japan:
  - `14-battleshiprow-japan-spawn.png`
  - `15-battleshiprow-japan-two-points.png`
  - `16-hickam-japan-rifleman.png`
- `17-objective-disc-battleshiprow.png`: the objective player disc.
- `20-battleshiprow-raid-contact-sheet.png`: a whole raid on Battleship Row (run b6).
- Round 3:
  - `21-tracers-draw-red-test.png`: tracers drawn red (colour test) from the manned gun.
  - `22-battleshiprow-japan-rifle-heap87k.png`: Japan rifleman, lowest heap 87 KB.
  - `23-north-quay-facing-east-upright.png`, `24-north-quay-facing-south-flipped.png`.
  - `25-round3-airraid-disc-zero.png`, `26-round3-objective-disc.png`: the final discs.
- Round 4:
  - `27-round4-no-sky-slab.png`, `28-round4-north-quay-spawn-upright.png`, `29-round4-underwater-veil.png`
  - `30-round4-m2-first-person.png`, `31-round4-battleship-deck-fire.png`, `32-round4-smoke-and-zero.png`
  - `33-round4-hickam-disc.png`: the final Hickam disc in its raid.
- Round 5:
  - `34-round5-hickam-hangar-roof-fire.png`: smoke over the Hickam hangar roofs.
  - `35-round5-wheeler-flight-line.png`: the Wheeler flight line with its parked fighters.
  - `36-round5-wheeler-wrecked-fighters-burning.png`: two strafed fighters burning.
  - `37-round5-pad-menu-one-disc.png`: the pad menu on the one disc.
  - `38-round5-menu-pick-wheeler-raid.png`: a Zero over Wheeler after the menu pick.
  - `39-round5-wheeler-after-menu-pick.png`: Wheeler Field right after the change of level.

## Engine changes

Merged into xash3d-gc master (ba9ee34f43, commit 6b82731677):
- Raid sprite edicts on the lean route.
- The M2 sprite view model.
- 32 GX sprites a frame.
- Tracers.
- Underwater veil.
- Sky slab.
- Centre-print font.
- A view model slot is never trimmed.

Master already had three of the private fixes, so its versions were kept:
- the 32-byte texture region;
- the class pick;
- the view model kept in its slice.

Round 5 engine: `claude/ph-round5-engine` (prop-pack check, above). The old private diffs (`engine-ph-gameplay.diff`,
`engine-raid-sprites.diff`) are history now.

## Rebuild after a reboot

Round 5 builds from the merged trees: `/dev/shm/phm/build.sh` with `WT=/dev/shm/ph-r5`. The engine is
`/dev/shm/eng-merge`, and its 3rdparty sources were copied from the private engine, with mainui at master's pin.
The older private build below still works for the round-4 trees.

`/dev/shm` is tmpfs. `tools/ph_gameplay/setup_private.sh` recreates `/dev/shm/phg`:
- engine and hlsdk copies from `/mnt/datasets/dodgc-japan`, plus the engine patch;
- sprites, sky, foley cuts, and both maps.

Then:
- Build the DOL: `/dev/shm/phg/build.sh dol`.
- Build a disc: `/dev/shm/phg/build.sh iso --listen dod_ph_battleshiprow --full-map --listen-cfg tools/ph_gameplay/airraid.cfg`. Use `objective.cfg` for objective play.
- Capture: `/dev/shm/phg/capture.sh TAG SECS` (Xvfb, muted).

Notes:
- The Expansion drive was not mounted after the reboot, and the engine copy's git objects lived there. The menu
  provenance check needs commit 256fea6795, so I fetched it from GitHub into the private copy. Dolphin now runs
  from `/run/media/tim/Stream/xash3d-gc/3rdparty/dolphin`.
- The older gotchas still hold:
  - gamecube.cfg needs the `fullphysics` token.
  - New classnames need a refreshed engine-local entity export table.
  - Probes log with `SYS_Report`.
  - Sounds are 8-bit 11 kHz, at most 16 KB.

## Cvars

- `ph_airraid`: 1 or 0.
- `ph_raid_waves`: 8 (0 = endless).
- `ph_raid_cards`: 3.
- `ph_raid_maxplanes`: 6.
- `ph_raid_tracers`: 1.
- `ph_menu`: 1 opens the pad menu (the one-disc cfg); 2 means a menu disc with the menu closed; 0 means no menu.
- `ph_raid_log`: 2 also logs every hit on a parked fighter.
- Probe-only:
  - `ph_raid_autogun`, `ph_raid_startwave`, `ph_probe_cpwalk`.
  - `ph_probe_fires`: bombs decks or roofs at raid start; on Wheeler it wrecks two fighters.
  - `ph_probe_menu N`: picks menu entry N six seconds after the menu shows.

## Open items

1. Round 5 is not merged: `claude/ph-round5` (dod-gc) and `claude/ph-round5-engine` (xash3d-gc) wait for Tim.
2. Heap: the first drops at connect (482 -> 200 KB in 3 s) are not broken down yet.
3. The seabed under Battleship Row is stripped: the underwater veil hides it, but a swimmer can still sink.
4. Objective play has no opponents: no bots, because these maps have no waypoint graphs yet.
5. fps on real hardware is unknown (Dolphin guest time only; ceres load ~190).
6. The M2 first-person view is a flat card: it does not recoil or turn. A studio model needs a compiler on ceres.
7. The "Controller disconnected" notice shows in Xvfb runs (no pad). Not seen with a real pad.
8. A fire on a Wheeler barracks logs as "on a hangar" (the label only).
9. Log lines stop a few seconds after a change of level in Dolphin (the log flush), so probes read screenshots after that.
10. When strafing kills the player, the kill feed reads "Player - Thompson - Player". Not fixed.
