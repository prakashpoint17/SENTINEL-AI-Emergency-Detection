import { useState, type FormEvent } from "react";
import {
  Alert,
  Avatar,
  Box,
  Button,
  Divider,
  Stack,
  TextField,
  Typography,
} from "@mui/material";
import LogoutRoundedIcon from "@mui/icons-material/LogoutRounded";
import LockOutlinedIcon from "@mui/icons-material/LockOutlined";
import { api, describeError } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { can } from "../auth/capabilities";
import Breadcrumbs from "../components/Breadcrumbs";
import { Badge, PageHeader, SectionCard } from "../components/ui";
import { relative, stamp, titleCase } from "../lib/format";
import { tokens } from "../theme";

const CAPABILITIES = [
  ["camera:read", "View cameras and live previews"],
  ["camera:write", "Register and edit cameras"],
  ["camera:delete", "Delete cameras"],
  ["incident:read", "View incidents and evidence"],
  ["incident:ack", "Acknowledge incidents"],
  ["incident:assign", "Assign incidents"],
  ["incident:escalate", "Escalate incidents"],
  ["incident:resolve", "Resolve incidents"],
  ["analytics:read", "View analytics and export reports"],
  ["admin:read", "View users, models and system health"],
  ["admin:write", "Manage users and send notification tests"],
] as const;

export function Profile() {
  const { user, signOut } = useAuth();
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  if (!user) return null;

  async function changePassword(event: FormEvent) {
    event.preventDefault();
    setError(null);
    setSuccess(null);
    if (newPassword.length < 8) {
      setError("The new password must be at least 8 characters.");
      return;
    }
    if (newPassword !== confirm) {
      setError("The new passwords do not match.");
      return;
    }
    setBusy(true);
    try {
      await api.post<void>("/auth/change-password", {
        current_password: currentPassword,
        new_password: newPassword,
      });
      setCurrentPassword("");
      setNewPassword("");
      setConfirm("");
      setSuccess("Password updated. Existing tokens remain valid until they expire.");
    } catch (caught) {
      setError(describeError(caught));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Box>
      <Breadcrumbs />
      <PageHeader
        title="Profile & security"
        description="Your account details, effective capabilities and password."
        actions={
          <Button
            size="small"
            variant="outlined"
            color="inherit"
            startIcon={<LogoutRoundedIcon />}
            onClick={() => void signOut()}
          >
            Sign out
          </Button>
        }
      />

      <Box sx={{ display: "grid", gridTemplateColumns: { xs: "1fr", lg: "1.15fr 1fr" }, gap: 3 }}>
        <Stack spacing={3}>
          <SectionCard>
            <Stack direction="row" spacing={2} alignItems="center" sx={{ mb: 2 }}>
              <Avatar
                sx={{
                  width: 56,
                  height: 56,
                  fontSize: 22,
                  fontWeight: 700,
                  bgcolor: tokens.ink,
                  color: "#fff",
                }}
              >
                {(user.full_name || user.email).charAt(0).toUpperCase()}
              </Avatar>
              <Box sx={{ minWidth: 0 }}>
                <Typography sx={{ fontSize: 18, fontWeight: 700 }}>{user.full_name || user.email}</Typography>
                <Typography sx={{ fontSize: 12, color: "text.secondary" }}>{user.email}</Typography>
                <Stack direction="row" spacing={0.75} sx={{ mt: 0.75 }}>
                  <Badge tone="info">{titleCase(user.role)}</Badge>
                  <Badge tone={user.is_active ? "success" : "neutral"} dot>
                    {user.is_active ? "active" : "inactive"}
                  </Badge>
                </Stack>
              </Box>
            </Stack>
            <Divider sx={{ mb: 1.5 }} />
            {[
              ["User ID", user.id],
              ["Last sign-in", user.last_login_at ? `${stamp(user.last_login_at)} (${relative(user.last_login_at)})` : "—"],
              ["Account created", `${stamp(user.created_at)} (${relative(user.created_at)})`],
            ].map(([label, value]) => (
              <Stack key={label} direction="row" spacing={2} sx={{ py: 0.6 }}>
                <Typography sx={{ width: 120, flex: "0 0 120px", fontSize: 11.5, color: "text.secondary" }}>
                  {label}
                </Typography>
                <Typography sx={{ fontSize: 12, wordBreak: "break-all" }}>{value}</Typography>
              </Stack>
            ))}
          </SectionCard>

          <SectionCard
            title="Change password"
            subtitle="The current password is required and checked server-side"
          >
            <Box component="form" onSubmit={changePassword} noValidate>
              <Stack spacing={2}>
                <TextField
                  label="Current password"
                  type="password"
                  size="small"
                  required
                  value={currentPassword}
                  onChange={(event) => setCurrentPassword(event.target.value)}
                  autoComplete="current-password"
                />
                <TextField
                  label="New password"
                  type="password"
                  size="small"
                  required
                  value={newPassword}
                  onChange={(event) => setNewPassword(event.target.value)}
                  inputProps={{ minLength: 8, maxLength: 64 }}
                  autoComplete="new-password"
                  helperText="At least 8 characters. The API hashes it with bcrypt."
                />
                <TextField
                  label="Confirm new password"
                  type="password"
                  size="small"
                  required
                  value={confirm}
                  onChange={(event) => setConfirm(event.target.value)}
                  autoComplete="new-password"
                />
                {error && (
                  <Alert severity="error" sx={{ fontSize: 12.5 }}>
                    {error}
                  </Alert>
                )}
                {success && (
                  <Alert severity="success" sx={{ fontSize: 12.5 }}>
                    {success}
                  </Alert>
                )}
                <Button
                  type="submit"
                  variant="contained"
                  startIcon={<LockOutlinedIcon />}
                  disabled={busy}
                  sx={{ alignSelf: "flex-start" }}
                >
                  {busy ? "Updating…" : "Update password"}
                </Button>
              </Stack>
            </Box>
          </SectionCard>
        </Stack>

        <Stack spacing={3}>
          <SectionCard title="Effective capabilities" subtitle={`Role: ${titleCase(user.role)}`}>
            <Stack spacing={0.75}>
              {CAPABILITIES.map(([capability, description]) => {
                const allowed = can(user.role, capability);
                return (
                  <Stack key={capability} direction="row" spacing={1.25} alignItems="flex-start">
                    <Box
                      sx={{
                        width: 8,
                        height: 8,
                        mt: "5px",
                        borderRadius: "50%",
                        flex: "0 0 8px",
                        bgcolor: allowed ? tokens.success : "#CBD5E1",
                      }}
                    />
                    <Box>
                      <Typography
                        sx={{
                          fontFamily: '"IBM Plex Mono", monospace',
                          fontSize: 11,
                          fontWeight: 600,
                          color: allowed ? "text.primary" : "text.secondary",
                        }}
                      >
                        {capability}
                      </Typography>
                      <Typography sx={{ fontSize: 11, color: "text.secondary" }}>{description}</Typography>
                    </Box>
                  </Stack>
                );
              })}
            </Stack>
            <Typography sx={{ fontSize: 11, color: "text.secondary", mt: 1.5 }}>
              This list mirrors the server's role table. The server remains the authority; it rejects
              any request your role does not allow even if a control is reachable.
            </Typography>
          </SectionCard>

          <SectionCard title="Session" subtitle="Bearer access token with refresh rotation">
            <Stack spacing={1}>
              <Typography sx={{ fontSize: 12, color: "text.secondary" }}>
                Tokens are kept in browser storage for this console and sent as an Authorization
                header. The WebSocket preview authenticates with its first message, so the token does
                not appear in request URLs.
              </Typography>
              <Typography sx={{ fontSize: 12, color: "text.secondary" }}>
                A failed refresh signs the console out and returns you to the login screen.
              </Typography>
              <Button
                size="small"
                variant="outlined"
                color="inherit"
                startIcon={<LogoutRoundedIcon />}
                onClick={() => void signOut()}
                sx={{ alignSelf: "flex-start", mt: 0.5 }}
              >
                Sign out of this device
              </Button>
            </Stack>
          </SectionCard>
        </Stack>
      </Box>
    </Box>
  );
}
