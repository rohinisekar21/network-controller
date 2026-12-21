import { useEffect, useState } from "react";
import { api } from "../api.js";
import Badge from "./Badge.jsx";

const POLL_MS = 5000;

// Every health-check echo the controller sent over gRPC, newest first.
// With deviceId: one device only (used in the device panel). Without: all devices (main page).
export default function EchoLog({ deviceId }) {
  const [entries, setEntries] = useState(null);
  const [monitor, setMonitor] = useState(null);
  const [error, setError] = useState(null);
  const [now, setNow] = useState(Date.now());

  useEffect(() => {
    let active = true;
    async function load() {
      try {
        const [log, info] = await Promise.all([api.getEchoLog(deviceId, 100), api.getMonitor()]);
        if (!active) return;
        setEntries(log);
        setMonitor(info);
        setError(null);
      } catch (e) {
        if (active) setError(e.message);
      }
    }
    load();
    const poll = setInterval(load, POLL_MS);
    const tick = setInterval(() => setNow(Date.now()), 1000); // drives the countdown
    return () => { active = false; clearInterval(poll); clearInterval(tick); };
  }, [deviceId]);

  let nextIn = null;
  if (monitor?.last_round_at) {
    const next = new Date(monitor.last_round_at).getTime() + monitor.echo_interval_seconds * 1000;
    nextIn = Math.max(0, Math.round((next - now) / 1000));
  }

  const table = (
    <>
      {monitor && (
        <div className="monitor-line">
          <span>Echo every <strong>{monitor.echo_interval_seconds}s</strong></span>
          <span>Timeout <strong>{monitor.device_timeout_seconds}s</strong></span>
          <span>Offline after <strong>{monitor.offline_after_failures}</strong> missed echoes</span>
          <span>
            Last round{" "}
            <strong>{monitor.last_round_at ? new Date(monitor.last_round_at).toLocaleTimeString() : "—"}</strong>
          </span>
          {nextIn !== null && <span>Next round in <strong>~{nextIn}s</strong></span>}
          {!monitor.enabled && <strong>Monitor is turned off</strong>}
        </div>
      )}
      {error && <div className="alert error">{error}</div>}
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th>Time</th>
              {!deviceId && <th>Device</th>}
              {!deviceId && <th>IP</th>}
              <th>Result</th>
              <th>Round trip</th>
              <th>Detail</th>
            </tr>
          </thead>
          <tbody>
            {entries && entries.length === 0 && (
              <tr><td colSpan={6} className="empty">No echoes yet. The first one is sent within one interval.</td></tr>
            )}
            {entries?.map((e) => (
              <tr key={e.id} className={e.ok ? "" : "failed"}>
                <td>{new Date(e.sent_at).toLocaleTimeString()}</td>
                {!deviceId && <td>{e.name || e.device_id}</td>}
                {!deviceId && <td className="mono">{e.ip}</td>}
                <td><Badge value={e.ok ? "reply" : "no_reply"} /></td>
                <td className="mono">{e.latency_ms != null ? `${e.latency_ms} ms` : "—"}</td>
                <td className="muted">{e.detail}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );

  if (deviceId) return table;
  return (
    <section className="card">
      <div className="card-header">
        <h2>Health checks (gRPC Echo)</h2>
        <span className="muted">Every echo the controller sends to the devices, newest first.</span>
      </div>
      {table}
    </section>
  );
}
