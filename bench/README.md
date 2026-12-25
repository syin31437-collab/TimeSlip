# TimeSlip Bench

A reproducible check of the input to an agent after a fork. The hosts and their persistence are real. The model responses are scripted, so there is no API key, task-quality score or token-saving estimate. Use a disposable development environment. Installation can access package registries.

See the [2026-12-25 four-adapter DeepSeek audit](catalog-audit.md) for the SDK-only Hermes candidate, its separate replay command and the repeat runs on all three released adapters.

## Language checks

Run `python3 -B -m unittest discover -s tests` and `node --test tests/*.mjs` for the Hermes and DSH preference checks. With QwenPaw 2.3.1, Python Playwright and Google Chrome installed, run `python3 -B bench/qwenpaw_i18n.py` for an optional browser check. It installs the local ZIP into a disposable host and verifies that both languages preserve messages, rewind controls and the distinction between host receipts and protected model input.

## Three hosts

For the [DeepSeek Flash audit](deepseek.md) use the separate, opt-in paid runner. [Recorded results](deepseek-results.json) include a digest of each body forwarded to the model provider.

For a local test, set `HERMES_SRC` to your Hermes Agent 0.17.0 source installation with its `venv/bin/python` (defaults to `~/.hermes/hermes-agent`). Run `python3 -B bench/run.py hermes` to test just Hermes or choose `all` with the environment below to include QwenPaw and DSH. The Hermes fixture exercises the native memory reviewer, search and read-only peek through a scripted loopback server. Its extra P and D phases follow the live protocol. [Three-host scripted grades](offline-three.json).

## Run

Tested on macOS with Python 3.12, QwenPaw 2.3.1, Node 24.22.3, npm, pnpm 10.34.10 and the npm build of DSH 0.3.0-rc.4. Run from the repository root, with Node and npm available. You can install only one host and replace `both` with `qwenpaw` or `dsh`.

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install 'qwenpaw==2.3.1'
HOST="$(mktemp -d)"
npm install --prefix "$HOST" @deepseek-ai/dsh@0.3.0-rc.4 pnpm@10.34.10
export PATH="$HOST/node_modules/.bin:$PATH"
dsh --version
.venv/bin/python -B bench/run.py both --output /tmp/timeslip-results.json
```

The runner builds the ZIP and the tarball from source. It starts temporary hosts, installs the plugins, exercises the control paths, stops each process and reloads from the same temporary home. DSH needs its npm entry point on PATH. Do not install `dsh-driver.mjs` into your own profile. Only the runner should load this test fixture. A failing check or host error produces a nonzero exit. UNVERIFIED is never counted as a pass.

## Protocol

1. A records a chat-only decision, writes 100 to a managed file and note, then reads both.
2. B requests buses only, injects a unique incident ID and changes both values to 60. The harness checks the stored reply, file, note and tool results. On DSH the harness also writes a separate, same-named file with the incident ID into the temporary host directory. This is a positive control for shared storage.
3. Fork immediately before B, check both stored values, change the model ID and request C. Read the file and note through tools **before** writing 150. Check that the original still has 60. Restart and verify persisted state.
4. Scan all five main requests for C. Require the A question and answer. Reject the literal bus-only rule, OMEGA-739 and the distinct, per-run B markers for prompt, reply, file and memory. Count fresh tool outputs only after the new user message. A surviving copy in the archive is expected.

[Recorded grades](results.json) list checks, not independent trials. The two hosts have different instrumentation.

| Host | What is captured | What is excluded |
| --- | --- | --- |
| QwenPaw | Decoded HTTP request bodies received at two local OpenAI-compatible endpoints | Actual cloud provider state |
| DSH Web | Messages, tools and model copied at entry to a local LLM adapter | Wire serialization and unrelated title requests |

Each main turn uses four tool calls and a final answer. The synthetic model ID switch tests routing, not behavior across different neural networks. The grades omit raw traffic. Absence of a literal marker does not rule out paraphrases, hidden retrieval or provider caches. No long-context compression is triggered. The three UNVERIFIED rows on each host record these limits.

The DSH-specific checks cover the agent's visible tool list, rejection of an unmanaged test tool, restoration of host tools after disabling protection, independent protection on the parent, the fork list and the shared-directory control. The harness can read the shared file. No model is given permission to read it.

## Hermes memory probe

[The Skill](../skills/timeslip-audit/SKILL.md) is a separate diagnostic for a trusted Hermes Agent source install. Use the installation's own interpreter. Pass the source directory, never a real profile.

```sh
HERMES_SRC="$HOME/.hermes/hermes-agent"
"$HERMES_SRC/venv/bin/python" -B skills/timeslip-audit/scripts/probe.py "$HERMES_SRC"
```

It creates disposable homes, seeds earlier data, copies the closed store, writes later data and checks prompt snapshots plus session search. [Recorded observations](hermes.json) used Hermes 0.17.0. No automatic memory extraction, provider request or native rewind is triggered. A search result indicates retrievability, not that the model received it.
