import { useEffect, useState } from "react";
import Badge from "./Badge.jsx";
import ConfigTab from "./ConfigTab.jsx";
import DetailsTab from "./DetailsTab.jsx";
import EchoLog from "./EchoLog.jsx";
import HistoryTab from "./HistoryTab.jsx";

const TABS = [
  { key: "config", label: "Configuration" },
  { key: "details", label: "Details" },
  { key: "history", label: "Status history" },
  { key: "echo", label: "Echo log" },
];

// Slide-in drawer on the right for one device. Close with the X, the backdrop or Escape.
export default function DevicePanel({ device, onChanged, onClose }) {
  const [tab, setTab] = useState("config");

  useEffect(() => {
    const onKey = (e) => { if (e.key === "Escape") onClose(); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  return (
    <>
      <div className="backdrop" onClick={onClose} />
      <aside className="drawer" role="dialog" aria-label={`Manage ${device.name || device.device_id}`}>
        <header className="drawer-head">
          <div>
            <h2>{device.name || device.device_id}</h2>
            <span className="mono muted">{device.device_id} · {device.ip}</span>
          </div>
          <div className="actions">
            <Badge value={device.status} />
            <button className="icon" onClick={onClose} aria-label="Close">✕</button>
          </div>
        </header>
        <nav className="tabs">
          {TABS.map((t) => (
            <button key={t.key} className={tab === t.key ? "active" : ""} onClick={() => setTab(t.key)}>
              {t.label}
            </button>
          ))}
        </nav>
        <div className="drawer-body">
          {tab === "config" && <ConfigTab device={device} onChanged={onChanged} />}
          {tab === "details" && <DetailsTab device={device} onChanged={onChanged} />}
          {tab === "history" && <HistoryTab device={device} />}
          {tab === "echo" && <EchoLog deviceId={device.id} />}
        </div>
      </aside>
    </>
  );
}
