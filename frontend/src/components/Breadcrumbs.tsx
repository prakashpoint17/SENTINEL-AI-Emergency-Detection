import { Box, Breadcrumbs as MuiBreadcrumbs, Link as MuiLink, Typography } from "@mui/material";
import { Link as RouterLink, useLocation } from "react-router-dom";

/** Human labels for the route segments that would otherwise read badly. */
const LABELS: Record<string, string> = {
  "": "Command centre",
  monitoring: "Live monitoring",
  cameras: "Cameras",
  health: "Health",
  camera: "Camera",
  incidents: "Incidents",
  alerts: "Alerts",
  responders: "Responders",
  responder: "Responder",
  workspace: "My assignments",
  analytics: "Analytics",
  reports: "Reports",
  models: "AI models",
  detection: "Detection",
  config: "Configuration",
  simulation: "Simulation",
  lab: "Simulation lab",
  admin: "Administration",
  users: "Users & roles",
  notifications: "Notifications",
  audit: "Audit log",
  settings: "Settings",
  profile: "Profile",
};

function labelFor(segment: string): string {
  const known = LABELS[segment.toLowerCase()];
  if (known) return known;
  // Looks like an id (uuid, hex, or long token): keep a short recognizable prefix.
  if (segment.length > 16 || /^[0-9a-f-]{8,}$/i.test(segment)) {
    return `#${segment.slice(0, 8)}`;
  }
  return segment
    .split(/[-_]/)
    .filter(Boolean)
    .map((word) => word.charAt(0).toUpperCase() + word.slice(1))
    .join(" ");
}

export function Breadcrumbs() {
  const { pathname } = useLocation();
  const segments = pathname.split("/").filter(Boolean);

  const crumbs = segments.map((segment, index) => ({
    label: labelFor(segment),
    to: "/" + segments.slice(0, index + 1).join("/"),
  }));

  return (
    <Box sx={{ mb: 2 }}>
      <MuiBreadcrumbs
        aria-label="Breadcrumb"
        separator="/"
        sx={{
          fontSize: 11.5,
          color: "text.secondary",
          "& .MuiBreadcrumbs-separator": { mx: 1, opacity: 0.5 },
        }}
      >
        <MuiLink
          component={RouterLink}
          to="/"
          underline="hover"
          color="inherit"
          sx={{ fontSize: 11.5 }}
        >
          Command centre
        </MuiLink>
        {crumbs.map((crumb, index) => {
          const last = index === crumbs.length - 1;
          return last ? (
            <Typography
              key={crumb.to}
              component="span"
              aria-current="page"
              sx={{ fontSize: 11.5, color: "text.primary", fontWeight: 600 }}
            >
              {crumb.label}
            </Typography>
          ) : (
            <MuiLink
              key={crumb.to}
              component={RouterLink}
              to={crumb.to}
              underline="hover"
              color="inherit"
              sx={{ fontSize: 11.5 }}
            >
              {crumb.label}
            </MuiLink>
          );
        })}
      </MuiBreadcrumbs>
    </Box>
  );
}

export default Breadcrumbs;
