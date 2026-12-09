import { useMemo, useState } from "react";
import {
  Box,
  Button,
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
import DownloadRoundedIcon from "@mui/icons-material/DownloadRounded";
import PrintRoundedIcon from "@mui/icons-material/PrintRounded";
import RefreshRoundedIcon from "@mui/icons-material/RefreshRounded";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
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
import { describeError, getBlob } from "../api/client";
import { useAnalytics } from "../api/useAnalytics";
import { useCameras } from "../api/useCameras";
import {
  Badge,
  EmptyState,
  ErrorState,
  LoadingState,
  PageHeader,
  SectionCard,
  StatCard,
} from "../components/ui";
import { dateOnly, duration, eventLabel, percent, titleCase } from "../lib/format";
import Breadcrumbs from "../components/Breadcrumbs";
import { tokens } from "../theme";

const RANGES = [
  { value: 7, label: "Last 7 days" },
  { value: 30, label: "Last 30 days" },
  { value: 90, label: "Last 90 days" },
  { value: 365, label: "Last 12 months" },
];

const TREND_TYPES = [
  { key: "fire", label: "Fire", color: "#DC2626" },
  { key: "smoke", label: "Smoke", color: "#D97706" },
  { key: "fall", label: "Fall", color: "#7C3AED" },
  { key: "violence", label: "Violence", color: "#DB2777" },
  { key: "accident", label: "Accident", color: "#2563EB" },
  { key: "panic", label: "Crowd", color: "#0891B2" },
  { key: "other", label: "Other", color: "#64748B" },
] as const;

const SEVERITY_COLORS: Record<string, string> = {
  critical: "#DC2626",
  warning: "#D97706",
  info: "#64748B",
};

const EVENT_OPTIONS = ["fire", "smoke", "fall", "violence", "accident", "panic"];

export function AnalyticsReports() {
  const [days, setDays] = useState(30);
  const [cameraId, setCameraId] = useState("");
  const [eventType, setEventType] = useState("");
  const [severity, setSeverity] = useState("");
  const [exporting, setExporting] = useState(false);
  const [exportError, setExportError] = useState<string | null>(null);

  const { cameras } = useCameras();
  const { analytics, loading, error, reload } = useAnalytics(
    {
      days,
      camera_id: cameraId || undefined,
      event_type: eventType || undefined,
      severity: severity || undefined,
    },
    30_000,
  );

  const severityRows = useMemo(
    () =>
      Object.entries(analytics?.by_severity ?? {})
        .map(([name, count]) => ({ name, count }))
        .sort((a, b) => b.count - a.count),
    [analytics],
  );

  const typeRows = useMemo(
    () =>
      Object.entries(analytics?.by_type ?? {})
        .map(([name, count]) => ({ name, count }))
        .sort((a, b) => b.count - a.count),
    [analytics],
  );

  async function exportCsv() {
    setExporting(true);
    setExportError(null);
    try {
      const query = new URLSearchParams({ days: String(days) });
      if (cameraId) query.set("camera_id", cameraId);
      if (eventType) query.set("event_type", eventType);
      if (severity) query.set("severity", severity);
      const blob = await getBlob(`/reports/incidents.csv?${query.toString()}`);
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

  const totals = analytics?.totals;

  return (
    <Box>
      <Breadcrumbs />
      <PageHeader
        title="Analytics & reports"
        description="Every figure is computed from stored incident, camera and notification rows for the selected window."
        meta={
          analytics ? (
            <Typography sx={{ fontSize: 12, color: "text.secondary" }}>
              Window {analytics.window_days} days · generated{" "}
              {new Date(analytics.generated_at).toLocaleString("en-GB", { hour12: false })}
            </Typography>
          ) : undefined
        }
        actions={
          <>
            <Button
              size="small"
              variant="outlined"
              startIcon={<RefreshRoundedIcon />}
              onClick={() => void reload()}
            >
              Refresh
            </Button>
            <Button
              size="small"
              variant="outlined"
              startIcon={<DownloadRoundedIcon />}
              onClick={() => void exportCsv()}
              disabled={exporting}
            >
              {exporting ? "Exporting…" : "CSV"}
            </Button>
            <Button
              size="small"
              variant="contained"
              startIcon={<PrintRoundedIcon />}
              onClick={() => window.print()}
            >
              Print / PDF
            </Button>
          </>
        }
      />

      <SectionCard sx={{ mb: 3 }}>
        <Stack direction={{ xs: "column", md: "row" }} spacing={1.5} alignItems={{ md: "center" }}>
          <TextField
            select
            size="small"
            label="Window"
            value={days}
            onChange={(event) => setDays(Number(event.target.value))}
            sx={{ width: 170 }}
          >
            {RANGES.map((range) => (
              <MenuItem key={range.value} value={range.value}>
                {range.label}
              </MenuItem>
            ))}
          </TextField>
          <TextField
            select
            size="small"
            label="Camera"
            value={cameraId}
            onChange={(event) => setCameraId(event.target.value)}
            sx={{ minWidth: 180, maxWidth: 230 }}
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
            label="Event"
            value={eventType}
            onChange={(event) => setEventType(event.target.value)}
            sx={{ width: 150 }}
          >
            <MenuItem value="">All events</MenuItem>
            {EVENT_OPTIONS.map((option) => (
              <MenuItem key={option} value={option}>
                {eventLabel(option)}
              </MenuItem>
            ))}
          </TextField>
          <TextField
            select
            size="small"
            label="Severity"
            value={severity}
            onChange={(event) => setSeverity(event.target.value)}
            sx={{ width: 150 }}
          >
            <MenuItem value="">All severities</MenuItem>
            {["critical", "warning", "info"].map((option) => (
              <MenuItem key={option} value={option}>
                {titleCase(option)}
              </MenuItem>
            ))}
          </TextField>
          <Box sx={{ flex: 1 }} />
          {analytics && (
            <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap>
              <Badge tone="success" dot>
                {analytics.cameras.live} live
              </Badge>
              <Badge tone="neutral">{analytics.cameras.enabled} enabled</Badge>
              <Badge tone="neutral">{analytics.cameras.total} registered</Badge>
            </Stack>
          )}
        </Stack>
      </SectionCard>

      {exportError && (
        <Box sx={{ mb: 2 }}>
          <ErrorState message={exportError} />
        </Box>
      )}
      {error && (
        <Box sx={{ mb: 2 }}>
          <ErrorState message={error} onRetry={() => void reload()} />
        </Box>
      )}
      {loading && !analytics && <LoadingState label="Computing analytics…" />}

      {totals && (
        <>
          <Box
            sx={{
              display: "grid",
              gridTemplateColumns: { xs: "1fr 1fr", md: "repeat(3, 1fr)", xl: "repeat(6, 1fr)" },
              gap: 2,
              mb: 3,
            }}
          >
            <StatCard label="Incidents" value={totals.incidents} hint="Verified events in window" />
            <StatCard label="Detections" value={totals.detections} hint="Accumulated detector hits" />
            <StatCard
              label="Critical"
              value={totals.critical}
              tone="critical"
              hint="Severity at creation or escalation"
            />
            <StatCard label="Active" value={totals.active} tone="warning" hint="Not yet resolved" />
            <StatCard label="Resolved" value={totals.resolved} tone="success" hint="Closed incidents" />
            <StatCard
              label="False alarms"
              value={totals.false_alarms}
              tone="neutral"
              hint="Resolved with the false-alarm flag"
            />
          </Box>

          {totals.incidents === 0 && (
            <Box sx={{ mb: 3 }}>
              <EmptyState
                title="No incidents in this window"
                description="Charts are drawn from real incident rows, so an empty window stays empty. Widen the date range, clear the filters, or run footage through the detector."
              />
            </Box>
          )}

          <Box
            sx={{
              display: "grid",
              gridTemplateColumns: { xs: "1fr", xl: "1.8fr 1fr" },
              gap: 3,
              mb: 3,
            }}
          >
            <SectionCard
              title="Incident trend"
              subtitle={`Confirmed incidents per day over ${analytics?.window_days} days`}
            >
              <Box sx={{ height: 300 }}>
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart
                    data={analytics?.trend ?? []}
                    margin={{ top: 8, right: 8, left: -18, bottom: 0 }}
                  >
                    <defs>
                      {TREND_TYPES.map((type) => (
                        <linearGradient
                          key={type.key}
                          id={`analytics-${type.key}`}
                          x1="0"
                          y1="0"
                          x2="0"
                          y2="1"
                        >
                          <stop offset="5%" stopColor={type.color} stopOpacity={0.3} />
                          <stop offset="95%" stopColor={type.color} stopOpacity={0.02} />
                        </linearGradient>
                      ))}
                    </defs>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" vertical={false} />
                    <XAxis
                      dataKey="date"
                      tickFormatter={(value: string) => dateOnly(value)}
                      tick={{ fontSize: 11, fill: "#64748B" }}
                      axisLine={false}
                      tickLine={false}
                      minTickGap={24}
                    />
                    <YAxis
                      allowDecimals={false}
                      tick={{ fontSize: 11, fill: "#64748B" }}
                      axisLine={false}
                      tickLine={false}
                    />
                    <Tooltip
                      labelFormatter={(value) => new Date(value as string).toLocaleDateString("en-GB")}
                      contentStyle={{ fontSize: 12, borderRadius: 8, border: "1px solid #E2E8F0" }}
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
                        fill={`url(#analytics-${type.key})`}
                        strokeWidth={1.5}
                      />
                    ))}
                  </AreaChart>
                </ResponsiveContainer>
              </Box>
            </SectionCard>

            <Stack spacing={3}>
              <SectionCard title="Severity mix" subtitle="Incidents in window">
                <Box sx={{ height: 220 }}>
                  <ResponsiveContainer width="100%" height="100%">
                    <PieChart>
                      <Pie
                        data={severityRows}
                        dataKey="count"
                        nameKey="name"
                        innerRadius={52}
                        outerRadius={82}
                        paddingAngle={2}
                        stroke="#FFFFFF"
                      >
                        {severityRows.map((row) => (
                          <Cell key={row.name} fill={SEVERITY_COLORS[row.name] ?? tokens.steel} />
                        ))}
                      </Pie>
                      <Tooltip
                        contentStyle={{ fontSize: 12, borderRadius: 8, border: "1px solid #E2E8F0" }}
                      />
                      <Legend
                        wrapperStyle={{ fontSize: 11 }}
                        formatter={(value) => titleCase(String(value))}
                      />
                    </PieChart>
                  </ResponsiveContainer>
                </Box>
              </SectionCard>

              <SectionCard title="Response performance" subtitle="Wall-clock deltas from first detection">
                <Stack spacing={1.5}>
                  <Box>
                    <Typography sx={{ fontSize: 11, color: "text.secondary" }}>
                      Average acknowledge
                    </Typography>
                    <Typography sx={{ fontSize: 22, fontWeight: 700 }}>
                      {duration(analytics?.response.avg_ack_seconds ?? null)}
                    </Typography>
                    <Typography sx={{ fontSize: 10.5, color: "text.secondary" }}>
                      {analytics?.response.ack_sample ?? 0} incident sample(s)
                    </Typography>
                  </Box>
                  <Box>
                    <Typography sx={{ fontSize: 11, color: "text.secondary" }}>
                      Average resolution
                    </Typography>
                    <Typography sx={{ fontSize: 22, fontWeight: 700 }}>
                      {duration(analytics?.response.avg_resolution_seconds ?? null)}
                    </Typography>
                    <Typography sx={{ fontSize: 10.5, color: "text.secondary" }}>
                      {analytics?.response.resolution_sample ?? 0} incident sample(s)
                    </Typography>
                  </Box>
                  <Typography sx={{ fontSize: 11, color: "text.secondary" }}>
                    Averages include the time before an operator noticed the alert. Small samples are
                    shown as-is rather than smoothed.
                  </Typography>
                </Stack>
              </SectionCard>
            </Stack>
          </Box>

          <Box
            sx={{
              display: "grid",
              gridTemplateColumns: { xs: "1fr", xl: "1fr 1fr" },
              gap: 3,
              mb: 3,
            }}
          >
            <SectionCard title="Incidents by camera" subtitle="Top cameras in the selected window" noPadding>
              {analytics && analytics.by_camera.length > 0 ? (
                <Box sx={{ p: 2, height: 300 }}>
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart
                      data={analytics.by_camera.slice(0, 8)}
                      layout="vertical"
                      margin={{ top: 4, right: 16, left: 8, bottom: 4 }}
                    >
                      <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" horizontal={false} />
                      <XAxis
                        type="number"
                        allowDecimals={false}
                        tick={{ fontSize: 11, fill: "#64748B" }}
                        axisLine={false}
                        tickLine={false}
                      />
                      <YAxis
                        type="category"
                        dataKey="camera_name"
                        width={130}
                        tick={{ fontSize: 11, fill: "#64748B" }}
                        axisLine={false}
                        tickLine={false}
                      />
                      <Tooltip
                        contentStyle={{ fontSize: 12, borderRadius: 8, border: "1px solid #E2E8F0" }}
                      />
                      <Bar dataKey="critical" name="Critical" fill={tokens.signal} />
                      <Bar dataKey="count" name="Total" fill="#94A3B8" />
                    </BarChart>
                  </ResponsiveContainer>
                </Box>
              ) : (
                <EmptyState title="No camera data" description="Incidents in this window have no camera rows." />
              )}
            </SectionCard>

            <SectionCard title="Event mix" subtitle="Raw event_type groups returned by the API" noPadding>
              {typeRows.length > 0 ? (
                <Table size="small">
                  <TableHead>
                    <TableRow>
                      <TableCell>Event</TableCell>
                      <TableCell align="right">Count</TableCell>
                      <TableCell align="right">Share</TableCell>
                    </TableRow>
                  </TableHead>
                  <TableBody>
                    {typeRows.map((row) => (
                      <TableRow key={row.name}>
                        <TableCell>
                          <Typography sx={{ fontSize: 12, fontWeight: 600 }}>
                            {eventLabel(row.name)}
                          </Typography>
                        </TableCell>
                        <TableCell align="right">
                          <Typography sx={{ fontFamily: '"IBM Plex Mono", monospace', fontSize: 12 }}>
                            {row.count}
                          </Typography>
                        </TableCell>
                        <TableCell align="right">
                          <Typography sx={{ fontSize: 11.5, color: "text.secondary" }}>
                            {percent((row.count / Math.max(1, totals.incidents)) * 100, 1)}
                          </Typography>
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              ) : (
                <EmptyState title="No event rows" description="Nothing was confirmed in this window." />
              )}
            </SectionCard>
          </Box>

          <Box
            sx={{
              display: "grid",
              gridTemplateColumns: { xs: "1fr", xl: "1fr 1fr" },
              gap: 3,
            }}
          >
            <SectionCard title="Status distribution" subtitle="Incident lifecycle states" noPadding>
              <Table size="small">
                <TableHead>
                  <TableRow>
                    <TableCell>Status</TableCell>
                    <TableCell align="right">Incidents</TableCell>
                  </TableRow>
                </TableHead>
                <TableBody>
                  {["open", "acknowledged", "assigned", "escalated", "resolved"].map((status) => (
                    <TableRow key={status}>
                      <TableCell>
                        <Typography sx={{ fontSize: 12, textTransform: "capitalize" }}>
                          {status === "open" ? "Pending review" : status}
                        </Typography>
                      </TableCell>
                      <TableCell align="right">
                        <Typography sx={{ fontFamily: '"IBM Plex Mono", monospace', fontSize: 12 }}>
                          {analytics?.by_status[status] ?? 0}
                        </Typography>
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </SectionCard>

            <SectionCard
              title="Notification delivery"
              subtitle="Logged channel attempts in the selected window"
              noPadding
            >
              {analytics && Object.keys(analytics.notifications).length > 0 ? (
                <Table size="small">
                  <TableHead>
                    <TableRow>
                      <TableCell>Channel</TableCell>
                      <TableCell align="right">Delivered</TableCell>
                      <TableCell align="right">Failed</TableCell>
                      <TableCell align="right">Success</TableCell>
                    </TableRow>
                  </TableHead>
                  <TableBody>
                    {Object.entries(analytics.notifications).map(([channel, counts]) => {
                      const total = counts.delivered + counts.failed;
                      return (
                        <TableRow key={channel}>
                          <TableCell>
                            <Typography sx={{ fontSize: 12, fontWeight: 600 }}>{channel}</Typography>
                          </TableCell>
                          <TableCell align="right">
                            <Typography sx={{ fontFamily: '"IBM Plex Mono", monospace', fontSize: 12 }}>
                              {counts.delivered}
                            </Typography>
                          </TableCell>
                          <TableCell align="right">
                            <Typography sx={{ fontFamily: '"IBM Plex Mono", monospace', fontSize: 12 }}>
                              {counts.failed}
                            </Typography>
                          </TableCell>
                          <TableCell align="right">
                            <Typography sx={{ fontSize: 11.5, color: "text.secondary" }}>
                              {percent((counts.delivered / Math.max(1, total)) * 100, 1)}
                            </Typography>
                          </TableCell>
                        </TableRow>
                      );
                    })}
                  </TableBody>
                </Table>
              ) : (
                <EmptyState
                  title="No delivery records"
                  description="Channels may be unconfigured, or no incident in this window triggered an outbound alert."
                />
              )}
            </SectionCard>
          </Box>

          {analytics && (
            <Typography sx={{ fontSize: 11, color: "text.secondary", mt: 2 }}>
              CSV export covers the same filters but always includes incident-level rows. PDF output
              uses the browser print dialog on this page, so what is printed is exactly the data on
              screen. No accuracy metric is inferred from these counts; detector accuracy requires a
              labelled evaluation set, which this deployment does not have.
            </Typography>
          )}
        </>
      )}
    </Box>
  );
}
