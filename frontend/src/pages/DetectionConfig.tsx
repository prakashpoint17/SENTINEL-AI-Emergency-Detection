import { useCallback, useEffect, useState } from "react";
import {
  Alert,
  Box,
  Button,
  Chip,
  Stack,
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableRow,
  Typography,
} from "@mui/material";
import { api, describeError } from "../api/client";
import Breadcrumbs from "../components/Breadcrumbs";
import {
  EmptyState,
  ErrorState,
  LoadingState,
  PageHeader,
  SectionCard,
  StatCard,
} from "../components/ui";

interface DetectionModel {
  module_key: string;
  display_name: string;
  architecture: string;
  source: string;
  licence: string;
  event_types: string[];
  provenance: string;
  limitations: string;
  model_name: string | null;
  model_path: string | null;
  model_present: boolean;
  loaded: boolean;
  model_version: string | null;
  device: string | null;
  imgsz: number | null;
  thresholds: Record<string, number>;
  classes: string[];
  inferences: number;
  last_latency_ms: number | null;
  last_error: string | null;
  min_interval_seconds: number | null;
  num_frames: number | null;
  classify_interval_seconds: number | null;
  hold_seconds: number | null;
}

interface ModelsResponse {
  running: boolean;
  enabled: boolean;
  models: DetectionModel[];
  evaluation_note: string;
}

function thresholdSummary(model: DetectionModel): string {
  const entries = Object.entries(model.thresholds ?? {}).filter(
    ([, value]) => typeof value === "number",
  );
  if (entries.length === 0) return "—";
  return entries.map(([key, value]) => `${key} ≥ ${value}`).join(", ");
}

function cadence(model: DetectionModel): string {
  if (model.classify_interval_seconds != null) {
    return `clip every ${model.classify_interval_seconds}s · ${model.num_frames ?? "?"} frames`;
  }
  if (model.min_interval_seconds != null) {
    return `every ${model.min_interval_seconds}s`;
  }
  return "—";
}

export function DetectionConfig() {
  const [data, setData] = useState<ModelsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setData(await api.get<ModelsResponse>("/detection/models"));
    } catch (caught) {
      setError(describeError(caught));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  if (loading && !data) return <LoadingState label="Loading detection configuration…" />;
  if (error && !data) return <ErrorState message={error} onRetry={() => void load()} />;

  const models = data?.models ?? [];
  const loadedCount = models.filter((model) => model.loaded).length;
  const presentCount = models.filter((model) => model.model_present).length;
  const totalInferences = models.reduce((sum, model) => sum + (model.inferences ?? 0), 0);

  return (
    <Box>
      <Breadcrumbs />
      <PageHeader
        title="Detection configuration"
        description="Live runtime state of the perception plugins. Thresholds and cadence come from the running server, not this page."
        actions={
          <Button size="small" onClick={() => void load()} disabled={loading}>
            Refresh
          </Button>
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
          label="Perception loop"
          value={data?.running ? "RUNNING" : "STOPPED"}
          hint={data?.enabled ? "detection enabled" : "detection disabled in config"}
          tone={data?.running ? "success" : "warning"}
        />
        <StatCard
          label="Plugins loaded"
          value={`${loadedCount} / ${models.length}`}
          hint={`${presentCount} checkpoint${presentCount === 1 ? "" : "s"} on disk`}
          tone={loadedCount === models.length && models.length > 0 ? "success" : "warning"}
        />
        <StatCard
          label="Inferences since start"
          value={totalInferences.toLocaleString()}
          hint="all plugins combined"
          tone="info"
        />
        <StatCard
          label="Local accuracy"
          value="NOT EVALUATED"
          hint="no labelled evaluation set on this platform"
          tone="neutral"
        />
      </Box>

      <Alert severity="info" icon={false} sx={{ mb: 3, fontSize: 12.5 }}>
        {data?.evaluation_note ??
          "Reported metrics from model authors are provenance, not accuracy on this footage."}
      </Alert>

      {models.length === 0 ? (
        <EmptyState
          title="No detection plugins"
          description="The perception loop reported no registered modules."
          action={
            <Button size="small" onClick={() => void load()}>
              Reload
            </Button>
          }
        />
      ) : (
        <Stack spacing={2}>
          {models.map((model) => (
            <SectionCard
              key={model.module_key}
              title={model.display_name}
              subtitle={`${model.architecture} · ${model.module_key}`}
              action={
                <Stack direction="row" spacing={1} alignItems="center">
                  <Chip
                    size="small"
                    label={model.loaded ? "LOADED" : model.model_present ? "NOT LOADED" : "NO WEIGHTS"}
                    color={model.loaded ? "success" : model.model_present ? "warning" : "default"}
                    variant="outlined"
                  />
                  <Chip
                    size="small"
                    label={model.event_types.join(" / ")}
                    variant="outlined"
                  />
                </Stack>
              }
            >
              <Box
                sx={{
                  display: "grid",
                  gridTemplateColumns: { xs: "1fr", md: "repeat(4, minmax(0, 1fr))" },
                  gap: 2,
                  mb: 2,
                }}
              >
                <Box>
                  <Typography sx={{ fontSize: 10.5, color: "text.secondary", letterSpacing: "0.06em" }}>
                    DEVICE
                  </Typography>
                  <Typography sx={{ fontSize: 13 }}>{model.device ?? "—"}</Typography>
                </Box>
                <Box>
                  <Typography sx={{ fontSize: 10.5, color: "text.secondary", letterSpacing: "0.06em" }}>
                    CADENCE
                  </Typography>
                  <Typography sx={{ fontSize: 13 }}>{cadence(model)}</Typography>
                </Box>
                <Box>
                  <Typography sx={{ fontSize: 10.5, color: "text.secondary", letterSpacing: "0.06em" }}>
                    INFERENCES / LATENCY
                  </Typography>
                  <Typography sx={{ fontSize: 13 }}>
                    {model.inferences.toLocaleString()}
                    {" · "}
                    {model.last_latency_ms != null ? `${model.last_latency_ms} ms` : "—"}
                  </Typography>
                </Box>
                <Box>
                  <Typography sx={{ fontSize: 10.5, color: "text.secondary", letterSpacing: "0.06em" }}>
                    HOLD / VERSION
                  </Typography>
                  <Typography sx={{ fontSize: 13 }}>
                    {model.hold_seconds != null ? `${model.hold_seconds}s` : "—"}
                    {" · "}
                    {model.model_version ?? "—"}
                  </Typography>
                </Box>
              </Box>

              <Table size="small">
                <TableHead>
                  <TableRow>
                    <TableCell>Thresholds</TableCell>
                    <TableCell>Classes</TableCell>
                    <TableCell>Licence</TableCell>
                    <TableCell>Checkpoint</TableCell>
                  </TableRow>
                </TableHead>
                <TableBody>
                  <TableRow>
                    <TableCell sx={{ fontSize: 12 }}>{thresholdSummary(model)}</TableCell>
                    <TableCell sx={{ fontSize: 12 }}>
                      {model.classes.length ? model.classes.join(", ") : "—"}
                    </TableCell>
                    <TableCell sx={{ fontSize: 12 }}>{model.licence}</TableCell>
                    <TableCell
                      sx={{
                        fontSize: 11,
                        fontFamily: '"IBM Plex Mono", ui-monospace, monospace',
                        color: "text.secondary",
                        maxWidth: 280,
                        overflow: "hidden",
                        textOverflow: "ellipsis",
                        whiteSpace: "nowrap",
                      }}
                      title={model.model_path ?? model.model_name ?? ""}
                    >
                      {model.model_path ?? model.model_name ?? "not resolved"}
                    </TableCell>
                  </TableRow>
                </TableBody>
              </Table>

              <Typography sx={{ fontSize: 12, color: "text.secondary", mt: 2 }}>
                {model.provenance}
              </Typography>
              <Typography sx={{ fontSize: 12, color: "text.secondary", mt: 0.5 }}>
                <strong>Limitations:</strong> {model.limitations}
              </Typography>

              {model.last_error && (
                <Alert severity="error" sx={{ mt: 2, fontSize: 12 }}>
                  {model.last_error}
                </Alert>
              )}
            </SectionCard>
          ))}
        </Stack>
      )}

      <Typography sx={{ fontSize: 11.5, color: "text.secondary", mt: 3 }}>
        Thresholds are configured through environment settings and per-camera sensitivity,
        not editable from the browser. Change them in the backend configuration and restart
        the perception loop.
      </Typography>
    </Box>
  );
}

export default DetectionConfig;
