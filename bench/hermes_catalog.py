"""Repeat the Hermes scenario with the catalog adapter and a recording transport."""

import argparse
import json as codec
import os
import re
import secrets
import sys
from pathlib import Path
from types import SimpleNamespace
from urllib.request import ProxyHandler, Request, build_opener

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "integrations/hermes"))
import hermes_host
from catalog.timeslip.conversation import Conversation
from live import capture, fixture, grade, hermes


class Transport:
    """Keep the real key on the existing loopback gateway, outside the plugin."""

    def __init__(self, base):
        if not re.fullmatch(r"http://127\.0\.0\.1:\d+/v1", base):
            raise ValueError("Expected the loopback recorder")
        self.url = base + "/chat/completions"

    def request(self, method, url, *, headers, json, timeout):
        if (
            method != "POST"
            or url != "https://api.deepseek.com/v1/chat/completions"
            or headers != {"Authorization": "Bearer synthetic-local"}
        ):
            raise ValueError("Unexpected destination or credential")
        req = Request(
            self.url,
            data=codec.dumps(json).encode(),
            headers={"Content-Type": "application/json"},
        )
        with build_opener(ProxyHandler({})).open(req, timeout=timeout) as response:
            result = codec.load(response)
            return SimpleNamespace(status=response.status, json=lambda: result)


class Candidate:
    def __init__(self, work, url):
        self.endpoint = url
        services = SimpleNamespace(
            data_dir=Path(work),
            state={},
            host_settings={},
            policy=SimpleNamespace(
                check_read=lambda _: None, check_write=lambda _: None
            ),
            secrets={"DEEPSEEK_API_KEY": "synthetic-local"},
            http=Transport(url),
        )
        self.chat = Conversation(services, "test")
        self.index = self.chat.archive.path
        self.inspect = self.chat.inspect
        self.command = self.chat.respond

    def turn(self, prompt, key, *, endpoint, interval, peek=False):
        if endpoint != self.endpoint or key != "synthetic-local":
            raise ValueError("Expected test services")
        return self.chat.turn(prompt, interval=interval, peek=peek)


def main(key=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="Paid DeepSeek requests")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.live:
        nonce = secrets.token_hex(5).upper()
        with capture(key or os.environ["DEEPSEEK_API_KEY"], nonce) as (url, calls):
            trace = hermes(fixture("hermes", nonce), url, None, adapter=Candidate)
            report = grade("hermes", nonce, trace, calls)
    else:
        report = hermes_host.run(None, adapter=Candidate)
    names = {
        "native_search_returned_prefix": "branch_search_returned_prefix",
        "b_fts_hidden": "b_literal_search_hidden",
        "review_join": "synchronous_review_cadence",
    }
    checks = report["checks"]
    report["checks"] = {names.get(k, k): v for k, v in checks.items()}
    report["adapter"] = (
        "catalog / plugin-owned review and search / instrumented services"
    )
    args.output.write_text(codec.dumps({"hermes_catalog": report}, indent=2) + "\n")
    print(report.get("counts", report.get("calls")), report["checks"])
    return int("FAIL" in checks.values())


if __name__ == "__main__":
    raise SystemExit(main())
