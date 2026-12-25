# TimeSlip for Hermes Agent

**Use one edition per Hermes profile.** Both register `hermes timeslip`. They use different storage formats and do not import each other’s history.

| Tested on macOS | TimeSlip version | What follows the selected conversation |
| --- | --- | --- |
| Hermes Agent 1.1.1 | [0.4.0 SDK candidate](#sdk-install) · [catalog PR #176275](https://github.com/NousResearch/hermes-agent/pull/176275) | Private notes, preferences, managed text and literal search over the selected turns |
| Hermes Agent 0.17.0 | [0.3.0 manual release](#install-the-published-version) | A disposable native profile, including its memory review, full-text index and managed files |

## SDK install

**0.4.0 has been submitted for catalog review.** The [GitHub release](https://github.com/syin31437-collab/TimeSlip/releases/tag/multi-host-v0.3.0) still contains 0.3.0. You can try the exact source submitted for review from a full clone of [TimeSlip](https://github.com/syin31437-collab/TimeSlip). Use Hermes Agent 1.1.1 in a fresh, dedicated profile. From the repository root, run this in Bash or Zsh.

```sh
(
  set -eo pipefail
  plugins="${HERMES_HOME:-$HOME/.hermes}/plugins"
  mkdir -p "$plugins"
  if [ -e "$plugins/timeslip" ] || [ -L "$plugins/timeslip" ]; then
    echo "TimeSlip already exists here. Choose a different Hermes profile." >&2
    exit 1
  fi
  git archive f52836859b015a81546c65dc0f542c5ac5c3f19b:integrations/hermes/catalog timeslip | tar -x -C "$plugins"
  hermes plugins enable timeslip
  hermes timeslip --chat transit --ask '/slip branches'
)
```

A fresh chat prints `* main · start` without calling a model. To chat, configure `DEEPSEEK_API_KEY` through Hermes in that profile and run `hermes timeslip --chat transit`. Prompts, read-only questions and memory reviews can incur charges.

This edition runs its own memory review every ten saved turns by default. It searches only the selected path and stores the archive in a local, unencrypted SQLite database. Ordinary Hermes chats and global memory stay outside the plugin. No workspace, MCP or shell access. [Commands and limits](catalog/timeslip/README.md) · [Comparison with the manual release](../../bench/catalog-audit.md)

## Manual release for Hermes Agent 0.17.0

This plugin registers **`hermes timeslip`**. Start an isolated conversation, fork before a prompt, switch attempts, search history and promote a result. Each attempt has its own native Hermes notes, user profile, searchable SQLite history and managed UTF-8 files. Existing unprotected sessions are left alone.

Tested with the macOS source installation of Hermes Agent 0.17.0 and DeepSeek Flash. This version uses the native CLI plugin API and depends on the memory review and SessionDB interfaces in that version. Other builds, Windows, Desktop, Gateway and Hermes' own `/rewind` are unverified.

## Language in the 0.3.0 release

TimeSlip uses the Hermes interface language (`HERMES_LANGUAGE`, then `display.language`) and falls back to English. Run `/slip lang` to check, `/slip lang zh` or `/slip lang en` to override and `/slip lang auto` to follow Hermes again. You can also start with `hermes timeslip --lang en`. The choice applies across chats in this Hermes profile. It stays out of the worker and saved turns. File contents, model replies, branch identifiers and structured output keep their original values.

默认跟随 Hermes 界面语言，可用 `/slip lang zh` 切到简体中文，`/slip lang en` 切到英文，`/slip lang auto` 恢复跟随。设置跨对话保留。

## Install the published version

Download [hermes-timeslip-0.3.0.zip](https://github.com/syin31437-collab/TimeSlip/releases/download/multi-host-v0.3.0/hermes-timeslip-0.3.0.zip) and run the following from the download directory. Select the same Hermes profile for installation and use. This ZIP is a manual install from GitHub. The plugin depends on Hermes 0.17.0 internals and is not listed in the Hermes catalog. The snippet leaves an existing plugin directory untouched. To try 0.3.0 alongside an older version, use a fresh profile.

```sh
plugins="${HERMES_HOME:-$HOME/.hermes}/plugins"
mkdir -p "$plugins"
if test ! -e "$plugins/timeslip"; then
  unzip -n hermes-timeslip-0.3.0.zip -d "$plugins" &&
  hermes plugins enable timeslip
fi
hermes timeslip --chat transit --ask '/slip branches'
```

The last command is local and should print `* main · start` for a new chat. Configure the official DeepSeek provider or set `DEEPSEEK_API_KEY` securely before chatting. This plugin sends prompts to the official DeepSeek API. It does not automatically use your other providers, local models or custom base URLs. The optional `--model` flag selects a DeepSeek model ID.

```sh
hermes timeslip --chat transit
```

Send these lines separately. Wait for the tool calls to complete.

```text
Use the timeslip tool to write 100 to plan.txt. Remember that the transit budget is 100.
Temporarily change the budget to 60 in the file and notes.
/slip list
/slip fork 2
/slip state
/slip read plan.txt
/slip peek Read the project notes and file. What budget do you see?
Set the transit budget to 150. Update the file and the notes.
/slip adopt
/slip back
/slip branches
```

`/slip fork N` creates a new attempt immediately **before** turn N. `/slip switch NAME` selects one by name. `/slip adopt` swaps the current attempt with main, preserving the old main. `/slip back` returns to the previous attempt. `/exit` leaves the store in place. Use `--chat` with a different name for an empty conversation.

`/slip state`, `/slip read NAME` and `/slip search WORDS` run locally. `/slip peek QUESTION` runs a paid inference against a disposable copy. It exposes read operations and session search, disables background review and discards the entire turn. A normal language request to “just look” does not itself enforce this policy.

## What survives a fork

Each accepted prompt uses a new Hermes session ID in an isolated child process. Earlier selected questions and final answers form its conversational prefix. Native tools can retrieve previous turns within that prefix. The child sees an isolated HOME and HERMES_HOME. Its default profile lookup root must match the restored store. A failed ID lookup can scan profiles there, but other attempts are kept outside the child profile tree.

At the native review interval (10 turns by default, `--review-every 2` in the Bench), Hermes decides which facts to extract. A completion barrier waits for the reviewer before taking a consistent SQLite backup. “Review ran” indicates that the reviewer returned. It can elect to save nothing. A revision check rejects late results if the active branch changed.

The parent stores immutable snapshots under `$HERMES_HOME/timeslip/v1/<chat>`. The allowlist includes `state.db` with its search index, `memories/MEMORY.md`, `memories/USER.md` and `managed.json`. Snapshots are compressed, unencrypted and retained until you remove the store. Disk use can grow quickly. Use a trusted machine and back up before removing anything.

Only native memory, session search and managed text tools are exposed. No shell, unrestricted file access, external memory plugins, MCP, profile imports, automatic skill updates or context compression. This is logical state isolation inside a trusted installation. External API effects and logs are outside the snapshot. Long histories may hit model limits.

[Live and local tests](../../bench/README.md) · [Earlier diagnostic Skill](../../skills/timeslip-audit/SKILL.md)
