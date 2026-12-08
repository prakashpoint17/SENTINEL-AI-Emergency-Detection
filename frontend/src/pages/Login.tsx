import { useState, type FormEvent } from "react";
import { Box, Button, Stack, TextField, Typography } from "@mui/material";
import { Navigate, useLocation } from "react-router-dom";
import { ApiError } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { tokens } from "../theme";

const DEMO_ACCOUNTS = [
  { email: "admin@demo.local", role: "admin" },
  { email: "operator@demo.local", role: "operator" },
  { email: "responder@demo.local", role: "responder" },
];

export function Login() {
  const { status, signIn } = useAuth();
  const location = useLocation();
  const [email, setEmail] = useState("admin@demo.local");
  const [password, setPassword] = useState("ChangeMe123!");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const from = (location.state as { from?: string } | null)?.from ?? "/";

  if (status === "authenticated") {
    return <Navigate to={from} replace />;
  }

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await signIn(email, password);
    } catch (caught) {
      if (caught instanceof ApiError && caught.status === 401) {
        setError("Couldn't sign in. Check the email and password.");
      } else {
        setError(
          caught instanceof Error ? caught.message : "Couldn't sign in. Try again shortly.",
        );
      }
    } finally {
      setBusy(false);
    }
  }

  return (
    <Box
      sx={{
        minHeight: "100vh",
        bgcolor: tokens.paper,
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        px: 3,
        py: 6,
      }}
    >
      <Box component="div" sx={{ width: "100%", maxWidth: 392 }}>
        <Typography
          sx={{
            fontFamily: '"IBM Plex Mono", ui-monospace, monospace',
            fontSize: 10.5,
            letterSpacing: "0.14em",
            color: "text.secondary",
            mb: 4,
          }}
        >
          EMERGENCY DETECTOR
        </Typography>

        <Box
          className="tally-ignition"
          sx={{
            width: 44,
            height: 44,
            border: "1px solid",
            borderColor: tokens.ink,
            borderRadius: "2px",
            mb: 3,
          }}
          aria-hidden="true"
        />

        <Typography component="h1" sx={{ fontSize: 26, fontWeight: 600, letterSpacing: "-0.02em" }}>
          Control room sign-in
        </Typography>
        <Typography sx={{ fontSize: 13.5, color: "text.secondary", mt: 1, mb: 4 }}>
          Watches your camera feeds and routes confirmed emergencies to the people who can act.
        </Typography>

        <Box component="form" onSubmit={onSubmit} noValidate>
          <Stack spacing={2}>
            <TextField
              label="Email"
              type="email"
              autoComplete="username"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              size="small"
              fullWidth
              required
            />
            <TextField
              label="Password"
              type="password"
              autoComplete="current-password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              size="small"
              fullWidth
              required
            />

            {error && (
              <Typography role="alert" sx={{ fontSize: 12.5, color: "error.main" }}>
                {error}
              </Typography>
            )}

            <Button type="submit" variant="contained" disabled={busy} sx={{ height: 40 }}>
              {busy ? "Signing in…" : "Sign in"}
            </Button>
          </Stack>
        </Box>

        <Box sx={{ mt: 5, pt: 2.5, borderTop: "1px solid", borderColor: "divider" }}>
          <Typography sx={{ fontSize: 11, color: "text.secondary", mb: 1 }}>
            Seeded demo accounts — password ChangeMe123!
          </Typography>
          <Stack spacing={0.5}>
            {DEMO_ACCOUNTS.map((account) => (
              <Stack key={account.email} direction="row" alignItems="center" spacing={1}>
                <Typography
                  component="button"
                  type="button"
                  onClick={() => setEmail(account.email)}
                  sx={{
                    all: "unset",
                    cursor: "pointer",
                    fontFamily: '"IBM Plex Mono", ui-monospace, monospace',
                    fontSize: 11,
                    color: "text.primary",
                    "&:hover": { color: "error.main" },
                  }}
                >
                  {account.email}
                </Typography>
                <Typography
                  sx={{
                    fontFamily: '"IBM Plex Mono", ui-monospace, monospace',
                    fontSize: 10,
                    color: "text.secondary",
                  }}
                >
                  {account.role}
                </Typography>
              </Stack>
            ))}
          </Stack>
        </Box>
      </Box>
    </Box>
  );
}
