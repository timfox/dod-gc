#!/usr/bin/env bash
# usage: capture.sh TAG SECONDS  -> /dev/shm/phg/runs/TAG (shots every PERIOD s, guest log)
TAG=$1; SECS=${2:-240}
OUT=/dev/shm/phg/runs/$TAG; rm -rf "$OUT"; mkdir -p "$OUT"
cp /dev/shm/phg/out/dodgc.iso "$OUT/disc.iso"
DOLPHIN=${DOLPHIN:-$(ls -d /run/media/tim/{Expansion1,Expansion,Stream}/xash3d-gc/3rdparty/dolphin/build/Binaries/dolphin-emu 2>/dev/null | head -1)} DISP=${DISP:-:93} PERIOD=${PERIOD:-5} \
  bash /home/tim/Desktop/dodpt-gc/claude-cinematic-notes/tools/xvfb_capture.sh "$OUT/disc.iso" "$OUT" "$SECS" 3 > "$OUT/capture.out" 2>&1
rm -f "$OUT/disc.iso"
L="$OUT/dolphin.log"
grep -a "AIRRAID\|DoD heap\|heap_free\|Host_Error\|fps" "$L" | cut -c1-220 | tail -60 > "$OUT/digest.txt"
echo "shots: $(ls $OUT/shots | wc -l); kills: $(grep -ac 'AIRRAID KILL' $L); runs: $(grep -ac 'AIRRAID RUN' $L); strafe hits: $(grep -ac 'STRAFE HIT' $L)"
