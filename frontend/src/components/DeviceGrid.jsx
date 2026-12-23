import Badge, { formatTime } from "./Badge.jsx";

// One card per onboarded access point. Click a card (or Manage) to open its panel.
export default function DeviceGrid({ devices, selectedId, onSelect, onDelete }) {
  if (devices.length === 0) {
    return <div className="empty-state">No devices yet. Onboard one by its management IP above.</div>;
  }

  return (
    <section className="device-grid">
      {devices.map((d) => (
        <article key={d.id} className={`device-card ${d.status} ${d.id === selectedId ? "selected" : ""}`}
                 onClick={() => onSelect(d.id)}>
          <div className="device-top">
            <span className={`pulse ${d.status}`} aria-hidden="true" />
            <div className="device-title">
              <h3>{d.name || d.device_id}</h3>
              <span className="mono muted">{d.device_id}</span>
            </div>
            <Badge value={d.status} />
          </div>

          <dl className="device-facts">
            <dt>IP</dt><dd className="mono">{d.ip}</dd>
            <dt>Type</dt><dd>{d.device_type || "—"}</dd>
            <dt>Location</dt><dd>{d.location || "—"}</dd>
            <dt>Config</dt><dd><Badge value={d.sync_status} /></dd>
            <dt>Last seen</dt><dd className="muted">{formatTime(d.last_seen)}</dd>
          </dl>

          {d.status === "online" && d.consecutive_failures > 0 && (
            <div className="hint">{d.consecutive_failures} missed echo</div>
          )}

          <div className="device-actions" onClick={(e) => e.stopPropagation()}>
            <button className="small primary" onClick={() => onSelect(d.id)}>Manage</button>
            <button className="small danger" onClick={() => onDelete(d)}>Delete</button>
          </div>
        </article>
      ))}
    </section>
  );
}
