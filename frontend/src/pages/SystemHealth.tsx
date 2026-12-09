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
import { useDetectionHealth } from "../api/useDetectionHealth";
import { useHealth } from "../api/useHealth";
import { useSystemMetrics } from "../api/useSystem";
import type { MetricValue } from "../api/types";
import Breadcrumbs from "../components/Breadcrumbs";
import {
  Badge,
  EmptyState,
  ErrorState,
  LoadingState,
  PageHeader,
  SectionCard,
  StatCard,
} from "../components/ui";
import { bytes, duration, percent as pct, stamp, titleCase } from "../lib/format";
import { tokens } from "../theme";

function text(value: unknown): string {
  if (value === null || value === undefined) return "—";
  if (typeof value === "string") return value;
  if (typeof value === "number") return String(value);
  if (typeof value === "boolean") return value ? "yes" : "no";
  return JSON.stringify(value);
}

function gauge(value: MetricValue | undefined, color: string, label: string) {
  const used = value?.percent;
  return (
    <Box>
      <Stack direction="row" justifyContent="space-between" alignItems="baseline">
        <Typography sx={{ fontSize: 11, fontWeight: 700, letterSpacing: "0.04em", color: "text.secondary" }}>
          {label.toUpperCase()}
        </Typography>
        <Typography sx={{ fontFamily: '"IBM Plex Mono", monospace', fontSize: 20, fontWeight: 700 }}>
          {pct(used ?? null, 1)}
        </Typography>
      </Stack>
      <LinearProgress
        variant="determinate"
        value={Math.min(100, Math.max(0, used ?? 0))}
        sx={{
          height: 7,
          borderRadius: 999,
          bgcolor: "#F1F5F9",
          mt: 0.75,
          "& .MuiLinearProgress-bar": { bgcolor: color },
        }}
      />
      <Typography sx={{ fontSize: 11, color: "text.secondary", mt: 0.5 }}>
        {value?.used_bytes !== null && value?.used_bytes !== undefined
          ? `${bytes(value.used_bytes)} used${value.total_bytes ? ` of ${bytes(value.total_bytes)}` : ""}`
          : value?.detail ?? "not measured"}
      </Typography>
    </Box>
  );
}

export function SystemHealth() {
  const { metrics, loading, error, reload } = useSystemMetrics(10_000);
  const { health, online } = useHealth(20_000);
  const { health: detection, error: detectionError } = useDetectionHealth(15_000);

  const database = metrics?.database ?? {};
  const redis = metrics?.redis ?? {};
  const workers = metrics?.workers ?? {};

  return (
    <Box>
      <Breadcrumbs />
      <PageHeader
        title="System health"
        description="Process, storage, database and perception-loop telemetry sampled directly from the running API."
        meta={
          metrics ? (
            <Typography sx={{ fontSize: 12, color: "text.secondary" }}>
              Uptime {duration(metrics.process_uptime_seconds)} · sampled {stamp(metrics.generated_at)}
            </Typography>
          ) : undefined
        }
        actions={
          <Button
            size="small"
            variant="outlined"
            startIcon={<RefreshRoundedIcon />}
            onClick={() => void reload()}
          >
            Refresh
          </Button>
        }
      />

      <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap sx={{ mb: 3 }}>
        <Badge tone={online ? "success" : online === false ? "critical" : "neutral"} dot>
          {online === null ? "checking API" : online ? "API healthy" : "API unreachable"}
        </Badge>
        <Badge tone={health?.database ? "success" : "critical"} dot>
          database {health?.database ? "ok" : "down"}
        </Badge>
        <Badge tone={detection?.running ? "success" : "warning"} dot>
          perception {detection?.running ? "running" : "stopped"}
        </Badge>
        <Badge tone={detection?.enabled ? "success" : "neutral"}>
          detection {detection?.enabled ? "enabled" : "disabled"}
        </Badge>
        {health && <Badge tone="neutral">v{health.version}</Badge>}
        {health && <Badge tone="neutral">{health.environment}</Badge>}
      </Stack>

      {error && (
        <Box sx={{ mb: 2 }}>
          <ErrorState message={error} onRetry={() => void reload()} />
        </Box>
      )}
      {detectionError && (
        <Box sx={{ mb: 2 }}>
          <ErrorState message={`Perception health: ${detectionError}`} />
        </Box>
      )}
      {loading && !metrics && <LoadingState label="Sampling system telemetry…" />}

      {metrics && (
        <>
          <Box
            sx={{
              display: "grid",
              gridTemplateColumns: { xs: "1fr 1fr", md: "repeat(4, 1fr)" },
              gap: 2,
              mb: 3,
            }}
          >
            <StatCard
              label="Live cameras"
              value={metrics.ingestion.live}
              hint={`${metrics.ingestion.workers} ingest worker(s)`}
              tone={metrics.ingestion.live > 0 ? "success" : "neutral"}
            />
            <StatCard
              label="Perception ticks"
              value={detection?.ticks ?? "—"}
              hint={`${typeof detection?.detection_fps === "number" ? detection.detection_fps.toFixed(1) : "—"} detections/s`}
              tone="info"
            />
            <StatCard
              label="Loaded models"
              value={Object.values(detection?.plugins ?? {}).filter((plugin) => plugin.loaded).length}
              hint={`${Object.keys(detection?.plugins ?? {}).length} plugins reported`}
              tone="info"
            />
            <StatCard
              label="Process uptime"
              value={duration(metrics.process_uptime_seconds)}
              hint="Since the API process started"
              tone="neutral"
            />
          </Box>

          <Box
            sx={{
              display: "grid",
              gridTemplateColumns: { xs: "1fr", md: "1.4fr 1fr" },
              gap: 3,
              mb: 3,
            }}
          >
            <SectionCard title="Host resources" subtitle="Measured by psutil against this API process host">
              <Stack spacing={2.25}>
                {gauge(metrics.cpu, tokens.info, "CPU")}
                {gauge(metrics.memory, tokens.amber, "Memory")}
                {gauge(metrics.disk, tokens.signal, "Data disk")}
                {metrics.cpu.detail && (
                  <Typography sx={{ fontSize: 11, color: "text.secondary" }}>
                    {metrics.cpu.detail} · disk usage is measured on the data directory.
                  </Typography>
                )}
              </Stack>
            </SectionCard>

            <Stack spacing={3}>
              <SectionCard title="Dependencies" subtitle="Direct probe of each external service">
                <Stack spacing={1.25}>
                  <Stack direction="row" justifyContent="space-between" alignItems="center">
                    <Typography sx={{ fontSize: 12 }}>Database</Typography>
                    <Badge tone={database.ok ? "success" : "critical"} dot>
                      {database.ok ? `ok · ${text(database.latency_ms)} ms` : "unreachable"}
                    </Badge>
                  </Stack>
                  <Stack direction="row" justifyContent="space-between" alignItems="center">
                    <Typography sx={{ fontSize: 12 }}>Redis</Typography>
                    <Badge tone={redis.status === "available" ? "success" : "neutral"}>
                      {text(redis.status)}
                    </Badge>
                  </Stack>
                  <Typography sx={{ fontSize: 11, color: "text.secondary" }}>
                    {text(redis.detail)}
                  </Typography>
                  <Stack direction="row" justifyContent="space-between" alignItems="center">
                    <Typography sx={{ fontSize: 12 }}>Celery workers</Typography>
                    <Badge tone={workers.celery === "available" ? "success" : "neutral"}>
                      {text(workers.celery)}
                    </Badge>
                  </Stack>
                  <Typography sx={{ fontSize: 11, color: "text.secondary" }}>
                    {text(workers.detail)}
                  </Typography>
                </Stack>
              </SectionCard>

              <SectionCard title="Notification channels" subtitle="Effective outbound state">
                <Stack spacing={1}>
                  {metrics.notifications.map((channel) => (
                    <Stack key={channel.name} direction="row" justifyContent="space-between" alignItems="center">
                      <Typography sx={{ fontSize: 12 }}>{titleCase(channel.name)}</Typography>
                      <Badge tone={channel.configured ? "success" : "neutral"} dot>
                        {channel.configured ? "configured" : "off"}
                      </Badge>
                    </Stack>
                  ))}
                </Stack>
              </SectionCard>
            </Stack>
          </Box>

          <SectionCard
            title="Ingestion workers"
            subtitle="Per-camera decode state reported by the ingest supervisor"
            noPadding
            sx={{ mb: 3 }}
          >
            {metrics.ingestion.cameras.length === 0 ? (
              <EmptyState
                title="No ingest workers"
                description="No enabled camera is currently being decoded. Register or enable a camera to start ingestion."
              />
            ) : (
              <Box sx={{ overflowX: "auto" }}>
                <Table size="small" sx={{ minWidth: 780 }}>
                  <TableHead>
                    <TableRow>
                      <TableCell>Camera</TableCell>
                      <TableCell>State</TableCell>
                      <TableCell align="right">FPS</TableCell>
                      <TableCell align="right">Frames</TableCell>
                      <TableCell align="right">Reconnects</TableCell>
                      <TableCell align="right">Frame age</TableCell>
                      <TableCell>Error</TableCell>
                    </TableRow>
                  </TableHead>
                  <TableBody>
                    {metrics.ingestion.cameras.map((camera, index) => (
                      <TableRow key={text(camera.camera_id) + index}>
                        <TableCell>
                          <Typography sx={{ fontSize: 12.5, fontWeight: 600 }}>
                            {text(camera.name)}
                          </Typography>
                          <Typography sx={{ fontSize: 10.5, color: "text.secondary" }}>
                            {text(camera.source_type)}
                          </Typography>
                        </TableCell>
                        <TableCell>
                          <Badge
                            tone={
                              camera.state === "live"
                                ? "success"
                                : camera.state === "error"
                                  ? "critical"
                                  : camera.state === "reconnecting"
                                    ? "warning"
                                    : "neutral"
                            }
                            dot
                          >
                            {text(camera.state)}
                          </Badge>
                        </TableCell>
                        <TableCell align="right">
                          <Typography sx={{ fontFamily: '"IBM Plex Mono", monospace', fontSize: 12 }}>
                            {typeof camera.measured_fps === "number" ? camera.measured_fps.toFixed(1) : "—"}
                          </Typography>
                        </TableCell>
                        <TableCell align="right">
                          <Typography sx={{ fontFamily: '"IBM Plex Mono", monospace', fontSize: 12 }}>
                            {text(camera.frames)}
                          </Typography>
                        </TableCell>
                        <TableCell align="right">
                          <Typography sx={{ fontFamily: '"IBM Plex Mono", monospace', fontSize: 12 }}>
                            {text(camera.reconnects)}
                          </Typography>
                        </TableCell>
                        <TableCell align="right">
                          <Typography sx={{ fontFamily: '"IBM Plex Mono", monospace', fontSize: 12 }}>
                            {camera.last_frame_age_seconds !== null &&
                            camera.last_frame_age_seconds !== undefined
                              ? `${text(camera.last_frame_age_seconds)}s`
                              : "—"}
                          </Typography>
                        </TableCell>
                        <TableCell>
                          <Typography sx={{ fontSize: 11, color: camera.error ? "error.main" : "text.secondary" }} noWrap>
                            {text(camera.error)}
                          </Typography>
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </Box>
            )}
          </SectionCard>

          <SectionCard
            title="Perception plugins"
            subtitle="Runtime state of each detection module"
            noPadding
          >
            {!detection || Object.keys(detection.plugins).length === 0 ? (
              <EmptyState
                title="No plugin telemetry"
                description={
                  detection
                    ? "The perception loop is not running, so modules report no state."
                    : "Waiting for the perception health endpoint."
                }
              />
            ) : (
              <Box sx={{ overflowX: "auto" }}>
                <Table size="small" sx={{ minWidth: 760 }}>
                  <TableHead>
                    <TableRow>
                      <TableCell>Module</TableCell>
                      <TableCell>Status</TableCell>
                      <TableCell align="right">Inferences</TableCell>
                      <TableCell align="right">Latency</TableCell>
                      <TableCell>Device</TableCell>
                      <TableCell>Last error</TableCell>
                    </TableRow>
                  </TableHead>
                  <TableBody>
                    {Object.entries(detection.plugins).map(([key, plugin]) => (
                      <TableRow key={key}>
                        <TableCell>
                          <Typography sx={{ fontSize: 12.5, fontWeight: 600 }}>
                            {plugin.name || titleCase(key)}
                          </Typography>
                          <Typography sx={{ fontSize: 10.5, color: "text.secondary" }}>
                            {plugin.model_name} · {plugin.model_version || "unversioned"}
                          </Typography>
                        </TableCell>
                        <TableCell>
                          <Badge tone={plugin.last_error ? "critical" : plugin.loaded ? "success" : "warning"} dot>
                            {plugin.last_error ? "error" : plugin.loaded ? "loaded" : "not loaded"}
                          </Badge>
                        </TableCell>
                        <TableCell align="right">
                          <Typography sx={{ fontFamily: '"IBM Plex Mono", monospace', fontSize: 12 }}>
                            {plugin.inferences}
                          </Typography>
                        </TableCell>
                        <TableCell align="right">
                          <Typography sx={{ fontFamily: '"IBM Plex Mono", monospace', fontSize: 12 }}>
                            {plugin.last_latency_ms !== null ? `${plugin.last_latency_ms.toFixed(0)} ms` : "—"}
                          </Typography>
                        </TableCell>
                        <TableCell>
                          <Typography sx={{ fontSize: 11.5 }}>{plugin.device || "—"}</Typography>
                        </TableCell>
                        <TableCell>
                          <Typography sx={{ fontSize: 11, color: plugin.last_error ? "error.main" : "text.secondary" }} noWrap>
                            {plugin.last_error ?? "—"}
                          </Typography>
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </Box>
            )}
          </SectionCard>

          <Typography sx={{ fontSize: 11, color: "text.secondary", mt: 2 }}>
            Telemetry is sampled live. Redis and Celery are reported as unavailable because this
            deployment runs detection in-process; the UI shows that rather than fabricating worker
            counts.
          </Typography>
        </>
      )}
    </Box>
  );
}
