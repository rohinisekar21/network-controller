import { useCallback, useEffect, useState } from "react";
import { api } from "./api.js";
import DeviceGrid from "./components/DeviceGrid.jsx";
import DevicePanel from "./components/DevicePanel.jsx";
import EchoLog from "./components/EchoLog.jsx";
import OnboardForm from "./components/OnboardForm.jsx";
import Sidebar from "./components/Sidebar.jsx";
import SummaryBar from "./components/SummaryBar.jsx";

const REFRESH_MS = 10000; // re-read devices and summary so status changes appear on their own

const VIEWS = {
  devices: { title: "Access points", subtitle: "Onboard, configure and monitor devices over gRPC." },
  health: { title: "Health log", subtitle: "Every gRPC Echo the controller sends, newest first." },
};

export default function App() {
  const [devices, setDevices] = useState([]);
  const [summary, setSummary] = useState(null);
  const [selectedId, setSelectedId] = useState(null);
  const [error, setError] = useState(null);
  const [updatedAt, setUpdatedAt] = useState(null);
  const [view, setView] = useState("devices");

  const refresh = useCallback(async () => {
    try {
      const [list, totals] = await Promise.all([api.listDevices(), api.getSummary()]);
      setDevices(list);
      setSummary(totals);
      setError(null);
      setUpdatedAt(new Date());
    } catch (e) {
      setError(`Cannot reach the controller: ${e.message}`);
    }
  }, []);

  useEffect(() => {
    refresh();
    const timer = setInterval(refresh, REFRESH_MS);
    return () => clearInterval(timer);
  }, [refresh]);

  const selected = devices.find((d) => d.id === selectedId);

  async function handleDelete(device) {
    if (!window.confirm(`Remove ${device.name || device.device_id} (${device.ip}) from the controller?`)) return;
    try {
      await api.deleteDevice(device.id);
      if (selectedId === device.id) setSelectedId(null);
      refresh();
    } catch (e) {
      setError(e.message);
    }
  }

  return (
    <div className="shell">
      <Sidebar view={view} onView={setView} summary={summary}
               connected={!error} updatedAt={updatedAt} />

      <main className="main">
        <header className="page-head">
          <h1>{VIEWS[view].title}</h1>
          <p className="muted">{VIEWS[view].subtitle}</p>
        </header>

        {error && <div className="alert error">{error}</div>}

        {view === "devices" && (
          <>
            <SummaryBar summary={summary} />
            <OnboardForm onOnboarded={(device) => { refresh(); setSelectedId(device.id); }} />
            <DeviceGrid devices={devices} selectedId={selectedId}
                        onSelect={setSelectedId} onDelete={handleDelete} />
          </>
        )}
        {view === "health" && <EchoLog />}
      </main>

      {selected && (
        <DevicePanel key={selected.id} device={selected} onChanged={refresh}
                     onClose={() => setSelectedId(null)} />
      )}
    </div>
  );
}
