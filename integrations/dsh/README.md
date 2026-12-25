# TimeSlip for DeepSeek Harness

A DSH Web plugin for trying a different prompt with the earlier chat, text files and notes. The original session stays in the sidebar. Tested on macOS with @deepseek-ai/dsh 0.3.0-rc.4, Node 24.22.3 and pnpm 10.34.10. Other releases, desktop and TUI are unverified.

[See the rewind in three screenshots](#a-rewind-in-three-screenshots) · [Install 0.2.0](#published-version)

## Language in the 0.2.0 release

Run `/slip lang` to check the current setting, even before `/slip on`. Use `/slip lang en` for English, `/slip lang zh` for Simplified Chinese and `/slip lang auto` to follow DSH again. The preference belongs to the Web profile. An explicit DSH language takes precedence over the browser in auto mode. When DSH follows the browser, the latest connected owner to report a language sets the profile fallback. Before a browser connects, the server locale is used. Other languages fall back to English. Earlier command results and session titles keep their original wording.

默认跟随 DSH，可用 `/slip lang zh` 切到简体中文，`/slip lang en` 切到英文，`/slip lang auto` 恢复跟随。设置保存在当前 Web 配置中。

## Published version

Download [dsh-timeslip-0.2.0.tgz](https://github.com/syin31437-collab/TimeSlip/releases/download/multi-host-v0.3.0/dsh-timeslip-0.2.0.tgz). Run these commands in the directory containing the archive with the matching DSH CLI on PATH. Restart the Web host if it was already running.

```sh
dsh --version
dsh plugin --profile web add "$PWD/dsh-timeslip-0.2.0.tgz"
dsh web
```

Use a fresh chat with a tool-capable model. Send each line separately, waiting for completion.

```text
/slip on
Write 100 to plan.txt and remember 100 under budget. Use the timeslip tool for both.
Write 60 to plan.txt and change the budget note to 60.
/slip state
/slip read plan.txt
/slip list
/slip fork 2
```

Open **TimeSlip · before turn 2 · …** or **TimeSlip · 第 2 轮之前 · …** in the sidebar. Check `/slip state` and `/slip read plan.txt` again. If both writes succeeded, expect 100 in the new session and 60 in the original. A model can skip a requested tool call. Inspect the tool results before drawing conclusions.

- Numbering begins at `/slip on`. A fork cuts **before** the selected protected user turn, including any steering inputs in that turn. Cuts with queued inputs are refused. Wait until idle before running commands.
- `/slip off` restores ordinary tool availability. Switching protection on again starts a new list. Earlier TimeSlip data persists in this session. Use a fresh chat for an empty store.
- The plugin replays successful `timeslip` tool receipts in the session prefix. Mutations are committed per tool, so an interrupted turn can retain earlier completed writes. Read a write on a later model step. The tool supports `state`, `read`, `write`, `remove`, `remember` and `forget`. Up to 128 files of 128 KiB each, 64 notes of 4 KiB each, 4 MiB combined serialized state. Text only.
- During protection the agent tool registry is restricted to `timeslip`. No shell, MCP or host file tools. Only managed text and notes follow the fork. The real working directory is still shared. Host commands, other plugins, injected context, external services, raw event logs and global memory can lie outside this policy. Disabling the plugin removes its restrictions.
- This version uses native sibling sessions. Pick either in the sidebar. It does not implement QwenPaw's adopt or undo actions. It provides logical separation within a trusted host. Do not put secrets in the session log.

To build from source, run `npm pack --ignore-scripts` in this directory and install `dsh-timeslip-0.2.0.tgz` with the same command. Source, Bench and limitations are in [TimeSlip](https://github.com/syin31437-collab/TimeSlip).

## A rewind in three screenshots

Captured in DSH Web 0.3.0-rc.4 with TimeSlip 0.2.0 and DeepSeek Flash. These three frames follow one session and its fork. They show the visible state. The [request-level audit](../../bench/catalog-audit.md) used a separate run.

**1 · Save the plan.** After `/slip on`, the agent saves a budget of 100 in both `plan.txt` and a private note. The riverside path stays.

![The original conversation with the riverside path and a budget of 100 in the file and note](screenshots/01-riverside.jpg)

**2 · Change the rules.** The same chat now has 60 in the note. The file also records the bus restriction and incident `OMEGA-739`.

![DSH shows the new budget of 60, the buses-only rule and the incident in plan.txt](screenshots/02-incident.jpg)

**3 · Run `/slip fork 2`.** Open the new session in the sidebar. Ask what the budget is and which decision to keep, without supplying either answer. Both the file and note show 100 again. The original session still has 60.

![Two sessions in the sidebar. The new attempt returns 100 and keeps the riverside path.](screenshots/03-rewind.jpg)
