#!/usr/bin/env bash
# Unattended 41-minute playtest on a private Xvfb display. The GameCube render
# widget on DISPLAY :0 is closed after a few minutes (Dolphin -b then exits 0).
# llvmpipe holds ~60 fps at 584x480 for this title (measured 41s / 2461 frames
# in a 43s probe).
# usage: run_long_dolphin_xvfb.sh ISO OUTDIR [SECONDS]
set -euo pipefail
ISO=$(readlink -f "$1"); OUT=$(readlink -f "$2"); SECS=${3:-3000}
HERE=$(readlink -f "$(dirname "$0")")
DISP=
for d in 99 98 97 96; do
  if ! xdpyinfo -display ":$d" >/dev/null 2>&1; then
    DISP=":$d"
    break
  fi
done
if [ -z "$DISP" ]; then
  echo "no free Xvfb display in :96-99" >&2
  exit 1
fi
mkdir -p "$OUT"
Xvfb "$DISP" -screen 0 800x600x24 -nolisten tcp >"$OUT/xvfb.log" 2>&1 &
XPID=$!
cleanup() { kill "$XPID" 2>/dev/null || true; wait "$XPID" 2>/dev/null || true; }
trap cleanup EXIT
sleep 0.4
if ! kill -0 "$XPID" 2>/dev/null; then
  echo "Xvfb failed to start on $DISP" >&2
  cat "$OUT/xvfb.log" >&2 || true
  exit 1
fi
echo "xvfb display=$DISP pid=$XPID" >> "$OUT/wrapper.log"
export DISPLAY="$DISP" EGL_PLATFORM=x11 QT_QPA_PLATFORM=xcb LIBGL_ALWAYS_SOFTWARE=1
unset XAUTHORITY || true
unset WAYLAND_DISPLAY || true
"$HERE/run_long_dolphin.sh" "$ISO" "$OUT" "$SECS"
