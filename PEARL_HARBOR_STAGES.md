# Pearl Harbor stages — plan to 7 December 2026

Status as of Thursday 26 November 2026, late afternoon Pacific Time. **Option B is locked:** the 7 December Dolphin deliverable is the 41:00 radio-synced cut in `~/Desktop/dodpt-gc/pearl-harbor-long/`, carrying Episode 2 segments 3–8. This file does not replace [docs/PEARL_HARBOR_MISSION.md](docs/PEARL_HARBOR_MISSION.md) or [docs/PEARL_HARBOR_STAGING.md](docs/PEARL_HARBOR_STAGING.md).

The 19:16 v29 tree (`pearl-harbor/out/ph_engine_vista_dod_build/v25/`) stays a read-only base ISO. Do not edit it.

## What “it” is

The Dec 7 picture is a real-time, on-rails Pearl Harbor film inside the Day of Defeat GameCube port. Maya is the DCC; GoldSrc / Xash3D is the runtime. The production packet is still 12 sequences and 104 shots, but **option B retimes those rails to 2,460 s (41:00)** so they fill Episode 2 of the *Day of Infamy* radio play, segments 3–8:

| E2 seg | Title | Mix in Episode 2 | Cine time | Sequences |
|---:|---|---|---|---|
| 3 | Launch | 12:00–16:00 | 0:00–4:00 | SQ01 |
| 4 | Opana Point and the harbor at dawn | 16:00–21:00 | 4:00–9:00 | SQ03, then SQ02 |
| 5 | First wave: airfields and Battleship Row | 21:00–31:00 | 9:00–19:00 | SQ04, SQ05 |
| 6 | Arizona | 31:00–36:00 | 19:00–24:00 | SQ06 |
| 7 | People in the fire | 36:00–43:00 | 24:00–31:00 | SQ07, SQ08 |
| 8 | Second wave and Nevada | 43:00–53:00 | 31:00–41:00 | SQ09–SQ12 |

Canonical tree: `~/Desktop/dodpt-gc/pearl-harbor-long/`. Rails and the shot chain live in `film-long/`. The map is still `ph_full_attack`. Episodes 1 and 3 of the radio play stay standalone audio; they are not staged in-engine for Dec 7.

The 19:16 editorial cut remains the authored source of the rails (`film/cine` in this fork, originally from the short tree). `tools/pearl_harbor/retime_to_radioplay.py` stretches them, snaps cuts to spoken-line starts, and writes `film-long/`.

## Definition of done

> Full length, properly timed, with final sound, playing start to finish in Dolphin.

Operationally, a frozen option-B ISO that:

- boots to `MAP_READY ph_full_attack` and plays all 104 rails in the **retimed order** (SQ03 before SQ02), then holds or clears the cast, with no `Host_Error`;
- holds the 41:00 shot clocks in `film-long/timeline.csv`, with segment audio starting at cine 0:00, 4:00, 9:00, 19:00, 24:00, and 31:00;
- streams narration and music from disc (see Audio, below), in sync for the whole 41 minutes;
- has closed the four visual stages, or has a written deferral;
- is a Dolphin guest playthrough. It is not a physical GameCube benchmark unless a hardware pass is added later.

**Every full stage gate is a 41-minute Dolphin run.** Budget about 45 minutes including boot, plus note-writing. At most one or two full gates on a work day. Friday nights stay free. Do not use the 19:16 v29 runtime as a substitute for an option-B gate.

## Option B sync risk — stretch caps, holds, and inserts

Source picture is 1,156 s (19:16). The radio bed is 2,460 s. Mean stretch is already **2.15×**. A hard per-shot duration cap of 2× cannot fill 41:00 without adding picture. Stretch itself stays whatever the mix requires; what we cap is *how* a long shot moves.

Policy, implemented in `retime_to_radioplay.py`:

1. **Cuts stay locked to the mix.** `SNAP_FRACTION = 0.35` may move a cut by at most 35% of the shorter neighbouring shot, and only onto a spoken-line start. Segment boundaries never move.
2. **Motion cap at 2.0×.** If a two-key rail would crawl slower than 2.0×, give it a push-pull leg: reach the end pose at 55% of the shot, then ease 60% of the way back, so the frame keeps moving. (This used to kick in only at 2.6×; 26 shots already had it. Lowering the threshold covers the rest of the >2× two-key rails.)
3. **Hold, don’t invent, when push-pull cannot apply.** Multi-key rails over 2× keep their authored path and simply take longer. Do not invent new Maya coverage in a stage gate.
4. **Insert / cutaway shots (later, if still needed).** The worst holds, all in the first-wave and launch segments, are the ones that would benefit from real inserted coverage:

   | Shot | Stretch | Dest | Why it feels slow |
   |---|---:|---:|---|
   | SQ05_SH005 | 5.07× | 50.7 s | first-wave harbor, longest crawl |
   | SQ04_SH006 | 4.22× | 42.2 s | first wave |
   | SQ05_SH007 | 4.08× | 40.8 s | first wave |
   | SQ05_SH009 | 4.05× | 40.5 s | first wave |
   | SQ01_SH002 | 4.00× | 32.0 s | launch |

   Inserts need new camera rails and must still land on narration changes. They are a Stage 3/4 editorial task, not a Stage 1 invention. Until then, push-pull or a hold is the mitigation.

5. **SQ09_SH007 framing.** The 19:16 v29 still is buried in a ship wall at `(2202, -2530, 157)`. The long cut already lifts that rail to `(2196, -2536, 430)` looking down at 34° toward the deck target `~(1990, -2190, 90)`. Confirm this in a 41-minute (or targeted) Dolphin pass before changing it again.

## Audio streaming plan (ARAM)

The GameCube audio session reserve is **1.00 MiB of ARAM**. That is a decode / mix ring, not a place to load 41 minutes of PCM (the six segment beds are ~156 MiB at 32 kHz mono 16-bit). The engine plays `mp3 playfile` through `S_StartBackgroundTrack` → `FS_OpenStream`: the file is read from disc in small chunks and never made resident.

The v29 GameCube DOL **cannot decode MP3**. `engine/client/soundlib/snd_mp3_stub_gc.c` is a stub (no mpg123). A 26 Nov probe confirmed `FS_OpenStream: couldn't open "ph_e2s3.mp3" or "media/ph_e2s3.wav"`. Until a GameCube MP3 or Ogg decoder is linked, the bed must be **streamed WAV**.

Rules for every option-B ISO:

- Stage the Episode 2 S3–S8 bed under `media/` as **32 kHz mono 16-bit PCM WAV**, started with `mp3 playfile media/ph_e2sN.wav`. The `mp3` command name is historical; the streamer uses the file extension.
- This is still a disc stream, not a resident load. Do not precache the six beds into ARAM or MEM1. The 1 MiB audio session is only the decode ring.
- Start each segment’s file from that segment’s first shot only. Later shots in the segment must not restart it.
- Keep the WAV cuts in `film-long/audio/` (regenerated by `retime_to_radioplay.py`). 80 kbps MP3 copies may sit beside them for a future decoder, but they must not be what the current DOL is told to play.
- Prefetch the *next* segment file only if `S_GCPrefetchBackgroundTrack` can hold one extra fd without bumping the ARAM reserve. Otherwise open the next file at the segment boundary.
- Foley and in-world one-shots stay separate from this bed and still follow the lean staging caps.
- No Valve or EA music.

## Current state against the four stages

### Stage 1 — Graybox plus first lighting: closing on the long cut

Already true on the v29 base (read-only proof, 26 Nov 11:21 PT): 104 rails, 266 actors, 464 effects, Kloppenheim sky, RAD dawn bake, guest FPS floor 30.38. The long cut packages that BSP and DOL, then swaps rails and audio.

Punch list being closed on the long ISO (without editing the v29 tree):

- **Shoreline water z.** The packed `gw_ph_full_attack.gcw` in v29 has 93 water faces at z=10; the BSP water plane is at z=0, which can draw ocean over low ground. Graft the corrected z=0 pack from the sky-water candidate (same face count and XY, SHA-256 starts `0f6e1973…`).
- **Sky washout.** Pack the Reinhard-tonemapped Kloppenheim TGA faces (`out/kloppenheim-tonemapped/gfx/env/`, mapping rt +X, bk +Y, lf -X, ft -Y, up +Z, dn -Z) as 128×128 GX CMPR, replacing the pale v29 sides.
- **SQ09_SH007 ship wall.** Long-cut camera lift described above; confirm in Dolphin.
- **Checkerboard look.** The v29 final frame shows a literal checkered `m_floor1` ground (and, after `film_cast_clear`, a playable spawn with the crowbar). That is albedo, not a lightmap bug. A first lighting pass cannot remove it. Full material replacement is Stage 2. Stage 1 only avoids dropping into that spawn at the end of the film (hold the last aftermath frame instead of `film_cast_clear`).

### Stage 2 — First texture pass: not started on the film

The cinematic map still uses six reused DoD textures (`m_wall11`, `c2_wood`, `m_floor1`, `air_c1`, `sky`, `!K_water1`). Unique period materials belong here, including the checker floor.

### Stage 3 — Prop pass: source models exist, almost none are in the film

49 Meshy FBX files, zero compiled `ph_*.mdl`. Prefer streamed ship banks and sprites; hard cap 32 BSP-referenced models / 4 MiB.

### Stage 4 — Final lighting: not started

One dawn key and one sky-derived ambient. Do this after textures and props.

## Day-by-day schedule (Pacific Time)

Unchanged in spirit, with one clock: every full gate is the 41-minute option-B run.

- **Thu 26 Nov:** Gate 0 is done (option B). Close Stage 1 punch list on the long ISO; start one 41-minute Dolphin pass.
- **Fri 27 Nov (daytime):** If Thursday’s run did not finish or failed a checklist item, rerun the Stage 1 gate. Friday night off.
- **Sat 28–Sun 29 Nov:** Stage 2 textures + 41-minute gate.
- **Mon 30 Nov:** Stage 3 hero props, after the Xsolla scholarship window.
- **Tue 1 Dec:** Place props (Gopex 09:00–11:00 reserved).
- **Wed 2 Dec:** Stage 3 41-minute gate and first sound drop (new Suno / real Foley if they have arrived).
- **Thu 3 Dec:** Stage 4 lighting bake.
- **Fri 4 Dec (daytime):** Stage 4 41-minute gate with current final sound. Friday night off.
- **Sat 5 Dec:** Fix pass + second 41-minute run.
- **Sun 6 Dec:** Gold 41-minute run, freeze ISO, SHA-256, backup, stills. No new props or cues.
- **Mon 7 Dec:** Play the frozen ISO. No new compile.

## Revised Dolphin gate checklist (41-minute option B)

Copy this into every full-gate playtest note. Host wall-clock for the cine itself should be about 41 minutes after `CINE START SQ01_SH001`.

1. ISO path, SHA-256, DOL hash, audio bed version (32 kHz mono WAV, streamed).
2. Boot: `sky ph_kloppenheim loaded`, `MAP_READY ph_full_attack`, `cine_fps 0`, `cine_capture 0`, `dod_bots 0`. Background track stream opens for `media/ph_e2s3.wav` (or the current bed name) without a `mem FAIL`.
3. 104/104 `CINE START` / `CINE DONE` in **option-B order** (SQ03 before SQ02).
4. Cast: 104 packs loaded, actor placement complete, last aftermath frame held (no crowbar / checker spawn), no `Host_Error`.
5. Clocks: each shot duration matches `film-long/timeline.csv` within a small guest hitch budget. Segment beds start at cine 0:00 (S3), 4:00 (S4), 9:00 (S5), 19:00 (S6), 24:00 (S7), 31:00 (S8). No restart mid-segment. No accumulated drift by SQ12_SH010.
6. Picture checks on: SQ01_SH001 (open + sky + water datum), SQ03_SH001 (S4), SQ04_SH001 (S5), SQ06_SH001 (S6), SQ09_SH007 (ship-wall framing), SQ12_SH010 (end hold). Also glance at shoreline shots for water-over-land.
7. Guest shot-average FPS, count of frames over 33.3 ms, worst hitch, host wall-time called out separately. Watch SQ06_SH005, SQ10_SH001, SQ12_SH008.
8. MEM1 heap free / unclaimed, ARAM session vs stream vs free, any `mem FAIL` or `animpack refused`. Audio must show as a stream (`FS_OpenStream` / G278), not a 156 MiB resident load.
9. Audio: no dropouts at segment boundaries, no Valve or EA music, narration still aligned with the picture at Arizona (S6) and at the end titles.
10. Capture path for the 41-minute video or frame dump, the OSReport, and the six (or more) stills.

## Top risks

1. **Mean stretch is already 2.15×.** Caps on motion (push-pull / hold) do not shorten the shot. Inserts are the only way to bring the worst 4–5× holds back to a 2× crawl, and they need new coverage.
2. **MEM1 and ARAM.** ~24 MiB MEM1, 16 MiB ARAM, 6 MiB world-texture ring, 1 MiB audio session, 32 models / 4 MiB. Stream the radio bed. Prefer ship banks and sprites.
3. **Frame time is already at the floor** on the 19:16 proof (guest 30.38 FPS). The long cut holds some shots longer but does not add lighting cheaply; props and reflections can still break 30 FPS. No hardware GameCube number.
4. **A 41-minute gate is expensive.** One run plus notes is most of a morning. Disc space on the main SSD is tight; keep dumps off the root volume (`/dev/shm` or Stream).
5. **Prop pipeline** is still the Stage 3 critical path (FBX, no `ph_*.mdl`).
6. **Foley and `music_suno/`** are still incomplete against the 26 Nov brief. Do not block Stage 1 on them; drop replacements at the Stage 3/4 sound gates.
7. **Voice change cost.** The Episode 2 bed is Kokoro. Switching to Qwen means remastering at least these 41 minutes before the Stage 3 sound drop.
8. **Launch and tool risk.** Flatpak BPF has blocked a launch before. Keep an isolated, already-proven Dolphin profile. Do not disturb the gopex-gemma-vllm captioner; use a light OGL profile and a private user dir.
9. **Calendar squeeze.** Thanksgiving, two Friday nights, the 30 Nov scholarship, and the 1 Dec morning block remain.
10. **Checkerboard and fidelity.** Checker albedo waits for Stage 2. Packet source claims are unverified. No Valve or EA music. No generated scenic captions.

## Canonical paths

- Option B project: `~/Desktop/dodpt-gc/pearl-harbor-long/`
- This plan: `PEARL_HARBOR_STAGES.md` (this tree) and the copy under `~/Desktop/dodpt-gc/pearl-harbor/`
- Read-only 19:16 base ISO: `~/Desktop/dodpt-gc/pearl-harbor/out/ph_engine_vista_dod_build/v25/ph-vista-dod-v29-full-104-period16.iso`
- Rails and beds: `film-long/`
- Documentary source mix: `~/Music/PearlHarborDocumentary/out/Episode2_radioplay.wav`
- Voice test: `~/Music/PearlHarborDocumentary/voice_test/`
- Reserved Suno drop: `~/Music/PearlHarborDocumentary/music_suno/`
