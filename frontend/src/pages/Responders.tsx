import { useMemo, useState } from "react";
import {
  Box,
  Button,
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
import VisibilityOutlinedIcon from "@mui/icons-material/VisibilityOutlined";
import { Link as RouterLink, useNavigate } from "react-router-dom";
import { useResponders } from "../api/useAdmin";
import Breadcrumbs from "../components/Breadcrumbs";
import {
  AvailabilityBadge,
  Badge,
  EmptyState,
  ErrorState,
  LoadingState,
  PageHeader,
  SectionCard,
  StatCard,
} from "../components/ui";
import { relative, stamp } from "../lib/format";
import type { ResponderAvailability } from "../api/types";

const FILTERS: Array<{ value: "" | ResponderAvailability; label: string }> = [
  { value: "", label: "All responders" },
  { value: "available", label: "Available" },
  { value: "engaged", label: "Engaged" },
  { value: "busy", label: "Busy" },
  { value: "offline", label: "Offline" },
];

export function Responders() {
  const { responders, loading, error, reload } = useResponders(true, 15_000);
  const navigate = useNavigate();
  const [search, setSearch] = useState("");
  const [availability, setAvailability] = useState<"" | ResponderAvailability>("");

  const rows = useMemo(() => {
    const needle = search.trim().toLowerCase();
    return (responders?.items ?? []).filter((row) => {
      if (availability && row.availability !== availability) return false;
      if (!needle) return true;
      return `${row.full_name} ${row.email}`.toLowerCase().includes(needle);
    });
  }, [responders, search, availability]);

  const counts = useMemo(() => {
    const base: Record<ResponderAvailability, number> = {
      available: 0,
      engaged: 0,
      busy: 0,
      offline: 0,
    };
    for (const row of responders?.items ?? []) base[row.availability] += 1;
    return base;
  }, [responders]);

  return (
    <Box>
      <Breadcrumbs />
      <PageHeader
        title="Responders"
        description="Directory of responder accounts with live assignment load and derived availability."
        meta={
          <Typography sx={{ fontSize: 12, color: "text.secondary" }}>
            {responders ? `${responders.items.length} responder accounts` : "loading directory"} ·
            generated {responders ? stamp(responders.generated_at) : "—"}
          </Typography>
        }
        actions={
          <>
            <Button
              size="small"
              variant="outlined"
              startIcon={<RefreshRoundedIcon />}
              onClick={() => void reload()}
            >
              Refresh
            </Button>
            <Button size="small" component={RouterLink} to="/admin/users" variant="contained">
              Manage accounts
            </Button>
          </>
        }
      />

      <Box
        sx={{
          display: "grid",
          gridTemplateColumns: { xs: "1fr 1fr", md: "repeat(4, 1fr)" },
          gap: 2,
          mb: 3,
        }}
      >
        <StatCard label="Available" value={counts.available} tone="success" hint="No open assignments" />
        <StatCard label="Engaged" value={counts.engaged} tone="info" hint="1–2 open assignments" />
        <StatCard label="Busy" value={counts.busy} tone="warning" hint="3+ open assignments" />
        <StatCard label="Offline" value={counts.offline} tone="neutral" hint="Inactive accounts" />
      </Box>

      {error && (
        <Box sx={{ mb: 2 }}>
          <ErrorState message={error} onRetry={() => void reload()} />
        </Box>
      )}

      <SectionCard noPadding>
        <Stack
          direction={{ xs: "column", sm: "row" }}
          spacing={1.5}
          alignItems={{ xs: "stretch", sm: "center" }}
          sx={{ px: 2, py: 1.5, borderBottom: "1px solid", borderColor: "divider" }}
        >
          <TextField
            size="small"
            placeholder="Search name or email"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            sx={{ maxWidth: 300 }}
          />
          <TextField
            select
            size="small"
            label="Availability"
            value={availability}
            onChange={(event) =>
              setAvailability(event.target.value as "" | ResponderAvailability)
            }
            sx={{ width: 170 }}
          >
            {FILTERS.map((option) => (
              <MenuItem key={option.value} value={option.value}>
                {option.label}
              </MenuItem>
            ))}
          </TextField>
          <Box sx={{ flex: 1 }} />
          <Badge tone="neutral">
            availability = inactive → offline · 3+ open → busy · 1+ open → engaged
          </Badge>
        </Stack>

        {loading && !responders ? (
          <LoadingState label="Loading responders…" />
        ) : rows.length === 0 ? (
          <EmptyState
            title="No responders match"
            description={
              responders?.items.length
                ? "Adjust the search or availability filter."
                : "Responder accounts are created in Users & Roles. Availability appears once an account exists."
            }
            action={
              <Button size="small" component={RouterLink} to="/admin/users" variant="outlined">
                Open user management
              </Button>
            }
          />
        ) : (
          <Box sx={{ overflowX: "auto" }}>
            <Table size="small" sx={{ minWidth: 820 }}>
              <TableHead>
                <TableRow>
                  <TableCell>Responder</TableCell>
                  <TableCell>Availability</TableCell>
                  <TableCell align="right">Open assigned</TableCell>
                  <TableCell align="right">Total assigned</TableCell>
                  <TableCell>Last sign-in</TableCell>
                  <TableCell align="right">Actions</TableCell>
                </TableRow>
              </TableHead>
              <TableBody>
                {rows.map((row) => (
                  <TableRow key={row.id} hover>
                    <TableCell>
                      <Typography sx={{ fontSize: 12.5, fontWeight: 600 }}>
                        {row.full_name || row.email}
                      </Typography>
                      <Typography sx={{ fontSize: 10.5, color: "text.secondary" }}>
                        {row.email} · {row.role}
                      </Typography>
                    </TableCell>
                    <TableCell>
                      <AvailabilityBadge availability={row.availability} />
                    </TableCell>
                    <TableCell align="right">
                      <Typography
                        sx={{
                          fontFamily: '"IBM Plex Mono", monospace',
                          fontSize: 12,
                          fontWeight: row.open_assigned > 0 ? 700 : 400,
                          color: row.open_assigned >= 3 ? "warning.main" : "text.primary",
                        }}
                      >
                        {row.open_assigned}
                      </Typography>
                    </TableCell>
                    <TableCell align="right">
                      <Typography sx={{ fontFamily: '"IBM Plex Mono", monospace', fontSize: 12 }}>
                        {row.total_assigned}
                      </Typography>
                    </TableCell>
                    <TableCell>
                      <Typography sx={{ fontSize: 11.5 }}>{relative(row.last_login_at)}</Typography>
                      <Typography sx={{ fontSize: 10.5, color: "text.secondary" }}>
                        {row.is_active ? "active" : "inactive"}
                      </Typography>
                    </TableCell>
                    <TableCell align="right">
                      <Button
                        size="small"
                        startIcon={<VisibilityOutlinedIcon />}
                        onClick={() => navigate(`/incidents?assigned_to=${encodeURIComponent(row.email)}`)}
                        disabled={row.total_assigned === 0}
                      >
                        Incidents
                      </Button>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </Box>
        )}
      </SectionCard>

      <Typography sx={{ fontSize: 11, color: "text.secondary", mt: 1.5 }}>
        Availability is computed by the server from account state and open assignment counts. It is
        not a GPS or radio presence signal. Responders can only see incidents assigned to their own
        account; the list endpoint above is limited to operators and administrators.
      </Typography>
    </Box>
  );
}
