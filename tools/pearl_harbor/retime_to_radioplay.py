#!/usr/bin/env python3
"""Re-time the exported 104-shot Pearl Harbor rails to the radio-play mix.

Picture spine: Episode 2 of the "Day of Infamy" radio play, segments 3-8
(launch at 12:00 through the second wave at 53:00 in the mix, about 41 min).
Each segment gets one or more production sequences. Within a segment every
shot is stretched by the same factor, then each cut is snapped to the start of
the nearest spoken line in the mix (so cuts land on narration changes), and
the last shot ends exactly where the segment's audio ends.

Outputs (default film-long/):
  cine/<shot>.cam / .act   re-timed rails (camera keys, actor keys and fx times scaled)
  film-ph_long.cfg         the shot chain; the first shot of each segment starts its audio
  audio/ph_e2s<N>.wav      the segment's audio, 32 kHz mono 16-bit PCM (streamed by the engine)
  timeline.csv / timeline.json
"""
from __future__ import annotations
import argparse, csv, json, math, os, re, subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parents[2]
MIXDIR = Path.home() / 'Music/PearlHarborDocumentary'

# segment -> (mix start s, mix end s, sequences, title)
SEGMENTS = [
    (3, 12 * 60, 16 * 60, ['SQ01'], 'Launch'),
    (4, 16 * 60, 21 * 60, ['SQ03', 'SQ02'], 'Opana Point and the harbor at dawn'),
    (5, 21 * 60, 31 * 60, ['SQ04', 'SQ05'], 'First wave: airfields and Battleship Row'),
    (6, 31 * 60, 36 * 60, ['SQ06'], 'Arizona'),
    (7, 36 * 60, 43 * 60, ['SQ07', 'SQ08'], 'People in the fire'),
    (8, 43 * 60, 53 * 60, ['SQ09', 'SQ10', 'SQ11', 'SQ12'], 'Second wave and Nevada'),
]
MAX_CAM_KEYS = 64
SNAP_FRACTION = 0.35
# A cut may move by up to SNAP_FRACTION of the shorter neighbouring shot.
# Motion cap: above this stretch, a two-key rail gets a return leg instead of a slow crawl.
# Duration itself is never shortened (the 41:00 mix would break); see PEARL_HARBOR_STAGES.md.
PUSH_PULL_STRETCH = 2.0
# Audio started while listenserver.cfg runs is dropped by the spawn-time sound reset (26 Nov capA/diag
# runs), so the chain opens on a short hold on the first shot's first frame; segment 3 audio and
# picture then start together when SQ01_SH001 begins, after the player has spawned.
PRIMER_S = 3.0
AIR_PASS_DISTANCE = 1000.0   # units in front of the camera where the formation crosses
AIR_PASS_LENGTH = 3200.0     # length of the pass across frame over the shot
AUDIO_RATE = 32000                      # segment beds: 32 kHz mono 16-bit PCM
SILENCE = 'media/ph_e2s_silence.wav'    # loop target after a bed ends (1 s of silence)
SEG_START = {seg: a for seg, a, b, *_ in SEGMENTS}
CAMERA_FIXES = {
    # SQ09_SH007: v29 capture showed the camera behind a ship wall; the first lift (26 Nov) still
    # framed a grey block. Now from the south of the deck crew and explosions (centre ~2010,-2190,90), so the
    # 115-unit grey block (x 2020-2140, y -2140..-2060) sits behind them; rays to the centre are clear.
    'SQ09_SH007': ['key 0.000 2030.0 -2545.0 255.0 25.00 93.00 0.00 42.0 linear',
                   'key 12.000 2000.0 -2490.0 240.0 27.00 90.00 0.00 42.0 smooth'],
}

# SQ09_SH007: three of the four source explosions sit inside the 115-unit grey block (x 2020-2140,
# y -2140..-2060, see above), so in the 26 Nov C38 capture only their light reached the wall. Move
# them onto the open deck between the crew and the camera, where the camera's centre ray lands.
FX_FIXES = {
    'SQ09_SH007': {(2046.0, -2176.0): (1990.0, -2262.0), (2116.0, -2090.0): (2005.0, -2205.0),
                   (2000.0, -2150.0): (1935.0, -2240.0), (1912.0, -2168.0): (1900.0, -2195.0)},
}

def fix_fx(sid, line):
    p = line.split()
    if len(p) >= 6 and p[0] == 'fx' and sid in FX_FIXES:
        to = FX_FIXES[sid].get((float(p[3]), float(p[4])))
        if to:
            p[3], p[4] = f'{to[0]:.1f}', f'{to[1]:.1f}'
            return ' '.join(p)
    return line

# Camera reframes from the 26 Nov full-run review (contact sheets H/K): crew filling the frame
# ("pull") and shots whose subject is off-frame or a speck ("aim"). The camera is re-aimed at the
# cast (actors at chest height, plus fx points) from the same side, looking down over the grey
# blocks around them (a 9 degree first pass sat behind them); static over the shot. SQ03_SH001
# (Opana crew inside the bunker block) cannot be reframed from outside and keeps its rail.
REFRAME = {          # shot: (mode, camera elevation above the cast in degrees)
    'SQ08_SH007': ('pull', 18.0), 'SQ09_SH001': ('pull', 18.0), 'SQ12_SH002': ('pull', 18.0),
    'SQ11_SH001': ('aim', 9.0), 'SQ11_SH004': ('aim', 9.0),
}
# Tried and left on their original rails (27 Nov captures, screenshots/M_*): SQ06_SH004 and SQ07_SH004/
# 008/009 land behind grey blocks from every side tried; SQ03_SH001's crew are inside the Opana block.

def reframe_keys(cam_lines, act_lines, mode, dur):
    mode, elev = mode
    keys = [list(map(float, l.split()[1:9])) for l in cam_lines if l.startswith('key ')]
    x, y, z, pit, yaw, roll, fov = keys[0][1:8]
    pts = []
    for i, l in enumerate(act_lines):
        p = l.split()
        if p[:1] == ['actor'] and i + 1 < len(act_lines) and act_lines[i + 1].startswith('key '):
            q = act_lines[i + 1].split(); pts.append((float(q[2]), float(q[3]), float(q[4]) + 40.0))
        elif p[:1] == ['fx'] and len(p) >= 6:
            pts.append((float(p[3]), float(p[4]), float(p[5])))
    if not pts:
        return None
    tx, ty, tz = (sum(v[k] for v in pts) / len(pts) for k in range(3))
    dx, dy = x - tx, y - ty
    d = math.hypot(dx, dy) or 1.0
    spread = max(120.0, max(math.hypot(v[0] - tx, v[1] - ty) for v in pts) * 2 + 80.0)
    fov = max(fov, 34.0 if mode == 'pull' else 30.0)
    want = spread / 0.4 / (2 * math.tan(math.radians(fov) / 2))     # cast spans ~40% of the width
    nd = min(max(want, 300.0), 3.0 * d) if mode == 'pull' else min(max(d, 300.0), max(want, 300.0))
    cx, cy = tx + dx / d * nd, ty + dy / d * nd
    cz = tz + nd * math.tan(math.radians(elev))
    nyaw = math.degrees(math.atan2(ty - cy, tx - cx))
    npit = math.degrees(math.atan2(cz - tz, nd))                    # positive pitch looks down
    return [f'key 0.000 {cx:.1f} {cy:.1f} {cz:.1f} {npit:.2f} {nyaw:.2f} 0.00 {fov:.1f} linear',
            f'key {dur:.3f} {cx:.1f} {cy:.1f} {cz:.1f} {npit:.2f} {nyaw:.2f} 0.00 {fov:.1f} smooth']

def read_shots(cine: Path):
    order = []
    for line in (HERE / 'film/film-ph_full_attack.cfg').read_text().splitlines():
        m = re.match(r'alias (SQ\d+_SH\d+) ', line)
        if m: order.append(m.group(1))
    shots = {}
    for sid in order:
        cam = (cine / f'{sid}.cam').read_text().splitlines()
        keys = [l for l in cam if l.startswith('key ')]
        dur = float(keys[-1].split()[1])
        shots[sid] = dict(id=sid, seq=sid[:4], dur=dur, cam=cam, act=[fix_fx(sid, l) for l in (cine / f'{sid}.act').read_text().splitlines()])
    return order, shots

def speech_starts(cue_sheet: Path):
    out = []
    with cue_sheet.open() as f:
        for r in csv.DictReader(f):
            if r['layer'] in ('narration', 'voice'):
                out.append(float(r['start_s']))
    return sorted(out)

def scale_line(line: str, k: float) -> str:
    p = line.split()
    if p and p[0] in ('key', 'fx'):
        p[1] = f'{float(p[1]) * k:.3f}'
        return ' '.join(p)
    return line

def plan(order, shots, starts):
    rows = []
    for seg, a, b, seqs, title in SEGMENTS:
        ids = [s for q in seqs for s in order if shots[s]['seq'] == q]
        src = sum(shots[s]['dur'] for s in ids)
        k = (b - a) / src
        # proportional cut points, then snap to the nearest spoken-line start
        t = a; cuts = [a]
        for s in ids[:-1]:
            t += shots[s]['dur'] * k; cuts.append(t)
        cuts.append(b)
        snapped = [a]
        for i in range(1, len(cuts) - 1):
            lim = SNAP_FRACTION * min(cuts[i] - cuts[i - 1], cuts[i + 1] - cuts[i])
            cand = [x for x in starts if abs(x - cuts[i]) <= lim and x - 0.25 > snapped[-1] + 2.0]
            c = min(cand, key=lambda x: abs(x - cuts[i])) - 0.25 if cand else cuts[i]
            snapped.append(max(c, snapped[-1] + 2.0))
        snapped.append(b)
        for i, s in enumerate(ids):
            d = snapped[i + 1] - snapped[i]
            rows.append(dict(segment=seg, segment_title=title, shot=s, mix_start=round(snapped[i], 3),
                             duration=round(d, 3), source_duration=shots[s]['dur'],
                             stretch=round(d / shots[s]['dur'], 3), first_in_segment=(i == 0)))
    return rows

def write(rows, shots, out: Path, mix_wav: Path, audio: bool):
    cine = out / 'cine'; cine.mkdir(parents=True, exist_ok=True)
    for r in rows:
        sh = shots[r['shot']]; k = r['duration'] / sh['dur']
        cam = list(sh['cam'])
        if r['shot'] in CAMERA_FIXES:
            cam = [l for l in cam if not l.startswith('key ')] + CAMERA_FIXES[r['shot']]
            r['note'] = 'camera lifted over ship wall'
        if r['shot'] in REFRAME:
            nk = reframe_keys(cam, sh['act'], REFRAME[r['shot']], sh['dur'])
            if nk:
                cam = [l for l in cam if not l.startswith('key ')] + nk
                r['note'] = (r.get('note', '') + ' reframed ' + REFRAME[r['shot']][0]).strip()
        cam = [scale_line(l, k) for l in cam]
        keyi = [i for i, l in enumerate(cam) if l.startswith('key ')]
        if len(keyi) == 2 and k > PUSH_PULL_STRETCH:
            # A long hold on a short two-key move: push to the end pose at 55% of the
            # shot, then ease 60% of the way back, so the frame keeps moving.
            k0, k1 = cam[keyi[0]].split(), cam[keyi[1]].split()
            ret = list(k1); ret[1] = f"{r['duration']:.3f}"
            for j in range(2, 9):
                a0, a1 = float(k0[j]), float(k1[j])
                if j == 6:  # yaw: shortest way round
                    a1 = a0 + ((a1 - a0 + 180) % 360 - 180)
                ret[j] = f'{a1 + 0.6 * (a0 - a1):.2f}'
            k1[1] = f"{r['duration'] * 0.55:.3f}"; k1[-1] = 'smooth'
            cam[keyi[1]] = ' '.join(k1); cam.insert(keyi[1] + 1, ' '.join(ret))
            r['note'] = (r.get('note', '') + ' push-pull rail').strip()
        nkeys = sum(l.startswith('key ') for l in cam)
        assert nkeys <= MAX_CAM_KEYS, r['shot']
        # make the last key land exactly on the new duration
        last = max(i for i, l in enumerate(cam) if l.startswith('key '))
        p = cam[last].split(); p[1] = f"{r['duration']:.3f}"; cam[last] = ' '.join(p)
        (cine / f"{r['shot']}.cam").write_text('\n'.join(cam) + '\n')
        (cine / f"{r['shot']}.act").write_text('\n'.join(scale_line(l, k) for l in sh['act']) + '\n')
    # flying aircraft passes: the v29 cards are static and 18 of 20 sit outside their camera's view,
    # so each formation now flies a pass across the camera's frame. The cards keep their relative
    # spacing; the existing film prop path moves them (velocity-facing, nose -x, so the 8-view card
    # turns with heading). build_long_iso.py names the entities PH_AIR_<shot>_<n>.
    cards = json.load(open(HERE / 'data/pearl_harbor/aircraft_cards_v29.json'))
    for r in rows:
        if r['shot'] not in cards: continue
        cam = [list(map(float, l.split()[1:9])) for l in (cine / f"{r['shot']}.cam").read_text().splitlines() if l.startswith('key ')]
        mid = r['duration'] / 2
        for a0, a1 in zip(cam, cam[1:]):
            if a0[0] <= mid <= a1[0]:
                f = (mid - a0[0]) / max(1e-6, a1[0] - a0[0]); c = [a0[k] + (a1[k] - a0[k]) * f for k in range(8)]; break
        else: c = cam[-1]
        x, y, z, pit, yaw, fov = c[1], c[2], c[3], c[4], c[5], c[7]
        fw = (math.cos(math.radians(yaw)), math.sin(math.radians(yaw)))
        rt = (math.sin(math.radians(yaw)), -math.cos(math.radians(yaw)))
        # fit the pass to the lens: many shots are 20-30 degree telephotos, where a fixed 3200-unit pass
        # was in frame for ~2 s and 260 units up was above the top edge (26 Nov spot-check, C45)
        # telephotos push the pass back so a plane keeps about the same size on screen (at 1000 units a
        # 20-degree lens filled the frame with one 64 px card)
        D = max(AIR_PASS_DISTANCE, min(4000.0, 700.0 / math.tan(math.radians(fov) / 2)))
        half_w = D * math.tan(math.radians(fov) / 2); half_h = half_w * 0.75
        L = min(AIR_PASS_LENGTH, max(600.0, 2.6 * half_w))            # enter and leave frame over the shot
        sp = max(0.3, min(1.0, half_w / 700.0))                        # formation spread that fits the frame
        cx, cy = x + fw[0] * D, y + fw[1] * D
        cz = z - D * math.tan(math.radians(pit)) + 0.45 * half_h       # upper third of frame, clear of the horizon
        sign = 1 if (sum(map(ord, r['shot'])) % 2) else -1             # alternate direction
        pts = [cd['origin'] for cd in cards[r['shot']]]
        gx, gy, gz = (sum(p[k] for p in pts) / len(pts) for k in range(3))
        extra = []
        for i, p0 in enumerate(pts):
            ox, oy, oz = (p0[0] - gx) * sp, (p0[1] - gy) * sp, (p0[2] - gz) * sp
            # keep formation spacing in the pass frame (along = right axis, depth = forward axis)
            along = ox * rt[0] + oy * rt[1]; depth = ox * fw[0] + oy * fw[1]
            def at(u):
                k = sign * (u - 0.5) * L + along
                return (cx + rt[0] * k + fw[0] * depth * 0.6, cy + rt[1] * k + fw[1] * depth * 0.6, cz + oz)
            hd = math.degrees(math.atan2(rt[1] * sign, rt[0] * sign))
            s0, s1 = at(0.0), at(1.0)
            extra += [f"prop PH_AIR_{r['shot']}_{i} linear -x",
                      f"pkey 0.000 {s0[0]:.1f} {s0[1]:.1f} {s0[2]:.1f} {hd:.2f}",
                      f"pkey {r['duration']:.3f} {s1[0]:.1f} {s1[1]:.1f} {s1[2]:.1f} {hd:.2f}"]
        act = cine / f"{r['shot']}.act"
        act.write_text(act.read_text() + '\n'.join(extra) + '\n')
        r['note'] = (r.get('note', '') + ' aircraft pass').strip()
    # primer: hold the first shot's key 0 so the first segment's audio starts after spawn
    first = rows[0]['shot']
    k0 = next(l for l in (cine / f'{first}.cam').read_text().splitlines() if l.startswith('key ')).split()
    held = list(k0); held[1] = f'{PRIMER_S:.3f}'; k0[-1] = held[-1] = 'linear'
    (cine / 'PH_PRIMER.cam').write_text('cam 1\n# generated hold before the first shot (see PRIMER_S)\n' + ' '.join(k0) + '\n' + ' '.join(held) + '\n')
    # shot chain
    lines = ['// Pearl Harbor long cinematic: radio-play Episode 2 segments 3-8, generated by',
             '// tools/pearl_harbor/retime_to_radioplay.py. Each segment\'s first shot starts its audio.',
             'cine_fps 0', 'cine_hud 0', 'cine_viewmodel 0', 'cine_stamp 0', 'cine_capture 0', 'dod_bots 0']
    for i, r in enumerate(rows):
        nxt = rows[i + 1]['shot'] if i + 1 < len(rows) else r['shot']  # hold last aftermath frame; do not drop to spawn
        # Resync the segment's audio at every cut. Synchronous loads at shot starts (film_cast, disc
        # reads) stall the main loop longer than the 8192-sample raw stream buffer, and the stream
        # does not advance during a stall while the cine clock does (26 Nov calibration disc: 1 kHz
        # tone exact, 10 s beeps slipping 0.1-3 s at cuts). Seeking the WAV to the cut's own offset
        # (music <file> <loop> <bytepos>, bytes after the header) bounds the error to one shot.
        off = int(round((r['mix_start'] - SEG_START[r['segment']]) * AUDIO_RATE)) * 2
        bed = f"media/ph_e2s{r['segment']}.wav"
        music = f"music {bed} {SILENCE}; " if off <= 0 else f"music {bed} {SILENCE} {off}; "
        lines.append(f'alias {r["shot"]} "film_cast {r["shot"]}; {music}cine_onend {nxt}; cine_play {r["shot"]}"')
    lines.append(f'alias PH_START "film_cast {first}; cine_onend {first}; cine_play PH_PRIMER"')
    (out / 'film-ph_long.cfg').write_text('\n'.join(lines) + '\n')
    if audio:
        ad = out / 'audio'; ad.mkdir(exist_ok=True)
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', f'anullsrc=r={AUDIO_RATE}:cl=mono', '-t', '1',
                        '-c:a', 'pcm_s16le', str(ad / 'ph_e2s_silence.wav')], check=True)
        for seg, a, b, *_ in SEGMENTS:
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', str(a), '-t', str(b - a), '-i', str(mix_wav),
                            '-ac', '1', '-ar', '32000', '-c:a', 'pcm_s16le', '-af', 'afade=t=out:st=%f:d=0.4' % (b - a - 0.4),
                            str(ad / f'ph_e2s{seg}.wav')], check=True)
    with (out / 'timeline.csv').open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=['segment', 'segment_title', 'shot', 'mix_start', 'duration', 'source_duration', 'stretch', 'first_in_segment', 'note'])
        w.writeheader(); [w.writerow({**{'note': ''}, **r}) for r in rows]
    (out / 'timeline.json').write_text(json.dumps(rows, indent=1))

def reframe_only(cine: Path):
    """Apply REFRAME to the rails already in film-long/cine (no cue sheet needed)."""
    for sid, mode in REFRAME.items():  # mode is (mode, elevation)
        cam_p, act_p = cine / f'{sid}.cam', cine / f'{sid}.act'
        # start from the committed (pre-reframe) rail so reframes do not compound
        import subprocess
        base = subprocess.run(['git', 'show', f'HEAD:film-long/cine/{sid}.cam'], cwd=HERE,
                              capture_output=True, text=True).stdout
        cam = (base or cam_p.read_text()).splitlines(); act = act_p.read_text().splitlines()
        dur = max(float(l.split()[1]) for l in cam if l.startswith('key '))
        nk = reframe_keys(cam, act, mode, dur)
        if nk:
            cam_p.write_text('\n'.join([l for l in cam if not l.startswith('key ')] + nk) + '\n')
            print('reframed', sid, mode[0], nk[0])

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', type=Path, default=HERE / 'film-long')
    ap.add_argument('--mix', type=Path, default=MIXDIR / 'out/Episode2_radioplay.wav')
    ap.add_argument('--cues', type=Path, default=MIXDIR / 'out/Episode2_final_cue_sheet.csv')
    ap.add_argument('--no-audio', action='store_true')
    a = ap.parse_args()
    order, shots = read_shots(HERE / 'film/cine')
    rows = plan(order, shots, speech_starts(a.cues))
    write(rows, shots, a.out, a.mix, not a.no_audio)
    total = sum(r['duration'] for r in rows)
    print(f'{len(rows)} shots, {total / 60:.2f} min; stretch range {min(r["stretch"] for r in rows)}-{max(r["stretch"] for r in rows)}')
    for seg, a_, b, seqs, title in SEGMENTS:
        rs = [r for r in rows if r['segment'] == seg]
        print(f'  seg {seg} {title}: {len(rs)} shots {sum(r["duration"] for r in rs):.1f}s from {"+".join(seqs)}')

if __name__ == '__main__':
    main()
