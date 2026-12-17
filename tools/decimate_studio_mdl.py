#!/usr/bin/env python3
"""Reduce the triangle count of a GoldSrc studio model (.mdl), keeping everything else.

The Imperial Japan pack's first-person guns are modern high-detail models: 6,000-7,500 triangles each where retail DoD
uses about 2,000. Baked for the GameCube their mesh cores are 150-190 KB, over the engine's 128 KB first-person gun
slot, and the gun draws as garbage (Dolphin, 27 Nov 2026). This tool brings such a model down to a triangle budget.

How: quadric error metric half-edge collapses (Garland & Heckbert), restricted to vertices on the same bone (vertex
positions are bone-local, so a collapse across bones would be meaningless) and refused when a surviving triangle would
flip. A collapsed vertex's corners keep their own texture coordinates and normals. The surviving triangles are written
back as triangle strips, the vertex and normal arrays are compacted (normals grouped by mesh, as the renderer's per-mesh
lighting loop expects), and the file is rebuilt with the geometry region replaced: bones, sequences, animation,
attachments, hit boxes, textures and skins are copied unchanged, with the texture and skin offsets moved by the change
in size.

  decimate_studio_mdl.py IN.mdl OUT.mdl --max-tris 3000
"""

from __future__ import annotations

import argparse
import heapq
import struct
import sys
from pathlib import Path

HDR_SIZE = 244
MODEL_SIZE = 112
MESH_SIZE = 20
TEXTURE_SIZE = 80


class StudioError(Exception):
	pass


def _i(data, off):
	return struct.unpack_from("<i", data, off)[0]


# ---------------------------------------------------------------------------------------------- reading


def read_models(data: bytes) -> list[dict]:
	"""Every model of every body part, with its geometry pulled out."""
	numbodyparts, bodypartindex = _i(data, 204), _i(data, 208)
	models = []
	for b in range(numbodyparts):
		bp = bodypartindex + b * 76
		nummodels, modelindex = _i(data, bp + 64), _i(data, bp + 72)
		for m in range(nummodels):
			mo = modelindex + m * MODEL_SIZE
			nummesh, meshindex = _i(data, mo + 72), _i(data, mo + 76)
			numverts, vertinfo, vert = _i(data, mo + 80), _i(data, mo + 84), _i(data, mo + 88)
			numnorms, norminfo, norm = _i(data, mo + 92), _i(data, mo + 96), _i(data, mo + 100)
			verts = [struct.unpack_from("<3f", data, vert + 12 * k) for k in range(numverts)]
			vbone = list(data[vertinfo:vertinfo + numverts])
			norms = [struct.unpack_from("<3f", data, norm + 12 * k) for k in range(numnorms)]
			nbone = list(data[norminfo:norminfo + numnorms])
			meshes = []
			for k in range(nummesh):
				me = meshindex + k * MESH_SIZE
				numtris, triindex, skinref = _i(data, me), _i(data, me + 4), _i(data, me + 8)
				meshes.append({"skinref": skinref, "tris": read_tricmds(data, triindex)})
			models.append({"offset": mo, "verts": verts, "vbone": vbone, "norms": norms, "nbone": nbone, "meshes": meshes})
	return models


def read_tricmds(data: bytes, off: int) -> list[tuple]:
	"""A mesh's triangles; a corner is (vertex, normal, s, t)."""
	tris, p = [], off
	while True:
		n = struct.unpack_from("<h", data, p)[0]
		p += 2
		if n == 0:
			return tris
		corners = [struct.unpack_from("<4h", data, p + 8 * k) for k in range(abs(n))]
		p += abs(n) * 8
		for k in range(len(corners) - 2):
			if n < 0:
				tri = (corners[0], corners[k + 1], corners[k + 2])
			elif k & 1:
				tri = (corners[k + 1], corners[k], corners[k + 2])
			else:
				tri = (corners[k], corners[k + 1], corners[k + 2])
			if len({c[0] for c in tri}) == 3:
				tris.append(tri)


def geometry_region(data: bytes, models: list[dict]) -> tuple[int, int]:
	"""[start, end) of the bytes that hold meshes, triangle commands, vertices and normals."""
	starts, ends = [], []
	for mod in models:
		mo = mod["offset"]
		nummesh, meshindex = _i(data, mo + 72), _i(data, mo + 76)
		numverts, numnorms = _i(data, mo + 80), _i(data, mo + 92)
		spans = [(meshindex, nummesh * MESH_SIZE), (_i(data, mo + 84), numverts), (_i(data, mo + 88), numverts * 12),
			(_i(data, mo + 96), numnorms), (_i(data, mo + 100), numnorms * 12)]
		for k in range(nummesh):
			me = meshindex + k * MESH_SIZE
			off = _i(data, me + 4)
			p = off
			while True:
				n = struct.unpack_from("<h", data, p)[0]
				p += 2
				if n == 0:
					break
				p += abs(n) * 8
			spans.append((off, p - off))
		for off, size in spans:
			if size > 0:
				starts.append(off)
				ends.append(off + size)
	if not starts:
		raise StudioError("no geometry")
	return min(starts), max(ends)


# ---------------------------------------------------------------------------------------------- decimation


def _sub(a, b):
	return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _cross(a, b):
	return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _dot(a, b):
	return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _face_normal(p0, p1, p2):
	n = _cross(_sub(p1, p0), _sub(p2, p0))
	length = _dot(n, n) ** 0.5
	return (n[0] / length, n[1] / length, n[2] / length) if length > 1e-12 else None


def _plane_quadric(p0, p1, p2):
	n = _cross(_sub(p1, p0), _sub(p2, p0))
	area = _dot(n, n) ** 0.5
	if area < 1e-12:
		return [0.0] * 10
	a, b, c = n[0] / area, n[1] / area, n[2] / area
	d = -_dot((a, b, c), p0)
	w = area  # area weighting keeps big flat faces from swallowing detail
	return [w * a * a, w * a * b, w * a * c, w * a * d, w * b * b, w * b * c, w * b * d, w * c * c, w * c * d, w * d * d]


def _qerr(q, p):
	x, y, z = p
	return (q[0] * x * x + 2 * q[1] * x * y + 2 * q[2] * x * z + 2 * q[3] * x + q[4] * y * y + 2 * q[5] * y * z
		+ 2 * q[6] * y + q[7] * z * z + 2 * q[8] * z + q[9])


def decimate_model(mod: dict, keep_tris: int) -> None:
	"""Collapse edges until the model has at most keep_tris triangles (or nothing more can go)."""
	verts, vbone = mod["verts"], mod["vbone"]
	tris = []  # [mesh, [corner, corner, corner]]
	for mi, mesh in enumerate(mod["meshes"]):
		for t in mesh["tris"]:
			tris.append([mi, list(t)])
	alive = [True] * len(tris)
	live = len(tris)
	if live <= keep_tris:
		return
	quad = [[0.0] * 10 for _ in verts]
	vtris = [set() for _ in verts]
	for ti, (_, c) in enumerate(tris):
		q = _plane_quadric(verts[c[0][0]], verts[c[1][0]], verts[c[2][0]])
		for corner in c:
			vq = quad[corner[0]]
			for k in range(10):
				vq[k] += q[k]
			vtris[corner[0]].add(ti)
	parent = list(range(len(verts)))
	version = [0] * len(verts)
	heap = []

	def push(a, b):
		if a == b or vbone[a] != vbone[b]:
			return
		q = [quad[a][k] + quad[b][k] for k in range(10)]
		heapq.heappush(heap, (_qerr(q, verts[b]), a, b, version[a], version[b]))
		heapq.heappush(heap, (_qerr(q, verts[a]), b, a, version[b], version[a]))

	for _, c in tris:
		for k in range(3):
			push(c[k][0], c[(k + 1) % 3][0])

	def flips(a, b):
		"""Would moving a onto b turn any surviving triangle over (or make it degenerate)?"""
		for ti in vtris[a]:
			if not alive[ti]:
				continue
			c = tris[ti][1]
			ids = [x[0] for x in c]
			if b in ids:
				continue  # this one goes away
			before = _face_normal(*(verts[i] for i in ids))
			after = _face_normal(*(verts[b if i == a else i] for i in ids))
			if before is None:
				continue
			if after is None or _dot(before, after) < 0.3:
				return True
		return False

	while live > keep_tris and heap:
		_, a, b, va, vb = heapq.heappop(heap)
		if parent[a] != a or parent[b] != b or version[a] != va or version[b] != vb:
			continue
		if flips(a, b):
			continue
		parent[a] = b
		for k in range(10):
			quad[b][k] += quad[a][k]
		for ti in list(vtris[a]):
			if not alive[ti]:
				continue
			c = tris[ti][1]
			for k in range(3):
				if c[k][0] == a:
					c[k] = (b,) + tuple(c[k][1:])
			if len({x[0] for x in c}) < 3:
				alive[ti] = False
				live -= 1
			else:
				vtris[b].add(ti)
		vtris[a] = set()
		version[b] += 1
		neighbours = set()
		for ti in vtris[b]:
			if alive[ti]:
				neighbours.update(x[0] for x in tris[ti][1])
		for n in neighbours:
			push(b, n)
	for mesh in mod["meshes"]:
		mesh["tris"] = []
	for ti, (mi, c) in enumerate(tris):
		if alive[ti]:
			mod["meshes"][mi]["tris"].append(tuple(tuple(x) for x in c))


# ---------------------------------------------------------------------------------------------- writing


def stripify(tris: list[tuple]) -> list[list[tuple]]:
	"""Greedy triangle strips with the GoldSrc winding (odd triangles swap their first two corners)."""
	by_edge = {}
	for ti, (p, q, r) in enumerate(tris):
		by_edge.setdefault((p, q), []).append((ti, r))
		by_edge.setdefault((q, r), []).append((ti, p))
		by_edge.setdefault((r, p), []).append((ti, q))
	used = [False] * len(tris)

	def take(edge):
		for ti, third in by_edge.get(edge, ()):
			if not used[ti]:
				used[ti] = True
				return third
		return None

	strips = []
	for ti, (p, q, r) in enumerate(tris):
		if used[ti]:
			continue
		used[ti] = True
		strip = [p, q, r]
		while True:
			k = len(strip) - 2  # index of the next triangle
			edge = (strip[k], strip[k + 1]) if not (k & 1) else (strip[k + 1], strip[k])
			third = take(edge)
			if third is None:
				break
			strip.append(third)
		strips.append(strip)
	return strips


def _pad4(buf: bytearray) -> None:
	while len(buf) % 4:
		buf.append(0)


def rebuild(data: bytes, models: list[dict]) -> bytes:
	start, end = geometry_region(data, models)
	textureindex = _i(data, 184)
	if textureindex and textureindex < end:
		raise StudioError("textures sit inside the geometry region")
	# Only textures and skins may follow the geometry: they are the offsets moved below.
	for name, count, field in (("bones", 140, 144), ("bone controllers", 148, 152), ("hit boxes", 156, 160),
			("sequences", 164, 168), ("sequence groups", 172, 176), ("body parts", 204, 208), ("attachments", 212, 216),
			("transitions", 236, 240)):
		if _i(data, count) > 0 and _i(data, field) >= start:
			raise StudioError(f"{name} sit after the geometry")
	numseq, seqindex = _i(data, 164), _i(data, 168)
	for k in range(numseq):
		if _i(data, seqindex + k * 176 + 124) >= start:  # animindex
			raise StudioError("animation sits after the geometry")
	out = bytearray(data[:start])
	model_fields = []
	for mod in models:
		# compact vertices: those any triangle still uses, in first-use order
		vmap, verts, vbone = {}, [], []
		# normals grouped by mesh, a normal used by two meshes appears in each
		nmaps, norms, nbone, mesh_nnorms = [], [], [], []
		for mesh in mod["meshes"]:
			nmap = {}
			for tri in mesh["tris"]:
				for corner in tri:
					if corner[0] not in vmap:
						vmap[corner[0]] = len(verts)
						verts.append(mod["verts"][corner[0]])
						vbone.append(mod["vbone"][corner[0]])
					if corner[1] not in nmap:
						nmap[corner[1]] = len(norms)
						norms.append(mod["norms"][corner[1]])
						nbone.append(mod["nbone"][corner[1]])
			nmaps.append(nmap)
			mesh_nnorms.append(len(nmap))
		meshindex = len(out)
		out += bytes(len(mod["meshes"]) * MESH_SIZE)
		for k, mesh in enumerate(mod["meshes"]):
			tris = [tuple((vmap[c[0]], nmaps[k][c[1]], c[2], c[3]) for c in t) for t in mesh["tris"]]
			triindex = len(out)
			for strip in stripify(tris):
				out += struct.pack("<h", len(strip))
				for corner in strip:
					out += struct.pack("<4h", *corner)
			out += struct.pack("<h", 0)
			_pad4(out)
			struct.pack_into("<5i", out, meshindex + k * MESH_SIZE, len(tris), triindex, mesh["skinref"], mesh_nnorms[k], 0)
		vertinfoindex = len(out)
		out += bytes(vbone)
		_pad4(out)
		norminfoindex = len(out)
		out += bytes(nbone)
		_pad4(out)
		vertindex = len(out)
		for v in verts:
			out += struct.pack("<3f", *v)
		normindex = len(out)
		for n in norms:
			out += struct.pack("<3f", *n)
		model_fields.append((mod["offset"], len(mod["meshes"]), meshindex, len(verts), vertinfoindex, vertindex,
			len(norms), norminfoindex, normindex))
	_pad4(out)
	delta = len(out) - end
	out += data[end:]
	for mo, nummesh, meshindex, numverts, vertinfoindex, vertindex, numnorms, norminfoindex, normindex in model_fields:
		if mo >= start:
			raise StudioError("a model header sits inside the geometry region")
		struct.pack_into("<10i", out, mo + 68, _i(out, mo + 68), nummesh, meshindex, numverts, vertinfoindex, vertindex,
			numnorms, norminfoindex, normindex, _i(out, mo + 104))
	# everything after the region moved by delta: textures, their pixel data, skins, and the file length
	def moved(field):
		value = _i(out, field)
		if value >= end:
			struct.pack_into("<i", out, field, value + delta)
	for field in (184, 188, 200):  # textureindex, texturedataindex, skinindex
		moved(field)
	numtextures, textureindex = _i(out, 180), _i(out, 184)
	for k in range(numtextures if textureindex else 0):
		moved(textureindex + k * TEXTURE_SIZE + 76)
	struct.pack_into("<i", out, 72, len(out))
	return bytes(out)


def triangle_count(models: list[dict]) -> int:
	return sum(len(mesh["tris"]) for mod in models for mesh in mod["meshes"])


def decimate(data: bytes, max_tris: int) -> bytes:
	if data[:4] != b"IDST" or _i(data, 4) != 10:
		raise StudioError("not a version 10 studio model")
	models = read_models(data)
	total = triangle_count(models)
	if total <= max_tris:
		return data
	for mod in models:
		count = sum(len(mesh["tris"]) for mesh in mod["meshes"])
		decimate_model(mod, max(4, int(count * max_tris / total)))
	return rebuild(data, models)


def main(argv=None) -> int:
	parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
	parser.add_argument("src", type=Path)
	parser.add_argument("dst", type=Path)
	parser.add_argument("--max-tris", type=int, required=True)
	args = parser.parse_args(argv)
	data = args.src.read_bytes()
	before = triangle_count(read_models(data))
	out = decimate(data, args.max_tris)
	after = triangle_count(read_models(out))
	args.dst.write_bytes(out)
	print(f"{args.src.name}: {before} -> {after} triangles, {len(data)} -> {len(out)} bytes")
	return 0


if __name__ == "__main__":
	sys.exit(main())
