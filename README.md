# Hermes Plugin: Soul Reflection

A proactive reflection layer for Hermes Agent that tracks behavioral signals, feedback loops, goals, and improvement proposals.

## Overview

This repository contains a Hermes Agent plugin designed for local-first agent workflows. It focuses on practical automation: explicit tool boundaries, inspectable state, deterministic behavior where possible, and small pieces that can be understood independently.

## Features

- Captures conversation and tool-use signals through Hermes hooks.
- Maintains local reflection state for goals, feedback weights, curiosity queues, and improvement proposals.
- Exposes explicit tools for status inspection, manual reflection, feedback, and next-action selection.
- Keeps risky self-improvement in proposal mode: it can suggest edits without applying them automatically.

## Tools

- `soul_reflect`
- `soul_status`
- `soul_feedback`
- `soul_propose_improvement`
- `soul_ego_status`
- `soul_goal`
- `soul_next`

## Architecture

- `__init__.py` registers Hermes tools, hooks, and slash commands.
- `engine.py` contains the reflection loop and value-gating logic.
- `state.py` handles local persistent state and cross-platform file locking.
- `schemas.py` and `tools.py` define tool schemas and handlers.
- `skills/soul-reflection/` contains the bundled operating skill.

## Configuration

State is stored under the Hermes home/plugin state directory. Most behavior is driven by local state and tool input; no external service is required for the core plugin.

## Installation

Clone the repository into your Hermes plugins directory or symlink it during development:

```bash
git clone https://github.com/RamonNiisan/hermes-plugin-soul-reflection.git
ln -s "$(pwd)/hermes-plugin-soul-reflection" "$HERMES_HOME/plugins/soul-reflection"
```

Restart Hermes after installing or changing plugins so the tool registry is rebuilt.

## Development

Run the basic validation checks before opening a pull request:

```bash
python -m compileall .
python scripts/security_scan.py .
```

## License

MIT. See [LICENSE](LICENSE).
