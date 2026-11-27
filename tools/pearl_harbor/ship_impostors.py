"""Ship and building impostors for the long cut (step D, part 2).

The baked asset_zoo view sets ("large" capture profile: 16 headings at 0, 20 and 50 degrees,
14 at -35, plus straight down and up = 64 views, 128 px) go into the map's world texture pack as
ARAM-only CMPR (phv_<key>_<view>); a camera-facing card sprites/ph_iv_<key>.spr placed on the grey
proxy picks its view per frame (engine patch: ref/gx/r_sprite.c R_GCFilmViewTex). The grey proxy
brushes are taken out of the baked world display list (media/wd_<map>.gcd) by sinking their
vertices under the water, so the card does not have to fight a fatter grey box.
"""
from __future__ import annotations

import re
import struct
from pathlib import Path

ZOO = Path.home() / 'Desktop/dodpt-gc/pearl-harbor/out/asset_zoo'

# key: source view folder (NN.png), proxy box min/max (GoldSrc units, build_full_attack_scene.py),
#      card centre, card yaw (bow heading), hull length the views are scaled to, hero (256 px views)
SHIPS = {
    # 512 px waterline bake (hull cut at the waterline) from asset_zoo/arizona-waterline
    'az': dict(src=ZOO / 'arizona-waterline/USS_Arizona_BB39_Battleship', lo=(-950, -1560, -90), hi=(-450, -540, 480),
               c=(-700, -1050, 115), yaw=90.0, length=1010.0, hero=True),
    'nv': dict(src=ZOO / 'dense-masters/USS_Nevada_BB_36_Battleship', lo=(1660, -2245, -90), hi=(2340, -2015, 300),
               c=(2000, -2130, 140), yaw=0.0, length=670.0, hero=True),
}
# Shots where a card holds up: static cameras at 1,500 units or more (27 Nov measurement over the
# film-long rails). Close and deck shots keep the grey proxy (SQ05_SH002/004/005/011, SQ06_SH001/010,
# SQ08_SH002/004/005/009, SQ12_SH003/006 for the Arizona; the SQ09-SQ10 crew-on-deck shots and
# SQ08_SH008, SQ12_SH005/007 for the Nevada). SQ11_SH008 is left out: no sprite draws in that shot.
PLACEMENTS = [(k, s) for k, shots in {
    'az': 'SQ01_SH007 SQ03_SH005 SQ04_SH004 SQ04_SH005 SQ06_SH005 SQ06_SH011 SQ07_SH001 SQ07_SH002 '
          'SQ07_SH010 SQ08_SH008 SQ11_SH006 SQ11_SH007 SQ12_SH008 SQ12_SH010',
    'nv': 'SQ04_SH005 SQ04_SH006 SQ04_SH007 SQ05_SH006 SQ05_SH007 SQ06_SH006 SQ07_SH002 SQ07_SH003 '
          'SQ08_SH004 SQ08_SH005 SQ09_SH002 SQ11_SH009 SQ12_SH009',
}.items() for s in shots.split()]
# Baked props with no grey proxy in the map: new cards (no ph_hide), 64 px views (small on screen; the
# 6 MB ARAM world-texture store holds the aircraft and the two 256 px ships already). Placed on open
# water / Ford Island shore found from the world display list's water plane (27 Nov coarse map).
# length = the asset's largest dimension in GoldSrc units (5.46 units per metre, from the Arizona proxy).
DM = ZOO / 'dense-masters'
PROPS = {
    'he': dict(src=DM / 'USS_Helena_CL_50_Light_Cruiser', c=(1500, -3300, 70), yaw=0.0, length=1015.0),
    'tg': dict(src=DM / 'US_Navy_Harbor_Tugboat_YT_102', c=(2250, -1450, 40), yaw=135.0, length=170.0),
    'ms': dict(src=DM / 'IJN_Type_A_Ko_hyoteki_Submarine', c=(-690, 1860, 5), yaw=0.0, length=130.0),
    'at': dict(src=DM / 'Honolulu_Aloha_Tower', c=(3650, -3650, 160), yaw=0.0, length=300.0),
    'pa': dict(src=DM / 'Hawaiian_Coconut_Palm_Tree', c=(-400, 1300, 60), yaw=0.0, length=110.0),
    'pb': dict(src=DM / 'Tall_Straight_Coconut_Palm', c=(300, 1450, 60), yaw=40.0, length=120.0),
}
for _k, _v in PROPS.items():
    SHIPS[_k] = dict(_v, lo=None, hi=None, hero=False, px=64)


def prop_placements(cine: Path, max_per_shot: int = 3):
    """Shots whose (static) camera has a prop in frame between 3x its size and 6,000 units away."""
    import math
    out = []
    for cam_p in sorted(cine.glob('SQ*.cam')):
        keys = [list(map(float, l.split()[1:9])) for l in cam_p.read_text().splitlines() if l.startswith('key ')]
        t, x, y, z, pit, yaw, roll, fov = keys[len(keys) // 2]
        cand = []
        for k, pr in PROPS.items():
            dx, dy = pr['c'][0] - x, pr['c'][1] - y
            d = math.hypot(dx, dy)
            ang = (math.degrees(math.atan2(dy, dx)) - yaw + 540) % 360 - 180
            if abs(ang) < fov / 2 and 3 * pr['length'] <= d <= 6000:
                cand.append((d, k))
        out += [(k, cam_p.stem) for d, k in sorted(cand)[:max_per_shot]]
    return out

HERO_IDS = set(range(32))     # 256 px with mips for the 0 and 20 degree headings; 128 px for the rest

WATER_Z = 10          # harbour water plane in ph_full_attack: proxy vertices cut by it stay
SINK_Z = -60          # where the proxy's other vertices go (under the water, out of sight)


def view_names(key: str) -> list[str]:
    return [f'phv_{key}_{i:03d}' for i in range(64)]


def append_views(gct: Path, keys) -> int:
    """Append 64 views per key to the world texture pack, flagged ARAM-only (flags & 4)."""
    import sys
    import numpy as np
    from PIL import Image
    sys.path.insert(0, str(Path.home() / 'Desktop/fork-work/gxbake'))
    from gxbake.core.cmpr import gx_cmpr_encode_blocks
    d = gct.read_bytes()
    assert d[:4] == b'GCWT'
    n, data_bytes = struct.unpack('>II', d[4:12])
    first = (12 + n * 28 + 31) & ~31
    table = [d[12 + i * 28:12 + (i + 1) * 28] for i in range(n)]
    data = bytearray(d[first:first + data_bytes])
    def cmpr_chain(im, size, levels):
        out = b''
        for lv in range(levels):
            sz = size >> lv
            px = np.asarray(im.resize((sz, sz), Image.LANCZOS))
            out += gx_cmpr_encode_blocks(px[..., :3].copy(), px[..., 3] >= 128)
        return out
    for key in keys:
        sh = SHIPS[key]
        for i, name in enumerate(view_names(key)):
            if sh.get('px') == 64 and i >= 32:
                continue          # props: 0 and 20 degree headings only (pack limit); the card covers the rest
            im = Image.open(sh['src'] / f'{i:02d}.png').convert('RGBA')
            size, levels = (256, 3) if sh['hero'] and i in HERO_IDS else (sh.get('px', 128), 1)
            cm = cmpr_chain(im, size, levels)
            while len(data) % 32:
                data.append(0)
            table.append(name.encode().ljust(16, b'\0') + struct.pack('>HHBBHI', size, size, levels, 1 | 4, 0, len(data)))
            data += cm
    n2 = len(table)
    first2 = (12 + n2 * 28 + 31) & ~31
    out = bytearray(b'GCWT' + struct.pack('>II', n2, len(data)) + b''.join(table))
    out += b'\0' * (first2 - len(out))
    gct.write_bytes(bytes(out + data))
    return n2 - n


def card_sprite(key: str) -> bytes:
    """One-frame 128x128 alpha-test SPR (VP_PARALLEL) of the broadside view: the fallback image and
    the size reference for the card."""
    from PIL import Image
    # 64 px: a 128 px frame goes down the engine's HUD hi-res path (kept in ARAM, never drawn in the world)
    im = Image.open(SHIPS[key]['src'] / '04.png').convert('RGBA').resize((64, 64), Image.LANCZOS)
    rgb = im.convert('RGB').quantize(255)
    pal = rgb.getpalette()[:255 * 3]
    pal += [0] * (255 * 3 - len(pal)) + [0, 0, 255]           # index 255: transparent (alpha test)
    idx = bytearray(rgb.tobytes())
    alpha = im.getchannel('A').tobytes()
    for i, a in enumerate(alpha):
        if a < 128:
            idx[i] = 255
    hdr = struct.pack('<4siiiiiiifi', b'IDSP', 2, 2, 3, 45, 64, 64, 1, 0.0, 0)
    return hdr + struct.pack('<h', 256) + bytes(pal) + struct.pack('<i', 0) + struct.pack('<iiii', -32, 32, 64, 64) + bytes(idx)


def add_cards(bsp: Path, placements) -> int:
    """Append a film_imposter per (key, shot) to the BSP entity lump."""
    data = bytearray(bsp.read_bytes())
    version, off, size = struct.unpack_from('<iii', data)
    assert version == 30
    ents = data[off:off + size].decode('latin-1').rstrip('\0')
    add = ''
    for i, (key, shot) in enumerate(placements):
        c, yaw, length = SHIPS[key]['c'], SHIPS[key]['yaw'], SHIPS[key]['length']
        scale = length * 210.0 / 190.0 / 64.0          # views frame 210 cm of a 190 cm hull in 128 px
        add += ('{\n"classname" "film_imposter"\n"model" "sprites/ph_iv_%s_8dir.spr"\n"origin" "%d %d %d"\n'
                '"angles" "0 %d 0"\n"scale" "%.2f"\n"shot" "%s"\n"priority" "0"\n"targetname" "PH_IV_%s_%s"\n}\n'
                % (key, c[0], c[1], c[2], yaw, scale, shot, key.upper(), shot))
    payload = (ents + add).encode('latin-1') + b'\0'
    data.extend(b'\0' * (-len(data) % 4))
    struct.pack_into('<ii', data, 4, len(data), len(payload))
    data.extend(payload)
    bsp.write_bytes(data)
    return len(placements)


def sink_proxies(gcd: Path, keys) -> int:
    """Sink the grey proxy's vertices in the baked world display list (positions only)."""
    d = bytearray(gcd.read_bytes())
    h = struct.unpack_from('>4sHH13I', d, 0)
    assert h[0] == b'GCwd' and h[1] == 2
    nch, ocd, och = h[4], h[11], h[14]
    moved = 0
    for i in range(nch):
        run = struct.unpack_from('>I', d, ocd + 24 * i)[0]
        c = och + run
        npos, _, po = struct.unpack_from('>HHI', d, c)
        for j in range(npos):
            at = c + po + 6 * j
            x, y, z = struct.unpack_from('>hhh', d, at)
            if z == WATER_Z:
                continue
            for key in keys:
                lo, hi = SHIPS[key]['lo'], SHIPS[key]['hi']
                if lo[0] <= x <= hi[0] and lo[1] <= y <= hi[1] and lo[2] <= z <= hi[2]:
                    struct.pack_into('>h', d, at + 4, SINK_Z)
                    moved += 1
                    break
    gcd.write_bytes(bytes(d))
    return moved
