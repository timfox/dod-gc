"""Complete no-narration cut: all 104 packet shots, in historical order, one map.

film-short (recut_short.py) dropped 29 quiet shots and kept the radio play's order (the Opana
radar before the Ward, Nevada's guns after the rescue run). This writes film-complete/ from
film-long/ with:
  - every one of the 104 shots kept; quiet shots get the short cut's lengths (6 s or less);
  - the shots in packet time order (shots.json historical_time_hst, ties by packet order), so
    SQ07's airfield crosscut sits between the harbour shots it overlaps in time;
  - the same action windows, spectator takes and battle-sound beds as the short cut (the spectator
    takes follow the shot they were placed after);
  - the whole film on the old map ph_full_attack. The engine heap on that map shrinks to about 17 KB
    free after roughly 60 shots and the chain then stops (29 Nov), so map_changes.txt lists a reload of
    the same map every --reload-every shots (about 4-5 s of black each; changelevel gives the heap
    back, 103 KB free after a reload). Pass its contents to build_long_iso.py as --map-change args;
  - beds handed out in play order: the shots, in order, fill ph_e2s3, then ph_e2s4, ... so each
    bed is one contiguous run and the segment chain (build_long_iso.segment_chain) stays valid.
    timeline.csv keeps the packet segment of each shot: battle_audio and air_action use it for
    their AA intensity, not for the bed.
usage: recut_complete.py [--out film-complete] [--reload-every 12]
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import re
import sys
import wave
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import recut_short as rs  # noqa: E402
import air_spectator as spec  # noqa: E402

HERE = rs.HERE
BEDS = [f'media/ph_e2s{n}.wav' for n in range(3, 9)]


def hst_minutes(s):
    h, m = s['historical_time_hst'].split(':')
    return int(h) * 60 + int(m)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--src', type=Path, default=HERE / 'film-long')
    ap.add_argument('--out', type=Path, default=HERE / 'film-complete')
    ap.add_argument('--reload-every', type=int, default=12, help='same-map reload before every Nth shot (0: none)')
    a = ap.parse_args()
    rows = list(csv.DictReader(open(a.src / 'timeline.csv')))
    by = {r['shot']: r for r in rows}
    shots = json.load(open(HERE / 'data/pearl_harbor/shots.json'))['shots']
    hst = {s['id']: hst_minutes(s) for s in shots}
    title = {s['id']: s['title'] for s in shots}
    packet_idx = {s['id']: i for i, s in enumerate(shots)}
    air = set(json.load(open(HERE / 'data/pearl_harbor/aircraft_cards_v29.json')))
    new_len = rs.proposed(rows, a.src / 'cine', air)

    (a.out / 'cine').mkdir(parents=True, exist_ok=True)
    for p in (a.src / 'cine').iterdir():
        if not p.name.startswith('SQ'):
            (a.out / 'cine' / p.name).write_bytes(p.read_bytes())
    for name in ('audio', 'stage1-media'):
        link = a.out / name
        if not link.exists():
            os.symlink(os.path.relpath(a.src / name, a.out), link)

    order = sorted(by, key=lambda s: (hst[s], packet_idx[s]))
    kept = [by[s] for s in order]
    spec_parent = {}
    for after, new, kind, length in rs.SPECTATOR:
        i = next(k for k, r in enumerate(kept) if r['shot'] == after)
        row = dict(kept[i], shot=new, duration='%.3f' % length, source_duration='%.3f' % length,
                   note='spectator ' + kind)
        if kind == 'dogfight':
            seed = spec.pick_seed(rs.SPEC_CENTRE, length)
            info = spec.write_shot(a.out / 'cine', new, rs.SPEC_CENTRE, length, seed, 'chase')
        elif kind in rs.GROUND:
            g = rs.GROUND[kind]
            seed = spec.pick_ground_seed(g['cam'], g['centre'], length)
            info = spec.write_ground_shot(a.out / 'cine', new, g['cam'], g['centre'], length, seed, gun_pos=g['gun'],
                                          ground_z=g['ground'], filmgc=True)
        elif kind.startswith('take_'):
            planes, fx = spec.TAKES[kind[5:]](length)
            info = spec.write_path_shot(a.out / 'cine', new, planes, length, fx=fx, note=kind)
        else:
            info = spec.write_strafe_shot(a.out / 'cine', new, (1700.0, 150.0, 600.0), (2350.0, 500.0), length)
        print('spectator', new, kind, info)
        new_len[new] = length
        kept.insert(i + 1, row)
        spec_parent[new] = after
        hst[new] = hst[after]
        title[new] = 'spectator ' + kind

    cap = {}
    for b in BEDS:
        with wave.open(str(a.src / 'audio' / Path(b).name)) as w:
            cap[b] = w.getnframes() / w.getframerate()
    cfg_src = (a.src / 'film-ph_long.cfg').read_text().splitlines()
    sil = next(re.search(r'(media/ph_e2s_silence\.wav)', l).group(1) for l in cfg_src if 'ph_e2s_silence' in l)

    bed_of, pos_of, bi, used = {}, {}, 0, 0.0
    for r in kept:
        L = new_len[r['shot']]
        if used + L > cap[BEDS[bi]]:
            bi += 1
            used = 0.0
            if bi >= len(BEDS):
                raise SystemExit('the beds are too short for this cut')
        bed_of[r['shot']], pos_of[r['shot']] = BEDS[bi], used
        used += L

    trims, tl = {}, []
    lines = [l for l in cfg_src if not l.startswith('alias ')]
    lines[0:2] = ['// Pearl Harbor complete cinematic (no narration, battle sound, packet time order): generated by',
                  '// tools/pearl_harbor/recut_complete.py from film-long. Each shot seeks its own bed offset.']
    for i, r in enumerate(kept):
        s, L = r['shot'], new_len[r['shot']]
        trims[s] = 0.0 if s in spec_parent else rs.trim_shot(a.src / 'cine', a.out / 'cine', s, float(r['duration']), L)
        nxt = kept[i + 1]['shot'] if i + 1 < len(kept) else s
        bp = '' if pos_of[s] == 0 else ' %d' % (int(round(pos_of[s] * rs.SR_BYTES)) & ~1)
        lines.append(f'alias {s} "film_cast {s}; music {bed_of[s]} {sil}{bp}; cine_onend {nxt}; cine_play {s}"')
        tl.append(dict(r, duration='%.3f' % L, mix_start='', stretch='', hst='%02d:%02d' % divmod(hst[s], 60),
                       note=(r.get('note', '') + ' complete cut').strip()))
    lines.append(f'alias PH_START "film_cast {kept[0]["shot"]}; cine_onend {kept[0]["shot"]}; cine_play PH_PRIMER"')
    (a.out / 'film-ph_long.cfg').write_text('\n'.join(lines) + '\n')
    with open(a.out / 'timeline.csv', 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(tl[0].keys()))
        w.writeheader()
        w.writerows(tl)

    reloads = [r['shot'] for n, r in enumerate(kept, 1) if a.reload_every and n > 1 and (n - 1) % a.reload_every == 0]
    (a.out / 'map_changes.txt').write_text(' '.join(f'--map-change {s}:ph_full_attack' for s in reloads) + '\n')

    tot = sum(new_len[r['shot']] for r in kept)
    with open(a.out / 'RECUT.md', 'w') as f:
        f.write('# Complete cut (no narration, packet time order, old map)\n\n')
        f.write(f'{len(kept)} shots ({len(kept) - len(spec_parent)} packet shots + {len(spec_parent)} spectator takes), '
                f'{tot:.0f} s ({tot / 60:.1f} min).\n\n')
        f.write('| # | start | HST | shot | s | bed | title |\n|---|---|---|---|---|---|---|\n')
        t = 0.0
        for n, r in enumerate(kept, 1):
            s = r['shot']
            f.write(f"| {n} | {int(t // 60)}:{int(t % 60):02d} | {int(hst[s] // 60):02d}:{int(hst[s] % 60):02d} | {s} | "
                    f"{new_len[s]:.1f} | {Path(bed_of[s]).stem[-1]} | {title[s]} |\n")
            t += new_len[s]
    print(f'{len(kept)} shots, {tot:.0f} s ({tot / 60:.1f} min); beds used: ' +
          ', '.join(f'{Path(b).stem[-1]}={sum(new_len[k] for k in bed_of if bed_of[k] == b):.0f}s' for b in BEDS))


if __name__ == '__main__':
    main()
