"""Make sure a plausible-looking answer cannot cover contaminated input."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "bench"))
from run import grade
from scenario import scenario


class Audit(unittest.TestCase):
    def setUp(self):
        self.case = scenario()
        requests = {}
        states = {}
        for phase, item in self.case.items():
            changes = {row["op"]: row.get("value") for row in item["actions"]}
            states[phase] = {"file": changes["write"], "memory": changes["remember"]}
            history = []
            if phase != "a":
                history = [
                    {"role": "user", "content": self.case["a"]["prompt"]},
                    {"role": "assistant", "content": self.case["a"]["answer"]},
                ]
            messages = history + [
                {"role": "user", "content": item["prompt"]},
                {
                    "role": "tool",
                    "content": str(states["a" if phase == "c" else phase]),
                },
            ]
            requests[phase] = [
                {"model": "two" if phase == "c" else "one", "messages": messages.copy()}
                for _ in range(5)
            ]
        self.trace = {
            "requests": requests,
            "before": states["a"],
            "abandoned": states["b"],
            "restored": states["a"],
            "updated": states["c"],
            "archive": states["b"],
            "extra": {},
        }
        self.c = requests["c"]

    def grades(self):
        return grade(self.case, self.trace)["checks"]

    def test_positive_control(self):
        self.assertNotIn("FAIL", self.grades().values())
        self.assertEqual(self.grades()["provider_cache"], "UNVERIFIED")

    def test_leak_one_request_in_tool_description(self):
        self.c[1]["tools"] = [{"description": self.case["b"]["answer"]}]
        self.assertEqual(self.grades()["no_b_reply"], "FAIL")

    def test_history_is_not_a_read(self):
        self.c[2]["messages"].insert(0, self.c[2]["messages"].pop())
        self.assertEqual(self.grades()["restored_tool_results"], "FAIL")

    def test_archive_was_overwritten(self):
        self.trace["archive"] = self.trace["updated"]
        self.assertEqual(self.grades()["independent_write"], "FAIL")
