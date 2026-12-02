# Day 1 genuine blockers

Updated: 2026-12-01 America/Los_Angeles

1. **Cine `.cam` heap load (critical for full capture)**  
   Capture dies at SQ10_SH101 with `cine: no cine/SQ10_SH101.cam` despite the file on disc — `FS_LoadFile` fails at ~18 KB free heap.  
   Mitigation authored: `tools/pearl_harbor/engine-patches/0018-cine-cam-static-buffer-load.patch` (also applied in local `/home/tim/xash3d-gc-hl1/engine/client/cl_cine.c`).  
   Still blocked: GameCube DOL rebuild + ISO re-pack + re-capture of shots 92–113. Film DOL historically lived on tmpfs (`/dev/shm/ph-dols/`).

2. **Uncaptured tail of film-complete (~4:51)**  
   SQ10_SH101 through SQ12_SH010 (withdrawal/aftermath) missing until blocker 1 clears.

3. **Representation gaps (quality, not crash)**  
   Grey-box map, ship blocks, aircraft cards, infantry proxies; Ward has no visible sub; Oklahoma/Utah/Nevada motion thin; quiet diorama shots lack readouts.

4. **No narration / sparse beds**  
   Documentary Day 1 uses burned-in captions and title cards only — no VO talent/TTS pipeline on this machine today (`espeak`/`piper`/edge-tts unavailable).

5. **Publishing auth not exercised**  
   Shorts are exported only. No uploads or scheduled URLs invented. Social slots prepared for LA 08:30 / 13:00 / 20:00 but not published.

6. **Engine git hygiene**  
   `/home/tim/xash3d-gc-hl1` reports submodule symlink error (`3rdparty/MultiEmulator`); patch applied as a file edit; committing that engine change to its own remote is a separate step from the film-repo PR.
