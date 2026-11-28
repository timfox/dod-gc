"""Refit the short cut onto the Harbor fleet map (chart frame), shot by shot, with a subject per shot.

refit.py carried a shot across by the landmark nearest the camera's aim. That breaks where the v29
film map staged a shot in the wrong zone (v29's loc_for() matched "ward" inside "toward", so four
Arizona shots were framed on the Ward graybox) and where a v29 zone has no place on the chart map
(the carrier, the harbour entrance, Opana, the outlying airfields). Here every shot names:

    SUBJECT  where it is on the chart map (a landmark),
    ANCHOR   the v29 point the shot was framed around (a ship, or the v29 zone it was staged in),

and the camera, cast, fx and props are carried across relative to the anchor: scaled by the metres
ratio, rotated to the chart's Battleship Row heading and re-anchored on the subject.
Shots whose place does not exist on the chart map are listed in MISSING and left as they are.

usage: refit2.py SRC_FILM DST_FILM [SHOT ...]      (all shots in PLAN when none given; DST is rebuilt)
"""
from __future__ import annotations

import json
import math
import shutil
import sys
from pathlib import Path

SCALE = 3.0 / 5.46
ROW_DEG = math.degrees(math.atan2(588 - (-84), 1536 - 732))     # California -> Nevada in the chart


def chart(px, py):
    return ((px - 2100) * 3.0, (1060 - py) * 3.0)


# subjects on the chart map (world units)
# the fleet renderer's berths (ref/gx/fleet_berths.h, Codex's fleet build): where each ship is drawn
BERTHS = [(750.0, -306.0), (1540.0, 320.0), (696.0, -582.0), (1536.0, 588.0), (1390.0, -300.0), (732.0, -84.0),
          (999.0, 138.0), (1050.0, 90.0), (1188.0, 288.0), (1242.0, 240.0), (1413.0, 390.0),
          (600.0, -540.0)]   # 11: Pennsylvania off the Navy Yard (the chart map has no dock basin) (engine NM11, the Arizona's views)
SUBJECTS = {
    'Arizona': (1540.0, 320.0), 'Oklahoma': (1050.0, 90.0), 'West Virginia': (1242.0, 240.0),
    'California': (732.0, -84.0), 'Nevada': (1536.0, 588.0), 'Maryland': (999.0, 138.0),
    'Tennessee': (1188.0, 288.0), 'Ford Island': (570.0, 300.0), 'Luke Field': chart(2222, 966),
    'Dry Dock': (600.0, -540.0), 'Harbour sky': (940.0, 1257.0),   # SQ07_SH102 chase path centred on the map 'Navy Yard piers': chart(2490, 1270), 'North bank': chart(2500, 420),
}
# v29 anchors: the ships on its straight Battleship Row and the centres of its staged zones
V29 = {
    'Arizona': (-700.0, -1050.0), 'Oklahoma': (0.0, -1050.0), 'West Virginia': (690.0, -1050.0),
    'California': (1380.0, -1050.0), 'Nevada dock': (2000.0, -2150.0), 'Ford Island': (0.0, -120.0),
    'ward': (-1200.0, 2000.0), 'airfield': (2350.0, 500.0), 'north_shore': (0.0, 1450.0),
    'rescue': (-1700.0, -1500.0), 'aftermath': (0.0, -2500.0), 'carrier': (-2350.0, 2450.0),
    'sky102': (4560.0, 2160.0),     # the middle of the SQ07_SH102 dogfight chase path
}
# chase-camera shots: the camera follows the planes, so the rail is moved rigidly (scaled, turned)
# instead of being aimed at the subject; their aircraft cards are scaled by SCALE too (build switch
# PH_HARBOR_AIR_SCALE_BY) so the plane keeps its size in frame
RIGID = {'SQ07_SH102'}
SHIPS = ('Arizona', 'Oklahoma', 'West Virginia', 'California')

# shot: (subject, v29 anchor or 'ship' for the v29 ship nearest the aim). Harbour and Battleship Row
# first (milestone 1); the rest follow.
PLAN = {
    # Battleship Row (v29 battleship_row zone)
    'SQ05_SH001': ('Oklahoma', 'Ford Island'), 'SQ05_SH002': ('Arizona', 'ship'),
    'SQ05_SH004': ('Arizona', 'ship'), 'SQ05_SH005': ('West Virginia', 'West Virginia'),
    'SQ05_SH006': ('Oklahoma', 'Oklahoma'), 'SQ05_SH008': ('Ford Island', 'West Virginia'),
    'SQ05_SH009': ('Oklahoma', 'Oklahoma'), 'SQ05_SH010': ('Oklahoma', 'Ford Island'),
    'SQ05_SH011': ('Arizona', 'Arizona'), 'SQ06_SH001': ('Arizona', 'Arizona'),
    'SQ06_SH004': ('Arizona', 'Oklahoma'), 'SQ06_SH006': ('Arizona', 'West Virginia'),
    'SQ06_SH008': ('Oklahoma', 'Ford Island'), 'SQ06_SH011': ('Arizona', 'Arizona'),
    'SQ08_SH007': ('Nevada', 'Oklahoma'), 'SQ10_SH002': ('Nevada', 'West Virginia'),
    'SQ12_SH003': ('Arizona', 'Oklahoma'), 'SQ12_SH006': ('Oklahoma', 'Arizona'),
    # Battleship Row shots v29 framed on the Ward graybox ("toward" matched "ward")
    'SQ05_SH003': ('West Virginia', 'ward'), 'SQ06_SH002': ('Arizona', 'ward'),
    'SQ06_SH003': ('Arizona', 'ward'), 'SQ06_SH005': ('Arizona', 'ward'), 'SQ06_SH007': ('Arizona', 'ward'),
    'SQ09_SH004': ('Ford Island', 'ward'), 'SQ09_SH006': ('Nevada', 'ward'),
    'SQ10_SH008': ('Dry Dock', 'ward'),
    # rescue in the harbour
    'SQ08_SH003': ('Arizona', 'rescue'), 'SQ08_SH004': ('West Virginia', 'rescue'),
    'SQ12_SH001': ('Arizona', 'rescue'), 'SQ12_SH004': ('Ford Island', 'rescue'),
    'SQ12_SH010': ('Arizona', 'rescue'),
    # Navy Yard, dry dock, Nevada
    'SQ08_SH008': ('Nevada', 'Nevada dock'), 'SQ09_SH007': ('Nevada', 'Nevada dock'),
    'SQ10_SH001': ('Nevada', 'Nevada dock'), 'SQ10_SH003': ('Dry Dock', 'Nevada dock'),
    'SQ10_SH004': ('Dry Dock', 'Nevada dock'), 'SQ10_SH006': ('Nevada', 'Nevada dock'),
    'SQ10_SH007': ('Dry Dock', 'Nevada dock'), 'SQ10_SH009': ('Dry Dock', 'Nevada dock'),
    'SQ10_SH010': ('Dry Dock', 'Nevada dock'), 'SQ12_SH005': ('Dry Dock', 'Nevada dock'),
    # harbour wides
    'SQ12_SH008': ('Ford Island', 'carrier'),
    # aerial wides staged over the harbour for the hybrid cut (27 Nov)
    'SQ09_SH002': ('Ford Island', 'north_shore'), 'SQ09_SH005': ('Ford Island', 'north_shore'),
    'SQ11_SH001': ('Arizona', 'airfield'), 'SQ11_SH002': ('Ford Island', 'airfield'),
    'SQ11_SH004': ('Ford Island', 'airfield'),
    # 28 Nov: the last wides moved for the 7-change cut (SQ04 morning block, SQ07 dogfight pair)
    'SQ04_SH001': ('Ford Island', 'airfield'), 'SQ04_SH003': ('Oklahoma', 'north_shore'),
    'SQ04_SH005': ('Ford Island', 'Oklahoma'), 'SQ04_SH007': ('Arizona', 'airfield'),
    'SQ07_SH008': ('Ford Island', 'airfield'), 'SQ07_SH102': ('Harbour sky', 'sky102'),
}
# the v29 zones with no place on the chart map (it covers the harbour, about 2.3 x 1.7 km)
MISSING = {
    'SQ01_SH001': 'carrier force at sea', 'SQ01_SH003': 'carrier deck', 'SQ01_SH004': 'carrier deck',
    'SQ01_SH005': 'carrier force at sea', 'SQ01_SH006': 'carrier force at sea',
    'SQ08_SH001': 'carrier deck (first wave lands back)',
    'SQ02_SH001': 'harbour entrance (USS Ward)', 'SQ02_SH004': 'harbour entrance (USS Ward)',
    'SQ02_SH005': 'harbour entrance (USS Ward)', 'SQ03_SH003': 'Opana radar station',
    'SQ04_SH004': 'Wheeler Field', 'SQ07_SH001': 'Wheeler Field', 'SQ07_SH002': 'Hickam Field',
    'SQ07_SH003': 'Ewa Field', 'SQ07_SH004': 'Kaneohe', 'SQ07_SH005': 'airfield AA (Hickam/Wheeler)',
    'SQ07_SH007': 'airfield (fighter takeoff, Haleiwa/Wheeler)', 'SQ07_SH009': 'airfield (medical aid)',
    'SQ07_SH010': 'airfield after strike', 'SQ07_SH101': 'Wheeler Field (strafe chase)',
    'SQ07_SH103': 'Wheeler Field (ground spectator)',
}
Z_FLOOR = 40.0
GROUND_104 = dict(cam=(700.0, 140.0, 64.0), centre=(1250.0, 380.0, 380.0), gun=(660.0, 100.0), ground=24.0)
ORBIT = {}
STRIP_CAST = True       # 27 Nov hybrid plan: the harbour map carries wide shots only, no men
# hand framing (contact sheet 27 Nov): camera distance band and height cap per shot
# sky shots look above their subject: aim height per shot (units)
AIM_Z = {'SQ11_SH004': 260.0, 'SQ09_SH005': 700.0, 'SQ11_SH001': 320.0, 'SQ07_SH008': 500.0}
SHOT_DIST = {
    'SQ05_SH001': (650.0, 900.0, 70.0),    # torpedo run: low over the water at Battleship Row
    'SQ05_SH010': (700.0, 900.0, 60.0),    # rescue: back off the pier pilings
    'SQ06_SH006': (550.0, 750.0, 60.0),    # reaction from shore: closer on the Arizona
    'SQ06_SH008': (600.0, 800.0, 55.0),    # Oklahoma capsizes: side-on, low
    'SQ10_SH010': (700.0, 950.0, 80.0),    # Pennsylvania: too close read as a pale ghost view
}
AIM, AIM_NEAR, AIM_FAR, SUBJECT_Z, MAX_PITCH = True, 480.0, 1500.0, 15.0, 14.0   # every key looks at the subject


def aim_point(cam_key):
    t, x, y, z, pitch, yaw = cam_key[:6]
    d = (z - 20.0) / math.tan(math.radians(pitch)) if pitch > 1.0 else 1500.0
    d = max(300.0, min(d, 4000.0))
    return (x + math.cos(math.radians(yaw)) * d, y + math.sin(math.radians(yaw)) * d)


def anchor_of(cam_keys, anchor):
    if anchor != 'ship':
        return V29[anchor]
    ax, ay = aim_point(cam_keys[len(cam_keys) // 2])
    return min((V29[s] for s in SHIPS), key=lambda p: math.dist((ax, ay), p))


def mapper(v, c):
    r = math.radians(ROW_DEG)
    cs, sn = math.cos(r), math.sin(r)

    def xy(x, y):
        dx, dy = (x - v[0]) * SCALE, (y - v[1]) * SCALE
        return c[0] + cs * dx - sn * dy, c[1] + sn * dx + cs * dy
    return xy


def cam_z(v):
    return max(Z_FLOOR, v * SCALE)


def cast_z(v):
    """v29 floors (deck 75, airfield 36, rescue boats 8) onto the chart map (deck 19, land 24, water)."""
    if v >= 60:
        return 20.0
    if v >= 20:
        return 24.0
    return max(0.0, v * SCALE)


def fx_z(v):
    return max(Z_FLOOR, v * SCALE) if v > 60 else max(0.0, v * SCALE)


def intruders(cams, subject_xy):
    """How badly other ships crowd the view: a ship nearer than the subject and inside the lens, or
    any ship within 320 units of the camera (the fleet's low tiers show as grey silhouettes up close)."""
    bad = 0.0
    for x, y, yaw in cams:
        ds = math.dist((x, y), subject_xy)
        for b in BERTHS:
            if math.dist(b, subject_xy) < 60.0:
                continue
            d = math.dist((x, y), b)
            ang = abs((math.degrees(math.atan2(b[1] - y, b[0] - x)) - yaw + 180.0) % 360.0 - 180.0)
            if d < 320.0:
                bad += 3.0
            elif d < ds * 0.9 and ang < 34.0:
                bad += 1.0
    return bad / max(1, len(cams))


def orbit(x, y, c, deg):
    r = math.radians(deg)
    dx, dy = x - c[0], y - c[1]
    return c[0] + dx * math.cos(r) - dy * math.sin(r), c[1] + dx * math.sin(r) + dy * math.cos(r)


def refit_shot(src: Path, dst: Path, shot: str):
    subject, anchor = PLAN[shot]
    cam_lines = (src / f'{shot}.cam').read_text().splitlines()
    keys = [list(map(float, l.split()[1:9])) for l in cam_lines if l.startswith('key ')]
    av = anchor_of(keys, anchor)
    xy = mapper(av, SUBJECTS[subject])
    out = []
    for l in cam_lines:
        w = l.split()
        if w and w[0] == 'key':
            x, y = xy(float(w[2]), float(w[3]))
            z = cam_z(float(w[4]))
            if AIM and shot not in RIGID:   # look at the subject, from 260-1400 units away
                sx, sy = SUBJECTS[subject]
                dx, dy = sx - x, sy - y
                d = math.hypot(dx, dy) or 1.0
                near, far, zcap = SHOT_DIST.get(shot, (AIM_NEAR, AIM_FAR, 1e9))
                want = max(near, min(d, far))
                z = min(z, zcap)
                x, y = sx - dx / d * want, sy - dy / d * want
                aim_z = AIM_Z.get(shot, SUBJECT_Z)
                z = min(z, aim_z + math.tan(math.radians(MAX_PITCH)) * want)   # no steep look-downs
                z = max(z, Z_FLOOR)
                w[5] = '%.2f' % math.degrees(math.atan2(z - aim_z, want))
                w[6] = '%.2f' % math.degrees(math.atan2(dy, dx))
            else:
                w[6] = '%.2f' % (float(w[6]) + ROW_DEG)
            w[2], w[3], w[4] = '%.1f' % x, '%.1f' % y, '%.1f' % z
            l = ' '.join(w)
        out.append(l)
    if AIM and shot not in RIGID:           # turn the whole rail about the subject to clear the other ships
        sxy = SUBJECTS[subject]
        rows = [l.split() for l in out]
        keys_ = [(float(w[2]), float(w[3])) for w in rows if w and w[0] == 'key']
        best = None
        for deg in sorted(range(-180, 181, 15), key=abs):
            cams = []
            for x, y in keys_:
                nx, ny = orbit(x, y, sxy, deg)
                cams.append((nx, ny, math.degrees(math.atan2(sxy[1] - ny, sxy[0] - nx))))
            score = intruders(cams, sxy) + abs(deg) / 900.0
            if best is None or score < best[0]:
                best = (score, deg)
        deg = best[1]
        for w in rows:
            if w and w[0] == 'key':
                nx, ny = orbit(float(w[2]), float(w[3]), sxy, deg)
                w[2], w[3] = '%.1f' % nx, '%.1f' % ny
                w[6] = '%.2f' % math.degrees(math.atan2(sxy[1] - ny, sxy[0] - nx))
        out = [' '.join(w) if w and w[0] == 'key' else l for w, l in zip(rows, out)]
        ORBIT[shot] = deg
    (dst / f'{shot}.cam').write_text('\n'.join(out) + '\n')
    out = []
    rot = ORBIT.get(shot, 0)
    sxy = SUBJECTS[subject]
    base_xy = xy
    xy = lambda x, y: orbit(*base_xy(x, y), sxy, rot)
    in_actor = False
    for l in (src / f'{shot}.act').read_text().splitlines():
        w = l.split()
        if w[:1] in (['actor'], ['prop'], ['fx']):
            in_actor = w[0] == 'actor'
        if STRIP_CAST and (w[:1] == ['actor'] or (in_actor and w[:1] == ['key'])):
            continue                         # people stay on the old map (they are 20-40x too big here)
        if w and w[0] in ('key', 'pkey'):
            x, y = xy(float(w[2]), float(w[3]))
            z = float(w[4])
            w[2], w[3], w[4] = '%.1f' % x, '%.1f' % y, '%.1f' % (cast_z(z) if w[0] == 'key' else cam_z(z))
            if w[0] == 'key' and w[5] != '-':
                w[5] = '%.1f' % (float(w[5]) + ROW_DEG + rot)
            elif w[0] == 'pkey' and len(w) > 5 and w[5] not in ('-',):
                try:
                    w[5] = '%.1f' % (float(w[5]) + ROW_DEG + rot)
                except ValueError:
                    pass
            l = ' '.join(w)
        elif w and w[0] == 'fx':
            x, y = xy(float(w[3]), float(w[4]))
            w[3], w[4], w[5] = '%.1f' % x, '%.1f' % y, '%.1f' % fx_z(float(w[5]))
            if w[2] == 'tracer':
                x2, y2 = xy(float(w[6]), float(w[7]))
                w[6], w[7], w[8] = '%.1f' % x2, '%.1f' % y2, '%.1f' % fx_z(float(w[8]))
            elif len(w) > 6:
                w[6] = '%.2f' % (float(w[6]) * max(0.6, SCALE))
            l = ' '.join(w)
        out.append(l)
    if subject == 'Dry Dock':               # the yard burns around the Pennsylvania (smoke columns, two blasts)
        dur = max(float(l.split()[1]) for l in cam_lines if l.startswith('key '))
        px, py = SUBJECTS['Dry Dock']
        t, k = 0.3, 0
        while t < dur:
            ox, oy = ((-70, 40), (60, -30), (10, 80), (-40, -70))[k % 4]
            out.append('fx %.3f smoke %.1f %.1f 40.0 %.2f 2' % (t, px + ox, py + oy, 0.9 + 0.1 * (k % 3)))
            t += 2.6; k += 1
        for tb, (ox, oy) in ((1.8, (30, 50)), (dur * 0.6, (-50, -20))):
            if tb < dur:
                out.append('fx %.3f explosion %.1f %.1f 40.0 0.55 1' % (tb, px + ox, py + oy))
    (dst / f'{shot}.act').write_text('\n'.join(out) + '\n')
    return subject, anchor, av


def main():
    src_film, dst_film = Path(sys.argv[1]), Path(sys.argv[2])
    shots = sys.argv[3:] or list(PLAN)
    if not sys.argv[3:]:
        if dst_film.exists():
            shutil.rmtree(dst_film)
        shutil.copytree(src_film, dst_film, symlinks=True)
    record = dst_film / 'newmap_refit.json'
    done = json.loads(record.read_text()) if record.exists() else {}
    for shot in shots:
        subject, anchor, av = refit_shot(src_film / 'cine', dst_film / 'cine', shot)
        done[shot] = dict(subject=subject, anchor=anchor, v29=av, chart=SUBJECTS[subject], orbit=ORBIT.get(shot, 0))
        print(shot, '->', subject, 'from', anchor)
    record.write_text(json.dumps(done, indent=1))
    if not sys.argv[3:]:
        # SQ07_SH104, the ground spectator at the harbour: restaged on Ford Island's east shore,
        # the fight over Battleship Row (air_spectator.write_ground_shot, as in recut_short.py)
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
        import air_spectator as spec
        g = GROUND_104
        seed = spec.pick_ground_seed(g['cam'], g['centre'], 25.0)
        info = spec.write_ground_shot(dst_film / 'cine', 'SQ07_SH104', g['cam'], g['centre'], 25.0, seed,
                                      gun_pos=g['gun'], ground_z=g['ground'], filmgc=True)
        print('SQ07_SH104 restaged on the harbour', info)
    print('not on the chart map (left as they are):')
    for s, why in MISSING.items():
        print(' ', s, why)


if __name__ == '__main__':
    main()
