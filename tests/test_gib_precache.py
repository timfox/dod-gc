"""The gib precache must not read the models just to learn whether the disc has them."""
from pathlib import Path


def test_gib_precache_checks_size_only():
	src = (Path(__file__).resolve().parents[1] / "src" / "dod_runtime.cpp").read_text()
	start = src.index("void DodGC_PrecacheGibs( void )\n{")
	body = src[start:src.index("\n}\n", start)]
	assert "pfnGetFileSize" in body
	assert "PRECACHE_MODEL" in body
	assert "LOAD_FILE_FOR_ME" not in body
