import { useMemo } from "react";
import { Avatar, Box, IconButton, Stack, Tooltip, Typography } from "@mui/material";
import SpaceDashboardOutlinedIcon from "@mui/icons-material/SpaceDashboardOutlined";
import VideocamOutlinedIcon from "@mui/icons-material/VideocamOutlined";
import EmergencyOutlinedIcon from "@mui/icons-material/EmergencyOutlined";
import NotificationsActiveOutlinedIcon from "@mui/icons-material/NotificationsActiveOutlined";
import CameraOutdoorOutlinedIcon from "@mui/icons-material/CameraOutdoorOutlined";
import MonitorHeartOutlinedIcon from "@mui/icons-material/MonitorHeartOutlined";
import GroupsOutlinedIcon from "@mui/icons-material/GroupsOutlined";
import MemoryOutlinedIcon from "@mui/icons-material/MemoryOutlined";
import InsightsOutlinedIcon from "@mui/icons-material/InsightsOutlined";
import ManageAccountsOutlinedIcon from "@mui/icons-material/ManageAccountsOutlined";
import NotificationsNoneOutlinedIcon from "@mui/icons-material/NotificationsNoneOutlined";
import HistoryOutlinedIcon from "@mui/icons-material/HistoryOutlined";
import SettingsOutlinedIcon from "@mui/icons-material/SettingsOutlined";
import ScienceOutlinedIcon from "@mui/icons-material/ScienceOutlined";
import AssignmentIndOutlinedIcon from "@mui/icons-material/AssignmentIndOutlined";
import ChevronLeftRoundedIcon from "@mui/icons-material/ChevronLeftRounded";
import ChevronRightRoundedIcon from "@mui/icons-material/ChevronRightRounded";
import OpenInNewRoundedIcon from "@mui/icons-material/OpenInNewRounded";
import ShieldOutlinedIcon from "@mui/icons-material/ShieldOutlined";
import { Link as RouterLink, useLocation } from "react-router-dom";
import type { SvgIconComponent } from "@mui/icons-material";
import { useAuth } from "../auth/AuthContext";
import { can, type Capability } from "../auth/capabilities";
import { useIncidents } from "../api/useIncidents";
import { tokens } from "../theme";

interface NavItem {
  to: string;
  label: string;
  icon: SvgIconComponent;
  capability?: Capability;
  end?: boolean;
  newTab?: boolean;
}

interface NavGroup {
  label?: string;
  items: NavItem[];
}

const GROUPS: NavGroup[] = [
  {
    items: [
      { to: "/", label: "Overview", icon: SpaceDashboardOutlinedIcon, end: true },
      { to: "/monitoring", label: "Live Monitoring", icon: VideocamOutlinedIcon, capability: "camera:read" },
      { to: "/incidents", label: "Incidents", icon: EmergencyOutlinedIcon, capability: "incident:read" },
      { to: "/alerts", label: "Alert Centre", icon: NotificationsActiveOutlinedIcon, capability: "incident:read" },
      { to: "/responder/workspace", label: "My assignments", icon: AssignmentIndOutlinedIcon, capability: "incident:read" },
    ],
  },
  {
    label: "Operations",
    items: [
      { to: "/cameras", label: "Cameras", icon: CameraOutdoorOutlinedIcon, capability: "camera:read" },
      { to: "/cameras/health", label: "Camera Health", icon: MonitorHeartOutlinedIcon, capability: "camera:read" },
      { to: "/responders", label: "Responders", icon: GroupsOutlinedIcon, capability: "incident:assign" },
    ],
  },
  {
    label: "Intelligence",
    items: [
      { to: "/models", label: "AI Models", icon: MemoryOutlinedIcon, capability: "admin:read" },
      { to: "/analytics", label: "Analytics", icon: InsightsOutlinedIcon, capability: "analytics:read" },
      { to: "/simulation/lab", label: "Simulation lab", icon: ScienceOutlinedIcon, capability: "camera:write", newTab: true },
      { to: "/detection/config", label: "Detection Config", icon: SettingsOutlinedIcon, capability: "admin:read" },
    ],
  },
  {
    label: "Administration",
    items: [
      { to: "/admin/users", label: "Users & Roles", icon: ManageAccountsOutlinedIcon, capability: "admin:read" },
      { to: "/admin/notifications", label: "Notifications", icon: NotificationsNoneOutlinedIcon, capability: "admin:read" },
      { to: "/admin/health", label: "System Health", icon: MonitorHeartOutlinedIcon, capability: "admin:read" },
      { to: "/admin/audit", label: "Audit Logs", icon: HistoryOutlinedIcon, capability: "admin:read" },
      { to: "/admin/settings", label: "Settings", icon: SettingsOutlinedIcon, capability: "admin:read" },
    ],
  },
];

function isActive(pathname: string, item: NavItem): boolean {
  if (item.end) return pathname === item.to;
  // Handle parametric routes like /camera/:cameraId
  if (item.to.startsWith("/:") || item.to.includes("/:")) {
    const basePath = item.to.split("/:")[0];
    return pathname.startsWith(basePath + "/") || pathname === basePath;
  }
  if (item.to === "/cameras") {
    return pathname === "/cameras" || (pathname.startsWith("/cameras/") && pathname !== "/cameras/health");
  }
  return pathname === item.to || pathname.startsWith(`${item.to}/`);
}

export function RailContent({
  collapsed,
  onToggle,
  onNavigate,
}: {
  collapsed: boolean;
  onToggle?: () => void;
  onNavigate?: () => void;
}) {
  const { user } = useAuth();
  const { pathname } = useLocation();
  const { incidents, summary } = useIncidents({ active: true, limit: 50, pollMs: 15_000 });
  const activeCount = summary?.active ?? incidents.length;
  const criticalCount = summary?.open_by_severity.critical ?? incidents.filter((i) => i.severity === "critical").length;

  const groups = useMemo(
    () =>
      GROUPS.map((group) => ({
        ...group,
        items: group.items.filter((item) => !item.capability || can(user?.role, item.capability)),
      })).filter((group) => group.items.length > 0),
    [user?.role],
  );

  return (
    <Box
      component="nav"
      aria-label="Primary navigation"
      sx={{
        width: collapsed ? 76 : 248,
        flex: "0 0 auto",
        bgcolor: "#101722",
        borderRight: "1px solid #273443",
        color: "#CBD5E1",
        display: "flex",
        flexDirection: "column",
        height: "100%",
        overflow: "hidden",
      }}
    >
      <Stack
        direction="row"
        alignItems="center"
        spacing={1.25}
        sx={{ px: collapsed ? 1.75 : 2, height: 68, flex: "0 0 68px", borderBottom: "1px solid #273443" }}
      >
        <Box
          sx={{
            width: 36,
            height: 36,
            flex: "0 0 36px",
            borderRadius: 2,
            background: "linear-gradient(135deg, #EF4444 0%, #B91C1C 100%)",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            color: "#fff",
            boxShadow: "0 2px 10px rgba(239,68,68,0.35)",
          }}
        >
          <ShieldOutlinedIcon sx={{ fontSize: 20 }} />
        </Box>
        {!collapsed && (
          <Box sx={{ minWidth: 0 }}>
            <Typography sx={{ color: "#F1F5F9", fontSize: 15, fontWeight: 700, letterSpacing: "0.01em", lineHeight: 1.15 }}>
              Sentinel AI
            </Typography>
            <Typography
              sx={{
                color: "#9AA9BA",
                fontSize: 10.5,
                fontWeight: 500,
                whiteSpace: "nowrap",
              }}
            >
              CCTV Emergency Detection
            </Typography>
          </Box>
        )}
      </Stack>

      <Box sx={{ flex: 1, overflowY: "auto", py: 1.5 }}>
        {groups.map((group, index) => (
          <Box key={group.label ?? index} sx={{ mb: 1 }}>
            {group.label && !collapsed && (
              <Typography
                sx={{
                  px: 2.5,
                  pt: index === 0 ? 0.5 : 1.5,
                  pb: 0.75,
                  fontSize: 9.5,
                  fontWeight: 700,
                  letterSpacing: "0.1em",
                  textTransform: "uppercase",
                  color: "#6B7E99",
                }}
              >
                {group.label}
              </Typography>
            )}
            {group.label && collapsed && (
              <Box sx={{ mx: 2, my: 1, borderTop: "1px solid rgba(255,255,255,0.08)" }} />
            )}
            {group.items.map((item) => {
              const active = isActive(pathname, item);
              const Icon = item.icon;
              const badgeCount =
                item.to === "/incidents" ? activeCount : item.to === "/alerts" ? criticalCount : 0;
              const link = item.newTab ? (
                <Box
                  key={item.to}
                  component="a"
                  href={item.to}
                  target="_blank"
                  rel="noopener noreferrer"
                  onClick={onNavigate}
                  sx={{
                    position: "relative",
                    display: "flex",
                    alignItems: "center",
                    gap: 1.5,
                    height: 38,
                    mx: collapsed ? 1.5 : 1.25,
                    px: collapsed ? 1.1 : 1.25,
                    borderRadius: 1.5,
                    color: "#9AA9BA",
                    textDecoration: "none",
                    fontSize: 13,
                    fontWeight: 500,
                    border: "1px solid transparent",
                    "&:hover": { bgcolor: "rgba(255,255,255,0.05)", color: "#FFFFFF" },
                  }}
                >
                  <Icon sx={{ fontSize: 18, flex: "0 0 auto" }} />
                  {!collapsed && (
                    <Box
                      component="span"
                      sx={{
                        flex: 1,
                        minWidth: 0,
                        overflow: "hidden",
                        textOverflow: "ellipsis",
                        whiteSpace: "nowrap",
                      }}
                    >
                      {item.label}
                    </Box>
                  )}
                  {!collapsed && <OpenInNewRoundedIcon sx={{ fontSize: 14, opacity: 0.7 }} />}
                </Box>
              ) : (
                <Box
                  key={item.to}
                  component={RouterLink}
                  to={item.to}
                  onClick={onNavigate}
                  aria-current={active ? "page" : undefined}
                  sx={{
                    position: "relative",
                    display: "flex",
                    alignItems: "center",
                    gap: 1.5,
                    height: 38,
                    mx: collapsed ? 1.5 : 1.25,
                    px: collapsed ? 1.1 : 1.25,
                    borderRadius: 1.5,
                    color: active ? "#FFFFFF" : "#9AA9BA",
                    textDecoration: "none",
                    fontSize: 13,
                    fontWeight: active ? 600 : 500,
                    background: active
                      ? "linear-gradient(90deg, rgba(239,68,68,0.22) 0%, rgba(239,68,68,0.06) 100%)"
                      : "transparent",
                    border: active ? "1px solid rgba(239,68,68,0.35)" : "1px solid transparent",
                    "&:hover": { bgcolor: active ? undefined : "rgba(255,255,255,0.05)", color: "#FFFFFF" },
                  }}
                >
                  <Icon sx={{ fontSize: 18, flex: "0 0 auto", color: active ? "#FCA5A5" : "inherit" }} />
                  {!collapsed && (
                    <Box
                      component="span"
                      sx={{
                        flex: 1,
                        minWidth: 0,
                        overflow: "hidden",
                        textOverflow: "ellipsis",
                        whiteSpace: "nowrap",
                      }}
                    >
                      {item.label}
                    </Box>
                  )}
                  {!collapsed && badgeCount > 0 && (
                    <Box
                      component="span"
                      sx={{
                        px: 0.75,
                        minWidth: 20,
                        height: 18,
                        borderRadius: 99,
                        bgcolor: tokens.signal,
                        color: "#FFFFFF",
                        fontSize: 10.5,
                        fontWeight: 700,
                        display: "inline-flex",
                        alignItems: "center",
                        justifyContent: "center",
                      }}
                    >
                      {badgeCount}
                    </Box>
                  )}
                </Box>
              );
              return collapsed ? (
                <Tooltip key={item.to} title={item.label} placement="right">
                  {link}
                </Tooltip>
              ) : (
                link
              );
            })}
          </Box>
        ))}
      </Box>

      <Box sx={{ borderTop: "1px solid rgba(255,255,255,0.08)", p: 1.5 }}>
        {onToggle && (
          <Stack direction="row" alignItems="center" spacing={1} sx={{ mb: user ? 1 : 0 }}>
            <IconButton
              size="small"
              onClick={onToggle}
              aria-label={collapsed ? "Expand navigation" : "Collapse navigation"}
              sx={{
                color: "#A8B7CB",
                border: "1px solid rgba(255,255,255,0.12)",
                borderRadius: 1,
                "&:hover": { color: "#fff", bgcolor: "rgba(255,255,255,0.06)" },
              }}
            >
              {collapsed ? <ChevronRightRoundedIcon fontSize="small" /> : <ChevronLeftRoundedIcon fontSize="small" />}
            </IconButton>
            {!collapsed && (
              <Typography sx={{ fontSize: 11, color: "#8194AE" }}>Collapse</Typography>
            )}
          </Stack>
        )}
        {user && (
          <Stack direction="row" alignItems="center" spacing={1} sx={{ px: collapsed ? 0 : 0.5 }}>
            <Avatar
              sx={{ width: 30, height: 30, fontSize: 12, bgcolor: "#25395A", color: "#fff" }}
            >
              {(user.full_name || user.email).charAt(0).toUpperCase()}
            </Avatar>
            {!collapsed && (
              <Box sx={{ minWidth: 0 }}>
                <Typography noWrap sx={{ color: "#E2E8F0", fontSize: 12, fontWeight: 600 }}>
                  {user.full_name || user.email}
                </Typography>
                <Typography sx={{ color: "#8194AE", fontSize: 10.5, textTransform: "capitalize" }}>
                  {user.role}
                </Typography>
              </Box>
            )}
          </Stack>
        )}
      </Box>
    </Box>
  );
}

export function Rail({ collapsed, onToggle }: { collapsed: boolean; onToggle: () => void }) {
  return <RailContent collapsed={collapsed} onToggle={onToggle} />;
}
