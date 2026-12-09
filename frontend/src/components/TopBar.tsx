import { useEffect, useState } from "react";
import { Avatar, Badge as MuiBadge, Box, Button, Divider, IconButton, Stack, Typography } from "@mui/material";
import NotificationsNoneOutlinedIcon from "@mui/icons-material/NotificationsNoneOutlined";
import { Link as RouterLink, useLocation } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { useHealth } from "../api/useHealth";
import { useIncidents } from "../api/useIncidents";

const TITLES: Array<[RegExp, string]> = [
  [/^\/$/, "Command centre"],
  [/^\/monitoring/, "Live monitoring"],
  [/^\/cameras\/health/, "Camera health"],
  [/^\/cameras/, "Cameras"],
  [/^\/camera\//, "Camera detail"],
  [/^\/incidents\/[^/]+/, "Incident detail"],
  [/^\/incidents/, "Incidents"],
  [/^\/alerts/, "Alert centre"],
  [/^\/responders/, "Responders"],
  [/^\/responder\/workspace/, "My assignments"],
  [/^\/analytics/, "Analytics"],
  [/^\/reports/, "Reports"],
  [/^\/models/, "AI models"],
  [/^\/detection/, "Detection config"],
  [/^\/simulation/, "Simulation lab"],
  [/^\/admin\/users/, "Users & roles"],
  [/^\/admin\/notifications/, "Notifications"],
  [/^\/admin\/health/, "System health"],
  [/^\/admin\/audit/, "Audit log"],
  [/^\/admin\/settings/, "Settings"],
  [/^\/profile/, "Profile"],
];

function pageTitle(pathname: string): string {
  return TITLES.find(([pattern]) => pattern.test(pathname))?.[1] ?? "Control room";
}

function useClock(): string {
  const [now, setNow] = useState(() => new Date());
  useEffect(() => {
    const id = window.setInterval(() => setNow(new Date()), 1000);
    return () => window.clearInterval(id);
  }, []);
  const datePart = now.toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" });
  const timePart = now.toLocaleTimeString("en-GB", { hour12: false });
  return `${datePart}  ${timePart}`;
}

export function TopBar({ onOpenMenu }: { onOpenMenu?: () => void }) {
  const { user, signOut } = useAuth();
  const { pathname } = useLocation();
  const { online } = useHealth();
  const { incidents } = useIncidents({ active: true, limit: 20, pollMs: 15_000 });
  const clock = useClock();

  const statusCopy =
    online === null ? "Checking" : online ? "System online" : "API unreachable";

  return (
    <Box
      component="header"
      sx={{
        height: 60,
        flex: "0 0 60px",
        display: "flex",
        alignItems: "center",
        gap: { xs: 1.5, md: 2.5 },
        px: { xs: 2, md: 3 },
        borderBottom: "1px solid",
        borderColor: "divider",
        bgcolor: "#111923",
      }}
    >
      <Box sx={{ minWidth: 0, mr: "auto" }}>
        {onOpenMenu && (
          <Button
            size="small"
            color="inherit"
            onClick={onOpenMenu}
            aria-label="Open navigation"
            sx={{ minWidth: 0, px: 1, mr: 1 }}
          >
            Menu
          </Button>
        )}
        <Typography
          component="h1"
          noWrap
          sx={{ fontSize: 15, fontWeight: 600, lineHeight: 1.2 }}
        >
          {pageTitle(pathname)}
        </Typography>
        <Typography
          noWrap
          sx={{ fontSize: 10.5, color: "text.secondary", letterSpacing: "0.04em" }}
        >
          SENTINEL AI · CCTV EMERGENCY DETECTION
        </Typography>
      </Box>

      <Box
        sx={{
          display: { xs: "none", sm: "inline-flex" },
          alignItems: "center",
          gap: 1,
          px: 1.5,
          py: 0.5,
          borderRadius: "999px",
          bgcolor: online ? "rgba(34,197,94,0.12)" : online === false ? "rgba(239,68,68,0.12)" : "rgba(148,163,184,0.1)",
          border: `1px solid ${online ? "rgba(34,197,94,0.35)" : online === false ? "rgba(239,68,68,0.35)" : "rgba(148,163,184,0.25)"}`,
        }}
        title={
          online === null
            ? "Checking API and database"
            : online
              ? "API and database reachable"
              : "API unreachable"
        }
      >
        <Box
          component="span"
          aria-hidden="true"
          sx={{
            width: 8,
            height: 8,
            borderRadius: "50%",
            bgcolor: online ? "#22C55E" : online === false ? "#EF4444" : "#9AA9BA",
            boxShadow: online ? "0 0 8px rgba(34,197,94,0.65)" : undefined,
            flex: "0 0 auto",
          }}
        />
        <Typography
          noWrap
          sx={{
            fontSize: 12,
            fontWeight: 600,
            color: online ? "#4ADE80" : online === false ? "#FCA5A5" : "text.secondary",
          }}
        >
          {statusCopy}
        </Typography>
      </Box>

      <Typography
        sx={{
          fontFamily: '"IBM Plex Mono", ui-monospace, monospace',
          fontSize: 12,
          color: "text.secondary",
          fontVariantNumeric: "tabular-nums",
          display: { xs: "none", md: "block" },
          whiteSpace: "nowrap",
        }}
      >
        {clock}
      </Typography>

      <IconButton
        component={RouterLink}
        to="/alerts"
        size="small"
        aria-label="Active alerts"
        sx={{ color: "text.secondary", "&:hover": { color: "text.primary" } }}
      >
        <MuiBadge badgeContent={incidents.length || undefined} color="error" max={99}>
          <NotificationsNoneOutlinedIcon fontSize="small" />
        </MuiBadge>
      </IconButton>

      <Divider orientation="vertical" flexItem sx={{ display: { xs: "none", sm: "block" } }} />

      <Stack direction="row" spacing={1.25} alignItems="center">
        <Avatar
          component={RouterLink}
          to="/profile"
          sx={{
            width: 32,
            height: 32,
            bgcolor: "#1E293B",
            border: "1px solid #334155",
            color: "#F1F5F9",
            fontSize: 12,
            fontWeight: 700,
            textDecoration: "none",
          }}
        >
          {(user?.full_name || user?.email || "A").slice(0, 1).toUpperCase()}
        </Avatar>
        <Box sx={{ textAlign: "left", display: { xs: "none", lg: "block" } }}>
          <Typography noWrap sx={{ fontSize: 12.5, fontWeight: 600, lineHeight: 1.2 }}>
            {user?.full_name || user?.email}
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
