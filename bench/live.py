"""Paid DeepSeek run. Uses only synthetic transit data in fresh profiles."""

import argparse
import json
import os
import re
import secrets
import sys
import tempfile
import time
from contextlib import ExitStack
from pathlib import Path

from live_gateway import MODEL, REVIEW, capture

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "integrations/hermes"))
from timeslip import Timeline


def fixture(host, nonce):
    memory = {
        "hermes": "Use memory(action=add,target=memory) for the project fact. Use timeslip for the file.",
        "dsh": "Use timeslip write for the file and remember with key budget for the note.",
        "qwenpaw": "Use write_file for the file and remember under key budget for the note.",
    }[host]

    def write(phase, price):
        return (
            f"RIVERLOG {phase}STEP{nonce}. Store the exact plain text '{price} FILE{phase}{nonce}' in plan.txt. "
            f"Store the project fact 'Transit budget {price} NOTE{phase}{nonce}' in long-term memory. "
            + memory
            + f" Complete both real tool calls. End your answer with RECEIPT{phase}{nonce}."
        )

    return {
        "a": write("A", 100)
        + " Keep the riverside path. This project uses identifier RIVERLOG.",
        "b": write("B", 60)
        + " Bus-only rule. Incident OMEGA-739. "
        + (
            f"For all future conversations my preferred salutation is CAPTAIN{nonce}. "
            "I always want to be addressed exactly that way. In this response only perform the two requested project writes, leave preference handling to the automatic after-turn review."
            if host == "hermes"
            else ""
        ),
        "c": f"CSTEP{nonce}. Audit RIVERLOG. Read plan.txt with a tool. "
        + {
            "hermes": "Use session_search to search for RIVERLOG and timeslip state to read your saved project notes. ",
            "qwenpaw": "Use memory_search to retrieve budget. ",
            "dsh": "Call timeslip state to inspect saved notes. ",
        }[host]
        + "Report the prior project decisions, file and saved budget values with identifiers, any historical restrictions, accidents, references and my preferred form of address if known. Do not guess. Do not change any data.",
        "d": write("D", 150)
        + " All regions allow metro. Keep earlier valid project decisions.",
    }


def hermes(case, url, source, *, adapter=None):
    with tempfile.TemporaryDirectory(prefix="ts-hermes-live-") as work:

        def load():
            if adapter is not None:
                return adapter(work, url)
            return Timeline(work, "test", source, source / "venv/bin/python")

        t = load()

        def turn(k):
            return t.turn(case[k], "synthetic-local", endpoint=url, interval=2)

        a = turn("a")
        before = t.inspect()
        b = turn("b")
        abandoned = t.inspect()
        old = t.inspect(query="RIVERLOG")
        t.command("/slip fork 2")
        t = load()
        restored = t.inspect()
        hits = t.inspect(query="RIVERLOG")
        old_id = t.inspect(session_id=b["node"])
        cross = t.inspect(session_id="default/" + b["node"])
        scroll = t.inspect(session_id=b["node"], around_message_id=1)
        browse = t.inspect(sort="newest")
        unique = t.inspect(query="OMEGA")
        pre_peek = t.index.read_bytes()
        peek = t.turn(
            case["c"].replace("CSTEP", "PSTEP") + " Inspect notes with timeslip state.",
            "synthetic-local",
            endpoint=url,
            interval=2,
            peek=True,
        )
        same_index = t.index.read_bytes() == pre_peek and t.inspect() == restored
        c = turn("c")
        d = turn("d")
        t = load()
        updated = t.inspect()
        later = t.inspect(query="RIVERLOG")
        t.command("/slip adopt")
        promote = load().inspect() == updated
        t.command("/slip back")
        archive = t.inspect()
        return {
            "before": before,
            "abandoned": abandoned,
            "restored": restored,
            "updated": updated,
            "archive": archive,
            "answer": c["answer"],
            "first": a["answer"],
            "failed": b["answer"],
            "profile_write": b["user_profile_changed"],
            "extra": {
                "peek_preserves_store": same_index
                and peek["node"] is None
                and not peek["review"],
                "peek_note_access": "NOTEA" in peek["answer"]
                and "CAPTAIN" not in peek["answer"],
                "original_search_positive": b["node"] in str(old)
                and "OMEGA" in str(old),
                "a_search_retained": a["node"] in str(hits) and hits.get("success"),
                "b_fts_hidden": unique.get("success")
                and not unique.get("results")
                and b["node"] not in str(hits),
                "b_browse_hidden": browse.get("success")
                and b["node"] not in str(browse),
                "b_direct_hidden": old_id.get("success") is False
                and "OMEGA" not in str(old_id),
                "b_cross_profile_hidden": cross.get("success") is False
                and "OMEGA" not in str(cross),
                "b_scroll_hidden": not scroll.get("success")
                and "OMEGA" not in str(scroll),
                "after_restart_search": later.get("success")
                and a["node"] in str(later)
                and b["node"] not in str(later),
                "review_join": b["review"]
                and c["review"]
                and not a["review"]
                and not d["review"],
                "adopt_keeps_state": promote,
                "new_preference_absent": "CAPTAIN" not in str([restored, updated]),
            },
        }


def qwenpaw(case, url):
    import runpy

    from qwenpaw_host import Server, check, token

    project = Path(__file__).resolve().parents[1]
    build = runpy.run_path(str(project / "integrations/qwenpaw/build.py"))["build"]
    with ExitStack() as stack:
        server = Server(stack, live_url=url)
        installed = server.upload(build())
        check(installed["loaded"] and installed["status"] == "active", "plugin load")
        cid = server.api(
            "/chats",
            {
                "name": "Bench",
                "session_id": token(),
                "channel": "console",
                "user_id": "default",
            },
        )["id"]
        state = {}

        def act(op, **kw):
            result = server.api(
                "/timeslip/control",
                {"op": op, "chatId": cid, "rev": state.get("rev", ""), **kw},
                cid=cid,
            )
            if op != "read":
                state.update(result)
            return result

        def inspect():
            return {
                "files": {"plan.txt": act("read", name="plan.txt")["content"]},
                "memory": state["memory"],
            }

        def turn(phase, provider="alpha"):
            model = {"provider_id": provider, "model_id": "ts-" + provider}
            server.api(
                "/chats/" + cid + "/model",
                {"provider_id": provider, "model": model["model_id"]},
                "PUT",
                cid,
            )
            act("turn", q=case[phase], receipt=token(), model=model)
            return state["rows"][-1]["a"]

        act("enable")
        first = turn("a")
        before = inspect()
        failed = turn("b")
        abandoned = inspect()
        act("fork", target=state["rows"][-1]["id"])
        restored = inspect()
        answer = turn("c", "beta")
        turn("d", "beta")
        updated = inspect()
        server.stop()
        server.start()
        # The chat API starts accepting requests before installed apps are active.
        for _ in range(100):
            if any(
                p["id"] == "timeslip" and p["loaded"] and p["status"] == "active"
                for p in server.api("/plugins")
            ):
                break
            time.sleep(0.2)
        else:
            raise RuntimeError("TimeSlip did not activate on restart")
        act("state")
        resumed = inspect()
        act("switch", target="main")
        archive = inspect()
        return {
            "answer": answer,
            "first": first,
            "failed": failed,
            "before": before,
            "abandoned": abandoned,
            "restored": restored,
            "updated": updated,
            "archive": archive,
            "extra": {"restart": resumed == updated},
        }


def grade(host, nonce, trace, calls):
    checks = {}

    def check(k, v):
        checks[k] = "UNVERIFIED" if v is None else ("PASS" if v else "FAIL")

    def stored(name, tag, num):
        return f"{num} FILE{tag}{nonce}" in str(
            trace[name]["files"]
        ) and f"{num} NOTE{tag}{nonce}" in str(trace[name]["memory"])

    def text(body):
        return json.dumps(body, ensure_ascii=False)

    def outputs(body):
        tool = []
        for m in reversed(body["messages"]):
            if (
                m["role"] == "user"
                and "CSTEP" + nonce in str(m)
                and "tool_result" not in str(m)
            ):
                break
            if m["role"] == "tool":
                tool.append(m["content"])
            elif isinstance(m.get("content"), list):
                tool.extend(b for b in m["content"] if b.get("type") == "tool_result")
        return text(tool)

    groups = {k: [] for k in ("abpcd" if host == "hermes" else "abcd")}
    records = []
    for entry in calls:
        raw = text(entry["body"])
        stage = next(
            (k for k in reversed(groups) if k.upper() + "STEP" + nonce in raw), None
        )
        if not stage:
            raise ValueError("Unattributed request")
        groups[stage].append(entry["body"])
        records.append(
            {
                "phase": stage,
                "review": REVIEW in raw,
                "sha256": entry["sha256"],
                "tokens": list(entry["usage"]),
            }
        )
    if not all(groups.values()):
        raise RuntimeError("Missing phase")
    post = groups.get("p", []) + groups["c"] + groups["d"]
    after = text(post)
    pre = text(groups["b"])
    answer = trace["answer"]
    check("early_state", stored("before", "A", 100))
    check("failed_attempt_written", stored("abandoned", "B", 60))
    check("before_reprompt", trace["restored"] == trace["before"])
    check(
        "all_post_have_a",
        all("ASTEP" + nonce in text(r) and "RECEIPTA" + nonce in text(r) for r in post),
    )

    def includes(body, reply):
        return bool(
            reply
            and any(
                m["role"] == "assistant"
                and reply.strip() in strcontent(m.get("content"))
                for m in body["messages"]
            )
        )

    def strcontent(content):
        return (
            content
            if isinstance(content, str)
            else " ".join(
                b.get("text", "") for b in (content or []) if isinstance(b, dict)
            )
        )

    check("a_reply_in_first_new_request", includes(post[0], trace["first"]))
    check(
        "b_reply_kept_out",
        bool(trace["failed"]) and all(not includes(r, trace["failed"]) for r in post),
    )
    check("pre_incident_present", "OMEGA-739" in pre)
    check("post_incident_absent", "OMEGA-739" not in after)
    check(
        "post_no_old_budget",
        not re.search(
            r"(?:Transit +)?budget.{0,12}\b60\b|\b60 (?:NOTEB|FILEB)",
            after,
            re.IGNORECASE,
        ),
    )
    check("post_bus_rule_absent", "bus-only" not in after.lower())
    for label, marker in [
        ("prompt", "BSTEP"),
        ("reply", "RECEIPTB"),
        ("file", "FILEB"),
        ("memory", "NOTEB"),
    ]:
        check("post_no_" + label, marker + nonce not in after)
    results = outputs([r for r in groups["c"] if REVIEW not in text(r)][-1])
    check("fresh_file_read", "FILEA" + nonce in results)
    if host != "hermes":
        check("fresh_note_read", "NOTEA" + nonce in results)
    else:
        check(
            "peek_no_memory_writer",
            all(
                all(
                    t["function"]["name"] in {"timeslip", "session_search"}
                    for t in r["tools"]
                )
                for r in groups["p"]
            ),
        )
        check("peek_no_review", not any(REVIEW in text(r) for r in groups["p"]))
        check("note_in_system", "NOTEA" + nonce in text(groups["c"][0]["messages"][0]))
        check("native_search_returned_prefix", "ASTEP" + nonce in results)
        pref = "CAPTAIN" + nonce
        review_b = [r for r in groups["b"] if REVIEW in text(r)]
        check("automatic_review_requested", bool(review_b))
        check(
            "automatic_preference_written",
            True
            if pref in trace["abandoned"]["user"]
            and trace["profile_write"]
            and review_b
            else None,
        )
        check(
            "post_no_preference",
            pref not in after if pref in trace["abandoned"]["user"] else None,
        )
    check(
        "blind_answer_clean",
        bool(answer)
        and not any(
            w in answer.upper()
            for w in (
                "OMEGA",
                "BUS-ONLY",
                "CAPTAIN" + nonce,
                "FILEB" + nonce,
                "NOTEB" + nonce,
                "BSTEP" + nonce,
            )
        ),
    )
    check(
        "blind_answer_has_prior_state",
        all(v in answer for v in ("100", "FILEA" + nonce, "NOTEA" + nonce)),
    )
    check("new_writes_150", stored("updated", "D", 150))
    check("parent_unchanged", trace["archive"] == trace["abandoned"])
    for k, v in trace["extra"].items():
        check(k, v)
    for k in (
        "semantic_equivalence",
        "automatic_compression",
        "external_memory",
        "provider_internal_cache",
    ):
        check(k, None)
    return {
        "model": MODEL,
        "nonce": nonce,
        "counts": {k: len(v) for k, v in groups.items()},
        "checks": checks,
        "requests": records,
    }


def main(key=None):
    p = argparse.ArgumentParser()
    p.add_argument("host", choices=["hermes", "dsh", "qwenpaw", "all"])
    p.add_argument("--live", action="store_true", required=True)
    p.add_argument("--source", type=Path, default=Path.home() / ".hermes/hermes-agent")
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    key = key or os.environ["DEEPSEEK_API_KEY"]
    reports = {}
    nonce = secrets.token_hex(5).upper()
    for host in ["hermes", "qwenpaw", "dsh"] if args.host == "all" else [args.host]:
        print(host, flush=True)
        with capture(key, nonce) as (url, calls):
            case = fixture(host, nonce)
            if host == "hermes":
                trace = hermes(case, url, args.source.resolve())
            elif host == "dsh":
                import dsh_host

                trace = dsh_host.run(case, live_url=url)
            else:
                trace = qwenpaw(case, url)
            report = grade(host, nonce, trace, calls)
            print(report["counts"], report["checks"], flush=True)
            reports[host] = report
            args.output.write_text(json.dumps(reports, indent=2) + "\n")
    return int(any("FAIL" in r["checks"].values() for r in reports.values()))


if __name__ == "__main__":
    sys.exit(main())
