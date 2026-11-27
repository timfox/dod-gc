"""Proposal table: shot lengths without narration (read-only; no re-cut)."""
import csv, json, sys
from pathlib import Path
R = Path('/home/tim/Desktop/dodpt-gc/pearl-harbor-long-claude')
rows = list(csv.DictReader(open(R / 'film-long/timeline.csv')))
sj = {x['id']: x for x in json.load(open(R / 'data/pearl_harbor/shots.json'))['shots']}
air = set(json.load(open(R / 'data/pearl_harbor/aircraft_cards_v29.json')))


def info(shot):
    a = (R / f'film-long/cine/{shot}.act').read_text()
    c = [l.split() for l in (R / f'film-long/cine/{shot}.cam').read_text().splitlines() if l.startswith('key ')]
    moving = any(abs(float(c[i][j]) - float(c[0][j])) > 5 for i in range(len(c)) for j in (2, 3, 4, 6))
    expl = a.count(' explosion ')
    fx = sum(1 for l in a.splitlines() if l.startswith('fx '))
    actors = a.count('\nactor ')
    return moving, expl, fx, actors


out = []
tot_old = tot_new = 0.0
for r in rows:
    s = r['shot']
    d = float(r['duration'])
    src = float(r['source_duration'])
    moving, expl, fx, actors = info(s)
    what = sj.get(s, {}).get('title', '')
    action = s in air or expl > 0
    # without narration a shot holds while something happens or the camera moves:
    # base = the source (pre-stretch) length; action shots keep up to 1.5x it; static, empty shots
    # get 5-6 s and are flagged
    if action or moving:
        new = min(d, max(src, 6.0) * (1.5 if action else 1.2))
        flag = ''
    elif fx or actors:
        new = min(d, max(src, 6.0))
        flag = 'quiet'
    else:
        new = min(d, 5.0)
        flag = 'STATIC/EMPTY: cut or 5 s'
    new = round(new, 1)
    tot_old += d
    tot_new += new
    out.append((r['segment'], s, d, new, what, ('camera moves; ' if moving else 'static camera; ') +
                (f'{expl} explosions; ' if expl else '') + ('aircraft; ' if s in air else '') +
                (f'{actors} figures; ' if actors else ''), flag))
w = csv.writer(open(sys.argv[1], 'w', newline=''))
w.writerow(['segment', 'shot', 'current_s', 'proposed_s', 'title', 'what is on screen', 'flag'])
for o in out:
    w.writerow(o)
print('current %.1f min, proposed %.1f min, flagged static/empty %d, quiet %d' % (
    tot_old / 60, tot_new / 60, sum(1 for o in out if o[6].startswith('STATIC')), sum(1 for o in out if o[6] == 'quiet')))
