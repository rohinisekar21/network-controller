import { useEffect, useState } from "react";
import { api } from "../api.js";
import Badge, { formatTime } from "./Badge.jsx";

const MAC = "^([0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}$";
const FIELDS = [
  { key: "ssid", label: "SSID" },
  { key: "vlan_id", label: "VLAN ID" },
  { key: "mac_address", label: "MAC address" },
];

export default function ConfigTab({ device, onChanged }) {
  const [config, setConfig] = useState(null);
  const [form, setForm] = useState({ ssid: "", vlan_id: "", mac_address: "" });
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState(null);

  async function load() {
    const data = await api.getConfig(device.id);
    setConfig(data);
    setForm({ ssid: data.ssid ?? "", vlan_id: data.vlan_id ?? "", mac_address: data.mac_address ?? "" });
  }

  // Reload when the monitor changes this device's health or sync state (e.g. automatic re-sync).
  useEffect(() => {
    load().catch((e) => setMessage({ type: "error", text: e.message }));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [device.id, device.status, device.sync_status]);

  const set = (key) => (e) => setForm({ ...form, [key]: e.target.value });

  async function save(event) {
    event.preventDefault();
    setBusy(true);
    setMessage(null);
    try {
      const result = await api.updateConfig(device.id, {
        ssid: form.ssid.trim(),
        vlan_id: Number(form.vlan_id),
        mac_address: form.mac_address.trim(),
      });
      if (result.sync_status === "synced") {
        setMessage({ type: "success", text: `Pushed to the device: version ${result.applied_version} applied.` });
      } else {
        setMessage({
          type: "warning",
          text: `Saved on the controller (version ${result.desired_version}) but not applied: ${result.sync_error}. ` +
                "It will be re-sent when the device is back.",
        });
      }
      await load();
      onChanged();
    } catch (error) {
      setMessage({ type: "error", text: error.message });
    } finally {
      setBusy(false);
    }
  }

  return (
    <div>
      {config && (
        <>
          <div className="status-line">
            <Badge value={config.sync_status} />
            <span className="muted">
              Desired v{config.desired_version} · applied v{config.applied_version}
            </span>
            <span className="muted">
              {config.device_reachable ? "Device answered just now" : "Device did not answer"}
            </span>
          </div>
          {config.sync_error && <div className="alert warning">Last push failed: {config.sync_error}</div>}

          <table className="compare">
            <thead>
              <tr><th /><th>Controller (desired)</th><th>Device (applied, live)</th></tr>
            </thead>
            <tbody>
              {FIELDS.map(({ key, label }) => {
                const desired = config[key];
                const live = config.live ? config.live[key] : null;
                const differs = config.live && desired !== live;
                return (
                  <tr key={key}>
                    <td className="muted">{label}</td>
                    <td className="mono">{desired ?? "—"}</td>
                    <td className={`mono ${differs ? "diff" : ""}`}>
                      {config.live ? (live ?? "—") : <span className="muted">unavailable</span>}
                    </td>
                  </tr>
                );
              })}
              <tr>
                <td className="muted">Version</td>
                <td className="mono">{config.desired_version}</td>
                <td className="mono">{config.live ? config.live.version : "—"}</td>
              </tr>
              <tr>
                <td className="muted">Updated</td>
                <td>{formatTime(config.updated_at)}</td>
                <td>{config.live ? formatTime(config.live.updated_at) : "—"}</td>
              </tr>
            </tbody>
          </table>
        </>
      )}

      <form onSubmit={save}>
        <div className="form-grid">
          <label className="field">
            <span>SSID</span>
            <input value={form.ssid} onChange={set("ssid")} maxLength={32} required placeholder="Office-WiFi" />
            <small>1–32 characters</small>
          </label>
          <label className="field">
            <span>VLAN ID</span>
            <input type="number" value={form.vlan_id} onChange={set("vlan_id")} min={1} max={4094} required />
            <small>1–4094</small>
          </label>
          <label className="field">
            <span>MAC address</span>
            <input value={form.mac_address} onChange={set("mac_address")} pattern={MAC} required
                   placeholder="AA:BB:CC:DD:EE:FF" title="Six pairs of hex digits separated by colons" />
            <small>AA:BB:CC:DD:EE:FF</small>
          </label>
        </div>
        <button className="primary" type="submit" disabled={busy}>
          {busy ? "Pushing to device…" : "Save & push"}
        </button>
      </form>
      {message && <div className={`alert ${message.type}`}>{message.text}</div>}
    </div>
  );
}
