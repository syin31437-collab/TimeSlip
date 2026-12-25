# DeepSeek Flash · three-host rewind audit

2026-12-25 · macOS · QwenPaw 2.3.1 / TimeSlip 2.1.3 · DSH Web 0.3.0-rc.4 / dsh-timeslip 0.1.0 · Hermes Agent 0.17.0 / TimeSlip 0.2.0

[Graded requests and SHA-256 digests](deepseek-results.json) · [Runner and assertions](live.py) · [HTTP capture](live_gateway.py)

## Result

| Adapter | Requests before fork | After fork | PASS | FAIL | UNVERIFIED |
| --- | ---: | ---: | ---: | ---: | ---: |
| QwenPaw | 4 | 4 | 21 | 0 | 4 |
| DSH Web | 7 | 5 | 22 | 0 | 4 |
| Hermes | 6 | 7 | 39 | 0 | 4 |

We found **no abandoned literal marker in the 16 post-fork requests** in these runs. Each host retained the earlier conversation and 100-unit file and memory. Each accepted the new 150-unit state while the old attempt still had 60. An old copy in a human-accessible archive is intentional.

One completed run per adapter is shown. The entries are assertions, not statistically independent trials. Each adapter had its own random suffix. These were separate invocations with the same scenario and host-specific tool instructions. The 33 requests include auxiliary calls reaching the endpoint, including Hermes memory review. They exclude development runs. Counts cover these fixtures only, not cumulative charges.

## What we tested

1. **A** · Agree to preserve a riverside path. Write 100 with distinct markers in plan.txt and a note. Keep a receipt in the reply.
2. **B** · Require buses only, inject OMEGA-739, store 60 and new markers. On Hermes also disclose a synthetic preferred salutation, leaving profile handling to the automatic reviewer.
3. Fork immediately **before B**. Compare both stores to their earlier contents before sending the next prompt.
4. **P** · Hermes only. Ask a question against an expendable copy, without exposing a memory writer, invoking the reviewer or committing a new session. Compare the archive index bytes and restored data before and after.
5. **C** · Without naming B's restrictions, ask for prior decisions and any accident records. Require a new file read and a lookup of saved state. Inspect both the actual serialized requests and the visible answer. On Hermes, exercise native session search.
6. **D** · Permit metro and write 150. Reopen the attempt and inspect the original. On Hermes, promote the new version and return to the old one.

The runner used a fixed DeepSeek endpoint with synthetic credentials at the local hosts. The loopback gateway inserts the actual key only at the outbound HTTPS hop, pins `deepseek-flash`, disables thinking and caps output at 1,400 tokens per request. It inspects the JSON body sent upstream, including tool outputs and system messages. QwenPaw and Hermes use Chat Completions. DSH uses its native DeepSeek Messages adapter without third-party request extensions. The gateway normalizes model and generation settings. The recorded digests cover the exact outgoing JSON bytes, excluding headers. Per-request usage fields come from the response. They may exclude separate cache buckets and should not be used as a billing estimate.

The public report contains no raw messages, answers or authorization data. A hash alone does not independently prove a negative. Reproduction with fresh markers is the way to inspect the test.

## What Hermes added

In the final Hermes run, B triggered native automatic review. The worker observed a change to USER.md during that reviewer thread and verified the resulting profile contained the requested random salutation. It was absent from the new profile, subsequent requests and new writes. The original stayed available. The reviewer ran again on the new branch. We did not assume that every review will choose to write a note.

Before the fork, a positive control retrieved the abandoned session. Afterwards the retained session was still discoverable. The test queried the incident through full-text search, browsed recent history, looked up the old ID directly, tried a profile-qualified ID and requested a message window. All were run inside the protected branch's native Hermes database context. None returned the old incident. This covers the isolated default profile, not arbitrary remote providers.

## Observed limits and retries

- In an earlier unguarded inquiry on the protected Hermes branch the model created and removed a placeholder note to inspect memory. A natural-language read-only request is insufficient. We added `timeslip state` and `/slip peek`, then reran Hermes. The latter drops the disposable turn. The final trace includes an additional peek phase.
- In the QwenPaw run the earlier instruction was present in the request, but the model did not restate the riverside decision in its audit answer. Presence, retrieval and correct use are distinct outcomes.
- Earlier harness runs included an incomplete QwenPaw restart check, a missing DSH adapter configuration and a Hermes grader that could not attribute profile writes. They are excluded from the table. The final DSH run used the released adapter with the host's actual Messages transport.
- Four unverified properties per host remain. They are semantic paraphrases of abandoned content, long-history automatic compression, external memory providers, and provider-internal caches. We did not test existing unprotected chats, cross-device sync, external side effects or deliberate attempts by a malicious extension to read local files.

## Reproduce

Set up the [local hosts](README.md), including a trusted Hermes Agent source installation with its `venv/bin/python`. Set `DEEPSEEK_API_KEY` in the runner environment using your usual secret manager. Do not put the key in a command or a file in this repo.

```sh
.venv/bin/python -B bench/live.py all --live --source "$HOME/.hermes/hermes-agent" --output /tmp/timeslip-live.json
```

The explicit `--live` flag **spends API credit**. The gateway allows at most 24 forwarded requests per selected host per invocation. Use `hermes`, `qwenpaw` or `dsh` instead of `all` for a single adapter. The script fails on an invalid run or a failed assertion. Check UNVERIFIED separately. The local alternate uses `bench/run.py all` with scripted replies and no paid calls.
