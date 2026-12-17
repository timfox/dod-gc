#!/usr/bin/env bash
# Private build for claude/ph-gameplay. Never touches shared trees.
# usage: build.sh [dol|iso|all] [extra build-lean-iso args...]
set -euo pipefail
P=/dev/shm/phg
WT=/dev/shm/ph-gameplay-claude
STEP=${1:-all}; shift || true
export DEVKITPRO=/opt/devkitpro DEVKITPPC=/opt/devkitpro/devkitPPC TMPDIR=$P/tmp \
  DODGC_ENGINE=$P/engine DODGC_HLSDK=$P/hlsdk-portable DODGC_OUT=$P/out \
  XASH3D_GC_ISO_CACHE=$P/iso-cache \
  DODGC_CONTENT_DOD=/home/tim/snap/steam/common/.local/share/Steam/steamapps/common/Half-Life/dod \
  DODGC_CONTENT_VALVE=/home/tim/snap/steam/common/.local/share/Steam/steamapps/common/Half-Life/valve \
  XASH_GAMECUBE_BUILD_LOCK=$P/build.lock HLSDK_GAMECUBE_BRANCH=HEAD XASH_GAMECUBE_OGC_STACK=libogc \
  XASH_GC_OUT=OUT XASH_GC_WAF_OUT=OUT/waf DODGC_HLSDK_UNPINNED=1 \
  DODGC_JAPAN_FLAG="/home/tim/Desktop/dodpt-gc/social-media/Weathered Japanese Hinomaru Flag.png" \
  DODGC_JAPAN_PACK=/home/tim/Desktop/dodpt-gc/pearl-harbor/assets/pearl_harbor/source_art/dod_jp_skins/dod \
  DODGC_EXTRA_CONTENT=$P/content DODGC_EXTRA_CFG="${DODGC_EXTRA_CFG:-fullphysics}"
cd $WT
if [[ $STEP == dol || $STEP == all ]]; then
  # waf does not see the regenerated entity export table (outside the tree): recompile its includer
  rm -f $P/engine/OUT/waf/engine/platform/gamecube/dll_gamecube.c.2.o
  ( cd $P/hlsdk-portable && git stash push -u -q -m "phg rebuild $(date +%H%M%S)" || true )
  bash scripts/build-dodgc.sh --dol-only > $P/build-dol.log 2>&1 || { tail -40 $P/build-dol.log; exit 1; }
  # dll_gamecube.c includes the engine-local copy of the entity export table first: refresh it and relink
  GEN=$P/out/network-hlsdk/dod/dlls/gamecube_server_entity_exports.inc
  LOC=$P/engine/engine/platform/gamecube/gamecube_server_entity_exports.inc
  if ! cmp -s $GEN $LOC; then
    ( cd $P/hlsdk-portable && git stash push -u -q -m "phg relink $(date +%H%M%S)" || true )
    cp -f $GEN $LOC; rm -f $P/engine/OUT/waf/engine/platform/gamecube/dll_gamecube.c.2.o
    bash scripts/build-dodgc.sh --dol-only --skip-hlsdk >> $P/build-dol.log 2>&1 || { tail -40 $P/build-dol.log; exit 1; }
  fi
  echo "DOL ok: $(ls -la $P/out/dodgc.dol)"
fi
if [[ $STEP == iso || $STEP == all ]]; then
  bash scripts/build-lean-iso.sh --intro-only --skip-startup-vids --japan "$@" > $P/build-iso.log 2>&1 || { tail -40 $P/build-iso.log; exit 1; }
  echo "ISO ok: $(ls -la $P/out/dodgc.iso)"
fi
