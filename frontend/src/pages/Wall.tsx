import { Box, Button, Typography } from "@mui/material";
import { Link as RouterLink } from "react-router-dom";
import { CameraTile } from "../components/CameraTile";
import { useCameras } from "../api/useCameras";
import { useAuth } from "../auth/AuthContext";
import { can } from "../auth/capabilities";
import { tokens } from "../theme";

export function Wall() {
  const { cameras, loading, error, reload } = useCameras();
  const { user } = useAuth();
  const writable = can(user?.role, "camera:write");

  return (
    <Box>
      <Box
        sx={{
          display: "flex",
          alignItems: "center",
          gap: 2,
          mb: 2,
          minHeight: 32,
        }}
      >
        <Typography
          sx={{
            fontFamily: '"IBM Plex Mono", ui-monospace, monospace',
            fontSize: 11,
            color: "text.secondary",
          }}
        >
          {loading ? "loading" : `${cameras.length} camera${cameras.length === 1 ? "" : "s"}`}
        </Typography>

        {writable && (
          <Button
            component={RouterLink}
            to="/cameras"
            size="small"
            variant="outlined"
            sx={{ ml: "auto" }}
          >
            Add camera
          </Button>
        )}
      </Box>

      {error && (
        <Box
          role="alert"
          sx={{ border: "1px solid", borderColor: "divider", bgcolor: tokens.surface, p: 2, mb: 2 }}
        >
          <Typography sx={{ fontSize: 13 }}>
            Couldn't load cameras. {error}
          </Typography>
          <Button size="small" onClick={() => void reload()} sx={{ mt: 1 }}>
            Try again
          </Button>
        </Box>
      )}

      {!error && !loading && cameras.length === 0 && (
        <Box
          sx={{
            border: "1px dashed",
            borderColor: "divider",
            bgcolor: tokens.surface,
            px: 3,
            py: 6,
            textAlign: "left",
          }}
        >
          <Typography sx={{ fontSize: 14 }}>No cameras configured.</Typography>
          <Typography sx={{ fontSize: 12.5, color: "text.secondary", mt: 0.5 }}>
            Cameras you add appear here.
          </Typography>
          {writable && (
            <Button component={RouterLink} to="/cameras" size="small" sx={{ mt: 2 }}>
              Register the first camera
            </Button>
          )}
        </Box>
      )}

      <Box
        sx={{
          display: "grid",
          gridTemplateColumns: "repeat(auto-fill, minmax(300px, 1fr))",
          gap: 2,
        }}
      >
        {cameras.map((camera) => (
          <CameraTile key={camera.id} camera={camera} />
        ))}
      </Box>
    </Box>
  );
}
