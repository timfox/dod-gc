#!/usr/bin/env python3
"""Stage the Imperial Japan pack onto a lean DoD disc tree.

The pack (assets/pearl_harbor/source_art/dod_jp_skins/dod) is a conversion that ships under the retail Axis file
names. Copied over the retail files it would turn every Axis soldier Japanese; the port keeps the German Axis and
offers Imperial Japan as its own side (src/dod_game.c, Dod_JapanAsset), so the files go under other names instead
(models get a jp_ prefix because the GameCube engine mirrors studio models by file name, gc_studio/<name>.mdl):

  models/v_98k.mdl                     -> models/jp_v_98k.mdl
  sound/weapons/kar_shoot.wav          -> sound/weapons/jp/kar_shoot.wav
  sound/player/gerattack.wav           -> sound/player/jp/gerattack.wav
  models/player/axis-inf/axis-inf.mdl  -> models/player/jp-inf/jp-inf.mdl (and the T texture file)

The list of files is read from the DOD_JPM(...) / DOD_JP(...) table in src/dod_game.c, so the game and the disc cannot disagree.
Sounds above 22050 Hz (the pack's voice lines are 44100 Hz) are resampled to retail's 22050 Hz mono 16 bit with
ffmpeg when it is installed, which halves their ARAM cost.
"""

from __future__ import annotations

import argparse
import re
import shutil
import struct
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENTRY = re.compile(r'DOD_JP\("([^"]+/)",\s*"([^"]+)"\)')
MODEL_ENTRY = re.compile(r'DOD_JPM\("([^"]+)"\)')
JAPAN_BODY = "jp-inf"
RETAIL_RATE = 22050


def pack_assets(game_c: Path) -> list[tuple[str, str]]:
	"""(retail path, jp path) pairs, model paths from the game dir, sound paths from sound/."""
	text = game_c.read_text()
	pairs = [("models/" + name, "models/jp_" + name) for name in MODEL_ENTRY.findall(text)]
	for directory, name in ENTRY.findall(text):
		pairs.append((directory + name, directory + "jp/" + name))
	if not pairs:
		raise SystemExit(f"error: no DOD_JPM / DOD_JP entries in {game_c}")
	return pairs


def disc_path(path: str) -> str:
	"""Where an engine path lives under the game dir: models as is, sounds under sound/."""
	return path if path.startswith("models/") else "sound/" + path


def wav_rate(path: Path) -> int:
	data = path.read_bytes()[:64]
	if data[:4] != b"RIFF" or data[8:12] != b"WAVE":
		return 0
	offset = 12
	while offset + 8 <= len(data):
		chunk, size = data[offset:offset + 4], struct.unpack_from("<I", data, offset + 4)[0]
		if chunk == b"fmt " and offset + 16 <= len(data):
			return struct.unpack_from("<I", data, offset + 12)[0]
		offset += 8 + size
	return 0


def copy_sound(src: Path, dst: Path) -> bool:
	"""Copy a WAV, resampling it to 22050 Hz when it is faster and ffmpeg is there. Returns True when resampled."""
	if wav_rate(src) > RETAIL_RATE and shutil.which("ffmpeg"):
		subprocess.run(
			["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-i", str(src), "-ac", "1", "-ar", str(RETAIL_RATE),
			 "-c:a", "pcm_s16le", str(dst)],
			check=True,
		)
		return True
	shutil.copyfile(src, dst)
	return False


def remove(lean: Path, pairs: list[tuple[str, str]]) -> int:
	"""Take a previous disc's Japan files back out, so a build without --japan is what it was."""
	removed = 0
	for _, jp in pairs:
		path = lean / disc_path(jp)
		if jp.startswith("models/jp_") and path.is_file():
			path.unlink()
			removed += 1
	folders = {(lean / disc_path(jp)).parent for _, jp in pairs} | {lean / "models/player" / JAPAN_BODY}
	for folder in sorted(folders):
		if folder.is_dir() and folder.name in ("jp", JAPAN_BODY):
			removed += sum(1 for f in folder.rglob("*") if f.is_file())
			shutil.rmtree(folder)
	return removed


def stage(pack: Path, lean: Path, pairs: list[tuple[str, str]]) -> dict[str, int]:
	missing = [retail for retail, _ in pairs if not (pack / disc_path(retail)).is_file()]
	body = pack / "models/player/axis-inf"
	for name in ("axis-inf.mdl", "axis-infT.mdl"):
		if not (body / name).is_file():
			missing.append(f"models/player/axis-inf/{name}")
	if missing:
		raise SystemExit(f"error: the pack at {pack} lacks {len(missing)} file(s), first {missing[0]}")
	counts = {"models": 0, "sounds": 0, "resampled": 0}
	for retail, jp in pairs:
		src, dst = pack / disc_path(retail), lean / disc_path(jp)
		dst.parent.mkdir(parents=True, exist_ok=True)
		if retail.endswith(".wav"):
			counts["sounds"] += 1
			counts["resampled"] += copy_sound(src, dst)
		else:
			counts["models"] += 1
			shutil.copyfile(src, dst)
	out = lean / "models/player" / JAPAN_BODY
	out.mkdir(parents=True, exist_ok=True)
	# The engine finds a studio model's textures in <name>T.mdl beside it, so the T file is renamed with the body.
	shutil.copyfile(body / "axis-inf.mdl", out / f"{JAPAN_BODY}.mdl")
	shutil.copyfile(body / "axis-infT.mdl", out / f"{JAPAN_BODY}T.mdl")
	counts["models"] += 2
	return counts


def main(argv: list[str] | None = None) -> int:
	parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
	parser.add_argument("--lean", type=Path, required=True, help="the lean disc game dir (…/dod)")
	parser.add_argument("--pack", type=Path, help="the pack's dod/ folder (default assets/pearl_harbor/source_art/dod_jp_skins/dod)")
	parser.add_argument("--game-c", type=Path, default=ROOT / "src/dod_game.c")
	parser.add_argument("--remove", action="store_true", help="only take the Japan files out of --lean")
	args = parser.parse_args(argv)
	pairs = pack_assets(args.game_c)
	removed = remove(args.lean, pairs)
	if args.remove:
		print(f"japan: removed {removed} staged file(s)")
		return 0
	pack = args.pack or ROOT / "assets/pearl_harbor/source_art/dod_jp_skins/dod"
	counts = stage(pack, args.lean, pairs)
	print(f"japan: staged {counts['models']} models and {counts['sounds']} sounds "
	      f"({counts['resampled']} resampled to {RETAIL_RATE} Hz) under Japan names")
	return 0


if __name__ == "__main__":
	sys.exit(main())
