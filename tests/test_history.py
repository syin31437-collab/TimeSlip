import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "integrations/qwenpaw"))
from plugin import history as h


class History(unittest.TestCase):
    def setUp(self):
        self.s = h.new()
        self.s["on"] = True
        h.add(self.s, "keep A", "OK", {"plan.txt": "100"}, {"budget": "100"})
        h.add(self.s, "try B", "OK", {"plan.txt": "60"}, {"budget": "60"})
        self.point = h.path(self.s)[-1]["id"]

    def test_fork_adopt_restart(self):
        h.change(self.s, "fork", self.point)
        self.assertEqual(h.view(self.s)["memory"]["budget"], "100")
        h.add(self.s, "B prime", "OK", {"plan.txt": "150"}, {"budget": "150"})
        h.change(self.s, "adopt", "")
        restored = json.loads(h.serialize(self.s))
        self.assertEqual(h.files_of(h.path(restored)), {"plan.txt": "150"})
        old = next(k for k in restored["branches"] if k != "main")
        h.change(restored, "switch", old)
        self.assertEqual(h.files_of(h.path(restored)), {"plan.txt": "60"})

    def test_rewind_undo(self):
        h.change(self.s, "slip", self.point)
        self.assertEqual([r["q"] for r in h.path(self.s)], ["keep A"])
        h.change(self.s, "undo", "")
        self.assertEqual(h.path(self.s)[-1]["q"], "try B")

    def test_stale_target_and_path(self):
        h.change(self.s, "fork", self.point)
        with self.assertRaises(h.Refused):
            h.change(self.s, "slip", self.point)
        with self.assertRaises(h.Refused):
            h.write({}, "../outside.txt", "x")
