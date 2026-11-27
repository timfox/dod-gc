#!/usr/bin/env python3
"""Package the long cinematic onto a disc built from an existing, Dolphin-verified Pearl Harbor ISO.

The base ISO (default: Codex's v29 full-104 build) already holds the compiled map, vista,
textures, sprites and the adaptive DOL. This script extracts it, swaps in the re-timed rails
and shot chain from film-long/, adds the per-segment PCM audio under media/, and rebuilds a
hybrid GameCube/ISO9660 disc with the engine's own build_disc() (same DOL, new FST/apploader).
Nothing in the base ISO's folder is modified.
"""
from __future__ import annotations
import argparse, importlib.util, json, re, shutil, struct, subprocess, sys, zipfile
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

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--base', type=Path, default=BASE)
    ap.add_argument('--film', type=Path, default=HERE / 'film-long')
    ap.add_argument('--work', type=Path, default=Path('/dev/shm/ph-long-claude/build'))
    ap.add_argument('--output', type=Path, required=True)
    ap.add_argument('--baked-aircraft', action='append', default=[], metavar='SHOT:kate|val|zero',
                    help='use the already-baked Meshy aircraft sprite in this shot (repeatable)')
    ap.add_argument('--baked-aircraft-all', action='store_true', help='use the baked Kate/Val/Zero sprite in every aircraft shot (variant from the shot text)')
    ap.add_argument('--dol', type=Path, help='package this DOL instead of the one inside the base ISO')
    ap.add_argument('--start-silent', action='store_true', help='with --start: do not start the segment audio on the start shot')
    ap.add_argument('--start', help='test disc: start the chain at this shot instead of the first')
    a = ap.parse_args()
    if a.work.exists(): shutil.rmtree(a.work)
    a.work.mkdir(parents=True)
    tree = a.work / 'disc'
    subprocess.run(['7z', 'x', '-y', f'-o{tree}', str(a.base)], check=True, stdout=subprocess.DEVNULL)
    dod = tree / 'xash3d/dod'; valve = tree / 'xash3d/valve'
    dol = a.work / 'base.dol'; extract_dol(a.base, dol)
    if a.dol: shutil.copy2(a.dol, dol); print('using DOL', a.dol)
    # rails
    cine = dod / 'cine'
    for p in cine.glob('SQ*_SH*.*'): p.unlink()
    for p in (a.film / 'cine').iterdir(): shutil.copy2(p, cine / p.name)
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
    for pth in wavs:
        shutil.copy2(pth, media / pth.name)
    print('staged streamed wav beds:', len(wavs))
    chain = (a.film / 'film-ph_long.cfg').read_text()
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
        print('aircraft sprites shrunk:', [ (dod / f'sprites/ph_aircraft_{v}_8dir.spr').stat().st_size for v in ('kate', 'val', 'zero')])
        n = stage_baked_aircraft(dod / 'maps/ph_full_attack.bsp', dict(x.split(':') for x in a.baked_aircraft))
        print('baked aircraft cards staged:', n)
    global START; START = a.start
    if a.start and not a.start_silent:  # make the named shot start its segment audio too, then kick it off
        seg_audio = None
        for l in chain.splitlines():
            m2 = re.search(r'mp3 playfile (\S+);', l)
            if m2: seg_audio = m2.group(1)
            if l.startswith(f'alias {a.start} '): break
        chain = '\n'.join((l.replace('"film_cast', f'"mp3 playfile {seg_audio}; film_cast', 1) if l.startswith(f'alias {a.start} ') and 'mp3' not in l else l) for l in chain.splitlines())
    # loose listenserver.cfg and the copy inside the bootstrap pk3 (which is searched first)
    (dod / 'listenserver.cfg').write_text(patch_cfg((dod / 'listenserver.cfg').read_text(), chain))
    pk3 = dod / 'gamecube-bootstrap.pk3'; tmp = a.work / 'bootstrap.pk3'
    with zipfile.ZipFile(pk3) as zin, zipfile.ZipFile(tmp, 'w') as zout:
        for info in zin.infolist():
            data = zin.read(info)
            if info.filename.lower() == 'listenserver.cfg':
                data = patch_cfg(data.decode('latin-1'), chain).encode('latin-1')
            zout.writestr(info, data, compress_type=info.compress_type)
    shutil.move(tmp, pk3)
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
