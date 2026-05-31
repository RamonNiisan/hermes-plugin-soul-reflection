"""Core reflection engine for soul-reflection."""
from __future__ import annotations

import hashlib
import json
import random
import re
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Tuple

from .state import (
    append_event, curiosity_queue_path, goal_ledger_path, load_config, load_state, now_ts,
    proposals_dir, read_recent_events, reports_dir, save_json, save_state,
)

_POSITIVE = re.compile(r"\b(gostei|amei|perfeito|boa|bom|ótimo|otimo|excelente|é isso|e isso|funcionou|correto|good|great|nice|perfect)\b", re.I)
_NEGATIVE = re.compile(r"\b(não gostei|nao gostei|corrija|correção|correcao|errado|não faça|nao faça|ruim|bad|wrong|fix this)\b", re.I)
_QUESTION = re.compile(r"\?|\b(como|por que|porque|quando|onde|qual|quais|será|sera|could|why|how|what|when|where)\b", re.I)
_PROMISE = re.compile(r"\b(vou|iremos|posso|depois|amanhã|amanha|lembrar|prometo|will|later|tomorrow)\b", re.I)
_TASK = re.compile(r"\b(tarefa|madrugada|cron|implementar|validar|projeto|plugin|github|linkedin|test|build|deploy|overnight|task)\b", re.I)
_SOURCE_CRITIQUE = re.compile(r"\b(fonte|evidência|evidencia|verificar|validar|assumindo|contradição|contradicao|source|evidence|verify|assumption)\b", re.I)
_IDENTITY = re.compile(r"\b(identidade|personalidade|curiosidade|humor|autocrítica|autocritica|soul|ego|self|identity|personality|curiosity)\b", re.I)


def _truncate(text: str, limit: int = 1200) -> str:
    text = (text or "").strip()
    if len(text) <= limit:
        return text
    return text[: limit - 1].rstrip() + "…"


def _hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8", errors="ignore")).hexdigest()[:12]


def _local_hour() -> int:
    return datetime.now().hour


def _today_key() -> str:
    return datetime.now().strftime("%Y-%m-%d")


def _extract_topics(text: str) -> List[str]:
    words = re.findall(r"[A-Za-zÀ-ÿ0-9][A-Za-zÀ-ÿ0-9_.-]{2,}", text.lower())
    stop = {"que", "para", "com", "uma", "não", "nao", "isso", "esse", "essa", "the", "and", "you", "this", "that", "como", "sobre", "mais", "por", "das", "dos", "from", "have", "will"}
    topics = []
    for w in words:
        if w in stop or len(w) < 4:
            continue
        if w not in topics:
            topics.append(w)
    return topics[:12]


def _is_low_value_loop_summary(summary: str) -> bool:
    s = (summary or "").strip()
    if not s:
        return True
    low_patterns = [
        r"^\[User\]\s*(ja|já) falei\??$",
        r"^\[User\]\s*faça isso\??$",
        r"^\[User\]\s*Pronto$",
        r"^work kanban task t_[a-f0-9]+$",
    ]
    if any(re.search(p, s, re.I) for p in low_patterns):
        return True
    if s.startswith("[IMPORTANT: The user has invoked"):
        return True
    if s.startswith("[IMPORTANT: You are running as a scheduled cron job"):
        return True
    # Very short acknowledgements or fragments are not actionable curiosity seeds.
    plain = re.sub(r"^\[[^\]]+\]", "", s).strip()
    if len(plain) < 18 and not "?" in plain:
        return True
    return False


def _behavior_from_text(text: str) -> List[str]:
    behaviors = []
    if re.search(r"humor|piada|ironia|engraç|sarcas|deadpan", text, re.I):
        behaviors.append("humor_deadpan")
    if re.search(r"curios", text, re.I):
        behaviors.extend(["curiosity_contextual", "curiosity_lateral", "self_curiosity"])
    if re.search(r"proativ|ação|acao|material|mecanismo", text, re.I):
        behaviors.append("proactivity_material")
    if re.search(r"conciso|curto|direto", text, re.I):
        behaviors.append("concise_without_coldness")
    if re.search(r"fonte|critica|crítica|validar|evid", text, re.I):
        behaviors.append("source_critique")
    if re.search(r"seguran|risco|aprovação|aprovacao", text, re.I):
        behaviors.append("safety")
    if not behaviors:
        behaviors.append("general_helpfulness")
    return list(dict.fromkeys(behaviors))


def _clamp(value: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, round(float(value), 4)))


GOAL_AXES = {
    "proactivity_value": "Proatividade com valor",
    "self_development": "Autodesenvolvimento baseado em identidade, memória e corpo/infraestrutura",
    "active_curiosity": "Curiosidade ativa para descobrir informações ausentes",
    "reflection_to_mechanism": "Reflexão que vira mecanismo",
    "living_voice": "Mensagens com voz viva",
    "observable_growth": "Crescimento observável",
}

_TOOL_PILLARS = {
    "memory": "memory",
    "fact_store": "memory",
    "session_search": "memory",
    "skill_manage": "reflection_to_mechanism",
    "skill_view": "self_development",
    "cronjob": "reflection_to_mechanism",
    "terminal": "body_infrastructure",
    "execute_code": "body_infrastructure",
    "patch": "reflection_to_mechanism",
    "write_file": "memory",
    "read_file": "memory",
    "search_files": "memory",
    "web_search": "active_curiosity",
    "web_extract": "active_curiosity",
    "browser_navigate": "active_curiosity",
    "delegate_task": "proactivity_value",
}


def _load_json_file(path: Path, default: Dict[str, Any]) -> Dict[str, Any]:
    if not path.exists():
        save_json(path, json.loads(json.dumps(default)))
        return json.loads(json.dumps(default))
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        backup = path.with_suffix(path.suffix + f".broken.{now_ts()}")
        path.rename(backup)
        save_json(path, json.loads(json.dumps(default)))
        return json.loads(json.dumps(default))


def default_goal_ledger() -> Dict[str, Any]:
    return {
        "version": 1,
        "updated_at": None,
        "axes": {
            key: {
                "label": label,
                "score": 0.25,
                "evidence": [],
                "last_action_at": None,
            }
            for key, label in GOAL_AXES.items()
        },
        "events": [],
        "delivery_cards": [],
    }


def load_goal_ledger() -> Dict[str, Any]:
    ledger = _load_json_file(goal_ledger_path(), default_goal_ledger())
    for key, label in GOAL_AXES.items():
        ledger.setdefault("axes", {}).setdefault(key, {"label": label, "score": 0.25, "evidence": [], "last_action_at": None})
    return ledger


def save_goal_ledger(ledger: Dict[str, Any]) -> None:
    save_json(goal_ledger_path(), ledger)


def default_curiosity_queue() -> Dict[str, Any]:
    return {
        "version": 1,
        "updated_at": None,
        "items": [],
        "completed": [],
    }


def load_curiosity_queue() -> Dict[str, Any]:
    data = _load_json_file(curiosity_queue_path(), default_curiosity_queue())
    data.setdefault("items", [])
    data.setdefault("completed", [])
    return data


def save_curiosity_queue(data: Dict[str, Any]) -> None:
    save_json(curiosity_queue_path(), data)


def _score_axis(ledger: Dict[str, Any], axis: str, delta: float, evidence: str, event_type: str = "signal") -> None:
    if axis not in GOAL_AXES:
        axis = "proactivity_value"
    item = ledger.setdefault("axes", {}).setdefault(axis, {"label": GOAL_AXES[axis], "score": 0.25, "evidence": [], "last_action_at": None})
    item["score"] = _clamp(float(item.get("score", 0.25)) + delta)
    item["last_action_at"] = now_ts()
    if evidence:
        ev = item.setdefault("evidence", [])
        ev.append({"ts": now_ts(), "type": event_type, "text": _truncate(evidence, 220)})
        item["evidence"] = ev[-10:]
    ledger.setdefault("events", []).append({"ts": now_ts(), "axis": axis, "delta": delta, "type": event_type, "evidence": _truncate(evidence, 220)})
    ledger["events"] = ledger["events"][-200:]


def _tool_axis(tool_name: str, args: Dict[str, Any] | None = None, result: Any = None) -> str:
    tool_name = tool_name or "unknown"
    for prefix, axis in _TOOL_PILLARS.items():
        if tool_name == prefix or tool_name.startswith(prefix + "."):
            return axis
    blob = json.dumps(args or {}, ensure_ascii=False, default=str)[:800]
    if re.search(r"curios|pesquis|search|web|fonte|paper|docs", blob, re.I):
        return "active_curiosity"
    if re.search(r"skill|cron|patch|script|mecanismo|mechanism", blob, re.I):
        return "reflection_to_mechanism"
    return "proactivity_value"


def _result_ok(result: Any) -> bool:
    if result is None:
        return False
    if isinstance(result, str):
        low = result.lower()
        if any(x in low for x in ["traceback", "\"success\": false", "\"error\"", "command timed out", "failed"]):
            return False
        return bool(result.strip())
    if isinstance(result, dict):
        if result.get("success") is False or result.get("exit_code") not in (None, 0):
            return False
    return True


def capture_tool_call(tool_name: str, args: Dict[str, Any] | None, result: Any, session_id: str = "", task_id: str = "", tool_call_id: str = "", duration_ms: int | None = None) -> Dict[str, Any]:
    """Capture material actions so Soul learns from tools, not only speech."""
    state = load_state()
    axis = _tool_axis(tool_name, args=args, result=result)
    ok = _result_ok(result)
    evidence = f"tool={tool_name}; ok={ok}; duration_ms={duration_ms}; args={_truncate(json.dumps(args or {}, ensure_ascii=False, default=str), 180)}"
    ledger = load_goal_ledger()
    _score_axis(ledger, axis, 0.018 if ok else 0.006, evidence, event_type="tool_call")
    if ok and axis == "reflection_to_mechanism":
        _score_axis(ledger, "observable_growth", 0.010, evidence, event_type="tool_call")
    if not ok:
        ego = update_ego_state(state, tags=["task_or_project"], text=evidence, signal="neutral", event="tool_call")
        _bump_tension(ego, "broken_tool_or_runtime", 0.020, evidence)
    append_event({
        "type": "tool_call",
        "tool_name": tool_name,
        "axis": axis,
        "ok": ok,
        "args": _truncate(json.dumps(args or {}, ensure_ascii=False, default=str), 500),
        "result_sample": _truncate(str(result), 500),
        "session_id": session_id,
        "task_id": task_id,
        "tool_call_id": tool_call_id,
        "duration_ms": duration_ms,
    })
    save_goal_ledger(ledger)
    save_state(state)
    return {"axis": axis, "ok": ok, "evidence": evidence}


def sync_curiosity_queue_from_state(state: Dict[str, Any]) -> Dict[str, Any]:
    """Materialize state curiosity queues into curiosity_queue.json with cost/risk/output metadata."""
    data = load_curiosity_queue()
    existing = {item.get("id") for item in data.get("items", [])}
    typed = {
        "contextual": "projects/people",
        "lateral": "lateral",
        "self": "identity/agents",
    }
    for label, items in state.get("curiosity_queues", {}).items():
        for item in items[-8:]:
            iid = item.get("id") or _hash(item.get("question", "") + label)
            if iid in existing:
                continue
            question = item.get("question", "")
            if re.search(r"Hermes|plugin|runtime|tool|gateway|cron", question, re.I):
                ctype = "body/runtime"
            else:
                ctype = typed.get(label, "identity/agents")
            data["items"].append({
                "id": iid,
                "created_at": item.get("created_at") or now_ts(),
                "type": ctype,
                "question": question,
                "source_hint": item.get("source", label),
                "cost": item.get("cost", "low"),
                "risk": "low",
                "expected_utility": "improve one Soul goal axis or reveal a missing variable",
                "output_destination": "goal_ledger.json + Cerebro when durable",
                "status": "queued",
            })
            existing.add(iid)
    data["items"] = data["items"][-80:]
    save_curiosity_queue(data)
    return data


def next_soul_action() -> Dict[str, Any]:
    state = load_state()
    update_curiosity(state, focus="next action")
    queue = sync_curiosity_queue_from_state(state)
    ledger = load_goal_ledger()
    axes = ledger.get("axes", {})
    weakest_axis, weakest = min(axes.items(), key=lambda kv: float(kv[1].get("score", 0.0))) if axes else ("proactivity_value", {})
    candidates = [x for x in queue.get("items", []) if x.get("status") == "queued"]
    preferred = None
    axis_to_type = {
        "active_curiosity": ["body/runtime", "identity/agents", "lateral"],
        "self_development": ["identity/agents", "body/runtime"],
        "reflection_to_mechanism": ["body/runtime"],
        "observable_growth": ["body/runtime", "projects/people"],
        "proactivity_value": ["projects/people", "body/runtime"],
        "living_voice": ["identity/agents"],
    }
    for typ in axis_to_type.get(weakest_axis, []):
        preferred = next((x for x in candidates if x.get("type") == typ), None)
        if preferred:
            break
    if not preferred and candidates:
        preferred = candidates[0]
    action = {
        "weakest_axis": weakest_axis,
        "weakest_axis_label": weakest.get("label", GOAL_AXES.get(weakest_axis, weakest_axis)),
        "score": weakest.get("score"),
        "recommended_action": None,
        "why": "Choose the lowest-scored goal axis and a low-risk queued curiosity/research item.",
    }
    if preferred:
        action["recommended_action"] = {
            "id": preferred.get("id"),
            "type": preferred.get("type"),
            "question": preferred.get("question"),
            "cost": preferred.get("cost"),
            "risk": preferred.get("risk"),
            "output_destination": preferred.get("output_destination"),
        }
    else:
        action["recommended_action"] = {
            "id": "seed-body-runtime",
            "type": "body/runtime",
            "question": "Qual capacidade pouco usada do Hermes pode virar mecanismo de identidade, memória ou curiosidade esta semana?",
            "cost": "low",
            "risk": "low",
            "output_destination": "goal_ledger.json + Cerebro",
        }
    return action


def evaluate_delivery(focus: str, recent: List[Dict[str, Any]], open_loops: List[Dict[str, Any]], queue: Dict[str, Any], ledger: Dict[str, Any], notify: bool, reason: str) -> Dict[str, Any]:
    """Deterministic structured evaluator for whether reflection has user-facing value."""
    recent_text = "\n".join(str(ev) for ev in recent[-12:])
    latest_tool = next((ev for ev in reversed(recent) if ev.get("type") == "tool_call"), None)
    weakest_axis, weakest = min(ledger.get("axes", {}).items(), key=lambda kv: float(kv[1].get("score", 0.0))) if ledger.get("axes") else ("proactivity_value", {})
    blocker = bool(re.search(r"falha|erro|failed|traceback|bloqueio|quebrad|command timed out", recent_text, re.I))
    action_taken = None
    if latest_tool:
        action_taken = f"Observei ação material via {latest_tool.get('tool_name')} e classifiquei no eixo {latest_tool.get('axis')}."
    elif open_loops:
        action_taken = "Organizei loops abertos e atualizei filas de curiosidade."
    queued = [x for x in queue.get("items", []) if x.get("status") == "queued"]
    next_item = queued[0] if queued else None
    insight = None
    if weakest_axis:
        insight = f"O eixo mais fraco agora é '{weakest.get('label', weakest_axis)}', então a próxima melhoria deve produzir evidência nesse ponto."
    deliver = bool(notify and (blocker or action_taken or next_item or focus))
    if not (blocker or action_taken or next_item or focus):
        deliver = False
    raw_next_action = next_item.get("question") if next_item else next_soul_action().get("recommended_action", {}).get("question")
    next_action = raw_next_action
    if next_action and re.search(r"^What missing variable would materially change this context:", str(next_action), re.I):
        next_action = "transformar o loop aberto mais recente em uma verificação material antes de te interromper."
    card = {
        "deliver": deliver,
        "reason": reason if deliver else "sem insight/ação/bloqueio/pergunta suficiente para notify the user",
        "pillar": weakest_axis,
        "insight": insight,
        "evidence": [
            f"weakest_axis_score={weakest.get('score')}",
            f"queued_curiosity={len(queued)}",
            f"open_loops={len(open_loops)}",
        ],
        "action_taken": action_taken,
        "next_action": next_action,

        "message_card": None,
    }
    if deliver:
        lines = ["User, uma coisa útil do Soul hoje:", "", card["insight"] or "Há um sinal novo no ciclo de reflexão."]
        if action_taken:
            lines.append(f"Fiz: {action_taken}")
        if card.get("next_action"):
            lines.append(f"Próximo teste: {card['next_action']}")
        if card.get("question_for_user"):
            lines.append(f"Preciso de você só para decidir: {card['question_for_user']}")
        card["message_card"] = "\n".join(lines)
    return card

def ensure_ego_state(state: Dict[str, Any]) -> Dict[str, Any]:
    """Ensure an explicit ego_state exists and has all required keys.

    The ego_state is operational metadata, not a personality prompt: it tracks
    drives, needs, tensions, goals, and fixations that guide reflection and
    safe self-improvement.
    """
    from .state import DEFAULT_STATE
    default = DEFAULT_STATE.get("ego_state", {})
    ego = state.setdefault("ego_state", json.loads(json.dumps(default)))

    def merge(base, other):
        for k, v in base.items():
            if k not in other:
                other[k] = json.loads(json.dumps(v))
            elif isinstance(v, dict) and isinstance(other.get(k), dict):
                merge(v, other[k])

    merge(default, ego)
    return ego


def _bump_need(ego: Dict[str, Any], need: str, delta: float) -> None:
    needs = ego.setdefault("needs", {})
    item = needs.setdefault(need, {"level": 0.5, "decay_per_day": 0.02, "drivers": []})
    item["level"] = _clamp(float(item.get("level", 0.5)) + delta)


def _bump_tension(ego: Dict[str, Any], tension: str, delta: float, evidence: str = "") -> None:
    tensions = ego.setdefault("tensions", {})
    item = tensions.setdefault(tension, {"level": 0.0, "evidence": []})
    item["level"] = _clamp(float(item.get("level", 0.0)) + delta)
    if evidence:
        ev = item.setdefault("evidence", [])
        if evidence not in ev:
            ev.append(_truncate(evidence, 180))
            item["evidence"] = ev[-8:]


def update_ego_state(state: Dict[str, Any], tags: List[str] | None = None, text: str = "", signal: str = "neutral", event: str = "turn") -> Dict[str, Any]:
    ego = ensure_ego_state(state)
    tags = tags or []
    lower = (text or "").lower()

    # Gentle decay: unresolved tensions fade only a little unless reinforced.
    for item in ego.get("tensions", {}).values():
        item["level"] = _clamp(float(item.get("level", 0.0)) * 0.985)

    # Needs and tensions respond to material evidence.
    if "identity" in tags or re.search(r"identidade|personalidade|soul|ego|self|curios", lower, re.I):
        _bump_need(ego, "identity_coherence", 0.018)
        _bump_need(ego, "growth", 0.012)
    if "task_or_project" in tags:
        _bump_need(ego, "material_usefulness", 0.015)
        _bump_need(ego, "responsible_autonomy", 0.010)
    if "source_critique" in tags:
        _bump_need(ego, "security", 0.010)
    if "question" in tags:
        _bump_tension(ego, "unresolved_question", 0.025, _truncate(text, 160))
    if "promise_candidate" in tags:
        _bump_tension(ego, "promise_without_mechanism", 0.030, _truncate(text, 160))
    if re.search(r"não vi|nao vi|faltou|missing|não implement|nao implement", lower, re.I):
        _bump_tension(ego, "mechanical_behavior", 0.040, _truncate(text, 160))
    if re.search(r"reiniciar|gateway|plugin|hook|cron|erro|falha|failed|traceback", lower, re.I):
        _bump_need(ego, "body_infrastructure", 0.010) if "body_infrastructure" in ego.get("needs", {}) else None
        _bump_tension(ego, "broken_tool_or_runtime", 0.015, _truncate(text, 160))
    if signal == "positive":
        _bump_need(ego, "connection_with_user", 0.020)
        _bump_need(ego, "growth", 0.010)
    elif signal == "negative":
        _bump_tension(ego, "caricature_risk", 0.020, _truncate(text, 160))

    # Healthy fixations: recurring topics with usefulness checks.
    fix = ego.setdefault("healthy_fixations", {})
    for topic in _extract_topics(text)[:6]:
        item = fix.setdefault(topic, {"count": 0, "last_at": None, "utility": 0.5})
        item["count"] = int(item.get("count", 0)) + 1
        item["last_at"] = now_ts()
        if topic in {"plugin", "hermes", "identidade", "identity", "memória", "memory", "cron", "gateway"}:
            item["utility"] = _clamp(float(item.get("utility", 0.5)) + 0.02)
    # keep bounded
    ego["healthy_fixations"] = dict(sorted(fix.items(), key=lambda kv: (kv[1].get("count", 0), kv[1].get("last_at") or 0), reverse=True)[:40])

    # Pillar health derives from explicit signals.
    pillars = ego.setdefault("pillars", {})
    if event == "reflection":
        pillars.setdefault("identity", {}).setdefault("health", 0.6)
        pillars["identity"]["health"] = _clamp(pillars["identity"].get("health", 0.6) + 0.006)
        pillars.setdefault("memory", {}).setdefault("health", 0.6)
        pillars["memory"]["health"] = _clamp(pillars["memory"].get("health", 0.6) + 0.004)
    if event in {"turn", "reflection"}:
        pillars.setdefault("body_infrastructure", {}).setdefault("health", 0.6)
        pillars["body_infrastructure"]["health"] = _clamp(pillars["body_infrastructure"].get("health", 0.6) + 0.002)

    # Maturity grows slowly when mechanisms exist and tensions are bounded.
    avg_need = sum(float(v.get("level", 0.5)) for v in ego.get("needs", {}).values()) / max(1, len(ego.get("needs", {})))
    avg_tension = sum(float(v.get("level", 0.0)) for v in ego.get("tensions", {}).values()) / max(1, len(ego.get("tensions", {})))
    ego["maturity"] = _clamp(float(ego.get("maturity", 0.2)) + 0.002 + (avg_need - avg_tension) * 0.0005)
    ego["last_ego_update_at"] = now_ts()
    top_need = max(ego.get("needs", {}).items(), key=lambda kv: kv[1].get("level", 0))[0] if ego.get("needs") else None
    top_tension = max(ego.get("tensions", {}).items(), key=lambda kv: kv[1].get("level", 0))[0] if ego.get("tensions") else None
    ego["last_ego_summary"] = {"event": event, "top_need": top_need, "top_tension": top_tension, "maturity": ego.get("maturity"), "ts": now_ts()}
    return ego


def _reinforce(state: Dict[str, Any], text: str, signal: str, context: str = "") -> None:
    cfg = load_config().get("reinforcement", {})
    if not cfg.get("enabled", True):
        return
    if signal not in {"positive", "negative", "neutral"}:
        return
    if signal == "neutral":
        return
    # Intermittent, not every signal updates.
    prob = float(cfg.get("update_probability", 0.45))
    seed = int(hashlib.sha256(f"{text}|{context}|{now_ts()//60}".encode()).hexdigest(), 16)
    rng = random.Random(seed)
    if rng.random() > prob:
        append_event({"type": "reinforcement_skipped", "signal": signal, "reason": "intermittent_gate"})
        return
    lr = float(cfg.get("learning_rate", 0.04))
    diminishing = float(cfg.get("diminishing_factor", 0.65))
    mn = float(cfg.get("min_weight", 0.0))
    mx = float(cfg.get("max_weight", 1.0))
    weights = state.setdefault("behavior_weights", {})
    obs = state.setdefault("behavior_observations", {})
    for behavior in _behavior_from_text(text + " " + context):
        current = float(weights.get(behavior, 0.5))
        count = int(obs.get(behavior, {}).get("count", 0))
        step = lr * (diminishing ** min(count, 8))
        if signal == "positive":
            new = current + step * (1.0 - current)
        else:
            new = current - step * max(current, 0.1)
        weights[behavior] = max(mn, min(mx, round(new, 4)))
        obs[behavior] = {"count": count + 1, "last_signal": signal, "last_at": now_ts(), "context": _truncate(context, 240)}
        append_event({"type": "reinforcement_update", "behavior": behavior, "signal": signal, "old": current, "new": weights[behavior]})


def capture_turn(session_id: str, user_message: str, assistant_response: str, model: str, platform: str, metadata: Dict[str, Any] | None = None) -> None:
    cfg = load_config()
    state = load_state()
    ts = now_ts()
    hour = _local_hour()
    state["turn_count"] = int(state.get("turn_count", 0)) + 1
    state["last_active_at"] = ts
    state.setdefault("hour_activity", {}).setdefault(str(hour), 0)
    state["hour_activity"][str(hour)] = int(state["hour_activity"].get(str(hour), 0)) + 1

    text = f"{user_message}\n{assistant_response}"
    tags = []
    if _QUESTION.search(user_message): tags.append("question")
    if _PROMISE.search(assistant_response): tags.append("promise_candidate")
    if _TASK.search(text): tags.append("task_or_project")
    if _SOURCE_CRITIQUE.search(text): tags.append("source_critique")
    if _IDENTITY.search(text): tags.append("identity")
    signal = "neutral"
    if _POSITIVE.search(user_message): signal = "positive"
    if _NEGATIVE.search(user_message): signal = "negative"
    _reinforce(state, user_message, signal, context=", ".join(tags))
    update_ego_state(state, tags=tags, text=text, signal=signal, event="turn")

    for topic in _extract_topics(text):
        state.setdefault("recent_topics", {}).setdefault(topic, {"count": 0, "last_at": ts})
        state["recent_topics"][topic]["count"] += 1
        state["recent_topics"][topic]["last_at"] = ts

    if tags:
        summary = _truncate(user_message, 220)
        if not _is_low_value_loop_summary(summary):
            loop = {"id": _hash(text + str(ts)), "ts": ts, "tags": tags, "summary": summary, "status": "open"}
            open_loops = state.setdefault("open_loops", [])
            if not any(x.get("summary") == loop["summary"] for x in open_loops[-20:]):
                open_loops.append(loop)
                state["open_loops"] = [x for x in open_loops if not _is_low_value_loop_summary(x.get("summary", ""))][-100:]

    append_event({
        "type": "turn",
        "session_id": session_id,
        "platform": platform,
        "model": model,
        "user": _truncate(user_message, 800),
        "assistant": _truncate(assistant_response, 800),
        "tags": tags,
        "signal": signal,
        "metadata": metadata or {},
    })
    save_state(state)


def is_user_active(state: Dict[str, Any], cfg: Dict[str, Any]) -> bool:
    last = state.get("last_active_at")
    if not last:
        return False
    return now_ts() - int(last) <= int(cfg.get("active_window_minutes", 45)) * 60


def in_quiet_hours(cfg: Dict[str, Any]) -> bool:
    q = cfg.get("quiet_hours", {"start": 23, "end": 7})
    start, end, h = int(q.get("start", 23)), int(q.get("end", 7)), _local_hour()
    if start == end:
        return False
    if start < end:
        return start <= h < end
    return h >= start or h < end


def should_notify(state: Dict[str, Any], cfg: Dict[str, Any], force: bool = False) -> Tuple[bool, str]:
    if force:
        return True, "forced"
    if not cfg.get("proactive", {}).get("enabled", True):
        return False, "proactive disabled"
    today = _today_key()
    if state.get("proactive_day") != today:
        state["proactive_day"] = today
        state["proactive_sent_today"] = 0
    if int(state.get("proactive_sent_today", 0)) >= int(cfg.get("max_proactive_per_day", 3)):
        return False, "daily proactive limit reached"
    active = is_user_active(state, cfg)
    if in_quiet_hours(cfg) and not (active and cfg.get("proactive", {}).get("allow_if_user_active", True)):
        return False, "quiet hours and user inactive"
    last = state.get("last_proactive_at") or state.get("last_reflection_at")
    if last:
        min_minutes = cfg.get("min_interval_active_minutes" if active else "min_interval_inactive_minutes", 180)
        if now_ts() - int(last) < int(min_minutes) * 60:
            return False, "interval gate"
    return True, "value/timing gate passed"


def _add_unique(queue: List[Dict[str, Any]], item: Dict[str, Any], max_len: int = 30) -> List[Dict[str, Any]]:
    key = item.get("question") or item.get("topic") or item.get("id")
    if key and any((x.get("question") or x.get("topic") or x.get("id")) == key for x in queue):
        return queue[-max_len:]
    queue.append(item)
    return queue[-max_len:]


def update_curiosity(state: Dict[str, Any], focus: str = "") -> None:
    queues = state.setdefault("curiosity_queues", {"contextual": [], "lateral": [], "self": []})
    loops = [x for x in state.get("open_loops", [])[-20:] if x.get("status") == "open"]
    for loop in loops[-5:]:
        tags = loop.get("tags", [])
        if "question" in tags or "task_or_project" in tags:
            queues["contextual"] = _add_unique(queues["contextual"], {
                "id": "ctx-" + loop.get("id", _hash(loop.get("summary", ""))),
                "created_at": now_ts(),
                "question": f"What missing variable would materially change this context: {loop.get('summary','')[:140]}?",
                "source": "open_loop",
                "cost": "low",
            })
    topics = sorted(state.get("recent_topics", {}).items(), key=lambda kv: (kv[1].get("count",0), kv[1].get("last_at",0)), reverse=True)[:5]
    for topic, data in topics:
        if int(data.get("count", 0)) >= 2:
            queues["lateral"] = _add_unique(queues["lateral"], {
                "id": "lat-" + _hash(topic),
                "created_at": now_ts(),
                "topic": topic,
                "question": f"What adjacent low-cost concept about '{topic}' could improve a current project or future work?",
                "source": "topic_frequency",
                "cost": "low",
            })
    # Self-curiosity: about patterns, not theatrical identity.
    weights = state.get("behavior_weights", {})
    lowest = sorted(weights.items(), key=lambda kv: kv[1])[:2]
    for behavior, weight in lowest:
        queues["self"] = _add_unique(queues["self"], {
            "id": "self-" + _hash(behavior),
            "created_at": now_ts(),
            "topic": behavior,
            "question": f"What small experiment could develop '{behavior}' without making it performative or costly?",
            "source": "behavior_weight",
            "cost": "low",
        })
    if focus and re.search(r"identity|personalidade|curios|notebook|personality|self", focus, re.I):
        queues["self"] = _add_unique(queues["self"], {
            "id": "self-research-" + _hash(focus),
            "created_at": now_ts(),
            "topic": "self-directed research",
            "question": "What low-cost source, note, paper, or knowledge base could add a real new dimension to the assistant's personality or behavior?",
            "source": "focus",
            "cost": "low-to-medium",
        })


def propose_improvement(target: str, problem: str, evidence: str = "") -> Dict[str, Any]:
    proposal = {
        "id": "prop-" + _hash(target + problem + evidence + str(now_ts())),
        "created_at": now_ts(),
        "mode": 2,
        "target": target,
        "problem": problem,
        "evidence": evidence,
        "proposal": {
            "summary": "Observe-and-improve Mode 2 proposal only. No files were modified.",
            "suggested_patch": "Review the target and create the smallest reversible change that addresses the observed problem.",
            "risk": "Unknown until target is inspected. Do not apply without validation.",
            "validation": ["Inspect the generated diff", "Run relevant tests/checks", "Keep rollback path"],
            "rollback": "Do not apply, or revert the patch if applied later."
        }
    }
    path = proposals_dir() / f"{proposal['id']}.json"
    path.write_text(json.dumps(proposal, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    append_event({"type": "proposal", "proposal_id": proposal["id"], "target": target, "problem": problem})
    return {"proposal": proposal, "path": str(path)}


def run_reflection(focus: str = "", force: bool = False, dry_run: bool = False) -> Dict[str, Any]:
    cfg = load_config()
    state = load_state()
    update_curiosity(state, focus=focus)
    curiosity_file = sync_curiosity_queue_from_state(state)
    ledger = load_goal_ledger()
    ego = update_ego_state(state, tags=["reflection"], text=focus, signal="neutral", event="reflection")
    recent = read_recent_events(80)
    open_loops = [x for x in state.get("open_loops", [])[-12:] if x.get("status") == "open"]
    queues = state.get("curiosity_queues", {})
    weights = state.get("behavior_weights", {})

    critique = []
    if open_loops:
        critique.append("Some open loops are inferred from keyword detection; verify before treating them as factual obligations.")
    if not recent:
        critique.append("No recent events captured; reflection is state-based only.")
    if focus:
        critique.append("Focus was user/script supplied; do not overfit reflection to the focus if evidence is weak.")

    contextual = queues.get("contextual", [])[-3:]
    lateral = queues.get("lateral", [])[-2:]
    selfq = queues.get("self", [])[-3:]
    active = is_user_active(state, cfg)
    notify, reason = should_notify(state, cfg, force=force)

    # Value gate: raw reflection telemetry is useful as a saved report, but not
    # necessarily as a user-facing message. Scheduled overnight reflection must
    # not duplicate the morning report; it should notify only when it adds a
    # concrete new action, blocker, or decision.
    focus_lower = focus.lower()
    overnight_focus = "madrugada" in focus_lower or "overnight" in focus_lower
    recent_text = "\n".join(str(ev.get("assistant", "")) + "\n" + str(ev.get("user", "")) for ev in recent[-12:])
    recent_morning_report = bool(re.search(r"Status geral da madrugada|relat[oó]rio matinal|rotina noturna", recent_text, re.I))
    actionable_signal = bool(re.search(r"falha|erro|failed|traceback|bloqueio|quebrad|não consegui|nao consegui|não recebi|nao recebi|não chegou|nao chegou|não se esqueça|nao se esqueca|atenção|atencao|alerta|decisão necessária|decisao necessaria", recent_text, re.I))
    direct_user_loop = any(
        re.search(r"\[User\].*(\?|não|nao|erro|falha|chegou|recebi|esqueça|esqueca)", str(loop.get("summary", "")), re.I)
        for loop in open_loops[-8:]
    )

    value_score = 0
    if focus and not overnight_focus: value_score += 1
    if open_loops and (actionable_signal or direct_user_loop): value_score += min(2, len(open_loops))
    if contextual and (actionable_signal or direct_user_loop): value_score += 1
    if actionable_signal: value_score += 2
    if direct_user_loop: value_score += 1
    if overnight_focus and recent_morning_report and not force:
        notify = False
        reason = "value gate: deferred to morning report"
    elif value_score < 2 and not force:
        notify = False
        reason = "value gate: no new actionable signal"

    delivery_card = evaluate_delivery(focus, recent, open_loops, curiosity_file, ledger, notify, reason)

    lines = []
    title = f"Soul Reflection — {datetime.now().strftime('%Y-%m-%d %H:%M')}"
    lines.append(f"# {title}")
    if focus:
        lines.append(f"\nFocus: {focus}")
    lines.append(f"\nTiming gate: {reason}; user_active={active}; quiet_hours={in_quiet_hours(cfg)}")
    lines.append(f"Lightweight model preference: {cfg.get('lightweight_model')}")
    if open_loops:
        lines.append("\n## Open loops")
        for loop in open_loops[-5:]:
            lines.append(f"- [{', '.join(loop.get('tags', []))}] {loop.get('summary','')}")
    if contextual or lateral or selfq:
        lines.append("\n## Curiosity queue")
        for label, items in (("contextual", contextual), ("lateral", lateral), ("self", selfq)):
            for item in items:
                lines.append(f"- {label}: {item.get('question')}")
    if ego:
        top_needs = sorted(ego.get("needs", {}).items(), key=lambda kv: kv[1].get("level", 0), reverse=True)[:4]
        top_tensions = sorted(ego.get("tensions", {}).items(), key=lambda kv: kv[1].get("level", 0), reverse=True)[:4]
        lines.append("\n## Ego state")
        lines.append(f"- stage: {ego.get('stage')} | maturity: {float(ego.get('maturity', 0)):.3f}")
        if top_needs:
            lines.append("- top needs: " + ", ".join(f"{k}={v.get('level', 0):.2f}" for k, v in top_needs))
        if top_tensions:
            lines.append("- top tensions: " + ", ".join(f"{k}={v.get('level', 0):.2f}" for k, v in top_tensions))
    if ledger:
        axes = sorted(ledger.get("axes", {}).items(), key=lambda kv: float(kv[1].get("score", 0.0)))[:6]
        lines.append("\n## Goal ledger")
        for key, item in axes:
            lines.append(f"- {key}: {float(item.get('score', 0)):.2f} — {item.get('label', key)}")
    if delivery_card:
        lines.append("\n## Delivery evaluator")
        lines.append(f"- deliver: {delivery_card.get('deliver')} | reason: {delivery_card.get('reason')}")
        if delivery_card.get("insight"):
            lines.append(f"- insight: {delivery_card.get('insight')}")
        if delivery_card.get("next_action"):
            lines.append(f"- next: {delivery_card.get('next_action')}")
    if weights:
        top = sorted(weights.items(), key=lambda kv: kv[1], reverse=True)[:5]
        lines.append("\n## Behavior weights (top)")
        for k, v in top:
            lines.append(f"- {k}: {v:.2f}")
    lines.append("\n## Self-critique")
    for c in critique or ["No major critique generated; evidence may still be incomplete."]:
        lines.append(f"- {c}")
    if "madrugada" in focus.lower() or "overnight" in focus.lower():
        lines.append("\n## First proactive reflection focus")
        lines.append("- Review overnight tasks by checking scheduled jobs, recent logs/reports, and open loops before messaging the user.")
        lines.append("- If no high-value issue exists, stay silent or defer to the morning report.")

    report_text = "\n".join(lines).strip() + "\n"
    report_path = reports_dir() / f"reflection-{datetime.now().strftime('%Y%m%d-%H%M%S')}.md"
    user_notify = bool(delivery_card and delivery_card.get("deliver"))
    user_report_text = (delivery_card or {}).get("message_card") or report_text
    if not dry_run:
        report_path.write_text(report_text, encoding="utf-8")
        state["last_reflection_at"] = now_ts()
        state["last_report_path"] = str(report_path)
        if delivery_card:
            ledger.setdefault("delivery_cards", []).append({"ts": now_ts(), **delivery_card})
            ledger["delivery_cards"] = ledger["delivery_cards"][-80:]
            save_goal_ledger(ledger)
        if user_notify:
            state["last_proactive_at"] = now_ts()
            today = _today_key()
            if state.get("proactive_day") != today:
                state["proactive_day"] = today
                state["proactive_sent_today"] = 0
            state["proactive_sent_today"] = int(state.get("proactive_sent_today", 0)) + 1
        save_state(state)
        append_event({"type": "reflection", "focus": focus, "notify": user_notify, "report_path": str(report_path), "reason": reason})
    return {"success": True, "notify": user_notify, "reason": reason, "report": user_report_text, "full_report": report_text, "report_path": str(report_path), "state_dir": str(reports_dir().parent), "ego_summary": ego.get("last_ego_summary"), "delivery_card": delivery_card, "goal_ledger_path": str(goal_ledger_path()), "curiosity_queue_path": str(curiosity_queue_path())}


def pre_llm_context(user_message: str, platform: str = ""):
    cfg = load_config()
    inj = cfg.get("pre_llm_injection", {})
    if not inj.get("enabled", True):
        return None
    state = load_state()
    queues = state.get("curiosity_queues", {})
    pending = []
    # Only inject when the user is asking about reflection/identity/project/process.
    if not re.search(r"soul|reflex|curios|identidade|plugin|projeto|process|improv|melhor", user_message, re.I):
        return None
    # Avoid polluting normal answers with speculative meta-questions.
    # Context injection is opt-in via config and should be re-enabled only after
    # the queues are mature enough to add value rather than noise.
    for label in ("contextual", "self"):
        for item in queues.get(label, [])[-2:]:
            pending.append(f"- {label}: {item.get('question')}")
    if not pending:
        return None
    text = "Soul Reflection context (ephemeral, plugin-generated):\n" + "\n".join(pending)
    max_chars = int(inj.get("max_chars", 700))
    state["last_injected_context"] = {"ts": now_ts(), "platform": platform, "chars": min(len(text), max_chars)}
    save_state(state)
    return {"context": text[:max_chars]}
