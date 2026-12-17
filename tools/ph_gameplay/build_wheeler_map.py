#!/usr/bin/env python3
"""dod_ph_wheeler: Wheeler Field, the Army fighter base in central Oahu, for the DoD GameCube port's air raid.

The film's own Wheeler set (tools/pearl_harbor/stage_wheeler_runway.py) is part of the island-scale cinematic map:
its runway is 850 x 170 units, a miniature, so it does not fit a playable map. This map is built the way
dod_ph_hickam is (Valve-220 .map, SDHLT, the same helpers and retail DoD textures embedded) with the airfield's
known layout: a long concrete flight line in front of a row of big hangars, with the P-40s and P-36s parked on it
wingtip to wingtip, as they were that morning, grass and dirt all round, the base buildings to the south.

Layout (GoldSrc units, z up):
  north   four hangars, US spawns in front of them
  middle  the concrete flight line; eight parked fighters (ph_parked_plane, P-40B and P-36C cards) that strafing
          and bombs destroy
  south   barracks blocks, a water tower, the fuel dump; Imperial Japan spawns past them for objective play
  east    the control tower
Three manned AA gun pits face the flight line. No harbour: the raid arena's floor is the field.

usage: build_wheeler_map.py OUT.map [--compile OUTDIR]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_hickam_map as hk  # noqa: E402

hk.MAP_NAME = 'dod_ph_wheeler'
hk.SEABED = -64	# no harbour: the shell's floor sits just under the field
world, ent = hk.world, hk.ent

PARKED = [(-2240 + 640 * i, 320, 'p40' if i % 2 == 0 else 'p36') for i in range(8)]


def ground():
    H = hk.HALF
    world(-H, -H, hk.SEABED, H, H, -32, 'tel-gnd03', scale=4)
    FX0, FX1, FY0, FY1 = -3072, 3072, -256, 1408	# the concrete flight line
    world(-H, -H, -32, H, FY0, 0, 'kl_demogr1', scale=2)
    world(-H, FY1, -32, H, H, 0, 'kl_demogr1', scale=2)
    world(-H, FY0, -32, FX0, FY1, 0, 'kl_demogr1', scale=2)
    world(FX1, FY0, -32, H, FY1, 0, 'kl_demogr1', scale=2)
    world(FX0, FY0, -32, FX1, FY1, 0, 'kl_floogrind1d', scale=2)


def barracks(cx, cy, w=1024, d=256, h=192):
    x0, x1, y0, y1 = cx - w // 2, cx + w // 2, cy - d // 2, cy + d // 2
    world(x0, y0, 0, x1, y1, h, 'M_bunkcrete8', top='kl_corrugated3')
    world(x0 - 24, y0 - 24, h, x1 + 24, y1 + 24, h + 16, 'kl_corrugated3')


def water_tower(cx, cy):
    for dx in (-80, 64):
        for dy in (-80, 64):
            world(cx + dx, cy + dy, 0, cx + dx + 16, cy + dy + 16, 448, 'M_bunkcrete8')
    world(cx - 128, cy - 128, 448, cx + 128, cy + 128, 640, 'kl_redngrey1')


def build():
    hk.shell()
    ground()
    for cx in (-2304, -768, 768, 2304):
        hk.hangar(cx, 1856)
    hk.tower(3200, 640)
    for (x, y) in ((-2816, -1792), (-1280, -2048), (256, -1792), (1792, -2048)):
        barracks(x, y)
    water_tower(2944, -2816)
    hk.fuel_dump(-3200, -3072)
    for (x, y) in ((-1600, 1152), (1408, 1152), (-512, -768), (2304, -896)):
        hk.crate_stack(x, y)
    for (x, y, o) in ((-1536, -704, 'n'), (1024, -1024, 'n')):
        hk.revetment(x, y, o)

    ent('worldspawn', None, wad='', mapversion=220, skyname='ph_kloppenheim', MaxRange=12000,
        message='Pearl Harbor - Wheeler Field', newunit=1)
    ent('light_environment', (0, 0, 1024), angles='-55 135 0', pitch=-55,
        _light='255 238 205 340', _diffuse_light='150 175 210 90')
    for cx in (-2304, -768, 768, 2304):
        for dx in (-192, 192):
            ent('info_player_allies', (cx + dx, 1600, 40), angles='0 270 0')
    for x in range(-2816, 2817, 512):
        ent('info_player_axis', (x, -3456, 40), angles='0 90 0')
    ent('info_player_observer', (0, -2400, 900), angles='20 90 0')
    ent('info_doddetect', (0, 0, 512), detect_allies_respawnfactor='1', detect_axis_respawnfactor='1',
        detect_allies_infinite='1', detect_axis_infinite='1')
    for i, (name, org) in enumerate((('POINT_FLIGHTLINE', (0, 640, 8)), ('POINT_TOWER', (2944, 384, 8)),
                                     ('POINT_BARRACKS', (-1280, -1664, 8))), 1):
        ent('dod_control_point', org, targetname=f'cp{i}', point_index=i, point_name=name,
            point_group='objectives', point_default_owner=0, point_can_allies_touch=1, point_can_axis_touch=1,
            point_reset_model='models/mapmodels/flags.mdl', point_allies_model='models/mapmodels/flags.mdl',
            point_axis_model='models/mapmodels/flags.mdl', point_reset_model_bodygroup=3,
            point_allies_model_bodygroup=1, point_axis_model_bodygroup=0,
            point_hud_icon_allies=4, point_hud_icon_axis=5, point_hud_icon_neutral=3,
            point_points_for_cap=10, point_pointvalue=1)
    ent('dod_control_point_master', (0, 0, 600), cpm_group='objectives', point_give_delay_time=20)
    for (x, y, o) in ((-1536, -256 - 512, 's'), (512, -768, 's'), (2304, 1408, 's')):
        hk.gun_pit(x, y, o)
    # the flight line: noses north toward the hangars, as the aircraft stood that morning
    for (x, y, kind) in PARKED:
        ent('ph_parked_plane', (x, y, 0), angles='0 90 0', kind=kind)
    ent('info_ph_airraid', (0, -256, 0), radius=3700, ceiling=2700, floor=0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('out', type=Path)
    ap.add_argument('--compile', type=Path)
    a = ap.parse_args()
    build()
    a.out.parent.mkdir(parents=True, exist_ok=True)
    hk.write_map(a.out)
    print('wrote', a.out, len(hk.brushes), 'brushes', len(hk.entities), 'entities')
    if a.compile:
        hk.compile_map(a.out, a.compile)


if __name__ == '__main__':
    main()
