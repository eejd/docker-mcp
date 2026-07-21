"""Structured, attributed audit logging for security-sensitive Docker lifecycle actions.

agent-services-hive#116 (spun off from the #27 post-pilot review, finding 5): Docker lifecycle
actions were logged only to ephemeral container stdout with no attribution. This writes one JSON
line per audited action to stderr, so it flows through the container's log driver for durable,
rotated storage instead of being silently absent.

Attribution ceiling: the MCP endpoint here is unauthenticated (loopback-only, post-pilot
finding 4), so no per-agent/persona/session identity is available. ``MCP_AUDIT_SOURCE`` (set
per-container in the deploying compose file — this server is always named ``mcp-docker``, but
the env var keeps the mechanism identical to the sibling ssh-mcp-server fork) is the
finest-grained attribution currently possible.
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from typing import Any

_AUDIT_SOURCE = os.environ.get("MCP_AUDIT_SOURCE", "docker-mcp")


def audit_log(action: str, outcome: str, **fields: Any) -> None:
    """Emit one structured audit record to stderr as a single JSON line.

    Args:
        action: tool/action name, e.g. "start-container".
        outcome: "success" or "error".
        **fields: additional event-specific fields (container_name, error, ...).
    """
    record = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "source": _AUDIT_SOURCE,
        "action": action,
        "outcome": outcome,
        **fields,
    }
    print(f"[AUDIT] {json.dumps(record)}", file=sys.stderr, flush=True)
