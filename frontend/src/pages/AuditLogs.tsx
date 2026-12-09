import { useState } from "react";
import {
  Box,
  Button,
  Dialog,
  DialogContent,
  DialogTitle,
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
import RefreshRoundedIcon from "@mui/icons-material/RefreshRounded";
import ChevronLeftRoundedIcon from "@mui/icons-material/ChevronLeftRounded";
import ChevronRightRoundedIcon from "@mui/icons-material/ChevronRightRounded";
import SearchRoundedIcon from "@mui/icons-material/SearchRounded";
import { useAudit } from "../api/useAdmin";
import type { AuditEntry } from "../api/types";
import Breadcrumbs from "../components/Breadcrumbs";
import {
  Badge,
  EmptyState,
  ErrorState,
  LoadingState,
  PageHeader,
  SectionCard,
} from "../components/ui";
import { stamp, titleCase } from "../lib/format";

const PAGE_SIZE = 50;

const ENTITIES = ["user", "incident", "camera", "notification", "upload"];

function actionTone(action: string): "success" | "critical" | "warning" | "info" | "neutral" {
  if (action.includes("failed") || action.includes("deleted") || action.includes("disabled")) {
    return "critical";
  }
  if (action.includes("resolved") || action.includes("login") || action.includes("created")) {
    return "success";
  }
  if (action.includes("escalated") || action.includes("reset")) return "warning";
  if (action.includes("acknowledged") || action.includes("assigned")) return "info";
  return "neutral";
}

export function AuditLogs() {
  const [draftAction, setDraftAction] = useState("");
  const [draftActor, setDraftActor] = useState("");
  const [draftEntity, setDraftEntity] = useState("");
  const [applied, setApplied] = useState({ action: "", actor: "", entity: "" });
  const [page, setPage] = useState(0);
  const [selected, setSelected] = useState<AuditEntry | null>(null);

  const { audit, loading, error, reload } = useAudit(
    {
      action: applied.action || undefined,
      actor: applied.actor || undefined,
      entity: applied.entity || undefined,
      limit: PAGE_SIZE,
      offset: page * PAGE_SIZE,
    },
    0,
  );

  const total = audit?.total ?? 0;
  const pages = Math.max(1, Math.ceil(total / PAGE_SIZE));
  const current = Math.min(page, pages - 1);

  function apply() {
    setPage(0);
    setApplied({
      action: draftAction.trim(),
      actor: draftActor.trim(),
      entity: draftEntity,
    });
  }

  function reset() {
    setDraftAction("");
    setDraftActor("");
    setDraftEntity("");
    setPage(0);
    setApplied({ action: "", actor: "", entity: "" });
  }

  return (
    <Box>
      <Breadcrumbs />
      <PageHeader
        title="Audit logs"
        description="Append-only record of authentication, camera, incident, user and notification actions."
        meta={
          <Typography sx={{ fontSize: 12, color: "text.secondary" }}>
            {audit ? `${total.toLocaleString("en-GB")} matching entries` : "loading entries"}
          </Typography>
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

      {error && (
        <Box sx={{ mb: 2 }}>
          <ErrorState message={error} onRetry={() => void reload()} />
        </Box>
      )}

      <SectionCard noPadding>
        <Stack
          direction={{ xs: "column", lg: "row" }}
          spacing={1.25}
          alignItems={{ xs: "stretch", lg: "center" }}
          sx={{ px: 2, py: 1.5, borderBottom: "1px solid", borderColor: "divider" }}
        >
          <TextField
            size="small"
            label="Action prefix"
            placeholder="incident."
            value={draftAction}
            onChange={(event) => setDraftAction(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === "Enter") apply();
            }}
            sx={{ width: 190 }}
          />
          <TextField
            size="small"
            label="Actor email contains"
            value={draftActor}
            onChange={(event) => setDraftActor(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === "Enter") apply();
            }}
            sx={{ width: 230 }}
          />
          <TextField
            select
            size="small"
            label="Entity"
            value={draftEntity}
            onChange={(event) => setDraftEntity(event.target.value)}
            sx={{ width: 160 }}
          >
            <MenuItem value="">All entities</MenuItem>
            {ENTITIES.map((entity) => (
              <MenuItem key={entity} value={entity}>
                {titleCase(entity)}
              </MenuItem>
            ))}
          </TextField>
          <Button size="small" variant="contained" startIcon={<SearchRoundedIcon />} onClick={apply}>
            Apply
          </Button>
          <Button size="small" color="inherit" onClick={reset}>
            Reset
          </Button>
          <Box sx={{ flex: 1 }} />
          <Typography sx={{ fontSize: 11.5, color: "text.secondary" }}>
            Page {current + 1} / {pages}
          </Typography>
          <Stack direction="row" spacing={0.5}>
            <Button
              size="small"
              variant="outlined"
              startIcon={<ChevronLeftRoundedIcon />}
              disabled={current === 0}
              onClick={() => setPage(Math.max(0, current - 1))}
            >
              Prev
            </Button>
            <Button
              size="small"
              variant="outlined"
              endIcon={<ChevronRightRoundedIcon />}
              disabled={current >= pages - 1}
              onClick={() => setPage(current + 1)}
            >
              Next
            </Button>
          </Stack>
        </Stack>

        {loading && !audit ? (
          <LoadingState label="Loading audit trail…" />
        ) : (audit?.items.length ?? 0) === 0 ? (
          <EmptyState
            title="No audit entries match"
            description="Reset the filters, or perform an action in the console — logins, incident transitions, camera edits and user changes are all recorded."
          />
        ) : (
          <Box sx={{ overflowX: "auto" }}>
            <Table size="small" sx={{ minWidth: 940 }}>
              <TableHead>
                <TableRow>
                  <TableCell>When</TableCell>
                  <TableCell>Actor</TableCell>
                  <TableCell>Action</TableCell>
                  <TableCell>Entity</TableCell>
                  <TableCell>IP</TableCell>
                  <TableCell align="right">Meta</TableCell>
                </TableRow>
              </TableHead>
              <TableBody>
                {(audit?.items ?? []).map((row) => (
                  <TableRow key={row.id} hover sx={{ cursor: "pointer" }} onClick={() => setSelected(row)}>
                    <TableCell>
                      <Typography sx={{ fontSize: 11.5 }}>{stamp(row.created_at)}</Typography>
                      <Typography sx={{ fontSize: 10, color: "text.secondary" }}>#{row.id}</Typography>
                    </TableCell>
                    <TableCell>
                      <Typography sx={{ fontSize: 12 }}>{row.actor_email ?? "system"}</Typography>
                      {row.actor_id && (
                        <Typography sx={{ fontFamily: '"IBM Plex Mono", monospace', fontSize: 10, color: "text.secondary" }}>
                          {row.actor_id.slice(0, 12)}
                        </Typography>
                      )}
                    </TableCell>
                    <TableCell>
                      <Badge tone={actionTone(row.action)}>{row.action}</Badge>
                    </TableCell>
                    <TableCell>
                      <Typography sx={{ fontSize: 12 }}>{row.entity}</Typography>
                      {row.entity_id && (
                        <Typography sx={{ fontFamily: '"IBM Plex Mono", monospace', fontSize: 10, color: "text.secondary" }}>
                          {row.entity_id.slice(0, 16)}
                        </Typography>
                      )}
                    </TableCell>
                    <TableCell>
                      <Typography sx={{ fontFamily: '"IBM Plex Mono", monospace', fontSize: 11 }}>
                        {row.ip ?? "—"}
                      </Typography>
                    </TableCell>
                    <TableCell align="right">
                      <Typography
                        sx={{
                          fontFamily: '"IBM Plex Mono", monospace',
                          fontSize: 10.5,
                          color: "text.secondary",
                          maxWidth: 260,
                        }}
                        noWrap
                      >
                        {Object.keys(row.meta).length ? JSON.stringify(row.meta) : "—"}
                      </Typography>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </Box>
        )}

        {audit && audit.items.length > 0 && (
          <Typography
            sx={{
              px: 2,
              py: 1.25,
              fontSize: 11,
              color: "text.secondary",
              borderTop: "1px solid",
              borderColor: "divider",
            }}
          >
            Showing {audit.items.length} of {total.toLocaleString("en-GB")} entries. Audit rows are
            written in the same transaction as the action they record.
          </Typography>
        )}
      </SectionCard>

      <Dialog open={Boolean(selected)} onClose={() => setSelected(null)} maxWidth="sm" fullWidth>
        <DialogTitle sx={{ fontSize: 16, fontWeight: 700 }}>{selected?.action}</DialogTitle>
        <DialogContent>
          {selected && (
            <Stack spacing={1}>
              {[
                ["Timestamp", stamp(selected.created_at)],
                ["Actor", selected.actor_email ?? "system"],
                ["Actor ID", selected.actor_id ?? "—"],
                ["Entity", `${selected.entity}${selected.entity_id ? ` · ${selected.entity_id}` : ""}`],
                ["IP", selected.ip ?? "—"],
              ].map(([label, value]) => (
                <Stack key={label} direction="row" spacing={2}>
                  <Typography sx={{ width: 110, flex: "0 0 110px", fontSize: 11.5, color: "text.secondary" }}>
                    {label}
                  </Typography>
                  <Typography sx={{ fontSize: 12, wordBreak: "break-all" }}>{value}</Typography>
                </Stack>
              ))}
              <Typography sx={{ fontSize: 11.5, color: "text.secondary", pt: 1 }}>
                Metadata
              </Typography>
              <Box
                component="pre"
                sx={{
                  m: 0,
                  p: 1.5,
                  bgcolor: "#F8FAFC",
                  border: "1px solid",
                  borderColor: "divider",
                  borderRadius: 1,
                  fontFamily: '"IBM Plex Mono", monospace',
                  fontSize: 11,
                  overflowX: "auto",
                }}
              >
                {JSON.stringify(selected.meta, null, 2)}
              </Box>
            </Stack>
          )}
        </DialogContent>
      </Dialog>
    </Box>
  );
}
