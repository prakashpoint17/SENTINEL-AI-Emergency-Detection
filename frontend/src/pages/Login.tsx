import { useState, type FormEvent } from "react";
import {
  Alert,
  Box,
  Button,
  Divider,
  Link,
  Stack,
  TextField,
  Typography,
} from "@mui/material";
import ShieldOutlinedIcon from "@mui/icons-material/ShieldOutlined";
import MonitorHeartOutlinedIcon from "@mui/icons-material/MonitorHeartOutlined";
import BoltOutlinedIcon from "@mui/icons-material/BoltOutlined";
import { Link as RouterLink, Navigate, useLocation } from "react-router-dom";
import { ApiError } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { tokens } from "../theme";

const DEMO_ACCOUNTS = [
  { email: "admin@demo.local", role: "Administrator", note: "full control" },
  { email: "operator@demo.local", role: "Operator", note: "triage & dispatch" },
  { email: "responder@demo.local", role: "Responder", note: "assigned incidents" },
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
        setError(caught instanceof Error ? caught.message : "Couldn't sign in. Try again shortly.");
      }
    } finally {
      setBusy(false);
    }
  }

  return (
    <Box sx={{ minHeight: "100vh", bgcolor: tokens.paper, display: "flex" }}>
      <Box
        sx={{
          display: { xs: "none", lg: "flex" },
          width: "44%",
          maxWidth: 620,
          bgcolor: tokens.ink,
          color: "#FFFFFF",
          flexDirection: "column",
          justifyContent: "space-between",
          px: 6,
          py: 6,
        }}
      >
        <Box>
          <Stack direction="row" alignItems="center" spacing={1.5}>
            <Box
              sx={{
                width: 42,
                height: 42,
                borderRadius: 1.5,
                bgcolor: tokens.signal,
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                fontWeight: 800,
                fontSize: 20,
              }}
            >
              S
            </Box>
            <Box>
              <Typography sx={{ fontSize: 17, fontWeight: 700, letterSpacing: "0.02em" }}>
                SENTINEL AI
              </Typography>
              <Typography sx={{ fontSize: 10, letterSpacing: "0.12em", color: "#8296B2", textTransform: "uppercase" }}>
                Emergency command centre
              </Typography>
            </Box>
          </Stack>

          <Typography sx={{ fontSize: 34, fontWeight: 700, lineHeight: 1.15, letterSpacing: "-0.03em", mt: 8 }}>
            See the emergency.
            <br />
            Verify it.
            <br />
            <Box component="span" sx={{ color: "#FCA5A5" }}>
              Act on it.
            </Box>
          </Typography>
          <Typography sx={{ fontSize: 14, color: "#A9B8CC", mt: 2.5, maxWidth: 440, lineHeight: 1.6 }}>
            AI detection watches every feed. Temporal verification and evidence review keep false
            alarms out of the queue, so your team only responds to incidents worth responding to.
          </Typography>
        </Box>

        <Box>
          {[
            { icon: BoltOutlinedIcon, title: "Five detection modules", copy: "Fire, smoke, falls, violence, accidents and crowd anomalies." },
            { icon: MonitorHeartOutlinedIcon, title: "Live camera health", copy: "Frame rate, reconnects and source errors monitored per camera." },
            { icon: ShieldOutlinedIcon, title: "Role-based control", copy: "Server-enforced capabilities for operators, responders and admins." },
          ].map(({ icon: Icon, title, copy }) => (
            <Stack key={title} direction="row" spacing={1.5} sx={{ mb: 2.25 }}>
              <Box
                sx={{
                  width: 34,
                  height: 34,
                  flex: "0 0 34px",
                  borderRadius: 1,
                  bgcolor: "rgba(255,255,255,0.08)",
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                  color: "#E2E8F0",
                }}
              >
                <Icon sx={{ fontSize: 18 }} />
              </Box>
              <Box>
                <Typography sx={{ fontSize: 12.5, fontWeight: 600 }}>{title}</Typography>
                <Typography sx={{ fontSize: 11.5, color: "#93A4BA" }}>{copy}</Typography>
              </Box>
            </Stack>
          ))}
        </Box>
      </Box>

      <Box
        sx={{
          flex: 1,
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          px: { xs: 2.5, sm: 5 },
          py: 6,
        }}
      >
        <Box sx={{ width: "100%", maxWidth: 400 }}>
          <Typography sx={{ fontSize: 10.5, fontWeight: 700, letterSpacing: "0.14em", color: tokens.signal }}>
            AUTHORISED PERSONNEL
          </Typography>
          <Typography component="h1" sx={{ fontSize: 28, fontWeight: 700, letterSpacing: "-0.02em", mt: 1 }}>
            Sign in
          </Typography>
          <Typography sx={{ fontSize: 13.5, color: "text.secondary", mt: 0.75, mb: 3.5 }}>
            Use your control-room credentials to open the console.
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
              <Box>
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
                <Box sx={{ textAlign: "right", mt: 0.75 }}>
                  <Link
                    component={RouterLink}
                    to="/forgot-password"
                    underline="hover"
                    sx={{ fontSize: 11.5, color: "text.secondary" }}
                  >
                    Forgot password?
                  </Link>
                </Box>
              </Box>

              {error && (
                <Alert severity="error" sx={{ fontSize: 12.5 }}>
                  {error}
                </Alert>
              )}

              <Button type="submit" variant="contained" disabled={busy} sx={{ height: 42 }}>
                {busy ? "Signing in…" : "Enter command centre"}
              </Button>
            </Stack>
          </Box>

          <Divider sx={{ my: 3.5 }}>
            <Typography sx={{ fontSize: 10.5, color: "text.secondary", px: 1 }}>DEMO ACCOUNTS</Typography>
          </Divider>

          <Stack spacing={1}>
            {DEMO_ACCOUNTS.map((account) => (
              <Stack
                key={account.email}
                component="button"
                type="button"
                onClick={() => setEmail(account.email)}
                direction="row"
                alignItems="center"
                spacing={1}
                sx={{
                  border: "1px solid",
                  borderColor: email === account.email ? tokens.ink : "divider",
                  bgcolor: "#FFFFFF",
                  borderRadius: 1.5,
                  px: 1.5,
                  py: 1,
                  cursor: "pointer",
                  textAlign: "left",
                  "&:hover": { borderColor: tokens.steel },
                }}
              >
                <Box sx={{ flex: 1, minWidth: 0 }}>
                  <Typography sx={{ fontSize: 12, fontWeight: 600 }} noWrap>
                    {account.email}
                  </Typography>
                  <Typography sx={{ fontSize: 10.5, color: "text.secondary" }}>
                    {account.role} · {account.note}
                  </Typography>
                </Box>
                <Typography sx={{ fontSize: 10.5, color: "text.secondary" }}>use</Typography>
              </Stack>
            ))}
          </Stack>
          <Typography sx={{ fontSize: 10.5, color: "text.secondary", mt: 1.5 }}>
            Seeded demo accounts use the development password <strong>ChangeMe123!</strong>.
          </Typography>
        </Box>
      </Box>
    </Box>
  );
}
