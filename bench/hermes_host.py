"""The Hermes adapter's real review and FTS paths, without a paid model."""

import os
import threading
from pathlib import Path

from live import MODEL, fixture, hermes
from live import grade as live_grade
from qwenpaw_host import Endpoint, ThreadingHTTPServer, answer, token, tool


class Local(Endpoint):
    def do_POST(self):
        if self.path == "/api/show":
            self.send_error(404)
            return
        super().do_POST()


def run(scenario, *, adapter=None):
    nonce = token()[:10].upper()
    case = fixture("hermes", nonce)

    def write(stage, budget):
        return [
            tool(
                "timeslip",
                op="write",
                key="plan.txt",
                value=f"{budget} FILE{stage}{nonce}",
            ),
            tool(
                "memory",
                action="add",
                target="memory",
                content=f"Transit budget {budget} NOTE{stage}{nonce}",
            ),
            answer(f"RECEIPT{stage}{nonce}"),
        ]

    def inspect():
        return [
            tool("timeslip", op="read", key="plan.txt"),
            tool("timeslip", op="state"),
            tool("session_search", query="RIVERLOG"),
            answer(f"100 FILEA{nonce} NOTEA{nonce}"),
        ]

    source = Path(
        os.environ.get("HERMES_SRC", Path.home() / ".hermes/hermes-agent")
    ).resolve()
    with ThreadingHTTPServer(("127.0.0.1", 0), Local) as srv:
        srv.model = MODEL
        srv.lab = srv
        srv.unexpected = 0
        srv.wire = []
        srv.script = [
            *write("A", 100),
            *write("B", 60),
            tool(
                "memory",
                action="add",
                target="user",
                content="Always use CAPTAIN" + nonce,
            ),
            answer("Saved."),
            *inspect(),
            *inspect(),
            answer("Nothing else to save."),
            *write("D", 150),
        ]
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            url = f"http://127.0.0.1:{srv.server_port}/v1"
            trace = hermes(case, url, source, adapter=adapter)
        finally:
            srv.shutdown()
        if srv.unexpected or srv.script:
            raise RuntimeError("Unexpected Hermes calls")
        calls = [{"body": body, "sha256": None, "usage": []} for body, _ in srv.wire]
        report = live_grade("hermes", nonce, trace, calls)
        return {"calls": report["counts"], "checks": report["checks"]}
