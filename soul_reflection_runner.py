"""Standalone runner entry for soul-reflection scripts."""
from __future__ import annotations
import argparse
import importlib.util
import json
import sys
from pathlib import Path


def _load_engine(plugin_dir: Path):
    # Import package by synthetic name from __init__ path to make relative imports work.
    package_name = "soul_reflection_runtime"
    init_path = plugin_dir / "__init__.py"
    spec = importlib.util.spec_from_file_location(package_name, init_path, submodule_search_locations=[str(plugin_dir)])
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot load plugin from {plugin_dir}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[package_name] = module
    spec.loader.exec_module(module)
    engine = __import__(package_name + ".engine", fromlist=["run_reflection"])
    return engine


def run(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Run Soul Reflection cycle")
    parser.add_argument("--focus", default="", help="Reflection focus")
    parser.add_argument("--force", action="store_true", help="Bypass timing gate")
    parser.add_argument("--dry-run", action="store_true", help="Preview only")
    parser.add_argument("--print-json", action="store_true", help="Print JSON instead of deliverable text")
    parser.add_argument("--plugin-dir", default=str(Path(__file__).resolve().parent), help="Plugin directory")
    args = parser.parse_args(argv)
    plugin_dir = Path(args.plugin_dir).resolve()
    engine = _load_engine(plugin_dir)
    result = engine.run_reflection(focus=args.focus, force=args.force, dry_run=args.dry_run)
    if args.print_json:
        print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
        return 0
    # no_agent cron semantics: empty stdout = silent. Print only if notify is true.
    if result.get("notify"):
        print(result.get("report", "").strip())
    return 0
