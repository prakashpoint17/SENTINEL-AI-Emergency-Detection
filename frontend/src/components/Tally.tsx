import { Box } from "@mui/material";
import { tokens } from "../theme";

export type TallyState = "idle" | "live" | "degraded" | "offline";

const STATE_SX = {
  idle: {
    borderColor: tokens.ink,
    background: "transparent",
  },
  live: {
    borderColor: tokens.signal,
    background: tokens.signal,
  },
  degraded: {
    borderColor: tokens.amber,
    background: `linear-gradient(to bottom, ${tokens.amber} 0 50%, transparent 50% 100%)`,
  },
  offline: {
    borderColor: tokens.steel,
    background: tokens.concrete,
  },
} as const;

interface TallyProps {
  state: TallyState;
  size?: number;
  label?: string;
}

/**
 * The tally square is the system's voice: a panel lamp, never a rounded dot.
 * Always pair with a text label so status is never colour-only.
 */
export function Tally({ state, size = 10, label }: TallyProps) {
  return (
    <Box
      component="span"
      role="img"
      aria-label={label ?? state}
      sx={{
        display: "inline-block",
        width: size,
        height: size,
        flex: "0 0 auto",
        border: "1px solid",
        borderRadius: "1px",
        ...STATE_SX[state],
      }}
    />
  );
}
