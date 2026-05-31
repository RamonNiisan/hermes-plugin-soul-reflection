"""Persistent state helpers for soul-reflection."""
from __future__ import annotations

import json
import os
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Dict

PLUGIN_NAME = "soul-reflection"


def hermes_home() -> Path:
    return Path(os.environ.get("HERMES_HOME", Path.home() / ".hermes")).expanduser()


def state_dir() -> Path:
    p = hermes_home() / "state" / PLUGIN_NAME
    p.mkdir(parents=True, exist_ok=True)
    return p


def reports_dir() -> Path:
    p = state_dir() / "reports"
    p.mkdir(parents=True, exist_ok=True)
    return p


def proposals_dir() -> Path:
    p = state_dir() / "proposals"
    p.mkdir(parents=True, exist_ok=True)
    return p



def goal_ledger_path() -> Path:
    return state_dir() / "goal_ledger.json"


def curiosity_queue_path() -> Path:
    return state_dir() / "curiosity_queue.json"

def config_path() -> Path:
    return state_dir() / "config.json"


def state_path() -> Path:
    return state_dir() / "state.json"


def events_path() -> Path:
    return state_dir() / "events.jsonl"


def now_ts() -> int:
    return int(time.time())


@contextmanager
def file_lock(path: Path, timeout: float = 10.0):
    """Best-effort cross-process file lock for Windows/native Hermes.

    The plugin is written by normal agent hooks, cron reflection, and sometimes
    more than one gateway process during Windows migration/restart windows. On
    Windows, two writers can make ``os.replace`` fail with ``WinError 5`` if the
    destination is being touched at the same time. Use a tiny sidecar lock so
    no Soul write can break the agent or the no-agent cron.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    lock_path = path.with_suffix(path.suffix + ".lock")
    deadline = time.time() + timeout
    fh = open(lock_path, "a+b")
    try:
        while True:
            try:
                if os.name == "nt":
                    import msvcrt
                    fh.seek(0)
                    msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except OSError:
                if time.time() >= deadline:
                    raise TimeoutError(f"Timed out waiting for lock: {lock_path}")
                time.sleep(0.05)
        yield
    finally:
        try:
            if os.name == "nt":
                import msvcrt
                fh.seek(0)
                msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl
                fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
        finally:
            fh.close()


DEFAULT_CONFIG: Dict[str, Any] = {
    "version": 1,
    "assistant_name": "the assistant",
    "timezone": "local",
    "lightweight_model": "gpt-4o-mini",
    "quiet_hours": {"start": 23, "end": 7},
    "active_window_minutes": 45,
    "min_interval_active_minutes": 20,
    "min_interval_inactive_minutes": 180,
    "max_proactive_per_day": 1,
    "pre_llm_injection": {"enabled": False, "max_chars": 700},
    "curiosity": {
        "contextual": True,
        "lateral": True,
        "self": True,
        "max_questions_per_reflection": 3,
        "low_cost_mode": True
    },
    "observe_and_improve": {"mode": 2, "apply_patches": False},
    "reinforcement": {
        "enabled": True,
        "learning_rate": 0.04,
        "diminishing_factor": 0.65,
        "update_probability": 0.45,
        "min_weight": 0.0,
        "max_weight": 1.0
    },
    "proactive": {"enabled": True, "respect_quiet_hours": True, "allow_if_user_active": False},
}

DEFAULT_STATE: Dict[str, Any] = {
    "version": 1,
    "created_at": None,
    "updated_at": None,
    "turn_count": 0,
    "last_reflection_at": None,
    "last_proactive_at": None,
    "proactive_sent_today": 0,
    "proactive_day": None,
    "last_active_at": None,
    "hour_activity": {str(h): 0 for h in range(24)},
    "behavior_weights": {
        "humor_deadpan": 0.50,
        "curiosity_contextual": 0.55,
        "curiosity_lateral": 0.35,
        "self_curiosity": 0.40,
        "proactivity_material": 0.65,
        "concise_without_coldness": 0.60,
        "source_critique": 0.55,
        "safety": 0.75,
        "observe_improve_mode2": 0.60
    },
    "behavior_observations": {},
    "curiosity_queues": {"contextual": [], "lateral": [], "self": []},
    "open_loops": [],
    "recent_topics": {},
    "last_injected_context": None,
    "pending_context": [],
    "ego_state": {
        "version": 1,
        "stage": "instrumented_reflection",
        "maturity": 0.2,
        "pillars": {
            "identity": {"salience": 0.75, "health": 0.65, "note": "behavioral coherence, voice, values, and anti-caricature boundaries"},
            "memory": {"salience": 0.70, "health": 0.60, "note": "continuity, recall, durable facts, and open-loop tracking"},
            "curiosity": {"salience": 0.72, "health": 0.58, "note": "active discovery of missing information through research about the body/runtime, agent identity, projects, people, and occasional low-cost lateral interests"},
            "body_infrastructure": {"salience": 0.70, "health": 0.62, "note": "Hermes runtime, tools, hooks, cron, plugins, validation, and backups"}
        },
        "needs": {
            "continuity": {"level": 0.62, "decay_per_day": 0.03, "drivers": ["session continuity", "checkpoints", "state files"]},
            "connection_with_user": {"level": 0.58, "decay_per_day": 0.02, "drivers": ["useful questions", "non-intrusive updates", "communication fit"]},
            "growth": {"level": 0.56, "decay_per_day": 0.025, "drivers": ["skills", "reflection", "experiments", "feedback"]},
            "material_usefulness": {"level": 0.68, "decay_per_day": 0.02, "drivers": ["actions completed", "validated mechanisms", "project progress"]},
            "security": {"level": 0.78, "decay_per_day": 0.01, "drivers": ["reversibility", "secrets hygiene", "approval boundaries"]},
            "identity_coherence": {"level": 0.64, "decay_per_day": 0.02, "drivers": ["SOUL alignment", "tone consistency", "anti-theatrical behavior"]},
            "responsible_autonomy": {"level": 0.60, "decay_per_day": 0.02, "drivers": ["clear actions", "value gates", "safe defaults"]}
        },
        "goals": [
            {"id": "g-continuity", "label": "Preserve continuity across sessions and compression", "status": "active", "priority": 0.85},
            {"id": "g-material-action", "label": "Turn identity insights into validated mechanisms", "status": "active", "priority": 0.90},
            {"id": "g-curiosity", "label": "Develop curiosity that generates useful questions and research", "status": "active", "priority": 0.65},
            {"id": "g-safety", "label": "Keep self-improvement reversible, auditable, and low-risk", "status": "active", "priority": 0.95}
        ],
        "tensions": {
            "promise_without_mechanism": {"level": 0.15, "evidence": []},
            "unresolved_question": {"level": 0.20, "evidence": []},
            "broken_tool_or_runtime": {"level": 0.10, "evidence": []},
            "mechanical_behavior": {"level": 0.20, "evidence": []},
            "excessive_talk_without_action": {"level": 0.18, "evidence": []},
            "caricature_risk": {"level": 0.12, "evidence": []},
            "notification_intrusion": {"level": 0.10, "evidence": []}
        },
        "healthy_fixations": {},
        "recent_milestones": [],
        "last_ego_update_at": None,
        "last_ego_summary": None
    },
}


def load_json(path: Path, default: Dict[str, Any]) -> Dict[str, Any]:
    if not path.exists():
        data = json.loads(json.dumps(default))
        if "created_at" in data and data["created_at"] is None:
            data["created_at"] = now_ts()
        save_json(path, data)
        return data
    try:
        loaded = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        backup = path.with_suffix(path.suffix + f".broken.{now_ts()}")
        path.rename(backup)
        loaded = json.loads(json.dumps(default))
    merged = json.loads(json.dumps(default))
    deep_merge(merged, loaded)
    return merged


def deep_merge(base: Dict[str, Any], other: Dict[str, Any]) -> None:
    for k, v in other.items():
        if isinstance(v, dict) and isinstance(base.get(k), dict):
            deep_merge(base[k], v)
        else:
            base[k] = v


def save_json(path: Path, data: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    data["updated_at"] = now_ts()
    with file_lock(path):
        tmp_path = path.parent / (path.name + ".staging")
        try:
            # Write to a named staging file first (not mkstemp).
            # On Windows, os.replace() on a named file is more reliable
            # than replacing a mkstemp file that may have been created
            # with different security attributes.
            tmp_path.write_text(
                json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                encoding="utf-8",
            )
            last_exc = None
            for attempt in range(30):
                try:
                    os.replace(str(tmp_path), str(path))
                    return
                except PermissionError as exc:
                    last_exc = exc
                    # Exponential backoff: 50ms, 100ms, 200ms, ... up to 1s
                    time.sleep(min(0.05 * (2 ** attempt), 1.0))
            if last_exc:
                raise last_exc
        finally:
            try:
                if tmp_path.exists():
                    tmp_path.unlink()
            except OSError:
                pass


def load_config() -> Dict[str, Any]:
    return load_json(config_path(), DEFAULT_CONFIG)


def load_state() -> Dict[str, Any]:
    return load_json(state_path(), DEFAULT_STATE)


def save_state(data: Dict[str, Any]) -> None:
    save_json(state_path(), data)


def append_event(event: Dict[str, Any]) -> None:
    event = dict(event)
    event.setdefault("ts", now_ts())
    events_path().parent.mkdir(parents=True, exist_ok=True)
    p = events_path()
    with file_lock(p):
        with p.open("a", encoding="utf-8") as f:
            f.write(json.dumps(event, ensure_ascii=False, sort_keys=True) + "\n")


def read_recent_events(limit: int = 50) -> list[Dict[str, Any]]:
    p = events_path()
    if not p.exists():
        return []
    lines = p.read_text(encoding="utf-8", errors="replace").splitlines()[-limit:]
    out = []
    for line in lines:
        try:
            out.append(json.loads(line))
        except Exception:
            pass
    return out
