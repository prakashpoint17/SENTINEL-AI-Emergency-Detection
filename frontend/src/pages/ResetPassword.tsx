import { useState, type FormEvent } from "react";
import { Alert, Box, Button, Link, Stack, TextField, Typography } from "@mui/material";
import ArrowBackRoundedIcon from "@mui/icons-material/ArrowBackRounded";
import { Link as RouterLink, useSearchParams } from "react-router-dom";
import { api, describeError } from "../api/client";
import { tokens } from "../theme";

export function ResetPassword() {
  const [params] = useSearchParams();
  const [token, setToken] = useState(params.get("token") ?? "");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState(false);

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    if (password !== confirm) {
      setError("The two passwords do not match.");
      return;
    }
    setBusy(true);
    try {
      await api.post("/auth/reset-password", { token: token.trim(), new_password: password });
      setDone(true);
    } catch (caught) {
      setError(describeError(caught));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Box sx={{ minHeight: "100vh", bgcolor: tokens.paper, display: "flex", alignItems: "center", justifyContent: "center", px: 2 }}>
      <Box sx={{ width: "100%", maxWidth: 420 }}>
        <Link
          component={RouterLink}
          to="/login"
          underline="hover"
          sx={{ display: "inline-flex", alignItems: "center", gap: 0.5, fontSize: 12, color: "text.secondary", mb: 3 }}
        >
          <ArrowBackRoundedIcon sx={{ fontSize: 16 }} /> Back to sign in
        </Link>

        {done ? (
          <Stack spacing={2}>
            <Alert severity="success" sx={{ fontSize: 13 }}>
              Password updated. You can sign in with the new password now.
            </Alert>
            <Button component={RouterLink} to="/login" variant="contained">
              Sign in
            </Button>
          </Stack>
        ) : (
          <>
            <Typography sx={{ fontSize: 10.5, fontWeight: 700, letterSpacing: "0.12em", color: tokens.signal }}>
              RESET PASSWORD
            </Typography>
            <Typography component="h1" sx={{ fontSize: 26, fontWeight: 700, mt: 0.75 }}>
              Choose a new password
            </Typography>
            <Typography sx={{ fontSize: 13, color: "text.secondary", mt: 0.75, mb: 3 }}>
              Reset tokens are single-use and expire after 30 minutes.
            </Typography>
            <Box component="form" onSubmit={onSubmit} noValidate>
              <Stack spacing={2}>
                <TextField
                  label="Reset token"
                  size="small"
                  required
                  value={token}
                  onChange={(event) => setToken(event.target.value)}
                  helperText="Paste the token from the reset link if it is not filled in."
                />
                <TextField
                  label="New password"
                  type="password"
                  size="small"
                  required
                  value={password}
                  onChange={(event) => setPassword(event.target.value)}
                  inputProps={{ minLength: 8 }}
                  autoComplete="new-password"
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
                <Button type="submit" variant="contained" disabled={busy} sx={{ height: 40 }}>
                  {busy ? "Updating…" : "Update password"}
                </Button>
              </Stack>
            </Box>
          </>
        )}
      </Box>
    </Box>
  );
}
