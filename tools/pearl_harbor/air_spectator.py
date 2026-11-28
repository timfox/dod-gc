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
CLEAR_CAMERA = True     # lift generated cameras out of v29 brushes (bsp_probe.py)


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


def simulate(centre, T, seed, roster=(('p40', 'us'), ('zero', 'jp'), ('zero', 'jp')), floor=260.0, ceil=1400.0, radius=1300.0):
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
            if math.hypot(*off) > radius:
                want = _norm((want[0] - off[0] / radius, want[1] - off[1] / radius, want[2]))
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
        if CLEAR_CAMERA:                       # 27 Nov: chase cameras stay out of the old map's brushes
            import bsp_probe
            cam = bsp_probe.lift(cam)
        d = tuple(b - a for a, b in zip(cam, look))
        yaw = math.degrees(math.atan2(d[1], d[0]))
        pitch = -math.degrees(math.atan2(d[2], math.hypot(d[0], d[1])))        # + looks down
        rows.append('key %.3f %.1f %.1f %.1f %.2f %.2f %.2f %.1f %s' % (t, *cam, pitch, yaw, roll, 70.0, 'linear'))
        prev = p
    return rows


PUFF_LAGS = (0.25, 0.5, 0.75)


def pick_seed(centre, T, roster=None, start=1, tries=60, min_bursts=6, **sim):
    """First seed whose fight has a kill and enough shooting (every seed is a plausible fight; the
    film wants the ones that pay off)."""
    roster = roster or (('p40', 'us'), ('zero', 'jp'), ('zero', 'jp'))
    for seed in range(start, start + tries):
        ac, ev = simulate(centre, T, seed, roster, **sim)
        if sum(e[0] == 'kill' for e in ev) >= 1 and sum(e[0] == 'burst' for e in ev) >= min_bursts:
            return seed
    return start


def write_shot(cine, shot, centre, T, seed, mode, follow=0, roster=None, camera_dist=520.0, **sim):
    """Write cine/<shot>.act and .cam for one spectator shot. Returns the aircraft kinds by index
    (written into the cast as '// aircard <i> <kind>' lines for the builder's card staging)."""
    roster = roster or (('p40', 'us'), ('zero', 'jp'), ('zero', 'jp'))
    ac, events = simulate(centre, T, seed, roster, **sim)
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


def ground_camera_keys(cam_pos, keys_follow, T, n=60, lag=0.35, max_turn=70.0, seed=0):
    """A man on the ground filming the fight: fixed eye point (slight hand-held drift), looking up at
    the followed aircraft a little late, turning no faster than max_turn deg/s."""
    rng = random.Random(seed)
    rows = []
    yaw = pitch = None
    dt = T / (n - 1)
    for k in range(n):
        t = k * dt
        p = hermite_at(keys_follow, max(0.0, t - lag))
        d = tuple(b - a for a, b in zip(cam_pos, p))
        want_yaw = math.degrees(math.atan2(d[1], d[0]))
        want_pitch = -math.degrees(math.atan2(d[2], math.hypot(d[0], d[1])))
        want_pitch = max(-75.0, min(10.0, want_pitch))
        if yaw is None:
            yaw, pitch = want_yaw, want_pitch
        else:
            dy = math.remainder(want_yaw - yaw, 360.0)
            step = max_turn * dt
            yaw += max(-step, min(step, dy))
            pitch += max(-step, min(step, want_pitch - pitch))
        hand = (rng.uniform(-3, 3), rng.uniform(-3, 3), rng.uniform(-1.5, 1.5))
        rows.append('key %.3f %.1f %.1f %.1f %.2f %.2f %.2f %.1f smooth' % (
            t, cam_pos[0] + hand[0], cam_pos[1] + hand[1], cam_pos[2] + hand[2],
            pitch + rng.uniform(-0.6, 0.6), yaw + rng.uniform(-0.6, 0.6), rng.uniform(-1.2, 1.2), 75.0))
    return rows


GROUND_SIM = dict(floor=190.0, ceil=600.0, radius=450.0)   # 27 Nov: tighter, so the sky is not empty


def _seen(cam, ac):
    """Share of half-second samples in which a plane has a clear line of sight from the camera (v29 brushes)."""
    import bsp_probe
    def los(a, b, n=24):
        return all(bsp_probe.contents(tuple(a[i] + (b[i] - a[i]) * k / n for i in range(3))) == -1 for k in range(1, n))
    samples = list(range(0, min(len(a['track']) for a in ac), 15))
    seen = 0
    for k in samples:
        if any(len(a['track']) > k and los(cam, a['track'][k][1]) for a in ac):
            seen += 1
    return seen / max(1, len(samples))


def pick_ground_seed(cam, centre, T, roster=None, tries=400):
    """A fight for a ground camera: a kill whose crash lands 700-2500 units out (beyond the foreground,
    not on the camera), and at least one pass within 450 units so a plane fills the frame once."""
    roster = roster or (('p40', 'us'), ('zero', 'jp'), ('zero', 'jp'))
    best = None
    for seed in range(1, tries):
        ac, ev = simulate(centre, T, seed, roster, **GROUND_SIM)
        if not any(e[0] == 'kill' for e in ev):
            continue
        near = min(math.dist(cam, p) for a in ac for t, p in a['track'][::5])
        crash = [a['track'][-1][1] for a in ac if a['down'] is not None]
        cd = min(math.dist(cam[:2], c[:2]) for c in crash)
        if near < 450 and 700 < cd < 2500 and (not CLEAR_CAMERA or _seen(cam, ac) >= 0.85):
            return seed
        if best is None and near < 600:
            best = seed
    return best or 1   # low and close: planes fill the frame at least once


def write_ground_shot(cine, shot, cam_pos, centre, T, seed, gun_pos=None, roster=None, ground_z=36.0, filmgc=False):
    """Ground spectator: the fight passes low over a camera at eye height; foreground men (stand-in
    line-up for crowd_behaviours: they look, scatter, take cover), an AA gun crew firing up."""
    roster = roster or (('p40', 'us'), ('zero', 'jp'), ('zero', 'jp'))
    info = write_shot(cine, shot, centre, T, seed, 'chase', roster=roster, **GROUND_SIM)
    act = (cine / f'{shot}.act').read_text().splitlines()
    keys = {}
    cur = None
    for l in act:
        w = l.split()
        if w and w[0] == 'prop' and w[2] == 'spline':
            cur = int(w[1].rsplit('_', 1)[1]); keys[cur] = []
        elif w and w[0] == 'pkey' and cur is not None:
            keys[cur].append((float(w[1]), tuple(map(float, w[2:5]))))
        elif w and w[0] != 'pkey':
            cur = None if w[0] != '//' else cur
    # follow the aircraft that stays up longest and comes nearest the camera (a crash is seen beyond)
    def score(i):
        ks = keys[i]
        alive = sum(1 for t, p in ks if p[2] > ground_z + 120)
        near = min(math.dist(cam_pos, hermite_at(ks, k * 0.5)) for k in range(int(T * 2)))
        return alive * 1000 - near
    follow = max(keys, key=score)
    # foreground: a line-up of four men between the camera and the fight (crowd_behaviours rewrites them)
    fx_dir = _norm((centre[0] - cam_pos[0], centre[1] - cam_pos[1], 0.0))
    side = (-fx_dir[1], fx_dir[0])
    head = math.degrees(math.atan2(fx_dir[1], fx_dir[0]))
    men = []
    for j in range(4):
        d, s = 150.0 + 35 * j, (j - 1.5) * 70.0
        x = cam_pos[0] + fx_dir[0] * d + side[0] * s
        y = cam_pos[1] + fx_dir[1] * d + side[1] * s
        men += [f'actor crew_{j + 1:02d} allies none {3 - j}',
                'key 0.000 %.1f %.1f %.1f %.1f stand' % (x, y, ground_z, head),
                'key %.3f %.1f %.1f %.1f %.1f stand' % (T, x + fx_dir[0] * 10, y + fx_dir[1] * 10, ground_z, head)]
    fx = []
    if gun_pos:
        # an AA gun crew beside the camera, firing up at the nearest aircraft in bursts
        men += ['actor crew_05 allies none 1',
                'key 0.000 %.1f %.1f %.1f %.1f crouch_aim' % (gun_pos[0], gun_pos[1], ground_z, head),
                'key %.3f %.1f %.1f %.1f %.1f crouch_aim' % (T, gun_pos[0], gun_pos[1], ground_z, head)]
        r = random.Random(seed + 7)
        t = r.uniform(0.5, 1.5)
        while t < T - 0.4:
            gp3 = (gun_pos[0], gun_pos[1], ground_z + 40)
            tgt = min(keys, key=lambda i: math.dist(gp3, hermite_at(keys[i], t)))
            for q in range(5):
                tq = t + q * 0.09
                p = hermite_at(keys[tgt], tq + 0.3)
                aim = tuple(c + r.uniform(-60, 60) for c in p)
                fx.append('fx %.3f tracer %.1f %.1f %.1f %.1f %.1f %.1f 2' % (tq, gun_pos[0], gun_pos[1], ground_z + 40, *aim))
            t += r.uniform(0.9, 1.8)
    if filmgc:
        crash = [float(l.split()[1]) for l in act if l.startswith('fx ') and l.split()[2] == 'explosion']
        men = ground_men(cam_pos, centre, T, ground_z, crash[0] if crash else None) + \
            [l for l in men if l.startswith('actor crew_05') or (men.index(l) > 0 and men[men.index(l) - 1].startswith('actor crew_05'))]
    out = []
    for l in act:
        out.append(l)
        if l.startswith('act 1'):
            out += men
    (cine / f'{shot}.act').write_text('\n'.join(out + fx) + '\n')
    cam = ground_camera_keys(cam_pos, keys[follow], T, seed=seed)
    (cine / f'{shot}.cam').write_text('cam 1\n# ground spectator camera generated by air_spectator.py\n' + '\n'.join(cam) + '\n')
    return info


# FilmGc's asset-pack moves on the DoD soldier (timfox/film-gc tools/film/mdl_film.py, built into the
# film body by build_long_iso.py --film-body): sequence names as the body carries them
FILMGC = {
    'aim_up': 'film_rpg_2hand_shootin_0cc23416', 'fire_up': 'film_rpg_2hand_shootin_d542702b',
    'fear': 'film_fear', 'wave': 'film_wave', 'cheer': 'film_craft_cheer1', 'rifle_run': 'film_rifle_run',
    'run_civ': 'film_run_civ', 'crouch': 'film_rifle_crouch', 'dive': 'film_rifle_dive',
    'knocked': 'film_rifle_knocked_down', 'getup': 'film_rifle_getup', 'lie_down': 'film_lie_down',
    'lie_getup': 'film_lie_getup', 'hurt_walk': 'film_rifle_hurt_walk', 'hurt': 'film_unarmed_hurt',
    'blown_back': 'film_rifle_blown_back',
}
FILMGC_MOVES = ['rpg_2hand_shooting_aiming_um', 'rpg_2hand_shooting_aiming_fire_um', 'craft_fear', 'craft_wave1',
                'craft_cheer1', 'rpg_2hand_shooting_run_forward', 'craft_run', 'rpg_2hand_shooting_crouch_idle',
                'rpg_2hand_shooting_diveroll_forward1', 'rpg_2hand_shooting_knockdown1', 'rpg_2hand_shooting_getup1',
                'craft_laydown', 'craft_laydown_getup', 'rpg_2hand_shooting_walk_injured', 'rpg_unarmed_idle_injured1',
                'rpg_2hand_shooting_knockback_back1']


def ground_men(cam_pos, centre, T, ground_z, crash_t=None):
    """Four men in front of a ground camera acting with FilmGc moves: one waves and points up then runs
    for cover and cowers, one aims and fires up, one sprints across, dives and lies flat then gets up,
    one wounded man is knocked down by the crash and gets back up."""
    f = _norm((centre[0] - cam_pos[0], centre[1] - cam_pos[1], 0.0))
    s = (-f[1], f[0])
    head = math.degrees(math.atan2(f[1], f[0]))
    G = FILMGC

    def at(d, side):
        return (cam_pos[0] + f[0] * d + s[0] * side, cam_pos[1] + f[1] * d + s[1] * side)

    def key(t, p, yaw, pose, seq=None, play='loop'):
        return 'key %.3f %.1f %.1f %.1f %s %s%s' % (t, p[0], p[1], ground_z, yaw if isinstance(yaw, str) else '%.1f' % yaw,
                                                     pose, (' %s %s' % (G[seq], play)) if seq else '')
    ct = crash_t if crash_t and 4 < crash_t < T - 6 else T * 0.55
    a, b = at(170, -110), at(170, -330)
    m1 = ['actor crew_01 allies none 3', key(0, a, head, 'stand', 'wave'), key(5.0, a, head, 'stand', 'cheer', 'once'),
          key(8.0, a, '-', 'stand', 'rifle_run'), key(10.0, b, head + 180, 'crouch', 'fear'), key(T, b, head + 180, 'crouch', 'fear')]
    c = at(210, 20)
    m2 = ['actor crew_02 allies none 2', key(0, c, head, 'stand', 'aim_up'), key(3.0, c, head, 'stand', 'fire_up'),
          key(12.0, c, head, 'crouch', 'crouch'), key(17.0, c, head, 'stand', 'fire_up'), key(T, c, head, 'stand', 'fire_up')]
    d0, d1 = at(140, 260), at(150, 40)
    m3 = ['actor crew_03 allies none 1', key(0, d0, '-', 'stand', 'run_civ'), key(3.2, d1, head, 'stand', 'dive', 'once'),
          key(4.4, d1, head, 'fallen', 'lie_down', 'once'), key(6.4, d1, head, 'fallen', 'fear'),
          key(ct + 2.0, d1, head, 'stand', 'lie_getup', 'once'), key(ct + 4.2, d1, head, 'stand', 'wave'), key(T, d1, head, 'stand', 'wave')]
    e0, e1 = at(260, 150), at(250, 260)
    m4 = ['actor crew_04 allies none 0', key(0, e0, head, 'stand', 'hurt'), key(6.0, e0, '-', 'walk', 'hurt_walk'),
          key(ct, e1, head + 160, 'stand', 'blown_back', 'once'), key(ct + 1.2, e1, head + 160, 'fallen', 'knocked', 'once'),
          key(ct + 4.0, e1, head + 160, 'stand', 'getup', 'once'), key(ct + 8.0, e1, head + 160, 'stand', 'hurt'),
          key(T, e1, head + 160, 'stand', 'hurt')]
    return m1 + m2 + m3 + m4


def _path_keys(pts, n=16):
    """Even-time keys along a hand-placed path [(t, (x, y, z)), ...] (linear between points)."""
    T = pts[-1][0]
    out = []
    for k in range(n):
        t = T * k / (n - 1)
        for (ta, a), (tb, b) in zip(pts, pts[1:]):
            if ta <= t <= tb:
                f = (t - ta) / max(1e-6, tb - ta)
                out.append((t, tuple(x + (y - x) * f for x, y in zip(a, b))))
                break
    return out


def write_path_shot(cine, shot, planes, T, follow=0, fx=(), dist=700.0, height=120.0, mode='chase', note=''):
    """A chase take of hand-placed flight paths (Tim's reference: plane about a quarter of the frame,
    25-30 s continuous, no HUD). planes: [(kind, [(t, (x, y, z)), ...])]; fx: ['fx ...' lines]."""
    keys = {i: _path_keys(p) for i, (_, p) in enumerate(planes)}
    lines = ['act 1', f'// spectator {shot}: {note}']
    for i, (kind, _) in enumerate(planes):
        lines.append(f'// aircard {i} {kind}')
        lines.append(f'prop PH_AIR_{shot}_{i} spline -x')
        last = -1.0
        for t, p in keys[i]:
            t = max(t, last + 0.01); last = t
            lines.append('pkey %.3f %.1f %.1f %.1f 0.00' % (t, *p))
    lines += sorted(fx, key=lambda l: float(l.split()[1]))
    (cine / f'{shot}.act').write_text('\n'.join(lines) + '\n')
    other = next((i for i in keys if i != follow), follow)
    cam = camera_keys(mode, keys[follow], keys[other], T, n=60, dist=dist, height=height)
    (cine / f'{shot}.cam').write_text('cam 1\n# spectator camera (' + mode + ') generated by air_spectator.py\n' +
                                      '\n'.join(c.replace(' linear', ' smooth') for c in cam) + '\n')
    return dict(kinds={i: k for i, (k, _) in enumerate(planes)}, fx=len(fx))


def tracer_burst(shooter, target, t0, n=6, gap=0.07):
    """fx tracer lines from one hand-placed path at another (both [(t, (x,y,z))])."""
    out = []
    ks, kt = _path_keys(shooter, 40), _path_keys(target, 40)
    for q in range(n):
        t = t0 + q * gap
        p, b = hermite_at(ks, t), hermite_at(kt, t + 0.05)
        out.append('fx %.3f tracer %.1f %.1f %.1f %.1f %.1f %.1f 3' % (t, *p, *b))
    return out


# Hand-placed spectator takes on the old (v29) map, 27 Nov second pass. v29 zones: airfield (2350, 500)
# ground z 36, Battleship Row y=-1050 (Arizona x -700, Oklahoma 0, West Virginia 690), Navy Yard dry dock
# (2000, -2150); sky ceiling 2040.
def take_haleiwa(T=26.0):
    p40 = [(0.0, (1700.0, 150.0, 40.0)), (5.0, (2500.0, 380.0, 44.0)), (8.0, (3000.0, 520.0, 180.0)),
           (13.0, (3500.0, 900.0, 520.0)), (18.0, (3300.0, 1600.0, 820.0)), (22.0, (2600.0, 1900.0, 900.0)),
           (T, (1900.0, 1700.0, 880.0))]
    zero = [(0.0, (900.0, 2600.0, 1300.0)), (10.0, (2000.0, 2300.0, 1100.0)), (17.0, (2900.0, 1750.0, 900.0)),
            (21.0, (2500.0, 1500.0, 760.0)), (T, (1500.0, 900.0, 400.0))]
    fx = tracer_burst(p40, zero, 19.2) + tracer_burst(zero, p40, 15.4, n=4)
    return [('p40', p40), ('zero', zero)], fx


def take_kate(T=26.0):
    kate = [(0.0, (-3000.0, 300.0, 420.0)), (6.0, (-2100.0, -350.0, 140.0)), (11.0, (-1200.0, -800.0, 70.0)),
            (14.0, (-600.0, -950.0, 70.0)), (16.5, (-150.0, -1080.0, 230.0)), (21.0, (700.0, -1500.0, 520.0)),
            (T, (1500.0, -1900.0, 700.0))]
    fx = []
    for k in range(8):                                   # the torpedo's wake to West Virginia
        t = 14.2 + k * 0.6
        x = -560.0 + k * 150.0
        fx.append('fx %.3f water %.1f %.1f 10.0 0.35 1' % (t, x, -960.0 - k * 12.0))
    fx.append('fx 19.200 water 640.0 -1060.0 10.0 1.30 3')
    fx.append('fx 19.300 explosion 660.0 -1050.0 70.0 0.90 2')
    fx.append('fx 20.000 smoke 680.0 -1040.0 90.0 1.10 2')
    return [('kate', kate)], fx


def take_val(T=26.0):
    val = [(0.0, (-2600.0, -300.0, 1750.0)), (6.0, (-1700.0, -650.0, 1750.0)), (8.0, (-1300.0, -800.0, 1500.0)),
           (13.0, (-820.0, -1010.0, 420.0)), (14.5, (-650.0, -1080.0, 220.0)), (16.5, (-200.0, -1300.0, 260.0)),
           (21.0, (700.0, -1700.0, 650.0)), (T, (1600.0, -2000.0, 900.0))]
    fx = ['fx 15.600 explosion -700.0 -1050.0 90.0 1.20 3', 'fx 16.000 smoke -690.0 -1040.0 110.0 1.40 2',
          'fx 18.000 smoke -720.0 -1060.0 120.0 1.30 2']
    return [('val', val)], fx


def take_p36(T=28.0):
    """Second wave, near Kaneohe: a P-36 (the P-40's card stands in: no P-36 card yet) on a Zero."""
    p36 = [(0.0, (-1500.0, 1500.0, 900.0)), (6.0, (-500.0, 1900.0, 1000.0)), (11.0, (400.0, 1600.0, 900.0)),
           (16.0, (700.0, 900.0, 750.0)), (21.0, (200.0, 400.0, 650.0)), (T, (-700.0, 300.0, 600.0))]
    zero = [(0.0, (-900.0, 1700.0, 950.0)), (6.0, (100.0, 1950.0, 1020.0)), (11.0, (800.0, 1450.0, 880.0)),
            (16.0, (950.0, 750.0, 700.0)), (19.0, (700.0, 450.0, 520.0)), (22.0, (500.0, 300.0, 200.0)),
            (23.5, (450.0, 260.0, 40.0)), (T, (440.0, 250.0, -300.0))]
    fx = tracer_burst(p36, zero, 9.5) + tracer_burst(p36, zero, 14.0) + tracer_burst(p36, zero, 18.2)
    fx += ['fx 18.400 blood 760.0 520.0 560.0 0.5 3', 'fx 23.600 explosion 450.0 260.0 40.0 1.10 3',
           'fx 24.000 smoke 450.0 260.0 60.0 1.30 2']
    return [('p40', p36), ('zero', zero)], fx


def take_aakill(T=25.0):
    """An AA kill: a Val on its pull-out over the Navy Yard is hit by the guns and goes in."""
    val = [(0.0, (3200.0, -900.0, 900.0)), (5.0, (2600.0, -1500.0, 600.0)), (9.0, (2150.0, -1950.0, 380.0)),
           (12.0, (1800.0, -2300.0, 330.0)), (14.0, (1550.0, -2500.0, 300.0)), (17.0, (1250.0, -2650.0, 160.0)),
           (19.0, (1100.0, -2700.0, 40.0)), (T, (1050.0, -2720.0, -300.0))]
    fx = []
    for k in range(14):                                  # the guns on the yard, walking onto the Val
        t = 7.0 + k * 0.5
        fx.append('fx %.3f tracer %.1f %.1f 60.0 %.1f %.1f %.1f 3' % (
            t, 1900.0 + 40 * (k % 3), -2200.0, 1700.0 - 25 * k, -2350.0 - 12 * k, 300.0 + (k % 4) * 20))
    # the hit in the air: blood puffs (explosion and smoke snap to the ground within 512 units of it)
    fx += ['fx 13.800 blood 1580.0 -2480.0 300.0 0.8 3', 'fx 14.000 blood 1560.0 -2490.0 300.0 0.8 3',
           'fx 19.100 explosion 1100.0 -2700.0 40.0 1.20 3', 'fx 19.500 smoke 1100.0 -2700.0 60.0 1.40 2']
    return [('val', val)], fx


TAKES = {'haleiwa': take_haleiwa, 'kate': take_kate, 'val': take_val, 'p36': take_p36, 'aakill': take_aakill}
