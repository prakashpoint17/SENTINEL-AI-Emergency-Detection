import { Alert, Box, Button, Chip, Stack, Typography } from "@mui/material";
import RefreshRoundedIcon from "@mui/icons-material/RefreshRounded";
import MemoryOutlinedIcon from "@mui/icons-material/MemoryOutlined";
import { useModels } from "../api/useSystem";
import {
  Badge,
  EmptyState,
  ErrorState,
  LoadingState,
  PageHeader,
  SectionCard,
} from "../components/ui";
import { eventLabel, titleCase } from "../lib/format";
import { tokens } from "../theme";
import Breadcrumbs from "../components/Breadcrumbs";

function ThresholdChips({ thresholds }: { thresholds: Record<string, number> }) {
  const entries = Object.entries(thresholds);
  if (entries.length === 0) {
    return (
      <Typography sx={{ fontSize: 11.5, color: "text.secondary" }}>
        No threshold values reported by the runtime.
      </Typography>
    );
  }
  return (
    <Stack direction="row" spacing={0.75} flexWrap="wrap" useFlexGap>
      {entries.map(([key, value]) => (
        <Chip
          key={key}
          size="small"
          label={`${key.replace(/_/g, " ")} ${value}`}
          sx={{ fontSize: 10.5, height: 22 }}
        />
      ))}
    </Stack>
  );
}

export function AIModelManagement() {
  const { models, loading, error, reload } = useModels(20_000);

  return (
    <Box>
      <Breadcrumbs />
      <PageHeader
        title="AI model registry"
        description="Which checkpoints the perception loop loads, where they came from, and how they behave at runtime."
        meta={
          models ? (
            <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap>
              <Badge tone={models.enabled ? "success" : "warning"} dot>
                detection {models.enabled ? "enabled" : "disabled"}
              </Badge>
              <Badge tone={models.running ? "success" : "neutral"} dot>
                loop {models.running ? "running" : "stopped"}
              </Badge>
              <Badge tone="neutral">{models.models.length} registered modules</Badge>
            </Stack>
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

      {models && (
        <Box sx={{ mb: 3 }}>
          <Alert severity="info" sx={{ fontSize: 12.5 }}>
            {models.evaluation_note} Provenance describes where a checkpoint came from; it is not an
            accuracy measurement for this deployment.
          </Alert>
        </Box>
      )}

      {error && (
        <Box sx={{ mb: 2 }}>
          <ErrorState message={error} onRetry={() => void reload()} />
        </Box>
      )}
      {loading && !models && <LoadingState label="Reading model registry…" />}

      {models && models.models.length === 0 && (
        <EmptyState
          title="No detection modules registered"
          description="The perception loop reports no model catalogue. Check the backend configuration."
        />
      )}

      <Box
        sx={{
          display: "grid",
          gridTemplateColumns: { xs: "1fr", xl: "1fr 1fr" },
          gap: 2.5,
        }}
      >
        {(models?.models ?? []).map((model) => {
          const statusTone = model.last_error
            ? "critical"
            : model.loaded
              ? "success"
              : model.model_present
                ? "warning"
                : "neutral";
          return (
            <SectionCard key={model.module_key} sx={{ height: "100%" }}>
              <Stack direction="row" spacing={1.5} alignItems="flex-start" sx={{ mb: 1.5 }}>
                <Box
                  sx={{
                    width: 38,
                    height: 38,
                    flex: "0 0 38px",
                    borderRadius: 1.5,
                    bgcolor: "#F1F5F9",
                    color: tokens.ink,
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "center",
                  }}
                >
                  <MemoryOutlinedIcon fontSize="small" />
                </Box>
                <Box sx={{ minWidth: 0, flex: 1 }}>
                  <Typography sx={{ fontSize: 14, fontWeight: 700 }}>{model.display_name}</Typography>
                  <Typography
                    sx={{
                      fontFamily: '"IBM Plex Mono", monospace',
                      fontSize: 10.5,
                      color: "text.secondary",
                    }}
                  >
                    {model.module_key} · {model.architecture}
                  </Typography>
                </Box>
                <Badge tone={statusTone} dot>
                  {model.last_error ? "error" : model.loaded ? "loaded" : model.model_present ? "present" : "missing"}
                </Badge>
              </Stack>

              <Box sx={{ display: "grid", gridTemplateColumns: "112px 1fr", gap: 1, mb: 1.5 }}>
                {[
                  ["Model name", model.model_name ?? "—"],
                  ["Version", model.model_version ?? "—"],
                  ["Device", model.device ?? "—"],
                  ["Input size", model.imgsz ? `${model.imgsz} px` : "—"],
                  ["Weights", model.model_path ?? (model.model_present ? "present" : "not found")],
                  ["Licence", model.licence],
                  ["Source", model.source],
                  ["Event types", model.event_types.map(eventLabel).join(", ")],
                ].map(([label, value]) => (
                  <Box key={label} sx={{ display: "contents" }}>
                    <Typography sx={{ fontSize: 11, color: "text.secondary" }}>{label}</Typography>
                    <Typography
                      sx={{
                        fontSize: 11.5,
                        wordBreak: "break-word",
                        fontFamily:
                          label === "Weights" || label === "Source"
                            ? '"IBM Plex Mono", monospace'
                            : undefined,
                      }}
                    >
                      {value}
                    </Typography>
                  </Box>
                ))}
              </Box>

              <Typography sx={{ fontSize: 11, fontWeight: 700, color: "text.secondary", mb: 0.25 }}>
                PROVENANCE
              </Typography>
              <Typography sx={{ fontSize: 12, mb: 1.25, lineHeight: 1.55 }}>{model.provenance}</Typography>

              <Typography sx={{ fontSize: 11, fontWeight: 700, color: "text.secondary", mb: 0.25 }}>
                LIMITATIONS
              </Typography>
              <Typography sx={{ fontSize: 12, mb: 1.25, lineHeight: 1.55, color: "text.primary" }}>
                {model.limitations}
              </Typography>

              <Typography sx={{ fontSize: 11, fontWeight: 700, color: "text.secondary", mb: 0.5 }}>
                THRESHOLDS
              </Typography>
              <Box sx={{ mb: 1.25 }}>
                <ThresholdChips thresholds={model.thresholds} />
              </Box>

              {(model.num_frames ||
                model.min_interval_seconds ||
                model.classify_interval_seconds ||
                model.hold_seconds) && (
                <Stack direction="row" spacing={0.75} flexWrap="wrap" useFlexGap sx={{ mb: 1.25 }}>
                  {model.num_frames ? (
                    <Chip size="small" label={`${model.num_frames} frames / clip`} sx={{ height: 22, fontSize: 10.5 }} />
                  ) : null}
                  {model.min_interval_seconds !== undefined ? (
                    <Chip size="small" label={`every ${model.min_interval_seconds}s`} sx={{ height: 22, fontSize: 10.5 }} />
                  ) : null}
                  {model.classify_interval_seconds !== undefined ? (
                    <Chip
                      size="small"
                      label={`classify ${model.classify_interval_seconds}s`}
                      sx={{ height: 22, fontSize: 10.5 }}
                    />
                  ) : null}
                  {model.hold_seconds !== undefined ? (
                    <Chip size="small" label={`hold ${model.hold_seconds}s`} sx={{ height: 22, fontSize: 10.5 }} />
                  ) : null}
                </Stack>
              )}

              <Box
                sx={{
                  display: "grid",
                  gridTemplateColumns: "repeat(3, 1fr)",
                  gap: 1,
                  pt: 1.25,
                  borderTop: "1px solid",
                  borderColor: "divider",
                }}
              >
                <Box>
                  <Typography sx={{ fontSize: 10, color: "text.secondary", textTransform: "uppercase", letterSpacing: "0.04em" }}>
                    Inferences
                  </Typography>
                  <Typography sx={{ fontFamily: '"IBM Plex Mono", monospace', fontSize: 14, fontWeight: 600 }}>
                    {model.inferences.toLocaleString("en-GB")}
                  </Typography>
                </Box>
                <Box>
                  <Typography sx={{ fontSize: 10, color: "text.secondary", textTransform: "uppercase", letterSpacing: "0.04em" }}>
                    Last latency
                  </Typography>
                  <Typography sx={{ fontFamily: '"IBM Plex Mono", monospace', fontSize: 14, fontWeight: 600 }}>
                    {model.last_latency_ms !== null ? `${model.last_latency_ms.toFixed(0)} ms` : "—"}
                  </Typography>
                </Box>
                <Box>
                  <Typography sx={{ fontSize: 10, color: "text.secondary", textTransform: "uppercase", letterSpacing: "0.04em" }}>
                    Local eval
                  </Typography>
                  <Typography sx={{ fontSize: 12, fontWeight: 600, color: model.evaluated_on_platform ? "success.main" : "warning.main" }}>
                    {model.evaluated_on_platform ? "evaluated" : "not evaluated"}
                  </Typography>
                </Box>
              </Box>

              {model.last_error && (
                <Typography sx={{ fontSize: 11.5, color: "error.main", mt: 1 }} role="alert">
                  Runtime error: {model.last_error}
                </Typography>
              )}
              <Typography sx={{ fontSize: 10.5, color: "text.secondary", mt: 1 }}>
                Runtime snapshot from the perception thread. It is a health signal, not a performance
                benchmark.
              </Typography>
            </SectionCard>
          );
        })}
      </Box>

      {models && (
        <Typography sx={{ fontSize: 11, color: "text.secondary", mt: 2 }}>
          Model weights are loaded from the existing local checkpoints; this page never downloads or
          retrains a model. Thresholds are read-only here and are set in the backend configuration.
          Community checkpoints carry their own licences, including non-commercial terms for the fall
          detector — check before production use.
        </Typography>
      )}

      {models && models.models.length > 0 && (
        <Box sx={{ mt: 1 }}>
          <Typography sx={{ fontSize: 10.5, color: "text.secondary" }}>
            Catalogue polled every 20 seconds · modules:{" "}
            {models.models.map((model) => titleCase(model.module_key)).join(", ")}
          </Typography>
        </Box>
      )}
    </Box>
  );
}
