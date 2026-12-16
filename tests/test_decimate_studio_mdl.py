"""tools/decimate_studio_mdl.py on the Japan pack's rifle (skipped where the pack is not on disk)."""
from pathlib import Path
import importlib.util
import os
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("decimate_studio_mdl", ROOT / "tools/decimate_studio_mdl.py")
dec = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dec)
PACK = Path(os.environ.get("DODGC_JAPAN_PACK", ROOT / "assets/pearl_harbor/source_art/dod_jp_skins/dod"))
RIFLE = PACK / "models/v_98k.mdl"


@unittest.skipUnless(RIFLE.is_file(), "Japan pack not on disk")
class DecimateTests(unittest.TestCase):
	def test_rifle_fits_budget_and_keeps_the_rest(self):
		data = RIFLE.read_bytes()
		out = dec.decimate(data, 2600)
		models_in, models_out = dec.read_models(data), dec.read_models(out)
		self.assertGreater(dec.triangle_count(models_in), 6000)
		self.assertLessEqual(dec.triangle_count(models_out), 2600)
		self.assertGreater(dec.triangle_count(models_out), 2000)
		self.assertEqual(len(models_in), len(models_out))
		self.assertEqual(dec._i(out, 72), len(out))
		# everything before the geometry (bones, sequences, animation) is unchanged; textures move intact
		self.assertEqual(out[76:180], data[76:180])  # after the length field, up to the texture fields
		self.assertEqual(out[244:dec._i(data, 208)], data[244:dec._i(data, 208)])  # bones .. animation, before the body parts
		tex_in, tex_out = dec._i(data, 184), dec._i(out, 184)
		self.assertEqual(out[tex_out:tex_out + 80 * dec._i(out, 180)][:64], data[tex_in:tex_in + 64])
		# every corner points at a real vertex and normal, normals grouped per mesh
		for mod in models_out:
			for mesh in mod["meshes"]:
				for tri in mesh["tris"]:
					for v, n, _, _ in tri:
						self.assertLess(v, len(mod["verts"]))
						self.assertLess(n, len(mod["norms"]))

	def test_small_model_untouched(self):
		data = RIFLE.read_bytes()
		self.assertIs(dec.decimate(data, 10 ** 6), data)


if __name__ == "__main__":
	unittest.main()
