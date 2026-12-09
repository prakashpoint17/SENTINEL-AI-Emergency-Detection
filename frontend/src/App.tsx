import { Route, Routes } from "react-router-dom";
import type { ReactNode } from "react";
import { RequireAuth, RequireCapability } from "./auth/RequireAuth";
import { ConsoleLayout } from "./layout/ConsoleLayout";
import { Login } from "./pages/Login";
import { ForgotPassword } from "./pages/ForgotPassword";
import { ResetPassword } from "./pages/ResetPassword";
import { NotFound } from "./pages/NotFound";
import { Overview } from "./pages/Overview";
import { LiveMonitoring } from "./pages/LiveMonitoring";
import { CameraManagement } from "./pages/CameraManagement";
import { CameraHealth } from "./pages/CameraHealth";
import { CameraDetail } from "./pages/CameraDetail";
import { Incidents } from "./pages/Incidents";
import { IncidentDetailPage } from "./pages/IncidentDetail";
import { Alerts } from "./pages/Alerts";
import { Responders } from "./pages/Responders";
import { ResponderWorkspace } from "./pages/ResponderWorkspace";
import { AnalyticsReports } from "./pages/AnalyticsReports";
import { AIModelManagement } from "./pages/AIModelManagement";
import { DetectionConfig } from "./pages/DetectionConfig";
import { SimulationLab } from "./pages/SimulationLab";
import { UsersRoles } from "./pages/UsersRoles";
import { NotificationSettings } from "./pages/NotificationSettings";
import { SystemHealth } from "./pages/SystemHealth";
import { AuditLogs } from "./pages/AuditLogs";
import { Settings } from "./pages/Settings";
import { Profile } from "./pages/Profile";
import type { Capability } from "./auth/capabilities";

function Protected({ children }: { children: ReactNode }) {
  return <RequireAuth>{children}</RequireAuth>;
}

function Guarded({ capability, children }: { capability: Capability; children: ReactNode }) {
  return <RequireCapability capability={capability}>{children}</RequireCapability>;
}

export function App() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route path="/forgot-password" element={<ForgotPassword />} />
      <Route path="/reset-password" element={<ResetPassword />} />

      <Route
        element={
          <Protected>
            <ConsoleLayout />
          </Protected>
        }
      >
        <Route index element={<Overview />} />

        <Route path="monitoring" element={<LiveMonitoring />} />

        <Route path="cameras" element={<CameraManagement />} />
        <Route path="cameras/health" element={<CameraHealth />} />
        <Route
          path="camera/:cameraId"
          element={
            <Guarded capability="camera:read">
              <CameraDetail />
            </Guarded>
          }
        />

        <Route path="incidents" element={<Incidents />} />
        <Route path="incidents/:incidentId" element={<IncidentDetailPage />} />
        <Route path="alerts" element={<Alerts />} />

        <Route
          path="responder/workspace"
          element={
            <Guarded capability="incident:read">
              <ResponderWorkspace />
            </Guarded>
          }
        />
        <Route
          path="responders"
          element={
            <Guarded capability="incident:assign">
              <Responders />
            </Guarded>
          }
        />

        <Route
          path="analytics"
          element={
            <Guarded capability="analytics:read">
              <AnalyticsReports />
            </Guarded>
          }
        />
        <Route
          path="reports"
          element={
            <Guarded capability="analytics:read">
              <AnalyticsReports />
            </Guarded>
          }
        />

        <Route
          path="models"
          element={
            <Guarded capability="admin:read">
              <AIModelManagement />
            </Guarded>
          }
        />
        <Route
          path="detection/config"
          element={
            <Guarded capability="admin:read">
              <DetectionConfig />
            </Guarded>
          }
        />
        <Route
          path="simulation/lab"
          element={
            <Guarded capability="camera:write">
              <SimulationLab />
            </Guarded>
          }
        />

        <Route
          path="admin/users"
          element={
            <Guarded capability="admin:read">
              <UsersRoles />
            </Guarded>
          }
        />
        <Route
          path="admin/notifications"
          element={
            <Guarded capability="admin:read">
              <NotificationSettings />
            </Guarded>
          }
        />
        <Route
          path="admin/health"
          element={
            <Guarded capability="admin:read">
              <SystemHealth />
            </Guarded>
          }
        />
        <Route
          path="admin/audit"
          element={
            <Guarded capability="admin:read">
              <AuditLogs />
            </Guarded>
          }
        />
        <Route
          path="admin/settings"
          element={
            <Guarded capability="admin:read">
              <Settings />
            </Guarded>
          }
        />

        <Route path="profile" element={<Profile />} />
        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  );
}

export default App;
