"""Role definitions and authorisation helpers."""

from __future__ import annotations

from enum import StrEnum


class Role(StrEnum):
    ADMIN = "admin"
    OPERATOR = "operator"
    RESPONDER = "responder"
    VIEWER = "viewer"


ALL_ROLES: tuple[str, ...] = tuple(role.value for role in Role)


def is_known_role(value: str) -> bool:
    return value in ALL_ROLES


# Capability map used by the API layer and the dashboard.
# Keep it explicit: deny by default, allow by name.
CAPABILITIES: dict[str, frozenset[str]] = {
    Role.ADMIN: frozenset(
        {
            "camera:read",
            "camera:write",
            "camera:delete",
            "incident:read",
            "incident:ack",
            "incident:assign",
            "incident:escalate",
            "incident:resolve",
            "admin:read",
            "admin:write",
            "analytics:read",
        }
    ),
    Role.OPERATOR: frozenset(
        {
            "camera:read",
            "camera:write",
            "incident:read",
            "incident:ack",
            "incident:assign",
            "incident:escalate",
            "incident:resolve",
            "analytics:read",
        }
    ),
    Role.RESPONDER: frozenset(
        {
            "camera:read",
            "incident:read",
            "incident:ack",
            "incident:resolve",
        }
    ),
    Role.VIEWER: frozenset({"camera:read", "incident:read"}),
}


def has_capability(role: str, capability: str) -> bool:
    return capability in CAPABILITIES.get(role, frozenset())
