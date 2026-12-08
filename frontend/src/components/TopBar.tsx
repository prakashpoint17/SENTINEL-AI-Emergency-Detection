import { useEffect, useState } from "react";
import { Box, Button, Stack, Typography } from "@mui/material";
import { useLocation } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { useHealth } from "../api/useHealth";
import { tokens } from "../theme";
import { Tally } from "./Tally";

const TITLES: Array<[string, string]> = [
  ["/alerts", "Alerts"],
  ["/cameras", "Cameras"],
  ["/admin", "Admin"],
  ["/", "Camera wall"],
];

function pageTitle(pathname: string): string {
  const match = TITLES.find(([route]) =>
    route === "/" ? pathname === "/" : pathname.startsWith(route),
  );
  return match?.[1] ?? "Control room";
}

function useClock(): string {
  const [now, setNow] = useState(() => new Date());
  useEffect(() => {
    const id = window.setInterval(() => setNow(new Date()), 1000);
    return () => window.clearInterval(id);
  }, []);
  return now.toLocaleTimeString("en-GB", { hour12: false });
}

export function TopBar() {
  const { user, signOut } = useAuth();
  const { pathname } = useLocation();
  const { online } = useHealth();
  const clock = useClock();

  return (
    <Box
      component="header"
      sx={{
        height: 56,
        flex: "0 0 56px",
        display: "flex",
        alignItems: "center",
        gap: { xs: 1.5, md: 2 },
        px: { xs: 2, md: 3 },
        borderBottom: "1px solid",
        borderColor: "divider",
        bgcolor: tokens.surface,
      }}
    >
      <Typography
        component="h1"
        noWrap
        sx={{ fontSize: 15, fontWeight: 600, mr: "auto", minWidth: 0 }}
      >
        {pageTitle(pathname)}
      </Typography>

      <Stack
        direction="row"
        spacing={1}
        alignItems="center"
        title={
          online === null
            ? "Checking API"
            : online
              ? "API and database reachable"
              : "API unreachable"
        }
        sx={{ color: "text.secondary", display: { xs: "none", sm: "flex" } }}
      >
        <Tally state={online === null ? "idle" : online ? "live" : "degraded"} size={9} />
        <Typography noWrap sx={{ fontSize: 12 }}>
          {online === null ? "Checking" : online ? "Nominal" : "API down"}
        </Typography>
      </Stack>

      <Typography
        sx={{
          fontFamily: '"IBM Plex Mono", ui-monospace, monospace',
          fontSize: 12,
          color: "text.secondary",
          fontVariantNumeric: "tabular-nums",
        }}
      >
        {clock}
      </Typography>

      <Stack
        direction="row"
        spacing={1.5}
        alignItems="center"
        sx={{ pl: { xs: 1.5, md: 2 }, borderLeft: "1px solid", borderColor: "divider" }}
      >
        <Box sx={{ textAlign: "right", display: { xs: "none", lg: "block" } }}>
          <Typography noWrap sx={{ fontSize: 12.5, lineHeight: 1.2 }}>
            {user?.email}
          </Typography>
          <Typography
            sx={{ fontSize: 10.5, color: "text.secondary", textTransform: "capitalize" }}
          >
            {user?.role}
          </Typography>
        </Box>
        <Button
          size="small"
          color="inherit"
          onClick={() => void signOut()}
          sx={{ minWidth: 0, px: 1, whiteSpace: "nowrap", color: "text.secondary" }}
        >
          Sign out
        </Button>
      </Stack>
    </Box>
  );
}
