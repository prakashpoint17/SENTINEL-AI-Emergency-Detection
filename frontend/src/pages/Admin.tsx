import { Box, Stack, Typography } from "@mui/material";
import type { ReactNode } from "react";
import { useDetectionHealth } from "../api/useDetectionHealth";
import { useHealth } from "../api/useHealth";
import { useAuth } from "../auth/AuthContext";
import { Tally } from "../components/Tally";
import { tokens } from "../theme";

const ROLES = ["admin", "operator", "responder", "viewer"] as const;

const CAPABILITY_MATRIX: Array<{ capability: string; allow: Record<string, boolean> }> = [
  { capability: "camera:read", allow: { admin: true, operator: true, responder: true, viewer: true } },
  { capability: "camera:write", allow: { admin: true, operator: true, responder: false, viewer: false } },
  { capability: "camera:delete", allow: { admin: true, operator: false, responder: false, viewer: false } },
  { capability: "incident:read", allow: { admin: true, operator: true, responder: true, viewer: true } },
  { capability: "incident:ack", allow: { admin: true, operator: true, responder: true, viewer: false } },
  { capability: "incident:assign", allow: { admin: true, operator: true, responder: false, viewer: false } },
  { capability: "incident:escalate", allow: { admin: true, operator: true, responder: false, viewer: false } },
  { capability: "incident:resolve", allow: { admin: true, operator: true, responder: true, viewer: false } },
  { capability: "analytics:read", allow: { admin: true, operator: true, responder: false, viewer: false } },
  { capability: "admin:read", allow: { admin: true, operator: false, responder: false, viewer: false } },
  { capability: "admin:write", allow: { admin: true, operator: false, responder: false, viewer: false } },
];

function Panel({ title, children }: { title: string; children: ReactNode }) {
  return (
    <Box sx={{ border: "1px solid", borderColor: "divider", bgcolor: tokens.surface }}>
      <Box sx={{ px: 2, py: 1.25, borderBottom: "1px solid", borderColor: "divider" }}>
        <Typography sx={{ fontSize: 12.5, fontWeight: 600 }}>{title}</Typography>
      </Box>
      <Box sx={{ px: 2, py: 1.5 }}>{children}</Box>
    </Box>
  );
}

export function Admin() {
  const { user } = useAuth();
  const { health, online } = useHealth(15_000);
  const { health: detection, error: detectionError } = useDetectionHealth(15_000);

  return (
    <Box sx={{ display: "grid", gridTemplateColumns: { xs: "1fr", lg: "1fr 1.3fr" }, gap: 3 }}>
      <Stack spacing={2}>
        <Panel title="Runtime">
          <Stack spacing={1}>
            <Stack direction="row" spacing={1} alignItems="center">
              <Tally state={online === null ? "idle" : online ? "live" : "degraded"} size={9} />
              <Typography sx={{ fontSize: 12.5 }}>
                {online === null
                  ? "Checking API and database…"
                  : online
                    ? "API and database reachable"
                    : "API or database unreachable"}
              </Typography>
            </Stack>
            {[
              ["version", health?.version ?? "—"],
              ["environment", health?.environment ?? "—"],
              ["database", health ? (health.database ? "connected" : "down") : "—"],
              [
                "ingestion",
                health?.ingestion
                  ? `${health.ingestion.live}/${health.ingestion.workers} workers live`
                  : "—",
              ],
              [
                "perception",
                health?.detection
                  ? `${health.detection.cameras} cameras · ${health.detection.incidents} incidents`
                  : "—",
              ],
              ["signed in as", user?.email ?? "—"],
              ["role", user?.role ?? "—"],
            ].map(([label, value]) => (
              <Stack key={label} direction="row" spacing={2}>
                <Typography sx={{ fontSize: 12, color: "text.secondary", width: 120 }}>
                  {label}
                </Typography>
                <Typography
                  sx={{ fontFamily: '"IBM Plex Mono", ui-monospace, monospace', fontSize: 12 }}
                >
                  {value}
                </Typography>
              </Stack>
            ))}
          </Stack>
        </Panel>

        <Panel title="Detectors">
          {detectionError && (
            <Typography sx={{ fontSize: 12, color: "error.main" }}>{detectionError}</Typography>
          )}
          {!detectionError && !detection && (
            <Typography sx={{ fontSize: 12, color: "text.secondary" }}>Loading…</Typography>
          )}
          {detection && (
            <Stack spacing={1.5}>
              <Stack direction="row" spacing={1} alignItems="center">
                <Tally state={detection.running ? "live" : "degraded"} size={9} />
                <Typography sx={{ fontSize: 12.5 }}>
                  {detection.running ? "Perception loop running" : "Perception loop stopped"} ·{" "}
                  {detection.detection_fps}/s per camera · verification{" "}
                  {detection.verification ? "on" : "off"}
                </Typography>
              </Stack>
              {Object.entries(detection.plugins).map(([key, plugin]) => (
                <Box
                  key={key}
                  sx={{ borderTop: "1px solid", borderColor: "divider", pt: 1.25 }}
                >
                  <Stack direction="row" spacing={1} alignItems="center">
                    <Tally
                      state={plugin.loaded ? "live" : plugin.model_present ? "degraded" : "offline"}
                      size={9}
                    />
                    <Typography sx={{ fontSize: 12.5, fontWeight: 600 }}>
                      {plugin.name}
                    </Typography>
                  </Stack>
                  <Typography
                    sx={{
                      fontFamily: '"IBM Plex Mono", ui-monospace, monospace',
                      fontSize: 11,
                      color: "text.secondary",
                      mt: 0.5,
                    }}
                  >
                    {plugin.model_name}@{plugin.model_version} · {plugin.device} ·{" "}
                    {plugin.imgsz}px · {plugin.inferences} inferences
                  </Typography>
                  <Typography sx={{ fontSize: 11, color: "text.secondary" }}>
                    classes: {plugin.classes.length ? plugin.classes.join(", ") : "not loaded"} ·
                    last {plugin.last_latency_ms ?? "—"} ms
                  </Typography>
                  <Typography sx={{ fontSize: 11, color: "text.secondary" }}>
                    {plugin.num_frames
                      ? `${plugin.num_frames}-frame clips · classify every ${
                          plugin.classify_interval_seconds ?? "—"
                        }s · hold ${plugin.hold_seconds ?? "—"}s`
                      : plugin.min_interval_seconds
                        ? `sampled every ${plugin.min_interval_seconds}s`
                        : "every sampled frame"}
                    {plugin.structural_verification ? " · structural check" : ""}
                  </Typography>
                  {plugin.last_error && (
                    <Typography sx={{ fontSize: 11, color: "error.main", mt: 0.5 }}>
                      {plugin.last_error}
                    </Typography>
                  )}
                </Box>
              ))}
            </Stack>
          )}
        </Panel>

        <Panel title="Not wired yet">
          <Stack spacing={1}>
            {[
              "Alert delivery (Telegram, ntfy, SMTP, siren) — milestone 5",
              "Audit log viewer — after incident tables",
              "User management — seeded accounts only",
              "Retention and storage quotas — milestone 8",
            ].map((item) => (
              <Typography key={item} sx={{ fontSize: 12, color: "text.secondary" }}>
                {item}
              </Typography>
            ))}
          </Stack>
        </Panel>
      </Stack>

      <Panel title="Role capabilities">
        <Box sx={{ overflowX: "auto" }}>
          <Box
            component="table"
            sx={{
              width: "100%",
              borderCollapse: "collapse",
              fontFamily: '"IBM Plex Mono", ui-monospace, monospace',
              fontSize: 11,
            }}
          >
            <thead>
              <tr>
                <Box component="th" sx={{ textAlign: "left", fontWeight: 500, py: 0.75 }}>
                  capability
                </Box>
                {ROLES.map((role) => (
                  <Box component="th" key={role} sx={{ fontWeight: 500, px: 1, py: 0.75 }}>
                    {role}
                  </Box>
                ))}
              </tr>
            </thead>
            <tbody>
              {CAPABILITY_MATRIX.map((row) => (
                <tr key={row.capability}>
                  <Box
                    component="td"
                    sx={{
                      py: 0.6,
                      borderTop: "1px solid",
                      borderColor: "divider",
                      color: "text.secondary",
                    }}
                  >
                    {row.capability}
                  </Box>
                  {ROLES.map((role) => (
                    <Box
                      component="td"
                      key={role}
                      sx={{
                        textAlign: "center",
                        px: 1,
                        py: 0.6,
                        borderTop: "1px solid",
                        borderColor: "divider",
                        color: row.allow[role] ? "text.primary" : "text.disabled",
                      }}
                    >
                      {row.allow[role] ? "yes" : "—"}
                    </Box>
                  ))}
                </tr>
              ))}
            </tbody>
          </Box>
        </Box>
        <Typography sx={{ fontSize: 11, color: "text.secondary", mt: 1.5 }}>
          Mirrors the backend capability map. Deny by default.
        </Typography>
      </Panel>
    </Box>
  );
}
