import { useState, type FormEvent } from "react";
import { Alert, Box, Button, Link, Stack, TextField, Typography } from "@mui/material";
import ArrowBackRoundedIcon from "@mui/icons-material/ArrowBackRounded";
import { Link as RouterLink } from "react-router-dom";
import { api, describeError } from "../api/client";
import { tokens } from "../theme";

interface ForgotResponse {
  status: string;
  detail: string;
  reset_token: string | null;
}

export function ForgotPassword() {
  const [email, setEmail] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<ForgotResponse | null>(null);

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      setResult(
        await api.post<ForgotResponse>("/auth/forgot-password", { email: email.trim() }),
      );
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
        <Typography sx={{ fontSize: 10.5, fontWeight: 700, letterSpacing: "0.12em", color: tokens.signal }}>
          ACCOUNT RECOVERY
        </Typography>
        <Typography component="h1" sx={{ fontSize: 26, fontWeight: 700, mt: 0.75 }}>
          Reset your password
        </Typography>
        <Typography sx={{ fontSize: 13, color: "text.secondary", mt: 0.75, mb: 3 }}>
          Enter the email on your control-room account. If the account exists, a short-lived reset
          link is issued.
        </Typography>

        {result ? (
          <Stack spacing={2}>
            <Alert severity="success" sx={{ fontSize: 12.5 }}>
              {result.detail}
            </Alert>
            {result.reset_token ? (
              <>
                <Alert severity="info" sx={{ fontSize: 12 }}>
                  Development mode returns the reset token directly instead of sending email.
                </Alert>
                <Button
                  component={RouterLink}
                  to={`/reset-password?token=${encodeURIComponent(result.reset_token)}`}
                  variant="contained"
                >
                  Continue to reset password
                </Button>
                <Typography
                  sx={{ fontFamily: '"IBM Plex Mono", ui-monospace, monospace', fontSize: 10, color: "text.secondary", wordBreak: "break-all" }}
                >
                  {result.reset_token}
                </Typography>
              </>
            ) : (
              <Typography sx={{ fontSize: 12, color: "text.secondary" }}>
                For security, the response is identical whether or not the address is registered.
              </Typography>
            )}
          </Stack>
        ) : (
          <Box component="form" onSubmit={onSubmit} noValidate>
            <Stack spacing={2}>
              <TextField
                label="Email"
                type="email"
                size="small"
                required
                value={email}
                onChange={(event) => setEmail(event.target.value)}
                autoComplete="username"
              />
              {error && (
                <Alert severity="error" sx={{ fontSize: 12.5 }}>
                  {error}
                </Alert>
              )}
              <Button type="submit" variant="contained" disabled={busy} sx={{ height: 40 }}>
                {busy ? "Issuing reset…" : "Issue reset link"}
              </Button>
            </Stack>
          </Box>
        )}
      </Box>
    </Box>
  );
}
