# TimeSlip

**Rewind an agent to just before a prompt. Keep the decisions you made earlier and try a different instruction.**

[中文说明](README.zh-CN.md) · [60-second film](https://github.com/user-attachments/assets/6fd7bbc8-5016-4293-8053-ef76c0b38c9a) · [QwenPaw marketplace](https://platform.agentscope.io/plugins/timeslip) · [Experiment notes](docs/evidence.md)

Suppose you agreed on a design in eight turns, then spent six trying an approach that didn't work. A new chat needs the brief again. The old chat has six turns of misleading context. TimeSlip lets you pick the first instruction you would change.

```text
A   Keep the riverside path. Budget 100.
├─ B    Budget 60. Cancel the metro.        ← still available to you
└─ B′   Budget 150. Plan a new route.       ← agent sees A and B′
```

A saved attempt stays available to the person using the plugin. Only the selected path contributes protected conversation, explicit memory and managed text files to the next turn.

## Try it in QwenPaw

Install [TimeSlip 2.1.3](https://platform.agentscope.io/plugins/timeslip) and enable protection in a **new chat**. Tested with QwenPaw 2.3.1 on macOS. Use a configured tool-capable model. The current UI is in Chinese.

1. Say “Our event is called Tides. Address guests as neighbours.”
2. Say “Try Neon Night instead. Call them VIPs.”
3. Under the second message choose **从这句重说** (rewind before sending). Replace the draft with “Use our original event name and greeting. Invite them for Saturday.”
4. Open **尝试** to revisit the original. **另试一次** branches. **采用** makes an attempt the main one and retains the previous main attempt.

[Full instructions and tool permissions](integrations/qwenpaw/plugin/README.md)

## How it works

Each turn records a parent, an explicit memory snapshot and file changes. The active tip determines which parents the adapter reads. Switching attempts invalidates temporary tool access. A host adapter controls how the selected context reaches the model.

Protection begins when enabled. The QwenPaw adapter uses dedicated memory and UTF-8 text files. A timeline is a local logical separation inside plugin storage. Remote services, global memory, downloads, real-world actions, provider caches and arbitrary host files are outside its control. Re-authorizing an external tool may return information from an earlier attempt.

## Build and check

From the repository root with Python 3.12 and Node.js:

```sh
python3 integrations/qwenpaw/build.py
node --check integrations/qwenpaw/plugin/index.js
python3 -m unittest discover -s tests -v
# In a Python environment with qwenpaw==2.3.1
python3 -m qwenpaw.plugins.check integrations/qwenpaw/plugin --runtime
```

The ZIP and checksum are written to `dist/`. Install the ZIP through plugin management. The build uses an explicit allowlist. Never send us your account credentials, private sessions or raw model traffic.

## License

[Apache-2.0](LICENSE) · Alex
