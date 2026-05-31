"""Tool schemas for soul-reflection."""

SOUL_REFLECT = {
    "name": "soul_reflect",
    "description": "Run a proactive reflection cycle over captured turns, reinforcement weights, curiosity queues, and improvement proposals. Returns a value-gated report and writes artifacts to the plugin state directory.",
    "parameters": {
        "type": "object",
        "properties": {
            "focus": {"type": "string", "description": "Optional reflection focus, e.g. 'overnight tasks', 'identity', 'project gaps'."},
            "force": {"type": "boolean", "description": "Run even if timing gate would normally stay silent."},
            "dry_run": {"type": "boolean", "description": "If true, do not mutate state beyond a report preview."},
        },
    },
}

SOUL_STATUS = {
    "name": "soul_status",
    "description": "Return Soul Reflection state summary: captured turns, behavior weights, user activity profile, curiosity queues, and last reflection.",
    "parameters": {"type": "object", "properties": {}},
}

SOUL_FEEDBACK = {
    "name": "soul_feedback",
    "description": "Record explicit positive or corrective feedback for a behavior/context. Uses intermittent reinforcement with diminishing returns; absence of feedback is neutral.",
    "parameters": {
        "type": "object",
        "properties": {
            "behavior": {"type": "string", "description": "Behavior key, e.g. humor, curiosity_contextual, proactivity_material."},
            "signal": {"type": "string", "enum": ["positive", "negative", "neutral"], "description": "Feedback valence."},
            "context": {"type": "string", "description": "Context in which the behavior was observed."},
            "note": {"type": "string", "description": "Optional human note."},
        },
        "required": ["behavior", "signal"],
    },
}

SOUL_PROPOSE_IMPROVEMENT = {
    "name": "soul_propose_improvement",
    "description": "Observe-and-improve Mode 2: generate a patch proposal or exact edit suggestion without applying it. Useful for self-improvement, prompt/skill/code critique, and safe review workflows.",
    "parameters": {
        "type": "object",
        "properties": {
            "target": {"type": "string", "description": "File, directory, behavior, or mechanism to improve."},
            "problem": {"type": "string", "description": "Observed problem or failure pattern."},
            "evidence": {"type": "string", "description": "Evidence supporting the issue."},
        },
        "required": ["target", "problem"],
    },
}


SOUL_EGO_STATUS = {
    "name": "soul_ego_status",
    "description": "Return the explicit ego_state model: pillars, needs, goals, tensions, healthy fixations, milestones, and latest ego summary.",
    "parameters": {"type": "object", "properties": {}},
}

SOUL_GOAL = {
    "name": "soul_goal",
    "description": "Return the current operating goal for Soul Reflection: expected proactive behavior, gaps, and next mechanisms to build.",
    "parameters": {"type": "object", "properties": {}},
}


SOUL_NEXT = {
    "name": "soul_next",
    "description": "Return the next concrete low-risk Soul Reflection action based on the goal ledger and curiosity queue.",
    "parameters": {"type": "object", "properties": {}},
}
