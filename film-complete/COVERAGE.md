# Complete cut: what is covered, what is thin, what is not captured yet

Timecodes are cut time (`RECUT.md`). The cut is 113 shots, 28:50, packet `historical_time_hst` order, no narration.

## Capture status

The film runs on one map, with a same-map reload before every 12th shot (`map_changes.txt`, about 4-5 s of black
each, to be cut in the edit).

- **Single-map chain (no reloads):** stopped at SQ07_SH103 (#62, 17:43). The engine heap on `ph_full_attack` is
  18-26 KB free at the start and does not recover between shots; at SQ07_SH103 `FileSystem` could not allocate 3.5 KB
  (`mem FAIL ... heap_free=17.24 Kb`), `cine/SQ07_SH103.cam` did not load and the chain stopped. Only
  SQ01_SH001 to SQ07_SH102 (0:00-17:43) was captured that way.
- **With reloads:** a `changelevel` to the same map releases the world arena and the heap is back to about 103 KB
  free. A capture with 2000 s of wall time passed SQ07_SH103 and SQ07_SH104 with no `mem FAIL` and reached
  SQ08_SH003 (#68) before the timeout. Dolphin ran at about 0.6x speed on a loaded machine, so the full cut needs
  about 3000 s of wall time; the full capture is run with a 3600 s timeout (see `README.md`).
- **Part-way start discs:** `build_long_iso.py --start SQ07_SH103`, `SQ07_SH102` and `SQ07_SH009` (the last also
  with `--start-silent`) all booted, logged the first `CINE START`, then froze with no further guest log lines
  and an empty AVI. They are not a way to capture the second half.

## What the frames show (sampled from the capture)

Contact sheet: `../out/complete-cut/part1-contact-sheet.png`. The map is the grey-box "old map"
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
| first_wave_withdrawal | SQ07_SH007, SQ08_SH001 | 16:01, 18:50 | SQ07_SH007 captured, SQ08_SH001 **not captured** (part 2). |
| rescue_and_damage_control | SQ07_SH010, SQ08_SH003, SQ07_SH009 | 19:16, 19:22, 18:33 | **Not captured** (part 2). No stretcher-carry animation exists. |
| second_wave_arrival | SQ09_SH001-006 | 20:36-21:50 | **Not captured** (part 2). |
| nevada_sortie | SQ09_SH007, SQ10 | 21:50-26:21 | **Not captured**. |
| continued_attacks | SQ10, SQ11_SH001-005 | 22:07-26:21 | **Not captured**. |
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
