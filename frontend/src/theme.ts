import { createTheme } from "@mui/material/styles";

/**
 * Command-centre palette.
 *
 * `tokens` is the small, stable vocabulary the older console components use.
 * The MUI theme below is the dark variant of the same palette so new pages get
 * matching surfaces without hard-coding hex values.
 */
export const tokens = {
  ink: "#0B1018",
  graphite: "#273443",
  paper: "#0B1018",
  surface: "#151F2B",
  concrete: "#273443",
  steel: "#9AA9BA",
  signal: "#EF4444",
  amber: "#F59E0B",
  info: "#38BDF8",
  success: "#22C55E",
} as const;

export const theme = createTheme({
  palette: {
    mode: "dark",
    background: { default: "#0B1018", paper: "#151F2B" },
    primary: { main: "#EF4444", contrastText: "#FFFFFF" },
    secondary: { main: "#38BDF8" },
    error: { main: "#EF4444" },
    warning: { main: "#F59E0B" },
    success: { main: "#22C55E" },
    info: { main: "#38BDF8" },
    text: { primary: "#F1F5F9", secondary: "#9AA9BA" },
    divider: "#273443",
  },
  shape: { borderRadius: 4 },
  typography: {
    fontFamily: '"Inter", "Barlow", system-ui, -apple-system, sans-serif',
    fontSize: 14,
    h1: {
      fontSize: "1.6rem",
      fontWeight: 600,
      letterSpacing: "-0.02em",
      lineHeight: 1.2,
    },
    h2: {
      fontSize: "1.15rem",
      fontWeight: 600,
      letterSpacing: "-0.01em",
      lineHeight: 1.2,
    },
    button: { textTransform: "none", fontWeight: 600, letterSpacing: 0 },
    body2: { fontSize: "0.8125rem" },
  },
  components: {
    MuiButton: {
      defaultProps: { disableElevation: true },
      styleOverrides: { root: { borderRadius: 4, paddingInline: 14 } },
    },
    MuiOutlinedInput: {
      styleOverrides: {
        root: { borderRadius: 4, backgroundColor: "#111923" },
      },
    },
    MuiPaper: {
      defaultProps: { elevation: 0 },
      styleOverrides: { root: { backgroundImage: "none" } },
    },
    MuiTableCell: {
      styleOverrides: {
        root: { borderBottom: "1px solid #273443" },
        head: { color: "#9AA9BA", fontWeight: 600 },
      },
    },
    MuiTooltip: {
      defaultProps: { arrow: true },
    },
  },
});

export default theme;
