import type { ReactNode } from "react";
import {
  Alert,
  Box,
  Button,
  CircularProgress,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  Stack,
  Typography,
} from "@mui/material";
import ReportProblemRoundedIcon from "@mui/icons-material/ReportProblemRounded";
import InboxRoundedIcon from "@mui/icons-material/InboxRounded";
import type { IncidentSeverity, IncidentStatus, ResponderAvailability } from "../api/types";
import { statusLabel } from "../lib/format";

/* ------------------------------------------------------------------ badges */

type Tone = "critical" | "warning" | "success" | "info" | "neutral";

const TONE_STYLES: Record<Tone, { bg: string; fg: string; border: string }> = {
  critical: { bg: "rgba(239,68,68,0.16)", fg: "#FCA5A5", border: "rgba(239,68,68,0.42)" },
  warning: { bg: "rgba(245,158,11,0.16)", fg: "#FCD34D", border: "rgba(245,158,11,0.42)" },
  success: { bg: "rgba(34,197,94,0.16)", fg: "#86EFAC", border: "rgba(34,197,94,0.42)" },
  info: { bg: "rgba(56,189,248,0.16)", fg: "#7DD3FC", border: "rgba(56,189,248,0.42)" },
  neutral: { bg: "rgba(148,163,184,0.14)", fg: "#CBD5E1", border: "rgba(148,163,184,0.32)" },
};

export function Badge({
  tone,
  children,
  dot,
}: {
  tone: Tone;
  children: ReactNode;
  dot?: boolean;
}) {
  const style = TONE_STYLES[tone];
  return (
    <Box
      component="span"
      sx={{
        display: "inline-flex",
        alignItems: "center",
        gap: 0.6,
        px: 1,
        py: 0.2,
        borderRadius: "999px",
        border: `1px solid ${style.border}`,
        backgroundColor: style.bg,
        color: style.fg,
        fontSize: 11,
        fontWeight: 600,
        lineHeight: 1.6,
        whiteSpace: "nowrap",
      }}
    >
      {dot && (
        <Box
          component="span"
          sx={{
            width: 6,
            height: 6,
            borderRadius: "50%",
            backgroundColor: style.fg,
            flex: "0 0 auto",
          }}
        />
      )}
      {children}
    </Box>
  );
}

const SEVERITY_TONE: Record<IncidentSeverity, Tone> = {
  critical: "critical",
  warning: "warning",
  info: "neutral",
};

export function SeverityBadge({ severity }: { severity: IncidentSeverity }) {
  return (
    <Badge tone={SEVERITY_TONE[severity]} dot>
      {severity.charAt(0).toUpperCase() + severity.slice(1)}
    </Badge>
  );
}

const STATUS_TONE: Record<IncidentStatus, Tone> = {
  open: "warning",
  acknowledged: "info",
  assigned: "info",
  escalated: "critical",
  resolved: "success",
};

export function StatusBadge({ status }: { status: IncidentStatus }) {
  return <Badge tone={STATUS_TONE[status]}>{statusLabel(status)}</Badge>;
}

const AVAILABILITY_TONE: Record<ResponderAvailability, { tone: Tone; label: string }> = {
  available: { tone: "success", label: "Available" },
  engaged: { tone: "info", label: "Engaged" },
  busy: { tone: "warning", label: "Busy" },
  offline: { tone: "neutral", label: "Offline" },
};

export function AvailabilityBadge({ availability }: { availability: ResponderAvailability }) {
  const entry = AVAILABILITY_TONE[availability];
  return (
    <Badge tone={entry.tone} dot>
      {entry.label}
    </Badge>
  );
}

/* -------------------------------------------------------------- page header */

export function PageHeader({
  title,
  description,
  actions,
  meta,
}: {
  title: string;
  description?: string;
  actions?: ReactNode;
  meta?: ReactNode;
}) {
  return (
    <Stack
      direction={{ xs: "column", sm: "row" }}
      alignItems={{ xs: "flex-start", sm: "center" }}
      justifyContent="space-between"
      spacing={2}
      sx={{ mb: 3 }}
    >
      <Box sx={{ minWidth: 0 }}>
        <Typography component="h1" sx={{ fontSize: 24, fontWeight: 700, letterSpacing: "-0.02em" }}>
          {title}
        </Typography>
        {description && (
          <Typography sx={{ fontSize: 13, color: "text.secondary", mt: 0.5 }}>
            {description}
          </Typography>
        )}
        {meta && <Box sx={{ mt: 1 }}>{meta}</Box>}
      </Box>
      {actions && (
        <Stack direction="row" spacing={1} alignItems="center" flexWrap="wrap" useFlexGap>
          {actions}
        </Stack>
      )}
    </Stack>
  );
}

/* ------------------------------------------------------------ section card */

export function SectionCard({
  title,
  subtitle,
  action,
  children,
  noPadding,
  sx,
}: {
  title?: string;
  subtitle?: string;
  action?: ReactNode;
  children: ReactNode;
  noPadding?: boolean;
  sx?: object;
}) {
  return (
    <Box
      sx={{
        bgcolor: "background.paper",
        border: "1px solid",
        borderColor: "divider",
        borderRadius: 2,
        overflow: "hidden",
        ...sx,
      }}
    >
      {(title || action) && (
        <Stack
          direction="row"
          alignItems="center"
          justifyContent="space-between"
          spacing={1}
          sx={{ px: 2, py: 1.5, borderBottom: "1px solid", borderColor: "divider" }}
        >
          <Box sx={{ minWidth: 0 }}>
            {title && <Typography sx={{ fontSize: 13, fontWeight: 700 }}>{title}</Typography>}
            {subtitle && (
              <Typography sx={{ fontSize: 11.5, color: "text.secondary" }}>{subtitle}</Typography>
            )}
          </Box>
          {action}
        </Stack>
      )}
      <Box sx={{ p: noPadding ? 0 : 2 }}>{children}</Box>
    </Box>
  );
}

/* --------------------------------------------------------------- stat card */

export function StatCard({
  label,
  value,
  hint,
  tone = "neutral",
  icon,
  onClick,
}: {
  label: string;
  value: ReactNode;
  hint?: ReactNode;
  tone?: Tone;
  icon?: ReactNode;
  onClick?: () => void;
}) {
  const style = TONE_STYLES[tone];
  const tinted = tone !== "neutral";
  return (
    <Box
      role={onClick ? "button" : undefined}
      tabIndex={onClick ? 0 : undefined}
      onClick={onClick}
      onKeyDown={(event) => {
        if (onClick && (event.key === "Enter" || event.key === " ")) onClick();
      }}
      sx={{
        background: tinted
          ? `linear-gradient(135deg, ${style.bg} 0%, #151F2B 70%)`
          : "#151F2B",
        border: "1px solid",
        borderColor: tinted ? style.border : "divider",
        borderRadius: 2.5,
        px: 2,
        py: 1.75,
        minWidth: 0,
        cursor: onClick ? "pointer" : "default",
        transition: "border-color 120ms ease, box-shadow 120ms ease, transform 120ms ease",
        "&:hover": onClick
          ? {
              borderColor: style.fg,
              boxShadow: "0 6px 18px rgba(0,0,0,0.45)",
              transform: "translateY(-1px)",
            }
          : undefined,
      }}
    >
      <Stack direction="row" alignItems="center" spacing={1.5}>
        {icon && (
          <Box
            sx={{
              width: 40,
              height: 40,
              borderRadius: 2,
              flex: "0 0 40px",
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              bgcolor: style.bg,
              border: `1px solid ${style.border}`,
              color: style.fg,
            }}
          >
            {icon}
          </Box>
        )}
        <Box sx={{ minWidth: 0, flex: 1 }}>
          <Typography sx={{ fontSize: 24, fontWeight: 700, lineHeight: 1.15, fontVariantNumeric: "tabular-nums" }}>
            {value}
          </Typography>
          <Typography sx={{ fontSize: 12, fontWeight: 500, color: "text.secondary", mt: 0.25 }} noWrap>
            {label}
          </Typography>
        </Box>
      </Stack>
      {hint && (
        <Typography sx={{ fontSize: 11, color: "text.secondary", mt: 0.9, opacity: 0.85 }} noWrap>
          {hint}
        </Typography>
      )}
    </Box>
  );
}

/* ------------------------------------------------------------------ states */

export function LoadingState({ label = "Loading…" }: { label?: string }) {
  return (
    <Stack direction="row" spacing={1.5} alignItems="center" sx={{ py: 4, justifyContent: "center" }}>
      <CircularProgress size={18} />
      <Typography sx={{ fontSize: 13, color: "text.secondary" }}>{label}</Typography>
    </Stack>
  );
}

export function ErrorState({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <Alert
      severity="error"
      icon={<ReportProblemRoundedIcon fontSize="small" />}
      action={
        onRetry ? (
          <Button color="inherit" size="small" onClick={onRetry}>
            Retry
          </Button>
        ) : undefined
      }
      sx={{ fontSize: 13 }}
    >
      {message}
    </Alert>
  );
}

export function EmptyState({
  title,
  description,
  action,
}: {
  title: string;
  description?: string;
  action?: ReactNode;
}) {
  return (
    <Stack alignItems="center" spacing={1} sx={{ py: 6, px: 2, textAlign: "center" }}>
      <InboxRoundedIcon sx={{ fontSize: 34, color: "text.secondary" }} />
      <Typography sx={{ fontSize: 14, fontWeight: 600 }}>{title}</Typography>
      {description && (
        <Typography sx={{ fontSize: 12.5, color: "text.secondary", maxWidth: 420 }}>
          {description}
        </Typography>
      )}
      {action && <Box sx={{ pt: 1 }}>{action}</Box>}
    </Stack>
  );
}

/* ------------------------------------------------------------ confirmation */

export function ConfirmDialog({
  open,
  title,
  description,
  confirmLabel = "Confirm",
  destructive,
  busy,
  onCancel,
  onConfirm,
}: {
  open: boolean;
  title: string;
  description: ReactNode;
  confirmLabel?: string;
  destructive?: boolean;
  busy?: boolean;
  onCancel: () => void;
  onConfirm: () => void;
}) {
  return (
    <Dialog open={open} onClose={busy ? undefined : onCancel} maxWidth="xs" fullWidth>
      <DialogTitle sx={{ fontSize: 16, fontWeight: 700 }}>{title}</DialogTitle>
      <DialogContent>
        <Typography sx={{ fontSize: 13, color: "text.secondary" }}>{description}</Typography>
      </DialogContent>
      <DialogActions sx={{ px: 3, pb: 2 }}>
        <Button onClick={onCancel} disabled={busy} color="inherit">
          Cancel
        </Button>
        <Button
          onClick={onConfirm}
          disabled={busy}
          variant="contained"
          color={destructive ? "error" : "primary"}
        >
          {busy ? "Working…" : confirmLabel}
        </Button>
      </DialogActions>
    </Dialog>
  );
}

/* ---------------------------------------------------------------- toolbar */

export function ToolbarBar({ children }: { children: ReactNode }) {
  return (
    <Stack
      direction="row"
      spacing={1.5}
      alignItems="center"
      flexWrap="wrap"
      useFlexGap
      sx={{
        px: 2,
        py: 1.25,
        borderBottom: "1px solid",
        borderColor: "divider",
        bgcolor: "background.paper",
      }}
    >
      {children}
    </Stack>
  );
}
