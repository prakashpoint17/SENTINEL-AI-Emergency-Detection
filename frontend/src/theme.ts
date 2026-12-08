import { createTheme } from "@mui/material/styles";

export const tokens = {
  ink: "#16191B",
  graphite: "#2B3136",
  paper: "#F2F3F2",
  surface: "#FBFBFA",
  concrete: "#D8DDDF",
  steel: "#63707A",
  signal: "#C9342B",
  amber: "#B37400",
} as const;

export const theme = createTheme({
  palette: {
    mode: "light",
    background: { default: tokens.paper, paper: tokens.surface },
    primary: { main: tokens.ink, contrastText: "#FFFFFF" },
    secondary: { main: tokens.steel },
    error: { main: tokens.signal },
    warning: { main: tokens.amber },
    text: { primary: tokens.ink, secondary: tokens.steel },
    divider: tokens.concrete,
  },
  shape: { borderRadius: 2 },
  typography: {
    fontFamily: '"Barlow", system-ui, -apple-system, sans-serif',
    fontSize: 14,
    h1: {
      fontSize: "2rem",
      fontWeight: 600,
      letterSpacing: "-0.02em",
      lineHeight: 1.15,
    },
    h2: {
      fontSize: "1.25rem",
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
      styleOverrides: { root: { borderRadius: 2, paddingInline: 16 } },
    },
    MuiOutlinedInput: {
      styleOverrides: {
        root: { borderRadius: 2, backgroundColor: "#FFFFFF" },
      },
    },
    MuiPaper: {
      defaultProps: { elevation: 0 },
      styleOverrides: { root: { backgroundImage: "none" } },
    },
  },
});
