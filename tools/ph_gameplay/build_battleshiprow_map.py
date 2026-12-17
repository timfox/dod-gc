#!/usr/bin/env python3
"""dod_ph_battleshiprow: the film's Battleship Row stage (ph_full_attack) turned into an air-raid map.

The film map is a camera stage: a Ford Island quay (z 32) with four battleships moored south of it (decks z 72) and a
second quay to the north (z 24), all compiled with lightmaps. This tool keeps that geometry and lighting as compiled and
only changes what the game needs:

  * textures: the BSP references 9 WAD textures; they are embedded (like -wadinclude) so the map needs no WAD on disc
  * faces: the film's below-deck set and the bottom of the harbour water (every face whose vertices all sit below
    --strip-below, default z -200, out of reach under the water) and the camera-train brushes are dropped. That takes
    the map from 10,795 surfaces to about 5,500, which the GameCube heap needs once the Japan pack is loaded
  * entities: the film's camera trains, path corners, crowd cards and render switches are removed; spawns, an air-raid
    arena (info_ph_airraid) and manned .30 cal AA guns (ph_aa_gun) on the quay and the battleship decks are added

usage: build_battleshiprow_map.py SOURCE.bsp OUT.bsp [--wad DIR ...]
"""
import argparse
import struct
import sys
from pathlib import Path

PH = Path('/home/tim/Desktop/dodpt-gc/pearl-harbor')
STEAM_DOD = Path('/home/tim/snap/steam/common/.local/share/Steam/steamapps/common/Half-Life/dod')
DEFAULT_WADS = [STEAM_DOD / 'dod_caen.wad', STEAM_DOD / 'dod_flugplatz.wad', STEAM_DOD / 'dod.wad',
                PH / 'out/ph_bridge_material/ph_bridge_skin.wad', PH / 'out/ph_hull_material/ph_hull_steel.wad',
                STEAM_DOD.parent / 'valve/halflife.wad']


def read_wad(path):
    d = path.read_bytes()
    magic, n, diroff = struct.unpack('<4sii', d[:12])
    if magic != b'WAD3':
        return {}
    out = {}
    for i in range(n):
        off, disk, size, typ, comp, _, _, name = struct.unpack('<iiibbbb16s', d[diroff + i * 32: diroff + i * 32 + 32])
        if typ == 0x43 and not comp:
            out[name.split(b'\0')[0].decode('latin1').lower()] = d[off:off + disk]
    return out


def entity(classname, origin, **keys):
    lines = ['{', '"classname" "%s"' % classname, '"origin" "%d %d %d"' % origin]
    lines += ['"%s" "%s"' % (k, v) for k, v in keys.items()]
    return '\n'.join(lines + ['}'])


def new_entities(old):
    import re
    keep = []
    for blk in re.findall(r'\{[^{}]*\}', old):
        cls = re.search(r'"classname" "([^"]+)"', blk).group(1)
        if cls == 'worldspawn':
            blk = re.sub(r'"wad" "[^"]*"\n?', '', blk)
            blk = blk.replace('"message" "ph_full_attack"', '"message" "Pearl Harbor - Battleship Row"')
            keep.append(blk.strip())
        elif cls == 'light_environment':
            keep.append(blk.strip())
    ents = []
    # Ford Island quay (z 32): the US side holds the west end, the Axis side (Imperial Japan on a --japan disc) the east
    # end. The north quay (z 24, x -700..700, y 1050..1650) is a second US gun position across the channel. Its
    # spawns sit 250 units back from the water: a player who walks off the south edge sinks to the seabed, and the
    # engine now veils that view (the seabed faces are stripped, so without the veil you saw sky below you).
    for x in (-760, -632, -504):
        for y in (96, 224, 352):
            ents.append(entity('info_player_allies', (x, y, 72), angles='0 0 0'))
    for x in (-256, 0, 256):
        ents.append(entity('info_player_allies', (x, 1360, 64), angles='0 270 0'))
    for x in (904, 776, 648):
        for y in (96, 224, 352):
            ents.append(entity('info_player_axis', (x, y, 72), angles='0 180 0'))
    ents.append(entity('info_player_observer', (0, 600, 700), angles='25 270 0'))
    ents.append(entity('info_doddetect', (0, 0, 512), detect_allies_respawnfactor='1', detect_axis_respawnfactor='1',
                       detect_allies_infinite='1', detect_axis_infinite='1'))
    for i, (name, org) in enumerate((('POINT_QUAY', (48, 160, 40)), ('POINT_WEST', (-376, -336, 40)),
                                     ('POINT_EAST', (520, -336, 40))), 1):
        ents.append(entity('dod_control_point', org, targetname='cp%d' % i, point_index=i, point_name=name,
                           point_group='objectives', point_default_owner=0, point_can_allies_touch=1,
                           point_can_axis_touch=1, point_reset_model='models/mapmodels/flags.mdl',
                           point_allies_model='models/mapmodels/flags.mdl', point_axis_model='models/mapmodels/flags.mdl',
                           point_reset_model_bodygroup=3, point_allies_model_bodygroup=1,
                           point_axis_model_bodygroup=0, point_hud_icon_allies=4, point_hud_icon_axis=5,
                           point_hud_icon_neutral=3, point_points_for_cap=10, point_pointvalue=1))
    ents.append(entity('dod_control_point_master', (0, 0, 600), cpm_group='objectives', point_give_delay_time=20))
    # manned .30 cal AA guns: two on the quay, three on the battleship decks (z 72), one on the north quay (z 24)
    for (x, y, z, yaw) in ((-560, 0, 32, 270), (560, 0, 32, 270),
                           (-632, -1104, 72, 270), (8, -1232, 72, 270), (776, -1104, 72, 270),
                           (0, 1250, 24, 270)):
        ents.append(entity('ph_aa_gun', (x, y, z + 40), angles='0 %d 0' % yaw))
    ents.append(entity('info_ph_airraid', (0, -400, 0), radius=3600, ceiling=2600, floor=0))
    return '\n'.join(keep + ents) + '\n\0'


def embed_textures(tex, wads):
    n = struct.unpack('<i', tex[:4])[0]
    offs = struct.unpack('<%di' % n, tex[4:4 + 4 * n])
    blobs, missing = [], []
    for o in offs:
        head = tex[o:o + 40]
        name = head[:16].split(b'\0')[0].decode('latin1')
        found = None
        for w in wads:
            if name.lower() in w:
                found = w[name.lower()]
                break
        if found:
            blobs.append(found)
        else:
            missing.append(name)
            blobs.append(head)
    out = bytearray(struct.pack('<i', n))
    pos = 4 + 4 * n
    table = []
    body = bytearray()
    for b in blobs:
        while ( pos + len(body)) % 4:
            body += b'\0'
        table.append(pos + len(body))
        body += b
    out += struct.pack('<%di' % n, *table) + body
    return bytes(out), missing


def strip_faces(data, below):
    """Drop world faces entirely below z `below` and every face of the brush submodels; remap nodes, leaf mark lists
    and models. Faces stay grouped per node, so a node's range stays contiguous after compaction."""
    verts = [struct.unpack('<3f', data[3][i:i + 12]) for i in range(0, len(data[3]), 12)]
    edges = [struct.unpack('<2H', data[12][i:i + 4]) for i in range(0, len(data[12]), 4)]
    se = struct.unpack('<%di' % (len(data[13]) // 4), data[13])
    faces = [data[7][i:i + 20] for i in range(0, len(data[7]), 20)]
    models = [list(struct.unpack('<9f7i', data[14][i:i + 64])) for i in range(0, len(data[14]), 64)]
    world_end = models[0][14] + models[0][15]
    keep = []
    for i, f in enumerate(faces):
        if i >= world_end:
            keep.append(False)
            continue
        _, _, fe, ne, _ = struct.unpack('<HHiHH', f[:12])
        zs = [verts[edges[se[fe + k]][0] if se[fe + k] >= 0 else edges[-se[fe + k]][1]][2] for k in range(ne)]
        keep.append(max(zs) >= below)
    remap, out = {}, []
    for i, f in enumerate(faces):
        if keep[i]:
            remap[i] = len(out)
            out.append(f)

    def new_range(first, num):
        kept = [remap[i] for i in range(first, first + num) if keep[i]]
        return (kept[0], len(kept)) if kept else (0, 0)
    nodes = bytearray(data[5])
    for off in range(0, len(nodes), 24):
        first, num = struct.unpack_from('<HH', nodes, off + 20)
        struct.pack_into('<HH', nodes, off + 20, *new_range(first, num))
    marks = struct.unpack('<%dH' % (len(data[11]) // 2), data[11])
    leafs = bytearray(data[10])
    new_marks = []
    for off in range(0, len(leafs), 28):
        first, num = struct.unpack_from('<HH', leafs, off + 20)
        kept = [remap[m] for m in marks[first:first + num] if keep[m]]
        struct.pack_into('<HH', leafs, off + 20, len(new_marks) if kept else 0, len(kept))
        new_marks += kept
    for m in models:
        m[14], m[15] = new_range(m[14], m[15])
    data[7] = b''.join(out)
    data[5] = bytes(nodes)
    data[10] = bytes(leafs)
    data[11] = struct.pack('<%dH' % len(new_marks), *new_marks)
    data[14] = b''.join(struct.pack('<9f7i', *m) for m in models)
    return len(faces), len(out)


def compact_lighting(data):
    """Rebuild the lighting lump with only the lightmaps the remaining faces use (the stripped faces' lightmaps were
    about half of it), and point every face at its new offset. The engine keeps the lighting in the map arena, so
    this is arena room the textures and models can use instead of the heap."""
    import math
    verts = [struct.unpack('<3f', data[3][i:i + 12]) for i in range(0, len(data[3]), 12)]
    edges = [struct.unpack('<2H', data[12][i:i + 4]) for i in range(0, len(data[12]), 4)]
    se = struct.unpack('<%di' % (len(data[13]) // 4), data[13])
    tinfo = [struct.unpack('<8f2i', data[6][i:i + 40]) for i in range(0, len(data[6]), 40)]
    faces = bytearray(data[7])
    light = data[8]
    out = bytearray()
    moved = {}
    for off in range(0, len(faces), 20):
        _, _, fe, ne, ti, s0, s1, s2, s3, lo = struct.unpack_from('<HHiHH4Bi', faces, off)
        if lo < 0:
            continue
        if lo in moved:
            struct.pack_into('<i', faces, off + 16, moved[lo])
            continue
        tx = tinfo[ti]
        mins, maxs = [1e9, 1e9], [-1e9, -1e9]
        for k in range(ne):
            e = se[fe + k]
            v = verts[edges[e][0] if e >= 0 else edges[-e][1]]
            for a in range(2):
                val = v[0] * tx[a * 4] + v[1] * tx[a * 4 + 1] + v[2] * tx[a * 4 + 2] + tx[a * 4 + 3]
                mins[a] = min(mins[a], val)
                maxs[a] = max(maxs[a], val)
        w = int(math.ceil(maxs[0] / 16) - math.floor(mins[0] / 16)) + 1
        h = int(math.ceil(maxs[1] / 16) - math.floor(mins[1] / 16)) + 1
        styles = sum(1 for st in (s0, s1, s2, s3) if st != 255)
        size = w * h * 3 * max(styles, 1)
        moved[lo] = len(out)
        out += light[lo:lo + size]
        struct.pack_into('<i', faces, off + 16, moved[lo])
    before = len(light)
    data[7] = bytes(faces)
    data[8] = bytes(out)
    return before, len(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('source', type=Path)
    ap.add_argument('out', type=Path)
    ap.add_argument('--wad', type=Path, action='append', default=[])
    ap.add_argument('--strip-below', type=float, default=-200.0)
    a = ap.parse_args()
    d = a.source.read_bytes()
    ver = struct.unpack('<i', d[:4])[0]
    lumps = [struct.unpack('<ii', d[4 + i * 8:12 + i * 8]) for i in range(15)]
    data = [d[o:o + l] for o, l in lumps]
    wads = [read_wad(p) for p in ( a.wad or DEFAULT_WADS ) if p.exists()]
    data[2], missing = embed_textures(data[2], wads)
    before, after = strip_faces(data, a.strip_below)
    print('faces %d -> %d' % (before, after))
    lb, la = compact_lighting(data)
    print('lighting %d -> %d bytes' % (lb, la))
    data[0] = new_entities(data[0].decode('latin1').rstrip('\0')).encode('latin1')
    out = bytearray(struct.pack('<i', ver) + b'\0' * 120)
    for i, blob in enumerate(data):
        while len(out) % 4:
            out += b'\0'
        struct.pack_into('<ii', out, 4 + i * 8, len(out), len(blob))
        out += blob
    a.out.write_bytes(bytes(out))
    print('wrote %s %d bytes, textures missing from the WADs: %s' % (a.out, len(out), missing or 'none'))


if __name__ == '__main__':
    sys.exit(main())
