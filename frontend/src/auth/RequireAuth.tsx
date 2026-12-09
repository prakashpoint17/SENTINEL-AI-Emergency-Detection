import { Box, Button, Stack, Typography } from "@mui/material";
import type { ReactNode } from "react";
import { Link as RouterLink, Navigate, useLocation } from "react-router-dom";
import { useAuth } from "./AuthContext";
import { can, type Capability } from "./capabilities";
import { Tally } from "../components/Tally";
import { tokens } from "../theme";

export function RequireAuth({ children }: { children: ReactNode }) {
  const { status } = useAuth();
  const location = useLocation();

  if (status === "booting") {
    return (
      <Box
        sx={{
          height: "100vh",
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          gap: 1.5,
          bgcolor: tokens.paper,
        }}
      >
        <Tally state="idle" size={10} />
        <Typography
          sx={{
            fontFamily: '"IBM Plex Mono", ui-monospace, monospace',
            fontSize: 11,
            letterSpacing: "0.04em",
            color: "text.secondary",
          }}
        >
          CHECKING SESSION
        </Typography>
      </Box>
    );
  }

  if (status === "anonymous") {
    return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  }

  return <>{children}</>;
}

export function AccessDenied({ capability }: { capability: Capability }) {
  const { user } = useAuth();
  return (
    <Box sx={{ py: 8, maxWidth: 520 }}>
      <Tally state="degraded" size={12} />
      <Typography component="h1" sx={{ fontSize: 22, fontWeight: 700, mt: 2 }}>
        This area is outside your role
      </Typography>
      <Typography sx={{ fontSize: 13.5, color: "text.secondary", mt: 1 }}>
        Your account role is <strong>{user?.role ?? "unknown"}</strong>, which does not include the{" "}
        <code>{capability}</code> capability. Ask an administrator if you need access.
      </Typography>
      <Stack direction="row" spacing={1.5} sx={{ mt: 3 }}>
        <Button component={RouterLink} to="/" variant="contained">
          Back to overview
        </Button>
        <Button component={RouterLink} to="/profile" variant="outlined">
          Profile
        </Button>
      </Stack>
    </Box>
  );
}

export function RequireCapability({
  capability,
  children,
}: {
  capability: Capability;
  children: ReactNode;
}) {
  const { user } = useAuth();
  if (!can(user?.role, capability)) {
    return <AccessDenied capability={capability} />;
  }
  return <>{children}</>;
}
