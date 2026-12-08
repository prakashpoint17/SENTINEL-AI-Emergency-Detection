import { Route, Routes } from "react-router-dom";
import type { ReactNode } from "react";
import { RequireAuth } from "./auth/RequireAuth";
import { ConsoleLayout } from "./layout/ConsoleLayout";
import { Admin } from "./pages/Admin";
import { Alerts } from "./pages/Alerts";
import { Cameras } from "./pages/Cameras";
import { Login } from "./pages/Login";
import { NotFound } from "./pages/NotFound";
import { Wall } from "./pages/Wall";

function Protected({ children }: { children: ReactNode }) {
  return <RequireAuth>{children}</RequireAuth>;
}

export function App() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route
        element={
          <Protected>
            <ConsoleLayout />
          </Protected>
        }
      >
        <Route index element={<Wall />} />
        <Route path="alerts" element={<Alerts />} />
        <Route path="cameras" element={<Cameras />} />
        <Route path="admin" element={<Admin />} />
        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  );
}
