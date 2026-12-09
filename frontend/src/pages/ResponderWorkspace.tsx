import { useMemo } from "react";
import {
  Box,
  Button,
  Card,
  CardContent,
  Stack,
  Typography,
} from "@mui/material";
import RefreshRoundedIcon from "@mui/icons-material/RefreshRounded";
import ArrowForwardRoundedIcon from "@mui/icons-material/ArrowForwardRounded";
import { useNavigate } from "react-router-dom";
import { useIncidents } from "../api/useIncidents";
import { useAuth } from "../auth/AuthContext";
import Breadcrumbs from "../components/Breadcrumbs";
import {
  EmptyState,
  ErrorState,
  LoadingState,
  PageHeader,
  SectionCard,
  SeverityBadge,
  StatCard,
  StatusBadge,
} from "../components/ui";
import { eventLabel, relative, stamp } from "../lib/format";

/**
 * Responder view: a phone-first queue of the incidents assigned to the signed-in
 * user. The backend already scopes responders to their own assignments; the
 * `assigned_to` filter here keeps operators on the same page honest.
 */
export function ResponderWorkspace() {
  const { user } = useAuth();
  const navigate = useNavigate();

  const { incidents, summary, loading, error, reload } = useIncidents({
    assigned_to: user?.email,
    active: true,
    limit: 50,
    pollMs: 10_000,
    withSummary: true,
  });

  const critical = useMemo(
    () => incidents.filter((incident) => incident.severity === "critical").length,
    [incidents],
  );

  return (
    <Box sx={{ maxWidth: 760, mx: "auto" }}>
      <Breadcrumbs />
      <PageHeader
        title="My assignments"
        description="Incidents assigned to you, newest detection first. Tap a card to open the full record."
        actions={
          <Button
            size="small"
            variant="outlined"
            startIcon={<RefreshRoundedIcon />}
            onClick={() => void reload()}
            disabled={loading}
          >
            Refresh
          </Button>
        }
      />

      <Box
        sx={{
          display: "grid",
          gridTemplateColumns: { xs: "1fr 1fr", sm: "repeat(3, 1fr)" },
          gap: 2,
          mb: 3,
        }}
      >
        <StatCard
          label="Open"
          value={incidents.length}
          hint="assigned and unresolved"
          tone={incidents.length ? "warning" : "success"}
        />
        <StatCard label="Critical" value={critical} tone={critical ? "critical" : "neutral"} />
        <StatCard
          label="Team active"
          value={summary?.active ?? 0}
          hint="all operators"
          tone="neutral"
        />
      </Box>

      {error && <Box sx={{ mb: 2 }}><ErrorState message={error} onRetry={() => void reload()} /></Box>}

      {loading && incidents.length === 0 ? (
        <LoadingState label="Loading your assignments…" />
      ) : incidents.length === 0 ? (
        <EmptyState
          title="Nothing assigned right now"
          description="When an operator assigns you an incident it appears here immediately. Keep this page open — it refreshes every 10 seconds."
        />
      ) : (
        <Stack spacing={1.5}>
          {incidents.map((incident) => (
            <Card
              key={incident.id}
              variant="outlined"
              sx={{
                borderColor: "divider",
                borderLeft: "3px solid",
                borderLeftColor:
                  incident.severity === "critical"
                    ? "error.main"
                    : incident.severity === "warning"
                      ? "warning.main"
                      : "info.main",
                cursor: "pointer",
                transition: "background-color 120ms ease",
                "&:hover": { bgcolor: "action.hover" },
              }}
              onClick={() => navigate(`/incidents/${incident.id}`)}
            >
              <CardContent sx={{ p: 2, "&:last-child": { pb: 2 } }}>
                <Stack direction="row" alignItems="center" spacing={1} sx={{ mb: 0.75 }}>
                  <Typography sx={{ fontSize: 14, fontWeight: 700 }}>
                    {eventLabel(incident.event_type)}
                  </Typography>
                  <SeverityBadge severity={incident.severity} />
                  <StatusBadge status={incident.status} />
                  <Typography
                    sx={{
                      ml: "auto",
                      fontFamily: '"IBM Plex Mono", ui-monospace, monospace',
                      fontSize: 10.5,
                      color: "text.secondary",
                    }}
                  >
                    #{incident.id.slice(0, 8)}
                  </Typography>
                </Stack>

                <Typography sx={{ fontSize: 13, mb: 0.5 }}>
                  {incident.camera_name || "Unknown camera"}
                </Typography>
                <Typography sx={{ fontSize: 12, color: "text.secondary" }}>
                  Detected {relative(incident.first_seen_at)} · {stamp(incident.first_seen_at)}
                </Typography>
                <Typography sx={{ fontSize: 11.5, color: "text.secondary", mt: 0.25 }}>
                  {Math.round(incident.confidence * 100)}% confidence ·{" "}
                  {incident.detection_count} verified hit
                  {incident.detection_count === 1 ? "" : "s"}
                </Typography>

                <Stack
                  direction="row"
                  alignItems="center"
                  spacing={1}
                  sx={{ mt: 1.5 }}
                >
                  <Button
                    size="small"
                    variant="contained"
                    endIcon={<ArrowForwardRoundedIcon />}
                    onClick={(event) => {
                      event.stopPropagation();
                      navigate(`/incidents/${incident.id}`);
                    }}
                  >
                    Open record
                  </Button>
                  {incident.camera_id && (
                    <Button
                      size="small"
                      onClick={(event) => {
                        event.stopPropagation();
                        navigate(`/monitoring?camera=${incident.camera_id}`);
                      }}
                    >
                      Live view
                    </Button>
                  )}
                </Stack>
              </CardContent>
            </Card>
          ))}
        </Stack>
      )}

      <SectionCard
        title="How assignment works"
        subtitle="Operational note"
        sx={{ mt: 3 }}
      >
        <Typography sx={{ fontSize: 12.5, color: "text.secondary" }}>
          A responder sees only incidents assigned to their account. Acknowledge and resolve
          actions still require the matching capability, and every transition is written to the
          audit log with your account as the actor.
        </Typography>
      </SectionCard>
    </Box>
  );
}

export default ResponderWorkspace;
