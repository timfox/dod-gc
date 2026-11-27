"""Battle-sound beds for the no-narration cut (Tim, 27 Nov: "We do not want to do the documentary here").

The film streams one WAV bed per radio-play segment (m/<seg>.wav, 32 kHz mono 16-bit) and every
shot seeks its own offset in it (the `music ... <bytepos>` in film-ph_long.cfg). This builds
replacement beds of the same length and layout with no narration and no music: each shot's window
holds the sound of what the shot shows, from the built cast (.act) and camera (.cam):

  aircraft    a real prop-plane engine recording per aircraft, gain and Doppler from its distance
              and closing speed to the camera every 20 ms (Freesound/Pixabay recordings in
              pearl-harbor/assets/pearl_harbor/sound/sfx, see the README there);
  guns        every tracer is a round: aircraft guns (a tracer that starts at an aircraft) play the
              DoD .30 cal shot, ground AA plays it heavier and lower;
  distance    in the attack segments, Day of Defeat's explosion recordings, low-passed for distance, and far gunfire under everything.

Explosions, splashes and dirt hits already play in the engine, positioned, from the film's fx
(dod_film_actor.cpp DodFilm_FireFx), so the bed does not repeat them. Nothing is synthesized: all
sources are recordings, only resampled, filtered, levelled and placed.
The beds stream through the 1 MiB ARAM ring like the narrated ones: no MEM1 or audio-RAM change.
"""
from __future__ import annotations

import math
import random
import re
import subprocess
import wave
import zlib
from pathlib import Path

import numpy as np

SR = 32000
PH = Path.home() / 'Desktop/dodpt-gc/pearl-harbor/assets/pearl_harbor/sound'
SOURCES = {
    'engine': PH / 'sfx/freesound_community-prop-plane-14513.mp3',
    'flyover': PH / 'sfx/flutie8211-ff-single-prop-plane-flyover-3-641804.mp3',
    'distant_plane': PH / 'sfx/freesound_community-plane-flying-overhead-distant-70831.mp3',
}
# distant explosions: Day of Defeat's own explosion recordings (sound/weapons/explode3-5.wav on the
# disc), low-passed and quiet for distance. Tim turned down the Hovl library for this film.
DOD_EXPLOSIONS = ['sound/weapons/explode3.wav', 'sound/weapons/explode4.wav', 'sound/weapons/explode5.wav']
SOUND_OF_SOUND = 1873.0      # 343 m/s in GoldSrc units


def _load(path, cache=Path('/dev/shm/battle_src')):
    cache.mkdir(parents=True, exist_ok=True)
    out = cache / (Path(path).stem + '.raw')
    if not out.exists():
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(path), '-ac', '1', '-ar', str(SR), '-f', 's16le', str(out)],
                       check=True)
    return np.fromfile(out, dtype='<i2').astype(np.float32) / 32768.0


def _wav_from_disc_tree(path):
    return _load(path)


def _lowpass(x, cutoff):
    a = math.exp(-2 * math.pi * cutoff / SR)
    y = np.empty_like(x)
    acc = 0.0
    for i in range(len(x)):          # short buffers only
        acc = (1 - a) * x[i] + a * acc
        y[i] = acc
    return y


def _place(buf, clip, at, gain, rate=1.0):
    i0 = int(at * SR)
    if i0 >= len(buf) or gain <= 0.0005:
        return
    if rate != 1.0:
        idx = np.arange(0, len(clip) - 1, rate)
        clip = np.interp(idx, np.arange(len(clip)), clip)
    if i0 < 0:
        clip = clip[-i0:]
        i0 = 0
    n = min(len(clip), len(buf) - i0)
    buf[i0:i0 + n] += clip[:n] * gain


def parse_act(text):
    props, fx = {}, []
    cur = None
    for l in text.splitlines():
        w = l.split()
        if not w:
            continue
        if w[0] == 'prop':
            cur = w[1] if w[1].startswith('PH_AIR_') else None
            if cur:
                props[cur] = []
        elif w[0] == 'pkey' and cur:
            props[cur].append((float(w[1]), (float(w[2]), float(w[3]), float(w[4]))))
        elif w[0] in ('actor', 'fx'):
            cur = None
            if w[0] == 'fx':
                fx.append(w)
    return props, fx


def _path_at(keys, t):
    if t <= keys[0][0]:
        return keys[0][1]
    for (t0, a), (t1, b) in zip(keys, keys[1:]):
        if t <= t1:
            u = (t - t0) / max(1e-6, t1 - t0)
            return tuple(a[c] + (b[c] - a[c]) * u for c in range(3))
    return keys[-1][1]


def _cam_at(keys, t):
    return _path_at([(k[0], (k[1], k[2], k[3])) for k in keys], t)


def shot_audio(act_text, cam_text, dur, segment, rng, src):
    buf = np.zeros(int(dur * SR) + SR, dtype=np.float32)
    cam = [tuple(map(float, l.split()[1:5])) for l in cam_text.splitlines() if l.startswith('key ')]
    props, fx = parse_act(act_text)
    eng, fly = src['engine'], src['flyover']
    # aircraft engines: 20 ms blocks, gain ~ 1/distance, Doppler from the closing speed
    step = 0.02
    nblk = int(dur / step)
    for name, keys in props.items():
        if len(keys) < 2:
            continue
        # per 20 ms block: gain and playback rate; then one vectorised read of the loop
        gains = np.zeros(nblk, dtype=np.float32)
        rates = np.ones(nblk, dtype=np.float32)
        prev_d = None
        for b in range(nblk):
            t = b * step
            p = _path_at(keys, t)
            if p[2] < -100:                                 # parked under the ground
                prev_d = None
                continue
            d = math.dist(p, _cam_at(cam, t))
            closing = 0.0 if prev_d is None else (prev_d - d) / step
            prev_d = d
            rates[b] = max(0.8, min(1.25, 1.0 / max(0.5, 1.0 - closing / SOUND_OF_SOUND)))
            gains[b] = min(0.9, 350.0 / max(d, 60.0)) * 0.55
        if gains.max() < 0.004:
            continue
        n = int(step * SR)
        g = np.interp(np.arange(nblk * n) / n, np.arange(nblk), gains)      # smooth between blocks
        r = np.repeat(rates, n)
        phase = (rng.uniform(0, len(eng) - 1) + np.cumsum(r)) % (len(eng) - 2)
        buf[:nblk * n] += np.interp(phase, np.arange(len(eng)), eng) * g
        # a close pass (under 500 units) also gets the recorded flyover at its nearest point
        ds = [(math.dist(_path_at(keys, b * 0.1), _cam_at(cam, b * 0.1)), b * 0.1) for b in range(int(dur / 0.1))
              if _path_at(keys, b * 0.1)[2] > -100]
        if ds:
            dmin, tmin = min(ds)
            if dmin < 500:
                _place(buf, fly, tmin - len(fly) / SR / 2, 0.5 * min(1.0, 250.0 / dmin))
    # guns: one round per tracer
    mg = src['mg']
    air_now = lambda t: [_path_at(k, t) for k in props.values() if len(k) > 1]
    for w in fx:
        if w[2] != 'tracer':
            continue
        t = float(w[1])
        o = tuple(map(float, w[3:6]))
        c = _cam_at(cam, t)
        d = max(80.0, math.dist(o, c))
        from_air = any(math.dist(o, p) < 200 for p in air_now(t))
        if from_air:
            _place(buf, mg, t, min(0.8, 260.0 / d) * 0.7, rate=rng.uniform(0.95, 1.08))
        else:
            _place(buf, mg, t, min(0.9, 300.0 / d) * 0.8, rate=rng.uniform(0.72, 0.8))
    # distant battle under the attack segments
    if segment >= 5:
        t = rng.uniform(0.5, 3.0)
        while t < dur:
            clip = rng.choice(src['dist_expl'])
            _place(buf, clip, t, rng.uniform(0.08, 0.16))
            t += rng.uniform(4.0, 9.0) if segment < 8 else rng.uniform(2.5, 6.0)
        t = rng.uniform(1.0, 4.0)
        while t < dur:                                       # far machine guns, short bursts
            for q in range(rng.randint(3, 7)):
                _place(buf, src['mg_far'], t + q * 0.11, rng.uniform(0.04, 0.07), rate=rng.uniform(0.85, 1.0))
            t += rng.uniform(3.0, 8.0) if segment < 8 else rng.uniform(2.0, 5.0)
    return buf[:int(dur * SR)]


def build(cine: Path, cfg_text: str, beds: dict, out_dir: Path, mg_wav: Path, timeline_rows) -> dict:
    """beds: {wav name in media/: frames}. Returns {name: path} of the new beds. mg_wav sits in the
    disc's dod/sound/weapons; the DoD explosions are taken from the same tree."""
    src = {k: _load(v) for k, v in SOURCES.items()}
    dod = Path(mg_wav).parents[2]
    src['dist_expl'] = [_lowpass(_load(dod / e), 700.0) for e in DOD_EXPLOSIONS]
    src['dist_expl'] = [x / max(1e-6, np.abs(x).max()) for x in src['dist_expl']]
    mg = _load(mg_wav)
    src['mg'] = mg / max(1e-6, np.abs(mg).max())
    src['mg_far'] = _lowpass(src['mg'], 1200.0)
    src['engine'] = src['engine'] / max(1e-6, np.abs(src['engine']).max())
    src['flyover'] = src['flyover'] / max(1e-6, np.abs(src['flyover']).max())
    seg_of = {r['shot']: int(r['segment']) for r in timeline_rows}
    dur_of = {r['shot']: float(r['duration']) for r in timeline_rows}
    out = {name: np.zeros(n, dtype=np.float32) for name, n in beds.items()}
    for m in re.finditer(r'alias (SQ\d+_SH\d+) ".*?music media/(ph_e2s\d)\.wav \S+(?: (\d+))?;', cfg_text):
        shot, bed, bp = m.group(1), m.group(2) + '.wav', int(m.group(3) or 0)
        if bed not in out or shot not in dur_of:
            continue
        rng = random.Random(zlib.crc32(shot.encode()))
        a = shot_audio((cine / f'{shot}.act').read_text(), (cine / f'{shot}.cam').read_text(), dur_of[shot],
                       seg_of[shot], rng, src)
        i0 = bp // 2
        n = min(len(a), len(out[bed]) - i0)
        if n > 0:
            out[bed][i0:i0 + n] += a[:n]
    paths = {}
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, x in out.items():
        peak = np.abs(x).max()
        if peak > 0.95:                                  # soft limit, keep the dynamics
            x = np.tanh(x / peak * 1.5) / math.tanh(1.5) * 0.95
        p = out_dir / name
        with wave.open(str(p), 'wb') as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(SR)
            w.writeframes((np.clip(x, -1, 1) * 32767).astype('<i2').tobytes())
        paths[name] = p
    return paths
