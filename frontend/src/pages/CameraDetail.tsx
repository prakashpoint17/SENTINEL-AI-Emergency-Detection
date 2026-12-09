import { useMemo } from "react";
import { Box, Button, Stack, Table, TableBody, TableCell, TableHead, TableRow, Typography } from "@mui/material";
import { Link as RouterLink, useParams } from "react-router-dom";
import { useCameras } from "../api/useCameras";
import { useCameraStatus } from "../api/useCameraStatus";
import { useIncidents } from "../api/useIncidents";
import { CameraTile } from "../components/CameraTile";
import Breadcrumbs from "../components/Breadcrumbs";
import {
  EmptyState,
  ErrorState,
  LoadingState,
  PageHeader,
  SectionCard,
  StatCard,
  SeverityBadge,
  StatusBadge,
} from "../components/ui";
import { eventLabel, relative, stamp } from "../lib/format";

export function CameraDetail() {
  const { cameraId } = useParams();
  const { cameras, loading, error, reload } = useCameras();
  const { status, error: statusError } = useCameraStatus(cameraId ?? null, 4000);
  const { incidents } = useIncidents({ camera_id: cameraId, limit: 20, pollMs: 10_000 });

  const camera = useMemo(
    () => cameras.find((row) => row.id === cameraId) ?? null,
    [cameras, cameraId],
  );

  if (loading && !camera) return <LoadingState label="Loading camera…" />;
  if (error) return <ErrorState message={error} onRetry={() => void reload()} />;
  if (!camera) {
    return (
      <EmptyState
        title="Camera not found"
        description="This camera may have been removed from the registry."
        action={
          <Button component={RouterLink} to="/cameras" size="small" variant="contained">
            Back to cameras
          </Button>
        }
      />
    );
  }

  return (
    <Box>
      <Breadcrumbs />
      <PageHeader
        title={camera.name}
        description={[camera.location, camera.floor && `L${camera.floor}`, camera.zone]
          .filter(Boolean)
          .join(" · ")}
        meta={
          <Stack direction="row" spacing={1} alignItems="center">
            <Typography sx={{ fontSize: 11, color: "text.secondary" }}>
              {camera.origin === "simulated" ? "SIMULATED source" : "PHYSICAL source"} ·{" "}
              {camera.source_type}
            </Typography>
          </Stack>
        }
        actions={
          <Button size="small" component={RouterLink} to="/cameras">
            All cameras
          </Button>
        }
      />

      <Box sx={{ display: "grid", gridTemplateColumns: { xs: "1fr", lg: "1.6fr 1fr" }, gap: 3, mb: 3 }}>
        <SectionCard title="Live preview" subtitle="WebSocket frame stream from the ingestion worker">
          <CameraTile camera={camera} />
        </SectionCard>

        <Stack spacing={2}>
          <StatCard
            label="Worker state"
            value={status?.state ?? (camera.is_enabled ? "starting" : "disabled")}
            hint={
              status?.error
                ? status.error
                : status?.last_frame_age_seconds != null
                  ? `last frame ${status.last_frame_age_seconds.toFixed(1)}s ago`
                  : "no frame yet"
            }
            tone={status?.state === "live" ? "success" : status?.error || statusError ? "critical" : "warning"}
          />
          <StatCard
            label="Measured FPS"
            value={status?.measured_fps?.toFixed?.(1) ?? "0.0"}
            hint={`target ${camera.fps_target} fps`}
            tone="neutral"
          />
          <StatCard
            label="Frames / reconnects"
            value={`${status?.frames ?? 0} / ${status?.reconnects ?? 0}`}
            hint={camera.last_seen_at ? `last seen ${relative(camera.last_seen_at)}` : "never seen"}
            tone="neutral"
          />
          <StatCard
            label="Detection modules"
            value={Object.values(camera.modules).filter(Boolean).length}
            hint={
              Object.entries(camera.modules)
                .filter(([, enabled]) => enabled)
                .map(([key]) => key.replace(/_/g, " "))
                .join(", ") || "none enabled"
            }
            tone="info"
          />
        </Stack>
      </Box>

      <SectionCard
        title="Recent incidents"
        subtitle="Verified events raised from this camera"
        noPadding
        action={
          <Button
            size="small"
            component={RouterLink}
            to={`/incidents?camera_id=${camera.id}`}
          >
            Open in incidents
          </Button>
        }
      >
        {incidents.length === 0 ? (
          <EmptyState
            title="No incidents"
            description="A verified emergency on this camera will appear here."
          />
        ) : (
          <Table size="small">
            <TableHead>
              <TableRow>
                <TableCell>Event</TableCell>
                <TableCell>Severity</TableCell>
                <TableCell>Status</TableCell>
                <TableCell>Confidence</TableCell>
                <TableCell align="right">Last seen</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {incidents.map((incident) => (
                <TableRow
                  key={incident.id}
                  hover
                  sx={{ cursor: "pointer" }}
                  onClick={() => {
                    window.location.assign(`/incidents/${incident.id}`);
                  }}
                >
                  <TableCell>{eventLabel(incident.event_type)}</TableCell>
                  <TableCell>
                    <SeverityBadge severity={incident.severity} />
                  </TableCell>
                  <TableCell>
                    <StatusBadge status={incident.status} />
                  </TableCell>
                  <TableCell>{Math.round(incident.confidence * 100)}%</TableCell>
                  <TableCell align="right">
                    <Typography sx={{ fontSize: 11, color: "text.secondary" }}>
                      {stamp(incident.last_seen_at)}
                    </Typography>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        )}
      </SectionCard>
    </Box>
  );
}

export default CameraDetail;
