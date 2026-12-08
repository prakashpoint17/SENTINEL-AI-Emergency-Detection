import { Box, Button, Typography } from "@mui/material";
import { Link as RouterLink } from "react-router-dom";
import { tokens } from "../theme";

export function NotFound() {
  return (
    <Box sx={{ py: 8 }}>
      <Typography sx={{ fontSize: 13, color: "text.secondary" }}>404</Typography>
      <Typography sx={{ fontSize: 20, fontWeight: 600, mt: 0.5 }}>
        That page isn't part of the console.
      </Typography>
      <Typography sx={{ fontSize: 13, color: "text.secondary", mt: 1, maxWidth: 420 }}>
        Check the address, or go back to the camera wall.
      </Typography>
      <Button
        component={RouterLink}
        to="/"
        variant="outlined"
        size="small"
        sx={{ mt: 2, borderColor: tokens.concrete }}
      >
        Back to the wall
      </Button>
    </Box>
  );
}
