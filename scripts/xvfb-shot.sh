#!/usr/bin/env bash
# Boot an ISO in Dolphin on a private virtual display (no desktop session or GPU needed) and save one
# full-resolution screenshot after a delay. --clip also records the game picture to an H.264 MP4
# (15 s unless --clip-secs says otherwise), starting right after the screenshot.
# --pad presses controller buttons after the screenshot, to drive menus: a comma list of BUTTON:SEC
# (A B X Y Z L R START D_UP D_DOWN D_LEFT D_RIGHT, or WAIT to press nothing; L and R click the triggers); after each press it waits SEC
# seconds and saves OUT-01.png, OUT-02.png, ... With --clip the recording runs while the buttons are pressed.
# BUTTON/HOLD:SEC holds the button HOLD seconds instead of 0.4, for runs where the emulator is well under full speed.
# A step @REGEX#N:SEC presses nothing until REGEX has matched N lines of the Dolphin log (up to 5 min), then
# waits SEC: use it for boots and map loads, whose length varies with the host. No spaces or commas in REGEX.
#   scripts/xvfb-shot.sh [--wait SEC] [--out FILE.png] [--pad A:5,D_DOWN:2] [--clip FILE.mp4] [--clip-secs SEC] [--user DIR] [ISO]
set -euo pipefail
WAIT=150; OUT=xvfb-shot.png; USERDIR=""; ISO=""; CLIP=""; CLIPSECS=15; PAD=""
while [[ $# -gt 0 ]]; do
	case "$1" in
		--wait) WAIT="$2"; shift ;;
		--out) OUT="$(readlink -m "$2")"; shift ;;
		--pad) PAD="$2"; shift ;;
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
if [[ -n "$PAD" ]]; then
	printf '[Core]\nSIDevice0 = 6\n[Input]\nBackgroundInput = True\n' >> "$USERDIR/Config/Dolphin.ini"
	mkdir -p "$USERDIR/Pipes"; rm -f "$USERDIR/Pipes/gcpad"; mkfifo "$USERDIR/Pipes/gcpad"
	{
		printf '[GCPad1]\nDevice = Pipe/0/gcpad\n'
		for b in A B X Y Z; do printf 'Buttons/%s = `Button %s`\n' "$b" "$b"; done
		printf 'Buttons/Start = `Button START`\n'
		for t in L R; do printf 'Triggers/%s = `Button %s`\n' "$t" "$t"; done
		for d in Up:UP Down:DOWN Left:LEFT Right:RIGHT; do printf 'D-Pad/%s = `Button D_%s`\n' "${d%:*}" "${d#*:}"; done
	} > "$USERDIR/Config/GCPadNew.ini"
fi
# frame dumping stays off
printf '[Settings]\nBackend = OGL\nDumpFrames = False\nDumpTextures = False\n' > "$USERDIR/Config/GFX.ini"
export ISO USERDIR OUT WAIT ROOT CLIP CLIPSECS PAD
xvfb-run -a -s "-screen 0 1280x960x24" bash -c '
	# opened read-write so neither side blocks waiting for the other
	[[ -z "$PAD" ]] || exec 3<>"$USERDIR/Pipes/gcpad"
	flatpak run --filesystem="$ROOT" --filesystem="$USERDIR" org.DolphinEmu.dolphin-emu -u "$USERDIR" -e "$ISO" >"$USERDIR/stdout.log" 2>&1 &
	P=$!
	sleep "$WAIT"; import -window root "$OUT"
	C=""
	if [[ -n "$CLIP" ]]; then
		ffmpeg -nostdin -loglevel error -y -f x11grab -framerate 30 -video_size 640x480 -i "$DISPLAY+0,0" \
			-t "$CLIPSECS" -c:v libx264 -crf 23 -pix_fmt yuv420p "$CLIP" & C=$!
	fi
	i=0
	set -f
	for step in ${PAD//,/ }; do
		b="${step%:*}"; i=$((i+1))
		if [[ "$b" == @* ]]; then
			re="${b#@}"; n="${re##*#}"; re="${re%#*}"
			for ((t = 0; t < 300; t++)); do
				(( $(grep -acE -e "$re" "$USERDIR/Logs/dolphin.log" 2>/dev/null || true) >= n )) && break
				sleep 1
			done
			(( t < 300 )) || echo "warning: $b not seen in 300 s" >>"$USERDIR/stdout.log"
		elif [[ "$b" != WAIT ]]; then
				h=0.4; [[ "$b" != */* ]] || { h="${b#*/}"; b="${b%/*}"; }
				echo "PRESS $b" >&3; sleep "$h"; echo "RELEASE $b" >&3
			fi
		sleep "${step#*:}"; import -window root "${OUT%.png}-$(printf %02d $i).png"
	done
	[[ -z "$C" ]] || wait $C || echo "warning: clip not recorded" >&2
	kill $P 2>/dev/null; sleep 2; pkill -f "dolphin-emu -u $USERDIR" 2>/dev/null || true'
echo "screenshot: $OUT   log: $USERDIR/stdout.log"
