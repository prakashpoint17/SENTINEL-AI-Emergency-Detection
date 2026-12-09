import {
  createContext,
  useCallback,
  useContext,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { Alert, Box, IconButton, Slide, Snackbar } from "@mui/material";
import CloseRoundedIcon from "@mui/icons-material/CloseRounded";

export type ToastSeverity = "success" | "info" | "warning" | "critical";

export interface ToastInput {
  title: string;
  description?: string;
  severity?: ToastSeverity;
  duration?: number;
}

interface ToastRecord extends ToastInput {
  id: number;
}

interface ToastContextValue {
  showToast: (toast: ToastInput) => void;
}

const ToastContext = createContext<ToastContextValue>({ showToast: () => {} });

const MAX_VISIBLE = 3;

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<ToastRecord[]>([]);
  const nextId = useRef(1);

  const dismiss = useCallback((id: number) => {
    setToasts((current) => current.filter((toast) => toast.id !== id));
  }, []);

  const showToast = useCallback((toast: ToastInput) => {
    const id = nextId.current++;
    setToasts((current) => [...current.slice(-(MAX_VISIBLE - 1)), { ...toast, id }]);
  }, []);

  const value = useMemo(() => ({ showToast }), [showToast]);

  return (
    <ToastContext.Provider value={value}>
      {children}
      <Box
        aria-live="polite"
        aria-atomic="false"
        sx={{
          position: "fixed",
          bottom: 20,
          right: 20,
          zIndex: (theme) => theme.zIndex.snackbar,
          display: "flex",
          flexDirection: "column",
          gap: 1,
          width: { xs: "calc(100vw - 32px)", sm: 380 },
          pointerEvents: "none",
        }}
      >
        {toasts.map((toast) => (
          <ToastCard key={toast.id} toast={toast} onDismiss={() => dismiss(toast.id)} />
        ))}
      </Box>
    </ToastContext.Provider>
  );
}

function ToastCard({ toast, onDismiss }: { toast: ToastRecord; onDismiss: () => void }) {
  const duration = toast.duration ?? 5000;

  return (
    <Snackbar
      open
      autoHideDuration={duration}
      onClose={(_, reason) => {
        if (reason === "clickaway") return;
        onDismiss();
      }}
      TransitionComponent={(props) => <Slide {...props} direction="left" />}
      sx={{ position: "static", pointerEvents: "auto", "& .MuiSnackbar-root": { position: "static" } }}
    >
      <Alert
        severity={toast.severity === "critical" ? "error" : (toast.severity ?? "info")}
        variant="outlined"
        onClose={onDismiss}
        action={
          <IconButton size="small" aria-label="Dismiss notification" onClick={onDismiss}>
            <CloseRoundedIcon fontSize="small" />
          </IconButton>
        }
        sx={{
          width: "100%",
          alignItems: "flex-start",
          bgcolor: "background.paper",
          borderColor: "divider",
          boxShadow: "0 12px 28px rgba(0,0,0,0.45)",
          "& .MuiAlert-message": { width: "100%" },
        }}
      >
        <Box sx={{ fontSize: 13, fontWeight: 600 }}>{toast.title}</Box>
        {toast.description && (
          <Box sx={{ fontSize: 12, color: "text.secondary", mt: 0.25 }}>
            {toast.description}
          </Box>
        )}
      </Alert>
    </Snackbar>
  );
}

export function useToast(): ToastContextValue {
  return useContext(ToastContext);
}

export default ToastProvider;
