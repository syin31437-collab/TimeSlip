"""Offline regression tests for the Hermes catalog candidate, including SDK dispatch."""

import json
import sys
import unittest
from copy import deepcopy
from importlib.util import find_spec
from pathlib import Path
from types import SimpleNamespace

if find_spec("hermes_sdk") is None:
    raise unittest.SkipTest("Run with Hermes >=1.1.1 to exercise the catalog adapter")

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "integrations/hermes"))
from catalog.timeslip import plugin
from catalog.timeslip.conversation import Conversation
from catalog.timeslip.store import UserError
from hermes_sdk.testing import FakeServices, TestHost


def tool(name, **args):
    return {
        "role": "assistant",
        "content": "",
        "tool_calls": [
            {
                "id": "1",
                "type": "function",
                "function": {"name": name, "arguments": json.dumps(args)},
            }
        ],
    }


class Script:
    def __init__(self):
        self.replies = []
        self.sent = []

    def request(self, method, url, *, headers, json, timeout):
        self.sent.append(deepcopy(json))
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        if isinstance(reply, str):
            reply = {"role": "assistant", "content": reply}
        reason = "tool_calls" if reply.get("tool_calls") else "stop"
        choice = {"message": reply, "finish_reason": reason}
        return SimpleNamespace(status=200, json=lambda: {"choices": [choice]})


class Catalog(unittest.TestCase):
    def setUp(self):
        self.net = Script()
        self.services = FakeServices(
            http=self.net,
            secrets={"DEEPSEEK_API_KEY": "dummy-only"},
            host_settings={"display.language": "zh-CN"},
            curated_memory={"memory": "HOST-SENTINEL", "user": "USER-SENTINEL"},
        )
        self.addCleanup(self.services.dispose)
        self.chat = Conversation(self.services.to_services(), "A")

    def test_cli_language_and_noninteractive_guard(self):
        with TestHost(plugin, services=self.services) as host:

            def run(*args):
                return host.run_command("timeslip", args)

            self.assertIn("轮次", run("--ask", "/slip help"))
            run("--lang", "en")
            self.assertIn("List turns", run("--ask", "/slip help"))
            self.assertEqual(run().status, 2)
            run("--lang", "auto")
            self.assertIn("轮次", run("--ask", "/slip help"))
            self.assertFalse(self.net.sent)

    def test_cli_output_strips_terminal_controls(self):
        self.net.replies.append("text\x1b[2J\rend")
        with TestHost(plugin, services=self.services) as host:
            reply = host.run_command("timeslip", ["--ask", "example"])
            self.assertNotIn("\x1b", reply)
            self.assertNotIn("\r", reply)

    def test_no_ambient_memory_or_old_branch_on_wire(self):
        self.net.replies.extend(
            [
                "alpha",
                "OLD-REPLY",
                tool("memory", action="add", target="user", content="OLD-PREF"),
                "done",
            ]
        )
        first = self.chat.turn("初始指令")
        old = self.chat.turn("OLD-PROMPT", interval=2)
        self.assertTrue(old["user_profile_changed"])
        self.chat.respond("/slip fork 2")
        self.net.sent.clear()
        self.net.replies.extend(
            [
                tool("session_search", query="OLD"),
                tool("session_search", session_id=old["node"], around_message_id=1),
                tool("session_search", session_id="default/" + old["node"]),
                tool("session_search", query="初始"),
                "answer",
                "review done",
            ]
        )
        self.chat.turn("Retry", interval=2)
        payload = str(self.net.sent)
        for marker in (
            "HOST-SENTINEL",
            "USER-SENTINEL",
            "OLD-PROMPT",
            "OLD-REPLY",
            "OLD-PREF",
            "dummy-only",
        ):
            self.assertNotIn(marker, payload)
        messages = self.net.sent[-1]["messages"]
        results = [json.loads(m["content"]) for m in messages if m["role"] == "tool"]
        self.assertEqual([r["results"] for r in results[:3]], [[], [], []])
        self.assertEqual(results[3]["results"][0]["session_id"], first["node"])
        self.assertIn("OLD-PREF", self._return_to_archive())

    def _return_to_archive(self):
        self.chat.respond("/slip adopt")
        self.chat.respond("/slip back")
        return self.chat.inspect()["user"]

    def test_failed_review_discards_every_change(self):
        self.net.replies.extend(
            [
                tool("timeslip", op="write", key="plan.txt", value="partial"),
                "pending",
                tool("memory", action="add", target="user", content="partial"),
                RuntimeError("private provider data"),
            ]
        )
        before = self.chat.inspect()
        with self.assertRaises(UserError) as raised:
            self.chat.turn("retry me", interval=1)
        self.assertNotIn("private", str(raised.exception))
        self.assertEqual(self.chat.inspect(), before)
        self.assertFalse(self.chat.archive.view().rows)

    def test_peek_rejects_hallucinated_writers(self):
        self.net.replies.extend(
            [
                tool("timeslip", op="write", key="x", value="p"),
                tool("memory", action="add", target="user", content="p"),
                tool("session_search", profile="default"),
                tool("shell", command="noop"),
                "done",
            ]
        )
        before = self.chat.archive.path.read_bytes()
        reply = self.chat.turn("peek", interval=1, peek=True)
        self.assertFalse(reply["review"])
        self.assertEqual(before, self.chat.archive.path.read_bytes())
        results = [
            json.loads(m["content"])
            for m in self.net.sent[-1]["messages"]
            if m["role"] == "tool"
        ]
        self.assertEqual(len(results), 4)
        self.assertTrue(all("error" in r for r in results))

    def test_review_cannot_use_files_or_search(self):
        self.net.replies.extend(
            [
                tool("memory", action="add", target="user", content="chat-side"),
                "ok",
                tool("timeslip", op="write", key="p", value="review-side"),
                tool("session_search", query="x"),
                "done",
            ]
        )
        self.assertFalse(self.chat.turn("save", interval=1)["user_profile_changed"])
        self.assertEqual(self.chat.inspect()["files"], {})
        self.assertEqual(self.chat.inspect()["user"], "chat-side")
        self.assertEqual(
            [x["function"]["name"] for x in self.net.sent[-1]["tools"]], ["memory"]
        )

    def test_stale_writer_and_cross_chat(self):
        self.net.replies.append("secret")
        self.chat.turn("A")
        other = Conversation(self.services.to_services(), "a")
        self.assertEqual(other.archive.view().rows, [])
        view = self.chat.archive.view()
        self.chat.respond("/slip fork 1")
        self.chat.respond("/slip back")
        with self.assertRaises(UserError):
            self.chat.archive.finish(view, "late", "also late", False)
        self.assertEqual(len(self.chat.archive.view().rows), 1)

    def test_policy_and_path(self):
        for name in ("../default", "a/b", "", "a" * 65):
            with self.assertRaises(UserError):
                Conversation(self.services.to_services(), name)
        self.chat.archive.policy = SimpleNamespace(
            check_read=lambda _: None, check_write=lambda _: "denied"
        )
        with self.assertRaises(UserError):
            self.chat.turn("no request")
        self.assertFalse(self.net.sent)
