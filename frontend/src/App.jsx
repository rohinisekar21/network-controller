import { useCallback, useEffect, useState } from "react";
import { api } from "./api.js";
import DevicePanel from "./components/DevicePanel.jsx";
import DeviceTable from "./components/DeviceTable.jsx";
import EchoLog from "./components/EchoLog.jsx";
import OnboardForm from "./components/OnboardForm.jsx";
import SummaryBar from "./components/SummaryBar.jsx";

const REFRESH_MS = 10000; // re-read devices and summary so status changes appear on their own

export default function App() {
  const [devices, setDevices] = useState([]);
  const [summary, setSummary] = useState(null);
  const [selectedId, setSelectedId] = useState(null);
  const [error, setError] = useState(null);
  const [updatedAt, setUpdatedAt] = useState(null);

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
    <div className="page">
      <header className="topbar">
        <h1>Network Controller</h1>
        <span className="muted">
          {updatedAt ? `Updated ${updatedAt.toLocaleTimeString()}` : "Loading…"}
        </span>
      </header>

      {error && <div className="alert error" style={{ marginBottom: 16 }}>{error}</div>}

      <SummaryBar summary={summary} />
      <OnboardForm onOnboarded={(device) => { refresh(); setSelectedId(device.id); }} />
      <DeviceTable devices={devices} selectedId={selectedId}
                   onSelect={setSelectedId} onDelete={handleDelete} />
      {selected && (
        <DevicePanel key={selected.id} device={selected} onChanged={refresh}
                     onClose={() => setSelectedId(null)} />
      )}
      <EchoLog />
    </div>
  );
}
