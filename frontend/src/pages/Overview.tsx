import { useMemo } from "react";
import Breadcrumbs from "../components/Breadcrumbs";
import {
  Box,
  Button,
  LinearProgress,
  Stack,
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableRow,
  Typography,
} from "@mui/material";
import RefreshRoundedIcon from "@mui/icons-material/RefreshRounded";
import VideocamOutlinedIcon from "@mui/icons-material/VideocamOutlined";
import EmergencyOutlinedIcon from "@mui/icons-material/EmergencyOutlined";
import ReportProblemOutlinedIcon from "@mui/icons-material/ReportProblemOutlined";
import TaskAltOutlinedIcon from "@mui/icons-material/TaskAltOutlined";
import ScienceOutlinedIcon from "@mui/icons-material/ScienceOutlined";
import OpenInNewRoundedIcon from "@mui/icons-material/OpenInNewRounded";
import {
  Area,
  AreaChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Link as RouterLink, useNavigate } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { can } from "../auth/capabilities";
import { useCameras } from "../api/useCameras";
import { useHealth } from "../api/useHealth";
import { useIncidents } from "../api/useIncidents";
import type { Incident } from "../api/types";
import { CameraTile } from "../components/CameraTile";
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
import { dateOnly, duration, eventLabel, relative } from "../lib/format";
import { tokens } from "../theme";

const TREND_TYPES = [
  { key: "fire", label: "Fire", color: "#DC2626" },
  { key: "smoke", label: "Smoke", color: "#D97706" },
  { key: "fall", label: "Fall", color: "#7C3AED" },
  { key: "violence", label: "Violence", color: "#DB2777" },
  { key: "accident", label: "Accident", color: "#2563EB" },
  { key: "panic", label: "Crowd", color: "#0891B2" },
] as const;

function bucketOf(eventType: string): string {
  if (eventType === "fire" || eventType === "smoke") return eventType;
  if (eventType === "fall") return "fall";
  if (eventType === "violence" || eventType === "assault" || eventType === "fight") return "violence";
  if (eventType === "accident" || eventType === "collision") return "accident";
  if (eventType === "panic" || eventType === "crowd") return "panic";
  return "other";
}

function buildTrend(incidents: Incident[]) {
  const days: Array<Record<string, string | number>> = [];
  for (let offset = 6; offset >= 0; offset -= 1) {
    const date = new Date();
    date.setHours(0, 0, 0, 0);
    date.setDate(date.getDate() - offset);
    const row: Record<string, string | number> = { date: date.toISOString(), total: 0 };
    for (const type of TREND_TYPES) row[type.key] = 0;
    days.push(row);
  }
  const byDay = new Map(days.map((row) => [new Date(row.date as string).toDateString(), row]));
  for (const incident of incidents) {
    const key = new Date(incident.first_seen_at).toDateString();
    const row = byDay.get(key);
    if (!row) continue;
    const bucket = bucketOf(incident.event_type);
    if (bucket in row) row[bucket] = Number(row[bucket]) + 1;
    row.total = Number(row.total) + 1;
  }
  return days;
}

export function Overview() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const { cameras, loading: camerasLoading, error: camerasError, reload: reloadCameras } = useCameras();
  const {
    incidents,
    summary,
    loading: incidentsLoading,
    error: incidentsError,
    reload: reloadIncidents,
  } = useIncidents({ active: false, limit: 200, pollMs: 10_000 });
  const { health } = useHealth(20_000);
  const canAnalyse = can(user?.role, "analytics:read");

  const metrics = useMemo(() => {
    const today = new Date().toDateString();
    const active = incidents.filter((incident) => incident.status !== "resolved");
    const critical = active.filter((incident) => incident.severity === "critical");
    const todayCount = incidents.filter(
      (incident) => new Date(incident.first_seen_at).toDateString() === today,
    ).length;
    const acked = incidents
      .filter((incident) => incident.acked_at)
      .map(
        (incident) =>
          (new Date(incident.acked_at as string).getTime() -
            new Date(incident.first_seen_at).getTime()) /
          1000,
      )
      .filter((value) => value >= 0);
    const resolvedList = incidents.filter((incident) => incident.status === "resolved");
    const resolved = resolvedList.length;
    const avgAck = acked.length ? acked.reduce((sum, value) => sum + value, 0) / acked.length : null;
    const resolveDurations = resolvedList
      .filter((incident) => incident.resolved_at)
      .map(
        (incident) =>
          (new Date(incident.resolved_at as string).getTime() -
            new Date(incident.first_seen_at).getTime()) /
          1000,
      )
      .filter((value) => value >= 0);
    const avgResolve = resolveDurations.length
      ? resolveDurations.reduce((sum, value) => sum + value, 0) / resolveDurations.length
      : null;

    const byType = new Map<string, number>();
    for (const incident of incidents) {
      const key = bucketOf(incident.event_type);
      byType.set(key, (byType.get(key) ?? 0) + 1);
    }

    return {
      active,
      critical,
      todayCount,
      resolved,
      avgAck,
      avgResolve,
      byType: [...byType.entries()].sort((a, b) => b[1] - a[1]),
      trend: buildTrend(incidents),
    };
  }, [incidents]);

  const liveCount = health?.ingestion?.live ?? 0;
  const offlineCount = Math.max(0, cameras.length - liveCount);
  const onlinePct = cameras.length ? Math.round((liveCount / cameras.length) * 1000) / 10 : 0;
  const offlinePct = cameras.length ? Math.round((offlineCount / cameras.length) * 1000) / 10 : 0;
  const enabledCameras = cameras.filter((camera) => camera.is_enabled).length;
  const previewCameras = cameras.filter((camera) => camera.is_enabled).slice(0, 4);
  const recent = incidents.slice(0, 5);
  const zoneSummary = useMemo(() => {
    const counts = new Map<string, number>();
    for (const camera of cameras) {
      const key = camera.zone || camera.location || "Unassigned";
      counts.set(key, (counts.get(key) ?? 0) + 1);
    }
    return [...counts.entries()].sort((a, b) => b[1] - a[1]).slice(0, 5);
  }, [cameras]);
  const loading = camerasLoading || incidentsLoading;
  const error = camerasError || incidentsError;

  return (
    <Box>
      <Breadcrumbs />
      <PageHeader
        title={`Good ${new Date().getHours() < 12 ? "morning" : new Date().getHours() < 18 ? "afternoon" : "evening"}, ${user?.full_name?.split(" ")[0] ?? "operator"}`}
        description="Live operational picture across registered cameras and confirmed incidents."
        actions={
          <>
            <Button
              size="small"
              variant="outlined"
              startIcon={<RefreshRoundedIcon />}
              onClick={() => {
                void reloadCameras();
                void reloadIncidents();
              }}
            >
              Refresh
            </Button>
            {can(user?.role, "camera:write") && (
              <Button
                size="small"
                variant="outlined"
                component="a"
                href="/simulation/lab"
                target="_blank"
                rel="noopener noreferrer"
                startIcon={<ScienceOutlinedIcon />}
                endIcon={<OpenInNewRoundedIcon sx={{ fontSize: 14 }} />}
              >
                Simulation lab
              </Button>
            )}
            <Button
              size="small"
              variant="contained"
              startIcon={<VideocamOutlinedIcon />}
              component={RouterLink}
              to="/monitoring"
            >
              Open live wall
            </Button>
          </>
        }
      />

      {error && <Box sx={{ mb: 2 }}><ErrorState message={error} onRetry={() => void reloadIncidents()} /></Box>}
      {loading && incidents.length === 0 && <LoadingState label="Loading operational picture…" />}

      <Box
        sx={{
          display: "grid",
          gridTemplateColumns: { xs: "1fr 1fr", md: "repeat(3, 1fr)", xl: "repeat(6, 1fr)" },
          gap: 2,
          mb: 3,
        }}
      >
        <StatCard
          label="Total cameras"
          value={cameras.length}
          hint={`${enabledCameras} enabled`}
          tone="info"
          icon={<VideocamOutlinedIcon fontSize="small" />}
          onClick={() => navigate("/cameras")}
        />
        <StatCard
          label="Online"
          value={liveCount}
          hint="Streaming live"
          tone={liveCount > 0 ? "success" : "warning"}
          icon={<VideocamOutlinedIcon fontSize="small" />}
          onClick={() => navigate("/cameras/health")}
        />
        <StatCard
          label="Offline"
          value={Math.max(0, cameras.length - liveCount)}
          hint="Disconnected or disabled"
          tone={cameras.length - liveCount > 0 ? "warning" : "neutral"}
          icon={<VideocamOutlinedIcon fontSize="small" />}
          onClick={() => navigate("/cameras/health")}
        />
        <StatCard
          label="Active incidents"
          value={summary?.active ?? metrics.active.length}
          hint="Open, acked and escalated"
          tone={(summary?.active ?? metrics.active.length) > 0 ? "info" : "success"}
          icon={<EmergencyOutlinedIcon fontSize="small" />}
          onClick={() => navigate("/incidents")}
        />
        <StatCard
          label="Critical"
          value={summary?.open_by_severity.critical ?? metrics.critical.length}
          hint="Immediate review"
          tone={(summary?.open_by_severity.critical ?? metrics.critical.length) > 0 ? "critical" : "success"}
          icon={<ReportProblemOutlinedIcon fontSize="small" />}
          onClick={() => navigate("/incidents?severity=critical")}
        />
        <StatCard
          label="Resolved"
          value={summary?.by_status.resolved ?? metrics.resolved}
          hint={`${metrics.todayCount} detected today`}
          tone="success"
          icon={<TaskAltOutlinedIcon fontSize="small" />}
          onClick={() => navigate("/incidents?status=resolved")}
        />
      </Box>

      <Box sx={{ display: "grid", gridTemplateColumns: { xs: "1fr", lg: "1.65fr 1fr" }, gap: 3, mb: 3, alignItems: "start" }}>
        <SectionCard
          title="Live monitoring"
          subtitle="WebSocket previews from enabled cameras"
          action={
            <Button size="small" component={RouterLink} to="/monitoring">
              View all cameras →
            </Button>
          }
        >
          {previewCameras.length === 0 ? (
            <EmptyState
              title="No enabled cameras"
              description="Register a camera or launch a simulation stream to start the perception loop."
              action={
                can(user?.role, "camera:write") ? (
                  <Button component={RouterLink} to="/cameras" variant="contained" size="small">
                    Add camera
                  </Button>
                ) : undefined
              }
            />
          ) : (
            <Box sx={{ display: "grid", gridTemplateColumns: { xs: "1fr", sm: "1fr 1fr" }, gap: 1.5 }}>
              {previewCameras.map((camera) => (
                <CameraTile key={camera.id} camera={camera} />
              ))}
            </Box>
          )}
        </SectionCard>

        <Stack spacing={3}>
          <SectionCard
            title={`Active alerts (${summary?.active ?? metrics.active.length})`}
            subtitle="Latest confirmed detections"
            noPadding
            action={
              <Button size="small" component={RouterLink} to="/incidents">
                View all →
              </Button>
            }
          >
            {recent.length === 0 ? (
              <EmptyState title="No incidents yet" description="Verified events appear here as soon as they are confirmed." />
            ) : (
              <Table size="small">
                <TableHead>
                  <TableRow>
                    <TableCell>Event</TableCell>
                    <TableCell>Severity</TableCell>
                    <TableCell>Status</TableCell>
                    <TableCell align="right">Seen</TableCell>
                  </TableRow>
                </TableHead>
                <TableBody>
                  {recent.map((incident) => (
                    <TableRow
                      key={incident.id}
                      hover
                      sx={{ cursor: "pointer" }}
                      onClick={() => navigate(`/incidents/${incident.id}`)}
                    >
                      <TableCell>
                        <Typography sx={{ fontSize: 12, fontWeight: 600 }}>
                          {eventLabel(incident.event_type)}
                        </Typography>
                        <Typography sx={{ fontSize: 10.5, color: "text.secondary" }}>
                          {incident.camera_name || "unknown camera"}
                        </Typography>
                      </TableCell>
                      <TableCell><SeverityBadge severity={incident.severity} /></TableCell>
                      <TableCell><StatusBadge status={incident.status} /></TableCell>
                      <TableCell align="right">
                        <Typography sx={{ fontSize: 11, color: "text.secondary" }}>
                          {relative(incident.last_seen_at)}
                        </Typography>
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            )}
          </SectionCard>

          <SectionCard
            title="Incident trend · last 7 days"
            subtitle="Confirmed incidents by event family"
            action={
              canAnalyse ? (
                <Button size="small" component={RouterLink} to="/analytics">
                  Analytics →
                </Button>
              ) : undefined
            }
          >
            <Box sx={{ height: 195 }}>
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={metrics.trend} margin={{ top: 8, right: 8, left: -18, bottom: 0 }}>
                  <defs>
                    {TREND_TYPES.map((type) => (
                      <linearGradient key={type.key} id={`grad-${type.key}`} x1="0" y1="0" x2="0" y2="1">
                        <stop offset="5%" stopColor={type.color} stopOpacity={0.38} />
                        <stop offset="95%" stopColor={type.color} stopOpacity={0.02} />
                      </linearGradient>
                    ))}
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke="#273443" vertical={false} />
                  <XAxis
                    dataKey="date"
                    tickFormatter={(value: string) => dateOnly(value)}
                    tick={{ fontSize: 11, fill: "#9AA9BA" }}
                    axisLine={false}
                    tickLine={false}
                  />
                  <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: "#9AA9BA" }} axisLine={false} tickLine={false} />
                  <Tooltip
                    labelFormatter={(value) => new Date(value as string).toLocaleDateString("en-GB")}
                    contentStyle={{
                      fontSize: 12,
                      borderRadius: 8,
                      backgroundColor: "#151F2B",
                      border: "1px solid #273443",
                      color: "#F1F5F9",
                    }}
                  />
                  <Legend wrapperStyle={{ fontSize: 11 }} />
                  {TREND_TYPES.map((type) => (
                    <Area
                      key={type.key}
                      type="monotone"
                      dataKey={type.key}
                      name={type.label}
                      stackId="1"
                      stroke={type.color}
                      fill={`url(#grad-${type.key})`}
                      strokeWidth={1.5}
                    />
                  ))}
                </AreaChart>
              </ResponsiveContainer>
            </Box>
          </SectionCard>
        </Stack>
      </Box>

      <Box sx={{ display: "grid", gridTemplateColumns: { xs: "1fr", md: "1fr 1fr", xl: "repeat(4, 1fr)" }, gap: 3 }}>
        <SectionCard title="Incidents by type" subtitle="Stored incident distribution">
          {metrics.byType.length === 0 ? (
            <EmptyState title="No incidents recorded" description="Type distribution appears once incidents are logged." />
          ) : (
            <Stack direction="row" alignItems="center" spacing={1.5} sx={{ height: 190 }}>
              <Box sx={{ width: "50%", height: "100%" }}>
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={metrics.byType.map(([name, value]) => ({ name, value }))}
                      dataKey="value"
                      nameKey="name"
                      innerRadius={38}
                      outerRadius={64}
                      paddingAngle={2}
                    >
                      {metrics.byType.map(([name]) => {
                        const match = TREND_TYPES.find((t) => t.key === name);
                        return <Cell key={name} fill={match?.color ?? tokens.steel} />;
                      })}
                    </Pie>
                    <Tooltip
                      contentStyle={{
                        fontSize: 12,
                        borderRadius: 8,
                        backgroundColor: "#151F2B",
                        border: "1px solid #273443",
                        color: "#F1F5F9",
                      }}
                    />
                  </PieChart>
                </ResponsiveContainer>
              </Box>
              <Stack spacing={0.9} sx={{ flex: 1, minWidth: 0 }}>
                {metrics.byType.map(([name, count]) => {
                  const match = TREND_TYPES.find((t) => t.key === name);
                  const pct = incidents.length ? Math.round((count / incidents.length) * 100) : 0;
                  return (
                    <Stack key={name} direction="row" alignItems="center" justifyContent="space-between" spacing={1}>
                      <Stack direction="row" alignItems="center" spacing={0.75} sx={{ minWidth: 0 }}>
                        <Box sx={{ width: 8, height: 8, borderRadius: "50%", bgcolor: match?.color ?? tokens.steel, flexShrink: 0 }} />
                        <Typography sx={{ fontSize: 11.5, textTransform: "capitalize" }} noWrap>
                          {match?.label ?? name}
                        </Typography>
                      </Stack>
                      <Typography sx={{ fontSize: 11.5, fontWeight: 700, fontFamily: '"IBM Plex Mono", monospace' }}>
                        {count} ({pct}%)
                      </Typography>
                    </Stack>
                  );
                })}
              </Stack>
            </Stack>
          )}
        </SectionCard>

        <SectionCard title="Response performance" subtitle="Measured acknowledgement & resolution">
          <Stack spacing={1.5}>
            <Box sx={{ p: 1.25, borderRadius: 1.5, bgcolor: "#192431", border: "1px solid #273443" }}>
              <Typography sx={{ fontSize: 11, color: "text.secondary" }}>Avg. acknowledge time</Typography>
              <Typography sx={{ fontFamily: '"IBM Plex Mono", monospace', fontSize: 18, fontWeight: 700, color: tokens.info }}>
                {duration(metrics.avgAck)}
              </Typography>
            </Box>
            <Box sx={{ p: 1.25, borderRadius: 1.5, bgcolor: "#192431", border: "1px solid #273443" }}>
              <Typography sx={{ fontSize: 11, color: "text.secondary" }}>Avg. resolution time</Typography>
              <Typography sx={{ fontFamily: '"IBM Plex Mono", monospace', fontSize: 18, fontWeight: 700, color: tokens.success }}>
                {duration(metrics.avgResolve)}
              </Typography>
            </Box>
            <Stack direction="row" justifyContent="space-between" sx={{ pt: 0.5 }}>
              <Typography sx={{ fontSize: 11.5, color: "text.secondary" }}>Perception loop</Typography>
              <Typography sx={{ fontSize: 11.5, fontWeight: 600 }}>
                {health?.detection ? (health.detection.running ? "running" : "stopped") : "—"}
              </Typography>
            </Stack>
          </Stack>
        </SectionCard>

        <SectionCard
          title="Camera status"
          subtitle="Live ingestion health"
          action={
            <Button size="small" component={RouterLink} to="/cameras/health">
              Details →
            </Button>
          }
        >
          <Stack spacing={1.75}>
            <LinearProgress
              variant="determinate"
              value={onlinePct}
              sx={{
                height: 12,
                borderRadius: 999,
                bgcolor: cameras.length ? "rgba(239,68,68,0.45)" : "#192431",
                "& .MuiLinearProgress-bar": { bgcolor: tokens.success, borderRadius: 999 },
              }}
            />
            <Stack spacing={1}>
              <Stack direction="row" justifyContent="space-between" alignItems="center">
                <Stack direction="row" spacing={1} alignItems="center">
                  <Box sx={{ width: 9, height: 9, borderRadius: "50%", bgcolor: tokens.success }} />
                  <Typography sx={{ fontSize: 12 }}>Online</Typography>
                </Stack>
                <Typography sx={{ fontSize: 12, fontWeight: 700, fontFamily: '"IBM Plex Mono", monospace' }}>
                  {liveCount} ({onlinePct}%)
                </Typography>
              </Stack>
              <Stack direction="row" justifyContent="space-between" alignItems="center">
                <Stack direction="row" spacing={1} alignItems="center">
                  <Box sx={{ width: 9, height: 9, borderRadius: "50%", bgcolor: tokens.signal }} />
                  <Typography sx={{ fontSize: 12 }}>Offline</Typography>
                </Stack>
                <Typography sx={{ fontSize: 12, fontWeight: 700, fontFamily: '"IBM Plex Mono", monospace' }}>
                  {offlineCount} ({offlinePct}%)
                </Typography>
              </Stack>
            </Stack>
            <Box sx={{ borderTop: "1px solid", borderColor: "divider", pt: 1 }}>
              <Stack direction="row" justifyContent="space-between">
                <Typography sx={{ fontSize: 11.5, color: "text.secondary" }}>Ingestion workers</Typography>
                <Typography sx={{ fontSize: 11.5, fontWeight: 600 }}>
                  {health?.ingestion ? `${health.ingestion.live}/${health.ingestion.workers} live` : "—"}
                </Typography>
              </Stack>
            </Box>
          </Stack>
        </SectionCard>

        <SectionCard
          title="Zone coverage"
          subtitle="Registered camera locations"
          action={
            <Button size="small" component={RouterLink} to="/cameras">
              Inventory →
            </Button>
          }
        >
          {zoneSummary.length === 0 ? (
            <EmptyState title="No zones configured" description="Assign locations and zones when registering cameras." />
          ) : (
            <Stack spacing={1.1}>
              {zoneSummary.map(([zoneName, count]) => (
                <Stack
                  key={zoneName}
                  direction="row"
                  alignItems="center"
                  justifyContent="space-between"
                  sx={{ px: 1.25, py: 0.85, borderRadius: 1.5, bgcolor: "#192431", border: "1px solid #273443" }}
                >
                  <Typography sx={{ fontSize: 12, fontWeight: 500 }} noWrap>
                    {zoneName}
                  </Typography>
                  <Typography sx={{ fontSize: 11.5, fontWeight: 700, fontFamily: '"IBM Plex Mono", monospace', color: tokens.info }}>
                    {count} cam{count === 1 ? "" : "s"}
                  </Typography>
                </Stack>
              ))}
            </Stack>
          )}
        </SectionCard>
      </Box>
    </Box>
  );
}
