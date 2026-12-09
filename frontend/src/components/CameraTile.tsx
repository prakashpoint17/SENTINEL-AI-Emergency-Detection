import { useEffect, useState } from "react";
import { Box, Stack, Typography } from "@mui/material";
import { tokenStore } from "../api/client";
import type { Camera } from "../api/types";
import { tokens } from "../theme";
import { Tally, type TallyState } from "./Tally";

const MODULE_LABELS: Record<string, string> = {
  fire_smoke: "fire",
  fall: "fall",
  accident: "accident",
  panic: "panic",
  violence: "violence",
};

const STATE_COPY: Record<string, string> = {
  starting: "CONNECTING",
  live: "LIVE",
  reconnecting: "RECONNECTING",
  ended: "CLIP ENDED",
  error: "SOURCE ERROR",
  idle: "IDLE",
  disabled: "DISABLED",
  stopped: "STOPPED",
};

const STATE_TALLY: Record<string, TallyState> = {
  live: "live",
  reconnecting: "degraded",
  error: "degraded",
  disabled: "offline",
  ended: "offline",
  stopped: "offline",
  idle: "idle",
  starting: "idle",
};

function hostOf(url: string | null): string {
  if (!url) return "device input";
  try {
    return new URL(url.replace(/^rtsp/, "http")).host;
  } catch {
    return url;
  }
}

function usePreview(cameraId: string, enabled: boolean) {
  const [frameUrl, setFrameUrl] = useState<string | null>(null);
  const [state, setState] = useState<string>(enabled ? "starting" : "disabled");

  useEffect(() => {
    if (!enabled) {
      setState("disabled");
      setFrameUrl(null);
      return;
    }
    const token = tokenStore.access();
    if (!token) return;

    const scheme = window.location.protocol === "https:" ? "wss" : "ws";
    const socket = new WebSocket(
      `${scheme}://${window.location.host}/api/v1/cameras/${cameraId}/preview`,
    );
    socket.binaryType = "blob";
    let currentUrl: string | null = null;
    let closed = false;

    socket.onopen = () => socket.send(JSON.stringify({ type: "auth", token }));
    socket.onmessage = (event) => {
      if (typeof event.data === "string") {
        try {
          const message = JSON.parse(event.data) as { type?: string; state?: string };
          if (message.type === "status" && message.state) setState(message.state);
        } catch {
          // Ignore non-JSON text; the socket remains usable.
        }
        return;
      }
      const url = URL.createObjectURL(event.data as Blob);
      if (currentUrl) URL.revokeObjectURL(currentUrl);
      currentUrl = url;
      setFrameUrl(url);
    };
    socket.onclose = () => {
      if (!closed) setState("offline");
    };

    return () => {
      closed = true;
      socket.close();
      if (currentUrl) URL.revokeObjectURL(currentUrl);
    };
  }, [cameraId, enabled]);

  return { frameUrl, state };
}

export function CameraTile({ camera }: { camera: Camera }) {
  const { frameUrl, state } = usePreview(camera.id, camera.is_enabled);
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
          overflow: "hidden",
        }}
      >
        {frameUrl && (
          <Box
            component="img"
            src={frameUrl}
            alt={`Live preview of ${camera.name}`}
            sx={{
              position: "absolute",
              inset: 0,
              width: "100%",
              height: "100%",
              objectFit: "cover",
              display: "block",
            }}
          />
        )}

        {!frameUrl && (
          <>
            <Typography
              sx={{
                fontFamily: '"IBM Plex Mono", ui-monospace, monospace',
                fontSize: 10.5,
                letterSpacing: "0.06em",
              }}
            >
              {camera.is_enabled ? (STATE_COPY[state] ?? state.toUpperCase()) : "DISABLED"}
            </Typography>
            <Typography sx={{ fontSize: 11, color: "#63707A" }}>
              {state === "error" ? "check the source URL and credentials" : "no frame yet"}
            </Typography>
          </>
        )}

        <Stack
          direction="row"
          spacing={0.75}
          alignItems="center"
          sx={{
            position: "absolute",
            top: 8,
            left: 10,
            px: 0.75,
            py: 0.25,
            bgcolor: "rgba(22,25,27,0.72)",
            color: "#E6E8E9",
          }}
        >
          <Tally
            state={camera.is_enabled ? (STATE_TALLY[state] ?? "idle") : "offline"}
            size={8}
            label={state}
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
            position: "absolute",
            top: 10,
            right: 10,
            fontFamily: '"IBM Plex Mono", ui-monospace, monospace',
            fontSize: 9.5,
            letterSpacing: "0.08em",
            color: state === "live" ? "#FFFFFF" : "#B9C0C4",
          }}
        >
          {STATE_COPY[state] ?? state.toUpperCase()}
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
