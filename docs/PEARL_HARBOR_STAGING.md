# Pearl Harbor full-attack staging plan

The shot-tracking packet sets the order and duration of 104 shots across 12 sequences. The real-time cut runs about 19 minutes. The 06:00–10:30 HST labels identify historical reference points.

The [verified ISO](../out/pearl_harbor_verified.iso) contains the GoldSrc BSP, 104 camera rails, and 104 cast files. The exact-disc Dolphin Vulkan rerun completed every shot in production order and cleared the cast at the end. The slowest Dolphin host shot averaged 38.33 FPS. Physical GameCube timing remains unverified.

The [Wheeler concrete Maya scene](../out/ph_wheeler_runway_preview/ph_full_attack_wheeler_concrete_preview.ma) has all 104 shots and 19 resolved file textures. The complete viewport playblast awaits a graphical Maya connection. The [archival side-by-side](../playtests/reference_comparison/pearl_harbor_verified_iso_reference_comparison.mp4) shows the revised shoreline and silhouettes in Dolphin. Adjacent checkerboard pavement remains visible behind Wheeler's concrete runway, and the harbor ships retain simplified deck structures.

## Maya scene organization

Use one project scene with location sets grouped for quick camera cuts. Keep the distant carrier force as a compact insert set so the Oahu locations do not inherit impossible scale. Build reusable low-detail harbor geometry and change the shot camera, sky, fog, and staged models between sequence locations.

```text
PH_WORLD
  PH_SET_CARRIER_INSERT
  PH_SET_WARD_HARBOR_ENTRANCE
  PH_SET_OPANA_RADAR
  PH_SET_NORTH_SHORE
  PH_SET_FORD_ISLAND
  PH_SET_BATTLESHIP_ROW
  PH_SET_HICKAM_WHEELER_EWA_KANEOHE
  PH_SET_NAVY_YARD_DRYDOCKS
PH_LOCATIONS
PH_CAMERAS
PH_ACTORS
PH_PROPS
PH_EVENTS
```

Keep the Oahu staging north-up and preserve harbor sightlines. GoldSrc map limits make a full geographic scale impractical; use readable, camera-facing set blocks with off-scale carrier inserts between hard cuts. World brushes should be convex and simple. Use static silhouettes for distant set dressing and reserve moving entities for foreground actions.

## Sequence staging map

| Sequence | Scene set | Important staging |
|---|---|---|
| SQ01 | Carrier insert | Flight deck, launch signal, small formation against open-water sky |
| SQ02 | Harbor entrance | USS Ward, submarine silhouette, water impacts |
| SQ03 | Opana radar | Radar station, scopes, operators |
| SQ04 | Ford Island / airfields / Battleship Row | First sightings and routine morning activity |
| SQ05–SQ06 | Battleship Row | Torpedo approaches; Oklahoma and Arizona event beats |
| SQ07 | Hickam / Wheeler / Ewa / Kaneohe | Airfield damage and local defense, staged as separate views |
| SQ08 | Harbor / ship interiors / rescue | Damage-control teams and rescue craft |
| SQ09 | Oahu approach / harbor | Second-wave aircraft and antiaircraft response |
| SQ10 | Channel / Navy Yard | Nevada movement, dry docks, nearby damage |
| SQ11 | Harbor / airfields / withdrawal | Final passes and departing aircraft |
| SQ12 | Harbor aftermath | Ship silhouettes, rescue response, restrained epilogue |

The source plan includes detailed camera/lens/action descriptions. Treat them as camera and blocking references, then simplify them for the GoldSrc view and entity budget. Do not use the supplied scenic descriptions as captions. Source sound/dialogue cues are references only; do not add generated music.

## Sky and lighting

`assets/pearl_harbor/source_art/kloppenheim_06_puresky_1k.exr` is the sky source. `tools/pearl_harbor/convert_hdr_skybox.py` writes six correctly oriented 512×512 GoldSrc TGA faces (`rt +X`, `bk +Y`, `lf -X`, `ft -Y`, `up +Z`, `dn -Z`) and records a GoldSrc ambient tint from the upper 42% of the panorama. The current sky-derived `_ambient` is `97 141 165 70`; the direct sunrise key is `light_environment._light` `255 235 205 180` at `angles 25 90 0`, aligned with the bright region in the rotated panorama. VHLT RAD bakes ambient and direct illumination into BSP lightmaps, giving the map sky-colored fill and directional dawn lighting without a runtime shader or per-pixel IBL cost. On GameCube the sky faces are packed as 128×128 CMPR; the Oahu texture itself remains a 256×256 GX texture.

Maya's `PH_Kloppenheim_IBL` Arnold skydome references the original EXR at intensity `0.35`; its parent is rotated `-28°` to match the cubemap projection. `tools/pearl_harbor/sync_sky_lighting_maya.py` reads the sky converter manifest, keeps the Arnold dome linked to its EXR source, and copies its sky-derived `_ambient` into `ph_sunlight`; it also adds `PH_Sunrise_Key` under `PH_LOOKDEV_LIGHTS` (a warm directional light aligned to the GoldSrc sun). Arnold uses the EXR as image-based environment illumination plus the directional key; GoldSrc uses the six-face sky, manifest-derived ambient, and RAD-baked directional lightmaps. The Maya viewport sphere only displays the sky panorama; actual Maya IBL is visible in Arnold renders. GoldSrc has no per-pixel IBL, so the equivalent lighting is baked into BSP lightmaps rather than adding runtime cost.

The Oahu vista is worldspawn brush geometry, not a brush entity, so BSP PVS can draw it from the moving rail camera. Its distant mesh uses a six-unit grid (62 triangular prisms) to stay under `MAX_PORTALS_ON_LEAF`; it remains a cinematic vista rather than an accurately traversable terrain surface.

Latest isolated candidate: `out/ph_full_attack_skyambient_sq01_reblock_20261124.iso` (SHA-256 `a638ecd562b0008130c32bff89326211b8f265c1c86c76e14edced8e149b4a92`). It was rebuilt from the current Maya-exported map with the Kloppenheim `skyname`, sky-derived `_ambient` and directional `_light_environment` baked by RAD, and the revised SQ01_SH002 85 mm camera rail. The ISO was inspected: it contains the same BSP and camera rail byte-for-byte, plus all six Kloppenheim sky faces packed as 128×128 CMPR. A 25-second isolated Dolphin capture is at `playtests/screenshots/20261124-053606-ph-kloppenheim-sq01-reblock/final.png`; it shows a bright sky and map geometry, but the OSReport log was empty, so this capture does not prove cinematic progression or performance. This candidate has not been validated on a physical GameCube.

## Maya-to-GoldSrc contracts

`data/pearl_harbor/shots.json` is the exporter manifest. Create one transform and camera per shot:

- `PHCAM_<shot-id>` with `ph_shot_id`, `ph_start_frame`, and `ph_end_frame`.
- `PH_ACTOR_*` roots with `ph_shot_id`, team/class, pose, sequence metadata, and keyed root motion.
- `PHFX_*` locators for supported timed explosion, water, dirt, smoke, and tracer effects.
- Static or animated prop sources under `PH_PROPS`, with GoldSrc model paths identified before export.

Run `tools/pearl_harbor/export_cinematic.py` through Maya MCP after the scene exists. It creates `.cam`/`.act` files under `film/cine/` and a shot-chain config. Camera paths use Maya target locators to calculate GoldSrc pitch and yaw, avoiding a Z-up/Y-up mismatch. It samples authored animation keys rather than dumping every frame. Split a camera move before it exceeds 64 keys; keep each actor at 16 or fewer pose/sequence keys in a shot. An edit/cut becomes a new camera rail.

## Runtime budgets and adaptation

The initial visible-cast target is 12 film actors per shot, with a parser ceiling of 64 actor records and an 8-edict reserve. Each actor carries priority 0–3 (background to foreground). The runtime spends available edicts on higher priorities first and hides lower-priority figures if a smoothed frame-time average exceeds the 30 fps budget; it restores them after sustained headroom. Shot clocks and event timing remain fixed. Reuse entities across cuts where safe. Never trade away the historical event order to preserve decorative motion.

The Dolphin guest reported a 64.5 ms startup average on SQ01_SH001, then settled to 21.9 ms and restored the lowest cast tier (about 46 frames per second by frame time). A separate diagnostic report measured 47.1 instantaneous FPS after warmup. These are Dolphin host-emulation measurements, not a physical GameCube benchmark. The runtime also sets `cine_fps 0` and `cine_capture 0`; playback is live and does not dump frames. `dod_bots 0` removes unrelated gameplay bots from the cinematic budget.

## Character and effects sprites

`tools/pearl_harbor/build_imposter_sprites.py` renders eight angled views from the retail DoD `models/player/us-inf/us-inf.mdl` soldier mesh and `models/mapmodels/by_boat_metal.mdl` rescue-launch mesh, then writes GoldSrc SPR v2 cards. Maya places these shot-scoped `film_imposter` cards alongside the cast; the rescue launch is staged in SQ08_SH003. Aircraft cards use separate priority tiers so the runtime can reduce them during slow frames.

`assets/pearl_harbor/source_art/` holds transparent 4×4 smoke and torpedo-splash atlases. `tools/pearl_harbor/build_photographic_fx.py` converts them to 16-frame, 64×96 animated SPR v2 assets; older compact eight-frame sprites remain available as runtime fallback. With `--film`, `scripts/build-lean-iso.sh` stages every `ph_*.spr` from the project asset directory into the isolated disc tree.

## Known gaps

- The saved Maya blockout, compiled BSP, and 104 camera/cast rails are present. Maya MCP sync reports 104 cameras, 268 actor roots, 9 train movers, 18 trigger relays, and 9 each of tailplane, fin, and canopy pieces. Nine movers export as GoldSrc `func_train` brush entities with 18 `path_corner` nodes. Each train waits for its matching shot command, shows through an `env_render` relay, then hides at its final corner.
- Opening staging now places the flight-deck crew at z=151, aims the engine insert at the aircraft nose, and omits actors from that engine-only cast. Actor roots at z=0 are raised to the named carrier, Ward, Opana, airfield, battleship, rescue, Navy Yard, or aftermath deck/ground height by the Maya exporter; the Maya builder uses the same stage table.
- The latest BSP was rebuilt from the Maya export with VHLT 3.4, full VIS, and extra radiosity. The ISO contains that BSP byte-for-byte, plus all 104 camera/cast files and the sequential 104-shot aliases. Startup is configured with `listenserver ph_full_attack`, `cine_fps 0`, and `cine_capture 0`; the build reports `dumpframes=0` and the config has no frame-dump command.
- A user-approved isolated Dolphin profile completed the full diagnostic shot chain: all 104 `CINE DONE` entries appeared in order, then `FILM CAST cleared`; no `Host_Error` or fatal runtime message appeared. The clean rebuilt ISO is now playing through the chain in the same profile. This is guest-playback proof under Dolphin, not a hardware GameCube benchmark.
- The current scene remains a graybox with simple, shot-specific proxy brush silhouettes and reused DoD textures. It needs finished art, materials, lighting polish, and choreography review before it can approach film quality.
- The carrier signal shot was reblocked outside the flight-deck edge and recentered on the crew signal position; a single-frame Maya Ubercam playblast is `playtests/screenshots/maya_ubercam_sq01_sh002_reblock.0390.jpg`. Its actors remain proxy markers. The runtime sky still looks washed out around the sunrise in the current emulator capture and needs visual tuning.
- The Maya map bridge writes GoldSrc `.map`; its live Xash3D reload route is unverified. `tools/pearl_harbor/attach_prop_brushes.py` post-processes the exported movers into convex GoldSrc brush submodels, including fuselage, wing, tailplane, fin, and canopy pieces.
- Retail DoD asset symlinks are available locally. The engine build used isolated `/tmp` source copies and did not modify the shared engine checkout.
- The new rescue boat entity and 128×64 eight-angle sprite are in the BSP/ISO. Focused Dolphin log `playtests/logs/2026-11-23-pearl-harbor-boat-dolphin.log` records the 10-second SQ08_SH003 pass at 54.6 emulated fps, with five imposters visible and no fatal runtime log. The current blockout still needs substantial art and visual staging work.
- Historical sources and fidelity labels are inherited from Tim's packet; source claims need review before final factual signoff.

### Latest full-route evidence — 2026-11-25

The non-diagnostic v1 ISO completed all 104 rails in order under Dolphin. All 104 cast files loaded, 266/266 actors were placed, and 464 timed effects were read. This is full-route load and completion evidence, not proof of the 30 FPS floor: shot-clock averages were 28.25 FPS in SQ06_SH005 and 25.81 FPS in SQ12_SH008, and five shots fell below 30 FPS by Dolphin host wall time. The full log, sequence captures, and detailed limits are in [the replay note](../playtests/notes/20261125-064856-pearl-harbor-v1-full-104.md). No per-frame pacing trace or physical GameCube measurement was captured. The screenshots still show graybox/reused materials and tight framings; visual staging and Maya-side review remain open.

The v19 adaptive-reflection candidate completed SQ06_SH005 and SQ12_SH008, but measured 29.33 and 21.59 FPS by Dolphin wall time, below the 30 FPS target. Its input was contaminated in the first shot. An input-free v20 ISO is packaged and verified with frame dumping off, but Dolphin could not launch it because Flatpak failed to export a BPF filter; no v20 scene screenshot or runtime result exists. See the [adaptive trial](../playtests/notes/20261125-074936-ph-v19-adaptive-two-shots-displayfix.md) and [v20 launch record](../playtests/notes/20261125-080322-ph-v20-adaptive-idle-retry.md).
