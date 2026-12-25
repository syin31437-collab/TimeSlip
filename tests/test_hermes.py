"""Fast storage tests. The separate Bench boots a real Hermes installation."""

import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "integrations/hermes"))
from timeslip import Timeline


class TestStore(Timeline):
    on_generate = None

    def worker(self, work, request):
        if self.on_generate:
            self.on_generate()
        home = work / ".hermes"
        # Fake host writes in a disposable child. The parent snapshots only
        # the allowlist and never commits the peek worker's files.
        (home / "state.db").write_text(request["prompt"])
        (home / "managed.json").write_text(json.dumps({"v": request["prompt"]}))
        (home / ".env").write_text("should never travel")
        return {"answer": request["prompt"], "review": False}


class HermesStore(unittest.TestCase):
    def setUp(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.tmp = root.name
        self.t = TestStore(self.tmp, "chat1", self.tmp)

    def test_rejects_stale_writer(self):
        t = self.t
        t.turn("A", "dummy")
        t.turn("B", "dummy")
        t.on_generate = lambda: t.command("/slip fork 2")
        with self.assertRaisesRegex(RuntimeError, "Stale"):
            t.turn("late", "dummy")
        self.assertEqual(t.command("/slip read v"), "A")
        self.assertEqual(len(list(t.root.glob("*.zip"))), 2)

    def test_peek_cannot_persist_and_chats_are_separate(self):
        t = self.t
        n = t.turn("A", "dummy")["node"]
        with zipfile.ZipFile(t.archive(n)) as z:
            self.assertEqual(set(z.namelist()), {"managed.json", "state.db"})
        old = t.index.read_bytes()
        t.turn("leak", "dummy", peek=True)
        self.assertEqual(old, t.index.read_bytes())
        self.assertEqual(t.command("/slip read v"), "A")
        self.assertFalse(TestStore(self.tmp, "chat2", self.tmp).inspect()["files"])
        with self.assertRaises(ValueError):
            TestStore(self.tmp, "../chat1", self.tmp)

    def test_first_turn_fork_adopt_and_return(self):
        t = self.t
        t.turn("early", "dummy")
        t.command("/slip fork 1")
        self.assertFalse(t.inspect()["files"])
        t.turn("new", "dummy")
        t.command("/slip adopt")
        reopened = TestStore(self.tmp, "chat1", self.tmp)
        self.assertEqual(reopened.command("/slip read v"), "new")
        reopened.command("/slip back")
        self.assertEqual(reopened.command("/slip read v"), "early")

    @patch("timeslip.i18n.host_language", return_value="zh-CN")
    def test_language_survives_restart_and_fork_without_editing_data(self, host):
        t = self.t
        t.turn("采用", "dummy")
        before = t.index.read_bytes()
        self.assertIn("当前", t.command("/slip help"))
        self.assertIn("English", t.command("/slip lang en"))
        with self.assertRaises(ValueError):
            t.command("/slip lang fr")
        self.assertEqual(t.index.read_bytes(), before)
        self.assertEqual(t.command("/slip read v"), "采用")
        self.assertIn(
            "List completed turns",
            TestStore(self.tmp, "other", self.tmp).command("/slip help"),
        )
        t.command("/slip fork 1")
        self.assertEqual(t.command("/slip list"), "No protected turns")
        self.assertIn("跟随 Hermes", t.command("/slip lang auto"))
        self.assertIn("受保护", t.command("/slip list"))
        host.return_value = "de"
        self.assertEqual(t.command("/slip list"), "No protected turns")
        t.command("/slip back")
        self.assertEqual(t.command("/slip read v"), "采用")
        self.assertNotIn("language", t.command("/slip state"))

    def test_deny_misdirected_credential(self):
        for host in ("http://127.0.0.1:5000/v1", "https://other.invalid/v1"):
            with self.assertRaises(ValueError):
                self.t.turn("x", "private", endpoint=host)
