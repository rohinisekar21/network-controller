import { useEffect, useState } from "react";
import { api } from "../api.js";
import Badge, { formatTime } from "./Badge.jsx";

export default function HistoryTab({ device }) {
  const [history, setHistory] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    api.getHistory(device.id).then(setHistory).catch((e) => setError(e.message));
    // re-read when the device's status changes
  }, [device.id, device.status]);

  if (error) return <div className="alert error">{error}</div>;
  if (!history) return <p className="muted">Loading…</p>;

  return (
    <table>
      <thead>
        <tr><th>Time</th><th>Status</th><th>Detail</th></tr>
      </thead>
      <tbody>
        {history.length === 0 && <tr><td colSpan={3} className="empty">No status changes recorded.</td></tr>}
        {history.map((entry, i) => (
          <tr key={i}>
            <td>{formatTime(entry.changed_at)}</td>
            <td><Badge value={entry.status} /></td>
            <td className="muted">{entry.detail || "—"}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
