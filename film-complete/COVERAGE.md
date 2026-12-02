# Complete cut: what is covered, what is thin, what is not captured yet (capture covers 0:00-23:59 of 28:50)

Timecodes are cut time (`RECUT.md`). The cut is 113 shots, 28:50, packet `historical_time_hst` order, no narration.

## Capture status

The film runs on one map, with a same-map reload every N shots (`map_changes.txt`, about 4-5 s of black each,
to be cut in the edit).

- **Single-map chain (no reloads):** stopped at SQ07_SH103 (#62, 17:43) with `mem FAIL`, `cine/SQ07_SH103.cam` did
  not load.
- **Best capture so far:** reloads every 7 shots (`--reload-every 7`, 16 reloads): shots 1-91, SQ01_SH001 to
  SQ10_SH009, 0:00-23:59 of the 28:50 cut, 1495 s of video with audio. The chain then stopped at SQ10_SH101
  (#92): `Error: cine: no cine/SQ10_SH101.cam`. The file is on the disc; the engine's 2 KB file-buffer allocation
  failed at 18 KB free heap and the `.cam` read gave up. The last 22 shots (SQ10_SH101 to SQ12_SH010, 23:59-28:50)
  are not captured.
- **Other attempts (same failure class, a `.cam` read refused at 18 KB free heap):** every 12 shots (+ one extra
  reload) died at SQ10_SH004 (#86) and later at SQ07_SH102 (#62); every 10 and every 15 died at SQ07_SH102;
  every 9 hung at SQ06_SH009. A reload does not prevent it: the failing read is often the first or second one
  after a reload, so adding reloads moves the failure around instead of fixing it. A reliable full capture
  needs an engine change to the cine file load (small buffer or no heap allocation). Day 1 (2026-12-01) wrote `tools/pearl_harbor/engine-patches/0018-cine-cam-static-buffer-load.patch` and applied it in the local xash3d-gc-hl1 tree; DOL rebuild and re-capture of shots 92-113 are still pending.
- **Part-way start discs:** `build_long_iso.py --start SQ07_SH103`, `SQ07_SH102` and `SQ07_SH009` (the last also
  with `--start-silent`) all booted, logged the first `CINE START`, then froze with no further guest log lines
  and an empty AVI. They are not a way to capture the second half.

## What the frames show (sampled from the capture)

Contact sheets: `../out/complete-cut/part1-contact-sheet.png`, `../out/complete-cut/ph-complete-reload-contact-sheet.png`. The map is the grey-box "old map"
`ph_full_attack`: timber and concrete blocks standing in for Battleship Row, flat-colour skies, textured water.
Ships are blocks and cards, not hulls. People are the US infantry model with the Pearl Harbor skin; Japanese
aircraft are card sprites (rear-arc views) that do read as Zeros and Kates at wide framing.

## The 16 events

| Event | Shots | Cut time | Coverage |
|---|---|---|---|
| carrier_launch | SQ01_SH001-007 | 0:00-2:13 | Captured. Deck fires and crew, aircraft cards. Dark deck scenes are thin. |
| ward_engagement | SQ02_SH001-006 | 2:13-3:08 | Captured. Static dioramas; no visible sub, no gun flash on most shots. |
| radar_contact | SQ03_SH001-003 | 3:08-3:38 | Captured, but no scope, no readout: a bare horizon shot (SQ03_SH001). Weak. |
| approach_oahu | SQ03_SH004-006, SQ04_SH001-006 | 3:38-6:16 | Captured. Aircraft over blocks. |
| first_wave_attack | SQ04_SH007 | 6:16-6:52 | Captured. Smoke columns and aircraft; coarse. |
| torpedo_attacks | SQ05_SH001-006, SQ05_SH101 | 6:52-9:26 | Captured. Fire, aircraft passes, hull-block impacts. |
| oklahoma_capsize | SQ05_SH006, SQ05_SH009, SQ06_SH008 | 9:03, 10:08, 15:11 | Captured, **thin**: Oklahoma is hit and lists in 6 s statics; no rolling hull. SQ06_SH008 is a burning deck with crew, placed at 08:12 by the packet. |
| arizona_explosion | SQ06_SH001-006 | 11:28-15:05 | Captured. Dive-bomb approach, deck hit, magazine detonation shot, shore reaction. The blast is a fireball sprite, not a ship breaking up. |
| defenses_organize | SQ06_SH005, SQ07_SH005, SQ07_SH006 | 14:09, 15:17, 15:55 | Captured. AA crews are infantry-kit men. |
| first_wave_withdrawal | SQ07_SH007, SQ08_SH001 | 16:01, 18:50 | Captured. SQ08_SH001 is open sky with no visible subject. |
| rescue_and_damage_control | SQ07_SH010, SQ08_SH003, SQ07_SH009 | 19:16, 19:22, 18:33 | Captured, thin. No stretcher-carry animation exists. |
| second_wave_arrival | SQ09_SH001-006 | 20:36-21:50 | Captured. |
| nevada_sortie | SQ09_SH007, SQ10 | 21:50-26:21 | **Partly captured**: up to SQ10_SH009 (23:45); the rest of the sortie is missing. |
| continued_attacks | SQ10, SQ11_SH001-005 | 22:07-26:21 | **Partly captured**: SQ10 up to SQ10_SH009; SQ10_SH101 onward and all of SQ11 are missing. |
| japanese_withdrawal | SQ11_SH006-009 | 26:21-27:07+ | **Not captured**. |
| aftermath | SQ11_SH009, SQ12 | 27:07-28:50 | **Not captured**. SQ12_SH010 is two standing crew for 6 s, not the December 7, 1941 title card the packet asks for. |

## Other gaps (whole cut, including the uncaptured half)

- About 48 quiet shots (radar, telephone, bridge, Ward warning, ...) are static dioramas without readouts or text.
- Utah rolls, Oklahoma capsizes, West Virginia settles and Nevada beached are 6 s static shots, not animated hulls.
- No sirens, gunfire or ambience in the beds, and no narration or on-screen captions or dates.
- The packet's `historical_time_hst` is editorial and differs from the real record: Wheeler, Hickam and Kaneohe were hit
  at about the same time as the first torpedoes or before them, and the Oklahoma capsized within about 20 minutes
  of the first hit, not at 08:12. The cut follows the packet.
- The 9 spectator takes (`SQ05_SH101` .. `SQ07_SH105`) are staged aircraft and ground coverage, not events from the record.
- SQ07 airfield shots are interleaved with the harbour shots they overlap in time, so the film jumps between sites.
- The length is 28:50, not two hours.
- The engine DOL (`/dev/shm/ph-dols/nm20b.dol`) lives on tmpfs and is lost on reboot.
