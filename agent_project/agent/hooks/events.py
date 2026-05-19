"""Hook event types and engine."""
from __future__ import annotations

from enum import Enum


class HookEvent(str, Enum):
    SESSION_START = "SessionStart"
    SESSION_END = "SessionEnd"
    USER_PROMPT_SUBMIT = "UserPromptSubmit"
    PRE_LLM_CALL = "PreLLMCall"
    POST_LLM_CALL = "PostLLMCall"
    PRE_TOOL_USE = "PreToolUse"
    POST_TOOL_USE = "PostToolUse"
    POST_TOOL_USE_FAIL = "PostToolUseFail"
    PERMISSION_DENIED = "PermissionDenied"
    SUBAGENT_START = "SubagentStart"
    SUBAGENT_STOP = "SubagentStop"
    INTERRUPT = "Interrupt"
    CHECKPOINT_SAVED = "CheckpointSaved"
    VERIFICATION_START = "VerificationStart"
    VERIFICATION_END = "VerificationEnd"
