#!/usr/bin/env python3
"""Run a Soul Reflection cycle outside the Hermes agent loop.

Designed for cron/no_agent use. It prints nothing when the plugin's value/timing
gate decides to stay silent; non-empty stdout is safe to deliver.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

# Make this script work both from plugin/scripts and ~/.hermes/scripts wrappers.
plugin_dir = Path(__file__).resolve().parents[1]
if str(plugin_dir) not in sys.path:
    sys.path.insert(0, str(plugin_dir))

from soul_reflection_runner import run  # type: ignore

if __name__ == "__main__":
    raise SystemExit(run())
