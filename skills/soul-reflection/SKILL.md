---
name: soul-reflection
description: Use the Soul Reflection plugin safely: proactive reflection, reinforcement, curiosity queues, and observe-and-improve Mode 2.
---

# Soul Reflection Plugin

Use this skill when operating the `soul-reflection` plugin.

## Safety defaults

- Mode 2 only proposes patches; it must not apply them.
- Proactive messages require value and timing gates.
- Quiet hours are respected unless the user is actively conversing.
- Reinforcement updates are intermittent and bounded.
- Curiosity should prefer low-cost questions/research and avoid notification spam.

## Useful commands

- `/soul-status` — status.
- `/soul-reflect overnight tasks` — run a focused reflection.

## Tool pattern

Call `soul_reflect` with a specific focus and inspect `notify`, `reason`, and `report_path`.
