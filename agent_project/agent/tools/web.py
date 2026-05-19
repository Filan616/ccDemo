"""web_fetch tool. HTTP GET only."""
from __future__ import annotations

from typing import Any
from urllib.parse import urlparse

from agent.core.state import AgentState
from agent.tools.base import AgentTool


async def _web_fetch(input: dict[str, Any], state: AgentState) -> str:
    url: str = input["url"]
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        return f"REFUSED: unsupported scheme {parsed.scheme}"
    try:
        import httpx
    except ImportError:
        return "ERROR: httpx not installed"
    timeout = float(input.get("timeout", 15.0))
    try:
        async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as c:
            r = await c.get(url)
            text = r.text
            return f"HTTP {r.status_code} {url}\n--- body ---\n{text}"
    except Exception as exc:  # noqa: BLE001
        return f"ERROR: {type(exc).__name__}: {exc}"


WEB_FETCH = AgentTool(
    name="web_fetch",
    description="Fetch a URL via HTTP GET. Read-only.",
    input_schema={
        "type": "object",
        "properties": {
            "url": {"type": "string"},
            "timeout": {"type": "number", "default": 15.0},
        },
        "required": ["url"],
    },
    required_permission="external_read",
    is_concurrent_safe=True,
    mutates_workspace=False,
    execute=_web_fetch,
)
