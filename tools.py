"""Tool handlers for soul-reflection."""
from __future__ import annotations

import json
from .engine import load_curiosity_queue, load_goal_ledger, next_soul_action, propose_improvement, run_reflection, _reinforce
from .state import load_config, load_state, read_recent_events, save_state, state_dir


def _json(data):
    return json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True)


def soul_reflect(args: dict, **kwargs) -> str:
    try:
        result = run_reflection(
            focus=(args or {}).get("focus", ""),
            force=bool((args or {}).get("force", False)),
            dry_run=bool((args or {}).get("dry_run", False)),
        )
        return _json(result)
    except Exception as exc:
        return _json({"success": False, "error": str(exc)})


def soul_status(args: dict, **kwargs) -> str:
    try:
        state = load_state()
        cfg = load_config()
        events = read_recent_events(10)
        summary = {
            "success": True,
            "state_dir": str(state_dir()),
            "turn_count": state.get("turn_count"),
            "last_reflection_at": state.get("last_reflection_at"),
            "last_proactive_at": state.get("last_proactive_at"),
            "behavior_weights": state.get("behavior_weights", {}),
            "curiosity_counts": {k: len(v) for k, v in state.get("curiosity_queues", {}).items()},
            "open_loops": len(state.get("open_loops", [])),
            "quiet_hours": cfg.get("quiet_hours"),
            "lightweight_model": cfg.get("lightweight_model"),
            "recent_events": events,
        }
        return _json(summary)
    except Exception as exc:
        return _json({"success": False, "error": str(exc)})


def soul_feedback(args: dict, **kwargs) -> str:
    try:
        args = args or {}
        behavior = args.get("behavior", "general_helpfulness")
        signal = args.get("signal", "neutral")
        context = args.get("context", "")
        note = args.get("note", "")
        state = load_state()
        _reinforce(state, f"{behavior} {note}", signal, context=context)
        save_state(state)
        return _json({"success": True, "behavior": behavior, "signal": signal, "weight": state.get("behavior_weights", {}).get(behavior)})
    except Exception as exc:
        return _json({"success": False, "error": str(exc)})


def soul_propose_improvement(args: dict, **kwargs) -> str:
    try:
        args = args or {}
        result = propose_improvement(
            target=args.get("target", "unknown"),
            problem=args.get("problem", "unspecified problem"),
            evidence=args.get("evidence", ""),
        )
        return _json({"success": True, **result})
    except Exception as exc:
        return _json({"success": False, "error": str(exc)})



def soul_ego_status(args: dict, **kwargs) -> str:
    try:
        state = load_state()
        ego = state.get("ego_state", {})
        return _json({"success": True, "state_dir": str(state_dir()), "ego_state": ego})
    except Exception as exc:
        return _json({"success": False, "error": str(exc)})


def soul_goal(args: dict, **kwargs) -> str:
    """Return the current operating goal for proactive soul development."""
    try:
        return _json({
            "success": True,
            "goal": "Make Soul Reflection an operational metacognition system, not a raw introspection report.",
            "expected_outputs": [
                "valuable proactive messages only when there is an insight, risk, opportunity, action, or decision request",
                "self-development across identity, memory, curiosity, and body/infrastructure",
                "curiosity-driven discovery of information the assistant does not yet have",
                "reflection that becomes mechanisms, patches, skills, checks, or saved knowledge",
                "human-readable messages with conclusions instead of telemetry",
                "observable growth over time",
            ],
            "current_gap": "The plugin mostly senses and records; it needs an agentic research/action loop and a delivery formatter.",
            "next_mechanisms": [
                "structured reflection evaluator",
                "curiosity research queue",
                "goal ledger with scoring",
                "mechanism/action planner",
                "message-card delivery gate",
                "soul_next command for low-risk next action selection",
                "goal_ledger.json and curiosity_queue.json as material state",
            ],
        })
    except Exception as exc:
        return _json({"success": False, "error": str(exc)})


def soul_next(args: dict, **kwargs) -> str:
    """Return the next concrete low-risk Soul development action."""
    try:
        action = next_soul_action()
        return _json({"success": True, **action})
    except Exception as exc:
        return _json({"success": False, "error": str(exc)})


def soul_goal_ledger(args: dict, **kwargs) -> str:
    """Return the goal ledger and materialized curiosity queue."""
    try:
        return _json({
            "success": True,
            "goal_ledger": load_goal_ledger(),
            "curiosity_queue": load_curiosity_queue(),
        })
    except Exception as exc:
        return _json({"success": False, "error": str(exc)})
