# Evidence and limits

[Original technical discussion and film](https://github.com/agentscope-ai/QwenPaw/discussions/9467)

## One trackpad task

An exploratory experiment with an earlier TimeSlip build (1.2.1) used one failed website-editing trajectory, one revised prompt and DeepSeek Flash. There were six samples per recovery path. The three decisions existed only in the earlier chat.

| Path | Fixed scrolling | Retained all three decisions |
| --- | ---: | ---: |
| Continue correcting | 6/6 | 6/6 |
| Fresh chat with the latest file | 6/6 | 0/6 |
| Rewind and revise | 6/6 | 6/6 |

The trajectory had eight earlier turns (including three scripted decisions), six unsuccessful repair attempts and five changes written to disk. The three decisions were a display name, a shortcut and a navigation threshold. The improved prompt asked for continuous scrolling, stopping between screens and easily reversing direction.

A stricter check also required all original functionality. The scores were 3/6, 0/6 and 6/6 respectively. The entire difference between continuing and rewinding came from PageDown moving less than a full viewport in three samples. Dropping that check removes the observed gap.

Mean token totals for recovery alone were 44,224, 41,559 and 40,961. Relative to continuing, the average decrease for rewinding including shared exploration was (44,224 − 40,961) / (264,934 + 44,224) ≈ 1.06%. This is token volume, not a bill. The fresh-chat mean excludes the extra follow-up.

The first fresh-chat sample needed 92 more characters to recover the decisions. We did not time human effort. All paths fixed scrolling. One task with repeated sampling cannot establish a general speed, accuracy or token advantage. Browser wheel events are a proxy for a physical trackpad.

## QwenPaw adapter 2.1.3

A separate DeepSeek run used a synthetic museum catalog, a Skill and a read-only MCP lookup. Across 11 outbound requests the second attempt's lookup code appeared in requests 6–9 and was absent in 10–11 after rewind. The earlier file and dedicated budget value were restored. Two other instructions were never written into the file or memory, so their absence only tested the conversation path. No claim is made about provider caches or the external catalog.

These historical observations are separate from the offline tests here. Private prompts, raw traffic and user sessions are excluded from this repository.
