import { BrowserRouter, Route, Routes } from "react-router-dom";
import { AppShell } from "./components/AppShell";
import { CinemaScreen } from "./screens/CinemaScreen";
import { InfraScreen } from "./screens/InfraScreen";
import { ProduceScreen } from "./screens/ProduceScreen";
import { SettingsScreen } from "./screens/SettingsScreen";
import { StatusScreen } from "./screens/StatusScreen";
import { TopicsScreen } from "./screens/TopicsScreen";

export default function App() {
  return (
    <BrowserRouter basename="/app">
      <Routes>
        <Route element={<AppShell />}>
          <Route index element={<StatusScreen />} />
          <Route path="topics" element={<TopicsScreen />} />
          <Route path="produce" element={<ProduceScreen />} />
          <Route path="cinema" element={<CinemaScreen />} />
          <Route path="infra" element={<InfraScreen />} />
          <Route path="settings" element={<SettingsScreen />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}