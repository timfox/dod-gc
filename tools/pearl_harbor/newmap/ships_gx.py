"""The engine half of Codex's out/all-imposter-perspective/ships.py prepare(): fleet berths at the
charted ship centres and the extra-instance edits to fleet_stream.inc / view_cache.inc. The map
half (removing the ship brushes and recompiling the BSP) is not repeated: the compiled map from
that build (all-imposter-perspective/map/ph_full_attack.bsp, copied with its checksum) is used."""
import re
import sys
from pathlib import Path

SRC = Path('/run/media/tim/Expansion/claude-cinematic-build/newmap-src')


def prepare_gx(gx: Path):
    sys.path.insert(0, str(SRC / 'tools/pearl_harbor'))
    from build_reference_bay import build, gsmap  # noqa: F401  (geometry only, nothing written)
    names = {'California': 3, 'Maryland': 3, 'Oklahoma': 3, 'Tennessee': 3, 'West_Virginia': 3, 'Vestal': 2, 'Nevada': 3}
    centers = {}
    for name, faces, material in build():
        if name in names:
            centers[name] = tuple(sum(p[i] for p in faces[0]) / len(faces[0]) for i in (0, 1))
    assert centers.keys() == names.keys(), centers.keys()
    header = gx / 'fleet_berths.h'
    rows = re.findall(r'\{([-\d.,]+)\}', header.read_text())
    assert len(rows) == 5
    assets = list(range(5))
    for name, asset in names.items():
        x, y = centers[name]
        row = f'{x},{y},' + ','.join(rows[asset].split(',')[2:4]) + ',0.802851'
        if name == 'Nevada':
            rows[3] = row
        else:
            assets.append(asset)
            rows.append(row)
    header.write_text('static const float berth[][5]={' + ','.join('{' + r + '}' for r in rows) +
                      '};\nstatic const int ship_asset[]={' + ','.join(map(str, assets)) +
                      '};\nenum { fleet_instances = sizeof(ship_asset)/sizeof(ship_asset[0]) };\n')
    p = gx / 'fleet_stream.inc'
    s = p.read_text().replace('ships = 5', 'ships = fleet_instances').replace('int frame=i*192', 'int frame=ship_asset[i]*192')
    s = s.replace('static byte pixels[ships][frame_bytes]', 'static byte distant[ships-5][2720] ATTRIBUTE_ALIGN(32);\n    static byte pixels[5][frame_bytes]')
    s = s.replace('const float *b=berth[i];', """const float *b=berth[i];
        int full=i<5;
        byte *dest=full ? *(pixels+i) : distant[i-5];
        unsigned offset=full ? 0 : 40960;
        unsigned bytes=frame_bytes-offset;""")
    s = (s.replace('pixels[i]', 'dest').replace('VIEW_BYTES,dest,VIEW_BYTES', 'VIEW_BYTES+offset,dest,bytes')
         .replace('file,frame*frame_bytes,', 'file,frame*frame_bytes+offset,').replace('Read(file,dest,frame_bytes)', 'Read(file,dest,bytes)')
         .replace('if(bytes!=frame_bytes)', 'if(read_bytes!=(int)bytes)').replace('int bytes=gEngfuncs', 'int read_bytes=gEngfuncs')
         .replace('DCFlushRange(dest,frame_bytes)', 'DCFlushRange(dest,bytes)').replace('proxy?32:256', 'proxy?32:(full?256:64)')
         .replace('proxy?2:5', 'proxy?2:(full?5:3)'))
    p.write_text(s)
    p = gx / 'view_cache.inc'
    p.write_text(p.read_text().replace('ship<5', 'ship<fleet_instances').replace('return ship*192', 'return ship_asset[ship]*192'))
    return centers
