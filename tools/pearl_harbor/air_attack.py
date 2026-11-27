"""Attack runs tied to the shot's own explosions (the sound mix already has them), for air_action.py.

divebomb  Vals roll in from high, dive at the target, release about 1 s before the shot's explosion
          there, pull out low past it and climb away (spline paths, so the dive and pull-out curve).
torpedo   Kates come in low over the water in echelon toward the explosion (Battleship Row), drop
          about 6 s before it (a small splash), the torpedo's wake runs to the hull (small water
          spouts), and the Kates pull up and away over the target.

Directions are chosen across the camera's view so a run crosses the frame rather than flying at
the lens. World units; ground snapping of explosions / smoke happens in the game code.
"""
from __future__ import annotations

import math

WATER_Z = 10.0
TORPEDO_SPEED = 110.0          # about 40 knots in GoldSrc units (5.46 per metre)


def explosions(act_text):
    out = []
    for l in act_text.splitlines():
        w = l.split()
        if len(w) >= 6 and w[0] == 'fx' and w[2] == 'explosion':
            out.append((float(w[1]), (float(w[3]), float(w[4]), float(w[5]))))
    return sorted(out)


def _across(F, sign):
    """Unit vector across the view (screen right x sign), horizontal."""
    return (F.rt[0] * sign, F.rt[1] * sign)


def divebomb(F, end, act_text, sign, rng, Plane, n=3):
    planes, fx = [], []
    ex = [e for e in explosions(act_text) if 1.5 < e[0] < end - 1.0][:n]
    for j, (te, (x, y, z)) in enumerate(ex):
        ax, ay = _across(F, sign if j % 2 == 0 else -sign)
        # come from behind the target relative to the run, high; dive; pull out past it; climb
        tr = te - 1.0                                   # release
        keys = [
            (max(0.0, tr - 4.0), (x - ax * 1500, y - ay * 1500, z + 1500)),
            (max(0.05, tr - 2.2), (x - ax * 900, y - ay * 900, z + 900)),
            (max(0.1, tr - 0.8), (x - ax * 420, y - ay * 420, z + 420)),
            (tr, (x - ax * 200, y - ay * 200, z + 240)),
            (tr + 0.7, (x + ax * 180, y + ay * 180, z + 160)),
            (tr + 1.6, (x + ax * 620, y + ay * 620, z + 230)),
            (tr + 3.5, (x + ax * 1500, y + ay * 1500, z + 650)),
        ]
        keys = [k for k in keys if k[0] <= end + 4.0]
        if keys[0][0] > 0.0:
            keys.insert(0, (0.0, keys[0][1]))           # wait out of the shot at the roll-in point
        planes.append(Plane('val', keys, 'spline'))
        # the bomb: a short dark streak from release to the hit
        p = keys[[k[0] for k in keys].index(tr)][1] if any(k[0] == tr for k in keys) else (x, y, z + 240)
        fx.append((tr + 0.05, 'fx %.3f tracer %.1f %.1f %.1f %.1f %.1f %.1f 2' % (tr + 0.05, *p, x, y, z)))
    return planes, fx


def torpedo(F, end, act_text, sign, rng, Plane, n=3):
    planes, fx = [], []
    ex = explosions(act_text)
    if not ex:
        return planes, fx
    te, (x, y, z) = ex[0]
    ax, ay = _across(F, sign)
    run = TORPEDO_SPEED * 6.0                          # 6 s from drop to hit
    td = max(1.0, te - 6.0)
    for j in range(n):
        off = j * 140.0                                # echelon: each one further back and out
        bx, by = -ay * off, ax * off                   # sideways (across the run) offset
        lag = j * 0.6
        drop = (x - ax * run + bx, y - ay * run + by, 55.0)
        keys = [
            (0.0, (drop[0] - ax * 2600, drop[1] - ay * 2600, 70.0)),
            (max(0.1, td + lag - 3.0), (drop[0] - ax * 1100, drop[1] - ay * 1100, 60.0)),
            (td + lag, drop),
            (td + lag + 1.5, (drop[0] + ax * 450, drop[1] + ay * 450, 140.0)),
            (td + lag + 3.0, (x + bx * 0.5, y + by * 0.5, 420.0)),     # over the ship, climbing
            (td + lag + 6.0, (x + ax * 1500, y + ay * 1500, 900.0)),
        ]
        planes.append(Plane('kate', keys, 'spline'))
        if j == 0:
            fx.append((td + 0.1, 'fx %.3f water %.1f %.1f %.1f 0.35 2' % (td + 0.1, drop[0], drop[1], WATER_Z)))
            t = td + 0.6
            while t < te - 0.3:                       # the wake running in to the hull
                u = (t - td) / (te - td)
                wx, wy = drop[0] + (x - drop[0]) * u, drop[1] + (y - drop[1]) * u
                fx.append((t, 'fx %.3f water %.1f %.1f %.1f 0.15 1' % (t, wx, wy, WATER_Z)))
                t += 0.5
            fx.append((te + 0.02, 'fx %.3f water %.1f %.1f %.1f 1.2 3' % (te + 0.02, x, y, WATER_Z)))
    return planes, fx
