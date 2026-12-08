import { Box, Link, Stack, Typography } from "@mui/material";
import { Link as RouterLink } from "react-router-dom";
import { useIncidents } from "../api/useIncidents";
import type { Incident, IncidentSeverity } from "../api/types";
import { tokens } from "../theme";
import { Tally, type TallyState } from "./Tally";

const TALLY: Record<IncidentSeverity, TallyState> = {
  critical: "live",
  warning: "degraded",
  info: "idle",
};

function clock(iso: string): string {
  return new Date(iso).toLocaleTimeString("en-GB", { hour12: false });
}

function IncidentRow({ incident }: { incident: Incident }) {
  const acknowledged = incident.status !== "open";
  return (
    <Box
      component={RouterLink}
      to={`/alerts?incident=${incident.id}`}
      sx={{
        display: "block",
        px: 2,
        py: 1.25,
        borderBottom: "1px solid",
        borderColor: "divider",
        color: "inherit",
        textDecoration: "none",
        "&:hover": { bgcolor: "#F4F4F2" },
        "&:focus-visible": { outline: `2px solid ${tokens.ink}`, outlineOffset: -2 },
      }}
    >
      <Stack direction="row" spacing={1} alignItems="center">
        <Tally state={TALLY[incident.severity]} size={9} label={incident.severity} />
        <Typography sx={{ fontSize: 12.5, fontWeight: 600, flex: 1 }} noWrap>
          {incident.event_type.toUpperCase()} · {incident.camera_name || "unknown camera"}
        </Typography>
        <Typography
          sx={{
            fontFamily: '"IBM Plex Mono", ui-monospace, monospace',
            fontSize: 10.5,
            color: "text.secondary",
          }}
        >
          {clock(incident.last_seen_at)}
        </Typography>
      </Stack>
      <Typography sx={{ fontSize: 11, color: "text.secondary", mt: 0.25, pl: "17px" }} noWrap>
        {acknowledged ? incident.status : `${Math.round(incident.confidence * 100)}% · unacknowledged`}
      </Typography>
    </Box>
  );
}

/**
 * Fixed dock, deliberately not a floating card: an unacknowledged incident
 * must never be scrollable out of sight. Data comes from the incident API and
 * polls while the tab is visible.
 */
export function IncidentQueue() {
  const { incidents, summary, loading, error } = useIncidents({ active: true, limit: 8 });

  return (
    <Box
      component="aside"
      aria-label="Incident queue"
      sx={{
        width: 344,
        flex: "0 0 344px",
        borderLeft: "1px solid",
        borderColor: "divider",
        bgcolor: tokens.surface,
        display: "flex",
        flexDirection: "column",
        minHeight: 0,
        "@media (max-width: 1023px)": { display: "none" },
      }}
    >
      <Stack
        direction="row"
        alignItems="center"
        justifyContent="space-between"
        sx={{ px: 2, py: 1.5, borderBottom: "1px solid", borderColor: "divider" }}
      >
        <Stack direction="row" spacing={1} alignItems="center">
          <Tally
            state={summary?.open_by_severity.critical ? "live" : "idle"}
            size={9}
            label="queue state"
          />
          <Typography sx={{ fontSize: 13, fontWeight: 600 }}>Incident queue</Typography>
        </Stack>
        <Typography
          component={RouterLink}
          to="/alerts"
          sx={{
            fontFamily: '"IBM Plex Mono", ui-monospace, monospace',
            fontSize: 11,
            color: "text.secondary",
            textDecoration: "none",
            "&:hover": { color: "text.primary" },
          }}
        >
          {loading ? "…" : `${summary?.active ?? 0} open`}
        </Typography>
      </Stack>

      <Box sx={{ flex: 1, overflowY: "auto", minHeight: 0 }}>
        {error && (
          <Box sx={{ px: 2, py: 3 }}>
            <Typography sx={{ fontSize: 12.5, color: "error.main" }}>{error}</Typography>
          </Box>
        )}
        {!error && incidents.length === 0 && (
          <Box sx={{ px: 2, py: 3 }}>
            <Typography sx={{ fontSize: 13, color: "text.primary" }}>
              No active incidents.
            </Typography>
            <Typography sx={{ fontSize: 12, color: "text.secondary", mt: 1 }}>
              The perception loop is watching every camera with a detector enabled. A confirmed
              event — after temporal and structural verification — appears here.
            </Typography>
          </Box>
        )}
        {incidents.map((incident) => (
          <IncidentRow key={incident.id} incident={incident} />
        ))}
      </Box>

      <Box
        sx={{
          px: 2,
          py: 1.5,
          borderTop: "1px solid",
          borderColor: "divider",
          display: "flex",
          justifyContent: "space-between",
          gap: 1,
        }}
      >
        <Typography
          sx={{
            fontFamily: '"IBM Plex Mono", ui-monospace, monospace',
            fontSize: 10.5,
            color: "text.secondary",
          }}
        >
          critical {summary?.open_by_severity.critical ?? 0} · warning{" "}
          {summary?.open_by_severity.warning ?? 0}
        </Typography>
        <Link
          component={RouterLink}
          to="/alerts"
          underline="hover"
          sx={{ fontSize: 11, color: "text.secondary", whiteSpace: "nowrap" }}
        >
          Open workspace
        </Link>
      </Box>
    </Box>
  );
}
