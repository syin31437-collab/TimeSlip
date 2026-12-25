# TimeSlip for Hermes CLI

Rewind a protected conversation to just before a prompt. The new attempt starts with the earlier messages, project notes, preferences and text files. You can still open the original attempt.

This edition uses the public Hermes SDK on Hermes Agent 1.1.1 or later. It adds one command, `hermes timeslip`. It opens a separate DeepSeek chat. Ordinary Hermes sessions, memory and history are untouched. The older Hermes 0.17 adapter uses the same plugin name and a different storage format. Keep them in separate profiles. There is no automatic import.

## Try it

With this plugin installed and enabled in a dedicated profile, run

```sh
hermes timeslip --chat transit --ask '/slip help'
hermes timeslip --chat transit
```

Local commands work offline. Configure `DEEPSEEK_API_KEY` through Hermes in the same profile before sending a prompt. DeepSeek usage is billable. The default model is `deepseek-flash`. Use `--model` to select a compatible DeepSeek model with tool calling.

1. Ask it to remember a budget of 100 and write `100` to `plan.txt`.
2. Ask it to change both to 60 and add a bus-only rule.
3. Run `/slip list`, then `/slip fork 2`. Turn 2 is excluded.
4. Check `/slip state` and `/slip read plan.txt`. Ask your revised question.
5. Use `/slip branches` and `/slip switch main` to compare attempts. On an alternative, `/slip adopt` promotes it and exchanges its name with the old main. `/slip back` switches to the previous attempt.

`/slip search WORDS` searches messages on the active path. `/slip peek QUESTION` asks a **paid** read-only question without adding a turn. `/slip lang auto` follows the profile's `display.language` setting. Choose `en` or `zh` to override it. Use `/exit` to quit. In scripts use `--ask` for one command or prompt. Avoid sensitive text on command lines because shells may save it.

## Isolation and limits

Each chat has its own SQLite database under the plugin data directory. Each turn stores a parent ID and a snapshot of private notes, preferences and managed text. A new attempt points at the previous turn. The model only receives the current chain. Tool dispatch has no function for switching attempts. Searches use literal substring matching over this chain, including browsing and opening a result by ID. The eight most recent matches are the default. A guessed ID cannot open an abandoned turn.

Every 10 saved turns by default (`--review-every N`), a synchronous second pass can edit notes and preferences. It cannot search or edit files. The reply and snapshot commit together after the review finishes. A failed request or a concurrent change of attempt prevents that commit. The plugin implements its own review and search. It does not connect Hermes' global memory curator, native session database, shell, MCP, skills or third-party memory providers.

Managed files are UTF-8 text values, up to 128 KiB each, 128 names and 4 MiB of serialized file data per snapshot. No project directory is mounted. The full selected conversation is sent on each turn. A long chat can hit the model's context limit. There is no automatic compression or guaranteed token saving.

## Data and permissions

- The plugin reads the host language, its own state and archive, and a DeepSeek key through the Hermes secrets service. It requests no access to other credential stores or workspace files.
- Only submitted prompts, including `peek`, trigger network requests. The SDK sends the selected conversation, notes, tool definitions and any requested tool results, including text contents, to `https://api.deepseek.com/v1/chat/completions`. Tool continuations and reviews can add paid requests. Credentials are used for authorization and are never saved by TimeSlip.
- Local snapshots are **unencrypted**. Old attempts stay on disk. Anyone with access to that profile can read them. A rewind cannot erase prior requests at the provider, revoke a disclosure, or undo outside actions.
- No shell execution, background service, telemetry, self-update, native session import or automatic archive expiry. Host policies still apply.

## 中文速览

在独立的 Hermes 配置中启用插件，用 `hermes timeslip --chat transit` 进入专属对话。输入 `/slip lang zh` 切换中文。`/slip fork 2` 回到第二句发送之前，`/slip branches` 查看尝试，`/slip adopt` 采用当前尝试并保留原主线，`/slip back` 返回。

这个版本只处理专属对话、偏好、项目记忆和受管文本。提炼与检索由插件完成，不会接管普通 Hermes 会话。存档在本机明文保存。发送提问、只读提问和自动提炼都会调用 DeepSeek 并可能产生费用。无法撤销已发出的请求或外部操作。
