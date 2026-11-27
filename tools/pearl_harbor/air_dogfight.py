"""Dogfight engagements for the long cut (Tim, 27 Nov: "Continue to develop pearl harbor dog fighting
and air combat"). Used by air_action.py for the few shots where American fighters got up (the
Haleiwa P-40Bs over Wheeler and Ewa; P-36s near Kaneohe).

Each aircraft is authored as waypoints in the camera's frame (t, h, v, m): h -1 left .. 1 right,
v -1 bottom .. 1 top, at depth m x the engagement depth. The film plays a "spline" prop through the
waypoints (dod_film.c DodFilm_SampleProp: Hermite, time-aware tangents), and Plane.at() below
evaluates the same curve, so gun bursts are aimed where the target really is.

Manoeuvres: tail chase, break turn with overshoot, climbing turn, head-on pass, split-S, a chase
that ends in hits; the hit aircraft trails smoke (three puff cards following its path), spirals
down and strikes the ground or water with a burst where the camera can see it. The engine (C63)
banks the cards into turns and pitches them in climbs and dives on screen.
"""
from __future__ import annotations

import math

PUFF_SPRITE = 'sprites/ph_trail_puff.spr'
TRACER_SPEED = 6000.0         # cl_efx.c tracerspeed
GROUND_Z = 20.0               # harbour water ~10, low ground ~80: impact bursts snap down anyway


def hermite_at(keys, t):
    """Position on the film's spline through keys [(t, (x, y, z))] (same tangents as dod_film.c)."""
    n = len(keys)
    if t <= keys[0][0]:
        return keys[0][1]
    if t >= keys[-1][0]:
        return keys[-1][1]
    i = 0
    while i + 2 < n and t >= keys[i + 1][0]:
        i += 1
    (ta, a), (tb, b) = keys[i], keys[i + 1]
    span = tb - ta
    u = (t - ta) / span if span > 0 else 0.0

    def vel(j, k):
        (tj, pj), (tk, pk) = keys[j], keys[k]
        dt = tk - tj
        return tuple((pk[c] - pj[c]) / dt if dt > 0 else 0.0 for c in range(3))
    before = vel(i - 1 if i > 0 else i, i + 1)
    after = vel(i, i + 2 if i + 2 < n else i + 1)
    h00, h10, h01, h11 = 2*u**3 - 3*u**2 + 1, u**3 - 2*u**2 + u, -2*u**3 + 3*u**2, u**3 - u**2
    return tuple(h00 * a[c] + h10 * span * before[c] + h01 * b[c] + h11 * span * after[c] for c in range(3))


# Engagement scripts: per aircraft (kind, [(t as a fraction of the shot, h, v, m), ...]) and events.
# Fractions keep a script usable in shots of other lengths. sign mirrors h (alternate directions).
def script_haleiwa(T):
    """SQ07_SH008 'Dogfight glimpse': two P-40Bs and two Zeros. Pair A: tail chase, the Zero breaks,
    the P-40 overshoots and climbs back onto it, closes in a dive and hits it; the Zero smokes and
    spirals in. Pair B: head-on pass with both firing, the Zero splits-S away, the P-40 climbs out."""
    return dict(
        planes=[
            ('zero', [(0.00, -1.5, 0.45, 1.0), (0.10, -0.8, 0.55, 1.0), (0.20, -0.1, 0.40, 1.0),
                      (0.26, 0.45, 0.50, 0.95), (0.31, 0.70, 0.72, 0.9), (0.36, 0.35, 0.85, 0.85),
                      (0.42, -0.20, 0.70, 0.85), (0.48, -0.55, 0.50, 0.85), (0.52, -0.75, 0.38, 0.85),
                      (0.57, -0.90, 0.20, 0.85), (0.62, -0.70, -0.05, 0.85), (0.67, -0.95, -0.35, 0.85),
                      (0.72, -0.75, -0.75, 0.85), (0.77, -0.85, -1.25, 0.85)]),
            ('p40', [(0.00, -1.9, 0.40, 1.05), (0.10, -1.2, 0.50, 1.05), (0.20, -0.5, 0.42, 1.0),
                     (0.27, 0.25, 0.45, 1.0), (0.32, 0.95, 0.52, 1.0), (0.37, 1.10, 0.80, 0.95),
                     (0.43, 0.45, 0.92, 0.9), (0.49, -0.20, 0.70, 0.88), (0.54, -0.50, 0.45, 0.88),
                     (0.58, -0.65, 0.30, 0.88), (0.63, -0.45, 0.45, 0.9), (0.70, -0.10, 0.80, 0.95),
                     (0.80, 0.60, 0.95, 1.0), (0.90, 1.40, 1.05, 1.0)]),
            ('zero', [(0.00, 1.8, 0.55, 1.15), (0.40, 1.8, 0.55, 1.15), (0.48, 1.0, 0.55, 1.12),
                      (0.55, 0.15, 0.52, 1.1), (0.60, -0.40, 0.42, 1.1), (0.66, -0.55, 0.15, 1.05),
                      (0.72, -0.20, -0.10, 1.0), (0.80, 0.50, -0.20, 1.0), (0.90, 1.50, -0.25, 1.0)]),
            ('p40', [(0.00, -1.8, 0.50, 1.05), (0.40, -1.8, 0.50, 1.05), (0.48, -1.0, 0.50, 1.07),
                     (0.55, -0.15, 0.55, 1.08), (0.60, 0.40, 0.62, 1.08), (0.66, 0.70, 0.85, 1.05),
                     (0.74, 0.90, 1.10, 1.0), (0.84, 1.20, 1.30, 1.0)]),
        ],
        # (shooter, target, start fraction, rounds)
        bursts=[(1, 0, 0.08, 5), (1, 0, 0.18, 5), (1, 0, 0.47, 6), (1, 0, 0.52, 7), (1, 0, 0.555, 7),
                (3, 2, 0.535, 6), (2, 3, 0.54, 6)],
        hit=dict(target=0, at=0.56),
    )


def script_takeoff(T):
    """SQ07_SH007 'Friendly fighter takeoff': a P-40B climbs out low; a Zero dives on it from the
    upper right and fires; the P-40 breaks into it, they pass head-on, the P-40 reverses with a
    climbing turn onto the Zero's tail and hits it; the Zero smokes and goes down."""
    return dict(
        planes=[
            ('p40', [(0.00, -1.4, -0.55, 0.8), (0.12, -0.7, -0.35, 0.8), (0.24, -0.1, -0.05, 0.85),
                     (0.32, 0.30, 0.20, 0.9), (0.38, 0.45, 0.40, 0.95), (0.44, 0.15, 0.62, 1.0),
                     (0.50, -0.30, 0.72, 1.0), (0.57, -0.60, 0.60, 1.0), (0.64, -0.30, 0.45, 1.0),
                     (0.71, 0.20, 0.40, 1.0), (0.80, 0.85, 0.55, 1.0), (0.92, 1.60, 0.75, 1.0)]),
            ('zero', [(0.00, 1.9, 1.1, 1.1), (0.14, 1.9, 1.1, 1.1), (0.22, 1.1, 0.75, 1.05),
                      (0.30, 0.55, 0.40, 1.0), (0.36, 0.10, 0.30, 1.0), (0.43, -0.45, 0.35, 1.0),
                      (0.50, -0.85, 0.50, 1.0), (0.58, -0.45, 0.48, 1.0), (0.65, 0.05, 0.42, 1.0),
                      (0.71, 0.45, 0.35, 1.0), (0.76, 0.70, 0.10, 0.95), (0.81, 0.60, -0.25, 0.95),
                      (0.86, 0.80, -0.65, 0.95), (0.91, 0.70, -1.20, 0.95)]),
        ],
        bursts=[(1, 0, 0.26, 6), (0, 1, 0.34, 5), (1, 0, 0.35, 4), (0, 1, 0.62, 6), (0, 1, 0.68, 7),
                (0, 1, 0.715, 7)],
        hit=dict(target=1, at=0.72),
    )


def script_aakill(T):
    """SQ11_SH004 'Hit aircraft falling': a Val and its Zero escort cross through the AA; the Val is
    hit, trails smoke, rolls over and goes in beyond the harbour; the Zero flies on."""
    return dict(
        planes=[
            ('val', [(0.00, -1.6, 0.55, 1.2), (0.20, -0.8, 0.60, 1.2), (0.38, -0.15, 0.62, 1.2),
                     (0.46, 0.15, 0.58, 1.2), (0.54, 0.35, 0.40, 1.22), (0.62, 0.42, 0.12, 1.25),
                     (0.70, 0.62, -0.20, 1.3), (0.78, 0.55, -0.55, 1.35), (0.86, 0.70, -0.95, 1.4),
                     (0.92, 0.65, -1.30, 1.4)]),
            ('zero', [(0.00, -1.9, 0.45, 1.1), (0.25, -0.9, 0.48, 1.1), (0.50, 0.10, 0.52, 1.1),
                      (0.75, 1.00, 0.58, 1.1), (1.00, 1.90, 0.62, 1.1)]),
        ],
        bursts=[],
        hit=dict(target=0, at=0.44),
    )


SCRIPTS = {'haleiwa': script_haleiwa, 'takeoff': script_takeoff, 'aakill': script_aakill}


def build(F, T, D, sign, script, rng, Plane):
    """Planes (with spline keys in world units), fx lines and smoke-puff cards for one engagement."""
    sc = SCRIPTS[script](T)
    planes = []
    for kind, wps in sc['planes']:
        keys = []
        for f, h, v, m in wps:
            keys.append((round(f * T, 3), F.world(h * sign, v, D * m)))
        p = Plane(kind, keys, 'spline')
        p.at = (lambda ks: (lambda t: hermite_at(ks, t)))(keys)
        planes.append(p)
    fx = []
    for shooter, target, f, rounds in sc['bursts']:
        a_pl, b_pl = planes[shooter], planes[target]
        t0 = f * T + rng.uniform(-0.1, 0.1)
        for q in range(rounds):
            t = t0 + q * 0.07
            if not 0 < t < T:
                continue
            a = a_pl.at(t)
            b = b_pl.at(t)
            fl = math.dist(a, b) / TRACER_SPEED            # lead: aim where the target will be
            b = b_pl.at(t + fl)
            jit = 12.0 if q % 3 else 0.0                  # every third round on the button, others close
            b = (b[0] + rng.uniform(-jit, jit), b[1] + rng.uniform(-jit, jit), b[2] + rng.uniform(-jit, jit))
            fx.append((t, 'fx %.3f tracer %.1f %.1f %.1f %.1f %.1f %.1f 3' % (t, *a, *b)))
    puffs = []
    hit = sc.get('hit')
    if hit:
        tgt = planes[hit['target']]
        th = hit['at'] * T
        # strikes on the airframe: two small bursts on it as the last rounds land
        for dt in (0.0, 0.12):
            p = tgt.at(th + dt)
            fx.append((th + dt, 'fx %.3f blood %.1f %.1f %.1f 0.4 3' % (th + dt, *p)))
        # where it goes in: first point of its path under the ground, after the hit
        t_imp, p_imp = None, None
        t = th
        while t < tgt.keys[-1][0] + 1.0:
            p = tgt.at(t)
            if p[2] <= GROUND_Z + 30:
                t_imp, p_imp = t, p
                break
            t += 0.05
        if t_imp is None:
            t_imp, p_imp = tgt.keys[-1][0], tgt.keys[-1][1]
        if t_imp < T:
            fx.append((t_imp, 'fx %.3f explosion %.1f %.1f %.1f 1.1 3' % (t_imp, p_imp[0], p_imp[1], GROUND_Z)))
            fx.append((t_imp + 0.05, 'fx %.3f water %.1f %.1f %.1f 0.8 3' % (t_imp + 0.05, p_imp[0], p_imp[1], 10.0)))
            fx.append((t_imp + 0.3, 'fx %.3f smoke %.1f %.1f %.1f 1.3 2' % (t_imp + 0.3, p_imp[0], p_imp[1], GROUND_Z)))
        # the target stops at the impact point (under ground: out of sight)
        tgt.keys = [k for k in tgt.keys if k[0] < t_imp] + [(t_imp, (p_imp[0], p_imp[1], -200.0)), (T, (p_imp[0], p_imp[1], -200.0))]
        # smoke trail: three puff cards follow its path 0.25 / 0.5 / 0.75 s behind, parked under it before
        park = (tgt.keys[0][1][0], tgt.keys[0][1][1], -400.0)
        for lag in (0.25, 0.5, 0.75):
            ks = [(0.0, park), (max(0.01, th + lag - 0.02), park)]
            t = th + lag
            while t < t_imp + lag and len(ks) < 15:
                ks.append((t, hermite_at_keys(tgt, t - lag)))
                t += 0.6
            gone = (p_imp[0], p_imp[1], -400.0)      # sinks at the impact point, out of sight
            ks.append((min(T, t_imp + lag + 0.01), gone))
            ks.append((T, gone))
            puffs.append(ks)
    return planes, fx, puffs


def hermite_at_keys(plane, t):
    return plane.at(t)


def puff_sprite() -> bytes:
    """A 32 px grey smoke puff, alpha-test (IDSP v2, VP_PARALLEL, texFormat 3)."""
    import random
    import struct
    rnd = random.Random(7)
    size = 32
    pal = [0] * (256 * 3)
    for i in range(8):                       # dark to mid grey, slightly warm
        g = 55 + i * 14
        pal[i * 3:i * 3 + 3] = [g + 6, g + 3, g]
    pal[255 * 3:255 * 3 + 3] = [0, 0, 255]   # index 255: transparent
    idx = bytearray([255] * size * size)
    blobs = [(16 + rnd.uniform(-5, 5), 16 + rnd.uniform(-5, 5), rnd.uniform(6, 10)) for _ in range(6)]
    for y in range(size):
        for x in range(size):
            v = max(1.0 - math.hypot(x - bx, y - by) / br for bx, by, br in blobs)
            if v > 0.05:
                idx[y * size + x] = max(0, min(7, int(v * 8 + rnd.uniform(-1, 1))))
    hdr = struct.pack('<4siiiiiiifi', b'IDSP', 2, 2, 3, 23, size, size, 1, 0.0, 0)
    return hdr + struct.pack('<h', 256) + bytes(pal) + struct.pack('<i', 0) + \
        struct.pack('<iiii', -size // 2, size // 2, size, size) + bytes(idx)
