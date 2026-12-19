"""tools/gen_waypoints.py: hull collision, walking rules, thinning, ladders, and the .wpt format."""
import importlib.util
import math
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("gen_waypoints", ROOT / "tools" / "gen_waypoints.py")
G = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(G)

# The same literal tests/dod_bots_test.c parses and searches (TOY_WPT_HEX).
TOY_WPT_HEX = "44575054000200000001e2400005000900200120000000000000010064000000000300c800000000020064000000c80200c8000000c801000100000002c00300014004c00100040003"
TOY_NODES = [(0, 0, 0), (100, 0, 0), (200, 0, 0), (100, 0, 200), (200, 0, 200)]
TOY_ADJ = [
    [(1, G.KIND_WALK, 100)],
    [(0, G.KIND_WALK, 100), (2, G.KIND_WALK, 100), (3, G.KIND_LADDER, 400)],
    [(1, G.KIND_WALK, 100), (4, G.KIND_JUMP, 704)],
    [(1, G.KIND_LADDER, 304), (4, G.KIND_WALK, 100)],
    [(3, G.KIND_WALK, 100)],
]


def mini_world():
    """Clip hull of a tiny world: floor at z=0 for x<100 (hull origin z=36), a pit with its floor 100 lower for
    x>=100 (z=-64), and a wall: solid x>=300.  Planes are already hull-expanded, like a BSP's clip nodes."""
    planes = [
        (0.0, 0.0, 1.0, 36.0),     # 0: floor of the main area
        (0.0, 0.0, 1.0, -64.0),    # 1: floor of the pit
        (1.0, 0.0, 0.0, 100.0),    # 2: pit edge
        (1.0, 0.0, 0.0, 300.0),    # 3: wall
    ]
    clipnodes = [
        (0, G.CONTENTS_EMPTY, G.CONTENTS_SOLID),   # 0: above/below the main floor
        (1, G.CONTENTS_EMPTY, G.CONTENTS_SOLID),   # 1: above/below the pit floor
        (2, 1, 0),                                 # 2: x >= 100 -> pit floor, else main floor
        (3, G.CONTENTS_SOLID, 2),                  # 3: x >= 300 -> wall, else node 2   (root)
    ]
    return G.Hull(planes, clipnodes, 3)


class WptFormatTest(unittest.TestCase):
    def test_writer_matches_the_literal_the_c_tests_parse(self):
        self.assertEqual(G.write_wpt(TOY_NODES, TOY_ADJ, 123456, 32, 288).hex(), TOY_WPT_HEX)

    def test_roundtrip(self):
        data = G.read_wpt(bytes.fromhex(TOY_WPT_HEX))
        self.assertEqual(data["nodes"], TOY_NODES)
        self.assertEqual(data["bsp_size"], 123456)
        self.assertEqual([[(t, k) for t, k, _ in a] for a in data["adj"]], [[(t, k) for t, k, _ in a] for a in TOY_ADJ])
        self.assertEqual(data["adj"][1][2][:2], (3, G.KIND_LADDER))  # costs are derived from the distance, not stored

    def test_shortest_path_takes_the_ladder_up_and_walks_the_rest(self):
        data = G.read_wpt(bytes.fromhex(TOY_WPT_HEX))
        self.assertEqual(G.shortest_path(data["nodes"], data["adj"], 0, 3), [0, 1, 3])
        self.assertEqual(G.shortest_path(data["nodes"], data["adj"], 0, 4), [0, 1, 2, 4])
        self.assertIsNone(G.shortest_path(data["nodes"], [[], [], [], [], []], 0, 4))

    def test_bad_input_is_rejected(self):
        with self.assertRaises(ValueError):
            G.read_wpt(b"XXXX" + bytes.fromhex(TOY_WPT_HEX)[4:])


class HullTest(unittest.TestCase):
    def setUp(self):
        self.hull = mini_world()

    def test_contents(self):
        self.assertEqual(self.hull.contents((0, 0, 50)), G.CONTENTS_EMPTY)
        self.assertEqual(self.hull.contents((0, 0, 10)), G.CONTENTS_SOLID)
        self.assertEqual(self.hull.contents((310, 0, 50)), G.CONTENTS_SOLID)
        self.assertEqual(self.hull.contents((150, 0, 0)), G.CONTENTS_EMPTY)   # over the pit

    def test_trace_down_lands_on_the_floor(self):
        tr = self.hull.trace((0, 0, 100), (0, 0, 0))
        self.assertFalse(tr.startsolid)
        self.assertAlmostEqual(tr.endpos[2], 36.0, places=1)
        self.assertAlmostEqual(tr.fraction, 0.64, places=2)
        self.assertEqual(tr.normal_z, 1.0)

    def test_trace_into_the_wall_stops_at_it(self):
        tr = self.hull.trace((0, 0, 40), (400, 0, 40))
        self.assertAlmostEqual(tr.endpos[0], 300.0, delta=0.5)
        self.assertLess(tr.fraction, 1.0)

    def test_a_solid_brush_entity_blocks_like_the_world(self):
        # a thin slab: solid for 190 <= x < 200 up to the hull-expanded floor height, in an otherwise empty hull
        planes = [(1.0, 0.0, 0.0, 190.0), (1.0, 0.0, 0.0, 200.0)]
        # node 0: x >= 190 -> node 1 (x >= 200 empty, else solid) ; x < 190 empty
        clipnodes = [(0, 1, G.CONTENTS_EMPTY), (1, G.CONTENTS_EMPTY, G.CONTENTS_SOLID)]
        wall = G.Hull(planes, clipnodes, 0)
        world = self.hull
        both = G.CompositeHull(world, [(wall, (0.0, 0.0, 0.0))])
        self.assertEqual(both.contents((195.0, 0.0, 40.0)), G.CONTENTS_SOLID)
        self.assertNotEqual(world.contents((195.0, 0.0, 40.0)), G.CONTENTS_SOLID)
        tr = both.trace((150.0, 0.0, 40.0), (250.0, 0.0, 40.0))
        self.assertLess(tr.fraction, 0.6)
        self.assertGreater(tr.fraction, 0.3)
        # an entity origin shifts it
        shifted = G.CompositeHull(world, [(wall, (50.0, 0.0, 0.0))])
        self.assertEqual(shifted.contents((245.0, 0.0, 40.0)), G.CONTENTS_SOLID)

    def test_start_in_solid(self):
        self.assertTrue(self.hull.trace((0, 0, 10), (0, 0, 40)).startsolid)

    def test_find_ground(self):
        self.assertAlmostEqual(G.find_ground(self.hull, 10, 0, 50, -100), 36.0, places=1)
        self.assertAlmostEqual(G.find_ground(self.hull, 150, 0, 50, -100), -64.0, places=1)
        self.assertIsNone(G.find_ground(self.hull, 150, 0, 50, -20))   # nothing within reach


class WalkTest(unittest.TestCase):
    def setUp(self):
        self.hull = mini_world()

    def test_flat_walk(self):
        (x, y, z), kind = G.try_move(self.hull, (0, 0, 36.0), 32, 0)
        self.assertEqual((x, y, kind), (32, 0, G.KIND_WALK))
        self.assertAlmostEqual(z, 36.0, places=1)

    def test_walking_into_the_wall_is_refused(self):
        self.assertIsNone(G.try_move(self.hull, (280, 0, 36.0), 32, 0))

    def test_walking_off_the_edge_is_a_drop(self):
        (x, _y, z), kind = G.try_move(self.hull, (96, 0, 36.0), 32, 0)
        self.assertEqual(kind, G.KIND_DROP)
        self.assertAlmostEqual(z, -64.0, places=1)

    def test_flood_stays_on_the_floor_and_drops_one_way(self):
        cells, edges = G.flood(self.hull, [(0, 0, 40)], 32, max_cells=500)
        zs = {round(c[2]) for c in cells.values()}
        self.assertEqual(zs, {36, -64})
        # no cell inside the wall, and nothing climbs back out of the pit (a 100 unit rise is not a jump)
        self.assertTrue(all(c[0] < 300 for c in cells.values()))
        pit = [k for k, c in cells.items() if c[2] < 0]
        self.assertTrue(pit and all(kind != G.KIND_JUMP for k in pit for _k2, kind, _c in edges.get(k, [])))
        self.assertTrue(all(cells[k2][2] < 0 for k in pit for k2, _kind, _c in edges.get(k, [])))


class ThinningTest(unittest.TestCase):
    def line(self, n):
        cells = {(i, 0, 0): (i * 32.0, 0.0, 36.0) for i in range(n)}
        edges = {}
        for i in range(n):
            edges[(i, 0, 0)] = [((j, 0, 0), G.KIND_WALK, 32.0) for j in (i - 1, i + 1) if 0 <= j < n]
        return cells, edges

    def test_cover_and_connect(self):
        cells, edges = self.line(10)
        wps = G.select_waypoints(cells, edges, list(cells), 64.0)
        self.assertEqual(wps, [(0, 0, 0), (3, 0, 0), (6, 0, 0), (9, 0, 0)])
        adj = G.build_graph(cells, edges, wps)
        self.assertEqual([sorted(t for t, _k, _c in a) for a in adj], [[1], [0, 2], [1, 3], [2]])
        self.assertIsNotNone(G.shortest_path([cells[k] for k in wps], adj, 0, 3))

    def test_ladder_ends_are_forced_waypoints_and_coverage_does_not_cross(self):
        cells = {(0, 0, 0): (0.0, 0.0, 36.0), (1, 0, 0): (32.0, 0.0, 36.0), (0, 0, 20): (0.0, 0.0, 276.0)}
        edges = {
            (0, 0, 0): [((1, 0, 0), G.KIND_WALK, 32.0), ((0, 0, 20), G.KIND_LADDER, 480.0)],
            (1, 0, 0): [((0, 0, 0), G.KIND_WALK, 32.0)],
            (0, 0, 20): [((0, 0, 0), G.KIND_LADDER, 360.0)],
        }
        wps = G.select_waypoints(cells, edges, list(cells), 1000.0, forced=[(0, 0, 0), (0, 0, 20)])
        self.assertEqual(wps[:2], [(0, 0, 0), (0, 0, 20)])
        adj = G.build_graph(cells, edges, wps)
        self.assertIn((1, G.KIND_LADDER), [(t, k) for t, k, _c in adj[0]])
        self.assertIn((0, G.KIND_LADDER), [(t, k) for t, k, _c in adj[1]])


class SpawnCellTest(unittest.TestCase):
    def test_each_spawn_gets_a_cell_and_close_spawns_share_one(self):
        cells = {(i, 0, 1): (i * 32.0, 0.0, 36.0) for i in range(20)}
        seeds = [(0.0, 0.0, 36.0), (40.0, 0.0, 36.0), (320.0, 0.0, 36.0), (900.0, 0.0, 36.0)]
        keys = G.spawn_cells(cells, seeds, min_gap=96.0)
        self.assertEqual([cells[k][0] for k in keys], [0.0, 320.0])   # the 2nd is within 96 of the 1st; the 4th is off the map

    def test_a_spawn_on_another_floor_is_kept_separate(self):
        cells = {(0, 0, 1): (0.0, 0.0, 36.0), (0, 0, 9): (0.0, 0.0, 300.0)}
        keys = G.spawn_cells(cells, [(0.0, 0.0, 36.0), (0.0, 0.0, 300.0)], min_gap=96.0)
        self.assertEqual(sorted(cells[k][2] for k in keys), [36.0, 300.0])


class LadderLinkTest(unittest.TestCase):
    def test_a_ladder_joins_the_floor_at_its_foot_to_the_floor_it_tops_out_on(self):
        # floor z=0 (hull origin 36) for x<200; a platform at z=200 (origin 236) behind a wall plane at x=300
        planes = [(0, 0, 1, 36.0), (0, 0, 1, 236.0), (1, 0, 0, 300.0)]
        clipnodes = [
            (0, G.CONTENTS_EMPTY, G.CONTENTS_SOLID),
            (1, G.CONTENTS_EMPTY, G.CONTENTS_SOLID),
            (2, 1, 0),   # x >= 300: platform floor, else main floor
        ]
        hull = G.Hull(planes, clipnodes, 2)
        bsp = type("B", (), {})()
        bsp.models = [None, {"mins": (296, -16, 0), "maxs": (298, 16, 208), "origin": (0, 0, 0), "headnode": (0, 0, 0, 0)}]
        bsp.entities = [{"classname": "func_ladder", "model": "*1"}]
        cells = {(9, 0, 3): (288.0, 0.0, 36.0), (10, 0, 19): (320.0, 0.0, 236.0)}
        links = G.ladder_links(bsp, hull, cells, 32)
        self.assertEqual([(a, b) for a, b, _h in links], [((9, 0, 3), (10, 0, 19))])
        self.assertAlmostEqual(links[0][2], 200.0)


class JumpEdgeTest(unittest.TestCase):
    def test_a_walk_edge_up_a_ledge_becomes_a_jump_edge(self):
        # floor origin z=36 for x<100; a ledge 30 higher (origin 66) from x>=100: more than a step, less than a jump
        planes = [(0, 0, 1, 36.0), (0, 0, 1, 66.0), (1, 0, 0, 100.0)]
        clipnodes = [(0, G.CONTENTS_EMPTY, G.CONTENTS_SOLID), (1, G.CONTENTS_EMPTY, G.CONTENTS_SOLID), (2, 1, 0)]
        hull = G.Hull(planes, clipnodes, 2)
        nodes = [(0.0, 0.0, 36.0), (160.0, 0.0, 66.0)]
        adj = [[(1, G.KIND_WALK, 161)], [(0, G.KIND_WALK, 161)]]
        self.assertEqual(G.straight_kind(hull, nodes[0], nodes[1]), G.KIND_JUMP)
        self.assertEqual(G.fix_jump_edges(hull, nodes, adj), 1)
        self.assertEqual(adj[0][0][1], G.KIND_JUMP)
        self.assertEqual(adj[0][0][2], G.edge_cost(G.KIND_JUMP, math.dist(nodes[0], nodes[1])))
        self.assertEqual(adj[1][0][1], G.KIND_WALK)    # coming down is a walk off the ledge


if __name__ == "__main__":
    unittest.main()


def test_caen_axis_street_is_routed_between_the_pillars():
    """The only way west out of the Axis spawn street passes between two pillars. One diagonal edge across them
    stalls bots on the south pillar, so the shipped graph has waypoints down the middle; a regenerated file must too."""
    import pathlib
    import sys

    root = pathlib.Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root / "tools"))
    import gen_waypoints

    graph = gen_waypoints.read_wpt((root / "data/waypoints/dod_caen.wpt").read_bytes())
    nodes = graph["nodes"]
    for a, edges in enumerate(graph["adj"]):
        for b, _kind, _cost in edges:
            (x0, y0, _), (x1, y1, _) = nodes[a], nodes[b]
            if min(x0, x1) < 2584 and max(x0, x1) > 2648 and 3344 < min(y0, y1) and max(y0, y1) < 3456:
                y_at_pillar = y0 + (y1 - y0) * (2584 - x0) / (x1 - x0)
                assert 3392 <= y_at_pillar <= 3408, (a, b, nodes[a], nodes[b])
    assert gen_waypoints.shortest_path(nodes, graph["adj"], 791, 170)


def test_caen_spawn_ledge_nodes_keep_clear_of_the_drop():
    """The floor of the spawn-building ledge on dod_caen ends at x=3490, with a 72 unit drop to the street. Waypoints on
    x=3488 put the bot's centre over the edge and bots fell off it again and again; they must stay well inside."""
    import pathlib
    import sys

    root = pathlib.Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root / "tools"))
    import gen_waypoints

    graph = gen_waypoints.read_wpt((root / "data/waypoints/dod_caen.wpt").read_bytes())
    for index, (x, y, z) in enumerate(graph["nodes"]):
        if z == -4 and 3200 < y < 3600:
            assert x <= 3464, (index, (x, y, z))
    assert gen_waypoints.shortest_path(graph["nodes"], graph["adj"], 74, 449)


def test_ledge_check_flags_the_old_spawn_ledge_nodes_but_not_the_fixed_ones():
    """ledge_nodes finds waypoints with a drop right beside them; the spawn-building waypoints moved in from the edge
    must not be among them. Needs the retail map, so it is skipped without it."""
    import pathlib
    import sys

    import pytest

    root = pathlib.Path(__file__).resolve().parents[1]
    bsp_path = root / "content/dod/maps/dod_caen.bsp"
    if not bsp_path.exists():
        pytest.skip("no dod_caen.bsp")
    sys.path.insert(0, str(root / "tools"))
    import gen_waypoints

    bsp = gen_waypoints.Bsp(bsp_path.read_bytes())
    hull = gen_waypoints.Hull(bsp.planes, bsp.clipnodes, bsp.hull1_root)
    graph = gen_waypoints.read_wpt((root / "data/waypoints/dod_caen.wpt").read_bytes())
    nodes = [tuple(n) for n in graph["nodes"]]
    assert gen_waypoints.ledge_nodes(hull, [(3488.0, nodes[74][1], -4.0)]) == [0]
    assert 74 not in gen_waypoints.ledge_nodes(hull, nodes)
    assert 449 not in gen_waypoints.ledge_nodes(hull, nodes)


def test_fix_ledges_moves_caen_nodes_inward_and_keeps_routes():
    """dod_caen had 108 waypoints within 16 units of a drop over 48; --fix-ledges moved 69 of them inward each edge
    keeping the kind it had. The rest have no nearby safe spot on the same floor. Needs the retail map."""
    import pathlib
    import sys

    import pytest

    root = pathlib.Path(__file__).resolve().parents[1]
    bsp_path = root / "content/dod/maps/dod_caen.bsp"
    if not bsp_path.exists():
        pytest.skip("no dod_caen.bsp")
    sys.path.insert(0, str(root / "tools"))
    import gen_waypoints

    bsp = gen_waypoints.Bsp(bsp_path.read_bytes())
    hull = gen_waypoints.CompositeHull(gen_waypoints.Hull(bsp.planes, bsp.clipnodes, bsp.hull1_root),
                                       gen_waypoints.solid_brush_hulls(bsp, gen_waypoints.DEFAULT_SOLID))
    graph = gen_waypoints.read_wpt((root / "data/waypoints/dod_caen.wpt").read_bytes())
    nodes = [tuple(n) for n in graph["nodes"]]
    assert len(gen_waypoints.ledge_nodes(hull, nodes)) <= 39
    assert gen_waypoints.shortest_path(nodes, graph["adj"], 791, 170)


def test_caen_spawn_building_step_is_a_launch_point_for_the_ledge_jump():
    """On dod_caen the way up into the spawn building from the street was one jump link of 40 units from the foot of a
    16-unit step, which a bot launching there cannot make. The jump now starts on top of the step (a 24-unit hop)."""
    import pathlib
    import sys

    import pytest

    root = pathlib.Path(__file__).resolve().parents[1]
    if not (root / "content/dod/maps/dod_caen.bsp").exists():
        pytest.skip("no dod_caen.bsp")
    sys.path.insert(0, str(root / "tools"))
    import gen_waypoints

    graph = gen_waypoints.read_wpt((root / "data/waypoints/dod_caen.wpt").read_bytes())
    adj = graph["adj"]
    assert not any(to == 53 for to, _k, _c in adj[413])
    step = 1425
    assert graph["nodes"][step][2] - graph["nodes"][413][2] == 16
    assert (53, gen_waypoints.KIND_JUMP) in [(t, k) for t, k, _c in adj[step]]
    assert (step, gen_waypoints.KIND_WALK) in [(t, k) for t, k, _c in adj[413]]


def test_caen_south_corridor_node_sits_mid_corridor():
    """Waypoint 1421 on dod_caen stood on the south edge of a 48 unit wide corridor, right beside an alcove; bots that
    arrived there drifted into the alcove and ran into its wall (stall hops at -640,-2951). It sits mid-corridor now and
    its edges stay plain walks."""
    import pathlib
    import sys

    root = pathlib.Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root / "tools"))
    import gen_waypoints

    graph = gen_waypoints.read_wpt((root / "data/waypoints/dod_caen.wpt").read_bytes())
    x, y, z = graph["nodes"][1421]
    assert -3000 <= y <= -2976, (x, y, z)
    assert {e[0] for e in graph["adj"][1421]} == {21, 111}
    assert all(e[1] == gen_waypoints.KIND_WALK for e in graph["adj"][1421])


def test_caen_narrow_gap_between_pillars_has_a_centre_waypoint():
    """On dod_caen the walk from 791 to 1423 passes a gap between two pillars only ~44 units wide for a 32 unit hull.
    Bots heading straight from one end to the other clipped a pillar and stalled, so the gap has its own waypoint on
    its centre line and the long edge is gone."""
    import pathlib
    import sys

    root = pathlib.Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root / "tools"))
    import gen_waypoints

    graph = gen_waypoints.read_wpt((root / "data/waypoints/dod_caen.wpt").read_bytes())
    mid = 1426
    assert 3400 <= graph["nodes"][mid][1] <= 3408
    assert {e[0] for e in graph["adj"][mid]} == {791, 1423}
    assert 1423 not in {e[0] for e in graph["adj"][791]}
    assert gen_waypoints.shortest_path(graph["nodes"], graph["adj"], 791, 1423)


def test_caen_stair_node_50_has_no_direct_jump_to_the_spawn_ledge():
    """Waypoint 50 on dod_caen stands on a stair of 16-unit steps; the 40-unit diagonal jump from it to 53 never worked
    (bots failed it three times). Bots now go 50 > 413 > 1425 > 53 instead."""
    import pathlib
    import sys

    import pytest

    root = pathlib.Path(__file__).resolve().parents[1]
    if not (root / "data/waypoints/dod_caen.wpt").exists():
        pytest.skip("no dod_caen.wpt")
    sys.path.insert(0, str(root / "tools"))
    import gen_waypoints

    graph = gen_waypoints.read_wpt((root / "data/waypoints/dod_caen.wpt").read_bytes())
    assert 53 not in [to for to, _k, _c in graph["adj"][50]]
    assert gen_waypoints.shortest_path(graph["nodes"], graph["adj"], 50, 53) == [50, 413, 1425, 53]


def test_caen_stair_node_is_on_a_step_reachable_from_the_street():
    """Waypoint 50 on dod_caen stood on the second step of the spawn-building stair, 32 units above the street at that
    spot, so bots coming up from the street stopped against the riser. It now sits on the first 16-unit step."""
    import pathlib
    import sys

    import pytest

    root = pathlib.Path(__file__).resolve().parents[1]
    if not (root / "content/dod/maps/dod_caen.bsp").exists():
        pytest.skip("no dod_caen.bsp")
    sys.path.insert(0, str(root / "tools"))
    import gen_waypoints

    graph = gen_waypoints.read_wpt((root / "data/waypoints/dod_caen.wpt").read_bytes())
    nodes = graph["nodes"]
    street = [nodes[n][2] for n in (12, 19, 49)]
    assert all(z == -76 for z in street)
    assert nodes[50][2] - max(street) == 16
    assert gen_waypoints.shortest_path(nodes, graph["adj"], 50, 53) == [50, 413, 1425, 53]


def test_caen_shelf_node_1425_is_not_inside_the_riser():
    """Waypoint 1425 on dod_caen sat inside the solid corner of the riser below the spawn ledge, so a bot placed on it
    could not move or jump. It now stands on open floor of the same 28-unit shelf."""
    import pathlib
    import sys

    import pytest

    root = pathlib.Path(__file__).resolve().parents[1]
    if not (root / "content/dod/maps/dod_caen.bsp").exists():
        pytest.skip("no dod_caen.bsp")
    sys.path.insert(0, str(root / "tools"))
    import gen_waypoints

    bsp = gen_waypoints.Bsp((root / "content/dod/maps/dod_caen.bsp").read_bytes())
    hull = gen_waypoints.Hull(bsp.planes, bsp.clipnodes, bsp.hull1_root)
    graph = gen_waypoints.read_wpt((root / "data/waypoints/dod_caen.wpt").read_bytes())
    x, y, z = graph["nodes"][1425]
    assert hull.contents((x, y, z)) != gen_waypoints.CONTENTS_SOLID
    assert abs(gen_waypoints.find_ground(hull, x, y, z + 20, z - 40) - z) < 1.0
    assert gen_waypoints.shortest_path(graph["nodes"], graph["adj"], 50, 53) == [50, 413, 1425, 53]


def test_no_shipped_waypoint_is_buried_in_solid_geometry():
    """A bot standing on a node buried more than 3 units inside the standing hull's solid cannot move or jump (the
    caen 1425 wedge). Touching the surface by a unit is fine; every shipped map must have no deeper node."""
    import pathlib
    import sys

    import pytest

    root = pathlib.Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root / "tools"))
    import gen_waypoints

    checked = 0
    for wpt in sorted((root / "data/waypoints").glob("*.wpt")):
        bsp_path = root / "content/dod/maps" / (wpt.stem + ".bsp")
        if not bsp_path.exists():
            continue
        bsp = gen_waypoints.Bsp(bsp_path.read_bytes())
        hull = gen_waypoints.Hull(bsp.planes, bsp.clipnodes, bsp.hull1_root)
        nodes = gen_waypoints.read_wpt(wpt.read_bytes())["nodes"]
        solid = gen_waypoints.CONTENTS_SOLID
        buried = []
        for i, (x, y, z) in enumerate(nodes):
            if hull.contents((x, y, z)) != solid:
                continue
            free = any(
                hull.contents((x + dx * d, y + dy * d, z + dz * d)) != solid
                for d in (2, 3)
                for dx, dy, dz in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))
            )
            if not free:
                buried.append(i)
        assert not buried, f"{wpt.stem}: nodes buried in solid {buried[:10]}"
        checked += 1
    if not checked:
        pytest.skip("no maps")
