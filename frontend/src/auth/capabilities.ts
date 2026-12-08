import type { Role } from "../api/types";

export type Capability =
  | "camera:read"
  | "camera:write"
  | "camera:delete"
  | "incident:read"
  | "incident:ack"
  | "incident:assign"
  | "incident:escalate"
  | "incident:resolve"
  | "admin:read"
  | "admin:write"
  | "analytics:read";

/** Mirrors backend/app/core/rbac.py. Deny by default. */
const CAPABILITIES: Record<Role, ReadonlySet<Capability>> = {
  admin: new Set<Capability>([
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
  ]),
  operator: new Set<Capability>([
    "camera:read",
    "camera:write",
    "incident:read",
    "incident:ack",
    "incident:assign",
    "incident:escalate",
    "incident:resolve",
    "analytics:read",
  ]),
  responder: new Set<Capability>(["camera:read", "incident:read", "incident:ack", "incident:resolve"]),
  viewer: new Set<Capability>(["camera:read", "incident:read"]),
};

export function can(role: Role | undefined, capability: Capability): boolean {
  if (!role) return false;
  return CAPABILITIES[role].has(capability);
}
