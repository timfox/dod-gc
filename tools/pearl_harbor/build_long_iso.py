#!/usr/bin/env python3
"""Package the long cinematic onto a disc built from an existing, Dolphin-verified Pearl Harbor ISO.

The base ISO (default: Codex's v29 full-104 build) already holds the compiled map, vista,
textures, sprites and the adaptive DOL. This script extracts it, swaps in the re-timed rails
and shot chain from film-long/, adds the per-segment PCM audio under media/, and rebuilds a
hybrid GameCube/ISO9660 disc with the engine's own build_disc() (same DOL, new FST/apploader).
Nothing in the base ISO's folder is modified.
"""
from __future__ import annotations
import argparse, csv, importlib.util, json, os, re, shutil, struct, subprocess, sys, zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parents[2]
ENGINE = Path('/run/media/tim/Expansion/xash3d-gc')
BASE = Path('/home/tim/Desktop/dodpt-gc/pearl-harbor/out/ph_engine_vista_dod_build/v25/ph-vista-dod-v29-full-104-period16.iso')

def extract_dol(iso: Path, out: Path):
    with iso.open('rb') as f:
        f.seek(0x420); off = struct.unpack('>I', f.read(4))[0]
        f.seek(off); h = f.read(0x100)
        offs = struct.unpack('>18I', h[:72]); sizes = struct.unpack('>18I', h[0x90:0x90 + 72])
        end = max(o + s for o, s in zip(offs, sizes) if s)
        f.seek(off); out.write_bytes(f.read(end))

START = None
SEG_FILES: dict[str, str] = {}
SPLIT = None        # 'PHSEG<n>': the film changes to the harbour map at this segment (--newmap-split)
HARBOR_MAP = 'ph_full_attack_harbor'
SEG_CHUNK = 10
CHANGES: dict = {}   # hybrid film: shot -> map it needs when the film arrives there (--map-change)

def segment_chain(out: list[str]) -> list[str]:
    """Keep only one audio segment's shot aliases in memory at a time.

    Defining all 104 shot aliases in listenserver.cfg used most of the free MEM1 heap; whenever
    the engine grew by a few hundred bytes the definitions ran it dry part-way through the file,
    the rest of the file was dropped and the film never started (26 Nov 2026). Each segment's
    aliases now live in ph/s<seg>.cfg. The last shot of a segment hands over to PHSEG<next>,
    which execs the next file; that file first unaliases the previous segment."""
    alias_re = re.compile(r'alias (SQ\d+_SH\d+) "(.*)"$')
    segs: list[tuple[str, list[tuple[str, str]]]] = []
    for l in out:
        m = alias_re.match(l)
        if not m: continue
        sm = re.search(r'music m/(\w+)\.wav', m.group(2))
        seg = sm.group(1) if sm else (segs[-1][0] if segs else '0')
        if not segs or segs[-1][0] != seg: segs.append((seg, []))
        segs[-1][1].append((m.group(1), m.group(2)))
    if len(segs) < 2:
        return out
    # 27 Nov: segment 8's 30 aliases ran MEM1 dry on the harbour map (OOM reclaim, then a hang at the
    # hand-over). Long segments go in chunks of SEG_CHUNK shots: s8.cfg, s8b.cfg, s8c.cfg...
    chunked = []
    for seg, al in segs:
        for c in range(0, len(al), SEG_CHUNK):
            chunked.append((seg if c == 0 else seg + 'bcdefgh'[c // SEG_CHUNK - 1], al[c:c + SEG_CHUNK]))
    segs = chunked
    first = {seg: al[0][0] for seg, al in segs}
    where = {name: seg for seg, al in segs for name, _ in al}
    SEG_FILES.clear()
    prev_names: list[str] = []
    for k, (seg, al) in enumerate(segs):
        body = [f'unalias {n}' for n in prev_names]
        for i, (name, val) in enumerate(al):
            if i == len(al) - 1 and k + 1 < len(segs):
                val = val.replace(f'cine_onend {segs[k + 1][1][0][0]}', f'cine_onend PHSEG{segs[k + 1][0]}')
            body.append(f'alias {name} "{val}"')
        SEG_FILES[f'ph/s{seg}.cfg'] = '\n'.join(body) + '\n'
        prev_names = [n for n, _ in al]
    keep = [l for l in out if not alias_re.match(l)]
    hand = [f'alias PHSEG{seg} "exec ph/s{seg}.cfg; {first[seg]}"' for seg, _ in segs[1:]]
    # the opening shot's segment file goes in before the line that starts the film
    start_line = next((i for i, l in enumerate(keep) if l.strip() in where or l.strip() == 'PH_START'), None)
    if start_line is None:
        return out
    st = keep[start_line].strip()
    seg0 = where.get(st, segs[0][0])
    i_onend = next((i for i, l in enumerate(keep) if l.startswith('cine_onend ')), start_line)
    ins = min(i_onend, start_line)
    return keep[:ins] + hand + [f'exec ph/s{seg0}.cfg'] + keep[ins:]

ZOO = Path.home() / 'Desktop/dodpt-gc/pearl-harbor/out/asset_zoo/archipelago-32'
# the P-40B and P-36C sets are left out until a shot uses them: their 1 MB of ARAM goes to the 256 px ships
VIEW_SETS = {'ze': 'Mitsubishi_A6M2_Zero', 'va': 'Aichi_D3A1_Val', 'ka': 'Nakajima_B5N2_Kate'}
# 16 headings x {0, 20, 50, -35} degrees of the 114-view capture (0-31 at 0, 32-63 at 20, 64-95 at 50,
# 97-112 at -35); the engine picks one per frame (ref/gx/r_sprite.c R_GCFilmViewTex)
# 50 degree set left out (the pack holds 512 textures, 508 streamed): from that high the engine falls
# back to the 8-view card
VIEW_IDS = [a * 2 for a in range(16)] + [32 + a * 2 for a in range(16)] + [97 + a for a in range(16)]

# P-40B for the dogfight shots (air_action.py), added only when a shot flies one: 0 and 20 degree
# headings (32 views, 256 KB of ARAM); from 20 degrees up the card frame stands in
EXTRA_VIEW_SETS = {}
P36_VIEWS = ('Curtiss_P_36C_Hawk', sorted({a * 2 for a in range(6, 11)} | {32 + a * 2 for a in range(6, 11)}))
P40_VIEWS = ('Curtiss_P_40B_Warhawk', [a * 2 for a in range(16)] + [32 + a * 2 for a in range(16)])   # 0 and 20 deg: chase cameras sit level or above

ZOO_HIRES = Path.home() / 'Desktop/dodpt-gc/pearl-harbor/out/asset_zoo/hires'
HIRES_KEYS = ('ze', 'p4', 'p3')
# the rear arc (headings 135-225 deg) at 0 and 20 deg elevation: what a chase camera sees
HIRES_VIEWS = {a * 2 for a in range(6, 11)} | {32 + a * 2 for a in range(6, 11)}


def append_aircraft_views(gct: Path) -> int:
    """Step D: append the baked aircraft impostor views to the map's world texture pack as 128x128
    1-bit-alpha CMPR, flagged ARAM-only (flags & 4), named phv_<type>_<view>."""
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
    sets = [(k, f, VIEW_IDS) for k, f in VIEW_SETS.items()] + [(k, f, ids) for k, (f, ids) in EXTRA_VIEW_SETS.items()]
    hires = os.environ.get('PH_AIR_HIRES')
    n_hi = 0
    for key, folder, view_ids in sets:
        for vid in view_ids:
            edge = 128
            src = ZOO / folder / 'frames' / f'{vid:02d}.png'
            if hires and key in HIRES_KEYS and vid in HIRES_VIEWS:
                # chase cameras sit behind and a little above: those views at 256 px from the 512 px capture
                ring, a = (0, vid // 2) if vid < 32 else (1, (vid - 32) // 2)
                src, edge = ZOO_HIRES / folder / f'{ring * 16 + a:02d}.png', 256
                n_hi += 1
            im = Image.open(src).convert('RGBA')
            if im.size != (edge, edge):
                im = im.resize((edge, edge), Image.LANCZOS)
            px = np.asarray(im)
            cm = gx_cmpr_encode_blocks(px[..., :3].copy(), px[..., 3] >= 128)
            while len(data) % 32: data.append(0)
            table.append(f'phv_{key}_{vid:03d}'.encode().ljust(16, b'\0') + struct.pack('>HHBBHI', edge, edge, 1, 1 | 4, 0, len(data)))
            data += cm
    if n_hi:
        print('aircraft views at 256 px:', n_hi)
    n2 = len(table)
    first2 = (12 + n2 * 28 + 31) & ~31
    out = bytearray(b'GCWT' + struct.pack('>II', n2, len(data)) + b''.join(table))
    out += b'\0' * (first2 - len(out))
    gct.write_bytes(bytes(out + data))
    return n2 - n

def patch_cfg(text: str, chain: str) -> str:
    """Replace the old SQ alias block with the long chain; keep everything else."""
    new_alias = [l for l in chain.splitlines() if l.startswith('alias ')]
    out, done = [], False
    for l in text.splitlines():
        if re.match(r'alias SQ\d+_SH\d+ ', l):
            if not done:
                out += new_alias; done = True
            continue
        out.append(l)
    assert done, 'no alias block found'
    if not START and any(l.startswith('alias PH_START ') for l in new_alias):
        # open on the primer hold; it hands over to the first shot, which starts segment 3 audio
        out = [l for l in out if l.strip() != 'cine_onend SQ01_SH001']
        out = [('PH_START' if l.strip() == 'SQ01_SH001' else l) for l in out]
    if START:
        out = [('cine_onend ' + START if l.strip() == 'cine_onend SQ01_SH001' else (START if l.strip() == 'SQ01_SH001' else l)) for l in out]
    # Film block first: on some builds the client finished loading while this file was still being
    # executed and the lines after the DoD tracer settings never ran, so the film never started
    # (26 Nov: C47 and a diagnostic build sat in the map with no CINE START).
    i0 = next((i for i, l in enumerate(out) if l.startswith('// >>> film block')), None)
    i1 = next((i for i, l in enumerate(out) if l.startswith('// <<< film block')), None)
    if i0 is not None and i1 is not None and i1 > i0:
        out = out[i0:i1 + 1] + out[:i0] + out[i1 + 1:]
    out = segment_chain(out)
    if SPLIT:
        # The map change: the segment hand-over points the game's listen-server config (cvar
        # lservercfgfile, run by the game on every level start) at ph/harbor.cfg and changes level.
        # ph/harbor.cfg repeats the film settings and goes on with the segment; the aliases survive.
        hit = False
        for i, l in enumerate(out):
            m = re.match(r'alias (%s) "(.*)"$' % SPLIT, l)
            if m:
                out[i] = f'alias {SPLIT}_GO "{m.group(2)}"'
                out.insert(i + 1, f'alias {SPLIT} "set cine_holdload 1; lservercfgfile ph/harbor.cfg; changelevel {HARBOR_MAP}"')
                hit = True
                break
        assert hit, 'no ' + SPLIT
        i0 = next(i for i, l in enumerate(out) if l.startswith('// >>> film block'))
        i1 = next(i for i, l in enumerate(out) if l.startswith('// <<< film block'))
        keep = [l for l in out[i0 + 1:i1 - 1] if not l.startswith(('alias ', 'exec ', 'unalias '))]
        SEG_FILES['ph/harbor.cfg'] = '\n'.join(keep + [f'{SPLIT}_GO']) + '\n'
    if CHANGES:
        # Hybrid film (27 Nov, Tim: "New map for wide shots only"): the shot before each change ends
        # into PHMAP_<shot>, which blanks the screen, points the game's listen-server config at
        # ph/m_<shot>.cfg and changes level; that file repeats the film settings and goes on with
        # whatever the hand-over was (the shot itself, or the next alias file's PHSEG).
        i0 = next(i for i, l in enumerate(out) if l.startswith('// >>> film block'))
        i1 = next(i for i, l in enumerate(out) if l.startswith('// <<< film block'))
        settings = [l for l in out[i0 + 1:i1 - 1] if not l.startswith(('alias ', 'exec ', 'unalias ', 'cine_onend '))]
        firsts = {}
        for l in out:
            m = re.match(r'alias (PHSEG\w+) "exec (ph/s\w+\.cfg); (SQ\d+_SH\d+)"$', l)
            if m:
                firsts[m.group(3)] = m.group(1)
        targets = {shot: firsts.get(shot, shot) for shot in CHANGES}
        hits = set()
        for rel in list(SEG_FILES):
            txt = SEG_FILES[rel]
            for shot, tok in targets.items():
                new = txt.replace(f'cine_onend {tok};', f'cine_onend PHMAP_{shot};')
                if new != txt:
                    hits.add(shot)
                txt = new
            SEG_FILES[rel] = txt
        add = []
        for shot, mp in CHANGES.items():
            add.append(f'alias PHMAP_{shot} "set cine_holdload 1; lservercfgfile ph/m_{shot}.cfg; changelevel {mp}"')
            SEG_FILES[f'ph/m_{shot}.cfg'] = '\n'.join(settings + [targets[shot]]) + '\n'
        out = out[:i0 + 1] + add + out[i0 + 1:]
        missing = set(CHANGES) - hits
        assert not missing, f'map change shots with no hand-over found: {missing}'
    if os.environ.get('PH_CFG_EXTRA'):        # test switch: extra console lines at the top
        out = os.environ['PH_CFG_EXTRA'].split(';') + out
    if os.environ.get('PH_CFG_MARKERS'):
        out = [x for i, l in enumerate(out) for x in ([l, f'echo PHCFG {i}'] if i % 8 == 7 else [l])]
    return '\n'.join(out) + '\n'

def shrink_spr(data: bytes, factor: int = 2) -> bytes:
    """Halve the resolution of an indexed GoldSrc SPR (single, group and 8-way angled
    frames). Transparent index 255 (alpha-test format) wins only if most of the block is clear."""
    hdr = bytearray(data[:40]); pc = struct.unpack_from('<h', data, 40)[0]
    pos = 42 + pc * 3; out = bytearray(data[:pos])
    mw, mh = struct.unpack_from('<ii', hdr, 20)
    struct.pack_into('<ii', out, 20, max(1, mw // factor), max(1, mh // factor))
    rad = struct.unpack_from('<i', hdr, 16)[0]; struct.pack_into('<i', out, 16, max(1, rad // factor))
    nframes = struct.unpack_from('<i', hdr, 28)[0]
    def frame(p):
        ox, oy, w, h = struct.unpack_from('<iiii', data, p); px = data[p + 16:p + 16 + w * h]
        nw, nh = max(1, w // factor), max(1, h // factor); res = bytearray(nw * nh)
        for y in range(nh):
            for x in range(nw):
                blk = [px[(y * factor + j) * w + x * factor + i] for j in range(factor) for i in range(factor)
                       if y * factor + j < h and x * factor + i < w]
                op = [v for v in blk if v != 255]
                res[y * nw + x] = max(set(op), key=op.count) if len(op) * 2 >= len(blk) else 255
        return struct.pack('<iiii', ox // factor, oy // factor, nw, nh) + bytes(res), p + 16 + w * h
    for _ in range(nframes):
        ft = struct.unpack_from('<i', data, pos)[0]; out += data[pos:pos + 4]; pos += 4
        if ft == 0:
            fr, pos = frame(pos); out += fr
        elif ft == 2 and struct.unpack_from('<i', data, pos)[0] < 0:
            # FRAME_ANGLED written without a group header (crowd sheets): eight frames follow.
            # Mod_SwapSprite wants the count and intervals, so write the canonical layout.
            out += struct.pack('<i8f', 8, *([0.1] * 8))
            for _ in range(8):
                fr, pos = frame(pos); out += fr
        else:
            n = struct.unpack_from('<i', data, pos)[0]; out += data[pos:pos + 4 + 4 * n]; pos += 4 + 4 * n
            for _ in range(n):
                fr, pos = frame(pos); out += fr
    return bytes(out)

AIRCRAFT_SPRITE_SHRINK = 2       # 128 px -> 64 px views (132 KB -> 33 KB each)
AIRCRAFT_SCALE_BOOST = 2.2
HUD_SPRITE_SHRINK = 8           # film disc only: 256x256 HUD sheet -> 32x32
CROWD_SPRITE_SHRINK = 2         # 32x48 -> 16x24 frames (195 KB -> ~50 KB each)       # on top of the shrink compensation, so passes read at distance

def stage_baked_aircraft(bsp: Path, assignments: dict) -> int:
    """Point the placeholder aircraft cards of chosen shots at the already-baked Meshy sprites
    (sprites/ph_aircraft_<kate|val|zero>_8dir.spr). Same method as stage_mesh_aircraft_entities.py:
    the edited entity lump is appended and the lump header repointed."""
    data = bytearray(bsp.read_bytes())
    version, off, size = struct.unpack_from('<iii', data)
    assert version == 30
    ents = data[off:off + size].decode('latin-1'); n = 0
    def rep(m):
        nonlocal n
        b = m.group(0); sm = re.search(r'"shot"\s+"([^"]+)"', b)
        if 'sprites/ph_aircraft_imposter' not in b or not sm or sm.group(1) not in assignments: return b
        n += 1
        sc = re.search(r'"scale"\s+"([0-9.]+)"', b)
        if sc:
            b = b.replace(sc.group(0), f'"scale" "{float(sc.group(1)) * AIRCRAFT_SPRITE_SHRINK * AIRCRAFT_SCALE_BOOST:.2f}"')
        return re.sub(r'"model"\s+"sprites/ph_aircraft_imposter(?:_light)?\.spr"',
                      f'"model" "sprites/ph_aircraft_{assignments[sm.group(1)]}_8dir.spr"', b)
    def crowd_scale(m):
        b = m.group(0)
        if '_crowd_8dir.spr' not in b: return b
        sc = re.search(r'"scale"\s+"([0-9.]+)"', b)
        if sc: return b.replace(sc.group(0), f'"scale" "{float(sc.group(1)) * CROWD_SPRITE_SHRINK:.2f}"')
        return b.rstrip('}').rstrip() + f' "scale" "{CROWD_SPRITE_SHRINK:.2f}" }}'
    ents = re.sub(r'\{[^{}]*\}', crowd_scale, ents, flags=re.S)
    counters = {}
    def name_air(m):
        b = m.group(0); sm = re.search(r'"shot"\s+"([^"]+)"', b)
        if not sm or 'sprites/ph_aircraft' not in b or '"targetname"' in b: return b
        i = counters.get(sm.group(1), 0); counters[sm.group(1)] = i + 1
        return b.rstrip('}').rstrip() + f' "targetname" "PH_AIR_{sm.group(1)}_{i}" }}'
    payload = re.sub(r'\{[^{}]*\}', name_air, re.sub(r'\{[^{}]*\}', rep, ents, flags=re.S), flags=re.S).encode('latin-1')
    if not payload.endswith(b'\0'): payload += b'\0'
    data.extend(b'\0' * (-len(data) % 4)); struct.pack_into('<ii', data, 4, len(data), len(payload)); data.extend(payload)
    bsp.write_bytes(data)
    return n

FILMGC = Path.home() / 'Desktop/dodpt-gc/claude-cinematic-build/src/FilmGc'
SPLITTER = Path.home() / 'Desktop/dodpt-gc/claude-cinematic-build/src/dod-gc-tools/split_studio_mdl.py'
HL_DIR = Path.home() / 'snap/steam/common/.local/share/Steam/steamapps/common/Half-Life'


def build_film_body(work: Path, dod: Path) -> bytes:
    """us-inf.mdl + FilmGc asset moves -> GameCube split (core bytes; the anim pack lands in dod)."""
    sys.path.insert(0, str(HERE / 'tools/pearl_harbor'))
    import air_spectator as spec
    work.mkdir(parents=True, exist_ok=True)
    body = work / 'us-inf.mdl'
    env = dict(os.environ, FILM_HL_DIR=str(HL_DIR), TMPDIR='/dev/shm')
    subprocess.run([sys.executable, str(FILMGC / 'tools/film/mdl_film.py'), 'build',
                    str(HL_DIR / 'dod/models/player/us-inf/us-inf.mdl'), str(body)] + spec.FILMGC_MOVES,
                   check=True, env=env, cwd=FILMGC, stdout=subprocess.DEVNULL)
    split = work / 'split'
    subprocess.run([sys.executable, str(SPLITTER), 'split', str(body), str(split), '--pack',
                    'models/player/anim_%s.gca', '--mesh-pack', 'models/player/mesh_%s.gcm'], check=True,
                   stdout=subprocess.DEVNULL)
    for pack in split.glob('anim_*.gca'):
        shutil.copy2(pack, dod / 'models/player' / pack.name)
        print('film body animation pack', pack.name, pack.stat().st_size)
    core = (split / 'us-inf.mdl').read_bytes()
    print('film body core', len(core), 'bytes,', len(spec.FILMGC_MOVES), 'FilmGc moves')
    return core


JP_PACK = Path.home() / 'Desktop/dodpt-gc/pearl-harbor/assets/pearl_harbor/source_art/dod_jp_skins/dod/models/player/axis-inf'
# the deck crew's FilmGc moves on the Japanese body (its own animation pack)
JP_MOVES = ['craft_wave1', 'craft_cheer1']
# Japanese crew variants (the pack's SHENTI body part, 6 one-piece outfits): body value -> outfit
# every Axis stand-in stands on the v29 carrier deck set (-2385 2382 151): Japanese in every shot
JP_OFFICER, JP_PRIVATE = 2, 3          # Jp3: no helmet, officer's cap; Jp4: helmeted private


def build_japan_body(work: Path, dod: Path, moves: bool) -> tuple:
    """The Japan pack's soldier (a stock copy, never edited in place) as the Axis body: (core, skins)."""
    work.mkdir(parents=True, exist_ok=True)
    body = work / 'axis-inf.mdl'
    shutil.copy2(JP_PACK / 'axis-inf.mdl', body)
    tex = work / 'axis-infT.mdl'
    shutil.copy2(JP_PACK / 'axis-infT.mdl', tex)
    if moves:
        env = dict(os.environ, FILM_HL_DIR=str(HL_DIR), TMPDIR='/dev/shm')
        out = work / 'axis-inf_film.mdl'
        subprocess.run([sys.executable, str(FILMGC / 'tools/film/mdl_film.py'), 'build', str(body), str(out)] + JP_MOVES,
                       check=True, env=env, cwd=FILMGC, stdout=subprocess.DEVNULL)
        body = out
    sp = importlib.util.spec_from_file_location('split_studio_mdl', SPLITTER)
    split = importlib.util.module_from_spec(sp); sp.loader.exec_module(split)
    files, _ = split.split(body.read_bytes(), 'axis-inf', pack_path='models/player/anim_%s.gca')
    core = files['axis-inf.mdl']
    core, meshes = split.stream_meshes(core, 'models/player/mesh_%s.gcm')
    files.update(meshes)
    for name, payload in files.items():
        if name.endswith(('.gca', '.gcm')):
            (dod / 'models/player' / name).write_bytes(payload)
            print('japan body pack', name, len(payload))
    ds = importlib.util.spec_from_file_location('gcdisc_skins', ENGINE / 'scripts/build-gamecube-disc.py')
    gd = importlib.util.module_from_spec(ds); sys.modules['gcdisc_skins'] = gd; ds.loader.exec_module(gd)
    skins = gd.gc_cmpr_skin_companion_bytes(tex, max_edge=gd.GC_PLAYER_SKIN_EDGE, part_edge=gd.GC_PLAYER_PART_EDGE)
    print('japan body core', len(core), 'bytes, skins', len(skins or b''), 'bytes,',
          len(JP_MOVES) if moves else 0, 'FilmGc moves')
    return core, skins


def japan_crew_cast(cine: Path, moves: bool) -> list:
    """Axis stand-ins in the shots -> Japanese outfits (officer + private), the deck crew waving and cheering."""
    done, fixed = [], []
    for act in sorted(cine.glob('SQ*_SH*.act')):
        lines, cur, n = act.read_text().splitlines(), None, 0
        for i, l in enumerate(lines):
            w = l.split()
            if w[:1] == ['actor']:
                cur = w if len(w) > 2 and w[2] == 'axis' else None
                if cur:
                    officer = n == 0
                    w[4] = str(JP_OFFICER if officer else JP_PRIVATE)
                    lines[i] = ' '.join(w); n += 1
            elif w[:1] == ['key'] and cur and moves and len(w) == 7 and w[6] == 'stand':
                lines[i] = l + (' film_wave loop' if cur[1] == 'crew_01' else ' film_craft_cheer1 loop')
            elif w[:1] in (['prop'], ['fx']):
                cur = None
        if n or act.stem in fixed:
            act.write_text('\n'.join(lines) + '\n')
        if n:
            done.append(act.stem)
    return done


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--base', type=Path, default=BASE)
    ap.add_argument('--film', type=Path, default=HERE / 'film-long')
    ap.add_argument('--work', type=Path, default=Path('/dev/shm/ph-long-claude/build'))
    ap.add_argument('--output', type=Path, required=True)
    ap.add_argument('--baked-aircraft', action='append', default=[], metavar='SHOT:kate|val|zero',
                    help='use the already-baked Meshy aircraft sprite in this shot (repeatable)')
    ap.add_argument('--baked-aircraft-all', action='store_true', help='use the baked Kate/Val/Zero sprite in every aircraft shot (variant from the shot text)')
    ap.add_argument('--ship-cards-default', action='store_true', help='ship cards in every shot listed in ship_impostors.PLACEMENTS')
    ap.add_argument('--ship-cards', action='append', default=[], help='KEY:SHOT ship impostor card (ship_impostors.SHIPS); repeatable')
    ap.add_argument('--aircraft-views', action='store_true', help='step D: append the 64-view aircraft impostor sets to the world texture pack (ARAM)')
    ap.add_argument('--dol', type=Path, help='package this DOL instead of the one inside the base ISO')
    ap.add_argument('--start-silent', action='store_true', help='with --start: do not start the segment audio on the start shot')
    ap.add_argument('--air-action', action='append', default=[], metavar='SHOT|pilot',
                    help='formations, strafing, tracers, flak and dogfights in this shot (air_action.py)')
    ap.add_argument('--battle-audio', action='store_true',
                    help='no-narration variant: battle-sound beds from the built casts (battle_audio.py)')
    ap.add_argument('--newmap', type=Path, metavar='SRC',
                    help='Harbor fleet map (chart frame): stage the chart BSP, its world packs, sky, fleet angle bank '
                         'and Arizona hull from SRC (my copy of Codex\'s build, newmap-src/ with MANIFEST.sha256)')
    ap.add_argument('--newmap-split', metavar='PHSEG<n>',
                    help='with --newmap: keep the v29 map and add the harbour map as ph_full_attack_harbor; '
                         'the film changes level at this segment hand-over (cine for later shots from --film)')
    ap.add_argument('--old-film', type=Path, help='with --newmap-split: rails for the shots before the change')
    ap.add_argument('--map-change', action='append', default=[], metavar='SHOT:MAP',
                    help='hybrid film: change to MAP (ph_full_attack or ph_full_attack_harbor) when the film reaches SHOT')
    ap.add_argument('--boot-map', default=None, help='hybrid film: the map the disc boots into')
    ap.add_argument('--film-body', action='store_true',
                    help='US soldier with FilmGc asset-pack moves (timfox/film-gc mdl_film.py, my read-only clone): '
                         'core into the bootstrap pk3 as gc_studio/us-inf.mdl, its animation pack into models/player')
    ap.add_argument('--japan-crew', choices=('stock', 'moves'),
                    help='the Japan pack soldier (a stock copy) as the Axis body for the Japanese crew; '
                         '"moves" adds FilmGc wave/cheer on its own animation pack')
    ap.add_argument('--crowd-behaviours', action='append', default=[], metavar='SHOT|pilot',
                    help='rewrite this shot\'s cast with per-figure goals, flee and blast reactions (crowd_behaviours.py)')
    ap.add_argument('--start', help='test disc: start the chain at this shot instead of the first')
    a = ap.parse_args()
    if a.work.exists(): shutil.rmtree(a.work)
    a.work.mkdir(parents=True)
    tree = a.work / 'disc'
    subprocess.run(['7z', 'x', '-y', f'-o{tree}', str(a.base)], check=True, stdout=subprocess.DEVNULL)
    dod = tree / 'xash3d/dod'; valve = tree / 'xash3d/valve'
    dol = a.work / 'base.dol'; extract_dol(a.base, dol)
    if a.dol: shutil.copy2(a.dol, dol); print('using DOL', a.dol)
    if a.newmap:
        # the chart map and the fleet renderer's data (all-imposter-perspective/build.py staging)
        o = a.newmap / 'out'
        v29_bsp = a.work / 'v29_ph_full_attack.bsp'
        shutil.copy2(dod / 'maps/ph_full_attack.bsp', v29_bsp)
        mapname = HARBOR_MAP            # the fleet renderer draws only on this map name (engine NM3+)
        if not a.newmap_split and not a.map_change:          # the whole film on the harbour map: boot straight into it
            gc = (dod / 'gamecube.cfg').read_text()
            (dod / 'gamecube.cfg').write_text(gc.replace('listenserver ph_full_attack\n', f'listenserver {HARBOR_MAP}\n'))
        if a.boot_map:
            gc = (dod / 'gamecube.cfg').read_text()
            (dod / 'gamecube.cfg').write_text(gc.replace('listenserver ph_full_attack\n', f'listenserver {a.boot_map}\n'))
        shutil.copy2(o / 'all-imposter-perspective/map/ph_full_attack.bsp', dod / f'maps/{mapname}.bsp')
        sys.path.insert(0, str(HERE / 'tools/pearl_harbor/newmap'))
        import graft
        print('newmap film entities:', graft.graft(v29_bsp, dod / f'maps/{mapname}.bsp',
              json.loads((a.film / 'newmap_refit.json').read_text()) if (a.film / 'newmap_refit.json').exists() else {}))
        for pack in (o / 'all-imposter-perspective/map/media').iterdir():
            shutil.copy2(pack, dod / 'media' / pack.name.replace('ph_full_attack', mapname))
        shutil.copy2(o / 'fleet-stream/gw_ph_full_attack.gcw', dod / f'media/gw_{mapname}.gcw')
        for side in ('rt', 'lf', 'bk', 'ft', 'up', 'dn'):
            shutil.copy2(o / f'december7th_sky_alignment/sky/media/sky_ph_kloppenheim{side}.cmp', dod / 'media')
        for name in ('arizona.cmpr', 'arizona.dl'):
            shutil.copy2(o / 'arizona-hero-flight' / name, dod / 'media' / name)
        bank = a.newmap / 'tmp-ph-sub128/comparison.bin'
        assert bank.stat().st_size == 5 * (64 + 128) * 43680, 'incomplete ship angle bank'
        shutil.copy2(bank, dod / 'media/ph_fleet.bin')
        with bank.open('rb') as src_, (dod / 'media/ph_fleet_proxy.bin').open('wb') as proxy:
            for i in range(960):
                src_.seek((i + 1) * 43680 - 672)
                proxy.write(src_.read(672))
        print('newmap staged from', a.newmap)
    # rails
    cine = dod / 'cine'
    for p in cine.glob('SQ*_SH*.*'): p.unlink()
    for p in (a.film / 'cine').iterdir(): shutil.copy2(p, cine / p.name)
    if a.newmap_split and a.old_film:
        refits = json.loads((a.film / 'newmap_refit.json').read_text())
        seg_of = {}
        import csv as _csv
        for r in _csv.DictReader((a.film / "timeline.csv").open()):
            seg_of[r['shot']] = int(r['segment'])
        cut = int(a.newmap_split.replace('PHSEG', ''))
        old = [s_ for s_, g in seg_of.items() if g < cut]
        for s_ in old:
            for ext in ('act', 'cam'):
                if (a.old_film / 'cine' / f'{s_}.{ext}').is_file():
                    shutil.copy2(a.old_film / 'cine' / f'{s_}.{ext}', cine / f'{s_}.{ext}')
        print('old-map rails for', len(old), 'shots before', a.newmap_split)
    crowd_fallen = []
    air_planes = {}
    if a.air_action:
        sys.path.insert(0, str(HERE / 'tools/pearl_harbor'))
        import air_action as aa
        air_shots = aa.PILOT if a.air_action == ['pilot'] else a.air_action
        if a.air_action == ['all']:
            import csv
            seg = {r['shot']: int(r['segment']) for r in csv.DictReader(open(a.film / 'timeline.csv'))}
            sj = {x['id']: x for x in json.load(open(HERE / 'data/pearl_harbor/shots.json'))['shots']}
            air_shots = [x for x in json.load(open(HERE / 'data/pearl_harbor/aircraft_cards_v29.json')) if x in seg]
            for x in air_shots:
                if x not in aa.PLANS:
                    aa.AUTO[x] = aa.auto_plan(x, ' '.join(str(sj.get(x, {}).get(k, '')) for k in ('title', 'action_reference')), seg[x],
                                              ' explosion ' in (cine / f'{x}.act').read_text())
        for s_ in air_shots:
            air_planes[s_], nfx = aa.apply(cine / f'{s_}.act', cine / f'{s_}.cam', s_)
            print('air action', s_, len(air_planes[s_]), 'aircraft,', nfx, 'fx')
        for actp in sorted(cine.glob('SQ*.act')):       # generated shots (air_spectator.py) carry their cards
            cards = re.findall(r'^// aircard (\d+) (\w+)', actp.read_text(), flags=re.M)
            if cards and actp.stem not in air_planes:
                air_planes[actp.stem] = [(int(i), k) for i, k in cards]
                print('spectator shot', actp.stem, len(cards), 'cards')
        if any(k == 'puff' for v in air_planes.values() for _, k in v):
            import air_dogfight
            (dod / 'sprites/ph_trail_puff.spr').write_bytes(air_dogfight.puff_sprite())
        if any(k == 'p36' for v in air_planes.values() for _, k in v):
            # P-36C (28 Nov): an 8-direction card plus the chase cameras' rear arc only (the texture pack
            # holds 512 entries; a full 32-view set would overflow it)
            EXTRA_VIEW_SETS['p3'] = P36_VIEWS
            (dod / 'sprites/ph_aircraft_p36_8dir.spr').write_bytes(aa.p40_sprite(ZOO / P36_VIEWS[0] / 'frames' / '04.png'))
        if any(k == 'p40' for v in air_planes.values() for _, k in v):
            EXTRA_VIEW_SETS['p4'] = P40_VIEWS
            (dod / 'sprites/ph_aircraft_p40_8dir.spr').write_bytes(aa.p40_sprite(ZOO / P40_VIEWS[0] / 'frames' / '04.png'))
    if a.crowd_behaviours:
        if a.film_body:
            os.environ['CB_FILMGC'] = '1'        # stand-ins play FilmGc moves (the body carries them)
        sys.path.insert(0, str(HERE / 'tools/pearl_harbor'))
        import crowd_behaviours as cb
        shots = cb.PILOT if a.crowd_behaviours == ['pilot'] else a.crowd_behaviours
        if a.crowd_behaviours == ['all']:
            shots = cb.rollout_shots(cine)
        for s in shots:
            crowd_fallen += cb.apply(cine / f'{s}.act', cine / f'{s}.cam')
        print('crowd behaviours:', len(shots), 'shots; wounded crowd sprites:', crowd_fallen)
    # Stage 1 look: z=0 packed water and tonemapped Kloppenheim CMPR sky.
    # These overlay the v29 base without modifying that ISO.
    stage1 = a.film / 'stage1-media'
    if stage1.is_dir():
        for name in ('gw_ph_full_attack.gcw',
                     'sky_ph_kloppenheimrt.cmp', 'sky_ph_kloppenheimbk.cmp',
                     'sky_ph_kloppenheimlf.cmp', 'sky_ph_kloppenheimft.cmp',
                     'sky_ph_kloppenheimup.cmp', 'sky_ph_kloppenheimdn.cmp'):
            src = stage1 / name
            if src.is_file():
                shutil.copy2(src, dod / 'media' / name)
                print('stage1', name)
    # audio: the v29 GameCube DOL stubs MP3 (snd_mp3_stub_gc.c, no mpg123).
    # Stream 32 kHz mono 16-bit WAV from disc through FS_OpenStream / the 1 MiB
    # ARAM audio ring. Do not load the 156 MiB beds resident.
    media = dod / 'media'
    wavs = list((a.film / 'audio').glob('ph_e2s*.wav'))
    if not wavs:
        raise SystemExit('missing film-long/audio/ph_e2s*.wav segment beds')
    if a.battle_audio:
        # no-narration variant: same beds, same offsets, battle sound only (battle_audio.py). The
        # narrated beds in film-long/audio stay untouched; these are built into the work dir.
        import csv, wave as _wave
        sys.path.insert(0, str(HERE / 'tools/pearl_harbor'))
        import battle_audio as ba
        beds = {}
        for pth in wavs:
            if pth.stem.endswith('silence'):
                continue
            with _wave.open(str(pth)) as w:
                beds[pth.name] = w.getnframes()
        mg = dod / 'sound/weapons/30cal_shoot.wav'
        new = ba.build(cine, (a.film / 'film-ph_long.cfg').read_text(), beds, a.work / 'battle_beds', mg,
                       list(csv.DictReader(open(a.film / 'timeline.csv'))))
        wavs = [new.get(pth.name, pth) for pth in wavs]
        print('battle-sound beds (no narration):', sorted(new))
    # Short disc names: listenserver.cfg defines 104 shot aliases, and alias text is heap. With
    # the long names the definitions ran MEM1 dry part-way through the file whenever the engine
    # grew a few hundred bytes, the rest of the file was dropped and the film never started
    # (26 Nov, C47 and diagnostic builds). m/<seg>.wav and m/s.wav save about 4 KB of alias text.
    (dod / 'm').mkdir(exist_ok=True)
    short = {}
    for pth in wavs:
        n = 's' if pth.stem.endswith('silence') else pth.stem.replace('ph_e2s', '')
        shutil.copy2(pth, dod / 'm' / f'{n}.wav')
        short[f'media/{pth.name}'] = f'm/{n}.wav'
    print('staged streamed wav beds:', len(wavs))
    chain = (a.film / 'film-ph_long.cfg').read_text()
    for k, v in short.items():
        chain = chain.replace(k, v)
    if a.baked_aircraft_all:
        shots = {x['id']: x for x in json.load(open(HERE / 'data/pearl_harbor/shots.json'))['shots']}
        def variant(sid):
            t = ' '.join(str(shots[sid].get(k, '')) for k in ('title', 'action_reference', 'engine_vfx_reference')).lower()
            if any(w in t for w in ('kate', 'b5n', 'torpedo', 'level bomb', 'high-level')): return 'kate'
            if any(w in t for w in ('val', 'd3a', 'dive')): return 'val'
            return 'zero'
        a.baked_aircraft += [f'{sid}:{variant(sid)}' for sid in json.load(open(HERE / 'data/pearl_harbor/aircraft_cards_v29.json'))]
    if a.baked_aircraft:
        for v in ('kate', 'val', 'zero'):
            sp = dod / f'sprites/ph_aircraft_{v}_8dir.spr'
            sp.write_bytes(shrink_spr(sp.read_bytes(), AIRCRAFT_SPRITE_SHRINK))
        # crowd sprites (two 195 KB 8-way x 16-frame sheets) are the largest film sprites in MEM1;
        # halve them and double the crowd card scale so they keep their size on screen
        for v in ('us', 'axis'):
            sp = dod / f'sprites/ph_soldier_{v}_crowd_8dir.spr'
            sp.write_bytes(shrink_spr(sp.read_bytes(), CROWD_SPRITE_SHRINK))
        # the film draws no HUD, but the DoD client still loads its two big HUD sheets into MEM1 just
        # before the first shot; ship them at 1/8 size so that heap goes to the explosion sprites
        for h in ('hud_layout', 'dodcross'):
            sp = dod / f'sprites/{h}.spr'
            sp.write_bytes(shrink_spr(sp.read_bytes(), HUD_SPRITE_SHRINK))
        if a.ship_cards_default or a.ship_cards:
            sys.path.insert(0, str(HERE / 'tools/pearl_harbor'))
            import ship_impostors as si
            if a.ship_cards_default:
                a.ship_cards = a.ship_cards + [f'{k}:{s}' for k, s in si.PLACEMENTS + si.prop_placements(a.film / 'cine')]
            pl = [tuple(x.split(':')) for x in a.ship_cards]
            keys = sorted({k for k, _ in pl})
            if not os.environ.get('PH_NO_SHIP_VIEWS'):
                print('ship views appended:', si.append_views(dod / 'media/wt_ph_full_attack.gct', keys))
            for k in keys:
                (dod / f'sprites/ph_iv_{k}_8dir.spr').write_bytes(si.card_sprite(k))
            # per-shot proxy hiding (engine cvar ph_hide): every shot alias sets it, so the proxies
            # stay in every shot without a card and the world display list on disc is untouched
            hide = {}
            for k, sh in pl:
                lo, hi = si.SHIPS[k]['lo'], si.SHIPS[k]['hi']
                if lo is None:
                    continue                      # props: no proxy to hide
                hide.setdefault(sh, []).append('_'.join(str(int(v)) for v in (*lo, *hi)))
            chain = '\n'.join(re.sub(r'^alias (SQ\d+_SH\d+) "', lambda m: f'alias {m.group(1)} "ph_hide {"/".join(hide.get(m.group(1), [])) or 0}; ', l)
                              for l in chain.splitlines())
            print('ship proxies hidden per shot:', {k: len(v) for k, v in hide.items()})
        if a.aircraft_views:
            print('aircraft impostor views appended:', append_aircraft_views(dod / 'media/wt_ph_full_attack.gct'))
            if a.newmap:
                print('  harbour map:', append_aircraft_views(dod / f'media/wt_{HARBOR_MAP}.gct'))
        print('aircraft sprites shrunk:', [ (dod / f'sprites/ph_aircraft_{v}_8dir.spr').stat().st_size for v in ('kate', 'val', 'zero')])
        for bsp in ([dod / 'maps/ph_full_attack.bsp'] if (a.newmap_split or a.map_change or not a.newmap) else []) + ([dod / f'maps/{HARBOR_MAP}.bsp'] if a.newmap else []):
            n = stage_baked_aircraft(bsp, dict(x.split(':') for x in a.baked_aircraft))
            print('baked aircraft cards staged:', bsp.name, n)
            if air_planes:
                print('air action cards staged:', bsp.name, aa.stage_bsp(bsp, air_planes))
        if a.ship_cards:
            print('ship cards placed:', si.add_cards(dod / 'maps/ph_full_attack.bsp', [tuple(x.split(':')) for x in a.ship_cards]))
    if a.newmap and (os.environ.get('PH_HARBOR_AIR_SCALE') or os.environ.get('PH_HARBOR_AIR_SCALE_BY')):
        # test switches: one aircraft card scale on the harbour map, or NAME:scale,... per card
        by = dict((k, float(v)) for k, v in (x.split(':') for x in os.environ.get('PH_HARBOR_AIR_SCALE_BY', '').split(',') if x))
        sc = float(os.environ['PH_HARBOR_AIR_SCALE']) if os.environ.get('PH_HARBOR_AIR_SCALE') else None
        print('harbour aircraft scale', sc, by, graft.set_aircraft_scale(dod / f'maps/{HARBOR_MAP}.bsp', sc, by))
    global START; START = a.start
    global SPLIT; SPLIT = a.newmap_split
    CHANGES.update(dict(x.split(':') for x in a.map_change))
    if crowd_fallen:
        for bsp in ([dod / 'maps/ph_full_attack.bsp'] if (a.newmap_split or a.map_change or not a.newmap) else []) + ([dod / f'maps/{HARBOR_MAP}.bsp'] if a.newmap else []):
            print('crowd sprites set fallen:', bsp.name, cb.set_crowd_fallen(bsp, crowd_fallen))
    if a.start and not a.start_silent:  # make the named shot start its segment audio too, then kick it off
        seg_audio = None
        for l in chain.splitlines():
            m2 = re.search(r'mp3 playfile (\S+);', l)
            if m2: seg_audio = m2.group(1)
            if l.startswith(f'alias {a.start} '): break
        chain = '\n'.join((l.replace('"film_cast', f'"mp3 playfile {seg_audio}; film_cast', 1) if l.startswith(f'alias {a.start} ') and 'mp3' not in l else l) for l in chain.splitlines())
    # loose listenserver.cfg and the copy inside the bootstrap pk3 (which is searched first)
    (dod / 'listenserver.cfg').write_text(patch_cfg((dod / 'listenserver.cfg').read_text(), chain))
    for rel, txt in SEG_FILES.items():
        (dod / rel).parent.mkdir(exist_ok=True)
        (dod / rel).write_text(txt)
    print('segment alias files:', sorted(SEG_FILES))
    film_core = None
    if a.film_body:
        film_core = build_film_body(a.work / 'filmbody', dod)
    jp_core = jp_skins = None
    if a.japan_crew:
        jp_core, jp_skins = build_japan_body(a.work / 'japanbody', dod, a.japan_crew == 'moves')
        print('japan crew shots:', japan_crew_cast(cine, a.japan_crew == 'moves'))
    pk3 = dod / 'gamecube-bootstrap.pk3'; tmp = a.work / 'bootstrap.pk3'
    with zipfile.ZipFile(pk3) as zin, zipfile.ZipFile(tmp, 'w') as zout:
        for info in zin.infolist():
            data = zin.read(info)
            if film_core and info.filename == 'gc_studio/us-inf.mdl':
                data = film_core                                    # the FilmGc body's core
            if jp_core and info.filename == 'gc_studio/axis-inf.mdl':
                data = jp_core                                      # the Japanese soldier's core
            if jp_skins and info.filename == 'gc_studio/axis-inft.mdl':
                data = jp_skins
            if a.newmap and not a.newmap_split and not a.map_change and info.filename.lower() == 'gamecube.cfg':
                data = data.replace(b'listenserver ph_full_attack\n', f'listenserver {HARBOR_MAP}\n'.encode())
            if a.boot_map and info.filename.lower() == 'gamecube.cfg':
                data = data.replace(b'listenserver ph_full_attack\n', f'listenserver {a.boot_map}\n'.encode())
            if info.filename.lower() == 'listenserver.cfg':
                data = patch_cfg(data.decode('latin-1'), chain).encode('latin-1')
            elif a.newmap and info.filename.startswith(('maps/', 'media/')) and (dod / info.filename).is_file():
                data = (dod / info.filename).read_bytes()      # the chart map's copies win over the v29 ones
            zout.writestr(info, data, compress_type=info.compress_type)
    shutil.move(tmp, pk3)
    for rel in filter(None, os.environ.get('PH_DROP_FILES', '').split(':')):   # test switch
        (dod / rel).unlink(missing_ok=True); print('dropped', rel)
    # rebuild the hybrid disc with the engine's builder, grafting the prepared tree as-is
    spec = importlib.util.spec_from_file_location('gcdisc', ENGINE / 'scripts/build-gamecube-disc.py')
    m = importlib.util.module_from_spec(spec); sys.modules['gcdisc'] = m; spec.loader.exec_module(m)
    def iso9660(data, extras, output_path, *args, **kw):
        output_path.unlink(missing_ok=True)
        subprocess.run(['xorriso', '-as', 'mkisofs', '-iso-level', '3', '-J', '-R', '-V', 'XASH3D_GC',
                        '-o', str(output_path), '-graft-points', f'/xash3d/dod={dod}', f'/xash3d/valve={valve}'],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    m.build_iso9660 = iso9660
    a.output.parent.mkdir(parents=True, exist_ok=True)
    m.build_disc(dol, dod, None, a.output, ENGINE / 'scripts/gamecube-apploader.c',
                 ENGINE / 'scripts/gamecube-apploader.ld', gamedir='dod')
    print('built', a.output, a.output.stat().st_size)

if __name__ == '__main__':
    main()
