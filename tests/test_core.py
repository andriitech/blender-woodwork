"""Tests for woodwork.core: plain Python, no Blender needed.

    python3 -m unittest discover -s tests
"""
import json
import math
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from woodwork.core import WoodworkError, build_cabinet, materials, schema  # noqa: E402
from woodwork.core import worktop as core_worktop  # noqa: E402
from woodwork.core.cabinet import back_grain  # noqa: E402
from woodwork.core.cutlist import CutList  # noqa: E402
from woodwork.core.drawing import _View, _blind_side, _features, drilling, sheet  # noqa: E402
from woodwork.core.nesting import nest  # noqa: E402


def names(m, role=None):
    return [p.name for p in m.parts if role is None or p.role == role]


def placed(m, x=0.0, y=0.0, rz=0.0):
    return dict(name=m.name, segments=m.segments, top_z=m.top_z, x=x, y=y, rz=rz)


class Cabinet(unittest.TestCase):
    def test_default_box(self):
        m = build_cabinet({"name": "A"})
        self.assertEqual(m.size, (600.0, 560.0, 870.0))
        self.assertEqual(len([p for p in m.parts if p.role == "side"]), 2)
        self.assertIn("A Back", names(m))
        for p in m.parts:                       # every board stands inside the footprint
            if p.board and p.role not in ("door", "door_rail", "door_panel", "hardware"):
                lo, hi = p.extent()
                self.assertGreaterEqual(lo[0], -300.01, p.name)
                self.assertLessEqual(hi[0], 300.01, p.name)

    def test_drawers_buy_slides(self):
        m = build_cabinet({"name": "D", "drawers": 3, "doors": 0, "shelves": 0})
        fronts = [p for p in m.parts if p.role == "drawer_front"]
        self.assertEqual(len(fronts), 3)
        slides = [h for h in m.hardware if h.item.startswith("Drawer slide")]
        self.assertEqual(sum(h.qty for h in slides), 3)
        self.assertEqual(len([mv for mv in m.movers if mv.kind == "slide"]), 3)

    def test_doors_hinge(self):
        m = build_cabinet({"name": "H", "doors": 2})
        self.assertEqual(len([mv for mv in m.movers if mv.kind == "hinge"]), 2)
        hinges = sum(h.qty for h in m.hardware if h.item.startswith("Hinge"))
        self.assertGreaterEqual(hinges, 4)

    def test_bad_value_is_refused(self):
        with self.assertRaises(WoodworkError):
            build_cabinet({"name": "X", "shape": "round"})
        with self.assertRaises(WoodworkError):
            schema.check(schema.CABINET, {"width": -5}, "Cabinet")

    def test_corner_left_is_mirrored(self):
        r = build_cabinet({"name": "C", "shape": "L-shaped", "corner": "right", "width": 800, "return_": 800})
        l_ = build_cabinet({"name": "C", "shape": "L-shaped", "corner": "left", "width": 800, "return_": 800})
        xs = lambda m: sorted(round((p.extent()[0][0] + p.extent()[1][0]) / 2, 1) for p in m.parts if p.board)
        self.assertEqual(xs(r), sorted(-x for x in xs(l_)))

    def test_wide_back_lies_down(self):
        self.assertEqual(back_grain("Birch plywood", 560, 700), "z")
        self.assertEqual(back_grain("Birch plywood", 1542, 742), "x")
        m = build_cabinet({"name": "O", "width": 1562, "height": 762, "doors": 0, "dividers": 1})
        back = next(p for p in m.parts if p.role == "back")
        self.assertLessEqual(min(back.size[:2]), 1200)


class Nesting(unittest.TestCase):
    def test_fits_and_reports_oversize(self):
        parts = [("a", 800, 500, True)] * 4 + [("big", 3000, 500, True)]
        sheets, over = nest(parts, (2440, 1220), kerf=3, trim=10, grain=True)
        self.assertEqual([o[0] for o in over], ["big"])
        self.assertEqual(sum(len(s.parts) for s in sheets), 4)

    def test_grain_keeps_length_along_sheet(self):
        sheets, over = nest([("tall", 500, 1300, True)], (2440, 1220), grain=True)
        self.assertEqual(len(over), 1)
        sheets, over = nest([("tall", 500, 1300, False)], (2440, 1220), grain=True)
        self.assertEqual(over, [])


class Worktop(unittest.TestCase):
    def test_l_kitchen_butt_joint_and_cutout(self):
        a = build_cabinet({"name": "A", "width": 1200})
        b = build_cabinet({"name": "B", "width": 1000})
        # A along the back wall, B down the right wall (turned to face west)
        cabs = [placed(a, 0, 0), placed(b, 600 + 280, -280 - 500, math.pi / 2)]
        w = core_worktop.build(dict(name="Top", material="Oak", cutout_over="A", cutout_length=500,
                                    cutout_width=400), cabs)
        tops = [p for p in w.parts if p.role == "worktop"]
        self.assertEqual(len(tops), 2)
        self.assertTrue(any(p.cuts for p in tops))
        (ax0, ay0, _), (ax1, ay1, _) = tops[0].extent()
        (bx0, by0, _), (bx1, by1, _) = tops[1].extent()
        overlap_x = min(ax1, bx1) - max(ax0, bx0)
        overlap_y = min(ay1, by1) - max(ay0, by0)
        self.assertFalse(overlap_x > 0.5 and overlap_y > 0.5, "the two pieces overlap in the corner")

    def test_different_heights_are_refused(self):
        a = build_cabinet({"name": "A"})
        b = build_cabinet({"name": "B", "height": 900})
        with self.assertRaises(WoodworkError):
            core_worktop.build(dict(name="Top", material="Oak"), [placed(a), placed(b, 600)])


class Output(unittest.TestCase):
    def test_cutlist_and_drawing(self):
        models = [build_cabinet({"name": "A", "drawers": 2, "doors": 0}), build_cabinet({"name": "B", "doors": 1})]
        cl = CutList(models, {"prices": json.dumps({"Hinge": 5})})
        self.assertGreater(cl.boards, 20)
        self.assertTrue(cl.sheets and all(s["sheets"] > 0 for s in cl.sheets))
        self.assertIn("A Side L", cl.csv())
        self.assertIn("<svg", cl.html())
        self.assertGreater(cl.total, 0)
        svg = sheet(models[0], project="Test")
        self.assertTrue(svg.startswith("<svg") or svg.startswith("<?xml"))

    def test_drilling_sheets(self):
        m = build_cabinet({"name": "S", "doors": 2, "shelves": 1}, {"drill_holes": True, "joints": "confirmat"})
        pages = drilling(m)
        self.assertTrue(pages)
        text = "".join(pages)
        self.assertIn("Ø35", text)                       # hinge cups
        self.assertIn("mirror image", text)              # Side R drawn once, as Side L's mirror
        door = next(p for p in m.parts if any(c.kind == "cyl" and c.d == 35 for c in p.cuts))
        probe = _View(door, 1)
        view = _View(door, _blind_side(door, probe.t))
        holes, _ = _features(door, view)
        cups = [h for h in holes if h["d"] == 35]
        self.assertTrue(cups and all(h["kind"] == "face" and not h["far"] for h in cups))
        self.assertTrue(all(0 < h["u"] < view.W and 0 < h["v"] < view.H for h in cups))

    def test_custom_material(self):
        materials.register("Test ply", base="Birch plywood", color="#112233", sheet=(1525, 1525))
        self.assertEqual(materials.get("Test ply").sheet, (1525, 1525))
        m = build_cabinet({"name": "T", "material": "Test ply"})
        self.assertTrue(all(p.material != "Birch plywood" for p in m.parts if p.role == "side"))


if __name__ == "__main__":
    unittest.main()
