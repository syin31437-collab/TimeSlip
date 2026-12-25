# Rewind audit · public SDK candidate and three released adapters

2026-12-25 · macOS · `deepseek-flash` · one completed run per adapter

[Request digests and grades](catalog-live.json) · [Candidate replay](hermes_catalog.py) · [Common scenario and assertions](live.py) · [Recording gateway](live_gateway.py) · [Earlier audit, different builds](deepseek.md)

| Adapter | Requests before fork | After fork | PASS | FAIL | UNVERIFIED |
| --- | ---: | ---: | ---: | ---: | ---: |
| Hermes Agent 1.1.1 SDK candidate 0.4.0 | 6 | 7 | 39 | 0 | 4 |
| Hermes Agent 0.17.0 manual plugin 0.3.0 | 6 | 8 | 39 | 0 | 4 |
| QwenPaw 2.3.1 plugin 2.2.0 | 4 | 5 | 21 | 0 | 4 |
| DSH Web 0.3.0-rc.4 plugin 0.2.0 | 7 | 5 | 22 | 0 | 4 |

All 25 post-fork requests contained the initial prompt and receipt markers. None matched the tested abandoned markers for the prompt, answer, file, note, incident, budget or bus restriction. In both Hermes runs an automatic review wrote a synthetic preferred salutation in the abandoned attempt. We found no literal salutation marker in the new requests. The old version remained readable after returning to it.

The 48 requests are from the four completed, instrumented runs only. A setup request rejected by the provider before benchmarking and a separate CLI smoke test are excluded. Counts are assertions within one example per adapter. They cannot estimate a leak rate, a performance advantage or a token saving. Four checks on each adapter remain **unverified**: semantic equivalence, automatic compression, external memory and provider-side cache behavior.

## What ran

- **A** records a riverside path decision and a budget of 100 with unique file and note markers. **B** changes both to 60, imposes a bus-only rule and names incident `OMEGA-739`. Hermes also receives a synthetic preference. The harness verifies that the unwanted state existed.
- Fork before B, reopen and check the state before sending a new prompt. On Hermes, try the old ID, cross-profile ID, scroll, browse and literal or full-text search. Run a read-only probe **P** and compare the store before and after.
- **C** asks for a blind account of history, file and note values. **D** allows metro and writes 150. Check that the abandoned state is unchanged. Both Hermes adapters also exercise adoption and return.
- The loopback gateway records the outgoing JSON after normalizing the model, thinking and token limit. It inserts the real key only at the outbound HTTPS hop. The report keeps SHA-256 digests, response usage, counts and grades. Digests alone cannot establish absence. Use a fresh run to inspect the checks.

The **manual Hermes adapter** runs its native review worker and SQLite session search on a disposable Hermes profile. The **SDK candidate** runs the actual plugin conversation, tool dispatch, review, search and SQLite persistence with instrumented SDK services and a recording HTTP transport. Its review is synchronous and plugin-owned. Its search reads the current path only. The same assertions apply, with labels adjusted for the search and review implementation. The candidate never queries the native profile. This experiment cannot say how a global Hermes curator would handle those records.

In a separate live smoke test, a clean Hermes 1.1.1 profile loaded the plugin through the real CLI, SDK secrets and HTTP services. Separate CLI invocations wrote two file versions, triggered review, forked before turn 2, verified the original file and absence of the second marker in state and search, checked another chat, asked a blind question, adopted the new attempt and returned to the saved one. This checks integration and visible state only. It does not provide a second set of intercepted requests.

The SDK [offline replay](catalog-offline.json) used 20 scripted calls and returned 39 PASS, 0 FAIL, 4 UNVERIFIED. The [three released adapters](offline-three.json) reproduced the previous offline result. The offline and live protocols differ.

## Reproduce

Use Python from an environment containing Hermes Agent 1.1.1 and its public `hermes_sdk`. Run from the repository root.

```sh
python -B -m unittest discover -s tests -p 'test_hermes_catalog.py'
python -B bench/hermes_catalog.py --output /tmp/timeslip-sdk-offline.json
hermes plugins manifest integrations/hermes/catalog/timeslip --check
hermes plugins validate integrations/hermes/catalog/timeslip --require-sdk --install-deps
```

The next command costs money. Supply `DEEPSEEK_API_KEY` securely to the benchmark process. Only synthetic prompts are needed. See [the three-host setup](README.md) and the [paid run instructions](deepseek.md) for the other adapters.

```sh
python -B bench/hermes_catalog.py --live --output /tmp/timeslip-sdk-live.json
```
