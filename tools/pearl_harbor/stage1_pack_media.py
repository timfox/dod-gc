#!/usr/bin/env python3
"""Pack the Stage 1 sky CMPR faces and copy the z=0 water pack into film-long/stage1-media/.

Reads the 19:16 tree only. Does not write into it.
"""
from __future__ import annotations
import argparse, shutil, struct
from pathlib import Path
import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parents[2]
SHORT = Path('/home/tim/Desktop/dodpt-gc/pearl-harbor')

def gx_cmpr_encode(rgb: np.ndarray) -> bytes:
    h, w, _ = rgb.shape
    px = rgb.astype(np.int32)
    blocks = px.reshape(h // 4, 4, w // 4, 4, 3).transpose(0, 2, 1, 3, 4)
    flat = blocks.reshape(h // 4, w // 4, 16, 3)
    lum = flat @ np.array([299, 587, 114])
    hi = np.take_along_axis(flat, lum.argmax(-1)[..., None, None], 2)[..., 0, :]
    lo = np.take_along_axis(flat, lum.argmin(-1)[..., None, None], 2)[..., 0, :]
    def to565(c):
        return ((c[..., 0] >> 3) << 11) | ((c[..., 1] >> 2) << 5) | (c[..., 2] >> 3)
    def from565(v):
        r = (v >> 11) & 31
        g = (v >> 5) & 63
        b = v & 31
        return np.stack(((r << 3) | (r >> 2), (g << 2) | (g >> 4), (b << 3) | (b >> 2)), -1)
    c0, c1 = to565(hi), to565(lo)
    swap = c0 < c1
    c0, c1 = np.where(swap, c1, c0), np.where(swap, c0, c1)
    e0, e1 = from565(c0), from565(c1)
    pal = np.stack((e0, e1, (2 * e0 + e1) // 3, (e0 + 2 * e1) // 3), 2)
    dist = ((flat[:, :, :, None, :] - pal[:, :, None, :, :]) ** 2).sum(-1)
    idx = dist.argmin(-1)
    idx = np.where((c0 == c1)[..., None], 0, idx)
    rows = idx.reshape(h // 4, w // 4, 4, 4)
    bits = (rows[..., 0] << 6) | (rows[..., 1] << 4) | (rows[..., 2] << 2) | rows[..., 3]
    out = bytearray()
    for ty in range(0, h // 4, 2):
        for tx in range(0, w // 4, 2):
            for by, bx in ((ty, tx), (ty, tx + 1), (ty + 1, tx), (ty + 1, tx + 1)):
                out += struct.pack('>HH', int(c0[by, bx]), int(c1[by, bx]))
                out += bytes(int(b) for b in bits[by, bx])
    return bytes(out)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', type=Path, default=HERE / 'film-long/stage1-media')
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    src = SHORT / 'out/kloppenheim-tonemapped/gfx/env'
    for side in ('rt', 'bk', 'lf', 'ft', 'up', 'dn'):
        img = Image.open(src / f'ph_kloppenheim{side}.tga').convert('RGB').resize((128, 128), Image.Resampling.LANCZOS)
        data = gx_cmpr_encode(np.asarray(img))
        if len(data) != 8192:
            raise SystemExit(f'bad CMPR size for {side}: {len(data)}')
        (a.out / f'sky_ph_kloppenheim{side}.cmp').write_bytes(data)
    gw = SHORT / 'out/ph_reference_map_pass/chart_surface_oahu_fit_20/sky-water-01/stage/xash3d/dod/media/gw_ph_full_attack.gcw'
    shutil.copy2(gw, a.out / 'gw_ph_full_attack.gcw')
    print('wrote', a.out)

if __name__ == '__main__':
    main()
