import { useMemo, useState, type ChangeEvent } from "react";
import {
  Alert,
  Box,
  Button,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  FormControlLabel,
  Checkbox,
  MenuItem,
  Stack,
  TextField,
  ToggleButton,
  ToggleButtonGroup,
  Typography,
  IconButton,
} from "@mui/material";
import RefreshRoundedIcon from "@mui/icons-material/RefreshRounded";
import UploadFileOutlinedIcon from "@mui/icons-material/UploadFileOutlined";
import FullscreenRoundedIcon from "@mui/icons-material/FullscreenRounded";
import CloseRoundedIcon from "@mui/icons-material/CloseRounded";
import ChevronLeftRoundedIcon from "@mui/icons-material/ChevronLeftRounded";
import ChevronRightRoundedIcon from "@mui/icons-material/ChevronRightRounded";
import { Link as RouterLink } from "react-router-dom";
import { api, describeError, postForm } from "../api/client";
import type { Camera } from "../api/types";
import { useAuth } from "../auth/AuthContext";
import { can } from "../auth/capabilities";
import Breadcrumbs from "../components/Breadcrumbs";
import { useCameras } from "../api/useCameras";
import { useHealth } from "../api/useHealth";
import { CameraTile } from "../components/CameraTile";
import { EmptyState, ErrorState, LoadingState, PageHeader, SectionCard } from "../components/ui";
import { tokens } from "../theme";

const LAYOUTS = [
  { value: 1, label: "1 × 1" },
  { value: 4, label: "2 × 2" },
  { value: 9, label: "3 × 3" },
  { value: 16, label: "4 × 4" },
] as const;

const MODULES = [
  { key: "fire_smoke", label: "Fire & smoke" },
  { key: "fall", label: "Fall" },
  { key: "violence", label: "Violence" },
  { key: "accident", label: "Accident" },
  { key: "panic", label: "Crowd panic" },
];

interface UploadResult {
  filename: string;
  path: string;
  size_bytes: number;
  media_type: string;
}

function UploadDialog({
  open,
  onClose,
  onUploaded,
}: {
  open: boolean;
  onClose: () => void;
  onUploaded: () => Promise<void>;
}) {
  const [file, setFile] = useState<File | null>(null);
  const [name, setName] = useState("");
  const [modules, setModules] = useState<Record<string, boolean>>({
    fire_smoke: true,
    fall: true,
    violence: true,
    accident: true,
    panic: false,
  });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  function reset() {
    setFile(null);
    setName("");
    setBusy(false);
    setError(null);
    setNotice(null);
  }

  function onFile(event: ChangeEvent<HTMLInputElement>) {
    const selected = event.target.files?.[0] ?? null;
    setFile(selected);
    if (selected && !name) {
      setName(selected.name.replace(/\.[^.]+$/, "").slice(0, 80));
    }
  }

  async function submit() {
    if (!file) {
      setError("Choose a video file first.");
      return;
    }
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const form = new FormData();
      form.append("file", file);
      const uploaded = await postForm<UploadResult>("/uploads/video", form);
      const enabled = Object.fromEntries(Object.entries(modules).filter(([, value]) => value));
      if (Object.keys(enabled).length === 0) {
        throw new Error("Enable at least one detection module for the uploaded footage.");
      }
      await api.post<Camera>("/cameras", {
        name: (name.trim() || uploaded.filename.replace(/\.[^.]+$/, "")).slice(0, 80),
        location: "Uploaded footage",
        floor: "",
        zone: "Analysis",
        source_type: "upload",
        stream_url: uploaded.path,
        loop: false,
        fps_target: 10,
        contact_name: "",
        contact_phone: "",
        modules: enabled,
        sensitivity: {},
        is_enabled: true,
      });
      setNotice("Footage stored and queued. The camera appears once the worker opens the file.");
      await onUploaded();
      reset();
      onClose();
    } catch (caught) {
      setError(describeError(caught));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Dialog open={open} onClose={busy ? undefined : onClose} maxWidth="sm" fullWidth>
      <DialogTitle sx={{ fontSize: 17, fontWeight: 700 }}>Analyse recorded footage</DialogTitle>
      <DialogContent>
        <Stack spacing={2} sx={{ pt: 0.5 }}>
          <Alert severity="info" sx={{ fontSize: 12 }}>
            The clip is stored under the data directory and registered as an upload camera. The
            perception loop runs the same detection and verification pipeline as live feeds.
          </Alert>
          <Button
            component="label"
            variant="outlined"
            startIcon={<UploadFileOutlinedIcon />}
            sx={{ justifyContent: "flex-start" }}
          >
            {file ? file.name : "Choose video file"}
            <input hidden type="file" accept="video/*,.mkv" onChange={onFile} />
          </Button>
          {file && (
            <Typography sx={{ fontSize: 11.5, color: "text.secondary" }}>
              {(file.size / (1024 * 1024)).toFixed(1)} MB · {file.type || "video"}
            </Typography>
          )}
          <TextField
            label="Camera name"
            size="small"
            value={name}
            onChange={(event) => setName(event.target.value)}
            inputProps={{ maxLength: 80 }}
            helperText="Shown in live monitoring and incident evidence."
          />
          <Box>
            <Typography sx={{ fontSize: 11.5, color: "text.secondary", mb: 0.5 }}>
              Detection modules
            </Typography>
            <Box sx={{ display: "grid", gridTemplateColumns: "1fr 1fr", columnGap: 1 }}>
              {MODULES.map((module) => (
                <FormControlLabel
                  key={module.key}
                  control={
                    <Checkbox
                      size="small"
                      checked={Boolean(modules[module.key])}
                      onChange={(event) =>
                        setModules((current) => ({ ...current, [module.key]: event.target.checked }))
                      }
                    />
                  }
                  label={<Typography sx={{ fontSize: 12 }}>{module.label}</Typography>}
                />
              ))}
            </Box>
          </Box>
          {error && <Alert severity="error" sx={{ fontSize: 12.5 }}>{error}</Alert>}
          {notice && <Alert severity="success" sx={{ fontSize: 12.5 }}>{notice}</Alert>}
        </Stack>
      </DialogContent>
      <DialogActions sx={{ px: 3, pb: 2 }}>
        <Button color="inherit" onClick={onClose} disabled={busy}>
          Cancel
        </Button>
        <Button variant="contained" onClick={() => void submit()} disabled={busy || !file}>
          {busy ? "Uploading…" : "Upload & analyse"}
        </Button>
      </DialogActions>
    </Dialog>
  );
}

export function LiveMonitoring() {
  const { user } = useAuth();
  const { cameras, loading, error, reload } = useCameras();
  const { health } = useHealth(20_000);
  const [layout, setLayout] = useState<number>(4);
  const [search, setSearch] = useState("");
  const [zone, setZone] = useState("");
  const [module, setModule] = useState("");
  const [page, setPage] = useState(0);
  const [focused, setFocused] = useState<Camera | null>(null);
  const [uploadOpen, setUploadOpen] = useState(false);

  const zones = useMemo(
    () => [...new Set(cameras.map((camera) => camera.zone).filter(Boolean))].sort(),
    [cameras],
  );

  const filtered = useMemo(() => {
    const needle = search.trim().toLowerCase();
    return cameras.filter((camera) => {
      if (!camera.is_enabled) return false;
      if (zone && camera.zone !== zone) return false;
      if (needle) {
        const haystack = `${camera.name} ${camera.location} ${camera.zone} ${camera.floor}`.toLowerCase();
        if (!haystack.includes(needle)) return false;
      }
      if (module && !camera.modules[module]) return false;
      return true;
    });
  }, [cameras, search, zone, module]);

  const columns = layout === 1 ? 1 : layout === 4 ? 2 : layout === 9 ? 3 : 4;
  const pageCount = Math.max(1, Math.ceil(filtered.length / layout));
  const current = Math.min(page, pageCount - 1);
  const visible = filtered.slice(current * layout, current * layout + layout);

  return (
    <Box>
      <Breadcrumbs />
      <PageHeader
        title="Live monitoring"
        description="WebSocket previews with per-camera detection status and source health."
        meta={
          <Typography sx={{ fontSize: 12, color: "text.secondary" }}>
            {filtered.length} enabled camera{filtered.length === 1 ? "" : "s"} ·{" "}
            {health?.ingestion ? `${health.ingestion.live} live worker(s)` : "checking workers"}
          </Typography>
        }
        actions={
          <>
            <Button size="small" variant="outlined" startIcon={<RefreshRoundedIcon />} onClick={() => void reload()}>
              Refresh
            </Button>
            {can(user?.role, "camera:write") && (
              <Button
                size="small"
                variant="contained"
                startIcon={<UploadFileOutlinedIcon />}
                onClick={() => setUploadOpen(true)}
              >
                Analyse footage
              </Button>
            )}
          </>
        }
      />

      <SectionCard noPadding>
        <Stack
          direction={{ xs: "column", md: "row" }}
          spacing={1.5}
          alignItems={{ xs: "stretch", md: "center" }}
          sx={{ px: 2, py: 1.5, borderBottom: "1px solid", borderColor: "divider" }}
        >
          <TextField
            size="small"
            placeholder="Search camera, zone or floor"
            value={search}
            onChange={(event) => {
              setSearch(event.target.value);
              setPage(0);
            }}
            sx={{ maxWidth: 300, flex: 1 }}
          />
          <TextField
            select
            size="small"
            label="Zone"
            value={zone}
            onChange={(event) => {
              setZone(event.target.value);
              setPage(0);
            }}
            sx={{ width: 160 }}
          >
            <MenuItem value="">All zones</MenuItem>
            {zones.map((item) => (
              <MenuItem key={item} value={item}>
                {item}
              </MenuItem>
            ))}
          </TextField>
          <TextField
            select
            size="small"
            label="Module"
            value={module}
            onChange={(event) => {
              setModule(event.target.value);
              setPage(0);
            }}
            sx={{ width: 170 }}
          >
            <MenuItem value="">All modules</MenuItem>
            {MODULES.map((option) => (
              <MenuItem key={option.key} value={option.key}>
                {option.label}
              </MenuItem>
            ))}
          </TextField>

          <Box sx={{ flex: 1 }} />

          <ToggleButtonGroup
            exclusive
            size="small"
            value={layout}
            onChange={(_event, value: number | null) => {
              if (value) {
                setLayout(value);
                setPage(0);
              }
            }}
            aria-label="Camera grid layout"
          >
            {LAYOUTS.map((option) => (
              <ToggleButton key={option.value} value={option.value} sx={{ px: 1.5, fontSize: 11.5 }}>
                {option.label}
              </ToggleButton>
            ))}
          </ToggleButtonGroup>
        </Stack>

        {error && <Box sx={{ p: 2 }}><ErrorState message={error} onRetry={() => void reload()} /></Box>}
        {loading && cameras.length === 0 && <LoadingState label="Loading cameras…" />}

        {!loading && !error && filtered.length === 0 && (
          <EmptyState
            title="No cameras match"
            description={
              cameras.length === 0
                ? "Register a camera or upload recorded footage to begin monitoring."
                : "Adjust the search or module filter, or enable a camera in the registry."
            }
            action={
              <Button component={RouterLink} to="/cameras" size="small" variant="outlined">
                Camera registry
              </Button>
            }
          />
        )}

        {visible.length > 0 && (
          <Box sx={{ p: 2 }}>
            <Box
              sx={{
                display: "grid",
                gridTemplateColumns: `repeat(${columns}, minmax(0, 1fr))`,
                gap: { xs: 1, md: 1.5 },
              }}
            >
              {visible.map((camera) => (
                <Box key={camera.id} sx={{ position: "relative" }}>
                  <CameraTile camera={camera} />
                  <IconButton
                    size="small"
                    aria-label={`Focus ${camera.name}`}
                    onClick={() => setFocused(camera)}
                    sx={{
                      position: "absolute",
                      bottom: 78,
                      right: 8,
                      bgcolor: "rgba(23,36,58,0.72)",
                      color: "#fff",
                      "&:hover": { bgcolor: "rgba(23,36,58,0.92)" },
                    }}
                  >
                    <FullscreenRoundedIcon fontSize="small" />
                  </IconButton>
                </Box>
              ))}
            </Box>
          </Box>
        )}

        {pageCount > 1 && (
          <Stack
            direction="row"
            alignItems="center"
            justifyContent="flex-end"
            spacing={1}
            sx={{ px: 2, py: 1.25, borderTop: "1px solid", borderColor: "divider" }}
          >
            <Typography sx={{ fontSize: 11.5, color: "text.secondary", mr: 1 }}>
              Page {current + 1} / {pageCount}
            </Typography>
            <IconButton size="small" disabled={current === 0} onClick={() => setPage(current - 1)}>
              <ChevronLeftRoundedIcon />
            </IconButton>
            <IconButton
              size="small"
              disabled={current >= pageCount - 1}
              onClick={() => setPage(current + 1)}
            >
              <ChevronRightRoundedIcon />
            </IconButton>
          </Stack>
        )}
      </SectionCard>

      <Dialog open={Boolean(focused)} onClose={() => setFocused(null)} maxWidth="lg" fullWidth>
        <DialogTitle sx={{ display: "flex", alignItems: "center", justifyContent: "space-between", fontSize: 16 }}>
          {focused?.name}
          <IconButton onClick={() => setFocused(null)} aria-label="Close preview">
            <CloseRoundedIcon />
          </IconButton>
        </DialogTitle>
        <DialogContent sx={{ bgcolor: tokens.ink, p: 2 }}>
          {focused && <CameraTile camera={focused} />}
        </DialogContent>
      </Dialog>

      <UploadDialog
        open={uploadOpen}
        onClose={() => setUploadOpen(false)}
        onUploaded={reload}
      />
    </Box>
  );
}
