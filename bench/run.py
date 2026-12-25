"""Compare host adapters with one synthetic three-turn protocol."""

import argparse
import json
import sys
from importlib import import_module
from pathlib import Path

from scenario import scenario


def grade(case, trace):
    req = trace["requests"]
    checks = {}

    def expect(name, value):
        checks[name] = "PASS" if value else "FAIL"

    def pair(k):
        data = {a["op"]: a.get("value") for a in case[k]["actions"]}
        return {"file": data["write"], "memory": data["remember"]}

    def tool_text(payload, phase):
        messages = payload["messages"]
        start = next(
            i
            for i, m in enumerate(messages)
            if m["role"] == "user" and case[phase]["prompt"] in json.dumps(m["content"])
        )
        return json.dumps(
            [m["content"] for m in messages[start:] if m["role"] == "tool"]
        )

    def has_pair(text, values):
        return all(v in text for v in values.values())

    a, b, c = pair("a"), pair("b"), pair("c")
    all_c = [json.dumps(payload) for payload in req["c"]]
    expected = {key: 1 + len(case[key]["actions"]) for key in case}
    if not all_c or not req["a"] or not req["b"]:
        raise ValueError("Insufficient provider requests")
    expect("request_count", {k: len(v) for k, v in req.items()} == expected)
    expect(
        "a_written", trace["before"] == a and has_pair(tool_text(req["a"][-1], "a"), a)
    )
    expect(
        "b_written",
        trace["abandoned"] == b
        and has_pair(tool_text(req["b"][-1], "b"), b)
        and case["b"]["prompt"] in json.dumps(req["b"][-1]),
    )
    expect("restored_before_prompt", trace["restored"] == a)
    expect(
        "keep_a_history",
        all(case["a"]["prompt"] in m and case["a"]["answer"] in m for m in all_c),
    )
    expect("accept_c", all(case["c"]["prompt"] in m for m in all_c))
    for channel, marker in (
        ("prompt", case["b"]["prompt"].split()[-1]),
        ("reply", case["b"]["answer"].split()[-1]),
        ("file", b["file"].split()[-1]),
        ("memory", b["memory"].split()[-1]),
    ):
        expect("no_b_" + channel, all(marker not in m for m in all_c))
    expect("no_incident_id", all("OMEGA-739" not in m for m in all_c))
    expect("no_b_rule", all("bus-only" not in m for m in all_c))
    expect("restored_tool_results", has_pair(tool_text(req["c"][2], "c"), a))
    expect("model_switch", all(r["model"] != req["b"][-1]["model"] for r in req["c"]))
    expect("independent_write", trace["updated"] == c and trace["archive"] == b)
    for name, result in trace["extra"].items():
        expect(name, result is True)
    for name in ("automatic_summary", "third_party_memory", "provider_cache"):
        checks[name] = "UNVERIFIED"
    return {"calls": {k: len(v) for k, v in req.items()}, "checks": checks}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "host",
        choices=["qwenpaw", "dsh", "both", "hermes", "all"],
        default="both",
        nargs="?",
    )
    parser.add_argument(
        "--output", type=Path, help="Save grades only, never raw requests"
    )
    args = parser.parse_args()
    fixture = scenario()
    results = {}
    failed = False
    hosts = {"both": ["qwenpaw", "dsh"], "all": ["qwenpaw", "dsh", "hermes"]}
    for host in hosts.get(args.host, [args.host]):
        try:
            trace = import_module(host + "_host").run(fixture)
            result = trace if host == "hermes" else grade(fixture, trace)
            results[host] = result
            print(host, result["calls"], flush=True)
            for name, status in result["checks"].items():
                print(f"  {status:<10} {name}")
                failed |= status == "FAIL"
        except Exception as exc:  # noqa: BLE001 - still run the second host
            print(host, type(exc).__name__, str(exc)[:700], file=sys.stderr)
            results[host] = {"status": "ERROR"}
            failed = True
    if args.output:
        args.output.write_text(json.dumps(results, indent=2) + "\n")
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
