"""Air action for the long cut (Tim, 27 Nov: "we should see planes dog fighting, tracers, anti air
craft, zeros strafing, formations").

Data only, like crowd_behaviours.py: per shot this rewrites the PH_AIR prop paths in the .act, adds
fx lines, and gives the BSP the extra aircraft cards a formation needs (cloned from the shot's own
first card, so scale, priority and shot stay as staged).

Pieces, all on the shot clock:
  formation  3-9 aircraft in a vee or echelon (Kates level and high, Vals higher then diving,
             Zeros low), flown across the camera's frame;
  strafe     each strafing aircraft fires short tracer streams forward-down; dirt (or water) hit
             puffs walk along the ground ahead of it;
  aa         tracer streams from gun positions at the bottom of frame toward the aircraft (lead);
  flak       black bursts (fx explosion + smoke) around the aircraft. The film's fx sit on the
             ground when the ground is within 512 units under them (dod_film_actor.cpp
             DodFilm_FireFx), so a burst is only placed at FLAK_MIN_Z or higher;
  dogfight   P-40Bs chasing Zeros on spline paths, firing short bursts at them.
Everything is placed in the camera's frame: h (-1 left .. 1 right), v (-1 bottom .. 1 top) at a
depth D in front of the lens, from the shot's middle camera key.
"""
from __future__ import annotations

import math
import random
import re
import struct
import zlib
from pathlib import Path

FX_BUDGET = 440           # fx lines per cast, all kinds (engine cap 512)
FLAK_MIN_Z = 640.0       # ground is at or under ~90 here; 512-unit snap distance plus margin
GROUND_Z = 80.0          # tracer ends and gun positions (dirt / water puffs snap to the real ground)
# smoke-trail puffs: a 32 px grey puff (air_dogfight.puff_sprite, 1.8 KB). Reusing the 16-frame
# smoke column instead loaded all its frames as a card and ran its last groups out of MEM1 (27 Nov).
PUFF_MODEL = 'sprites/ph_trail_puff.spr'
PUFF_SCALE = 2.2
SPRITE = {'kate': 'kate', 'val': 'val', 'zero': 'zero', 'p40': 'p40', 'p36': 'p36'}

# Pilot plans. Historically: Kates level-bombed in vees from about 3,000 m; Vals rolled in one
# after another from echelon; Zeros strafed airfields low in twos and threes; two P-40Bs from
# Haleiwa got up over Wheeler/Ewa; AA was light in the first wave and heavy in the second.
PLANS = {
    # (type, shape, count, screen height v, depth as a multiple of the lens-fitted pass depth)
    # at most two aircraft types per shot: each type's card costs ~13 KB of MEM1 (27 Nov pilot: three
    # types left SQ01_SH005 at 11.5 KB and a splash sprite unloadable)
    'SQ01_SH005': dict(groups=[('kate', 'vee', 3, 0.35, 1.5), ('kate', 'vee', 3, 0.2, 1.7)]),
    'SQ07_SH001': dict(groups=[('zero', 'echelon', 3, 0.05, 0.8, 2, 3.0)], strafe=True, aa='light'),
    'SQ09_SH004': dict(groups=[('kate', 'vee', 3, 0.55, 1.2), ('val', 'dive', 3, 0.8, 0.9, 1, 3.5)],
                       aa='heavy', flak='heavy'),
    # dogfights only where they are documented: the Haleiwa P-40Bs (Welch, Taylor) over Wheeler and
    # Ewa; air_dogfight.py scripts the manoeuvres, bursts, the hit and the fall
    'SQ07_SH008': dict(engagement='haleiwa', depth=0.5),
    'SQ07_SH007': dict(engagement='takeoff', depth=0.8),
}
PILOT = list(PLANS)
AUTO = {}          # filled by the builder from auto_plan() for roll-out shots


def auto_plan(shot: str, text: str, segment: int, has_expl: bool = False) -> dict:
    """Roll-out plan for an aircraft shot from its title and action text (data/pearl_harbor/shots.json)
    and its radio-play segment (3 launch ... 8 second wave and after). AA is none before the attack
    (segments 3-4), light in the first wave (5-7) and heavy in the second (8)."""
    t = text.lower()
    aa = None if segment <= 4 else ('light' if segment <= 7 else 'heavy')
    flak = aa if aa and any(w in t for w in ('antiaircraft', ' aa ', 'burst', 'flak', 'through')) else None
    if 'intermittent' in t:
        aa, flak = 'light', None
    if segment == 8 and aa and not flak and any(w in t for w in ('bomber', 'attack', 'formation', 'wave')):
        flak = 'light'
    if any(w in t for w in ('dogfight', 'engagement')):
        return dict(dogfight=2)
    if 'american fighter' in t or 'friendly fighter' in t:
        return dict(engagement='takeoff', depth=0.8)
    if 'strafing' in t or 'strafe' in t or 'firing into' in t:
        return dict(groups=[('zero', 'echelon', 3, 0.05, 0.8, 2, 3.0)], strafe=True, aa=aa)
    if 'dive' in t or 'val' in t or 'd3a' in t:
        if has_expl:
            return dict(divebomb=3, aa=aa, flak=flak)
        return dict(groups=[('val', 'dive', 3, 0.8, 0.9, 1, 3.5)], aa=aa, flak=flak)
    if 'torpedo' in t:
        if has_expl:
            return dict(torpedo=3, aa=aa, flak=None)
        return dict(groups=[('kate', 'echelon', 3, -0.35, 1.0, 1, None)], aa=aa, flak=flak)
    if any(w in t for w in ('level', 'high bomber', 'bombers')):
        return dict(groups=[('kate', 'vee', 3, 0.55, 1.4), ('kate', 'vee', 3, 0.4, 1.6)], aa=aa, flak=flak)
    if any(w in t for w in ('falling', 'trails smoke', 'hit aircraft')):
        return dict(engagement='aakill', depth=0.9, aa=aa or 'heavy', flak=flak)
    # launch, form-up, approach, withdrawal: a formation, Kates leading with a Zero escort
    return dict(groups=[('kate', 'vee', 3, 0.4, 1.4), ('zero', 'vee', 3, 0.15, 1.1)], aa=aa, flak=flak)


def _cam(cam: Path):
    ks = [list(map(float, l.split()[1:9])) for l in cam.read_text().splitlines() if l.startswith('key ')]
    k = ks[len(ks) // 2]
    return dict(x=k[1], y=k[2], z=k[3], pit=k[4], yaw=k[5], fov=k[7], end=max(q[0] for q in ks))


class Frame:
    """Camera frame: screen (h, v) at depth D -> world xyz. Positive pitch looks down."""

    def __init__(self, c):
        self.c = c
        y = math.radians(c['yaw'])
        self.fw = (math.cos(y), math.sin(y))
        self.rt = (math.sin(y), -math.cos(y))
        self.tx = math.tan(math.radians(c['fov']) / 2)

    def world(self, h, v, D):
        c = self.c
        k = h * D * self.tx
        z = c['z'] - D * math.tan(math.radians(c['pit'])) + v * D * self.tx * 0.75
        return (c['x'] + self.fw[0] * D + self.rt[0] * k, c['y'] + self.fw[1] * D + self.rt[1] * k, z)

    def depth_for_z(self, v, zmin):
        """Smallest depth at which screen height v is at or above zmin (None if never)."""
        c = self.c
        slope = -math.tan(math.radians(c['pit'])) + v * self.tx * 0.75
        if c['z'] >= zmin:
            return 0.0
        return (zmin - c['z']) / slope if slope > 1e-3 else None


def _lerp(a, b, u):
    return tuple(a[i] + (b[i] - a[i]) * u for i in range(3))


class Plane:
    def __init__(self, kind, keys, mode='linear'):
        self.kind, self.keys, self.mode = kind, keys, mode       # keys: [(t, (x, y, z))]

    def at(self, t):
        ks = self.keys
        if t <= ks[0][0]:
            return ks[0][1]
        for (t0, p0), (t1, p1) in zip(ks, ks[1:]):
            if t <= t1:
                return _lerp(p0, p1, (t - t0) / max(1e-6, t1 - t0))
        return ks[-1][1]

    def heading(self, t):
        a, b = self.at(t - 0.05), self.at(t + 0.05)
        d = (b[0] - a[0], b[1] - a[1], b[2] - a[2])
        n = math.sqrt(sum(x * x for x in d)) or 1.0
        return tuple(x / n for x in d)


def _formation(shape, n, s):
    """(back, side, up) offsets in units; leader first."""
    out = [(0.0, 0.0, 0.0)]
    for i in range(1, n):
        if shape == 'echelon' or shape == 'dive':
            out.append((-s * i, s * i * 0.8, -s * 0.1 * i))
        else:
            r = (i + 1) // 2
            out.append((-s * r, s * r * (1 if i % 2 else -1), 0.0))
    return out


def plan_shot(shot, act_text, cam: Path, rng):
    c = _cam(cam)
    F = Frame(c)
    end = c['end']
    import json, os
    over = json.loads(os.environ.get('AIR_OVERRIDE', '{}'))       # test switch: {shot: plan}
    P = over.get(shot) or PLANS.get(shot) or AUTO[shot]
    if 'groups' in P:
        P = dict(P, groups=[tuple(g) for g in P['groups']])
    planes, fx = [], []
    sign = 1 if zlib.crc32(shot.encode()) & 1 else -1
    # the pass depth retime_to_radioplay.py fits to the lens: a plane keeps about the same size on screen
    lens_D = max(1000.0, min(4000.0, 700.0 / F.tx))
    if shot in os.environ.get('PH_HARBOR_SHOTS', '').split(','):
        # harbour map (1 unit = 1 m) with cards at 6x true size: passes 500-900 units out, not 1000-4000
        lens_D = max(500.0, min(900.0, lens_D * 0.3))
    for g in P.get('groups', []):
        kind, shape, n, v, Dm = g[:5]
        passes = g[5] if len(g) > 5 else 1          # crossings of the frame
        dur = g[6] if len(g) > 6 else None          # seconds per crossing (None: the whole shot)
        passes = passes if dur else 1
        D = lens_D * Dm
        if shape != 'dive':
            # a lens looking down at the water: keep the formation in the sky part of the frame,
            # higher on screen first, then nearer, so it never sits under the 170-unit floor
            for _ in range(40):
                if F.world(0, v, D)[2] >= 220.0:
                    break
                if v < 0.8:
                    v = min(0.8, v + 0.05)
                elif D > 600.0:
                    D *= 0.9
                else:
                    break
        s = 70.0 * max(1.0, D / 2000.0)                  # spacing grows with depth so they read apart
        offs = _formation(shape, n, s)
        legs = []
        if dur is None:
            # one crossing of 6-9 s (a whole-shot drift read as hanging in the sky, 27 Nov pilot)
            d = min(end * 0.8, rng.uniform(6.0, 9.0))
            ta = rng.uniform(0.0, max(0.0, end - d) * 0.6)
            legs.append((ta, ta + d, sign, v))
        else:
            gap = (end - passes * dur) / (passes + 1)
            for k in range(passes):
                ta = gap * (k + 1) + dur * k
                legs.append((ta, ta + dur, sign * (1 if k % 2 == 0 else -1), v + 0.15 * k))
        for j, (bk, sd, up) in enumerate(offs):
            keys = []
            lag = j * 0.9 if shape == 'dive' else 0.0
            for ta, tb, sg, vv in legs:
                h0, h1 = -1.35 * sg, 1.35 * sg
                a, b = F.world(h0, vv, D), F.world(h1, vv, D)
                if shape == 'dive':
                    b = F.world(h0 + (h1 - h0) * 0.75, vv - 1.5, D)   # roll in and dive out of frame low
                d = (b[0] - a[0], b[1] - a[1])
                L = math.hypot(*d) or 1.0
                ux, uy = d[0] / L, d[1] / L
                ox, oy = -ux * bk - uy * sd, -uy * bk + ux * sd
                keys += [(min(ta + lag, end), (a[0] + ox, a[1] + oy, a[2] + up)),
                         (min(tb + lag, end), (b[0] + ox, b[1] + oy, b[2] + up))]
            planes.append(Plane(kind, keys))
    for kind, mode, wps in P.get('raw', []):      # test switch: aircraft by screen waypoints
        planes.append(Plane(kind, [(t, F.world(h, v, lens_D * m)) for t, h, v, m in wps], mode))
    if P.get('divebomb') or P.get('torpedo'):
        import air_attack as att
        if P.get('divebomb'):
            pl_a, fx_a = att.divebomb(F, end, act_text, sign, rng, Plane, P['divebomb'])
        else:
            pl_a, fx_a = att.torpedo(F, end, act_text, sign, rng, Plane, P['torpedo'])
        planes += pl_a
        fx += fx_a
    if P.get('engagement'):
        import air_dogfight as adf
        planes_e, fx_e, puffs = adf.build(F, end, lens_D * P.get('depth', 0.6), sign, P['engagement'], rng, Plane)
        planes += planes_e
        fx += fx_e
        for ks in puffs:
            planes.append(Plane('puff', ks, 'linear'))
    if P.get('dogfight'):
        D = lens_D * 0.5
        T = end
        def zero_path(t):
            u = t / T
            h = 2.6 * sign * math.sin(2 * math.pi * t / 7.0)
            v = 0.4 + 0.25 * math.sin(u * math.pi * 2.2)
            dd = D * (1 + 0.15 * math.sin(u * math.pi * 3.1))
            return F.world(h, v, dd)
        n = P['dogfight']
        for i in range(n):
            off = i * 1.6
            zk = [(t, zero_path(min(T, max(0.0, t - off)))) for t in [T * q / 15 for q in range(16)]]
            zk = [(t, (p[0], p[1], p[2] + 90 * i)) for t, p in zk]
            planes.append(Plane('zero', zk, 'spline'))
            pk = [(t, zero_path(min(T, max(0.0, t - off - 0.8)))) for t in [T * q / 15 for q in range(16)]]
            pk = [(t, (p[0] - F.fw[0] * 120, p[1] - F.fw[1] * 120, p[2] + 90 * i - 20)) for t, p in pk]
            planes.append(Plane('p40', pk, 'spline'))
        # short bursts from each P-40 at the Zero it chases
        for i in range(n):
            ze, p4 = planes[2 * i], planes[2 * i + 1]
            for tb in [T * f for f in (0.25, 0.45, 0.7)]:
                tb += rng.uniform(-0.4, 0.4) + i * 0.3
                for q in range(6):
                    t = tb + q * 0.07
                    if 0 < t < T:
                        a, b = p4.at(t), ze.at(t + 0.1)
                        fx.append((t, 'fx %.3f tracer %.1f %.1f %.1f %.1f %.1f %.1f 3' % (t, *a, *b)))
    for pl in planes:                     # nothing flies into the ground except a diving Val
        if pl.kind != 'val' and pl.mode != 'spline' and pl.kind != 'puff':
            pl.keys = [(t, (p[0], p[1], max(p[2], 170.0))) for t, p in pl.keys]
    if P.get('strafe'):
        for pl, leg in [(pl, k) for pl in planes for k in range(0, len(pl.keys) - 1, 2)]:
            (ta, _), (tb, _) = pl.keys[leg], pl.keys[leg + 1]
            for frac in (0.3, 0.5):
                ts = ta + (tb - ta) * frac + rng.uniform(-0.1, 0.1)
                for q in range(8):
                    t = ts + q * 0.06
                    p = pl.at(t)
                    hd = pl.heading(t)
                    g = (p[0] + hd[0] * 320, p[1] + hd[1] * 320, GROUND_Z)
                    fx.append((t, 'fx %.3f tracer %.1f %.1f %.1f %.1f %.1f %.1f 3' % (t, *p, *g)))
                    if q % 2 == 0:
                        fx.append((t + 0.06, 'fx %.3f dirt %.1f %.1f %.1f 0.6 2' % (t + 0.06, g[0], g[1], GROUND_Z)))
    if P.get('aa') and planes:
        guns = 2 if P['aa'] == 'light' else 4
        gap = 1.2 if P['aa'] == 'light' else 0.45
        for gi in range(guns):
            gp = F.world(-0.8 + 1.6 * gi / max(1, guns - 1), -0.95, 700 + 250 * gi)
            gp = (gp[0], gp[1], GROUND_Z + 8)
            t = rng.uniform(0.3, 1.5)
            while t < end - 0.3:
                tgt = rng.choice(planes)
                p, hd = tgt.at(t + 0.3), tgt.heading(t)
                aim = (p[0] + hd[0] * 160 + rng.uniform(-90, 90), p[1] + hd[1] * 160 + rng.uniform(-90, 90),
                       p[2] + rng.uniform(-60, 60))
                for q in range(5):
                    tq = t + q * 0.09
                    fx.append((tq, 'fx %.3f tracer %.1f %.1f %.1f %.1f %.1f %.1f 2' % (tq, *gp, *aim)))
                t += gap + rng.uniform(0, gap)
    if P.get('flak') and planes:
        # bursts across the upper sky of the frame, each deep enough to be FLAK_MIN_Z up
        n = 18 if P['flak'] == 'heavy' else 6
        for _ in range(n):
            t = rng.uniform(0.5, end - 0.5)
            v = rng.uniform(0.45, 0.95)
            dmin = F.depth_for_z(v, FLAK_MIN_Z + 60)
            if dmin is None or dmin > 4500:
                continue
            b = F.world(rng.uniform(-0.9, 0.9), v, max(dmin, 0.8 * lens_D) * rng.uniform(1.0, 1.35))
            fx.append((t, 'fx %.3f explosion %.1f %.1f %.1f 0.8 1' % (t, *b)))
            fx.append((t + 0.05, 'fx %.3f smoke %.1f %.1f %.1f 0.9 1' % (t + 0.05, *b)))
    return planes, sorted(fx), end


def apply(act: Path, cam: Path, shot: str):
    """Rewrite the shot's PH_AIR props and add its fx. Returns [(index, kind)] for the BSP."""
    rng = random.Random(zlib.crc32(shot.encode()))
    text = act.read_text()
    planes, fx, end = plan_shot(shot, text, cam, rng)
    # DOD_FILM_MAX_FX is 512 per cast and a cast over it does not load at all: keep the shot's own
    # fx and thin the new ones evenly (tracers first) to fit under FX_BUDGET
    own = sum(1 for l in text.splitlines() if l.startswith('fx '))
    room = max(0, FX_BUDGET - own)
    if len(fx) > room:
        keep_other = [f for f in fx if ' tracer ' not in f[1]][:room]
        tr = [f for f in fx if ' tracer ' in f[1]]
        n = room - len(keep_other)
        step = len(tr) / n if n > 0 else 0
        fx = sorted(keep_other + ([tr[int(i * step)] for i in range(n)] if n > 0 else []))
    lines, skip = [], False
    for l in text.splitlines():
        w = l.split()
        if w and w[0] == 'prop':
            skip = w[1].startswith(f'PH_AIR_{shot}_')
            if skip:
                continue
        elif w and w[0] == 'pkey':
            if skip:
                continue
        elif w:
            skip = False
        lines.append(l)
    for i, pl in enumerate(planes):
        lines.append(f'prop PH_AIR_{shot}_{i} {pl.mode} -x')
        ks = pl.keys
        if ks[-1][0] < end:                     # hold the last point to the end of the shot
            ks = ks + [(end + 0.001 if ks[-1][0] >= end else end, ks[-1][1])]
        last = -1.0
        for t, p in ks:
            t = max(t, last + 0.01)
            last = t
            hd = math.degrees(math.atan2(ks[-1][1][1] - ks[0][1][1], ks[-1][1][0] - ks[0][1][0]))
            lines.append('pkey %.3f %.1f %.1f %.1f %.2f' % (t, *p, hd))
    lines += [l for _, l in fx]
    act.write_text('\n'.join(lines) + '\n')
    return [(i, pl.kind) for i, pl in enumerate(planes)], len(fx)


def stage_bsp(bsp: Path, shot_planes: dict) -> int:
    """Give every PH_AIR_<shot>_<i> its model; clone the shot's first card for new indices."""
    data = bytearray(bsp.read_bytes())
    version, off, size = struct.unpack_from('<iii', data)
    ents = data[off:off + size].decode('latin-1').rstrip('\0')
    blocks = re.findall(r'\{[^{}]*\}', ents, flags=re.S)
    add, n = [], 0
    for shot, planes in shot_planes.items():
        have = {}
        for b in blocks:
            m = re.search(r'"targetname"\s+"PH_AIR_%s_(\d+)"' % shot, b)
            if m:
                have[int(m.group(1))] = b
        if not have:            # a new shot (spectator): clone any aircraft card, give it this shot
            any_air = next((b for b in blocks if '"targetname" "PH_AIR_' in b and 'ph_aircraft_' in b), None)
            if not any_air:
                continue
            proto = re.sub(r'"shot"\s+"[^"]*"', f'"shot" "{shot}"', any_air)
        else:
            proto = have[min(have)]
        for i, kind in planes:
            model = PUFF_MODEL if kind == 'puff' else f'sprites/ph_aircraft_{SPRITE[kind]}_8dir.spr'
            if i in have:
                nb = re.sub(r'"model"\s+"[^"]*"', f'"model" "{model}"', have[i])
            else:
                nb = re.sub(r'"model"\s+"[^"]*"', f'"model" "{model}"', proto)
                nb = re.sub(r'"targetname"\s+"[^"]*"', f'"targetname" "PH_AIR_{shot}_{i}"', nb)
            if kind == 'puff':
                nb = re.sub(r'"scale"\s+"[^"]*"', '"scale" "%.2f"' % PUFF_SCALE, nb)
            if i in have:
                ents = ents.replace(have[i], nb, 1)
            else:
                add.append(nb)
            n += 1
        for i in have:                      # cards the new plan does not use: removed (each edict costs MEM1)
            if i >= len(planes):
                ents = ents.replace(have[i], '', 1)
    payload = (ents + '\n' + '\n'.join(add) + '\n').encode('latin-1') + b'\0'
    data.extend(b'\0' * (-len(data) % 4))
    struct.pack_into('<ii', data, 4, len(data), len(payload))
    data.extend(payload)
    bsp.write_bytes(data)
    return n


def p40_sprite(src_png: Path) -> bytes:
    """One-frame 64 px card of the P-40B (the fallback when a view is not in the pack)."""
    import sys
    sys.path.insert(0, str(Path(__file__).parent))
    import ship_impostors as si
    si.SHIPS['_p40'] = dict(src=src_png.parent)
    return si.card_sprite('_p40')


if __name__ == '__main__':
    import shutil
    import sys
    import tempfile
    cine = Path(sys.argv[1])
    for s in sys.argv[2:] or PILOT:
        tmp = Path(tempfile.mkdtemp(dir='/dev/shm')) / f'{s}.act'
        shutil.copy2(cine / f'{s}.act', tmp)
        pl, nfx = apply(tmp, cine / f'{s}.cam', s)
        print('==', s, pl, 'fx', nfx)
        print('\n'.join(l for l in tmp.read_text().splitlines() if l.startswith(('prop', 'pkey')))[:3000])
