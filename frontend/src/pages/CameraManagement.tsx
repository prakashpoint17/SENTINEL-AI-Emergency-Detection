import { useState, type FormEvent } from "react";
import {
  Box,
  Button,
  Checkbox,
  FormControlLabel,
  MenuItem,
  Stack,
  TextField,
  Typography,
} from "@mui/material";
import { api, describeError } from "../api/client";
import { Link as RouterLink } from "react-router-dom";
import type { Camera, SourceType } from "../api/types";
import { useCameras } from "../api/useCameras";
import { useAuth } from "../auth/AuthContext";
import { can } from "../auth/capabilities";
import { Tally } from "../components/Tally";
import Breadcrumbs from "../components/Breadcrumbs";
import { useToast } from "../components/ToastProvider";
import { PageHeader } from "../components/ui";
import { tokens } from "../theme";

const MODULES = [
  { key: "fire_smoke", label: "Fire & smoke" },
  { key: "fall", label: "Fall" },
  { key: "accident", label: "Accident" },
  { key: "panic", label: "Panic / crowd" },
  { key: "violence", label: "Violence" },
];

const SOURCES: SourceType[] = ["rtsp", "file", "webcam", "screen", "upload"];

interface FormState {
  name: string;
  location: string;
  floor: string;
  zone: string;
  source_type: SourceType;
  stream_url: string;
  fps: string;
  contact_name: string;
  contact_phone: string;
  modules: Record<string, boolean>;
  is_enabled: boolean;
}

const EMPTY_FORM: FormState = {
  name: "",
  location: "",
  floor: "",
  zone: "",
  source_type: "rtsp",
  stream_url: "",
  fps: "10",
  contact_name: "",
  contact_phone: "",
  modules: { fire_smoke: true, fall: true },
  is_enabled: true,
};

function locationLine(camera: Camera): string {
  return (
    [camera.location, camera.floor && `L${camera.floor}`, camera.zone].filter(Boolean).join(" ┬╖ ") ||
    "unassigned"
  );
}

export function CameraManagement() {
  const { showToast } = useToast();
  const { cameras, loading, error, reload } = useCameras();
  const { user } = useAuth();
  const writable = can(user?.role, "camera:write");
  const deletable = can(user?.role, "camera:delete");

  const [query, setQuery] = useState("");
  const [zoneFilter, setZoneFilter] = useState("");

  const [form, setForm] = useState<FormState>(EMPTY_FORM);
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  function set<K extends keyof FormState>(key: K, value: FormState[K]) {
    setForm((current) => ({ ...current, [key]: value }));
  }

  async function onCreate(event: FormEvent) {
    event.preventDefault();
    setSaving(true);
    setFormError(null);
    setNotice(null);

    const fps = Number(form.fps);
    const payload = {
      name: form.name.trim(),
      location: form.location.trim(),
      floor: form.floor.trim(),
      zone: form.zone.trim(),
      source_type: form.source_type,
      stream_url: form.stream_url.trim() || null,
      fps_target: Number.isFinite(fps) ? fps : 10,
      contact_name: form.contact_name.trim(),
      contact_phone: form.contact_phone.trim(),
      modules: Object.fromEntries(
        Object.entries(form.modules).filter(([, enabled]) => enabled),
      ),
      is_enabled: form.is_enabled,
    };

    try {
      await api.post<Camera>("/cameras", payload);
      setForm(EMPTY_FORM);
      setNotice("Camera added.");
      showToast({ title: "Camera registered", description: payload.name, severity: "success" });
      await reload();
    } catch (caught) {
      const message = describeError(caught);
      setFormError(message);
      showToast({ title: "Failed to add camera", description: message, severity: "critical" });
    } finally {
      setSaving(false);
    }
  }

  async function toggle(camera: Camera) {
    setActionError(null);
    try {
      await api.patch<Camera>(`/cameras/${camera.id}`, { is_enabled: !camera.is_enabled });
      showToast({
        title: camera.is_enabled ? "Camera disabled" : "Camera enabled",
        description: camera.name,
        severity: "info",
      });
      await reload();
    } catch (caught) {
      const message = describeError(caught);
      setActionError(message);
      showToast({ title: "Update failed", description: message, severity: "critical" });
    }
  }

  async function remove(camera: Camera) {
    if (!window.confirm(`Remove ${camera.name}? This cannot be undone.`)) return;
    setActionError(null);
    try {
      await api.delete(`/cameras/${camera.id}`);
      showToast({ title: "Camera removed", description: camera.name, severity: "warning" });
      await reload();
    } catch (caught) {
      const message = describeError(caught);
      setActionError(message);
      showToast({ title: "Delete failed", description: message, severity: "critical" });
    }
  }

  const urlRequired = form.source_type !== "webcam";

  const zones = Array.from(new Set(cameras.map((camera) => camera.zone).filter(Boolean))).sort();
  const needle = query.trim().toLowerCase();
  const visible = cameras.filter((camera) => {
    if (zoneFilter && camera.zone !== zoneFilter) return false;
    if (!needle) return true;
    return [camera.name, camera.location, camera.zone, camera.floor]
      .join(" ")
      .toLowerCase()
      .includes(needle);
  });

  return (
    <Box>
      <Breadcrumbs />
      <PageHeader
        title="Cameras"
        description="Registry of physical and simulated camera sources feeding the perception loop."
      />
      <Box sx={{ display: "grid", gridTemplateColumns: { xs: "1fr", xl: "1fr 400px" }, gap: 3 }}>
        <Box>
          <Stack direction="row" spacing={1.5} alignItems="center" sx={{ mb: 1.5 }}>
            <TextField
              size="small"
              placeholder="Search name, location, zone"
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              sx={{ minWidth: 220 }}
            />
            <TextField
              select
              size="small"
              label="Zone"
              value={zoneFilter}
              onChange={(event) => setZoneFilter(event.target.value)}
              sx={{ minWidth: 150 }}
            >
              <MenuItem value="">All zones</MenuItem>
              {zones.map((zone) => (
                <MenuItem key={zone} value={zone}>
                  {zone}
                </MenuItem>
              ))}
            </TextField>
            <Typography sx={{ fontSize: 13, color: "text.secondary" }}>
              {loading ? "loading" : `${visible.length} of ${cameras.length}`}
            </Typography>
            <Button size="small" onClick={() => void reload()} sx={{ ml: "auto" }}>
              Refresh
            </Button>
            {writable && (
              <Button size="small" component={RouterLink} to="/simulation/lab">
                Simulation lab
              </Button>
            )}
          </Stack>

        {error && (
          <Typography role="alert" sx={{ fontSize: 12.5, color: "error.main", mb: 1.5 }}>
            Couldn't load cameras. {error}
          </Typography>
        )}
        {actionError && (
          <Typography role="alert" sx={{ fontSize: 12.5, color: "error.main", mb: 1.5 }}>
            {actionError}
          </Typography>
        )}

        <Box sx={{ border: "1px solid", borderColor: "divider", bgcolor: tokens.surface }}>
          <Box
            sx={{
              display: { xs: "none", md: "grid" },
              gridTemplateColumns: "1.1fr 1.4fr 0.7fr 1fr auto",
              gap: 2,
              px: 2,
              py: 1,
              borderBottom: "1px solid",
              borderColor: "divider",
              fontFamily: '"IBM Plex Mono", ui-monospace, monospace',
              fontSize: 10,
              color: "text.secondary",
            }}
          >
            <span>CAMERA</span>
            <span>PLACEMENT</span>
            <span>SOURCE</span>
            <span>MODULES</span>
            <span />
          </Box>

          {!loading && visible.length === 0 && (
            <Box sx={{ px: 2, py: 4 }}>
              <Typography sx={{ fontSize: 13 }}>No cameras configured.</Typography>
              <Typography sx={{ fontSize: 12, color: "text.secondary", mt: 0.5 }}>
                Register one with the form to start the registry.
              </Typography>
            </Box>
          )}

          {visible.map((camera) => {
            const active = Object.entries(camera.modules)
              .filter(([, enabled]) => enabled)
              .map(([key]) => MODULES.find((module) => module.key === key)?.label ?? key);

            return (
              <Box
                key={camera.id}
                sx={{
                  display: "grid",
                  gridTemplateColumns: { xs: "1fr", md: "1.1fr 1.4fr 0.7fr 1fr auto" },
                  gap: { xs: 0.5, md: 2 },
                  alignItems: "center",
                  px: 2,
                  py: 1.5,
                  borderBottom: "1px solid",
                  borderColor: "divider",
                  "&:last-of-type": { borderBottom: 0 },
                }}
              >
                <Stack direction="row" spacing={1} alignItems="center" sx={{ minWidth: 0 }}>
                  <Tally
                    state={camera.is_enabled ? "idle" : "offline"}
                    size={9}
                    label={camera.is_enabled ? "enabled" : "disabled"}
                  />
                  <Typography sx={{ fontSize: 13, fontWeight: 600 }} noWrap>
                    {camera.name}
                  </Typography>
                  {camera.origin === "simulated" && (
                    <Typography
                      sx={{
                        fontFamily: '"IBM Plex Mono", ui-monospace, monospace',
                        fontSize: 9,
                        letterSpacing: "0.06em",
                        px: 0.6,
                        py: 0.1,
                        border: "1px solid",
                        borderColor: "divider",
                        color: "text.secondary",
                      }}
                    >
                      SIM
                    </Typography>
                  )}
                </Stack>

                <Typography
                  sx={{
                    fontFamily: '"IBM Plex Mono", ui-monospace, monospace',
                    fontSize: 11,
                    color: "text.secondary",
                  }}
                  noWrap
                >
                  {locationLine(camera)}
                </Typography>

                <Typography
                  sx={{
                    fontFamily: '"IBM Plex Mono", ui-monospace, monospace',
                    fontSize: 11,
                    color: "text.secondary",
                    textTransform: "lowercase",
                  }}
                >
                  {camera.source_type}
                </Typography>

                <Typography sx={{ fontSize: 11.5, color: "text.secondary" }} noWrap>
                  {active.length ? active.join(", ") : "none"}
                </Typography>

                <Stack direction="row" spacing={0.5} justifyContent="flex-end">
                  <Button
                    size="small"
                    color="inherit"
                    component={RouterLink}
                    to={`/camera/${camera.id}`}
                  >
                    View
                  </Button>
                  {writable && (
                    <Button size="small" color="inherit" onClick={() => void toggle(camera)}>
                      {camera.is_enabled ? "Disable" : "Enable"}
                    </Button>
                  )}
                  {deletable && (
                    <Button
                      size="small"
                      color="error"
                      onClick={() => void remove(camera)}
                      aria-label={`Remove ${camera.name}`}
                    >
                      Remove
                    </Button>
                  )}
                </Stack>
              </Box>
            );
          })}
        </Box>
      </Box>

      {writable ? (
        <Box
          component="form"
          onSubmit={onCreate}
          noValidate
          sx={{
            border: "1px solid",
            borderColor: "divider",
            bgcolor: tokens.surface,
            alignSelf: "start",
            width: "100%",
            maxWidth: { xs: 480, xl: "none" },
          }}
        >
          <Box sx={{ px: 2, py: 1.5, borderBottom: "1px solid", borderColor: "divider" }}>
            <Typography sx={{ fontSize: 13, fontWeight: 600 }}>Register camera</Typography>
            <Typography sx={{ fontSize: 11.5, color: "text.secondary", mt: 0.25 }}>
              Credentials are encrypted at rest and never shown again.
            </Typography>
          </Box>

          <Stack spacing={1.5} sx={{ p: 2 }}>
            <TextField
              label="Name"
              size="small"
              required
              value={form.name}
              onChange={(event) => set("name", event.target.value)}
              placeholder="CAM-001"
            />
            <Stack direction="row" spacing={1.5}>
              <TextField
                label="Location"
                size="small"
                fullWidth
                value={form.location}
                onChange={(event) => set("location", event.target.value)}
                placeholder="Block A"
              />
              <TextField
                label="Floor"
                size="small"
                sx={{ width: 96 }}
                value={form.floor}
                onChange={(event) => set("floor", event.target.value)}
                placeholder="2"
              />
            </Stack>
            <TextField
              label="Zone"
              size="small"
              value={form.zone}
              onChange={(event) => set("zone", event.target.value)}
              placeholder="Corridor"
            />
            <Stack direction="row" spacing={1.5}>
              <TextField
                select
                label="Source"
                size="small"
                value={form.source_type}
                onChange={(event) => set("source_type", event.target.value as SourceType)}
                sx={{ width: 140 }}
              >
                {SOURCES.map((source) => (
                  <MenuItem key={source} value={source}>
                    {source}
                  </MenuItem>
                ))}
              </TextField>
              <TextField
                label="Target fps"
                size="small"
                type="number"
                value={form.fps}
                onChange={(event) => set("fps", event.target.value)}
                inputProps={{ min: 1, max: 30 }}
                sx={{ width: 120 }}
              />
            </Stack>

            <TextField
              label={urlRequired ? "Stream URL" : "Stream URL (optional)"}
              size="small"
              required={urlRequired}
              value={form.stream_url}
              onChange={(event) => set("stream_url", event.target.value)}
              placeholder="rtsp://user:pass@10.0.0.5:554/stream1"
              helperText={
                form.source_type === "rtsp"
                  ? "Must start with rtsp:// or rtsps://"
                  : undefined
              }
            />

            <Box>
              <Typography sx={{ fontSize: 11.5, color: "text.secondary", mb: 0.5 }}>
                Modules
              </Typography>
              <Box sx={{ display: "grid", gridTemplateColumns: "1fr 1fr", columnGap: 1 }}>
                {MODULES.map((module) => (
                  <FormControlLabel
                    key={module.key}
                    control={
                      <Checkbox
                        size="small"
                        checked={Boolean(form.modules[module.key])}
                        onChange={(event) =>
                          set("modules", { ...form.modules, [module.key]: event.target.checked })
                        }
                      />
                    }
                    label={<Typography sx={{ fontSize: 12 }}>{module.label}</Typography>}
                  />
                ))}
              </Box>
            </Box>

            <Stack direction="row" spacing={1.5}>
              <TextField
                label="Emergency contact"
                size="small"
                fullWidth
                value={form.contact_name}
                onChange={(event) => set("contact_name", event.target.value)}
              />
              <TextField
                label="Phone"
                size="small"
                sx={{ width: 150 }}
                value={form.contact_phone}
                onChange={(event) => set("contact_phone", event.target.value)}
              />
            </Stack>

            <FormControlLabel
              control={
                <Checkbox
                  size="small"
                  checked={form.is_enabled}
                  onChange={(event) => set("is_enabled", event.target.checked)}
                />
              }
              label={<Typography sx={{ fontSize: 12 }}>Enabled</Typography>}
            />

            {formError && (
              <Typography role="alert" sx={{ fontSize: 12.5, color: "error.main" }}>
                {formError}
              </Typography>
            )}
            {notice && !formError && (
              <Typography role="status" sx={{ fontSize: 12.5, color: "text.secondary" }}>
                {notice}
              </Typography>
            )}

            <Button type="submit" variant="contained" disabled={saving} sx={{ height: 38 }}>
              {saving ? "SavingΓÇª" : "Add camera"}
            </Button>
          </Stack>
        </Box>
      ) : (
        <Box
          sx={{
            border: "1px solid",
            borderColor: "divider",
            bgcolor: tokens.surface,
            p: 2,
            alignSelf: "start",
          }}
        >
          <Typography sx={{ fontSize: 13 }}>Read-only role.</Typography>
          <Typography sx={{ fontSize: 12, color: "text.secondary", mt: 0.5 }}>
            Your role can view the registry but not change it. Ask an administrator for
            operator access.
          </Typography>
        </Box>
      )}
      </Box>
    </Box>
  );
}
