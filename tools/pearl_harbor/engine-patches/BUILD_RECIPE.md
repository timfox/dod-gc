# Rebuilding the v28 Pearl Harbor film DOL (byte-identical)

Verified 26 Nov 2026, 17:1x PT. My rebuild of `dodgc.dol` has SHA-256 `9e24e9fc9241acf2fe45c28adfc5bc0412eecad8ca74d76674848081a993910b` and 7,686,080 bytes. That matches `pearl-harbor/out/ph_engine_vista_dod_build/v25/dodgc-v28-period16-adaptive.dol` exactly: `cmp` finds 0 differing bytes. It is the DOL inside the v29 full-104 ISO and inside the long-cut discs.

## How the recipe was found
- I searched for DOL/ELF files built between 10:40 and 11:25 on 26 Nov. `/tmp/ph-v26-20261126/engine/OUT_PROFILE_V27/bin/dodgc.dol` (11:18) has the v28 hash. Codex's build tree for v26–v28 is `/tmp/ph-v26-20261126/engine`.
- `build-period16.log` in that folder shows the engine build used the prebuilt HLSDK game archive `/tmp/ph-v23-20261126/archive` (dod server and client, `libhl_gamecube_ppc.a` plus generated export `.inc` files).
- My first rebuild had the same size but 2.8 M differing bytes. A symbol diff showed only the pmove arrays differed. Comparing the two waf config caches showed Codex built with `GC_PM_MAX_PHYSENTS=256` and `GC_PM_MAX_MOVEENTS=32`, set through environment variables. With those set, the output is byte-identical.

## Source state (snapshot)
- Engine: xash3d-gc commit `256fea6795` plus five modified files:
  - `common/r_studioint.h`
  - `engine/client/cl_cine.c`
  - `engine/client/dll_int/cl_game.c`
  - `engine/platform/gamecube/in_gamecube.c`
  - `ref/gx/r_gx_world.c`
- Engine: three untracked generated files, `engine/platform/gamecube/gamecube_{client,server,server_entity}_exports.inc`.
- The full diff is in `~/Desktop/dodpt-gc/claude-cinematic-build/engine-v28.diff` (387 lines).
- All source mtimes are at or before 11:17:50, before the 11:18 build.
- Game code: `/tmp/ph-v23-20261126/archive` (dod and valve `dlls`, plus `lib`), copied as-is.
- Checksums of every snapshot file: `~/Desktop/dodpt-gc/claude-cinematic-build/SNAPSHOT.sha256` (6,920 files).
- Copies:
  - `/dev/shm/claude-cinematic-build/{engine,hlsdk-archive}`
  - working build copy at `/tmp/ph-c26-20261126/engine` and `/tmp/ph-c23-20261126/archive`. The paths are kept the same length as Codex's, though that turned out not to matter.
- Both are on tmpfs, because the main SSD has about 1 GB free. They are lost on reboot. Re-copy from Codex's `/tmp/ph-v26-20261126` and `/tmp/ph-v23-20261126` while those exist, and check against `SNAPSHOT.sha256`.

## Build command

```bash
cd /tmp/ph-c26-20261126/engine
export DEVKITPRO=/opt/devkitpro DEVKITPPC=/opt/devkitpro/devkitPPC TMPDIR=/dev/shm \
  XASH_GC_OUT=OUT_PROFILE_C27 XASH_GC_WAF_OUT=OUT_PROFILE_C27/waf \
  HLSDK_GAMECUBE_DESTDIR=/tmp/ph-c23-20261126/archive XASH_GAMECUBE_GAME_PROFILE=dod \
  XASH_GAMECUBE_BUILD_LOCK=/tmp/ph-c26-20261126/build.lock \
  XASH_GC_PM_MAX_PHYSENTS=256 XASH_GC_PM_MAX_MOVEENTS=32
bash scripts/build-gamecube.sh      # about 2.5 min; output OUT_PROFILE_C27/bin/dodgc.dol
```

`XASH_GAMECUBE_LINK_BBA=1` is set automatically for the dod profile. The game DLL is not rebuilt: it is the prebuilt archive. Engine-side changes, such as entity packing, therefore need only this engine build. Game-code changes, such as `src/dod_film*.cpp`, would also need the HLSDK archive rebuilt from the pearl-harbor `src/` of that day, which is not part of this recipe.

## Packaging
`pearl-harbor-long-claude/tools/pearl_harbor/build_long_iso.py` extracts the DOL from the base ISO. To package a different DOL, point it at that file (a `--dol` option is to be added on the private branch).
