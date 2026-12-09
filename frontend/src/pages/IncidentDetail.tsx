import { useEffect, useMemo, useState } from "react";
import {
  Alert,
  Box,
  Button,
  Checkbox,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  FormControlLabel,
  MenuItem,
  Stack,
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableRow,
  TextField,
  Typography,
} from "@mui/material";
import ArrowBackRoundedIcon from "@mui/icons-material/ArrowBackRounded";
import RefreshRoundedIcon from "@mui/icons-material/RefreshRounded";
import AssignmentIndOutlinedIcon from "@mui/icons-material/AssignmentIndOutlined";
import { Link as RouterLink, useNavigate, useParams } from "react-router-dom";
import { api, describeError, getBlob } from "../api/client";
import { useIncidentDetail } from "../api/useIncidents";
import { useResponders } from "../api/useAdmin";
import { useAuth } from "../auth/AuthContext";
import { can } from "../auth/capabilities";
import Breadcrumbs from "../components/Breadcrumbs";
import { useToast } from "../components/ToastProvider";
import {
  ErrorState,
  LoadingState,
  PageHeader,
  SectionCard,
  SeverityBadge,
  StatCard,
  StatusBadge,
} from "../components/ui";
import { eventLabel, relative, stamp } from "../lib/format";

type DialogKind = "assign" | "escalate" | "resolve" | null;

export function IncidentDetailPage() {
  const { incidentId } = useParams();
  const navigate = useNavigate();
  const { user } = useAuth();
  const { showToast } = useToast();
  const { detail, loading, error, reload } = useIncidentDetail(incidentId ?? null);
  const { responders } = useResponders(true, 0);

  const [snapshotUrl, setSnapshotUrl] = useState<string | null>(null);
  const [snapshotError, setSnapshotError] = useState<string | null>(null);
  const [clipUrl, setClipUrl] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [dialog, setDialog] = useState<DialogKind>(null);
  const [assignee, setAssignee] = useState("");
  const [reason, setReason] = useState("");
  const [note, setNote] = useState("");
  const [falseAlarm, setFalseAlarm] = useState(false);

  const snapshotPath = detail?.snapshot_url ?? null;
  const clipPath = detail?.clip_url ?? null;

  useEffect(() => {
    let url: string | null = null;
    let cancelled = false;
    if (!clipPath) {
      setClipUrl(null);
      return;
    }
    getBlob(clipPath)
      .then((blob) => {
        if (cancelled) return;
        url = URL.createObjectURL(blob);
        setClipUrl(url);
      })
      .catch(() => {
        if (!cancelled) setClipUrl(null);
      });
    return () => {
      cancelled = true;
      if (url) URL.revokeObjectURL(url);
    };
  }, [clipPath]);

  useEffect(() => {
    let url: string | null = null;
    let cancelled = false;
    setSnapshotError(null);

    if (!snapshotPath) {
      setSnapshotUrl(null);
      return;
    }

    getBlob(snapshotPath)
      .then((blob) => {
        if (cancelled) return;
        url = URL.createObjectURL(blob);
        setSnapshotUrl(url);
      })
      .catch((caught) => {
        if (!cancelled) setSnapshotError(describeError(caught));
      });

    return () => {
      cancelled = true;
      if (url) URL.revokeObjectURL(url);
    };
  }, [snapshotPath]);

  const responderOptions = useMemo(
    () => (responders?.items ?? []).filter((responder) => responder.is_active),
    [responders],
  );

  async function act(
    path: string,
    body: unknown | undefined,
    success: string,
    tone: "success" | "warning" | "info" = "success",
  ) {
    if (!incidentId) return;
    setBusy(true);
    try {
      await api.post(path, body);
      showToast({ title: success, severity: tone });
      setDialog(null);
      setReason("");
      setNote("");
      setFalseAlarm(false);
      await reload();
    } catch (caught) {
      showToast({ title: "Action failed", description: describeError(caught), severity: "critical" });
    } finally {
      setBusy(false);
    }
  }

  if (loading && !detail) return <LoadingState label="Loading incident…" />;
  if (error && !detail) return <ErrorState message={error} onRetry={() => void reload()} />;
  if (!detail) {
    return (
      <ErrorState
        message="This incident does not exist, or your account cannot see it."
        onRetry={() => navigate("/incidents")}
      />
    );
  }

  const base = `/incidents/${detail.id}`;
  const resolved = detail.status === "resolved";
  const canAck = !resolved && detail.status === "open" && can(user?.role, "incident:ack");
  const canAssign = !resolved && can(user?.role, "incident:assign");
  const canEscalate = !resolved && can(user?.role, "incident:escalate");
  const canResolve = !resolved && can(user?.role, "incident:resolve");

  return (
    <Box>
      <Breadcrumbs />
      <PageHeader
        title={`${eventLabel(detail.event_type)} · #${detail.id.slice(0, 8)}`}
        description={`${detail.camera_name || "Unknown camera"} · detected ${stamp(
          detail.first_seen_at,
        )}`}
        meta={
          <Stack direction="row" spacing={1} alignItems="center" flexWrap="wrap" useFlexGap>
            <SeverityBadge severity={detail.severity} />
            <StatusBadge status={detail.status} />
            <Typography sx={{ fontSize: 11.5, color: "text.secondary" }}>
              {Math.round(detail.confidence * 100)}% confidence · {detail.detection_count} verified
              detections · {detail.model_name} {detail.model_version}
            </Typography>
          </Stack>
        }
        actions={
          <>
            <Button
              size="small"
              startIcon={<ArrowBackRoundedIcon />}
              onClick={() => navigate("/incidents")}
            >
              Incidents
            </Button>
            <Button size="small" startIcon={<RefreshRoundedIcon />} onClick={() => void reload()}>
              Refresh
            </Button>
          </>
        }
      />

      <Box
        sx={{
          display: "grid",
          gridTemplateColumns: { xs: "1fr", lg: "1.5fr 1fr" },
          gap: 3,
          mb: 3,
          alignItems: "start",
        }}
      >
        <SectionCard
          title="Evidence snapshot"
          subtitle="Frame captured when the detection was verified"
        >
          {snapshotUrl ? (
            <Box
              component="img"
              src={snapshotUrl}
              alt={`Evidence snapshot for ${eventLabel(detail.event_type)} on ${
                detail.camera_name || "camera"
              }`}
              sx={{
                width: "100%",
                display: "block",
                borderRadius: 1,
                border: "1px solid",
                borderColor: "divider",
                bgcolor: "#000",
              }}
            />
          ) : (
            <Box
              sx={{
                height: 260,
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                borderRadius: 1,
                border: "1px dashed",
                borderColor: "divider",
                color: "text.secondary",
                fontSize: 12.5,
                textAlign: "center",
                px: 2,
              }}
            >
              {snapshotError
                ? `Snapshot unavailable: ${snapshotError}`
                : snapshotPath
                  ? "Loading snapshot…"
                  : "No snapshot was stored for this incident."}
            </Box>
          )}
          {clipUrl && (
            <Box sx={{ mt: 2 }}>
              <Typography sx={{ fontSize: 12, fontWeight: 600, mb: 0.75, color: "text.secondary" }}>
                Evidence video clip (rolling buffer)
              </Typography>
              <Box
                component="video"
                src={clipUrl}
                controls
                playsInline
                sx={{
                  width: "100%",
                  display: "block",
                  borderRadius: 1,
                  border: "1px solid",
                  borderColor: "divider",
                  bgcolor: "#000",
                }}
              />
            </Box>
          )}
          <Stack direction="row" spacing={1} sx={{ mt: 1.5 }} flexWrap="wrap" useFlexGap>
            <Button
              size="small"
              component={RouterLink}
              to={`/camera/${detail.camera_id ?? ""}`}
              disabled={!detail.camera_id}
            >
              Open camera
            </Button>
            <Button
              size="small"
              component={RouterLink}
              to={`/monitoring?camera=${detail.camera_id ?? ""}`}
              disabled={!detail.camera_id}
            >
              Live monitoring
            </Button>
            {clipUrl && (
              <Button
                size="small"
                variant="outlined"
                component="a"
                href={clipUrl}
                download={`incident-${detail.id.slice(0, 8)}.mp4`}
              >
                Download clip
              </Button>
            )}
          </Stack>
        </SectionCard>

        <Stack spacing={2}>
          <Box sx={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 2 }}>
            <StatCard label="Status" value={detail.status.toUpperCase()} tone="info" />
            <StatCard label="Severity" value={detail.severity.toUpperCase()} tone="warning" />
            <StatCard
              label="First seen"
              value={relative(detail.first_seen_at)}
              hint={stamp(detail.first_seen_at)}
              tone="neutral"
            />
            <StatCard
              label="Last seen"
              value={relative(detail.last_seen_at)}
              hint={stamp(detail.last_seen_at)}
              tone="neutral"
            />
          </Box>

          <SectionCard title="Response actions" subtitle="Every action is written to the audit log">
            <Stack spacing={1.25}>
              <Button
                variant="contained"
                disabled={!canAck || busy}
                onClick={() => void act(`${base}/ack`, undefined, "Incident acknowledged")}
              >
                Acknowledge
              </Button>
              <Button
                variant="outlined"
                startIcon={<AssignmentIndOutlinedIcon />}
                disabled={!canAssign || busy}
                onClick={() => {
                  setAssignee(detail.assigned_to ?? "");
                  setDialog("assign");
                }}
              >
                {detail.assigned_to ? "Reassign" : "Assign responder"}
              </Button>
              <Button
                variant="outlined"
                color="warning"
                disabled={!canEscalate || busy}
                onClick={() => setDialog("escalate")}
              >
                Escalate
              </Button>
              <Button
                variant="outlined"
                color="error"
                disabled={!canResolve || busy}
                onClick={() => {
                  setNote("");
                  setFalseAlarm(false);
                  setDialog("resolve");
                }}
              >
                Resolve
              </Button>
              <Button
                variant="text"
                color="inherit"
                disabled={!canResolve || busy}
                onClick={() => {
                  if (!window.confirm("Mark this incident as a false alarm and close it?")) return;
                  void act(
                    `${base}/resolve`,
                    { false_alarm: true, note: "Marked as false alarm by operator" },
                    "Marked as false alarm",
                    "warning",
                  );
                }}
              >
                Mark false alarm
              </Button>
              {resolved && (
                <Alert severity="success" sx={{ fontSize: 12 }}>
                  Resolved {detail.resolved_at ? relative(detail.resolved_at) : ""} by{" "}
                  {detail.resolved_by ?? "unknown"}
                  {detail.resolution_note ? ` — ${detail.resolution_note}` : ""}
                  {detail.false_alarm ? " (marked false alarm)" : ""}
                </Alert>
              )}
              {!canAck && !canAssign && !canEscalate && !canResolve && !resolved && (
                <Alert severity="info" sx={{ fontSize: 12 }}>
                  Your role can read this incident but cannot change its state.
                </Alert>
              )}
            </Stack>
          </SectionCard>

          <SectionCard title="Assignment & escalation">
            <Stack spacing={0.75}>
              <Row label="Acknowledged" value={detail.acked_by ? `${detail.acked_by} · ${relative(detail.acked_at)}` : "—"} />
              <Row label="Assigned to" value={detail.assigned_to ?? "—"} />
              <Row label="Assigned at" value={detail.assigned_at ? stamp(detail.assigned_at) : "—"} />
              <Row label="Escalated at" value={detail.escalated_at ? stamp(detail.escalated_at) : "—"} />
              <Row label="Reason" value={detail.escalation_reason ?? "—"} />
            </Stack>
          </SectionCard>
        </Stack>
      </Box>

      <Box sx={{ display: "grid", gridTemplateColumns: { xs: "1fr", lg: "1fr 1fr" }, gap: 3 }}>
        <SectionCard title="State history" subtitle="Append-only transition trail" noPadding>
          {detail.history.length === 0 ? (
            <Box sx={{ p: 2, fontSize: 12.5, color: "text.secondary" }}>
              No transitions recorded yet.
            </Box>
          ) : (
            <Table size="small">
              <TableHead>
                <TableRow>
                  <TableCell>When</TableCell>
                  <TableCell>Transition</TableCell>
                  <TableCell>Actor</TableCell>
                  <TableCell>Reason</TableCell>
                </TableRow>
              </TableHead>
              <TableBody>
                {detail.history.map((row, index) => (
                  <TableRow key={`${row.created_at}-${index}`}>
                    <TableCell sx={{ fontSize: 11.5 }}>{stamp(row.created_at)}</TableCell>
                    <TableCell sx={{ fontSize: 11.5 }}>
                      {row.from_status} → {row.to_status}
                    </TableCell>
                    <TableCell sx={{ fontSize: 11.5 }}>{row.actor}</TableCell>
                    <TableCell sx={{ fontSize: 11.5 }}>{row.reason ?? "—"}</TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          )}
        </SectionCard>

        <SectionCard title="Notification deliveries" subtitle="Outbound alert attempts" noPadding>
          {detail.notifications.length === 0 ? (
            <Box sx={{ p: 2, fontSize: 12.5, color: "text.secondary" }}>
              No notification was attempted for this incident.
            </Box>
          ) : (
            <Table size="small">
              <TableHead>
                <TableRow>
                  <TableCell>When</TableCell>
                  <TableCell>Channel</TableCell>
                  <TableCell>Result</TableCell>
                  <TableCell>Detail</TableCell>
                </TableRow>
              </TableHead>
              <TableBody>
                {detail.notifications.map((row, index) => (
                  <TableRow key={`${row.created_at}-${index}`}>
                    <TableCell sx={{ fontSize: 11.5 }}>{stamp(row.created_at)}</TableCell>
                    <TableCell sx={{ fontSize: 11.5 }}>{row.channel}</TableCell>
                    <TableCell sx={{ fontSize: 11.5, color: row.success ? "success.main" : "error.main" }}>
                      {row.success ? "delivered" : "failed"}
                    </TableCell>
                    <TableCell sx={{ fontSize: 11.5 }}>{row.detail ?? "—"}</TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          )}
        </SectionCard>
      </Box>

      {/* Assign dialog */}
      <Dialog open={dialog === "assign"} onClose={() => setDialog(null)} maxWidth="xs" fullWidth>
        <DialogTitle sx={{ fontSize: 15 }}>Assign incident</DialogTitle>
        <DialogContent>
          <TextField
            select
            fullWidth
            size="small"
            label="Responder"
            value={assignee}
            onChange={(event) => setAssignee(event.target.value)}
            helperText="Leave empty to assign the incident to yourself."
            sx={{ mt: 1 }}
          >
            <MenuItem value="">Myself ({user?.email})</MenuItem>
            {responderOptions.map((responder) => (
              <MenuItem key={responder.email} value={responder.email}>
                {responder.full_name} · {responder.email}
              </MenuItem>
            ))}
          </TextField>
        </DialogContent>
        <DialogActions>
          <Button size="small" onClick={() => setDialog(null)}>
            Cancel
          </Button>
          <Button
            size="small"
            variant="contained"
            disabled={busy}
            onClick={() =>
              void act(`${base}/assign`, { assignee: assignee || null }, "Incident assigned", "info")
            }
          >
            Assign
          </Button>
        </DialogActions>
      </Dialog>

      {/* Escalate dialog */}
      <Dialog open={dialog === "escalate"} onClose={() => setDialog(null)} maxWidth="xs" fullWidth>
        <DialogTitle sx={{ fontSize: 15 }}>Escalate incident</DialogTitle>
        <DialogContent>
          <TextField
            fullWidth
            multiline
            minRows={3}
            size="small"
            label="Reason"
            value={reason}
            onChange={(event) => setReason(event.target.value)}
            helperText="Minimum 3 characters. Stored in the transition trail and audit log."
            sx={{ mt: 1 }}
          />
        </DialogContent>
        <DialogActions>
          <Button size="small" onClick={() => setDialog(null)}>
            Cancel
          </Button>
          <Button
            size="small"
            variant="contained"
            color="warning"
            disabled={busy || reason.trim().length < 3}
            onClick={() => void act(`${base}/escalate`, { reason: reason.trim() }, "Incident escalated", "warning")}
          >
            Escalate
          </Button>
        </DialogActions>
      </Dialog>

      {/* Resolve dialog */}
      <Dialog open={dialog === "resolve"} onClose={() => setDialog(null)} maxWidth="xs" fullWidth>
        <DialogTitle sx={{ fontSize: 15 }}>Resolve incident</DialogTitle>
        <DialogContent>
          <TextField
            fullWidth
            multiline
            minRows={3}
            size="small"
            label="Resolution note"
            value={note}
            onChange={(event) => setNote(event.target.value)}
            sx={{ mt: 1 }}
          />
          <FormControlLabel
            sx={{ mt: 1 }}
            control={
              <Checkbox
                checked={falseAlarm}
                onChange={(event) => setFalseAlarm(event.target.checked)}
                size="small"
              />
            }
            label={<Typography sx={{ fontSize: 12.5 }}>This was a false alarm</Typography>}
          />
        </DialogContent>
        <DialogActions>
          <Button size="small" onClick={() => setDialog(null)}>
            Cancel
          </Button>
          <Button
            size="small"
            variant="contained"
            color="error"
            disabled={busy}
            onClick={() =>
              void act(
                `${base}/resolve`,
                { note: note.trim(), false_alarm: falseAlarm },
                "Incident resolved",
              )
            }
          >
            Resolve
          </Button>
        </DialogActions>
      </Dialog>
    </Box>
  );
}

function Row({ label, value }: { label: string; value: string }) {
  return (
    <Stack direction="row" spacing={1} justifyContent="space-between">
      <Typography sx={{ fontSize: 12, color: "text.secondary" }}>{label}</Typography>
      <Typography sx={{ fontSize: 12, textAlign: "right" }}>{value}</Typography>
    </Stack>
  );
}

export default IncidentDetailPage;
