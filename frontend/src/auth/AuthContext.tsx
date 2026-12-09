import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import { SESSION_EXPIRED_EVENT, api, tokenStore } from "../api/client";
import type { TokenResponse, User } from "../api/types";

type Status = "booting" | "authenticated" | "anonymous";

interface AuthValue {
  user: User | null;
  status: Status;
  signIn: (email: string, password: string) => Promise<void>;
  signOut: () => Promise<void>;
}

const AuthContext = createContext<AuthValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [status, setStatus] = useState<Status>("booting");

  useEffect(() => {
    let cancelled = false;

    async function restore() {
      if (!tokenStore.access()) {
        if (!cancelled) setStatus("anonymous");
        return;
      }
      try {
        const me = await api.get<User>("/auth/me");
        if (!cancelled) {
          setUser(me);
          setStatus("authenticated");
        }
      } catch {
        // An aborted request (page navigation, tab close) is not an auth failure.
        // The shared client already clears tokens when a refresh genuinely fails.
        if (!cancelled) {
          setUser(null);
          setStatus("anonymous");
        }
      }
    }

    void restore();
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    function onExpired() {
      setUser(null);
      setStatus("anonymous");
    }
    window.addEventListener(SESSION_EXPIRED_EVENT, onExpired);
    return () => window.removeEventListener(SESSION_EXPIRED_EVENT, onExpired);
  }, []);

  const signIn = useCallback(async (email: string, password: string) => {
    const tokens = await api.post<TokenResponse>("/auth/login", { email, password });
    tokenStore.set(tokens.access_token, tokens.refresh_token);
    setUser(tokens.user);
    setStatus("authenticated");
  }, []);

  const signOut = useCallback(async () => {
    try {
      await api.post<void>("/auth/logout");
    } catch {
      // A dead session is already signed out locally.
    }
    tokenStore.clear();
    setUser(null);
    setStatus("anonymous");
  }, []);

  const value = useMemo(
    () => ({ user, status, signIn, signOut }),
    [user, status, signIn, signOut],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthValue {
  const value = useContext(AuthContext);
  if (!value) throw new Error("useAuth must be used inside AuthProvider");
  return value;
}
