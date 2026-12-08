import { Box, Button, Stack, Typography } from "@mui/material";
import { Tally, type TallyState } from "../components/Tally";
import { tokens } from "../theme";

const SEVERITIES: Array<{ state: TallyState; label: string; copy: string }> = [
  {
    state: "live",
    label: "Critical",
    copy: "Siren, push alert and Telegram at once. Requires acknowledgement.",
  },
  {
    state: "degraded",
    label: "Warning",
    copy: "Queued and pushed. Escalates to critical if unacknowledged.",
  },
  {
    state: "idle",
    label: "Info",
    copy: "Dashboard only. Kept for the record and for tuning.",
  },
];

export function Alerts() {
  return (
    <Box sx={{ display: "grid", gridTemplateColumns: { xs: "1fr", lg: "1.4fr 1fr" }, gap: 3 }}>
      <Box>
        <Typography sx={{ fontSize: 13, color: "text.secondary", mb: 1.5 }}>
          Alerts
        </Typography>
        <Box sx={{ border: "1px solid", borderColor: "divider", bgcolor: tokens.surface }}>
          <Box sx={{ px: 2, py: 5 }}>
            <Typography sx={{ fontSize: 14 }}>No alerts yet.</Typography>
            <Typography sx={{ fontSize: 12.5, color: "text.secondary", mt: 0.5 }}>
              Confirmed detections arrive here with their evidence clip. The alert pipeline is
              scheduled for milestone 5.
            </Typography>
          </Box>
        </Box>
      </Box>

      <Box>
        <Typography sx={{ fontSize: 13, color: "text.secondary", mb: 1.5 }}>
          Routing policy
        </Typography>
        <Box sx={{ border: "1px solid", borderColor: "divider", bgcolor: tokens.surface }}>
          {SEVERITIES.map((severity) => (
            <Stack
              key={severity.label}
              direction="row"
              spacing={1.5}
              sx={{ px: 2, py: 1.5, borderBottom: "1px solid", borderColor: "divider" }}
            >
              <Box sx={{ pt: "5px" }}>
                <Tally state={severity.state} size={9} label={severity.label} />
              </Box>
              <Box>
                <Typography sx={{ fontSize: 12.5, fontWeight: 600 }}>{severity.label}</Typography>
                <Typography sx={{ fontSize: 12, color: "text.secondary", mt: 0.25 }}>
                  {severity.copy}
                </Typography>
              </Box>
            </Stack>
          ))}
          <Box sx={{ px: 2, py: 1.5 }}>
            <Button size="small" disabled>
              Delivery channels — milestone 5
            </Button>
          </Box>
        </Box>
      </Box>
    </Box>
  );
}
