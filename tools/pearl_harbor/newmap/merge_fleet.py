"""Merge Codex's Harbor fleet renderer into a copy of my film engine (C63b), for the port of the
film onto the chart map (Tim's choice, 27 Nov).

Follows pearl-harbor/out/all-imposter-perspective/build.py (+ truck_flyby, + arizona-flipbook) step
by step, but on MY engine copy and from MY copies of Codex's files in
/run/media/tim/Expansion/claude-cinematic-build/newmap-src (MANIFEST.sha256 there). Codex's trees
are never written or built.

The fleet camera (FleetFlyby) is NOT wired in: the film's own camera drives the view.
usage: merge_fleet.py ENGINE_DIR [--report]
"""
from __future__ import annotations

import shutil
import sys
from pathlib import Path

SRC = Path('/run/media/tim/Expansion/claude-cinematic-build/newmap-src')
OUT = SRC / 'out'
PROJECT_LIKE = SRC          # Codex's scripts use project/'out/...', project/'src/...'


def main(engine: Path):
    gx = engine / 'ref/gx'
    log = []

    def insert(file, anchor, replacement):
        path = gx / file
        text = path.read_text()
        n = text.count(anchor)
        if n != 1:
            log.append(f'ANCHOR {file}: found {n}x: {anchor[:60]!r}')
            return False
        path.write_text(text.replace(anchor, replacement))
        log.append(f'ok {file}: {anchor[:50]!r}')
        return True

    backend = OUT / 'fleet-roaming'
    hero = OUT / 'arizona-hero-flight'
    for header in ('fleet_berths.h', 'hero.inc', 'hero_size.h'):
        shutil.copy2(hero / header, gx)
    for header in ('fleet_stream.inc', 'fleet_camera.inc', 'view_cache.inc'):
        shutil.copy2(backend / header, gx)
    for header in ('dod_impostor_facing.h', 'dod_environment_impostor_view.h'):
        shutil.copy2(SRC / 'src' / header, gx)
    shutil.copy2(SRC / 'tools-asset_zoo/pole_view.h', gx)
    # bank signatures (the ship-angle bank's frame hashes), as Codex's build makes them
    bank = SRC / 'tmp-ph-sub128/comparison.bin'
    sig = []
    with bank.open('rb') as f:
        for _ in range(960):
            frame = f.read(43680)
            h = 2166136261
            for i in range(32):
                h = ((h ^ frame[(i * 1409) % len(frame)]) * 16777619) & 0xffffffff
            sig.append(hex(h) + 'u')
    (gx / 'bank_signatures.h').write_text('static const unsigned view_sig[]={' + ','.join(sig) + '};')
    insert('hero.inc', '    last=gettime();', '    ReportLoads();\n    last=gettime();')
    # no FleetFlyby(): the film camera stays in charge; fleet_camera.inc still provides fleet_* state
    insert('r_main.c', 'void R_SetupRefParams( const ref_viewpass_t *rvp )\n',
           '#include "fleet_camera.inc"\nvoid R_SetupRefParams( const ref_viewpass_t *rvp )\n')
    # same order as Codex's build.py
    anchor = 'GX_SetZMode( GX_TRUE, GX_LESS, GX_TRUE );\n\tGX_SetNumChans( 1 );\n\tGX_SetChanCtrl( GX_COLOR0A0, GX_DISABLE, GX_SRC_REG, GX_SRC_VTX,'
    insert('r_gx_world.c', anchor, anchor.replace('GX_LESS, GX_TRUE', 'GX_LESS, GX_FALSE'))
    anchor = 'static void R_GXDrawHarborVista('
    insert('r_gx_world.c', anchor, '#include "fleet_stream.inc"\n' + anchor)
    insert('r_gx_world.c', '\t\tR_GXDrawPackedWater();\n\t\t{', '\t\t{')
    insert('r_gx_world.c', 'a = g >= 1.0f ? 255 : (int)( 255.0f * g );',
           'a = gc_water_split ? (g >= 1.0f ? 255 : (int)(255.0f * g)) : 255;')
    anchor = 'R_GXDrawHarborVista( vista_mode, vista_proj, vista_mv );'
    insert('r_gx_world.c', anchor, anchor + '\n            R_GXDrawPackedWater();\n            R_GXDrawFleet(vista_mv);')
    # Codex's helper scripts (ships, lowpass, water, instrument, fix) patch the same files
    sys.path[:0] = [str(OUT / 'all-imposter-perspective')]
    results = {}
    sys.path.insert(0, str(Path(__file__).parent))
    from ships_gx import prepare_gx          # the engine half of Codex's ships.prepare (map already built)
    prepare_gx(gx)
    log.append('ships_gx: ok')
    for mod, fn, args in (('lowpass', 'configure', (gx,)), ('water', 'integrate', (gx,)),
                          ('instrument', 'instrument', (engine, gx)), ('fix', 'apply', (engine,))):
        try:
            m = __import__(mod)
            getattr(m, fn)(*args)
            results[mod] = 'ok'
        except Exception as e:   # anchors written for Codex's v25 engine may not exist in mine
            results[mod] = f'FAILED: {type(e).__name__}: {e}'
    log += [f'script {k}: {v}' for k, v in results.items()]
    # MEM1: the fleet's load-event log is diagnostics only (512 entries)
    insert('view_cache.inc', 'static ViewLoad load_events[512];', 'static ViewLoad load_events[16];')
    fs = gx / 'fleet_stream.inc'
    fs.write_text(fs.read_text().replace('event_count<512', 'event_count<16'))
    print('\n'.join(log))


if __name__ == '__main__':
    main(Path(sys.argv[1]))
