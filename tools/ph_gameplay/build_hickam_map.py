#!/usr/bin/env python3
"""dod_ph_hickam: a playable Pearl Harbor airfield (Hickam Field / Ford Island tarmac) for the
DoD GameCube port.

Written as a Valve-220 .map and compiled with SDHLT (sdHLCSG/BSP/VIS/RAD). Retail DoD textures
(dod_flugplatz.wad, dod_caen.wad) are embedded, so the BSP needs no map WAD on the disc. The sky
is the cinematic's ph_kloppenheim box and the ships use the film map's graybox m_wall11 hull look.

Layout (GoldSrc units, z up, 1 unit ~ 1 inch):
  north   three corrugated hangars with open fronts (cover from strafing runs), US spawns
  middle  the concrete tarmac apron with sandbag revetments, crates and a fuel dump
  east    the control tower
  south   a quay and the harbour water, two battleship silhouettes, Imperial Japan spawns
The air raid (src/dod_airraid.cpp) flies its strafing runs inside info_ph_airraid's radius and
ceiling, which stay inside the sky box.

usage: build_hickam_map.py OUT.map [--compile OUTDIR]
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

DOD = Path('/home/tim/snap/steam/common/.local/share/Steam/steamapps/common/Half-Life/dod')
SDHLT = Path(os.environ.get('SDHLT', '/home/tim/.local/share/mohaa-gc/sdhlt/SDHLT/tools'))
MAP_NAME = 'dod_ph_hickam'

HALF = 4096          # world half extent (sky walls just outside)
CEIL = 3072          # sky ceiling
QUAY_Y = -2560       # land ends here, harbour water south of it
WATER_TOP = -24
SEABED = -224

brushes: list[str] = []
entities: list[dict] = []


def box(x0, y0, z0, x1, y1, z1, tex, scale=1.0, top=None, side=None):
    """An axis-aligned box brush; top/side override the texture of the +z face / the vertical faces."""
    t_top = top or tex
    t_bot = tex
    t_side = side or tex
    s = f'{scale:g} {scale:g}'
    f = [
        f'( 0 0 {z1} ) ( -64 0 {z1} ) ( 0 64 {z1} ) {t_top} [ 1 0 0 0 ] [ 0 -1 0 0 ] 0 {s}',
        f'( 0 {y1} 0 ) ( -64 {y1} 0 ) ( 0 {y1} -64 ) {t_side} [ 1 0 0 0 ] [ 0 0 -1 0 ] 0 {s}',
        f'( 0 0 {z0} ) ( -64 0 {z0} ) ( 0 -64 {z0} ) {t_bot} [ 1 0 0 0 ] [ 0 -1 0 0 ] 0 {s}',
        f'( 0 {y0} 0 ) ( -64 {y0} 0 ) ( 0 {y0} 64 ) {t_side} [ 1 0 0 0 ] [ 0 0 -1 0 ] 0 {s}',
        f'( {x1} 0 0 ) ( {x1} -64 0 ) ( {x1} 0 64 ) {t_side} [ 0 1 0 0 ] [ 0 0 -1 0 ] 0 {s}',
        f'( {x0} 0 0 ) ( {x0} -64 0 ) ( {x0} 0 -64 ) {t_side} [ 0 1 0 0 ] [ 0 0 -1 0 ] 0 {s}',
    ]
    assert x0 < x1 and y0 < y1 and z0 < z1, (x0, y0, z0, x1, y1, z1)
    return '{\n' + '\n'.join(f) + '\n}'


def world(*a, **k):
    brushes.append(box(*a, **k))


def ent(classname, origin=None, **keys):
    e = {'classname': classname}
    if origin is not None:
        e['origin'] = '%d %d %d' % origin
    e.update({k: str(v) for k, v in keys.items()})
    entities.append(e)


def shell():
    """Sky walls and ceiling, 32 thick, just outside +-HALF."""
    T = 32
    H, C = HALF, CEIL
    world(-H - T, -H - T, SEABED - 64, H + T, H + T, SEABED - 32, 'sky')        # floor under everything
    world(-H - T, -H - T, C, H + T, H + T, C + T, 'sky')
    world(-H - T, -H - T, SEABED - 32, -H, H + T, C, 'sky')
    world(H, -H - T, SEABED - 32, H + T, H + T, C, 'sky')
    world(-H, -H - T, SEABED - 32, H, -H, C, 'sky')
    world(-H, H, SEABED - 32, H, H + T, C, 'sky')


def ground():
    H = HALF
    # bedrock under the island and the harbour bottom
    world(-H, -H, SEABED - 32, H, H, SEABED, 'tel-gnd03', scale=4)
    # land: dirt margins around a concrete apron (separate brushes, all tops at z 0)
    AX0, AX1, AY0, AY1 = -2816, 2816, -2304, 1792
    world(-H, QUAY_Y, SEABED, H, AY0, 0, 'kl_demogr1', scale=2, side='M_bunkcrete8')
    world(-H, AY1, SEABED, H, H, 0, 'kl_demogr1', scale=2)
    world(-H, AY0, SEABED, AX0, AY1, 0, 'kl_demogr1', scale=2)
    world(AX1, AY0, SEABED, H, AY1, 0, 'kl_demogr1', scale=2)
    world(AX0, AY0, SEABED, AX1, AY1, 0, 'kl_floogrind1d', scale=2)
    # quay wall face toward the water is the -y side of the first strip (M_bunkcrete8)
    # harbour water
    world(-H, -H, SEABED, H, QUAY_Y, WATER_TOP, '!K_water1', scale=2)


def hangar(cx, y0, w=768, d=640, h=384):
    """Open-fronted (south) hangar: back wall, two side walls, roof, front header."""
    x0, x1, y1 = cx - w // 2, cx + w // 2, y0 + d
    T = 32
    wall, roof = 'kl_corrugated1', 'kl_corrugated3'
    world(x0, y1 - T, 0, x1, y1, h, wall)                       # back
    world(x0, y0, 0, x0 + T, y1 - T, h, wall)                   # west
    world(x1 - T, y0, 0, x1, y1 - T, h, wall)                   # east
    world(x0 - 32, y0 - 32, h, x1 + 32, y1 + 32, h + T, roof)   # roof slab with eaves
    world(x0 + T, y0, h - 96, x1 - T, y0 + T, h, 'kl_corruged4')  # front header over the door
    # a raised ridge so the roofline is not a flat slab
    world(x0, y0 + d // 2 - 64, h + T, x1, y0 + d // 2 + 64, h + T + 48, roof)
    # work benches and crates inside (cover)
    world(x0 + 96, y1 - 160, 0, x0 + 288, y1 - 96, 40, 'c2_wood')
    world(x1 - 224, y1 - 224, 0, x1 - 160, y1 - 160, 64, 'fd_kami9_door')
    world(x1 - 224, y1 - 288, 0, x1 - 160, y1 - 224, 64, 'fd_kami9_door')


def revetment(cx, cy, open_side='s', w=320, d=256, h=56, t=40):
    """U of sandbag-height walls; open_side is the gap."""
    x0, x1, y0, y1 = cx - w // 2, cx + w // 2, cy - d // 2, cy + d // 2
    tex = 'M_bunkcrete8'
    sides = {
        'n': (x0, y1 - t, x1, y1), 's': (x0, y0, x1, y0 + t),
        'w': (x0, y0, x0 + t, y1), 'e': (x1 - t, y0, x1, y1),
    }
    for k, (a, b, c, e) in sides.items():
        if k != open_side:
            world(a, b, 0, c, e, h, tex)


def gun_pit(cx, cy, open_side='n', r=96, h=40, t=24):
    """Sandbag ring around a manned .30 cal AA gun (ph_aa_gun) on a post; open toward open_side."""
    tex = 'M_bunkcrete8'
    sides = {
        'n': (cx - r, cy + r - t, cx + r, cy + r), 's': (cx - r, cy - r, cx + r, cy - r + t),
        'w': (cx - r, cy - r + t, cx - r + t, cy + r - t), 'e': (cx + r - t, cy - r + t, cx + r, cy + r - t),
    }
    for k, (a, b, c, e) in sides.items():
        if k != open_side:
            world(a, b, 0, c, e, h, tex)
    world(cx - 8, cy - 8, 0, cx + 8, cy + 8, 32, 'M_bunkcrete8')   # pedestal
    yaw = {'n': 270, 's': 90, 'w': 0, 'e': 180}[open_side]          # the gun faces away from the gap
    ent('ph_aa_gun', (cx, cy, 40), angles=f'0 {yaw} 0')


def crate_stack(x, y, n=2, s=64):
    for i in range(n):
        world(x + i * s, y, 0, x + (i + 1) * s, y + s, s, 'fd_kami9_door')
    world(x + s // 2, y, s, x + s // 2 + s, y + s, 2 * s, 'fd_kami9_door')


def tower(cx, cy):
    world(cx - 128, cy - 128, 0, cx + 128, cy + 128, 352, 'M_bunkcrete8', top='kl_corrugated3')
    world(cx - 160, cy - 160, 352, cx + 160, cy + 160, 368, 'M_bunkcrete8')
    world(cx - 144, cy - 144, 368, cx + 144, cy + 144, 464, 'kl_yellow2_b1')
    world(cx - 176, cy - 176, 464, cx + 176, cy + 176, 480, 'kl_corrugated3')
    world(cx - 8, cy - 8, 480, cx + 8, cy + 8, 640, 'M_bunkcrete8')   # mast


def fuel_dump(cx, cy):
    for i in range(3):
        for j in range(2):
            x, y = cx + i * 96, cy + j * 96
            world(x, y, 0, x + 64, y + 64, 72, 'kl_redngrey1')


def battleship(cx, cy, length=1792, beam=224):
    """Graybox battleship in the film map's m_wall11 hull look, bow toward +x."""
    x0, x1 = cx - length // 2, cx + length // 2
    y0, y1 = cy - beam // 2, cy + beam // 2
    hull = 'm_wall11'
    world(x0 + 96, y0, SEABED + 32, x1 - 96, y1, 72, hull, top='c2_wood')
    world(x1 - 96, y0 + 48, SEABED + 32, x1, y1 - 48, 72, hull, top='c2_wood')   # bow
    world(x0, y0 + 40, SEABED + 32, x0 + 96, y1 - 40, 64, hull, top='c2_wood')   # stern
    world(cx - 256, y0 + 48, 72, cx + 192, y1 - 48, 200, hull)                   # superstructure
    world(cx - 160, y0 + 72, 200, cx + 96, y1 - 72, 296, hull)                   # bridge
    world(cx - 40, cy - 24, 296, cx + 8, cy + 24, 520, hull)                     # tripod mast
    world(cx - 72, cy - 56, 520, cx + 40, cy + 56, 584, hull)                    # fire-control top
    world(cx + 260, cy - 24, 72, cx + 330, cy + 24, 236, hull)                   # funnel
    for tx in (x1 - 420, x1 - 640, x0 + 360, x0 + 580):                         # turrets + barrels
        world(tx - 72, cy - 72, 72, tx + 72, cy + 72, 136, hull)
        sgn = 1 if tx > cx else -1
        bx0, bx1 = (tx + 64, tx + 288) if sgn > 0 else (tx - 288, tx - 64)
        world(bx0, cy - 40, 96, bx1, cy - 24, 112, hull)
        world(bx0, cy + 24, 96, bx1, cy + 40, 112, hull)


def build():
    shell()
    ground()
    for cx in (-1792, 0, 1792):
        hangar(cx, 2048)
    tower(2816, 1024)
    # revetments across the apron: open toward the hangars so a player can run in from spawn
    for (x, y, o) in ((-1536, 640, 'n'), (0, 896, 'n'), (1536, 640, 'n'),
                      (-2048, -768, 'e'), (-640, -512, 'n'), (768, -640, 'n'), (2048, -768, 'w'),
                      (-1280, -1664, 's'), (1280, -1664, 's')):
        revetment(x, y, o)
    for (x, y) in ((-384, 192), (448, 1344), (-2432, 1216), (2304, 96), (-96, -1408), (1856, -1984)):
        crate_stack(x, y)
    fuel_dump(-2816 - 256, -1536)
    # quay bollards and the harbour fleet
    for x in range(-3584, 3585, 896):
        world(x - 16, QUAY_Y + 32, 0, x + 16, QUAY_Y + 64, 32, 'M_bunkcrete8')
    battleship(-1600, -3328)
    battleship(1700, -3520)

    ent('worldspawn', None, wad='', mapversion=220, skyname='ph_kloppenheim', MaxRange=12000,
        message='Pearl Harbor - Hickam Field', newunit=1)
    ent('light_environment', (0, 0, 1024), angles='-55 135 0', pitch=-55,
        _light='255 238 205 340', _diffuse_light='150 175 210 90')
    # Allies (US) spawn in and in front of the hangars, facing the apron (south)
    sp = 0
    for cx in (-1792, 0, 1792):
        for dx in (-192, 0, 192):
            for dy in (2240, 2496):
                ent('info_player_allies', (cx + dx, dy, 40), angles='0 270 0')
                sp += 1
    # Imperial Japan (Axis side) comes ashore on the quay, facing north
    for x in range(-2816, 2817, 512):
        for dy in (-2432, -2240):
            ent('info_player_axis', (x, dy, 40), angles='0 90 0')
    ent('info_player_observer', (0, -1600, 900), angles='20 90 0')
    ent('info_doddetect', (0, 0, 512), detect_allies_respawnfactor='1', detect_axis_respawnfactor='1',
        detect_allies_infinite='1', detect_axis_infinite='1')
    # three flags for ordinary US vs Japan play (dod_control_point, the rules bridge's 128-unit capture)
    for i, (name, org) in enumerate((('POINT_TARMAC', (0, -128, 8)), ('POINT_TOWER', (2560, 704, 8)),
                                     ('POINT_FUEL', (-2816, -1216, 8))), 1):
        ent('dod_control_point', org, targetname=f'cp{i}', point_index=i, point_name=name,
            point_group='objectives', point_default_owner=0, point_can_allies_touch=1, point_can_axis_touch=1,
            point_reset_model='models/mapmodels/flags.mdl', point_allies_model='models/mapmodels/flags.mdl',
            point_axis_model='models/mapmodels/flags.mdl', point_reset_model_bodygroup=3,
            point_allies_model_bodygroup=1, point_axis_model_bodygroup=0,
            point_hud_icon_allies=4, point_hud_icon_axis=5, point_hud_icon_neutral=3,
            point_points_for_cap=10, point_pointvalue=1)
    ent('dod_control_point_master', (0, 0, 600), cpm_group='objectives', point_give_delay_time=20)
    # manned .30 cal AA guns: two in front of the hangars, one by the tower, one at the quay
    for (x, y, o) in ((-896, 1536, 'n'), (896, 1536, 'n'), (2304, 640, 'n'), (0, -1984, 'n')):
        gun_pit(x, y, o)
    # the air raid's arena: strafing runs stay inside this radius and under this ceiling
    ent('info_ph_airraid', (0, -256, 0), radius=3700, ceiling=2700, floor=0)


def write_map(path: Path):
    out = []
    w = entities[0]
    out.append('{')
    for k, v in w.items():
        out.append(f'"{k}" "{v}"')
    out.extend(brushes)
    out.append('}')
    for e in entities[1:]:
        out.append('{')
        for k, v in e.items():
            out.append(f'"{k}" "{v}"')
        out.append('}')
    path.write_text('\n'.join(out) + '\n')


def compile_map(mapfile: Path, outdir: Path):
    work = mapfile.parent
    wads = [DOD / 'dod_flugplatz.wad', DOD / 'dod_caen.wad']
    wadcfg = work / 'wad.cfg'
    stem = mapfile.stem
    env = dict(os.environ)
    run = lambda args: subprocess.run(args, cwd=work, check=True, env=env)
    # wadinclude every WAD: textures live in the BSP, no map WAD needed on the disc
    csg = [str(SDHLT / 'sdHLCSG'), '-nowadtextures', '-wadautodetect']
    # SDHLT reads "wad" from worldspawn; write the absolute paths in
    text = mapfile.read_text().replace('"wad" ""', '"wad" "%s"' % ';'.join(str(p) for p in wads), 1)
    mapfile.write_text(text)
    run([*csg, '-wadinclude', 'dod_flugplatz', '-wadinclude', 'dod_caen', stem])
    run([str(SDHLT / 'sdHLBSP'), stem])
    run([str(SDHLT / 'sdHLVIS'), '-full', stem])
    run([str(SDHLT / 'sdHLRAD'), '-extra', '-bounce', '4', '-smooth', '60', '-chop', '96', stem])
    outdir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(work / f'{stem}.bsp', outdir / f'{stem}.bsp')
    print('compiled', outdir / f'{stem}.bsp', (outdir / f'{stem}.bsp').stat().st_size, 'bytes')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('out', type=Path)
    ap.add_argument('--compile', type=Path)
    a = ap.parse_args()
    build()
    a.out.parent.mkdir(parents=True, exist_ok=True)
    write_map(a.out)
    print('wrote', a.out, len(brushes), 'brushes', len(entities), 'entities')
    if a.compile:
        compile_map(a.out, a.compile)


if __name__ == '__main__':
    main()
