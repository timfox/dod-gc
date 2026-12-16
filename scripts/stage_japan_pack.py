#!/usr/bin/env python3
"""Stage the Imperial Japan pack onto a lean DoD disc tree.

The pack (assets/pearl_harbor/source_art/dod_jp_skins/dod) is a conversion that ships under the retail Axis file
names. Copied over the retail files it would turn every Axis soldier Japanese; the port keeps the German Axis and
offers Imperial Japan as its own side (src/dod_game.c, Dod_JapanAsset), so the files go under other names instead
(models get a _jp suffix: the GameCube engine mirrors studio models by file name, gc_studio/<name>.mdl, and tells
view and player weapon models apart by their v_ / p_ prefix):

  models/v_98k.mdl                     -> models/v_98k_jp.mdl
  sound/weapons/kar_shoot.wav          -> sound/weapons/jp/kar_shoot.wav
  sound/player/gerattack.wav           -> sound/player/jp/gerattack.wav
  models/player/axis-inf/axis-inf.mdl  -> models/player/jp-inf/jp-inf.mdl (and the T texture file)

The list of files is read from the DOD_JPM(...) / DOD_JP(...) table in src/dod_game.c, so the game and the disc cannot disagree.
The pack's guns came from a Counter-Strike set and are far denser than DoD's (its Arisaka is 6,586 triangles, retail's
Kar98k 2,098; its third-person rifle 3,711, retail's 170). Baked for the GameCube, the first-person ones overflowed the
engine's 128 KB gun slot and drew as garbage. Tim wants the pack's guns stock (27 Nov 2026), so they go on the disc
unchanged and the engine's slot is sized for them. --reduce (or DODGC_JAPAN_REDUCE=1) is the opt-in alternative: each
model over its budget (MODEL_TRIS) is reduced with tools/decimate_studio_mdl.py on the way to the disc; the pack itself
is never modified.

The Japanese flag is Tim's Hinomaru (social-media/Weathered Japanese Hinomaru Flag.png beside the repo, or --flag), not
the pack's Rising Sun: it replaces the Axis flag on the capture-point flag model (models/mapmodels/flags.mdl, texture
axisflag.bmp) and the Axis objective icon on the HUD (sprites/obj_icons/icon_obj_axis.spr) of a --japan disc, where the
Axis side is Imperial Japan's. Both are rebuilt from the retail files each time and put back by --remove.

Sounds above 22050 Hz (the pack's voice lines are 44100 Hz) are resampled to retail's 22050 Hz mono 16 bit with
ffmpeg when it is installed, which halves their ARAM cost.
"""

from __future__ import annotations

import argparse
import os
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
# Triangle budgets by model kind (file name prefix): first-person guns fit the 128 KB slot at about 2,600 (cores of
# 89-113 KB); the third-person and world models are seen small and far off.
MODEL_TRIS = {"v_": 2600, "p_": 600, "w_": 600}


def load_decimator():
	import importlib.util
	spec = importlib.util.spec_from_file_location("decimate_studio_mdl", ROOT / "tools/decimate_studio_mdl.py")
	module = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(module)
	return module


def copy_model(src: Path, dst: Path, decimator) -> bool:
	"""Copy a model, reduced to its kind's triangle budget when a decimator is given. Returns True when reduced."""
	data = src.read_bytes()
	if decimator is None:
		dst.write_bytes(data)
		return False
	budget = MODEL_TRIS.get(src.name[:2])
	if budget and data[:4] == b"IDST" and data[4:8] == (10).to_bytes(4, "little"):
		reduced = decimator.decimate(data, budget)
		if reduced is not data:
			dst.write_bytes(reduced)
			return True
	dst.write_bytes(data)
	return False


def pack_assets(game_c: Path) -> list[tuple[str, str]]:
	"""(retail path, jp path) pairs, model paths from the game dir, sound paths from sound/."""
	text = game_c.read_text()
	pairs = [(f"models/{stem}.mdl", f"models/{stem}_jp.mdl") for stem in MODEL_ENTRY.findall(text)]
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


FLAG_MODEL = "models/mapmodels/flags.mdl"
FLAG_TEXTURE = b"axisflag.bmp"
FLAG_ICON = "sprites/obj_icons/icon_obj_axis.spr"
DEFAULT_FLAG = Path(os.environ.get("DODGC_JAPAN_FLAG", ROOT.parent / "social-media" / "Weathered Japanese Hinomaru Flag.png"))
DEFAULT_RETAIL = Path(os.environ.get("DODGC_CONTENT_DOD", ROOT / "content/dod"))


def _flag_image(flag: Path, width: int, height: int):
	"""The flag fitted to width x height (RGB) without stretching it: cropped to that shape around its centre, so the
	sun stays a circle (the retail Axis flag texture is drawn square too)."""
	from PIL import Image
	im = Image.open(flag).convert("RGB")
	w, h = im.size
	if w * height > h * width:  # wider than wanted: trim the sides
		keep = h * width // height
		im = im.crop(((w - keep) // 2, 0, (w - keep) // 2 + keep, h))
	else:  # taller than wanted: trim top and bottom
		keep = w * height // width
		im = im.crop((0, (h - keep) // 2, w, (h - keep) // 2 + keep))
	return im.resize((width, height), Image.LANCZOS)


def _quantize(rgb, colors: int):
	pal_im = rgb.quantize(colors=colors, method=1)
	palette = pal_im.getpalette()[:colors * 3]
	return pal_im.tobytes(), bytes(palette + [0] * (colors * 3 - len(palette)))


def japan_flag_model(retail: bytes, flag: Path) -> bytes:
	"""flags.mdl with the Axis flag texture's cloth replaced by the flag (the pole strip at the bottom is kept)."""
	import struct
	out = bytearray(retail)
	numtextures, textureindex = struct.unpack_from("<ii", out, 180)
	for k in range(numtextures):
		name, _, width, height, index = struct.unpack_from("<64siiii", out, textureindex + k * 80)
		if name.split(b"\0")[0].lower() != FLAG_TEXTURE:
			continue
		pixels = bytearray(out[index:index + width * height])
		palette = bytes(out[index + width * height:index + width * height + 768])
		cloth = height * 7 // 8  # the bottom eighth is the pole
		# one palette for the whole texture: keep the pole's colours by quantising pole + flag together
		from PIL import Image
		pole = Image.frombytes("P", (width, height - cloth), bytes(pixels[cloth * width:]))
		pole.putpalette(palette)
		canvas = Image.new("RGB", (width, height))
		canvas.paste(_flag_image(flag, width, cloth), (0, 0))
		canvas.paste(pole.convert("RGB"), (0, cloth))
		data, new_palette = _quantize(canvas, 256)
		out[index:index + width * height] = data
		out[index + width * height:index + width * height + 768] = new_palette
		return bytes(out)
	raise SystemExit(f"error: no {FLAG_TEXTURE.decode()} in the flag model")


def japan_flag_icon(retail: bytes, flag: Path) -> bytes:
	"""The Axis objective icon (one-frame sprite) redrawn as the flag at the same size."""
	import struct
	if retail[:4] != b"IDSP":
		raise SystemExit("error: the objective icon is not a sprite")
	count = struct.unpack_from("<h", retail, 40)[0]
	frame = 42 + count * 3
	_, _, _, width, height = struct.unpack_from("<iiiii", retail, frame)
	data, palette = _quantize(_flag_image(flag, width, height), count)
	out = bytearray(retail)
	out[42:42 + count * 3] = palette[:count * 3]
	out[frame + 20:frame + 20 + width * height] = data
	return bytes(out)


def stage_flag(lean: Path, retail_root: Path, flag: Path) -> int:
	"""Write the Japan flag model and icon into the disc tree; returns how many were written."""
	if not flag.is_file():
		print(f"japan: no flag image at {flag}; the Axis flag stays")
		return 0
	written = 0
	for rel, make in ((FLAG_MODEL, japan_flag_model), (FLAG_ICON, japan_flag_icon)):
		src = retail_root / rel
		if not src.is_file():
			print(f"japan: no retail {rel} under {retail_root}; skipped")
			continue
		dst = lean / rel
		dst.parent.mkdir(parents=True, exist_ok=True)
		dst.write_bytes(make(src.read_bytes(), flag))
		written += 1
	return written


def restore_flag(lean: Path, retail_root: Path) -> None:
	"""Put the retail flag model and icon back where a Japan disc changed them."""
	for rel in (FLAG_MODEL, FLAG_ICON):
		src, dst = retail_root / rel, lean / rel
		if dst.is_file() and src.is_file() and dst.read_bytes() != src.read_bytes():
			shutil.copyfile(src, dst)


def remove(lean: Path, pairs: list[tuple[str, str]]) -> int:
	"""Take a previous disc's Japan files back out, so a build without --japan is what it was."""
	removed = 0
	for _, jp in pairs:
		path = lean / disc_path(jp)
		if jp.endswith("_jp.mdl") and path.is_file():
			path.unlink()
			removed += 1
	folders = {(lean / disc_path(jp)).parent for _, jp in pairs} | {lean / "models/player" / JAPAN_BODY}
	for folder in sorted(folders):
		if folder.is_dir() and folder.name in ("jp", JAPAN_BODY):
			removed += sum(1 for f in folder.rglob("*") if f.is_file())
			shutil.rmtree(folder)
	return removed


def stage(pack: Path, lean: Path, pairs: list[tuple[str, str]], reduce: bool = False) -> dict[str, int]:
	missing = [retail for retail, _ in pairs if not (pack / disc_path(retail)).is_file()]
	body = pack / "models/player/axis-inf"
	for name in ("axis-inf.mdl", "axis-infT.mdl"):
		if not (body / name).is_file():
			missing.append(f"models/player/axis-inf/{name}")
	if missing:
		raise SystemExit(f"error: the pack at {pack} lacks {len(missing)} file(s), first {missing[0]}")
	counts = {"models": 0, "sounds": 0, "resampled": 0, "reduced": 0}
	decimator = load_decimator() if reduce else None
	for retail, jp in pairs:
		src, dst = pack / disc_path(retail), lean / disc_path(jp)
		dst.parent.mkdir(parents=True, exist_ok=True)
		if retail.endswith(".wav"):
			counts["sounds"] += 1
			counts["resampled"] += copy_sound(src, dst)
		else:
			counts["models"] += 1
			counts["reduced"] += copy_model(src, dst, decimator)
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
	parser.add_argument("--flag", type=Path, default=DEFAULT_FLAG,
		help="the Japanese flag image (default: the Hinomaru in social-media/ beside the repo)")
	parser.add_argument("--retail", type=Path, default=DEFAULT_RETAIL, help="the retail dod/ folder (flag model and icon)")
	parser.add_argument("--reduce", action="store_true", default=os.environ.get("DODGC_JAPAN_REDUCE") == "1",
		help="reduce the pack's dense models to DoD-like triangle budgets (off: the guns go on stock)")
	args = parser.parse_args(argv)
	pairs = pack_assets(args.game_c)
	removed = remove(args.lean, pairs)
	if args.remove:
		restore_flag(args.lean, args.retail)
		print(f"japan: removed {removed} staged file(s)")
		return 0
	pack = args.pack or ROOT / "assets/pearl_harbor/source_art/dod_jp_skins/dod"
	counts = stage(pack, args.lean, pairs, args.reduce)
	flags = stage_flag(args.lean, args.retail, args.flag)
	print(f"japan: Hinomaru flag on {flags} file(s) (capture flag model, HUD objective icon)")
	print(f"japan: staged {counts['models']} models ({counts['reduced']} reduced) and {counts['sounds']} sounds "
	      f"({counts['resampled']} resampled to {RETAIL_RATE} Hz) under Japan names")
	return 0


if __name__ == "__main__":
	sys.exit(main())
