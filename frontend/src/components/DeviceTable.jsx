import Badge, { formatTime } from "./Badge.jsx";

export default function DeviceTable({ devices, selectedId, onSelect, onDelete }) {
  return (
    <section className="card">
      <div className="card-header">
        <h2>Devices</h2>
        <span className="muted">Health is checked with a gRPC echo every 60 s; offline after 2 missed echoes.</span>
      </div>
      <table>
        <thead>
          <tr>
            <th>Name</th>
            <th>Device ID</th>
            <th>Management IP</th>
            <th className="hide-sm">Type</th>
            <th className="hide-sm">Location</th>
            <th>Status</th>
            <th>Config</th>
            <th className="hide-sm">Last seen</th>
            <th />
          </tr>
        </thead>
        <tbody>
          {devices.length === 0 && (
            <tr><td colSpan={9} className="empty">No devices yet. Onboard one by its IP above.</td></tr>
          )}
          {devices.map((d) => (
            <tr key={d.id} className={d.id === selectedId ? "selected" : ""}>
              <td>{d.name || <span className="muted">—</span>}</td>
              <td className="mono">{d.device_id}</td>
              <td className="mono">{d.ip}</td>
              <td className="hide-sm">{d.device_type || "—"}</td>
              <td className="hide-sm">{d.location || "—"}</td>
              <td>
                <Badge value={d.status} />
                {d.status === "online" && d.consecutive_failures > 0 && (
                  <div className="hint">{d.consecutive_failures} missed echo</div>
                )}
              </td>
              <td><Badge value={d.sync_status} /></td>
              <td className="hide-sm muted">{formatTime(d.last_seen)}</td>
              <td>
                <div className="actions">
                  <button className="small" onClick={() => onSelect(d.id)}>Manage</button>
                  <button className="small danger" onClick={() => onDelete(d)}>Delete</button>
                </div>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}
