import { useMemo, useState } from "react";
import {
  Box,
  Button,
  IconButton,
  MenuItem,
  Stack,
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableRow,
  TextField,
  Typography,
} from "@mui/material";
import RefreshRoundedIcon from "@mui/icons-material/RefreshRounded";
import FilterAltOffRoundedIcon from "@mui/icons-material/FilterAltOffRounded";
import DownloadRoundedIcon from "@mui/icons-material/DownloadRounded";
import VisibilityOutlinedIcon from "@mui/icons-material/VisibilityOutlined";
import { useNavigate, useSearchParams } from "react-router-dom";
import { describeError, getBlob } from "../api/client";
import type { IncidentSeverity, IncidentStatus } from "../api/types";
import { useCameras } from "../api/useCameras";
import { useIncidents } from "../api/useIncidents";
import { useAuth } from "../auth/AuthContext";
import { can } from "../auth/capabilities";
import Breadcrumbs from "../components/Breadcrumbs";
import {
  EmptyState,
  ErrorState,
  LoadingState,
  PageHeader,
  SectionCard,
  SeverityBadge,
  StatusBadge,
} from "../components/ui";
import { eventLabel, relative, statusLabel } from "../lib/format";

const STATUSES: Array<{ value: string; label: string }> = [
  { value: "", label: "Any status" },
  { value: "open", label: "Pending review" },
  { value: "acknowledged", label: "Acknowledged" },
  { value: "assigned", label: "Assigned" },
  { value: "escalated", label: "Escalated" },
  { value: "resolved", label: "Resolved" },
  { value: "active", label: "Active (not resolved)" },
];

const SEVERITIES: IncidentSeverity[] = ["critical", "warning", "info"];

const EVENT_TYPES = ["fire", "smoke", "fall", "violence", "accident", "panic"];

const PERIODS = [
  { value: "today", label: "Today" },
  { value: "7d", label: "Last 7 days" },
  { value: "30d", label: "Last 30 days" },
  { value: "all", label: "All time" },
];

const PAGE_SIZE = 50;

function sinceFor(period: string): string | undefined {
  const now = Date.now();
  if (period === "today") return new Date(new Date().setHours(0, 0, 0, 0)).toISOString();
  if (period === "7d") return new Date(now - 7 * 864e5).toISOString();
  if (period === "30d") return new Date(now - 30 * 864e5).toISOString();
  return undefined;
}

export function Incidents() {
  const [searchParams, setSearchParams] = useSearchParams();
  const navigate = useNavigate();
  const { user } = useAuth();
  const { cameras } = useCameras();

  const [exporting, setExporting] = useState(false);
  const [exportError, setExportError] = useState<string | null>(null);

  const status = searchParams.get("status") ?? "";
  const severity = (searchParams.get("severity") ?? "") as IncidentSeverity | "";
  const eventType = searchParams.get("event_type") ?? "";
  const cameraId = searchParams.get("camera") ?? "";
  const period = searchParams.get("period") ?? "30d";
  const query = searchParams.get("q") ?? "";
  const page = Math.max(1, Number(searchParams.get("page") ?? "1") || 1);
  const active = status === "active";

  const { incidents, summary, loading, error, reload } = useIncidents({
    status: status && !active ? (status as IncidentStatus) : undefined,
    active,
    severity: severity || undefined,
    event_type: eventType || undefined,
    camera_id: cameraId || undefined,
    q: query || undefined,
    since: sinceFor(period),
    limit: PAGE_SIZE,
    offset: (page - 1) * PAGE_SIZE,
    pollMs: 15_000,
    withSummary: true,
  });

  function update(patch: Record<string, string>) {
    const next = new URLSearchParams(searchParams);
    for (const [key, value] of Object.entries(patch)) {
      if (value) next.set(key, value);
      else next.delete(key);
    }
    if (!("page" in patch)) next.delete("page");
    setSearchParams(next, { replace: true });
  }

  function reset() {
    setSearchParams(new URLSearchParams(), { replace: true });
  }

  const filterCount = [status, severity, eventType, cameraId, query, period === "all" ? "" : period].filter(
    Boolean,
  ).length;

  async function exportCsv() {
    setExporting(true);
    setExportError(null);
    try {
      const params = new URLSearchParams({ days: period === "today" ? "1" : period === "7d" ? "7" : "30" });
      if (cameraId) params.set("camera_id", cameraId);
      if (eventType) params.set("event_type", eventType);
      if (severity) params.set("severity", severity);
      const blob = await getBlob(`/reports/incidents.csv?${params.toString()}`);
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = `sentinel-incidents-${new Date().toISOString().slice(0, 10)}.csv`;
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
      URL.revokeObjectURL(url);
    } catch (caught) {
      setExportError(describeError(caught));
    } finally {
      setExporting(false);
    }
  }

  const seasonLabel = useMemo(() => {
    if (active) return "Active incidents";
    return status ? `${statusLabel(status)} incidents` : "All incidents";
  }, [active, status]);

  return (
    <Box>
      <Breadcrumbs />
      <PageHeader
        title="Incident history"
        description="Every verified detection with its verification state, evidence and response trail."
        meta={
          <Typography sx={{ fontSize: 12, color: "text.secondary" }}>
            {summary
              ? `${summary.active} active · ${summary.by_status.resolved ?? 0} resolved · ${
                  summary.open_by_severity.critical ?? 0
                } critical pending`
              : "loading counters"}
          </Typography>
        }
        actions={
          <>
            <Button
              size="small"
              variant="outlined"
              startIcon={<RefreshRoundedIcon />}
              onClick={() => void reload()}
              disabled={loading}
            >
              Refresh
            </Button>
            {can(user?.role, "analytics:read") && (
              <Button
                size="small"
                variant="outlined"
                startIcon={<DownloadRoundedIcon />}
                onClick={() => void exportCsv()}
                disabled={exporting}
              >
                {exporting ? "Exporting…" : "Export CSV"}
              </Button>
            )}
          </>
        }
      />

      {exportError && (
        <Box sx={{ mb: 2 }}>
          <ErrorState message={exportError} />
        </Box>
      )}

      <SectionCard noPadding>
        <Stack
          direction={{ xs: "column", lg: "row" }}
          spacing={1.5}
          alignItems={{ xs: "stretch", lg: "center" }}
          flexWrap="wrap"
          useFlexGap
          sx={{ px: 2, py: 1.5, borderBottom: "1px solid", borderColor: "divider" }}
        >
          <TextField
            select
            size="small"
            label="Status"
            value={status}
            onChange={(event) => update({ status: event.target.value })}
            sx={{ minWidth: 165 }}
          >
            {STATUSES.map((option) => (
              <MenuItem key={option.value} value={option.value}>
                {option.label}
              </MenuItem>
            ))}
          </TextField>

          <TextField
            select
            size="small"
            label="Severity"
            value={severity}
            onChange={(event) => update({ severity: event.target.value })}
            sx={{ minWidth: 130 }}
          >
            <MenuItem value="">Any severity</MenuItem>
            {SEVERITIES.map((value) => (
              <MenuItem key={value} value={value} sx={{ textTransform: "capitalize" }}>
                {value}
              </MenuItem>
            ))}
          </TextField>

          <TextField
            select
            size="small"
            label="Event"
            value={eventType}
            onChange={(event) => update({ event_type: event.target.value })}
            sx={{ minWidth: 130 }}
          >
            <MenuItem value="">Any event</MenuItem>
            {EVENT_TYPES.map((value) => (
              <MenuItem key={value} value={value}>
                {eventLabel(value)}
              </MenuItem>
            ))}
          </TextField>

          <TextField
            select
            size="small"
            label="Camera"
            value={cameraId}
            onChange={(event) => update({ camera: event.target.value })}
            sx={{ minWidth: 185 }}
          >
            <MenuItem value="">All cameras</MenuItem>
            {cameras.map((camera) => (
              <MenuItem key={camera.id} value={camera.id}>
                {camera.name}
              </MenuItem>
            ))}
          </TextField>

          <TextField
            select
            size="small"
            label="Period"
            value={period}
            onChange={(event) => update({ period: event.target.value })}
            sx={{ minWidth: 135 }}
          >
            {PERIODS.map((option) => (
              <MenuItem key={option.value} value={option.value}>
                {option.label}
              </MenuItem>
            ))}
          </TextField>

          <TextField
            size="small"
            placeholder="Search id, camera, event"
            value={query}
            onChange={(event) => update({ q: event.target.value })}
            sx={{ flex: 1, minWidth: 180 }}
          />

          <Button
            size="small"
            variant="outlined"
            startIcon={<FilterAltOffRoundedIcon />}
            onClick={reset}
            disabled={filterCount === 0 && page === 1}
            sx={{ whiteSpace: "nowrap" }}
          >
            Clear
          </Button>
        </Stack>

        <Typography
          sx={{
            px: 2,
            py: 1,
            fontSize: 11,
            color: "text.secondary",
            borderBottom: "1px solid",
            borderColor: "divider",
          }}
        >
          {seasonLabel} · newest confirmed first · {PAGE_SIZE} per page
        </Typography>

        {error && (
          <Box sx={{ p: 2 }}>
            <ErrorState message={error} onRetry={() => void reload()} />
          </Box>
        )}

        {loading && incidents.length === 0 ? (
          <LoadingState label="Loading incidents…" />
        ) : incidents.length === 0 ? (
          <EmptyState
            title="No incidents match"
            description={
              filterCount > 0
                ? "No incident matches these filters. Widen the period or clear the filters."
                : "Confirmed detections appear here after temporal verification. A single ambiguous frame does not create an incident."
            }
            action={
              filterCount > 0 ? (
                <Button size="small" onClick={reset}>
                  Clear filters
                </Button>
              ) : undefined
            }
          />
        ) : (
          <Box sx={{ overflowX: "auto" }}>
            <Table size="small" sx={{ minWidth: 920 }}>
              <TableHead>
                <TableRow>
                  <TableCell>Incident</TableCell>
                  <TableCell>Event</TableCell>
                  <TableCell>Camera</TableCell>
                  <TableCell>Severity</TableCell>
                  <TableCell>Status</TableCell>
                  <TableCell>Detected</TableCell>
                  <TableCell>Assigned</TableCell>
                  <TableCell align="right">Open</TableCell>
                </TableRow>
              </TableHead>
              <TableBody>
                {incidents.map((incident) => (
                  <TableRow
                    key={incident.id}
                    hover
                    sx={{ cursor: "pointer" }}
                    onClick={() => navigate(`/incidents/${incident.id}`)}
                  >
                    <TableCell>
                      <Typography
                        sx={{
                          fontFamily: '"IBM Plex Mono", ui-monospace, monospace',
                          fontSize: 11.5,
                          fontWeight: 600,
                        }}
                      >
                        #{incident.id.slice(0, 8)}
                      </Typography>
                      <Typography sx={{ fontSize: 10.5, color: "text.secondary" }}>
                        {Math.round(incident.confidence * 100)}% · {incident.detection_count} hits
                      </Typography>
                    </TableCell>
                    <TableCell>
                      <Typography sx={{ fontSize: 12.5, fontWeight: 600 }}>
                        {eventLabel(incident.event_type)}
                      </Typography>
                    </TableCell>
                    <TableCell>
                      <Typography sx={{ fontSize: 12 }}>
                        {incident.camera_name || "unknown"}
                      </Typography>
                    </TableCell>
                    <TableCell>
                      <SeverityBadge severity={incident.severity} />
                    </TableCell>
                    <TableCell>
                      <StatusBadge status={incident.status} />
                    </TableCell>
                    <TableCell>
                      <Typography sx={{ fontSize: 11.5 }}>
                        {relative(incident.first_seen_at)}
                      </Typography>
                      <Typography sx={{ fontSize: 10.5, color: "text.secondary" }}>
                        {new Date(incident.first_seen_at).toLocaleString("en-GB", {
                          hour12: false,
                        })}
                      </Typography>
                    </TableCell>
                    <TableCell>
                      <Typography sx={{ fontSize: 11.5 }}>{incident.assigned_to ?? "—"}</Typography>
                    </TableCell>
                    <TableCell align="right">
                      <IconButton
                        size="small"
                        onClick={(event) => {
                          event.stopPropagation();
                          navigate(`/incidents/${incident.id}`);
                        }}
                        aria-label={`Open incident ${incident.id}`}
                      >
                        <VisibilityOutlinedIcon fontSize="small" />
                      </IconButton>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </Box>
        )}

        <Stack
          direction="row"
          alignItems="center"
          spacing={1}
          sx={{ px: 2, py: 1.25, borderTop: "1px solid", borderColor: "divider" }}
        >
          <Typography sx={{ fontSize: 11, color: "text.secondary" }}>
            Page {page} · {incidents.length} row{incidents.length === 1 ? "" : "s"}
          </Typography>
          <Box sx={{ ml: "auto", display: "flex", gap: 1 }}>
            <Button
              size="small"
              variant="outlined"
              disabled={page <= 1 || loading}
              onClick={() => update({ page: String(page - 1) })}
            >
              Previous
            </Button>
            <Button
              size="small"
              variant="outlined"
              disabled={incidents.length < PAGE_SIZE || loading}
              onClick={() => update({ page: String(page + 1) })}
            >
              Next
            </Button>
          </Box>
        </Stack>
      </SectionCard>
    </Box>
  );
}

export default Incidents;
