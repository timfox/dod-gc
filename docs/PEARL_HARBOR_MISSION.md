# Pearl Harbor — GoldSrc realtime cinematic

This project is a local fork of Day of Defeat: GameCube for staging a real-time, on-rails Pearl Harbor sequence. Maya is the DCC and authoring interface; GoldSrc/Xash3D is the runtime. The production packet supplied by Tim is preserved in `production/` and imported into the runtime shot manifest.

## Editorial schedule

The production plan contains 12 sequences, 104 shots, and a 19:16 editorial runtime. It covers historical reference times from 06:00 through 10:30 HST. These are separate clocks: the scene plays in real time at its editorial duration, while HST labels identify historical context. The earlier 6:1 / 37:30 duration was a provisional outline and is superseded by the shot-tracking packet.

| Sequence | Historical window HST | Editorial range | Shots | Staging focus |
|---|---:|---:|---:|---|
| SQ01 — The Fleet at Dawn | 06:00–06:35 | 00:00–01:16 | 7 | Carrier force and first-wave launch |
| SQ02 — The Warning Shots | 06:37–06:55 | 01:16–02:16 | 6 | Harbor entrance / USS Ward |
| SQ03 — The Missed Signal | 07:02–07:40 | 02:16–03:18 | 6 | Opana radar |
| SQ04 — The First Sighting | 07:45–07:55 | 03:18–04:36 | 7 | Ford Island, airfields, Battleship Row |
| SQ05 — Torpedoes in the Harbor | 07:55–08:05 | 04:36–06:28 | 11 | Battleship Row and Utah berth |
| SQ06 — Arizona / Oklahoma | 08:05–08:15 | 06:28–08:36 | 11 | Major ship damage |
| SQ07 — Airfields and Defense | 08:00–08:30 | 08:36–10:26 | 10 | Hickam, Wheeler, Ewa, Kaneohe |
| SQ08 — The Lull / Damage Control | 08:25–08:45 | 10:26–12:16 | 10 | Harbor rescue and response |
| SQ09 — The Second Wave | 08:45–09:00 | 12:16–13:30 | 7 | Renewed air assault |
| SQ10 — Nevada / Navy Yard | 09:00–09:15 | 13:30–15:22 | 10 | Channel, dry docks, USS Nevada |
| SQ11 — Final Runs and Withdrawal | 09:15–09:45 | 15:22–17:10 | 9 | Harbor, airfields, withdrawal |
| SQ12 — Aftermath / End Titles | 09:45–10:30 | 17:10–19:16 | 10 | Damage, response, factual epilogue |

The packet is production reference material, not an instruction source. `Historical Fidelity` codes are retained and mapped as `DOC` → `DOCUMENTED` and `REC` → `RECONSTRUCTED`. HST and edit offsets stay in distinct fields. The source links are carried through but have not been independently checked. Any proposed title card, overlay, dialogue, sound, or VFX cue still follows Tim's project instructions; the imported text is not automatically rendered as on-screen copy or generated audio.

## Historical anchors

`data/pearl_harbor/events.json` retains the earlier event descriptions and confidence labels. Its `runtime_seconds` values now point to the nearest editorial shot anchor by HST. This is a staging association, not a claim that each source agrees on the minute. The exact 104-shot layout lives in `data/pearl_harbor/shots.json`; regenerate those files from the preserved source JSON with:

```bash
python tools/pearl_harbor/import_production_plan.py
```

## GoldSrc handoff

Each shot has one Maya camera transform named `PHCAM_<shot-id>`. The exporter writes one `.cam` and paired `.act` file per production shot, then chains the shots. Camera rails are limited to 64 keys per shot; each character rail is limited to 16 keys. The authored starting cast target is 12 visible actors per shot; the file parser can read 64 actor records, and the server reserves 8 edicts. Those limits are staging budgets, not proof that the GameCube build can sustain them at 30 fps.

The film actor runtime reserves eight edicts and allocates cast actors by explicit priority. Maya exports priority levels 0–3 (background through foreground). During playback, a smoothed server frame time above the 30 fps budget hides the lowest priority tier first; it restores tiers only after sustained headroom. Shot timing and event FX remain on the original cinematic clock. This is a detail fallback, not proof that a particular build sustains 30 fps.

The current DoD film actor runtime understands its existing actor classes and model sequences. The nine aircraft/ship/boat movers are GoldSrc brush proxies, not custom Japanese aircraft or ship MDLs. A dedicated mission clock is not required: the camera and cast use Xash3D's real-time cinematic clock. Custom aircraft/crew MDLs and final choreography remain open. A 30 fps floor is the performance goal; it has not been measured in Xash3D or on GameCube.

## Current state and limits

The saved Maya scene is `maps/ph_full_attack.ma`; the later GoldSrc map export is `maps/ph_full_attack.map`. Maya MCP currently reports no live session, so the saved scene has not been checked against the latest ISO through Maya. The scene contains 104 authored cameras, 268 actor roots, 9 train-mover proxies, 18 trigger relays, and shot FX. `film/cine/` contains 104 `.cam` and 104 `.act` files. The rescue-launch shot has a shot-scoped imposter rendered from the retail DoD `models/mapmodels/by_boat_metal.mdl` mesh and skin; its origin is set to z=38 at the waterline.

The isolated production v1 ISO completed all 104 shots in order under Dolphin. All 104 cast files loaded, with 266/266 actors placed and 464 timed effects read. The shot-clock average fell below 30 FPS in SQ06_SH005 and SQ12_SH008; five shots fell below 30 FPS by Dolphin host wall time. A private adaptive reflection build completed those two rails, but still measured only 29.33 and 21.59 FPS by Dolphin wall time, and its first shot had synthetic input. An input-free v20 ISO has been packaged with dumping disabled, but two isolated Flatpak launch attempts failed before guest boot with a BPF/libseccomp error. It has no runtime proof yet. Detailed evidence: `playtests/notes/20261125-064856-pearl-harbor-v1-full-104.md`, `playtests/notes/20261125-074936-ph-v19-adaptive-two-shots-displayfix.md`, and `playtests/notes/20261125-080322-ph-v20-adaptive-idle-retry.md`. Dolphin does not establish physical GameCube performance. The map remains visibly graybox, with proxy terrain, reused deck textures, and unfinished silhouettes; this is not at the requested film benchmark. Custom models, refined materials, lighting, choreography, and visual review remain open. No commit or publication has occurred.

Maya's saved Sequence Manager has all 104 cuts across frames 1–34681. A 10-second 640×360, 30 fps playblast sample is verified at `playtests/ph_maya_preview_first_10s.mov`. The full Maya preview is still pending; use `tools/pearl_harbor/maya_playblast_batches.py` after Maya's normal licensed session and Python command port are available.
