<div align="center"><a href="https://github.com/user-attachments/assets/2225b342-e438-4ca7-b0b8-168d003933f7"><picture><source media="(max-width: 580px)" srcset="docs/assets/timeslip-en-mobile.jpg"><img src="docs/assets/timeslip-en.jpg" width="100%" alt="What if we could go back? Rewind your AI agent’s conversation, memory and files. Watch the one-minute TimeSlip film."></picture></a></div>

<p align="center"><a href="#quick-start">Quick start</a> · <a href="#python-api">API</a> · <a href="#timeslip-bench">Bench</a> · <a href="https://github.com/user-attachments/assets/2225b342-e438-4ca7-b0b8-168d003933f7">Film</a> · <a href="README.zh-CN.md">简体中文</a></p>

# TimeSlip · Agent rewind

TimeSlip adds conversation rollback to **QwenPaw**, **DeepSeek Harness (DSH Web)** and **Hermes CLI**. Pick a prompt to restore the chat, saved notes and managed text files to the moment before you sent it. Try a different instruction and keep both attempts.

<picture><source media="(max-width: 580px)" srcset="docs/assets/branch-en-mobile.svg"><img src="docs/assets/branch-en.svg" width="100%" alt="Ten turns go well. Six more tries make things worse. You rewind and try a new prompt. You remember both timelines. Your agent remembers one."></picture>

<p align="center"><a href="https://syin31437-collab.github.io/TimeSlip/#play">Try a rewind</a> · <a href="https://syin31437-collab.github.io/TimeSlip/#essay">Read the experiment</a> · <a href="https://dev.to/yin_shilin/i-built-a-rewind-button-for-ai-agents-now-how-do-i-know-it-worked-1bb6">DEV write-up</a></p>

## Quick start

Start a **new chat** with a tool-capable model. Turn on protection before the first message you might want to change.

| Start here | First action | Tested host |
| --- | --- | --- |
| [QwenPaw plugin](https://github.com/syin31437-collab/TimeSlip/releases/download/multi-host-v0.3.0/TimeSlip-2.2.0.zip) | Select **Enable rewind** (开启回档) at the top right | QwenPaw 2.3.1 |
| [DSH Web plugin](integrations/dsh/README.md) | Install the bundle and send `/slip on` · [Screenshots](integrations/dsh/README.md#a-rewind-in-three-screenshots) | DSH 0.3.0-rc.4 |
| [Hermes CLI · SDK 0.4.0](integrations/hermes/README.md#sdk-install) | Install the source [under catalog review](https://github.com/NousResearch/hermes-agent/pull/176275), then run `hermes timeslip --chat transit` | Hermes Agent 1.1.1 |
| [Hermes CLI · manual 0.3.0](integrations/hermes/README.md#install-the-published-version) | Install the release ZIP in a separate profile | Hermes Agent 0.17.0 |
| [Python library](#python-api) | Run `python -m pip install .` from the repository root | Python 3.10+ |
| [Hermes memory probe](https://github.com/syin31437-collab/TimeSlip/releases/download/multi-host-v0.3.0/timeslip-audit-0.1.0.zip) | Compare saved notes with search results in a temporary profile | Hermes Agent 0.17.0 |

The three release packages in [`multi-host-v0.3.0`](https://github.com/syin31437-collab/TimeSlip/releases/tag/multi-host-v0.3.0) follow the host language by default. They support English and Simplified Chinese, with English as the fallback.

| Plugin | Download | Switch languages |
| --- | --- | --- |
| QwenPaw | [2.2.0 ZIP](https://github.com/syin31437-collab/TimeSlip/releases/download/multi-host-v0.3.0/TimeSlip-2.2.0.zip) | **TimeSlip → Settings → Language** |
| DSH Web | [0.2.0 TGZ](https://github.com/syin31437-collab/TimeSlip/releases/download/multi-host-v0.3.0/dsh-timeslip-0.2.0.tgz) | `/slip lang en`, `/slip lang zh` or `/slip lang auto` |
| Hermes CLI · manual | [0.3.0 ZIP](https://github.com/syin31437-collab/TimeSlip/releases/download/multi-host-v0.3.0/hermes-timeslip-0.3.0.zip) | Same commands, or start with `hermes timeslip --lang en` |

The preference stays in your browser for QwenPaw and in the current profile for DSH and Hermes. It survives rewinds and restarts. Switching languages leaves your messages, files, notes and model replies alone.

<details>
<summary><strong>QwenPaw · Install, rewind and keep both attempts</strong></summary>

Download [TimeSlip 2.2.0](https://github.com/syin31437-collab/TimeSlip/releases/download/multi-host-v0.3.0/TimeSlip-2.2.0.zip), upload the ZIP in QwenPaw’s plugin manager and enable it. You can choose a language before enabling rewind. The [marketplace](https://platform.agentscope.io/plugins/timeslip) version 2.1.3 has Chinese controls only.

| English control | Chinese control | Where to look |
| --- | --- | --- |
| Enable rewind | 开启回档 | Top right of a new chat |
| Edit and retry | 从这句重说 | Below your message. Edit the original prompt in the composer. |
| Undo rewind | 撤销回档 | In the header, before you continue the chat |
| Try another way | 另试一次 | Below a message, to start a separate attempt |
| Attempts | 尝试 | Open the TimeSlip panel to switch |
| ← Main | ← 主线 | In the header of an alternative attempt |
| Make main | 采用 | The previous main stays in Attempts |

**Files** lists private notes and managed text. Skills are read-only. The offline browser opens pages from the current attempt. Shell commands require an isolated local Docker container. For configured MCP tools and web search, choose **Tools → Allow on this page** or **Next turn only**. Review individual approvals. Rewinding or switching attempts ends access. [Permissions, limits and export](integrations/qwenpaw/plugin/README.md)

</details>

<details>
<summary><strong>DSH Web · Install and try a fork</strong></summary>

In **Plugins**, enable experimental custom plugin indexes. Under **Discover**, add the index below. We maintain this index ourselves. A community listing is still unconfirmed.

```text
git+https://github.com/syin31437-collab/TimeSlip.git
```

The [JSON index](https://raw.githubusercontent.com/syin31437-collab/TimeSlip/main/index.json) points to 0.2.0. To install the [tarball](https://github.com/syin31437-collab/TimeSlip/releases/download/multi-host-v0.3.0/dsh-timeslip-0.2.0.tgz) instead, run these commands in the download directory with Node 24 and pnpm 10.

```sh
dsh plugin --profile web add "$PWD/dsh-timeslip-0.2.0.tgz"
dsh web
```

In a new chat, send each line separately. Wait for each turn to finish and check that the writes succeeded.

```text
/slip on
Use the timeslip tool to write blue to color.txt and remember blue as the theme.
Change the file and the saved theme to red.
/slip list
/slip fork 2
```

Open the new **TimeSlip** session in the sidebar. `/slip read color.txt` and `/slip state` should show blue there and red in the original. During protection the agent can use only the `timeslip` tool. `/slip off` restores host tools and can expose shared files again. DSH keeps separate sessions and has no **Make main** action. [See the three DSH screenshots](integrations/dsh/README.md#a-rewind-in-three-screenshots) · [DSH guide](integrations/dsh/README.md)

</details>

<details>
<summary><strong>Hermes CLI · Start a protected chat and search its history</strong></summary>

Choose the edition for your host. The [0.4.0 SDK candidate](integrations/hermes/README.md#sdk-install) runs its own review and history search. The [0.3.0 release](integrations/hermes/README.md#install-the-published-version) uses a private copy of the native Hermes environment. Both register `hermes timeslip`, so use separate profiles. There’s no automatic migration.

Run `hermes timeslip --chat transit` for a protected chat. Ordinary Hermes conversations keep their existing history.

Use `/slip list` to find a turn, `/slip fork 2` to try again before turn two, `/slip branches` to see attempts and `/slip back` to return. `/slip adopt` makes the current attempt main and keeps the old one.

`/slip state`, `/slip read NAME` and `/slip search WORDS` run locally. `/slip peek QUESTION` asks the model against a disposable copy with read-only tools, skips memory review and discards the turn. Both editions use the DeepSeek API. Model calls, including peek, can incur charges.

</details>

[Public packages](https://github.com/syin31437-collab/TimeSlip/releases/tag/multi-host-v0.3.0) · [SHA256SUMS](https://github.com/syin31437-collab/TimeSlip/releases/download/multi-host-v0.3.0/SHA256SUMS) · [Original QwenPaw discussion](https://github.com/agentscope-ai/QwenPaw/discussions/9467) · [1080p film](https://github.com/syin31437-collab/TimeSlip/releases/download/multi-host-v0.3.0/TimeSlip-1080p.en.mp4)

## Why not start a new chat?

On turn fourteen, I finally knew what I should have said on turn nine.

> “On my Mac trackpad I want to scroll a little, stop halfway between two screens and move back a few pixels.”

| Starting point | Useful turns | Failed turns | Starting file |
| --- | ---: | ---: | --- |
| Continue | 8 | 6 | Turn 14 |
| Fresh chat with the latest file | 0 | 0 | Turn 14 |
| Rewind before turn nine | 8 | 0 | Turn 8 |

I left three decisions out of the file on purpose. We’d agreed on a display name, a keyboard shortcut and the threshold for switching pages. All three lived in the first eight turns. Five of the next six attempts changed the file on disk.

With a fresh chat, I had to supply those decisions again. With the original chat, I had to explain the new idea alongside six rounds of old instructions. Rewinding let me ask the same question with the earlier decisions and the earlier file. [Here’s what changed in the results.](#the-trackpad-experiment)

## How it works

Choose **Try another way** under turn nine in QwenPaw. You can still read all fourteen turns in the original attempt. The new attempt starts with the first eight turns and their notes. What the agent can read next depends on the host and the tools you allow.

- **Python Core and QwenPaw** store each turn with a parent ID, file changes and a snapshot of the notes. To restore turn eight, replay the file changes along its path and read its notes. Core checks the revision before committing. QwenPaw stages changes until the reply completes.
- **DSH Web** calls `sessionController.fork` at the preceding turn boundary. It rejects a cut that would carry over queued input. The plugin rebuilds files and notes from successful `tool/result` events with `meta.timeslipV1` in the retained part of the log. A successful write can survive an interrupted turn. DSH runs without a separate Python service.
- **Hermes SDK 0.4.0** stores each turn with a parent ID and a snapshot of the private notes, preferences and managed text. The plugin searches only the selected path. Every ten saved turns by default, it reviews the chat before committing the snapshot. Other attempts remain in the unencrypted SQLite archive. Global Hermes memory, shell and MCP tools stay outside this chat. [SDK implementation](integrations/hermes/catalog/timeslip)
- **Hermes manual 0.3.0** gives each turn a fresh process and session ID. It restores `MEMORY.md`, `USER.md`, `state.db` with its full-text index, and managed files in a private Hermes home. The worker confines profile searches to that home and waits for any native memory review to finish before saving. [Worker](integrations/hermes/timeslip/worker.py) · [Snapshot code](integrations/hermes/timeslip/timeline.py)

**Where protection ends** · Each host keeps its own archive. TimeSlip restores only the state it manages. It cannot change model weights, erase provider logs or undo external actions. Host instructions, shared directories, other plugins, third-party memory and MCP services can still supply information. An authorized tool can bring an old fact back. Logical separation does not provide an OS sandbox or secure deletion.

If you emailed a customer on turn two, the customer still has the email.

## Python API

Run `python -m pip install .` from the repository root or install the [wheel](https://github.com/syin31437-collab/TimeSlip/releases/download/multi-host-v0.3.0/timeslip_agent_core-0.1.0-py3-none-any.whl). Python 3.10+, no runtime dependencies.

```python
from timeslip_core import Timeline

t = Timeline()
t.commit(t.context().revision, "Use a blue theme", "OK",
         files={"color.txt": "blue"}, memory={"theme": "blue"})
b = t.commit(t.context().revision, "Switch to red", "Switched to red",
             files={"color.txt": "red"}, memory={"theme": "red"})
t.change(t.context().revision, "fork", b)
view = t.context()
assert view.files["color.txt"] == view.memory["theme"] == "blue"
assert "red" not in str(view.messages)
assert b'"red"' in t.dump()
```

Use one [Timeline](timeslip_core/__init__.py) per chat in a single process. Build model input from `context()`. Commit with the revision you read **before** generation. A late result after a branch change raises `Refused`. Keep `attempts()` for the human UI and `dump()` for trusted persistence. Putting the dump in a prompt turns the last assertion into an incident report.

[Core tests](tests/test_core.py) · [DSH event replay](integrations/dsh/journal.js) · [QwenPaw adapter](integrations/qwenpaw/plugin/engine.py)

## TimeSlip Bench

Imagine planning a transit system with a budget of 100. After incident `OMEGA-739`, you cut it to 60 and allow buses only. Rewind to before the incident. This time, try 150 and a metro line.

**The incident is gone from history.**<br>
**It lives in `plan.txt` now.**

In a [DSH control run](bench/dsh-driver.mjs), a script saved the incident ID in the shared project directory. TimeSlip managed a separate file with the same name. Immediately after rewinding, before the agent made any new edits, we read both files. The table omits the [per-run test tags](bench/scenario.py).

| Right after rewinding | What came back |
| --- | --- |
| Test harness reads the shared `plan.txt` | `60 OMEGA-739` |
| Agent reads the managed `plan.txt` | `100` |
| Agent reads its budget note | `100` |

DSH exposes only the `timeslip` tool during protection. Re-enable host tools and the shared file is still there. To test for context pollution, we also inspected the requests sent to the model.

### DeepSeek Flash · four runs across three hosts

We recorded **48 outbound requests** across four runs, one per adapter. The two Hermes editions use different memory systems. The totals include memory review calls.

**All 25 requests after the fork retained the first turn’s test markers. None contained the discarded markers we searched for.** Returning to the original attempt still showed 60.

| TimeSlip adapter | Before fork | After fork | Discarded markers found | PASS / FAIL / UNVERIFIED |
| --- | ---: | ---: | ---: | ---: |
| QwenPaw 2.2.0 | 4 | 5 | 0/5 | 21 / 0 / 4 |
| DSH Web 0.2.0 | 7 | 5 | 0/5 | 22 / 0 / 4 |
| Hermes CLI 0.3.0 · native review | 6 | 8 | 0/8 | 39 / 0 / 4 |
| Hermes SDK 0.4.0 · plugin review | 6 | 7 | 0/7 | 39 / 0 / 4 |
| **Total** | **23** | **25** | **0/25** | **121 / 0 / 16** |

Both Hermes editions saved a request to call the user “Captain” with a random suffix. We checked that the preference existed before the fork. Otherwise, the agent could pass the test by never learning the name.

**What did the test miss?** In a separate offline replay, we inserted the old rule into a file read. The check caught `bus-only`, missed “only buses are allowed” and flagged “there is no bus-only rule.” [See the code and examples on DEV](https://dev.to/yin_shilin/i-built-a-rewind-button-for-ai-agents-now-how-do-i-know-it-worked-1bb6).

Each row covers a single scenario. Several checks can use the same request. These results can’t establish a leak rate or rule out paraphrases. Automatic context compression, external memory and provider-side caches remain unverified. The SDK run used instrumented services. A separate CLI smoke test is excluded from the counts.

[Four-run protocol](bench/catalog-audit.md) · [Checks and request digests](bench/catalog-live.json) · [Interactive article](https://syin31437-collab.github.io/TimeSlip/#essay)

<details>
<summary><strong>Scripted controls and earlier experiments</strong></summary>

The [earlier three-run audit](bench/deepseek.md) covered older builds and recorded [33 requests](bench/deepseek-results.json), 16 after the fork. One QwenPaw reply omitted the riverside path even though the request included it. Receiving a fact and using it are separate checks.

[TimeSlip Bench](bench/README.md) also runs the three hosts against local scripted models. We reran this check on the three bilingual plugins. The [recorded grades](bench/offline-three.json) matched, including the 10 checks left unverified. The separate [SDK replay](bench/catalog-offline.json) made 20 scripted calls, with 39 checks passed and four unverified.

| What we inspected | Calls | PASS | FAIL | UNVERIFIED |
| --- | ---: | ---: | ---: | ---: |
| QwenPaw requests at the local HTTP endpoint | 15 | 16 | 0 | 3 |
| DSH messages, tool definitions and model ID at adapter entry | 15 | 22 | 0 | 3 |
| Hermes requests, memory review, peek and history search | 20 | 39 | 0 | 4 |
| **Total** | **50** | **77** | **0** | **10** |

The DSH capture here happens before network serialization. The [live audit](bench/catalog-audit.md) inspects the outbound body. These counts measure assertions. A single request can satisfy several.

**Two earlier checks** · With QwenPaw plugin 2.1.3, a [Skill and read-only MCP lookup](docs/evidence.md#qwenpaw-adapter-213) returned a code that appeared in requests 6–9 of 11. It was absent from both requests after rewind. With an ordinary Hermes profile, the [diagnostic Skill](skills/timeslip-audit/SKILL.md) could [find a later record](bench/hermes.json) while the prompt still held the earlier memory snapshot. Reloading that profile exposed the newer notes and preferences. The probe checks explicit writes. It does not rewind a session or test Hermes' own `/rewind`.

</details>

### The trackpad experiment

We replayed one failed trajectory with TimeSlip 1.2.1 and DeepSeek Flash. We ran each path six times with the same revised prompt. Browser wheel events stood in for a physical trackpad.

| Path | Fixed scrolling | Kept all three chat-only decisions | Mean input tokens | Mean output tokens |
| --- | ---: | ---: | ---: | ---: |
| Continue | 6/6 | 6/6 | 30,008 | 14,216 |
| Fresh chat + latest file | 6/6 | 0/6 | 27,221 | 14,338 |
| Rewind | 6/6 | 6/6 | 29,775 | 11,186 |

**All 18 attempts fixed scrolling.** The file we gave the fresh chat contained none of the three decisions. We tried one follow-up on its first sample. Another 92 characters of background brought all three back. We didn't time the user.

When we also checked the existing features, continuing passed 3/6, a fresh chat passed 0/6 and rewinding passed 6/6. The entire gap between continuing and rewinding came down to how far PageDown moved. Drop that check and those two paths tie. [Results and scoring limits](docs/evidence.md#one-trackpad-task)

## Does rewinding save tokens?

In this task, rewinding used **1.06% fewer tokens on average** than continuing when we included the 264,934 tokens already spent exploring. Of the roughly 3,263 tokens separating the two averages, only 233 came from shorter inputs. Most of the difference came from shorter replies.

One task gives us little reason to expect that saving elsewhere. A fresh chat used the fewest input tokens. Its total excludes the extra follow-up. Token counts alone don't tell you the bill.

In theory, a clearer prompt could save three rounds of repairs. Keeping earlier decisions could spare the agent another pass through the project files. Either could reduce total token use. Carrying eight turns forward still costs context. We haven't measured cross-branch KV cache reuse, including whether any cached state from the abandoned continuation can help the new request.

<details>
<summary><strong>Build and run the tests</strong></summary>

```sh
python3 integrations/qwenpaw/build.py
node --check integrations/qwenpaw/plugin/index.js
python3 -m unittest discover -s tests -v
node --test tests/*.mjs
# In an environment with qwenpaw==2.3.1
python3 -m qwenpaw.plugins.check integrations/qwenpaw/plugin --runtime
```

</details>

---

<p align="center"><em>The agent lives in the present. The human has already been to the future.</em></p>

<p align="center">TimeSlip &nbsp;·&nbsp; <a href="LICENSE">Apache-2.0</a> &nbsp;·&nbsp; Alex</p>
