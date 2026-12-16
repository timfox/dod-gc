#!/usr/bin/env bash
# Boot an ISO in Dolphin on a private virtual display (no desktop session or GPU needed) and save one
# full-resolution screenshot after a delay. --clip also records the game picture to an H.264 MP4
# (15 s unless --clip-secs says otherwise), starting right after the screenshot.
#   scripts/xvfb-shot.sh [--wait SEC] [--out FILE.png] [--clip FILE.mp4] [--clip-secs SEC] [--user DIR] [ISO]
set -euo pipefail
WAIT=150; OUT=xvfb-shot.png; USERDIR=""; ISO=""; CLIP=""; CLIPSECS=15
while [[ $# -gt 0 ]]; do
	case "$1" in
		--wait) WAIT="$2"; shift ;;
		--out) OUT="$(readlink -m "$2")"; shift ;;
		--clip) CLIP="$(readlink -m "$2")"; shift ;;
		--clip-secs) CLIPSECS="$2"; shift ;;
		--user) USERDIR="$(readlink -m "$2")"; shift ;;
		*) ISO="$(readlink -f "$1")" ;;
	esac
	shift
done
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
ISO="${ISO:-$ROOT/out/dodgc.iso}"
[[ -f "$ISO" ]] || { echo "error: ISO not found: $ISO" >&2; exit 1; }
[[ -n "$USERDIR" ]] || USERDIR="$(mktemp -d)"
mkdir -p "$USERDIR/Logs" "$USERDIR/Config"
cat > "$USERDIR/Config/Logger.ini" <<'INI'
[Logs]
BOOT = True
CORE = True
OSREPORT = True
OSREPORT_HLE = True
[Options]
Verbosity = 4
WriteToConsole = True
WriteToFile = True
WriteToWindow = False
INI
# no first-run analytics prompt and no modal warning boxes: either one covers the game in the screenshot
# (warnings such as "Invalid read" still go to the log)
printf '[Analytics]\nEnabled = False\nPermissionAsked = True\n[Interface]\nUsePanicHandlers = False\nConfirmStop = False\n' > "$USERDIR/Config/Dolphin.ini"
# frame dumping stays off
printf '[Settings]\nBackend = OGL\nDumpFrames = False\nDumpTextures = False\n' > "$USERDIR/Config/GFX.ini"
export ISO USERDIR OUT WAIT ROOT CLIP CLIPSECS
xvfb-run -a -s "-screen 0 1280x960x24" bash -c '
	flatpak run --filesystem="$ROOT" --filesystem="$USERDIR" org.DolphinEmu.dolphin-emu -u "$USERDIR" -e "$ISO" >"$USERDIR/stdout.log" 2>&1 &
	P=$!
	sleep "$WAIT"; import -window root "$OUT"
	if [[ -n "$CLIP" ]]; then
		ffmpeg -nostdin -loglevel error -y -f x11grab -framerate 30 -video_size 640x480 -i "$DISPLAY+0,0" \
			-t "$CLIPSECS" -c:v libx264 -crf 23 -pix_fmt yuv420p "$CLIP" || echo "warning: clip not recorded" >&2
	fi
	kill $P 2>/dev/null; sleep 2; pkill -f "dolphin-emu -u $USERDIR" 2>/dev/null || true'
echo "screenshot: $OUT   log: $USERDIR/stdout.log"
