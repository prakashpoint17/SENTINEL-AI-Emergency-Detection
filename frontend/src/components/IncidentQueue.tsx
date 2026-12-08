import { Box, Stack, Typography } from "@mui/material";
import { tokens } from "../theme";
import { Tally } from "./Tally";

/**
 * Fixed dock, deliberately not a floating card: an unacknowledged incident
 * must never be scrollable out of sight. Incident data lands in milestone 3.
 */
export function IncidentQueue() {
  return (
    <Box
      component="aside"
      aria-label="Incident queue"
      sx={{
        width: 344,
        flex: "0 0 344px",
        borderLeft: "1px solid",
        borderColor: "divider",
        bgcolor: tokens.surface,
        display: "flex",
        flexDirection: "column",
        minHeight: 0,
        "@media (max-width: 1023px)": { display: "none" },
      }}
    >
      <Stack
        direction="row"
        alignItems="center"
        justifyContent="space-between"
        sx={{ px: 2, py: 1.5, borderBottom: "1px solid", borderColor: "divider" }}
      >
        <Stack direction="row" spacing={1} alignItems="center">
          <Tally state="idle" size={9} />
          <Typography sx={{ fontSize: 13, fontWeight: 600 }}>Incident queue</Typography>
        </Stack>
        <Typography
          sx={{
            fontFamily: '"IBM Plex Mono", ui-monospace, monospace',
            fontSize: 11,
            color: "text.secondary",
          }}
        >
          0 open
        </Typography>
      </Stack>

      <Box sx={{ flex: 1, overflowY: "auto", px: 2, py: 3 }}>
        <Typography sx={{ fontSize: 13, color: "text.primary" }}>
          No incidents. New detections appear here.
        </Typography>
        <Typography sx={{ fontSize: 12, color: "text.secondary", mt: 1 }}>
          The detection pipeline connects at milestone 3. Until then this dock stays empty by
          design, not by failure.
        </Typography>
      </Box>

      <Box sx={{ px: 2, py: 1.5, borderTop: "1px solid", borderColor: "divider" }}>
        <Typography
          sx={{
            fontFamily: '"IBM Plex Mono", ui-monospace, monospace',
            fontSize: 10.5,
            color: "text.secondary",
          }}
        >
          severity · critical / warning / info
        </Typography>
      </Box>
    </Box>
  );
}
