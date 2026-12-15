# Pearl Harbor gameplay: dod_ph_hickam, dod_ph_battleshiprow, air raid, AA guns, Imperial Japan

Claude. Round 1 2026-12-14, rounds 2 and 3 2026-12-15. Branch `claude/ph-gameplay` (off `claude/imperial-japan` 283c424),
worktree `/dev/shm/ph-gameplay-claude` (tmpfs). Local commits only: nothing pushed, nothing merged.

## Discs (all `--japan` discs, no bots, no grunts)

`/mnt/datasets/ph-gameplay-claude/`
- **`dodgc-ph-hickam-airraid.iso`** (122 MB): boots into `dod_ph_hickam`, air raid on.
- **`dodgc-ph-battleshiprow-airraid.iso`** (125 MB): boots into `dod_ph_battleshiprow`, air raid on.
- **`dodgc-ph-battleshiprow-objective.iso`** (125 MB): `dod_ph_battleshiprow`, raid off, three control points played
  the normal DoD way; the side menu offers Imperial Japan for the Axis side.
- DOL for all three: `dodgc-ph-round3.dol`. Older discs and DOLs are kept as `*-round1.*` and `*-round2.*`.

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
- **The "dark quad" from round 2 is not a tracer.** A flat dark slab still shows in the sky on Battleship Row. Ruled
  out: tracers, the AA gun model and card, the view model, the mast-top plates, and every brush face on that line
  of sight. A dump of every drawn entity shows only sprites near the player. Still open.
- **North quay**: facing south from it the world draws upside down; facing east it is upright (screenshots 23, 24).
  Handing the camera to the pad (`-gcplayercam`) did not change it. The north-quay spawn stays off.
- **fps**: not measured. ceres load stayed at 107-122 on 32 cores all round.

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
  own M2 Browning capture (`tools/ph_gameplay/build_aa_gun_sprite.py`). +use mounts the gun (first-person .30 cal
  viewmodel: DoD has no M2 one), +use again leaves it. About 550 rounds a minute, 30 damage a hit, about 7 s of fire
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

## Engine changes (private copy only)

`engine-ph-gameplay.diff` in this folder is the same as `tools/ph_gameplay/engine-raid-sprites.diff` on the branch.
It applies to `/mnt/datasets/dodgc-japan/engine` (checked with `patch --dry-run`).
1. `cl_frame.c` + `vid_gamecube.c`: the lean route draws `ph_strafer`, `film_imposter` and `ph_aa_gun` sprite edicts.
2. `mem_gamecube.c`: a 32-byte-aligned texture region top (fixes the Val/Kate garble).
3. `cl_game.c`, `titles.c`, `client.h`: centre prints use the credits font on GameCube.
4. `r_sprite.c`: one probe line per aircraft card texture (pointer, format), logged once per texture.
5. `mod_studio.c`: view models stay in their slot (round 3 heap fix).
6. `r_part.c`: tracers draw on GX (round 3).
None of this is applied to the shared engine tree: it needs a reviewed engine commit.

## Rebuild after a reboot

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
- Probe-only: `ph_raid_autogun`, `ph_raid_startwave`, `ph_probe_cpwalk`.

## Open items

1. **A dark slab in the sky on Battleship Row**, source unknown (see Round 3).
2. Heap: the first drops at connect (482 -> 200 KB in 3 s) are not broken down yet.
3. **Facing south on the north quay of Battleship Row draws upside down**, so nothing spawns there. Cause not found.
4. Objective play has no opponents: no bots, because these maps have no waypoint graphs yet.
5. fps is unknown: round 3 found ceres too busy (load 107-122) to measure.
6. The AA gunner sees the DoD .30 cal viewmodel; there is no first-person M2 model.
7. The "Controller disconnected" notice shows in Xvfb runs (no pad). Not seen with a real pad.
8. When strafing kills the player, the kill feed reads "Player - Thompson - Player". Not fixed.
