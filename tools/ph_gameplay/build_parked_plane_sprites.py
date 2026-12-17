#!/usr/bin/env python3
"""Parked US fighters for dod_ph_wheeler: 8-view cards of the P-40B Warhawk and the P-36C Hawk, and a burnt-out
wreck of each, from the project's own Maya captures (out/asset_zoo/modelsrc/Curtiss_P_40B_Warhawk and
Curtiss_P_36C_Hawk, 8 azimuths at elevation 20, the same views the Japanese aircraft cards use). Same format as the
aircraft cards (GoldSrc SPR v2, FRAME_ANGLED, alpha test), written by the pearl-harbor tree's own sprite_bytes
(read only).

Scale: the captures are normalised to 190 cm nose to tail in a 128 px frame of about 208 cm. The cards are cut to
64 px (like the AA gun card; a 128 px card costs about four times the MEM1), so 64 px hold 117 units at scale 1;
a real P-40B is 31 ft 9 in long (381 units), so the entity draws the card at scale 6.5.

The wreck is the same card burnt: colour pulled toward soot, a scorch gradient from the engine, and the fabric
control surfaces burnt through (alpha holes where the capture is lightest).

usage: build_parked_plane_sprites.py OUTDIR   (writes ph_aircraft_p40_8dir.spr, ph_aircraft_p36_8dir.spr and the
       two *_wreck_8dir.spr)
"""
import random
import sys
from pathlib import Path
from PIL import Image

PH = Path('/home/tim/Desktop/dodpt-gc/pearl-harbor')
sys.path.insert(0, str(PH / 'tools' / 'pearl_harbor'))
from build_imposter_sprites import sprite_bytes  # noqa: E402

SRC = PH / 'out/asset_zoo/modelsrc'
KINDS = {'p40': 'Curtiss_P_40B_Warhawk', 'p36': 'Curtiss_P_36C_Hawk'}
SIZE = 64
VIEWS = tuple(range(16, 32, 2))	# elevation 20, azimuth 0, 45 ... 315


def burnt(im, seed):
    rnd = random.Random(seed)
    im = im.copy()
    px = im.load()
    w, h = im.size
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a < 128:
                continue
            lum = (r * 3 + g * 6 + b) // 10
            soot = 0.28 + 0.22 * rnd.random()
            nr, ng, nb = int(lum * soot + 18), int(lum * soot * 0.85 + 12), int(lum * soot * 0.7 + 8)
            if lum > 150 and rnd.random() < 0.55:	# burnt through
                a = 0
            px[x, y] = (min(nr, 255), min(ng, 255), min(nb, 255), a)
    return im


def main():
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    for kind, name in KINDS.items():
        frames = [Image.open(SRC / name / 'frames' / ('%02d.png' % i)).convert('RGBA')
                  .resize((SIZE, SIZE), Image.Resampling.LANCZOS) for i in VIEWS]
        for suffix, imgs in (('', frames), ('_wreck', [burnt(f, i) for i, f in enumerate(frames)])):
            path = out / ('ph_aircraft_%s%s_8dir.spr' % (kind, suffix))
            blob = sprite_bytes(path.name, imgs, 'angled', centered=True)
            path.write_bytes(blob)
            print('%s: 8 views, %d bytes' % (path, len(blob)))


if __name__ == '__main__':
    main()
