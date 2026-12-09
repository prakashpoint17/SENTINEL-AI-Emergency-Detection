import { useState } from "react";
import {
  Alert,
  Box,
  Button,
  Stack,
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableRow,
  Typography,
} from "@mui/material";
import RefreshRoundedIcon from "@mui/icons-material/RefreshRounded";
import SendRoundedIcon from "@mui/icons-material/SendRounded";
import { api, describeError } from "../api/client";
import { useNotificationConfig, useNotificationLogs } from "../api/useSystem";
import { useAuth } from "../auth/AuthContext";
import { can } from "../auth/capabilities";
import Breadcrumbs from "../components/Breadcrumbs";
import {
  Badge,
  EmptyState,
  ErrorState,
  LoadingState,
  PageHeader,
  SectionCard,
} from "../components/ui";
import { relative, stamp, titleCase } from "../lib/format";

interface NotificationTestResult {
  results: Record<string, boolean>;
  detail: string;
}

export function NotificationSettings() {
  const { user } = useAuth();
  const { config, loading, error, reload } = useNotificationConfig();
  const { logs, loading: logsLoading, error: logsError, reload: reloadLogs } = useNotificationLogs(100, 15_000);
  const [busy, setBusy] = useState<string | null>(null);
  const [testResult, setTestResult] = useState<NotificationTestResult | null>(null);
  const [testError, setTestError] = useState<string | null>(null);

  const canWrite = can(user?.role, "admin:write");

  async function test(channel: string) {
    setBusy(channel);
    setTestError(null);
    setTestResult(null);
    try {
      const result = await api.post<NotificationTestResult>("/notifications/test", { channel });
      setTestResult(result);
      await reloadLogs();
    } catch (caught) {
      setTestError(describeError(caught));
    } finally {
      setBusy(null);
    }
  }

  return (
    <Box>
      <Breadcrumbs />
      <PageHeader
        title="Notification settings"
        description="Effective outbound channels, severity routing and delivery history. Channel credentials are environment configuration."
        actions={
          <>
            <Button
              size="small"
              variant="outlined"
              startIcon={<RefreshRoundedIcon />}
              onClick={() => {
                void reload();
                void reloadLogs();
              }}
            >
              Refresh
            </Button>
            {canWrite && (
              <Button
                size="small"
                variant="contained"
                startIcon={<SendRoundedIcon />}
                disabled={busy !== null}
                onClick={() => void test("all")}
              >
                {busy === "all" ? "Testing…" : "Test all channels"}
              </Button>
            )}
          </>
        }
      />

      {testResult && (
        <Alert severity={Object.values(testResult.results).some(Boolean) ? "success" : "warning"} sx={{ mb: 2, fontSize: 12.5 }}>
          {testResult.detail}
          {Object.keys(testResult.results).length > 0 && (
            <Box component="span" sx={{ display: "block", mt: 0.5 }}>
              {Object.entries(testResult.results)
                .map(([channel, ok]) => `${channel}: ${ok ? "accepted" : "failed"}`)
                .join(" · ")}
            </Box>
          )}
        </Alert>
      )}
      {testError && (
        <Box sx={{ mb: 2 }}>
          <ErrorState message={testError} />
        </Box>
      )}
      {error && (
        <Box sx={{ mb: 2 }}>
          <ErrorState message={error} onRetry={() => void reload()} />
        </Box>
      )}

      {loading && !config && <LoadingState label="Loading notification configuration…" />}

      {config && (
        <>
          <Box
            sx={{
              display: "grid",
              gridTemplateColumns: { xs: "1fr", lg: "1.3fr 1fr" },
              gap: 3,
              mb: 3,
            }}
          >
            <SectionCard
              title="Outbound channels"
              subtitle="Configured state is read from the server environment"
              noPadding
            >
              <Table size="small">
                <TableHead>
                  <TableRow>
                    <TableCell>Channel</TableCell>
                    <TableCell>State</TableCell>
                    <TableCell>Detail</TableCell>
                    <TableCell align="right">Test</TableCell>
                  </TableRow>
                </TableHead>
                <TableBody>
                  {config.channels.map((channel) => (
                    <TableRow key={channel.name}>
                      <TableCell>
                        <Typography sx={{ fontSize: 12.5, fontWeight: 600 }}>
                          {titleCase(channel.name)}
                        </Typography>
                      </TableCell>
                      <TableCell>
                        <Badge tone={channel.configured ? "success" : "neutral"} dot>
                          {channel.configured ? "configured" : "not configured"}
                        </Badge>
                      </TableCell>
                      <TableCell>
                        <Typography sx={{ fontSize: 11.5, color: "text.secondary" }}>
                          {channel.detail}
                        </Typography>
                      </TableCell>
                      <TableCell align="right">
                        <Button
                          size="small"
                          onClick={() => void test(channel.name)}
                          disabled={!canWrite || busy !== null}
                        >
                          {busy === channel.name ? "Sending…" : "Send test"}
                        </Button>
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
              {!canWrite && (
                <Typography sx={{ px: 2, py: 1.25, fontSize: 11.5, color: "text.secondary" }}>
                  Your role can inspect channel state but not send test messages.
                </Typography>
              )}
            </SectionCard>

            <Stack spacing={3}>
              <SectionCard title="Severity routing" subtitle="Which channels receive each severity">
                <Stack spacing={1}>
                  {Object.entries(config.severity_routing).map(([severity, channels]) => (
                    <Stack key={severity} direction="row" spacing={1} alignItems="center">
                      <Badge tone={severity === "critical" ? "critical" : severity === "warning" ? "warning" : "neutral"}>
                        {titleCase(severity)}
                      </Badge>
                      <Typography sx={{ fontSize: 12, color: "text.secondary" }}>
                        → {channels.length ? channels.join(", ") : "no channels"}
                      </Typography>
                    </Stack>
                  ))}
                </Stack>
                <Typography sx={{ fontSize: 11, color: "text.secondary", mt: 1.5 }}>
                  Routing applies to incident alerts. Failed deliveries are recorded and shown on the
                  incident page.
                </Typography>
              </SectionCard>

              <SectionCard title="Delivery policy" subtitle="Effective retry and retention values">
                <Stack direction="row" justifyContent="space-between" sx={{ py: 0.5 }}>
                  <Typography sx={{ fontSize: 12, color: "text.secondary" }}>Retry attempts</Typography>
                  <Typography sx={{ fontFamily: '"IBM Plex Mono", monospace', fontSize: 12, fontWeight: 600 }}>
                    {config.retry_attempts}
                  </Typography>
                </Stack>
                <Stack direction="row" justifyContent="space-between" sx={{ py: 0.5 }}>
                  <Typography sx={{ fontSize: 12, color: "text.secondary" }}>
                    Delivery log retention
                  </Typography>
                  <Typography sx={{ fontFamily: '"IBM Plex Mono", monospace', fontSize: 12, fontWeight: 600 }}>
                    {config.delivery_log_retention_days} day(s)
                  </Typography>
                </Stack>
                <Alert severity="info" sx={{ mt: 1.5, fontSize: 11.5 }}>
                  Credentials and channel switches live in environment variables. This console does
                  not pretend to edit them; restart the API after changing them.
                </Alert>
              </SectionCard>
            </Stack>
          </Box>

          <SectionCard
            title="Recent deliveries"
            subtitle="Newest attempts across all channels, including manual tests"
            noPadding
          >
            {logsError && (
              <Box sx={{ p: 2 }}>
                <ErrorState message={logsError} onRetry={() => void reloadLogs()} />
              </Box>
            )}
            {logsLoading && logs.length === 0 ? (
              <LoadingState label="Loading delivery log…" />
            ) : logs.length === 0 ? (
              <EmptyState
                title="No delivery attempts"
                description="No incident alert or manual test has been logged yet. Configure at least one channel to exercise delivery."
              />
            ) : (
              <Box sx={{ overflowX: "auto" }}>
                <Table size="small" sx={{ minWidth: 720 }}>
                  <TableHead>
                    <TableRow>
                      <TableCell>When</TableCell>
                      <TableCell>Channel</TableCell>
                      <TableCell>Result</TableCell>
                      <TableCell>Detail</TableCell>
                    </TableRow>
                  </TableHead>
                  <TableBody>
                    {logs.map((row, index) => (
                      <TableRow key={`${row.channel}-${row.created_at}-${index}`}>
                        <TableCell>
                          <Typography sx={{ fontSize: 11.5 }}>{stamp(row.created_at)}</Typography>
                          <Typography sx={{ fontSize: 10.5, color: "text.secondary" }}>
                            {relative(row.created_at)}
                          </Typography>
                        </TableCell>
                        <TableCell>
                          <Typography sx={{ fontSize: 12, fontWeight: 600 }}>{row.channel}</Typography>
                        </TableCell>
                        <TableCell>
                          <Badge tone={row.success ? "success" : "critical"} dot>
                            {row.success ? "delivered" : "failed"}
                          </Badge>
                        </TableCell>
                        <TableCell>
                          <Typography sx={{ fontSize: 11.5, color: "text.secondary" }}>
                            {row.detail ?? "—"}
                          </Typography>
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </Box>
            )}
          </SectionCard>
        </>
      )}
    </Box>
  );
}
