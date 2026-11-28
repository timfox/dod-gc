"""The hybrid film (Tim, 27 Nov: "New map for wide shots only"): film-hybrid from film-short.

- Shots marked harbour in claude-cinematic-notes/newmap_shot_split.csv (column map_grouped) take their
  rails from film-newmap (refitted, no cast); every other shot keeps its old-map rails.
- Segment 8 reorder for 3 map changes: "Nevada's guns" (SQ10_SH001) and "Debris over dry dock"
  (SQ10_SH009) move to just after SQ11_SH004, ahead of the old-map rescue run.
- Prints the builder's --map-change arguments and the boot map.

- 28 Nov, 5-change cut (default, Tim: "Move the morning wides only"): the SQ04 morning wides also go
  to the harbour; inside segment 5 the two old-map shots (Wheeler aircraft row, Japanese markings)
  move after "The first blasts", so the SQ04 wides play as one harbour run from the segment's start.
  --grouping 3: the earlier 3-change cut (CSV column map_grouped3), kept as the fallback.
  --grouping 7: also the SQ07 dogfight pair (map_grouped7; not chosen, kept as a switch).

usage: make_hybrid.py [--no-reorder] [--grouping 3|5|7]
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
MOVE7, AFTER7 = ['SQ04_SH004', 'SQ04_SH006'], 'SQ04_SH007'   # 7-change cut only
OLD, HARBOR = 'ph_full_attack', 'ph_full_attack_harbor'
# 28 Nov frame-rate pass: the slowest old-map shots see most of the v29 map through very wide lenses
# (measured 32-40 fps); a narrower lens keeps the subject and halves what is drawn
CAM_FOV = {'SQ12_SH005': 40.0, 'SQ12_SH003': 58.0, 'SQ06_SH005': 58.0}


def main():
    reorder = '--no-reorder' not in sys.argv
    grouping = sys.argv[sys.argv.index('--grouping') + 1] if '--grouping' in sys.argv else '5'
    g3 = grouping == '3'
    col = {'3': 'map_grouped3', '5': 'map_grouped', '7': 'map_grouped7'}[grouping]
    split = {r['shot']: r[col] for r in csv.DictReader((NOTES / 'newmap_shot_split.csv').open())}
    moves = [(MOVE, AFTER)] + ([] if g3 else [(MOVE7, AFTER7)])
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
        for mv, after in moves:
            move = [s for s in mv if s in order]
            for s in move:
                order.remove(s)
            i = order.index(after) + 1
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
    for shot, fov in CAM_FOV.items():
        cam = DST / 'cine' / f'{shot}.cam'
        rows_ = []
        for l in cam.read_text().splitlines():
            w = l.split()
            if w[:1] == ['key'] and len(w) >= 9:
                w[8] = '%.1f' % fov
                l = ' '.join(w)
            rows_.append(l)
        cam.write_text('\n'.join(rows_) + '\n')
    maps = [HARBOR if split.get(s) == 'harbour' else OLD for s in order]
    changes = [f'{s}:{m}' for (p, s), (pm, m) in zip(zip(order, order[1:]), zip(maps, maps[1:])) if pm != m]
    (DST / 'hybrid.json').write_text(json.dumps(dict(order=order, maps=dict(zip(order, maps)), changes=changes,
                                                    harbour_shots=harbour), indent=1))
    print('harbour shots', len(harbour), 'changes', len(changes))
    print('boot', maps[0])
    print(' '.join('--map-change ' + c for c in changes))


if __name__ == '__main__':
    main()
