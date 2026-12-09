import { useCallback, useEffect, useMemo, useRef, useState, type ChangeEvent } from "react";
import {
  Alert,
  Box,
  Button,
  Checkbox,
  Dialog,
  DialogActions,
  DialogContent,
  DialogContentText,
  DialogTitle,
  FormControlLabel,
  MenuItem,
  Stack,
  Table,
  TableBody,
  TableCell,
  TableRow,
  TextField,
  Typography,
} from "@mui/material";
import RefreshRoundedIcon from "@mui/icons-material/RefreshRounded";
import PlayArrowRoundedIcon from "@mui/icons-material/PlayArrowRounded";
import StopRoundedIcon from "@mui/icons-material/StopRounded";
import RestartAltRoundedIcon from "@mui/icons-material/RestartAltRounded";
import DeleteOutlineRoundedIcon from "@mui/icons-material/DeleteOutlineRounded";
import UploadFileOutlinedIcon from "@mui/icons-material/UploadFileOutlined";
import { Link as RouterLink } from "react-router-dom";
import { api, describeError, postForm } from "../api/client";
import { useCameras } from "../api/useCameras";
import Breadcrumbs from "../components/Breadcrumbs";
import { useToast } from "../components/ToastProvider";
import {
  Badge,
  EmptyState,
  ErrorState,
  LoadingState,
  PageHeader,
  SectionCard,
  StatCard,
} from "../components/ui";
import { bytes, relative } from "../lib/format";

interface VideoItem {
  name: string;
  path: string;
  folder: string;
  size_bytes: number;
}

interface VideoList {
  videos: VideoItem[];
  total: number;
}

interface Simulation {
  key: string;
  name: string;
  video_path: string;
  rtsp_url: string;
  location: string;
  floor: string;
  zone: string;
  fps: number;
  loop: boolean;
  status: string;
  error: string | null;
  camera_id: string | null;
  created_at: string;
  started_at: string | null;
  pid: number | null;
}

interface SimulationList {
  simulations: Simulation[];
  total: number;
}

interface SimulationHealth {
  enabled: boolean;
  ffmpeg: string | null;
  ffprobe: string | null;
  mediamtx_host: string;
  mediamtx_rtsp_port: number;
  mediamtx_reachable: boolean;
  active_streams: number;
  max_streams: number;
}

const STATUS_TONE: Record<string, "success" | "warning" | "critical" | "neutral" | "info"> = {
  publishing: "success",
  starting: "info",
  stopped: "neutral",
  failed: "critical",
};

const DEFAULT_FORM = {
  name: "",
  video_path: "",
  location: "",
  floor: "",
  zone: "",
  fps: "10",
  loop: true,
  register_camera: true,
};

export function SimulationLab() {
  const { showToast } = useToast();
  const { cameras } = useCameras();

  const [health, setHealth] = useState<SimulationHealth | null>(null);
  const [videos, setVideos] = useState<VideoItem[]>([]);
  const [simulations, setSimulations] = useState<Simulation[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [busyKey, setBusyKey] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [uploading, setUploading] = useState(false);
  const uploadInputRef = useRef<HTMLInputElement | null>(null);
  const [formError, setFormError] = useState<string | null>(null);
  const [form, setForm] = useState({ ...DEFAULT_FORM });
  const [pendingDelete, setPendingDelete] = useState<Simulation | null>(null);

  const load = useCallback(async (quiet = false) => {
    if (!quiet) setLoading(true);
    try {
      const [healthRow, videoRows, simulationRows] = await Promise.all([
        api.get<SimulationHealth>("/simulation/health"),
        api.get<VideoList>("/simulation/videos"),
        api.get<SimulationList>("/simulation"),
      ]);
      setHealth(healthRow);
      setVideos(videoRows.videos);
      setSimulations(simulationRows.simulations);
      setError(null);
    } catch (caught) {
      setError(describeError(caught));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
    const id = window.setInterval(() => {
      if (document.visibilityState === "visible") void load(true);
    }, 5000);
    return () => window.clearInterval(id);
  }, [load]);

  const cameraName = useMemo(() => {
    const map = new Map(cameras.map((camera) => [camera.id, camera.name]));
    return (id: string | null) => (id ? map.get(id) ?? "registered" : "not registered");
  }, [cameras]);

  function pickVideo(path: string) {
    setForm((current) => ({
      ...current,
      video_path: path,
      name:
        current.name && current.name !== deriveName(current.video_path)
          ? current.name
          : deriveName(path),
    }));
  }

  async function onUploadVideo(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;
    setUploading(true);
    setFormError(null);
    try {
      const fd = new FormData();
      fd.append("file", file);
      const res = await postForm<{ path: string; filename: string }>("/uploads/video", fd);
      showToast({
        title: "Video uploaded",
        description: `${res.filename} added to simulation library.`,
        severity: "success",
      });
      await load(true);
      pickVideo(res.path);
    } catch (caught) {
      const msg = describeError(caught);
      setFormError(msg);
      showToast({ title: "Upload failed", description: msg, severity: "critical" });
    } finally {
      setUploading(false);
    }
  }

  async function createSimulation() {
    if (!form.video_path) {
      setFormError("Choose a video file from the library below.");
      return;
    }
    if (!form.name.trim()) {
      setFormError("Give the simulated camera a name.");
      return;
    }
    setSaving(true);
    setFormError(null);
    try {
      const created = await api.post<Simulation>("/simulation", {
        name: form.name.trim(),
        video_path: form.video_path,
        location: form.location.trim(),
        floor: form.floor.trim(),
        zone: form.zone.trim(),
        fps: Number(form.fps) || 10,
        loop: form.loop,
        register_camera: form.register_camera,
      });
      showToast({
        title: "Simulation publishing",
        description: created.camera_id
          ? `${created.name} is streaming and registered as a camera.`
          : `${created.name} is streaming as RTSP only.`,
        severity: "success",
      });
      setForm({ ...DEFAULT_FORM });
      await load(true);
    } catch (caught) {
      setFormError(describeError(caught));
    } finally {
      setSaving(false);
    }
  }

  async function control(simulation: Simulation, action: "start" | "stop" | "restart") {
    setBusyKey(simulation.key);
    try {
      await api.post(`/simulation/${encodeURIComponent(simulation.key)}/${action}`);
      showToast({
        title: `Simulation ${action === "stop" ? "stopped" : action === "start" ? "started" : "restarted"}`,
        description: simulation.name,
        severity: "info",
      });
      await load(true);
    } catch (caught) {
      showToast({
        title: "Control action failed",
        description: describeError(caught),
        severity: "critical",
      });
    } finally {
      setBusyKey(null);
    }
  }

  async function confirmDelete() {
    if (!pendingDelete) return;
    const target = pendingDelete;
    setBusyKey(target.key);
    try {
      await api.delete(`/simulation/${encodeURIComponent(target.key)}?delete_camera=true`);
      showToast({
        title: "Simulation removed",
        description: `${target.name} and its simulated camera were deleted.`,
        severity: "warning",
      });
      setPendingDelete(null);
      await load(true);
    } catch (caught) {
      showToast({
        title: "Delete failed",
        description: describeError(caught),
        severity: "critical",
      });
    } finally {
      setBusyKey(null);
    }
  }

  if (loading && !health) return <LoadingState label="Checking simulation services…" />;
  if (error && !health) return <ErrorState message={error} onRetry={() => void load()} />;

  const ready = Boolean(health?.enabled && health?.ffmpeg && health?.mediamtx_reachable);

  return (
    <Box>
      <Breadcrumbs />
      <PageHeader
        title="Simulation lab"
        description="Publish a local video file as a real RTSP camera so the full detection pipeline can run without physical hardware."
        actions={
          <Stack direction="row" spacing={1}>
            <input
              ref={uploadInputRef}
              type="file"
              accept=".mp4,.avi,.mkv,.mov,.webm,.m4v,.mpg,.mpeg,video/*"
              hidden
              onChange={(e) => void onUploadVideo(e)}
            />
            <Button
              size="small"
              variant="outlined"
              startIcon={<UploadFileOutlinedIcon />}
              onClick={() => uploadInputRef.current?.click()}
              disabled={uploading}
            >
              {uploading ? "Uploading…" : "Upload video"}
            </Button>
            <Button
              size="small"
              variant="outlined"
              startIcon={<RefreshRoundedIcon />}
              onClick={() => void load()}
              disabled={loading}
            >
              Refresh
            </Button>
          </Stack>
        }
      />

      <Box
        sx={{
          display: "grid",
          gridTemplateColumns: { xs: "1fr 1fr", lg: "repeat(4, 1fr)" },
          gap: 2,
          mb: 3,
        }}
      >
        <StatCard
          label="FFmpeg"
          value={health?.ffmpeg ? "FOUND" : "MISSING"}
          hint={health?.ffmpeg ?? "install ffmpeg or set FFMPEG_BINARY"}
          tone={health?.ffmpeg ? "success" : "critical"}
        />
        <StatCard
          label="MediaMTX RTSP"
          value={health?.mediamtx_reachable ? "REACHABLE" : "UNREACHABLE"}
          hint={
            health
              ? `${health.mediamtx_host}:${health.mediamtx_rtsp_port}`
              : "checking RTSP server"
          }
          tone={health?.mediamtx_reachable ? "success" : "critical"}
        />
        <StatCard
          label="Publishing streams"
          value={`${health?.active_streams ?? 0} / ${health?.max_streams ?? 0}`}
          hint="processes owned by this API"
          tone="info"
        />
        <StatCard
          label="Lab state"
          value={ready ? "READY" : "NOT READY"}
          hint={
            health?.enabled === false
              ? "disabled by configuration"
              : ready
                ? "create a simulation below"
                : "fix FFmpeg or MediaMTX first"
          }
          tone={ready ? "success" : "warning"}
        />
      </Box>

      {!ready && (
        <Alert severity="warning" sx={{ mb: 3, fontSize: 12.5 }}>
          The lab cannot start a stream yet. It needs an FFmpeg binary on this machine and a
          reachable MediaMTX RTSP listener. Nothing is simulated until both are available — the
          platform will not fabricate detections.
        </Alert>
      )}

      <Box
        sx={{
          display: "grid",
          gridTemplateColumns: { xs: "1fr", lg: "1fr 1fr" },
          gap: 3,
          alignItems: "start",
          mb: 3,
        }}
      >
        <SectionCard
          title="New simulation"
          subtitle="One video file becomes one RTSP camera"
        >
          <Stack spacing={1.5}>
            <TextField
              select
              size="small"
              label="Video file"
              value={form.video_path}
              onChange={(event) => pickVideo(event.target.value)}
              helperText={
                videos.length
                  ? `${videos.length} clip${videos.length === 1 ? "" : "s"} available in data/samples and data/uploads`
                  : "No videos found in data/samples or data/uploads"
              }
              disabled={!videos.length}
            >
              {videos.map((video) => (
                <MenuItem key={video.path} value={video.path}>
                  {video.folder} / {video.name} · {bytes(video.size_bytes)}
                </MenuItem>
              ))}
            </TextField>

            <TextField
              size="small"
              label="Camera name"
              value={form.name}
              onChange={(event) => setForm({ ...form, name: event.target.value })}
              helperText="Must be unique — it is also the camera registry name."
            />

            <Stack direction="row" spacing={1.5}>
              <TextField
                size="small"
                label="Location"
                value={form.location}
                onChange={(event) => setForm({ ...form, location: event.target.value })}
                sx={{ flex: 1 }}
              />
              <TextField
                size="small"
                label="Floor"
                value={form.floor}
                onChange={(event) => setForm({ ...form, floor: event.target.value })}
                sx={{ width: 100 }}
              />
            </Stack>

            <Stack direction="row" spacing={1.5}>
              <TextField
                size="small"
                label="Zone"
                value={form.zone}
                onChange={(event) => setForm({ ...form, zone: event.target.value })}
                sx={{ flex: 1 }}
              />
              <TextField
                size="small"
                label="FPS"
                type="number"
                value={form.fps}
                onChange={(event) => setForm({ ...form, fps: event.target.value })}
                inputProps={{ min: 1, max: 30 }}
                sx={{ width: 100 }}
              />
            </Stack>

            <Stack direction="row" spacing={2}>
              <FormControlLabel
                control={
                  <Checkbox
                    size="small"
                    checked={form.loop}
                    onChange={(event) => setForm({ ...form, loop: event.target.checked })}
                  />
                }
                label={<Typography sx={{ fontSize: 12.5 }}>Loop the clip</Typography>}
              />
              <FormControlLabel
                control={
                  <Checkbox
                    size="small"
                    checked={form.register_camera}
                    onChange={(event) =>
                      setForm({ ...form, register_camera: event.target.checked })
                    }
                  />
                }
                label={<Typography sx={{ fontSize: 12.5 }}>Register as camera</Typography>}
              />
            </Stack>

            {formError && (
              <Alert severity="error" sx={{ fontSize: 12 }}>
                {formError}
              </Alert>
            )}

            <Button
              variant="contained"
              startIcon={<PlayArrowRoundedIcon />}
              onClick={() => void createSimulation()}
              disabled={saving || !ready}
            >
              {saving ? "Starting…" : "Start simulation"}
            </Button>
          </Stack>
        </SectionCard>

        <SectionCard title="Video library" subtitle="Files usable as a simulated source" noPadding>
          {videos.length === 0 ? (
            <Box sx={{ p: 2, fontSize: 12.5, color: "text.secondary" }}>
              No video files were found. Add clips under data/samples/&lt;category&gt;/.
            </Box>
          ) : (
            <Box sx={{ maxHeight: 420, overflowY: "auto" }}>
              <Table size="small">
                <TableBody>
                  {videos.map((video) => (
                    <TableRow key={video.path} hover>
                      <TableCell>
                        <Typography sx={{ fontSize: 12.5 }}>{video.name}</Typography>
                        <Typography sx={{ fontSize: 10.5, color: "text.secondary" }}>
                          {video.folder} · {bytes(video.size_bytes)}
                        </Typography>
                      </TableCell>
                      <TableCell align="right">
                        <Button size="small" onClick={() => pickVideo(video.path)}>
                          Use
                        </Button>
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </Box>
          )}
        </SectionCard>
      </Box>

      <SectionCard
        title="Simulated streams"
        subtitle="Processes started by this API instance; state resets when the API restarts"
        noPadding
      >
        {simulations.length === 0 ? (
          <EmptyState
            title="No simulations running"
            description="Start one above. It will appear here with its RTSP URL and registered camera."
          />
        ) : (
          <Box sx={{ overflowX: "auto" }}>
            <Table size="small" sx={{ minWidth: 860 }}>
              <TableBody>
                {simulations.map((simulation) => (
                  <TableRow key={simulation.key} hover>
                    <TableCell>
                      <Stack direction="row" spacing={1} alignItems="center">
                        <Typography sx={{ fontSize: 12.5, fontWeight: 600 }}>
                          {simulation.name}
                        </Typography>
                        <Badge tone={STATUS_TONE[simulation.status] ?? "neutral"} dot>
                          {simulation.status.toUpperCase()}
                        </Badge>
                      </Stack>
                      <Typography sx={{ fontSize: 10.5, color: "text.secondary", mt: 0.25 }}>
                        {simulation.video_path.split("/").pop()} · {simulation.fps} fps ·{" "}
                        {simulation.loop ? "looping" : "single pass"}
                      </Typography>
                      {simulation.error && (
                        <Typography sx={{ fontSize: 10.5, color: "error.main", mt: 0.25 }}>
                          {simulation.error.slice(0, 160)}
                        </Typography>
                      )}
                    </TableCell>
                    <TableCell>
                      <Typography
                        sx={{
                          fontFamily: '"IBM Plex Mono", ui-monospace, monospace',
                          fontSize: 10.5,
                          color: "text.secondary",
                        }}
                      >
                        {simulation.rtsp_url}
                      </Typography>
                      <Typography sx={{ fontSize: 10.5, color: "text.secondary" }}>
                        {simulation.started_at
                          ? `started ${relative(simulation.started_at)}`
                          : "not started"}
                        {simulation.pid ? ` · pid ${simulation.pid}` : ""}
                      </Typography>
                    </TableCell>
                    <TableCell>
                      {simulation.camera_id ? (
                        <Button
                          size="small"
                          component={RouterLink}
                          to={`/camera/${simulation.camera_id}`}
                        >
                          {cameraName(simulation.camera_id)}
                        </Button>
                      ) : (
                        <Typography sx={{ fontSize: 11.5, color: "text.secondary" }}>
                          RTSP only
                        </Typography>
                      )}
                    </TableCell>
                    <TableCell align="right">
                      <Stack direction="row" spacing={0.5} justifyContent="flex-end">
                        <Button
                          size="small"
                          startIcon={<PlayArrowRoundedIcon />}
                          disabled={busyKey === simulation.key || simulation.status === "publishing"}
                          onClick={() => void control(simulation, "start")}
                        >
                          Start
                        </Button>
                        <Button
                          size="small"
                          startIcon={<StopRoundedIcon />}
                          disabled={busyKey === simulation.key || simulation.status === "stopped"}
                          onClick={() => void control(simulation, "stop")}
                        >
                          Stop
                        </Button>
                        <Button
                          size="small"
                          startIcon={<RestartAltRoundedIcon />}
                          disabled={busyKey === simulation.key}
                          onClick={() => void control(simulation, "restart")}
                        >
                          Restart
                        </Button>
                        <Button
                          size="small"
                          color="error"
                          startIcon={<DeleteOutlineRoundedIcon />}
                          disabled={busyKey === simulation.key}
                          onClick={() => setPendingDelete(simulation)}
                        >
                          Delete
                        </Button>
                      </Stack>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </Box>
        )}
      </SectionCard>

      <Typography sx={{ fontSize: 11.5, color: "text.secondary", mt: 2 }}>
        Simulated cameras are marked SIMULATED in the registry. They use the same ingestion,
        detection, verification and evidence path as physical cameras — nothing is faked. Sample
        footage in data/samples is synthetic demo material and is not an evaluation dataset.
      </Typography>

      <Dialog open={pendingDelete !== null} onClose={() => setPendingDelete(null)} maxWidth="xs" fullWidth>
        <DialogTitle sx={{ fontSize: 15 }}>Delete simulation?</DialogTitle>
        <DialogContent>
          <DialogContentText component="div">
            <Typography sx={{ fontSize: 13 }}>
              This stops the publisher for <strong>{pendingDelete?.name}</strong> and deletes its
              simulated camera from the registry. Existing incidents and evidence are kept.
            </Typography>
          </DialogContentText>
        </DialogContent>
        <DialogActions>
          <Button size="small" onClick={() => setPendingDelete(null)}>
            Cancel
          </Button>
          <Button
            size="small"
            variant="contained"
            color="error"
            disabled={busyKey === pendingDelete?.key}
            onClick={() => void confirmDelete()}
          >
            Delete
          </Button>
        </DialogActions>
      </Dialog>
    </Box>
  );
}

function deriveName(path: string): string {
  if (!path) return "";
  const file = path.split("/").pop() ?? "camera";
  const base = file.replace(/\.[^.]+$/, "");
  const pretty = base.replace(/[-_]+/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
  return `SIM ${pretty}`.slice(0, 80);
}

export default SimulationLab;
