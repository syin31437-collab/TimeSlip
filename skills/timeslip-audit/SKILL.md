---
name: timeslip-audit
description: "Check whether synthetic memories survive a context reset in Hermes, comparing a shared profile with a pre-change snapshot. Local diagnostic only."
version: 0.1.0
author: Alex
license: Apache-2.0
platforms: [macos, linux]
metadata:
  hermes:
    tags: [TimeSlip, Memory, Testing, Context]
---

# TimeSlip memory audit

Use when the user wants to understand the memory boundary of Hermes before building a rewind integration. This is a diagnostic. It cannot rewind your current chat.

1. Locate a trusted local Hermes Agent installation and its Python interpreter. For a source install, the Python executable is typically in the installation's venv/bin directory.
2. Use the skill directory reported by the host. Run the bundled [probe](scripts/probe.py) with the Hermes Python interpreter and pass the path of that trusted Hermes source installation as its only argument. The script creates disposable homes and makes explicit synthetic writes. Never pass a real profile, credentials or a real conversation as input. If the script or required modules are missing, report UNVERIFIED.
3. Compare the frozen prompt, a newly loaded prompt and the session search results. Report observations separately for agent notes, user preferences and searchable history. The shared profile is a positive control. A result there is expected. The second profile is a copy made **before** the test writes.
4. Explain that automatic memory extraction, actual provider traffic, external memory providers and the native /rewind command remain untested. Do not modify user memory to get a cleaner result.
