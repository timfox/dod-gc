#!/usr/bin/env python3
"""ph_m2_fp.spr: the AA gunner's first-person view, cut from the project's M2 Browning .50 AA capture (Maya, view 08:
azimuth 0, elevation 20, so from behind and a little above, the barrel running away from the eye).

DoD has no first-person M2 and there is no studio-model compiler on this machine, so this is a flat card, not a
model: src/dod_airraid.cpp sets it as the gunner's view model and the engine (engine/client/dll_int/cl_game.c,
CL_GCDrawSpriteViewModel) draws a sprite view model at the bottom of the screen, its top (the muzzle) at the
crosshair. The crop keeps receiver, barrel and ammo box and cuts the tripod legs off below the screen edge.

usage: build_m2_fp_sprite.py OUT.spr
"""
import sys
from pathlib import Path
from PIL import Image

PH = Path('/home/tim/Desktop/dodpt-gc/pearl-harbor')
sys.path.insert(0, str(PH / 'tools' / 'pearl_harbor'))
from build_imposter_sprites import sprite_bytes  # noqa: E402

SRC = PH / 'out/aaa_upgrades_20261201/ships/M2_Browning_50_Cal_AA_Gun/08.png'
CROP = (126, 86, 378, 300)	# 512 px frame: barrel centred at x 252, muzzle at the top edge, legs cut at y 300
SIZE = (128, 108)		# about 14 KB of 8-bit texture


def main():
    out = Path(sys.argv[1])
    frame = Image.open(SRC).convert('RGBA').crop(CROP).resize(SIZE, Image.Resampling.LANCZOS)
    blob = sprite_bytes(out.name, [frame], 'single', centered=True)
    out.write_bytes(blob)
    print('%s: %dx%d, %d bytes' % (out, SIZE[0], SIZE[1], len(blob)))


if __name__ == '__main__':
    main()
