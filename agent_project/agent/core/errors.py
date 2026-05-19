"""Domain-specific error types."""
from __future__ import annotations


class AgentError(Exception):
    """Base error for the agent harness."""


class ConfigError(AgentError):
    """Configuration / environment problem (e.g. missing API key)."""


class ToolExecutionError(AgentError):
    """A tool failed to execute. Carries a user-readable message."""


class PermissionDeniedError(AgentError):
    """A permission gate refused a tool call."""


class VerificationError(AgentError):
    """Verification loop failed to converge."""


class InterruptedByUserError(AgentError):
    """User aborted the current operation."""
