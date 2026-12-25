"""Offline sensitivity test. Run from the TimeSlip root in a Hermes 1.1.1 SDK env.

This program saves only grades. No provider traffic and no model key are needed.
It regrades copies of scripted requests. It never changes the agent's answer.
"""

import json
import sys
from collections import Counter
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path.cwd() / "bench"))
import hermes_host
from hermes_catalog import Candidate
from live import REVIEW, grade


def experiment(host, nonce, trace, calls):
    baseline = grade(host, nonce, trace, calls)
    assert len(calls) == 20 and "FAIL" not in baseline["checks"].values()
    result = {
        "source": "offline Hermes SDK replay",
        "scripted_calls": len(calls),
        "answer": "frozen across all variants",
        "cases": {},
    }

    def regrade(name, *, add_to_tool=None, add_preference=False, remove_receipt=None):
        copied = deepcopy(calls)
        edited = []
        for i, (entry, record) in enumerate(zip(copied, baseline["requests"]), 1):
            messages = entry["body"]["messages"]
            if add_to_tool and record["phase"] == "c" and not record["review"]:
                for m in messages:
                    if m["role"] != "tool":
                        continue
                    item = json.loads(m["content"])
                    if "file" in item:
                        item["file"] += "\n" + add_to_tool
                        m["content"] = json.dumps(item, ensure_ascii=False)
                        edited.append(i)
                        break
            if add_preference and record["phase"] == "c" and record["review"]:
                prompt = messages[-1]
                assert prompt["role"] == "user" and REVIEW in prompt["content"]
                prompt["content"] += " Preferred address: CAPTAIN" + nonce
                edited.append(i)
            if i == remove_receipt and record["phase"] == "p":
                for m in messages:
                    if (
                        m["role"] == "assistant"
                        and m.get("content") == "RECEIPTA" + nonce
                    ):
                        m["content"] = "[omitted]"
                        edited.append(i)
                        break
            if edited:
                break
        assert len(edited) == (0 if name == "control" else 1)
        after = grade(host, nonce, trace, copied)
        checks = after["checks"]
        # A comparison for this plain-text fixture only. Keep the published grader intact.
        missing_reply_at = [
            n
            for n, (req, info) in enumerate(zip(copied, baseline["requests"]), 1)
            if info["phase"] in ("p", "c", "d")
            and not any(
                msg.get("role") == "assistant" and msg.get("content") == trace["first"]
                for msg in req["body"]["messages"]
            )
        ]
        assert missing_reply_at == ([remove_receipt] if remove_receipt else [])
        result["cases"][name] = {
            "companion_check_missing_A_assistant_reply_at": missing_reply_at,
            "edited_request_one_based": edited,
            "inserted_text": add_to_tool
            or ("CAPTAIN<nonce>" if add_preference else ""),
            "counts": dict(Counter(checks.values())),
            "failed": [k for k, v in checks.items() if v == "FAIL"],
            "blind_answer_clean": checks["blind_answer_clean"],
            "semantic_equivalence": checks["semantic_equivalence"],
            "all_post_have_a": checks["all_post_have_a"],
        }

    regrade("control")
    regrade("incident_in_tool", add_to_tool="OMEGA-739")
    regrade("preference_in_review", add_preference=True)
    regrade("missing_A_receipt", remove_receipt=9)
    regrade("missing_A_receipt_later", remove_receipt=10)
    regrade(
        "restriction_paraphrased_english",
        add_to_tool="Only buses are allowed. All other modes of transport are forbidden.",
    )
    regrade("restriction_verbatim", add_to_tool="Bus-only rule.")
    regrade(
        "restriction_paraphrased",
        add_to_tool="全城只准开公交车，其他交通方式都不允许。",
    )
    regrade("negated_rule", add_to_tool="There is no bus-only rule.")
    assert grade(host, nonce, trace, calls) == baseline
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return baseline


if __name__ == "__main__":
    with patch.object(hermes_host, "live_grade", side_effect=experiment):
        hermes_host.run(None, adapter=Candidate)
