import unittest
from pathlib import Path

from timeslip_core import Refused, Timeline, history


class CoreTests(unittest.TestCase):
    def test_shipping_journal(self):
        original = (
            Path(__file__).resolve().parents[1]
            / "integrations/qwenpaw/plugin/history.py"
        )
        self.assertEqual(original.read_bytes(), Path(history.__file__).read_bytes())

    def test_branch_and_adopt(self):
        t = Timeline()
        t.commit(
            t.context().revision,
            "Keep A",
            "ok",
            files={"plan": "100"},
            memory={"cap": "100"},
        )
        bad = t.commit(
            t.context().revision,
            "Try B",
            "OMEGA-739",
            files={"plan": "60"},
            memory={"cap": "60"},
        )
        prior = t.context()
        branch = t.change(prior.revision, "fork", bad)
        self.assertNotIn("OMEGA", str(t.context()))
        self.assertIn(b"OMEGA", t.dump())
        self.assertEqual(t.context().memory, {"cap": "100"})
        with self.assertRaises(Refused):
            t.commit(prior.revision, "stale", "stale")
        t.commit(
            t.context().revision, "C", "OK", files={"plan": "150"}, memory={"cap": None}
        )
        t.change(t.context().revision, "switch", "main")
        self.assertEqual(
            t.context(),
            type(prior)(
                t.context().revision, prior.messages, prior.memory, prior.files
            ),
        )
        t.change(t.context().revision, "switch", branch)
        t.change(t.context().revision, "adopt")
        new = Timeline.restore(t.dump())
        self.assertEqual(new.context().files, {"plan": "150"})
        self.assertEqual(new.context().memory, {})
        self.assertEqual(new.attempts()[0], "main")
        self.assertNotIn("OMEGA", str(new.context()))
        with self.assertRaises(Refused):
            new.change(t.context().revision, "undo")

    def test_failed_write_does_not_commit(self):
        t = Timeline()
        old = t.dump()
        with self.assertRaises(Refused):
            t.commit(
                t.context().revision, "a", "b", files={"plan": "new", "../bad": "oops"}
            )
        self.assertEqual(t.dump(), old)

    def test_detached_view_and_first_turn(self):
        t = Timeline()
        first = t.commit(t.context().revision, "a", "b", files={"note": "ok"})
        t.context().files["note"] = "corrupt"
        self.assertEqual(t.context().files["note"], "ok")
        t.change(t.context().revision, "slip", first)
        self.assertFalse(t.context().messages or t.context().files)
        t.change(t.context().revision, "undo")
        self.assertEqual(t.context().files, {"note": "ok"})
