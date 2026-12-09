import { useCallback, useEffect, useMemo, useState } from "react";
import {
  Box,
  Button,
  Checkbox,
  FormControlLabel,
  Stack,
  TextField,
  Typography,
} from "@mui/material";
import { useSearchParams } from "react-router-dom";
import { api, describeError, getBlob } from "../api/client";
import type { Incident, IncidentDetail, IncidentSeverity, IncidentStatus } from "../api/types";
import { useIncidents } from "../api/useIncidents";
import { useAuth } from "../auth/AuthContext";
import { can } from "../auth/capabilities";
import Breadcrumbs from "../components/Breadcrumbs";
import { Tally, type TallyState } from "../components/Tally";
import { tokens } from "../theme";

const SEVERITY_TALLY: Record<IncidentSeverity, TallyState> = {
  critical: "live",
  warning: "degraded",
  info: "idle",
};

const STATUS_COPY: Record<IncidentStatus, string> = {
  open: "Unacknowledged",
  acknowledged: "Acknowledged",
  assigned: "Assigned",
  escalated: "Escalated",
  resolved: "Resolved",
};

const EVENT_COPY: Record<string, string> = {
  fire: "Fire",
  smoke: "Smoke",
  fall: "Fall",
  violence: "Violence",
  accident: "Accident",
  panic: "Panic",
};

function stamp(iso: string | null): string {
  if (!iso) return "—";
  return new Date(iso).toLocaleString("en-GB", { hour12: false });
}

function eventLabel(eventType: string): string {
  return EVENT_COPY[eventType] ?? eventType.replace(/_/g, " ");
}

function Evidence({ url }: { url: string | null }) {
  const [src, setSrc] = useState<string | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    setSrc(null);
    setFailed(false);
    if (!url) return;

    let cancelled = false;
    let objectUrl: string | null = null;
    void getBlob(url)
      .then((blob) => {
        if (cancelled) return;
        objectUrl = URL.createObjectURL(blob);
        setSrc(objectUrl);
      })
      .catch(() => {
        if (!cancelled) setFailed(true);
      });

    return () => {
      cancelled = true;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [url]);

  if (!url) {
    return (
      <Box sx={{ border: "1px dashed", borderColor: "divider", px: 2, py: 3 }}>
        <Typography sx={{ fontSize: 12, color: "text.secondary" }}>
          No snapshot was stored for this incident.
        </Typography>
      </Box>
    );
  }

  if (failed) {
    return (
      <Box sx={{ border: "1px solid", borderColor: "divider", px: 2, py: 3 }}>
        <Typography sx={{ fontSize: 12, color: "error.main" }}>
          Snapshot could not be loaded.
        </Typography>
      </Box>
    );
  }

  return (
    <Box sx={{ border: "1px solid", borderColor: "divider", bgcolor: tokens.ink }}>
      {src ? (
        <Box
          component="img"
          src={src}
          alt="Evidence snapshot at the moment of detection"
          sx={{ display: "block", width: "100%", height: "auto" }}
        />
      ) : (
        <Box sx={{ height: 180 }} />
      )}
    </Box>
  );
}

function ActionPanel({
  incident,
  onChanged,
}: {
  incident: IncidentDetail;
  onChanged: () => Promise<void>;
}) {
  const { user } = useAuth();
  const [note, setNote] = useState("");
  const [falseAlarm, setFalseAlarm] = useState(false);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const status = incident.status;
  const done = status === "resolved";

  const run = useCallback(
    async (action: string, body?: unknown) => {
      setBusy(action);
      setError(null);
      try {
        await api.post(`/incidents/${incident.id}/${action}`, body);
        setNote("");
        setFalseAlarm(false);
        await onChanged();
      } catch (caught) {
        setError(describeError(caught));
      } finally {
        setBusy(null);
      }
    },
    [incident.id, onChanged],
  );

  if (done) {
    return (
      <Stack spacing={1}>
        <Typography sx={{ fontSize: 12.5 }}>
          Resolved by {incident.resolved_by ?? "—"} at {stamp(incident.resolved_at)}.
        </Typography>
        {incident.false_alarm && (
          <Typography sx={{ fontSize: 12, color: "warning.main" }}>
            Recorded as a false alarm. Use this signal when tuning thresholds.
          </Typography>
        )}
        {incident.resolution_note && (
          <Typography sx={{ fontSize: 12, color: "text.secondary" }}>
            Note: {incident.resolution_note}
          </Typography>
        )}
      </Stack>
    );
  }

  return (
    <Stack spacing={1.5}>
      <TextField
        size="small"
        label="Action note / escalation reason"
        value={note}
        onChange={(event) => setNote(event.target.value)}
        multiline
        minRows={2}
        fullWidth
        inputProps={{ maxLength: 500 }}
      />
      <FormControlLabel
        control={
          <Checkbox
            size="small"
            checked={falseAlarm}
            onChange={(event) => setFalseAlarm(event.target.checked)}
          />
        }
        label={<Typography sx={{ fontSize: 12.5 }}>Resolving as a false alarm</Typography>}
      />

      <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap>
        {can(user?.role, "incident:ack") && status === "open" && (
          <Button
            size="small"
            variant="contained"
            disabled={busy !== null}
            onClick={() => void run("ack")}
          >
            Acknowledge
          </Button>
        )}
        {can(user?.role, "incident:assign") && ["open", "acknowledged"].includes(status) && (
          <Button
            size="small"
            variant="outlined"
            disabled={busy !== null}
            onClick={() => void run("assign", {})}
          >
            Assign to me
          </Button>
        )}
        {can(user?.role, "incident:escalate") && ["open", "acknowledged", "assigned"].includes(status) && (
          <Button
            size="small"
            color="error"
            variant="outlined"
            disabled={busy !== null || note.trim().length < 3}
            onClick={() => void run("escalate", { reason: note.trim() })}
          >
            Escalate
          </Button>
        )}
        {can(user?.role, "incident:resolve") && (
          <Button
            size="small"
            variant="outlined"
            disabled={busy !== null}
            onClick={() =>
              void run("resolve", { note: note.trim(), false_alarm: falseAlarm })
            }
          >
            Resolve
          </Button>
        )}
      </Stack>

      {!can(user?.role, "incident:ack") && (
        <Typography sx={{ fontSize: 11.5, color: "text.secondary" }}>
          Your role can read incidents but cannot change them.
        </Typography>
      )}
      {error && (
        <Typography sx={{ fontSize: 12, color: "error.main" }} role="alert">
          {error}
        </Typography>
      )}
    </Stack>
  );
}

function IncidentDetailPanel({
  incidentId,
  onChanged,
}: {
  incidentId: string | null;
  onChanged: () => Promise<void>;
}) {
  const [detail, setDetail] = useState<IncidentDetail | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!incidentId) {
      setDetail(null);
      return;
    }
    try {
      setDetail(await api.get<IncidentDetail>(`/incidents/${incidentId}`));
      setError(null);
    } catch (caught) {
      setError(describeError(caught));
    }
  }, [incidentId]);

  useEffect(() => {
    void load();
  }, [load]);

  const refresh = useCallback(async () => {
    await load();
    await onChanged();
  }, [load, onChanged]);

  if (!incidentId) {
    return (
      <Typography sx={{ fontSize: 12.5, color: "text.secondary" }}>
        Select an incident to see evidence, history and available actions.
      </Typography>
    );
  }

  if (error) {
    return <Typography sx={{ fontSize: 12.5, color: "error.main" }}>{error}</Typography>;
  }

  if (!detail) {
    return <Typography sx={{ fontSize: 12.5, color: "text.secondary" }}>Loading incident…</Typography>;
  }

  return (
    <Stack spacing={2}>
      <Box>
        <Stack direction="row" spacing={1} alignItems="center">
          <Tally
            state={SEVERITY_TALLY[detail.severity]}
            size={10}
            label={detail.severity}
          />
          <Typography sx={{ fontSize: 15, fontWeight: 600 }}>
            {eventLabel(detail.event_type)} · {detail.camera_name || "unknown camera"}
          </Typography>
        </Stack>
        <Typography
          sx={{
            mt: 0.5,
            fontFamily: '"IBM Plex Mono", ui-monospace, monospace',
            fontSize: 11,
            color: "text.secondary",
          }}
        >
          {detail.status} · {Math.round(detail.confidence * 100)}% confidence ·{" "}
          {detail.detection_count} detection{detail.detection_count === 1 ? "" : "s"}
        </Typography>
      </Box>

      <Evidence url={detail.snapshot_url} />

      <Box
        component="dl"
        sx={{
          display: "grid",
          gridTemplateColumns: "auto 1fr",
          gap: 0.75,
          m: 0,
          fontSize: 12,
        }}
      >
        {[
          ["first seen", stamp(detail.first_seen_at)],
          ["last seen", stamp(detail.last_seen_at)],
          ["model", `${detail.model_name}@${detail.model_version}`],
          ["assigned to", detail.assigned_to ?? "—"],
          ["acknowledged", detail.acked_by ?? "—"],
        ].map(([label, value]) => (
          <Box key={label} sx={{ display: "contents" }}>
            <Typography component="dt" sx={{ color: "text.secondary" }}>
              {label}
            </Typography>
            <Typography component="dd" sx={{ m: 0 }}>
              {value}
            </Typography>
          </Box>
        ))}
      </Box>

      <ActionPanel incident={detail} onChanged={refresh} />

      <Box>
        <Typography sx={{ fontSize: 12.5, fontWeight: 600, mb: 1 }}>History</Typography>
        <Stack spacing={0}>
          {detail.history.map((row, index) => (
            <Stack
              key={`${row.created_at}-${index}`}
              direction="row"
              spacing={1.5}
              sx={{
                py: 0.75,
                borderTop: index === 0 ? "1px solid" : "none",
                borderBottom: "1px solid",
                borderColor: "divider",
              }}
            >
              <Typography
                sx={{
                  width: 150,
                  flex: "0 0 150px",
                  fontFamily: '"IBM Plex Mono", ui-monospace, monospace',
                  fontSize: 10.5,
                  color: "text.secondary",
                }}
              >
                {stamp(row.created_at)}
              </Typography>
              <Box sx={{ minWidth: 0 }}>
                <Typography sx={{ fontSize: 12 }}>
                  {STATUS_COPY[row.to_status as IncidentStatus] ?? row.to_status} · {row.actor}
                </Typography>
                {row.reason && (
                  <Typography sx={{ fontSize: 11.5, color: "text.secondary" }}>
                    {row.reason}
                  </Typography>
                )}
              </Box>
            </Stack>
          ))}
        </Stack>
      </Box>
    </Stack>
  );
}

export function Alerts() {
  const [params, setParams] = useSearchParams();
  const [activeOnly, setActiveOnly] = useState(true);
  const { incidents, summary, loading, error, reload } = useIncidents({
    active: activeOnly,
    limit: 100,
    pollMs: 4000,
  });
  const { user } = useAuth();

  const selectedId = params.get("incident");
  const selected = useMemo(
    () => incidents.find((item) => item.id === selectedId) ?? null,
    [incidents, selectedId],
  );

  const select = (id: string) => {
    const next = new URLSearchParams(params);
    next.set("incident", id);
    setParams(next, { replace: true });
  };

  return (
    <Box>
      <Breadcrumbs />
      <Stack direction="row" alignItems="center" spacing={2} sx={{ mb: 2 }}>
        <Typography sx={{ fontSize: 13, color: "text.secondary", mr: "auto" }}>
          {summary ? `${summary.active} active · ${summary.by_status.resolved} resolved` : "incidents"}
        </Typography>
        <Button
          size="small"
          variant={activeOnly ? "contained" : "outlined"}
          onClick={() => setActiveOnly(true)}
        >
          Active
        </Button>
        <Button
          size="small"
          variant={activeOnly ? "outlined" : "contained"}
          onClick={() => setActiveOnly(false)}
        >
          All
        </Button>
        <Button size="small" variant="text" onClick={() => void reload()}>
          Refresh
        </Button>
      </Stack>

      {error && (
        <Box sx={{ border: "1px solid", borderColor: "error.main", px: 2, py: 1.5, mb: 2 }}>
          <Typography sx={{ fontSize: 12.5, color: "error.main" }}>{error}</Typography>
        </Box>
      )}

      <Box
        sx={{
          display: "grid",
          gridTemplateColumns: { xs: "1fr", lg: "1.1fr 1fr" },
          gap: 3,
          alignItems: "start",
        }}
      >
        <Box sx={{ border: "1px solid", borderColor: "divider", bgcolor: tokens.surface }}>
          <Stack
            direction="row"
            sx={{ px: 2, py: 1.25, borderBottom: "1px solid", borderColor: "divider" }}
          >
            <Typography sx={{ fontSize: 12.5, fontWeight: 600 }}>Incidents</Typography>
          </Stack>

          {loading && incidents.length === 0 && (
            <Box sx={{ px: 2, py: 4 }}>
              <Typography sx={{ fontSize: 12.5, color: "text.secondary" }}>Loading…</Typography>
            </Box>
          )}

          {!loading && incidents.length === 0 && (
            <Box sx={{ px: 2, py: 4 }}>
              <Typography sx={{ fontSize: 13 }}>No incidents to show.</Typography>
              <Typography sx={{ fontSize: 12, color: "text.secondary", mt: 0.75 }}>
                A fire or smoke signal must persist, then show structural motion, before it opens
                an incident. That is why a single flickering light does not appear here.
              </Typography>
            </Box>
          )}

          {incidents.map((incident: Incident) => {
            const isSelected = incident.id === selected?.id || incident.id === selectedId;
            return (
              <Box
                component="button"
                type="button"
                key={incident.id}
                onClick={() => select(incident.id)}
                sx={{
                  display: "block",
                  width: "100%",
                  textAlign: "left",
                  font: "inherit",
                  color: "inherit",
                  cursor: "pointer",
                  px: 2,
                  py: 1.25,
                  border: 0,
                  borderBottom: "1px solid",
                  borderColor: "divider",
                  backgroundColor: isSelected ? "#EFEFED" : "transparent",
                  borderLeft: "3px solid",
                  borderLeftColor: isSelected ? tokens.ink : "transparent",
                  "&:hover": { bgcolor: "#F4F4F2" },
                }}
              >
                <Stack direction="row" spacing={1} alignItems="center">
                  <Tally
                    state={SEVERITY_TALLY[incident.severity]}
                    size={9}
                    label={incident.severity}
                  />
                  <Typography sx={{ fontSize: 12.5, fontWeight: 600, flex: 1 }} noWrap>
                    {eventLabel(incident.event_type)} · {incident.camera_name || "unknown camera"}
                  </Typography>
                  <Typography
                    sx={{
                      fontFamily: '"IBM Plex Mono", ui-monospace, monospace',
                      fontSize: 10.5,
                      color: "text.secondary",
                    }}
                  >
                    {Math.round(incident.confidence * 100)}%
                  </Typography>
                </Stack>
                <Stack direction="row" spacing={1} sx={{ mt: 0.25, pl: "17px" }}>
                  <Typography sx={{ fontSize: 11, color: "text.secondary" }}>
                    {STATUS_COPY[incident.status]}
                  </Typography>
                  <Typography sx={{ fontSize: 11, color: "text.secondary" }}>·</Typography>
                  <Typography sx={{ fontSize: 11, color: "text.secondary" }}>
                    {stamp(incident.last_seen_at)}
                  </Typography>
                </Stack>
              </Box>
            );
          })}
        </Box>

        <Box sx={{ border: "1px solid", borderColor: "divider", bgcolor: tokens.surface }}>
          <Stack
            direction="row"
            justifyContent="space-between"
            sx={{ px: 2, py: 1.25, borderBottom: "1px solid", borderColor: "divider" }}
          >
            <Typography sx={{ fontSize: 12.5, fontWeight: 600 }}>Incident detail</Typography>
            <Typography
              sx={{
                fontFamily: '"IBM Plex Mono", ui-monospace, monospace',
                fontSize: 10.5,
                color: "text.secondary",
              }}
            >
              {user?.role ?? ""}
            </Typography>
          </Stack>
          <Box sx={{ px: 2, py: 2 }}>
            <IncidentDetailPanel incidentId={selectedId} onChanged={reload} />
          </Box>
        </Box>
      </Box>
    </Box>
  );
}
