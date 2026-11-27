"""Spectator dogfight shots (Tim, 27 Nov: "entire plane shots like spectating a dog fighting game on
gamecube with bots fighting each other").

1. A small pursuit simulation makes each fight: every aircraft has a speed and a turn-rate limit;
   a pursuer steers for a lead point on its target, fires short bursts when the target sits inside
   its gun cone and range, the target breaks hard when a pursuer is in its tail cone, hits are
   chance-based so bursts miss as well as hit, and a third aircraft joins half-way. Each run with a
   new seed is a different, plausible fight. No hand keys.
2. The simulated tracks become film props: 16 spline keys each (DOD_FILM_MAX_KEYS), and from here on
   the film's own Hermite curve (air_dogfight.hermite_at) is the truth, so bursts, hits and the
   camera are all computed from the path the engine will actually fly.
3. The camera follows that curve with the existing .cam rail format (64 keys a shot, CINE_MAX_KEYS;
   roll is a key field): chase (behind and above, rolling with the bank), side tracking, target
   lock (frames pursuer and target together), orbit. No engine follow mode is needed.
"""
from __future__ import annotations

import math
import random

from air_dogfight import hermite_at

SPEED = {'zero': 520.0, 'p40': 540.0, 'val': 430.0, 'kate': 400.0}   # units per second (~95-100 m/s)
TURN = {'zero': 38.0, 'p40': 30.0, 'val': 26.0, 'kate': 22.0}       # degrees per second
GUN_CONE, GUN_RANGE = 12.0, 850.0
TRACER_SPEED = 6000.0


def _norm(v):
    n = math.sqrt(sum(c * c for c in v)) or 1.0
    return tuple(c / n for c in v)


def _rotate_towards(fwd, want, max_deg):
    """Turn unit vector fwd toward want by at most max_deg (slerp-lite)."""
    dot = max(-1.0, min(1.0, sum(a * b for a, b in zip(fwd, want))))
    ang = math.degrees(math.acos(dot))
    if ang <= max_deg or ang < 1e-3:
        return _norm(want)
    u = max_deg / ang
    return _norm(tuple(a + (b - a) * u for a, b in zip(fwd, want)))


def simulate(centre, T, seed, roster=(('p40', 'us'), ('zero', 'jp'), ('zero', 'jp')), floor=260.0, ceil=1400.0):
    """Fight in a 2500-unit box around centre. Returns tracks {i: [(t, pos)]}, events."""
    rng = random.Random(seed)
    dt = 0.05
    ac = []
    for i, (kind, side) in enumerate(roster):
        a = rng.uniform(0, 2 * math.pi)
        r = rng.uniform(300, 900)
        p = (centre[0] + math.cos(a) * r, centre[1] + math.sin(a) * r, centre[2] + rng.uniform(-120, 200))
        f = _norm((-math.cos(a) + rng.uniform(-.4, .4), -math.sin(a) + rng.uniform(-.4, .4), rng.uniform(-.1, .1)))
        ac.append(dict(kind=kind, side=side, p=p, f=f, hp=2, alive=True, joined=(i < 2), down=None,
                       cool=0.0, breaking=0.0, track=[]))
    ac[2]['join_at'] = T * rng.uniform(0.35, 0.5)
    events = []      # ('burst', t, shooter, target, hit) / ('hit', t, i) / ('kill', t, i)
    t = 0.0
    while t <= T + 1e-6:
        for i, a in enumerate(ac):
            if not a['joined'] and t >= a.get('join_at', 0):
                a['joined'] = True
            if a['joined']:
                a['track'].append((round(t, 3), a['p']))
        for i, a in enumerate(ac):
            if not a['joined']:
                continue
            spd = SPEED[a['kind']]
            if a['down'] is not None:                   # going in: nose down, spiralling
                a['f'] = _rotate_towards(a['f'], _norm((a['f'][1], -a['f'][0], -1.2)), 60 * dt)
                a['p'] = tuple(p + f * spd * 1.1 * dt for p, f in zip(a['p'], a['f']))
                continue
            enemies = [b for b in ac if b['joined'] and b['side'] != a['side'] and b['down'] is None]
            if not enemies:
                want = a['f']
            else:
                tgt = min(enemies, key=lambda b: math.dist(a['p'], b['p']))
                # break if an enemy sits in my tail cone, close
                threat = [b for b in enemies if math.dist(a['p'], b['p']) < 900 and
                          sum((x - y) * f for x, y, f in zip(a['p'], b['p'], b['f'])) / max(1, math.dist(a['p'], b['p'])) > 0.9]
                if threat and a['breaking'] <= 0 and rng.random() < 0.08:
                    a['breaking'] = rng.uniform(1.2, 2.2)
                    a['break_dir'] = rng.choice((-1, 1))
                if a['breaking'] > 0:
                    a['breaking'] -= dt
                    side = _norm((-a['f'][1] * a['break_dir'], a['f'][0] * a['break_dir'], rng.uniform(-.3, .5)))
                    want = _norm(tuple(f * 0.3 + s for f, s in zip(a['f'], side)))
                    turn = TURN[a['kind']] * 1.6
                else:
                    d = math.dist(a['p'], tgt['p'])
                    lead = d / (spd + 1)
                    aim = tuple(p + f * SPEED[tgt['kind']] * lead * 0.6 for p, f in zip(tgt['p'], tgt['f']))
                    want = _norm(tuple(x - y for x, y in zip(aim, a['p'])))
                    turn = TURN[a['kind']]
                    # guns
                    a['cool'] -= dt
                    ang = math.degrees(math.acos(max(-1, min(1, sum(x * y for x, y in zip(a['f'], want))))))
                    if a['cool'] <= 0 and ang < GUN_CONE and d < GUN_RANGE:
                        hit = rng.random() < max(0.15, 0.55 - d / 1600.0)
                        events.append(('burst', round(t, 3), i, ac.index(tgt), hit))
                        a['cool'] = rng.uniform(0.6, 1.4)
                        if hit:
                            tgt['hp'] -= 1
                            events.append(('hit', round(t + 0.15, 3), ac.index(tgt)))
                            if tgt['hp'] <= 0:
                                tgt['down'] = t
                                events.append(('kill', round(t + 0.2, 3), ac.index(tgt)))
            # keep inside the box and above the floor
            if a['p'][2] < floor:
                want = _norm((want[0], want[1], abs(want[2]) + 0.6))
            if a['p'][2] > ceil:
                want = _norm((want[0], want[1], -abs(want[2]) - 0.3))
            off = (a['p'][0] - centre[0], a['p'][1] - centre[1])
            if math.hypot(*off) > 1300:
                want = _norm((want[0] - off[0] / 1300, want[1] - off[1] / 1300, want[2]))
            a['f'] = _rotate_towards(a['f'], want, (turn if enemies else TURN[a['kind']]) * dt)
            a['p'] = tuple(p + f * spd * dt for p, f in zip(a['p'], a['f']))
        t += dt
    return ac, events


def to_keys(track, n=16):
    """Down-sample a dense track to n keys at even times (the film's spline goes through them)."""
    if len(track) <= n:
        return track
    out = [track[round(i * (len(track) - 1) / (n - 1))] for i in range(n)]
    return out


def camera_keys(mode, keys_a, keys_b, T, n=60, dist=520.0, height=110.0):
    """64-key .cam rail following plane A (and B for target lock) on the film's own spline."""
    rows = []
    prev = hermite_at(keys_a, 0.0)
    for k in range(n):
        t = T * k / (n - 1)
        p = hermite_at(keys_a, t)
        q = hermite_at(keys_a, t + 0.1)
        fwd = _norm(tuple(b - a for a, b in zip(p, q)))
        yaw_turn = 0.0
        if k > 0:
            p0 = hermite_at(keys_a, max(0.0, t - 0.25))
            f0 = _norm(tuple(b - a for a, b in zip(p0, p)))
            h0, h1 = math.atan2(f0[1], f0[0]), math.atan2(fwd[1], fwd[0])
            yaw_turn = math.degrees(math.remainder(h1 - h0, 2 * math.pi)) / 0.25
        bank = max(-60.0, min(60.0, -1.5 * yaw_turn))
        right = _norm((fwd[1], -fwd[0], 0.0))
        if mode == 'chase':
            cam = tuple(pp - f * dist + u * height for pp, f, u in zip(p, fwd, (0, 0, 1)))
            look = tuple(pp + f * 120 for pp, f in zip(p, fwd))
            roll = bank * 0.6
        elif mode == 'side':
            cam = tuple(pp + r * dist * 1.3 + u * height * 0.5 for pp, r, u in zip(p, right, (0, 0, 1)))
            look = p
            roll = 0.0
        elif mode == 'orbit':
            a = 2 * math.pi * t / max(8.0, T)
            off = (math.cos(a) * dist * 1.4, math.sin(a) * dist * 1.4, height)
            cam = tuple(pp + o for pp, o in zip(p, off))
            look = p
            roll = 0.0
        else:   # 'lock': behind A, looking at the midpoint of A and its target B
            b = hermite_at(keys_b, t)
            mid = tuple((x + y) / 2 for x, y in zip(p, b))
            cam = tuple(pp - f * dist * 1.6 + u * height * 1.5 for pp, f, u in zip(p, fwd, (0, 0, 1)))
            look = mid
            roll = bank * 0.4
        d = tuple(b - a for a, b in zip(cam, look))
        yaw = math.degrees(math.atan2(d[1], d[0]))
        pitch = -math.degrees(math.atan2(d[2], math.hypot(d[0], d[1])))        # + looks down
        rows.append('key %.3f %.1f %.1f %.1f %.2f %.2f %.2f %.1f %s' % (t, *cam, pitch, yaw, roll, 70.0, 'linear'))
        prev = p
    return rows


PUFF_LAGS = (0.25, 0.5, 0.75)


def pick_seed(centre, T, roster=None, start=1, tries=60, min_bursts=6):
    """First seed whose fight has a kill and enough shooting (every seed is a plausible fight; the
    film wants the ones that pay off)."""
    roster = roster or (('p40', 'us'), ('zero', 'jp'), ('zero', 'jp'))
    for seed in range(start, start + tries):
        ac, ev = simulate(centre, T, seed, roster)
        if sum(e[0] == 'kill' for e in ev) >= 1 and sum(e[0] == 'burst' for e in ev) >= min_bursts:
            return seed
    return start


def write_shot(cine, shot, centre, T, seed, mode, follow=0, roster=None, camera_dist=520.0):
    """Write cine/<shot>.act and .cam for one spectator shot. Returns the aircraft kinds by index
    (written into the cast as '// aircard <i> <kind>' lines for the builder's card staging)."""
    roster = roster or (('p40', 'us'), ('zero', 'jp'), ('zero', 'jp'))
    ac, events = simulate(centre, T, seed, roster)
    keys = {}
    kinds = {}
    lines = ['act 1', f'// spectator dogfight {shot}: air_spectator.py seed {seed}, mode {mode}']
    for i, a in enumerate(ac):
        tr = a['track']
        if len(tr) < 2:
            continue
        ks = to_keys(tr, 16)
        if ks[0][0] > 0:          # joins later: wait out of sight far behind, then fly in
            p0 = ks[0][1]
            ks = [(0.0, (p0[0], p0[1], p0[2] - 900.0))] + ks[:15]
        keys[i] = ks
        kinds[i] = a['kind']
    # the followed aircraft and the one it fights
    a_i = follow if follow in keys else min(keys)
    tgt = next((ev[3] for ev in events if ev[0] == 'burst' and ev[2] == a_i), None)
    b_i = tgt if tgt in keys else next(i for i in keys if i != a_i)
    fx = []
    for ev in events:
        if ev[0] == 'burst':
            _, t0, s, g, hit = ev
            if s not in keys or g not in keys:
                continue
            for q in range(6):
                t = t0 + q * 0.07
                if t > T:
                    break
                p = hermite_at(keys[s], t)
                b = hermite_at(keys[g], t + math.dist(p, hermite_at(keys[g], t)) / TRACER_SPEED)
                miss = 0.0 if (hit and q % 2 == 0) else 45.0
                r = random.Random(int(t * 1000) + s)
                b = tuple(c + r.uniform(-miss, miss) for c in b)
                fx.append((t, 'fx %.3f tracer %.1f %.1f %.1f %.1f %.1f %.1f 3' % (t, *p, *b)))
        elif ev[0] == 'hit' and ev[2] in keys:
            t = ev[1]
            if t < T:
                p = hermite_at(keys[ev[2]], t)
                fx.append((t, 'fx %.3f blood %.1f %.1f %.1f 0.5 3' % (t, *p)))
    puffs = []
    for ev in events:
        if ev[0] != 'kill' or ev[2] not in keys:
            continue
        k, tk = ev[2], ev[1]
        # impact: first point under 60 units on its (spline) path after the kill
        t, imp = tk, None
        while t < T:
            p = hermite_at(keys[k], t)
            if p[2] < 60:
                imp = (t, p)
                break
            t += 0.05
        if imp:
            ti, pi = imp
            fx.append((ti, 'fx %.3f explosion %.1f %.1f %.1f 1.1 3' % (ti, pi[0], pi[1], 40.0)))
            fx.append((ti + 0.3, 'fx %.3f smoke %.1f %.1f %.1f 1.3 2' % (ti + 0.3, pi[0], pi[1], 40.0)))
        end = imp[0] if imp else T
        park = (keys[k][0][1][0], keys[k][0][1][1], -400.0)
        for lag in PUFF_LAGS:
            ks = [(0.0, park), (max(0.01, tk + lag - 0.02), park)]
            t = tk + lag
            while t < end + lag and len(ks) < 14:
                ks.append((t, hermite_at(keys[k], t - lag)))
                t += 0.5
            gone = (ks[-1][1][0], ks[-1][1][1], -400.0)
            ks += [(min(T, end + lag + 0.01), gone), (T + 0.01, gone)]
            puffs.append(ks)
    n = 0
    for i in sorted(keys):
        lines.append(f'// aircard {n} {kinds[i]}')
        lines.append(f'prop PH_AIR_{shot}_{n} spline -x')
        last = -1.0
        for t, p in keys[i]:
            t = max(t, last + 0.01); last = t
            lines.append('pkey %.3f %.1f %.1f %.1f 0.00' % (t, *p))
        n += 1
    for ks in puffs:
        lines.append(f'// aircard {n} puff')
        lines.append(f'prop PH_AIR_{shot}_{n} linear -x')
        last = -1.0
        for t, p in ks:
            t = max(t, last + 0.01); last = t
            lines.append('pkey %.3f %.1f %.1f %.1f 0.00' % (t, *p))
        n += 1
    lines += [l for _, l in sorted(fx)]
    (cine / f'{shot}.act').write_text('\n'.join(lines) + '\n')
    cam = camera_keys(mode, keys[a_i], keys[b_i], T, n=60, dist=camera_dist)
    (cine / f'{shot}.cam').write_text('cam 1\n# spectator camera (' + mode + ') generated by air_spectator.py\n' +
                                      '\n'.join(c.replace(' linear', ' smooth') for c in cam) + '\n')
    kills = [e for e in events if e[0] == 'kill']
    bursts = [e for e in events if e[0] == 'burst']
    return dict(kinds=kinds, bursts=len(bursts), hits=sum(1 for e in bursts if e[4]), kills=len(kills))


def write_strafe_shot(cine, shot, start, target, T=12.0, mode='chase', ground_z=36.0):
    """Two Zeros strafing a flight line, seen from a chase camera: dive in, guns on the run, pull up."""
    sx, sy, sz = start
    sz = min(sz, ground_z + 420)
    tx, ty = target
    d = _norm((tx - sx, ty - sy, 0.0))
    keys = {}
    for j, lag in enumerate((0.0, 0.6)):
        off = (-d[1] * 220 * j, d[0] * 220 * j)        # wingman out to the side, clear of the chase camera
        pts = [(0.0, (sx + off[0], sy + off[1], sz)),
               (3.0 + lag, (tx - d[0] * 700 + off[0], ty - d[1] * 700 + off[1], ground_z + 260)),
               (5.0 + lag, (tx - d[0] * 100 + off[0], ty - d[1] * 100 + off[1], ground_z + 210)),
               (6.5 + lag, (tx + d[0] * 500 + off[0], ty + d[1] * 500 + off[1], ground_z + 240)),
               (9.0 + lag, (tx + d[0] * 1500 + off[0], ty + d[1] * 1500 + off[1], ground_z + 520)),
               (T + 3.0, (tx + d[0] * 2600 + off[0], ty + d[1] * 2600 + off[1], ground_z + 900))]
        if lag:
            pts.insert(1, (lag, pts[0][1]))
        keys[j] = pts
    lines = ['act 1', f'// spectator strafing run {shot}: air_spectator.py, mode {mode}']
    fx = []
    for j, ks in keys.items():
        lines.append(f'// aircard {j} zero')
        lines.append(f'prop PH_AIR_{shot}_{j} spline -x')
        for t, p in ks:
            lines.append('pkey %.3f %.1f %.1f %.1f 0.00' % (t, *p))
        t = 3.4 + (0.6 if j else 0.0)
        while t < 6.3 + (0.6 if j else 0.0):
            p = hermite_at(ks, t)
            f = _norm(tuple(b - a for a, b in zip(p, hermite_at(ks, t + 0.05))))
            g = (p[0] + f[0] * 420, p[1] + f[1] * 420, ground_z)
            fx.append((t, 'fx %.3f tracer %.1f %.1f %.1f %.1f %.1f %.1f 3' % (t, *p, *g)))
            if int(t * 100) % 2 == 0:
                fx.append((t + 0.05, 'fx %.3f dirt %.1f %.1f %.1f 0.6 2' % (t + 0.05, g[0], g[1], ground_z)))
            t += 0.07
    fx.append((5.6, 'fx 5.600 explosion %.1f %.1f %.1f 1.0 3' % (tx + d[0] * 80, ty + d[1] * 80, ground_z)))
    lines += [l for _, l in sorted(fx)]
    (cine / f'{shot}.act').write_text('\n'.join(lines) + '\n')
    cam = camera_keys(mode, keys[0], keys[1], T, n=60, dist=520.0, height=110.0)
    (cine / f'{shot}.cam').write_text('cam 1\n# spectator camera (' + mode + ') generated by air_spectator.py\n' +
                                      '\n'.join(c.replace(' linear', ' smooth') for c in cam) + '\n')
    return dict(kinds={0: 'zero', 1: 'zero'})
