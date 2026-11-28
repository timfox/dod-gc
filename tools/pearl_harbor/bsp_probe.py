"""Point contents in a GoldSrc BSP (hull 0), for keeping generated cameras out of walls.
CONTENTS_EMPTY is -1; anything else (solid -2, water -3, sky -6) counts as blocked for a camera."""
import struct
from functools import lru_cache
from pathlib import Path

V29 = Path.home() / 'Desktop/dodpt-gc/claude-cinematic-build/src/v29_ph_full_attack.bsp'


@lru_cache(maxsize=4)
def load(path=str(V29)):
    d = Path(path).read_bytes()
    L = [struct.unpack_from('<2i', d, 4 + 8 * i) for i in range(15)]
    po, pn = L[1]
    planes = [struct.unpack_from('<4f', d, po + i * 20) for i in range(pn // 20)]
    no, nn = L[5]
    nodes = [struct.unpack_from('<i2h', d, no + i * 24) for i in range(nn // 24)]
    lo, ln = L[10]
    leafs = [struct.unpack_from('<i', d, lo + i * 28)[0] for i in range(ln // 28)]
    return planes, nodes, leafs


def contents(p, path=str(V29)):
    planes, nodes, leafs = load(path)
    n = 0
    while n >= 0:
        pl, c0, c1 = nodes[n]
        a, b, c, dist = planes[pl]
        n = c0 if a * p[0] + b * p[1] + c * p[2] - dist >= 0 else c1
    return leafs[-n - 1]


def clear(p, r=40.0, path=str(V29)):
    """Empty at p and around it (a camera's near-plane box)."""
    for dx in (-r, 0.0, r):
        for dy in (-r, 0.0, r):
            for dz in (-r, 0.0, r):
                if contents((p[0] + dx, p[1] + dy, p[2] + dz), path) != -1:
                    return False
    return True


def lift(p, path=str(V29), step=30.0, limit=600.0):
    """The camera point raised until clear (or as it was if nothing clears within limit)."""
    z = 0.0
    while z <= limit:
        q = (p[0], p[1], p[2] + z)
        if clear(q, path=path):
            return q
        z += step
    return p
