import { useEffect, useMemo, useState, type FormEvent } from "react";
import {
  Alert,
  Box,
  Button,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  IconButton,
  MenuItem,
  Stack,
  Switch,
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableRow,
  TextField,
  Tooltip,
  Typography,
} from "@mui/material";
import AddRoundedIcon from "@mui/icons-material/AddRounded";
import RefreshRoundedIcon from "@mui/icons-material/RefreshRounded";
import EditOutlinedIcon from "@mui/icons-material/EditOutlined";
import { api, describeError } from "../api/client";
import type { Role, User } from "../api/types";
import { useUsers } from "../api/useAdmin";
import { useAuth } from "../auth/AuthContext";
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

const ROLES: Role[] = ["admin", "operator", "responder", "viewer"];

const ROLE_NOTES: Record<Role, string> = {
  admin: "Full control: cameras, incidents, analytics, users, audit and system health.",
  operator: "Triage and dispatch: cameras, incidents, assignment, escalation and analytics.",
  responder: "Responds to assigned incidents; can acknowledge and resolve them.",
  viewer: "Read-only camera and incident visibility.",
};

interface CreateForm {
  email: string;
  full_name: string;
  role: Role;
  password: string;
  is_active: boolean;
}

const EMPTY_CREATE: CreateForm = {
  email: "",
  full_name: "",
  role: "viewer",
  password: "",
  is_active: true,
};

interface EditForm {
  full_name: string;
  role: Role;
  is_active: boolean;
  password: string;
}

function CreateUserDialog({
  open,
  onClose,
  onCreated,
}: {
  open: boolean;
  onClose: () => void;
  onCreated: () => Promise<void>;
}) {
  const [form, setForm] = useState<CreateForm>(EMPTY_CREATE);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (open) {
      setForm(EMPTY_CREATE);
      setError(null);
    }
  }, [open]);

  function set<K extends keyof CreateForm>(key: K, value: CreateForm[K]) {
    setForm((current) => ({ ...current, [key]: value }));
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    if (!form.email.trim()) {
      setError("An email address is required.");
      return;
    }
    if (form.password.length < 8) {
      setError("The temporary password must be at least 8 characters.");
      return;
    }
    setBusy(true);
    try {
      await api.post<User>("/users", {
        email: form.email.trim(),
        full_name: form.full_name.trim(),
        role: form.role,
        password: form.password,
        is_active: form.is_active,
      });
      await onCreated();
      onClose();
    } catch (caught) {
      setError(describeError(caught));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Dialog open={open} onClose={busy ? undefined : onClose} maxWidth="sm" fullWidth>
      <DialogTitle sx={{ fontSize: 17, fontWeight: 700 }}>Create user</DialogTitle>
      <Box component="form" onSubmit={submit} noValidate>
        <DialogContent>
          <Stack spacing={2} sx={{ pt: 0.5 }}>
            <TextField
              label="Email"
              type="email"
              size="small"
              required
              value={form.email}
              onChange={(event) => set("email", event.target.value)}
              helperText="Normalised to lowercase by the API."
            />
            <TextField
              label="Full name"
              size="small"
              value={form.full_name}
              onChange={(event) => set("full_name", event.target.value)}
              inputProps={{ maxLength: 160 }}
            />
            <Stack direction="row" spacing={1.5}>
              <TextField
                select
                label="Role"
                size="small"
                value={form.role}
                onChange={(event) => set("role", event.target.value as Role)}
                sx={{ width: 190 }}
                helperText={ROLE_NOTES[form.role]}
              >
                {ROLES.map((role) => (
                  <MenuItem key={role} value={role}>
                    {titleCase(role)}
                  </MenuItem>
                ))}
              </TextField>
              <TextField
                label="Temporary password"
                type="password"
                size="small"
                required
                value={form.password}
                onChange={(event) => set("password", event.target.value)}
                inputProps={{ minLength: 8, maxLength: 64, autoComplete: "new-password" }}
                helperText="At least 8 characters."
              />
            </Stack>
            <Stack direction="row" spacing={1} alignItems="center">
              <Switch
                size="small"
                checked={form.is_active}
                onChange={(event) => set("is_active", event.target.checked)}
              />
              <Typography sx={{ fontSize: 12.5 }}>Account active</Typography>
            </Stack>
            {error && (
              <Alert severity="error" sx={{ fontSize: 12.5 }}>
                {error}
              </Alert>
            )}
          </Stack>
        </DialogContent>
        <DialogActions sx={{ px: 3, pb: 2 }}>
          <Button color="inherit" onClick={onClose} disabled={busy}>
            Cancel
          </Button>
          <Button type="submit" variant="contained" disabled={busy}>
            {busy ? "Creating…" : "Create user"}
          </Button>
        </DialogActions>
      </Box>
    </Dialog>
  );
}

function EditUserDialog({
  user,
  onClose,
  onSaved,
}: {
  user: User | null;
  onClose: () => void;
  onSaved: () => Promise<void>;
}) {
  const [form, setForm] = useState<EditForm>({
    full_name: "",
    role: "viewer",
    is_active: true,
    password: "",
  });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (user) {
      setForm({
        full_name: user.full_name,
        role: user.role,
        is_active: user.is_active,
        password: "",
      });
      setError(null);
    }
  }, [user]);

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (!user) return;
    setError(null);
    if (form.password && form.password.length < 8) {
      setError("A replacement password must be at least 8 characters.");
      return;
    }
    setBusy(true);
    try {
      const payload: Record<string, unknown> = {
        full_name: form.full_name.trim(),
        role: form.role,
        is_active: form.is_active,
      };
      if (form.password) payload.password = form.password;
      await api.patch<User>(`/users/${user.id}`, payload);
      await onSaved();
      onClose();
    } catch (caught) {
      setError(describeError(caught));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Dialog open={Boolean(user)} onClose={busy ? undefined : onClose} maxWidth="sm" fullWidth>
      <DialogTitle sx={{ fontSize: 17, fontWeight: 700 }}>
        Edit {user?.full_name || user?.email}
      </DialogTitle>
      <Box component="form" onSubmit={submit} noValidate>
        <DialogContent>
          <Stack spacing={2} sx={{ pt: 0.5 }}>
            <Typography sx={{ fontSize: 12, color: "text.secondary" }}>
              {user?.email} · created {relative(user?.created_at)}
            </Typography>
            <TextField
              label="Full name"
              size="small"
              value={form.full_name}
              onChange={(event) => setForm((current) => ({ ...current, full_name: event.target.value }))}
              inputProps={{ maxLength: 160 }}
            />
            <TextField
              select
              label="Role"
              size="small"
              value={form.role}
              onChange={(event) => setForm((current) => ({ ...current, role: event.target.value as Role }))}
              helperText={ROLE_NOTES[form.role]}
            >
              {ROLES.map((role) => (
                <MenuItem key={role} value={role}>
                  {titleCase(role)}
                </MenuItem>
              ))}
            </TextField>
            <TextField
              label="Replace password (optional)"
              type="password"
              size="small"
              value={form.password}
              onChange={(event) => setForm((current) => ({ ...current, password: event.target.value }))}
              inputProps={{ minLength: 8, maxLength: 64, autoComplete: "new-password" }}
              helperText="Leave blank to keep the current password."
            />
            <Stack direction="row" spacing={1} alignItems="center">
              <Switch
                size="small"
                checked={form.is_active}
                onChange={(event) =>
                  setForm((current) => ({ ...current, is_active: event.target.checked }))
                }
              />
              <Typography sx={{ fontSize: 12.5 }}>Account active</Typography>
            </Stack>
            {error && (
              <Alert severity="error" sx={{ fontSize: 12.5 }}>
                {error}
              </Alert>
            )}
          </Stack>
        </DialogContent>
        <DialogActions sx={{ px: 3, pb: 2 }}>
          <Button color="inherit" onClick={onClose} disabled={busy}>
            Cancel
          </Button>
          <Button type="submit" variant="contained" disabled={busy}>
            {busy ? "Saving…" : "Save changes"}
          </Button>
        </DialogActions>
      </Box>
    </Dialog>
  );
}

export function UsersRoles() {
  const { user: currentUser } = useAuth();
  const [search, setSearch] = useState("");
  const [role, setRole] = useState<Role | "">("");
  const [active, setActive] = useState<"all" | "active" | "inactive">("all");
  const [createOpen, setCreateOpen] = useState(false);
  const [editing, setEditing] = useState<User | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  const { users, loading, error, reload } = useUsers(
    {
      q: search.trim() || undefined,
      role: role || undefined,
      active: active === "all" ? undefined : active === "active",
    },
    0,
  );

  const counts = useMemo(() => {
    const base: Record<Role, number> = { admin: 0, operator: 0, responder: 0, viewer: 0 };
    for (const row of users?.items ?? []) base[row.role] += 1;
    return base;
  }, [users]);

  async function toggle(user: User) {
    setActionError(null);
    try {
      await api.patch(`/users/${user.id}`, { is_active: !user.is_active });
      await reload();
    } catch (caught) {
      setActionError(describeError(caught));
    }
  }

  return (
    <Box>
      <Breadcrumbs />
      <PageHeader
        title="Users & roles"
        description="Accounts, server-enforced roles and account state. Role changes take effect on the next request."
        meta={
          <Typography sx={{ fontSize: 12, color: "text.secondary" }}>
            {users ? `${users.total} account(s)` : "loading accounts"} · admin {counts.admin} ·
            operator {counts.operator} · responder {counts.responder} · viewer {counts.viewer}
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
            <Button
              size="small"
              variant="contained"
              startIcon={<AddRoundedIcon />}
              onClick={() => setCreateOpen(true)}
            >
              Create user
            </Button>
          </>
        }
      />

      {(error || actionError) && (
        <Box sx={{ mb: 2 }}>
          <ErrorState
            message={error || actionError || "Request failed"}
            onRetry={() => {
              setActionError(null);
              void reload();
            }}
          />
        </Box>
      )}

      <SectionCard noPadding sx={{ mb: 3 }}>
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
            label="Role"
            value={role}
            onChange={(event) => setRole(event.target.value as Role | "")}
            sx={{ width: 160 }}
          >
            <MenuItem value="">All roles</MenuItem>
            {ROLES.map((option) => (
              <MenuItem key={option} value={option}>
                {titleCase(option)}
              </MenuItem>
            ))}
          </TextField>
          <TextField
            select
            size="small"
            label="State"
            value={active}
            onChange={(event) => setActive(event.target.value as typeof active)}
            sx={{ width: 150 }}
          >
            <MenuItem value="all">All accounts</MenuItem>
            <MenuItem value="active">Active only</MenuItem>
            <MenuItem value="inactive">Inactive only</MenuItem>
          </TextField>
        </Stack>

        {loading && !users ? (
          <LoadingState label="Loading users…" />
        ) : (users?.items.length ?? 0) === 0 ? (
          <EmptyState title="No users match" description="Adjust the search, role or account-state filter." />
        ) : (
          <Box sx={{ overflowX: "auto" }}>
            <Table size="small" sx={{ minWidth: 880 }}>
              <TableHead>
                <TableRow>
                  <TableCell>User</TableCell>
                  <TableCell>Role</TableCell>
                  <TableCell>State</TableCell>
                  <TableCell>Last sign-in</TableCell>
                  <TableCell>Created</TableCell>
                  <TableCell align="right">Active</TableCell>
                  <TableCell align="right">Actions</TableCell>
                </TableRow>
              </TableHead>
              <TableBody>
                {(users?.items ?? []).map((row) => {
                  const isSelf = row.id === currentUser?.id;
                  return (
                    <TableRow key={row.id} hover>
                      <TableCell>
                        <Typography sx={{ fontSize: 12.5, fontWeight: 600 }}>
                          {row.full_name || row.email}
                          {isSelf && (
                            <Typography component="span" sx={{ fontSize: 10.5, color: "text.secondary", ml: 1 }}>
                              you
                            </Typography>
                          )}
                        </Typography>
                        <Typography sx={{ fontSize: 10.5, color: "text.secondary" }}>{row.email}</Typography>
                      </TableCell>
                      <TableCell>
                        <Badge tone={row.role === "admin" ? "info" : "neutral"}>{titleCase(row.role)}</Badge>
                      </TableCell>
                      <TableCell>
                        <Badge tone={row.is_active ? "success" : "neutral"} dot>
                          {row.is_active ? "active" : "inactive"}
                        </Badge>
                      </TableCell>
                      <TableCell>
                        <Typography sx={{ fontSize: 11.5 }}>{relative(row.last_login_at)}</Typography>
                        <Typography sx={{ fontSize: 10.5, color: "text.secondary" }}>
                          {stamp(row.last_login_at)}
                        </Typography>
                      </TableCell>
                      <TableCell>
                        <Typography sx={{ fontSize: 11.5 }}>{relative(row.created_at)}</Typography>
                      </TableCell>
                      <TableCell align="right">
                        <Tooltip
                          title={
                            isSelf
                              ? "You cannot deactivate your own account."
                              : row.is_active
                                ? "Deactivate account"
                                : "Activate account"
                          }
                        >
                          <span>
                            <Switch
                              size="small"
                              checked={row.is_active}
                              disabled={isSelf}
                              onChange={() => void toggle(row)}
                              inputProps={{ "aria-label": `Toggle ${row.email}` }}
                            />
                          </span>
                        </Tooltip>
                      </TableCell>
                      <TableCell align="right">
                        <Tooltip title="Edit account">
                          <IconButton size="small" onClick={() => setEditing(row)} aria-label={`Edit ${row.email}`}>
                            <EditOutlinedIcon fontSize="small" />
                          </IconButton>
                        </Tooltip>
                      </TableCell>
                    </TableRow>
                  );
                })}
              </TableBody>
            </Table>
          </Box>
        )}
      </SectionCard>

      <Box sx={{ display: "grid", gridTemplateColumns: { xs: "1fr", md: "1fr 1fr" }, gap: 2 }}>
        {ROLES.map((roleName) => (
          <SectionCard key={roleName} title={titleCase(roleName)} subtitle={`${counts[roleName]} account(s)`}>
            <Typography sx={{ fontSize: 12, color: "text.secondary", lineHeight: 1.6 }}>
              {ROLE_NOTES[roleName]}
            </Typography>
          </SectionCard>
        ))}
      </Box>

      <Alert severity="info" sx={{ mt: 2, fontSize: 12 }}>
        The server enforces these roles with capability checks on every route. Hiding a control in the
        UI is only a convenience. The last active administrator cannot be demoted or deactivated.
      </Alert>

      <CreateUserDialog open={createOpen} onClose={() => setCreateOpen(false)} onCreated={reload} />
      <EditUserDialog user={editing} onClose={() => setEditing(null)} onSaved={reload} />
    </Box>
  );
}
