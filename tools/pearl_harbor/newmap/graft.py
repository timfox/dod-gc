"""Carry the film's point entities from the v29 film map onto the Harbor fleet map (chart BSP).

The chart BSP has only worldspawn and spawn points. The film's aircraft cards and crowd impostors
are film_imposter point entities with sprite models, so they need no brush geometry: their blocks
are appended to the chart BSP's entity lump. Crowd impostors stand still, so their origins are
carried across with the shot's refit (refit2.PLAN); the aircraft cards are moved by the cast keys.
v29's nine func_train silhouettes (brush models *1..*9) and their path_corner/env_render helpers
do not exist on the chart map and are left out.
"""
from __future__ import annotations

import re
import struct
from pathlib import Path
from typing import Optional

import os
import refit2 as R

NO_CROWD = not os.environ.get('PH_HARBOR_CROWD')   # 27 Nov: people stay on the old map


def entities(bsp: Path) -> str:
    d = bsp.read_bytes()
    off, size = struct.unpack_from('<ii', d, 4)
    return d[off:off + size].decode('latin-1').rstrip('\0')


def graft(v29_bsp: Path, chart_bsp: Path, refits: dict) -> dict:
    blocks = re.findall(r'\{[^{}]*\}', entities(v29_bsp), flags=re.S)
    keep, moved, unplaced = [], 0, set()
    for b in blocks:
        if '"film_imposter"' not in b:
            continue
        if '_crowd_8dir.spr' in b and NO_CROWD:
            continue                     # wide shots only on this map: crowd cards are ~20x too big here
        shot = re.search(r'"shot"\s+"([^"]+)"', b)
        shot = shot.group(1) if shot else ''
        if '_crowd_8dir.spr' in b and '"origin"' in b:
            if shot in refits:
                base = R.mapper(refits[shot]['v29'], refits[shot]['chart'])
                rot = refits[shot].get('orbit', 0)
                xy = lambda x, y, b=base, c=refits[shot]['chart'], r=rot: R.orbit(*b(x, y), c, r)
                o = re.search(r'"origin"\s+"([-\d.]+) ([-\d.]+) ([-\d.]+)"', b)
                x, y = xy(float(o.group(1)), float(o.group(2)))
                b = b.replace(o.group(0), '"origin" "%.0f %.0f %.0f"' % (x, y, R.cast_z(float(o.group(3)) - 36) + 36))
                a = re.search(r'"angles"\s+"([-\d.]+) ([-\d.]+) ([-\d.]+)"', b)
                if a:
                    b = b.replace(a.group(0), '"angles" "%s %.0f %s"' % (a.group(1), float(a.group(2)) + R.ROW_DEG + refits[shot].get('orbit', 0),
                                                                          a.group(3)))
                moved += 1
            else:
                unplaced.add(shot)
        keep.append(b)
    data = bytearray(chart_bsp.read_bytes())
    ents = entities(chart_bsp)
    payload = (ents + '\n' + '\n'.join(keep) + '\n').encode('latin-1') + b'\0'
    data.extend(b'\0' * (-len(data) % 4))
    struct.pack_into('<ii', data, 4, len(data), len(payload))
    data.extend(payload)
    chart_bsp.write_bytes(data)
    return dict(grafted=len(keep), crowd_moved=moved, crowd_unplaced=sorted(unplaced))


def set_aircraft_scale(bsp: Path, scale, per_name: dict | None = None) -> int:
    """Every aircraft card on the harbour map at one sprite scale (test switch PH_HARBOR_AIR_SCALE).
    The cards are 64 px wide; a Zero's 12 m span is about 12 units here, i.e. scale ~0.27."""
    data = bytearray(bsp.read_bytes())
    off, size = struct.unpack_from('<ii', data, 4)
    ents = data[off:off + size].decode('latin-1').rstrip('\0')
    n = 0

    def rep(m):
        nonlocal n
        b = m.group(0)
        if 'sprites/ph_aircraft_' not in b:
            return b
        tn = re.search(r'"targetname"\s+"([^"]*)"', b)
        sc = (per_name or {}).get(tn.group(1) if tn else '', scale)
        if sc is None:
            return b
        n += 1
        return re.sub(r'"scale"\s+"[^"]*"', '"scale" "%.3f"' % sc, b)
    ents = re.sub(r'\{[^{}]*\}', rep, ents, flags=re.S)
    payload = ents.encode('latin-1') + b'\0'
    data.extend(b'\0' * (-len(data) % 4))
    struct.pack_into('<ii', data, 4, len(data), len(payload))
    data.extend(payload)
    bsp.write_bytes(data)
    return n
