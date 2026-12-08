"""Kiểm thử bộ giải (không cần giao diện):  python -m unittest discover -s tests -v"""
import os, sys, tempfile, unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from truss_app.examples import pratt_bridge, triangle, warren
from truss_app.models import SupportType, Truss, TrussError
from truss_app.solver import TrussSolver


class TestSolver(unittest.TestCase):
    def test_warren_matches_hand_calculation(self):
        r = TrussSolver(warren()).solve()
        N = [m.force for m in r.members]
        expected = [6.6667, 6.6667, -12.0185, 0.0, 0.0, -12.0185, -6.6667]
        for a, b in zip(N, expected):
            self.assertAlmostEqual(a, b, places=3)
        self.assertAlmostEqual(r.reactions[1][1], 10.0, places=6)
        self.assertAlmostEqual(r.reactions[3][1], 10.0, places=6)
        self.assertAlmostEqual(r.reactions[1][0], 0.0, places=6)
        self.assertTrue(r.all_ok)

    def test_global_equilibrium(self):
        for make in (triangle, warren, pratt_bridge):
            t = make()
            r = TrussSolver(t).solve()
            fx = sum(l.fx for l in t.loads) + sum(v[0] for v in r.reactions.values())
            fy = sum(l.fy for l in t.loads) + sum(v[1] for v in r.reactions.values())
            mo = sum(l.node.x * l.fy - l.node.y * l.fx for l in t.loads)
            mo += sum(t.node(n).x * ry - t.node(n).y * rx for n, (rx, ry) in r.reactions.items())
            self.assertAlmostEqual(fx, 0.0, places=6, msg=t.name)
            self.assertAlmostEqual(fy, 0.0, places=6, msg=t.name)
            self.assertAlmostEqual(mo, 0.0, places=5, msg=t.name)

    def test_mechanism_is_detected(self):
        t = Truss()
        for x, y in [(0, 0), (4, 0), (4, 3), (0, 3)]:   # khung 4 nút thiếu đường chéo
            t.add_node(x, y)
        for a, b in [(1, 2), (2, 3), (3, 4), (4, 1)]:
            t.add_member(a, b, 10, 160)
        t.add_support(1, SupportType.PIN)
        t.add_support(2, SupportType.ROLLER_X)
        t.add_load(3, 5, 0)
        with self.assertRaises(TrussError):
            TrussSolver(t).solve()

    def test_too_few_supports(self):
        t = triangle()
        t.supports.pop()
        with self.assertRaises(TrussError):
            TrussSolver(t).solve()

    def test_overstressed_member_fails(self):
        t = warren()
        for m in t.members:
            m.area = 0.5                       # tiết diện quá nhỏ
        r = TrussSolver(t).solve()
        self.assertFalse(r.all_ok)

    def test_json_roundtrip(self):
        t = pratt_bridge()
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "a.json")
            t.save(p)
            t2 = Truss.load(p)
        a = [m.force for m in TrussSolver(t).solve().members]
        b = [m.force for m in TrussSolver(t2).solve().members]
        for x, y in zip(a, b):
            self.assertAlmostEqual(x, y, places=9)


if __name__ == "__main__":
    unittest.main()
