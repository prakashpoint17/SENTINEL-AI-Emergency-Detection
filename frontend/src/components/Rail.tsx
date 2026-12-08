import { Box, Stack } from "@mui/material";
import { NavLink } from "react-router-dom";
import { tokens } from "../theme";
import { Icon, type IconName } from "./Icon";

interface RailItem {
  to: string;
  label: string;
  icon: IconName;
  end?: boolean;
}

const ITEMS: RailItem[] = [
  { to: "/", label: "Wall", icon: "wall", end: true },
  { to: "/alerts", label: "Alerts", icon: "alerts" },
  { to: "/cameras", label: "Cameras", icon: "cameras" },
  { to: "/admin", label: "Admin", icon: "admin" },
];

export function Rail() {
  return (
    <Box
      component="nav"
      aria-label="Primary"
      sx={{
        width: 76,
        flex: "0 0 76px",
        bgcolor: tokens.ink,
        color: tokens.steel,
        display: "flex",
        flexDirection: "column",
        alignItems: "stretch",
        py: 2,
      }}
    >
      <Box sx={{ px: 2, pb: 3, color: "#FFFFFF" }}>
        <svg width="28" height="28" viewBox="0 0 28 28" aria-hidden="true">
          <rect x="3.5" y="3.5" width="21" height="21" fill="none" stroke="currentColor" strokeWidth="1.5" />
          <rect x="8" y="8" width="7" height="7" fill={tokens.signal} />
        </svg>
      </Box>

      <Stack spacing={0.5} sx={{ flex: 1 }}>
        {ITEMS.map((item) => (
          <Box
            key={item.to}
            component={NavLink}
            to={item.to}
            end={item.end}
            sx={{
              position: "relative",
              display: "flex",
              flexDirection: "column",
              alignItems: "center",
              gap: 0.75,
              py: 1.5,
              color: "inherit",
              textDecoration: "none",
              fontSize: 10,
              fontWeight: 500,
              letterSpacing: "0.01em",
              "&::before": {
                content: '""',
                position: "absolute",
                left: 0,
                top: 8,
                bottom: 8,
                width: 2,
                backgroundColor: "transparent",
              },
              "&:hover": { color: "#D8DDDF" },
              "&.active": { color: "#FFFFFF" },
              "&.active::before": { backgroundColor: tokens.signal },
              "&:focus-visible": {
                outline: `2px solid ${tokens.signal}`,
                outlineOffset: -2,
              },
            }}
          >
            <Icon name={item.icon} />
            {item.label}
          </Box>
        ))}
      </Stack>
    </Box>
  );
}
