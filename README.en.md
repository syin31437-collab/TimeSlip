# TimeSlip · rewind an agent before a prompt

TimeSlip is a plugin for **QwenPaw**, **DeepSeek Harness (DSH Web)** and **Hermes Agent**. Pick an earlier instruction. Try a different one with the conversation, managed text files and explicit notes as they were just before you sent it. You can still open the original attempt.

[中文](README.md) · [60-second film](https://github.com/user-attachments/assets/6fd7bbc8-5016-4293-8053-ef76c0b38c9a) · [Downloads](https://github.com/syin31437-collab/TimeSlip/releases/tag/multi-host-v0.2.0) · [Run the Bench](bench/README.md)

## Why keep any history?

After eight turns of project history and six attempts to fix scrolling, you figure out what you should have said on turn nine. “On my Mac trackpad I want to scroll a little, stop halfway between two screens and move back a few pixels.”

| Starting point | Useful turns | Failed turns | Starting file |
| --- | ---: | ---: | --- |
| Continue | 8 | 6 | Turn 14 |
| Fresh chat with the latest file | 0 | 0 | Turn 14 |
| Rewind before turn nine | 8 | 0 | Turn 8 |

A fresh chat loses the decisions that never made it into the file. Continuing preserves the instructions you now regret giving. The [trackpad experiment](#what-the-experiments-show) used this setup with a real page, three seeded decisions and five successful file edits in six attempts.

## Install

**Language controls in the development builds** · The QwenPaw 2.2.0, DSH 0.2.0 and Hermes 0.3.0 plugins follow the host language by default. In QwenPaw open **TimeSlip → Settings → Language**. In DSH or Hermes run `/slip lang en`, `/slip lang zh` or `/slip lang auto`. This preference survives rewinds. The downloads below predate these controls.

**[QwenPaw 2.3.1](https://platform.agentscope.io/plugins/timeslip)** · Install plugin 2.1.3 and start a new chat with a tool-capable model. The plugin controls in this release are in Chinese, even if your host is in English. Match the labels below.

| English control in the development build | Chinese control in 2.1.3 and later | Where to look |
| --- | --- | --- |
| Enable rewind | 开启回档 | Top right of a new chat, before sending your first prompt |
| Edit and retry | 从这句重说 | Below your original message |
| Try another way | 另试一次 | Below the message where you want to branch |
| Attempts | 尝试 | TimeSlip panel |
| ← Main | ← 主线 | While viewing an alternative |
| Make main | 采用 | The previous main version stays available |

Protected chats use their own memory and text files. To grant temporary access to configured MCP tools, choose **Tools** (工具) → **Allow on this page** (本页使用). Re-authorize after a rewind or switch. External actions persist. [Tool permissions](integrations/qwenpaw/plugin/README.md)

**[Hermes Agent 0.17.0](integrations/hermes/README.md)** · Install the native CLI plugin and run `hermes timeslip --chat transit`. Use `/slip fork 2` to branch before turn two, `/slip back` to return and `/slip adopt` to promote. The plugin waits for native background review and restores a private home containing MEMORY.md, USER.md, a SQLite session database with its full-text index and managed files. `/slip peek QUESTION` asks the model without committing a turn. Existing ordinary sessions and external providers remain outside this protection.

**[DSH Web 0.3.0-rc.4](integrations/dsh/README.md)** · In Plugins, enable experimental custom plugin indexes and under Discover add the publisher's Git index.

```text
git+https://github.com/syin31437-collab/TimeSlip.git
```

Alternatively, use the [JSON index](https://raw.githubusercontent.com/syin31437-collab/TimeSlip/main/index.json) or download [the tarball](https://github.com/syin31437-collab/TimeSlip/releases/download/multi-host-v0.1.0/dsh-timeslip-0.1.0.tgz) and run the following from its directory with Node 24 and pnpm 10.

```sh
dsh plugin --profile web add "$PWD/dsh-timeslip-0.1.0.tgz"
dsh web
```

Send `/slip on` in a fresh chat. After two completed turns, run `/slip list` and `/slip fork 2`. Open **TimeSlip · before 2 · …** in the sidebar. Use `/slip state` and `/slip read plan.txt` to inspect the new session. Only the managed `timeslip` tool is available during protection. `/slip off` restores host tools, which can expose shared state. There is no adopt button in this adapter.

## The incident is gone from history

It lives in `plan.txt` now.

Our [DSH control](bench/dsh-driver.mjs) writes an incident ID to a real file in a temporary project and keeps a separate file with the same name in TimeSlip. Both sessions share the same host directory.

```text
A   Keep the riverside path. Budget 100.
├─ B   Buses only. Budget 60. Incident OMEGA-739.    ← original
└─ C   Allow metro. Read 100, then write 150.         ← fork

Immediately after the fork, with random suffixes omitted
  Test harness reads <cwd>/plan.txt      → 60 OMEGA-739
  Agent reads the managed plan.txt       → 100
  Agent reads its budget note            → 100
```

An old attempt should still exist in storage. What matters is whether its contents can reach the next request. Truncating messages alone leaves other routes open.

## How a fork works

- **Core and QwenPaw** keep a parent pointer, text changes and a memory snapshot per turn. Move the active tip to the selected message's parent, replay file deltas along that path and read the tip's notes. QwenPaw stages work until the reply completes. Switching attempts invalidates extension grants.
- **DSH Web** uses the native session event log. `sessionController.fork` cuts at the preceding boundary. The plugin refuses cuts that would inherit queued input. It rebuilds files and notes from successful `tool/result` records with `meta.timeslipV1` in the retained prefix. Successful writes can survive an interrupted turn. The agent's tool registry and dispatch are restricted while protected.
- These adapters share a behavioral contract. DSH needs no Python server. Archive formats are host-specific. Other plugins, host-injected context, external memory, remote services, real files and logs sit outside this boundary. A customer who received your email in turn two still has it.

### Bring your own agent

Run `python -m pip install .` from this repo or install the [wheel](https://github.com/syin31437-collab/TimeSlip/releases/download/multi-host-v0.1.0/timeslip_agent_core-0.1.0-py3-none-any.whl). Python 3.10+, no runtime dependencies.

```python
from timeslip_core import Timeline

t = Timeline()
t.commit(t.context().revision, "Keep the path", "OK",
         files={"plan.txt": "100"}, memory={"budget": "100"})
b = t.commit(t.context().revision, "Buses only", "Incident OMEGA-739",
             files={"plan.txt": "60"}, memory={"budget": "60"})
t.change(t.context().revision, "fork", b)
view = t.context()
assert view.files["plan.txt"] == view.memory["budget"] == "100"
assert "OMEGA-739" not in str(view)
assert b"OMEGA-739" in t.dump()
```

Use one [Timeline](timeslip_core/__init__.py) per chat in a single process. Build model input from `context()`. Commit with the revision you read **before** generation. A late result after a branch change raises `Refused`. Keep `attempts()` for the human UI and `dump()` for trusted persistence. Putting the dump in a prompt turns the last assertion into an incident report.

## What the experiments show

**Live DeepSeek Flash audit** · We captured 33 outgoing requests in three completed host runs. None of the 16 post-fork requests contained the tested abandoned markers (QwenPaw 0/4, DSH Web 0/5, Hermes 0/7). The Hermes reviewer persisted a test salutation before the fork. We checked full-text lookup, session browsing, direct and profile-qualified ID reads and message windows after the fork. Each adapter recovered 100 and independently wrote 150. Semantic paraphrases, automatic compression, external memory and provider caches remain unverified. QwenPaw retained a chat-only decision in the request that the model omitted from its reply.

[Protocol and limitations](bench/deepseek.md) · [Recorded checks and HTTP body digests](bench/deepseek-results.json)

### Scripted controls

[TimeSlip Bench](bench/README.md) boots actual hosts with scripted local models. It checks every main request after the fork for abandoned markers and preserved decisions, reads both stores through tools before overwriting them, changes the model ID and reopens the persisted sessions.

| Capture point | Main calls | PASS | FAIL | UNVERIFIED |
| --- | ---: | ---: | ---: | ---: |
| QwenPaw HTTP JSON at the receiving endpoint | 15 | 16 | 0 | 3 |
| DSH messages, tools and model at adapter entry | 15 | 22 | 0 | 3 |

[These grades](bench/results.json) count assertions in one run. DSH has extra host-specific checks. Literal markers cannot detect paraphrases. Automatic summaries, third-party memory and provider caches were unverified for both. The DSH capture precedes network serialization.

A separate DeepSeek Flash run on QwenPaw used a Skill and read-only MCP service. A lookup code appeared in requests 6–9 of 11 and was absent from both post-rewind requests. [Evidence and limitations](docs/evidence.md)

**Hermes Agent 0.17.0** · Our [diagnostic Skill](skills/timeslip-audit/SKILL.md) found a later record through session search while the prompt's memory snapshot was unchanged. Reloading the shared profile exposed later notes and preferences too. The pre-change copy contained only earlier test data. This [probe](bench/hermes.json) covers explicit writes. The CLI plugin separately tests automatic extraction. Hermes' own /rewind remains untested. The Skill does not rewind Hermes.

**Trackpad experiment** · Six samples per recovery path, one failed trajectory, DeepSeek Flash, TimeSlip 1.2.1.

| Path | Fixed scrolling | Kept all three chat-only decisions | Mean input tokens | Mean output tokens |
| --- | ---: | ---: | ---: | ---: |
| Continue | 6/6 | 6/6 | 30,008 | 14,216 |
| Fresh chat + latest file | 6/6 | 0/6 | 27,221 | 14,338 |
| Rewind | 6/6 | 6/6 | 29,775 | 11,186 |

Every sample fixed scrolling. One fresh-chat retry recovered the decisions with 92 more characters of context. No human time was measured. Retaining a prefix can increase input length. A better prompt could save later retries or project reads. Including the common 264,934 tokens of prior exploration, the average difference between rewind and continue was about 1.1%. One task cannot establish a general cost or success advantage. Cross-branch KV cache reuse has not been measured.

## Build and test

```sh
python3 integrations/qwenpaw/build.py
node --check integrations/qwenpaw/plugin/index.js
python3 -m unittest discover -s tests -v
node --test tests/*.mjs
# In an environment with qwenpaw==2.3.1
python3 -m qwenpaw.plugins.check integrations/qwenpaw/plugin --runtime
```

[Apache-2.0](LICENSE) · Alex
