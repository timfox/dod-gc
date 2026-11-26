#!/usr/bin/env python3
"""Package the long cinematic onto a disc built from an existing, Dolphin-verified Pearl Harbor ISO.

The base ISO (default: Codex's v29 full-104 build) already holds the compiled map, vista,
textures, sprites and the adaptive DOL. This script extracts it, swaps in the re-timed rails
and shot chain from film-long/, adds the per-segment PCM audio under media/, and rebuilds a
hybrid GameCube/ISO9660 disc with the engine's own build_disc() (same DOL, new FST/apploader).
Nothing in the base ISO's folder is modified.
"""
from __future__ import annotations
import argparse, importlib.util, re, shutil, struct, subprocess, sys, zipfile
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
    return '\n'.join(out) + '\n'

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--base', type=Path, default=BASE)
    ap.add_argument('--film', type=Path, default=HERE / 'film-long')
    ap.add_argument('--work', type=Path, default=Path('/dev/shm/ph-long-claude/build'))
    ap.add_argument('--output', type=Path, required=True)
    a = ap.parse_args()
    if a.work.exists(): shutil.rmtree(a.work)
    a.work.mkdir(parents=True)
    tree = a.work / 'disc'
    subprocess.run(['7z', 'x', '-y', f'-o{tree}', str(a.base)], check=True, stdout=subprocess.DEVNULL)
    dod = tree / 'xash3d/dod'; valve = tree / 'xash3d/valve'
    dol = a.work / 'base.dol'; extract_dol(a.base, dol)
    # rails
    cine = dod / 'cine'
    for p in cine.glob('SQ*_SH*.*'): p.unlink()
    for p in (a.film / 'cine').iterdir(): shutil.copy2(p, cine / p.name)
    # audio
    for p in (a.film / 'audio').glob('*.wav'): shutil.copy2(p, dod / 'media' / p.name)
    chain = (a.film / 'film-ph_long.cfg').read_text()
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
