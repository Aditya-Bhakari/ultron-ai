"""Three-level permission registry and Emergency Stop kill switch.

Phase 6 foundation: NO unrestricted shell access exists anywhere.
"""

from __future__ import annotations

from dataclasses import dataclass

from database.db import db


@dataclass(frozen=True)
class ToolDefinition:
    id: str
    name: str
    level: str  # READ | PROPOSE | EXECUTE
    phase: str
    description: str
    implemented: bool
    requires_confirmation: bool


TOOL_REGISTRY: list[ToolDefinition] = [
    ToolDefinition(
        id="memory.search",
        name="Search Owner Memory",
        level="READ",
        phase="Phase 3",
        description="Retrieves top relevant confirmed facts from SQLite memory for chat context.",
        implemented=True,
        requires_confirmation=False,
    ),
    ToolDefinition(
        id="documents.search",
        name="Search Uploaded Documents",
        level="READ",
        phase="Phase 3",
        description="Searches owner-uploaded text/code files strictly inside documents/.",
        implemented=True,
        requires_confirmation=False,
    ),
    ToolDefinition(
        id="projects.inspect_metadata",
        name="Read Registered Projects",
        level="READ",
        phase="Phase 1",
        description="Reads project entries stored inside ULTRON's database.",
        implemented=True,
        requires_confirmation=False,
    ),
    ToolDefinition(
        id="tasks.propose_plan",
        name="Propose Task / Study Plan",
        level="PROPOSE",
        phase="Phase 5",
        description="Drafts structured tasks or study plans for owner review before saving.",
        implemented=True,
        requires_confirmation=True,
    ),
    ToolDefinition(
        id="web.research",
        name="Internet Research & Citations",
        level="READ",
        phase="Phase 5",
        description="Planned web search adapter with source verification. Not yet active in Phase 1.",
        implemented=False,
        requires_confirmation=False,
    ),
    ToolDefinition(
        id="local.open_app",
        name="Open Approved Local Application",
        level="EXECUTE",
        phase="Phase 6",
        description="Planned allowlisted launcher (e.g., VS Code, Arduino IDE). Blocked until Phase 6 agent.",
        implemented=False,
        requires_confirmation=True,
    ),
    ToolDefinition(
        id="local.file_write",
        name="Write / Organize Approved Files",
        level="EXECUTE",
        phase="Phase 6",
        description="Planned sandboxed file operation inside owner-approved folders. Explicit confirm required.",
        implemented=False,
        requires_confirmation=True,
    ),
]


def is_emergency_stop_active() -> bool:
    return bool(db.get_setting("emergency_stop", False))


def set_emergency_stop(active: bool, actor: str = "owner") -> bool:
    db.set_setting("emergency_stop", bool(active))
    db.log_activity(
        event_type="security.emergency_stop",
        severity="security" if active else "info",
        actor=actor,
        message=(
            "EMERGENCY STOP activated — all tool actions disabled."
            if active
            else "Emergency stop cleared — READ/PROPOSE tools re-enabled."
        ),
        metadata={"emergency_stop": bool(active)},
    )
    return bool(active)


def list_tools_status() -> dict:
    stopped = is_emergency_stop_active()
    return {
        "emergency_stop": stopped,
        "levels": {
            "READ": "Reads approved information without changing files or settings.",
            "PROPOSE": "Prepares an action preview awaiting explicit owner review.",
            "EXECUTE": "Performs an approved operation after confirmation (disabled by emergency stop).",
        },
        "shell_access": False,
        "tools": [
            {
                "id": t.id,
                "name": t.name,
                "level": t.level,
                "phase": t.phase,
                "description": t.description,
                "implemented": t.implemented,
                "requires_confirmation": t.requires_confirmation,
                "runtime_enabled": (not stopped) and t.implemented and t.level != "EXECUTE",
            }
            for t in TOOL_REGISTRY
        ],
    }
