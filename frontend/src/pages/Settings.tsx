import { Box, Button, Chip, Stack, Typography } from "@mui/material";
import TuneRoundedIcon from "@mui/icons-material/TuneRounded";
import MemoryOutlinedIcon from "@mui/icons-material/MemoryOutlined";
import NotificationsActiveOutlinedIcon from "@mui/icons-material/NotificationsActiveOutlined";
import MonitorHeartOutlinedIcon from "@mui/icons-material/MonitorHeartOutlined";
import ManageAccountsOutlinedIcon from "@mui/icons-material/ManageAccountsOutlined";
import HistoryOutlinedIcon from "@mui/icons-material/HistoryOutlined";
import { Link as RouterLink } from "react-router-dom";
import { useHealth } from "../api/useHealth";
import { useModels, useNotificationConfig } from "../api/useSystem";
import Breadcrumbs from "../components/Breadcrumbs";
import {
  Badge,
  ErrorState,
  LoadingState,
  PageHeader,
  SectionCard,
} from "../components/ui";
import { eventLabel, titleCase } from "../lib/format";
import { tokens } from "../theme";

const SHORTCUTS = [
  {
    to: "/admin/users",
    icon: ManageAccountsOutlinedIcon,
    title: "Users & roles",
    copy: "Create accounts, change roles, deactivate access.",
  },
  {
    to: "/admin/notifications",
    icon: NotificationsActiveOutlinedIcon,
    title: "Notifications",
    copy: "Inspect channel state and send delivery tests.",
  },
  {
    to: "/admin/health",
    icon: MonitorHeartOutlinedIcon,
    title: "System health",
    copy: "CPU, memory, disk, ingestion and perception telemetry.",
  },
  {
    to: "/admin/audit",
    icon: HistoryOutlinedIcon,
    title: "Audit logs",
    copy: "Search the append-only operational audit trail.",
  },
  {
    to: "/models",
    icon: MemoryOutlinedIcon,
    title: "Model registry",
    copy: "Checkpoints, provenance, thresholds and runtime state.",
  },
];

export function Settings() {
  const { health, online } = useHealth(30_000);
  const { models, loading: modelsLoading, error: modelsError, reload: reloadModels } = useModels(30_000);
  const { config, loading: configLoading, error: configError, reload: reloadConfig } =
    useNotificationConfig();

  return (
    <Box>
      <Breadcrumbs />
      <PageHeader
        title="Settings"
        description="Effective runtime configuration. Detection, credentials and infrastructure are managed through environment variables, not editable switches."
        meta={
          <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap>
            <Badge tone={online ? "success" : online === false ? "critical" : "neutral"} dot>
              {online === null ? "checking" : online ? "API online" : "API offline"}
            </Badge>
            {health && <Badge tone="neutral">v{health.version}</Badge>}
            {health && <Badge tone="neutral">{health.environment}</Badge>}
          </Stack>
        }
        actions={
          <Button
            size="small"
            variant="outlined"
            startIcon={<TuneRoundedIcon />}
            onClick={() => {
              void reloadModels();
              void reloadConfig();
            }}
          >
            Reload configuration
          </Button>
        }
      />

      <Box
        sx={{
          display: "grid",
          gridTemplateColumns: { xs: "1fr", md: "repeat(2, 1fr)", xl: "repeat(3, 1fr)" },
          gap: 2,
          mb: 3,
        }}
      >
        {SHORTCUTS.map(({ to, icon: Icon, title, copy }) => (
          <SectionCard key={to}>
            <Stack direction="row" spacing={1.5} alignItems="flex-start">
              <Box
                sx={{
                  width: 36,
                  height: 36,
                  flex: "0 0 36px",
                  borderRadius: 1.5,
                  bgcolor: "#F1F5F9",
                  color: tokens.ink,
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                }}
              >
                <Icon fontSize="small" />
              </Box>
              <Box sx={{ minWidth: 0, flex: 1 }}>
                <Typography sx={{ fontSize: 13, fontWeight: 700 }}>{title}</Typography>
                <Typography sx={{ fontSize: 11.5, color: "text.secondary", mt: 0.25 }}>
                  {copy}
                </Typography>
                <Button
                  size="small"
                  component={RouterLink}
                  to={to}
                  sx={{ mt: 0.75, minHeight: 0, px: 0, fontSize: 11.5 }}
                >
                  Open
                </Button>
              </Box>
            </Stack>
          </SectionCard>
        ))}
      </Box>

      {(modelsError || configError) && (
        <Box sx={{ mb: 2 }}>
          <ErrorState message={modelsError || configError || "Configuration request failed"} />
        </Box>
      )}

      <Box sx={{ display: "grid", gridTemplateColumns: { xs: "1fr", xl: "1.6fr 1fr" }, gap: 3 }}>
        <SectionCard
          title="Detection thresholds"
          subtitle="Read-only view of the values the perception loop is using"
        >
          {modelsLoading && !models ? (
            <LoadingState label="Reading detector configuration…" />
          ) : (
            <Stack spacing={2}>
              {(models?.models ?? []).map((model) => (
                <Box key={model.module_key}>
                  <Stack direction="row" spacing={1} alignItems="center" sx={{ mb: 0.75 }}>
                    <Typography sx={{ fontSize: 12.5, fontWeight: 700 }}>{model.display_name}</Typography>
                    <Badge tone={model.loaded ? "success" : "neutral"} dot>
                      {model.loaded ? "loaded" : "not loaded"}
                    </Badge>
                  </Stack>
                  <Typography sx={{ fontSize: 11, color: "text.secondary", mb: 0.75 }}>
                    {eventLabel(model.event_types[0] ?? model.module_key)} · {model.architecture} ·{" "}
                    {model.licence}
                  </Typography>
                  <Stack direction="row" spacing={0.75} flexWrap="wrap" useFlexGap>
                    {Object.entries(model.thresholds).length === 0 && (
                      <Typography sx={{ fontSize: 11, color: "text.secondary" }}>
                        No thresholds reported.
                      </Typography>
                    )}
                    {Object.entries(model.thresholds).map(([key, value]) => (
                      <Chip
                        key={key}
                        size="small"
                        label={`${key.replace(/_/g, " ")} ${value}`}
                        sx={{ height: 22, fontSize: 10.5 }}
                      />
                    ))}
                  </Stack>
                </Box>
              ))}
              {models && models.models.length === 0 && (
                <Typography sx={{ fontSize: 12, color: "text.secondary" }}>
                  No detection modules are registered.
                </Typography>
              )}
            </Stack>
          )}
          <Typography sx={{ fontSize: 11, color: "text.secondary", mt: 2 }}>
            Thresholds are loaded from the backend environment. Changing them requires an API restart;
            this page deliberately exposes no editable control that would not take effect.
          </Typography>
        </SectionCard>

        <Stack spacing={3}>
          <SectionCard title="Runtime" subtitle="Values reported by /health">
            {[
              ["Version", health?.version ?? "—"],
              ["Environment", health?.environment ?? "—"],
              ["Database", health?.database ? "connected" : "unreachable"],
              [
                "Ingestion",
                health?.ingestion ? `${health.ingestion.live}/${health.ingestion.workers} live` : "—",
              ],
              [
                "Detection",
                health?.detection
                  ? `${health.detection.enabled ? "enabled" : "disabled"} · ${
                      health.detection.running ? "running" : "stopped"
                    }`
                  : "—",
              ],
            ].map(([label, value]) => (
              <Stack key={label} direction="row" justifyContent="space-between" sx={{ py: 0.6 }}>
                <Typography sx={{ fontSize: 12, color: "text.secondary" }}>{label}</Typography>
                <Typography sx={{ fontSize: 12, fontWeight: 600, textTransform: "capitalize" }}>
                  {value}
                </Typography>
              </Stack>
            ))}
          </SectionCard>

          <SectionCard title="Notification routing" subtitle="Effective channel state">
            {configLoading && !config ? (
              <LoadingState label="Loading routing…" />
            ) : config ? (
              <Stack spacing={1}>
                {config.channels.map((channel) => (
                  <Stack key={channel.name} direction="row" justifyContent="space-between" alignItems="center">
                    <Typography sx={{ fontSize: 12 }}>{titleCase(channel.name)}</Typography>
                    <Badge tone={channel.configured ? "success" : "neutral"} dot>
                      {channel.configured ? "configured" : "off"}
                    </Badge>
                  </Stack>
                ))}
                <Typography sx={{ fontSize: 11, color: "text.secondary", pt: 1 }}>
                  Retry attempts {config.retry_attempts} · log retention{" "}
                  {config.delivery_log_retention_days} day(s). Manage delivery tests in Notification
                  settings.
                </Typography>
              </Stack>
            ) : (
              <Typography sx={{ fontSize: 12, color: "text.secondary" }}>
                Notification configuration is unavailable.
              </Typography>
            )}
          </SectionCard>

          <SectionCard title="Security posture" subtitle="Fixed by the server">
            <Stack spacing={1}>
              <Typography sx={{ fontSize: 11.5, color: "text.secondary" }}>
                • Role capabilities are enforced on every API route.
              </Typography>
              <Typography sx={{ fontSize: 11.5, color: "text.secondary" }}>
                • Camera stream credentials are encrypted at rest and masked in responses.
              </Typography>
              <Typography sx={{ fontSize: 11.5, color: "text.secondary" }}>
                • Evidence snapshots require an authenticated request; they are not public URLs.
              </Typography>
              <Typography sx={{ fontSize: 11.5, color: "text.secondary" }}>
                • Rendered by SENTINEL AI from live API data. No demo KPI values are hardcoded on this
                page.
              </Typography>
            </Stack>
          </SectionCard>
        </Stack>
      </Box>
    </Box>
  );
}
