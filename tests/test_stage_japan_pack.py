"""The Imperial Japan pack goes on the disc under jp/ names, from the game's own table."""
from pathlib import Path
import importlib.util
import struct
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("stage_japan_pack", ROOT / "scripts/stage_japan_pack.py")
stage_japan_pack = importlib.util.module_from_spec(spec)
spec.loader.exec_module(stage_japan_pack)


def wav(rate: int) -> bytes:
	fmt = struct.pack("<HHIIHH", 1, 1, rate, rate * 2, 2, 16)
	data = b"\0\0" * 64
	body = b"WAVE" + b"fmt " + struct.pack("<I", len(fmt)) + fmt + b"data" + struct.pack("<I", len(data)) + data
	return b"RIFF" + struct.pack("<I", len(body)) + body


class StageJapanPackTests(unittest.TestCase):
	def setUp(self):
		self.pairs = stage_japan_pack.pack_assets(ROOT / "src/dod_game.c")

	def make_pack(self, root: Path, skip: str = "") -> Path:
		pack = root / "pack"
		for retail, _ in self.pairs:
			if retail == skip:
				continue
			path = pack / stage_japan_pack.disc_path(retail)
			path.parent.mkdir(parents=True, exist_ok=True)
			path.write_bytes(wav(22050) if retail.endswith(".wav") else b"IDST" + retail.encode())
		body = pack / "models/player/axis-inf"
		body.mkdir(parents=True)
		(body / "axis-inf.mdl").write_bytes(b"IDSTbody")
		(body / "axis-infT.mdl").write_bytes(b"IDSTtex")
		return pack

	def test_table_matches_the_game(self):
		retail = {r for r, _ in self.pairs}
		self.assertIn("models/v_98k.mdl", retail)
		self.assertIn("weapons/kar_shoot.wav", retail)
		self.assertIn("player/gerattack.wav", retail)
		self.assertNotIn("models/v_panzerschreck.mdl", retail)
		for r, jp in self.pairs:
			head, name = r.rsplit("/", 1)
			self.assertEqual(jp, r[:-4] + "_jp.mdl" if head == "models" else head + "/jp/" + name)

	def test_stage_and_remove(self):
		with tempfile.TemporaryDirectory() as tmp:
			root = Path(tmp)
			pack, lean = self.make_pack(root), root / "lean"
			(lean / "models").mkdir(parents=True)
			(lean / "models/v_98k.mdl").write_bytes(b"retail")
			self.assertEqual(stage_japan_pack.main(["--lean", str(lean), "--pack", str(pack)]), 0)
			self.assertEqual((lean / "models/v_98k_jp.mdl").read_bytes(), b"IDSTmodels/v_98k.mdl")
			self.assertEqual((lean / "models/v_98k.mdl").read_bytes(), b"retail")	# the German Axis keep theirs
			self.assertTrue((lean / "sound/weapons/jp/kar_shoot.wav").is_file())
			self.assertTrue((lean / "sound/player/jp/gerattack.wav").is_file())
			self.assertEqual((lean / "models/player/jp-inf/jp-inf.mdl").read_bytes(), b"IDSTbody")
			self.assertEqual((lean / "models/player/jp-inf/jp-infT.mdl").read_bytes(), b"IDSTtex")
			self.assertEqual(stage_japan_pack.main(["--lean", str(lean), "--remove"]), 0)
			self.assertFalse((lean / "models/v_98k_jp.mdl").exists())
			self.assertFalse((lean / "sound/player/jp").exists())
			self.assertFalse((lean / "models/player/jp-inf").exists())
			self.assertEqual((lean / "models/v_98k.mdl").read_bytes(), b"retail")

	def test_missing_file_fails(self):
		with tempfile.TemporaryDirectory() as tmp:
			root = Path(tmp)
			pack = self.make_pack(root, skip="models/v_98k.mdl")
			with self.assertRaises(SystemExit):
				stage_japan_pack.main(["--lean", str(root / "lean"), "--pack", str(pack)])

	def test_wav_rate(self):
		with tempfile.TemporaryDirectory() as tmp:
			path = Path(tmp) / "a.wav"
			path.write_bytes(wav(44100))
			self.assertEqual(stage_japan_pack.wav_rate(path), 44100)


if __name__ == "__main__":
	unittest.main()


RETAIL = Path("/home/tim/snap/steam/common/.local/share/Steam/steamapps/common/Half-Life/dod")
FLAG = stage_japan_pack.DEFAULT_FLAG


@unittest.skipUnless((RETAIL / stage_japan_pack.FLAG_MODEL).is_file() and FLAG.is_file(), "retail DoD or the flag image not on disk")
class JapanFlagTests(unittest.TestCase):
	def test_flag_replaces_axis_flag_and_icon_and_comes_back(self):
		with tempfile.TemporaryDirectory() as tmp:
			lean = Path(tmp)
			self.assertEqual(stage_japan_pack.stage_flag(lean, RETAIL, FLAG), 2)
			model = (lean / stage_japan_pack.FLAG_MODEL).read_bytes()
			icon = (lean / stage_japan_pack.FLAG_ICON).read_bytes()
			self.assertEqual(len(model), len((RETAIL / stage_japan_pack.FLAG_MODEL).read_bytes()))
			self.assertNotEqual(model, (RETAIL / stage_japan_pack.FLAG_MODEL).read_bytes())
			self.assertEqual(len(icon), len((RETAIL / stage_japan_pack.FLAG_ICON).read_bytes()))
			stage_japan_pack.restore_flag(lean, RETAIL)
			self.assertEqual((lean / stage_japan_pack.FLAG_MODEL).read_bytes(), (RETAIL / stage_japan_pack.FLAG_MODEL).read_bytes())
