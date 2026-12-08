import { Box } from "@mui/material";
import { Outlet } from "react-router-dom";
import { IncidentQueue } from "../components/IncidentQueue";
import { Rail } from "../components/Rail";
import { TopBar } from "../components/TopBar";
import { tokens } from "../theme";

export function ConsoleLayout() {
  return (
    <Box sx={{ display: "flex", height: "100vh", overflow: "hidden", bgcolor: tokens.paper }}>
      <Rail />
      <Box sx={{ flex: 1, minWidth: 0, display: "flex", flexDirection: "column" }}>
        <TopBar />
        <Box component="main" sx={{ flex: 1, minHeight: 0, overflowY: "auto", px: 3, py: 3 }}>
          <Outlet />
        </Box>
      </Box>
      <IncidentQueue />
    </Box>
  );
}
