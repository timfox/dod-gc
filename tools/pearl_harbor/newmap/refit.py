"""Per-shot refit of rails, casts and fx from the v29 film map onto the chart frame (Harbor fleet map).

For each shot: find its subject (the landmark nearest the point the camera looks at), express
everything relative to that landmark in the v29 frame, scale by the metres ratio (chart 3 units
per pixel against v29's 5.46 units per metre; ~0.55), rotate by the subject's heading difference
(Battleship Row runs +x in v29 and about 40 deg in the chart) and re-anchor on the landmark's
charted position. Heights above the water scale the same way, with a floor.
See claude-cinematic-notes/map_transform_v29_to_chart.md.

usage: refit.py SRC_FILM DST_FILM SHOT [SHOT ...]   (copies SRC_FILM to DST_FILM first if missing)
"""
from __future__ import annotations

import math
import shutil
import sys
from pathlib import Path

SCALE = 3.0 / 5.46
ROW_DEG = math.degrees(math.atan2(588 - (-84), 1536 - 732))     # California -> Nevada in the chart

# landmark: (v29 xy, chart xy, heading change deg)
LANDMARKS = {
    'Arizona': ((-700.0, -1050.0), (1365.0, 435.0), ROW_DEG),
    'Oklahoma': ((0.0, -1050.0), (1050.0, 90.0), ROW_DEG),
    'West Virginia': ((690.0, -1050.0), (1242.0, 240.0), ROW_DEG),
    'California': ((1380.0, -1050.0), (732.0, -84.0), ROW_DEG),
    'Nevada': ((2000.0, -2130.0), (1536.0, 588.0), ROW_DEG),
    'Ford Island': ((0.0, -120.0), (501.0, 321.0), ROW_DEG),
}
Z_FLOOR = 40.0


def aim_point(cam_key):
    t, x, y, z, pitch, yaw = cam_key[:6]
    if pitch > 1.0:                       # looks down: where the view meets the water
        d = (z - 20.0) / math.tan(math.radians(pitch))
    else:
        d = 1500.0
    d = max(300.0, min(d, 4000.0))
    return (x + math.cos(math.radians(yaw)) * d, y + math.sin(math.radians(yaw)) * d)


def subject(cam_keys):
    ax, ay = aim_point(cam_keys[len(cam_keys) // 2])
    return min(LANDMARKS, key=lambda n: math.dist((ax, ay), LANDMARKS[n][0]))


def make_map(name):
    (vx, vy), (cx, cy), rot = LANDMARKS[name]
    c, s = math.cos(math.radians(rot)), math.sin(math.radians(rot))

    def xy(x, y):
        dx, dy = (x - vx) * SCALE, (y - vy) * SCALE
        return cx + c * dx - s * dy, cy + s * dx + c * dy

    def z(v):
        return max(Z_FLOOR, v * SCALE) if v > 0 else v * SCALE
    return xy, z, rot


def refit_shot(src: Path, dst: Path, shot: str):
    cam_lines = (src / f'{shot}.cam').read_text().splitlines()
    keys = [list(map(float, l.split()[1:9])) for l in cam_lines if l.startswith('key ')]
    name = subject(keys)
    xy, zf, rot = make_map(name)
    out = []
    for l in cam_lines:
        w = l.split()
        if w and w[0] == 'key':
            x, y = xy(float(w[2]), float(w[3]))
            w[2], w[3], w[4] = '%.1f' % x, '%.1f' % y, '%.1f' % zf(float(w[4]))
            w[6] = '%.2f' % (float(w[6]) + rot)
            l = ' '.join(w)
        out.append(l)
    (dst / f'{shot}.cam').write_text('\n'.join(out) + '\n')
    out = []
    for l in (src / f'{shot}.act').read_text().splitlines():
        w = l.split()
        if w and w[0] in ('key', 'pkey'):
            x, y = xy(float(w[2]), float(w[3]))
            w[2], w[3], w[4] = '%.1f' % x, '%.1f' % y, '%.1f' % zf(float(w[4]))
            if w[0] == 'key' and w[5] != '-':
                w[5] = '%.1f' % (float(w[5]) + rot)
            l = ' '.join(w)
        elif w and w[0] == 'fx':
            x, y = xy(float(w[3]), float(w[4]))
            w[3], w[4], w[5] = '%.1f' % x, '%.1f' % y, '%.1f' % zf(float(w[5]))
            if w[2] == 'tracer':
                x2, y2 = xy(float(w[6]), float(w[7]))
                w[6], w[7], w[8] = '%.1f' % x2, '%.1f' % y2, '%.1f' % zf(float(w[8]))
            elif len(w) > 6:
                w[6] = '%.2f' % (float(w[6]) * max(0.6, SCALE))     # effect size follows the scale
            l = ' '.join(w)
        out.append(l)
    (dst / f'{shot}.act').write_text('\n'.join(out) + '\n')
    return name


def main():
    src_film, dst_film = Path(sys.argv[1]), Path(sys.argv[2])
    if not dst_film.exists():
        shutil.copytree(src_film, dst_film, symlinks=True)
    for shot in sys.argv[3:]:
        print(shot, '->', refit_shot(src_film / 'cine', dst_film / 'cine', shot))


if __name__ == '__main__':
    main()
