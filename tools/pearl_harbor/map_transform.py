"""Landmark transform from the v29 film map frame to the chart frame (chart_surface_oahu_fit_20 and
its descendants: Codex's Harbor fleet build and the fire-hotspot reference bay).

Chart frame: chart pixel (x, y) -> world ((x - 2100) * 3, (1060 - y) * 3) (pearl-harbor
tools/pearl_harbor/align_fire_hotspots.py world()); ship pixels from build_reference_bay.py.
v29 frame: pearl-harbor tools/pearl_harbor/build_full_attack_scene.py ZONES and the ship boxes.

The v29 map is a schematic, not a chart: Battleship Row is one straight line south of a box-shaped
Ford Island, and the Nevada sits in a dry dock. So one similarity transform (scale, rotation,
offset) cannot fit every landmark; the residuals say how far each rail's subject moves. Run:
  python3 map_transform.py   -> prints the fit and the residuals, writes map_transform.json
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np


def chart_world(x, y):
    return ((x - 2100) * 3.0, (1060 - y) * 3.0)


FORD_CSV = Path.home() / 'Desktop/dodpt-gc/pearl-harbor/data/pearl_harbor/ford_shoreline_chart.csv'


def ford_centre():
    pts = []
    for l in FORD_CSV.read_text().splitlines()[1:]:
        y, w, e = map(float, l.split(','))
        pts.append(((w + e) / 2, y))
    x = sum(p[0] for p in pts) / len(pts)
    y = sum(p[1] for p in pts) / len(pts)
    return chart_world(x, y)


# name: (v29 xy, chart xy)  -- v29 ships at battleship_row (0, -1050) + x offsets
LANDMARKS = {
    'Ford Island (centre)': ((0.0, -120.0), None),
    'Arizona': ((-700.0, -1050.0), chart_world(2555, 915)),
    'Oklahoma': ((0.0, -1050.0), chart_world(2450, 1030)),
    'West Virginia': ((690.0, -1050.0), chart_world(2514, 980)),
    'California': ((1380.0, -1050.0), chart_world(2344, 1088)),
    'Nevada': ((2000.0, -2130.0), chart_world(2612, 864)),
    'Dry Dock No. 1': ((2000.0, -2150.0), chart_world(2330, 1350)),
}


def fit(pairs):
    """Least-squares similarity: chart = s R v + t."""
    A, b = [], []
    for (vx, vy), (cx, cy) in pairs:
        A.append([vx, -vy, 1, 0]); b.append(cx)
        A.append([vy, vx, 0, 1]); b.append(cy)
    p, *_ = np.linalg.lstsq(np.array(A), np.array(b), rcond=None)
    a, c, tx, ty = p
    return dict(scale=math.hypot(a, c), rotation_deg=math.degrees(math.atan2(c, a)), a=a, c=c, tx=tx, ty=ty)


def apply(T, v):
    return (T['a'] * v[0] - T['c'] * v[1] + T['tx'], T['c'] * v[0] + T['a'] * v[1] + T['ty'])


def main(out=None):
    lm = dict(LANDMARKS)
    lm['Ford Island (centre)'] = (lm['Ford Island (centre)'][0], ford_centre())
    pairs = list(lm.values())
    T = fit(pairs)
    rows = []
    for name, (v, c) in lm.items():
        p = apply(T, v)
        rows.append((name, v, c, p, math.dist(p, c)))
    rms = math.sqrt(sum(r[4] ** 2 for r in rows) / len(rows))
    print('chart = s*R*v29 + t: scale %.3f, rotation %.1f deg, t (%.0f, %.0f); RMS residual %.0f units' %
          (T['scale'], T['rotation_deg'], T['tx'], T['ty'], rms))
    for name, v, c, p, e in rows:
        print('  %-22s v29 (%6.0f,%6.0f) -> (%6.0f,%6.0f)   chart (%6.0f,%6.0f)   residual %5.0f' % (name, *v, *p, *c, e))
    res = dict(transform=T, rms_units=rms, landmarks=[dict(name=n, v29=v, chart=c, mapped=p, residual=e) for n, v, c, p, e in rows])
    if out:
        Path(out).write_text(json.dumps(res, indent=1))
    return res


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else None)
