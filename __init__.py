"""Soul Reflection plugin for Hermes.

Generic, user-configurable proactive reflection inspired by OpenClaw Soul,
without hardcoded personal identity or private environment details.
"""

import logging
from pathlib import Path

from . import schemas, tools
from .engine import capture_tool_call, capture_turn, pre_llm_context

logger = logging.getLogger(__name__)


def _post_llm_call(session_id: str, user_message: str, assistant_response: str,
                   conversation_history: list, model: str, platform: str, **kwargs):
    try:
        capture_turn(
            session_id=session_id,
            user_message=user_message or "",
            assistant_response=assistant_response or "",
            model=model or "",
            platform=platform or "",
            metadata={"hook": "post_llm_call"},
        )
    except Exception as exc:  # hooks must never break the agent
        logger.warning("soul-reflection capture failed: %s", exc)
    return None


def _pre_llm_call(session_id: str, user_message: str, conversation_history: list,
                  is_first_turn: bool, model: str, platform: str, **kwargs):
    try:
        return pre_llm_context(user_message=user_message or "", platform=platform or "")
    except Exception as exc:
        logger.warning("soul-reflection pre context failed: %s", exc)
        return None



def _post_tool_call(tool_name: str, args: dict, result=None, session_id: str = "", task_id: str = "", tool_call_id: str = "", duration_ms: int | None = None, **kwargs):
    try:
        capture_tool_call(
            tool_name=tool_name or "",
            args=args or {},
            result=result,
            session_id=session_id or "",
            task_id=task_id or "",
            tool_call_id=tool_call_id or "",
            duration_ms=duration_ms,
        )
    except Exception as exc:  # hooks must never break the agent
        logger.warning("soul-reflection tool capture failed: %s", exc)
    return None

def _cmd_status(raw_args: str = "") -> str:
    return tools.soul_status({})


def _cmd_reflect(raw_args: str = "") -> str:
    return tools.soul_reflect({"focus": raw_args.strip() or "manual reflection", "force": True})


def _cmd_goal(raw_args: str = "") -> str:
    return tools.soul_goal({})

def _cmd_next(raw_args: str = "") -> str:
    return tools.soul_next({})


def register(ctx):
    ctx.register_tool(name="soul_reflect", toolset="soul_reflection", schema=schemas.SOUL_REFLECT, handler=tools.soul_reflect)
    ctx.register_tool(name="soul_status", toolset="soul_reflection", schema=schemas.SOUL_STATUS, handler=tools.soul_status)
    ctx.register_tool(name="soul_feedback", toolset="soul_reflection", schema=schemas.SOUL_FEEDBACK, handler=tools.soul_feedback)
    ctx.register_tool(name="soul_propose_improvement", toolset="soul_reflection", schema=schemas.SOUL_PROPOSE_IMPROVEMENT, handler=tools.soul_propose_improvement)
    ctx.register_tool(name="soul_ego_status", toolset="soul_reflection", schema=schemas.SOUL_EGO_STATUS, handler=tools.soul_ego_status)
    ctx.register_tool(name="soul_goal", toolset="soul_reflection", schema=schemas.SOUL_GOAL, handler=tools.soul_goal)
    ctx.register_tool(name="soul_next", toolset="soul_reflection", schema=schemas.SOUL_NEXT, handler=tools.soul_next)

    ctx.register_hook("post_llm_call", _post_llm_call)
    ctx.register_hook("pre_llm_call", _pre_llm_call)
    ctx.register_hook("post_tool_call", _post_tool_call)

    ctx.register_command("soul-status", handler=_cmd_status, description="Show Soul Reflection plugin status")
    ctx.register_command("soul-ego", handler=lambda raw_args="": tools.soul_ego_status({}), description="Show Soul Reflection ego_state")
    ctx.register_command("soul-goal", handler=_cmd_goal, description="Show the current Soul Reflection operating goal")
    ctx.register_command("soul-next", handler=_cmd_next, description="Show the next concrete Soul Reflection action")
    ctx.register_command("soul-reflect", handler=_cmd_reflect, description="Run a Soul Reflection cycle")

    # Optional bundled skill, if present.
    skill = Path(__file__).parent / "skills" / "soul-reflection" / "SKILL.md"
    if skill.exists():
        ctx.register_skill("soul-reflection", skill)
