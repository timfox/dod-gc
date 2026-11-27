"""Per-figure crowd behaviours for the long cut (Tim, 27 Nov: "Give crowds their own flee, goals,
and events").

The game DLL is prebuilt, so the behaviour is written as data: this script rewrites a shot's .act
cast (actor keys and PH_CROWD sprite pkeys) from a small offline state machine. Each figure gets
  - a goal: cover (run there, stay down), gun (run to a firing spot, aim), fire (walk to a fire,
    stand at it), stretcher (two men go to a wounded man, kneel, carry him off once), wounded
    (on his feet until the first blast near him, then down for good);
  - events on the film clock: every explosion within REACT_R makes a figure drop prone (actors) or
    scatter (crowd sprites) after a delay that grows with distance, then get up and carry on, the
    next leg turned away from the blast (flee);
  - its own start delay, pace and spot, from a per-shot seed, so no two do the same thing.
Only existing animations are used: the keyed pose picks the sequence and dod_film's gait picks
walk / run / crouch walk / crawl from the path speed. Crowd sprites have stand / walk / run frames
(fallen only as a fixed crowdstate), so a sprite cannot drop and get up; it scatters instead, and a
sprite cast as wounded is set to crowdstate fallen in the BSP (returned to the builder).
"""
from __future__ import annotations

import math
import os
import random
import re
import zlib
from pathlib import Path

REACT_R = 420.0        # blast radius that makes a figure react (GoldSrc units)
MAX_KEYS = 16          # DOD_FILM_MAX_KEYS
RUN, JOG, WALK = 190.0, 150.0, 70.0   # > 135 u/s plays run, under it walk (dod_film gait)
NO_AIM = bool(os.environ.get('CB_NOAIM'))   # test switch: no aim / crouch_aim poses (fps check)
ROLES_ACTOR = ['gun', 'stretcher', 'stretcher', 'cover', 'fire', 'cover', 'gun', 'fire']
ROLES_CROWD = ['wounded', 'cover', 'fire', 'cover', 'fire', 'cover']

PILOT = ['SQ09_SH005', 'SQ10_SH001', 'SQ06_SH003']

# FilmGc asset-pack moves (timfox/film-gc) on the film body (build_long_iso.py --film-body sets CB_FILMGC):
# the same goals and events, played with the packs' moves instead of DoD's few stock stances
FILMGC = bool(os.environ.get('CB_FILMGC'))


def filmgc_move(pose, keys, i):
    """Sequence + play for one key of a stand-in's plan (' <sequence> <play>' or '')."""
    nxt = keys[i + 1][4] if i + 1 < len(keys) else None
    prev = keys[i - 1][4] if i > 0 else None
    if pose == 'prone':                      # a blast: thrown down
        return ' film_rifle_knocked_down once'
    if pose == 'crouch' and prev == 'prone':  # getting back up
        return ' film_rifle_getup once'
    if pose == 'run':                        # flee / run for the goal
        return ' film_rifle_run loop'
    if pose == 'crouch' and nxt is None:     # at cover: cowering
        return ' film_fear loop'
    if pose == 'crouch_aim':                 # gun crew: aim up at the aircraft
        return ' film_rpg_2hand_shootin_0cc23416 loop'
    if pose == 'aim':                        # and fire up
        return ' film_rpg_2hand_shootin_d542702b loop'
    if pose == 'walk':
        return ''
    if pose == 'stand' and nxt == 'run' and i > 0:
        return ' film_wave loop'             # pointing the others on before running
    return ''
# Walkable area per shot (min xy, max xy). Default: the figures' own spread plus 120 units.
# Nevada deck: the proxy box (ship_impostors.SHIPS['nv']) less 30 units each side.
BOUNDS = {s: ((1690, -2215), (2310, -2045)) for s in ('SQ09_SH001', 'SQ09_SH003', 'SQ10_SH001', 'SQ10_SH002', 'SQ10_SH003')}


def _parse(text):
    """Blocks of the cast in order: ('actor'|'prop'|'other', header line, [key lines])."""
    blocks, cur = [], None
    for line in text.splitlines():
        w = line.split()
        if w and w[0] in ('actor', 'prop'):
            cur = [w[0], line, []]
            blocks.append(cur)
        elif w and w[0] in ('key', 'pkey') and cur:
            cur[2].append(line)
        else:
            cur = None
            blocks.append(['other', line, []])
    return blocks


class Fig:
    """One figure's plan, simulated forward on the shot clock into keys."""

    def __init__(self, kind, p0, yaw0, z, end, rng):
        self.kind, self.z, self.end, self.rng = kind, z, end, rng
        self.t, self.p, self.yaw = 0.0, p0, yaw0
        self.keys = []                       # (t, x, y, yaw or None, pose)
        self.blasts = []                     # (t_react, (x, y)) pending
        self.jit = rng.uniform(0.0, 140.0)
        self.jang = rng.uniform(0.0, 0.6)

    bounds = None

    view = None            # (cam x, cam y, yaw deg, half fov deg, min dist, max dist)

    def clamp(self, q):
        if self.bounds:
            (x0, y0), (x1, y1) = self.bounds
            q = (min(max(q[0], x0), x1), min(max(q[1], y0), y1))
        if self.view:          # stay in frame: inside the lens and the figures' own depth band
            cx, cy, yaw, half, d0, d1 = self.view
            a = math.atan2(q[1] - cy, q[0] - cx)
            off = (math.degrees(a) - yaw + 540) % 360 - 180
            if abs(off) > half:              # pushed to the frame edge: each man stops at his own place
                off = math.copysign(half - self.jang * half, off)
            d = max(d0 + self.jit, min(d1, math.hypot(q[0] - cx, q[1] - cy)))   # own depth: no two pile up
            a = math.radians(yaw + off)
            q = (cx + math.cos(a) * d, cy + math.sin(a) * d)
        return q

    def _key(self, pose, yaw=None):
        self.keys.append((self.t, self.p[0], self.p[1], yaw, pose))

    def _react(self, until):
        """Reactions due before `until`: returns True if one fired (the caller re-plans)."""
        for i, (tr, b) in enumerate(self.blasts):
            if tr < until:
                del self.blasts[i]
                return max(tr, self.t), b
        return None

    def hold(self, dur, pose, yaw=None):
        t1 = min(self.t + dur, self.end)
        r = self._react(t1)
        self._key(pose, self.yaw if yaw is None else yaw)
        if yaw is not None:
            self.yaw = yaw
        if r:
            self.t = max(self.t, r[0])
            self.flinch(r[1])
            return False
        self.t = t1
        return True

    def move(self, dest, speed, pose):
        if self.t >= self.end:
            return False
        dest = self.clamp(dest)
        dx, dy = dest[0] - self.p[0], dest[1] - self.p[1]
        d = math.hypot(dx, dy)
        if d < 4:
            return True
        dur = d / speed
        r = self._react(self.t + dur)
        self._key(pose, None)
        if r:
            u = (r[0] - self.t) / dur
            self.p = (self.p[0] + dx * u, self.p[1] + dy * u)
            self.t = r[0]
            self.yaw = math.degrees(math.atan2(dy, dx))
            self.flinch(r[1])
            return False
        t1 = min(self.t + dur, self.end)
        u = (t1 - self.t) / dur
        self.p = (self.p[0] + dx * u, self.p[1] + dy * u)
        self.t = t1
        self.yaw = math.degrees(math.atan2(dy, dx))
        return True

    def flinch(self, b):
        """Blast event: actors hit the deck, crowd sprites scatter; both flee away from it."""
        away = math.atan2(self.p[1] - b[1], self.p[0] - b[0]) + self.rng.uniform(-0.5, 0.5)
        if self.kind == 'actor':
            self._key('prone', self.yaw)
            self.t = min(self.t + self.rng.uniform(1.4, 2.4), self.end)
            while self.blasts and self.blasts[0][0] < self.t:      # another blast while down: stay down
                self.blasts.pop(0)
                self.t = min(self.t + 0.6, self.end)
            self._key('crouch', math.degrees(away))
            # FilmGc's get-up runs about 4 s; DoD's stock crouch needs well under a second
            self.t = min(self.t + (self.rng.uniform(2.6, 3.4) if FILMGC else self.rng.uniform(0.4, 0.8)), self.end)
            self.yaw = math.degrees(away)
        dist = self.rng.uniform(70, 140)
        self.move(self.clamp((self.p[0] + math.cos(away) * dist, self.p[1] + math.sin(away) * dist)), RUN, 'run')

    def finish(self, pose, yaw=None):
        self._key(pose, self.yaw if yaw is None else yaw)
        if self.t < self.end:
            self.t = self.end
            self._key(pose, self.yaw if yaw is None else yaw)

    def lines(self):
        ks = self.keys
        # one key per instant (the last wins), at most MAX_KEYS (keep the first and the last)
        out = []
        for k in ks:
            if out and abs(out[-1][0] - k[0]) < 1e-3:
                out[-1] = k
            else:
                out.append(k)
        if len(out) > MAX_KEYS:
            out = out[:MAX_KEYS - 1] + [out[-1]]
        if os.environ.get('CB_POSES') == 'stand':      # test switch: same paths, standing poses only
            out = [(t, x, y, yw, 'run' if pose in ('run', 'walk') else 'stand') for t, x, y, yw, pose in out]
        if os.environ.get('CB_STAY'):                   # test switch: same poses, no movement
            x0, y0 = out[0][1], out[0][2]
            out = [(t, x0, y0, yw, pose) for t, x, y, yw, pose in out]
        if self.kind == 'actor':
            rows = []
            for i, (t, x, y, yw, pose) in enumerate(out):
                seq = filmgc_move(pose, out, i) if FILMGC else ''
                rows.append('key %.3f %.1f %.1f %.1f %s %s%s' % (t, x, y, self.z, '-' if yw is None else '%.1f' % yw,
                                                                  pose, seq))
            return rows
        # crowd sprites: moving yaw comes from the path; still yaw from the key
        return ['pkey %.3f %.1f %.1f %.1f %.1f' % (t, x, y, self.z, self.yaw if yw is None else yw)
                for t, x, y, yw, pose in out]


def _pt(text_line):
    w = text_line.split()
    return float(w[1]), (float(w[2]), float(w[3])), float(w[4]), (float(w[5]) if w[5] != "-" else 0.0)


def apply(act: Path, cam: Path, seed: int = 0):
    """Rewrite one .act in place; returns the PH_CROWD targetnames cast as wounded (crowdstate fallen)."""
    text = act.read_text()
    end = max(float(l.split()[1]) for l in cam.read_text().splitlines() if l.startswith('key '))
    rng = random.Random(zlib.crc32(act.stem.encode()) ^ seed)
    blocks = _parse(text)
    fx = [l.split() for b in blocks if b[0] == 'other' for l in [b[1]] if l.startswith('fx ')]
    blasts = [(float(w[1]), (float(w[3]), float(w[4]))) for w in fx if w[2] == 'explosion']
    fires = [(float(w[3]), float(w[4])) for w in fx if w[2] == 'smoke' and float(w[5]) > 60]
    figs = [b for b in blocks if b[0] == 'actor' or (b[0] == 'prop' and 'PH_CROWD_' in b[1])]
    pts = [_pt(b[2][0])[1] for b in figs if b[2]]
    if not pts:
        return []
    cx, cy = sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)
    danger = (sum(b[1][0] for b in blasts) / len(blasts), sum(b[1][1] for b in blasts) / len(blasts)) if blasts \
        else (cx + 200, cy)
    wounded_at, fallen = None, []
    n_act = n_crowd = 0
    stretcher_team = []
    plans = []
    def placeholder(b):
        # only the exported stand-in line-ups get behaviours: two keys, standing, under 40 units of
        # drift. Figures the shot animates itself (a run, a fall, a carry) keep their keys.
        ks = [l.split() for l in b[2]]
        if len(ks) > 4:          # the short cut re-samples a window: up to 4 keys, still a stand-in
            return False
        if b[0] == 'actor' and any(k[6] != 'stand' for k in ks):
            return False
        return math.hypot(float(ks[-1][2]) - float(ks[0][2]), float(ks[-1][3]) - float(ks[0][3])) < 40
    figs = [b for b in figs if b[2] and placeholder(b)]
    for b in figs:
        if not b[2]:
            continue
        kind = 'actor' if b[0] == 'actor' else 'crowd'
        t0, p0, z, yaw0 = _pt(b[2][0])
        role = (ROLES_ACTOR[n_act % len(ROLES_ACTOR)] if kind == 'actor' else ROLES_CROWD[n_crowd % len(ROLES_CROWD)])
        if kind == 'actor':
            n_act += 1
        else:
            n_crowd += 1
        if role == 'wounded':
            wounded_at = p0
        if role == 'stretcher' and not any(b2[0] == 'prop' and 'PH_CROWD_' in b2[1] for b2 in figs):
            role = 'cover'                       # no wounded man in this shot to carry
        plans.append([b, kind, role, p0, z, yaw0])
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    ck = [l.split() for l in cam.read_text().splitlines() if l.startswith('key ')]
    k = ck[len(ck) // 2]
    camx, camy, camyaw, camfov = float(k[2]), float(k[3]), float(k[6]), float(k[8])
    ds = [math.hypot(p[0] - camx, p[1] - camy) for p in pts]
    # near limit: a man kneeling or lying there still shows above the bottom of the frame
    campit, camz = float(k[5]), float(k[4])
    zs = sorted(_pt(b[2][0])[2] - (36 if b[0] == 'prop' else 0) for b in figs if b[2]) or [0.0]
    gz = zs[len(zs) // 2]
    down = math.radians(campit + math.degrees(math.atan(math.tan(math.radians(camfov / 2)) * 0.75)))
    near = (camz - gz - 20) / math.tan(down) if down > 0.02 else 0.0
    Fig.view = (camx, camy, camyaw, camfov / 2 * 0.75, max(min(ds) * 0.9, 60.0, near), max(max(ds) * 1.25 + 40, near + 150))
    Fig.bounds = BOUNDS.get(act.stem, ((min(xs) - 120, min(ys) - 120), (max(xs) + 120, max(ys) + 120)))
    only = os.environ.get('CB_ONLY')          # test switch: 'actor' or 'crowd' only (fps attribution)
    for b, kind, role, p0, z, yaw0 in plans:
        if only and kind != only:
            if kind == 'crowd' and role == 'wounded':
                fallen.remove(b[1].split()[1]) if b[1].split()[1] in fallen else None
            continue
        f = Fig(kind, p0, yaw0, z, end, rng)
        d = math.hypot(p0[0] - danger[0], p0[1] - danger[1])
        for tb, bp in blasts:
            db = math.hypot(p0[0] - bp[0], p0[1] - bp[1])
            if db < REACT_R and role != 'wounded':
                f.blasts.append((tb + 0.15 + db / 900.0 + rng.uniform(0, 0.25), bp))
        f.blasts.sort()
        away = math.atan2(p0[1] - danger[1], p0[0] - danger[0])
        start = rng.uniform(0.2, 1.6)
        if role == 'wounded':
            if kind == 'crowd':
                fallen.append(b[1].split()[1])
                f.finish('fallen', yaw0)
            else:
                tb = next((t for t, bp in blasts if math.hypot(p0[0] - bp[0], p0[1] - bp[1]) < REACT_R), 0.0)
                f.hold(tb + 0.2, 'stand')
                f.finish('fallen')
        elif role == 'cover':
            f.hold(start, 'stand')
            a = away + rng.uniform(-0.7, 0.7)
            r = rng.uniform(140, 220)
            if f.move((p0[0] + math.cos(a) * r, p0[1] + math.sin(a) * r), rng.choice((RUN, JOG)), 'run'):
                pass
            f.finish('crouch' if kind == 'actor' else 'stand')
        elif role == 'gun':
            f.hold(start * 0.5, 'stand')
            a = math.atan2(danger[1] - p0[1], danger[0] - p0[0]) + rng.uniform(-1.2, 1.2)
            spot = (p0[0] + math.cos(a + math.pi / 2) * 90, p0[1] + math.sin(a + math.pi / 2) * 90)
            f.move(spot, RUN, 'run')
            face = math.degrees(math.atan2(danger[1] - f.p[1], danger[0] - f.p[0]))
            while f.t < end - 0.5 and len(f.keys) < MAX_KEYS - 3:
                if f.hold(rng.uniform(1.5, 3.0), 'crouch' if NO_AIM else 'crouch_aim', face):
                    f.hold(rng.uniform(1.0, 2.0), 'stand' if NO_AIM else 'aim', face + rng.uniform(-20, 20))
            f.finish('crouch' if NO_AIM else 'crouch_aim', face)
        elif role == 'fire':
            fire = min(fires, key=lambda q: math.hypot(q[0] - p0[0], q[1] - p0[1])) if fires else danger
            f.hold(start + 0.6, 'stand')
            a = math.atan2(p0[1] - fire[1], p0[0] - fire[0])
            f.move((fire[0] + math.cos(a) * 55, fire[1] + math.sin(a) * 55), WALK + rng.uniform(0, 40), 'walk')
            face = math.degrees(math.atan2(fire[1] - f.p[1], fire[0] - f.p[0]))
            f.hold(rng.uniform(2.0, 3.5), 'stand', face)
            f.finish('crouch' if kind == 'actor' else 'stand', face)
        elif role == 'stretcher':
            stretcher_team.append(f)
            tgt = wounded_at or (cx + 60, cy + 60)
            side = 1 if len(stretcher_team) == 1 else -1
            f.hold(start * 0.4, 'stand')
            f.move((tgt[0] + 24 * side, tgt[1] - 30), JOG, 'run')
            face = math.degrees(math.atan2(tgt[1] - f.p[1], tgt[0] - f.p[0]))
            f.hold(1.6 + 0.2 * side, 'crouch', face)
            out = (tgt[0] + math.cos(away) * 260 + 24 * side, tgt[1] + math.sin(away) * 260)
            f.move(out, WALK - 15, 'walk')       # carry him off (no carry animation: walk side by side)
            f.finish('stand')
        b[2][:] = f.lines()
    out = []
    for kind, head, keys in blocks:
        out.append(head)
        out += keys
    act.write_text('\n'.join(out) + '\n')
    return fallen


# Shots left out of the roll-out after a full run (fps or framing); see claude-cinematic-notes README
SKIP = set()


def rollout_shots(cine: Path, min_figures: int = 3):
    """Every shot with at least min_figures actors / crowd sprites, less SKIP."""
    out = []
    for act in sorted(cine.glob('SQ*.act')):
        t = act.read_text()
        n = len(re.findall(r'^actor ', t, flags=re.M)) + len(re.findall(r'^prop PH_CROWD_', t, flags=re.M))
        if (n >= min_figures or act.stem in PILOT) and act.stem not in SKIP:
            out.append(act.stem)
    return out


def set_crowd_fallen(bsp: Path, names) -> int:
    """crowdstate auto -> fallen for the named PH_CROWD sprites (rewrites the entity lump at the end)."""
    import struct
    if not names:
        return 0
    data = bytearray(bsp.read_bytes())
    version, off, size = struct.unpack_from('<iii', data)
    ents = data[off:off + size].decode('latin-1').rstrip('\0')
    n = 0
    parts = ents.split('}')
    for i, e in enumerate(parts):
        if any('"%s"' % nm.replace('PH_CROWD_', 'PH_IMPOSTER_') in e or '"%s"' % nm in e for nm in names):
            e2 = re.sub(r'"crowdstate" "[^"]*"', '"crowdstate" "fallen"', e)
            n += e2 != e
            parts[i] = e2
    payload = '}'.join(parts).encode('latin-1') + b'\0'
    data.extend(b'\0' * (-len(data) % 4))
    struct.pack_into('<ii', data, 4, len(data), len(payload))
    data.extend(payload)
    bsp.write_bytes(data)
    return n


if __name__ == '__main__':
    import shutil
    import sys
    import tempfile
    cine = Path(sys.argv[1])
    for s in sys.argv[2:] or PILOT:
        tmp = Path(tempfile.mkdtemp(dir='/dev/shm')) / f'{s}.act'
        shutil.copy2(cine / f'{s}.act', tmp)
        print('==', s, 'fallen crowd:', apply(tmp, cine / f'{s}.cam'))
        print(tmp.read_text())
