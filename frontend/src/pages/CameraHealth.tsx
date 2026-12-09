import { useMemo, useState } from "react";
import {
  Box,
  Button,
  Dialog,
  DialogContent,
  DialogTitle,
  IconButton,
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
import VisibilityOutlinedIcon from "@mui/icons-material/VisibilityOutlined";
import CloseRoundedIcon from "@mui/icons-material/CloseRounded";
import { describeError, getBlob } from "../api/client";
import type { Camera, CameraStatus } from "../api/types";
import { useCameraStatuses } from "../api/useCameraStatus";
import { useCameras } from "../api/useCameras";
import Breadcrumbs from "../components/Breadcrumbs";
import { CameraTile } from "../components/CameraTile";
import {
  Badge,
  EmptyState,
  ErrorState,
  LoadingState,
  PageHeader,
  SectionCard,
  StatCard,
} from "../components/ui";
import { relative } from "../lib/format";
import { tokens } from "../theme";

type Health = "live" | "reconnecting" | "error" | "ended" | "starting" | "disabled" | "unknown";

function classify(status: CameraStatus | undefined, enabled: boolean): Health {
  if (!enabled) return "disabled";
  if (!status) return "unknown";
  if (status.state === "live") return "live";
  if (status.state === "reconnecting") return "reconnecting";
  if (status.state === "error") return "error";
  if (status.state === "ended") return "ended";
  if (status.state === "starting") return "starting";
  if (status.state === "disabled" || status.state === "stopped") return "disabled";
  return "unknown";
}

const HEALTH_TONE: Record<Health, "success" | "warning" | "critical" | "neutral"> = {
  live: "success",
  reconnecting: "warning",
  error: "critical",
  ended: "neutral",
  starting: "neutral",
  disabled: "neutral",
  unknown: "neutral",
};

function FramePreview({ camera, onClose }: { camera: Camera; onClose: () => void }) {
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function checkFrame(open: boolean) {
    setBusy(true);
    setError(null);
    try {
      const blob = await getBlob(`/cameras/${camera.id}/frame`);
      if (open) {
        const url = URL.createObjectURL(blob);
        window.open(url, "_blank", "noopener,noreferrer");
        window.setTimeout(() => URL.revokeObjectURL(url), 60_000);
      }
    } catch (caught) {
      setError(describeError(caught));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Dialog open onClose={onClose} maxWidth="md" fullWidth>
      <DialogTitle sx={{ display: "flex", alignItems: "center" }}>
        <Box sx={{ flex: 1 }}>{camera.name}</Box>
        <IconButton onClick={onClose} aria-label="Close preview">
          <CloseRoundedIcon />
        </IconButton>
      </DialogTitle>
      <DialogContent sx={{ bgcolor: tokens.ink }}>
        <CameraTile camera={camera} />
        <Stack direction="row" spacing={1} sx={{ pt: 1.5 }}>
          <Button size="small" variant="outlined" onClick={() => void checkFrame(false)} disabled={busy} sx={{ color: "#fff", borderColor: "#475569" }}>
            {busy ? "Checking…" : "Check JPEG frame"}
          </Button>
          <Button size="small" onClick={() => void checkFrame(true)} sx={{ color: "#CBD5E1" }}>
            Open latest frame
          </Button>
        </Stack>
        {error && (
          <Typography sx={{ fontSize: 11.5, color: "#FCA5A5", mt: 1 }}>{error}</Typography>
        )}
      </DialogContent>
    </Dialog>
  );
}

export function CameraHealth() {
  const { cameras, loading: camerasLoading, error: camerasError, reload: reloadCameras } = useCameras();
  const ids = useMemo(() => cameras.map((camera) => camera.id), [cameras]);
  const { statuses, error: statusError, reload: reloadStatuses } = useCameraStatuses(ids, 6000);
  const [search, setSearch] = useState("");
  const [preview, setPreview] = useState<Camera | null>(null);

  const rows = cameras
    .filter((camera) => {
      const needle = search.trim().toLowerCase();
      if (!needle) return true;
      return `${camera.name} ${camera.location} ${camera.zone}`.toLowerCase().includes(needle);
    })
    .map((camera) => ({ camera, status: statuses[camera.id], health: classify(statuses[camera.id], camera.is_enabled) }));

  const counts = {
    live: rows.filter((row) => row.health === "live").length,
    degraded: rows.filter((row) => row.health === "reconnecting" || row.health === "error").length,
    offline: rows.filter((row) => row.health === "disabled" || row.health === "ended").length,
  };

  return (
    <Box>
      <Breadcrumbs />
      <PageHeader
        title="Camera health"
        description="Ingestion state, measured frame rate, decode counters and source errors for every camera."
        actions={
          <Button
            size="small"
            variant="outlined"
            startIcon={<RefreshRoundedIcon />}
            onClick={() => {
              void reloadCameras();
              void reloadStatuses();
            }}
          >
            Refresh
          </Button>
        }
      />

      <Box sx={{ display: "grid", gridTemplateColumns: { xs: "1fr 1fr", md: "repeat(4, 1fr)" }, gap: 2, mb: 3 }}>
        <StatCard label="Live" value={counts.live} tone="success" hint="Frames arriving" />
        <StatCard label="Degraded" value={counts.degraded} tone="warning" hint="Reconnecting or error" />
        <StatCard label="Offline" value={counts.offline} tone="neutral" hint="Disabled or ended" />
        <StatCard label="Registered" value={rows.length} tone="neutral" hint="Enabled and disabled" />
      </Box>

      {(camerasError || statusError) && (
        <Box sx={{ mb: 2 }}>
          <ErrorState message={camerasError || statusError || "Health check failed"} onRetry={() => void reloadStatuses()} />
        </Box>
      )}

      <SectionCard
        title="Feed health"
        subtitle="Status refreshes every 6 seconds"
        action={
          <TextField
            size="small"
            placeholder="Filter cameras"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
          />
        }
        noPadding
      >
        {camerasLoading && cameras.length === 0 ? (
          <LoadingState label="Checking cameras…" />
        ) : rows.length === 0 ? (
          <EmptyState title="No cameras to monitor" description="Register a camera and enable ingestion first." />
        ) : (
          <Box sx={{ overflowX: "auto" }}>
            <Table size="small" sx={{ minWidth: 860 }}>
              <TableHead>
                <TableRow>
                  <TableCell>Camera</TableCell>
                  <TableCell>State</TableCell>
                  <TableCell align="right">Measured fps</TableCell>
                  <TableCell align="right">Frames</TableCell>
                  <TableCell align="right">Reconnects</TableCell>
                  <TableCell align="right">Frame age</TableCell>
                  <TableCell>Last seen</TableCell>
                  <TableCell>Error</TableCell>
                  <TableCell align="right" />
                </TableRow>
              </TableHead>
              <TableBody>
                {rows.map(({ camera, status, health }) => (
                  <TableRow key={camera.id} hover>
                    <TableCell>
                      <Typography sx={{ fontSize: 12.5, fontWeight: 600 }}>{camera.name}</Typography>
                      <Typography sx={{ fontSize: 10.5, color: "text.secondary" }}>
                        {camera.location || "Unassigned"} · {camera.source_type}
                      </Typography>
                    </TableCell>
                    <TableCell>
                      <Badge tone={HEALTH_TONE[health]} dot>
                        {health}
                      </Badge>
                    </TableCell>
                    <TableCell align="right">
                      <Typography sx={{ fontFamily: '"IBM Plex Mono", monospace', fontSize: 12 }}>
                        {status ? status.measured_fps.toFixed(1) : "—"}
                      </Typography>
                    </TableCell>
                    <TableCell align="right">
                      <Typography sx={{ fontFamily: '"IBM Plex Mono", monospace', fontSize: 12 }}>
                        {status ? status.frames.toLocaleString("en-GB") : "—"}
                      </Typography>
                    </TableCell>
                    <TableCell align="right">
                      <Typography sx={{ fontFamily: '"IBM Plex Mono", monospace', fontSize: 12 }}>
                        {status ? status.reconnects : "—"}
                      </Typography>
                    </TableCell>
                    <TableCell align="right">
                      <Typography sx={{ fontFamily: '"IBM Plex Mono", monospace', fontSize: 12 }}>
                        {status?.last_frame_age_seconds !== null && status?.last_frame_age_seconds !== undefined
                          ? `${status.last_frame_age_seconds}s`
                          : "—"}
                      </Typography>
                    </TableCell>
                    <TableCell>
                      <Typography sx={{ fontSize: 11.5, color: "text.secondary" }}>
                        {relative(camera.last_seen_at)}
                      </Typography>
                    </TableCell>
                    <TableCell>
                      <Typography
                        sx={{
                          fontSize: 11,
                          color: status?.error ? "error.main" : "text.secondary",
                          maxWidth: 220,
                        }}
                        noWrap
                        title={status?.error ?? undefined}
                      >
                        {status?.error ?? "—"}
                      </Typography>
                    </TableCell>
                    <TableCell align="right">
                      <IconButton size="small" onClick={() => setPreview(camera)} aria-label={`Preview ${camera.name}`}>
                        <VisibilityOutlinedIcon fontSize="small" />
                      </IconButton>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </Box>
        )}
      </SectionCard>

      {preview && <FramePreview camera={preview} onClose={() => setPreview(null)} />}
    </Box>
  );
}
