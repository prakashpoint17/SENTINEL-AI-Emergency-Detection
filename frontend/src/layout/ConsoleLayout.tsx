import { useEffect, useState } from "react";
import { Box, Drawer } from "@mui/material";
import { Outlet } from "react-router-dom";
import { IncidentQueue } from "../components/IncidentQueue";
import { Rail, RailContent } from "../components/Rail";
import { TopBar } from "../components/TopBar";
import { tokens } from "../theme";

const COLLAPSE_KEY = "sentinel.rail.collapsed";
const MOBILE_BREAKPOINT = 900;

export function ConsoleLayout() {
  const [collapsed, setCollapsed] = useState(
    () => localStorage.getItem(COLLAPSE_KEY) === "1",
  );
  const [mobileOpen, setMobileOpen] = useState(false);
  const [isMobile, setIsMobile] = useState(
    () => window.innerWidth < MOBILE_BREAKPOINT,
  );

  useEffect(() => {
    localStorage.setItem(COLLAPSE_KEY, collapsed ? "1" : "0");
  }, [collapsed]);

  useEffect(() => {
    const onResize = () => setIsMobile(window.innerWidth < MOBILE_BREAKPOINT);
    window.addEventListener("resize", onResize);
    return () => window.removeEventListener("resize", onResize);
  }, []);

  return (
    <Box
      sx={{ display: "flex", height: "100vh", overflow: "hidden", bgcolor: tokens.paper }}
    >
      {isMobile ? (
        <Drawer
          open={mobileOpen}
          onClose={() => setMobileOpen(false)}
          ModalProps={{ keepMounted: true }}
          PaperProps={{ sx: { bgcolor: tokens.ink, borderRight: "1px solid", borderColor: "divider" } }}
        >
          <RailContent
            collapsed={false}
            onNavigate={() => setMobileOpen(false)}
          />
        </Drawer>
      ) : (
        <Rail collapsed={collapsed} onToggle={() => setCollapsed((value) => !value)} />
      )}

      <Box sx={{ flex: 1, minWidth: 0, display: "flex", flexDirection: "column" }}>
        <TopBar onOpenMenu={isMobile ? () => setMobileOpen(true) : undefined} />
        <Box component="main" sx={{ flex: 1, minHeight: 0, overflowY: "auto", px: { xs: 2, md: 3 }, py: { xs: 2, md: 3 } }}>
          <Outlet />
        </Box>
      </Box>

      <Box sx={{ display: { xs: "none", xl: "block" } }}>
        <IncidentQueue />
      </Box>
    </Box>
  );
}
