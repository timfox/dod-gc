"""The hybrid film (Tim, 27 Nov: "New map for wide shots only"): film-hybrid from film-short.

- Shots marked harbour in claude-cinematic-notes/newmap_shot_split.csv (column map_grouped) take their
  rails from film-newmap (refitted, no cast); every other shot keeps its old-map rails.
- Segment 8 reorder for 3 map changes: "Nevada's guns" (SQ10_SH001) and "Debris over dry dock"
  (SQ10_SH009) move to just after SQ11_SH004, ahead of the old-map rescue run.
- Prints the builder's --map-change arguments and the boot map.

usage: make_hybrid.py [--no-reorder]
"""
import csv
import json
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[3]
NOTES = Path.home() / 'Desktop/dodpt-gc/claude-cinematic-notes'
SRC, NEW, DST = HERE / 'film-short', HERE / 'film-newmap', HERE / 'film-hybrid'
MOVE = ['SQ10_SH001', 'SQ10_SH009', 'SQ10_SH101']   # (the AA-kill take follows the debris shot)
AFTER = 'SQ11_SH004'
OLD, HARBOR = 'ph_full_attack', 'ph_full_attack_harbor'


def main():
    reorder = '--no-reorder' not in sys.argv
    split = {r['shot']: r['map_grouped'] for r in csv.DictReader((NOTES / 'newmap_shot_split.csv').open())}
    if DST.exists():
        shutil.rmtree(DST)
    shutil.copytree(SRC, DST, symlinks=True)
    shutil.copy2(NEW / 'newmap_refit.json', DST / 'newmap_refit.json')
    harbour = [s for s, m in split.items() if m == 'harbour']
    for s in harbour:
        for ext in ('act', 'cam'):
            shutil.copy2(NEW / 'cine' / f'{s}.{ext}', DST / 'cine' / f'{s}.{ext}')
    rows = list(csv.DictReader((DST / 'timeline.csv').open()))
    order = [r['shot'] for r in rows]
    if reorder:
        move = [s for s in MOVE if s in order]
        for s in move:
            order.remove(s)
        i = order.index(AFTER) + 1
        order[i:i] = move
        by = {r['shot']: r for r in rows}
        rows = [by[s] for s in order]
        with (DST / 'timeline.csv').open('w', newline='') as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
        # the chain: each alias ends into the next shot of the new order; alias lines in that order
        cfg = (DST / 'film-ph_long.cfg').read_text().splitlines()
        alias = {}
        for l in cfg:
            m = re.match(r'alias (SQ\d+_SH\d+) "(.*)"$', l)
            if m:
                alias[m.group(1)] = m.group(2)
        nxt = {a: b for a, b in zip(order, order[1:])}
        out, placed = [], False
        for l in cfg:
            m = re.match(r'alias (SQ\d+_SH\d+) "(.*)"$', l)
            if not m:
                out.append(l)
                continue
            if placed:
                continue
            for s in order:
                if s not in alias:
                    continue
                v = alias[s]
                if s in nxt:
                    v = re.sub(r'cine_onend \w+', f'cine_onend {nxt[s]}', v)
                out.append(f'alias {s} "{v}"')
            placed = True
        (DST / 'film-ph_long.cfg').write_text('\n'.join(out) + '\n')
    maps = [HARBOR if split.get(s) == 'harbour' else OLD for s in order]
    changes = [f'{s}:{m}' for (p, s), (pm, m) in zip(zip(order, order[1:]), zip(maps, maps[1:])) if pm != m]
    (DST / 'hybrid.json').write_text(json.dumps(dict(order=order, maps=dict(zip(order, maps)), changes=changes,
                                                    harbour_shots=harbour), indent=1))
    print('harbour shots', len(harbour), 'changes', len(changes))
    print('boot', maps[0])
    print(' '.join('--map-change ' + c for c in changes))


if __name__ == '__main__':
    main()
