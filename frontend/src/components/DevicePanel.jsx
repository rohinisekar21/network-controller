import { useState } from "react";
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

export default function DevicePanel({ device, onChanged, onClose }) {
  const [tab, setTab] = useState("config");

  return (
    <section className="card">
      <div className="card-header">
        <h2>
          {device.name || device.device_id} <span className="muted mono">{device.ip}</span>
        </h2>
        <div className="actions">
          <Badge value={device.status} />
          <button className="small" onClick={onClose}>Close</button>
        </div>
      </div>
      <nav className="tabs">
        {TABS.map((t) => (
          <button key={t.key} className={tab === t.key ? "active" : ""} onClick={() => setTab(t.key)}>
            {t.label}
          </button>
        ))}
      </nav>
      {tab === "config" && <ConfigTab device={device} onChanged={onChanged} />}
      {tab === "details" && <DetailsTab device={device} onChanged={onChanged} />}
      {tab === "history" && <HistoryTab device={device} />}
      {tab === "echo" && <EchoLog deviceId={device.id} />}
    </section>
  );
}
