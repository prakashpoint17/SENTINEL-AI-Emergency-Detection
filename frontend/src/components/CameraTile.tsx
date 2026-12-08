import { Box, Stack, Typography } from "@mui/material";
import type { Camera } from "../api/types";
import { tokens } from "../theme";
import { Tally } from "./Tally";

const MODULE_LABELS: Record<string, string> = {
  fire_smoke: "fire",
  fall: "fall",
  accident: "accident",
  panic: "panic",
  violence: "violence",
};

function hostOf(url: string | null): string {
  if (!url) return "device input";
  try {
    return new URL(url.replace(/^rtsp/, "http")).host;
  } catch {
    return url;
  }
}

export function CameraTile({ camera }: { camera: Camera }) {
  const activeModules = Object.entries(camera.modules)
    .filter(([, enabled]) => enabled)
    .map(([key]) => MODULE_LABELS[key] ?? key);

  return (
    <Box
      component="article"
      sx={{
        border: "1px solid",
        borderColor: "divider",
        borderRadius: "2px",
        bgcolor: tokens.surface,
        overflow: "hidden",
      }}
    >
      <Box
        sx={{
          position: "relative",
          aspectRatio: "16 / 9",
          bgcolor: tokens.ink,
          color: "#8A959C",
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          flexDirection: "column",
          gap: 0.75,
        }}
      >
        <Stack
          direction="row"
          spacing={0.75}
          alignItems="center"
          sx={{ position: "absolute", top: 8, left: 10, color: "#D8DDDF" }}
        >
          <Tally
            state={camera.is_enabled ? "idle" : "offline"}
            size={8}
            label={camera.is_enabled ? "enabled, no feed" : "disabled"}
          />
          <Typography
            sx={{
              fontFamily: '"IBM Plex Mono", ui-monospace, monospace',
              fontSize: 10,
              letterSpacing: "0.02em",
            }}
          >
            {camera.name}
          </Typography>
        </Stack>

        <Typography
          sx={{
            fontFamily: '"IBM Plex Mono", ui-monospace, monospace',
            fontSize: 10.5,
            letterSpacing: "0.06em",
          }}
        >
          {camera.is_enabled ? "PREVIEW PENDING" : "DISABLED"}
        </Typography>
        <Typography sx={{ fontSize: 11, color: "#63707A" }}>
          ingestion arrives in milestone 2
        </Typography>
      </Box>

      <Box sx={{ px: 1.5, py: 1.25 }}>
        <Stack direction="row" alignItems="baseline" spacing={1}>
          <Typography sx={{ fontSize: 13, fontWeight: 600 }} noWrap>
            {camera.name}
          </Typography>
          <Typography
            sx={{
              fontFamily: '"IBM Plex Mono", ui-monospace, monospace',
              fontSize: 10.5,
              color: "text.secondary",
              ml: "auto",
            }}
          >
            {camera.fps_target} fps
          </Typography>
        </Stack>

        <Typography
          sx={{
            fontFamily: '"IBM Plex Mono", ui-monospace, monospace',
            fontSize: 11,
            color: "text.secondary",
            mt: 0.25,
          }}
          noWrap
        >
          {[camera.location, camera.floor && `L${camera.floor}`, camera.zone]
            .filter(Boolean)
            .join(" · ") || "unassigned"}
        </Typography>

        <Stack direction="row" spacing={1.5} sx={{ mt: 0.75, color: "text.secondary" }}>
          <Typography
            sx={{ fontFamily: '"IBM Plex Mono", ui-monospace, monospace', fontSize: 10.5 }}
            noWrap
          >
            {hostOf(camera.stream_url)}
          </Typography>
          <Typography sx={{ fontSize: 10.5, ml: "auto", textTransform: "lowercase" }} noWrap>
            {activeModules.length ? activeModules.join(", ") : "no modules"}
          </Typography>
        </Stack>
      </Box>
    </Box>
  );
}
