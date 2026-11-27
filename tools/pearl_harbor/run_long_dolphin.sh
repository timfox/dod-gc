#!/usr/bin/env bash
# Play the long cinematic ISO in a private Dolphin profile, with Dolphin's own frame dump
# (H.264) and DSP audio dump as evidence, then summarise the shot log.
# usage: run_long_dolphin.sh ISO OUTDIR [SECONDS]
set -euo pipefail
ISO=$(readlink -f "$1"); OUT=$(readlink -f "$2"); SECS=${3:-2600}
DOLPHIN=${DOLPHIN:-/run/media/tim/Expansion/xash3d-gc/3rdparty/dolphin/build/Binaries/dolphin-emu}
U="$OUT/profile"; mkdir -p "$U/Config" "$OUT"
cat > "$U/Config/Dolphin.ini" <<EOF
[Core]
CPUCore = 1
CPUThread = True
DSPHLE = True
FastDiscSpeed = True
MMU = True
AccurateCPUCache = True
SIDevice0 = 6
SlotB = 12
SerialPort1 = 12
[DSP]
Muted = False
Volume = 100
DumpAudio = True
[Movie]
DumpFrames = True
DumpFramesSilent = True
[Interface]
ConfirmStop = False
UsePanicHandlers = False
EOF
cat > "$U/Config/GFX.ini" <<'EOF'
[Settings]
Backend = OGL
ShowFPS = False
DumpCodec = libx264
DumpFormat = mp4
BitrateKbps = 1200
InternalResolutionFrameDumps = False
EOF
cat > "$U/Config/Logger.ini" <<'EOF'
[Logs]
BOOT = True
OSREPORT = True
OSREPORT_HLE = True
VIDEO = True
FRAMEDUMP = True
[Options]
Verbosity = 4
WriteToConsole = True
WriteToFile = True
WriteToWindow = False
EOF
export EGL_PLATFORM=x11 QT_QPA_PLATFORM=xcb; unset WAYLAND_DISPLAY; export DISPLAY=${DISPLAY:-:0}
echo "start $(date -Is) iso=$ISO timeout=$SECS" > "$OUT/run.txt"
set +e
timeout --signal=INT "$SECS" "$DOLPHIN" -u "$U" -b -e "$ISO" > "$OUT/dolphin-stdout.log" 2>&1
ec=$?
set -e
echo "end $(date -Is) dolphin_exit=$ec" >> "$OUT/run.txt"
cp -f "$U/Logs/dolphin.log" "$OUT/dolphin.log" 2>/dev/null || true
find "$U/Dump" -type f -printf '%s %p\n' >> "$OUT/run.txt" 2>/dev/null || true
