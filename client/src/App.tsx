import { useCallback, useEffect, useState } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { api, setUnauthorizedHandler } from "./api/client";
import { isSameOriginApi, setApiBase } from "./api/settings";
import { AppShell } from "./components/AppShell";
import { ToastProvider } from "./components/Toast";
import { CinemaScreen } from "./screens/CinemaScreen";
import { ConfigScreen } from "./screens/ConfigScreen";
import { GuideScreen } from "./screens/GuideScreen";
import { HealthScreen } from "./screens/HealthScreen";
import { MoreScreen } from "./screens/MoreScreen";
import { ProduceScreen } from "./screens/ProduceScreen";
import { SecretsScreen } from "./screens/SecretsScreen";
import { SettingsScreen } from "./screens/SettingsScreen";
import { SetupScreen } from "./screens/SetupScreen";
import { SignInScreen } from "./screens/SignInScreen";
import { StatusScreen } from "./screens/StatusScreen";
import { TopicsScreen } from "./screens/TopicsScreen";
import { WorkflowsScreen } from "./screens/WorkflowsScreen";
import { ChannelProvider } from "./state/channel";

export default function App() {
  const [signedIn, setSignedIn] = useState(false);
  const [checking, setChecking] = useState(true);

  const probe = useCallback(async () => {
    if (isSameOriginApi()) setApiBase(window.location.origin);
    try {
      await api.channels();
      setSignedIn(true);
    } catch {
      setSignedIn(false);
    } finally {
      setChecking(false);
    }
  }, []);

  useEffect(() => {
    setUnauthorizedHandler(() => setSignedIn(false));
    void probe();
    return () => setUnauthorizedHandler(null);
  }, [probe]);

  if (checking) {
    return (
      <main className="signin">
        <p className="muted">Checking studio sign-in…</p>
      </main>
    );
  }

  if (!signedIn) {
    return <SignInScreen onSignedIn={() => setSignedIn(true)} />;
  }

  return (
    <ToastProvider>
      <BrowserRouter basename="/app">
        <ChannelProvider>
          <Routes>
            <Route element={<AppShell onSignOut={() => setSignedIn(false)} />}>
              <Route index element={<StatusScreen />} />
              <Route path="topics" element={<TopicsScreen />} />
              <Route path="produce" element={<ProduceScreen />} />
              <Route path="cinema" element={<CinemaScreen />} />
              <Route path="workflows" element={<WorkflowsScreen />} />
              <Route path="guide" element={<GuideScreen />} />
              <Route path="infra" element={<Navigate to="/more/health" replace />} />
              <Route path="settings" element={<SettingsScreen />} />
              <Route path="more" element={<MoreScreen />} />
              <Route path="more/setup" element={<SetupScreen />} />
              <Route path="more/health" element={<HealthScreen />} />
              <Route path="more/voice" element={<Navigate to="/more/health" replace />} />
              <Route path="more/config" element={<ConfigScreen />} />
              <Route path="more/secrets" element={<SecretsScreen />} />
              <Route path="more/scheduler" element={<Navigate to="/more/health" replace />} />
              <Route path="more/connection" element={<SettingsScreen />} />
            </Route>
          </Routes>
        </ChannelProvider>
      </BrowserRouter>
    </ToastProvider>
  );
}
