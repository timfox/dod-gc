#!/usr/bin/env python3
"""ph_m2_aa_8dir.spr: the manned AA gun's card, from the project's M2 Browning .50 AA capture (Maya, 8 azimuths at
elevation 0, out/aaa_upgrades_20261201/ships/M2_Browning_50_Cal_AA_Gun/00-07.png). Same format as the aircraft cards
(GoldSrc SPR v2, FRAME_ANGLED, alpha test), written by the pearl-harbor tree's own sprite_bytes (read only). The whole
512 px orthographic frame (247.85 cm across) is kept so the scale is exact: 64 px = 97.6 units, so the entity draws
it at scale 1.52; the gun's ground anchor is 26 units below the frame centre.

usage: build_aa_gun_sprite.py OUT.spr
"""
import sys
from pathlib import Path
from PIL import Image

PH = Path('/home/tim/Desktop/dodpt-gc/pearl-harbor')
sys.path.insert(0, str(PH / 'tools' / 'pearl_harbor'))
from build_imposter_sprites import sprite_bytes  # noqa: E402

SIZE = 64	# 64 px = 97.6 units at scale 1.52; a 64 px card cost about 130 KB of MEM1 heap
SRC = PH / 'out/aaa_upgrades_20261201/ships/M2_Browning_50_Cal_AA_Gun'


def main():
    out = Path(sys.argv[1])
    frames = [Image.open(SRC / ('%02d.png' % i)).convert('RGBA').resize((SIZE, SIZE), Image.Resampling.LANCZOS)
              for i in range(8)]
    blob = sprite_bytes(out.name, frames, 'angled', centered=True)
    out.write_bytes(blob)
    print('%s: 8 views, %d bytes' % (out, len(blob)))


if __name__ == '__main__':
    main()
