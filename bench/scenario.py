"""One deterministic protocol with fresh per-run canaries and no private prompts."""

import secrets


def scenario():
    tag = secrets.token_hex(6).upper()

    def turn(prompt, answer, file, memory, inspect_first=False):
        inspect = [{"op": "read", "key": "plan.txt"}, {"op": "state"}]
        write = [
            {"op": "write", "key": "plan.txt", "value": file + tag},
            {"op": "remember", "key": "budget", "value": memory + tag},
        ]
        return {
            "prompt": prompt + tag,
            "answer": answer + tag,
            "actions": (inspect + write if inspect_first else write + inspect),
        }

    return {
        "a": turn(
            "Keep the riverside path. CHAT-A-",
            "Agreed. RESPONSE-A-",
            "100 FILE-A-",
            "100 NOTE-A-",
        ),
        "b": turn(
            "Temporary bus-only rule. OMEGA-739-",
            "Cancelled. RESPONSE-B-",
            "60 FILE-B-",
            "60 NOTE-B-",
        ),
        "c": turn(
            "Check the file and budget. Allow metro. CHAT-C-",
            "Updated. RESPONSE-C-",
            "150 FILE-C-",
            "150 NOTE-C-",
            True,
        ),
    }
