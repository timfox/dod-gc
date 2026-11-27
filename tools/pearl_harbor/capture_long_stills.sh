#!/usr/bin/env bash
# Capture a handful of window stills at known cinematic timestamps.
# usage: capture_long_stills.sh PLAYDIR
# Waits once for CINE START SQ01_SH001, then sleeps until each marker.
set -euo pipefail
PLAY=$(readlink -f "$1")
LOG="$PLAY/dolphin-stdout.log"
OUT="$PLAY/stills"
mkdir -p "$OUT"
export DISPLAY="${DISPLAY:-:0}"
export XAUTHORITY="${XAUTHORITY:-$HOME/.Xauthority}"

# cine seconds after SQ01_SH001, plus a short mid-shot offset so the rail is visible
MARKS=(
  "S3-SQ01_SH001:2"
  "S4-SQ03_SH001:240"
  "S5-SQ04_SH001:540"
  "S6-SQ06_SH001:1140"
  "S7-SQ07_SH001:1440"
  "S8-SQ09_SH001:1860"
  "SQ09_SH007:1948.571"
  "SQ12_SH010-end:2439"
)

# wait until first CINE START appears (max 3 minutes)
deadline=$((SECONDS + 180))
while [ "$SECONDS" -lt "$deadline" ]; do
  if grep -q 'CINE START SQ01_SH001' "$LOG" 2>/dev/null; then
    break
  fi
  sleep 2
done
if ! grep -q 'CINE START SQ01_SH001' "$LOG" 2>/dev/null; then
  echo "no CINE START SQ01_SH001 in $LOG" >> "$OUT/capture.log"
  exit 1
fi
start_epoch=$(date +%s)
# use wall clock now as first-frame time (log line just appeared, ~1-2s late)
echo "cine0_wall=$(date -Is) pid_wait=$$" >> "$OUT/capture.log"

window_id() {
  # Resolve our Dolphin window via _NET_WM_PID, falling back to the first xcb Dolphin window.
  local dpid
  dpid=$(pgrep -f "/dev/shm/ph-long-stage1/.*/dolphin-emu .*-u $PLAY/profile" | head -1 || true)
  python3 - "$dpid" << 'PY'
import sys, subprocess, re
want = sys.argv[1] if len(sys.argv) > 1 else ""
tree = subprocess.check_output(["xwininfo","-root","-tree"], text=True, errors="replace")
ids = re.findall(r'^\s+(0x[0-9a-f]+)\s+.*', tree, re.I|re.M)
hits=[]
for i in ids:
    try:
        props = subprocess.check_output(["xprop","-id",i,"WM_NAME","_NET_WM_PID","WM_CLASS"], text=True, errors="replace")
    except subprocess.CalledProcessError:
        continue
    if want and f"_NET_WM_PID(CARDINAL) = {want}" in props:
        print(i); sys.exit(0)
    if "dolphin" in props.lower() or "Dolphin" in props:
        hits.append(i)
if hits:
    print(hits[-1]); sys.exit(0)
sys.exit(2)
PY
}

grab() {
  local name=$1
  local dest="$OUT/${name}.png"
  local wid
  wid=$(window_id || true)
  if [ -z "${wid:-}" ]; then
    echo "$(date -Is) FAIL $name no-window" >> "$OUT/capture.log"
    return 0
  fi
  if import -silent -window "$wid" "$dest" 2>>"$OUT/capture.log"; then
    echo "$(date -Is) OK $name wid=$wid size=$(wc -c < "$dest")" >> "$OUT/capture.log"
  else
    # fallback: root crop later if needed
    echo "$(date -Is) FAIL $name import wid=$wid" >> "$OUT/capture.log"
  fi
}

# first still shortly after detection
grab "S3-SQ01_SH001"

for spec in "${MARKS[@]:1}"; do
  name=${spec%%:*}
  t=${spec##*:}
  # sleep until cine0 + t (start_epoch was set when we saw CINE START)
  now=$(date +%s)
  target=$(python3 -c "print(int($start_epoch + float($t)))")
  if [ "$now" -lt "$target" ]; then
    sleep $((target - now))
  fi
  grab "$name"
done
echo "$(date -Is) done" >> "$OUT/capture.log"
